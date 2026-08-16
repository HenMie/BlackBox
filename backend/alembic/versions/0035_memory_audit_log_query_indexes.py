"""add memory audit log query indexes

Revision ID: 0035_memory_audit_indexes
Revises: 0034_add_user_display_settings
Create Date: 2026-08-16 12:05:00.000000
"""

from alembic import op


revision = "0035_memory_audit_indexes"
down_revision = "0034_add_user_display_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_memory_audit_log_user_character_created_id",
        "memory_audit_log",
        ["user_id", "character_id", "created_at", "id"],
        unique=False,
    )
    op.create_index(
        "ix_memory_audit_log_user_character_table_created_id",
        "memory_audit_log",
        ["user_id", "character_id", "table_name", "created_at", "id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_memory_audit_log_user_character_table_created_id",
        table_name="memory_audit_log",
    )
    op.drop_index(
        "ix_memory_audit_log_user_character_created_id",
        table_name="memory_audit_log",
    )
