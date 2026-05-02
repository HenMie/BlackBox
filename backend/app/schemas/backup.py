import uuid
from datetime import date
from datetime import datetime

from pydantic import BaseModel, StrictInt


class BackupInfo(BaseModel):
    filename: str
    date: str
    size_bytes: StrictInt
    size_human: str


class BackupListResponse(BaseModel):
    backups: list[BackupInfo]


class RestoreRequest(BaseModel):
    filename: str


class BackupCreateRequest(BaseModel):
    target_date: date


class BackupCreateResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    message: str
    target_date: str


class RestoreResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    message: str
    warnings: list[str] | None = None


class ExportResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    message: str


class ExportHistoryItem(BaseModel):
    job_id: uuid.UUID
    status: str
    filename: str | None = None
    size_bytes: StrictInt | None = None
    created_at: datetime
    updated_at: datetime
    error_message: str | None = None
    download_ready: bool


class ExportHistoryResponse(BaseModel):
    exports: list[ExportHistoryItem]


class ImportResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    message: str
    warnings: list[str] | None = None


class JobStatusResponse(BaseModel):
    id: uuid.UUID
    job_type: str
    status: str
    result: dict | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
