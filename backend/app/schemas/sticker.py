import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.base import TimestampedResponse, CreatedOnlyResponse


class StickerPackCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    cover_url: str | None = None


class StickerPackUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=100)
    cover_url: str | None = None


class StickerPackResponse(TimestampedResponse):
    name: str
    cover_url: str | None


class StickerPackWithStickers(StickerPackResponse):
    stickers: list["StickerResponse"] = Field(default_factory=list)


class StickerCreate(BaseModel):
    media_asset_id: uuid.UUID
    label: str = Field(..., min_length=1, max_length=100)
    trigger_keywords: str | None = Field(None, max_length=500)
    emotion_tags: str | None = Field(None, max_length=500)


class StickerUpdate(BaseModel):
    label: str | None = Field(None, min_length=1, max_length=100)
    trigger_keywords: str | None = Field(None, max_length=500)
    emotion_tags: str | None = Field(None, max_length=500)


class StickerResponse(CreatedOnlyResponse):
    pack_id: uuid.UUID
    media_asset_id: uuid.UUID
    label: str
    trigger_keywords: str | None
    emotion_tags: str | None


class StickerMatchResult(BaseModel):
    sticker_id: uuid.UUID
    media_asset_id: uuid.UUID
    label: str
    score: float
