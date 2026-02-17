"""Add memory_recall_config JSONB column to ai_characters.

Stores configurable parameters for memory recall: vector_top_k,
structured_top_k, vector_max_distance, chunk_context_enabled.

Revision ID: 0013_memory_recall_config
Revises: 0012_memory_vector_recall
Create Date: 2026-02-18
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


revision = "0013_memory_recall_config"
down_revision = "0012_memory_vector_recall"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ai_characters",
        sa.Column("memory_recall_config", JSONB, server_default="{}", nullable=True),
    )


def downgrade() -> None:
    op.drop_column("ai_characters", "memory_recall_config")
