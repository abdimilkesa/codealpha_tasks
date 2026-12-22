"""Training pipeline for the LSTM music generation model.

Loads cached sequences from ``dataset/processed/music_sequences.npz``, builds
the stacked LSTM model, trains with checkpointing and early stopping, and
saves the best model alongside loss/accuracy plots.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

# Quiet noisy INFO logs before importing TensorFlow/Keras
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import keras
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from backend.src.data_loader import BASE_DIR, PROCESSED_FOLDER
from backend.src.model import build_music_lstm_model
from backend.src.preprocessing import CONFIG_JSON, OUTPUT_NPZ, load_processed_data

MODELS_DIR = BASE_DIR / "models"
BEST_MODEL_PATH = MODELS_DIR / "best_music_model.keras"
HISTORY_JSON = MODELS_DIR / "training_history.json"
CURVES_PNG = MODELS_DIR / "training_curves.png"


def plot_training_history(history: dict[str, list[float]], output_path: Path = CURVES_PNG) -> None:
    """Save total loss, pitch accuracy, and per-head validation loss charts."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    epochs = range(1, len(history.get("loss", [])) + 1)

    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))

    # 1. Total loss
    axes[0].plot(epochs, history.get("loss", []), marker="o", label="Train Loss")
    axes[0].plot(epochs, history.get("val_loss", []), marker="s", label="Val Loss")
    axes[0].set_title("Total Weighted Loss")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Loss")
    axes[0].grid(True, alpha=0.3)
    axes[0].legend()

    # 2. Pitch accuracy
    train_acc = history.get("pitch_accuracy", [])
    val_acc = history.get("val_pitch_accuracy", [])
    if train_acc:
        axes[1].plot(epochs, [v * 100 for v in train_acc], marker="o", label="Train Pitch Acc")
    if val_acc:
        axes[1].plot(epochs, [v * 100 for v in val_acc], marker="s", label="Val Pitch Acc")
    axes[1].set_title("Next-Pitch Accuracy (%)")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Accuracy (%)")
    axes[1].grid(True, alpha=0.3)
    axes[1].legend()

    # 3. Timing head validation losses
    for key, label in [
        ("val_step_loss", "Val Step Loss"),
        ("val_duration_loss", "Val Duration Loss"),
        ("val_velocity_loss", "Val Velocity Loss"),
    ]:
        if key in history:
            axes[2].plot(epochs, history[key], marker="o", label=label)
    axes[2].set_title("Validation Timing & Velocity Loss")
    axes[2].set_xlabel("Epoch")
    axes[2].set_ylabel("Loss")
    axes[2].grid(True, alpha=0.3)
    axes[2].legend()

    fig.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def train_model(
    npz_path: Path = OUTPUT_NPZ,
    config_path: Path = CONFIG_JSON,
    model_path: Path = BEST_MODEL_PATH,
    history_path: Path = HISTORY_JSON,
    curves_path: Path = CURVES_PNG,
    epochs: int = 20,
    batch_size: int = 64,
    lstm_units: int = 128,
    embedding_dim: int = 32,
    dropout_rate: float = 0.25,
    learning_rate: float = 1e-3,
    patience: int = 5,
    seed: int = 42,
) -> dict[str, Any]:
    """Train the LSTM model and persist the best checkpoint and metrics."""
    keras.utils.set_random_seed(seed)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    data = load_processed_data(npz_path)
    X_pitch_train = data["X_pitch_train"]
    X_timing_train = data["X_timing_train"]
    y_pitch_train = data["y_pitch_train"]
    y_timing_train = data["y_timing_train"]

    X_pitch_val = data["X_pitch_val"]
    X_timing_val = data["X_timing_val"]
    y_pitch_val = data["y_pitch_val"]
    y_timing_val = data["y_timing_val"]

    seq_length = int(X_pitch_train.shape[1])
    vocab_size = 128
    if config_path.exists():
        cfg = json.loads(config_path.read_text(encoding="utf-8"))
        vocab_size = int(cfg.get("vocab_size", 128))

    print("========== TRAINING CONFIGURATION ==========")
    print(f"Train samples : {X_pitch_train.shape[0]:,} (seq_len={seq_length})")
    print(f"Val samples   : {X_pitch_val.shape[0]:,}")
    print(f"Model         : embedding={embedding_dim}, lstm_units={lstm_units}, dropout={dropout_rate}")
    print(f"Schedule      : epochs={epochs}, batch_size={batch_size}, lr={learning_rate}")

    model = build_music_lstm_model(
        seq_length=seq_length,
        vocab_size=vocab_size,
        embedding_dim=embedding_dim,
        lstm_units=lstm_units,
        dropout_rate=dropout_rate,
        learning_rate=learning_rate,
    )
    model.summary()

    train_inputs = {"pitch_input": X_pitch_train, "timing_input": X_timing_train}
    train_targets = {
        "pitch": y_pitch_train,
        "step": y_timing_train[:, 0],
        "duration": y_timing_train[:, 1],
        "velocity": y_timing_train[:, 2],
    }

    val_inputs = {"pitch_input": X_pitch_val, "timing_input": X_timing_val}
    val_targets = {
        "pitch": y_pitch_val,
        "step": y_timing_val[:, 0],
        "duration": y_timing_val[:, 1],
        "velocity": y_timing_val[:, 2],
    }

    callbacks = [
        keras.callbacks.ModelCheckpoint(
            filepath=str(model_path),
            monitor="val_loss",
            save_best_only=True,
            verbose=1,
        ),
        keras.callbacks.EarlyStopping(
            monitor="val_loss",
            patience=patience,
            restore_best_weights=True,
            verbose=1,
        ),
        keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.5,
            patience=2,
            min_lr=1e-5,
            verbose=1,
        ),
    ]

    fit_result = model.fit(
        train_inputs,
        train_targets,
        validation_data=(val_inputs, val_targets),
        epochs=epochs,
        batch_size=batch_size,
        callbacks=callbacks,
        verbose=1,
    )

    history = {k: [float(v) for v in vals] for k, vals in fit_result.history.items()}
    best_epoch = int(np.argmin(history["val_loss"])) + 1
    best_val_loss = float(history["val_loss"][best_epoch - 1])
    best_val_pitch_acc = float(history.get("val_pitch_accuracy", [0.0])[best_epoch - 1])

    summary = {
        "best_epoch": best_epoch,
        "epochs_completed": len(history["loss"]),
        "best_val_loss": round(best_val_loss, 5),
        "best_val_pitch_accuracy": round(best_val_pitch_acc, 5),
        "final_train_loss": round(float(history["loss"][-1]), 5),
        "seq_length": seq_length,
        "vocab_size": vocab_size,
        "lstm_units": lstm_units,
        "embedding_dim": embedding_dim,
        "dropout_rate": dropout_rate,
        "batch_size": batch_size,
        "learning_rate": learning_rate,
        "train_samples": int(X_pitch_train.shape[0]),
        "val_samples": int(X_pitch_val.shape[0]),
        "history": history,
    }
    history_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    plot_training_history(history, curves_path)

    print("\n========== TRAINING COMPLETE ==========")
    print(f"Best epoch          : {best_epoch}/{summary['epochs_completed']}")
    print(f"Best val loss       : {best_val_loss:.4f}")
    print(f"Best val pitch acc  : {best_val_pitch_acc * 100:.2f}%")
    print(f"Saved best model to : {model_path}")
    print(f"Saved history to    : {history_path}")
    print(f"Saved curves to     : {curves_path}")
    return summary


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train the LSTM music generation model.")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--lstm-units", type=int, default=128)
    parser.add_argument("--embedding-dim", type=int, default=32)
    parser.add_argument("--dropout", type=float, default=0.25)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--patience", type=int, default=5)
    parser.add_argument("--seed", type=int, default=42)
    return parser


if __name__ == "__main__":
    args = _build_parser().parse_args()
    train_model(
        epochs=args.epochs,
        batch_size=args.batch_size,
        lstm_units=args.lstm_units,
        embedding_dim=args.embedding_dim,
        dropout_rate=args.dropout,
        learning_rate=args.lr,
        patience=args.patience,
        seed=args.seed,
    )
