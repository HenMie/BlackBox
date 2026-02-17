import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.media import MediaAsset, Sticker, StickerPack
from app.models.user import User
from app.shortcuts import get_or_404
from app.schemas.sticker import (
    AutoTagRequest,
    AutoTagResponse,
    StickerCreate,
    StickerMatchResult,
    StickerPackCreate,
    StickerPackResponse,
    StickerPackUpdate,
    StickerPackWithStickers,
    StickerResponse,
    StickerUpdate,
)
from app.services.sticker import auto_tag_sticker, match_sticker_by_keyword

router = APIRouter(prefix="/api/v1/stickers", tags=["stickers"])
STICKER_MAX_SIZE_MB = 5
STICKER_MAX_SIZE_BYTES = STICKER_MAX_SIZE_MB * 1024 * 1024


# ── Sticker Packs ──────────────────────────────────────────────────

@router.post("/packs", response_model=StickerPackResponse, status_code=status.HTTP_201_CREATED)
async def create_pack(
    body: StickerPackCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pack = StickerPack(user_id=user.id, name=body.name, cover_url=body.cover_url)
    db.add(pack)
    await db.commit()
    await db.refresh(pack)
    return pack


@router.get("/packs", response_model=list[StickerPackResponse])
async def list_packs(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(StickerPack)
        .where(StickerPack.user_id == user.id)
        .order_by(StickerPack.created_at)
    )
    return result.scalars().all()


@router.get("/packs/{pack_id}", response_model=StickerPackWithStickers)
async def get_pack(
    pack_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pack = await get_or_404(db, StickerPack, id=pack_id, user_id=user.id)
    stickers_result = await db.execute(
        select(Sticker).where(Sticker.pack_id == pack.id).order_by(Sticker.created_at)
    )
    stickers = stickers_result.scalars().all()
    return StickerPackWithStickers(
        id=pack.id,
        name=pack.name,
        cover_url=pack.cover_url,
        created_at=pack.created_at,
        updated_at=pack.updated_at,
        stickers=[StickerResponse.model_validate(s) for s in stickers],
    )


@router.patch("/packs/{pack_id}", response_model=StickerPackResponse)
async def update_pack(
    pack_id: uuid.UUID,
    body: StickerPackUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pack = await get_or_404(db, StickerPack, id=pack_id, user_id=user.id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(pack, key, value)
    await db.commit()
    await db.refresh(pack)
    return pack


@router.delete("/packs/{pack_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_pack(
    pack_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pack = await get_or_404(db, StickerPack, id=pack_id, user_id=user.id)
    await db.delete(pack)
    await db.commit()


# ── Stickers ───────────────────────────────────────────────────────

@router.post("/packs/{pack_id}/stickers", response_model=StickerResponse, status_code=status.HTTP_201_CREATED)
async def add_sticker(
    pack_id: uuid.UUID,
    body: StickerCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pack = await get_or_404(db, StickerPack, id=pack_id, user_id=user.id)

    # Verify media asset belongs to user
    asset_result = await db.execute(
        select(MediaAsset).where(
            MediaAsset.id == body.media_asset_id,
            MediaAsset.user_id == user.id,
        )
    )
    asset = asset_result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found")
    if asset.file_size > STICKER_MAX_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Sticker file exceeds maximum size of {STICKER_MAX_SIZE_MB}MB",
        )

    sticker = Sticker(
        pack_id=pack.id,
        media_asset_id=body.media_asset_id,
        tags=body.tags,
    )
    db.add(sticker)
    await db.commit()
    await db.refresh(sticker)
    return sticker


@router.patch("/stickers/{sticker_id}", response_model=StickerResponse)
async def update_sticker(
    sticker_id: uuid.UUID,
    body: StickerUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sticker = await _get_user_sticker(db, user.id, sticker_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(sticker, key, value)
    await db.commit()
    await db.refresh(sticker)
    return sticker


@router.delete("/stickers/{sticker_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_sticker(
    sticker_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    sticker = await _get_user_sticker(db, user.id, sticker_id)
    await db.delete(sticker)
    await db.commit()


# ── Auto-Tag ──────────────────────────────────────────────────────

@router.post("/auto-tag", response_model=AutoTagResponse)
async def auto_tag(
    body: AutoTagRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate tags for a sticker image using Vision LLM."""
    # Verify media asset exists and belongs to user
    asset_result = await db.execute(
        select(MediaAsset).where(
            MediaAsset.id == body.media_asset_id,
            MediaAsset.user_id == user.id,
        )
    )
    asset = asset_result.scalar_one_or_none()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media asset not found")
    if not asset.mime_type.startswith("image/"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Media asset is not an image")

    tags = await auto_tag_sticker(db, user.id, asset, body.locale)
    return AutoTagResponse(tags=tags)


# ── Search / Match ─────────────────────────────────────────────────

@router.get("/search", response_model=list[StickerResponse])
async def search_stickers(
    q: str = Query(..., min_length=1, max_length=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Search stickers by tags (case-insensitive substring)."""
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"
    result = await db.execute(
        select(Sticker)
        .join(StickerPack, Sticker.pack_id == StickerPack.id)
        .where(
            StickerPack.user_id == user.id,
            Sticker.tags.ilike(pattern),
        )
        .order_by(Sticker.created_at)
        .limit(50)
    )
    return result.scalars().all()


@router.get("/match", response_model=StickerMatchResult | None)
async def match_sticker(
    keyword: str = Query(..., min_length=1, max_length=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Match a keyword to the best sticker (used by AI sticker sending)."""
    sticker = await match_sticker_by_keyword(db, user.id, keyword)
    if not sticker:
        return None
    from app.services.sticker import compute_match_score
    return StickerMatchResult(
        sticker_id=sticker.id,
        media_asset_id=sticker.media_asset_id,
        tags=sticker.tags,
        score=compute_match_score(sticker, keyword.strip().lower()),
    )


# ── Helpers ────────────────────────────────────────────────────────

async def _get_user_sticker(
    db: AsyncSession, user_id: uuid.UUID, sticker_id: uuid.UUID
) -> Sticker:
    result = await db.execute(
        select(Sticker)
        .join(StickerPack, Sticker.pack_id == StickerPack.id)
        .where(
            Sticker.id == sticker_id,
            StickerPack.user_id == user_id,
        )
    )
    sticker = result.scalar_one_or_none()
    if not sticker:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sticker not found")
    return sticker
