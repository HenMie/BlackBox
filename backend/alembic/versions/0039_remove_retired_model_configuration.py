"""Remove retired model configuration and enforce current model types.

Revision ID: 0039_drop_retired_models
Revises: 0038_expose_pg_trgm_operators
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "0039_drop_retired_models"
down_revision: str | None = "0038_expose_pg_trgm_operators"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


RETIRED_PRESET_SQL = """
    SELECT id
    FROM model_presets
    WHERE lower(replace(preset_type, '-', '_')) IN (
        'embedding', 'embed', 'embeddings', 'rerank', 'reranker'
    )
       OR lower(model_name) LIKE '%embedding%'
       OR lower(model_name) LIKE '%rerank%'
"""
RETIRED_PRESET_ID_TEXT_SQL = RETIRED_PRESET_SQL.replace(
    "SELECT id",
    "SELECT id::text",
    1,
)


def upgrade() -> None:
    op.execute(
        """
        DELETE FROM user_model_profiles AS profiles
        WHERE profiles.task_type NOT IN ('main_chat', 'image_generation', 'vision')
           OR NOT EXISTS (
                SELECT 1
                FROM model_presets AS presets
                WHERE presets.id::text = profiles.config->>'model_preset_id'
                  AND presets.id NOT IN ("""
        + RETIRED_PRESET_SQL
        + ")\n           )"
    )
    op.execute(
        """
        DELETE FROM admin_model_task_defaults AS defaults
        WHERE defaults.task_type NOT IN ('main_chat', 'image_generation', 'vision')
           OR defaults.model_preset_id IN ("""
        + RETIRED_PRESET_SQL
        + ")"
    )
    op.execute(
        "UPDATE prompt_templates SET model_preset_id = NULL "
        "WHERE model_preset_id IN (" + RETIRED_PRESET_SQL + ")"
    )
    op.execute(
        "UPDATE prompt_schemes SET model_preset_id = NULL "
        "WHERE model_preset_id IN (" + RETIRED_PRESET_SQL + ")"
    )
    op.execute(
        "DELETE FROM token_usage_ledger WHERE task_type = 'embedding' "
        "OR model_preset_id IN (" + RETIRED_PRESET_SQL + ")"
    )
    op.execute(
        """
        DELETE FROM admin_audit_logs
        WHERE (
            action LIKE 'model_task_default.%'
            AND target_id IN ('embedding', 'memory_query', 'memory_rerank', 'table_fill')
        )
        OR (
            action LIKE 'model_preset.%'
            AND target_id IN (
        """
        + RETIRED_PRESET_ID_TEXT_SQL
        + "\n            )\n        )"
    )
    op.execute("DELETE FROM model_presets WHERE id IN (" + RETIRED_PRESET_SQL + ")")

    op.add_column(
        "user_model_profiles",
        sa.Column("model_preset_id", sa.UUID(), nullable=True),
    )
    op.execute(
        "UPDATE user_model_profiles "
        "SET model_preset_id = (config->>'model_preset_id')::uuid"
    )
    op.alter_column("user_model_profiles", "model_preset_id", nullable=False)
    op.create_foreign_key(
        "fk_user_model_profiles_model_preset_id",
        "user_model_profiles",
        "model_presets",
        ["model_preset_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_user_model_profiles_model_preset_id",
        "user_model_profiles",
        ["model_preset_id"],
    )
    op.create_unique_constraint(
        "uq_user_model_profiles_user_task",
        "user_model_profiles",
        ["user_id", "task_type"],
    )
    op.drop_column("user_model_profiles", "provider")
    op.drop_column("user_model_profiles", "model")
    op.drop_column("user_model_profiles", "config")

    op.create_check_constraint(
        "ck_model_presets_preset_type_current",
        "model_presets",
        "preset_type IN ('text', 'image_generation')",
    )
    op.create_check_constraint(
        "ck_user_model_profiles_task_type_current",
        "user_model_profiles",
        "task_type IN ('main_chat', 'image_generation', 'vision')",
    )
    op.create_check_constraint(
        "ck_admin_model_task_defaults_task_type_current",
        "admin_model_task_defaults",
        "task_type IN ('main_chat', 'image_generation', 'vision')",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0039_remove_retired_model_configuration is irreversible; deleted "
        "model configuration and usage records cannot be reconstructed"
    )
