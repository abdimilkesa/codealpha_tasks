"""Multi-output LSTM neural network for symbolic piano music generation.

Architecture overview:
    - ``pitch_input``  (seq_len,)   -> Embedding(128, 32)
    - ``timing_input`` (seq_len, 3) -> [step, duration, velocity_norm]
    - Concatenate -> LSTM(128, return_sequences=True) -> Dropout(0.25)
                  -> LSTM(128) -> Dropout(0.25)
                  -> Dense(128, relu) -> Dropout(0.20)
    - Four task heads:
        1. ``pitch``    : Dense(128, softmax)  -> SparseCategoricalCrossentropy
        2. ``step``     : Dense(1, softplus)   -> Huber (always >= 0 seconds)
        3. ``duration`` : Dense(1, softplus)   -> Huber (always > 0 seconds)
        4. ``velocity`` : Dense(1, sigmoid)    -> MSE   (bounded in [0, 1])

All layers, activations, and losses are built-in Keras objects so the saved
``.keras`` file reloads cleanly without custom_objects.
"""

from __future__ import annotations

import keras
from keras import layers


def build_music_lstm_model(
    seq_length: int = 40,
    vocab_size: int = 128,
    embedding_dim: int = 32,
    lstm_units: int = 128,
    dropout_rate: float = 0.25,
    learning_rate: float = 1e-3,
) -> keras.Model:
    """Build and compile the stacked LSTM music generation model."""
    pitch_input = layers.Input(shape=(seq_length,), dtype="int32", name="pitch_input")
    timing_input = layers.Input(shape=(seq_length, 3), dtype="float32", name="timing_input")

    # Learn dense musical representations for discrete MIDI pitch IDs (0–127)
    pitch_emb = layers.Embedding(
        input_dim=vocab_size,
        output_dim=embedding_dim,
        name="pitch_embedding",
    )(pitch_input)

    # Combine pitch embeddings with continuous timing & velocity features
    x = layers.Concatenate(name="merge_features")([pitch_emb, timing_input])

    # Stacked LSTM layers capture both local motifs and longer phrase structure
    x = layers.LSTM(lstm_units, return_sequences=True, name="lstm_1")(x)
    x = layers.Dropout(dropout_rate, name="dropout_1")(x)
    x = layers.LSTM(lstm_units, name="lstm_2")(x)
    x = layers.Dropout(dropout_rate, name="dropout_2")(x)

    x = layers.Dense(lstm_units, activation="relu", name="shared_dense")(x)
    x = layers.Dropout(0.2, name="dropout_3")(x)

    # Output heads
    pitch_out = layers.Dense(vocab_size, activation="softmax", name="pitch")(x)
    step_out = layers.Dense(1, activation="softplus", name="step")(x)
    duration_out = layers.Dense(1, activation="softplus", name="duration")(x)
    velocity_out = layers.Dense(1, activation="sigmoid", name="velocity")(x)

    model = keras.Model(
        inputs={"pitch_input": pitch_input, "timing_input": timing_input},
        outputs={
            "pitch": pitch_out,
            "step": step_out,
            "duration": duration_out,
            "velocity": velocity_out,
        },
        name="lstm_music_generator",
    )

    model.compile(
        optimizer=keras.optimizers.Adam(learning_rate=learning_rate),
        loss={
            "pitch": keras.losses.SparseCategoricalCrossentropy(),
            "step": keras.losses.Huber(),
            "duration": keras.losses.Huber(),
            "velocity": keras.losses.MeanSquaredError(),
        },
        loss_weights={
            "pitch": 1.0,
            "step": 2.0,
            "duration": 1.5,
            "velocity": 0.5,
        },
        metrics={
            "pitch": ["accuracy"],
        },
    )

    return model


if __name__ == "__main__":
    import os

    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    demo_model = build_music_lstm_model()
    demo_model.summary()
