import uuid

from sqlalchemy import Boolean, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IDMixin, TimestampMixin


class UserProviderCredential(IDMixin, TimestampMixin, Base):
    __tablename__ = "user_provider_credentials"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    encrypted_key: Mapped[str] = mapped_column(Text, nullable=False)
    key_hint: Mapped[str | None] = mapped_column(String(20))
    is_valid: Mapped[bool] = mapped_column(default=True)


class UserModelProfile(IDMixin, TimestampMixin, Base):
    __tablename__ = "user_model_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    task_type: Mapped[str] = mapped_column(String(30), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    config: Mapped[dict | None] = mapped_column(JSONB)


class ExternalDataSource(IDMixin, TimestampMixin, Base):
    __tablename__ = "external_data_sources"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    config: Mapped[dict | None] = mapped_column(JSONB)
    is_enabled: Mapped[bool] = mapped_column(default=True)


class ModelPreset(IDMixin, TimestampMixin, Base):
    __tablename__ = "model_presets"

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True, index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    base_url: Mapped[str | None] = mapped_column(Text)
    encrypted_key: Mapped[str] = mapped_column(Text, nullable=False)
    key_hint: Mapped[str | None] = mapped_column(String(20))
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    preset_type: Mapped[str] = mapped_column(String(30), nullable=False, server_default="text")
    input_price_per_million: Mapped[float] = mapped_column(Float, default=0.0)
    cache_write_input_price_per_million: Mapped[float] = mapped_column(
        Float,
        default=0.0,
    )
    cache_read_input_price_per_million: Mapped[float] = mapped_column(
        Float,
        default=0.0,
    )
    output_price_per_million: Mapped[float] = mapped_column(Float, default=0.0)
    is_valid: Mapped[bool] = mapped_column(Boolean, default=False)
