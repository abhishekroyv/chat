import base64
import binascii
from collections import defaultdict
from datetime import datetime, timezone
from io import BytesIO
import os
import re
import secrets
import threading
import time

from flask import Flask, jsonify, request, send_file
from flask_cors import CORS
from flask_jwt_extended import JWTManager, create_access_token, decode_token, get_jwt_identity, jwt_required
from flask_socketio import SocketIO, emit, join_room, leave_room
from werkzeug.utils import secure_filename

from db import (
    create_direct_conversation,
    create_group_room,
    create_user,
    delete_message,
    direct_room_id,
    fetch_messages,
    fetch_message_reference,
    fetch_attachment,
    fetch_message_attachments,
    get_conversations,
    get_direct_participants,
    get_pinned_message,
    get_user_profile,
    get_usernames,
    init_db,
    list_users,
    mark_delivered,
    mark_read,
    mark_user_delivered,
    message_exists_in_room,
    pin_message,
    save_message,
    toggle_reaction,
    touch_user,
    unpin_message,
    update_user_profile,
    verify_user,
)


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["JWT_SECRET_KEY"] = os.environ.get("JWT_SECRET_KEY") or app.config["SECRET_KEY"]
allowed_origins = [origin.strip() for origin in os.environ.get("CORS_ALLOWED_ORIGINS", "*").split(",") if origin.strip()]
CORS(app, origins=allowed_origins)
jwt = JWTManager(app)
socketio = SocketIO(
    app,
    cors_allowed_origins=allowed_origins,
    async_mode="threading",
    max_http_buffer_size=12 * 1024 * 1024,
)






DEFAULT_ROOMS = ("general", "random")
connected_users = {}
user_sids = defaultdict(set)
room_members = defaultdict(dict)
socket_rooms = defaultdict(set)
typing_activity = {}
typing_lock = threading.Lock()

init_db()


def _now():
    return datetime.now(timezone.utc).isoformat()


def _socket_username():
    return connected_users.get(request.sid)


def _room_allowed(username, room):
    if not room or len(room) > 255:
        return False
    if room.startswith("dm_"):
        return username in get_direct_participants(room)
    return True


def _publish_room_presence(room):
    members = sorted(set(room_members.get(room, {}).values()), key=str.casefold)
    socketio.emit("room_presence", {"room": room, "users": members}, to=room)


def _publish_user_presence(username, is_online, last_seen=None):
    socketio.emit(
        "user_presence",
        {"username": username, "online": is_online, "last_seen": last_seen},
    )


def _publish_statuses(room, statuses):
    if statuses:
        socketio.emit(
            "message_status",
            {"room": room, "statuses": [{"message_id": key, "status": value} for key, value in statuses.items()]},
            to=room,
        )


def _broadcast_conversation_activity(room, sender, message_id, text):
    participants = get_direct_participants(room)
    if participants:
        recipients = participants
    else:
        recipients = set(user_sids)
    payload = {
        "room": room,
        "sender": sender,
        "message_id": message_id,
        "preview": text[:120],
        "timestamp": datetime.now().strftime("%I:%M %p"),
    }
    for username in recipients:
        if user_sids.get(username):
            socketio.emit("conversation_activity", payload, to=f"user:{username}")


def _emit_typing_stopped(sid, room, username):
    socketio.emit(
        "user_stopped_typing",
        {"room": room, "username": username},
        to=room,
        skip_sid=sid,
    )


def _decode_attachments(items):
    if not isinstance(items, list) or len(items) > 5:
        raise ValueError("Attach up to five files per message")
    allowed_types = {
        "image/jpeg", "image/png", "image/gif", "image/webp",
        "audio/webm", "audio/ogg", "audio/mp4", "audio/wav", "audio/mpeg",
        "application/pdf",
    }
    attachments = []
    total_size = 0
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Invalid attachment")
        filename = item.get("filename")
        mime_type = item.get("mime_type")
        encoded = item.get("data")
        if not all(isinstance(value, str) for value in (filename, mime_type, encoded)):
            raise ValueError("Invalid attachment metadata")
        mime_type = mime_type.split(";", 1)[0].lower().strip()
        if mime_type not in allowed_types:
            raise ValueError("This file type is not supported")
        try:
            content = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error) as error:
            raise ValueError("Invalid attachment data") from error
        if not content or len(content) > 4 * 1024 * 1024:
            raise ValueError("Each attachment must be between 1 byte and 4 MB")
        total_size += len(content)
        if total_size > 8 * 1024 * 1024:
            raise ValueError("Attachments must total 8 MB or less")
        attachments.append({
            "filename": secure_filename(filename)[:255] or "attachment",
            "mime_type": mime_type,
            "data": content,
        })
    return attachments


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    username, password = data.get("username", ""), data.get("password", "")
    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"error": "Username and password must be text"}), 400
    username, password = username.strip(), password.strip()
    if not username or len(username) > 100 or not password or len(password) > 256:
        return jsonify({"error": "Use a username (1-100 characters) and password (1-256 characters)"}), 400
    if create_user(username, password):
        return jsonify({"message": "Account created successfully"}), 201
    return jsonify({"error": "Username already taken"}), 409


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    username, password = data.get("username", ""), data.get("password", "")
    if not isinstance(username, str) or not isinstance(password, str):
        return jsonify({"error": "Username and password must be text"}), 400
    username, password = username.strip(), password.strip()
    if not verify_user(username, password):
        return jsonify({"error": "Invalid username or password"}), 401
    token = create_access_token(identity=username)
    return jsonify({"token": token, "username": username}), 200


