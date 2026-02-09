"""create ai_diary_entries, ai_moments, ai_moment_media, ai_moment_interactions

Revision ID: 0008_social
Revises: 0007_conversations
Create Date: 2026-02-09
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0008_social"
down_revision: Union[str, None] = "0007_conversations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ai_diary_entries",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("character_id", UUID(as_uuid=True), sa.ForeignKey("ai_characters.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("entry_date", sa.Date, nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("scope", sa.String(20), nullable=False, server_default="diary"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "character_id", "entry_date", name="uq_diary_user_char_date"),
    )

    op.create_table(
        "ai_moments",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("character_id", UUID(as_uuid=True), sa.ForeignKey("ai_characters.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("trigger_type", sa.String(20), nullable=False, server_default="random"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "ai_moment_media",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("moment_id", UUID(as_uuid=True), sa.ForeignKey("ai_moments.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("media_asset_id", UUID(as_uuid=True), sa.ForeignKey("media_assets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("display_order", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "ai_moment_interactions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("moment_id", UUID(as_uuid=True), sa.ForeignKey("ai_moments.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("interaction_type", sa.String(20), nullable=False),
        sa.Column("content", sa.Text, nullable=True),
        sa.Column("actor_type", sa.String(10), nullable=False, server_default="user"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("ai_moment_interactions")
    op.drop_table("ai_moment_media")
    op.drop_table("ai_moments")
    op.drop_table("ai_diary_entries")
