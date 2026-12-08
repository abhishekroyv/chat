from datetime import datetime
import mysql.connector
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_jwt_extended import JWTManager, create_access_token, jwt_required
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = "secret-key"
app.config["JWT_SECRET_KEY"] = "jwt-secret-key"

CORS(app)
jwt = JWTManager(app)
socketio = SocketIO(app, cors_allowed_origins="*")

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

init_db()

# ---------------- AUTH ROUTES ---------------- #

@app.route("/api/register", methods=["POST"])
def register():
    data = request.json
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()

    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (username, password_hash) VALUES (%s, %s)",
            (username, generate_password_hash(password))
        )
        conn.commit()
        return jsonify({"message": "Account created successfully"}), 201
    except mysql.connector.IntegrityError:
        return jsonify({"error": "Username already taken"}), 409
    finally:
        cursor.close()
        conn.close()

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid username or password"}), 401

    token = create_access_token(identity=username)
    return jsonify({"token": token, "username": username}), 200

# ---------------- CHAT HISTORY ROUTE ---------------- #

@app.route('/api/messages/<room>', methods=['GET'])
@jwt_required()
def get_messages(room):
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute(
        "SELECT sender, text, timestamp FROM messages WHERE room = %s ORDER BY id ASC",
        (room,)
    )
    messages = cursor.fetchall()
    cursor.close()
    connection.close()
    return jsonify(messages)

# ---------------- SOCKET.IO EVENTS ---------------- #

@socketio.on('join')
def on_join(data):
    join_room(data['room'])

@socketio.on('leave')
def on_leave(data):
    leave_room(data['room'])

@socketio.on("send_message")
def on_send_message(data):
    room = data["room"]
    sender = data["sender"]
    text = data["text"]
    timestamp = datetime.now().strftime("%I:%M %p")

    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO messages (room, sender, text, timestamp) VALUES (%s, %s, %s, %s)",
        (room, sender, text, timestamp)
    )
    conn.commit()
    cursor.close()
    conn.close()

    emit("receive_message", {
        "room": room,
        "sender": sender,
        "text": text,
        "timestamp": timestamp
    }, to=room)

if __name__ == '__main__':
    socketio.run(app, port=5000, debug=True)