@app.get("/api/users")
@jwt_required()
def users():
    current_user = get_jwt_identity()
    search = request.args.get("search", "")[:100]
    online = {username for username, sids in user_sids.items() if sids}
    results = list_users(current_user, search)
    for user in results:
        user["online"] = user["username"] in online
    return jsonify(results)


@app.get("/api/profile")
@jwt_required()
def profile():
    user = get_user_profile(get_jwt_identity())
    if not user:
        return jsonify({"error": "Profile not found"}), 404
    return jsonify(user)


@app.put("/api/profile")
@jwt_required()
def update_profile():
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else request.form
    bio = data.get("bio")
    username = data.get("username", get_jwt_identity())
    if not isinstance(bio, str) or not isinstance(username, str):
        return jsonify({"error": "A username and bio are required"}), 400
    bio = bio.strip()
    if len(bio) > 500:
        return jsonify({"error": "Bio must be 500 characters or fewer"}), 400
    username = username.strip()
    if not username or len(username) > 100:
        return jsonify({"error": "Username must be 1-100 characters"}), 400

    update_result = update_user_profile(get_jwt_identity(), username, bio)
    if update_result == "taken":
        return jsonify({"error": "Username already taken"}), 409
    if update_result == "conflict":
        return jsonify({"error": "Username conflicts with existing account history"}), 409
    if not update_result:
        return jsonify({"error": "Profile not found"}), 404
    updated_profile = get_user_profile(username)
    if not updated_profile:
        return jsonify({"error": "Profile not found"}), 404
    return jsonify({
        "profile": updated_profile,
        "token": create_access_token(identity=username),
    })


@app.get("/api/conversations")
@jwt_required()
def conversations():
    current_user = get_jwt_identity()
    online = {username for username, sids in user_sids.items() if sids}
    results = get_conversations(current_user, DEFAULT_ROOMS)
    for conversation in results:
        contact = conversation.get("username")
        conversation["online"] = bool(contact and contact in online)
    return jsonify(results)


@app.post("/api/direct-messages/<username>")
@jwt_required()
def open_direct_message(username):
    current_user = get_jwt_identity()
    result = create_direct_conversation(current_user, username)
    if not result:
        return jsonify({"error": "That user could not be found"}), 404
    return jsonify({"room": result["room"], "username": result["username"]}), 200


@app.post("/api/group-rooms")
@jwt_required()
def create_group():
    data = request.get_json(silent=True)
    room = data.get("room") if isinstance(data, dict) else None
    if not isinstance(room, str):
        return jsonify({"error": "A room name is required"}), 400
    room = room.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,49}", room) or room.startswith("dm_"):
        return jsonify({"error": "Use 1-50 letters, numbers, dashes, or underscores"}), 400
    if not create_group_room(room, get_jwt_identity()):
        return jsonify({"error": "That room already exists"}), 409
    return jsonify({"room": room, "kind": "group", "name": room}), 201


@app.get("/api/messages/<room>")
@jwt_required()
def get_messages(room):
    current_user = get_jwt_identity()
    if not _room_allowed(current_user, room):
        return jsonify({"error": "You do not have access to this conversation"}), 403
    return jsonify(fetch_messages(room, current_user))


@app.get("/api/pinned/<room>")
@jwt_required()
def get_room_pin(room):
    current_user = get_jwt_identity()
    if not _room_allowed(current_user, room):
        return jsonify({"error": "You do not have access to this conversation"}), 403
    return jsonify(get_pinned_message(room))


