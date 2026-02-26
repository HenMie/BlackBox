"""set auto_fill enabled default to true

Revision ID: 0019_autofill_default_true
Revises: 0018_table_scheme_single_system
Create Date: 2026-02-26
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0019_autofill_default_true"
down_revision: Union[str, None] = "0018_table_scheme_single_system"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column(
        "auto_fill_configs",
        "enabled",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        server_default=sa.text("true"),
    )


def downgrade() -> None:
    op.alter_column(
        "auto_fill_configs",
        "enabled",
        existing_type=sa.Boolean(),
        existing_nullable=False,
        server_default=sa.text("false"),
    )
