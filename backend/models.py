from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


role_permissions = db.Table(
    "role_permissions",
    db.Column("role_id", db.Integer, db.ForeignKey("roles.id"), primary_key=True),
    db.Column("permission_id", db.Integer, db.ForeignKey("permissions.id"), primary_key=True),
)


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class Role(db.Model, TimestampMixin):
    __tablename__ = "roles"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255))
    permissions = db.relationship("Permission", secondary=role_permissions, backref="roles")


class Permission(db.Model, TimestampMixin):
    __tablename__ = "permissions"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.String(255))


class User(db.Model, TimestampMixin):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    role_id = db.Column(db.Integer, db.ForeignKey("roles.id"), nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(35), index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    status = db.Column(db.Enum("active", "inactive", "pending", "suspended"), default="active", nullable=False)
    email_verified = db.Column(db.Boolean, default=False, nullable=False)
    last_login_at = db.Column(db.DateTime)
    role = db.relationship("Role", backref="users")
    patient = db.relationship("Patient", back_populates="user", uselist=False, cascade="all, delete-orphan")
    doctor = db.relationship("Doctor", back_populates="user", uselist=False, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "phone": self.phone,
            "role": self.role.name,
            "status": self.status,
            "email_verified": self.email_verified,
        }


class Patient(db.Model, TimestampMixin):
    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    date_of_birth = db.Column(db.Date)
    gender = db.Column(db.Enum("female", "male", "other"))
    address = db.Column(db.String(255))
    emergency_contact = db.Column(db.String(120))
    blood_group = db.Column(db.String(5))
    status = db.Column(
        db.Enum("new", "treatable_locally", "cannot_cure_locally", "travel_abroad", "advanced_treatment"),
        default="new",
        nullable=False,
    )
    user = db.relationship("User", back_populates="patient")

    def to_dict(self):
        return {
            "id": self.id,
            "user": self.user.to_dict(),
            "date_of_birth": self.date_of_birth.isoformat() if self.date_of_birth else None,
            "gender": self.gender,
            "address": self.address,
            "blood_group": self.blood_group,
            "status": self.status,
        }


class Specialty(db.Model, TimestampMixin):
    __tablename__ = "specialties"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False, index=True)
    description = db.Column(db.Text)


class Doctor(db.Model, TimestampMixin):
    __tablename__ = "doctors"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    specialty_id = db.Column(db.Integer, db.ForeignKey("specialties.id"), index=True)
    qualification = db.Column(db.String(255))
    experience_years = db.Column(db.Integer, default=0)
    consultation_fee = db.Column(db.Numeric(10, 2), default=0)
    hospital_department = db.Column(db.String(120))
    bio = db.Column(db.Text)
    profile_image = db.Column(db.String(255))
    availability_status = db.Column(db.Enum("available", "busy", "offline"), default="available", nullable=False)
    approved = db.Column(db.Boolean, default=False, nullable=False)
    user = db.relationship("User", back_populates="doctor")
    specialty = db.relationship("Specialty", backref="doctors")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.user.full_name,
            "email": self.user.email,
            "phone": self.user.phone,
            "specialty": self.specialty.name if self.specialty else None,
            "specialty_id": self.specialty_id,
            "qualification": self.qualification,
            "experience_years": self.experience_years,
            "consultation_fee": float(self.consultation_fee or 0),
            "hospital_department": self.hospital_department,
            "bio": self.bio,
            "profile_image": self.profile_image,
            "availability_status": self.availability_status,
            "approved": self.approved,
        }


class Schedule(db.Model, TimestampMixin):
    __tablename__ = "schedules"

    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=False, index=True)
    schedule_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    slot_minutes = db.Column(db.Integer, default=30, nullable=False)
    is_available = db.Column(db.Boolean, default=True, nullable=False)
    doctor = db.relationship("Doctor", backref="schedules")

    __table_args__ = (db.Index("ix_schedule_doctor_date", "doctor_id", "schedule_date"),)

    def to_dict(self):
        return {
            "id": self.id,
            "doctor_id": self.doctor_id,
            "date": self.schedule_date.isoformat(),
            "start_time": self.start_time.strftime("%H:%M"),
            "end_time": self.end_time.strftime("%H:%M"),
            "slot_minutes": self.slot_minutes,
            "is_available": self.is_available,
        }


