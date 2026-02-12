"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-02-12
"""

from typing import Sequence, Union

from alembic import op
import pgvector.sqlalchemy.vector
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Phase 0: extensions ─────────────────────────────────────
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # ── Phase 1: base tables (no circular deps) ──────────────────

    op.create_table(
        "users",
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=True),
        sa.Column("timezone", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "model_presets",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("base_url", sa.Text(), nullable=True),
        sa.Column("encrypted_key", sa.Text(), nullable=False),
        sa.Column("key_hint", sa.String(length=20), nullable=True),
        sa.Column("model_name", sa.String(length=100), nullable=False),
        sa.Column("preset_type", sa.String(length=30), server_default="text", nullable=False),
        sa.Column("is_valid", sa.Boolean(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_model_presets_user_id"), "model_presets", ["user_id"], unique=False)

    # ai_characters: create WITHOUT circular FK to prompt_templates / prompt_schemes
    op.create_table(
        "ai_characters",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("avatar_url", sa.String(length=500), nullable=True),
        sa.Column("persona", sa.Text(), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("embedding_model", sa.String(length=100), nullable=True),
        sa.Column("embedding_dim", sa.Integer(), nullable=False),
        sa.Column("memory_recall_enabled", sa.Boolean(), nullable=False),
        sa.Column("memory_write_enabled", sa.Boolean(), nullable=False),
        sa.Column("memory_recall_visible_in_chat", sa.Boolean(), nullable=False),
        sa.Column("memory_write_visible_in_chat", sa.Boolean(), nullable=False),
        sa.Column("prompt_template_id", sa.UUID(), nullable=True),
        sa.Column("diary_template_id", sa.UUID(), nullable=True),
        sa.Column("moment_template_id", sa.UUID(), nullable=True),
        sa.Column("chat_scheme_id", sa.UUID(), nullable=True),
        sa.Column("diary_scheme_id", sa.UUID(), nullable=True),
        sa.Column("moment_scheme_id", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_characters_user_id"), "ai_characters", ["user_id"], unique=False)
    op.create_index(op.f("ix_ai_characters_prompt_template_id"), "ai_characters", ["prompt_template_id"], unique=False)
    op.create_index(op.f("ix_ai_characters_diary_template_id"), "ai_characters", ["diary_template_id"], unique=False)
    op.create_index(op.f("ix_ai_characters_moment_template_id"), "ai_characters", ["moment_template_id"], unique=False)
    op.create_index(op.f("ix_ai_characters_chat_scheme_id"), "ai_characters", ["chat_scheme_id"], unique=False)
    op.create_index(op.f("ix_ai_characters_diary_scheme_id"), "ai_characters", ["diary_scheme_id"], unique=False)
    op.create_index(op.f("ix_ai_characters_moment_scheme_id"), "ai_characters", ["moment_scheme_id"], unique=False)

    op.create_table(
        "prompt_templates",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("scope", sa.String(length=20), nullable=False),
        sa.Column("model_preset_id", sa.UUID(), nullable=True),
        sa.Column("temperature", sa.Float(), nullable=False),
        sa.Column("top_p", sa.Float(), nullable=False),
        sa.Column("max_tokens", sa.Integer(), nullable=False),
        sa.Column("reasoning_effort", sa.String(length=20), nullable=True),
        sa.Column("enable_thinking", sa.Boolean(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["model_preset_id"], ["model_presets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_prompt_templates_character_id"), "prompt_templates", ["character_id"], unique=False)
    op.create_index(op.f("ix_prompt_templates_model_preset_id"), "prompt_templates", ["model_preset_id"], unique=False)
    op.create_index(op.f("ix_prompt_templates_user_id"), "prompt_templates", ["user_id"], unique=False)

    op.create_table(
        "prompt_schemes",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("scope", sa.String(length=20), nullable=False),
        sa.Column("template_id", sa.UUID(), nullable=True),
        sa.Column("model_preset_id", sa.UUID(), nullable=True),
        sa.Column("temperature", sa.Float(), nullable=False),
        sa.Column("top_p", sa.Float(), nullable=False),
        sa.Column("max_tokens", sa.Integer(), nullable=False),
        sa.Column("reasoning_effort", sa.String(length=20), nullable=True),
        sa.Column("enable_thinking", sa.Boolean(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["model_preset_id"], ["model_presets.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["template_id"], ["prompt_templates.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_prompt_schemes_model_preset_id"), "prompt_schemes", ["model_preset_id"], unique=False)
    op.create_index(op.f("ix_prompt_schemes_template_id"), "prompt_schemes", ["template_id"], unique=False)
    op.create_index(op.f("ix_prompt_schemes_user_id"), "prompt_schemes", ["user_id"], unique=False)

    # Phase 1b: add deferred circular FK on ai_characters
    op.create_foreign_key("fk_ai_char_prompt_tpl", "ai_characters", "prompt_templates", ["prompt_template_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_ai_char_diary_tpl", "ai_characters", "prompt_templates", ["diary_template_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_ai_char_moment_tpl", "ai_characters", "prompt_templates", ["moment_template_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_ai_char_chat_scheme", "ai_characters", "prompt_schemes", ["chat_scheme_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_ai_char_diary_scheme", "ai_characters", "prompt_schemes", ["diary_scheme_id"], ["id"], ondelete="SET NULL")
    op.create_foreign_key("fk_ai_char_moment_scheme", "ai_characters", "prompt_schemes", ["moment_scheme_id"], ["id"], ondelete="SET NULL")

    # ── Phase 2: prompt blocks ────────────────────────────────────

    op.create_table(
        "prompt_blocks",
        sa.Column("template_id", sa.UUID(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("order_no", sa.Integer(), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["template_id"], ["prompt_templates.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_prompt_blocks_template_id"), "prompt_blocks", ["template_id"], unique=False)

    # ── Phase 3: memory tables ────────────────────────────────────

    op.create_table(
        "memory_world_anchor",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("recent_life_track", sa.Text(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "character_id", name="uq_world_anchor_user_char"),
    )
    op.create_index(op.f("ix_memory_world_anchor_character_id"), "memory_world_anchor", ["character_id"], unique=False)
    op.create_index(op.f("ix_memory_world_anchor_user_id"), "memory_world_anchor", ["user_id"], unique=False)

    op.create_table(
        "memory_mental_state",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "character_id", name="uq_mental_state_user_char"),
    )
    op.create_index(op.f("ix_memory_mental_state_character_id"), "memory_mental_state", ["character_id"], unique=False)
    op.create_index(op.f("ix_memory_mental_state_user_id"), "memory_mental_state", ["user_id"], unique=False)

    op.create_table(
        "memory_characters",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("relationship", sa.String(length=100), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("recent_dynamics", sa.Text(), nullable=True),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_memory_characters_character_id"), "memory_characters", ["character_id"], unique=False)
    op.create_index(op.f("ix_memory_characters_user_id"), "memory_characters", ["user_id"], unique=False)

    op.create_table(
        "memory_tasks",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_memory_tasks_character_id"), "memory_tasks", ["character_id"], unique=False)
    op.create_index(op.f("ix_memory_tasks_user_id"), "memory_tasks", ["user_id"], unique=False)

    op.create_table(
        "memory_chat_summaries",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("source_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_memory_chat_summaries_character_id"), "memory_chat_summaries", ["character_id"], unique=False)
    op.create_index(op.f("ix_memory_chat_summaries_user_id"), "memory_chat_summaries", ["user_id"], unique=False)

    op.create_table(
        "memory_events",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("event_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_memory_events_character_id"), "memory_events", ["character_id"], unique=False)
    op.create_index(op.f("ix_memory_events_user_id"), "memory_events", ["user_id"], unique=False)

    op.create_table(
        "memory_visibility_config",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("table_name", sa.String(length=50), nullable=False),
        sa.Column("visible", sa.Boolean(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("trigger_mode", sa.String(length=20), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "character_id", "table_name", name="uq_visibility_user_char_table"),
    )
    op.create_index(op.f("ix_memory_visibility_config_character_id"), "memory_visibility_config", ["character_id"], unique=False)
    op.create_index(op.f("ix_memory_visibility_config_user_id"), "memory_visibility_config", ["user_id"], unique=False)

    op.create_table(
        "memory_audit_log",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("table_name", sa.String(length=50), nullable=False),
        sa.Column("record_id", sa.UUID(), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("change_patch", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_memory_audit_log_character_id"), "memory_audit_log", ["character_id"], unique=False)
    op.create_index(op.f("ix_memory_audit_log_user_id"), "memory_audit_log", ["user_id"], unique=False)

    # ── Phase 4: media & stickers ─────────────────────────────────

    op.create_table(
        "media_assets",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("storage_path", sa.String(length=500), nullable=False),
        sa.Column("mime_type", sa.String(length=100), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("width", sa.Integer(), nullable=True),
        sa.Column("height", sa.Integer(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_media_assets_user_id"), "media_assets", ["user_id"], unique=False)

    op.create_table(
        "sticker_packs",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("cover_url", sa.String(length=500), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sticker_packs_user_id"), "sticker_packs", ["user_id"], unique=False)

    op.create_table(
        "stickers",
        sa.Column("pack_id", sa.UUID(), nullable=False),
        sa.Column("media_asset_id", sa.UUID(), nullable=False),
        sa.Column("label", sa.String(length=100), nullable=False),
        sa.Column("trigger_keywords", sa.String(length=500), nullable=True),
        sa.Column("emotion_tags", sa.String(length=500), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["media_asset_id"], ["media_assets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pack_id"], ["sticker_packs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_stickers_pack_id"), "stickers", ["pack_id"], unique=False)

    # ── Phase 5: conversations & messages ─────────────────────────

    op.create_table(
        "conversations",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_conversations_character_id"), "conversations", ["character_id"], unique=False)
    op.create_index(op.f("ix_conversations_user_id"), "conversations", ["user_id"], unique=False)

    op.create_table(
        "messages",
        sa.Column("conversation_id", sa.UUID(), nullable=False),
        sa.Column("parent_id", sa.UUID(), nullable=True),
        sa.Column("regen_group_id", sa.UUID(), nullable=True),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False),
        sa.Column("metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["parent_id"], ["messages.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_messages_conversation_id"), "messages", ["conversation_id"], unique=False)
    op.create_index(op.f("ix_messages_parent_id"), "messages", ["parent_id"], unique=False)
    op.create_index(op.f("ix_messages_regen_group_id"), "messages", ["regen_group_id"], unique=False)

    op.create_table(
        "message_media",
        sa.Column("message_id", sa.UUID(), nullable=False),
        sa.Column("media_asset_id", sa.UUID(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["media_asset_id"], ["media_assets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_message_media_message_id"), "message_media", ["message_id"], unique=False)

    # ── Phase 6: social ───────────────────────────────────────────

    op.create_table(
        "ai_diary_entries",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("entry_date", sa.Date(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("scope", sa.String(length=20), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "character_id", "entry_date", name="uq_diary_user_char_date"),
    )
    op.create_index(op.f("ix_ai_diary_entries_character_id"), "ai_diary_entries", ["character_id"], unique=False)
    op.create_index(op.f("ix_ai_diary_entries_user_id"), "ai_diary_entries", ["user_id"], unique=False)

    op.create_table(
        "ai_moments",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("trigger_type", sa.String(length=20), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_moments_character_id"), "ai_moments", ["character_id"], unique=False)
    op.create_index(op.f("ix_ai_moments_user_id"), "ai_moments", ["user_id"], unique=False)

    op.create_table(
        "ai_moment_media",
        sa.Column("moment_id", sa.UUID(), nullable=False),
        sa.Column("media_asset_id", sa.UUID(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["media_asset_id"], ["media_assets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["moment_id"], ["ai_moments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_moment_media_moment_id"), "ai_moment_media", ["moment_id"], unique=False)

    op.create_table(
        "ai_moment_interactions",
        sa.Column("moment_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("interaction_type", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("actor_type", sa.String(length=10), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["moment_id"], ["ai_moments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_ai_moment_interactions_moment_id"), "ai_moment_interactions", ["moment_id"], unique=False)

    # ── Phase 7: providers & config ───────────────────────────────

    op.create_table(
        "user_provider_credentials",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("encrypted_key", sa.Text(), nullable=False),
        sa.Column("key_hint", sa.String(length=20), nullable=True),
        sa.Column("is_valid", sa.Boolean(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_user_provider_credentials_user_id"), "user_provider_credentials", ["user_id"], unique=False)

    op.create_table(
        "user_model_profiles",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("task_type", sa.String(length=30), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_user_model_profiles_user_id"), "user_model_profiles", ["user_id"], unique=False)

    op.create_table(
        "external_data_sources",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("config", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_external_data_sources_user_id"), "external_data_sources", ["user_id"], unique=False)

    # ── Phase 8: token usage & jobs ───────────────────────────────

    op.create_table(
        "token_usage_ledger",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("conversation_id", sa.UUID(), nullable=True),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("model", sa.String(length=100), nullable=False),
        sa.Column("task_type", sa.String(length=30), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), nullable=False),
        sa.Column("total_tokens", sa.Integer(), nullable=False),
        sa.Column("estimated_cost", sa.Float(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_token_usage_ledger_user_id"), "token_usage_ledger", ["user_id"], unique=False)

    op.create_table(
        "token_usage_daily",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column("task_type", sa.String(length=30), nullable=False),
        sa.Column("total_prompt_tokens", sa.BigInteger(), nullable=False),
        sa.Column("total_completion_tokens", sa.BigInteger(), nullable=False),
        sa.Column("total_tokens", sa.BigInteger(), nullable=False),
        sa.Column("total_cost", sa.Float(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_token_usage_daily_usage_date"), "token_usage_daily", ["usage_date"], unique=False)
    op.create_index(op.f("ix_token_usage_daily_user_id"), "token_usage_daily", ["user_id"], unique=False)

    op.create_table(
        "async_jobs",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("job_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("result", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.String(length=500), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_async_jobs_user_id"), "async_jobs", ["user_id"], unique=False)

    # ── Phase 9: vectors ──────────────────────────────────────────

    op.create_table(
        "chat_memory_vectors",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", pgvector.sqlalchemy.vector.VECTOR(), nullable=False),
        sa.Column("source_type", sa.String(length=30), nullable=False),
        sa.Column("importance", sa.Float(), nullable=False),
        sa.Column("chunk_metadata", sa.Text(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_cmv_user_char", "chat_memory_vectors", ["user_id", "character_id"], unique=False)

    # ── Phase 10: table fill schemes ──────────────────────────────

    op.create_table(
        "table_fill_schemes",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("prompt_text", sa.Text(), nullable=False),
        sa.Column("temperature", sa.Float(), nullable=False),
        sa.Column("is_default", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_table_fill_schemes_user_id"), "table_fill_schemes", ["user_id"], unique=False)

    op.create_table(
        "table_fill_scheme_blocks",
        sa.Column("scheme_id", sa.UUID(), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=100), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("order_no", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["scheme_id"], ["table_fill_schemes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_table_fill_scheme_blocks_scheme_id"), "table_fill_scheme_blocks", ["scheme_id"], unique=False)

    # ── Phase 11: calendar ────────────────────────────────────────

    op.create_table(
        "calendar_festival_preferences",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("character_id", sa.UUID(), nullable=False),
        sa.Column("festival_code", sa.String(length=50), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("title_override", sa.String(length=200), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["character_id"], ["ai_characters.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "character_id", "festival_code", name="uq_calendar_festival_user_char_code"),
    )
    op.create_index(op.f("ix_calendar_festival_preferences_character_id"), "calendar_festival_preferences", ["character_id"], unique=False)
    op.create_index(op.f("ix_calendar_festival_preferences_user_id"), "calendar_festival_preferences", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_table("calendar_festival_preferences")
    op.drop_table("table_fill_scheme_blocks")
    op.drop_table("table_fill_schemes")
    op.drop_table("chat_memory_vectors")
    op.drop_table("async_jobs")
    op.drop_table("token_usage_daily")
    op.drop_table("token_usage_ledger")
    op.drop_table("external_data_sources")
    op.drop_table("user_model_profiles")
    op.drop_table("user_provider_credentials")
    op.drop_table("ai_moment_interactions")
    op.drop_table("ai_moment_media")
    op.drop_table("ai_moments")
    op.drop_table("ai_diary_entries")
    op.drop_table("message_media")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("stickers")
    op.drop_table("sticker_packs")
    op.drop_table("media_assets")
    op.drop_table("memory_audit_log")
    op.drop_table("memory_visibility_config")
    op.drop_table("memory_events")
    op.drop_table("memory_chat_summaries")
    op.drop_table("memory_tasks")
    op.drop_table("memory_characters")
    op.drop_table("memory_mental_state")
    op.drop_table("memory_world_anchor")
    op.drop_table("prompt_blocks")
    # drop circular FK before dropping tables
    op.drop_constraint("fk_ai_char_prompt_tpl", "ai_characters", type_="foreignkey")
    op.drop_constraint("fk_ai_char_diary_tpl", "ai_characters", type_="foreignkey")
    op.drop_constraint("fk_ai_char_moment_tpl", "ai_characters", type_="foreignkey")
    op.drop_constraint("fk_ai_char_chat_scheme", "ai_characters", type_="foreignkey")
    op.drop_constraint("fk_ai_char_diary_scheme", "ai_characters", type_="foreignkey")
    op.drop_constraint("fk_ai_char_moment_scheme", "ai_characters", type_="foreignkey")
    op.drop_table("prompt_schemes")
    op.drop_table("prompt_templates")
    op.drop_table("ai_characters")
    op.drop_table("model_presets")
    op.drop_table("users")
