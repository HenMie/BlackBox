"""create chat_memory_vectors with pgvector

Revision ID: 0012_vectors
Revises: 0011_providers
Create Date: 2026-02-09
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0012_vectors"
down_revision: Union[str, None] = "0011_providers"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "chat_memory_vectors",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("character_id", UUID(as_uuid=True), sa.ForeignKey("ai_characters.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("embedding", Vector(), nullable=False),
        sa.Column("source_type", sa.String(30), nullable=False, server_default="chat"),
        sa.Column("importance", sa.Float, nullable=False, server_default="0.5"),
        sa.Column("chunk_metadata", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_index("idx_cmv_user_char", "chat_memory_vectors", ["user_id", "character_id"])


def downgrade() -> None:
    op.drop_index("idx_cmv_user_char", table_name="chat_memory_vectors")
    op.drop_table("chat_memory_vectors")