class MedicalHistory(db.Model, TimestampMixin):
    __tablename__ = "medical_histories"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    previous_diseases = db.Column(db.Text)
    previous_medications = db.Column(db.Text)
    allergies = db.Column(db.Text)
    surgeries = db.Column(db.Text)
    document_path = db.Column(db.String(255))
    test_report_path = db.Column(db.String(255))
    patient = db.relationship("Patient", backref="medical_histories")


class Complaint(db.Model, TimestampMixin):
    __tablename__ = "complaints"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    symptoms = db.Column(db.Text, nullable=False)
    description = db.Column(db.Text)
    emergency_level = db.Column(db.Enum("low", "medium", "high", "critical"), default="low", nullable=False)
    patient = db.relationship("Patient", backref="complaints")

    def to_dict(self):
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "symptoms": self.symptoms,
            "description": self.description,
            "emergency_level": self.emergency_level,
            "created_at": self.created_at.isoformat(),
        }


class Appointment(db.Model, TimestampMixin):
    __tablename__ = "appointments"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=False, index=True)
    schedule_id = db.Column(db.Integer, db.ForeignKey("schedules.id"), index=True)
    appointment_date = db.Column(db.Date, nullable=False, index=True)
    appointment_time = db.Column(db.Time, nullable=False)
    status = db.Column(
        db.Enum("pending_payment", "pending", "confirmed", "cancelled", "completed"),
        default="pending_payment",
        nullable=False,
    )
    reason = db.Column(db.Text)
    confirmation_code = db.Column(db.String(40), unique=True, index=True)
    patient = db.relationship("Patient", backref="appointments")
    doctor = db.relationship("Doctor", backref="appointments")
    schedule = db.relationship("Schedule", backref="appointments")

    def to_dict(self):
        scheduled_at = datetime.combine(self.appointment_date, self.appointment_time)
        video_session = self.video_session or (self.consultation.video_session if self.consultation and self.consultation.video_session else None)
        return {
            "id": self.id,
            "patient": self.patient.user.full_name,
            "patient_id": self.patient_id,
            "doctor": self.doctor.user.full_name,
            "doctor_id": self.doctor_id,
            "date": self.appointment_date.isoformat(),
            "time": self.appointment_time.strftime("%H:%M"),
            "scheduled_at": scheduled_at.isoformat(),
            "status": self.status,
            "reason": self.reason,
            "confirmation_code": self.confirmation_code,
            "meeting_id": video_session.meeting_id if video_session else None,
            "meeting_status": video_session.status if video_session else None,
        }


class Consultation(db.Model, TimestampMixin):
    __tablename__ = "consultations"

    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointments.id"), unique=True, nullable=False)
    started_at = db.Column(db.DateTime)
    ended_at = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    appointment = db.relationship("Appointment", backref=db.backref("consultation", uselist=False))


