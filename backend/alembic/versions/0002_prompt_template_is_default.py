"""add is_default to prompt_templates

Revision ID: 0002_prompt_template_is_default
Revises: 0001_initial
Create Date: 2026-02-13
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

revision: str = "0002_prompt_template_is_default"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Add the is_default column
    op.add_column(
        "prompt_templates",
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="false"),
    )

    # 2. Partial unique index: at most one default per (user_id, scope)
    op.create_index(
        "uix_prompt_template_default",
        "prompt_templates",
        ["user_id", "scope"],
        unique=True,
        postgresql_where=text("is_default = true"),
    )

    # 3. Data migration: mark existing seed templates as default
    #    Only matches templates with known seed names, uses ROW_NUMBER to pick
    #    exactly one per (user_id, scope) to respect the unique partial index
    op.execute(text("""
        UPDATE prompt_templates
        SET is_default = true
        WHERE id IN (
            SELECT id FROM (
                SELECT id,
                       ROW_NUMBER() OVER (
                           PARTITION BY user_id, scope
                           ORDER BY created_at ASC
                       ) AS rn
                FROM prompt_templates
                WHERE (name = '默认对话模板' AND scope = 'chat')
                   OR (name = '默认日记模板' AND scope = 'diary')
                   OR (name = '默认动态模板' AND scope = 'moment')
            ) ranked
            WHERE rn = 1
        )
    """))


def downgrade() -> None:
    op.drop_index("uix_prompt_template_default", table_name="prompt_templates")
    op.drop_column("prompt_templates", "is_default")
