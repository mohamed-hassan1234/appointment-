from datetime import datetime

from flask import Blueprint, request, send_file
from flask_jwt_extended import jwt_required

from ..extensions import db, socketio
from ..models import (
    ActivityLog,
    Appointment,
    CaseDiscussion,
    CaseDiscussionAttachment,
    CaseDiscussionMessage,
    CaseDiscussionParticipant,
    CaseRecommendation,
    Doctor,
    Patient,
)
from ..utils.activity import log_activity, notify
from ..utils.case_discussions import (
    DISCUSSION_PRIORITIES,
    DISCUSSION_STATUSES,
    RECOMMENDATION_TYPES,
    can_access_case_discussion,
    check_rate_limit,
    get_current_active_user,
    get_current_approved_doctor,
    is_approved_active_doctor,
    mark_discussion_timestamp,
    require_case_discussion_owner,
    require_case_discussion_participant,
    require_not_closed,
    save_case_attachment,
    validation_error,
)
from ..utils.security import current_user_id


case_discussions_bp = Blueprint("case_discussions", __name__, url_prefix="/api/case-discussions")


@case_discussions_bp.post("")
@jwt_required()
def create_discussion():
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    data = request.get_json() or {}
    errors = _discussion_validation_errors(data, require_patient=True)
    if errors:
        return validation_error(errors)
    appointment = Appointment.query.filter_by(id=data.get("appointment_id"), doctor_id=doctor.id).first()
    if not appointment:
        return validation_error({"appointment_id": "Appointment must be assigned to the creating doctor"})
    if appointment.patient_id != int(data.get("patient_id")):
        return validation_error({"appointment_id": "Appointment must belong to the selected patient"})

    invite_ids, invite_error = _validated_invited_doctors(data.get("invited_doctor_ids", []), doctor)
    if invite_error:
        return invite_error

    discussion = CaseDiscussion(
        patient_id=appointment.patient_id,
        appointment_id=appointment.id,
        created_by_doctor_id=doctor.id,
        title=data["title"].strip(),
        consultation_reason=(data.get("consultation_reason") or "").strip(),
        medical_question=data["medical_question"].strip(),
        priority=data.get("priority", "normal"),
        share_with_patient=bool(data.get("share_with_patient", False)),
    )
    db.session.add(discussion)
    db.session.flush()
    db.session.add(
        CaseDiscussionParticipant(
            discussion_id=discussion.id,
            doctor_id=doctor.id,
            invited_by_doctor_id=doctor.id,
            invitation_status="accepted",
            participant_role="owner",
            responded_at=datetime.utcnow(),
        )
    )
    _add_system_message(discussion.id, f"Discussion created by {doctor.user.full_name}.")
    for invitee in invite_ids:
        _invite_doctor(discussion, invitee, doctor)
    log_activity(current_user_id(), "case_discussion_created", "case_discussions", discussion.id)
    db.session.commit()
    return {"message": "Case discussion created", "discussion": discussion.to_detail_dict(doctor.id)}, 201


@case_discussions_bp.get("")
@jwt_required()
def list_discussions():
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    query = CaseDiscussion.query.join(CaseDiscussionParticipant).filter(
        CaseDiscussionParticipant.doctor_id == doctor.id,
        CaseDiscussionParticipant.invitation_status.in_(["pending", "accepted"]),
    )
    status = request.args.get("status")
    priority = request.args.get("priority")
    patient_id = request.args.get("patient_id", type=int)
    if status:
        query = query.filter(CaseDiscussion.status == status)
    if priority:
        query = query.filter(CaseDiscussion.priority == priority)
    if patient_id:
        query = query.filter(CaseDiscussion.patient_id == patient_id)
    return {"discussions": [item.to_summary_dict(doctor.id) for item in query.order_by(CaseDiscussion.updated_at.desc()).all()]}


