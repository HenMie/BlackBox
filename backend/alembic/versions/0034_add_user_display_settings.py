"""add user display settings

Revision ID: 0034_add_user_display_settings
Revises: 0033_create_system_settings
Create Date: 2026-03-15 01:00:00
"""

from alembic import op
import sqlalchemy as sa


revision = "0034_add_user_display_settings"
down_revision = "0033_create_system_settings"
branch_labels = None
depends_on = None

DEFAULT_DISPLAY_SETTINGS_JSON = '{"font_scale":"md","chat_timestamp_format":"time_only"}'


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "display_settings",
            sa.JSON(),
            nullable=False,
            server_default=sa.text(f"'{DEFAULT_DISPLAY_SETTINGS_JSON}'"),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "display_settings")
