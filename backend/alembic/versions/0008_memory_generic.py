"""add memory_generic table for custom tables

Revision ID: 0008_memory_generic
Revises: 0007_table_schemes
Create Date: 2026-02-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision: str = "0008_memory_generic"
down_revision: Union[str, None] = "0007_table_schemes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "memory_generic",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "character_id",
            UUID(as_uuid=True),
            sa.ForeignKey("ai_characters.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("table_name", sa.String(100), nullable=False),
        sa.Column("content", JSONB, server_default="{}"),
        sa.Column("version", sa.Integer, server_default="1"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_memory_generic_user_char_table",
        "memory_generic",
        ["user_id", "character_id", "table_name"],
    )


def downgrade() -> None:
    op.drop_index("ix_memory_generic_user_char_table", table_name="memory_generic")
    op.drop_table("memory_generic")
