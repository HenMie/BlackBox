import copy
import json
import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IDMixin, TimestampMixin

DEFAULT_MOMENT_AUTO_RULE = {
    "mode": "fixed_time",
    "daily_max_posts": 1,
    "fixed_time": {"time": "20:00"},
    "probability": {"interval_minutes": 60, "probability": 0.3},
    "random_window": {
        "start_time": "09:00",
        "end_time": "22:00",
        "posts_per_day": 1,
    },
}
MOMENT_AUTO_RULE_SERVER_DEFAULT = json.dumps(DEFAULT_MOMENT_AUTO_RULE, ensure_ascii=False)
DEFAULT_DIARY_AUTO_RULE = {"time": "23:00"}
DIARY_AUTO_RULE_SERVER_DEFAULT = json.dumps(DEFAULT_DIARY_AUTO_RULE, ensure_ascii=False)


class AICharacter(IDMixin, TimestampMixin, Base):
    __tablename__ = "ai_characters"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    embedding_model: Mapped[str | None] = mapped_column(String(100))
    embedding_dim: Mapped[int] = mapped_column(Integer, default=4096)
    memory_recall_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    memory_write_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    memory_recall_visible_in_chat: Mapped[bool] = mapped_column(Boolean, default=True)
    memory_write_visible_in_chat: Mapped[bool] = mapped_column(Boolean, default=True)
    prompt_template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_templates.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    diary_template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_templates.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    moment_template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_templates.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    chat_scheme_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_schemes.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    diary_scheme_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_schemes.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    moment_scheme_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prompt_schemes.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    memory_rerank_method: Mapped[str] = mapped_column(String(20), default="disabled")
    memory_recall_config: Mapped[dict | None] = mapped_column(JSONB, default=dict, server_default="{}")
    diary_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    diary_auto_rule: Mapped[dict] = mapped_column(
        JSONB,
        default=lambda: copy.deepcopy(DEFAULT_DIARY_AUTO_RULE),
        server_default=text(f"'{DIARY_AUTO_RULE_SERVER_DEFAULT}'::jsonb"),
    )
    moment_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    moment_auto_rule: Mapped[dict] = mapped_column(
        JSONB,
        default=lambda: copy.deepcopy(DEFAULT_MOMENT_AUTO_RULE),
        server_default=text(f"'{MOMENT_AUTO_RULE_SERVER_DEFAULT}'::jsonb"),
    )
    festivals_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
