import os
import mysql.connector
from mysql.connector import errorcode
from werkzeug.security import check_password_hash, generate_password_hash

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "gateway01.ap-southeast-1.prod.aws.tidbcloud.com"),
    "port": int(os.environ.get("DB_PORT", 4000)),
    "user": os.environ.get("DB_USER", "3ZdJLwGBxJkF5dW.root"),
    "password": os.environ.get("DB_PASSWORD", "7v0Yh6RuV1E617lw"),
    "database": os.environ.get("DB_NAME", "test"),
}


def get_db_connection(include_db=True):
    config = DB_CONFIG.copy()
    if not include_db:
        config.pop("database", None)
    return mysql.connector.connect(**config)


def init_db():

    connection = get_db_connection(include_db=False)
    cursor = connection.cursor()
    db_name = DB_CONFIG["database"]
    cursor.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}`")
    cursor.close()
    connection.close()

    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            room VARCHAR(255) NOT NULL,
            sender VARCHAR(255) NOT NULL,
            text TEXT NOT NULL,
            timestamp VARCHAR(50) NOT NULL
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
            "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
            (username, generate_password_hash(password)),
        )
        conn.commit()
        return True
    except mysql.connector.IntegrityError:
        return False
    finally:
        cursor.close()
        conn.close()


def verify_user(username, password):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT * FROM users WHERE username = %s",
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
        "VALUES (%s, %s, %s, %s)",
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
        "WHERE room = %s ORDER BY id ASC",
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
            "DELETE FROM messages WHERE id = %s AND sender = %s",
            (message_id, sender),
        )
        deleted = cursor.rowcount > 0
        conn.commit()
        return deleted
    finally:
        cursor.close()
        conn.close()
