from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit,join_room, leave_room
import os
import socket
import mysql.connector
import datetime

app = Flask(__name__)
CORS(app)


socketio = SocketIO(app, cors_allowed_origins="*")

DB_CONFIG = {
    "host" : "localhost",
    "user" : "root",
    "password" : "1234",
    "database" : "bob"
}

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

def init_db():
    connection = get_db_connection()
    cursor = connection.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            message VARCHAR(255) NOT NULL,
            timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            sender VARCHAR(50) NOT NULL

        )
    """)
    connection.commit()
    cursor.close()
    connection.close()
init_db()

app.route('/api/messages', methods=['GET'])
def get_messages():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)
    cursor.execute("SELECT * FROM messages ORDER BY timestamp DESC")
    messages = cursor.fetchall()
    cursor.close()
    connection.close()
    return jsonify(messages)

@socketio.on('connect')
def on_connect():
    print('Client connected')
    join_room('chat_room')

@socketio.on('disconnect')
def on_disconnect():
    print('Client disconnected')
    leave_room('chat_room')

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
    socketio.run(app, host='5000', debug=True)

