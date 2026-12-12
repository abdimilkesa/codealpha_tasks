function LanguageSelector({ label, value, onChange, allowAutoDetect = false }) {
  const languages = [
    { code: "en", name: "English" },
    { code: "am", name: "Amharic" },
    { code: "om", name: "Oromo" },
    { code: "fr", name: "French" },
    { code: "es", name: "Spanish" },
    { code: "ar", name: "Arabic" },
    { code: "de", name: "German" },
    { code: "it", name: "Italian" },
    { code: "sw", name: "Swahili" },
  ];

  return (
    <div className="flex flex-col gap-2">
      <label className="text-sm font-semibold text-slate-600">{label}</label>

      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full rounded-lg border border-slate-300 bg-white px-4 py-3 outline-none focus:border-blue-500"
      >
        {allowAutoDetect && <option value="auto">Auto Detect</option>}

        {languages.map((language) => (
          <option key={language.code} value={language.code}>
            {language.name}
          </option>
        ))}
      </select>
    </div>
  );
}

export default LanguageSelector;
