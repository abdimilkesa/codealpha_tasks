
import sys
import json
from pathlib import Path
import fasttext
from language_mapping import get_language_code

# =====================================
# 1. Load GlotLID model once
# =====================================

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "models" / "glotlid" / "model_v4.bin"

print("Loading GlotLID model...", file=sys.stderr, flush=True)

model = fasttext.load_model(str(MODEL_PATH))

print("GlotLID model loaded!", file=sys.stderr, flush=True)


# =====================================
# 2. Map supported languages
# =====================================

def contains_ethiopic(text):
    return any("\u1200" <= character <= "\u137F" for character in text)


def detect_supported_language(text, model):
    labels, scores = model.predict(text, k=5)
    predictions = [
        (
            label.replace("__label__", ""),
            float(score)
        )
        for label, score in zip(labels, scores)
    ]

    print(
        f"Top predictions: {predictions}",
        file=sys.stderr,
        flush=True
    )

    # Ethiopic script text is the strongest Amharic signal and avoids
    # misclassification when fastText ranks another script label first.
    if contains_ethiopic(text):
        amharic_predictions = [
            score
            for label, score in predictions
            if get_language_code(label) == "am"
        ]
        confidence = amharic_predictions[0] if amharic_predictions else 0.99
        return "am", confidence

    for label, score in predictions:
        language = get_language_code(label)
        if language != "unknown":
            return language, score

    return None, 0.0


# =====================================
# 3. Receive requests from Node.js
# =====================================

for line in sys.stdin:
    try:
        request = json.loads(line)
        text = request.get("text", "").strip()

        if not text:
            result = {
                "language": None,
                "confidence": 0.0
            }

        else:
            language, confidence = detect_supported_language(text, model)
            result = {
                "language": language,
                "confidence": confidence
            }

        # Return JSON to Node.js
        print(json.dumps(result), flush=True)

    except Exception as error:
        print(
            json.dumps({
                "error": str(error),
                "language": None
            }),
            flush=True
        )
