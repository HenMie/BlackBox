from pydantic import BaseModel

from app.schemas.base import CreatedOnlyResponse


class MediaAssetResponse(CreatedOnlyResponse):
    filename: str
    mime_type: str
    file_size: int
    checksum: str
    width: int | None
    height: int | None
