"""create model_presets table and extend prompt_templates

Revision ID: 0015_model_presets
Revises: 0014_drop_prompt_is_active
Create Date: 2026-02-11
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0015_model_presets"
down_revision: Union[str, None] = "0014_drop_prompt_is_active"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "model_presets",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("provider", sa.String(50), nullable=False),
        sa.Column("base_url", sa.Text, nullable=True),
        sa.Column("encrypted_key", sa.Text, nullable=False),
        sa.Column("key_hint", sa.String(20), nullable=True),
        sa.Column("model_name", sa.String(100), nullable=False),
        sa.Column("is_valid", sa.Boolean, nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.add_column("prompt_templates", sa.Column(
        "model_preset_id", UUID(as_uuid=True),
        sa.ForeignKey("model_presets.id", ondelete="SET NULL"),
        nullable=True,
    ))
    op.create_index("ix_prompt_templates_model_preset_id", "prompt_templates", ["model_preset_id"])
    op.add_column("prompt_templates", sa.Column("temperature", sa.Float, nullable=False, server_default="0.7"))
    op.add_column("prompt_templates", sa.Column("top_p", sa.Float, nullable=False, server_default="1.0"))
    op.add_column("prompt_templates", sa.Column("max_tokens", sa.Integer, nullable=False, server_default="4096"))
    op.add_column("prompt_templates", sa.Column("reasoning_effort", sa.String(20), nullable=True))
    op.add_column("prompt_templates", sa.Column("enable_thinking", sa.Boolean, nullable=False, server_default="false"))


def downgrade() -> None:
    op.drop_column("prompt_templates", "enable_thinking")
    op.drop_column("prompt_templates", "reasoning_effort")
    op.drop_column("prompt_templates", "max_tokens")
    op.drop_column("prompt_templates", "top_p")
    op.drop_column("prompt_templates", "temperature")
    op.drop_index("ix_prompt_templates_model_preset_id", "prompt_templates")
    op.drop_column("prompt_templates", "model_preset_id")
    op.drop_table("model_presets")
