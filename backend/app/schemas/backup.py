import uuid
from datetime import datetime

from pydantic import BaseModel


class BackupInfo(BaseModel):
    filename: str
    date: str
    size_bytes: int
    size_human: str


class BackupListResponse(BaseModel):
    backups: list[BackupInfo]


class RestoreRequest(BaseModel):
    filename: str


class RestoreResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    message: str


class ExportResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    message: str


class ImportResponse(BaseModel):
    job_id: uuid.UUID
    status: str
    message: str


class JobStatusResponse(BaseModel):
    id: uuid.UUID
    job_type: str
    status: str
    result: dict | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
