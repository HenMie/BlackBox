"""Drop memory_rerank_method from ai_characters.

Revision ID: 0031_drop_memory_rerank_method
Revises: 0030_add_user_last_online_at
Create Date: 2026-03-11
"""

import sqlalchemy as sa
from alembic import op


revision = "0031_drop_memory_rerank_method"
down_revision = "0030_add_user_last_online_at"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("ai_characters", "memory_rerank_method")


def downgrade() -> None:
    op.add_column(
        "ai_characters",
        sa.Column("memory_rerank_method", sa.String(20), server_default="disabled"),
    )