@app.get("/api/attachments/<int:attachment_id>")
@jwt_required()
def get_attachment(attachment_id):
    current_user = get_jwt_identity()
    attachment = fetch_attachment(attachment_id)
    if not attachment or not _room_allowed(current_user, attachment["room"]):
        return jsonify({"error": "Attachment not found"}), 404
    response = send_file(
        BytesIO(attachment["data"]),
        mimetype=attachment["mime_type"],
        download_name=attachment["filename"],
        as_attachment=attachment["mime_type"] == "application/pdf",
        max_age=3600,
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@socketio.on("connect")
def on_connect(auth=None):
    token = auth.get("token") if isinstance(auth, dict) else None
    if not isinstance(token, str):
        return False
    try:
        claims = decode_token(token)
        username = claims.get("sub")
        if not isinstance(username, str) or username not in get_usernames((username,)):
            return False
    except Exception:
        return False

    connected_users[request.sid] = username
    user_sids[username].add(request.sid)
    join_room(f"user:{username}")
    touch_user(username, None)
    _publish_user_presence(username, True)
    for room, statuses in mark_user_delivered(username).items():
        _publish_statuses(room, statuses)
    return True


@socketio.on("join")
def on_join(data):
    username = _socket_username()
    room = data.get("room") if isinstance(data, dict) else None
    if not username or not isinstance(room, str):
        return {"error": "Not authorized"}
    room = room.strip()
    if not _room_allowed(username, room):
        return {"error": "Not authorized for this conversation"}

    join_room(room)
    room_members[room][request.sid] = username
    socket_rooms[request.sid].add(room)
    _publish_room_presence(room)
    _publish_statuses(room, mark_delivered(room, username))
    return {"ok": True}


@socketio.on("leave")
def on_leave(data):
    username = _socket_username()
    room = data.get("room") if isinstance(data, dict) else None
    if not username or not isinstance(room, str):
        return
    room = room.strip()
    if room_members.get(room, {}).get(request.sid) != username:
        return
    leave_room(room)
    room_members[room].pop(request.sid, None)
    socket_rooms[request.sid].discard(room)
    with typing_lock:
        typing_activity.pop((request.sid, room), None)
    _emit_typing_stopped(request.sid, room, username)
    _publish_room_presence(room)


@socketio.on("typing")
def on_typing(data):
    username = _socket_username()
    room = data.get("room") if isinstance(data, dict) else None
    if not username or not isinstance(room, str) or room_members.get(room, {}).get(request.sid) != username:
        return
    sid = request.sid
    key = (sid, room)
    with typing_lock:
        should_start_expiry = key not in typing_activity
        typing_activity[key] = time.monotonic()
    emit("user_typing", {"room": room, "username": username}, to=room, include_self=False)

    if should_start_expiry:
        def clear_when_idle():
            while True:
                socketio.sleep(2)
                with typing_lock:
                    last_activity = typing_activity.get(key)
                    if last_activity is None:
                        return
                    remaining = 2 - (time.monotonic() - last_activity)
                    if remaining <= 0:
                        typing_activity.pop(key, None)
                        break
                socketio.sleep(remaining)
            _emit_typing_stopped(sid, room, username)

        socketio.start_background_task(clear_when_idle)


@socketio.on("stop_typing")
def on_stop_typing(data):
    username = _socket_username()
    room = data.get("room") if isinstance(data, dict) else None
    if not username or not isinstance(room, str) or room_members.get(room, {}).get(request.sid) != username:
        return
    with typing_lock:
        typing_activity.pop((request.sid, room), None)
    emit("user_stopped_typing", {"room": room, "username": username}, to=room, include_self=False)


@socketio.on("send_message")
def on_send_message(data):
    username = _socket_username()
    if not username or not isinstance(data, dict):
        return {"error": "Not authorized"}
    room, text = data.get("room"), data.get("text", "")
    reply_to_id = data.get("reply_to_id")
    if not isinstance(room, str) or not isinstance(text, str):
        return {"error": "Room and message are required"}
    room, text = room.strip(), text.strip()
    try:
        attachments = _decode_attachments(data.get("attachments", []))
    except ValueError as attachment_error:
        return {"error": str(attachment_error)}
    if room_members.get(room, {}).get(request.sid) != username:
        return {"error": "Join the conversation before sending messages"}
    if (not text and not attachments) or len(text) > 4000:
        return {"error": "Messages must be between 1 and 4000 characters"}
    if reply_to_id is not None and (
        isinstance(reply_to_id, bool)
        or not isinstance(reply_to_id, int)
        or not message_exists_in_room(reply_to_id, room)
    ):
        return {"error": "The message you are replying to is unavailable"}
    reply = fetch_message_reference(reply_to_id, room) if reply_to_id is not None else None

    timestamp = _now()
    recipients = get_direct_participants(room)
    if not recipients:
        recipients = set(user_sids)
    try:
        message_id = save_message(room, username, text, timestamp, reply_to_id, recipients, attachments)
    except Exception:
        app.logger.exception("Could not save chat message")
        return {"error": "Message could not be saved. Please try again"}

    delivery_statuses = {}
    for recipient in recipients.intersection(user_sids):
        delivery_statuses.update(mark_delivered(room, recipient))

    message = {
        "message_id": message_id,
        "room": room,
        "sender": username,
        "text": text,
        "timestamp": timestamp,
        "status": delivery_statuses.get(message_id, "sent"),
        "reply_to_id": reply_to_id,
        "reply_sender": reply["sender"] if reply else None,
        "reply_text": reply["text"] if reply else None,
        "reactions": [],
        "attachments": fetch_message_attachments(message_id),
    }
    emit("receive_message", message, to=room)
    _publish_statuses(room, delivery_statuses)
    _broadcast_conversation_activity(room, username, message_id, text or "Sent an attachment")
    return {"message_id": message_id}


@socketio.on("mark_read")
def on_mark_read(data):
    username = _socket_username()
    room = data.get("room") if isinstance(data, dict) else None
    message_id = data.get("message_id") if isinstance(data, dict) else None
    if (
        not username
        or not isinstance(room, str)
        or not isinstance(message_id, int)
        or isinstance(message_id, bool)
        or not _room_allowed(username, room)
    ):
        return
    _publish_statuses(room, mark_read(username, room, message_id))
    socketio.emit("conversation_read", {"room": room, "username": username, "message_id": message_id}, to=room)


@socketio.on("react_message")
def on_react_message(data):
    username = _socket_username()
    if not username or not isinstance(data, dict):
        return {"error": "Not authorized"}
    room, emoji, message_id = data.get("room"), data.get("emoji"), data.get("message_id")
    if (
        not isinstance(room, str)
        or not isinstance(emoji, str)
        or not 1 <= len(emoji) <= 16
        or not isinstance(message_id, int)
        or isinstance(message_id, bool)
        or room_members.get(room, {}).get(request.sid) != username
        or not message_exists_in_room(message_id, room)
    ):
        return {"error": "Invalid reaction"}
    reaction = toggle_reaction(message_id, username, emoji)
    if reaction:
        emit("reaction_updated", reaction, to=room)
    return {"ok": bool(reaction)}


@socketio.on("pin_message")
def on_pin_message(data):
    username = _socket_username()
    if not username or not isinstance(data, dict):
        return {"error": "Not authorized"}
    room, message_id = data.get("room"), data.get("message_id")
    if (
        not isinstance(room, str)
        or not isinstance(message_id, int)
        or isinstance(message_id, bool)
        or room_members.get(room, {}).get(request.sid) != username
    ):
        return {"error": "Invalid pin request"}
    pinned = pin_message(room, message_id, username)
    if not pinned:
        return {"error": "Message not found"}
    emit("pinned_message", {"room": room, "pinned_message": pinned}, to=room)
    return {"ok": True}


@socketio.on("unpin_message")
def on_unpin_message(data):
    username = _socket_username()
    room = data.get("room") if isinstance(data, dict) else None
    if not username or not isinstance(room, str) or room_members.get(room, {}).get(request.sid) != username:
        return {"error": "Invalid unpin request"}
    unpin_message(room)
    emit("pinned_message", {"room": room, "pinned_message": None}, to=room)
    return {"ok": True}


@socketio.on("delete_message")
def on_delete_message(data):
    username = _socket_username()
    if not username or not isinstance(data, dict):
        return {"error": "Not authorized"}
    room, message_id = data.get("room"), data.get("message_id")
    if (
        not isinstance(room, str)
        or not isinstance(message_id, int)
        or room_members.get(room, {}).get(request.sid) != username
    ):
        return {"error": "Invalid delete request"}
    if delete_message(message_id, username, room):
        emit("message_deleted", {"message_id": message_id, "room": room}, to=room)
        pinned = get_pinned_message(room)
        if pinned and pinned["message_id"] == message_id:
            unpin_message(room)
            emit("pinned_message", {"room": room, "pinned_message": None}, to=room)
        _broadcast_conversation_activity(room, username, 0, "Message removed")
        return {"ok": True}
    return {"error": "Message not found"}


@socketio.on("disconnect")
def on_disconnect(reason=None):
    sid = request.sid
    username = connected_users.pop(sid, None)
    if not username:
        return
    for room in socket_rooms.pop(sid, set()):
        room_members[room].pop(sid, None)
        _publish_room_presence(room)
    with typing_lock:
        typing_rooms = [room for (typing_sid, room) in typing_activity if typing_sid == sid]
        for room in typing_rooms:
            typing_activity.pop((sid, room), None)
    for room in typing_rooms:
        _emit_typing_stopped(sid, room, username)

    user_sids[username].discard(sid)
    if not user_sids[username]:
        user_sids.pop(username, None)
        last_seen = _now()
        touch_user(username, last_seen)
        _publish_user_presence(username, False, last_seen)


if __name__ == "__main__":
    socketio.run(
        app,
        host=os.environ.get("HOST", "0.0.0.0"),
        port=int(os.environ.get("PORT", 5000)),
        debug=os.environ.get("FLASK_DEBUG", "0") == "1",
    )