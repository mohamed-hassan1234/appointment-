from flask import request

from ..extensions import db
from ..models import ActivityLog, Notification


def log_activity(user_id, action, resource_type=None, resource_id=None):
    db.session.add(
        ActivityLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            ip_address=request.remote_addr,
            user_agent=request.headers.get("User-Agent", "")[:255],
        )
    )


def notify(user_id, title, body, notification_type="system", sender_id=None, resource_type=None, resource_id=None, action_url=None):
    db.session.add(
        Notification(
            user_id=user_id,
            sender_id=sender_id,
            receiver_id=user_id,
            title=title,
            body=body,
            message=body,
            notification_type=notification_type,
            resource_type=resource_type,
            resource_id=resource_id,
            action_url=action_url,
        )
    )
