// Calls to the FastAPI backend. Each function returns the parsed JSON reply.
async function readJson(response) {
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `The server returned an error (${response.status}).`);
  }
  return response.json();
}

export async function askQuestion(question, bookId) {
  const response = await fetch("/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, book_id: bookId ?? null }),
  });
  return readJson(response);
}

export async function askFaq(question, bookId) {
  const response = await fetch("/faq/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, book_id: bookId ?? null }),
  });
  return readJson(response);
}

export async function getBooks() {
  return readJson(await fetch("/books"));
}
