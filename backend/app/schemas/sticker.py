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
    tags: str = Field(..., min_length=1, max_length=1000)


class StickerUpdate(BaseModel):
    tags: str | None = Field(None, min_length=1, max_length=1000)


class StickerResponse(CreatedOnlyResponse):
    pack_id: uuid.UUID
    media_asset_id: uuid.UUID
    tags: str


class StickerMatchResult(BaseModel):
    sticker_id: uuid.UUID
    media_asset_id: uuid.UUID
    tags: str
    score: float


class AutoTagRequest(BaseModel):
    media_asset_id: uuid.UUID
    locale: str = Field("zh-CN", pattern=r"^(zh-CN|en)$")

class AutoTagResponse(BaseModel):
    tags: list[str]
