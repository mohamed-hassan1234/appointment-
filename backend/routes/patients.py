from flask import Blueprint, request
from flask_jwt_extended import get_jwt, jwt_required

from ..extensions import db
from ..models import Appointment, Complaint, Doctor, MedicalHistory, Patient
from ..utils.activity import log_activity
from ..utils.files import save_upload
from ..utils.security import current_user_id, role_required

patients_bp = Blueprint("patients", __name__, url_prefix="/api/patients")


@patients_bp.get("/me")
@jwt_required()
@role_required("patient")
def my_patient_profile():
    patient = Patient.query.filter_by(user_id=current_user_id()).first_or_404()
    return {"patient": patient.to_dict()}


@patients_bp.get("/<int:patient_id>")
@jwt_required()
def patient_detail(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    role = get_jwt()["role"]
    if role == "patient" and patient.user_id != current_user_id():
        return {"message": "Forbidden"}, 403
    if role == "doctor":
        doctor = Doctor.query.filter_by(user_id=current_user_id()).first_or_404()
        has_assignment = Appointment.query.filter_by(doctor_id=doctor.id, patient_id=patient.id).first()
        if not has_assignment:
            return {"message": "Forbidden"}, 403
    if role not in {"admin", "doctor", "patient"}:
        return {"message": "Forbidden"}, 403
    return {"patient": patient.to_dict()}


@patients_bp.put("/me")
@jwt_required()
@role_required("patient")
def update_patient_profile():
    patient = Patient.query.filter_by(user_id=current_user_id()).first_or_404()
    data = request.get_json() or {}
    patient.gender = data.get("gender", patient.gender)
    patient.address = data.get("address", patient.address)
    patient.emergency_contact = data.get("emergency_contact", patient.emergency_contact)
    patient.blood_group = data.get("blood_group", patient.blood_group)
    log_activity(current_user_id(), "patient_profile_updated", "patients", patient.id)
    db.session.commit()
    return {"message": "Profile updated", "patient": patient.to_dict()}


@patients_bp.post("/me/complaints")
@jwt_required()
@role_required("patient")
def create_complaint():
    patient = Patient.query.filter_by(user_id=current_user_id()).first_or_404()
    data = request.get_json() or {}
    complaint = Complaint(
        patient_id=patient.id,
        symptoms=data.get("symptoms", ""),
        description=data.get("description"),
        emergency_level=data.get("emergency_level", "low"),
    )
    db.session.add(complaint)
    db.session.flush()
    log_activity(current_user_id(), "complaint_created", "complaints", complaint.id)
    db.session.commit()
    return {"message": "Complaint recorded", "complaint": complaint.to_dict()}, 201


@patients_bp.get("/me/complaints")
@jwt_required()
@role_required("patient")
def my_complaints():
    patient = Patient.query.filter_by(user_id=current_user_id()).first_or_404()
    return {"complaints": [item.to_dict() for item in Complaint.query.filter_by(patient_id=patient.id).order_by(Complaint.created_at.desc()).all()]}


@patients_bp.post("/me/medical-history")
@jwt_required()
@role_required("patient")
def create_medical_history():
    patient = Patient.query.filter_by(user_id=current_user_id()).first_or_404()
    data = request.form if request.form else (request.get_json() or {})
    try:
        document_path = save_upload(request.files.get("document"), "medical-documents") if request.files else None
        test_report_path = save_upload(request.files.get("test_report"), "test-reports") if request.files else None
    except ValueError as exc:
        return {"message": str(exc)}, 400
    history = MedicalHistory(
        patient_id=patient.id,
        previous_diseases=data.get("previous_diseases"),
        previous_medications=data.get("previous_medications"),
        allergies=data.get("allergies"),
        surgeries=data.get("surgeries"),
        document_path=document_path,
        test_report_path=test_report_path,
    )
    db.session.add(history)
    db.session.flush()
    log_activity(current_user_id(), "medical_history_created", "medical_histories", history.id)
    db.session.commit()
    return {"message": "Medical history saved", "id": history.id}, 201
