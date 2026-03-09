from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.constants import DEFAULT_TIMEZONE
from app.db import Base, IDMixin, TimestampMixin


class User(IDMixin, TimestampMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    username: Mapped[str] = mapped_column(String(100), nullable=False, server_default="用户")
    timezone: Mapped[str] = mapped_column(String(50), default=DEFAULT_TIMEZONE)
    status: Mapped[str] = mapped_column(String(20), default="active")
    role: Mapped[str] = mapped_column(String(20), default="user")
