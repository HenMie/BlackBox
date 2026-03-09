import uuid

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, IDMixin, TimestampMixin


class AdminModelTaskDefault(IDMixin, TimestampMixin, Base):
    __tablename__ = "admin_model_task_defaults"

    task_type: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)
    model_preset_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("model_presets.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
