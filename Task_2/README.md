# AI Music Generator (CodeAlpha Task 2)

An end-to-end deep learning system that learns musical patterns from classical piano MIDI performances (**MAESTRO v3.0.0**) using a stacked **LSTM neural network** and generates new polyphonic compositions exported as valid **MIDI (`.mid`)** and playable **WAV (`.wav`)** audio, complete with an interactive **Streamlit** web application.

![Training and Validation Curves](models/training_curves.png)

---

## Objectives

1. Load and validate a real-world MIDI dataset (`1,276` classical piano performances).
2. Preprocess expressive note events (`pitch`, `step`, `duration`, `velocity`) into fixed-length sequences respecting official train/validation splits.
3. Build and train a CPU-friendly multi-output stacked **LSTM** neural network with TensorFlow/Keras.
4. Generate original musical sequences using temperature-based categorical sampling.
5. Export and validate generated compositions as Standard MIDI Files (`.mid`) and playable `.wav` audio.
6. Provide an interactive **Streamlit** interface for composing, visualizing, downloading, and listening to generated pieces.

---

## Technologies Used

| Category | Tools |
|---|---|
| Language | Python 3.14 |
| Deep Learning | TensorFlow `2.22.0`, Keras `3.16.0` |
| Numerical & Data | NumPy, Pandas |
| MIDI Processing | `pretty_midi`, `mido`, `music21` |
| Visualization | Matplotlib |
| Web UI | Streamlit |
| Experimentation | Jupyter Notebook (`ipykernel`, `jupyter`) |

> **Audio rendering note:** External binaries such as FluidSynth, TiMidity++, FFmpeg, or MuseScore are not required. The project renders playable 16-bit PCM `.wav` previews directly using `pretty_midi.synthesize()` with a warm harmonic waveform (and automatically uses FluidSynth if you later install it and pass a `.sf2` SoundFont).

---

## Project Architecture

```text
Task_2/
├── backend/
│   ├── __init__.py
│   ├── server.py                       # Starlette API + dashboard server
│   └── src/
│       ├── __init__.py
│       ├── data_loader.py              # Dataset audit & fast pretty_midi note extraction
│       ├── preprocessing.py            # Sequence windowing, official split & caching
│       ├── model.py                    # Multi-output stacked LSTM (Keras Functional API)
│       ├── train.py                    # Training loop, checkpoints, early stopping & plots
│       ├── generate.py                 # Autoregressive temperature-sampled generation
│       └── midi_export.py              # MIDI writer, validator & WAV renderer
├── frontend/
│   ├── app.py                          # Streamlit web application
│   └── index.html                      # MusicStudio dashboard UI
├── dataset/
│   ├── midi_files/maestro-v3.0.0/      # Original 1,276 MIDI files (kept unchanged, git-ignored)
│   └── processed/
│       ├── dataset_audit.json          # Full validation summary of all 1,276 files
│       ├── music_sequences.npz         # Cached LSTM training/validation sequences & seeds
│       └── preprocessing_config.json   # Exact shapes, parameters, and split metadata
├── models/
│   ├── best_music_model.keras          # Best checkpoint saved during training
│   ├── training_history.json           # Epoch-by-epoch metrics
│   └── training_curves.png             # Loss, accuracy, and timing plots
├── notebooks/
│   └── music_generation_training.ipynb # Interactive exploration & generation notebook
├── generated_music/                    # Exported .mid, .wav & piano-roll plots
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Dataset Description

The project uses the existing **MAESTRO v3.0.0** dataset inside `dataset/midi_files/maestro-v3.0.0/`:

- **Total MIDI files found:** `1,276` (`.midi`, years `2004–2018`, `80.64 MB`)
- **Validation audit (`mido`):** `1,276` valid files, `0` empty, `0` corrupted
- **Composers:** `60` classical composers (top: Chopin `201`, Schubert `186`, Beethoven `146`, Bach `145`, Liszt `131`)
- **Total audio duration:** `198.7 hours`
- **Official splits:** `train`: `962`, `validation`: `137`, `test`: `177`

### Note Representation

Each note event is encoded as four features sorted chronologically by `(start, pitch)`:

- **`pitch`** (`int`, `0–127`): Discrete MIDI pitch ID fed into a learned `Embedding(128, 32)` and predicted categorically via `softmax` + `SparseCategoricalCrossentropy`.
- **`step`** (`float`, `0.0–1.5s`): Time gap since the previous note onset (`0.0` indicates simultaneous chord notes, allowing polyphonic piano generation).
- **`duration`** (`float`, `0.03–2.0s`): Length of the note in seconds.
- **`velocity`** (`float`, `0.0–1.0`): Normalized loudness (`velocity / 127.0`).

---

## Model & Verified Training Results

**Architecture (`src/model.py`):**

- `pitch_input` `(40,)` → `Embedding(128, 32)`
- `timing_input` `(40, 3)` (`[step, duration, velocity]`)
- `Concatenate` → `LSTM(128, return_sequences=True)` → `Dropout(0.25)` → `LSTM(128)` → `Dropout(0.25)` → `Dense(128, relu)` → `Dropout(0.20)`
- Multi-task heads (all built-in Keras layers/losses, zero custom objects required to reload):
  - `pitch`: `Dense(128, softmax)` — `SparseCategoricalCrossentropy` (weight `1.0`)
  - `step`: `Dense(1, softplus)` — `Huber` (weight `2.0`)
  - `duration`: `Dense(1, softplus)` — `Huber` (weight `1.5`)
  - `velocity`: `Dense(1, sigmoid)` — `MeanSquaredError` (weight `0.5`)

**Verified run on CPU (8 cores, Windows 11):**

- Preprocessed subset: `60` official `train` files (`87,250` notes → `21,215` sequences) and `15` official `validation` files (`21,902` notes → `5,327` sequences), `0` skipped, observed pitches `21–103` (`82` unique pitches).
- Schedule: `epochs=15`, `batch_size=64`, `Adam(lr=1e-3)` with `ReduceLROnPlateau` and `EarlyStopping(patience=4)`.
- **Best epoch:** `12 / 15` (restored via `ModelCheckpoint` & `EarlyStopping`)
- **Best validation loss:** `3.6669`
- **Best validation pitch accuracy:** `7.02%` (vs. ~`0.8%–1.2%` random baseline across 82–128 pitches; train pitch accuracy reached `15.50%`)

---

## Installation & Setup

Activate the existing virtual environment and install dependencies:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(If running in a clean folder, create a virtual environment first with `python -m venv .venv`.)*

---

## Usage Commands

### 1. Audit the MIDI Dataset (Optional)

```powershell
.\.venv\Scripts\python.exe -m backend.src.data_loader
```

### 2. Preprocess MIDI Files into Sequences

Default fast CPU configuration (60 train + 15 val files from MAESTRO official splits):

```powershell
.\.venv\Scripts\python.exe -m backend.src.preprocessing
```

Optional customization flags:

```powershell
.\.venv\Scripts\python.exe -m backend.src.preprocessing --composer Chopin --max-train-files 80 --max-val-files 20 --seq-len 40 --stride 4
```

### 3. Train the LSTM Model

```powershell
.\.venv\Scripts\python.exe -m backend.src.train --epochs 15 --batch-size 64 --patience 4
```

Outputs `models/best_music_model.keras`, `models/training_history.json`, and `models/training_curves.png`.

### 4. Generate Music (CLI)

```powershell
.\.venv\Scripts\python.exe -m backend.src.generate --num-notes 120 --temperature 1.0 --random-seed 42 --output-name my_piece
```

### 5. Launch the Streamlit Web App

```powershell
.\.venv\Scripts\streamlit.exe run frontend/app.py
```

Open the local URL shown in your terminal (usually `http://localhost:8501`).

