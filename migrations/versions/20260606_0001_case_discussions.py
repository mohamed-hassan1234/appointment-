"""add multidisciplinary case discussions

Revision ID: 20260606_0001
Revises:
Create Date: 2026-06-06 00:00:00
"""
from alembic import op
import sqlalchemy as sa


revision = "20260606_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "case_discussions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=False),
        sa.Column("appointment_id", sa.Integer(), nullable=False),
        sa.Column("created_by_doctor_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("consultation_reason", sa.Text(), nullable=True),
        sa.Column("medical_question", sa.Text(), nullable=False),
        sa.Column("priority", sa.Enum("low", "normal", "high", "urgent"), nullable=False),
        sa.Column("status", sa.Enum("open", "resolved", "closed"), nullable=False),
        sa.Column("consensus_summary", sa.Text(), nullable=True),
        sa.Column("share_with_patient", sa.Boolean(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["appointment_id"], ["appointments.id"]),
        sa.ForeignKeyConstraint(["created_by_doctor_id"], ["doctors.id"]),
        sa.ForeignKeyConstraint(["patient_id"], ["patients.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_case_discussions_appointment_id"), "case_discussions", ["appointment_id"], unique=False)
    op.create_index(op.f("ix_case_discussions_created_by_doctor_id"), "case_discussions", ["created_by_doctor_id"], unique=False)
    op.create_index(op.f("ix_case_discussions_patient_id"), "case_discussions", ["patient_id"], unique=False)
    op.create_index(op.f("ix_case_discussions_status"), "case_discussions", ["status"], unique=False)

    op.create_table(
        "case_discussion_participants",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("discussion_id", sa.Integer(), nullable=False),
        sa.Column("doctor_id", sa.Integer(), nullable=False),
        sa.Column("invited_by_doctor_id", sa.Integer(), nullable=False),
        sa.Column("invitation_status", sa.Enum("pending", "accepted", "declined", "removed"), nullable=False),
        sa.Column("participant_role", sa.Enum("owner", "consultant"), nullable=False),
        sa.Column("invited_at", sa.DateTime(), nullable=False),
        sa.Column("responded_at", sa.DateTime(), nullable=True),
        sa.Column("last_read_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["discussion_id"], ["case_discussions.id"]),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"]),
        sa.ForeignKeyConstraint(["invited_by_doctor_id"], ["doctors.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("discussion_id", "doctor_id", name="uq_case_discussion_doctor"),
    )
    op.create_index(op.f("ix_case_discussion_participants_discussion_id"), "case_discussion_participants", ["discussion_id"], unique=False)
    op.create_index(op.f("ix_case_discussion_participants_doctor_id"), "case_discussion_participants", ["doctor_id"], unique=False)
    op.create_index(op.f("ix_case_discussion_participants_invited_by_doctor_id"), "case_discussion_participants", ["invited_by_doctor_id"], unique=False)

    op.create_table(
        "case_discussion_messages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("discussion_id", sa.Integer(), nullable=False),
        sa.Column("sender_doctor_id", sa.Integer(), nullable=True),
        sa.Column("message_type", sa.Enum("text", "recommendation", "system"), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("is_redacted", sa.Boolean(), nullable=False),
        sa.Column("redacted_by_user_id", sa.Integer(), nullable=True),
        sa.Column("redacted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["discussion_id"], ["case_discussions.id"]),
        sa.ForeignKeyConstraint(["redacted_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["sender_doctor_id"], ["doctors.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_case_discussion_messages_discussion_id"), "case_discussion_messages", ["discussion_id"], unique=False)
    op.create_index(op.f("ix_case_discussion_messages_sender_doctor_id"), "case_discussion_messages", ["sender_doctor_id"], unique=False)

    op.create_table(
        "case_discussion_attachments",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("discussion_id", sa.Integer(), nullable=False),
        sa.Column("message_id", sa.Integer(), nullable=False),
        sa.Column("uploaded_by_doctor_id", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("stored_filename", sa.String(length=255), nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["discussion_id"], ["case_discussions.id"]),
        sa.ForeignKeyConstraint(["message_id"], ["case_discussion_messages.id"]),
        sa.ForeignKeyConstraint(["uploaded_by_doctor_id"], ["doctors.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_case_discussion_attachments_discussion_id"), "case_discussion_attachments", ["discussion_id"], unique=False)
    op.create_index(op.f("ix_case_discussion_attachments_message_id"), "case_discussion_attachments", ["message_id"], unique=False)
    op.create_index(op.f("ix_case_discussion_attachments_uploaded_by_doctor_id"), "case_discussion_attachments", ["uploaded_by_doctor_id"], unique=False)

    op.create_table(
        "case_recommendations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("discussion_id", sa.Integer(), nullable=False),
        sa.Column("doctor_id", sa.Integer(), nullable=False),
        sa.Column("recommendation_type", sa.Enum("diagnosis", "treatment", "medication", "test", "referral", "other"), nullable=False),
        sa.Column("recommendation", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["discussion_id"], ["case_discussions.id"]),
        sa.ForeignKeyConstraint(["doctor_id"], ["doctors.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_case_recommendations_discussion_id"), "case_recommendations", ["discussion_id"], unique=False)
    op.create_index(op.f("ix_case_recommendations_doctor_id"), "case_recommendations", ["doctor_id"], unique=False)


def downgrade():
    op.drop_index(op.f("ix_case_recommendations_doctor_id"), table_name="case_recommendations")
    op.drop_index(op.f("ix_case_recommendations_discussion_id"), table_name="case_recommendations")
    op.drop_table("case_recommendations")
    op.drop_index(op.f("ix_case_discussion_attachments_uploaded_by_doctor_id"), table_name="case_discussion_attachments")
    op.drop_index(op.f("ix_case_discussion_attachments_message_id"), table_name="case_discussion_attachments")
    op.drop_index(op.f("ix_case_discussion_attachments_discussion_id"), table_name="case_discussion_attachments")
    op.drop_table("case_discussion_attachments")
    op.drop_index(op.f("ix_case_discussion_messages_sender_doctor_id"), table_name="case_discussion_messages")
    op.drop_index(op.f("ix_case_discussion_messages_discussion_id"), table_name="case_discussion_messages")
    op.drop_table("case_discussion_messages")
    op.drop_index(op.f("ix_case_discussion_participants_invited_by_doctor_id"), table_name="case_discussion_participants")
    op.drop_index(op.f("ix_case_discussion_participants_doctor_id"), table_name="case_discussion_participants")
    op.drop_index(op.f("ix_case_discussion_participants_discussion_id"), table_name="case_discussion_participants")
    op.drop_table("case_discussion_participants")
    op.drop_index(op.f("ix_case_discussions_status"), table_name="case_discussions")
    op.drop_index(op.f("ix_case_discussions_patient_id"), table_name="case_discussions")
    op.drop_index(op.f("ix_case_discussions_created_by_doctor_id"), table_name="case_discussions")
    op.drop_index(op.f("ix_case_discussions_appointment_id"), table_name="case_discussions")
    op.drop_table("case_discussions")
