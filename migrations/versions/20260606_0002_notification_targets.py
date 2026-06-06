"""add notification target metadata

Revision ID: 20260606_0002
Revises: 20260606_0001
Create Date: 2026-06-06 00:10:00
"""
from alembic import op
import sqlalchemy as sa


revision = "20260606_0002"
down_revision = "20260606_0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("notifications", sa.Column("resource_type", sa.String(length=80), nullable=True))
    op.add_column("notifications", sa.Column("resource_id", sa.Integer(), nullable=True))
    op.add_column("notifications", sa.Column("action_url", sa.String(length=255), nullable=True))


def downgrade():
    op.drop_column("notifications", "action_url")
    op.drop_column("notifications", "resource_id")
    op.drop_column("notifications", "resource_type")
