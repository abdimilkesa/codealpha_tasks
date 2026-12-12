import { useState, useEffect } from "react";
import { ArrowLeftRight, Languages, LoaderCircle, X } from "lucide-react";

import Header from "./components/Header";
import LanguageSelector from "./components/LanguageSelector";
import TranslationBox from "./components/TranslationBox";
import TranslationHistory from "./components/TranslationHistory";

import { translateText, detectLanguage } from "./services/translationService";

function App() {
  const [sourceLanguage, setSourceLanguage] = useState("en");
  const [targetLanguage, setTargetLanguage] = useState("am");

  const [inputText, setInputText] = useState("");
  const [translatedText, setTranslatedText] = useState("");

  const [detectedLanguage, setDetectedLanguage] = useState("");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Load saved history from browser storage
  const [history, setHistory] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("translationHistory") || "[]");
    } catch {
      return [];
    }
  });

  // Save history whenever it changes
  useEffect(() => {
    localStorage.setItem("translationHistory", JSON.stringify(history));
  }, [history]);

  // Swap languages
  const swapLanguages = () => {
    if (sourceLanguage === "auto") return;

    setSourceLanguage(targetLanguage);
    setTargetLanguage(sourceLanguage);

    setInputText(translatedText);
    setTranslatedText(inputText);

    setDetectedLanguage("");
    setError("");
  };

  // Translate text
  const handleTranslate = async () => {
    if (!inputText.trim()) return;

    setLoading(true);
    setError("");
    setTranslatedText("");
    setDetectedLanguage("");

    try {
      let actualSourceLanguage = sourceLanguage;

      // Automatically detect source language
      if (sourceLanguage === "auto") {
        console.log("Text being detected:", inputText);

        const detection = await detectLanguage(inputText);

        console.log("Detection API response:", detection);

        actualSourceLanguage = detection.detectedLanguage;

        setDetectedLanguage(actualSourceLanguage);
      }

      // Check if source and target languages are the same
      if (actualSourceLanguage === targetLanguage) {
        setError("Your text is already in the selected target language.");
        return;
      }

      // Translate text
      const result = await translateText(
        inputText,
        actualSourceLanguage,
        targetLanguage
      );

      setTranslatedText(result.translatedText);

      // Add successful translation to history
      const newTranslation = {
        id: Date.now(),
        originalText: inputText,
        translatedText: result.translatedText,
        sourceLanguage: actualSourceLanguage,
        targetLanguage,
        date: new Date().toISOString(),
      };

      setHistory((previousHistory) =>
        [newTranslation, ...previousHistory].slice(0, 10)
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  // Clear history
  const clearHistory = () => {
    setHistory([]);
  };

  // Clear input
  const clearInput = () => {
    setInputText("");
    setTranslatedText("");
    setDetectedLanguage("");
    setError("");
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <Header />

      <main className="mx-auto max-w-6xl px-6 py-12">
        <div className="mb-10 text-center">
          <h2 className="text-4xl font-bold text-slate-900">
            Translate Anything
          </h2>

          <p className="mt-3 text-slate-500">
            Translate words, sentences, and paragraphs between languages.
          </p>
        </div>

        {/* Language selection */}
        <div className="mb-6 grid grid-cols-[1fr_auto_1fr] items-end gap-4">
          <LanguageSelector
            label="Translate from"
            value={sourceLanguage}
            onChange={(value) => {
              setSourceLanguage(value);
              setDetectedLanguage("");
              setError("");
              setTranslatedText("");
            }}
            allowAutoDetect
          />

          <button
            onClick={swapLanguages}
            disabled={sourceLanguage === "auto"}
            className="rounded-lg border border-slate-200 bg-white p-3 text-blue-600 hover:bg-blue-50 disabled:cursor-not-allowed disabled:opacity-40"
            title="Swap languages"
          >
            <ArrowLeftRight size={20} />
          </button>

          <LanguageSelector
            label="Translate to"
            value={targetLanguage}
            onChange={(value) => {
              setTargetLanguage(value);
              setError("");
              setTranslatedText("");
            }}
          />
        </div>

        {/* Detected language information */}
        {detectedLanguage && (
          <p className="mb-4 text-sm text-blue-600">
            Detected language: <strong>{detectedLanguage}</strong>
          </p>
        )}

        {/* Translation panels */}
        <div className="grid gap-5 md:grid-cols-2">
          <TranslationBox
            title="Your text"
            text={inputText}
            onChange={setInputText}
          />

          <TranslationBox title="Translation" text={translatedText} readOnly />
        </div>

        {/* Clear input */}
        {inputText && (
          <div className="mt-3 flex justify-end">
            <button
              onClick={clearInput}
              className="flex items-center gap-2 text-sm text-slate-500 hover:text-red-500"
            >
              <X size={16} />
              Clear text
            </button>
          </div>
        )}

        {/* Error message */}
        {error && (
          <div className="mt-5 rounded-lg border border-red-200 bg-red-50 p-4 text-center text-sm text-red-600">
            {error}
          </div>
        )}

        {/* Translate button */}
        <div className="mt-7 flex justify-center">
          <button
            onClick={handleTranslate}
            disabled={!inputText.trim() || loading}
            className="flex min-w-48 items-center justify-center gap-2 rounded-xl bg-blue-600 px-10 py-4 font-semibold text-white shadow-lg shadow-blue-200 transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? (
              <>
                <LoaderCircle className="animate-spin" size={20} />
                Translating...
              </>
            ) : (
              <>
                <Languages size={20} />
                Translate
              </>
            )}
          </button>
        </div>

        {/* Translation history */}
        <TranslationHistory history={history} onClear={clearHistory} />
      </main>
    </div>
  );
}

export default App;
