"""Ensure prompt_blocks.priority exists and defaults to 0.

Revision ID: 0016_block_priority
Revises: 0015_visibility_switch
Create Date: 2026-02-18
"""

from alembic import op
import sqlalchemy as sa


revision = "0016_block_priority"
down_revision = "0015_visibility_switch"
branch_labels = None
depends_on = None


def _has_column(bind, table_name: str, column_name: str) -> bool:
    inspector = sa.inspect(bind)
    return any(col["name"] == column_name for col in inspector.get_columns(table_name))


def upgrade() -> None:
    bind = op.get_bind()
    if not _has_column(bind, "prompt_blocks", "priority"):
        op.add_column(
            "prompt_blocks",
            sa.Column("priority", sa.Integer(), nullable=True, server_default=sa.text("0")),
        )
    else:
        op.alter_column(
            "prompt_blocks",
            "priority",
            existing_type=sa.Integer(),
            server_default=sa.text("0"),
        )

    op.execute("UPDATE prompt_blocks SET priority = 0 WHERE priority IS NULL")
    op.alter_column(
        "prompt_blocks",
        "priority",
        existing_type=sa.Integer(),
        nullable=False,
        server_default=sa.text("0"),
    )


def downgrade() -> None:
    bind = op.get_bind()
    if _has_column(bind, "prompt_blocks", "priority"):
        op.alter_column(
            "prompt_blocks",
            "priority",
            existing_type=sa.Integer(),
            server_default=None,
        )
