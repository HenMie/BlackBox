import uuid

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IDMixin, TimestampMixin, CreatedAtMixin


class MemoryVisibilityConfig(IDMixin, TimestampMixin, Base):
    __tablename__ = "memory_visibility_config"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "character_id", "table_name",
            name="uq_visibility_user_char_table",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    table_name: Mapped[str] = mapped_column(String(50), nullable=False)
    visible: Mapped[bool] = mapped_column(default=True)


class MemoryAuditLog(IDMixin, CreatedAtMixin, Base):
    __tablename__ = "memory_audit_log"
    __table_args__ = (
        Index(
            "ix_memory_audit_log_user_character_created_id",
            "user_id",
            "character_id",
            "created_at",
            "id",
        ),
        Index(
            "ix_memory_audit_log_user_character_table_created_id",
            "user_id",
            "character_id",
            "table_name",
            "created_at",
            "id",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    table_name: Mapped[str] = mapped_column(String(50), nullable=False)
    record_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    change_patch: Mapped[dict | None] = mapped_column(JSONB)
    source_message_ids: Mapped[dict | None] = mapped_column(JSONB)
