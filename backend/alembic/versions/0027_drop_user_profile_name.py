"""Remove user_profiles.name and use username as the only title.

Revision ID: 0027_drop_user_profile_name
Revises: 0026_token_usage_pricing
"""

import sqlalchemy as sa
from alembic import op

revision = "0027_drop_user_profile_name"
down_revision = "0026_token_usage_pricing"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            UPDATE user_profiles
            SET username = name
            WHERE username IS NULL OR btrim(username) = ''
            """
        )
    )
    op.drop_column("user_profiles", "name")


def downgrade() -> None:
    op.add_column(
        "user_profiles",
        sa.Column("name", sa.String(length=50), nullable=True),
    )
    op.execute(
        sa.text(
            """
            UPDATE user_profiles
            SET name = left(username, 50)
            WHERE name IS NULL OR btrim(name) = ''
            """
        )
    )
    op.alter_column("user_profiles", "name", nullable=False)
