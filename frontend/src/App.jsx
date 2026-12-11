import { useCallback, useEffect, useRef, useState } from 'react';
import { io } from 'socket.io-client';
import './App.css';
import ChatWindow from './ChatWindow';
import CommandPalette from './CommandPalette';
import ConversationDrawer from './ConversationDrawer';
import NavigationRail from './NavigationRail';
import Sidebar from './Sidebar';

const BACKEND_URL = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');

async function apiRequest(path, token, options = {}) {
  const headers = { ...options.headers };
  if (token) headers.Authorization = `Bearer ${token}`;
  if (options.body && !(options.body instanceof FormData) && !headers['Content-Type']) {
    headers['Content-Type'] = 'application/json';
  }
  const response = await fetch(`${BACKEND_URL}${path}`, { ...options, headers });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.error || data.message || 'The request could not be completed');
    error.status = response.status;
    throw error;
  }
  return data;
}

function encodeAttachment(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result || '');
      resolve({
        filename: file.name,
        mime_type: file.type,
        data: dataUrl.split(',', 2)[1] || '',
      });
    };
    reader.onerror = () => reject(new Error(`Could not read ${file.name}`));
    reader.readAsDataURL(file);
  });
}

function AuthPage({ onSubmit, isRegisterPage, onToggle, error, notice, isSubmitting }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');

  const submit = async (event) => {
    event.preventDefault();
    const success = await onSubmit(username.trim(), password, isRegisterPage);
    if (success) {
      setPassword('');
      if (isRegisterPage) setUsername('');
    }
  };

  return (
    <main className="auth-screen">
      <section className="auth-panel">
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden="true">R</span>
          <span>reishi</span>
        </div>
        <p className="auth-kicker">A QUIETER KIND OF CONNECTION</p>
        <h1>{isRegisterPage ? 'Make room for good conversation.' : 'Good to have you back.'}</h1>
        <p className="auth-intro-copy">Private conversations, familiar faces, and the small moments worth sharing.</p>
        {error && <p className="auth-error" role="alert">{error}</p>}
        {notice && <p className="auth-notice" role="status">{notice}</p>}
        <form className="auth-form" onSubmit={submit}>
          <label htmlFor="username">Username
            <input autoComplete="username" id="username" maxLength={100} onChange={(event) => setUsername(event.target.value)} required value={username} />
          </label>
          <label htmlFor="password">Password
            <input autoComplete={isRegisterPage ? 'new-password' : 'current-password'} id="password" maxLength={256} onChange={(event) => setPassword(event.target.value)} required type="password" value={password} />
          </label>
          <button className="auth-submit" disabled={isSubmitting} type="submit">
            {isSubmitting ? 'Please wait…' : isRegisterPage ? 'Create account' : 'Sign in'}
            <span aria-hidden="true">↗</span>
          </button>
        </form>
        <p className="auth-toggle">
          {isRegisterPage ? 'Already have an account?' : 'New here?'}
          <button onClick={onToggle} type="button">{isRegisterPage ? 'Sign in' : 'Create an account'}</button>
        </p>
      </section>
      <aside className="auth-aside" aria-hidden="true">
        <span className="auth-aside-label">TODAY, IN YOUR CORNER</span>
        <div className="auth-note note-one"><span className="note-avatar">M</span><p><strong>Maya</strong><span>Made it home. Tea is on.</span></p><time>now</time></div>
        <div className="auth-note note-two"><span className="note-avatar note-avatar-alt">J</span><p><strong>Jordan</strong><span>Save me a seat for Sunday.</span></p><time>4m</time></div>
        <span className="auth-aside-caption">Make time for the people who make a place feel like yours.</span>
      </aside>
    </main>
  );
}

