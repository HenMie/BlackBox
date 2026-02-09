"""create 6 memory tables

Revision ID: 0004_memory_tables
Revises: 0003_ai_characters
Create Date: 2026-02-09
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision: str = "0004_memory_tables"
down_revision: Union[str, None] = "0003_ai_characters"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _user_char_fk():
    return [
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("character_id", UUID(as_uuid=True), sa.ForeignKey("ai_characters.id", ondelete="CASCADE"), nullable=False, index=True),
    ]


def _timestamps():
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    # Table 1: world_anchor (single-row per user+character)
    op.create_table(
        "memory_world_anchor",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        *_user_char_fk(),
        sa.Column("content", JSONB, nullable=True),
        sa.Column("recent_life_track", sa.Text, nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        *_timestamps(),
        sa.UniqueConstraint("user_id", "character_id", name="uq_world_anchor_user_char"),
    )

    # Table 2: mental_state (single-row per user+character)
    op.create_table(
        "memory_mental_state",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        *_user_char_fk(),
        sa.Column("content", JSONB, nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        *_timestamps(),
        sa.UniqueConstraint("user_id", "character_id", name="uq_mental_state_user_char"),
    )

    # Table 3: characters (multi-row)
    op.create_table(
        "memory_characters",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        *_user_char_fk(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("relationship", sa.String(100), nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("recent_dynamics", sa.Text, nullable=True),
        sa.Column("content", JSONB, nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        *_timestamps(),
    )

    # Table 4: tasks (multi-row)
    op.create_table(
        "memory_tasks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        *_user_char_fk(),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("content", JSONB, nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        *_timestamps(),
    )

    # Table 5: chat_summaries (append-only)
    op.create_table(
        "memory_chat_summaries",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        *_user_char_fk(),
        sa.Column("summary", sa.Text, nullable=False),
        sa.Column("source_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content", JSONB, nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    # Table 6: events (multi-row)
    op.create_table(
        "memory_events",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        *_user_char_fk(),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("event_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("content", JSONB, nullable=True),
        sa.Column("version", sa.Integer, nullable=False, server_default="1"),
        *_timestamps(),
    )


def downgrade() -> None:
    op.drop_table("memory_events")
    op.drop_table("memory_chat_summaries")
    op.drop_table("memory_tasks")
    op.drop_table("memory_characters")
    op.drop_table("memory_mental_state")
    op.drop_table("memory_world_anchor")
