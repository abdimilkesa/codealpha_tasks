from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import re
import shutil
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

SOUNDZA_API_KEY = os.getenv("SOUNDZA_API_KEY", "").strip()
SOUNDZA_API_BASE = "https://api.soundza.com/v1"
SAFE_STEM_RE = re.compile(r"[^a-zA-Z0-9_-]+")

MUSIC_STYLES = {
    "cinematic": {"label": "Cinematic", "bpm": 72},
    "lo-fi": {"label": "Lo-fi Hip-Hop", "bpm": 82},
    "afrobeat": {"label": "Afrobeat", "bpm": 112},
    "ambient": {"label": "Ambient", "bpm": 58},
    "acoustic": {"label": "Acoustic Folk", "bpm": 96},
    "electronic": {"label": "Electronic", "bpm": 128},
    "ethiopian": {"label": "Ethiopian", "bpm": 104},
    "edm": {"label": "EDM", "bpm": 128},
    "hip-hop": {"label": "Hip-Hop / Trap", "bpm": 92},
    "jazz": {"label": "Jazz", "bpm": 110},
    "rock": {"label": "Rock", "bpm": 120},
    "reggae": {"label": "Reggae", "bpm": 78},
    "pop": {"label": "Pop", "bpm": 110},
    "blues": {"label": "Blues", "bpm": 76},
    "classical": {"label": "Classical", "bpm": 80},
}

MUSIC_STYLE_PROMPTS = {
    "cinematic": "cinematic orchestral score with expressive strings and atmospheric pads",
    "lo-fi": "lo-fi hip-hop with dusty drums, warm chords and mellow bass",
    "afrobeat": "Afrobeat with syncopated grooves, percussion and lively bass",
    "ambient": "ambient soundscape with spacious textures and soft evolving pads",
    "acoustic": "acoustic folk with natural guitar, warm strings and organic percussion",
    "electronic": "electronic music with synth layers, bass and rhythmic programming",
    "ethiopian": "Ethiopian-inspired pentatonic music with krar-like strings, masinko-style melodies and rhythmic percussion",
    "edm": "high-energy EDM with festival synths, deep bass and four-on-the-floor drums",
    "hip-hop": "hip-hop with punchy drums, bass, samples and rhythmic groove",
    "jazz": "jazz with expressive improvisation, swing rhythm, bass and brushed drums",
    "rock": "rock with electric guitars, live drums, bass and energetic riffs",
    "reggae": "reggae with offbeat guitar, warm bass, organ chords and one-drop drums",
    "pop": "polished pop with catchy melodies, drums, bass and layered synths",
    "blues": "blues with soulful guitar, expressive vocals-free melodies, bass and shuffle drums",
    "classical": "classical chamber music with piano, strings, woodwinds and orchestral detail",
}


# ---------------------------------------------------------
# General helpers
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
    (GENERATED_DIR / f"{stem}.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def create_local_composition(
    prompt: str,
    title: str,
    duration: int,
    stem: str,
    style: str,
    drum_mode: str,
    drum_intensity: str,
    drum_style: str,
) -> tuple[dict, str]:
    sample_rate = 22050
    frame_count = duration * sample_rate
    seed = int.from_bytes(
        hashlib.sha256(f"{style}:{prompt}".encode("utf-8")).digest()[:8],
        "big",
    )
    root = (130.81, 146.83, 164.81, 174.61)[seed % 4]
    bpm = MUSIC_STYLES.get(style, MUSIC_STYLES["cinematic"])["bpm"]
    beat_duration = 60 / bpm
    scale = (1.0, 1.12246, 1.25992, 1.33484, 1.49831, 1.68179, 1.88775)
    chord_roots = (1.0, 1.12246, 0.74915, 0.8909)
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
            envelope = math.exp(-beat * 5.5)
            tone = (
                math.sin(2 * math.pi * chord_root * time) * 0.18
                + math.sin(2 * math.pi * chord_root * 1.5 * time) * 0.09
                + math.sin(2 * math.pi * melody * time) * envelope * 0.16
                + math.sin(2 * math.pi * melody * 2 * time) * envelope * 0.056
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
        "drum_mode": drum_mode,
        "drum_intensity": drum_intensity,
        "drum_style": drum_style,
        "created_at": datetime.now().isoformat(),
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
        "note_count": 0,
    }
    return composition, "Created a local MusicStudio track."


