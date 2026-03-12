import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.constants import JobStatus, JobType
from app.db import get_db
from app.deps import get_current_user
from app.models.token_usage import AsyncJob
from app.models.user import User
from app.schemas.backup import (
    BackupListResponse,
    ExportHistoryItem,
    ExportHistoryResponse,
    ExportResponse,
    ImportResponse,
    JobStatusResponse,
    RestoreRequest,
    RestoreResponse,
)
from app.shortcuts import get_or_404, get_or_404_by
from app.services.backup import (
    export_file_path,
    list_export_records,
    import_user_data,
    list_backups,
    public_job_error_message,
    public_job_result,
    restore_user_task,
    export_user_task,
)

router = APIRouter(prefix="/api/v1/data", tags=["backup"])
settings = get_settings()
MAX_IMPORT_SIZE_BYTES = 500 * 1024 * 1024


def _export_not_ready_detail(status_value: str) -> str:
    return f"Export not ready, status: {status_value}"


def _import_too_large_detail() -> str:
    return "Archive too large (max 500MB)"


def _import_failed_detail(result: dict) -> str:
    return result.get("error", "Import failed")


@router.get("/backups", response_model=BackupListResponse)
async def get_backup_list(
    user: User = Depends(get_current_user),
):
    """List available backups for the current user."""
    backups = list_backups(user.id)
    return BackupListResponse(backups=backups)


@router.post("/restore", response_model=RestoreResponse)
async def trigger_restore(
    body: RestoreRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Restore user data from a backup. Creates an async job."""
    # Validate backup exists
    backups = list_backups(user.id)
    if not any(b["filename"] == body.filename for b in backups):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Backup not found")

    # Create async job
    job = AsyncJob(
        user_id=user.id,
        job_type=JobType.RESTORE,
        status=JobStatus.PENDING,
        payload={"filename": body.filename},
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    # Kick off task
    await restore_user_task.kiq(str(user.id), body.filename)

    return RestoreResponse(
        job_id=job.id,
        status="pending",
        message="Restore job started. Your data will be read-only during restore.",
    )


@router.post("/export", response_model=ExportResponse)
async def trigger_export(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Start async data export. Returns a job ID to poll for status."""
    job = AsyncJob(
        user_id=user.id,
        job_type=JobType.EXPORT,
        status=JobStatus.PENDING,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    await export_user_task.kiq(str(user.id), str(job.id))

    return ExportResponse(
        job_id=job.id,
        status="pending",
        message="Export job started. Check status with GET /api/v1/data/jobs/{job_id}.",
    )


@router.get("/exports", response_model=ExportHistoryResponse)
async def get_export_history(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List recent manual export jobs for the current user."""
    exports = await list_export_records(db, user.id)
    return ExportHistoryResponse(
        exports=[
            ExportHistoryItem(
                job_id=item.job_id,
                status=item.status,
                filename=item.filename,
                size_bytes=item.size_bytes,
                created_at=item.created_at,
                updated_at=item.updated_at,
                error_message=item.error_message,
                download_ready=item.download_ready,
            )
            for item in exports
        ]
    )


@router.get("/export/{job_id}/download")
async def download_export(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Download a completed export file."""
    job = await get_or_404_by(
        db, AsyncJob, id=job_id, user_id=user.id, job_type=JobType.EXPORT,
    )
    if job.status != JobStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=_export_not_ready_detail(job.status),
        )

    file_path = export_file_path(user.id, job_id)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Export file not found on disk")

    return FileResponse(
        path=str(file_path),
        media_type="application/gzip",
        filename=file_path.name,
    )


@router.post("/import", response_model=ImportResponse)
async def trigger_import(
    file: UploadFile = File(...),
    mode: str = Query("replace", regex="^(replace)$"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Import user data from an uploaded archive. Mode: replace."""
    if not file.filename or not file.filename.endswith((".tar.gz", ".tgz")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File must be a .tar.gz archive")

    # Stream upload to a temp file to avoid loading 500MB into RAM
    tmp_dir = Path(settings.STORAGE_PATH) / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = tmp_dir / f"import-{user.id}-{uuid.uuid4()}.tar.gz"

    try:
        total_size = 0
        with open(str(tmp_path), "wb") as f:
            while chunk := await file.read(1024 * 1024):
                total_size += len(chunk)
                if total_size > MAX_IMPORT_SIZE_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=_import_too_large_detail(),
                    )
                f.write(chunk)

        # Create async job for tracking
        job = AsyncJob(
            user_id=user.id,
            job_type=JobType.IMPORT,
            status=JobStatus.RUNNING,
            payload={"mode": mode, "filename": file.filename},
        )
        db.add(job)
        await db.commit()
        await db.refresh(job)

        # Run import synchronously (in the request) since it modifies user state
        result = await import_user_data(db, user.id, str(tmp_path), mode=mode)

        # Update job
        job_result = await db.execute(select(AsyncJob).where(AsyncJob.id == job.id))
        job = job_result.scalar_one()
        if result["status"] == "ok":
            job.status = JobStatus.COMPLETED
            job.result = result
        else:
            job.status = JobStatus.FAILED
            job.error_message = result.get("error", "")[:500]
        await db.commit()

        if result["status"] != "ok":
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=_import_failed_detail(result),
            )

        return ImportResponse(
            job_id=job.id,
            status="completed",
            message=result.get("message", "Import completed"),
            warnings=result.get("warnings"),
        )

    finally:
        if tmp_path.exists():
            tmp_path.unlink()


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Check the status of a backup/export/import job."""
    job = await get_or_404(db, AsyncJob, id=job_id, user_id=user.id)

    return JobStatusResponse(
        id=job.id,
        job_type=job.job_type,
        status=job.status,
        result=public_job_result(job),
        error_message=public_job_error_message(job),
        created_at=job.created_at,
        updated_at=job.updated_at,
    )
