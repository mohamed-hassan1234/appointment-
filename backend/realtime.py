from flask import request
from flask_jwt_extended import decode_token

from .models import CaseDiscussion, CaseDiscussionParticipant, Doctor, User, VideoSession


meeting_participants = {}
socket_index = {}
socket_auth = {}
case_socket_index = {}


def register_socket_events(socketio):
    @socketio.on("connect")
    def connect(auth=None):
        user_id = _user_id_from_token((auth or {}).get("token"))
        user = User.query.get(user_id) if user_id else None
        if not user or user.status != "active":
            return False
        socket_auth[request.sid] = {"user_id": user.id, "role": user.role.name if user.role else None}
        return True

    @socketio.on("join_meeting")
    def join_meeting(data):
        user_id = _socket_user_id()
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

    @socketio.on("join_case_discussion")
    def join_case_discussion(data):
        user_id = _socket_user_id()
        discussion_id = (data or {}).get("discussion_id")
        try:
            discussion_id = int(discussion_id)
        except (TypeError, ValueError):
            return False
        doctor = _approved_socket_doctor(user_id)
        if not doctor or not _accepted_case_participant(discussion_id, doctor.id):
            return False
        discussion = CaseDiscussion.query.get(discussion_id)
        if not discussion:
            return False
        room = _case_room(discussion_id)
        socketio.server.enter_room(request.sid, room)
        case_socket_index.setdefault(request.sid, set()).add(room)
        payload = {"discussion_id": discussion_id, "doctor_id": doctor.id, "doctor_name": doctor.user.full_name}
        socketio.emit("case_participant_joined", payload, to=room, include_self=False)
        return {"ok": True, **payload}

    @socketio.on("leave_case_discussion")
    def leave_case_discussion(data):
        discussion_id = (data or {}).get("discussion_id")
        try:
            discussion_id = int(discussion_id)
        except (TypeError, ValueError):
            return False
        room = _case_room(discussion_id)
        if room not in case_socket_index.get(request.sid, set()):
            return False
        socketio.server.leave_room(request.sid, room)
        case_socket_index.get(request.sid, set()).discard(room)
        return {"ok": True, "discussion_id": discussion_id}

    @socketio.on("case_typing_started")
    def case_typing_started(data):
        _relay_case_typing(socketio, "case_typing_started", data)

    @socketio.on("case_typing_stopped")
    def case_typing_stopped(data):
        _relay_case_typing(socketio, "case_typing_stopped", data)

    @socketio.on("disconnect")
    def disconnect():
        socket_auth.pop(request.sid, None)
        room = socket_index.pop(request.sid, None)
        if room and room in meeting_participants:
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
        for case_room in case_socket_index.pop(request.sid, set()):
            socketio.server.leave_room(request.sid, case_room)


def _relay(socketio, event, data):
    meeting_id = (data or {}).get("meeting_id")
    if meeting_id and socket_index.get(request.sid) == meeting_id and request.sid in meeting_participants.get(meeting_id, {}):
        safe_data = dict(data or {})
        safe_data.pop("token", None)
        socketio.emit(event, safe_data, to=meeting_id, include_self=False)


def _user_id_from_token(token):
    if not token:
        return None
    try:
        return int(decode_token(token)["sub"])
    except Exception:
        return None


def _socket_user_id():
    return socket_auth.get(request.sid, {}).get("user_id")


def _approved_socket_doctor(user_id):
    if not user_id:
        return None
    user = User.query.get(user_id)
    if not user or user.status != "active" or not user.role or user.role.name != "doctor":
        return None
    doctor = Doctor.query.filter_by(user_id=user.id).first()
    if not doctor or not doctor.approved:
        return None
    return doctor


def _accepted_case_participant(discussion_id, doctor_id):
    return CaseDiscussionParticipant.query.filter_by(
        discussion_id=discussion_id,
        doctor_id=doctor_id,
        invitation_status="accepted",
    ).first()


def _case_room(discussion_id):
    return f"case-discussion-{discussion_id}"


def _relay_case_typing(socketio, event, data):
    try:
        discussion_id = int((data or {}).get("discussion_id"))
    except (TypeError, ValueError):
        return False
    room = _case_room(discussion_id)
    if room not in case_socket_index.get(request.sid, set()):
        return False
    user_id = _socket_user_id()
    doctor = _approved_socket_doctor(user_id)
    if not doctor or not _accepted_case_participant(discussion_id, doctor.id):
        return False
    socketio.emit(
        event,
        {"discussion_id": discussion_id, "doctor_id": doctor.id, "doctor_name": doctor.user.full_name},
        to=room,
        include_self=False,
    )
    return {"ok": True}
