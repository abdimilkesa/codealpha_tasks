"""Starlette + Uvicorn backend serving the full MusicStudio Dashboard UI.

Connects the exact MusicStudio dark/violet dashboard interface to the real
trained LSTM music generation model, MIDI/WAV exporter, and dataset metrics.
Uses only ``starlette`` and ``uvicorn`` (already installed in ``.venv``).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import wave
from datetime import datetime
from pathlib import Path
from typing import Any

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import pretty_midi
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.routing import Route

from src.data_loader import BASE_DIR, PROCESSED_FOLDER
from src.generate import generate_sequence, load_trained_model
from src.midi_export import GENERATED_DIR, export_and_validate
from src.preprocessing import CONFIG_JSON, OUTPUT_NPZ
from src.train import BEST_MODEL_PATH, CURVES_PNG, HISTORY_JSON

WEB_DIR = BASE_DIR / "web"
INDEX_HTML = WEB_DIR / "index.html"
AUDIT_JSON = PROCESSED_FOLDER / "dataset_audit.json"

# Lazy singleton model + lock so concurrent requests never collide on CPU
_model = None
_model_lock = threading.Lock()
_gen_lock = threading.Lock()

INSTRUMENTS = [
    "Acoustic Grand Piano",
    "Bright Acoustic Piano",
    "Electric Grand Piano",
    "Harpsichord",
    "Celesta",
    "String Ensemble 1",
    "Acoustic Guitar (nylon)",
    "Flute",
]

SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _sanitize_stem(raw: str) -> str:
    stem = SAFE_STEM_RE.sub("_", Path(raw).stem).strip("._-")
    return stem[:80] if stem else f"ai_composition_{datetime.now().strftime('%Y%m%d_%H%M%S')}"


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _get_model():
    global _model
    with _model_lock:
        if _model is None:
            _model = load_trained_model(BEST_MODEL_PATH)
        return _model


def _resolve_generated_file(filename: str) -> Path | None:
    """Safely resolve a file strictly inside ``generated_music/``."""
    safe_name = Path(filename).name
    if safe_name != filename or safe_name.startswith("."):
        return None
    target = (GENERATED_DIR / safe_name).resolve()
    root = GENERATED_DIR.resolve()
    if root not in target.parents or not target.is_file():
        return None
    return target


def _wav_duration(wav_path: Path) -> float:
    try:
        with wave.open(str(wav_path), "rb") as w:
            frames = w.getnframes()
            rate = w.getframerate()
            return round(frames / float(rate), 2) if rate else 0.0
    except Exception:
        return 0.0


def _inspect_midi_notes(midi_path: Path, max_notes: int = 500) -> dict[str, Any]:
    """Read real note count, duration, pitch bounds, and piano-roll events."""
    info: dict[str, Any] = {
        "note_count": 0,
        "duration_sec": 0.0,
        "pitch_min": 60,
        "pitch_max": 60,
        "unique_pitches": 0,
        "instrument": "Acoustic Grand Piano",
        "events": [],
    }
    try:
        pm = pretty_midi.PrettyMIDI(str(midi_path))
        notes = []
        for inst in pm.instruments:
            if inst.name:
                info["instrument"] = inst.name
            for n in inst.notes:
                notes.append(
                    {
                        "pitch": int(n.pitch),
                        "start": round(float(n.start), 3),
                        "end": round(float(n.end), 3),
                        "duration": round(float(max(0.03, n.end - n.start)), 3),
                        "velocity": int(n.velocity),
                    }
                )
        notes.sort(key=lambda x: (x["start"], x["pitch"]))
        if notes:
            pitches = [n["pitch"] for n in notes]
            info["note_count"] = len(notes)
            info["duration_sec"] = round(float(pm.get_end_time()), 2)
            info["pitch_min"] = min(pitches)
            info["pitch_max"] = max(pitches)
            info["unique_pitches"] = len(set(pitches))
            info["events"] = notes[:max_notes]
    except Exception:
        pass
    return info


def _list_compositions() -> list[dict[str, Any]]:
    """List every exported MIDI composition in ``generated_music/``."""
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    items: list[dict[str, Any]] = []
    midi_files = sorted(GENERATED_DIR.glob("*.mid"), key=lambda p: p.stat().st_mtime, reverse=True)
    for mf in midi_files:
        wf = mf.with_suffix(".wav")
        stat = mf.stat()
        midi_info = _inspect_midi_notes(mf, max_notes=0)
        wav_dur = _wav_duration(wf) if wf.exists() else 0.0
        dt = datetime.fromtimestamp(stat.st_mtime)
        items.append(
            {
                "id": mf.stem,
                "name": mf.stem.replace("_", " ").title(),
                "stem": mf.stem,
                "midi_filename": mf.name,
                "wav_filename": wf.name if wf.exists() else None,
                "midi_url": f"/api/files/{mf.name}",
                "wav_url": f"/api/files/{wf.name}" if wf.exists() else None,
                "midi_size_bytes": stat.st_size,
                "wav_size_bytes": wf.stat().st_size if wf.exists() else 0,
                "note_count": midi_info["note_count"],
                "unique_pitches": midi_info["unique_pitches"],
                "pitch_min": midi_info["pitch_min"],
                "pitch_max": midi_info["pitch_max"],
                "instrument": midi_info["instrument"],
                "duration_sec": wav_dur or midi_info["duration_sec"],
                "midi_duration_sec": midi_info["duration_sec"],
                "updated_iso": dt.isoformat(timespec="seconds"),
                "updated_label": dt.strftime("%b %d, %H:%M"),
            }
        )
    return items


async def index(_: Request) -> HTMLResponse:
    if not INDEX_HTML.exists():
        return HTMLResponse("<h1>web/index.html not found</h1>", status_code=404)
    return HTMLResponse(INDEX_HTML.read_text(encoding="utf-8"))


async def api_state(_: Request) -> JSONResponse:
    audit = _read_json(AUDIT_JSON)
    prep = _read_json(CONFIG_JSON)
    history = _read_json(HISTORY_JSON)
    compositions = _list_compositions()

    return JSONResponse(
        {
            "model_ready": BEST_MODEL_PATH.exists(),
            "data_ready": OUTPUT_NPZ.exists(),
            "curves_url": "/api/curves" if CURVES_PNG.exists() else None,
            "instruments": INSTRUMENTS,
            "audit": audit,
            "preprocessing": prep,
            "training": history,
            "compositions": compositions,
            "summary": {
                "generated_count": len(compositions),
                "total_dataset_files": audit.get("total_files", 1276),
                "valid_dataset_files": audit.get("valid_files", 1276),
                "composers": audit.get("composers", 60),
                "total_hours": audit.get("total_hours", 198.7),
                "best_val_loss": history.get("best_val_loss"),
                "best_val_pitch_acc": history.get("best_val_pitch_accuracy"),
                "best_epoch": history.get("best_epoch"),
                "epochs_completed": history.get("epochs_completed"),
                "train_samples": history.get("train_samples"),
                "val_samples": history.get("val_samples"),
                "seq_length": prep.get("seq_length", 40),
                "total_generated_duration_sec": round(sum(c["duration_sec"] for c in compositions), 2),
                "total_generated_notes": sum(c["note_count"] for c in compositions),
            },
        }
    )


async def api_generate(request: Request) -> JSONResponse:
    if not BEST_MODEL_PATH.exists() or not OUTPUT_NPZ.exists():
        return JSONResponse(
            {"error": "Trained model or processed dataset is missing. Run preprocessing & training first."},
            status_code=503,
        )

    try:
        payload = await request.json()
    except Exception:
        payload = {}

    num_notes = int(max(20, min(400, int(payload.get("num_notes", 120)))))
    temperature = float(max(0.3, min(1.8, float(payload.get("temperature", 1.0)))))
    instrument = str(payload.get("instrument") or "Acoustic Grand Piano")
    if instrument not in INSTRUMENTS:
        instrument = "Acoustic Grand Piano"

    raw_seed_idx = payload.get("seed_index")
    seed_index = None if raw_seed_idx in (None, "", -1, "-1") else int(raw_seed_idx)

    raw_rand_seed = payload.get("random_seed")
    random_seed = None if raw_rand_seed in (None, "") else int(raw_rand_seed)

    title_raw = str(payload.get("title") or "").strip()
    if title_raw:
        stem = _sanitize_stem(title_raw)
        if (GENERATED_DIR / f"{stem}.mid").exists():
            stem = f"{stem}_{datetime.now().strftime('%H%M%S')}"
    else:
        stem = f"ai_composition_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

    try:
        with _gen_lock:
            model = _get_model()
            events, meta = generate_sequence(
                model=model,
                npz_path=OUTPUT_NPZ,
                num_notes=num_notes,
                temperature=temperature,
                seed_index=seed_index,
                random_seed=random_seed,
            )
            export_info = export_and_validate(
                events=events,
                filename=stem,
                output_dir=GENERATED_DIR,
                instrument_name=instrument,
                render_audio=True,
            )
    except Exception as exc:
        return JSONResponse({"error": f"Generation failed: {exc}"}, status_code=500)

    midi_path = Path(export_info["midi_path"])
    midi_details = _inspect_midi_notes(midi_path, max_notes=400)
    compositions = _list_compositions()
    created = next((c for c in compositions if c["stem"] == midi_path.stem), None)

    return JSONResponse(
        {
            "ok": True,
            "composition": created,
            "meta": meta,
            "validation": export_info.get("validation", {}),
            "audio_backend": export_info.get("audio_backend"),
            "events": midi_details["events"],
            "compositions": compositions,
        }
    )


async def api_composition_detail(request: Request) -> JSONResponse:
    stem = request.path_params["stem"]
    mf = _resolve_generated_file(f"{stem}.mid")
    if mf is None:
        return JSONResponse({"error": "Composition not found"}, status_code=404)
    wf = mf.with_suffix(".wav")
    details = _inspect_midi_notes(mf, max_notes=500)
    return JSONResponse(
        {
            "stem": mf.stem,
            "name": mf.stem.replace("_", " ").title(),
            "midi_url": f"/api/files/{mf.name}",
            "wav_url": f"/api/files/{wf.name}" if wf.exists() else None,
            "details": details,
        }
    )


async def api_delete_composition(request: Request) -> JSONResponse:
    stem = request.path_params["stem"]
    mf = _resolve_generated_file(f"{stem}.mid")
    if mf is None:
        return JSONResponse({"error": "Composition not found"}, status_code=404)
    mf.unlink(missing_ok=True)
    mf.with_suffix(".wav").unlink(missing_ok=True)
    return JSONResponse({"ok": True, "compositions": _list_compositions()})


async def api_duplicate_composition(request: Request) -> JSONResponse:
    stem = request.path_params["stem"]
    mf = _resolve_generated_file(f"{stem}.mid")
    if mf is None:
        return JSONResponse({"error": "Composition not found"}, status_code=404)
    new_stem = _sanitize_stem(f"{stem}_copy_{datetime.now().strftime('%H%M%S')}")
    shutil.copy2(mf, GENERATED_DIR / f"{new_stem}.mid")
    wf = mf.with_suffix(".wav")
    if wf.exists():
        shutil.copy2(wf, GENERATED_DIR / f"{new_stem}.wav")
    return JSONResponse({"ok": True, "new_stem": new_stem, "compositions": _list_compositions()})


async def api_rename_composition(request: Request) -> JSONResponse:
    stem = request.path_params["stem"]
    mf = _resolve_generated_file(f"{stem}.mid")
    if mf is None:
        return JSONResponse({"error": "Composition not found"}, status_code=404)
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)
    new_stem = _sanitize_stem(str(payload.get("new_name") or ""))
    new_mid = GENERATED_DIR / f"{new_stem}.mid"
    if new_mid.exists():
        return JSONResponse({"error": f"A composition named '{new_stem}' already exists."}, status_code=409)
    mf.rename(new_mid)
    wf = mf.with_suffix(".wav")
    if wf.exists():
        wf.rename(GENERATED_DIR / f"{new_stem}.wav")
    return JSONResponse({"ok": True, "new_stem": new_stem, "compositions": _list_compositions()})


async def api_file(request: Request):
    filename = request.path_params["filename"]
    target = _resolve_generated_file(filename)
    if target is None:
        return JSONResponse({"error": "File not found"}, status_code=404)
    ext = target.suffix.lower()
    if ext == ".mid":
        return FileResponse(target, media_type="audio/midi", filename=target.name)
    if ext == ".wav":
        return FileResponse(target, media_type="audio/wav")
    if ext == ".png":
        return FileResponse(target, media_type="image/png")
    return JSONResponse({"error": "Unsupported file type"}, status_code=403)


async def api_curves(_: Request):
    if not CURVES_PNG.exists():
        return JSONResponse({"error": "Training curves not found"}, status_code=404)
    return FileResponse(CURVES_PNG, media_type="image/png")


routes = [
    Route("/", index, methods=["GET"]),
    Route("/api/state", api_state, methods=["GET"]),
    Route("/api/generate", api_generate, methods=["POST"]),
    Route("/api/compositions/{stem}", api_composition_detail, methods=["GET"]),
    Route("/api/compositions/{stem}", api_delete_composition, methods=["DELETE"]),
    Route("/api/compositions/{stem}/duplicate", api_duplicate_composition, methods=["POST"]),
    Route("/api/compositions/{stem}/rename", api_rename_composition, methods=["POST"]),
    Route("/api/files/{filename}", api_file, methods=["GET"]),
    Route("/api/curves", api_curves, methods=["GET"]),
]

app = Starlette(debug=False, routes=routes)


if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8501"))
    print(f"MusicStudio AI Music Generator running at http://{host}:{port}")
    uvicorn.run(app, host=host, port=port, log_level="info")
