from sqlalchemy import inspect, text

from .extensions import db


def ensure_runtime_schema(app):
    """Keep the dev SQLite database compatible with lightweight model changes.

    The project does not currently include generated migration files. This helper
    creates missing tables and adds additive columns needed by the scheduled
    consultation workflow without touching existing data.
    """
    with app.app_context():
        db.create_all()
        if db.engine.dialect.name != "sqlite":
            return

        inspector = inspect(db.engine)
        tables = set(inspector.get_table_names())
        if "video_sessions" in tables:
            _add_missing_columns(
                "video_sessions",
                {
                    "appointment_id": "INTEGER",
                    "doctor_id": "INTEGER",
                    "patient_id": "INTEGER",
                    "meeting_id": "VARCHAR(80)",
                    "start_time": "DATETIME",
                    "end_time": "DATETIME",
                },
            )
            _backfill_video_sessions()

        if "notifications" in tables:
            _add_missing_columns(
                "notifications",
                {
                    "sender_id": "INTEGER",
                    "receiver_id": "INTEGER",
                    "message": "TEXT",
                    "resource_type": "VARCHAR(80)",
                    "resource_id": "INTEGER",
                    "action_url": "VARCHAR(255)",
                    "read_status": "BOOLEAN NOT NULL DEFAULT 0",
                },
            )
            db.session.execute(text("UPDATE notifications SET receiver_id = COALESCE(receiver_id, user_id)"))
            db.session.execute(text("UPDATE notifications SET message = COALESCE(message, body)"))
            db.session.execute(text("UPDATE notifications SET read_status = COALESCE(read_status, is_read, 0)"))

        if "messages" in tables:
            _add_missing_columns(
                "messages",
                {
                    "file_name": "VARCHAR(255)",
                    "file_type": "VARCHAR(120)",
                },
            )

        db.session.commit()


def _add_missing_columns(table_name, columns):
    existing = {column["name"] for column in inspect(db.engine).get_columns(table_name)}
    for column_name, definition in columns.items():
        if column_name not in existing:
            db.session.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}"))


def _backfill_video_sessions():
    db.session.execute(text("UPDATE video_sessions SET meeting_id = COALESCE(meeting_id, room_name)"))
    db.session.execute(text("UPDATE video_sessions SET room_name = COALESCE(room_name, meeting_id)"))
    db.session.execute(
        text(
            """
            UPDATE video_sessions
            SET appointment_id = (
                SELECT consultations.appointment_id
                FROM consultations
                WHERE consultations.id = video_sessions.consultation_id
            )
            WHERE appointment_id IS NULL AND consultation_id IS NOT NULL
            """
        )
    )
    db.session.execute(
        text(
            """
            UPDATE video_sessions
            SET doctor_id = (
                SELECT appointments.doctor_id
                FROM appointments
                WHERE appointments.id = video_sessions.appointment_id
            ),
            patient_id = (
                SELECT appointments.patient_id
                FROM appointments
                WHERE appointments.id = video_sessions.appointment_id
            ),
            start_time = (
                SELECT appointments.appointment_date || ' ' || appointments.appointment_time
                FROM appointments
                WHERE appointments.id = video_sessions.appointment_id
            )
            WHERE appointment_id IS NOT NULL
            """
        )
    )
