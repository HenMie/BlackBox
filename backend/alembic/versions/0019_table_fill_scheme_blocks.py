"""add table_fill_scheme_blocks and temperature to schemes

Revision ID: 0019_table_fill_scheme_blocks
Revises: 0018_calendar_memory_visibility
Create Date: 2026-02-12
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0019_table_fill_scheme_blocks"
down_revision: Union[str, None] = "0018_calendar_memory_visibility"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add temperature column to table_fill_schemes
    op.add_column(
        "table_fill_schemes",
        sa.Column("temperature", sa.Float(), nullable=False, server_default=sa.text("0.3")),
    )

    # Create table_fill_scheme_blocks table
    op.create_table(
        "table_fill_scheme_blocks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "scheme_id",
            UUID(as_uuid=True),
            sa.ForeignKey("table_fill_schemes.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("role", sa.String(20), nullable=False, server_default=sa.text("'system'")),
        sa.Column("title", sa.String(100), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("order_no", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_table_fill_scheme_blocks_scheme_id",
        "table_fill_scheme_blocks",
        ["scheme_id"],
    )

    # Data migration: create a default block from each existing scheme's prompt_text
    conn = op.get_bind()
    schemes = conn.execute(
        sa.text("SELECT id, prompt_text FROM table_fill_schemes")
    ).fetchall()
    for scheme_id, prompt_text in schemes:
        conn.execute(
            sa.text(
                "INSERT INTO table_fill_scheme_blocks (id, scheme_id, role, title, content, enabled, order_no) "
                "VALUES (gen_random_uuid(), :scheme_id, 'system', 'Main Prompt', :content, true, 0)"
            ),
            {"scheme_id": scheme_id, "content": prompt_text},
        )


def downgrade() -> None:
    op.drop_index(
        "ix_table_fill_scheme_blocks_scheme_id",
        table_name="table_fill_scheme_blocks",
    )
    op.drop_table("table_fill_scheme_blocks")
    op.drop_column("table_fill_schemes", "temperature")