function ProfilePage({
  currentUser,
  profile,
  connectionState,
  isLoading,
  isSaving,
  onBack,
  onLogout,
  onSave,
}) {
  const [editing, setEditing] = useState(false);
  const [bio, setBio] = useState(profile?.bio || '');
  const [editUsername, setEditUsername] = useState(profile?.username || currentUser);
  const isConnected = connectionState === 'connected';
  const username = profile?.username || currentUser;
  const lastSeen = profile?.last_seen
    ? new Date(profile.last_seen).toLocaleString()
    : 'Not available';

  const handleCancel = () => {
    setBio(profile?.bio || '');
    setEditUsername(profile?.username || currentUser);
    setEditing(false);
  };

  const handleSave = async (event) => {
    event.preventDefault();
    const saved = await onSave(editUsername.trim(), bio.trim());
    if (saved) {
      setBio(bio.trim());
      setEditUsername(editUsername.trim());
      setEditing(false);
    }
  };

  return (
    <main className="chat-window profile-page">
      <header className="profile-header">
        <button aria-label="Back to chats" className="profile-back" onClick={onBack} type="button">‹</button>
        <div>
          <p>YOUR ACCOUNT</p>
          <h1>Profile</h1>
        </div>
      </header>
      <div className="profile-content">
        <section className="profile-card" aria-labelledby="profile-name">
          <div className="profile-identity">
            <span className="profile-avatar" aria-hidden="true">
              {(username || '?').slice(0, 1).toUpperCase()}
            </span>
            <h2 id="profile-name">{username || 'Your profile'}</h2>
            <p>Personal account</p>
          </div>
          <div className="profile-details">
            {!editing && (
              <div className="profile-detail">
                <span>Username</span>
                <strong>{isLoading ? 'Loading…' : profile?.username || 'Unavailable'}</strong>
              </div>
            )}
            <div className="profile-detail">
              <span>Connection</span>
              <strong className="profile-connection">
                <i className={isConnected ? 'online' : ''} />
                {isConnected ? 'Connected' : connectionState === 'connecting' ? 'Connecting' : 'Offline'}
              </strong>
            </div>
            {!isConnected && (
              <div className="profile-detail">
                <span>Last active</span>
                <strong>{lastSeen}</strong>
              </div>
            )}
          </div>
          {editing ? (
            <form className="profile-edit-form" onSubmit={handleSave}>
              <label htmlFor="profile-username">Username</label>
              <input
                autoComplete="username"
                id="profile-username"
                maxLength={100}
                onChange={(event) => setEditUsername(event.target.value)}
                required
                value={editUsername}
              />
              <label htmlFor="profile-bio">Bio</label>
              <textarea
                id="profile-bio"
                maxLength={500}
                onChange={(event) => setBio(event.target.value)}
                placeholder="A little about you…"
                rows={4}
                value={bio}
              />
              <span className="profile-bio-count">{bio.length}/500</span>
              <div className="profile-edit-actions">
                <button className="profile-save" disabled={isSaving || isLoading} type="submit">
                  {isSaving ? 'Saving…' : 'Save changes'}
                </button>
                <button className="profile-cancel" disabled={isSaving} onClick={handleCancel} type="button">Cancel</button>
              </div>
            </form>
          ) : (
            <section className="profile-bio">
              <h3>Bio</h3>
              <p>{profile?.bio || 'No bio added yet.'}</p>
              <button className="profile-edit" disabled={isLoading} onClick={() => setEditing(true)} type="button">
                  




                  
                Edit profile
              </button>
            </section>
          )}
          <button className="profile-logout" onClick={onLogout} type="button">Sign out</button>
        </section>
      </div>
    </main>
  );
}

