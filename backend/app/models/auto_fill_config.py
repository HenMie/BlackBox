import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IDMixin, TimestampMixin


class AutoFillConfig(IDMixin, TimestampMixin, Base):
    """Per-character auto table-fill configuration.

    Stores whether auto-fill is enabled, which scheme to use,
    global context depth / update frequency, and per-table
    overrides as a JSONB field.
    """

    __tablename__ = "auto_fill_configs"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "character_id",
            name="uq_autofill_user_character",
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
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    scheme_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("table_fill_schemes.id", ondelete="SET NULL"),
        nullable=True,
    )
    table_scheme_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("table_schemes.id", ondelete="SET NULL"),
        nullable=True,
    )
    context_depth: Mapped[int] = mapped_column(Integer, default=3)
    update_frequency: Mapped[int] = mapped_column(Integer, default=1)
    table_configs: Mapped[dict] = mapped_column(JSONB, default=dict, server_default="{}")
