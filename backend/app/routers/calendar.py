from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.memory import MemoryEvent
from app.models.user import User
from app.schemas.calendar import (
    AnniversaryCreate,
    AnniversaryResponse,
    AnniversaryUpdate,
    CalendarItem,
    CalendarMonthResponse,
)
from app.services.festival import get_festivals_for_month
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_character_not_found_detail,
    rust_candidate_write_enabled,
)

router = APIRouter(prefix="/api/v1/calendar", tags=["calendar"])


def _raise_calendar_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _validate_character_http_error_detail(
    payload: dict[str, object],
    *,
    error_message: str,
) -> tuple[int, str]:
    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if not isinstance(status_code, int) or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return status_code, detail


async def _materialize_character_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_character_not_found_detail()
    return _validate_character_http_error_detail(
        payload,
        error_message="Rust character not-found response validation failed",
    )


async def _get_owned_character_or_404(
    db: AsyncSession,
    *,
    character_id: uuid.UUID,
    user_id: uuid.UUID,
) -> AICharacter:
    result = await db.execute(
        select(AICharacter).where(AICharacter.id == character_id, AICharacter.user_id == user_id)
    )
    character = result.scalar_one_or_none()
    if character is not None:
        return character
    if rust_candidate_write_enabled():
        status_code, detail = await _materialize_character_not_found_detail()
        raise HTTPException(status_code=status_code, detail=detail)
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Ai Character not found",
    )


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
    try:
        character = await _get_owned_character_or_404(
            db,
            character_id=character_id,
            user_id=user.id,
        )
    except CandidateWriteClientError as err:
        _raise_calendar_control_plane_error(err)

    items: list[CalendarItem] = []

    # Festivals (from borax, if enabled)
    if character.festivals_enabled:
        for festival in get_festivals_for_month(year, month):
            items.append(
                CalendarItem(
                    type="festival",
                    code=festival.code,
                    title=festival.title,
                    date=festival.date,
                    is_lunar=festival.is_lunar,
                )
            )

    # Anniversaries (from MemoryEvent)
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
    try:
        await _get_owned_character_or_404(
            db,
            character_id=character_id,
            user_id=user.id,
        )
    except CandidateWriteClientError as err:
        _raise_calendar_control_plane_error(err)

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
    from fastapi import HTTPException

    result = await db.execute(
        select(MemoryEvent).where(
            MemoryEvent.id == event_id,
            MemoryEvent.user_id == user_id,
            MemoryEvent.character_id == character_id,
        )
    )
    event = result.scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Anniversary not found")

    payload = event.content or {}
    if payload.get("kind") != "anniversary":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Anniversary not found")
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
    try:
        await _get_owned_character_or_404(
            db,
            character_id=character_id,
            user_id=user.id,
        )
    except CandidateWriteClientError as err:
        _raise_calendar_control_plane_error(err)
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
    try:
        await _get_owned_character_or_404(
            db,
            character_id=character_id,
            user_id=user.id,
        )
    except CandidateWriteClientError as err:
        _raise_calendar_control_plane_error(err)
    event = await _get_user_anniversary_event(db, user.id, character_id, event_id)
    await db.delete(event)
    await db.commit()
