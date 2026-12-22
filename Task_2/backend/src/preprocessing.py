"""Preprocessing pipeline turning MIDI files into LSTM-ready sequence arrays.

Each musical event is encoded as four values:
    - ``pitch``    (int,   0..127): discrete MIDI note ID (categorical target)
    - ``step``     (float, 0..1.5): seconds since previous note onset (0 = chord)
    - ``duration`` (float, 0.03..2.0): note length in seconds
    - ``velocity`` (float, 0..1): normalized MIDI loudness (velocity / 127.0)

Using MAESTRO's official train/validation splits prevents the same recording
from appearing in both sets.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

import numpy as np

from backend.src.data_loader import (
    BASE_DIR,
    MAX_DURATION_SEC,
    MAX_STEP_SEC,
    MIDI_FOLDER,
    MIN_DURATION_SEC,
    PROCESSED_FOLDER,
    discover_midi_files,
    load_maestro_metadata,
    load_midi_notes,
)

# Defaults balanced for fast, meaningful CPU training on a development laptop
DEFAULT_SEQUENCE_LENGTH = 40
DEFAULT_STRIDE = 4
DEFAULT_MAX_TRAIN_FILES = 60
DEFAULT_MAX_VAL_FILES = 15
DEFAULT_MAX_NOTES_PER_FILE = 1500
DEFAULT_RANDOM_SEED = 42
DEFAULT_NUM_SEEDS = 30

OUTPUT_NPZ = PROCESSED_FOLDER / "music_sequences.npz"
CONFIG_JSON = PROCESSED_FOLDER / "preprocessing_config.json"


def create_sequences(
    events: np.ndarray,
    seq_length: int = DEFAULT_SEQUENCE_LENGTH,
    stride: int = DEFAULT_STRIDE,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Slice a single song's ``(N, 4)`` event array into sliding ``(X, y)`` windows.

    Returns:
        X_pitch:  int32   ``(M, seq_length)``
        X_timing: float32 ``(M, seq_length, 3)`` -> ``[step, duration, velocity_norm]``
        y_pitch:  int32   ``(M,)``
        y_timing: float32 ``(M, 3)``
    """
    n_notes = events.shape[0]
    if n_notes <= seq_length:
        return (
            np.empty((0, seq_length), dtype=np.int32),
            np.empty((0, seq_length, 3), dtype=np.float32),
            np.empty((0,), dtype=np.int32),
            np.empty((0, 3), dtype=np.float32),
        )

    pitches = np.clip(events[:, 0], 0, 127).astype(np.int32)
    timing = np.empty((n_notes, 3), dtype=np.float32)
    timing[:, 0] = events[:, 1]
    timing[:, 1] = events[:, 2]
    timing[:, 2] = np.clip(events[:, 3] / 127.0, 0.0, 1.0)

    indices = range(0, n_notes - seq_length, stride)
    count = len(indices)

    X_pitch = np.empty((count, seq_length), dtype=np.int32)
    X_timing = np.empty((count, seq_length, 3), dtype=np.float32)
    y_pitch = np.empty((count,), dtype=np.int32)
    y_timing = np.empty((count, 3), dtype=np.float32)

    for row, start_idx in enumerate(indices):
        end_idx = start_idx + seq_length
        X_pitch[row] = pitches[start_idx:end_idx]
        X_timing[row] = timing[start_idx:end_idx]
        y_pitch[row] = pitches[end_idx]
        y_timing[row] = timing[end_idx]

    return X_pitch, X_timing, y_pitch, y_timing