@case_discussions_bp.get("/admin/metadata")
@jwt_required()
def admin_discussion_metadata():
    user, error = get_current_active_user()
    if error:
        return error
    if not user.role or user.role.name != "admin":
        return {"message": "Admin access required"}, 403
    discussions = CaseDiscussion.query.order_by(CaseDiscussion.updated_at.desc()).all()
    logs = (
        ActivityLog.query.filter(ActivityLog.resource_type.in_(["case_discussions", "case_discussion_messages", "case_recommendations", "case_discussion_attachments"]))
        .order_by(ActivityLog.created_at.desc())
        .limit(100)
        .all()
    )
    return {
        "discussions": [
            {
                "id": item.id,
                "patient_id": item.patient_id,
                "appointment_id": item.appointment_id,
                "created_by_doctor_id": item.created_by_doctor_id,
                "title": item.title,
                "priority": item.priority,
                "status": item.status,
                "share_with_patient": item.share_with_patient,
                "created_at": item.created_at.isoformat(),
                "updated_at": item.updated_at.isoformat(),
            }
            for item in discussions
        ],
        "logs": [
            {
                "id": item.id,
                "user_id": item.user_id,
                "action": item.action,
                "resource_type": item.resource_type,
                "resource_id": item.resource_id,
                "created_at": item.created_at.isoformat(),
            }
            for item in logs
        ],
    }


@case_discussions_bp.get("/patient-summaries")
@jwt_required()
def patient_case_summaries():
    user, error = get_current_active_user()
    if error:
        return error
    if not user.role or user.role.name != "patient":
        return {"message": "Patient access required"}, 403
    patient = Patient.query.filter_by(user_id=user.id).first_or_404()
    discussions = CaseDiscussion.query.filter_by(patient_id=patient.id, share_with_patient=True).filter(CaseDiscussion.consensus_summary.isnot(None)).order_by(CaseDiscussion.updated_at.desc()).all()
    return {
        "summaries": [
            {
                "id": item.id,
                "title": item.title,
                "appointment_id": item.appointment_id,
                "priority": item.priority,
                "status": item.status,
                "consensus_summary": item.consensus_summary,
                "updated_at": item.updated_at.isoformat(),
            }
            for item in discussions
        ]
    }


