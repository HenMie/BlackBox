"""add admin model task defaults

Revision ID: 0028_admin_model_task_defaults
Revises: 0027_drop_user_profile_name
Create Date: 2026-03-09 18:00:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0028_admin_model_task_defaults"
down_revision: Union[str, None] = "0027_drop_user_profile_name"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "admin_model_task_defaults",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("task_type", sa.String(length=30), nullable=False),
        sa.Column("model_preset_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["model_preset_id"],
            ["model_presets.id"],
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("task_type", name="uix_admin_model_task_defaults_task_type"),
    )
    op.create_index(
        op.f("ix_admin_model_task_defaults_model_preset_id"),
        "admin_model_task_defaults",
        ["model_preset_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_admin_model_task_defaults_model_preset_id"),
        table_name="admin_model_task_defaults",
    )
    op.drop_table("admin_model_task_defaults")
