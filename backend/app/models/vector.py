import uuid
from datetime import datetime

from sqlalchemy import Float, ForeignKey, Integer, String, Text, DateTime, func, Index
from sqlalchemy.dialects.postgresql import UUID
from pgvector.sqlalchemy import Vector
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class ChatMemoryVector(Base):
    __tablename__ = "chat_memory_vectors"
    __table_args__ = (
        Index("idx_cmv_user_char", "user_id", "character_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(Vector, nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), default="chat")
    importance: Mapped[float] = mapped_column(Float, default=0.5)
    chunk_metadata: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
