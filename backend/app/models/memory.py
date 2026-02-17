import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from pgvector.sqlalchemy import Vector

from app.db import Base, IDMixin, TimestampMixin, CreatedAtMixin


class MemoryWorldAnchor(IDMixin, TimestampMixin, Base):
    __tablename__ = "memory_world_anchor"
    __table_args__ = (
        UniqueConstraint("user_id", "character_id", name="uq_world_anchor_user_char"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    content: Mapped[dict | None] = mapped_column(JSONB, default={})
    recent_life_track: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)


class MemoryMentalState(IDMixin, TimestampMixin, Base):
    __tablename__ = "memory_mental_state"
    __table_args__ = (
        UniqueConstraint("user_id", "character_id", name="uq_mental_state_user_char"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    content: Mapped[dict | None] = mapped_column(JSONB, default={})
    version: Mapped[int] = mapped_column(Integer, default=1)


class MemoryCharacter(IDMixin, TimestampMixin, Base):
    __tablename__ = "memory_characters"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    relationship: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    recent_dynamics: Mapped[str | None] = mapped_column(Text)
    content: Mapped[dict | None] = mapped_column(JSONB, default={})
    version: Mapped[int] = mapped_column(Integer, default=1)
    source_message_ids: Mapped[dict | None] = mapped_column(JSONB)
    embedding = mapped_column(Vector, nullable=True)


class MemoryTask(IDMixin, TimestampMixin, Base):
    __tablename__ = "memory_tasks"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    content: Mapped[dict | None] = mapped_column(JSONB, default={})
    version: Mapped[int] = mapped_column(Integer, default=1)
    source_message_ids: Mapped[dict | None] = mapped_column(JSONB)
    embedding = mapped_column(Vector, nullable=True)


class MemoryChatSummary(IDMixin, CreatedAtMixin, Base):
    __tablename__ = "memory_chat_summaries"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    source_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content: Mapped[dict | None] = mapped_column(JSONB, default={})
    version: Mapped[int] = mapped_column(Integer, default=1)
    source_message_ids: Mapped[dict | None] = mapped_column(JSONB)
    conversation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="SET NULL"),
        nullable=True,
    )
    message_id_start: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    message_id_end: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    turn_start: Mapped[int | None] = mapped_column(Integer, nullable=True)
    turn_end: Mapped[int | None] = mapped_column(Integer, nullable=True)


class MemoryEvent(IDMixin, TimestampMixin, Base):
    __tablename__ = "memory_events"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    event_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    description: Mapped[str | None] = mapped_column(Text)
    content: Mapped[dict | None] = mapped_column(JSONB, default={})
    version: Mapped[int] = mapped_column(Integer, default=1)
    source_message_ids: Mapped[dict | None] = mapped_column(JSONB)
    embedding = mapped_column(Vector, nullable=True)


class MemoryGeneric(IDMixin, TimestampMixin, Base):
    """Generic memory model for custom (non-builtin) tables."""
    __tablename__ = "memory_generic"
    __table_args__ = (
        Index("ix_memory_generic_user_char_table", "user_id", "character_id", "table_name"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    table_name: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[dict | None] = mapped_column(JSONB, default={})
    version: Mapped[int] = mapped_column(Integer, default=1)
    source_message_ids: Mapped[dict | None] = mapped_column(JSONB)
