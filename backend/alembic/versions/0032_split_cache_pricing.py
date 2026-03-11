"""Split cache write/read pricing and token usage columns.

Revision ID: 0032_split_cache_pricing
Revises: 0031_drop_memory_rerank_method
"""

import sqlalchemy as sa
from alembic import op

revision = "0032_split_cache_pricing"
down_revision = "0031_drop_memory_rerank_method"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "model_presets",
        "cached_input_price_per_million",
        new_column_name="cache_read_input_price_per_million",
        existing_type=sa.Float(),
        existing_nullable=False,
    )
    op.add_column(
        "model_presets",
        sa.Column(
            "cache_write_input_price_per_million",
            sa.Float(),
            nullable=False,
            server_default="0",
        ),
    )

    op.alter_column(
        "token_usage_ledger",
        "cached_prompt_tokens",
        new_column_name="cache_read_prompt_tokens",
        existing_type=sa.Integer(),
        existing_nullable=False,
    )
    op.add_column(
        "token_usage_ledger",
        sa.Column(
            "cache_write_prompt_tokens",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )
    op.add_column(
        "token_usage_ledger",
        sa.Column(
            "has_split_cache_tokens",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.alter_column(
        "token_usage_ledger",
        "has_split_cache_tokens",
        server_default=sa.true(),
        existing_type=sa.Boolean(),
        existing_nullable=False,
    )

    op.alter_column(
        "token_usage_daily",
        "total_cached_prompt_tokens",
        new_column_name="total_cache_read_prompt_tokens",
        existing_type=sa.BigInteger(),
        existing_nullable=False,
    )
    op.add_column(
        "token_usage_daily",
        sa.Column(
            "total_cache_write_prompt_tokens",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("token_usage_daily", "total_cache_write_prompt_tokens")
    op.alter_column(
        "token_usage_daily",
        "total_cache_read_prompt_tokens",
        new_column_name="total_cached_prompt_tokens",
        existing_type=sa.BigInteger(),
        existing_nullable=False,
    )

    op.drop_column("token_usage_ledger", "has_split_cache_tokens")
    op.drop_column("token_usage_ledger", "cache_write_prompt_tokens")
    op.alter_column(
        "token_usage_ledger",
        "cache_read_prompt_tokens",
        new_column_name="cached_prompt_tokens",
        existing_type=sa.Integer(),
        existing_nullable=False,
    )

    op.drop_column("model_presets", "cache_write_input_price_per_million")
    op.alter_column(
        "model_presets",
        "cache_read_input_price_per_million",
        new_column_name="cached_input_price_per_million",
        existing_type=sa.Float(),
        existing_nullable=False,
    )