def _select_files(
    max_train_files: int,
    max_val_files: int,
    composer: str | None,
    seed: int,
) -> tuple[list[tuple[Path, str]], list[tuple[Path, str]], str]:
    """Select train/validation MIDI files using MAESTRO splits when available."""
    rng = random.Random(seed)
    df = load_maestro_metadata()

    if df is not None and not df.empty:
        if composer:
            mask = df["canonical_composer"].str.contains(composer, case=False, na=False)
            filtered = df[mask].reset_index(drop=True)
            if filtered.empty:
                raise ValueError(f"No MAESTRO recordings matched composer filter: {composer!r}")
            df = filtered

        train_df = df[df["split"] == "train"]
        val_df = df[df["split"] == "validation"]

        train_items = [
            (Path(row.full_path), f"{row.canonical_composer} — {row.canonical_title}")
            for row in train_df.itertuples(index=False)
        ]
        val_items = [
            (Path(row.full_path), f"{row.canonical_composer} — {row.canonical_title}")
            for row in val_df.itertuples(index=False)
        ]
        rng.shuffle(train_items)
        rng.shuffle(val_items)

        if max_train_files > 0:
            train_items = train_items[:max_train_files]
        if max_val_files > 0:
            val_items = val_items[:max_val_files]

        # Fallback if a narrow composer filter has no official validation rows
        if not val_items and len(train_items) > 1:
            split_idx = max(1, int(len(train_items) * 0.85))
            val_items = train_items[split_idx:]
            train_items = train_items[:split_idx]

        return train_items, val_items, "maestro_official_split"

    # Generic folder fallback for non-MAESTRO datasets
    all_files = discover_midi_files(MIDI_FOLDER)
    if not all_files:
        raise FileNotFoundError(f"No MIDI files found in {MIDI_FOLDER}")
    rng.shuffle(all_files)
    limit = (max_train_files + max_val_files) if (max_train_files > 0 and max_val_files > 0) else 0
    if limit:
        all_files = all_files[:limit]
    split_idx = max(1, int(len(all_files) * 0.8))
    train_items = [(p, p.stem) for p in all_files[:split_idx]]
    val_items = [(p, p.stem) for p in all_files[split_idx:]]
    return train_items, val_items, "random_file_split"


def _process_file_group(
    items: list[tuple[Path, str]],
    label: str,
    seq_length: int,
    stride: int,
    max_notes_per_file: int | None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, int, int, list[str]]:
    """Load a list of MIDI files and stack their sequence arrays."""
    xp_list, xt_list, yp_list, yt_list = [], [], [], []
    processed_files = 0
    total_notes = 0
    failed_files: list[str] = []

    for idx, (path, _) in enumerate(items, start=1):
        events = load_midi_notes(path, max_notes=max_notes_per_file)
        if events.shape[0] <= seq_length:
            failed_files.append(path.name)
            continue

        xp, xt, yp, yt = create_sequences(events, seq_length=seq_length, stride=stride)
        if xp.shape[0] == 0:
            failed_files.append(path.name)
            continue

        xp_list.append(xp)
        xt_list.append(xt)
        yp_list.append(yp)
        yt_list.append(yt)
        processed_files += 1
        total_notes += int(events.shape[0])

        if idx % 15 == 0 or idx == len(items):
            print(f"[{label}] Processed {idx}/{len(items)} files ({total_notes:,} notes)")

    if not xp_list:
        raise RuntimeError(f"No valid sequences could be created for the {label} split.")

    return (
        np.concatenate(xp_list, axis=0),
        np.concatenate(xt_list, axis=0),
        np.concatenate(yp_list, axis=0),
        np.concatenate(yt_list, axis=0),
        processed_files,
        total_notes,
        failed_files,
    )