def list_compositions() -> list[dict]:
    compositions: list[dict] = []
    stems = {p.stem for p in GENERATED_DIR.glob("*.mp3")}
    stems.update(p.stem for p in GENERATED_DIR.glob("*.wav"))

    for stem in stems:
        metadata = read_metadata(stem)
        mp3_path = GENERATED_DIR / f"{stem}.mp3"
        wav_path = GENERATED_DIR / f"{stem}.wav"
        midi_path = GENERATED_DIR / f"{stem}.mid"
        # Prefer a mixed WAV when one exists; otherwise use the MP3.
        preferred = wav_path if wav_path.exists() else mp3_path
        compositions.append({
            "id": stem, "stem": stem,
            "name": metadata.get("title", stem),
            "prompt": metadata.get("prompt", ""),
            "source": metadata.get("source", "MusicStudio Local"),
            "format": preferred.suffix.lstrip("."),
            "audio_url": f"/api/files/{preferred.name}",
            "mp3_url": f"/api/files/{mp3_path.name}" if mp3_path.exists() else None,
            "wav_url": f"/api/files/{wav_path.name}" if wav_path.exists() else None,
            "midi_url": f"/api/files/{midi_path.name}" if midi_path.exists() else None,
            "duration_sec": metadata.get("duration", 0),
            "note_count": 0,
            "created_at": metadata.get("created_at", ""),
        })

    # Include MIDI-only projects not already represented above.
    for midi_path in GENERATED_DIR.glob("*.mid"):
        if any(item["stem"] == midi_path.stem for item in compositions):
            continue
        wav_path = GENERATED_DIR / f"{midi_path.stem}.wav"
        compositions.append({
            "id": midi_path.stem, "stem": midi_path.stem,
            "name": midi_path.stem, "source": "Existing MIDI", "format": "mid",
            "audio_url": f"/api/files/{wav_path.name}" if wav_path.exists() else None,
            "mp3_url": None,
            "wav_url": f"/api/files/{wav_path.name}" if wav_path.exists() else None,
            "midi_url": f"/api/files/{midi_path.name}",
            "duration_sec": 0, "note_count": 0, "created_at": "",
        })

    return sorted(compositions, key=lambda item: item.get("created_at", ""), reverse=True)


# ---------------------------------------------------------
# Prompt enhancement
# ---------------------------------------------------------

