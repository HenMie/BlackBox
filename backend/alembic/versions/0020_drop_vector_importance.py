"""Drop importance column from chat_memory_vectors

Revision ID: 0020_drop_vector_importance
Revises: 0019_autofill_default_true
"""

from alembic import op

revision = "0020_drop_vector_importance"
down_revision = "0019_autofill_default_true"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("chat_memory_vectors", "importance")


def downgrade() -> None:
    import sqlalchemy as sa
    op.add_column("chat_memory_vectors", sa.Column("importance", sa.Float(), nullable=False, server_default="0.5"))
