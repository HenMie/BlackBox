import uuid
from datetime import date
from datetime import datetime

from pydantic import BaseModel, StrictInt, model_validator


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

    @model_validator(mode="after")
    def require_strict_export_size_bytes(self) -> "JobStatusResponse":
        if self.job_type != "export" or not isinstance(self.result, dict):
            return self
        size_bytes = self.result.get("size_bytes")
        if "size_bytes" in self.result and type(size_bytes) is not int:
            raise ValueError("export result size_bytes must be an integer")
        return self
