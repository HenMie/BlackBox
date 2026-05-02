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
from app.services.rust_candidate_write import CandidateWriteClientError, rust_candidate_write_enabled
from app.services.media import (
    _is_non_nil_uuid,
    build_storage_path_for_runtime,
    compute_checksum,
    create_media_upload_for_candidate_runtime,
    delete_file,
    delete_media_upload_for_candidate_runtime,
    list_media_assets_for_candidate_runtime,
    lookup_media_asset_for_candidate_runtime,
    probe_file_visibility_for_candidate_runtime,
    get_image_dimensions,
    read_upload,
    resolve_storage_path,
    save_file,
    validate_mime_type,
)

router = APIRouter(prefix="/api/v1/media", tags=["media"])


def _raise_media_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )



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
    try:
        relative_path = await build_storage_path_for_runtime(user.id, file.filename, mime_type)
    except CandidateWriteClientError as err:
        _raise_media_control_plane_error(err)

    if rust_candidate_write_enabled():
        try:
            asset = await create_media_upload_for_candidate_runtime(
                user_id=user.id,
                filename=file.filename,
                storage_path=relative_path,
                mime_type=mime_type,
                file_size=len(data),
                checksum=checksum,
                width=width,
                height=height,
                data=data,
            )
        except CandidateWriteClientError as err:
            _raise_media_control_plane_error(err)

        if asset.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust media upload created asset owner mismatch",
            )
        if not _is_non_nil_uuid(asset.id):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust media upload created nil asset id",
            )
        if (
            asset.filename != file.filename
            or asset.storage_path != relative_path
            or asset.mime_type != mime_type
            or asset.file_size != len(data)
            or asset.checksum != checksum
            or asset.width != width
            or asset.height != height
        ):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust media upload created asset metadata mismatch",
            )
        return asset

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
    if rust_candidate_write_enabled():
        try:
            assets = await list_media_assets_for_candidate_runtime(user_id=user.id)
        except CandidateWriteClientError as err:
            _raise_media_control_plane_error(err)
        if any(uuid.UUID(str(asset["user_id"])) != user.id for asset in assets):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust media list returned asset owner mismatch",
            )
        return assets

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
    if rust_candidate_write_enabled():
        try:
            asset = await lookup_media_asset_for_candidate_runtime(asset_id=media_id)
        except CandidateWriteClientError as err:
            _raise_media_control_plane_error(err)
        if not asset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Media asset not found",
            )
        storage_path = str(asset["storage_path"])
        mime_type = str(asset["mime_type"])
        filename = str(asset["filename"])
        try:
            visibility = await probe_file_visibility_for_candidate_runtime(storage_path)
        except CandidateWriteClientError as err:
            if err.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="File not found on disk",
                ) from err
            _raise_media_control_plane_error(err)
        if visibility["storage_path"] != storage_path:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust media visibility returned storage path mismatch",
            )
        if not visibility["exists"] or not visibility["is_file"]:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="File not found on disk",
            )
    else:
        result = await db.execute(select(MediaAsset).where(MediaAsset.id == media_id))
        asset = result.scalar_one_or_none()
        if not asset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Media asset not found",
            )
        storage_path = asset.storage_path
        mime_type = asset.mime_type
        filename = asset.filename

    try:
        file_path = resolve_storage_path(storage_path)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found on disk")

    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found on disk")

    if rust_candidate_write_enabled():
        visible_byte_size = visibility["byte_size"]
        if visible_byte_size is not None and file_path.stat().st_size != visible_byte_size:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust media visibility returned byte size mismatch",
            )

    return FileResponse(
        path=str(file_path),
        media_type=mime_type,
        filename=filename,
    )


@router.delete("/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media(
    media_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if rust_candidate_write_enabled():
        try:
            asset = await lookup_media_asset_for_candidate_runtime(asset_id=media_id)
        except CandidateWriteClientError as err:
            _raise_media_control_plane_error(err)
        if not asset or uuid.UUID(str(asset["user_id"])) != user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Media Asset not found",
            )
        try:
            asset_deleted = await delete_media_upload_for_candidate_runtime(
                user_id=user.id,
                asset_id=media_id,
                storage_path=str(asset["storage_path"]),
            )
        except CandidateWriteClientError as err:
            _raise_media_control_plane_error(err)
        if not asset_deleted:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Rust media upload delete did not delete visible asset",
            )
        return

    asset = await get_or_404(db, MediaAsset, id=media_id, user_id=user.id)
    await delete_file(asset.storage_path)
    await db.delete(asset)
    await db.commit()
