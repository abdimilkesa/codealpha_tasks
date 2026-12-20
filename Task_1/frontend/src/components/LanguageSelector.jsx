import { motion } from "framer-motion";
import { Languages, Sparkles, ChevronDown } from "lucide-react";
import { languages } from "../constants/languages";

function LanguageSelector({
  label,
  value,
  onChange,
  allowAutoDetect = false,
  detectedLanguageName = "",
  detectingLanguage = false,
}) {
  const selectedLanguage = languages.find(
    (language) => language.code === value
  );

  const isAutoDetect = value === "auto";

  return (
    <motion.div
      whileHover={{ y: -2 }}
      transition={{ duration: 0.2 }}
      className="flex min-w-0 flex-col gap-2"
    >
      {/* Label */}
      <label className="flex items-center gap-2 text-sm font-bold text-slate-700">
        <Languages size={16} className="text-blue-600" />
        {label}
      </label>

      {/* Selector */}
      <div
        className={`relative overflow-hidden rounded-xl border bg-white shadow-sm transition-all duration-300 focus-within:ring-4 ${
          isAutoDetect
            ? "border-indigo-300 bg-gradient-to-r from-blue-50/80 to-purple-50/80 focus-within:ring-indigo-100"
            : "border-slate-200 focus-within:border-blue-400 focus-within:ring-blue-100"
        }`}
      >
        {/* Auto detect highlight */}
        {isAutoDetect && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="pointer-events-none absolute inset-0 bg-gradient-to-r from-blue-100/20 to-purple-100/30"
          />
        )}

        <div className="relative flex items-center gap-3 px-3 sm:px-4">
          {/* Language icon */}
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
              isAutoDetect
                ? "bg-gradient-to-br from-blue-500 to-purple-600 text-white shadow-md shadow-indigo-200"
                : "bg-blue-50 text-blue-600"
            }`}
          >
            {isAutoDetect ? (
              <motion.div
                animate={{ rotate: [0, 15, -15, 0] }}
                transition={{ duration: 3, repeat: Infinity }}
              >
                <Sparkles size={20} />
              </motion.div>
            ) : (
              <span className="text-xl">{selectedLanguage?.flag || "🌐"}</span>
            )}
          </div>

          {/* Select */}
          <select
            value={value}
            onChange={(e) => onChange(e.target.value)}
            className="relative min-w-0 flex-1 cursor-pointer appearance-none bg-transparent py-4 pr-7 text-sm font-semibold text-slate-700 outline-none"
          >
            {allowAutoDetect && (
              <option value="auto">✨ Auto Detect Language</option>
            )}

            {languages.map((language) => (
              <option key={language.code} value={language.code}>
                {language.flag} {language.name}
              </option>
            ))}
          </select>

          <ChevronDown
            size={18}
            className="pointer-events-none absolute right-3 text-slate-400"
          />
        </div>
      </div>

      {/* Helper text */}
      {allowAutoDetect && (
        <p className="text-xs text-slate-400">
          {isAutoDetect
            ? detectedLanguageName
              ? `Detected language: ${detectedLanguageName}`
              : detectingLanguage
              ? "Detecting language..."
              : "We'll try to identify your language automatically."
            : "Choose the language of your original text."}
        </p>
      )}
    </motion.div>
  );
}

export default LanguageSelector;
