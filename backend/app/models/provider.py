import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)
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
    __table_args__ = (
        UniqueConstraint("user_id", "task_type", name="uq_user_model_profiles_user_task"),
        CheckConstraint(
            "task_type IN ('main_chat', 'image_generation', 'vision')",
            name="ck_user_model_profiles_task_type_current",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    task_type: Mapped[str] = mapped_column(String(30), nullable=False)
    model_preset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("model_presets.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )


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
    __table_args__ = (
        CheckConstraint(
            "preset_type IN ('text', 'image_generation')",
            name="ck_model_presets_preset_type_current",
        ),
    )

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
