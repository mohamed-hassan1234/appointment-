from flask import Blueprint, send_file, request
from flask_jwt_extended import get_jwt, jwt_required

from ..extensions import db
from ..models import Appointment, Diagnosis, Doctor, Patient, Prescription, Report
from ..utils.activity import log_activity, notify
from ..utils.pdf import build_report_pdf
from ..utils.security import current_user_id, role_required

reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


@reports_bp.post("")
@jwt_required()
@role_required("doctor")
def create_report():
    doctor = Doctor.query.filter_by(user_id=current_user_id()).first_or_404()
    data = request.get_json() or {}
    appointment = Appointment.query.filter_by(id=data.get("appointment_id"), doctor_id=doctor.id).first_or_404()
    report = Report(
        appointment_id=appointment.id,
        doctor_id=doctor.id,
        patient_id=appointment.patient_id,
        title=data.get("title", "Diagnosis Report"),
        diagnosis_summary=data.get("diagnosis_summary", ""),
        treatment_plan=data.get("treatment_plan"),
        recommendations=data.get("recommendations"),
        patient_status=data.get("patient_status", "treatable_locally"),
    )
    appointment.patient.status = report.patient_status
    appointment.status = "completed"
    db.session.add(report)
    db.session.flush()
    for item in data.get("diagnoses", []):
        db.session.add(Diagnosis(report_id=report.id, condition_name=item["condition_name"], severity=item.get("severity", "mild"), notes=item.get("notes")))
    for item in data.get("prescriptions", []):
        db.session.add(Prescription(report_id=report.id, medicine=item["medicine"], dosage=item["dosage"], frequency=item.get("frequency"), duration=item.get("duration"), instructions=item.get("instructions")))
    report.pdf_path = build_report_pdf(report)
    notify(appointment.patient.user_id, "Report ready", "Your diagnosis report is available.", "report")
    log_activity(current_user_id(), "report_created", "reports", report.id)
    db.session.commit()
    return {"message": "Report created", "report": report.to_dict()}, 201


@reports_bp.get("")
@jwt_required()
def list_reports():
    role = get_jwt()["role"]
    query = Report.query
    if role == "patient":
        patient = Patient.query.filter_by(user_id=current_user_id()).first_or_404()
        query = query.filter_by(patient_id=patient.id)
    elif role == "doctor":
        doctor = Doctor.query.filter_by(user_id=current_user_id()).first_or_404()
        query = query.filter_by(doctor_id=doctor.id)
    elif role != "admin":
        return {"message": "Forbidden"}, 403
    return {"reports": [item.to_dict() for item in query.order_by(Report.created_at.desc()).all()]}


@reports_bp.get("/<int:report_id>")
@jwt_required()
def report_detail(report_id):
    report = Report.query.get_or_404(report_id)
    role = get_jwt()["role"]
    allowed = role == "admin" or (role == "patient" and report.patient.user_id == current_user_id()) or (role == "doctor" and report.doctor.user_id == current_user_id())
    if not allowed:
        return {"message": "Forbidden"}, 403
    return {"report": report.to_dict()}


@reports_bp.get("/<int:report_id>/download")
@jwt_required()
def download_report(report_id):
    report = Report.query.get_or_404(report_id)
    role = get_jwt()["role"]
    allowed = role == "admin" or (role == "patient" and report.patient.user_id == current_user_id()) or (role == "doctor" and report.doctor.user_id == current_user_id())
    if not allowed:
        return {"message": "Forbidden"}, 403
    if not report.pdf_path:
        report.pdf_path = build_report_pdf(report)
        db.session.commit()
    return send_file(report.pdf_path, as_attachment=True, download_name=f"report-{report.id}.pdf")
