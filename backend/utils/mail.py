from flask import current_app
from flask_mail import Message
from itsdangerous import URLSafeTimedSerializer

from ..extensions import mail


def token_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"])


def make_token(email, salt):
    return token_serializer().dumps(email, salt=salt)


def read_token(token, salt, max_age=3600):
    return token_serializer().loads(token, salt=salt, max_age=max_age)


def send_email(subject, recipients, body):
    if not current_app.config.get("MAIL_USERNAME"):
        current_app.logger.info("Email skipped: %s -> %s", subject, recipients)
        return
    mail.send(Message(subject=subject, recipients=recipients, body=body))

