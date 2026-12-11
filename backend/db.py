import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

try:
    import mysql.connector
except ImportError:
    mysql = None
else:
    mysql = mysql.connector


DB_PATH = Path(os.environ.get("DB_PATH", Path(__file__).with_name("chat.db")))
DB_HOST = os.environ.get("DB_HOST", "").strip()
DB_NAME = os.environ.get("DB_NAME", "test").strip()


def uses_mysql():
    return bool(DB_HOST)


def get_db_connection():
    if uses_mysql():
        if mysql is None:
            raise RuntimeError("Install mysql-connector-python to use MySQL/TiDB")
        config = {
            "host": DB_HOST,
            "port": int(os.environ.get("DB_PORT", 4000)),
            "user": os.environ.get("DB_USER", ""),
            "password": os.environ.get("DB_PASSWORD", ""),
            "database": DB_NAME,
            "connection_timeout": 10,
        }
        ssl_ca = os.environ.get("DB_SSL_CA")
        if ssl_ca:
            config["ssl_ca"] = ssl_ca
            config["ssl_verify_cert"] = True
            config["ssl_verify_identity"] = True
        return mysql.connect(**config)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def _cursor(connection):
    return connection.cursor(dictionary=True) if uses_mysql() else connection.cursor()


def _execute(cursor, query, params=()):
    if uses_mysql():
        query = query.replace("?", "%s")
    cursor.execute(query, params)


def _row_dict(row):
    return dict(row) if row is not None else None


def _columns(connection, table):
    cursor = _cursor(connection)
    if uses_mysql():
        cursor.execute(f"SHOW COLUMNS FROM `{table}`")
        columns = {row["Field"] for row in cursor.fetchall()}
    else:
        cursor.execute(f"PRAGMA table_info({table})")
        columns = {row["name"] for row in cursor.fetchall()}
    cursor.close()
    return columns


def _indexes(connection, table):
    cursor = _cursor(connection)
    if uses_mysql():
        cursor.execute(f"SHOW INDEX FROM `{table}`")
        indexes = {row["Key_name"] for row in cursor.fetchall()}
    else:
        cursor.execute(f"PRAGMA index_list({table})")
        indexes = {row["name"] for row in cursor.fetchall()}
    cursor.close()
    return indexes


