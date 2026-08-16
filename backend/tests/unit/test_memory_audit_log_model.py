from app.models.memory_config import MemoryAuditLog


def test_memory_audit_log_indexes_cover_both_history_query_shapes():
    indexes = {
        index.name: tuple(column.name for column in index.columns)
        for index in MemoryAuditLog.__table__.indexes
    }

    assert indexes["ix_memory_audit_log_user_character_created_id"] == (
        "user_id",
        "character_id",
        "created_at",
        "id",
    )
    assert indexes["ix_memory_audit_log_user_character_table_created_id"] == (
        "user_id",
        "character_id",
        "table_name",
        "created_at",
        "id",
    )
