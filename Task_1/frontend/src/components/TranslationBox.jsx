import { Copy, Volume2 } from "lucide-react";

function TranslationBox({ title, text, onChange, readOnly = false }) {
  const copyText = async () => {
    if (!text) return;

    await navigator.clipboard.writeText(text);
  };

  const speakText = () => {
    if (!text || !window.speechSynthesis) return;

    window.speechSynthesis.cancel();

    const speech = new SpeechSynthesisUtterance(text);
    window.speechSynthesis.speak(speech);
  };

  return (
    <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex items-center justify-between">
        <h2 className="font-semibold text-slate-700">{title}</h2>

        {readOnly && (
          <div className="flex gap-3">
            <button
              onClick={copyText}
              title="Copy translation"
              className="text-slate-500 hover:text-blue-600"
            >
              <Copy size={19} />
            </button>

            <button
              onClick={speakText}
              title="Listen to translation"
              className="text-slate-500 hover:text-blue-600"
            >
              <Volume2 size={19} />
            </button>
          </div>
        )}
      </div>

      <textarea
        value={text}
        onChange={(e) => onChange?.(e.target.value)}
        readOnly={readOnly}
        placeholder={
          readOnly
            ? "Your translation will appear here..."
            : "Enter text to translate..."
        }
        className="min-h-64 w-full resize-none bg-transparent text-base text-slate-800 outline-none placeholder:text-slate-400"
      />

      <div className="text-right text-xs text-slate-400">
        {text.length} characters
      </div>
    </div>
  );
}

export default TranslationBox;
