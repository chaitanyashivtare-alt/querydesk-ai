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
    <div className="mx-auto flex min-h-screen max-w-3xl flex-col px-4 py-6">
      <header className="mb-4">
        <h1 className="text-2xl font-bold text-slate-900">EduSarthi</h1>
        <p className="text-sm text-slate-600">
          Ask about Std X Science and Technology Part 1. Answers come only from the textbook, with page references.
        </p>
      </header>

      <main className="flex-1 space-y-4 overflow-y-auto pb-4" aria-live="polite">
        {messages.length === 0 && (
          <p className="rounded-xl bg-white px-4 py-6 text-center text-slate-500 ring-1 ring-slate-200">
            Try: "How were elements arranged in the periodic table?"
          </p>
        )}
        {messages.map((message, index) => (
          <Message key={index} {...message} />
        ))}
        {loading && <p className="text-sm text-slate-500">Searching the textbook and writing an answer…</p>}
        {error && (
          <p role="alert" className="rounded-lg bg-red-50 px-4 py-2 text-sm text-red-700 ring-1 ring-red-200">
            {error}
          </p>
        )}
      </main>

      <form onSubmit={handleSubmit} className="sticky bottom-0 flex gap-2 bg-slate-50 pt-2">
        <label htmlFor="question" className="sr-only">
          Your question
        </label>
        <input
          id="question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          maxLength={500}
          placeholder="Type your question"
          className="flex-1 rounded-xl border border-slate-300 bg-white px-4 py-2 shadow-sm focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading || question.trim().length < 3}
          className="rounded-xl bg-indigo-600 px-5 py-2 font-medium text-white shadow-sm disabled:cursor-not-allowed disabled:opacity-50"
        >
          Ask
        </button>
      </form>
    </div>
  );
}
