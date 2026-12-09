import { useEffect, useRef, useState } from 'react';
import { io } from 'socket.io-client';
import './App.css';
import Crosshair from './Crosshair';

const BACKEND_URL = (
  import.meta.env.VITE_API_URL || 'http://localhost:5000'
).replace(/\/+$/, '');

const DEFAULT_ROOMS = ['general','random'];


function App() {
  const [isRegisterPage, setIsRegisterPage] = useState(false);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [token, setToken] = useState(() => localStorage.getItem('token') || '');
  const [currentUser, setCurrentUser] = useState(
    () => localStorage.getItem('username') || '',
  );
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [rooms, setRooms] = useState(DEFAULT_ROOMS);
  const [currentRoom, setCurrentRoom] = useState('general');
  const [customRoom, setCustomRoom] = useState('');
  const [messages, setMessages] = useState([]);
  const [messageInput, setMessageInput] = useState('');
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [connectionState, setConnectionState] = useState(() =>
    localStorage.getItem('token') ? 'connecting' : 'disconnected',
  );
  const [deletingMessageIds, setDeletingMessageIds] = useState(() => new Set());

  const socketRef = useRef(null);
  const messagesEndRef = useRef(null);
  const currentRoomRef = useRef(currentRoom);
  const activeRoomRef = useRef(null);
  const loadedRoomRef = useRef(null);
  const deleteTimeoutsRef = useRef(new Map());

  useEffect(() => {
    currentRoomRef.current = currentRoom;
  }, [currentRoom]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(
    () => () => {
      deleteTimeoutsRef.current.forEach((timeout) => clearTimeout(timeout));
      deleteTimeoutsRef.current.clear();
    },
    [],
  );

  useEffect(() => {
    if (!token) return undefined;

    const socket = io(BACKEND_URL, {
      transports: ['websocket', 'polling'],
    });
    socketRef.current = socket;

    socket.on('connect', () => {
      setConnectionState('connected');
      setError('');

      const room = loadedRoomRef.current;
      if (room) {
        socket.emit('join', { room });
        activeRoomRef.current = room;
      }
    });

    socket.on('disconnect', () => {
      setConnectionState('disconnected');
    });

    socket.on('connect_error', (socketError) => {
      setConnectionState('disconnected');
      setError(`Chat connection failed: ${socketError.message}`);
    });

    socket.on('receive_message', (message) => {
      if (message.room !== currentRoomRef.current) return;
      setMessages((currentMessages) => [...currentMessages, message]);
    });

    socket.on('message_deleted', ({ message_id: messageId } = {}) => {
      if (messageId == null) return;

      const messageKey = String(messageId);
      setMessages((currentMessages) =>
        currentMessages.filter(
          (message) => String(message.message_id) !== messageKey,
        ),
      );
      const timeout = deleteTimeoutsRef.current.get(messageKey);
      if (timeout) clearTimeout(timeout);
      deleteTimeoutsRef.current.delete(messageKey);
      setDeletingMessageIds((currentIds) => {
        const nextIds = new Set(currentIds);
        nextIds.delete(messageKey);
        return nextIds;
      });
    });

    return () => {
      const activeRoom = activeRoomRef.current;
      if (activeRoom) socket.emit('leave', { room: activeRoom });
      socket.disconnect();
      socketRef.current = null;
      activeRoomRef.current = null;
      loadedRoomRef.current = null;
    };
  }, [token]);

  useEffect(() => {
    const previousRoom = activeRoomRef.current;
    if (previousRoom && previousRoom !== currentRoom) {
      socketRef.current?.emit('leave', { room: previousRoom });
      activeRoomRef.current = null;
    }

    loadedRoomRef.current = null;

    if (!token) {
      return undefined;
    }

    const controller = new AbortController();
    let active = true;
    const room = currentRoom;

    const loadMessages = async () => {
      setIsLoadingMessages(true);
      try {
        const response = await fetch(
          `${BACKEND_URL}/api/messages/${encodeURIComponent(room)}`,
          {
            headers: { Authorization: `Bearer ${token}` },
            signal: controller.signal,
          },
        );

        if (response.status === 401 || response.status === 422) {
          localStorage.removeItem('token');
          localStorage.removeItem('username');
          setToken('');
          setCurrentUser('');
          setMessages([]);
          setConnectionState('disconnected');
          setError('Your session expired. Please sign in again.');
          return;
        }

        const data = await response.json().catch(() => ({}));
        if (!response.ok) {
          throw new Error(data.error || 'Could not load this room.');
        }
        if (!Array.isArray(data)) {
          throw new Error('The server returned an invalid message history.');
        }
        if (!active) return;

        setMessages(data);
        loadedRoomRef.current = room;
        const socket = socketRef.current;
        if (socket?.connected) {
          socket.emit('join', { room });
          activeRoomRef.current = room;
        }
      } catch (loadError) {
        if (active && loadError.name !== 'AbortError') {
          setError(loadError.message || 'Could not load this room.');
        }
      } finally {
        if (active) setIsLoadingMessages(false);
      }
    };

    loadMessages();
    return () => {
      active = false;
      controller.abort();
    };
  }, [currentRoom, token]);

  const handleAuthSubmit = async (event) => {
    event.preventDefault();
    setError('');
    setNotice('');
    setIsSubmitting(true);

    const endpoint = isRegisterPage ? 'register' : 'login';
    try {
      const response = await fetch(`${BACKEND_URL}/api/${endpoint}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: username.trim(), password }),
      });
      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        setError(data.error || data.message || 'Authentication failed.');
        return;
      }

      if (isRegisterPage) {
        setIsRegisterPage(false);
        setPassword('');
        setNotice('Your account is ready. Sign in to join the conversation.');
        return;
      }

      localStorage.setItem('token', data.token);
      localStorage.setItem('username', data.username || username.trim());
      setMessages([]);
      setConnectionState('connecting');
      setToken(data.token);
      setCurrentUser(data.username || username.trim());
      setPassword('');
    } catch {
      setError('Could not reach the server. Check that the backend is running.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRoomSwitch = (roomName) => {
    const room = roomName.trim();
    if (!room || room === currentRoom) {
      setCustomRoom('');
      return;
    }

    setRooms((currentRooms) =>
      currentRooms.includes(room) ? currentRooms : [...currentRooms, room],
    );
    setMessages([]);
    setError('');
    setMessageInput('');
    setCurrentRoom(room);
    setCustomRoom('');
  };

  const handleSendMessage = (event) => {
    event.preventDefault();
    const text = messageInput.trim();
    const socket = socketRef.current;

    if (!text || !socket?.connected) {
      if (!socket?.connected) setError('Reconnecting to chat. Please try again.');
      return;
    }

    socket.emit('send_message', {
      room: currentRoom,
      sender: currentUser,
      text,
    });
    setMessageInput('');
    setError('');
  };

  const handleDeleteMessage = (messageId) => {
    const socket = socketRef.current;
    if (messageId == null || !socket?.connected) {
      setError('Cannot delete this message while chat is disconnected.');
      return;
    }

    if (!window.confirm('Delete this message? This cannot be undone.')) return;

    const messageKey = String(messageId);
    setError('');
    setDeletingMessageIds((currentIds) => new Set(currentIds).add(messageKey));

    const timeout = setTimeout(() => {
      deleteTimeoutsRef.current.delete(messageKey);
      setDeletingMessageIds((currentIds) => {
        const nextIds = new Set(currentIds);
        nextIds.delete(messageKey);
        return nextIds;
      });
      setError('The message could not be deleted. Please try again.');
    }, 5000);
    deleteTimeoutsRef.current.set(messageKey, timeout);

    socket.emit('delete_message', {
      message_id: messageId,
      room: currentRoom,
      sender: currentUser,
    });
  };

  const handleLogout = () => {
    localStorage.removeItem('token');
    localStorage.removeItem('username');
    setToken('');
    setCurrentUser('');
    setMessages([]);
    deleteTimeoutsRef.current.forEach((timeout) => clearTimeout(timeout));
    deleteTimeoutsRef.current.clear();
    setDeletingMessageIds(new Set());
    setConnectionState('disconnected');
    setError('');
    setNotice('');
  };

  const toggleAuthMode = () => {
    setIsRegisterPage((isRegistering) => !isRegistering);
    setError('');
    setNotice('');
  };

  return (
    <div className="app-shell">
      <Crosshair
        color="#8f82b3"
        targetEffect="lock"
        showCoordinates
        clickPulse
      />
      <header className="topbar">
        <a className="brand" href="/" aria-label="VioletChat home">
          <span className="brand-mark" aria-hidden="true">
            v
          </span>
          <span>violet<span className="brand-light">chat</span></span>
        </a>

        {token ? (
          <div className="topbar-user">
            <span className={`connection-indicator ${connectionState}`}>
              <span className="connection-dot" />
              {connectionState === 'connected'
                ? 'Connected'
                : connectionState === 'connecting'
                  ? 'Connecting'
                  : 'Offline'}
            </span>
            <span className="user-avatar" aria-hidden="true">
              {currentUser.slice(0, 1).toUpperCase()}
            </span>
            <span className="topbar-username">{currentUser}</span>
            <button className="button button-quiet" onClick={handleLogout} type="button">
              Sign out
            </button>
          </div>
        ) : (
          <span className="topbar-caption">A little more connection.</span>
        )}
      </header>

      {!token ? (
        <main className="auth-page">
          <section className="auth-intro">
            <div className="app_name">
              
              REISHI
            </div>
            
            <h1 style={{ color:'#ffda89'}}>
              Good conversations
              <span style={{ color: '#ffda89' }}> start here.</span>
            </h1>
            <p className="auth-description">
              Find your corner, catch up with your people, and make room for the
              next great conversation.
            </p>
            <div className="conversation-preview" aria-hidden="true">
              <div className="preview-orbit orbit-one" />
              <div className="preview-orbit orbit-two" />
              <div className="preview-bubble bubble-one">
                <span className="preview-avatar avatar-lilac">M</span>
                <span className="preview-copy">
                  <strong>Maya</strong>
                  <span>you had to be there 😂</span>
                </span>
                <span className="preview-time">now</span>
              </div>
              <div className="preview-bubble bubble-two">
                <span className="preview-avatar avatar-peach">J</span>
                <span className="preview-copy">
                  <strong>Jordan</strong>
                  <span>That sounds like a plan.</span>
                </span>
                <span className="preview-time">2m</span>
              </div>
              <div className="preview-sparkle sparkle-one">✦</div>
              <div className="preview-sparkle sparkle-two">✳</div>
            </div>
          </section>

          <section className="auth-card" aria-labelledby="auth-title">
            <div className="auth-card-heading">
              <span className="auth-kicker">
                {isRegisterPage ? 'A fresh start' : 'Welcome back'}
              </span>
              <h2 id="auth-title">
                {isRegisterPage ? 'Create your account' : 'Sign in to REISHI'}
              </h2>
              <p>
                {isRegisterPage
                  ? 'It only takes a moment to get started.'
                  : 'Your conversations are right where you left them.'}
              </p>
            </div>

            {notice && (
              <p className="form-message success-message" role="status">
                {notice}
              </p>
            )}
            {error && (
              <p className="form-message error-message" role="alert">
                {error}
              </p>
            )}

            <form className="auth-form" onSubmit={handleAuthSubmit}>
              <label className="field-label" htmlFor="username">
                Username
                <input
                  autoComplete="username"
                  id="username"
                  name="username"
                  onChange={(event) => setUsername(event.target.value)}
                  placeholder="Your username"
                  required
                  value={username}
                />
              </label>
              <label className="field-label" htmlFor="password">
                Password
                <input
                  autoComplete={isRegisterPage ? 'new-password' : 'current-password'}
                  id="password"
                  name="password"
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Your password"
                  required
                  type="password"
                  value={password}
                />
              </label>
              <button className="button button-primary auth-submit" disabled={isSubmitting}>
                {isSubmitting
                  ? 'Please wait…'
                  : isRegisterPage
                    ? 'Create account'
                    : 'Sign in'}
                {!isSubmitting && <span aria-hidden="true">→</span>}
              </button>
            </form>

            <p className="auth-switch">
              {isRegisterPage ? 'Already have an account?' : 'New to REISHI?'}
              <button onClick={toggleAuthMode} type="button">
                {isRegisterPage ? 'Sign in' : 'Create an account'}
              </button>
            </p>
            <p className="auth-footnote">A welcoming space, one message at a time.</p>
          </section>
        </main>
      ) : (
        <div className="home_topbar">
          
            <span className='topbarname '>REISHI</span>
          
          
          <div className="topbar-user">
            <span className={`connection-indicator ${connectionState}`}>
              <span className="connection-dot" />
              {connectionState === 'connected'
                ? 'Connected'
                : connectionState === 'connecting'
                  ? 'Connecting'
                  : 'Offline'}
            </span>
            <span className="user-avatar" aria-hidden="true">
              {currentUser.slice(0, 1).toUpperCase()}
            </span>
            <span className="topbar-username">{currentUser}</span>
            <button className="button button-quiet" onClick={handleLogout} type="button">
              Sign out
            </button>
          </div>
          </div>
        
      )}
      
      {token && (
        <main className="chat-layout">
          <aside className="sidebar">
            <div className="sidebar-heading">
              <span className="sidebar-kicker">YOUR SPACE</span>
              <h1>Conversations</h1>
            </div>

            <div className="section-label">ROOMS</div>
            <nav aria-label="Chat rooms" className="room-list">
              {rooms.map((room) => (
                <button
                  aria-current={currentRoom === room ? 'page' : undefined}
                  className={`room-button${currentRoom === room ? ' active' : ''}`}
                  key={room}
                  onClick={() => handleRoomSwitch(room)}
                  type="button"
                >
                  <span className="room-hash">#</span>
                  <span>{room}</span>
                  {currentRoom === room && <span className="room-active-dot" />}
                </button>
              ))}
            </nav>

            <form
              className="new-room-form"
              onSubmit={(event) => {
                event.preventDefault();
                handleRoomSwitch(customRoom);
              }}
            >
              <label className="section-label" htmlFor="new-room">
                MAKE A ROOM
              </label>
              <div className="new-room-control">
                <input
                  id="new-room"
                  maxLength={100}
                  onChange={(event) => setCustomRoom(event.target.value)}
                  placeholder="e.g. book-club"
                  value={customRoom}
                />
                <button aria-label="Create room" type="submit">
                  +
                </button>
              </div>
            </form>

            <div className="sidebar-note">
              <span className="sidebar-note-icon" aria-hidden="true">✦</span>
              <p>Good things happen when we make time to talk.</p>
            </div>
          </aside>

          <section aria-label={`Room ${currentRoom}`} className="chat-panel">
            <header className="chat-heading">
              <div>
                <span className="room-overline">YOU’RE CHATTING IN</span>
                <h2><span className="heading-hash">#</span>{currentRoom}</h2>
              </div>
              <div className={`room-status ${connectionState}`}>
                <span className="connection-dot" />
                {connectionState === 'connected'
                  ? 'Live'
                  : connectionState === 'connecting'
                    ? 'Connecting'
                    : 'Reconnecting'}
              </div>
            </header>

            {error && (
              <div className="chat-error" role="alert">
                <span>{error}</span>
                <button aria-label="Dismiss error" onClick={() => setError('')} type="button">
                  ×
                </button>
              </div>
            )}

            <ol aria-label={`${currentRoom} messages`} aria-live="polite" className="message-list">
              {isLoadingMessages ? (
                <li className="empty-state">
                  <span className="empty-icon">✦</span>
                  <p>Loading your conversation…</p>
                </li>
              ) : messages.length === 0 ? (
                <li className="empty-state">
                  <span className="empty-icon">✦</span>
                  <h3>A quiet room, for now.</h3>
                  <p>Start the conversation with a little hello.</p>
                </li>
              ) : (
                messages.map((message, index) => {
                  const isOwnMessage = message.sender === currentUser;
                  return (
                    <li
                      className={`message-row${isOwnMessage ? ' own-message' : ''}`}
                      key={`${message.timestamp}-${message.sender}-${index}`}
                    >
                      {!isOwnMessage && (
                        <span className="message-avatar" aria-hidden="true">
                          {message.sender.slice(0, 1).toUpperCase()}
                        </span>
                      )}
                      <article className="message-bubble">
                        <div className="message-meta">
                          <strong>{isOwnMessage ? 'You' : message.sender}</strong>
                          {message.timestamp && <time>{message.timestamp}</time>}
                          {isOwnMessage && message.message_id != null && (
                            <button
                              aria-label="Delete message"
                              className="delete-message-button"
                              disabled={deletingMessageIds.has(
                                String(message.message_id),
                              )}
                              onClick={() =>
                                handleDeleteMessage(message.message_id)
                              }
                              title="Delete message"
                              type="button"
                            >
                              {deletingMessageIds.has(
                                String(message.message_id),
                              ) ? (
                                <span className="delete-pending" aria-hidden="true">
                                  …
                                </span>
                              ) : (
                                <svg
                                  aria-hidden="true"
                                  fill="none"
                                  viewBox="0 0 16 16"
                                >
                                  <path
                                    d="M3.5 4.5h9m-8 0 .5 8h5l.5-8m-4.5 0v-1h3v1m-2.5 2v4m2-4v4"
                                    stroke="currentColor"
                                    strokeLinecap="round"
                                    strokeLinejoin="round"
                                    strokeWidth="1.3"
                                  />
                                </svg>
                              )}
                            </button>
                          )}
                        </div>
                        <p>{message.text}</p>
                      </article>
                    </li>
                  );
                })
              )}
              <li aria-hidden="true" ref={messagesEndRef} />
            </ol>

            <form className="message-composer" onSubmit={handleSendMessage}>
              <label className="sr-only" htmlFor="message-input">
                Write a message to #{currentRoom}
              </label>
              <input
                autoComplete="off"
                id="message-input"
                maxLength={2000}
                onChange={(event) => setMessageInput(event.target.value)}
                placeholder={`Message #${currentRoom}`}
                value={messageInput}
              />
              <button
                aria-label="Send message"
                className="button button-send"
                disabled={!messageInput.trim() || connectionState !== 'connected'}
                type="submit"
              >
                <span>Send</span>
                <span aria-hidden="true">↗</span>
              </button>
            </form>
            <p className="composer-hint">Be kind. Make someone’s day.</p>
          </section>
        </main>
      )}

      <footer className="app-footer">
        <span>reishi</span>
        <span>Make room for good conversation.</span>
      </footer>
    </div>
  );
}

export default App;
