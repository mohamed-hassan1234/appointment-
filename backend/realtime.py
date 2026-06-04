from flask import request
from flask_jwt_extended import decode_token

from .models import VideoSession


meeting_participants = {}
socket_index = {}


def register_socket_events(socketio):
    @socketio.on("join_meeting")
    def join_meeting(data):
        user_id = _user_id_from_payload(data)
        session = VideoSession.query.filter_by(meeting_id=(data or {}).get("meeting_id")).first()
        if not user_id or not session:
            return False
        appointment = session.appointment or (session.consultation.appointment if session.consultation else None)
        if not appointment or user_id not in {appointment.patient.user_id, appointment.doctor.user_id}:
            return False
        room = session.meeting_id
        socketio.server.enter_room(request.sid, room)
        participant = "doctor" if user_id == appointment.doctor.user_id else "patient"
        meeting_participants.setdefault(room, {})[request.sid] = {"user_id": user_id, "participant": participant}
        socket_index[request.sid] = room
        participants = sorted({item["participant"] for item in meeting_participants[room].values()})
        payload = {"meeting_id": room, "participant": participant, "participants": participants}
        socketio.emit("meeting_participant_joined", payload, to=room)
        return {"ok": True, **payload}

    @socketio.on("webrtc_offer")
    def webrtc_offer(data):
        _relay(socketio, "webrtc_offer", data)

    @socketio.on("webrtc_answer")
    def webrtc_answer(data):
        _relay(socketio, "webrtc_answer", data)

    @socketio.on("webrtc_ice_candidate")
    def webrtc_ice_candidate(data):
        _relay(socketio, "webrtc_ice_candidate", data)

    @socketio.on("meeting_chat")
    def meeting_chat(data):
        _relay(socketio, "meeting_chat", data)

    @socketio.on("disconnect")
    def disconnect():
        room = socket_index.pop(request.sid, None)
        if not room or room not in meeting_participants:
            return
        participant = meeting_participants[room].pop(request.sid, None)
        if not meeting_participants[room]:
            meeting_participants.pop(room, None)
        else:
            participants = sorted({item["participant"] for item in meeting_participants[room].values()})
            socketio.emit(
                "meeting_participant_left",
                {"meeting_id": room, "participant": participant["participant"] if participant else None, "participants": participants},
                to=room,
            )


def _relay(socketio, event, data):
    meeting_id = (data or {}).get("meeting_id")
    if meeting_id:
        socketio.emit(event, data, to=meeting_id, include_self=False)


def _user_id_from_payload(data):
    token = (data or {}).get("token")
    if not token:
        return None
    try:
        return int(decode_token(token)["sub"])
    except Exception:
        return None
