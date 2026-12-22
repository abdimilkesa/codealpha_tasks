
from __future__ import annotations

import json
import os
import re
import shutil
import asyncio
import hashlib
import math
import random
import struct
import wave
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.routing import Route


# ---------------------------------------------------------
# Configuration
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = PROJECT_ROOT / "frontend"
INDEX_HTML = WEB_DIR / "index.html"

GENERATED_DIR = PROJECT_ROOT / "generated_music"
GENERATED_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(PROJECT_ROOT / ".env")

REPLICATE_API_TOKEN = os.getenv("REPLICATE_API_TOKEN", "").strip()

REPLICATE_API_URL = "https://api.replicate.com/v1/predictions"

MUSICGEN_VERSION = (
    "671ac645ce5e552cc63a54a2bbff63fcf798043055d2dac5fc9e36a837eedcfb"
)

SAFE_STEM_RE = re.compile(r"[^a-zA-Z0-9_-]+")

MUSIC_STYLES = {
    "cinematic": {
        "label": "Cinematic",
        "bpm": 72,
        "scale": [1.0, 1.12246, 1.25992, 1.33484, 1.49831, 1.68179, 1.88775],
        "chords": [1.0, 1.12246, 0.74915, 0.8909],
        "pad": 0.18,
        "melody": 0.16,
        "pulse": 0.55,
    },
    "lo-fi": {
        "label": "Lo-fi Hip-Hop",
        "bpm": 82,
        "scale": [1.0, 1.05946, 1.18921, 1.33484, 1.49831, 1.5874, 1.7818],
        "chords": [1.0, 0.8909, 0.74915, 0.7937],
        "pad": 0.12,
        "melody": 0.10,
        "pulse": 0.22,
    },
    "afrobeat": {
        "label": "Afrobeat",
        "bpm": 112,
        "scale": [1.0, 1.12246, 1.25992, 1.49831, 1.68179, 1.88775, 2.0],
        "chords": [1.0, 1.12246, 1.25992, 0.8909],
        "pad": 0.08,
        "melody": 0.19,
        "pulse": 0.34,
    },
    "ambient": {
        "label": "Ambient",
        "bpm": 58,
        "scale": [1.0, 1.05946, 1.12246, 1.25992, 1.33484, 1.49831, 1.68179],
        "chords": [1.0, 0.8909, 0.7937, 0.74915],
        "pad": 0.24,
        "melody": 0.07,
        "pulse": 0.12,
    },
    "acoustic": {
        "label": "Acoustic Folk",
        "bpm": 96,
        "scale": [1.0, 1.12246, 1.25992, 1.33484, 1.49831, 1.68179, 1.88775],
        "chords": [1.0, 1.25992, 0.8909, 0.7937],
        "pad": 0.07,
        "melody": 0.24,
        "pulse": 0.45,
    },
    "electronic": {
        "label": "Electronic",
        "bpm": 128,
        "scale": [1.0, 1.12246, 1.25992, 1.49831, 1.68179, 2.0, 2.2449],
        "chords": [1.0, 1.12246, 1.25992, 1.49831],
        "pad": 0.10,
        "melody": 0.18,
        "pulse": 0.42,
    },
}


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------

def sanitize_stem(value: str) -> str:
    value = SAFE_STEM_RE.sub("_", value.strip())
    return value.strip("_")[:70] or "composition"


def read_metadata(stem: str) -> dict:
    path = GENERATED_DIR / f"{stem}.json"

    if not path.exists():
        return {}

    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_metadata(stem: str, data: dict) -> None:
    path = GENERATED_DIR / f"{stem}.json"
    path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


