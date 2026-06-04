from datetime import datetime

from flask import Blueprint, current_app, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required

from ..extensions import db
from ..models import LoginLog, Patient, Role, User
from ..utils.activity import log_activity, notify
from ..utils.mail import make_token, read_token, send_email

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/patient/signup")
def patient_signup():
    data = request.get_json() or {}
    required = ["full_name", "email", "password"]
    missing = [field for field in required if not data.get(field)]
    if missing:
        return {"message": f"Missing fields: {', '.join(missing)}"}, 400
    if User.query.filter_by(email=data["email"].lower()).first():
        return {"message": "Email is already registered"}, 409

    role = Role.query.filter_by(name="patient").first()
    if not role:
        role = Role(name="patient", description="Patient portal user")
        db.session.add(role)
        db.session.flush()

    user = User(
        role=role,
        full_name=data["full_name"].strip(),
        email=data["email"].lower().strip(),
        phone=data.get("phone"),
        status="active",
    )
    user.set_password(data["password"])
    patient = Patient(
        user=user,
        gender=data.get("gender"),
        address=data.get("address"),
        emergency_contact=data.get("emergency_contact"),
        blood_group=data.get("blood_group"),
    )
    db.session.add(patient)
    db.session.flush()
    log_activity(user.id, "patient_signup", "users", user.id)
    token = make_token(user.email, "verify-email")
    verify_url = f"{current_app.config['APP_BASE_URL']}/api/auth/verify-email?token={token}"
    send_email("Verify your hospital account", [user.email], f"Open this link to verify your account: {verify_url}")
    notify(user.id, "Welcome", "Your patient account has been created.", "account")
    db.session.commit()
    return {"message": "Account created. Please verify your email.", "user": user.to_dict()}, 201


@auth_bp.post("/login")
def login():
    data = request.get_json() or {}
    user = User.query.filter_by(email=(data.get("email") or "").lower().strip()).first()
    expected_role = data.get("role")
    success = bool(user and user.check_password(data.get("password", "")))
    if not success:
        if user:
            db.session.add(_login_log(user, False, "Invalid password"))
            db.session.commit()
        return {"message": "Invalid email or password"}, 401
    if user.status != "active":
        db.session.add(_login_log(user, False, f"Account status is {user.status}"))
        db.session.commit()
        return {"message": f"Account is {user.status}"}, 403
    if expected_role and user.role.name != expected_role:
        return {"message": "This login page is not assigned to your account role"}, 403

    user.last_login_at = datetime.utcnow()
    db.session.add(_login_log(user, True, "Login successful"))
    log_activity(user.id, "login", "users", user.id)
    db.session.commit()
    access_token = create_access_token(identity=str(user.id), additional_claims={"role": user.role.name})
    return {
        "message": "Login successful",
        "access_token": access_token,
        "user": user.to_dict(),
        "dashboard": f"/dashboard/{user.role.name}",
    }


@auth_bp.get("/me")
@jwt_required()
def me():
    user = User.query.get_or_404(int(get_jwt_identity()))
    return {"user": user.to_dict()}


@auth_bp.post("/forgot-password")
def forgot_password():
    data = request.get_json() or {}
    user = User.query.filter_by(email=(data.get("email") or "").lower().strip()).first()
    if user:
        token = make_token(user.email, "reset-password")
        reset_url = f"{current_app.config['APP_BASE_URL']}/reset-password?token={token}"
        send_email("Reset your hospital password", [user.email], f"Reset your password here: {reset_url}")
    return {"message": "If the email exists, reset instructions have been sent."}


@auth_bp.post("/reset-password")
def reset_password():
    data = request.get_json() or {}
    try:
        email = read_token(data.get("token", ""), "reset-password")
    except Exception:
        return {"message": "Invalid or expired reset token"}, 400
    user = User.query.filter_by(email=email).first_or_404()
    if len(data.get("password", "")) < 8:
        return {"message": "Password must be at least 8 characters"}, 400
    user.set_password(data["password"])
    log_activity(user.id, "password_reset", "users", user.id)
    db.session.commit()
    return {"message": "Password reset successful"}


@auth_bp.get("/verify-email")
def verify_email():
    try:
        email = read_token(request.args.get("token", ""), "verify-email", max_age=86400)
    except Exception:
        return {"message": "Invalid or expired verification token"}, 400
    user = User.query.filter_by(email=email).first_or_404()
    user.email_verified = True
    log_activity(user.id, "email_verified", "users", user.id)
    db.session.commit()
    return {"message": "Email verified successfully"}


@auth_bp.post("/logout")
@jwt_required()
def logout():
    log_activity(int(get_jwt_identity()), "logout", "users", int(get_jwt_identity()))
    db.session.commit()
    return {"message": "Logged out"}


def _login_log(user, success, message):
    return LoginLog(
        user_id=user.id,
        ip_address=request.remote_addr,
        user_agent=request.headers.get("User-Agent", "")[:255],
        success=success,
        message=message,
    )

