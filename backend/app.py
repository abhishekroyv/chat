from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_jwt_extended import JWTManager, create_access_token, jwt_required
from db import (
    create_user,
    delete_message,
    fetch_messages,
    init_db,
    save_message,
    verify_user,
)

app = Flask(__name__)
app.config["SECRET_KEY"] = "secret-key"
app.config["JWT_SECRET_KEY"] = "jwt-secret-key"

CORS(app)
jwt = JWTManager(app)
socketio = SocketIO(app, cors_allowed_origins="*")

init_db()

@app.route("/api/register", methods=["POST"])
def register():
    data = request.json
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()

    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400

    if create_user(username, password):
        return jsonify({"message": "Account created successfully"}), 201
    return jsonify({"error": "Username already taken"}), 409

@app.route("/api/login", methods=["POST"])
def login():
    data = request.json
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()

    if not verify_user(username, password):
        return jsonify({"error": "Invalid username or password"}), 401

    token = create_access_token(identity=username)
    return jsonify({"token": token, "username": username}), 200


@app.route('/api/messages/<room>', methods=['GET'])
@jwt_required()
def get_messages(room):
    return jsonify(fetch_messages(room))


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

    message_id = save_message(room, sender, text, timestamp)

    emit("receive_message", {
        "message_id": message_id,
        "room": room,
        "sender": sender,
        "text": text,
        "timestamp": timestamp
    }, to=room)


@socketio.on("delete_message")
def on_delete_message(data):
    message_id = data["message_id"]
    sender = data["sender"]

    if delete_message(message_id, sender):
        emit("message_deleted", {"message_id": message_id}, to=data["room"])

if __name__ == '__main__':
    socketio.run(app, port=5000, debug=True)
