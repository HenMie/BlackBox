from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.calendar import FestivalPreference
from app.models.memory import MemoryEvent
from app.models.user import User
from app.schemas.calendar import (
    AnniversaryCreate,
    AnniversaryResponse,
    AnniversaryUpdate,
    CalendarItem,
    CalendarMonthResponse,
    FestivalPreferenceListResponse,
    FestivalPreferencePatch,
    FestivalPreferenceResponse,
)

router = APIRouter(prefix="/api/v1/calendar", tags=["calendar"])


_FESTIVAL_CATALOG: dict[str, dict[str, int | str]] = {
    "new_year": {"title": "元旦", "month": 1, "day": 1},
    "valentines_day": {"title": "情人节", "month": 2, "day": 14},
    "qixi": {"title": "七夕", "month": 8, "day": 22},
    "mid_autumn": {"title": "中秋节", "month": 9, "day": 17},
    "national_day": {"title": "国庆节", "month": 10, "day": 1},
    "christmas": {"title": "圣诞节", "month": 12, "day": 25},
}


async def _ensure_user_character(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> None:
    result = await db.execute(
        select(AICharacter.id).where(
            AICharacter.id == character_id,
            AICharacter.user_id == user_id,
        )
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Character not found")


def _anniversary_date_from_event(event: MemoryEvent) -> date | None:
    if event.event_date is not None:
        return event.event_date.date()

    payload = event.content or {}
    iso_value = payload.get("date")
    if isinstance(iso_value, str):
        try:
            return date.fromisoformat(iso_value)
        except ValueError:
            return None
    return None


def _resolve_anniversary_occurrence_date(source_date: date, target_year: int) -> date | None:
    try:
        return date(target_year, source_date.month, source_date.day)
    except ValueError:
        if source_date.month == 2 and source_date.day == 29:
            return date(target_year, 2, 28)
        return None


async def _load_anniversaries(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
) -> list[MemoryEvent]:
    result = await db.execute(
        select(MemoryEvent)
        .where(
            MemoryEvent.user_id == user_id,
            MemoryEvent.character_id == character_id,
        )
        .order_by(MemoryEvent.event_date.asc().nulls_last(), MemoryEvent.created_at.asc())
    )
    events: list[MemoryEvent] = []
    for event in result.scalars().all():
        payload = event.content or {}
        if payload.get("kind") == "anniversary":
            events.append(event)
    return events


@router.get("/{character_id}", response_model=CalendarMonthResponse)
async def get_calendar_month(
    character_id: uuid.UUID,
    year: int = Query(..., ge=1900, le=2100),
    month: int = Query(..., ge=1, le=12),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_user_character(db, user.id, character_id)

    pref_result = await db.execute(
        select(FestivalPreference).where(
            FestivalPreference.user_id == user.id,
            FestivalPreference.character_id == character_id,
        )
    )
    pref_map = {item.festival_code: item for item in pref_result.scalars().all()}

    items: list[CalendarItem] = []
    for code, meta in _FESTIVAL_CATALOG.items():
        if int(meta["month"]) != month:
            continue
        pref = pref_map.get(code)
        if pref and not pref.enabled:
            continue

        items.append(
            CalendarItem(
                type="festival",
                code=code,
                title=(pref.title_override if pref and pref.title_override else str(meta["title"])),
                date=date(year, int(meta["month"]), int(meta["day"])),
                note=(pref.note if pref else None),
            )
        )

    anniversaries = await _load_anniversaries(db, user.id, character_id)
    for event in anniversaries:
        event_date = _anniversary_date_from_event(event)
        if event_date is None or event_date.month != month:
            continue

        occurrence_date = _resolve_anniversary_occurrence_date(event_date, year)
        if occurrence_date is None:
            continue

        payload = event.content or {}
        note = payload.get("note") if isinstance(payload.get("note"), str) else event.description
        items.append(
            CalendarItem(
                type="anniversary",
                code=f"anniversary:{event.id}",
                title=event.title,
                date=occurrence_date,
                note=note,
            )
        )

    items.sort(key=lambda item: (item.date, item.type, item.title))
    return CalendarMonthResponse(year=year, month=month, items=items)


@router.get(
    "/{character_id}/festivals/preferences",
    response_model=FestivalPreferenceListResponse,
)
async def list_festival_preferences(
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_user_character(db, user.id, character_id)

    result = await db.execute(
        select(FestivalPreference).where(
            FestivalPreference.user_id == user.id,
            FestivalPreference.character_id == character_id,
        )
    )
    pref_map = {pref.festival_code: pref for pref in result.scalars().all()}

    items: list[FestivalPreferenceResponse] = []
    for code in _FESTIVAL_CATALOG:
        pref = pref_map.get(code)
        if pref:
            items.append(FestivalPreferenceResponse.model_validate(pref))
        else:
            items.append(
                FestivalPreferenceResponse(
                    festival_code=code,
                    enabled=True,
                    title_override=None,
                    note=None,
                )
            )

    return FestivalPreferenceListResponse(items=items)


@router.patch(
    "/{character_id}/festivals/preferences/{festival_code}",
    response_model=FestivalPreferenceResponse,
)
async def patch_festival_preference(
    character_id: uuid.UUID,
    festival_code: str,
    body: FestivalPreferencePatch,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_user_character(db, user.id, character_id)

    if festival_code not in _FESTIVAL_CATALOG:
        raise HTTPException(status_code=404, detail="Festival not found")

    result = await db.execute(
        select(FestivalPreference).where(
            FestivalPreference.user_id == user.id,
            FestivalPreference.character_id == character_id,
            FestivalPreference.festival_code == festival_code,
        )
    )
    pref = result.scalar_one_or_none()
    if pref is None:
        pref = FestivalPreference(
            user_id=user.id,
            character_id=character_id,
            festival_code=festival_code,
        )
        db.add(pref)

    update_fields = body.model_dump(exclude_unset=True)
    for key, value in update_fields.items():
        setattr(pref, key, value)

    await db.commit()
    await db.refresh(pref)
    return pref


@router.post(
    "/{character_id}/anniversaries",
    response_model=AnniversaryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_anniversary(
    character_id: uuid.UUID,
    body: AnniversaryCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_user_character(db, user.id, character_id)

    event_dt = datetime(
        body.date.year,
        body.date.month,
        body.date.day,
        tzinfo=timezone.utc,
    )
    event = MemoryEvent(
        user_id=user.id,
        character_id=character_id,
        title=body.title,
        event_date=event_dt,
        description=body.note,
        content={
            "kind": "anniversary",
            "date": body.date.isoformat(),
            "note": body.note,
        },
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)

    return AnniversaryResponse(
        id=event.id,
        title=event.title,
        date=body.date,
        note=body.note,
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


async def _get_user_anniversary_event(
    db: AsyncSession,
    user_id: uuid.UUID,
    character_id: uuid.UUID,
    event_id: uuid.UUID,
) -> MemoryEvent:
    result = await db.execute(
        select(MemoryEvent).where(
            MemoryEvent.id == event_id,
            MemoryEvent.user_id == user_id,
            MemoryEvent.character_id == character_id,
        )
    )
    event = result.scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=404, detail="Anniversary not found")

    payload = event.content or {}
    if payload.get("kind") != "anniversary":
        raise HTTPException(status_code=404, detail="Anniversary not found")
    return event


@router.patch(
    "/{character_id}/anniversaries/{event_id}",
    response_model=AnniversaryResponse,
)
async def update_anniversary(
    character_id: uuid.UUID,
    event_id: uuid.UUID,
    body: AnniversaryUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_user_character(db, user.id, character_id)
    event = await _get_user_anniversary_event(db, user.id, character_id, event_id)

    update_fields = body.model_dump(exclude_unset=True)
    payload = dict(event.content or {})

    if "title" in update_fields:
        event.title = update_fields["title"]
    if "date" in update_fields:
        event_date = update_fields["date"]
        event.event_date = datetime(
            event_date.year,
            event_date.month,
            event_date.day,
            tzinfo=timezone.utc,
        )
        payload["date"] = event_date.isoformat()
    if "note" in update_fields:
        event.description = update_fields["note"]
        payload["note"] = update_fields["note"]

    payload["kind"] = "anniversary"
    event.content = payload

    await db.commit()
    await db.refresh(event)
    resolved_date = _anniversary_date_from_event(event)

    return AnniversaryResponse(
        id=event.id,
        title=event.title,
        date=resolved_date,
        note=event.description,
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


@router.delete(
    "/{character_id}/anniversaries/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_anniversary(
    character_id: uuid.UUID,
    event_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_user_character(db, user.id, character_id)
    event = await _get_user_anniversary_event(db, user.id, character_id, event_id)
    await db.delete(event)
    await db.commit()

