from flask import Blueprint, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func

from ..extensions import db
from ..models import (
    ActivityLog,
    Appointment,
    Doctor,
    LoginLog,
    Patient,
    Payment,
    Report,
    Role,
    Specialty,
    User,
)
from ..utils.activity import log_activity
from ..utils.security import current_user_id, role_required

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.get("/analytics")
@jwt_required()
@role_required("admin")
def analytics():
    revenue = db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter(Payment.status == "paid").scalar()
    return {
        "cards": {
            "users": User.query.count(),
            "doctors": Doctor.query.count(),
            "patients": Patient.query.count(),
            "appointments": Appointment.query.count(),
            "completed": Appointment.query.filter_by(status="completed").count(),
            "revenue": float(revenue or 0),
            "reports": Report.query.count(),
        },
        "appointments_by_status": dict(
            db.session.query(Appointment.status, func.count(Appointment.id)).group_by(Appointment.status).all()
        ),
    }


@admin_bp.get("/users")
@jwt_required()
@role_required("admin")
def list_users():
    role = request.args.get("role")
    query = User.query.join(Role)
    if role:
        query = query.filter(Role.name == role)
    return {"users": [user.to_dict() for user in query.order_by(User.created_at.desc()).all()]}


@admin_bp.post("/users")
@jwt_required()
@role_required("admin")
def create_user():
    data = request.get_json() or {}
    role = Role.query.filter_by(name=data.get("role")).first_or_404()
    if User.query.filter_by(email=data.get("email", "").lower()).first():
        return {"message": "Email already exists"}, 409
    user = User(role=role, full_name=data.get("full_name", ""), email=data.get("email", "").lower(), phone=data.get("phone"), status=data.get("status", "active"), email_verified=True)
    user.set_password(data.get("password", "ChangeMe123!"))
    db.session.add(user)
    db.session.flush()
    if role.name == "patient":
        db.session.add(Patient(user_id=user.id))
    if role.name == "doctor":
        specialty = Specialty.query.filter_by(name=data.get("specialty", "General Medicine")).first()
        if not specialty:
            specialty = Specialty(name=data.get("specialty", "General Medicine"))
            db.session.add(specialty)
            db.session.flush()
        db.session.add(Doctor(user_id=user.id, specialty_id=specialty.id, qualification=data.get("qualification"), consultation_fee=data.get("consultation_fee", 0), approved=True))
    log_activity(current_user_id(), "user_created", "users", user.id)
    db.session.commit()
    return {"message": "User created", "user": user.to_dict()}, 201


@admin_bp.put("/users/<int:user_id>")
@jwt_required()
@role_required("admin")
def update_user(user_id):
    user = User.query.get_or_404(user_id)
    data = request.get_json() or {}
    user.full_name = data.get("full_name", user.full_name)
    user.phone = data.get("phone", user.phone)
    user.status = data.get("status", user.status)
    if data.get("password"):
        user.set_password(data["password"])
    log_activity(current_user_id(), "user_updated", "users", user.id)
    db.session.commit()
    return {"message": "User updated", "user": user.to_dict()}


@admin_bp.delete("/users/<int:user_id>")
@jwt_required()
@role_required("admin")
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user_id():
        return {"message": "You cannot delete your own account"}, 400
    db.session.delete(user)
    log_activity(current_user_id(), "user_deleted", "users", user_id)
    db.session.commit()
    return {"message": "User deleted"}


@admin_bp.get("/doctors")
@jwt_required()
@role_required("admin")
def admin_doctors():
    return {"doctors": [doctor.to_dict() for doctor in Doctor.query.order_by(Doctor.created_at.desc()).all()]}


@admin_bp.put("/doctors/<int:doctor_id>/approval")
@jwt_required()
@role_required("admin")
def approve_doctor(doctor_id):
    doctor = Doctor.query.get_or_404(doctor_id)
    doctor.approved = bool((request.get_json() or {}).get("approved", True))
    log_activity(current_user_id(), "doctor_approval_updated", "doctors", doctor.id)
    db.session.commit()
    return {"message": "Doctor approval updated", "doctor": doctor.to_dict()}


@admin_bp.post("/specialties")
@jwt_required()
@role_required("admin")
def create_specialty():
    data = request.get_json() or {}
    specialty = Specialty(name=data.get("name", ""), description=data.get("description"))
    db.session.add(specialty)
    db.session.flush()
    log_activity(current_user_id(), "specialty_created", "specialties", specialty.id)
    db.session.commit()
    return {"message": "Specialty created", "specialty": {"id": specialty.id, "name": specialty.name}}, 201


@admin_bp.get("/patients")
@jwt_required()
@role_required("admin")
def admin_patients():
    return {"patients": [patient.to_dict() for patient in Patient.query.order_by(Patient.created_at.desc()).all()]}


@admin_bp.get("/logs")
@jwt_required()
@role_required("admin")
def logs():
    return {
        "activity_logs": [
            {
                "id": item.id,
                "user": item.user.full_name if item.user else None,
                "action": item.action,
                "resource_type": item.resource_type,
                "created_at": item.created_at.isoformat(),
            }
            for item in ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(100).all()
        ],
        "login_logs": [
            {
                "id": item.id,
                "user": item.user.full_name,
                "success": item.success,
                "message": item.message,
                "created_at": item.created_at.isoformat(),
            }
            for item in LoginLog.query.order_by(LoginLog.created_at.desc()).limit(100).all()
        ],
    }

