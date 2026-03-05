"""add moment_auto_rule to ai_characters

Revision ID: 0025_character_moment_auto_rule
Revises: 0024_chat_vectors_profile_scope
"""

import json

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0025_character_moment_auto_rule"
down_revision = "0024_chat_vectors_profile_scope"
branch_labels = None
depends_on = None


DEFAULT_MOMENT_AUTO_RULE = {
    "mode": "fixed_time",
    "daily_max_posts": 1,
    "fixed_time": {"time": "20:00"},
    "probability": {"interval_minutes": 60, "probability": 0.3},
    "random_window": {
        "start_time": "09:00",
        "end_time": "22:00",
        "posts_per_day": 1,
    },
}


def upgrade() -> None:
    default_json = json.dumps(DEFAULT_MOMENT_AUTO_RULE, ensure_ascii=False)
    op.add_column(
        "ai_characters",
        sa.Column(
            "moment_auto_rule",
            JSONB(),
            nullable=False,
            server_default=sa.text(f"'{default_json}'::jsonb"),
        ),
    )


def downgrade() -> None:
    op.drop_column("ai_characters", "moment_auto_rule")
