
LANGUAGE_MAPPING = {
    "eng_Latn": "en",
    "gaz_Latn": "om",
    "amh_Ethi": "am",
    "amh": "am",
    "am": "am",
    "am_Ethi": "am",
    "fra_Latn": "fr",
    "spa_Latn": "es",
    "arb_Arab": "ar",
    "ara_Arab": "ar",
    "deu_Latn": "de",
    "ita_Latn": "it",
    "swh_Latn": "sw",
    "swa_Latn": "sw",
}


def get_language_code(label):
    return LANGUAGE_MAPPING.get(label, "unknown")
