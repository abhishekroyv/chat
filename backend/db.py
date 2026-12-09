import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "1234",
    "database": "bob"
}

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

def init_db():
    connection = get_db_connection()
    cursor = connection.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            username VARCHAR(100) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            room VARCHAR(100) NOT NULL,
            sender VARCHAR(50) NOT NULL,
            text TEXT NOT NULL,
            timestamp VARCHAR(20) NOT NULL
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
            (username, generate_password_hash(password))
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
    cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    if user and check_password_hash(user["password_hash"], password):
        return True
    return False

def save_message(room, sender, text, timestamp):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO messages (room, sender, text, timestamp) VALUES (%s, %s, %s, %s)",
        (room, sender, text, timestamp)
    )
    conn.commit()
    cursor.close()
    conn.close()

def fetch_messages(room):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT sender, text, timestamp FROM messages WHERE room = %s ORDER BY id ASC",
        (room,)
    )
    messages = cursor.fetchall()
    cursor.close()
    conn.close()
    return messages
