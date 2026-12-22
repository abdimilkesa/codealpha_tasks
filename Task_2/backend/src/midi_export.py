"""MIDI and WAV audio export + validation utilities.

Writes valid Standard MIDI Files via ``pretty_midi``, re-opens them with both
``pretty_midi`` and ``mido`` to verify integrity, and renders playable WAV
audio using FluidSynth (when installed with a SoundFont) or a built-in pure
NumPy piano-like harmonic synthesizer as a zero-dependency fallback.
"""

from __future__ import annotations

import shutil
import wave
from datetime import datetime
from pathlib import Path
from typing import Any

import mido
import numpy as np
import pretty_midi

from backend.src.data_loader import BASE_DIR

GENERATED_DIR = BASE_DIR / "generated_music"
DEFAULT_INSTRUMENT = "Acoustic Grand Piano"
DEFAULT_SAMPLE_RATE = 22050


def _piano_harmonic_wave(phase: np.ndarray) -> np.ndarray:
    """Warm piano-like harmonic waveform for ``pretty_midi.synthesize``."""
    return (
        0.65 * np.sin(phase)
        + 0.22 * np.sin(2.0 * phase)
        + 0.09 * np.sin(3.0 * phase)
        + 0.04 * np.sin(4.0 * phase)
    )


def events_to_midi(
    events: np.ndarray,
    output_path: Path | str,
    instrument_name: str = DEFAULT_INSTRUMENT,
    tempo_bpm: float = 120.0,
) -> Path:
    """Convert ``(N, 4)`` ``[pitch, step, duration, velocity]`` events to MIDI."""
    arr = np.asarray(events, dtype=np.float32)
    if arr.ndim != 2 or arr.shape[1] != 4 or arr.shape[0] == 0:
        raise ValueError("events must be a non-empty (N, 4) array.")

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    pm = pretty_midi.PrettyMIDI(initial_tempo=float(tempo_bpm))
    try:
        program = pretty_midi.instrument_name_to_program(instrument_name)
    except ValueError:
        program = 0
        instrument_name = DEFAULT_INSTRUMENT

    instrument = pretty_midi.Instrument(program=program, name=instrument_name)

    current_start = 0.0
    for row in arr:
        pitch = int(np.clip(round(float(row[0])), 0, 127))
        step = max(0.0, float(row[1]))
        duration = max(0.05, float(row[2]))
        velocity = int(np.clip(round(float(row[3])), 1, 127))

        current_start += step
        end_time = current_start + duration
        instrument.notes.append(
            pretty_midi.Note(
                velocity=velocity,
                pitch=pitch,
                start=current_start,
                end=end_time,
            )
        )

    pm.instruments.append(instrument)
    pm.write(str(out_path))
    return out_path


def validate_exported_midi(midi_path: Path | str) -> dict[str, Any]:
    """Re-open an exported MIDI file with ``mido`` and ``pretty_midi`` to verify it."""
    path = Path(midi_path)
    if not path.exists() or path.stat().st_size == 0:
        return {"valid": False, "error": "MIDI file does not exist or is empty."}

    try:
        mid = mido.MidiFile(str(path))
        pm = pretty_midi.PrettyMIDI(str(path))
        note_count = sum(len(inst.notes) for inst in pm.instruments)
        return {
            "valid": note_count > 0,
            "file_size_bytes": path.stat().st_size,
            "tracks": len(mid.tracks),
            "instruments": len(pm.instruments),
            "note_count": note_count,
            "duration_sec": round(float(pm.get_end_time()), 2),
        }
    except Exception as exc:
        return {"valid": False, "error": str(exc)}


def render_midi_to_wav(
    midi_path: Path | str,
    wav_path: Path | str | None = None,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    soundfont_path: Path | str | None = None,
) -> tuple[Path | None, str]:
    """Render a MIDI file to a 16-bit PCM WAV file.

    Uses FluidSynth when both the ``fluidsynth`` binary and a ``.sf2`` SoundFont
    are available; otherwise falls back to ``pretty_midi.synthesize()`` using a
    warm harmonic waveform (requires no external tools).
    """
    src = Path(midi_path)
    dst = Path(wav_path) if wav_path else src.with_suffix(".wav")
    dst.parent.mkdir(parents=True, exist_ok=True)

    pm = pretty_midi.PrettyMIDI(str(src))
    audio: np.ndarray | None = None
    backend = "none"

    sf2_candidate = Path(soundfont_path) if soundfont_path else None
    if sf2_candidate and sf2_candidate.exists() and shutil.which("fluidsynth"):
        try:
            audio = pm.fluidsynth(fs=sample_rate, sf2_path=str(sf2_candidate))
            backend = "fluidsynth"
        except Exception:
            audio = None

    if audio is None:
        audio = pm.synthesize(fs=sample_rate, wave=_piano_harmonic_wave)
        backend = "pretty_midi_synthesize"

    if audio is None or audio.size == 0:
        return None, "failed"

    peak = float(np.max(np.abs(audio)))
    if peak > 0:
        audio = audio / peak * 0.9

    pcm16 = np.clip(audio * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(dst), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)  # 16-bit
        wav_file.setframerate(int(sample_rate))
        wav_file.writeframes(pcm16.tobytes())

    return dst, backend


def export_and_validate(
    events: np.ndarray,
    filename: str | None = None,
    output_dir: Path | str = GENERATED_DIR,
    instrument_name: str = DEFAULT_INSTRUMENT,
    render_audio: bool = True,
    tempo_bpm: float = 120.0,
) -> dict[str, Any]:
    """Export note events to MIDI, validate the MIDI, and optionally render WAV."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if filename:
        stem = Path(filename).stem
    else:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        stem = f"ai_composition_{timestamp}"

    midi_path = out_dir / f"{stem}.mid"
    events_to_midi(events, midi_path, instrument_name=instrument_name, tempo_bpm=tempo_bpm)
    validation = validate_exported_midi(midi_path)

    result: dict[str, Any] = {
        "midi_path": str(midi_path),
        "wav_path": None,
        "audio_backend": None,
        "validation": validation,
    }

    if render_audio and validation.get("valid"):
        wav_path, backend = render_midi_to_wav(midi_path, out_dir / f"{stem}.wav")
        result["wav_path"] = str(wav_path) if wav_path else None
        result["audio_backend"] = backend

    return result
