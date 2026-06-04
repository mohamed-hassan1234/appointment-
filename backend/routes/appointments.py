from datetime import datetime
from uuid import uuid4

from flask import Blueprint, request
from flask_jwt_extended import get_jwt, jwt_required

from ..extensions import db
from ..models import Appointment, Consultation, Doctor, Patient, Schedule, VideoSession
from ..utils.activity import log_activity, notify
from ..utils.security import current_user_id, role_required

appointments_bp = Blueprint("appointments", __name__, url_prefix="/api/appointments")


@appointments_bp.post("")
@jwt_required()
@role_required("patient")
def book_appointment():
    patient = Patient.query.filter_by(user_id=current_user_id()).first_or_404()
    data = request.get_json() or {}
    doctor = Doctor.query.get_or_404(data.get("doctor_id"))
    schedule = Schedule.query.get(data.get("schedule_id")) if data.get("schedule_id") else None
    appointment = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        schedule_id=schedule.id if schedule else None,
        appointment_date=datetime.strptime(data["date"], "%Y-%m-%d").date(),
        appointment_time=datetime.strptime(data["time"], "%H:%M").time(),
        reason=data.get("reason"),
        confirmation_code=uuid4().hex[:12].upper(),
    )
    db.session.add(appointment)
    db.session.flush()
    notify(patient.user_id, "Appointment created", "Please complete payment to confirm your appointment.", "appointment")
    notify(doctor.user_id, "New appointment request", f"{patient.user.full_name} booked a consultation.", "appointment")
    log_activity(current_user_id(), "appointment_booked", "appointments", appointment.id)
    db.session.commit()
    return {"message": "Appointment booked pending payment", "appointment": appointment.to_dict()}, 201


@appointments_bp.get("")
@jwt_required()
def list_appointments():
    role = get_jwt()["role"]
    query = Appointment.query
    if role == "patient":
        patient = Patient.query.filter_by(user_id=current_user_id()).first_or_404()
        query = query.filter_by(patient_id=patient.id)
    elif role == "doctor":
        doctor = Doctor.query.filter_by(user_id=current_user_id()).first_or_404()
        query = query.filter_by(doctor_id=doctor.id)
    elif role != "admin":
        return {"message": "Forbidden"}, 403
    return {"appointments": [item.to_dict() for item in query.order_by(Appointment.appointment_date.desc()).all()]}


@appointments_bp.get("/<int:appointment_id>")
@jwt_required()
def appointment_detail(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    if not _can_access_appointment(appointment):
        return {"message": "Forbidden"}, 403
    return {"appointment": appointment.to_dict()}


@appointments_bp.put("/<int:appointment_id>/status")
@jwt_required()
@role_required("doctor", "admin")
def update_appointment_status(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    status = (request.get_json() or {}).get("status")
    if status not in {"pending_payment", "pending", "confirmed", "cancelled", "completed"}:
        return {"message": "Invalid appointment status"}, 400
    if get_jwt()["role"] == "doctor" and appointment.doctor.user_id != current_user_id():
        return {"message": "Forbidden"}, 403
    appointment.status = status
    session = None
    if status == "confirmed":
        session = _ensure_video_session(appointment)
        notify(appointment.doctor.user_id, "Meeting scheduled", f"Secure meeting {session.meeting_id} is locked until the appointment time.", "video")
        notify(appointment.patient.user_id, "Appointment confirmed", "Your consultation meeting has been scheduled.", "appointment")
    if status == "completed" and not appointment.consultation:
        db.session.add(Consultation(appointment_id=appointment.id))
    notify(appointment.patient.user_id, "Appointment updated", f"Your appointment is now {status}.", "appointment")
    log_activity(current_user_id(), "appointment_status_updated", "appointments", appointment.id)
    db.session.commit()
    return {"message": "Appointment updated", "appointment": appointment.to_dict()}


def _can_access_appointment(appointment):
    role = get_jwt()["role"]
    if role == "admin":
        return True
    user_id = current_user_id()
    return user_id in {appointment.patient.user_id, appointment.doctor.user_id}


def _ensure_video_session(appointment):
    consultation = appointment.consultation or Consultation(appointment_id=appointment.id)
    db.session.add(consultation)
    db.session.flush()
    session = appointment.video_session or consultation.video_session
    if not session:
        meeting_id = f"meeting-{uuid4().hex[:10]}"
        session = VideoSession(
            appointment_id=appointment.id,
            consultation_id=consultation.id,
            doctor_id=appointment.doctor_id,
            patient_id=appointment.patient_id,
            meeting_id=meeting_id,
            room_name=meeting_id,
            provider="webrtc",
            status="scheduled",
            start_time=datetime.combine(appointment.appointment_date, appointment.appointment_time),
        )
    else:
        session.appointment_id = appointment.id
        session.consultation_id = consultation.id
        session.doctor_id = appointment.doctor_id
        session.patient_id = appointment.patient_id
        session.meeting_id = session.meeting_id or session.room_name or f"meeting-{uuid4().hex[:10]}"
        session.room_name = session.room_name or session.meeting_id
        session.start_time = session.start_time or datetime.combine(appointment.appointment_date, appointment.appointment_time)
        if session.status not in {"active", "ended"}:
            session.status = "scheduled"
    db.session.add(session)
    return session