def preprocess_dataset(
    seq_length: int = DEFAULT_SEQUENCE_LENGTH,
    stride: int = DEFAULT_STRIDE,
    max_train_files: int = DEFAULT_MAX_TRAIN_FILES,
    max_val_files: int = DEFAULT_MAX_VAL_FILES,
    max_notes_per_file: int = DEFAULT_MAX_NOTES_PER_FILE,
    composer: str | None = None,
    seed: int = DEFAULT_RANDOM_SEED,
    output_path: Path = OUTPUT_NPZ,
    config_path: Path = CONFIG_JSON,
) -> dict[str, Any]:
    """Run the full preprocessing pipeline and save compressed ``.npz`` arrays."""
    PROCESSED_FOLDER.mkdir(parents=True, exist_ok=True)
    train_items, val_items, split_strategy = _select_files(
        max_train_files=max_train_files,
        max_val_files=max_val_files,
        composer=composer,
        seed=seed,
    )

    print(
        f"Preprocessing {len(train_items)} train + {len(val_items)} val MIDI files "
        f"(strategy={split_strategy}, seq_len={seq_length}, stride={stride})..."
    )

    X_pitch_train, X_timing_train, y_pitch_train, y_timing_train, n_train_ok, train_notes, train_failed = (
        _process_file_group(train_items, "train", seq_length, stride, max_notes_per_file)
    )
    X_pitch_val, X_timing_val, y_pitch_val, y_timing_val, n_val_ok, val_notes, val_failed = (
        _process_file_group(val_items, "val", seq_length, stride, max_notes_per_file)
    )

    # Sample diverse real validation windows as ready-to-use generation seeds
    rng = np.random.default_rng(seed)
    n_seeds = min(DEFAULT_NUM_SEEDS, X_pitch_val.shape[0])
    seed_indices = rng.choice(X_pitch_val.shape[0], size=n_seeds, replace=False)
    seed_pitches = X_pitch_val[seed_indices]
    seed_timings = X_timing_val[seed_indices]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_path,
        X_pitch_train=X_pitch_train,
        X_timing_train=X_timing_train,
        y_pitch_train=y_pitch_train,
        y_timing_train=y_timing_train,
        X_pitch_val=X_pitch_val,
        X_timing_val=X_timing_val,
        y_pitch_val=y_pitch_val,
        y_timing_val=y_timing_val,
        seed_pitches=seed_pitches,
        seed_timings=seed_timings,
    )

    unique_pitches = sorted(int(p) for p in np.unique(np.concatenate([y_pitch_train, y_pitch_val])))
    config: dict[str, Any] = {
        "split_strategy": split_strategy,
        "composer_filter": composer,
        "seq_length": seq_length,
        "stride": stride,
        "max_notes_per_file": max_notes_per_file,
        "vocab_size": 128,
        "max_step_sec": MAX_STEP_SEC,
        "min_duration_sec": MIN_DURATION_SEC,
        "max_duration_sec": MAX_DURATION_SEC,
        "train_files_processed": n_train_ok,
        "val_files_processed": n_val_ok,
        "train_files_skipped": len(train_failed),
        "val_files_skipped": len(val_failed),
        "train_notes_extracted": train_notes,
        "val_notes_extracted": val_notes,
        "shapes": {
            "X_pitch_train": list(X_pitch_train.shape),
            "X_timing_train": list(X_timing_train.shape),
            "y_pitch_train": list(y_pitch_train.shape),
            "y_timing_train": list(y_timing_train.shape),
            "X_pitch_val": list(X_pitch_val.shape),
            "X_timing_val": list(X_timing_val.shape),
            "y_pitch_val": list(y_pitch_val.shape),
            "y_timing_val": list(y_timing_val.shape),
        },
        "observed_pitch_min": int(min(unique_pitches)),
        "observed_pitch_max": int(max(unique_pitches)),
        "observed_unique_pitches": len(unique_pitches),
        "output_file": str(output_path.relative_to(BASE_DIR)),
        "sample_train_pieces": [label for _, label in train_items[:10]],
    }
    config_path.write_text(json.dumps(config, indent=2), encoding="utf-8")

    print("\n========== PREPROCESSING COMPLETE ==========")
    print(f"Train sequences : X_pitch={X_pitch_train.shape}, X_timing={X_timing_train.shape}")
    print(f"Train targets   : y_pitch={y_pitch_train.shape}, y_timing={y_timing_train.shape}")
    print(f"Val sequences   : X_pitch={X_pitch_val.shape}, X_timing={X_timing_val.shape}")
    print(f"Val targets     : y_pitch={y_pitch_val.shape}, y_timing={y_timing_val.shape}")
    print(f"Observed pitches: {config['observed_unique_pitches']} ({config['observed_pitch_min']}–{config['observed_pitch_max']})")
    print(f"Saved arrays to : {output_path}")
    print(f"Saved config to : {config_path}")
    return config


def load_processed_data(npz_path: Path = OUTPUT_NPZ) -> dict[str, np.ndarray]:
    """Load preprocessed numpy arrays from disk."""
    if not Path(npz_path).exists():
        raise FileNotFoundError(
            f"Processed dataset not found at {npz_path}. Run `python -m backend.src.preprocessing` first."
        )
    with np.load(npz_path) as data:
        return {key: data[key] for key in data.files}


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Preprocess MIDI files into LSTM sequences.")
    parser.add_argument("--seq-len", type=int, default=DEFAULT_SEQUENCE_LENGTH)
    parser.add_argument("--stride", type=int, default=DEFAULT_STRIDE)
    parser.add_argument("--max-train-files", type=int, default=DEFAULT_MAX_TRAIN_FILES)
    parser.add_argument("--max-val-files", type=int, default=DEFAULT_MAX_VAL_FILES)
    parser.add_argument("--max-notes", type=int, default=DEFAULT_MAX_NOTES_PER_FILE)
    parser.add_argument("--composer", type=str, default=None, help="Optional composer substring filter.")
    parser.add_argument("--seed", type=int, default=DEFAULT_RANDOM_SEED)
    return parser


if __name__ == "__main__":
    args = _build_parser().parse_args()
    preprocess_dataset(
        seq_length=args.seq_len,
        stride=args.stride,
        max_train_files=args.max_train_files,
        max_val_files=args.max_val_files,
        max_notes_per_file=args.max_notes,
        composer=args.composer,
        seed=args.seed,
    )
