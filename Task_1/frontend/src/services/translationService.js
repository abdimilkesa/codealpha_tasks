import axios from "axios";

const API_URL = "http://localhost:5000/api";

// Translate text
export const translateText = async (text, sourceLanguage, targetLanguage) => {
  try {
    const response = await axios.post(`${API_URL}/translate`, {
      text,
      sourceLanguage,
      targetLanguage,
    });

    return response.data;
  } catch (error) {
    console.error(
      "Translation service error:",
      error.response?.data || error.message
    );

    throw new Error(
      error.response?.data?.message || "Translation failed. Please try again."
      , { cause: error }
    );
  }
};

// Automatically detect the input language
export const detectLanguage = async (text) => {
  try {
    const response = await axios.post(`${API_URL}/detect`, {
      text,
    });

    return response.data;
  } catch (error) {
    console.error(
      "Language detection error:",
      error.response?.data || error.message
    );

    throw new Error(
      error.response?.data?.message ||
        "Unable to detect the language. Please select it manually."
      , { cause: error }
    );
  }
};
