// Chat history. Always visible on laptops; a drawer that opens from the menu button on phones.
export default function Sidebar({ chats, activeId, open, onNew, onSelect, onDelete, onClose }) {
  function confirmDelete(chat) {
    if (window.confirm(`Delete "${chat.title}"?`)) onDelete(chat.id);
  }

  return (
    <>
      {open && <div className="fixed inset-0 z-10 bg-black/30 md:hidden" onClick={onClose} aria-hidden="true" />}
      <aside
        className={`fixed inset-y-0 left-0 z-20 flex w-72 flex-col border-r border-neutral-200 bg-neutral-50 p-3 transition-transform md:static md:w-64 md:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <button
          type="button"
          onClick={onNew}
          className="min-h-11 rounded-lg border border-neutral-300 bg-white px-3 text-left text-sm font-medium text-neutral-900 hover:bg-neutral-100"
        >
          + New chat
        </button>

        <nav className="mt-4 flex-1 space-y-1 overflow-y-auto" aria-label="Chat history">
          {chats.length === 0 && <p className="px-2 py-2 text-sm text-neutral-500">No chats yet.</p>}
          {chats.map((chat) => (
            <div
              key={chat.id}
              className={`flex items-center rounded-lg ${
                chat.id === activeId ? "bg-neutral-200" : "hover:bg-neutral-100"
              }`}
            >
              <button
                type="button"
                onClick={() => onSelect(chat.id)}
                aria-current={chat.id === activeId ? "true" : undefined}
                className="min-h-11 min-w-0 flex-1 truncate px-3 text-left text-sm text-neutral-900"
              >
                {chat.title}
              </button>
              <button
                type="button"
                onClick={() => confirmDelete(chat)}
                aria-label={`Delete chat: ${chat.title}`}
                className="min-h-11 px-2 text-lg leading-none text-neutral-400 hover:text-neutral-900"
              >
                ×
              </button>
            </div>
          ))}
        </nav>
      </aside>
    </>
  );
}