def enhance_music_prompt(
    prompt: str, style: str = "cinematic", drum_mode: str = "automatic",
    drum_intensity: str = "medium", drum_style: str = "automatic"
) -> str:
    text = prompt.lower()
    style_context = MUSIC_STYLE_PROMPTS.get(style, MUSIC_STYLE_PROMPTS["cinematic"])
    base_prompt = f"{prompt}. Music style: {style_context}."
    if drum_mode == "none":
        return f"{base_prompt} No drums or percussion."
    if re.search(r"\b(no drums?|without drums?|no percussion|without percussion|drumless|solo piano|solo guitar|unaccompanied)\b", text):
        return f"{base_prompt} Do not add drums or percussion."

    rhythm_styles = {
        "afrobeat": "syncopated Afrobeat drums, layered African percussion, shakers, lively kick and snare",
        "hiphop": "punchy hip-hop and trap kick, crisp snare, claps, rhythmic hi-hats and deep 808 bass",
        "pop": "polished pop drums, steady kick, crisp snare, claps and rhythmic hi-hats",
        "rock": "energetic live drum kit, powerful kick, acoustic snare, cymbals and tom fills",
        "edm": "electronic dance drums, four-on-the-floor kick, crisp hi-hats, snare and claps",
        "jazz": "swinging jazz ride cymbal, expressive snare and subtle brushed percussion",
        "reggae": "relaxed reggae one-drop drums, offbeat rhythm, steady kick and rimshots",
    }
    if drum_style == "automatic":
        patterns = [
            (r"\b(ethiopian|ethiopia|eskista)\b", "Ethiopian-inspired traditional percussion"),
            (r"\b(afrobeat|afropop|afro pop)\b", rhythm_styles["afrobeat"]),
            (r"\b(hip.?hop|trap|rap)\b", rhythm_styles["hiphop"]),
            (r"\b(rock|metal|punk)\b", rhythm_styles["rock"]),
            (r"\b(jazz|swing|blues)\b", rhythm_styles["jazz"]),
            (r"\b(reggae|dancehall)\b", rhythm_styles["reggae"]),
            (r"\b(edm|electronic|techno|house|dance music)\b", rhythm_styles["edm"]),
            (r"\b(pop|dance.?pop)\b", rhythm_styles["pop"]),
        ]
        percussion = next((desc for pattern, desc in patterns if re.search(pattern, text)),
                         "natural drums and percussion matching the requested genre")
    else:
        percussion = rhythm_styles.get(drum_style, "genre-appropriate drums and percussion")

    intensity = {
        "light": "Light subtle percussion, gentle kick and soft hi-hats.",
        "medium": "Balanced clearly audible kick, snare and complementary percussion.",
        "heavy": "Powerful prominent kick, punchy snares and driving percussion.",
    }.get(drum_intensity, "Balanced clearly audible drums and percussion.")
    return f"{base_prompt} Percussion style: {percussion}. {intensity} Make the drums rhythmically consistent and naturally integrated."


# ---------------------------------------------------------
# Soundza cloud drum generation and mixing
# ---------------------------------------------------------

async def soundza_generate_drum_loop(
    prompt: str, style: str, drum_style: str, intensity: str
) -> tuple[str, str]:
    """Create a Soundza AI loop; return (job_id, audio_url)."""
    if not SOUNDZA_API_KEY:
        raise RuntimeError("SOUNDZA_API_KEY is missing from the .env file.")

    genre = drum_style if drum_style != "automatic" else style
    intensity_text = {
        "light": "soft light percussion", "medium": "balanced punchy percussion",
        "heavy": "powerful heavy percussion",
    }.get(intensity, "balanced percussion")
    description = (
        f"Percussion-only {genre} drum groove, {intensity_text}; "
        "kick, snare, hi-hats and genre-matching shakers; no vocals, no melody, no chords"
    )[:200]
    bpm = MUSIC_STYLES.get(style, MUSIC_STYLES["cinematic"])["bpm"]
    headers = {"Authorization": f"Bearer {SOUNDZA_API_KEY}", "Content-Type": "application/json"}

    async with httpx.AsyncClient(timeout=180.0) as client:
        response = await client.post(
            f"{SOUNDZA_API_BASE}/music", headers=headers,
            json={"description": description, "model": "stable", "looping": True,
                  "bpm": bpm, "mood": "rhythmic, percussive", "use_case": "app"},
        )
        if response.status_code not in (200, 202):
            raise RuntimeError(f"Soundza music request failed ({response.status_code}): {response.text[:700]}")
        result = response.json()
        job_id = result.get("id")
        poll_url = result.get("poll_url") or (f"{SOUNDZA_API_BASE}/music/{job_id}" if job_id else None)

        if result.get("status") != "succeeded":
            if not poll_url:
                raise RuntimeError(f"Soundza did not return a job ID or poll URL: {result}")
            for _ in range(90):
                await asyncio.sleep(max(3, int(result.get("poll_after_seconds", 4) or 4)))
                poll_response = await client.get(
                    poll_url, headers={"Authorization": f"Bearer {SOUNDZA_API_KEY}"}
                )
                poll_response.raise_for_status()
                result = poll_response.json()
                if result.get("status") == "succeeded":
                    break
                if result.get("status") == "failed":
                    raise RuntimeError(f"Soundza drum generation failed: {result.get('error')}")
            else:
                raise RuntimeError("Soundza drum generation timed out.")

        job_id = result.get("id") or job_id
        audio_url = result.get("url")
        if not job_id:
            raise RuntimeError("Soundza did not return the generated music job ID.")
        if not audio_url:
            audio_url = result.get("files", {}).get("wav", {}).get("url")
        if not audio_url:
            raise RuntimeError("Soundza completed the job but returned no audio URL.")
        return job_id, audio_url


