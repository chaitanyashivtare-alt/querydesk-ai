// Sends a question to the FastAPI backend and returns the parsed answer.
export async function askQuestion(question) {
  const response = await fetch("/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });

  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `The server returned an error (${response.status}).`);
  }
  return response.json();
}