class VideoSession(db.Model, TimestampMixin):
    __tablename__ = "video_sessions"

    id = db.Column(db.Integer, primary_key=True)
    consultation_id = db.Column(db.Integer, db.ForeignKey("consultations.id"), nullable=True, index=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointments.id"), unique=True, nullable=True, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=True, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=True, index=True)
    meeting_id = db.Column(db.String(80), unique=True, nullable=True, index=True)
    room_name = db.Column(db.String(80), unique=True, nullable=True)
    provider = db.Column(db.Enum("webrtc", "agora", "zoom"), default="webrtc", nullable=False)
    status = db.Column(db.Enum("scheduled", "waiting", "active", "ended", "cancelled"), default="scheduled", nullable=False)
    start_time = db.Column(db.DateTime, nullable=True, index=True)
    end_time = db.Column(db.DateTime)
    started_at = db.Column(db.DateTime)
    ended_at = db.Column(db.DateTime)
    consultation = db.relationship("Consultation", backref=db.backref("video_session", uselist=False))
    appointment = db.relationship("Appointment", backref=db.backref("video_session", uselist=False))
    doctor = db.relationship("Doctor", backref="video_sessions")
    patient = db.relationship("Patient", backref="video_sessions")

    def scheduled_at(self):
        if self.start_time:
            return self.start_time
        if self.appointment:
            return datetime.combine(self.appointment.appointment_date, self.appointment.appointment_time)
        if self.consultation and self.consultation.appointment:
            appointment = self.consultation.appointment
            return datetime.combine(appointment.appointment_date, appointment.appointment_time)
        return None

    def to_dict(self):
        appointment = self.appointment or (self.consultation.appointment if self.consultation else None)
        scheduled_at = self.scheduled_at()
        return {
            "id": self.id,
            "appointment_id": appointment.id if appointment else self.appointment_id,
            "consultation_id": self.consultation_id,
            "doctor_id": self.doctor_id or (appointment.doctor_id if appointment else None),
            "patient_id": self.patient_id or (appointment.patient_id if appointment else None),
            "meeting_id": self.meeting_id or self.room_name,
            "room_name": self.room_name or self.meeting_id,
            "provider": self.provider,
            "status": self.status,
            "start_time": scheduled_at.isoformat() if scheduled_at else None,
            "end_time": (self.end_time or self.ended_at).isoformat() if (self.end_time or self.ended_at) else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
        }


class Message(db.Model, TimestampMixin):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    consultation_id = db.Column(db.Integer, db.ForeignKey("consultations.id"), nullable=False, index=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    file_path = db.Column(db.String(255))
    file_name = db.Column(db.String(255))
    file_type = db.Column(db.String(120))
    consultation = db.relationship("Consultation", backref="messages")
    sender = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "consultation_id": self.consultation_id,
            "sender": self.sender.full_name,
            "sender_id": self.sender_id,
            "body": self.body,
            "file_name": self.file_name,
            "file_type": self.file_type,
            "download_url": f"/api/video/messages/{self.id}/download" if self.file_path else None,
            "created_at": self.created_at.isoformat(),
        }


class CaseDiscussion(db.Model, TimestampMixin):
    __tablename__ = "case_discussions"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointments.id"), nullable=False, index=True)
    created_by_doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=False, index=True)
    title = db.Column(db.String(180), nullable=False)
    consultation_reason = db.Column(db.Text)
    medical_question = db.Column(db.Text, nullable=False)
    priority = db.Column(db.Enum("low", "normal", "high", "urgent"), default="normal", nullable=False)
    status = db.Column(db.Enum("open", "resolved", "closed"), default="open", nullable=False, index=True)
    consensus_summary = db.Column(db.Text)
    share_with_patient = db.Column(db.Boolean, default=False, nullable=False)
    resolved_at = db.Column(db.DateTime)
    closed_at = db.Column(db.DateTime)
    patient = db.relationship("Patient", backref="case_discussions")
    appointment = db.relationship("Appointment", backref="case_discussions")
    creator = db.relationship("Doctor", foreign_keys=[created_by_doctor_id], backref="owned_case_discussions")

    def to_summary_dict(self, doctor_id=None):
        participant = None
        if doctor_id is not None:
            participant = next((item for item in self.participants if item.doctor_id == doctor_id), None)
        unread_count = 0
        if participant and participant.invitation_status == "accepted":
            query = CaseDiscussionMessage.query.filter_by(discussion_id=self.id)
            if participant.last_read_at:
                query = query.filter(CaseDiscussionMessage.created_at > participant.last_read_at)
            unread_count = query.filter(CaseDiscussionMessage.sender_doctor_id != doctor_id).count()
        last_message = (
            CaseDiscussionMessage.query.filter_by(discussion_id=self.id)
            .order_by(CaseDiscussionMessage.created_at.desc())
            .first()
        )
        last_activity = last_message.created_at if last_message else self.updated_at
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "patient_name": self.patient.user.full_name if self.patient else None,
            "appointment_id": self.appointment_id,
            "title": self.title,
            "consultation_reason": self.consultation_reason,
            "medical_question": self.medical_question,
            "priority": self.priority,
            "status": self.status,
            "share_with_patient": self.share_with_patient,
            "resolved_at": self.resolved_at.isoformat() if self.resolved_at else None,
            "closed_at": self.closed_at.isoformat() if self.closed_at else None,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "last_activity_at": last_activity.isoformat() if last_activity else None,
            "unread_count": unread_count,
            "participants": [item.to_dict() for item in self.participants],
        }

    def to_detail_dict(self, doctor_id=None, include_summary=True):
        payload = self.to_summary_dict(doctor_id)
        payload.update(
            {
                "patient": {
                    "id": self.patient.id,
                    "name": self.patient.user.full_name,
                    "gender": self.patient.gender,
                    "blood_group": self.patient.blood_group,
                    "status": self.patient.status,
                }
                if self.patient
                else None,
                "appointment": self.appointment.to_dict() if self.appointment else None,
                "created_by_doctor_id": self.created_by_doctor_id,
                "owner_name": self.creator.user.full_name if self.creator and self.creator.user else None,
            }
        )
        if include_summary:
            payload["consensus_summary"] = self.consensus_summary
        return payload


