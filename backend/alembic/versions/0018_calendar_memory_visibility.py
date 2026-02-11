"""add chat memory visibility flags and calendar festival preferences

Revision ID: 0018_calendar_memory_visibility
Revises: 0017_prompt_schemes
Create Date: 2026-02-12
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0018_calendar_memory_visibility"
down_revision: Union[str, None] = "0017_prompt_schemes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "ai_characters",
        sa.Column(
            "memory_recall_visible_in_chat",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )
    op.add_column(
        "ai_characters",
        sa.Column(
            "memory_write_visible_in_chat",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
    )

    op.create_table(
        "calendar_festival_preferences",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "character_id",
            UUID(as_uuid=True),
            sa.ForeignKey("ai_characters.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("festival_code", sa.String(50), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("title_override", sa.String(200), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "user_id",
            "character_id",
            "festival_code",
            name="uq_calendar_festival_user_char_code",
        ),
    )

    op.create_index(
        "ix_calendar_festival_preferences_user_id",
        "calendar_festival_preferences",
        ["user_id"],
    )
    op.create_index(
        "ix_calendar_festival_preferences_character_id",
        "calendar_festival_preferences",
        ["character_id"],
    )
    op.create_index(
        "ix_calendar_festival_preferences_festival_code",
        "calendar_festival_preferences",
        ["festival_code"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_calendar_festival_preferences_festival_code",
        table_name="calendar_festival_preferences",
    )
    op.drop_index(
        "ix_calendar_festival_preferences_character_id",
        table_name="calendar_festival_preferences",
    )
    op.drop_index(
        "ix_calendar_festival_preferences_user_id",
        table_name="calendar_festival_preferences",
    )
    op.drop_table("calendar_festival_preferences")

    op.drop_column("ai_characters", "memory_write_visible_in_chat")
    op.drop_column("ai_characters", "memory_recall_visible_in_chat")
