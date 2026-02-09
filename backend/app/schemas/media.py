import uuid
from datetime import datetime

from pydantic import BaseModel


class MediaAssetResponse(BaseModel):
    id: uuid.UUID
    filename: str
    mime_type: str
    file_size: int
    checksum: str
    width: int | None
    height: int | None
    created_at: datetime

    model_config = {"from_attributes": True}
