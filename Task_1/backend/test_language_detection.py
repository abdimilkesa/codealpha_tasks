
import fasttext
from language_mapping import get_language_code

model = fasttext.load_model("models/glotlid/model_v4.bin")

sentences = [
    "Hello, how are you today?",
    "Akkam jirta? Ani Afaan Oromoo nan dubbadha.",
    "ሰላም እንዴት ነህ?",
    "Bonjour, comment allez-vous aujourd'hui?",
    "Hola, como estas hoy?",
    "مرحبا، كيف حالك اليوم؟",
    "Hallo, wie geht es dir heute?",
    "Ciao, come stai oggi?",
    "Habari, unaendeleaje leo?",
]

for sentence in sentences:
    labels, scores = model.predict(sentence, k=1)

    # Print the original label
    original_label = labels[0]

    # Remove the GlotLID prefix
    language = original_label.replace("__label__", "")

    print(f"\nText: {sentence}")
    print(f"Original label: {original_label}")
    print(f"Processed label: {language}")
    print(f"Mapped language: {get_language_code(language)}")
    print(f"Confidence: {scores[0]:.4f}")