class CaseDiscussionParticipant(db.Model, TimestampMixin):
    __tablename__ = "case_discussion_participants"

    id = db.Column(db.Integer, primary_key=True)
    discussion_id = db.Column(db.Integer, db.ForeignKey("case_discussions.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=False, index=True)
    invited_by_doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=False, index=True)
    invitation_status = db.Column(db.Enum("pending", "accepted", "declined", "removed"), default="pending", nullable=False)
    participant_role = db.Column(db.Enum("owner", "consultant"), default="consultant", nullable=False)
    invited_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    responded_at = db.Column(db.DateTime)
    last_read_at = db.Column(db.DateTime)
    discussion = db.relationship("CaseDiscussion", backref="participants")
    doctor = db.relationship("Doctor", foreign_keys=[doctor_id], backref="case_discussion_memberships")
    invited_by = db.relationship("Doctor", foreign_keys=[invited_by_doctor_id])

    __table_args__ = (db.UniqueConstraint("discussion_id", "doctor_id", name="uq_case_discussion_doctor"),)

    def to_dict(self):
        return {
            "id": self.id,
            "discussion_id": self.discussion_id,
            "doctor_id": self.doctor_id,
            "doctor_name": self.doctor.user.full_name if self.doctor and self.doctor.user else None,
            "specialty": self.doctor.specialty.name if self.doctor and self.doctor.specialty else None,
            "invited_by_doctor_id": self.invited_by_doctor_id,
            "invitation_status": self.invitation_status,
            "participant_role": self.participant_role,
            "invited_at": self.invited_at.isoformat() if self.invited_at else None,
            "responded_at": self.responded_at.isoformat() if self.responded_at else None,
            "last_read_at": self.last_read_at.isoformat() if self.last_read_at else None,
        }


class CaseDiscussionMessage(db.Model, TimestampMixin):
    __tablename__ = "case_discussion_messages"

    id = db.Column(db.Integer, primary_key=True)
    discussion_id = db.Column(db.Integer, db.ForeignKey("case_discussions.id"), nullable=False, index=True)
    sender_doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=True, index=True)
    message_type = db.Column(db.Enum("text", "recommendation", "system"), default="text", nullable=False)
    body = db.Column(db.Text, nullable=False)
    is_redacted = db.Column(db.Boolean, default=False, nullable=False)
    redacted_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    redacted_at = db.Column(db.DateTime)
    discussion = db.relationship("CaseDiscussion", backref="messages")
    sender = db.relationship("Doctor", backref="case_discussion_messages")
    redacted_by = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "discussion_id": self.discussion_id,
            "sender_doctor_id": self.sender_doctor_id,
            "sender_name": self.sender.user.full_name if self.sender and self.sender.user else "System",
            "sender_specialty": self.sender.specialty.name if self.sender and self.sender.specialty else None,
            "message_type": self.message_type,
            "body": "This message was redacted." if self.is_redacted else self.body,
            "is_redacted": self.is_redacted,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "attachments": [item.to_dict() for item in self.attachments],
        }


