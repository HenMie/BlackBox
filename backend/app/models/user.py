from datetime import datetime

from sqlalchemy import DateTime, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.constants import DEFAULT_TIMEZONE
from app.db import Base, IDMixin, TimestampMixin
from app.schemas.auth import DEFAULT_DISPLAY_SETTINGS


class User(IDMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    username: Mapped[str] = mapped_column(String(100), nullable=False, server_default="用户")
    timezone: Mapped[str] = mapped_column(String(50), default=DEFAULT_TIMEZONE)
    display_settings: Mapped[dict[str, str]] = mapped_column(
        JSON, nullable=False, default=lambda: dict(DEFAULT_DISPLAY_SETTINGS)
    )
    status: Mapped[str] = mapped_column(String(20), default="active")
    role: Mapped[str] = mapped_column(String(20), default="user")
    last_online_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
