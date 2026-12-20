"""MIDI dataset discovery, validation, and note extraction utilities.

Uses ``mido`` for fast structural validation and ``pretty_midi`` for fast,
expressive note extraction (pitch, inter-onset step, duration, and velocity)
across all non-drum instrument tracks.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import mido
import numpy as np
import pandas as pd
import pretty_midi

# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
MIDI_FOLDER = BASE_DIR / "dataset" / "midi_files"
PROCESSED_FOLDER = BASE_DIR / "dataset" / "processed"
MAESTRO_CSV = MIDI_FOLDER / "maestro-v3.0.0" / "maestro-v3.0.0.csv"

# Timing bounds keep outlier rests or pedal holds from skewing training
MAX_STEP_SEC = 1.5
MIN_DURATION_SEC = 0.03
MAX_DURATION_SEC = 2.0


def discover_midi_files(midi_dir: Path | str = MIDI_FOLDER) -> list[Path]:
    """Return all ``.mid`` and ``.midi`` files strictly inside ``midi_dir``."""
    root = Path(midi_dir)
    if not root.exists():
        return []
    files = list(root.rglob("*.mid")) + list(root.rglob("*.midi"))
    return sorted(set(files))


def validate_midi_file(file_path: Path | str) -> dict[str, Any]:
    """Check whether a single MIDI file is readable and contains note events."""
    path = Path(file_path)
    result: dict[str, Any] = {
        "file": str(path),
        "name": path.name,
        "valid": False,
        "empty": False,
        "note_count": 0,
        "tracks": 0,
        "duration_sec": 0.0,
        "error": None,
    }
    try:
        if not path.exists() or path.stat().st_size == 0:
            result["empty"] = True
            result["error"] = "File is missing or 0 bytes"
            return result

        mid = mido.MidiFile(str(path))
        note_count = sum(
            1
            for track in mid.tracks
            for msg in track
            if msg.type == "note_on" and msg.velocity > 0
        )
        result["tracks"] = len(mid.tracks)
        result["note_count"] = note_count
        result["duration_sec"] = round(float(mid.length), 2)

        if note_count == 0:
            result["empty"] = True
            result["error"] = "No note_on events found"
        else:
            result["valid"] = True
    except Exception as exc:
        result["error"] = str(exc)

    return result


def audit_dataset(
    midi_dir: Path | str = MIDI_FOLDER,
    save_report: bool = True,
    report_path: Path | str | None = None,
) -> dict[str, Any]:
    """Validate every MIDI file in ``midi_dir`` and return a summary report."""
    files = discover_midi_files(midi_dir)
    valid_count = 0
    empty_files: list[str] = []
    corrupted_files: list[dict[str, str]] = []
    total_notes = 0

    for idx, path in enumerate(files, start=1):
        status = validate_midi_file(path)
        if status["valid"]:
            valid_count += 1
            total_notes += status["note_count"]
        elif status["empty"]:
            empty_files.append(status["name"])
        else:
            corrupted_files.append({"name": status["name"], "error": str(status["error"])})

        if idx % 200 == 0 or idx == len(files):
            print(f"Validated {idx}/{len(files)} MIDI files...")

    summary: dict[str, Any] = {
        "midi_directory": str(Path(midi_dir)),
        "total_files": len(files),
        "valid_files": valid_count,
        "empty_files_count": len(empty_files),
        "corrupted_files_count": len(corrupted_files),
        "total_note_on_events": total_notes,
        "empty_files": empty_files[:20],
        "corrupted_files": corrupted_files[:20],
    }

    if save_report:
        target = Path(report_path) if report_path else PROCESSED_FOLDER / "dataset_audit.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    return summary


def load_maestro_metadata(csv_path: Path | str = MAESTRO_CSV) -> pd.DataFrame | None:
    """Load MAESTRO v3.0.0 metadata CSV with resolved MIDI file paths."""
    path = Path(csv_path)
    if not path.exists():
        return None
    df = pd.read_csv(path)
    root = path.parent
    df["full_path"] = df["midi_filename"].apply(lambda rel: str(root / rel))
    df["exists"] = df["full_path"].apply(lambda p: Path(p).exists())
    return df[df["exists"]].reset_index(drop=True)


def load_midi_notes(
    file_path: Path | str,
    max_notes: int | None = None,
    skip_drums: bool = True,
    max_step: float = MAX_STEP_SEC,
    min_duration: float = MIN_DURATION_SEC,
    max_duration: float = MAX_DURATION_SEC,
) -> np.ndarray:
    """Parse a MIDI file into a sorted ``(N, 4)`` float32 note-event array.

    Columns:
        0: ``pitch``    - MIDI note number in ``[0, 127]``
        1: ``step``     - seconds since the previous note onset (0.0 for chord tones)
        2: ``duration`` - note duration in seconds (``end - start``)
        3: ``velocity`` - MIDI loudness in ``[1, 127]``
    """
    try:
        pm = pretty_midi.PrettyMIDI(str(file_path))
    except Exception as exc:
        print(f"Error reading {Path(file_path).name}: {exc}")
        return np.empty((0, 4), dtype=np.float32)

    raw_notes: list[tuple[float, int, float, int]] = []
    for instrument in pm.instruments:
        if skip_drums and instrument.is_drum:
            continue
        for note in instrument.notes:
            if not (0 <= note.pitch <= 127):
                continue
            duration = float(np.clip(note.end - note.start, min_duration, max_duration))
            velocity = int(np.clip(note.velocity, 1, 127))
            raw_notes.append((float(note.start), int(note.pitch), duration, velocity))

    if not raw_notes:
        return np.empty((0, 4), dtype=np.float32)

    # Sort chronologically; ties (chords) ordered low-to-high pitch
    raw_notes.sort(key=lambda item: (item[0], item[1]))

    if max_notes is not None and max_notes > 0:
        raw_notes = raw_notes[:max_notes]

    events = np.empty((len(raw_notes), 4), dtype=np.float32)
    prev_start = raw_notes[0][0]
    for i, (start, pitch, duration, velocity) in enumerate(raw_notes):
        step = 0.0 if i == 0 else float(np.clip(start - prev_start, 0.0, max_step))
        events[i, 0] = pitch
        events[i, 1] = step
        events[i, 2] = duration
        events[i, 3] = velocity
        prev_start = start

    return events


def load_midi_file_df(file_path: Path | str, max_notes: int | None = None) -> pd.DataFrame:
    """Convenience helper returning note events as a labeled pandas DataFrame."""
    arr = load_midi_notes(file_path, max_notes=max_notes)
    return pd.DataFrame(arr, columns=["pitch", "step", "duration", "velocity"])


def load_midi_file(file_path: Path | str) -> list[int]:
    """Backwards-compatible helper returning only MIDI pitches from a file."""
    arr = load_midi_notes(file_path)
    return arr[:, 0].astype(int).tolist() if arr.size else []


if __name__ == "__main__":
    report = audit_dataset(save_report=True)
    print("\n========== DATASET AUDIT SUMMARY ==========")
    for key in (
        "total_files",
        "valid_files",
        "empty_files_count",
        "corrupted_files_count",
        "total_note_on_events",
    ):
        print(f"{key}: {report[key]}")
