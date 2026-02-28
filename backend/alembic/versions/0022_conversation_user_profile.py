"""Add user_profile_id to conversations, drop ai_characters.user_profile_id

Revision ID: 0022_conversation_user_profile
Revises: 0021_error_logs
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import UUID

revision = "0022_conversation_user_profile"
down_revision = "0021_error_logs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Step 1: Add user_profile_id to conversations
    op.add_column(
        "conversations",
        sa.Column(
            "user_profile_id",
            UUID(as_uuid=True),
            sa.ForeignKey("user_profiles.id", ondelete="RESTRICT"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_conversations_user_profile_id",
        "conversations",
        ["user_profile_id"],
    )

    # Step 2: Copy existing character-level bindings to all conversations under that character
    op.execute(
        """
        UPDATE conversations SET user_profile_id = (
            SELECT user_profile_id FROM ai_characters
            WHERE ai_characters.id = conversations.character_id
              AND ai_characters.user_profile_id IS NOT NULL
        )
        """
    )

    # Step 3: Fill remaining NULLs from user's default profile
    op.execute(
        """
        UPDATE conversations AS c
        SET user_profile_id = up.id
        FROM user_profiles AS up
        WHERE c.user_profile_id IS NULL
          AND up.user_id = c.user_id
          AND up.is_default = TRUE
        """
    )

    # Step 4: Fill remaining NULLs from user's first profile by created_at
    op.execute(
        """
        UPDATE conversations AS c
        SET user_profile_id = picked.id
        FROM (
          SELECT DISTINCT ON (user_id) user_id, id
          FROM user_profiles
          ORDER BY user_id, created_at ASC
        ) AS picked
        WHERE c.user_profile_id IS NULL
          AND picked.user_id = c.user_id
        """
    )

    # Step 5: Enforce NOT NULL at DB level
    op.alter_column("conversations", "user_profile_id", nullable=False)

    # Step 6: Drop user_profile_id from ai_characters (no longer needed)
    op.drop_constraint(
        op.f("ai_characters_user_profile_id_fkey"),
        "ai_characters",
        type_="foreignkey",
    )
    op.drop_index(
        op.f("ix_ai_characters_user_profile_id"),
        table_name="ai_characters",
    )
    op.drop_column("ai_characters", "user_profile_id")


def downgrade() -> None:
    # Reverse step 6: Re-add user_profile_id to ai_characters
    op.add_column(
        "ai_characters",
        sa.Column(
            "user_profile_id",
            UUID(as_uuid=True),
            sa.ForeignKey("user_profiles.id", ondelete="RESTRICT"),
            nullable=True,
        ),
    )
    op.create_index(
        "ix_ai_characters_user_profile_id",
        "ai_characters",
        ["user_profile_id"],
    )

    # Copy conversation-level bindings back to character-level binding.
    # If a character has multiple conversation profiles, keep the latest one.
    op.execute(
        """
        WITH latest_conv_profile AS (
          SELECT DISTINCT ON (character_id) character_id, user_profile_id
          FROM conversations
          WHERE user_profile_id IS NOT NULL
          ORDER BY character_id, updated_at DESC
        )
        UPDATE ai_characters AS c
        SET user_profile_id = l.user_profile_id
        FROM latest_conv_profile AS l
        WHERE c.id = l.character_id
        """
    )

    # Reverse step 5/1: drop NOT NULL column and index from conversations
    op.drop_index("ix_conversations_user_profile_id", table_name="conversations")
    op.drop_column("conversations", "user_profile_id")