function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('reishi-theme') || 'light');
  const [isRegisterPage, setIsRegisterPage] = useState(false);
  const [token, setToken] = useState(() => localStorage.getItem('token') || '');
  const [currentUser, setCurrentUser] = useState(() => localStorage.getItem('username') || '');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [connectionState, setConnectionState] = useState(token ? 'connecting' : 'disconnected');
  const [profile, setProfile] = useState(null);
  const [profileLoading, setProfileLoading] = useState(Boolean(token));
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [conversations, setConversations] = useState([]);
  const [activeRoom, setActiveRoom] = useState('');
  const [messages, setMessages] = useState([]);
  const [directoryUsers, setDirectoryUsers] = useState([]);
  const [directorySearch, setDirectorySearch] = useState('');
  const [onlineUsers, setOnlineUsers] = useState([]);
  const [typingUsers, setTypingUsers] = useState([]);
  const [replyTarget, setReplyTarget] = useState(null);
  const [mobileView, setMobileView] = useState('sidebar');
  const [commandOpen, setCommandOpen] = useState(false);
  const [commandQuery, setCommandQuery] = useState('');
  const [commandUsers, setCommandUsers] = useState([]);
  const [infoOpen, setInfoOpen] = useState(false);
  const [pinnedMessages, setPinnedMessages] = useState({});
  const [copyNotice, setCopyNotice] = useState('');
  const copyNoticeTimeoutRef = useRef(null);

  const socketRef = useRef(null);
  const roomRef = useRef('');
  const joinedRoomRef = useRef('');
  const typingTimersRef = useRef(new Map());
  const loadedLastMessageRef = useRef(null);
  const readCursorsRef = useRef(new Map());
  const typingTimeoutRef = useRef(null);
  const attachmentUrlCacheRef = useRef(new Map());
  const attachmentObjectUrlsRef = useRef(new Set());

  const activeConversation = conversations.find((item) => item.room === activeRoom) || null;

  const hydrateMessage = useCallback(async (message) => {
    if (!message.attachments?.length) return message;
    const attachments = await Promise.all(message.attachments.map(async (attachment) => {
      const cachedUrl = attachmentUrlCacheRef.current.get(attachment.attachment_id);
      if (cachedUrl) return { ...attachment, preview_url: cachedUrl };
      try {
        const response = await fetch(`${BACKEND_URL}${attachment.url}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) return { ...attachment, preview_url: '' };
        const objectUrl = URL.createObjectURL(await response.blob());
        attachmentUrlCacheRef.current.set(attachment.attachment_id, objectUrl);
        attachmentObjectUrlsRef.current.add(objectUrl);
        return { ...attachment, preview_url: objectUrl };
      } catch {
        return { ...attachment, preview_url: '' };
      }
    }));
    return { ...message, attachments };
  }, [token]);

  const hydrateMessages = useCallback(
    (items) => Promise.all(items.map(hydrateMessage)),
    [hydrateMessage],
  );

  useEffect(() => {
    localStorage.setItem('reishi-theme', theme);
  }, [theme]);

  useEffect(() => {
    if (!token) return undefined;
    let active = true;
    const loadProfile = async () => {
      try {
        const data = await apiRequest('/api/profile', token);
        if (!active) return;
        setProfile(data);
      } catch (loadError) {
        if (active) setError(loadError.message);
      } finally {
        if (active) setProfileLoading(false);
      }
    };
    loadProfile();
    return () => { active = false; };
  }, [token]);

  useEffect(() => () => {
    if (copyNoticeTimeoutRef.current) clearTimeout(copyNoticeTimeoutRef.current);
  }, []);

  useEffect(() => {
    const handleShortcut = (event) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        setCommandQuery('');
        setCommandOpen(true);
      } else if (event.key === 'Escape') {
        setCommandOpen(false);
      }
    };
    window.addEventListener('keydown', handleShortcut);
    return () => window.removeEventListener('keydown', handleShortcut);
  }, []);

  useEffect(() => {
    if (!commandOpen || !commandQuery.trim() || !token) return undefined;
    let active = true;
    const timeout = setTimeout(() => {
      apiRequest(`/api/users?search=${encodeURIComponent(commandQuery.trim())}`, token)
        .then((items) => { if (active) setCommandUsers(items); })
        .catch((loadError) => { if (active) setError(loadError.message); });
    }, 140);
    return () => {
      active = false;
      clearTimeout(timeout);
    };
  }, [commandOpen, commandQuery, token]);

  const stopTyping = useCallback((room = activeRoom) => {
    if (typingTimeoutRef.current) {
      clearTimeout(typingTimeoutRef.current);
      typingTimeoutRef.current = null;
    }
    const socket = socketRef.current;
    if (socket?.connected && room) socket.emit('stop_typing', { room });
  }, [activeRoom]);

  const handleTyping = useCallback((isTyping) => {
    const socket = socketRef.current;
    if (!socket?.connected || !activeRoom) return;
    if (!isTyping) {
      stopTyping(activeRoom);
      return;
    }
    socket.emit('typing', { room: activeRoom });
    if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
    typingTimeoutRef.current = setTimeout(() => {
      socket.emit('stop_typing', { room: activeRoom });
      typingTimeoutRef.current = null;
    }, 2000);
  }, [activeRoom, stopTyping]);

  const refreshConversations = useCallback(async () => {
    if (!token) return [];
    const items = await apiRequest('/api/conversations', token);
    setConversations(items);
    setActiveRoom((current) => items.some((item) => item.room === current)
      ? current
      : items[0]?.room || '');
    return items;
  }, [token]);

  const logout = useCallback(() => {
    stopTyping(activeRoom);
    localStorage.removeItem('token');
    localStorage.removeItem('username');
    setToken('');
    setCurrentUser('');
    setProfile(null);
    setProfileOpen(false);
    setConversations([]);
    setMessages([]);
    setDirectoryUsers([]);
    setActiveRoom('');
    setOnlineUsers([]);
    setTypingUsers([]);
    setReplyTarget(null);
    setPinnedMessages({});
    setConnectionState('disconnected');
    setError('');
    setNotice('');
    for (const objectUrl of attachmentObjectUrlsRef.current) URL.revokeObjectURL(objectUrl);
    attachmentObjectUrlsRef.current.clear();
    attachmentUrlCacheRef.current.clear();
  }, [activeRoom, stopTyping]);

  const handleAuthSubmit = async (username, password, registerMode) => {
    setError('');
    setNotice('');
    setIsSubmitting(true);
    try {
      const data = await apiRequest(`/api/${registerMode ? 'register' : 'login'}`, '', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });
      if (registerMode) {
        setIsRegisterPage(false);
        setNotice('Account created. Sign in to continue.');
        return true;
      }
      localStorage.setItem('token', data.token);
      localStorage.setItem('username', data.username || username);
      setProfileLoading(true);
      setToken(data.token);
      setCurrentUser(data.username || username);
      setConnectionState('connecting');
      return true;
    } catch (authError) {
      setError(authError.message || 'Could not reach the server. Check that the backend is running.');
      return false;
    } finally {
      setIsSubmitting(false);
    }
  };

  useEffect(() => {
    if (!token) return undefined;
    let active = true;
    apiRequest('/api/conversations', token)
      .then((items) => {
        if (!active) return;
        setConversations(items);
        setActiveRoom((current) => items.some((item) => item.room === current)
          ? current
          : items[0]?.room || '');
      })
      .catch((loadError) => {
        if (!active) return;
        if (loadError.status === 401 || loadError.status === 422) logout();
        else setError(loadError.message);
      });
    return () => { active = false; };
  }, [logout, token]);

  useEffect(() => {
    if (!token || !directorySearch.trim()) return undefined;
    let active = true;
    const timeout = setTimeout(() => {
      apiRequest(`/api/users?search=${encodeURIComponent(directorySearch.trim())}`, token)
        .then((users) => { if (active) setDirectoryUsers(users); })
        .catch((loadError) => {
          if (!active) return;
          if (loadError.status === 401 || loadError.status === 422) logout();
          else setError(loadError.message);
        });
    }, 180);
    return () => {
      active = false;
      clearTimeout(timeout);
    };
  }, [directorySearch, logout, token]);

  useEffect(() => {
    if (!token) return undefined;
    const socket = io(BACKEND_URL || undefined, {
      auth: { token },
    });
    socketRef.current = socket;

    socket.on('connect', () => {
      setConnectionState('connected');
      setError('');
      if (roomRef.current) {
        const room = roomRef.current;
        socket.emit('join', { room }, (result) => {
          if (result?.error) setError(result.error);
          else {
            joinedRoomRef.current = room;
            if (loadedLastMessageRef.current != null) {
              socket.emit('mark_read', { room, message_id: loadedLastMessageRef.current });
            }
          }
        });
      }
    });
    socket.on('disconnect', () => {
      setConnectionState('disconnected');
      setOnlineUsers([]);
      setTypingUsers([]);
      joinedRoomRef.current = '';
    });
    socket.on('connect_error', (socketError) => {
      setConnectionState('disconnected');
      setError(`Chat connection failed: ${socketError.message}`);
    });
    socket.on('user_presence', ({ username, online, last_seen: lastSeen } = {}) => {
      if (!username) return;
      setDirectoryUsers((users) => users.map((user) => user.username === username
        ? { ...user, online, last_seen: lastSeen }
        : user));
      setConversations((items) => items.map((item) => item.username === username
        ? { ...item, online, last_seen: lastSeen }
        : item));
    });
    socket.on('room_presence', ({ room, users } = {}) => {
      if (room === roomRef.current) setOnlineUsers(Array.isArray(users) ? users : []);
    });
    socket.on('user_typing', ({ room, username } = {}) => {
      if (room !== roomRef.current || !username || username === currentUser) return;
      setTypingUsers((users) => users.includes(username) ? users : [...users, username]);
      const previous = typingTimersRef.current.get(username);
      if (previous) clearTimeout(previous);
      typingTimersRef.current.set(username, setTimeout(() => {
        setTypingUsers((users) => users.filter((user) => user !== username));
        typingTimersRef.current.delete(username);
      }, 2000));
    });
    socket.on('user_stopped_typing', ({ room, username } = {}) => {
      if (room !== roomRef.current || !username) return;
      const timeout = typingTimersRef.current.get(username);
      if (timeout) clearTimeout(timeout);
      typingTimersRef.current.delete(username);
      setTypingUsers((users) => users.filter((user) => user !== username));
    });
    socket.on('receive_message', (message) => {
      if (message.room !== roomRef.current) return;
      hydrateMessage(message).then((hydratedMessage) => {
        if (hydratedMessage.room !== roomRef.current) return;
        setMessages((items) => items.some((item) => item.message_id === hydratedMessage.message_id)
          ? items
          : [...items, hydratedMessage]);
      });
      setTypingUsers((users) => users.filter((user) => user !== message.sender));
    });
    socket.on('message_status', ({ room, statuses } = {}) => {
      if (room !== roomRef.current || !Array.isArray(statuses)) return;
      const updates = new Map(statuses.map((item) => [item.message_id, item.status]));
      setMessages((items) => items.map((item) => updates.has(item.message_id)
        ? { ...item, status: updates.get(item.message_id) }
        : item));
    });
    socket.on('reaction_updated', (reaction) => {
      if (reaction.room !== roomRef.current) return;
      setMessages((items) => items.map((item) => {
        if (item.message_id !== reaction.message_id) return item;
        const remaining = (item.reactions || []).filter((entry) => entry.emoji !== reaction.emoji);
        if (reaction.count > 0) {
          remaining.push({
            emoji: reaction.emoji,
            count: reaction.count,
            reacted: reaction.users?.includes(currentUser) || false,
          });
        }
        return { ...item, reactions: remaining };
      }));
    });
    socket.on('message_deleted', ({ message_id: messageId, room } = {}) => {
      if (room === roomRef.current) {
        setMessages((items) => items.filter((item) => item.message_id !== messageId));
        setPinnedMessages((items) => items[room]?.message_id === messageId
          ? { ...items, [room]: null }
          : items);
      }
    });
    socket.on('pinned_message', ({ room, pinned_message: pinnedMessage } = {}) => {
      if (!room) return;
      setPinnedMessages((items) => ({ ...items, [room]: pinnedMessage || null }));
    });
    socket.on('conversation_activity', () => {
      refreshConversations().catch((loadError) => setError(loadError.message));
    });

    const typingTimers = typingTimersRef.current;
    return () => {
      if (typingTimeoutRef.current) clearTimeout(typingTimeoutRef.current);
      for (const timeout of typingTimers.values()) clearTimeout(timeout);
      typingTimers.clear();
      socket.disconnect();
      socketRef.current = null;
      joinedRoomRef.current = '';
    };
  }, [currentUser, hydrateMessage, refreshConversations, token]);

  useEffect(() => {
    roomRef.current = activeRoom;
    loadedLastMessageRef.current = null;
    if (!token || !activeRoom) return undefined;

    let active = true;
    const controller = new AbortController();
    const previousRoom = joinedRoomRef.current;
    const socket = socketRef.current;
    if (previousRoom && previousRoom !== activeRoom && socket?.connected) {
      socket.emit('leave', { room: previousRoom });
      joinedRoomRef.current = '';
    }
    apiRequest(`/api/messages/${encodeURIComponent(activeRoom)}`, token, { signal: controller.signal })
      .then(async (rawItems) => {
        const items = await hydrateMessages(rawItems);
        if (!active) return;
        setMessages(items);
        const latestId = items.at(-1)?.message_id;
        loadedLastMessageRef.current = latestId ?? null;
        const currentSocket = socketRef.current;
        if (currentSocket?.connected) {
          currentSocket.emit('join', { room: activeRoom }, (result) => {
            if (!active) return;
            if (result?.error) {
              setError(result.error);
              return;
            }
            joinedRoomRef.current = activeRoom;
            if (latestId != null) currentSocket.emit('mark_read', { room: activeRoom, message_id: latestId });
          });
        }
      })
      .catch((loadError) => {
        if (!active || loadError.name === 'AbortError') return;
        if (loadError.status === 401 || loadError.status === 422) logout();
        else setError(loadError.message);
      });
    return () => {
      active = false;
      controller.abort();
    };
  }, [activeRoom, hydrateMessages, logout, token]);

  useEffect(() => {
    if (!token || !activeRoom) return undefined;
    let active = true;
    apiRequest(`/api/pinned/${encodeURIComponent(activeRoom)}`, token)
      .then((pinnedMessage) => {
        if (active) setPinnedMessages((items) => ({ ...items, [activeRoom]: pinnedMessage }));
      })
      .catch((loadError) => { if (active && loadError.status !== 404) setError(loadError.message); });
    return () => { active = false; };
  }, [activeRoom, token]);

  const handleSelectConversation = (conversation) => {
    setProfileOpen(false);
    if (conversation.room !== activeRoom) {
      stopTyping(activeRoom);
      setMessages([]);
      setReplyTarget(null);
      setOnlineUsers([]);
      setTypingUsers([]);
    }
    setActiveRoom(conversation.room);
    setInfoOpen(false);
    setMobileView('chat');
  };

  const handleStartDirect = async (username) => {
    setProfileOpen(false);
    try {
      const direct = await apiRequest(`/api/direct-messages/${encodeURIComponent(username)}`, token, { method: 'POST' });
      await refreshConversations();
      stopTyping(activeRoom);
      setMessages([]);
      setReplyTarget(null);
      setOnlineUsers([]);
      setTypingUsers([]);
      setActiveRoom(direct.room);
      setDirectorySearch('');
      setMobileView('chat');
      setError('');
    } catch (requestError) {
      setError(requestError.message);
    }
  };

  const handleCreateGroup = async (room) => {
    setProfileOpen(false);
    try {
      const group = await apiRequest('/api/group-rooms', token, {
        method: 'POST',
        body: JSON.stringify({ room }),
      });
      await refreshConversations();
      stopTyping(activeRoom);
      setMessages([]);
      setReplyTarget(null);
      setOnlineUsers([]);
      setTypingUsers([]);
      setActiveRoom(group.room);
      setMobileView('chat');
      setError('');
      return true;
    } catch (requestError) {
      setError(requestError.message);
      return false;
    }
  };

  const handleSendMessage = async (text, replyToId, files = []) => {
    const socket = socketRef.current;
    if (!socket?.connected || !activeRoom) {
      setError('Reconnecting. Your message has not been sent.');
      return false;
    }
    let attachments;
    try {
      attachments = await Promise.all(files.map(encodeAttachment));
    } catch (sendError) {
      setError(sendError.message);
      return false;
    }
    stopTyping(activeRoom);
    return new Promise((resolve) => {
      socket.emit('send_message', { room: activeRoom, text, reply_to_id: replyToId, attachments }, (result) => {
        if (result?.error) {
          setError(result.error);
          resolve(false);
          return;
        }
        setReplyTarget(null);
        setError('');
        resolve(true);
      });
    });
  };

  const handleMarkRead = useCallback((messageId) => {
    const socket = socketRef.current;
    const room = roomRef.current;
    const previousReadId = readCursorsRef.current.get(room) || 0;
    if (socket?.connected && room && messageId != null && messageId > previousReadId) {
      readCursorsRef.current.set(room, messageId);
      socket.emit('mark_read', { room, message_id: messageId });
      setConversations((items) => items.map((item) => item.room === room
        ? { ...item, unread_count: 0 }
        : item));
    }
  }, []);

  const handleDeleteMessage = (message) => {
    if (!window.confirm('Delete this message for everyone?')) return;
    socketRef.current?.emit('delete_message', {
      room: activeRoom,
      message_id: message.message_id,
    }, (result) => {
      if (result?.error) setError(result.error);
    });
  };

  const handleReaction = (messageId, emoji) => {
    socketRef.current?.emit('react_message', { room: activeRoom, message_id: messageId, emoji }, (result) => {
      if (result?.error) setError(result.error);
    });
  };

  const handlePinMessage = (message) => {
    const socket = socketRef.current;
    if (!socket?.connected) {
      setError('Reconnect before pinning messages.');
      return;
    }
    const isPinned = pinnedMessages[activeRoom]?.message_id === message.message_id;
    socket.emit(isPinned ? 'unpin_message' : 'pin_message', {
      room: activeRoom,
      message_id: message.message_id,
    }, (result) => {
      if (result?.error) setError(result.error);
    });
  };

  const handleCopyMessage = async (message) => {
    try {
      await navigator.clipboard.writeText(message.text);
      setCopyNotice('Message copied');
      if (copyNoticeTimeoutRef.current) clearTimeout(copyNoticeTimeoutRef.current);
      copyNoticeTimeoutRef.current = setTimeout(() => setCopyNotice(''), 1800);
    } catch {
      setError('Clipboard access is unavailable in this browser.');
    }
  };

  const toggleAuthMode = () => {
    setIsRegisterPage((value) => !value);
    setError('');
    setNotice('');
  };

  const handleDirectorySearch = (value) => {
    setDirectorySearch(value);
    if (!value.trim()) setDirectoryUsers([]);
  };

  const closeCommandPalette = () => {
    setCommandOpen(false);
    setCommandQuery('');
    setCommandUsers([]);
  };

  const handleCommandStartDirect = (username) => {
    closeCommandPalette();
    handleStartDirect(username);
  };

  const handleOpenProfile = () => {
    setProfileOpen(true);
    setInfoOpen(false);
    setMobileView('chat');
  };

  const handleSaveProfile = async (username, bio) => {
    setProfileSaving(true);
    const body = new FormData();
    body.append('bio', bio);
    body.append('username', username);
    try {
      const result = await apiRequest('/api/profile', token, {
        method: 'PUT',
        body,
      });
      setProfile(result.profile);
      setCurrentUser(result.profile.username);
      localStorage.setItem('username', result.profile.username);
      localStorage.setItem('token', result.token);
      setToken(result.token);
      setDirectorySearch('');
      setDirectoryUsers([]);
      setCommandUsers([]);
      setError('');
      try {
        setConversations(await apiRequest('/api/conversations', result.token));
      } catch (refreshError) {
        setError(`Username changed, but conversations could not refresh: ${refreshError.message}`);
      }
      return true;
    } catch (saveError) {
      if (saveError.status === 401 || saveError.status === 422) logout();
      else setError(saveError.message);
      return false;
    } finally {
      setProfileSaving(false);
    }
  };

  const handleOpenChats = () => {
    setProfileOpen(false);
    setMobileView('sidebar');
  };

  const jumpToMessage = (messageId) => {
    closeCommandPalette();
    setMobileView('chat');
    requestAnimationFrame(() => {
      document.getElementById(`message-${messageId}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
  };

  if (!token) {
    return (
      <div className="theme-root" data-theme={theme}>
        <AuthPage
          error={error}
          isRegisterPage={isRegisterPage}
          isSubmitting={isSubmitting}
          notice={notice}
          onSubmit={handleAuthSubmit}
          onToggle={toggleAuthMode}
        />
      </div>
    );
  }

  return (
    <div className={`messenger-shell ${mobileView === 'chat' ? 'show-chat' : 'show-sidebar'}`} data-theme={theme}>
      <div className={`messenger-layout${infoOpen && !profileOpen ? ' with-info' : ''}`}>
        <NavigationRail
          currentUser={currentUser}
          onOpenChats={handleOpenChats}
          onOpenCommands={() => { setCommandQuery(''); setCommandOpen(true); }}
          onOpenProfile={handleOpenProfile}
          profileActive={profileOpen}
        />
        <Sidebar
          activeRoom={activeRoom}
          conversations={conversations}
          currentUser={currentUser}
          mobileHidden={mobileView === 'chat'}
          onLogout={logout}
          onToggleTheme={() => setTheme((value) => value === 'light' ? 'dark' : 'light')}
          onCreateGroup={handleCreateGroup}
          onSearchChange={handleDirectorySearch}
          onSelectConversation={handleSelectConversation}
          onStartDirect={handleStartDirect}
          search={directorySearch}
          theme={theme}
          users={directoryUsers}
        />
        {profileOpen ? (
          <ProfilePage
            key={profile?.username || 'profile-pending'}
            connectionState={connectionState}
            currentUser={currentUser}
            isLoading={profileLoading}
            isSaving={profileSaving}
            onBack={handleOpenChats}
            onLogout={logout}
            onSave={handleSaveProfile}
            profile={profile}
          />
        ) : (
          <ChatWindow
            key={activeRoom}
            connectionState={connectionState}
            conversation={activeConversation}
            currentUser={currentUser}
            messages={messages}
            onCopy={handleCopyMessage}
            onBack={() => setMobileView('sidebar')}
            onPinMessage={handlePinMessage}
            onToggleInfo={() => setInfoOpen((value) => !value)}
            onCancelReply={() => setReplyTarget(null)}
            onDelete={handleDeleteMessage}
            onMarkRead={handleMarkRead}
            onReact={handleReaction}
            onReply={setReplyTarget}
            onSendMessage={handleSendMessage}
            onTyping={handleTyping}
            onlineUsers={onlineUsers}
            replyTarget={replyTarget}
            pinnedMessage={pinnedMessages[activeRoom] || null}
            typingUsers={typingUsers}
          />
        )}
        {infoOpen && !profileOpen && (
          <ConversationDrawer
            conversation={activeConversation}
            messages={messages}
            onClose={() => setInfoOpen(false)}
            onlineUsers={onlineUsers}
          />
        )}
      </div>
      {error && (
        <div className="app-toast" role="alert">
          <span>{error}</span>
          <button aria-label="Dismiss message" onClick={() => setError('')} type="button">×</button>
        </div>
      )}
      {copyNotice && <div className="copy-toast" role="status">{copyNotice}</div>}
      <CommandPalette
        conversations={conversations}
        messages={messages}
        onClose={closeCommandPalette}
        onJumpToMessage={jumpToMessage}
        onQueryChange={setCommandQuery}
        onSelectConversation={handleSelectConversation}
        onStartDirect={handleCommandStartDirect}
        open={commandOpen}
        query={commandQuery}
        users={commandUsers}
      />
<<<<<<< HEAD
=======

      
         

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
                  <strong>Sakilla</strong>
                  <span>DONT BE SORRY BE BETTER</span>
                </span>
                <span className="preview-time">now</span>
              </div>
              <div className="preview-bubble bubble-two">
                <span className="preview-avatar avatar-peach">J</span>
                <span className="preview-copy">
                  <strong>Jordan</strong>
                  <span>IM VENGENCE IM DARK IM BATMAN </span>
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
              <div className="chat-heading-room">
                <div>
                  <span className="room-overline">YOU’RE CHATTING IN</span>
                  <h2><span className="heading-hash">#</span>{currentRoom}</h2>
                </div>
                {onlineUsers.length > 0 && (
                  <div className="room-presence" title={onlineUsers.join(', ')}>
                    <span className="presence-dot" />
                    <span>{onlineUsers.length} here</span>
                    <span aria-hidden="true" className="presence-avatars">
                      {onlineUsers.slice(0, 3).map((user) => (
                        <span className="presence-avatar" key={user}>
                          {user.slice(0, 1).toUpperCase()}
                        </span>
                      ))}
                    </span>
                  </div>
                )}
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
              <p aria-live="polite" className="typing-indicator">
              {typingUsers.length === 1
                ? `${typingUsers[0]} is typing…`
                : typingUsers.length > 1
                  ? `${typingUsers.slice(0, 2).join(' and ')} are typing…`
                  : ''}
            </p>
            </ol>

            <form className="message-composer" onSubmit={handleSendMessage}>
              <label className="sr-only" htmlFor="message-input">
                Write a message to #{currentRoom}
                
              </label>
              
              <input
                autoComplete="off"
                id="message-input"
                maxLength={2000}
                onChange={handleMessageInputChange}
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
           
          </section>
        </main>
      )}

      <footer className="app-footer">
        <span>Reishi</span>
        <span>Make room for good conversation.</span>
      </footer>

>>>>>>> origin/main
    </div>
  );
}
  







export default App;