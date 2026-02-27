from pydantic import BaseModel


class ChatImportResponse(BaseModel):
    imported_count: int
    skipped_count: int
    source_format: str
    message: str
