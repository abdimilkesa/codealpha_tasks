"""Streamlit launcher for the full MusicStudio dashboard."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent
ORIGINAL_DASHBOARD_URL = "https://sites.google.com/view/sonicai-ai-music-generator-das"
REMOTE_BACKEND_URL = os.environ.get("SONICAI_BACKEND_URL", "").strip().rstrip("/")

st.set_page_config(
    page_title="SonicAI - AI Music Generator",
    page_icon="🎵",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    #MainMenu, footer { visibility: hidden; }
    header[data-testid="stHeader"] { background: transparent; }
    div.block-container {
        padding-top: 0.75rem;
        padding-left: 0;
        padding-right: 0;
        max-width: 100%;
    }
    div[data-testid="stVerticalBlock"] > div:has(iframe) {
        width: 100%;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _dashboard_is_ready(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=1) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError):
        return False


def _start_dashboard_server() -> tuple[subprocess.Popen[bytes], int]:
    port = _find_free_port()
    env = os.environ.copy()
    env.update(
        {
            "HOST": "127.0.0.1",
            "PORT": str(port),
            "PYTHONUNBUFFERED": "1",
        }
    )
    process = subprocess.Popen(
        [sys.executable, "-m", "backend.server"],
        cwd=PROJECT_ROOT,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return process, port


def _get_dashboard_url() -> str:
    process = st.session_state.get("dashboard_process")
    port = st.session_state.get("dashboard_port")

    if process is not None and process.poll() is None and port:
        url = f"http://127.0.0.1:{port}"
        if _dashboard_is_ready(url):
            return url

    process, port = _start_dashboard_server()
    st.session_state["dashboard_process"] = process
    st.session_state["dashboard_port"] = port
    url = f"http://127.0.0.1:{port}"

    for _ in range(60):
        if process.poll() is not None:
            raise RuntimeError(f"Dashboard backend exited with code {process.returncode}.")
        if _dashboard_is_ready(url):
            return url
        time.sleep(0.25)

    raise RuntimeError("Dashboard backend did not become ready.")


if REMOTE_BACKEND_URL:
    dashboard_url = REMOTE_BACKEND_URL
    if not _dashboard_is_ready(dashboard_url):
        st.error(
            "The online SonicAI engine is not reachable. "
            "Check `SONICAI_BACKEND_URL` and the Render service status."
        )
        st.stop()
else:
    try:
        dashboard_url = _get_dashboard_url()
    except RuntimeError as exc:
        st.error(f"Unable to start the SonicAI dashboard: {exc}")
        st.stop()

st.caption(
    "MusicStudio dashboard • "
    f"[Open the original Google Sites dashboard]({ORIGINAL_DASHBOARD_URL})"
)
st.iframe(dashboard_url, height=1050)
