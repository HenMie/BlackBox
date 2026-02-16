"""Add festivals_enabled to ai_characters.

Revision ID: 0010_add_festivals_enabled
Revises: 0009_add_source_message_ids
Create Date: 2026-02-17
"""
from alembic import op
import sqlalchemy as sa


revision = "0010_add_festivals_enabled"
down_revision = "0009_add_source_message_ids"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ai_characters",
        sa.Column(
            "festivals_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )


def downgrade() -> None:
    op.drop_column("ai_characters", "festivals_enabled")
