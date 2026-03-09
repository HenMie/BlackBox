import uuid

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.media import MediaAsset
from app.models.user import User
from app.schemas.media import MediaAssetResponse
from app.shortcuts import get_or_404
from app.services.media import (
    build_storage_path,
    compute_checksum,
    delete_file,
    get_image_dimensions,
    read_upload,
    resolve_storage_path,
    save_file,
    validate_mime_type,
)

router = APIRouter(prefix="/api/v1/media", tags=["media"])


@router.post("/upload", response_model=MediaAssetResponse, status_code=status.HTTP_201_CREATED)
async def upload_file(
    file: UploadFile,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Filename is required")

    try:
        data = await read_upload(file)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(e))

    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Empty file")

    try:
        mime_type = validate_mime_type(data, file.filename)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    checksum = compute_checksum(data)
    width, height = get_image_dimensions(data, mime_type)
    relative_path = build_storage_path(user.id, file.filename)

    await save_file(relative_path, data)

    try:
        asset = MediaAsset(
            user_id=user.id,
            filename=file.filename,
            storage_path=relative_path,
            mime_type=mime_type,
            file_size=len(data),
            checksum=checksum,
            width=width,
            height=height,
        )
        db.add(asset)
        await db.commit()
        await db.refresh(asset)
    except Exception:
        await delete_file(relative_path)
        raise

    return asset


@router.get("", response_model=list[MediaAssetResponse])
async def list_media(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(MediaAsset)
        .where(MediaAsset.user_id == user.id)
        .order_by(MediaAsset.created_at.desc())
    )
    return result.scalars().all()


@router.get("/{media_id}")
async def serve_media(
    media_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
):
    """Serve media file by ID.

    No authentication required — media IDs are UUIDs (unguessable) and
    this endpoint must be reachable from ``<img src>`` / ``<audio src>``
    tags which cannot attach Bearer tokens.
    """
    result = await db.execute(select(MediaAsset).where(MediaAsset.id == media_id))
    asset = result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found")

    try:
        file_path = resolve_storage_path(asset.storage_path)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found on disk")

    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found on disk")

    return FileResponse(
        path=str(file_path),
        media_type=asset.mime_type,
        filename=asset.filename,
    )


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media(
    media_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    asset = await get_or_404(db, MediaAsset, id=media_id, user_id=user.id)
    await delete_file(asset.storage_path)
    await db.delete(asset)
    await db.commit()
