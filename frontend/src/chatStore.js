// Saves chat history in this browser only. Nothing is sent to a server.
// Storage can be blocked or full, so every read and write is wrapped in try/catch.
const STORAGE_KEY = "edusarthi.chats";

export function loadChats() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveChats(chats) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(chats));
  } catch {
    // Storage is blocked or full. Chats still work for this visit.
  }
}

export function makeChatId() {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}
