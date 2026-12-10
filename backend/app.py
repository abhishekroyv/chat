from collections import defaultdict
import os
import secrets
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
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["JWT_SECRET_KEY"] = (
    os.environ.get("JWT_SECRET_KEY") or app.config["SECRET_KEY"]
)

CORS(app)
jwt = JWTManager(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")
room_members = defaultdict(dict)
socket_rooms = defaultdict(set)


init_db()

@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    username = data.get("username", "")
    password = data.get("password", "")
    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"error": "Username and password must be text"}), 400
    username, password = username.strip(), password.strip()

    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400

    if create_user(username, password):
        return jsonify({"message": "Account created successfully"}), 201
    return jsonify({"error": "Username already taken"}), 409

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    username = data.get("username", "")
    password = data.get("password", "")
    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"error": "Username and password must be text"}), 400
    username, password = username.strip(), password.strip()

    if not verify_user(username, password):
        return jsonify({"error": "Invalid username or password"}), 401

    token = create_access_token(identity=username)
    return jsonify({"token": token, "username": username}), 200


@app.route('/api/messages/<room>', methods=['GET'])
@jwt_required()
def get_messages(room):
    return jsonify(fetch_messages(room))


def publish_room_presence(room):
    users = sorted(set(room_members[room].values()), key=str.casefold)
    socketio.emit("room_presence", {"room": room, "users": users}, to=room)


@socketio.on('join')
def on_join(data):
    if not isinstance(data, dict):
        return

    room = data.get('room')
    username = data.get('username')
    if not isinstance(room, str) or not isinstance(username, str):
        return

    room, username = room.strip(), username.strip()
    if not room or len(room) > 100 or not username or len(username) > 255:
        return

    join_room(room)
    room_members[room][request.sid] = username
    socket_rooms[request.sid].add(room)
    publish_room_presence(room)

@socketio.on('leave')
def on_leave(data):
    room = data.get('room') if isinstance(data, dict) else None
    if isinstance(room, str) and room.strip():
        room = room.strip()
        leave_room(room)
        room_members[room].pop(request.sid, None)
        socket_rooms[request.sid].discard(room)
        publish_room_presence(room)


@socketio.on('typing')
def on_typing(data):
    if not isinstance(data, dict):
        return
    room = data.get('room')
    username = data.get('username')
    if (
        isinstance(room, str)
        and isinstance(username, str)
        and room_members.get(room, {}).get(request.sid) == username
    ):
        emit("user_typing", {"room": room, "username": username}, to=room, include_self=False)


@socketio.on('stop_typing')
def on_stop_typing(data):
    if not isinstance(data, dict):
        return
    room = data.get('room')
    username = data.get('username')
    if (
        isinstance(room, str)
        and isinstance(username, str)
        and room_members.get(room, {}).get(request.sid) == username
    ):
        emit("user_stopped_typing", {"room": room, "username": username}, to=room, include_self=False)


@socketio.on('disconnect')
def on_disconnect(reason=None):
    for room in socket_rooms.pop(request.sid, set()):
        room_members[room].pop(request.sid, None)
        publish_room_presence(room)

@socketio.on("send_message")
def on_send_message(data):
    if not isinstance(data, dict):
        return {"error": "Invalid message."}

    room = data.get("room")
    sender = data.get("sender")
    text = data.get("text")
    if not all(isinstance(value, str) for value in (room, sender, text)):
        return {"error": "Room, sender, and message are required."}

    room, sender, text = room.strip(), sender.strip(), text.strip()
    if not room or len(room) > 100 or not sender or len(sender) > 255:
        return {"error": "Room or sender is invalid."}
    if not text or len(text) > 2000:
        return {"error": "Messages must be between 1 and 2000 characters."}

    timestamp = datetime.now().strftime("%I:%M %p")

    try:
        message_id = save_message(room, sender, text, timestamp)
    except Exception:
        app.logger.exception("Could not save chat message")
        return {"error": "Message could not be saved. Please try again."}

    emit("receive_message", {
        "message_id": message_id,
        "room": room,
        "sender": sender,
        "text": text,
        "timestamp": timestamp
    }, to=room)
    return {"message_id": message_id}


@socketio.on("delete_message")
def on_delete_message(data):
    message_id = data["message_id"]
    sender = data["sender"]

    if delete_message(message_id, sender):
        emit("message_deleted", {"message_id": message_id}, to=data["room"])

if __name__ == '__main__':
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)

