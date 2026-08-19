from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin


GLOBAL_SYSTEM_SETTINGS_SCOPE = "global"


class SystemSetting(TimestampMixin, Base):
    __tablename__ = "system_settings"

    scope: Mapped[str] = mapped_column(
        String(32),
        primary_key=True,
        default=GLOBAL_SYSTEM_SETTINGS_SCOPE,
    )
    allow_public_registration: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
        nullable=False,
    )
    model_catalog_sync_interval_hours: Mapped[int] = mapped_column(
        Integer,
        default=24,
        server_default="24",
        nullable=False,
    )
