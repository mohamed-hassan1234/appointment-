from flask import Blueprint, request
from flask_jwt_extended import jwt_required

from ..extensions import db
from ..models import Announcement, Notification, Role, User
from ..utils.activity import log_activity, notify
from ..utils.security import current_user_id, role_required

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/notifications")


@notifications_bp.get("")
@jwt_required()
def list_notifications():
    items = Notification.query.filter(db.or_(Notification.user_id == current_user_id(), Notification.receiver_id == current_user_id())).order_by(Notification.created_at.desc()).limit(50).all()
    return {"notifications": [item.to_dict() for item in items]}


@notifications_bp.put("/<int:notification_id>/read")
@jwt_required()
def mark_read(notification_id):
    item = Notification.query.filter_by(id=notification_id, user_id=current_user_id()).first_or_404()
    item.is_read = True
    item.read_status = True
    db.session.commit()
    return {"message": "Notification marked as read"}


@notifications_bp.post("/announcements")
@jwt_required()
@role_required("admin")
def create_announcement():
    data = request.get_json() or {}
    announcement = Announcement(admin_id=current_user_id(), title=data.get("title", ""), body=data.get("body", ""), audience=data.get("audience", "all"))
    db.session.add(announcement)
    audience = announcement.audience
    users = User.query
    if audience != "all":
        role_name = {"patients": "patient", "doctors": "doctor", "admins": "admin"}[audience]
        users = users.join(Role).filter(Role.name == role_name)
    for user in users.all():
        notify(user.id, announcement.title, announcement.body, "announcement")
    log_activity(current_user_id(), "announcement_sent", "announcements", announcement.id)
    db.session.commit()
    return {"message": "Announcement sent", "id": announcement.id}, 201