class CaseDiscussionAttachment(db.Model):
    __tablename__ = "case_discussion_attachments"

    id = db.Column(db.Integer, primary_key=True)
    discussion_id = db.Column(db.Integer, db.ForeignKey("case_discussions.id"), nullable=False, index=True)
    message_id = db.Column(db.Integer, db.ForeignKey("case_discussion_messages.id"), nullable=False, index=True)
    uploaded_by_doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=False, index=True)
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    mime_type = db.Column(db.String(120), nullable=False)
    file_size = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    discussion = db.relationship("CaseDiscussion", backref="attachments")
    message = db.relationship("CaseDiscussionMessage", backref="attachments")
    uploaded_by = db.relationship("Doctor")

    def to_dict(self):
        return {
            "id": self.id,
            "discussion_id": self.discussion_id,
            "message_id": self.message_id,
            "uploaded_by_doctor_id": self.uploaded_by_doctor_id,
            "original_filename": self.original_filename,
            "mime_type": self.mime_type,
            "file_size": self.file_size,
            "created_at": self.created_at.isoformat(),
            "download_url": f"/api/case-discussions/attachments/{self.id}/download",
        }


class CaseRecommendation(db.Model, TimestampMixin):
    __tablename__ = "case_recommendations"

    id = db.Column(db.Integer, primary_key=True)
    discussion_id = db.Column(db.Integer, db.ForeignKey("case_discussions.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=False, index=True)
    recommendation_type = db.Column(db.Enum("diagnosis", "treatment", "medication", "test", "referral", "other"), nullable=False)
    recommendation = db.Column(db.Text, nullable=False)
    rationale = db.Column(db.Text)
    discussion = db.relationship("CaseDiscussion", backref="recommendations")
    doctor = db.relationship("Doctor", backref="case_recommendations")

    def to_dict(self):
        return {
            "id": self.id,
            "discussion_id": self.discussion_id,
            "doctor_id": self.doctor_id,
            "doctor_name": self.doctor.user.full_name if self.doctor and self.doctor.user else None,
            "specialty": self.doctor.specialty.name if self.doctor and self.doctor.specialty else None,
            "recommendation_type": self.recommendation_type,
            "recommendation": self.recommendation,
            "rationale": self.rationale,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class Report(db.Model, TimestampMixin):
    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointments.id"), nullable=False, index=True)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctors.id"), nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    diagnosis_summary = db.Column(db.Text, nullable=False)
    treatment_plan = db.Column(db.Text)
    recommendations = db.Column(db.Text)
    patient_status = db.Column(
        db.Enum("treatable_locally", "cannot_cure_locally", "travel_abroad", "advanced_treatment"),
        nullable=False,
    )
    pdf_path = db.Column(db.String(255))
    appointment = db.relationship("Appointment", backref="reports")
    doctor = db.relationship("Doctor", backref="reports")
    patient = db.relationship("Patient", backref="reports")

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "appointment_id": self.appointment_id,
            "doctor": self.doctor.user.full_name,
            "patient": self.patient.user.full_name,
            "diagnosis_summary": self.diagnosis_summary,
            "treatment_plan": self.treatment_plan,
            "recommendations": self.recommendations,
            "patient_status": self.patient_status,
            "created_at": self.created_at.isoformat(),
        }


class Diagnosis(db.Model, TimestampMixin):
    __tablename__ = "diagnoses"

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("reports.id"), nullable=False, index=True)
    condition_name = db.Column(db.String(160), nullable=False)
    severity = db.Column(db.Enum("mild", "moderate", "severe", "critical"), default="mild")
    notes = db.Column(db.Text)
    report = db.relationship("Report", backref="diagnoses")


