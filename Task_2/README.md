# 🎵 MusicStudio — AI Music Generator

<div align="center">

**Create original music from a simple text description.**

[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Starlette](https://img.shields.io/badge/Starlette-Web%20Server-8A2BE2)](https://www.starlette.io/)
[![MusicGen](https://img.shields.io/badge/MusicGen-Replicate-FF4F00)](https://replicate.com/)
[![License](https://img.shields.io/badge/License-Educational-blue)](#license)

**MusicStudio** is a polished browser-based music generator built for **CodeAlpha Task 2**.

Describe the music you want, choose a style and duration, then listen to and manage your generated tracks.

</div>

---

## ✨ What You Can Do

- 🎼 Generate music from a natural-language prompt
- 🎨 Choose from **6 music styles**
- ⏱️ Create tracks from **3 to 30 seconds**
- ▶️ Play generated WAV audio in the browser
- 📁 Rename, duplicate, and delete compositions
- 🎛️ Use a live mixer and audio effects
- 🎹 Play notes with the interactive MIDI pad
- ☁️ Import your own audio files
- 🌙 Switch between dark and light themes

---

## 🎨 Available Music Styles

| Style | Mood / Character |
|---|---|
| **Cinematic** | Wide, dramatic, emotional, orchestral feeling |
| **Lo-fi Hip-Hop** | Relaxed, dusty, mellow, nighttime groove |
| **Afrobeat** | Bright, rhythmic, energetic, danceable |
| **Ambient** | Soft, spacious, dreamy, atmospheric |
| **Acoustic Folk** | Warm, natural, fingerpicked, nostalgic |
| **Electronic** | Fast, bright, punchy, festival-ready |

Each style uses a different tempo, rhythm, scale, chord progression, and sound balance.

---

## 🖥️ How to Use the Website

1. Start the server.
2. Open **http://127.0.0.1:8501**.
3. Click **Generate Music**.
4. Enter an optional track title.
5. Write your music prompt.
6. Select a **Music Style**.
7. Choose a duration.
8. Click **Generate**.
9. Play the new track from **Recent Compositions**.

### Example Prompt

> High-energy electronic dance music with fast driving beats, punchy bass, bright synth hooks, energetic risers, explosive drops, rhythmic percussion, and a powerful festival atmosphere.

**Track title:** `Electric Surge`

### More Prompt Examples

<details>
<summary><strong>🎬 Cinematic</strong></summary>

> Epic cinematic orchestra with powerful drums, soaring strings, brass crescendos, dramatic tension, and a heroic finale.

</details>

<details>
<summary><strong>🌙 Lo-fi Hip-Hop</strong></summary>

> Relaxing lo-fi hip-hop beat with dusty drums, warm vinyl crackle, mellow Rhodes piano, soft bass, and a sleepy nighttime mood.

</details>

<details>
<summary><strong>🥁 Afrobeat</strong></summary>

> Energetic Afrobeat groove with punchy drums, bright percussion, funky guitar riffs, deep bass, and joyful rhythmic layers.

</details>

<details>
<summary><strong>🌌 Ambient</strong></summary>

> Dreamy ambient electronic music with soft synth pads, shimmering arpeggios, distant echoes, slow evolution, and a peaceful space-like atmosphere.

</details>

<details>
<summary><strong>🌾 Acoustic Folk</strong></summary>

> Warm acoustic folk song with fingerpicked guitar, gentle flute, light percussion, natural ambience, and a nostalgic countryside feeling.

</details>

---

## 🚀 Quick Start

### 1. Open the project folder

```powershell
cd "C:\Users\Hp\Desktop\Code with Abdi\codealpha_tasks\Task_2"
```

### 2. Create and activate a virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r backend/requirements.txt
```

### 4. Run MusicStudio

```powershell
.\.venv\Scripts\python.exe -m backend.server
```

Open:

```text
http://127.0.0.1:8501
```

> The server must stay running while you use the website.

---

## 🔑 Optional Replicate MusicGen

MusicStudio can use **Replicate MusicGen** when a valid token and account credit are available.

Create a `.env` file in the project root:

```env
REPLICATE_API_TOKEN=your_replicate_token_here
```

You can copy the example:

```powershell
Copy-Item .env.example .env
```

After changing `.env`, restart the server.

### Automatic Local Fallback

If Replicate is unavailable, the token is missing, or the account has no credit, MusicStudio automatically creates a local style-based WAV track. This means the website remains usable without an external API.

---

## 🧭 Website Navigation

| Page | Purpose |
|---|---|
| **Dashboard** | Overview, recent tracks, quick actions, and playback |
| **My Compositions** | Browse, play, rename, duplicate, and delete tracks |
| **AI Studio** | Generate tracks directly from the studio |
| **MIDI Library** | Browse music-library content |
| **Audio FX** | Control live audio effects |
| **Profile** | Project and student information |

### Quick Actions

- **Compose AI Track** — Open the generation form
- **Play MIDI Pad** — Play browser-generated keyboard notes
- **Import Audio** — Upload a local audio file
- **Open AI Studio** — Go to the generation studio

---

## 🏗️ Project Structure

```text
Task_2/
├── app.py                    # Streamlit launcher for the dashboard
├── backend/
│   ├── server.py             # Starlette server, API, styles, and WAV fallback
│   ├── src/
│   │   ├── data_loader.py    # MAESTRO dataset audit
│   │   ├── preprocessing.py  # Sequence preparation
│   │   ├── model.py          # Stacked LSTM model
│   │   ├── train.py          # Training and checkpoints
│   │   ├── generate.py       # LSTM music generation
│   │   └── midi_export.py    # MIDI and WAV export
│   ├── notebooks/            # Training notebook
│   ├── requirements.txt      # Website dependencies
│   └── deploy_requirements.txt
├── frontend/
│   └── index.html            # MusicStudio browser interface
├── generated_music/          # Generated WAV, MP3, MIDI, and metadata
├── backend/models/           # Training history and curves
├── render.yaml
└── README.md
```

---

## ⚙️ How Generation Works

### Online Generation

When Replicate is configured:

1. The browser sends the prompt, style, title, and duration.
2. The server sends the prompt to Replicate MusicGen.
3. The server waits for generation to finish.
4. The generated MP3 is downloaded into `generated_music/`.
5. The browser adds it to the composition library.

### Local Fallback

When online generation is unavailable:

1. The selected style is mapped to a preset.
2. The preset determines tempo, scale, chords, rhythm, and sound balance.
3. A unique WAV file is synthesized from the prompt and style.
4. Metadata is saved beside the WAV file.
5. The track becomes available in the browser.

---

## 🧠 Original LSTM Research System

The project also includes the original deep-learning music pipeline:

- MAESTRO v3.0.0 MIDI dataset
- Expressive note events: pitch, step, duration, and velocity
- Multi-output stacked LSTM model
- Temperature-based sequence generation
- MIDI and WAV export
- Training curves and model checkpoints

The LSTM workflow is available in `backend/src/`. It is separate from the browser's Replicate/local fallback generation.

### Run the LSTM CLI

```powershell
.\.venv\Scripts\python.exe -m backend.src.generate `
  --num-notes 120 `
  --temperature 1.0 `
  --random-seed 42 `
  --output-name my_piece
```

---

## 🌐 Streamlit Launcher

The project also includes a Streamlit wrapper:

```powershell
.\.venv\Scripts\streamlit.exe run app.py
```

The launcher starts the MusicStudio server and displays it inside Streamlit.

To connect it to a hosted MusicStudio server:

```powershell
$env:SONICAI_BACKEND_URL = "https://your-service.onrender.com"
.\.venv\Scripts\streamlit.exe run app.py
```

---

## 🛠️ Troubleshooting

### The page does not load

- Confirm the server is running.
- Open **http://127.0.0.1:8501**.
- Check that port `8501` is not already in use.

### Generation returns an error

- Check the prompt is not empty.
- Keep the duration between **3 and 30 seconds**.
- If Replicate returns a credit or rate-limit error, the local fallback should create a WAV track.

### The audio does not play

- Click the play button again to allow browser audio playback.
- Confirm the track has a WAV or MP3 file.
- Try a different browser if autoplay is blocked.

### A browser shows a 404 error

- Refresh the page.
- Confirm `frontend/index.html` exists.
- Restart `backend.server`.

---

## 📄 License

This project is an educational CodeAlpha Task 2 implementation. Use it for learning, experimentation, and personal projects.

---

<div align="center">

**Built with Python, Starlette, HTML, CSS, JavaScript, and AI music generation.**

</div>
