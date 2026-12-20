"""Streamlit web application for the CodeAlpha Task 2 AI Music Generator."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import matplotlib.pyplot as plt
import numpy as np
import streamlit as st

from src.generate import generate_sequence, load_trained_model, notes_to_dataframe
from src.midi_export import GENERATED_DIR, export_and_validate
from src.preprocessing import CONFIG_JSON, OUTPUT_NPZ
from src.train import BEST_MODEL_PATH, CURVES_PNG, HISTORY_JSON

st.set_page_config(
    page_title="AI Music Generator",
    page_icon="🎹",
    layout="wide",
    initial_sidebar_state="expanded",
)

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


@st.cache_resource(show_spinner="Loading trained LSTM model...")
def get_model(model_path_str: str):
    return load_trained_model(model_path_str)


def render_piano_roll(events: np.ndarray):
    """Plot a simple piano-roll chart of the generated composition."""
    df = notes_to_dataframe(events)
    fig, ax = plt.subplots(figsize=(10, 3.6))
    for row in df.itertuples(index=False):
        alpha = float(np.clip(row.velocity / 127.0, 0.35, 1.0))
        ax.barh(
            y=row.pitch,
            width=row.duration,
            left=row.start,
            height=0.8,
            color="#4F46E5",
            alpha=alpha,
            edgecolor="none",
        )
    ax.set_title("Generated Piano Roll (color intensity = velocity)")
    ax.set_xlabel("Time (seconds)")
    ax.set_ylabel("MIDI Pitch")
    ax.grid(True, axis="x", linestyle="--", alpha=0.35)
    fig.tight_layout()
    return fig


def load_json_if_exists(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


# ---------------- Sidebar Controls ----------------
with st.sidebar:
    st.header("Generation Settings")
    num_notes = st.slider(
        "Number of notes to generate",
        min_value=40,
        max_value=400,
        value=120,
        step=20,
        help="More notes create a longer composition.",
    )
    temperature = st.slider(
        "Temperature (creativity)",
        min_value=0.4,
        max_value=1.8,
        value=1.0,
        step=0.05,
        help="Lower = safer & more predictable. Higher = more surprising & diverse.",
    )
    instrument = st.selectbox("MIDI Instrument", INSTRUMENTS, index=0)
    use_random_seed = st.checkbox("Use reproducible random seed", value=False)
    random_seed = (
        st.number_input("Random seed", min_value=0, max_value=99999, value=42, step=1)
        if use_random_seed
        else None
    )
    seed_index = st.number_input(
        "Seed sequence index (-1 = random)",
        min_value=-1,
        max_value=100,
        value=-1,
        step=1,
        help="Pick a specific validation seed window or leave at -1 for random.",
    )
    render_audio = st.checkbox("Render playable WAV preview", value=True)

    st.divider()
    st.caption("Model Status")
    st.write(f"Model file: {'✅ Found' if BEST_MODEL_PATH.exists() else '❌ Missing'}")
    st.write(f"Processed data: {'✅ Found' if OUTPUT_NPZ.exists() else '❌ Missing'}")


# ---------------- Header ----------------
st.title("AI Music Generator")
st.markdown(
    "Generate original polyphonic piano compositions with a deep learning **LSTM neural network** "
    "trained on classical MIDI performances from **MAESTRO v3.0.0**. "
    "Export compositions as standard **MIDI (`.mid`)** and listen directly in the browser via **WAV** audio."
)

# Guard against missing artifacts
if not BEST_MODEL_PATH.exists() or not OUTPUT_NPZ.exists():
    st.error(
        "Required model or preprocessed data files are missing. "
        "Please run preprocessing and training from the terminal first:\n\n"
        "```powershell\n"
        ".\\.venv\\Scripts\\python.exe -m src.preprocessing\n"
        ".\\.venv\\Scripts\\python.exe -m src.train\n"
        "```"
    )
    st.stop()

# Tabs for Generation, Model Insights, and Saved Library
tab_gen, tab_insights, tab_library = st.tabs(["Generate Music", "Model & Training", "Generated Library"])

with tab_gen:
    col_btn, col_info = st.columns([1, 3])
    with col_btn:
        generate_clicked = st.button("Generate New Music", type="primary", width="stretch")
    with col_info:
        st.caption(
            f"Ready to compose **{num_notes} notes** at temperature **{temperature:.2f}** "
            f"using **{instrument}**."
        )

    if generate_clicked:
        try:
            model = get_model(str(BEST_MODEL_PATH))
            with st.spinner(f"Composing {num_notes} notes with the LSTM model..."):
                events, meta = generate_sequence(
                    model=model,
                    npz_path=OUTPUT_NPZ,
                    num_notes=int(num_notes),
                    temperature=float(temperature),
                    seed_index=None if int(seed_index) < 0 else int(seed_index),
                    random_seed=None if random_seed is None else int(random_seed),
                )
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                export_info = export_and_validate(
                    events=events,
                    filename=f"ai_composition_{stamp}",
                    output_dir=GENERATED_DIR,
                    instrument_name=instrument,
                    render_audio=render_audio,
                )
                st.session_state["latest_result"] = {
                    "events": events,
                    "meta": meta,
                    "export": export_info,
                    "instrument": instrument,
                }
            st.success("New composition generated and validated successfully!")
        except Exception as exc:
            st.error(f"Generation failed: {exc}")

    latest = st.session_state.get("latest_result")
    if latest:
        meta = latest["meta"]
        export_info = latest["export"]
        validation = export_info.get("validation", {})

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Notes Generated", meta["num_notes"])
        m2.metric("Unique Pitches", meta["unique_pitches"])
        m3.metric("Pitch Range", f"{meta['pitch_min']}–{meta['pitch_max']}")
        m4.metric("Duration", f"{validation.get('duration_sec', meta['estimated_duration_sec']):.1f} s")

        st.caption(f"Seed used: `{meta['seed_source']}` • Instrument: **{latest['instrument']}**")

        wav_path = export_info.get("wav_path")
        if wav_path and Path(wav_path).exists():
            st.subheader("Audio Preview")
            wav_bytes = Path(wav_path).read_bytes()
            st.audio(wav_bytes, format="audio/wav")
            st.caption(f"Rendered using `{export_info.get('audio_backend')}`.")
        elif render_audio:
            st.warning("WAV audio preview could not be rendered, but the MIDI file is ready below.")

        midi_path = Path(export_info["midi_path"])
        dl1, dl2 = st.columns(2)
        with dl1:
            if midi_path.exists():
                st.download_button(
                    label="Download MIDI (.mid)",
                    data=midi_path.read_bytes(),
                    file_name=midi_path.name,
                    mime="audio/midi",
                    width="stretch",
                )
        with dl2:
            if wav_path and Path(wav_path).exists():
                wp = Path(wav_path)
                st.download_button(
                    label="Download Audio (.wav)",
                    data=wp.read_bytes(),
                    file_name=wp.name,
                    mime="audio/wav",
                    width="stretch",
                )

        st.subheader("Piano Roll Visualization")
        fig = render_piano_roll(latest["events"])
        st.pyplot(fig)
        plt.close(fig)

        with st.expander("Inspect first 25 generated note events"):
            st.dataframe(notes_to_dataframe(latest["events"]).head(25), width="stretch")
    else:
        st.info("Adjust the settings on the left and click **Generate New Music** to compose your first piece.")


with tab_insights:
    st.subheader("Dataset & Training Summary")
    prep_cfg = load_json_if_exists(CONFIG_JSON)
    hist_cfg = load_json_if_exists(HISTORY_JSON)

    if hist_cfg:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Best Epoch", f"{hist_cfg['best_epoch']} / {hist_cfg['epochs_completed']}")
        c2.metric("Best Val Loss", f"{hist_cfg['best_val_loss']:.4f}")
        c3.metric("Best Val Pitch Acc", f"{hist_cfg['best_val_pitch_accuracy'] * 100:.2f}%")
        c4.metric("Train Sequences", f"{hist_cfg['train_samples']:,}")

    if CURVES_PNG.exists():
        st.image(str(CURVES_PNG), caption="Training & Validation Curves", width="stretch")

    if prep_cfg:
        with st.expander("Preprocessing Configuration"):
            st.json(prep_cfg)


with tab_library:
    st.subheader("Saved Compositions in `generated_music/`")
    midi_files = sorted(GENERATED_DIR.glob("*.mid"), reverse=True) if GENERATED_DIR.exists() else []
    if not midi_files:
        st.info("No compositions saved yet. Generate a piece in the first tab!")
    else:
        for mf in midi_files[:15]:
            wf = mf.with_suffix(".wav")
            with st.container(border=True):
                left, right = st.columns([3, 1])
                with left:
                    st.write(f"**{mf.name}** ({mf.stat().st_size:,} bytes)")
                    if wf.exists():
                        st.audio(wf.read_bytes(), format="audio/wav")
                with right:
                    st.download_button(
                        label="Download .mid",
                        data=mf.read_bytes(),
                        file_name=mf.name,
                        mime="audio/midi",
                        key=f"dl_{mf.name}",
                        width="stretch",
                    )
