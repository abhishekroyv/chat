from datetime import datetime
import mysql.connector
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room

app = Flask(__name__)
app.config["SECRET_KEY"] = "secret-key"
CORS(app)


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

@app.route('/api/messages/<room>', methods=['GET'])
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

@socketio.on('connect')
def on_connect():
    print('Client connected')

@socketio.on('disconnect')
def on_disconnect():
    print('Client disconnected')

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
