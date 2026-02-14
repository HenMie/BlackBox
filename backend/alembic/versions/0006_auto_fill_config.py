"""add auto_fill_configs table and TABLE_FILL task type

Revision ID: 0006_auto_fill_config
Revises: 0005_admin_system
Create Date: 2026-02-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision: str = "0006_auto_fill_config"
down_revision: Union[str, None] = "0005_admin_system"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "auto_fill_configs",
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
        sa.Column("enabled", sa.Boolean, server_default="false", nullable=False),
        sa.Column(
            "scheme_id",
            UUID(as_uuid=True),
            sa.ForeignKey("table_fill_schemes.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("context_depth", sa.Integer, nullable=False, server_default="3"),
        sa.Column("update_frequency", sa.Integer, nullable=False, server_default="1"),
        sa.Column("table_configs", JSONB, nullable=False, server_default="{}"),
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
        sa.UniqueConstraint(
            "user_id", "character_id", name="uq_autofill_user_character"
        ),
    )


def downgrade() -> None:
    op.drop_table("auto_fill_configs")
