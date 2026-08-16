"""Replace legacy messages with structured chat messages.

Revision ID: 0036_structured_chat_messages
Revises: 0035_memory_audit_indexes

This migration is intentionally irreversible. Production rollback requires the
database snapshot created before the maintenance-window cutover.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0036_structured_chat_messages"
down_revision = "0035_memory_audit_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "chat_messages",
        sa.Column("conversation_id", sa.UUID(), nullable=False),
        sa.Column("parent_id", sa.UUID(), nullable=True),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column(
            "parts",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="complete",
        ),
        sa.Column(
            "format_version",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "jsonb_typeof(parts) = 'array'",
            name="ck_chat_messages_parts_array",
        ),
        sa.CheckConstraint(
            "role IN ('user', 'assistant', 'system')",
            name="ck_chat_messages_role",
        ),
        sa.CheckConstraint(
            "status IN ('complete', 'running', 'cancelled', 'error', 'incomplete')",
            name="ck_chat_messages_status",
        ),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["conversations.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"], ["chat_messages.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_chat_messages_conversation_id"),
        "chat_messages",
        ["conversation_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_chat_messages_parent_id"),
        "chat_messages",
        ["parent_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_chat_messages_deleted_at"),
        "chat_messages",
        ["deleted_at"],
        unique=False,
    )

    op.execute(
        """
        INSERT INTO chat_messages (
            id,
            conversation_id,
            parent_id,
            role,
            parts,
            metadata,
            status,
            format_version,
            deleted_at,
            created_at,
            updated_at
        )
        SELECT
            m.id,
            m.conversation_id,
            m.parent_id,
            m.role,
            (
                CASE
                    WHEN NULLIF(m.thinking, '') IS NOT NULL
                    THEN jsonb_build_array(jsonb_build_object(
                        'type', 'reasoning',
                        'text', m.thinking
                    ))
                    ELSE '[]'::jsonb
                END
                || CASE
                    WHEN NULLIF(m.content, '') IS NOT NULL
                    THEN jsonb_build_array(jsonb_build_object(
                        'type', 'text',
                        'text', m.content
                    ))
                    ELSE '[]'::jsonb
                END
                || CASE
                    WHEN m.metadata ? 'sticker_id'
                    THEN jsonb_build_array(jsonb_strip_nulls(jsonb_build_object(
                        'type', 'data-sticker',
                        'data', jsonb_build_object(
                            'sticker_id', m.metadata->>'sticker_id',
                            'tags', m.metadata->>'sticker_tags',
                            'media_asset_id', sticker_media.media_asset_id::text
                        )
                    )))
                    ELSE COALESCE(media_parts.parts, '[]'::jsonb)
                END
            ),
            COALESCE(m.metadata, '{}'::jsonb)
                || jsonb_strip_nulls(jsonb_build_object(
                    'legacy_regen_group_id', m.regen_group_id::text,
                    'migration_was_active', m.is_active
                )),
            CASE
                WHEN m.metadata->>'_stream_lifecycle' = 'cancelled_partial'
                THEN 'cancelled'
                ELSE 'complete'
            END,
            1,
            CASE WHEN m.is_deleted THEN now() ELSE NULL END,
            m.created_at,
            m.created_at
        FROM messages AS m
        LEFT JOIN LATERAL (
            SELECT mm.media_asset_id
            FROM message_media AS mm
            WHERE mm.message_id = m.id
            ORDER BY mm.display_order, mm.id
            LIMIT 1
        ) AS sticker_media ON TRUE
        LEFT JOIN LATERAL (
            SELECT jsonb_agg(
                jsonb_strip_nulls(jsonb_build_object(
                    'type', CASE
                        WHEN ma.mime_type LIKE 'image/%' THEN 'image'
                        ELSE 'file'
                    END,
                    CASE
                        WHEN ma.mime_type LIKE 'image/%' THEN 'image'
                        ELSE 'data'
                    END,
                    '/api/v1/media/' || ma.id::text,
                    'filename', ma.filename,
                    'mime_type', ma.mime_type,
                    'provider_metadata', jsonb_build_object(
                        'blackbox', jsonb_build_object(
                            'media_asset_id', ma.id::text
                        )
                    )
                ))
                ORDER BY mm.display_order, mm.id
            ) AS parts
            FROM message_media AS mm
            JOIN media_assets AS ma ON ma.id = mm.media_asset_id
            WHERE mm.message_id = m.id
              AND NOT (COALESCE(m.metadata, '{}'::jsonb) ? 'sticker_id')
        ) AS media_parts ON TRUE
        """
    )

    op.create_table(
        "chat_message_assets",
        sa.Column("message_id", sa.UUID(), nullable=False),
        sa.Column("media_asset_id", sa.UUID(), nullable=False),
        sa.Column("part_index", sa.Integer(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["media_asset_id"], ["media_assets.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["message_id"], ["chat_messages.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "message_id",
            "media_asset_id",
            "display_order",
            name="uq_chat_message_assets_order",
        ),
    )
    op.create_index(
        op.f("ix_chat_message_assets_message_id"),
        "chat_message_assets",
        ["message_id"],
        unique=False,
    )
    op.execute(
        """
        INSERT INTO chat_message_assets (
            id,
            message_id,
            media_asset_id,
            part_index,
            display_order,
            created_at
        )
        SELECT
            mm.id,
            mm.message_id,
            mm.media_asset_id,
            (
                CASE WHEN NULLIF(m.thinking, '') IS NOT NULL THEN 1 ELSE 0 END
                + CASE WHEN NULLIF(m.content, '') IS NOT NULL THEN 1 ELSE 0 END
                + CASE
                    WHEN COALESCE(m.metadata, '{}'::jsonb) ? 'sticker_id' THEN 0
                    ELSE row_number() OVER (
                        PARTITION BY mm.message_id
                        ORDER BY mm.display_order, mm.id
                    ) - 1
                END
            )::integer,
            mm.display_order,
            mm.created_at
        FROM message_media AS mm
        JOIN messages AS m ON m.id = mm.message_id
        """
    )

    op.add_column(
        "conversations",
        sa.Column("active_message_id", sa.UUID(), nullable=True),
    )
    op.create_index(
        op.f("ix_conversations_active_message_id"),
        "conversations",
        ["active_message_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_conversations_active_message_id_chat_messages",
        "conversations",
        "chat_messages",
        ["active_message_id"],
        ["id"],
        ondelete="SET NULL",
        use_alter=True,
    )
    op.execute(
        """
        UPDATE conversations AS c
        SET active_message_id = (
            SELECT m.id
            FROM messages AS m
            WHERE m.conversation_id = c.id
              AND m.is_active = true
              AND m.is_deleted = false
              AND NOT EXISTS (
                  SELECT 1
                  FROM messages AS child
                  WHERE child.parent_id = m.id
                    AND child.conversation_id = c.id
                    AND child.is_active = true
                    AND child.is_deleted = false
              )
            ORDER BY m.created_at DESC, m.id DESC
            LIMIT 1
        )
        """
    )

    op.execute(
        """
        DO $$
        DECLARE
            old_message_count bigint;
            new_message_count bigint;
            old_asset_count bigint;
            new_asset_count bigint;
        BEGIN
            SELECT count(*) INTO old_message_count FROM messages;
            SELECT count(*) INTO new_message_count FROM chat_messages;
            SELECT count(*) INTO old_asset_count FROM message_media;
            SELECT count(*) INTO new_asset_count FROM chat_message_assets;

            IF old_message_count <> new_message_count THEN
                RAISE EXCEPTION 'chat message migration count mismatch: % <> %',
                    old_message_count, new_message_count;
            END IF;
            IF old_asset_count <> new_asset_count THEN
                RAISE EXCEPTION 'chat message asset migration count mismatch: % <> %',
                    old_asset_count, new_asset_count;
            END IF;
            IF EXISTS (
                SELECT 1
                FROM chat_messages AS child
                LEFT JOIN chat_messages AS parent ON parent.id = child.parent_id
                WHERE child.parent_id IS NOT NULL AND parent.id IS NULL
            ) THEN
                RAISE EXCEPTION 'chat message migration produced orphan parents';
            END IF;
            IF EXISTS (
                SELECT 1
                FROM conversations AS c
                JOIN chat_messages AS m ON m.id = c.active_message_id
                WHERE m.conversation_id <> c.id
            ) THEN
                RAISE EXCEPTION 'conversation active_message_id crossed conversation boundary';
            END IF;
        END $$;
        """
    )

    op.drop_table("message_media")
    op.drop_table("messages")


def downgrade() -> None:
    raise RuntimeError(
        "0036_structured_chat_messages is irreversible; restore the pre-cutover database snapshot"
    )
