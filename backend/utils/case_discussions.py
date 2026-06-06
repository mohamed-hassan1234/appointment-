import os
import time
from datetime import datetime
from uuid import uuid4

from flask import current_app
from werkzeug.utils import secure_filename

from ..extensions import db
from ..models import CaseDiscussionParticipant, Doctor, User
from .security import current_user_id


DISCUSSION_PRIORITIES = {"low", "normal", "high", "urgent"}
DISCUSSION_STATUSES = {"open", "resolved", "closed"}
RECOMMENDATION_TYPES = {"diagnosis", "treatment", "medication", "test", "referral", "other"}

CASE_ATTACHMENT_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "doc", "docx", "xls", "xlsx", "txt", "rtf"}
CASE_ATTACHMENT_MIME_PREFIXES = {"image/"}
CASE_ATTACHMENT_MIME_TYPES = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "text/plain",
    "application/rtf",
}
MAX_CASE_ATTACHMENT_BYTES = 8 * 1024 * 1024

_rate_buckets = {}


def get_current_active_user():
    user = User.query.get(current_user_id())
    if not user or user.status != "active":
        return None, ({"message": "Active account required"}, 403)
    return user, None


def get_current_approved_doctor():
    user, error = get_current_active_user()
    if error:
        return None, error
    if not user.role or user.role.name != "doctor":
        return None, ({"message": "Doctor access required"}, 403)
    doctor = Doctor.query.filter_by(user_id=user.id).first()
    if not doctor or not doctor.approved:
        return None, ({"message": "Approved doctor profile required"}, 403)
    return doctor, None


def is_approved_active_doctor(doctor):
    return bool(doctor and doctor.approved and doctor.user and doctor.user.status == "active")


def accepted_participant(discussion_id, doctor_id):
    return CaseDiscussionParticipant.query.filter_by(
        discussion_id=discussion_id,
        doctor_id=doctor_id,
        invitation_status="accepted",
    ).first()


def can_access_case_discussion(discussion, doctor):
    return bool(discussion and doctor and accepted_participant(discussion.id, doctor.id))


def require_case_discussion_participant(discussion, doctor):
    participant = accepted_participant(discussion.id, doctor.id) if discussion and doctor else None
    if not participant:
        return None, ({"message": "You are not an accepted participant in this discussion"}, 403)
    return participant, None


def require_case_discussion_owner(discussion, doctor):
    participant, error = require_case_discussion_participant(discussion, doctor)
    if error:
        return None, error
    if participant.participant_role != "owner" or discussion.created_by_doctor_id != doctor.id:
        return None, ({"message": "Only the discussion owner can perform this action"}, 403)
    return participant, None


def validation_error(errors):
    return {"message": "Validation failed", "errors": errors}, 400


def require_not_closed(discussion):
    if discussion.status == "closed":
        return {"message": "Closed discussions cannot be modified"}, 409
    return None


def check_rate_limit(user_id, bucket, limit, window_seconds):
    now = time.time()
    key = (user_id, bucket)
    timestamps = [item for item in _rate_buckets.get(key, []) if now - item < window_seconds]
    if len(timestamps) >= limit:
        return False
    timestamps.append(now)
    _rate_buckets[key] = timestamps
    return True


def save_case_attachment(file_storage, discussion_id):
    if not file_storage or not file_storage.filename:
        raise ValueError("No file uploaded")
    original = secure_filename(file_storage.filename)
    if not original or "." not in original:
        raise ValueError("Unsupported file type")
    extension = original.rsplit(".", 1)[-1].lower()
    if extension not in CASE_ATTACHMENT_EXTENSIONS:
        raise ValueError("Unsupported file type")
    mimetype = (file_storage.mimetype or "").lower()
    if mimetype not in CASE_ATTACHMENT_MIME_TYPES and not any(mimetype.startswith(prefix) for prefix in CASE_ATTACHMENT_MIME_PREFIXES):
        raise ValueError("Unsupported file type")
    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size <= 0:
        raise ValueError("Uploaded file is empty")
    if size > MAX_CASE_ATTACHMENT_BYTES:
        raise ValueError("File exceeds the 8 MB case discussion upload limit")
    stored_filename = f"{uuid4().hex}.{extension}"
    folder = os.path.join(current_app.config["UPLOAD_FOLDER"], "case-discussions", str(discussion_id))
    os.makedirs(folder, exist_ok=True)
    file_path = os.path.join(folder, stored_filename)
    file_storage.save(file_path)
    return {
        "original_filename": original,
        "stored_filename": stored_filename,
        "file_path": file_path.replace("\\", "/"),
        "mime_type": mimetype,
        "file_size": size,
    }


def mark_discussion_timestamp(discussion):
    discussion.updated_at = datetime.utcnow()
    db.session.add(discussion)
