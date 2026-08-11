import uuid
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.social import AIDiaryEntry
from app.models.user import User
from app.schemas.diary import (
    DiaryDateListResponse,
    DiaryEntryResponse,
    DiaryGenerateRequest,
    DiaryListResponse,
)
from app.services.diary import generate_diary_for_user_character
from app.shortcuts import get_or_404

router = APIRouter(prefix="/api/v1/diary", tags=["diary"])


@router.get("", response_model=DiaryEntryResponse)
async def get_diary_by_date(
    character_id: uuid.UUID = Query(...),
    entry_date: date = Query(..., alias="date"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get diary entry for a specific character and date."""
    result = await db.execute(
        select(AIDiaryEntry).where(
            AIDiaryEntry.user_id == user.id,
            AIDiaryEntry.character_id == character_id,
            AIDiaryEntry.entry_date == entry_date,
        )
    )
    entry = result.scalar_one_or_none()
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No diary entry for this date")
    return entry


@router.get("/list", response_model=DiaryListResponse)
async def list_diary_entries(
    character_id: uuid.UUID = Query(...),
    from_date: date = Query(..., alias="from"),
    to_date: date = Query(..., alias="to"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List diary entries for a character within a date range."""
    if from_date > to_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="'from' must be <= 'to'")

    result = await db.execute(
        select(AIDiaryEntry).where(
            AIDiaryEntry.user_id == user.id,
            AIDiaryEntry.character_id == character_id,
            AIDiaryEntry.entry_date >= from_date,
            AIDiaryEntry.entry_date <= to_date,
        ).order_by(AIDiaryEntry.entry_date.desc())
    )
    entries = list(result.scalars().all())
    return DiaryListResponse(entries=entries, total=len(entries))


@router.get("/dates", response_model=DiaryDateListResponse)
async def list_diary_dates(
    character_id: uuid.UUID = Query(...),
    year: int = Query(...),
    month: int = Query(..., ge=1, le=12),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get all dates with diary entries for a given month (for calendar highlighting)."""
    from calendar import monthrange
    first_day = date(year, month, 1)
    last_day = date(year, month, monthrange(year, month)[1])

    result = await db.execute(
        select(AIDiaryEntry.entry_date).where(
            AIDiaryEntry.user_id == user.id,
            AIDiaryEntry.character_id == character_id,
            AIDiaryEntry.entry_date >= first_day,
            AIDiaryEntry.entry_date <= last_day,
        ).order_by(AIDiaryEntry.entry_date)
    )
    dates = [row[0] for row in result.all()]
    return DiaryDateListResponse(dates=dates)


@router.post("/generate", response_model=DiaryEntryResponse)
async def trigger_diary_generation(
    body: DiaryGenerateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Manually trigger diary generation for a specific character and date."""
    await get_or_404(db, AICharacter, id=body.character_id, user_id=user.id)
    result = await generate_diary_for_user_character(
        db, user.id, body.character_id, body.target_date,
    )

    if result["status"] == "skipped":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Diary generation skipped: {result['reason']}",
        )
    if result["status"] == "error":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result.get("error", "Unknown error"),
        )

    # Fetch the created entry
    entry_result = await db.execute(
        select(AIDiaryEntry).where(AIDiaryEntry.id == uuid.UUID(result["diary_id"]))
    )
    entry = entry_result.scalar_one()
    return entry
