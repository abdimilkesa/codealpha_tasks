"""Autoregressive music generation module using temperature-based sampling.

Loads the saved Keras LSTM model, picks a seed sequence (from cached validation
seeds or an uploaded/custom MIDI file), and generates new note events one by
one: each predicted ``(pitch, step, duration, velocity)`` is appended to the
sliding context window to predict the next event.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import keras
import numpy as np
import pandas as pd

from backend.src.data_loader import MAX_DURATION_SEC, MAX_STEP_SEC, MIN_DURATION_SEC, load_midi_notes
from backend.src.midi_export import export_and_validate
from backend.src.preprocessing import OUTPUT_NPZ, load_processed_data
from backend.src.train import BEST_MODEL_PATH

# Realistic piano pitch range prevents rare extreme/inaudible MIDI notes
PIANO_MIN_PITCH = 21  # A0
PIANO_MAX_PITCH = 108  # C8


def load_trained_model(model_path: Path | str = BEST_MODEL_PATH) -> keras.Model:
    """Load the saved ``.keras`` LSTM model from disk."""
    path = Path(model_path)
    if not path.exists():
        raise FileNotFoundError(
            f"Trained model not found at {path}. Run `python -m backend.src.train` first."
        )
    return keras.models.load_model(path)


def sample_pitch_with_temperature(
    probabilities: np.ndarray,
    temperature: float = 1.0,
    rng: np.random.Generator | None = None,
    recent_pitches: list[int] | None = None,
    repetition_penalty: float = 0.35,
    min_pitch: int = PIANO_MIN_PITCH,
    max_pitch: int = PIANO_MAX_PITCH,
) -> int:
    """Sample a valid MIDI pitch ID using temperature-scaled softmax.

    - ``temperature < 1.0`` makes predictions safer and more repetitive/harmonic.
    - ``temperature == 1.0`` samples directly from the model's distribution.
    - ``temperature > 1.0`` flattens probabilities for more creative variety.
    """
    generator = rng or np.random.default_rng()
    probs = np.asarray(probabilities, dtype=np.float64).copy()
    probs = np.clip(probs, 1e-12, 1.0)

    # Mask outside playable piano range
    mask = np.ones_like(probs, dtype=bool)
    mask[min_pitch : max_pitch + 1] = False
    probs[mask] = 1e-12

    # Convert to log-probabilities and apply gentle anti-repetition dampening
    logits = np.log(probs)
    if recent_pitches:
        last_pitch = recent_pitches[-1]
        consecutive_same = 0
        for p in reversed(recent_pitches):
            if p == last_pitch:
                consecutive_same += 1
            else:
                break
        if consecutive_same >= 2:
            logits[last_pitch] -= repetition_penalty * consecutive_same

    temp = max(float(temperature), 0.1)
    scaled = logits / temp
    scaled -= np.max(scaled)
    exp_probs = np.exp(scaled)
    # Zero out masked pitches completely before normalizing
    exp_probs[mask] = 0.0
    total = exp_probs.sum()
    if total <= 0 or not np.isfinite(total):
        return 60  # Middle C safe fallback
    exp_probs /= total
    return int(generator.choice(len(exp_probs), p=exp_probs))


def select_seed_sequence(
    npz_path: Path | str = OUTPUT_NPZ,
    seed_index: int | None = None,
    midi_seed_path: Path | str | None = None,
    seq_length: int = 40,
    rng: np.random.Generator | None = None,
) -> tuple[np.ndarray, np.ndarray, str]:
    """Return ``(seed_pitches, seed_timing, description)`` for generation."""
    generator = rng or np.random.default_rng()

    if midi_seed_path is not None:
        events = load_midi_notes(midi_seed_path)
        if events.shape[0] < seq_length:
            raise ValueError(
                f"Seed MIDI {Path(midi_seed_path).name} has only {events.shape[0]} notes "
                f"(need at least {seq_length})."
            )
        start = int(generator.integers(0, events.shape[0] - seq_length + 1))
        window = events[start : start + seq_length]
        pitches = np.clip(window[:, 0], 0, 127).astype(np.int32)
        timing = np.empty((seq_length, 3), dtype=np.float32)
        timing[:, 0] = window[:, 1]
        timing[:, 1] = window[:, 2]
        timing[:, 2] = np.clip(window[:, 3] / 127.0, 0.0, 1.0)
        return pitches, timing, f"MIDI file: {Path(midi_seed_path).name} (offset {start})"

    data = load_processed_data(Path(npz_path))
    if "seed_pitches" in data and "seed_timings" in data:
        pool_p = data["seed_pitches"]
        pool_t = data["seed_timings"]
        pool_name = "validation seed pool"
    else:
        pool_p = data["X_pitch_val"]
        pool_t = data["X_timing_val"]
        pool_name = "validation sequences"

    if pool_p.shape[0] == 0:
        raise ValueError("No seed sequences are available in the processed dataset.")

    if seed_index is None:
        idx = int(generator.integers(0, pool_p.shape[0]))
    else:
        idx = int(seed_index) % int(pool_p.shape[0])

    return (
        pool_p[idx].astype(np.int32).copy(),
        pool_t[idx].astype(np.float32).copy(),
        f"{pool_name} #{idx}",
    )


def generate_sequence(
    model: keras.Model | None = None,
    model_path: Path | str = BEST_MODEL_PATH,
    npz_path: Path | str = OUTPUT_NPZ,
    num_notes: int = 120,
    temperature: float = 1.0,
    seed_index: int | None = None,
    midi_seed_path: Path | str | None = None,
    random_seed: int | None = None,
    max_step: float = MAX_STEP_SEC,
    min_duration: float = max(MIN_DURATION_SEC, 0.08),
    max_duration: float = min(MAX_DURATION_SEC, 1.5),
) -> tuple[np.ndarray, dict[str, object]]:
    """Generate a new musical sequence as an ``(num_notes, 4)`` float32 array.

    Columns: ``[pitch, step, duration, velocity]``.
    """
    if num_notes < 1:
        raise ValueError("num_notes must be at least 1.")

    loaded_model = model if model is not None else load_trained_model(model_path)
    seq_length = int(loaded_model.inputs[0].shape[1])
    rng = np.random.default_rng(random_seed)

    cur_pitches, cur_timing, seed_desc = select_seed_sequence(
        npz_path=npz_path,
        seed_index=seed_index,
        midi_seed_path=midi_seed_path,
        seq_length=seq_length,
        rng=rng,
    )

    generated = np.empty((num_notes, 4), dtype=np.float32)
    recent_pitches: list[int] = cur_pitches.tolist()

    for i in range(num_notes):
        preds = loaded_model.predict_on_batch(
            {
                "pitch_input": cur_pitches[np.newaxis, :],
                "timing_input": cur_timing[np.newaxis, :, :],
            }
        )

        next_pitch = sample_pitch_with_temperature(
            probabilities=preds["pitch"][0],
            temperature=temperature,
            rng=rng,
            recent_pitches=recent_pitches[-8:],
        )

        # Keep generated step & duration musically bounded with subtle humanization
        raw_step = float(preds["step"][0, 0])
        raw_duration = float(preds["duration"][0, 0])
        raw_velocity = float(preds["velocity"][0, 0])

        next_step = float(np.clip(raw_step, 0.0, min(max_step, 0.9)))
        next_duration = float(np.clip(raw_duration, min_duration, max_duration))
        next_vel_norm = float(np.clip(raw_velocity, 0.28, 0.92))
        next_velocity = float(np.clip(round(next_vel_norm * 127.0), 35, 118))

        generated[i] = [next_pitch, next_step, next_duration, next_velocity]
        recent_pitches.append(next_pitch)

        # Slide window forward by 1 event
        cur_pitches = np.roll(cur_pitches, -1)
        cur_pitches[-1] = next_pitch

        cur_timing = np.roll(cur_timing, -1, axis=0)
        cur_timing[-1] = [next_step, next_duration, next_vel_norm]

    # Guard against completely zero-time frozen output
    if float(np.sum(generated[:, 1])) < 0.1 and num_notes > 1:
        generated[:, 1] = np.clip(generated[:, 1] + 0.12, 0.0, max_step)

    metadata = {
        "seed_source": seed_desc,
        "num_notes": int(num_notes),
        "temperature": float(temperature),
        "random_seed": random_seed,
        "unique_pitches": int(len(np.unique(generated[:, 0]))),
        "pitch_min": int(generated[:, 0].min()),
        "pitch_max": int(generated[:, 0].max()),
        "estimated_duration_sec": round(float(generated[:, 1].sum() + generated[-1, 2]), 2),
    }
    return generated, metadata


def notes_to_dataframe(events: np.ndarray) -> pd.DataFrame:
    """Convert generated ``(N, 4)`` note events into a readable DataFrame."""
    df = pd.DataFrame(events, columns=["pitch", "step", "duration", "velocity"])
    df["pitch"] = df["pitch"].astype(int)
    df["velocity"] = df["velocity"].astype(int)
    df["start"] = df["step"].cumsum().round(3)
    df["end"] = (df["start"] + df["duration"]).round(3)
    return df[["start", "end", "pitch", "step", "duration", "velocity"]]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate new MIDI music from a trained LSTM model.")
    parser.add_argument("--num-notes", type=int, default=120)
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--seed-index", type=int, default=None)
    parser.add_argument("--random-seed", type=int, default=None)
    parser.add_argument("--instrument", type=str, default="Acoustic Grand Piano")
    parser.add_argument("--output-name", type=str, default=None)
    parser.add_argument("--no-audio", action="store_true")
    return parser


if __name__ == "__main__":
    args = _build_parser().parse_args()
    notes, meta = generate_sequence(
        num_notes=args.num_notes,
        temperature=args.temperature,
        seed_index=args.seed_index,
        random_seed=args.random_seed,
    )
    result = export_and_validate(
        notes,
        filename=args.output_name,
        instrument_name=args.instrument,
        render_audio=not args.no_audio,
    )
    print("\n========== GENERATION COMPLETE ==========")
    print("Metadata :", meta)
    print("Export   :", result)
