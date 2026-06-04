from datetime import datetime

from flask import Blueprint, request
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models import Doctor, Schedule, Specialty, User
from ..utils.activity import log_activity
from ..utils.security import current_user_id, role_required

doctors_bp = Blueprint("doctors", __name__, url_prefix="/api/doctors")


@doctors_bp.get("")
def list_doctors():
    query = Doctor.query.join(User).outerjoin(Specialty).filter(Doctor.approved.is_(True))
    search = request.args.get("search")
    specialty = request.args.get("specialty")
    availability = request.args.get("availability")
    if search:
        pattern = f"%{search}%"
        query = query.filter(db.or_(User.full_name.ilike(pattern), Specialty.name.ilike(pattern), Doctor.hospital_department.ilike(pattern)))
    if specialty:
        query = query.filter(Specialty.name.ilike(f"%{specialty}%"))
    if availability:
        query = query.filter(Doctor.availability_status == availability)
    return {"doctors": [doctor.to_dict() for doctor in query.order_by(User.full_name).all()]}


@doctors_bp.get("/specialties")
def list_specialties():
    return {"specialties": [{"id": item.id, "name": item.name, "description": item.description} for item in Specialty.query.order_by(Specialty.name).all()]}


@doctors_bp.get("/me")
@jwt_required()
@role_required("doctor")
def my_doctor_profile():
    doctor = Doctor.query.filter_by(user_id=current_user_id()).first_or_404()
    return {"doctor": doctor.to_dict()}


@doctors_bp.get("/<int:doctor_id>")
def doctor_detail(doctor_id):
    doctor = Doctor.query.get_or_404(doctor_id)
    return {"doctor": doctor.to_dict()}


@doctors_bp.get("/<int:doctor_id>/schedules")
def doctor_schedules(doctor_id):
    query = Schedule.query.filter_by(doctor_id=doctor_id, is_available=True)
    if request.args.get("date"):
        query = query.filter(Schedule.schedule_date == datetime.strptime(request.args["date"], "%Y-%m-%d").date())
    return {"schedules": [schedule.to_dict() for schedule in query.order_by(Schedule.schedule_date, Schedule.start_time).all()]}


@doctors_bp.put("/me/profile")
@jwt_required()
@role_required("doctor")
def update_profile():
    doctor = Doctor.query.filter_by(user_id=current_user_id()).first_or_404()
    data = request.get_json() or {}
    doctor.qualification = data.get("qualification", doctor.qualification)
    doctor.experience_years = data.get("experience_years", doctor.experience_years)
    doctor.consultation_fee = data.get("consultation_fee", doctor.consultation_fee)
    doctor.hospital_department = data.get("hospital_department", doctor.hospital_department)
    doctor.bio = data.get("bio", doctor.bio)
    doctor.availability_status = data.get("availability_status", doctor.availability_status)
    if data.get("specialty_id"):
        doctor.specialty_id = data["specialty_id"]
    log_activity(current_user_id(), "doctor_profile_updated", "doctors", doctor.id)
    db.session.commit()
    return {"message": "Profile updated", "doctor": doctor.to_dict()}


@doctors_bp.post("/me/schedules")
@jwt_required()
@role_required("doctor")
def create_schedule():
    doctor = Doctor.query.filter_by(user_id=current_user_id()).first_or_404()
    data = request.get_json() or {}
    schedule = Schedule(
        doctor_id=doctor.id,
        schedule_date=datetime.strptime(data["date"], "%Y-%m-%d").date(),
        start_time=datetime.strptime(data["start_time"], "%H:%M").time(),
        end_time=datetime.strptime(data["end_time"], "%H:%M").time(),
        slot_minutes=int(data.get("slot_minutes", 30)),
        is_available=bool(data.get("is_available", True)),
    )
    db.session.add(schedule)
    db.session.flush()
    log_activity(current_user_id(), "schedule_created", "schedules", schedule.id)
    db.session.commit()
    return {"message": "Schedule created", "schedule": schedule.to_dict()}, 201


@doctors_bp.put("/me/schedules/<int:schedule_id>")
@jwt_required()
@role_required("doctor")
def update_schedule(schedule_id):
    doctor = Doctor.query.filter_by(user_id=current_user_id()).first_or_404()
    schedule = Schedule.query.filter_by(id=schedule_id, doctor_id=doctor.id).first_or_404()
    data = request.get_json() or {}
    if data.get("date"):
        schedule.schedule_date = datetime.strptime(data["date"], "%Y-%m-%d").date()
    if data.get("start_time"):
        schedule.start_time = datetime.strptime(data["start_time"], "%H:%M").time()
    if data.get("end_time"):
        schedule.end_time = datetime.strptime(data["end_time"], "%H:%M").time()
    if "is_available" in data:
        schedule.is_available = bool(data["is_available"])
    if data.get("slot_minutes"):
        schedule.slot_minutes = int(data["slot_minutes"])
    log_activity(current_user_id(), "schedule_updated", "schedules", schedule.id)
    db.session.commit()
    return {"message": "Schedule updated", "schedule": schedule.to_dict()}