async def soundza_upload_main_track(audio_path: Path) -> str:
    """Upload the user's own MP3 privately for use by Soundza /mix."""
    if not SOUNDZA_API_KEY:
        raise RuntimeError("SOUNDZA_API_KEY is missing from the .env file.")
    audio_bytes = audio_path.read_bytes()
    headers = {"Authorization": f"Bearer {SOUNDZA_API_KEY}", "Content-Type": "application/json"}

    async with httpx.AsyncClient(timeout=180.0) as client:
        response = await client.post(
            f"{SOUNDZA_API_BASE}/process/uploads", headers=headers,
            json={"file_name": audio_path.name, "content_type": "audio/mpeg",
                  "size_bytes": len(audio_bytes)},
        )
        if response.status_code != 200:
            raise RuntimeError(f"Soundza upload setup failed ({response.status_code}): {response.text[:700]}")
        upload_info = response.json()
        upload_url = upload_info.get("upload_url")
        file_id = upload_info.get("file_id")
        upload_headers = upload_info.get("headers", {})
        if not upload_url or not file_id:
            raise RuntimeError(f"Soundza returned incomplete upload information: {upload_info}")

        put_response = await client.put(upload_url, content=audio_bytes, headers=upload_headers)
        if put_response.status_code not in (200, 201, 204):
            raise RuntimeError(f"Soundza file upload failed ({put_response.status_code}): {put_response.text[:500]}")
    return file_id


