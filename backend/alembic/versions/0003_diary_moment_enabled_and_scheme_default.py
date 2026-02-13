"""add diary_enabled/moment_enabled to ai_characters and is_default to prompt_schemes

Revision ID: 0003_diary_moment_enabled_and_scheme_default
Revises: 0002_prompt_template_is_default
Create Date: 2026-02-13
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

revision: str = "0003_diary_moment_enabled_and_scheme_default"
down_revision: Union[str, None] = "0002_prompt_template_is_default"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add diary_enabled and moment_enabled to ai_characters
    op.add_column(
        "ai_characters",
        sa.Column("diary_enabled", sa.Boolean(), nullable=False, server_default="true"),
    )
    op.add_column(
        "ai_characters",
        sa.Column("moment_enabled", sa.Boolean(), nullable=False, server_default="true"),
    )

    # 2. Add is_default to prompt_schemes
    op.add_column(
        "prompt_schemes",
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="false"),
    )

    # 3. Partial unique index: at most one default per (user_id, scope)
    op.create_index(
        "uix_prompt_scheme_default",
        "prompt_schemes",
        ["user_id", "scope"],
        unique=True,
        postgresql_where=text("is_default = true"),
    )


def downgrade() -> None:
    op.drop_index("uix_prompt_scheme_default", table_name="prompt_schemes")
    op.drop_column("prompt_schemes", "is_default")
    op.drop_column("ai_characters", "moment_enabled")
    op.drop_column("ai_characters", "diary_enabled")