@case_discussions_bp.get("/attachments/<int:attachment_id>/download")
@jwt_required()
def download_attachment(attachment_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    attachment = CaseDiscussionAttachment.query.get_or_404(attachment_id)
    if not can_access_case_discussion(attachment.discussion, doctor):
        return {"message": "Forbidden"}, 403
    log_activity(current_user_id(), "case_discussion_attachment_downloaded", "case_discussion_attachments", attachment.id)
    db.session.commit()
    return send_file(attachment.file_path, as_attachment=True, download_name=attachment.original_filename, mimetype=attachment.mime_type)


@case_discussions_bp.get("/<int:discussion_id>")
@jwt_required()
def discussion_detail(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, access_error = require_case_discussion_participant(discussion, doctor)
    if access_error:
        return access_error
    return {"discussion": discussion.to_detail_dict(doctor.id)}


@case_discussions_bp.put("/<int:discussion_id>")
@jwt_required()
def update_discussion(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, owner_error = require_case_discussion_owner(discussion, doctor)
    if owner_error:
        return owner_error
    closed_error = require_not_closed(discussion)
    if closed_error:
        return closed_error
    data = request.get_json() or {}
    errors = _discussion_validation_errors(data, partial=True)
    if errors:
        return validation_error(errors)
    for field in ["title", "consultation_reason", "medical_question", "priority"]:
        if field in data:
            setattr(discussion, field, data[field].strip() if isinstance(data[field], str) else data[field])
    if "share_with_patient" in data:
        discussion.share_with_patient = bool(data["share_with_patient"])
    mark_discussion_timestamp(discussion)
    _add_system_message(discussion.id, "Discussion details updated.")
    log_activity(current_user_id(), "case_discussion_updated", "case_discussions", discussion.id)
    db.session.commit()
    _emit_case_event("case_discussion_updated", discussion, {"discussion": discussion.to_summary_dict(doctor.id)})
    return {"message": "Discussion updated", "discussion": discussion.to_detail_dict(doctor.id)}


@case_discussions_bp.post("/<int:discussion_id>/invitations")
@jwt_required()
def invite_doctors(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, owner_error = require_case_discussion_owner(discussion, doctor)
    if owner_error:
        return owner_error
    closed_error = require_not_closed(discussion)
    if closed_error:
        return closed_error
    invite_ids, invite_error = _validated_invited_doctors((request.get_json() or {}).get("doctor_ids", []), doctor, discussion)
    if invite_error:
        return invite_error
    for invitee in invite_ids:
        _invite_doctor(discussion, invitee, doctor)
    _add_system_message(discussion.id, "New doctors were invited to the discussion.")
    log_activity(current_user_id(), "case_discussion_invitations_sent", "case_discussions", discussion.id)
    db.session.commit()
    _emit_case_event("case_discussion_updated", discussion, {"discussion": discussion.to_summary_dict(doctor.id)})
    return {"message": "Invitations sent", "discussion": discussion.to_detail_dict(doctor.id)}


@case_discussions_bp.post("/<int:discussion_id>/accept")
@jwt_required()
def accept_invitation(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    participant = CaseDiscussionParticipant.query.filter_by(discussion_id=discussion_id, doctor_id=doctor.id, invitation_status="pending").first_or_404()
    participant.invitation_status = "accepted"
    participant.responded_at = datetime.utcnow()
    participant.last_read_at = datetime.utcnow()
    _add_system_message(discussion_id, f"{doctor.user.full_name} accepted the invitation.")
    notify(participant.discussion.creator.user_id, "Invitation accepted", f"{doctor.user.full_name} joined {participant.discussion.title}.", "case_discussion", current_user_id(), "case_discussions", discussion_id, f"/dashboard/doctor#case-discussions")
    log_activity(current_user_id(), "case_discussion_invitation_accepted", "case_discussions", discussion_id)
    db.session.commit()
    _emit_case_event("case_participant_joined", participant.discussion, {"participant": participant.to_dict()})
    return {"message": "Invitation accepted", "discussion": participant.discussion.to_detail_dict(doctor.id)}


@case_discussions_bp.post("/<int:discussion_id>/decline")
@jwt_required()
def decline_invitation(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    participant = CaseDiscussionParticipant.query.filter_by(discussion_id=discussion_id, doctor_id=doctor.id, invitation_status="pending").first_or_404()
    participant.invitation_status = "declined"
    participant.responded_at = datetime.utcnow()
    notify(participant.discussion.creator.user_id, "Invitation declined", f"{doctor.user.full_name} declined {participant.discussion.title}.", "case_discussion", current_user_id(), "case_discussions", discussion_id, f"/dashboard/doctor#case-discussions")
    log_activity(current_user_id(), "case_discussion_invitation_declined", "case_discussions", discussion_id)
    db.session.commit()
    return {"message": "Invitation declined"}


@case_discussions_bp.delete("/<int:discussion_id>/participants/<int:doctor_id>")
@jwt_required()
def remove_participant(discussion_id, doctor_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, owner_error = require_case_discussion_owner(discussion, doctor)
    if owner_error:
        return owner_error
    if doctor_id == doctor.id:
        return {"message": "The owner cannot remove themselves"}, 400
    participant = CaseDiscussionParticipant.query.filter_by(discussion_id=discussion.id, doctor_id=doctor_id).first_or_404()
    participant.invitation_status = "removed"
    participant.responded_at = datetime.utcnow()
    _add_system_message(discussion.id, f"{participant.doctor.user.full_name} was removed from the discussion.")
    notify(participant.doctor.user_id, "Removed from discussion", f"You were removed from {discussion.title}.", "case_discussion", current_user_id(), "case_discussions", discussion.id, f"/dashboard/doctor#case-discussions")
    log_activity(current_user_id(), "case_discussion_participant_removed", "case_discussions", discussion.id)
    db.session.commit()
    _emit_case_event("case_discussion_updated", discussion, {"discussion": discussion.to_summary_dict(doctor.id)})
    return {"message": "Participant removed"}


@case_discussions_bp.get("/<int:discussion_id>/messages")
@jwt_required()
def list_messages(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, access_error = require_case_discussion_participant(discussion, doctor)
    if access_error:
        return access_error
    page = max(1, request.args.get("page", 1, type=int))
    per_page = min(100, max(1, request.args.get("per_page", 50, type=int)))
    pagination = CaseDiscussionMessage.query.filter_by(discussion_id=discussion.id).order_by(CaseDiscussionMessage.created_at.asc()).paginate(page=page, per_page=per_page, error_out=False)
    return {"messages": [item.to_dict() for item in pagination.items], "page": page, "pages": pagination.pages, "total": pagination.total}


@case_discussions_bp.post("/<int:discussion_id>/messages")
@jwt_required()
def send_message(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, access_error = require_case_discussion_participant(discussion, doctor)
    if access_error:
        return access_error
    closed_error = require_not_closed(discussion)
    if closed_error:
        return closed_error
    if not check_rate_limit(current_user_id(), "case-message", 30, 60):
        return {"message": "Message rate limit exceeded. Please wait before sending more messages."}, 429
    body = ((request.get_json() or {}).get("body") or "").strip()
    if not body:
        return validation_error({"body": "Messages cannot be empty"})
    message = CaseDiscussionMessage(discussion_id=discussion.id, sender_doctor_id=doctor.id, message_type="text", body=body)
    db.session.add(message)
    mark_discussion_timestamp(discussion)
    db.session.flush()
    _notify_participants(discussion, doctor, "New discussion message", f"{doctor.user.full_name} added a message to {discussion.title}.")
    log_activity(current_user_id(), "case_discussion_message_created", "case_discussion_messages", message.id)
    db.session.commit()
    payload = message.to_dict()
    _emit_case_event("case_message_created", discussion, {"message": payload})
    return {"message": payload}, 201


@case_discussions_bp.post("/<int:discussion_id>/attachments")
@jwt_required()
def upload_attachment(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, access_error = require_case_discussion_participant(discussion, doctor)
    if access_error:
        return access_error
    closed_error = require_not_closed(discussion)
    if closed_error:
        return closed_error
    if not check_rate_limit(current_user_id(), "case-upload", 10, 60):
        return {"message": "Upload rate limit exceeded. Please wait before uploading more files."}, 429
    try:
        file_data = save_case_attachment(request.files.get("file"), discussion.id)
    except ValueError as exc:
        return {"message": str(exc)}, 400
    message = CaseDiscussionMessage(
        discussion_id=discussion.id,
        sender_doctor_id=doctor.id,
        message_type="text",
        body=(request.form.get("body") or f"Shared attachment: {file_data['original_filename']}").strip(),
    )
    db.session.add(message)
    db.session.flush()
    attachment = CaseDiscussionAttachment(discussion_id=discussion.id, message_id=message.id, uploaded_by_doctor_id=doctor.id, **file_data)
    db.session.add(attachment)
    mark_discussion_timestamp(discussion)
    _notify_participants(discussion, doctor, "New case attachment", f"{doctor.user.full_name} uploaded a file in {discussion.title}.")
    log_activity(current_user_id(), "case_discussion_attachment_uploaded", "case_discussion_attachments", message.id)
    db.session.commit()
    payload = message.to_dict()
    _emit_case_event("case_message_created", discussion, {"message": payload})
    return {"message": payload}, 201


@case_discussions_bp.put("/<int:discussion_id>/messages/<int:message_id>/redact")
@jwt_required()
def redact_message(discussion_id, message_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, access_error = require_case_discussion_participant(discussion, doctor)
    if access_error:
        return access_error
    message = CaseDiscussionMessage.query.filter_by(id=message_id, discussion_id=discussion.id).first_or_404()
    is_owner = discussion.created_by_doctor_id == doctor.id
    if message.sender_doctor_id != doctor.id and not is_owner:
        return {"message": "Only the sender or discussion owner can redact this message"}, 403
    message.is_redacted = True
    message.redacted_by_user_id = current_user_id()
    message.redacted_at = datetime.utcnow()
    log_activity(current_user_id(), "case_discussion_message_redacted", "case_discussion_messages", message.id)
    db.session.commit()
    _emit_case_event("case_discussion_updated", discussion, {"discussion": discussion.to_summary_dict(doctor.id)})
    return {"message": "Message redacted", "case_message": message.to_dict()}


@case_discussions_bp.get("/<int:discussion_id>/recommendations")
@jwt_required()
def list_recommendations(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, access_error = require_case_discussion_participant(discussion, doctor)
    if access_error:
        return access_error
    return {"recommendations": [item.to_dict() for item in CaseRecommendation.query.filter_by(discussion_id=discussion.id).order_by(CaseRecommendation.created_at.desc()).all()]}


@case_discussions_bp.post("/<int:discussion_id>/recommendations")
@jwt_required()
def add_recommendation(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, access_error = require_case_discussion_participant(discussion, doctor)
    if access_error:
        return access_error
    closed_error = require_not_closed(discussion)
    if closed_error:
        return closed_error
    data = request.get_json() or {}
    errors = {}
    if data.get("recommendation_type") not in RECOMMENDATION_TYPES:
        errors["recommendation_type"] = "Invalid recommendation type"
    if not (data.get("recommendation") or "").strip():
        errors["recommendation"] = "Recommendation text is required"
    if errors:
        return validation_error(errors)
    recommendation = CaseRecommendation(
        discussion_id=discussion.id,
        doctor_id=doctor.id,
        recommendation_type=data["recommendation_type"],
        recommendation=data["recommendation"].strip(),
        rationale=(data.get("rationale") or "").strip(),
    )
    db.session.add(recommendation)
    db.session.flush()
    message = CaseDiscussionMessage(
        discussion_id=discussion.id,
        sender_doctor_id=doctor.id,
        message_type="recommendation",
        body=recommendation.recommendation,
    )
    db.session.add(message)
    mark_discussion_timestamp(discussion)
    _notify_participants(discussion, doctor, "New recommendation", f"{doctor.user.full_name} added a recommendation to {discussion.title}.")
    log_activity(current_user_id(), "case_recommendation_created", "case_recommendations", recommendation.id)
    db.session.commit()
    payload = recommendation.to_dict()
    _emit_case_event("case_recommendation_created", discussion, {"recommendation": payload})
    _emit_case_event("case_message_created", discussion, {"message": message.to_dict()})
    return {"message": "Recommendation added", "recommendation": payload}, 201


@case_discussions_bp.put("/<int:discussion_id>/summary")
@jwt_required()
def save_summary(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, owner_error = require_case_discussion_owner(discussion, doctor)
    if owner_error:
        return owner_error
    data = request.get_json() or {}
    discussion.consensus_summary = (data.get("consensus_summary") or "").strip()
    discussion.share_with_patient = bool(data.get("share_with_patient", discussion.share_with_patient))
    mark_discussion_timestamp(discussion)
    _add_system_message(discussion.id, "Consensus summary updated.")
    _notify_participants(discussion, doctor, "Consensus summary completed", f"A final summary was saved for {discussion.title}.")
    log_activity(current_user_id(), "case_discussion_summary_saved", "case_discussions", discussion.id)
    db.session.commit()
    _emit_case_event("case_discussion_updated", discussion, {"discussion": discussion.to_summary_dict(doctor.id)})
    return {"message": "Consensus summary saved", "discussion": discussion.to_detail_dict(doctor.id)}


@case_discussions_bp.put("/<int:discussion_id>/status")
@jwt_required()
def update_status(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    _, owner_error = require_case_discussion_owner(discussion, doctor)
    if owner_error:
        return owner_error
    status = (request.get_json() or {}).get("status")
    if status not in DISCUSSION_STATUSES:
        return validation_error({"status": "Invalid discussion status"})
    discussion.status = status
    if status == "resolved":
        discussion.resolved_at = datetime.utcnow()
    if status == "closed":
        discussion.closed_at = datetime.utcnow()
    if status == "open":
        discussion.resolved_at = None
        discussion.closed_at = None
    mark_discussion_timestamp(discussion)
    _add_system_message(discussion.id, f"Discussion marked {status}.")
    _notify_participants(discussion, doctor, f"Discussion {status}", f"{discussion.title} was marked {status}.")
    log_activity(current_user_id(), f"case_discussion_{status}", "case_discussions", discussion.id)
    db.session.commit()
    _emit_case_event("case_discussion_updated", discussion, {"discussion": discussion.to_summary_dict(doctor.id)})
    return {"message": "Discussion status updated", "discussion": discussion.to_detail_dict(doctor.id)}


@case_discussions_bp.put("/<int:discussion_id>/read")
@jwt_required()
def mark_read(discussion_id):
    doctor, error = get_current_approved_doctor()
    if error:
        return error
    discussion = CaseDiscussion.query.get_or_404(discussion_id)
    participant, access_error = require_case_discussion_participant(discussion, doctor)
    if access_error:
        return access_error
    participant.last_read_at = datetime.utcnow()
    log_activity(current_user_id(), "case_discussion_read", "case_discussions", discussion.id)
    db.session.commit()
    return {"message": "Discussion marked read", "participant": participant.to_dict()}


def _discussion_validation_errors(data, require_patient=False, partial=False):
    errors = {}
    if require_patient and not data.get("patient_id"):
        errors["patient_id"] = "Patient is required"
    if require_patient and not data.get("appointment_id"):
        errors["appointment_id"] = "Appointment is required"
    if (not partial or "title" in data) and not (data.get("title") or "").strip():
        errors["title"] = "Discussion title is required"
    if (not partial or "medical_question" in data) and not (data.get("medical_question") or "").strip():
        errors["medical_question"] = "Medical question is required"
    if data.get("priority", "normal") not in DISCUSSION_PRIORITIES:
        errors["priority"] = "Invalid priority"
    return errors


def _validated_invited_doctors(raw_ids, current_doctor, discussion=None):
    if raw_ids is None:
        raw_ids = []
    try:
        doctor_ids = {int(item) for item in raw_ids}
    except (TypeError, ValueError):
        return None, validation_error({"doctor_ids": "Doctor ids must be a list of integers"})
    if current_doctor.id in doctor_ids:
        return None, validation_error({"doctor_ids": "The creator cannot invite themselves"})
    doctors = Doctor.query.filter(Doctor.id.in_(doctor_ids)).all() if doctor_ids else []
    found_ids = {item.id for item in doctors}
    missing = doctor_ids - found_ids
    if missing:
        return None, validation_error({"doctor_ids": f"Unknown doctor ids: {', '.join(str(item) for item in sorted(missing))}"})
    invalid = [item.id for item in doctors if not is_approved_active_doctor(item)]
    if invalid:
        return None, validation_error({"doctor_ids": f"Doctors must be active and approved: {', '.join(str(item) for item in invalid)}"})
    if discussion and doctor_ids:
        existing = CaseDiscussionParticipant.query.filter(
            CaseDiscussionParticipant.discussion_id == discussion.id,
            CaseDiscussionParticipant.doctor_id.in_(doctor_ids),
        ).all()
        if existing:
            return None, validation_error({"doctor_ids": "Duplicate participant invitations are not allowed"})
    return doctors, None


def _invite_doctor(discussion, invitee, inviter):
    participant = CaseDiscussionParticipant(
        discussion_id=discussion.id,
        doctor_id=invitee.id,
        invited_by_doctor_id=inviter.id,
        invitation_status="pending",
        participant_role="consultant",
    )
    db.session.add(participant)
    notify(invitee.user_id, "New case discussion invitation", f"{inviter.user.full_name} invited you to discuss {discussion.title}.", "case_discussion", inviter.user_id, "case_discussions", discussion.id, f"/dashboard/doctor#case-discussions")
    log_activity(inviter.user_id, "case_discussion_invitation_created", "case_discussions", discussion.id)
    return participant


def _add_system_message(discussion_id, body):
    db.session.add(CaseDiscussionMessage(discussion_id=discussion_id, sender_doctor_id=None, message_type="system", body=body))


def _notify_participants(discussion, sender_doctor, title, body):
    participants = CaseDiscussionParticipant.query.filter_by(discussion_id=discussion.id, invitation_status="accepted").all()
    for participant in participants:
        if participant.doctor_id != sender_doctor.id:
            notify(participant.doctor.user_id, title, body, "case_discussion", sender_doctor.user_id, "case_discussions", discussion.id, f"/dashboard/doctor#case-discussions")


def _emit_case_event(event, discussion, payload):
    if socketio and discussion:
        socketio.emit(event, {"discussion_id": discussion.id, **payload}, to=f"case-discussion-{discussion.id}")
