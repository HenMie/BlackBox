"""Add model preset pricing and cached token usage columns.

Revision ID: 0026_token_usage_pricing
Revises: 0025_character_moment_auto_rule
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0026_token_usage_pricing"
down_revision = "0025_character_moment_auto_rule"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "model_presets",
        sa.Column(
            "input_price_per_million",
            sa.Float(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "model_presets",
        sa.Column(
            "cached_input_price_per_million",
            sa.Float(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "model_presets",
        sa.Column(
            "output_price_per_million",
            sa.Float(),
            nullable=False,
            server_default="0",
        ),
    )

    op.add_column(
        "token_usage_ledger",
        sa.Column("model_preset_id", UUID(as_uuid=True), nullable=True),
    )
    op.add_column(
        "token_usage_ledger",
        sa.Column(
            "cached_prompt_tokens",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.create_foreign_key(
        "fk_token_usage_ledger_model_preset_id_model_presets",
        "token_usage_ledger",
        "model_presets",
        ["model_preset_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_token_usage_ledger_model_preset_id",
        "token_usage_ledger",
        ["model_preset_id"],
    )

    op.add_column(
        "token_usage_daily",
        sa.Column(
            "total_cached_prompt_tokens",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("token_usage_daily", "total_cached_prompt_tokens")

    op.drop_index(
        "ix_token_usage_ledger_model_preset_id",
        table_name="token_usage_ledger",
    )
    op.drop_constraint(
        "fk_token_usage_ledger_model_preset_id_model_presets",
        "token_usage_ledger",
        type_="foreignkey",
    )
    op.drop_column("token_usage_ledger", "cached_prompt_tokens")
    op.drop_column("token_usage_ledger", "model_preset_id")

    op.drop_column("model_presets", "output_price_per_million")
    op.drop_column("model_presets", "cached_input_price_per_million")
    op.drop_column("model_presets", "input_price_per_million")
