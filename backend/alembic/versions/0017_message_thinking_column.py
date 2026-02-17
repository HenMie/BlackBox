"""Add thinking column to messages table

Revision ID: 0017_message_thinking
Revises: 0016_block_priority
Create Date: 2026-02-18
"""

from alembic import op
import sqlalchemy as sa

revision = "0017_message_thinking"
down_revision = "0016_block_priority"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("messages", sa.Column("thinking", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("messages", "thinking")
