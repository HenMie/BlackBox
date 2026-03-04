import uuid

from sqlalchemy import ForeignKey, String, Text, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from pgvector.sqlalchemy import Vector
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IDMixin, CreatedAtMixin


class ChatMemoryVector(IDMixin, CreatedAtMixin, Base):
    __tablename__ = "chat_memory_vectors"
    __table_args__ = (
        Index("idx_cmv_user_char", "user_id", "character_id"),
        Index("idx_cmv_user_char_profile", "user_id", "character_id", "user_profile_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"),
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(Vector, nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), default="chat")
    chunk_metadata: Mapped[str | None] = mapped_column(Text)
    source_message_ids: Mapped[dict | None] = mapped_column(JSONB)