def init_db():
    connection = get_db_connection()
    cursor = _cursor(connection)
    if uses_mysql():
        statements = [
            """CREATE TABLE IF NOT EXISTS users (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(255) NOT NULL UNIQUE,
                password_hash VARCHAR(255) NOT NULL,
                last_seen VARCHAR(50) NULL,
                bio TEXT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS messages (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                room VARCHAR(255) NOT NULL,
                sender VARCHAR(255) NOT NULL,
                text TEXT NOT NULL,
                timestamp VARCHAR(50) NOT NULL,
                status VARCHAR(16) NOT NULL DEFAULT 'sent',
                reply_to_id BIGINT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS direct_conversations (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                user_a VARCHAR(255) NOT NULL,
                user_b VARCHAR(255) NOT NULL,
                room VARCHAR(255) NOT NULL UNIQUE,
                created_at VARCHAR(50) NOT NULL,
                UNIQUE KEY unique_direct_pair (user_a, user_b)
            )""",
            """CREATE TABLE IF NOT EXISTS group_rooms (
                room VARCHAR(255) PRIMARY KEY,
                created_by VARCHAR(255) NOT NULL,
                created_at VARCHAR(50) NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS conversation_reads (
                username VARCHAR(255) NOT NULL,
                room VARCHAR(255) NOT NULL,
                last_read_message_id BIGINT NOT NULL DEFAULT 0,
                PRIMARY KEY (username, room)
            )""",
            """CREATE TABLE IF NOT EXISTS message_receipts (
                message_id BIGINT NOT NULL,
                recipient VARCHAR(255) NOT NULL,
                status VARCHAR(16) NOT NULL DEFAULT 'sent',
                delivered_at VARCHAR(50) NULL,
                read_at VARCHAR(50) NULL,
                PRIMARY KEY (message_id, recipient)
            )""",
            """CREATE TABLE IF NOT EXISTS message_reactions (
                message_id BIGINT NOT NULL,
                username VARCHAR(255) NOT NULL,
                emoji VARCHAR(32) NOT NULL,
                created_at VARCHAR(50) NOT NULL,
                UNIQUE KEY unique_message_reaction (message_id, username, emoji)
            )""",
            """CREATE TABLE IF NOT EXISTS message_attachments (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                room VARCHAR(255) NOT NULL,
                message_id BIGINT NOT NULL,
                uploaded_by VARCHAR(255) NOT NULL,
                filename VARCHAR(255) NOT NULL,
                mime_type VARCHAR(127) NOT NULL,
                data LONGBLOB NOT NULL,
                created_at VARCHAR(50) NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS pinned_messages (
                room VARCHAR(255) PRIMARY KEY,
                message_id BIGINT NOT NULL,
                pinned_by VARCHAR(255) NOT NULL,
                pinned_at VARCHAR(50) NOT NULL
            )""",
        ]
    else:
        statements = [
            """CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                last_seen TEXT,
                bio TEXT
            )""",
            """CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room TEXT NOT NULL,
                sender TEXT NOT NULL,
                text TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'sent',
                reply_to_id INTEGER
            )""",
            """CREATE TABLE IF NOT EXISTS direct_conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_a TEXT NOT NULL,
                user_b TEXT NOT NULL,
                room TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                UNIQUE(user_a, user_b)
            )""",
            """CREATE TABLE IF NOT EXISTS group_rooms (
                room TEXT PRIMARY KEY,
                created_by TEXT NOT NULL,
                created_at TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS conversation_reads (
                username TEXT NOT NULL,
                room TEXT NOT NULL,
                last_read_message_id INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (username, room)
            )""",
            """CREATE TABLE IF NOT EXISTS message_receipts (
                message_id INTEGER NOT NULL,
                recipient TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'sent',
                delivered_at TEXT,
                read_at TEXT,
                PRIMARY KEY (message_id, recipient)
            )""",
            """CREATE TABLE IF NOT EXISTS message_reactions (
                message_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                emoji TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(message_id, username, emoji)
            )""",
            """CREATE TABLE IF NOT EXISTS message_attachments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                room TEXT NOT NULL,
                message_id INTEGER NOT NULL,
                uploaded_by TEXT NOT NULL,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                data BLOB NOT NULL,
                created_at TEXT NOT NULL
            )""",
            """CREATE TABLE IF NOT EXISTS pinned_messages (
                room TEXT PRIMARY KEY,
                message_id INTEGER NOT NULL,
                pinned_by TEXT NOT NULL,
                pinned_at TEXT NOT NULL
            )""",
        ]

    for statement in statements:
        cursor.execute(statement)
    cursor.close()
    connection.commit()

    migrations = {
        "users": {
            "last_seen": "VARCHAR(50) NULL" if uses_mysql() else "TEXT",
            "bio": "TEXT NULL" if uses_mysql() else "TEXT",
        },
        "messages": {
            "status": "VARCHAR(16) NOT NULL DEFAULT 'sent'" if uses_mysql() else "TEXT NOT NULL DEFAULT 'sent'",
            "reply_to_id": "BIGINT NULL" if uses_mysql() else "INTEGER",
        },
    }
    cursor = _cursor(connection)
    for table, columns in migrations.items():
        existing = _columns(connection, table)
        for column, definition in columns.items():
            if column not in existing:
                cursor.execute(f"ALTER TABLE `{table}` ADD COLUMN `{column}` {definition}")
    indexes = (
        ("idx_messages_room_id", "messages", "room, id"),
        ("idx_direct_conversations_user_b", "direct_conversations", "user_b, user_a"),
        ("idx_conversation_reads_room_user", "conversation_reads", "room, username"),
        ("idx_message_receipts_recipient_status", "message_receipts", "recipient, status"),
        ("idx_message_reactions_message", "message_reactions", "message_id"),
        ("idx_message_attachments_message", "message_attachments", "message_id"),
    )
    for name, table, columns in indexes:
        if name not in _indexes(connection, table):
            cursor.execute(f"CREATE INDEX `{name}` ON `{table}` ({columns})")
    _execute(
        cursor,
        "UPDATE users SET last_seen = ? WHERE last_seen IS NULL",
        (datetime.now(timezone.utc).isoformat(),),
    )
    cursor.close()
    connection.commit()
    connection.close()


