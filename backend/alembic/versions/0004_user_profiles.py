"""add user_profiles table, user.username, and ai_characters.user_profile_id

Revision ID: 0004_user_profiles
Revises: 0003_char_diary_moment_scheme
Create Date: 2026-02-14
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

revision: str = "0004_user_profiles"
down_revision: Union[str, None] = "0003_char_diary_moment_scheme"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. users table: add username column (NOT NULL with server_default for existing rows)
    op.add_column(
        "users",
        sa.Column("username", sa.String(100), nullable=False, server_default="用户"),
    )

    # 2. Create user_profiles table
    op.create_table(
        "user_profiles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("name", sa.String(50), nullable=False),
        sa.Column("username", sa.String(100), nullable=False),
        sa.Column("avatar_url", sa.String(500), nullable=True),
        sa.Column("persona", sa.Text(), nullable=True),
        sa.Column("signature", sa.String(500), nullable=True),
        sa.Column("birthday", sa.Date(), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # 3. Partial unique index: at most one default profile per user
    op.create_index(
        "uq_user_profiles_default",
        "user_profiles",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("is_default = true"),
    )

    # 4. ai_characters: add user_profile_id FK
    op.add_column(
        "ai_characters",
        sa.Column(
            "user_profile_id",
            UUID(as_uuid=True),
            sa.ForeignKey("user_profiles.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_ai_characters_user_profile_id", "ai_characters", ["user_profile_id"])

    # 5. Data migration: create default UserProfile for every existing user
    conn = op.get_bind()
    users = conn.execute(sa.text("SELECT id, username FROM users"))
    for row in users:
        conn.execute(
            sa.text(
                "INSERT INTO user_profiles (id, user_id, name, username, is_default, created_at, updated_at) "
                "VALUES (gen_random_uuid(), :uid, '默认人设', :uname, true, now(), now())"
            ),
            {"uid": row.id, "uname": row.username},
        )

    # 6. Data migration: update existing prompt blocks that reference {{user.nickname}}
    conn.execute(
        sa.text(
            "UPDATE prompt_blocks SET content = REPLACE(content, '{{user.nickname}}', '{{user.username}}') "
            "WHERE content LIKE '%{{user.nickname}}%'"
        )
    )

    # 7. Remove server_default on users.username (new registrations provide it explicitly)
    op.alter_column("users", "username", server_default=None)


def downgrade() -> None:
    # Restore server_default before dropping
    op.alter_column("users", "username", server_default="用户")

    # Revert prompt blocks
    op.get_bind().execute(
        sa.text(
            "UPDATE prompt_blocks SET content = REPLACE(content, '{{user.username}}', '{{user.nickname}}') "
            "WHERE content LIKE '%{{user.username}}%'"
        )
    )

    # Drop user_profile_id from ai_characters
    op.drop_index("ix_ai_characters_user_profile_id", table_name="ai_characters")
    op.drop_column("ai_characters", "user_profile_id")

    # Drop user_profiles table (cascade removes index)
    op.drop_index("uq_user_profiles_default", table_name="user_profiles")
    op.drop_table("user_profiles")

    # Drop username from users
    op.drop_column("users", "username")
