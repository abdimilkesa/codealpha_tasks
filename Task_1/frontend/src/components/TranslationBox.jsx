import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Copy,
  ClipboardPaste,
  Volume2,
  Check,
  FileText,
  Sparkles,
} from "lucide-react";

function TranslationBox({ title, text, onChange, readOnly = false }) {
  const [copied, setCopied] = useState(false);
  const [pasted, setPasted] = useState(false);
  const characterCount = text.length;

  // Paste text from the clipboard
  const pasteText = async () => {
    if (!navigator.clipboard?.readText) return;

    try {
      const clipboardText = await navigator.clipboard.readText();
      onChange?.(clipboardText);
      setPasted(true);

      setTimeout(() => {
        setPasted(false);
      }, 2000);
    } catch {
      console.error("Unable to read text from the clipboard.");
    }
  };

  // Copy text
  const copyText = async () => {
    if (!text) return;

    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);

      setTimeout(() => {
        setCopied(false);
      }, 2000);
    } catch {
      console.error("Unable to copy text.");
    }
  };

  // Text to speech
  const speakText = () => {
    if (!text || !window.speechSynthesis) return;

    window.speechSynthesis.cancel();

    const speech = new SpeechSynthesisUtterance(text);
    window.speechSynthesis.speak(speech);
  };

  return (
    <motion.div
      whileHover={{ y: -4 }}
      transition={{ duration: 0.25 }}
      className="group relative flex min-h-[350px] flex-col overflow-hidden rounded-2xl border border-white bg-white/90 p-5 shadow-lg shadow-slate-200/50 backdrop-blur-xl transition-all duration-300 hover:border-blue-200 hover:shadow-xl hover:shadow-blue-100/60 sm:p-6"
    >
      {/* Decorative background */}
      <div className="pointer-events-none absolute -right-16 -top-16 h-40 w-40 rounded-full bg-blue-400/5 blur-3xl transition duration-500 group-hover:bg-blue-400/15" />

      {/* Header */}
      <div className="relative mb-5 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div
            className={`flex h-10 w-10 items-center justify-center rounded-xl ${
              readOnly
                ? "bg-gradient-to-br from-purple-500 to-indigo-600"
                : "bg-gradient-to-br from-blue-500 to-cyan-500"
            } text-white shadow-lg`}
          >
            {readOnly ? <Sparkles size={20} /> : <FileText size={20} />}
          </div>

          <div>
            <h2 className="font-bold text-slate-800">{title}</h2>

            <p className="text-xs text-slate-400">
              {readOnly ? "Translated result" : "Original text"}
            </p>
          </div>
        </div>

        {/* Action buttons */}
        {!readOnly ? (
          <div className="flex items-center gap-2">
            <motion.button
              type="button"
              whileHover={{ scale: 1.1, y: -2 }}
              whileTap={{ scale: 0.9 }}
              onClick={pasteText}
              title="Paste from clipboard"
              aria-label="Paste from clipboard"
              className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100 text-slate-500 transition hover:bg-blue-100 hover:text-blue-600"
            >
              {pasted ? <Check size={18} /> : <ClipboardPaste size={18} />}
            </motion.button>
          </div>
        ) : (
          <div className="flex items-center gap-2">
            <motion.button
              whileHover={{ scale: 1.1, y: -2 }}
              whileTap={{ scale: 0.9 }}
              onClick={copyText}
              disabled={!text}
              title="Copy translation"
              className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100 text-slate-500 transition hover:bg-blue-100 hover:text-blue-600 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <AnimatePresence mode="wait">
                {copied ? (
                  <motion.span
                    key="check"
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    exit={{ scale: 0 }}
                  >
                    <Check size={18} />
                  </motion.span>
                ) : (
                  <motion.span
                    key="copy"
                    initial={{ scale: 0 }}
                    animate={{ scale: 1 }}
                    exit={{ scale: 0 }}
                  >
                    <Copy size={18} />
                  </motion.span>
                )}
              </AnimatePresence>
            </motion.button>

            <motion.button
              whileHover={{ scale: 1.1, y: -2 }}
              whileTap={{ scale: 0.9 }}
              onClick={speakText}
              disabled={!text}
              title="Listen to translation"
              className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100 text-slate-500 transition hover:bg-purple-100 hover:text-purple-600 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <Volume2 size={18} />
            </motion.button>
          </div>
        )}
      </div>

      {/* Text area */}
      <div className="relative flex flex-1 flex-col rounded-xl border border-slate-100 bg-slate-50/80 p-4 transition-all duration-300 focus-within:border-blue-300 focus-within:bg-white focus-within:shadow-md focus-within:shadow-blue-100/50">
        <textarea
          value={text}
          onChange={(e) => onChange?.(e.target.value)}
          readOnly={readOnly}
          placeholder={
            readOnly
              ? "Your translation will appear here..."
              : "Enter text to translate..."
          }
          className="min-h-[220px] w-full flex-1 resize-none bg-transparent text-base leading-7 text-slate-800 outline-none placeholder:text-slate-400"
        />

        <div className="mt-3 flex items-center justify-between border-t border-slate-200/70 pt-3">
          <span className="text-xs font-medium text-slate-400">
            {readOnly ? "Translation output" : "Write your text"}
          </span>

          <span className="rounded-full bg-white px-3 py-1 text-xs font-medium text-slate-500 shadow-sm">
            {characterCount} characters
          </span>
        </div>
      </div>

      {/* Clipboard feedback */}
      <AnimatePresence>
        {(copied || pasted) && (
          <motion.div
            initial={{ opacity: 0, y: 10, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 10 }}
            className="absolute bottom-5 right-6 rounded-lg bg-slate-900 px-3 py-2 text-xs font-medium text-white shadow-lg"
          >
            {copied ? "Copied successfully!" : "Pasted successfully!"}
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

export default TranslationBox;