### 6. Launch the MusicStudio Dashboard

```powershell
.\.venv\Scripts\python.exe -m backend.server
```

This serves `frontend/index.html` and the backend API at `http://127.0.0.1:8501`.

### 7. Host the Music Engine Online on Render

The repository includes a Render Blueprint (`render.yaml`) that deploys the
MusicStudio server as an online generation engine.

1. Push this repository to GitHub.
2. In Render, choose **New > Blueprint** and select the repository.
3. Deploy the `sonicai-engine` service.
4. Use the generated Render URL as the engine address.

To have the local Streamlit launcher connect to the hosted engine instead of
starting a local backend:

```powershell
$env:SONICAI_BACKEND_URL = "https://your-service.onrender.com"
.\.venv\Scripts\streamlit.exe run app.py
```

The Render service uses the checked-in trained model and processed seed data,
so the local machine does not need those large runtime artifacts. The
`standard` plan is recommended because TensorFlow needs more memory than
Render's free tier typically provides.

### 8. Open the Experimentation Notebook

```powershell
.\.venv\Scripts\jupyter.exe notebook notebooks/music_generation_training.ipynb
```

---

## Example Generated Output

Verified outputs created by the trained model inside `generated_music/`:

| File | Notes | Temp | Unique Pitches | Pitch Range | Duration | MIDI Check |
|---|---:|---:|---:|---|---:|---|
| `demo_composition_t10.mid` (+ `.wav`) | 120 | 1.0 | 42 | `42–92` | `12.56s` | Valid (2 tracks, 801 B) |
| `demo_melodic_t08.mid` (+ `.wav`) | 160 | 0.8 | 36 | `32–85` | `20.72s` | Valid (2 tracks, 1,041 B) |

![Generated Piano Roll](generated_music/demo_piano_roll.png)

---

## Limitations & Future Improvements

- **CPU-only training on native Windows:** TensorFlow >= 2.11 does not support CUDA GPUs on native Windows, so the default training run uses a 60-file subset (`87k` notes). Training on more or all `962` MAESTRO training files (e.g., via WSL2/GPU or Google Colab) will significantly improve musical coherence and long-term structure.
- **Harmonic audio synthesis:** The zero-dependency `.wav` preview uses additive harmonic synthesis (`pretty_midi.synthesize`). Installing FluidSynth with a Grand Piano SoundFont (`.sf2`) will deliver realistic acoustic piano audio automatically.
- **Future upgrades:**
  - Composer or style conditioning (e.g., Bach vs. Chopin style token).
  - Transformer/attention-based architectures for longer phrase memory.
  - Quantized beat/bar grids and sustain pedal (CC64) modeling.
  - Real-time chord progression constraints or MIDI seed upload inside the Streamlit UI.