def create_local_composition(
    prompt: str,
    title: str,
    duration: int,
    stem: str,
    style: str
) -> tuple[dict, str]:
    sample_rate = 22050
    frame_count = duration * sample_rate
    seed = int.from_bytes(
        hashlib.sha256(f"{style}:{prompt}".encode("utf-8")).digest()[:8],
        "big"
    )
    rng = random.Random(seed)
    root = rng.choice([130.81, 146.83, 164.81, 174.61])
    style_config = MUSIC_STYLES[style]
    scale = style_config["scale"]
    chord_roots = style_config["chords"]
    beat_duration = 60 / style_config["bpm"]
    audio_path = GENERATED_DIR / f"{stem}.wav"

    with wave.open(str(audio_path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)

        frames = bytearray()
        for frame in range(frame_count):
            time = frame / sample_rate
            beat = time % beat_duration
            chord_index = int(time / (beat_duration * 4)) % len(chord_roots)
            chord_root = root * chord_roots[chord_index]
            note_index = int(time / beat_duration) % len(scale)
            melody = root * scale[note_index] * 2
            envelope = math.exp(-beat * (3.0 / style_config["pulse"]))
            tone = (
                math.sin(2 * math.pi * chord_root * time)
                * style_config["pad"]
                + math.sin(2 * math.pi * chord_root * 1.5 * time)
                * style_config["pad"] * 0.5
                + math.sin(2 * math.pi * melody * time)
                * envelope * style_config["melody"]
                + math.sin(2 * math.pi * melody * 2 * time)
                * envelope * style_config["melody"] * 0.35
            )
            fade = min(1.0, time / 0.35, (duration - time) / 0.35)
            sample = max(-1.0, min(1.0, tone * fade))
            frames.extend(struct.pack("<h", int(sample * 32767)))

        wav_file.writeframes(frames)

    metadata = {
        "title": title or stem,
        "prompt": prompt,
        "style": style,
        "duration": duration,
        "source": "MusicStudio Local",
        "style": style,
        "created_at": datetime.now().isoformat()
    }
    write_metadata(stem, metadata)

    composition = {
        "id": stem,
        "stem": stem,
        "name": metadata["title"],
        "source": "MusicStudio Local",
        "format": "wav",
        "audio_url": f"/api/files/{audio_path.name}",
        "mp3_url": None,
        "wav_url": f"/api/files/{audio_path.name}",
        "midi_url": None,
        "duration_sec": duration,
        "note_count": 0
    }
    return composition, "Created a local MusicStudio track."


def list_compositions() -> list[dict]:
    compositions = []

    # New MusicGen MP3 files
    for audio_path in GENERATED_DIR.glob("*.mp3"):
        stem = audio_path.stem
        metadata = read_metadata(stem)

        compositions.append({
            "id": stem,
            "stem": stem,
            "name": metadata.get("title", stem),
            "prompt": metadata.get("prompt", ""),
            "source": "MusicGen",
            "format": "mp3",
            "audio_url": f"/api/files/{audio_path.name}",
            "mp3_url": f"/api/files/{audio_path.name}",
            "wav_url": None,
            "midi_url": None,
            "duration_sec": metadata.get("duration", 0),
            "note_count": 0,
            "created_at": metadata.get("created_at", "")
        })

    # Existing MIDI compositions and their WAV previews
    for midi_path in GENERATED_DIR.glob("*.mid"):
        stem = midi_path.stem
        wav_path = GENERATED_DIR / f"{stem}.wav"

        compositions.append({
            "id": stem,
            "stem": stem,
            "name": stem,
            "source": "Existing MIDI",
            "format": "mid",
            "audio_url": (
                f"/api/files/{wav_path.name}"
                if wav_path.exists() else None
            ),
            "wav_url": (
                f"/api/files/{wav_path.name}"
                if wav_path.exists() else None
            ),
            "midi_url": f"/api/files/{midi_path.name}",
            "wav_filename": wav_path.name if wav_path.exists() else None,
            "duration_sec": 0,
            "note_count": 0
        })

    # Local prompt-generated WAV compositions
    for wav_path in GENERATED_DIR.glob("*.wav"):
        stem = wav_path.stem
        if any(item["stem"] == stem for item in compositions):
            continue
        metadata = read_metadata(stem)
        compositions.append({
            "id": stem,
            "stem": stem,
            "name": metadata.get("title", stem),
            "source": metadata.get("source", "MusicStudio Local"),
            "format": "wav",
            "audio_url": f"/api/files/{wav_path.name}",
            "mp3_url": None,
            "wav_url": f"/api/files/{wav_path.name}",
            "midi_url": None,
            "duration_sec": metadata.get("duration", 0),
            "note_count": 0,
            "created_at": metadata.get("created_at", "")
        })

    return sorted(
        compositions,
        key=lambda item: item.get("created_at", ""),
        reverse=True
    )


# ---------------------------------------------------------
# Dashboard state
# ---------------------------------------------------------

async def api_state(request: Request):
    configured = bool(REPLICATE_API_TOKEN)

    compositions = list_compositions()

    return JSONResponse({
        "model_ready": configured,
        "api_ready": configured,
        "data_ready": True,
        "model_name": "Meta MusicGen",
        "instruments": [],
        "compositions": compositions,
        "summary": {
            "generated_count": len(compositions),
            "total_generated_notes": 0,
            "total_generated_duration_sec": sum(
                c.get("duration_sec", 0) or 0
                for c in compositions
            )
        },
        "audit": {},
        "preprocessing": {},
        "training": {}
    })


# ---------------------------------------------------------
# MusicGen generation
# ---------------------------------------------------------

async def api_generate(request: Request):
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON request."}, status_code=400)

    prompt = str(payload.get("prompt", "")).strip()
    title = str(payload.get("title", "")).strip()
    style = str(payload.get("style", "cinematic")).strip().lower()
    if style not in MUSIC_STYLES:
        style = "cinematic"

    try:
        duration = int(payload.get("duration", 8))
    except (ValueError, TypeError):
        duration = 8

    if not prompt:
        return JSONResponse({
            "error": "Please enter a description of the music you want to generate."
        }, status_code=400)

    if not 3 <= duration <= 30:
        return JSONResponse({
            "error": "Music duration must be between 3 and 30 seconds."
        }, status_code=400)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    stem = sanitize_stem(
        f"{title}_{timestamp}" if title else f"musicstudio_{timestamp}"
    )

    if not REPLICATE_API_TOKEN:
        composition, message = create_local_composition(
            prompt,
            title,
            duration,
            stem,
            style
        )
        return JSONResponse({
            "success": True,
            "message": message,
            "fallback": True,
            "composition": composition,
            "meta": {
                "prompt": prompt,
                "duration": duration,
                "style": style
            },
            "compositions": list_compositions(),
            "events": []
        })

    headers = {
        "Authorization": f"Bearer {REPLICATE_API_TOKEN}",
        "Content-Type": "application/json",
        "Prefer": "wait=60"
    }

    body = {
        "version": MUSICGEN_VERSION,
        "input": {
            "prompt": f"{MUSIC_STYLES[style]['label']} style: {prompt}",
            "duration": duration,
            "model_version": "stereo-large",
            "output_format": "mp3",
            "temperature": 1,
            "top_k": 250,
            "top_p": 0,
            "classifier_free_guidance": 3,
            "continuation": False,
            "multi_band_diffusion": False,
            "normalization_strategy": "peak"
        }
    }

    try:
        async with httpx.AsyncClient(timeout=90) as client:

            response = None
            for attempt in range(4):
                response = await client.post(
                    REPLICATE_API_URL,
                    headers=headers,
                    json=body
                )

                if response.status_code != 429:
                    break

                retry_after = 3
                with suppress(Exception):
                    retry_data = response.json()
                    retry_after = max(
                        1,
                        int(retry_data.get("retry_after", retry_after))
                    )

                if attempt == 3:
                    break

                await asyncio.sleep(retry_after)

            if response.status_code not in (200, 201, 202):
                if response.status_code in (402, 429):
                    composition, message = create_local_composition(
                        prompt,
                        title,
                        duration,
                        stem,
                        style
                    )
                    return JSONResponse({
                        "success": True,
                        "message": message,
                        "fallback": True,
                        "composition": composition,
                        "meta": {
                            "prompt": prompt,
                            "duration": duration,
                            "style": style
                        },
                        "compositions": list_compositions(),
                        "events": []
                    })

                return JSONResponse({
                    "error": f"Replicate request failed: {response.text[:1000]}"
                }, status_code=502)

            prediction = response.json()

            # Poll if generation has not finished yet.
            poll_url = prediction.get("urls", {}).get("get")

            for _ in range(150):
                status = prediction.get("status")

                if status == "succeeded":
                    break

                if status in ("failed", "canceled"):
                    return JSONResponse({
                        "error": prediction.get(
                            "error",
                            "MusicGen generation failed."
                        )
                    }, status_code=502)

                if not poll_url:
                    return JSONResponse({
                        "error": "Replicate did not provide a prediction status URL."
                    }, status_code=502)

                await asyncio.sleep(2)

                poll_response = await client.get(
                    poll_url,
                    headers={
                        "Authorization": f"Bearer {REPLICATE_API_TOKEN}"
                    }
                )

                if poll_response.status_code != 200:
                    return JSONResponse({
                        "error": "Unable to check MusicGen generation status."
                    }, status_code=502)

                prediction = poll_response.json()

            else:
                return JSONResponse({
                    "error": "Music generation timed out. Please try again."
                }, status_code=504)

            output = prediction.get("output")

            if isinstance(output, list):
                audio_url = output[0] if output else None
            elif isinstance(output, str):
                audio_url = output
            elif isinstance(output, dict):
                audio_url = output.get("url")
            else:
                audio_url = None

            if not audio_url or not str(audio_url).startswith("https://"):
                return JSONResponse({
                    "error": "MusicGen did not return a valid audio file."
                }, status_code=502)

            # Download generated audio into the project.
            audio_response = await client.get(
                audio_url,
                follow_redirects=True
            )
            audio_response.raise_for_status()

            audio_path = GENERATED_DIR / f"{stem}.mp3"
            audio_path.write_bytes(audio_response.content)

        metadata = {
            "title": title or stem,
            "prompt": prompt,
            "duration": duration,
            "source": "Meta MusicGen",
            "created_at": datetime.now().isoformat()
        }

        write_metadata(stem, metadata)

        composition = {
            "id": stem,
            "stem": stem,
            "name": metadata["title"],
            "source": "MusicGen",
            "format": "mp3",
            "audio_url": f"/api/files/{audio_path.name}",
            "mp3_url": f"/api/files/{audio_path.name}",
            "wav_url": None,
            "midi_url": None,
            "duration_sec": duration,
            "note_count": 0
        }

        return JSONResponse({
            "success": True,
            "message": "Music generated successfully.",
            "composition": composition,
            "meta": {
                "prompt": prompt,
                "duration": duration
            },
            "compositions": list_compositions(),
            "events": []
        })

    except httpx.TimeoutException:
        return JSONResponse({
            "error": "The Replicate request timed out. Please try again."
        }, status_code=504)

    except Exception as exc:
        return JSONResponse({
            "error": f"Music generation error: {str(exc)}"
        }, status_code=500)


# ---------------------------------------------------------
# Composition details
# ---------------------------------------------------------

async def api_composition_detail(request: Request):
    stem = sanitize_stem(request.path_params["stem"])

    mp3_path = GENERATED_DIR / f"{stem}.mp3"
    midi_path = GENERATED_DIR / f"{stem}.mid"
    wav_path = GENERATED_DIR / f"{stem}.wav"

    if not any(p.exists() for p in (mp3_path, midi_path)):
        return JSONResponse(
            {"error": "Composition not found."},
            status_code=404
        )

    metadata = read_metadata(stem)

    audio_url = None
    if mp3_path.exists():
        audio_url = f"/api/files/{mp3_path.name}"
    elif wav_path.exists():
        audio_url = f"/api/files/{wav_path.name}"

    composition = {
        "id": stem,
        "stem": stem,
        "name": metadata.get("title", stem),
        "source": metadata.get("source", "Existing composition"),
        "audio_url": audio_url,
        "mp3_url": (
            f"/api/files/{mp3_path.name}"
            if mp3_path.exists() else None
        ),
        "wav_url": (
            f"/api/files/{wav_path.name}"
            if wav_path.exists() else None
        ),
        "midi_url": (
            f"/api/files/{midi_path.name}"
            if midi_path.exists() else None
        ),
        "duration_sec": metadata.get("duration", 0)
    }

    return JSONResponse({
        "composition": composition,
        "details": {
            "events": [],
            "note_count": 0,
            "duration_sec": composition["duration_sec"]
        }
    })


# ---------------------------------------------------------
# Rename, duplicate and delete
# ---------------------------------------------------------

async def api_delete_composition(request: Request):
    stem = sanitize_stem(request.path_params["stem"])
    deleted = False

    for extension in (".mp3", ".mid", ".wav", ".json"):
        path = GENERATED_DIR / f"{stem}{extension}"

        if path.exists():
            path.unlink()
            deleted = True

    if not deleted:
        return JSONResponse(
            {"error": "Composition not found."},
            status_code=404
        )

    return JSONResponse({
        "success": True,
        "compositions": list_compositions()
    })


async def api_duplicate_composition(request: Request):
    stem = sanitize_stem(request.path_params["stem"])

    existing = [
        GENERATED_DIR / f"{stem}{ext}"
        for ext in (".mp3", ".mid", ".wav")
    ]

    if not any(path.exists() for path in existing):
        return JSONResponse(
            {"error": "Composition not found."},
            status_code=404
        )

    new_stem = sanitize_stem(f"{stem}_copy")
    counter = 1

    while any(
        (GENERATED_DIR / f"{new_stem}{ext}").exists()
        for ext in (".mp3", ".mid", ".wav")
    ):
        counter += 1
        new_stem = sanitize_stem(f"{stem}_copy_{counter}")

    for source in existing:
        if source.exists():
            shutil.copy2(
                source,
                GENERATED_DIR / f"{new_stem}{source.suffix}"
            )

    metadata = read_metadata(stem)
    if metadata:
        metadata["title"] = f"{metadata.get('title', stem)} Copy"
        write_metadata(new_stem, metadata)

    return JSONResponse({
        "success": True,
        "compositions": list_compositions()
    })


async def api_rename_composition(request: Request):
    stem = sanitize_stem(request.path_params["stem"])

    try:
        payload = await request.json()
    except Exception:
        payload = {}

    new_name = str(payload.get("name", "")).strip()

    if not new_name:
        return JSONResponse(
            {"error": "A new title is required."},
            status_code=400
        )

    metadata = read_metadata(stem)

    if not any(
        (GENERATED_DIR / f"{stem}{ext}").exists()
        for ext in (".mp3", ".mid")
    ):
        return JSONResponse(
            {"error": "Composition not found."},
            status_code=404
        )

    metadata["title"] = new_name
    metadata.setdefault("source", "Existing composition")
    write_metadata(stem, metadata)

    return JSONResponse({
        "success": True,
        "compositions": list_compositions()
    })


# ---------------------------------------------------------
# File serving
# ---------------------------------------------------------

async def api_file(request: Request):
    filename = Path(request.path_params["filename"]).name
    path = GENERATED_DIR / filename

    if not path.exists() or not path.is_file():
        return JSONResponse(
            {"error": "File not found."},
            status_code=404
        )

    media_types = {
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".mid": "audio/midi",
        ".midi": "audio/midi",
        ".png": "image/png"
    }

    media_type = media_types.get(path.suffix.lower())

    if not media_type:
        return JSONResponse(
            {"error": "Unsupported file type."},
            status_code=415
        )

    return FileResponse(path, media_type=media_type)


# ---------------------------------------------------------
# Frontend
# ---------------------------------------------------------

async def homepage(request: Request):
    if not INDEX_HTML.exists():
        return HTMLResponse(
            "Frontend index.html not found.",
            status_code=404
        )

    return HTMLResponse(
        INDEX_HTML.read_text(encoding="utf-8")
    )


# ---------------------------------------------------------
# Routes
# ---------------------------------------------------------

routes = [
    Route("/", homepage),
    Route("/api/state", api_state),
    Route("/api/generate", api_generate, methods=["POST"]),
    Route(
        "/api/compositions/{stem:str}",
        api_composition_detail,
        methods=["GET"]
    ),
    Route(
        "/api/compositions/{stem:str}",
        api_delete_composition,
        methods=["DELETE"]
    ),
    Route(
        "/api/compositions/{stem:str}/duplicate",
        api_duplicate_composition,
        methods=["POST"]
    ),
    Route(
        "/api/compositions/{stem:str}/rename",
        api_rename_composition,
        methods=["POST"]
    ),
    Route("/api/files/{filename:str}", api_file),
]

app = Starlette(debug=False, routes=routes)


# ---------------------------------------------------------
# Run server
# ---------------------------------------------------------

if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8501"))

    print("Starting MusicStudio AI with Replicate MusicGen...")
    print(f"Replicate API configured: {bool(REPLICATE_API_TOKEN)}")

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=port
    )
