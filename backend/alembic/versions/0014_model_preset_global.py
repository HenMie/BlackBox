"""Allow global model presets by making user_id nullable.

Revision ID: 0014_model_preset_global
Revises: 0013_memory_recall_config
Create Date: 2026-02-17
"""

from alembic import op


revision = "0014_model_preset_global"
down_revision = "0013_memory_recall_config"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("model_presets", "user_id", nullable=True)


def downgrade() -> None:
    op.execute("DELETE FROM model_presets WHERE user_id IS NULL")
    op.alter_column("model_presets", "user_id", nullable=False)
