require("dotenv").config();

const express = require("express");
const cors = require("cors");
const { detectLanguage } = require("./services/languageDetection");

const app = express();
const PORT = process.env.PORT || 5000;

// Middleware
app.use(
  cors({
    origin: process.env.FRONTEND_URL || "http://localhost:5173",
  })
);

app.use(express.json());

// Welcome route
app.get("/", (req, res) => {
  res.json({
    message: "Language Translator API is running!",
  });
});

// Automatic language detection route
app.post("/api/detect", async (req, res) => {
  try {
    const { text } = req.body;

    // Validate input
    if (typeof text !== "string" || !text.trim()) {
      return res.status(400).json({
        success: false,
        message: "Please enter text to detect.",
      });
    }

    // Validate text length
    if (Buffer.byteLength(text, "utf8") > 500) {
      return res.status(400).json({
        success: false,
        message: "Text must not exceed 500 bytes.",
      });
    }

    // Detect language
    const detectedLanguage = await detectLanguage(text.trim());

    if (!detectedLanguage) {
      return res.status(422).json({
        success: false,
        message:
          "Unable to identify this language reliably. Please select it manually.",
      });
    }

    return res.json({
      success: true,
      detectedLanguage,
    });
  } catch (error) {
    console.error("Detection error:", error.message);

    return res.status(500).json({
      success: false,
      message: "Language detection failed.",
    });
  }
});

// Translation route
app.post("/api/translate", async (req, res) => {
  try {
    const { text, sourceLanguage, targetLanguage } = req.body;

    // Validate input
    if (typeof text !== "string" || !text.trim()) {
      return res.status(400).json({
        success: false,
        message: "Please enter text to translate.",
      });
    }

    if (!sourceLanguage || !targetLanguage) {
      return res.status(400).json({
        success: false,
        message: "Please select both languages.",
      });
    }

    if (sourceLanguage === targetLanguage) {
      return res.status(400).json({
        success: false,
        message: "Source and target languages must be different.",
      });
    }

    // Validate text length
    if (Buffer.byteLength(text, "utf8") > 500) {
      return res.status(400).json({
        success: false,
        message: "Please keep your text within 500 bytes.",
      });
    }

    // Prepare MyMemory API request
    const params = new URLSearchParams({
      q: text.trim(),
      langpair: `${sourceLanguage}|${targetLanguage}`,
    });

    const response = await fetch(
      `https://api.mymemory.translated.net/get?${params}`
    );

    if (!response.ok) {
      throw new Error("Translation provider is unavailable.");
    }

    const data = await response.json();

    // Check API response
    if (data.responseStatus !== 200 || data.quotaFinished) {
      return res.status(502).json({
        success: false,
        message:
          data.responseDetails ||
          "Translation quota exceeded or translation failed.",
      });
    }

    const translatedText = data.responseData?.translatedText;

    if (!translatedText) {
      throw new Error("No translated text was returned.");
    }

    // Send translation to frontend
    return res.json({
      success: true,
      originalText: text,
      translatedText,
      sourceLanguage,
      targetLanguage,
    });
  } catch (error) {
    console.error("Translation error:", error.message);

    return res.status(500).json({
      success: false,
      message: "Unable to translate right now. Please try again.",
    });
  }
});

// Start server
app.listen(PORT, () => {
  console.log(`Server running at http://localhost:${PORT}`);
});
