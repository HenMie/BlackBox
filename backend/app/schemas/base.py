"""Base Pydantic schemas for response models.

Usage:
    from app.schemas.base import TimestampedResponse, CreatedOnlyResponse

    class CharacterResponse(TimestampedResponse):
        name: str
        ...
"""

import uuid
from datetime import datetime

from pydantic import BaseModel


class OrmBase(BaseModel):
    """Base for all Response schemas with ORM attribute support."""

    model_config = {"from_attributes": True}


class TimestampedResponse(OrmBase):
    """Standard response with id + created_at + updated_at."""

    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class CreatedOnlyResponse(OrmBase):
    """Response for append-only data with id + created_at only."""

    id: uuid.UUID
    created_at: datetime