class Prescription(db.Model, TimestampMixin):
    __tablename__ = "prescriptions"

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("reports.id"), nullable=False, index=True)
    medicine = db.Column(db.String(160), nullable=False)
    dosage = db.Column(db.String(120), nullable=False)
    frequency = db.Column(db.String(120))
    duration = db.Column(db.String(120))
    instructions = db.Column(db.Text)
    report = db.relationship("Report", backref="prescriptions")


class Payment(db.Model, TimestampMixin):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointments.id"), nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False, index=True)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    currency = db.Column(db.String(10), default="USD", nullable=False)
    method = db.Column(db.Enum("card", "mobile_money", "bank", "cash"), default="card", nullable=False)
    status = db.Column(db.Enum("pending", "paid", "failed", "refunded"), default="pending", nullable=False)
    receipt_number = db.Column(db.String(60), unique=True, index=True)
    appointment = db.relationship("Appointment", backref="payments")
    patient = db.relationship("Patient", backref="payments")

    def to_dict(self):
        return {
            "id": self.id,
            "appointment_id": self.appointment_id,
            "amount": float(self.amount),
            "currency": self.currency,
            "method": self.method,
            "status": self.status,
            "receipt_number": self.receipt_number,
            "created_at": self.created_at.isoformat(),
        }


class Transaction(db.Model, TimestampMixin):
    __tablename__ = "transactions"

    id = db.Column(db.Integer, primary_key=True)
    payment_id = db.Column(db.Integer, db.ForeignKey("payments.id"), nullable=False, index=True)
    gateway_reference = db.Column(db.String(120), unique=True, nullable=False)
    status = db.Column(db.Enum("initiated", "success", "failed"), default="initiated", nullable=False)
    raw_response = db.Column(db.Text)
    payment = db.relationship("Payment", backref="transactions")


class Notification(db.Model, TimestampMixin):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    receiver_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    title = db.Column(db.String(160), nullable=False)
    body = db.Column(db.Text, nullable=False)
    message = db.Column(db.Text)
    notification_type = db.Column(db.String(60), default="system", nullable=False)
    resource_type = db.Column(db.String(80))
    resource_id = db.Column(db.Integer)
    action_url = db.Column(db.String(255))
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    read_status = db.Column(db.Boolean, default=False, nullable=False)
    user = db.relationship("User", foreign_keys=[user_id], backref="notifications")
    sender = db.relationship("User", foreign_keys=[sender_id])
    receiver = db.relationship("User", foreign_keys=[receiver_id])

    def to_dict(self):
        return {
            "id": self.id,
            "sender_id": self.sender_id,
            "receiver_id": self.receiver_id or self.user_id,
            "title": self.title,
            "body": self.body or self.message,
            "message": self.message or self.body,
            "notification_type": self.notification_type,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "action_url": self.action_url,
            "is_read": self.is_read or self.read_status,
            "read_status": self.read_status or self.is_read,
            "created_at": self.created_at.isoformat(),
        }


class Announcement(db.Model, TimestampMixin):
    __tablename__ = "announcements"

    id = db.Column(db.Integer, primary_key=True)
    admin_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(160), nullable=False)
    body = db.Column(db.Text, nullable=False)
    audience = db.Column(db.Enum("all", "patients", "doctors", "admins"), default="all", nullable=False)
    admin = db.relationship("User", backref="announcements")


class ActivityLog(db.Model, TimestampMixin):
    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), index=True)
    action = db.Column(db.String(120), nullable=False)
    resource_type = db.Column(db.String(80))
    resource_id = db.Column(db.Integer)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(255))
    user = db.relationship("User", backref="activity_logs")


class LoginLog(db.Model, TimestampMixin):
    __tablename__ = "login_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(255))
    success = db.Column(db.Boolean, default=True, nullable=False)
    message = db.Column(db.String(255))
    user = db.relationship("User", backref="login_logs")
