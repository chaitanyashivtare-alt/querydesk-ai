// One chat message. Student questions and assistant answers share this component.
export default function Message({ role, text, found, citations = [] }) {
  if (role === "student") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] rounded-2xl bg-neutral-900 px-4 py-2 text-white">{text}</p>
      </div>
    );
  }

  return (
    <div className="max-w-[92%] space-y-3">
      <p className={`whitespace-pre-wrap leading-relaxed ${found ? "text-neutral-900" : "text-neutral-500"}`}>
        {text}
      </p>

      {citations.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-medium uppercase tracking-wide text-neutral-500">Sources</p>
          {citations.map((citation) => (
            <details key={citation.chunk_id} className="border-l-2 border-neutral-200 pl-3 text-sm">
              <summary className="min-h-11 cursor-pointer py-2 text-neutral-900">
                {citation.chapter_number ? `Lesson ${citation.chapter_number}` : "Lesson unknown"}
                {citation.chapter_title ? `: ${citation.chapter_title}` : ""} · page {citation.page_number}
              </summary>
              <p className="whitespace-pre-wrap pb-2 text-neutral-600">{citation.text}</p>
            </details>
          ))}
        </div>
      )}
    </div>
  );
}