def create_user(username, password):
    connection = get_db_connection()
    cursor = _cursor(connection)
    try:
        _execute(
            cursor,
            "INSERT INTO users (username, password_hash, last_seen) VALUES (?, ?, ?)",
            (username, generate_password_hash(password), datetime.now(timezone.utc).isoformat()),
        )
        connection.commit()
        return True
    except Exception as error:
        connection.rollback()
        if (mysql is not None and isinstance(error, mysql.IntegrityError)) or isinstance(error, sqlite3.IntegrityError):
            return False
        raise
    finally:
        cursor.close()
        connection.close()


def verify_user(username, password):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(cursor, "SELECT password_hash FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    cursor.close()
    connection.close()
    return bool(user and check_password_hash(user["password_hash"], password))


def get_user_profile(username):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(cursor, "SELECT username, last_seen, bio FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    cursor.close()
    connection.close()
    return _row_dict(user) if user else None


def update_user_profile(username, new_username, bio):
    connection = get_db_connection()
    cursor = _cursor(connection)
    try:
        _execute(cursor, "SELECT 1 FROM users WHERE username = ?", (username,))
        if cursor.fetchone() is None:
            return False
        if new_username != username:
            _execute(cursor, "SELECT 1 FROM users WHERE username = ?", (new_username,))
            if cursor.fetchone() is not None:
                return "taken"

        _execute(
            cursor,
            "UPDATE users SET username = ?, bio = ? WHERE username = ?",
            (new_username, bio, username),
        )
        if new_username != username:
            _execute(
                cursor,
                "SELECT user_a, user_b FROM direct_conversations WHERE user_a = ? OR user_b = ?",
                (username, username),
            )
            direct_pairs = cursor.fetchall()
            for pair in direct_pairs:
                user_a = new_username if pair["user_a"] == username else pair["user_a"]
                user_b = new_username if pair["user_b"] == username else pair["user_b"]
                user_a, user_b = sorted((user_a, user_b), key=str.casefold)
                _execute(
                    cursor,
                    "UPDATE direct_conversations SET user_a = ?, user_b = ? WHERE user_a = ? AND user_b = ?",
                    (user_a, user_b, pair["user_a"], pair["user_b"]),
                )

            for table, column in (
                ("messages", "sender"),
                ("message_attachments", "uploaded_by"),
                ("group_rooms", "created_by"),
                ("conversation_reads", "username"),
                ("message_receipts", "recipient"),
                ("message_reactions", "username"),
                ("pinned_messages", "pinned_by"),
            ):
                _execute(
                    cursor,
                    f"UPDATE {table} SET {column} = ? WHERE {column} = ?",
                    (new_username, username),
                )




                

        connection.commit()
        return True
    except Exception as error:
        connection.rollback()
        if (mysql is not None and isinstance(error, mysql.IntegrityError)) or isinstance(error, sqlite3.IntegrityError):
            return "conflict"
        raise
    finally:
        cursor.close()
        connection.close()


def list_users(username, search=""):
    connection = get_db_connection()
    cursor = _cursor(connection)
    pattern = f"%{search.strip()}%"
    _execute(
        cursor,
        "SELECT username, last_seen FROM users WHERE username <> ? AND username LIKE ? ORDER BY username LIMIT 50",
        (username, pattern),
    )
    users = [_row_dict(row) for row in cursor.fetchall()]
    cursor.close()
    connection.close()
    return users


def touch_user(username, last_seen=None):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(cursor, "UPDATE users SET last_seen = ? WHERE username = ?", (last_seen, username))
    connection.commit()
    cursor.close()
    connection.close()


def get_usernames(usernames):
    if not usernames:
        return set()
    connection = get_db_connection()
    cursor = _cursor(connection)
    placeholders = ",".join("?" for _ in usernames)
    _execute(cursor, f"SELECT username FROM users WHERE username IN ({placeholders})", tuple(usernames))
    result = {row["username"] for row in cursor.fetchall()}
    cursor.close()
    connection.close()
    return result


def direct_room_id(username_a, username_b):
    first, second = sorted((username_a, username_b), key=str.casefold)
    return f"dm_{first}_{second}"


def create_direct_conversation(username_a, username_b):
    if username_a == username_b:
        return None
    if get_usernames((username_a, username_b)) != {username_a, username_b}:
        return None

    first, second = sorted((username_a, username_b), key=str.casefold)
    room = direct_room_id(first, second)
    connection = get_db_connection()
    cursor = _cursor(connection)
    now = datetime.now(timezone.utc).isoformat()
    _execute(
        cursor,
        "INSERT INTO direct_conversations (user_a, user_b, room, created_at) VALUES (?, ?, ?, ?) "
        "ON CONFLICT(user_a, user_b) DO NOTHING" if not uses_mysql() else
        "INSERT IGNORE INTO direct_conversations (user_a, user_b, room, created_at) VALUES (?, ?, ?, ?)",
        (first, second, room, now),
    )
    _execute(
        cursor,
        "SELECT room FROM direct_conversations WHERE user_a = ? AND user_b = ?",
        (first, second),
    )
    room = cursor.fetchone()["room"]
    connection.commit()
    cursor.close()
    connection.close()
    return {"room": room, "username": second if first == username_a else first}


def get_direct_participants(room):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(cursor, "SELECT user_a, user_b FROM direct_conversations WHERE room = ?", (room,))
    row = cursor.fetchone()
    cursor.close()
    connection.close()
    return {row["user_a"], row["user_b"]} if row else set()


def create_group_room(room, created_by):
    connection = get_db_connection()
    cursor = _cursor(connection)
    try:
        _execute(cursor, "SELECT 1 FROM group_rooms WHERE room = ?", (room,))
        if cursor.fetchone():
            return False
        _execute(
            cursor,
            "INSERT INTO group_rooms (room, created_by, created_at) VALUES (?, ?, ?)",
            (room, created_by, datetime.now(timezone.utc).isoformat()),
        )
        connection.commit()
        return True
    except Exception as error:
        connection.rollback()
        if (mysql is not None and isinstance(error, mysql.IntegrityError)) or isinstance(error, sqlite3.IntegrityError):
            return False
        raise
    finally:
        cursor.close()
        connection.close()


def message_exists_in_room(message_id, room):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(cursor, "SELECT 1 FROM messages WHERE id = ? AND room = ?", (message_id, room))
    found = cursor.fetchone() is not None
    cursor.close()
    connection.close()
    return found


def fetch_message_reference(message_id, room):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(
        cursor,
        "SELECT id AS message_id, sender, text FROM messages WHERE id = ? AND room = ?",
        (message_id, room),
    )
    message = _row_dict(cursor.fetchone())
    cursor.close()
    connection.close()
    return message


def get_pinned_message(room):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(
        cursor,
        "SELECT p.room, p.message_id, p.pinned_by, p.pinned_at, m.sender, m.text "
        "FROM pinned_messages p JOIN messages m ON m.id = p.message_id "
        "WHERE p.room = ? AND m.room = ?",
        (room, room),
    )
    pinned = _row_dict(cursor.fetchone())
    cursor.close()
    connection.close()
    return pinned


def pin_message(room, message_id, pinned_by):
    if not message_exists_in_room(message_id, room):
        return None
    connection = get_db_connection()
    cursor = _cursor(connection)
    pinned_at = datetime.now(timezone.utc).isoformat()
    if uses_mysql():
        _execute(
            cursor,
            "INSERT INTO pinned_messages (room, message_id, pinned_by, pinned_at) VALUES (?, ?, ?, ?) "
            "ON DUPLICATE KEY UPDATE message_id = VALUES(message_id), pinned_by = VALUES(pinned_by), pinned_at = VALUES(pinned_at)",
            (room, message_id, pinned_by, pinned_at),
        )
    else:
        _execute(
            cursor,
            "INSERT INTO pinned_messages (room, message_id, pinned_by, pinned_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(room) DO UPDATE SET message_id = excluded.message_id, pinned_by = excluded.pinned_by, pinned_at = excluded.pinned_at",
            (room, message_id, pinned_by, pinned_at),
        )
    connection.commit()
    cursor.close()
    connection.close()
    return get_pinned_message(room)


def unpin_message(room):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(cursor, "DELETE FROM pinned_messages WHERE room = ?", (room,))
    removed = cursor.rowcount > 0
    connection.commit()
    cursor.close()
    connection.close()
    return removed


def save_message(room, sender, text, timestamp, reply_to_id=None, recipients=(), attachments=()):
    connection = get_db_connection()
    cursor = _cursor(connection)
    try:
        _execute(
            cursor,
            "INSERT INTO messages (room, sender, text, timestamp, status, reply_to_id) "
            "VALUES (?, ?, ?, ?, 'sent', ?)",
            (room, sender, text, timestamp, reply_to_id),
        )
        message_id = cursor.lastrowid
        for recipient in set(recipients) - {sender}:
            _execute(
                cursor,
                "INSERT INTO message_receipts (message_id, recipient, status) VALUES (?, ?, 'sent')",
                (message_id, recipient),
            )
        for attachment in attachments:
            _execute(
                cursor,
                "INSERT INTO message_attachments (room, message_id, uploaded_by, filename, mime_type, data, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    room,
                    message_id,
                    sender,
                    attachment["filename"],
                    attachment["mime_type"],
                    attachment["data"],
                    datetime.now(timezone.utc).isoformat(),
                ),
            )
        connection.commit()
        return message_id
    except Exception:
        connection.rollback()
        raise
    finally:
        cursor.close()
        connection.close()


def fetch_messages(room, username):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(
        cursor,
        "SELECT m.id AS message_id, m.room, m.sender, m.text, m.timestamp, m.status, "
        "m.reply_to_id, q.sender AS reply_sender, q.text AS reply_text "
        "FROM messages m LEFT JOIN messages q ON q.id = m.reply_to_id "
        "WHERE m.room = ? ORDER BY m.id DESC LIMIT 500",
        (room,),
    )
    messages = [_row_dict(row) for row in cursor.fetchall()][::-1]
    if messages:
        ids = [message["message_id"] for message in messages]
        placeholders = ",".join("?" for _ in ids)
        _execute(
            cursor,
            "SELECT message_id, username, emoji FROM message_reactions WHERE message_id IN (" + placeholders + ") ORDER BY created_at",
            tuple(ids),
        )
        reaction_rows = cursor.fetchall()
        reactions_by_message = {}
        for row in reaction_rows:
            reaction = reactions_by_message.setdefault(row["message_id"], {})
            users = reaction.setdefault(row["emoji"], [])
            users.append(row["username"])
        for message in messages:
            message["reactions"] = [
                {"emoji": emoji, "count": len(users), "reacted": username in users}
                for emoji, users in reactions_by_message.get(message["message_id"], {}).items()
            ]
        _execute(
            cursor,
            "SELECT id AS attachment_id, message_id, filename, mime_type, "
            + ("OCTET_LENGTH(data)" if uses_mysql() else "LENGTH(data)")
            + " AS size FROM message_attachments WHERE message_id IN (" + placeholders + ") ORDER BY id",
            tuple(ids),
        )
        attachments_by_message = {}
        for row in cursor.fetchall():
            attachment = _row_dict(row)
            attachment["url"] = f"/api/attachments/{attachment['attachment_id']}"
            attachments_by_message.setdefault(attachment["message_id"], []).append(attachment)
        for message in messages:
            message["attachments"] = attachments_by_message.get(message["message_id"], [])
    cursor.close()
    connection.close()
    return messages


def fetch_attachment(attachment_id):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(
        cursor,
        "SELECT room, filename, mime_type, data FROM message_attachments WHERE id = ?",
        (attachment_id,),
    )
    attachment = _row_dict(cursor.fetchone())
    cursor.close()
    connection.close()
    return attachment


def fetch_message_attachments(message_id):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(
        cursor,
        "SELECT id AS attachment_id, filename, mime_type, "
        + ("OCTET_LENGTH(data)" if uses_mysql() else "LENGTH(data)")
        + " AS size FROM message_attachments WHERE message_id = ? ORDER BY id",
        (message_id,),
    )
    attachments = [_row_dict(row) for row in cursor.fetchall()]
    for attachment in attachments:
        attachment["url"] = f"/api/attachments/{attachment['attachment_id']}"
    cursor.close()
    connection.close()
    return attachments


def _refresh_message_status(cursor, message_id):
    _execute(
        cursor,
        "SELECT MAX(CASE status WHEN 'read' THEN 2 WHEN 'delivered' THEN 1 ELSE 0 END) AS level "
        "FROM message_receipts WHERE message_id = ?",
        (message_id,),
    )
    row = cursor.fetchone()
    level = row["level"] if row and row["level"] is not None else 0
    status = "read" if level >= 2 else "delivered" if level == 1 else "sent"
    _execute(cursor, "UPDATE messages SET status = ? WHERE id = ?", (status, message_id))
    return status


def mark_delivered(room, recipient):
    connection = get_db_connection()
    cursor = _cursor(connection)
    insert_mode = "INSERT IGNORE" if uses_mysql() else "INSERT OR IGNORE"
    _execute(
        cursor,
        f"{insert_mode} INTO message_receipts (message_id, recipient, status) "
        "SELECT m.id, ?, 'sent' FROM messages m "
        "WHERE m.room = ? AND m.sender <> ? AND m.id IN "
        "(SELECT recent.id FROM (SELECT id FROM messages WHERE room = ? "
        "ORDER BY id DESC LIMIT 500) AS recent)",
        (recipient, room, recipient, room),
    )
    _execute(
        cursor,
        "SELECT r.message_id FROM message_receipts r JOIN messages m ON m.id = r.message_id "
        "WHERE m.room = ? AND r.recipient = ? AND r.status = 'sent'",
        (room, recipient),
    )
    ids = [row["message_id"] for row in cursor.fetchall()]
    now = datetime.now(timezone.utc).isoformat()
    _execute(
        cursor,
        "UPDATE message_receipts SET status = 'delivered', delivered_at = ? "
        "WHERE recipient = ? AND status = 'sent' AND message_id IN "
        "(SELECT id FROM messages WHERE room = ?)",
        (now, recipient, room),
    )
    statuses = {message_id: _refresh_message_status(cursor, message_id) for message_id in ids}
    connection.commit()
    cursor.close()
    connection.close()
    return statuses


def mark_user_delivered(recipient):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(
        cursor,
        "SELECT r.message_id, m.room FROM message_receipts r "
        "JOIN messages m ON m.id = r.message_id "
        "WHERE r.recipient = ? AND r.status = 'sent'",
        (recipient,),
    )
    pending = [_row_dict(row) for row in cursor.fetchall()]
    now = datetime.now(timezone.utc).isoformat()
    _execute(
        cursor,
        "UPDATE message_receipts SET status = 'delivered', delivered_at = ? "
        "WHERE recipient = ? AND status = 'sent'",
        (now, recipient),
    )
    statuses = {}
    for item in pending:
        statuses.setdefault(item["room"], {})[item["message_id"]] = _refresh_message_status(cursor, item["message_id"])
    connection.commit()
    cursor.close()
    connection.close()
    return statuses


def mark_read(username, room, up_to_message_id):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(
        cursor,
        "SELECT id FROM messages WHERE room = ? AND id <= ? AND sender <> ? ORDER BY id",
        (room, up_to_message_id, username),
    )
    ids = [row["id"] for row in cursor.fetchall()]
    now = datetime.now(timezone.utc).isoformat()
    _execute(
        cursor,
        "UPDATE message_receipts SET status = 'read', read_at = ? "
        "WHERE recipient = ? AND message_id IN "
        "(SELECT id FROM messages WHERE room = ? AND id <= ?) AND status <> 'read'",
        (now, username, room, up_to_message_id),
    )
    for message_id in ids:
        _refresh_message_status(cursor, message_id)
    if uses_mysql():
        _execute(
            cursor,
            "INSERT INTO conversation_reads (username, room, last_read_message_id) VALUES (?, ?, ?) "
            "ON DUPLICATE KEY UPDATE last_read_message_id = GREATEST(last_read_message_id, VALUES(last_read_message_id))",
            (username, room, up_to_message_id),
        )
    else:
        _execute(
            cursor,
            "INSERT INTO conversation_reads (username, room, last_read_message_id) VALUES (?, ?, ?) "
            "ON CONFLICT(username, room) DO UPDATE SET last_read_message_id = MAX(last_read_message_id, excluded.last_read_message_id)",
            (username, room, up_to_message_id),
        )
    connection.commit()
    cursor.close()
    connection.close()
    return {message_id: "read" for message_id in ids}


def toggle_reaction(message_id, username, emoji):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(cursor, "SELECT room FROM messages WHERE id = ?", (message_id,))
    message = cursor.fetchone()
    if not message:
        cursor.close()
        connection.close()
        return None
    room = message["room"]
    _execute(
        cursor,
        "SELECT 1 FROM message_reactions WHERE message_id = ? AND username = ? AND emoji = ?",
        (message_id, username, emoji),
    )
    if cursor.fetchone():
        _execute(
            cursor,
            "DELETE FROM message_reactions WHERE message_id = ? AND username = ? AND emoji = ?",
            (message_id, username, emoji),
        )
    else:
        _execute(
            cursor,
            "INSERT INTO message_reactions (message_id, username, emoji, created_at) VALUES (?, ?, ?, ?)",
            (message_id, username, emoji, datetime.now(timezone.utc).isoformat()),
        )
    connection.commit()
    _execute(cursor, "SELECT username FROM message_reactions WHERE message_id = ? AND emoji = ?", (message_id, emoji))
    users = [row["username"] for row in cursor.fetchall()]
    cursor.close()
    connection.close()
    return {
        "room": room,
        "message_id": message_id,
        "emoji": emoji,
        "count": len(users),
        "reacted": username in users,
        "users": users,
    }


def delete_message(message_id, sender, room=None):
    connection = get_db_connection()
    cursor = _cursor(connection)
    try:
        query = "SELECT id FROM messages WHERE id = ? AND sender = ?"
        params = (message_id, sender)
        if room is not None:
            query += " AND room = ?"
            params += (room,)
        _execute(cursor, query, params)
        if cursor.fetchone() is None:
            connection.rollback()
            return False
        _execute(cursor, "DELETE FROM message_reactions WHERE message_id = ?", (message_id,))
        _execute(cursor, "DELETE FROM message_receipts WHERE message_id = ?", (message_id,))
        _execute(cursor, "DELETE FROM message_attachments WHERE message_id = ?", (message_id,))
        _execute(cursor, "DELETE FROM messages WHERE id = ?", (message_id,))
        deleted = cursor.rowcount > 0
        connection.commit()
        return deleted
    finally:
        cursor.close()
        connection.close()


def get_conversations(username, default_rooms):
    connection = get_db_connection()
    cursor = _cursor(connection)
    _execute(
        cursor,
        "SELECT room, id AS message_id, sender, text AS last_message, timestamp "
        "FROM messages WHERE id IN (SELECT MAX(id) FROM messages GROUP BY room)",
    )
    activity = {row["room"]: _row_dict(row) for row in cursor.fetchall()}
    _execute(
        cursor,
        "SELECT d.room, d.user_a, d.user_b, "
        "CASE WHEN d.user_a = ? THEN ub.last_seen ELSE ua.last_seen END AS last_seen "
        "FROM direct_conversations d "
        "LEFT JOIN users ua ON ua.username = d.user_a "
        "LEFT JOIN users ub ON ub.username = d.user_b "
        "WHERE d.user_a = ? OR d.user_b = ?",
        (username, username, username),
    )
    direct_rows = [_row_dict(row) for row in cursor.fetchall()]
    _execute(
        cursor,
        "SELECT m.room, COUNT(*) AS unread_count FROM messages m "
        "LEFT JOIN conversation_reads r ON r.room = m.room AND r.username = ? "
        "WHERE m.sender <> ? AND m.id > COALESCE(r.last_read_message_id, 0) GROUP BY m.room",
        (username, username),
    )
    unread = {row["room"]: int(row["unread_count"]) for row in cursor.fetchall()}
    _execute(cursor, "SELECT room FROM messages GROUP BY room")
    group_rooms = {row["room"] for row in cursor.fetchall() if not row["room"].startswith("dm_")}
    _execute(cursor, "SELECT room FROM group_rooms")
    group_rooms.update(row["room"] for row in cursor.fetchall())
    group_rooms.update(default_rooms)

    conversations = []
    for room in group_rooms:
        last = activity.get(room, {})
        conversations.append({
            "room": room,
            "kind": "group",
            "name": room,
            "last_message": last.get("last_message") or ("Sent an attachment" if last.get("message_id") else ""),
            "last_sender": last.get("sender", ""),
            "timestamp": last.get("timestamp", ""),
            "last_message_id": last.get("message_id", 0),
            "unread_count": unread.get(room, 0),
        })

    for row in direct_rows:
        room = row["room"]
        contact = row["user_b"] if row["user_a"] == username else row["user_a"]
        last = activity.get(room, {})
        conversations.append({
            "room": room,
            "kind": "direct",
            "name": contact,
            "username": contact,
            "last_message": last.get("last_message") or ("Sent an attachment" if last.get("message_id") else ""),
            "last_sender": last.get("sender", ""),
            "timestamp": last.get("timestamp", ""),
            "last_message_id": last.get("message_id", 0),
            "unread_count": unread.get(room, 0),
            "last_seen": row["last_seen"],
        })

    conversations.sort(key=lambda item: (-item["last_message_id"], item["name"].casefold()))
    cursor.close()
    connection.close()
    return conversations