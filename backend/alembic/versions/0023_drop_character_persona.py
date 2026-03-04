"""Drop deprecated ai_characters.persona column

Revision ID: 0023_drop_character_persona
Revises: 0022_conversation_user_profile
"""

import sqlalchemy as sa
from alembic import op

revision = "0023_drop_character_persona"
down_revision = "0022_conversation_user_profile"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("ai_characters", "persona")


def downgrade() -> None:
    op.add_column(
        "ai_characters",
        sa.Column("persona", sa.Text(), nullable=True),
    )
