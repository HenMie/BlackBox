"""enforce single system table scheme per user

Revision ID: 0018_table_scheme_single_system
Revises: 0017_message_thinking
Create Date: 2026-02-26
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

revision: str = "0018_table_scheme_single_system"
down_revision: Union[str, None] = "0017_message_thinking"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_INDEX_NAME = "uix_table_schemes_single_system"


def upgrade() -> None:
    # 1) Data fix: keep the earliest system scheme per user, demote the rest.
    op.execute(text("""
        WITH ranked AS (
            SELECT
                id,
                ROW_NUMBER() OVER (
                    PARTITION BY user_id
                    ORDER BY created_at ASC, id ASC
                ) AS rn
            FROM table_schemes
            WHERE is_system = true
        )
        UPDATE table_schemes ts
        SET is_system = false
        FROM ranked r
        WHERE ts.id = r.id
          AND r.rn > 1
    """))

    # 2) Constraint: at most one system scheme per user.
    op.create_index(
        _INDEX_NAME,
        "table_schemes",
        ["user_id"],
        unique=True,
        postgresql_where=text("is_system = true"),
    )


def downgrade() -> None:
    op.drop_index(_INDEX_NAME, table_name="table_schemes")
