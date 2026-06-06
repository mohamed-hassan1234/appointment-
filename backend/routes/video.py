from datetime import datetime
from uuid import uuid4

from flask import Blueprint, request, send_file
from flask_jwt_extended import get_jwt, jwt_required

from ..extensions import db, socketio
from ..models import Appointment, Consultation, Message, VideoSession
from ..utils.activity import log_activity, notify
from ..utils.files import save_upload
from ..utils.security import current_user_id

video_bp = Blueprint("video", __name__, url_prefix="/api/video")


@video_bp.post("/appointments/<int:appointment_id>/session")
@jwt_required()
def create_or_get_session(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    if current_user_id() not in {appointment.patient.user_id, appointment.doctor.user_id}:
        return {"message": "Forbidden"}, 403
    if appointment.status != "confirmed":
        return {"message": "The doctor must confirm this appointment before a meeting room is available."}, 409
    consultation = appointment.consultation or Consultation(appointment_id=appointment.id, started_at=datetime.utcnow())
    db.session.add(consultation)
    db.session.flush()
    session = appointment.video_session or consultation.video_session
    if not session:
        meeting_id = f"meeting-{uuid4().hex[:10]}"
        session = VideoSession(
            consultation_id=consultation.id,
            appointment_id=appointment.id,
            doctor_id=appointment.doctor_id,
            patient_id=appointment.patient_id,
            meeting_id=meeting_id,
            room_name=meeting_id,
            provider="webrtc",
            status="scheduled",
            start_time=_scheduled_at(appointment),
        )
    db.session.add(session)
    log_activity(current_user_id(), "video_session_opened", "video_sessions", session.id)
    db.session.commit()
    return {"session": _session_payload(session)}


@video_bp.get("/sessions")
@jwt_required()
def list_sessions():
    query = VideoSession.query.join(Appointment, VideoSession.appointment_id == Appointment.id)
    if get_jwt()["role"] != "admin":
        user_id = current_user_id()
        query = query.filter(db.or_(Appointment.patient.has(user_id=user_id), Appointment.doctor.has(user_id=user_id)))
    sessions = [_refresh_session_status(session) for session in query.order_by(VideoSession.start_time.desc()).all()]
    db.session.commit()
    return {"sessions": [_session_payload(session) for session in sessions]}


@video_bp.get("/meetings/<meeting_id>")
@jwt_required()
def meeting_detail(meeting_id):
    session = VideoSession.query.filter(db.or_(VideoSession.meeting_id == meeting_id, VideoSession.room_name == meeting_id)).first_or_404()
    if not _can_access_session(session):
        return {"message": "Forbidden"}, 403
    _refresh_session_status(session)
    db.session.commit()
    return {"session": _session_payload(session)}


@video_bp.post("/meetings/<meeting_id>/join")
@jwt_required()
def join_meeting(meeting_id):
    session = VideoSession.query.filter(db.or_(VideoSession.meeting_id == meeting_id, VideoSession.room_name == meeting_id)).first_or_404()
    if not _can_access_session(session):
        return {"message": "Forbidden"}, 403
    appointment = _session_appointment(session)
    if appointment.status != "confirmed":
        return {"message": "This consultation is not confirmed."}, 409
    starts_at = session.scheduled_at() or _scheduled_at(appointment)
    if datetime.now() < starts_at:
        return {"message": "The meeting is locked until the scheduled appointment time.", "seconds_until_start": int((starts_at - datetime.now()).total_seconds())}, 423
    consultation = appointment.consultation or Consultation(appointment_id=appointment.id)
    consultation.started_at = consultation.started_at or datetime.utcnow()
    db.session.add(consultation)
    db.session.flush()
    session.consultation_id = consultation.id
    session.appointment_id = appointment.id
    session.doctor_id = appointment.doctor_id
    session.patient_id = appointment.patient_id
    session.status = "active"
    session.started_at = session.started_at or datetime.utcnow()
    db.session.add(session)
    _emit_room(session.meeting_id, "meeting_started", {"meeting_id": session.meeting_id})
    other_user = appointment.doctor.user_id if current_user_id() == appointment.patient.user_id else appointment.patient.user_id
    notify(other_user, "Participant joined", "Your consultation room is now active.", "video", current_user_id())
    log_activity(current_user_id(), "video_session_joined", "video_sessions", session.id)
    db.session.commit()
    return {"session": _session_payload(session)}


@video_bp.post("/meetings/<meeting_id>/end")
@jwt_required()
def end_meeting(meeting_id):
    session = VideoSession.query.filter(db.or_(VideoSession.meeting_id == meeting_id, VideoSession.room_name == meeting_id)).first_or_404()
    if not _can_access_session(session):
        return {"message": "Forbidden"}, 403
    appointment = _session_appointment(session)
    session.status = "ended"
    session.ended_at = session.ended_at or datetime.utcnow()
    session.end_time = session.end_time or datetime.utcnow()
    if session.consultation:
        session.consultation.ended_at = session.consultation.ended_at or datetime.utcnow()
    notify(appointment.patient.user_id, "Consultation ended", "Your doctor can now complete the diagnosis report.", "video")
    notify(appointment.doctor.user_id, "Consultation ended", "Please complete the diagnosis report and treatment plan.", "video")
    _emit_room(session.meeting_id, "meeting_ended", {"meeting_id": session.meeting_id})
    log_activity(current_user_id(), "video_session_ended", "video_sessions", session.id)
    db.session.commit()
    return {"session": _session_payload(session)}


@video_bp.post("/consultations/<int:consultation_id>/messages")
@jwt_required()
def send_message(consultation_id):
    consultation = Consultation.query.get_or_404(consultation_id)
    appointment = consultation.appointment
    if current_user_id() not in {appointment.patient.user_id, appointment.doctor.user_id}:
        return {"message": "Forbidden"}, 403
    data = request.get_json() or {}
    message = Message(consultation_id=consultation.id, sender_id=current_user_id(), body=data.get("body", ""))
    db.session.add(message)
    db.session.commit()
    return {"message": message.to_dict()}, 201


@video_bp.get("/consultations/<int:consultation_id>/messages")
@jwt_required()
def list_messages(consultation_id):
    consultation = Consultation.query.get_or_404(consultation_id)
    appointment = consultation.appointment
    if current_user_id() not in {appointment.patient.user_id, appointment.doctor.user_id}:
        return {"message": "Forbidden"}, 403
    return {"messages": [item.to_dict() for item in Message.query.filter_by(consultation_id=consultation_id).order_by(Message.created_at).all()]}


@video_bp.get("/messages/<int:message_id>/download")
@jwt_required()
def download_message_file(message_id):
    message = Message.query.get_or_404(message_id)
    consultation = message.consultation
    appointment = consultation.appointment
    if current_user_id() not in {appointment.patient.user_id, appointment.doctor.user_id}:
        return {"message": "Forbidden"}, 403
    if not message.file_path:
        return {"message": "No file attached"}, 404
    return send_file(message.file_path, as_attachment=True, download_name=message.file_name or f"message-{message.id}", mimetype=message.file_type)


@video_bp.post("/consultations/<int:consultation_id>/files")
@jwt_required()
def send_file_message(consultation_id):
    consultation = Consultation.query.get_or_404(consultation_id)
    appointment = consultation.appointment
    if current_user_id() not in {appointment.patient.user_id, appointment.doctor.user_id}:
        return {"message": "Forbidden"}, 403
    upload = request.files.get("file")
    if not upload:
        return {"message": "No file uploaded"}, 400
    path = save_upload(upload, "consultation-files")
    message = Message(
        consultation_id=consultation.id,
        sender_id=current_user_id(),
        body=request.form.get("body", "Shared a file"),
        file_path=path,
        file_name=upload.filename,
        file_type=upload.mimetype,
    )
    db.session.add(message)
    db.session.commit()
    return {"message": message.to_dict()}, 201


def _session_payload(session):
    appointment = _session_appointment(session)
    starts_at = session.scheduled_at() or _scheduled_at(appointment)
    seconds = max(0, int((starts_at - datetime.now()).total_seconds())) if starts_at else 0
    payload = session.to_dict()
    payload.update(
        {
            "appointment": appointment.to_dict() if appointment else None,
            "can_join": bool(appointment and appointment.status == "confirmed" and seconds == 0 and session.status != "ended"),
            "seconds_until_start": seconds,
            "server_time": datetime.now().isoformat(),
        }
    )
    return payload


def _refresh_session_status(session):
    if session.status in {"ended", "cancelled"}:
        return session
    appointment = _session_appointment(session)
    starts_at = session.scheduled_at() or (_scheduled_at(appointment) if appointment else None)
    if appointment and appointment.status == "cancelled":
        session.status = "cancelled"
    elif starts_at and datetime.now() >= starts_at and session.status == "scheduled":
        session.status = "waiting"
        notify(appointment.patient.user_id, "Your consultation is starting now", "Click Join Meeting to enter the secure room.", "video")
        notify(appointment.doctor.user_id, "Your consultation is starting now", "Click Join Meeting to enter the secure room.", "video")
        _emit_room(session.meeting_id, "meeting_unlocked", {"meeting_id": session.meeting_id})
    return session


def _can_access_session(session):
    appointment = _session_appointment(session)
    return bool(appointment and current_user_id() in {appointment.patient.user_id, appointment.doctor.user_id})


def _session_appointment(session):
    return session.appointment or (session.consultation.appointment if session.consultation else None)


def _scheduled_at(appointment):
    return datetime.combine(appointment.appointment_date, appointment.appointment_time)


def _emit_room(room, event, payload):
    if socketio and room:
        socketio.emit(event, payload, to=room)
