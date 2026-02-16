"""Add source_message_ids to memory tables for deletion cascade.

Revision ID: 0009_add_source_message_ids
Revises: 0008_memory_generic
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0009_add_source_message_ids"
down_revision = "0008_memory_generic"
branch_labels = None
depends_on = None

# Tables that need source_message_ids + GIN index
_MEMORY_TABLES_WITH_INDEX = [
    "chat_memory_vectors",
    "memory_characters",
    "memory_tasks",
    "memory_chat_summaries",
    "memory_events",
    "memory_generic",
]

# Audit log gets the column but no GIN index (not queried for cleanup)
_AUDIT_TABLE = "memory_audit_log"


def upgrade() -> None:
    # Add source_message_ids column to all 7 tables
    for table in _MEMORY_TABLES_WITH_INDEX + [_AUDIT_TABLE]:
        op.add_column(table, sa.Column("source_message_ids", JSONB, nullable=True))

    # Create GIN indexes for efficient JSONB ?| (has-any-key) queries.
    # Default jsonb_ops class is required (jsonb_path_ops only supports @>).
    for table in _MEMORY_TABLES_WITH_INDEX:
        idx_name = f"idx_{table}_source_msg_ids"
        op.create_index(
            idx_name,
            table,
            ["source_message_ids"],
            postgresql_using="gin",
        )


def downgrade() -> None:
    # Drop GIN indexes
    for table in _MEMORY_TABLES_WITH_INDEX:
        idx_name = f"idx_{table}_source_msg_ids"
        op.drop_index(idx_name, table_name=table)

    # Drop columns
    for table in _MEMORY_TABLES_WITH_INDEX + [_AUDIT_TABLE]:
        op.drop_column(table, "source_message_ids")
