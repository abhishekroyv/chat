import { useEffect, useRef, useState } from 'react';

export default function CommandPalette({
  open,
  query,
  conversations,
  users,
  messages,
  onQueryChange,
  onClose,
  onSelectConversation,
  onStartDirect,
  onJumpToMessage,
}) {
  const inputRef = useRef(null);
  const [activeIndex, setActiveIndex] = useState(0);

  useEffect(() => {
    if (open) {
      requestAnimationFrame(() => inputRef.current?.focus());
    }
  }, [open]);

  if (!open) return null;

  const normalizedQuery = query.trim().toLowerCase();
  const chatResults = conversations.filter((conversation) =>
    `${conversation.name} ${conversation.room} ${conversation.last_message}`.toLowerCase().includes(normalizedQuery),
  ).slice(0, 5).map((conversation) => ({
    type: 'chat',
    key: `chat-${conversation.room}`,
    title: conversation.name || conversation.room,
    detail: conversation.kind === 'direct' ? 'Direct message' : 'Group chat',
    action: () => onSelectConversation(conversation),
  }));
  const peopleResults = users.filter((user) => user.username.toLowerCase().includes(normalizedQuery))
    .slice(0, 5).map((user) => ({
      type: 'person',
      key: `person-${user.username}`,
      title: user.username,
      detail: user.online ? 'Online · start a direct message' : 'Start a direct message',
      action: () => onStartDirect(user.username),
    }));
  const messageResults = messages.filter((message) => message.text.toLowerCase().includes(normalizedQuery))
    .slice(0, 5).map((message) => ({
      type: 'message',
      key: `message-${message.message_id}`,
      title: message.text,
      detail: `${message.sender} · current conversation`,
      action: () => onJumpToMessage(message.message_id),
    }));
  const results = [...chatResults, ...peopleResults, ...messageResults];
  const selectedIndex = results.length ? activeIndex % results.length : 0;

  const handleKeyDown = (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      onClose();
    } else if (event.key === 'ArrowDown' && results.length) {
      event.preventDefault();
      setActiveIndex((index) => (index + 1) % results.length);
    } else if (event.key === 'ArrowUp' && results.length) {
      event.preventDefault();
      setActiveIndex((index) => (index - 1 + results.length) % results.length);
    } else if (event.key === 'Enter' && results[selectedIndex]) {
      event.preventDefault();
      results[selectedIndex].action();
      onClose();
    }
  };

  return (
    <div className="command-overlay" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section aria-label="Command palette" aria-modal="true" className="command-palette" role="dialog">
        <label className="command-search">
          <span aria-hidden="true">⌕</span>
          <input
            autoComplete="off"
            onChange={(event) => onQueryChange(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Search chats, people, and messages"
            ref={inputRef}
            value={query}
          />
          <kbd>ESC</kbd>
        </label>
        <div className="command-results" role="listbox">
          {results.map((result, index) => (
            <button
              aria-selected={selectedIndex === index}
              className={`command-result${selectedIndex === index ? ' selected' : ''}`}
              key={result.key}
              onClick={() => { result.action(); onClose(); }}
              onMouseEnter={() => setActiveIndex(index)}
              role="option"
              type="button"
            >
              <span className={`command-result-icon ${result.type}`} aria-hidden="true">
                {result.type === 'chat' ? '◌' : result.type === 'person' ? '＋' : '↗'}
              </span>
              <span className="command-result-copy"><strong>{result.title}</strong><small>{result.detail}</small></span>
              <span className="command-result-arrow" aria-hidden="true">↵</span>
            </button>
          ))}
          {!results.length && <p className="command-empty">No matches yet. Search for a chat or person.</p>}
        </div>
        <footer className="command-footer"><span>↑↓ Navigate</span><span>↵ Open</span><span>Esc Close</span></footer>
      </section>
    </div>
  );
}