const QUICK_REACTIONS = ['❤️', '👍', '😂', '🔥'];

function formatMessageTime(value) {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
}

function Receipt({ status }) {
  const label = status === 'read'
    ? 'Read'
    : status === 'delivered'
      ? 'Delivered'
      : 'Sent';
  return (
    <span className={`message-receipt ${status === 'read' ? 'read' : ''}`} title={label} aria-label={label}>
      {status === 'sent' ? '✓' : '✓✓'}
    </span>
  );
}

export default function MessageBubble({
  message,
  isOwn,
  groupStart,
  onReply,
  onDelete,
  onReact,
  onCopy,
  onPin,
  pinned,
  onJumpToReply,
}) {
  return (
    <article id={`message-${message.message_id}`} className={`message-row${isOwn ? ' own-message' : ''}${groupStart ? ' group-start' : ''}`}>
      {!isOwn && <span className="message-avatar" aria-hidden="true">{(message.sender || '?').slice(0, 1).toUpperCase()}</span>}
      <div className="message-content">
        <div className="message-bubble">
          {message.reply_to_id != null && (
            <button className="quoted-message" onClick={() => onJumpToReply(message.reply_to_id)} type="button">
              <strong>{message.reply_sender || 'Message'}</strong>
              <span>{message.reply_text || 'Original message'}</span>
            </button>
          )}
          {!isOwn && groupStart && <strong className="message-sender">{message.sender}</strong>}
          {message.text && <p>{message.text}</p>}
          {message.attachments?.map((attachment) => (
            <div className="message-attachment" key={attachment.attachment_id}>
              {attachment.mime_type.startsWith('image/') && attachment.preview_url ? (
                <a href={attachment.preview_url} target="_blank" rel="noreferrer">
                  <img alt={attachment.filename} src={attachment.preview_url} />
                </a>
              ) : attachment.mime_type.startsWith('audio/') && attachment.preview_url ? (
                <audio aria-label={`Voice note from ${message.sender}`} controls src={attachment.preview_url} />
              ) : (
                <a className="message-file-link" href={attachment.preview_url || undefined} rel="noreferrer" target="_blank">
                  <span aria-hidden="true">↗</span>
                  <span>{attachment.filename}</span>
                  <small>{Math.max(1, Math.round(attachment.size / 1024))} KB</small>
                </a>
              )}
            </div>
          ))}
          <footer className="message-meta">
            <time dateTime={message.timestamp}>{formatMessageTime(message.timestamp)}</time>
            {isOwn && <Receipt status={message.status || 'sent'} />}
          </footer>
        </div>
        <div className="message-tools" aria-label="Message actions">
          {QUICK_REACTIONS.map((emoji) => (
            <button
              aria-label={`React with ${emoji}`}
              className="quick-reaction"
              key={emoji}
              onClick={() => onReact(message.message_id, emoji)}
              type="button"
            >
              {emoji}
            </button>
          ))}
          <button aria-label="Reply to message" className="message-tool" onClick={() => onReply(message)} title="Reply" type="button">↶</button>
          <button aria-label="Copy message" className="message-tool" onClick={() => onCopy(message)} title="Copy" type="button">⧉</button>
          <button aria-label={pinned ? 'Unpin message' : 'Pin message'} className={`message-tool pin-tool${pinned ? ' pinned' : ''}`} onClick={() => onPin(message)} title={pinned ? 'Unpin' : 'Pin'} type="button">⌖</button>
          {isOwn && <button aria-label="Delete message" className="message-tool delete-tool" onClick={() => onDelete(message)} title="Delete" type="button">×</button>}
        </div>
        {message.reactions?.length > 0 && (
          <div className="reaction-list" aria-label="Message reactions">
            {message.reactions.map((reaction) => (
              <button
                aria-pressed={reaction.reacted}
                className={`reaction-pill${reaction.reacted ? ' reacted' : ''}`}
                key={reaction.emoji}
                onClick={() => onReact(message.message_id, reaction.emoji)}
                title={`${reaction.count} reaction${reaction.count === 1 ? '' : 's'}`}
                type="button"
              >
                <span>{reaction.emoji}</span><small>{reaction.count}</small>
              </button>
            ))}
          </div>
        )}
      </div>
    </article>
  );
}