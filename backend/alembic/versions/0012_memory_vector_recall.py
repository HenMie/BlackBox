"""Memory vector recall: add embedding columns, chat_summaries range fields,
trigger_mode migration, and rerank config.

Revision ID: 0012_memory_vector_recall
Revises: 0011_sticker_tags_merge
Create Date: 2026-02-17
"""
from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector


revision = "0012_memory_vector_recall"
down_revision = "0011_sticker_tags_merge"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Add embedding columns to multi-row structured tables
    op.add_column("memory_characters", sa.Column("embedding", Vector(), nullable=True))
    op.add_column("memory_tasks", sa.Column("embedding", Vector(), nullable=True))
    op.add_column("memory_events", sa.Column("embedding", Vector(), nullable=True))

    # 2. Structured memory tables (characters/events/tasks) are small per
    # user+character (dozens to hundreds of rows), so sequential scan with
    # cosine distance is sufficient.  HNSW indexes require fixed-dimension
    # columns and are unnecessary at this scale.

    # 3. Add message range fields to chat_summaries
    op.add_column(
        "memory_chat_summaries",
        sa.Column("conversation_id", sa.UUID(), nullable=True),
    )
    op.add_column(
        "memory_chat_summaries",
        sa.Column("message_id_start", sa.UUID(), nullable=True),
    )
    op.add_column(
        "memory_chat_summaries",
        sa.Column("message_id_end", sa.UUID(), nullable=True),
    )
    op.add_column(
        "memory_chat_summaries",
        sa.Column("turn_start", sa.Integer(), nullable=True),
    )
    op.add_column(
        "memory_chat_summaries",
        sa.Column("turn_end", sa.Integer(), nullable=True),
    )
    op.create_foreign_key(
        "fk_chat_summaries_conversation",
        "memory_chat_summaries",
        "conversations",
        ["conversation_id"],
        ["id"],
        ondelete="SET NULL",
    )

    # 4. Migrate trigger_mode values: always/semantic -> on, manual -> off
    op.execute(
        "UPDATE memory_visibility_config SET trigger_mode = 'on' "
        "WHERE trigger_mode IN ('always', 'semantic')"
    )
    op.execute(
        "UPDATE memory_visibility_config SET trigger_mode = 'off' "
        "WHERE trigger_mode = 'manual'"
    )

    # 5. Add memory_rerank_method to ai_characters
    op.add_column(
        "ai_characters",
        sa.Column("memory_rerank_method", sa.String(20), server_default="disabled"),
    )


def downgrade() -> None:
    # 5. Drop rerank column
    op.drop_column("ai_characters", "memory_rerank_method")

    # 4. Revert trigger_mode (on -> semantic, off -> manual)
    op.execute(
        "UPDATE memory_visibility_config SET trigger_mode = 'semantic' "
        "WHERE trigger_mode = 'on'"
    )
    op.execute(
        "UPDATE memory_visibility_config SET trigger_mode = 'manual' "
        "WHERE trigger_mode = 'off'"
    )

    # 3. Drop chat_summaries range fields
    op.drop_constraint("fk_chat_summaries_conversation", "memory_chat_summaries", type_="foreignkey")
    op.drop_column("memory_chat_summaries", "turn_end")
    op.drop_column("memory_chat_summaries", "turn_start")
    op.drop_column("memory_chat_summaries", "message_id_end")
    op.drop_column("memory_chat_summaries", "message_id_start")
    op.drop_column("memory_chat_summaries", "conversation_id")

    # 1. Drop embedding columns
    op.drop_column("memory_events", "embedding")
    op.drop_column("memory_tasks", "embedding")
    op.drop_column("memory_characters", "embedding")
