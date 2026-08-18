"""Cut over the memory system to Hindsight.

This migration is intentionally irreversible. Production rollback requires the
database snapshot taken during the cutover maintenance window.

Revision ID: 0037_hindsight_memory_cutover
Revises: 0036_structured_chat_messages
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0037_hindsight_memory_cutover"
down_revision: str | None = "0036_structured_chat_messages"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ai_characters",
        sa.Column(
            "memory_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.execute(
        """
        UPDATE ai_characters
        SET memory_enabled = COALESCE(memory_recall_enabled, false)
                          OR COALESCE(memory_write_enabled, false)
        """
    )

    op.create_table(
        "calendar_anniversaries",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "memory_sync_status",
            sa.String(length=20),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("memory_operation_id", sa.UUID(), nullable=True),
        sa.Column("memory_sync_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["character_id"], ["ai_characters.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint(
            "memory_sync_status IN ('pending', 'processing', 'completed', 'failed')",
            name="ck_calendar_anniversaries_memory_sync_status",
        ),
    )
    op.create_index(
        "ix_calendar_anniversaries_user_character_date",
        "calendar_anniversaries",
        ["user_id", "character_id", "event_date"],
        unique=False,
    )
    op.execute(
        """
        INSERT INTO calendar_anniversaries (
            id, user_id, character_id, title, event_date, note,
            memory_sync_status, created_at, updated_at
        )
        SELECT
            id,
            user_id,
            character_id,
            title,
            COALESCE(event_date::date, NULLIF(content->>'date', '')::date),
            COALESCE(content->>'note', description),
            'pending',
            created_at,
            updated_at
        FROM memory_events
        WHERE content->>'kind' = 'anniversary'
          AND COALESCE(event_date::date, NULLIF(content->>'date', '')::date) IS NOT NULL
        ON CONFLICT (id) DO NOTHING
        """
    )

    op.execute("DELETE FROM async_jobs WHERE job_type = 'memory_rebuild'")

    for table_name in (
        "table_fill_scheme_blocks",
        "table_fill_schemes",
        "table_schemes",
        "auto_fill_configs",
        "memory_audit_log",
        "memory_visibility_config",
        "chat_memory_vectors",
        "memory_generic",
        "memory_events",
        "memory_chat_summaries",
        "memory_tasks",
        "memory_characters",
        "memory_mental_state",
        "memory_world_anchor",
    ):
        op.execute(f'DROP TABLE IF EXISTS "{table_name}" CASCADE')

    for column_name in (
        "embedding_model",
        "embedding_dim",
        "memory_recall_enabled",
        "memory_write_enabled",
        "memory_recall_visible_in_chat",
        "memory_write_visible_in_chat",
        "memory_recall_config",
    ):
        op.drop_column("ai_characters", column_name)


def downgrade() -> None:
    raise RuntimeError(
        "0037_hindsight_memory_cutover is irreversible; restore the pre-cutover snapshot"
    )
