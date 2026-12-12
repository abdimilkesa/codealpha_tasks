const languageCodes = {
  eng: "en",
  fra: "fr",
  deu: "de",
  spa: "es",
  ita: "it",
  ara: "ar",
  amh: "am",
  orm: "om",
  swa: "sw",
};

// Basic English word indicators
const englishWords = new Set([
  "the",
  "is",
  "are",
  "was",
  "were",
  "hello",
  "how",
  "what",
  "where",
  "you",
  "your",
  "have",
  "has",
  "this",
  "that",
  "today",
  "doing",
  "good",
  "morning",
  "thank",
  "thanks",
  "please",
  "welcome",
  "and",
  "with",
]);

async function detectLanguage(text) {
  const normalizedText = text.trim().toLowerCase();

  // Check common English words first
  const words = normalizedText.match(/[a-z]+/g) || [];

  const englishMatches = words.filter((word) => englishWords.has(word)).length;

  if (
    words.length >= 3 &&
    englishMatches >= 2 &&
    words.length / normalizedText.split(/\s+/).length > 0.5
  ) {
    return "en";
  }

  // Use franc for other languages
  const { franc } = await import("franc");

  const detectedCode = franc(text, {
    minLength: 10,
  });

  if (detectedCode === "und") {
    return null;
  }

  return languageCodes[detectedCode] || null;
}

module.exports = { detectLanguage };
