"""add last_online_at to users

Revision ID: 0030_add_user_last_online_at
Revises: 0029_add_diary_auto_rule
"""

import sqlalchemy as sa
from alembic import op

revision = "0030_add_user_last_online_at"
down_revision = "0029_add_diary_auto_rule"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("last_online_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "last_online_at")
