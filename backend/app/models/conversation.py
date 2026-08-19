import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import CheckConstraint, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IDMixin, TimestampMixin, CreatedAtMixin


MESSAGE_FORMAT_VERSION = 1


def _replace_text_part(
    parts: list[dict[str, Any]] | None,
    *,
    part_type: str,
    value: str | None,
) -> list[dict[str, Any]]:
    next_parts = [dict(part) for part in (parts or []) if part.get("type") != part_type]
    if value:
        insert_at = 0 if part_type == "reasoning" else len(next_parts)
        next_parts.insert(insert_at, {"type": part_type, "text": value})
    return next_parts


def _text_from_parts(parts: list[dict[str, Any]] | None, part_type: str) -> str | None:
    text = "".join(
        str(part.get("text") or "")
        for part in (parts or [])
        if part.get("type") == part_type
    )
    return text or None


class Conversation(IDMixin, TimestampMixin, Base):
    __tablename__ = "conversations"
    __table_args__ = (
        CheckConstraint(
            "temperature IS NULL OR (temperature >= 0 AND temperature <= 2)",
            name="ck_conversations_generation_temperature",
        ),
        CheckConstraint(
            "top_p IS NULL OR (top_p >= 0 AND top_p <= 1)",
            name="ck_conversations_generation_top_p",
        ),
        CheckConstraint("max_tokens > 0", name="ck_conversations_generation_max_tokens"),
        CheckConstraint(
            "thinking_mode IN ('auto', 'enabled', 'disabled')",
            name="ck_conversations_thinking_mode",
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
    title: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="active")
    user_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("user_profiles.id", ondelete="RESTRICT"),
        nullable=False, index=True,
    )
    active_message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("chat_messages.id", ondelete="SET NULL", use_alter=True),
        nullable=True,
        index=True,
    )
    model_preset_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_presets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    temperature: Mapped[float | None] = mapped_column(Float)
    top_p: Mapped[float | None] = mapped_column(Float)
    max_tokens: Mapped[int] = mapped_column(Integer, default=65535)
    reasoning_effort: Mapped[str | None] = mapped_column(String(32))
    thinking_mode: Mapped[str] = mapped_column(String(16), default="auto")
    model_configuration_invalidated_at: Mapped[datetime | None] = mapped_column(nullable=True)


class ChatMessage(IDMixin, TimestampMixin, Base):
    __tablename__ = "chat_messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chat_messages.id", ondelete="SET NULL"),
        index=True,
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    parts: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    metadata_: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, nullable=False, default=dict
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="complete")
    format_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=MESSAGE_FORMAT_VERSION
    )
    deleted_at: Mapped[datetime | None] = mapped_column(nullable=True, index=True)

    @property
    def content(self) -> str | None:
        return _text_from_parts(self.parts, "text")

    @content.setter
    def content(self, value: str | None) -> None:
        self.parts = _replace_text_part(self.parts, part_type="text", value=value)

    @property
    def thinking(self) -> str | None:
        return _text_from_parts(self.parts, "reasoning")

    @thinking.setter
    def thinking(self, value: str | None) -> None:
        self.parts = _replace_text_part(self.parts, part_type="reasoning", value=value)

    @hybrid_property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    @is_deleted.inplace.expression
    @classmethod
    def _is_deleted_expression(cls):
        return cls.deleted_at.is_not(None)

    @is_deleted.inplace.setter
    def _set_is_deleted(self, value: bool) -> None:
        self.deleted_at = datetime.now(timezone.utc) if value else None


class ChatMessageAsset(IDMixin, CreatedAtMixin, Base):
    __tablename__ = "chat_message_assets"

    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chat_messages.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    media_asset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("media_assets.id", ondelete="CASCADE"),
        nullable=False,
    )
    part_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    display_order: Mapped[int] = mapped_column(Integer, default=0)
