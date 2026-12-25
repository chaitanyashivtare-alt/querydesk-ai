// One chat message. Student questions and assistant answers share this component.
export default function Message({ role, text, found, citations = [] }) {
  if (role === "student") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] rounded-2xl bg-indigo-600 px-4 py-2 text-white">{text}</p>
      </div>
    );
  }

  return (
    <div className="flex justify-start">
      <div className="max-w-[85%] space-y-3 rounded-2xl bg-white px-4 py-3 shadow-sm ring-1 ring-slate-200">
        <p className={`whitespace-pre-wrap ${found ? "" : "italic text-slate-600"}`}>{text}</p>

        {citations.length > 0 && (
          <div className="space-y-2 border-t border-slate-100 pt-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">Sources</p>
            {citations.map((citation) => (
              <details key={citation.chunk_id} className="rounded-lg bg-slate-50 px-3 py-2 text-sm">
                <summary className="cursor-pointer font-medium text-indigo-700">
                  {citation.chapter_number ? `Lesson ${citation.chapter_number}` : "Lesson unknown"}
                  {citation.chapter_title ? `: ${citation.chapter_title}` : ""} · page {citation.page_number}
                </summary>
                <p className="mt-2 whitespace-pre-wrap text-slate-700">{citation.text}</p>
              </details>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
