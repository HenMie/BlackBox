import uuid
from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IDMixin, TimestampMixin


class FestivalPreference(IDMixin, TimestampMixin, Base):
    __tablename__ = "calendar_festival_preferences"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "character_id", "festival_code",
            name="uq_calendar_festival_user_char_code",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    festival_code: Mapped[str] = mapped_column(String(50), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    title_override: Mapped[str | None] = mapped_column(String(200))
    note: Mapped[str | None] = mapped_column(Text)


class CalendarAnniversary(IDMixin, TimestampMixin, Base):
    __tablename__ = "calendar_anniversaries"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    character_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("ai_characters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    memory_sync_status: Mapped[str] = mapped_column(String(20), default="pending")
    memory_operation_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    memory_sync_error: Mapped[str | None] = mapped_column(Text)
