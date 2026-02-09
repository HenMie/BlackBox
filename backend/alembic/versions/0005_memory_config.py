"""create memory_visibility_config and memory_audit_log

Revision ID: 0005_memory_config
Revises: 0004_memory_tables
Create Date: 2026-02-09
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision: str = "0005_memory_config"
down_revision: Union[str, None] = "0004_memory_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "memory_visibility_config",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("character_id", UUID(as_uuid=True), sa.ForeignKey("ai_characters.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("table_name", sa.String(50), nullable=False),
        sa.Column("visible", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("display_order", sa.Integer, nullable=False, server_default="0"),
        sa.Column("trigger_mode", sa.String(20), nullable=False, server_default="always"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "character_id", "table_name", name="uq_visibility_user_char_table"),
    )

    op.create_table(
        "memory_audit_log",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("character_id", UUID(as_uuid=True), sa.ForeignKey("ai_characters.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("table_name", sa.String(50), nullable=False),
        sa.Column("record_id", UUID(as_uuid=True), nullable=False),
        sa.Column("source", sa.String(30), nullable=False),
        sa.Column("change_patch", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("memory_audit_log")
    op.drop_table("memory_visibility_config")
