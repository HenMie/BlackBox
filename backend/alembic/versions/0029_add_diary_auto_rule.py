"""add diary_auto_rule to ai_characters

Revision ID: 0029_add_diary_auto_rule
Revises: 0028_admin_model_task_defaults
"""

import json

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0029_add_diary_auto_rule"
down_revision = "0028_admin_model_task_defaults"
branch_labels = None
depends_on = None

DEFAULT_DIARY_AUTO_RULE = {"time": "23:00"}


def upgrade() -> None:
    default_json = json.dumps(DEFAULT_DIARY_AUTO_RULE, ensure_ascii=False)
    op.add_column(
        "ai_characters",
        sa.Column(
            "diary_auto_rule",
            JSONB(),
            nullable=False,
            server_default=sa.text(f"'{default_json}'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("ai_characters", "diary_auto_rule")
