function formatLastSeen(value) {
  if (!value) return 'Last seen unavailable';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? 'Last seen unavailable' : `Last seen ${date.toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}`;
}

export default function ConversationDrawer({ conversation, onlineUsers, messages, onClose }) {
  if (!conversation) return null;
  const media = messages.flatMap((message) => message.attachments || []);
  const onlineCount = conversation.kind === 'direct'
    ? Number(conversation.online)
    : onlineUsers.length;

  return (
    <aside aria-label="Conversation information" className="conversation-drawer">
      <header className="drawer-header">
        <strong>Details</strong>
        <button aria-label="Close details" onClick={onClose} type="button">×</button>
      </header>
      <div className="drawer-profile">
        <span className={`drawer-avatar${conversation.kind === 'group' ? ' group-avatar' : ''}`}>
          {conversation.kind === 'direct' ? (conversation.name || '?').slice(0, 1).toUpperCase() : '◎'}
        </span>
        <h2>{conversation.name || conversation.room}</h2>
        <p>{conversation.kind === 'direct'
          ? conversation.online ? 'Online now' : formatLastSeen(conversation.last_seen)
          : `${onlineCount} online in this group`}</p>
      </div>
      {conversation.kind === 'group' && onlineUsers.length > 0 && (
        <section className="drawer-section">
          <h3>HERE NOW <span>{onlineUsers.length}</span></h3>
          {onlineUsers.map((user) => <p className="drawer-person" key={user}><i />{user}</p>)}
        </section>
      )}
      <section className="drawer-section">
        <h3>SHARED MEDIA <span>{media.length}</span></h3>
        {media.length ? (
          <div className="drawer-media-grid">
            {media.map((item) => <span className="drawer-media-item" key={item.attachment_id}>{item.filename || item.name}</span>)}
          </div>
        ) : <p className="drawer-empty">Photos, files, and voice notes will collect here.</p>}
      </section>
      <section className="drawer-section drawer-about">
        <h3>ABOUT</h3>
        <p>{conversation.kind === 'direct' ? 'A private conversation between the two of you.' : 'A shared room for the group.'}</p>
      </section>
    </aside>
  );
}