async def soundza_mix_music_and_drums(
    main_file_id: str, drum_job_id: str, duration: int, intensity: str
) -> bytes:
    gain = {"light": -9, "medium": -5, "heavy": -1}.get(intensity, -5)
    headers = {"Authorization": f"Bearer {SOUNDZA_API_KEY}", "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=240.0) as client:
        response = await client.post(
            f"{SOUNDZA_API_BASE}/mix", headers=headers,
            json={"sounds": [
                {"sound": main_file_id, "gain_db": 0, "length_ms": duration * 1000},
                {"sound": drum_job_id, "gain_db": gain, "length_ms": duration * 1000},
            ],
            "chain": [{"device": "normalize", "settings": {"target_lufs": -14}}]},
        )
        if response.status_code != 200:
            raise RuntimeError(f"Soundza mixing failed ({response.status_code}): {response.text[:900]}")
        result = response.json()
        mixed_url = result.get("file", {}).get("url")
        if not mixed_url:
            raise RuntimeError(f"Soundza returned no mixed audio URL: {result}")
        download = await client.get(mixed_url, follow_redirects=True)
        download.raise_for_status()
        return download.content


# ---------------------------------------------------------
# Dashboard state
# ---------------------------------------------------------

async def api_state(request: Request):
    compositions = list_compositions()
    return JSONResponse({
        "model_ready": True,
        "api_ready": True,
        "soundza_ready": bool(SOUNDZA_API_KEY),
        "data_ready": True,
        "model_name": "MusicStudio Local Synthesizer",
        "instruments": [], "compositions": compositions,
        "summary": {
            "generated_count": len(compositions), "total_generated_notes": 0,
            "total_generated_duration_sec": sum(c.get("duration_sec", 0) or 0 for c in compositions),
        },
        "audit": {}, "preprocessing": {}, "training": {},
    })


# ---------------------------------------------------------
# Generate music
# ---------------------------------------------------------

async def api_generate(request: Request):
    try:
        payload = await request.json()
        if not isinstance(payload, dict):
            return JSONResponse({"error": "Invalid request data."}, status_code=400)
    except Exception:
        return JSONResponse({"error": "Invalid JSON request."}, status_code=400)

    prompt = str(payload.get("prompt", "")).strip()
    title = str(payload.get("title", "")).strip()
    style = str(payload.get("style", "cinematic")).strip().lower()
    if style not in MUSIC_STYLES:
        style = "cinematic"

    drum_mode = str(payload.get("drum_mode", "automatic")).strip().lower()
    drum_intensity = str(payload.get("drum_intensity", "medium")).strip().lower()
    drum_style = str(payload.get("drum_style", "automatic")).strip().lower()
    if drum_mode not in {"automatic", "ai", "library", "both", "none"}:
        drum_mode = "automatic"
    if drum_intensity not in {"light", "medium", "heavy"}:
        drum_intensity = "medium"
    if drum_style not in {"automatic", "afrobeat", "hiphop", "pop", "rock", "edm", "jazz", "reggae"}:
        drum_style = "automatic"

    try:
        duration = int(payload.get("duration", 8))
    except (ValueError, TypeError):
        duration = 8

    if not prompt:
        return JSONResponse({"error": "Please enter a description of the music you want to generate."}, status_code=400)
    if not 3 <= duration <= 30:
        return JSONResponse({"error": "Music duration must be between 3 and 30 seconds."}, status_code=400)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    stem = sanitize_stem(f"{title}_{timestamp}" if title else f"musicstudio_{timestamp}")
    generation_settings = {
        "prompt": prompt, "style": style, "duration": duration,
        "drum_mode": drum_mode, "drum_intensity": drum_intensity, "drum_style": drum_style,
    }

    try:
        composition, message = create_local_composition(
            prompt, title, duration, stem, style,
            drum_mode, drum_intensity, drum_style,
        )
        return JSONResponse({
            "success": True,
            "message": message,
            "composition": composition, "meta": generation_settings,
            "compositions": list_compositions(), "events": [],
        })

    except Exception as exc:
        return JSONResponse({"error": f"Music generation error: {str(exc)}"}, status_code=500)


# ---------------------------------------------------------
# Composition details and management
# ---------------------------------------------------------

async def api_composition_detail(request: Request):
    stem = sanitize_stem(request.path_params["stem"])
    mp3_path = GENERATED_DIR / f"{stem}.mp3"
    midi_path = GENERATED_DIR / f"{stem}.mid"
    wav_path = GENERATED_DIR / f"{stem}.wav"
    if not any(path.exists() for path in (mp3_path, midi_path, wav_path)):
        return JSONResponse({"error": "Composition not found."}, status_code=404)
    metadata = read_metadata(stem)
    preferred = wav_path if wav_path.exists() else mp3_path
    composition = {
        "id": stem, "stem": stem, "name": metadata.get("title", stem),
        "source": metadata.get("source", "Existing composition"),
        "audio_url": f"/api/files/{preferred.name}" if preferred.exists() else None,
        "mp3_url": f"/api/files/{mp3_path.name}" if mp3_path.exists() else None,
        "wav_url": f"/api/files/{wav_path.name}" if wav_path.exists() else None,
        "midi_url": f"/api/files/{midi_path.name}" if midi_path.exists() else None,
        "duration_sec": metadata.get("duration", 0),
    }
    return JSONResponse({"composition": composition, "details": {
        "events": [], "note_count": 0, "duration_sec": composition["duration_sec"]
    }})


async def api_delete_composition(request: Request):
    stem = sanitize_stem(request.path_params["stem"])
    deleted = False
    for extension in (".mp3", ".mid", ".wav", ".json"):
        path = GENERATED_DIR / f"{stem}{extension}"
        if path.exists():
            path.unlink()
            deleted = True
    if not deleted:
        return JSONResponse({"error": "Composition not found."}, status_code=404)
    return JSONResponse({"success": True, "compositions": list_compositions()})


async def api_duplicate_composition(request: Request):
    stem = sanitize_stem(request.path_params["stem"])
    existing = [GENERATED_DIR / f"{stem}{ext}" for ext in (".mp3", ".mid", ".wav")]
    if not any(path.exists() for path in existing):
        return JSONResponse({"error": "Composition not found."}, status_code=404)
    new_stem = sanitize_stem(f"{stem}_copy")
    counter = 1
    while any((GENERATED_DIR / f"{new_stem}{ext}").exists() for ext in (".mp3", ".mid", ".wav")):
        counter += 1
        new_stem = sanitize_stem(f"{stem}_copy_{counter}")
    for source in existing:
        if source.exists():
            shutil.copy2(source, GENERATED_DIR / f"{new_stem}{source.suffix}")
    metadata = read_metadata(stem)
    if metadata:
        metadata["title"] = f"{metadata.get('title', stem)} Copy"
        write_metadata(new_stem, metadata)
    return JSONResponse({"success": True, "compositions": list_compositions()})


async def api_rename_composition(request: Request):
    stem = sanitize_stem(request.path_params["stem"])
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    new_name = str(payload.get("name", "")).strip()
    if not new_name:
        return JSONResponse({"error": "A new title is required."}, status_code=400)
    if not any((GENERATED_DIR / f"{stem}{ext}").exists() for ext in (".mp3", ".mid", ".wav")):
        return JSONResponse({"error": "Composition not found."}, status_code=404)
    metadata = read_metadata(stem)
    metadata["title"] = new_name
    metadata.setdefault("source", "Existing composition")
    write_metadata(stem, metadata)
    return JSONResponse({"success": True, "compositions": list_compositions()})


# ---------------------------------------------------------
# File serving and frontend
# ---------------------------------------------------------

async def api_file(request: Request):
    filename = Path(request.path_params["filename"]).name
    path = GENERATED_DIR / filename
    if not path.exists() or not path.is_file():
        return JSONResponse({"error": "File not found."}, status_code=404)
    media_types = {
        ".mp3": "audio/mpeg", ".wav": "audio/wav",
        ".mid": "audio/midi", ".midi": "audio/midi", ".png": "image/png",
    }
    media_type = media_types.get(path.suffix.lower())
    if not media_type:
        return JSONResponse({"error": "Unsupported file type."}, status_code=415)
    return FileResponse(path, media_type=media_type)


async def homepage(request: Request):
    if not INDEX_HTML.exists():
        return HTMLResponse("Frontend index.html not found.", status_code=404)
    return HTMLResponse(INDEX_HTML.read_text(encoding="utf-8"))


# ---------------------------------------------------------
# Routes and application
# ---------------------------------------------------------

routes = [
    Route("/", homepage),
    Route("/api/state", api_state),
    Route("/api/generate", api_generate, methods=["POST"]),
    Route("/api/compositions/{stem:str}", api_composition_detail, methods=["GET"]),
    Route("/api/compositions/{stem:str}", api_delete_composition, methods=["DELETE"]),
    Route("/api/compositions/{stem:str}/duplicate", api_duplicate_composition, methods=["POST"]),
    Route("/api/compositions/{stem:str}/rename", api_rename_composition, methods=["POST"]),
    Route("/api/files/{filename:str}", api_file),
]

app = Starlette(debug=False, routes=routes)


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("PORT", "8501"))
    print("Starting MusicStudio with the local synthesizer...")
    print(f"Soundza API configured: {bool(SOUNDZA_API_KEY)}")
    uvicorn.run(app, host="127.0.0.1", port=port)
