import { useEffect, useState } from "react";
import { askFaq, askQuestion, getBooks } from "./api.js";
import { loadChats, makeChatId, saveChats } from "./chatStore.js";
import Message from "./components/Message.jsx";
import Sidebar from "./components/Sidebar.jsx";

const TITLE_LENGTH = 40;

export default function App() {
  const [chats, setChats] = useState(() => loadChats());
  const [activeId, setActiveId] = useState(null); // null means a new, empty chat
  const [books, setBooks] = useState([]);
  const [selectedBookId, setSelectedBookId] = useState(null);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    saveChats(chats);
  }, [chats]);

  useEffect(() => {
    getBooks()
      .then((list) => {
        setBooks(list);
        setSelectedBookId((current) => current ?? list[0]?.id ?? null);
      })
      .catch(() => setError("The textbook list could not be loaded. Is the backend running?"));
  }, []);

  const sortedChats = [...chats].sort((a, b) => b.updatedAt - a.updatedAt);
  const activeChat = chats.find((chat) => chat.id === activeId) ?? null;
  const messages = activeChat ? activeChat.messages : [];
  const currentBookId = activeChat?.bookId ?? selectedBookId;

  function addMessage(chatId, message) {
    setChats((previous) =>
      previous.map((chat) =>
        chat.id === chatId
          ? { ...chat, messages: [...chat.messages, message], updatedAt: Date.now() }
          : chat
      )
    );
  }

  // Try the FAQ first for quick answers. If it has no match, or is unavailable, use the textbook.
  async function answerQuestion(text, bookId) {
    try {
      const faq = await askFaq(text, bookId);
      if (faq.found) {
        return {
          text: faq.answer,
          found: true,
          source: "faq",
          citations: [
            {
              chunk_id: faq.faq_id,
              chapter_number: faq.lesson_number,
              chapter_title: faq.lesson_title,
              page_number: faq.page_number,
              text: `Matched FAQ question: ${faq.question}\n\n${faq.answer}`,
            },
          ],
        };
      }
    } catch {
      // The FAQ could not be used. The textbook answer below still works.
    }
    const result = await askQuestion(text, bookId);
    return { text: result.answer, found: result.found, source: "textbook", citations: result.citations };
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const text = question.trim();
    if (!text || loading) return;

    let chatId = activeId;
    const bookId = currentBookId;
    const studentMessage = { role: "student", text };
    if (chatId === null) {
      chatId = makeChatId();
      const newChat = {
        id: chatId,
        bookId,
        title: text.slice(0, TITLE_LENGTH),
        messages: [studentMessage],
        updatedAt: Date.now(),
      };
      setChats((previous) => [newChat, ...previous]);
      setActiveId(chatId);
    } else {
      addMessage(chatId, studentMessage);
    }

    setQuestion("");
    setError("");
    setLoading(true);

    try {
      const result = await answerQuestion(text, bookId);
      addMessage(chatId, {
        role: "assistant",
        text: result.text,
        found: result.found,
        source: result.source,
        citations: result.citations,
      });
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  function startNewChat() {
    setActiveId(null);
    setError("");
    setSidebarOpen(false);
  }

  function selectChat(id) {
    setActiveId(id);
    setError("");
    setSidebarOpen(false);
  }

  function deleteChat(id) {
    setChats((previous) => previous.filter((chat) => chat.id !== id));
    if (activeId === id) setActiveId(null);
  }

  function chooseBook(id) {
    // Changing the book starts a new chat, so one chat always uses one book.
    setSelectedBookId(id);
    setActiveId(null);
    setError("");
  }

  return (
    <div className="flex h-dvh bg-neutral-950">
      <Sidebar
        chats={sortedChats}
        activeId={activeId}
        open={sidebarOpen}
        onNew={startNewChat}
        onSelect={selectChat}
        onDelete={deleteChat}
        onClose={() => setSidebarOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-neutral-800 px-4 py-3">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open chat history"
            className="min-h-11 rounded-lg px-2 text-neutral-100 hover:bg-neutral-800 md:hidden"
          >
            ☰
          </button>
          <div className="min-w-0 flex-1">
            <h1 className="text-lg font-semibold tracking-tight text-neutral-100">EduSarthi</h1>
            <p className="truncate text-sm text-neutral-400">Answers come only from the textbook, with page references.</p>
          </div>
          <label htmlFor="book" className="sr-only">
            Textbook
          </label>
          <select
            id="book"
            value={currentBookId ?? ""}
            onChange={(event) => chooseBook(event.target.value)}
            disabled={books.length === 0}
            className="min-h-11 max-w-[11rem] rounded-lg border border-neutral-700 bg-neutral-950 px-2 text-sm text-neutral-100 focus:border-neutral-100 focus:outline-none"
          >
            {books.map((book) => (
              <option key={book.id} value={book.id}>
                {book.title}
              </option>
            ))}
          </select>
        </header>

        <main className="mx-auto w-full max-w-2xl flex-1 space-y-6 overflow-y-auto px-4 py-6" aria-live="polite">
          {messages.length === 0 && (
            <div className="pt-16 text-center">
              <p className="text-base text-neutral-100">Ask a question about the textbook.</p>
              <p className="mt-2 text-sm text-neutral-400">
                For example: How were elements arranged in the periodic table?
              </p>
            </div>
          )}
          {messages.map((message, index) => (
            <Message key={index} {...message} />
          ))}
          {loading && <p className="text-sm text-neutral-400">Searching the textbook…</p>}
          {error && (
            <p role="alert" className="border-l-2 border-neutral-100 pl-3 text-sm text-neutral-100">
              {error}
            </p>
          )}
        </main>

        <form
          onSubmit={handleSubmit}
          className="mx-auto flex w-full max-w-2xl gap-2 border-t border-neutral-800 bg-neutral-950 px-4 py-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]"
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
            className="min-h-11 flex-1 rounded-lg border border-neutral-700 bg-neutral-950 px-3 text-base text-neutral-100 placeholder:text-neutral-400 focus:border-neutral-100 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || question.trim().length < 3}
            className="min-h-11 rounded-lg bg-neutral-100 px-5 text-base font-medium text-neutral-950 disabled:cursor-not-allowed disabled:bg-neutral-700 disabled:text-neutral-400"
          >
            Ask
          </button>
        </form>
      </div>
    </div>
  );
}
