import { useState } from "react";
import { askQuestion } from "./api.js";
import Message from "./components/Message.jsx";

export default function App() {
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    const text = question.trim();
    if (!text || loading) return;

    setMessages((previous) => [...previous, { role: "student", text }]);
    setQuestion("");
    setError("");
    setLoading(true);

    try {
      const result = await askQuestion(text);
      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          text: result.answer,
          found: result.found,
          citations: result.citations,
        },
      ]);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto flex h-dvh max-w-2xl flex-col px-4">
      <header className="border-b border-neutral-200 py-4">
        <h1 className="text-lg font-semibold tracking-tight text-neutral-900">EduSarthi</h1>
        <p className="text-sm text-neutral-500">
          Std X Science and Technology Part 1. Answers come only from the textbook, with page references.
        </p>
      </header>

      <main className="flex-1 space-y-6 overflow-y-auto py-6" aria-live="polite">
        {messages.length === 0 && (
          <div className="pt-16 text-center">
            <p className="text-base text-neutral-900">Ask a question about the textbook.</p>
            <p className="mt-2 text-sm text-neutral-500">
              For example: How were elements arranged in the periodic table?
            </p>
          </div>
        )}
        {messages.map((message, index) => (
          <Message key={index} {...message} />
        ))}
        {loading && <p className="text-sm text-neutral-500">Searching the textbook…</p>}
        {error && (
          <p role="alert" className="border-l-2 border-neutral-900 pl-3 text-sm text-neutral-900">
            {error}
          </p>
        )}
      </main>

      <form
        onSubmit={handleSubmit}
        className="flex gap-2 border-t border-neutral-200 bg-white py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
      >
        <label htmlFor="question" className="sr-only">
          Your question
        </label>
        <input
          id="question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          maxLength={500}
          placeholder="Type your question"
          autoComplete="off"
          className="min-h-11 flex-1 rounded-lg border border-neutral-300 bg-white px-3 text-base text-neutral-900 placeholder:text-neutral-400 focus:border-neutral-900 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading || question.trim().length < 3}
          className="min-h-11 rounded-lg bg-neutral-900 px-5 text-base font-medium text-white disabled:cursor-not-allowed disabled:bg-neutral-300"
        >
          Ask
        </button>
      </form>
    </div>
  );
}
