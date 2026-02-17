"""Merge sticker label/trigger_keywords/emotion_tags into single tags column.

Revision ID: 0011_sticker_tags_merge
Revises: 0010_add_festivals_enabled
Create Date: 2026-02-17
"""
from alembic import op
import sqlalchemy as sa


revision = "0011_sticker_tags_merge"
down_revision = "0010_add_festivals_enabled"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Add new tags column
    op.add_column(
        "stickers",
        sa.Column("tags", sa.String(1000), nullable=False, server_default=""),
    )

    # 2. Migrate data: concatenate existing fields into tags
    op.execute(
        """
        UPDATE stickers SET tags = CONCAT_WS(', ',
            NULLIF(label, ''),
            NULLIF(trigger_keywords, ''),
            NULLIF(emotion_tags, '')
        )
        """
    )

    # 3. Drop old columns
    op.drop_column("stickers", "label")
    op.drop_column("stickers", "trigger_keywords")
    op.drop_column("stickers", "emotion_tags")


def downgrade() -> None:
    # 1. Add back old columns
    op.add_column(
        "stickers",
        sa.Column("label", sa.String(100), nullable=False, server_default=""),
    )
    op.add_column(
        "stickers",
        sa.Column("trigger_keywords", sa.String(500), nullable=True),
    )
    op.add_column(
        "stickers",
        sa.Column("emotion_tags", sa.String(500), nullable=True),
    )

    # 2. Migrate tags back: set label to first tag (truncated to 100 chars)
    op.execute(
        """
        UPDATE stickers SET label = LEFT(
            SPLIT_PART(tags, ',', 1), 100
        )
        """
    )

    # 3. Drop tags column
    op.drop_column("stickers", "tags")
