import { Clock, Trash2 } from "lucide-react";
import { getLanguageName } from "../constants/languages";

function TranslationHistory({ history, onClear }) {
  if (history.length === 0) {
    return (
      <div className="mt-10 rounded-xl border border-slate-200 bg-white p-6 text-center">
        <Clock className="mx-auto mb-3 text-slate-400" size={28} />

        <h3 className="font-semibold text-slate-700">No translation history</h3>

        <p className="mt-2 text-sm text-slate-500">
          Your recent translations will appear here.
        </p>
      </div>
    );
  }

  return (
    <section className="mt-10 rounded-xl border border-slate-200 bg-white p-6">
      <div className="mb-5 flex items-center justify-between">
        <h3 className="flex items-center gap-2 text-lg font-bold text-slate-800">
          <Clock size={20} />
          Recent Translations
        </h3>

        <button
          onClick={onClear}
          className="flex items-center gap-2 text-sm text-red-500 hover:text-red-700"
        >
          <Trash2 size={16} />
          Clear history
        </button>
      </div>

      <div className="space-y-4">
        {history.map((item) => (
          <div key={item.id} className="rounded-lg border border-slate-100 p-4">
            <div className="mb-2 flex justify-between text-xs text-slate-400">
              <span>
                {getLanguageName(item.sourceLanguage)} →{" "}
                {getLanguageName(item.targetLanguage)}
              </span>

              <span>{new Date(item.date).toLocaleString()}</span>
            </div>

            <p className="text-sm text-slate-600">{item.originalText}</p>

            <p className="mt-2 font-medium text-slate-900">
              {item.translatedText}
            </p>
          </div>
        ))}
      </div>
    </section>
  );
}

export default TranslationHistory;
