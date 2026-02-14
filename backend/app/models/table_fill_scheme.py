import uuid

from sqlalchemy import Boolean, Float, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.constants import DEFAULT_SCHEME_TEMPERATURE
from app.db import Base, IDMixin, TimestampMixin


class TableFillScheme(IDMixin, TimestampMixin, Base):
    __tablename__ = "table_fill_schemes"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    prompt_text: Mapped[str] = mapped_column(Text, nullable=False)
    temperature: Mapped[float] = mapped_column(Float, default=DEFAULT_SCHEME_TEMPERATURE)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    blocks: Mapped[list["TableFillSchemeBlock"]] = relationship(
        back_populates="scheme",
        cascade="all, delete-orphan",
        order_by="TableFillSchemeBlock.order_no",
        lazy="selectin",
    )


class TableFillSchemeBlock(IDMixin, TimestampMixin, Base):
    __tablename__ = "table_fill_scheme_blocks"

    scheme_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("table_fill_schemes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(20), default="system")
    title: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    order_no: Mapped[int] = mapped_column(Integer, default=0)

    scheme: Mapped["TableFillScheme"] = relationship(back_populates="blocks")
