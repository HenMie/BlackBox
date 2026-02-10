"""drop is_active column from prompt_templates

Revision ID: 0014_drop_prompt_is_active
Revises: 0013_character_prompt_binding
Create Date: 2026-02-10
"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "0014_drop_prompt_is_active"
down_revision: Union[str, None] = "0013_character_prompt_binding"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("prompt_templates", "is_active")


def downgrade() -> None:
    op.add_column(
        "prompt_templates",
        sa.Column("is_active", sa.Boolean, nullable=False, server_default="false"),
    )
