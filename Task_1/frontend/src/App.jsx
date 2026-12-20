import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ArrowLeftRight,
  Languages,
  LoaderCircle,
  X,
  Sparkles,
  Globe2,
} from "lucide-react";

import Header from "./components/Header";
import LanguageSelector from "./components/LanguageSelector";
import TranslationBox from "./components/TranslationBox";
import TranslationHistory from "./components/TranslationHistory";

import { translateText, detectLanguage } from "./services/translationService";
import { getLanguageName } from "./constants/languages";

function App() {
  const [sourceLanguage, setSourceLanguage] = useState("en");
  const [targetLanguage, setTargetLanguage] = useState("am");

  const [inputText, setInputText] = useState("");
  const [translatedText, setTranslatedText] = useState("");
  const [detectedLanguage, setDetectedLanguage] = useState("");
  const [detectingLanguage, setDetectingLanguage] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Load saved history
  const [history, setHistory] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("translationHistory") || "[]");
    } catch {
      return [];
    }
  });

  // Save history
  useEffect(() => {
    localStorage.setItem("translationHistory", JSON.stringify(history));
  }, [history]);

  useEffect(() => {
    if (sourceLanguage !== "auto" || !inputText.trim()) return;

    let cancelled = false;

    const timeoutId = window.setTimeout(async () => {
      setDetectingLanguage(true);

      try {
        const detection = await detectLanguage(inputText);
        if (!cancelled) {
          setDetectedLanguage(detection.detectedLanguage);
        }
      } catch {
        if (!cancelled) {
          setDetectedLanguage("");
        }
      } finally {
        if (!cancelled) {
          setDetectingLanguage(false);
        }
      }
    }, 600);

    return () => {
      cancelled = true;
      window.clearTimeout(timeoutId);
    };
  }, [inputText, sourceLanguage]);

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

      if (sourceLanguage === "auto") {
        const detection = await detectLanguage(inputText);

        actualSourceLanguage = detection.detectedLanguage;

        setDetectedLanguage(actualSourceLanguage);
      }

      if (actualSourceLanguage === targetLanguage) {
        setError("Your text is already in the selected target language.");
        return;
      }

      const result = await translateText(
        inputText,
        actualSourceLanguage,
        targetLanguage
      );

      setTranslatedText(result.translatedText);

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
      setError(err.message || "Translation failed. Please try again.");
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
    <div className="relative min-h-screen overflow-hidden bg-gradient-to-br from-slate-50 via-blue-50/50 to-indigo-50">
      {/* Background decorations */}
      <div className="pointer-events-none fixed -left-40 top-40 h-96 w-96 rounded-full bg-blue-300/20 blur-[100px]" />
      <div className="pointer-events-none fixed -right-40 top-20 h-96 w-96 rounded-full bg-purple-300/20 blur-[100px]" />

      <Header />

      <main className="relative mx-auto max-w-7xl px-5 py-12 sm:px-8">
        {/* Hero section */}
        <motion.section
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7 }}
          className="mb-12 text-center"
        >
          <motion.div
            initial={{ scale: 0.8, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ delay: 0.2, duration: 0.6 }}
            className="mb-5 inline-flex items-center gap-2 rounded-full border border-blue-100 bg-white/80 px-4 py-2 shadow-sm backdrop-blur-md"
          >
            <Sparkles size={16} className="text-blue-600" />
            <span className="text-sm font-semibold text-blue-700">
              Your world, without language barriers
            </span>
          </motion.div>

          <h2 className="text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl lg:text-6xl">
            Translate{" "}
            <span className="bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 bg-clip-text text-transparent">
              Anything
            </span>
          </h2>

          <p className="mx-auto mt-5 max-w-2xl text-base leading-7 text-slate-500 sm:text-lg">
            Discover the power of communication. Translate words, sentences, and
            paragraphs across languages with ease.
          </p>

          <div className="mt-6 flex items-center justify-center gap-2 text-sm font-medium text-slate-500">
            <Globe2 size={17} className="text-blue-500" />
            <span>Simple. Fast. Multilingual.</span>
          </div>
        </motion.section>

        {/* Translation workspace */}
        <motion.section
          initial={{ opacity: 0, y: 40 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.8, delay: 0.2 }}
          className="rounded-3xl border border-white/80 bg-white/70 p-4 shadow-2xl shadow-blue-900/5 backdrop-blur-xl sm:p-7 lg:p-9"
        >
          {/* Language selection */}
          <div className="mb-7 grid grid-cols-[1fr_auto_1fr] items-end gap-3 sm:gap-5">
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
              detectedLanguageName={
                detectedLanguage ? getLanguageName(detectedLanguage) : ""
              }
              detectingLanguage={detectingLanguage}
            />

            <motion.button
              onClick={swapLanguages}
              disabled={sourceLanguage === "auto"}
              whileHover={{
                scale: 1.12,
                rotate: 180,
              }}
              whileTap={{ scale: 0.9 }}
              transition={{ duration: 0.35 }}
              className="mb-1 rounded-xl border border-blue-100 bg-gradient-to-br from-blue-50 to-indigo-50 p-3 text-blue-600 shadow-sm transition hover:shadow-lg hover:shadow-blue-200/50 disabled:cursor-not-allowed disabled:opacity-40"
              title="Swap languages"
            >
              <ArrowLeftRight size={21} />
            </motion.button>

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

          {/* Detected language */}
          <AnimatePresence>
            {detectedLanguage && (
              <motion.div
                initial={{ opacity: 0, y: -10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="mb-5 inline-flex items-center gap-2 rounded-full border border-blue-100 bg-blue-50 px-4 py-2 text-sm text-blue-700"
              >
                <Sparkles size={15} />
                Detected language:{" "}
                <strong>{getLanguageName(detectedLanguage)}</strong>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Translation panels */}
          <div className="grid gap-5 md:grid-cols-2">
            <motion.div
              whileHover={{ y: -3 }}
              transition={{ duration: 0.25 }}
              className="rounded-2xl"
            >
              <TranslationBox
                title="Your text"
                text={inputText}
                onChange={(value) => {
                  setInputText(value);
                  setDetectedLanguage("");
                  setDetectingLanguage(false);
                  setError("");
                }}
              />
            </motion.div>

            <motion.div
              whileHover={{ y: -3 }}
              transition={{ duration: 0.25 }}
              className="rounded-2xl"
            >
              <TranslationBox
                title="Translation"
                text={translatedText}
                readOnly
              />
            </motion.div>
          </div>

          {/* Clear input */}
          <AnimatePresence>
            {inputText && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
                className="mt-4 flex justify-end"
              >
                <button
                  onClick={clearInput}
                  className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-500 transition hover:bg-red-50 hover:text-red-500"
                >
                  <X size={16} />
                  Clear text
                </button>
              </motion.div>
            )}
          </AnimatePresence>

          {/* Error message */}
          <AnimatePresence>
            {error && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0 }}
                className="mt-5 rounded-xl border border-red-200 bg-red-50 p-4 text-center text-sm font-medium text-red-600"
              >
                {error}
              </motion.div>
            )}
          </AnimatePresence>

          {/* Translate button */}
          <div className="mt-8 flex justify-center">
            <motion.button
              onClick={handleTranslate}
              disabled={!inputText.trim() || loading}
              whileHover={
                !loading && inputText.trim() ? { scale: 1.04, y: -3 } : {}
              }
              whileTap={{ scale: 0.96 }}
              transition={{ duration: 0.2 }}
              className="group relative flex min-w-56 items-center justify-center gap-3 overflow-hidden rounded-2xl bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 px-10 py-4 font-bold text-white shadow-xl shadow-blue-500/25 transition hover:shadow-2xl hover:shadow-blue-500/30 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <span className="absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/20 to-transparent transition-transform duration-700 group-hover:translate-x-full" />

              <span className="relative flex items-center gap-3">
                {loading ? (
                  <>
                    <LoaderCircle className="animate-spin" size={21} />
                    Translating...
                  </>
                ) : (
                  <>
                    <Languages size={21} />
                    Translate Now
                    <ArrowLeftRight size={17} />
                  </>
                )}
              </span>
            </motion.button>
          </div>
        </motion.section>

        {/* Translation history */}
        <motion.section
          initial={{ opacity: 0, y: 30 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, delay: 0.4 }}
          className="mt-12"
        >
          <TranslationHistory history={history} onClear={clearHistory} />
        </motion.section>

        {/* Footer */}
        <footer className="mt-16 border-t border-slate-200/70 py-7 text-center">
          <p className="text-sm text-slate-400">
            LinguaTranslate — Connecting people through languages.
          </p>
        </footer>
      </main>
    </div>
  );
}

export default App;
