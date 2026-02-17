import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IDMixin, TimestampMixin


class AICharacter(IDMixin, TimestampMixin, Base):
    __tablename__ = "ai_characters"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    persona: Mapped[str | None] = mapped_column(Text)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    embedding_model: Mapped[str | None] = mapped_column(String(100))
    embedding_dim: Mapped[int] = mapped_column(Integer, default=4096)
    memory_recall_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    memory_write_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    memory_recall_visible_in_chat: Mapped[bool] = mapped_column(Boolean, default=True)
    memory_write_visible_in_chat: Mapped[bool] = mapped_column(Boolean, default=True)
    prompt_template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_templates.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    diary_template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_templates.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    moment_template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_templates.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    chat_scheme_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_schemes.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    diary_scheme_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_schemes.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    moment_scheme_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_schemes.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    user_profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("user_profiles.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    memory_rerank_method: Mapped[str] = mapped_column(String(20), default="disabled")
    memory_recall_config: Mapped[dict | None] = mapped_column(JSONB, default=dict, server_default="{}")
    diary_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    moment_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    festivals_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
