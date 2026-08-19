import uuid
from datetime import datetime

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
            "task_type IN ('main_chat', 'diary', 'moment', 'image_generation', 'vision')",
            name="ck_user_model_profiles_task_type_current",
        ),
        CheckConstraint(
            "temperature IS NULL OR (temperature >= 0 AND temperature <= 2)",
            name="ck_user_model_profiles_generation_temperature",
        ),
        CheckConstraint(
            "top_p IS NULL OR (top_p >= 0 AND top_p <= 1)",
            name="ck_user_model_profiles_generation_top_p",
        ),
        CheckConstraint("max_tokens > 0", name="ck_user_model_profiles_generation_max_tokens"),
        CheckConstraint(
            "thinking_mode IN ('auto', 'enabled', 'disabled')",
            name="ck_user_model_profiles_thinking_mode",
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    task_type: Mapped[str] = mapped_column(String(30), nullable=False)
    model_preset_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("model_presets.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    temperature: Mapped[float | None] = mapped_column(Float)
    top_p: Mapped[float | None] = mapped_column(Float)
    max_tokens: Mapped[int] = mapped_column(default=65535)
    reasoning_effort: Mapped[str | None] = mapped_column(String(32))
    thinking_mode: Mapped[str] = mapped_column(String(16), default="auto")
    selection_invalidated_at: Mapped[datetime | None] = mapped_column(nullable=True)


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
        CheckConstraint("user_id IS NULL", name="ck_model_presets_admin_owned"),
        CheckConstraint(
            "max_output_tokens > 0",
            name="ck_model_presets_max_output_tokens_positive",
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
    catalog_provider_id: Mapped[str | None] = mapped_column(String(100))
    catalog_model_id: Mapped[str | None] = mapped_column(String(200))
    max_output_tokens: Mapped[int] = mapped_column(default=65535)
    capabilities: Mapped[dict] = mapped_column(JSONB, default=dict)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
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
