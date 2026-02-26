"""Drop importance column from chat_memory_vectors

Revision ID: 0020
Revises: 0019
"""

from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("chat_memory_vectors", "importance")


def downgrade() -> None:
    import sqlalchemy as sa
    op.add_column("chat_memory_vectors", sa.Column("importance", sa.Float(), nullable=False, server_default="0.5"))
