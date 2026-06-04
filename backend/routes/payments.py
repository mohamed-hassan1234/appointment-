from uuid import uuid4

from flask import Blueprint, request
from flask_jwt_extended import get_jwt, jwt_required

from ..extensions import db
from ..models import Appointment, Doctor, Patient, Payment, Transaction
from ..utils.activity import log_activity, notify
from ..utils.security import current_user_id, role_required

payments_bp = Blueprint("payments", __name__, url_prefix="/api/payments")


@payments_bp.post("")
@jwt_required()
@role_required("patient")
def create_payment():
    patient = Patient.query.filter_by(user_id=current_user_id()).first_or_404()
    data = request.get_json() or {}
    appointment = Appointment.query.filter_by(id=data.get("appointment_id"), patient_id=patient.id).first_or_404()
    amount = appointment.doctor.consultation_fee or data.get("amount", 0)
    payment = Payment(
        appointment_id=appointment.id,
        patient_id=patient.id,
        amount=amount,
        currency=data.get("currency", "USD"),
        method=data.get("method", "card"),
        status="paid",
        receipt_number=f"RCPT-{uuid4().hex[:10].upper()}",
    )
    db.session.add(payment)
    db.session.flush()
    db.session.add(Transaction(payment_id=payment.id, gateway_reference=f"SIM-{uuid4().hex}", status="success", raw_response="Simulated payment success"))
    appointment.status = "pending"
    notify(patient.user_id, "Payment confirmed", f"Receipt {payment.receipt_number} has been generated.", "payment")
    notify(appointment.doctor.user_id, "Appointment awaiting approval", f"{patient.user.full_name} has paid and is waiting for your decision.", "appointment")
    log_activity(current_user_id(), "payment_completed", "payments", payment.id)
    db.session.commit()
    return {"message": "Payment completed", "payment": payment.to_dict()}, 201


@payments_bp.get("")
@jwt_required()
def list_payments():
    role = get_jwt()["role"]
    query = Payment.query
    if role == "patient":
        patient = Patient.query.filter_by(user_id=current_user_id()).first_or_404()
        query = query.filter_by(patient_id=patient.id)
    elif role == "doctor":
        doctor = Doctor.query.filter_by(user_id=current_user_id()).first_or_404()
        query = query.join(Appointment).filter(Appointment.doctor_id == doctor.id)
    elif role != "admin":
        return {"message": "Forbidden"}, 403
    return {"payments": [item.to_dict() for item in query.order_by(Payment.created_at.desc()).all()]}


@payments_bp.get("/<int:payment_id>")
@jwt_required()
def payment_detail(payment_id):
    payment = Payment.query.get_or_404(payment_id)
    role = get_jwt()["role"]
    allowed = role == "admin" or (role == "patient" and payment.patient.user_id == current_user_id()) or (role == "doctor" and payment.appointment.doctor.user_id == current_user_id())
    if not allowed:
        return {"message": "Forbidden"}, 403
    return {"payment": payment.to_dict()}
