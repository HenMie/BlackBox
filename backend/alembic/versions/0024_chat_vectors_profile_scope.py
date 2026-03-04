"""Add user_profile_id to chat_memory_vectors and backfill from conversations.

Revision ID: 0024_chat_vectors_profile_scope
Revises: 0023_drop_character_persona
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0024_chat_vectors_profile_scope"
down_revision = "0023_drop_character_persona"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "chat_memory_vectors",
        sa.Column("user_profile_id", UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_cmv_user_profile_id",
        "chat_memory_vectors",
        "user_profiles",
        ["user_profile_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index(
        "idx_cmv_user_char_profile",
        "chat_memory_vectors",
        ["user_id", "character_id", "user_profile_id"],
        unique=False,
    )

    op.execute(
        """
        WITH source_conv AS (
            SELECT
                cmv.id AS vector_id,
                c.user_profile_id AS profile_id,
                ROW_NUMBER() OVER (
                    PARTITION BY cmv.id
                    ORDER BY m.created_at DESC
                ) AS rn
            FROM chat_memory_vectors AS cmv
            JOIN LATERAL (
                SELECT value AS message_id
                FROM jsonb_array_elements_text(
                    CASE
                        WHEN jsonb_typeof(cmv.source_message_ids) = 'array'
                            THEN cmv.source_message_ids
                        ELSE '[]'::jsonb
                    END
                )
            ) AS mids ON TRUE
            JOIN messages AS m ON m.id::text = mids.message_id
            JOIN conversations AS c ON c.id = m.conversation_id
            WHERE cmv.source_type = 'chat'
              AND cmv.user_profile_id IS NULL
        )
        UPDATE chat_memory_vectors AS cmv
        SET user_profile_id = source_conv.profile_id
        FROM source_conv
        WHERE cmv.id = source_conv.vector_id
          AND source_conv.rn = 1
          AND source_conv.profile_id IS NOT NULL
        """
    )


def downgrade() -> None:
    op.drop_index("idx_cmv_user_char_profile", table_name="chat_memory_vectors")
    op.drop_constraint("fk_cmv_user_profile_id", "chat_memory_vectors", type_="foreignkey")
    op.drop_column("chat_memory_vectors", "user_profile_id")
