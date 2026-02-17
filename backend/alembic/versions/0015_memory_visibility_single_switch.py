"""Collapse memory visibility into a single visible switch.

Revision ID: 0015_visibility_switch
Revises: 0014_model_preset_global
Create Date: 2026-02-17
"""

from alembic import op
import sqlalchemy as sa


revision = "0015_visibility_switch"
down_revision = "0014_model_preset_global"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "UPDATE memory_visibility_config "
        "SET visible = (COALESCE(visible, TRUE) AND COALESCE(trigger_mode, 'on') = 'on')"
    )
    op.drop_column("memory_visibility_config", "trigger_mode")
    op.drop_column("memory_visibility_config", "display_order")


def downgrade() -> None:
    op.add_column(
        "memory_visibility_config",
        sa.Column("display_order", sa.Integer(), nullable=True),
    )
    op.add_column(
        "memory_visibility_config",
        sa.Column("trigger_mode", sa.String(length=20), nullable=True),
    )

    op.execute(
        "UPDATE memory_visibility_config "
        "SET trigger_mode = CASE WHEN visible THEN 'on' ELSE 'off' END"
    )
    op.execute(
        "UPDATE memory_visibility_config "
        "SET display_order = 0"
    )

    op.alter_column("memory_visibility_config", "trigger_mode", nullable=False)
    op.alter_column("memory_visibility_config", "display_order", nullable=False)

