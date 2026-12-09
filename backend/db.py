import os
import sqlite3
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash


def get_db_connection():
    database_path = os.environ.get(
        "DB_PATH", str(Path(__file__).with_name("chat.db"))
    )
    connection = sqlite3.connect(database_path)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    connection = get_db_connection()
    cursor = connection.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room TEXT NOT NULL,
            sender TEXT NOT NULL,
            text TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
    """)
    connection.commit()
    cursor.close()
    connection.close()


def create_user(username, password):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, generate_password_hash(password)),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        cursor.close()
        conn.close()


def verify_user(username, password):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE username = ?",
        (username,),
    )
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    return bool(user and check_password_hash(user["password_hash"], password))


def save_message(room, sender, text, timestamp):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO messages (room, sender, text, timestamp) "
        "VALUES (?, ?, ?, ?)",
        (room, sender, text, timestamp),
    )
    message_id = cursor.lastrowid
    conn.commit()
    cursor.close()
    conn.close()
    return message_id


def fetch_messages(room):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, sender, text, timestamp FROM messages "
        "WHERE room = ? ORDER BY id ASC",
        (room,),
    )
    messages = [
        {
            "message_id": message_id,
            "sender": sender,
            "text": text,
            "timestamp": timestamp,
        }
        for message_id, sender, text, timestamp in cursor.fetchall()
    ]
    cursor.close()
    conn.close()
    return messages

def delete_message(message_id, sender):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM messages WHERE id = ? AND sender = ?",
            (message_id, sender),
        )
        deleted = cursor.rowcount > 0
        conn.commit()
        return deleted
    finally:
        cursor.close()
        conn.close()
