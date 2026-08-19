"""Decouple prompt composition from model selection.

Revision ID: 0040_decouple_models
Revises: 0039_drop_retired_models

This migration is intentionally irreversible. It removes ordinary-user model
credentials and presets after snapshotting usable global model configuration
onto existing conversations.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "0040_decouple_models"
down_revision: str | None = "0039_drop_retired_models"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "model_presets",
        sa.Column("catalog_provider_id", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "model_presets",
        sa.Column("catalog_model_id", sa.String(length=200), nullable=True),
    )
    op.add_column(
        "model_presets",
        sa.Column(
            "max_output_tokens",
            sa.Integer(),
            nullable=False,
            server_default="65535",
        ),
    )
    op.add_column(
        "model_presets",
        sa.Column(
            "capabilities",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "model_presets",
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_check_constraint(
        "ck_model_presets_max_output_tokens_positive",
        "model_presets",
        "max_output_tokens > 0",
    )
    op.create_index(
        "ix_model_presets_catalog_identity",
        "model_presets",
        ["catalog_provider_id", "catalog_model_id"],
    )

    op.add_column(
        "conversations",
        sa.Column("model_preset_id", sa.UUID(), nullable=True),
    )
    op.add_column("conversations", sa.Column("temperature", sa.Float(), nullable=True))
    op.add_column("conversations", sa.Column("top_p", sa.Float(), nullable=True))
    op.add_column(
        "conversations",
        sa.Column("max_tokens", sa.Integer(), nullable=False, server_default="65535"),
    )
    op.add_column(
        "conversations",
        sa.Column("reasoning_effort", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "conversations",
        sa.Column(
            "thinking_mode",
            sa.String(length=16),
            nullable=False,
            server_default="auto",
        ),
    )
    op.add_column(
        "conversations",
        sa.Column("model_configuration_invalidated_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Preserve the current effective global model and character scheme settings.
    # Private presets are deliberately excluded because they are removed below.
    op.execute(
        """
        UPDATE conversations AS c
        SET model_preset_id = CASE
                WHEN EXISTS (
                    SELECT 1
                    FROM user_model_profiles AS selected_profile
                    WHERE selected_profile.user_id = c.user_id
                      AND selected_profile.task_type = 'main_chat'
                ) THEN (
                    SELECT ump.model_preset_id
                    FROM user_model_profiles AS ump
                    JOIN model_presets AS mp ON mp.id = ump.model_preset_id
                    WHERE ump.user_id = c.user_id
                      AND ump.task_type = 'main_chat'
                      AND mp.user_id IS NULL
                    LIMIT 1
                )
                ELSE (
                    SELECT amd.model_preset_id
                    FROM admin_model_task_defaults AS amd
                    JOIN model_presets AS mp ON mp.id = amd.model_preset_id
                    WHERE amd.task_type = 'main_chat'
                      AND mp.user_id IS NULL
                    LIMIT 1
                )
            END,
            temperature = ps.temperature,
            top_p = ps.top_p,
            max_tokens = COALESCE(ps.max_tokens, 65535),
            reasoning_effort = ps.reasoning_effort,
            thinking_mode = CASE
                WHEN COALESCE(ps.enable_thinking, FALSE) THEN 'enabled'
                ELSE 'disabled'
            END
        FROM ai_characters AS ac
        LEFT JOIN prompt_schemes AS ps ON ps.id = ac.chat_scheme_id
        WHERE c.character_id = ac.id
        """
    )
    op.execute(
        """
        UPDATE conversations
        SET model_configuration_invalidated_at = NOW()
        WHERE model_preset_id IS NULL
        """
    )
    op.create_foreign_key(
        "fk_conversations_model_preset_id",
        "conversations",
        "model_presets",
        ["model_preset_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_index(
        "ix_conversations_model_preset_id",
        "conversations",
        ["model_preset_id"],
    )
    op.create_check_constraint(
        "ck_conversations_generation_temperature",
        "conversations",
        "temperature IS NULL OR (temperature >= 0 AND temperature <= 2)",
    )
    op.create_check_constraint(
        "ck_conversations_generation_top_p",
        "conversations",
        "top_p IS NULL OR (top_p >= 0 AND top_p <= 1)",
    )
    op.create_check_constraint(
        "ck_conversations_generation_max_tokens",
        "conversations",
        "max_tokens > 0",
    )
    op.create_check_constraint(
        "ck_conversations_thinking_mode",
        "conversations",
        "thinking_mode IN ('auto', 'enabled', 'disabled')",
    )

    op.add_column("user_model_profiles", sa.Column("temperature", sa.Float(), nullable=True))
    op.add_column("user_model_profiles", sa.Column("top_p", sa.Float(), nullable=True))
    op.add_column(
        "user_model_profiles",
        sa.Column("max_tokens", sa.Integer(), nullable=False, server_default="65535"),
    )
    op.add_column(
        "user_model_profiles",
        sa.Column("reasoning_effort", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "user_model_profiles",
        sa.Column(
            "thinking_mode",
            sa.String(length=16),
            nullable=False,
            server_default="auto",
        ),
    )
    op.add_column(
        "user_model_profiles",
        sa.Column("selection_invalidated_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_constraint(
        "fk_user_model_profiles_model_preset_id",
        "user_model_profiles",
        type_="foreignkey",
    )
    op.alter_column("user_model_profiles", "model_preset_id", nullable=True)
    op.create_foreign_key(
        "fk_user_model_profiles_model_preset_id",
        "user_model_profiles",
        "model_presets",
        ["model_preset_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_user_model_profiles_generation_temperature",
        "user_model_profiles",
        "temperature IS NULL OR (temperature >= 0 AND temperature <= 2)",
    )
    op.create_check_constraint(
        "ck_user_model_profiles_generation_top_p",
        "user_model_profiles",
        "top_p IS NULL OR (top_p >= 0 AND top_p <= 1)",
    )
    op.create_check_constraint(
        "ck_user_model_profiles_generation_max_tokens",
        "user_model_profiles",
        "max_tokens > 0",
    )
    op.create_check_constraint(
        "ck_user_model_profiles_thinking_mode",
        "user_model_profiles",
        "thinking_mode IN ('auto', 'enabled', 'disabled')",
    )
    op.drop_constraint(
        "ck_user_model_profiles_task_type_current",
        "user_model_profiles",
        type_="check",
    )
    op.create_check_constraint(
        "ck_user_model_profiles_task_type_current",
        "user_model_profiles",
        "task_type IN ('main_chat', 'diary', 'moment', 'image_generation', 'vision')",
    )
    op.drop_constraint(
        "ck_admin_model_task_defaults_task_type_current",
        "admin_model_task_defaults",
        type_="check",
    )
    op.create_check_constraint(
        "ck_admin_model_task_defaults_task_type_current",
        "admin_model_task_defaults",
        "task_type IN ('main_chat', 'diary', 'moment', 'image_generation', 'vision')",
    )

    op.create_table(
        "model_configuration_migration_audit",
        sa.Column("revision", sa.String(length=64), primary_key=True),
        sa.Column("conversations_snapshotted", sa.Integer(), nullable=False),
        sa.Column("conversations_unconfigured", sa.Integer(), nullable=False),
        sa.Column("deleted_user_profiles", sa.Integer(), nullable=False),
        sa.Column("deleted_private_presets", sa.Integer(), nullable=False),
        sa.Column("deleted_credentials", sa.Integer(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.execute(
        """
        INSERT INTO model_configuration_migration_audit (
            revision,
            conversations_snapshotted,
            conversations_unconfigured,
            deleted_user_profiles,
            deleted_private_presets,
            deleted_credentials
        ) VALUES (
            '0040_decouple_models',
            (SELECT COUNT(*) FROM conversations WHERE model_preset_id IS NOT NULL),
            (SELECT COUNT(*) FROM conversations WHERE model_preset_id IS NULL),
            (
                SELECT COUNT(*) FROM user_model_profiles AS ump
                JOIN model_presets AS mp ON mp.id = ump.model_preset_id
                WHERE mp.user_id IS NOT NULL
            ),
            (SELECT COUNT(*) FROM model_presets WHERE user_id IS NOT NULL),
            (SELECT COUNT(*) FROM user_provider_credentials)
        )
        """
    )

    # Remove all ordinary-user model configuration before enforcing admin ownership.
    op.execute(
        """
        DELETE FROM user_model_profiles AS ump
        USING model_presets AS mp
        WHERE ump.model_preset_id = mp.id
          AND mp.user_id IS NOT NULL
        """
    )
    op.execute(
        "UPDATE prompt_templates SET model_preset_id = NULL "
        "WHERE model_preset_id IN (SELECT id FROM model_presets WHERE user_id IS NOT NULL)"
    )
    op.execute(
        "UPDATE prompt_schemes SET model_preset_id = NULL "
        "WHERE model_preset_id IN (SELECT id FROM model_presets WHERE user_id IS NOT NULL)"
    )
    op.execute("DELETE FROM model_presets WHERE user_id IS NOT NULL")
    op.execute("DELETE FROM user_provider_credentials")
    op.create_check_constraint(
        "ck_model_presets_admin_owned",
        "model_presets",
        "user_id IS NULL",
    )

    for table_name in ("prompt_templates", "prompt_schemes"):
        op.drop_column(table_name, "enable_thinking")
        op.drop_column(table_name, "reasoning_effort")
        op.drop_column(table_name, "max_tokens")
        op.drop_column(table_name, "top_p")
        op.drop_column(table_name, "temperature")
        op.drop_column(table_name, "model_preset_id")

    op.add_column(
        "system_settings",
        sa.Column(
            "model_catalog_sync_interval_hours",
            sa.Integer(),
            nullable=False,
            server_default="24",
        ),
    )
    op.create_check_constraint(
        "ck_system_settings_model_catalog_sync_interval",
        "system_settings",
        "model_catalog_sync_interval_hours >= 0",
    )

    op.create_table(
        "model_catalog_providers",
        sa.Column("provider_id", sa.String(length=100), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("api_url", sa.Text(), nullable=True),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("available", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "model_catalog_models",
        sa.Column("provider_id", sa.String(length=100), nullable=False),
        sa.Column("model_id", sa.String(length=200), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("family", sa.String(length=150), nullable=True),
        sa.Column("capabilities", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("modalities", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("context_window", sa.Integer(), nullable=True),
        sa.Column("max_output_tokens", sa.Integer(), nullable=True),
        sa.Column("pricing", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("raw", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("available", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["model_catalog_providers.provider_id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("provider_id", "model_id"),
    )
    op.create_index(
        "ix_model_catalog_models_available",
        "model_catalog_models",
        ["available"],
    )
    op.create_table(
        "model_catalog_sync_state",
        sa.Column("scope", sa.String(length=32), primary_key=True),
        sa.Column("source_url", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("source_hash", sa.String(length=64), nullable=True),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("provider_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("model_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('never', 'syncing', 'current', 'stale', 'failed')",
            name="ck_model_catalog_sync_state_status",
        ),
    )
    op.execute(
        """
        INSERT INTO model_catalog_sync_state (
            scope, source_url, status, provider_count, model_count
        ) VALUES (
            'global', 'https://models.dev/catalog.json', 'never', 0, 0
        )
        """
    )
    op.create_foreign_key(
        "fk_model_presets_catalog_identity",
        "model_presets",
        "model_catalog_models",
        ["catalog_provider_id", "catalog_model_id"],
        ["provider_id", "model_id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    raise RuntimeError(
        "0040_decouple_models is irreversible; removed user credentials, private "
        "model presets, and prompt generation settings cannot be reconstructed"
    )
