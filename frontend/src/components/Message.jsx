// One chat message. Student questions and assistant answers share this component.
export default function Message({ role, text, found, source, citations = [] }) {
  if (role === "student") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] rounded-2xl bg-neutral-800 px-4 py-2 text-neutral-100">{text}</p>
      </div>
    );
  }

  return (
    <div className="max-w-[92%] space-y-3">
      <p className={`whitespace-pre-wrap leading-relaxed ${found ? "text-neutral-100" : "text-neutral-400"}`}>
        {text}
      </p>

      {source === "faq" && (
        <p className="text-xs font-medium uppercase tracking-wide text-emerald-400">Quick answer from the FAQ</p>
      )}

      {citations.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-medium uppercase tracking-wide text-neutral-400">Sources</p>
          {citations.map((citation) => (
            <details key={citation.chunk_id} className="border-l-2 border-neutral-800 pl-3 text-sm">
              <summary className="min-h-11 cursor-pointer py-2 text-neutral-100">
                {citation.chapter_number ? `Lesson ${citation.chapter_number}` : "Lesson unknown"}
                {citation.chapter_title ? `: ${citation.chapter_title}` : ""}
                {citation.page_number != null ? ` · page ${citation.page_number}` : ""}
              </summary>
              <p className="whitespace-pre-wrap pb-2 text-neutral-300">{citation.text}</p>
            </details>
          ))}
        </div>
      )}
    </div>
  );
}
