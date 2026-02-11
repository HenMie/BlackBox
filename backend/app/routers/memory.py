import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import get_current_user
from app.models.memory_config import MemoryVisibilityConfig
from app.models.user import User
from app.schemas.memory import (
    AuditLogResponse,
    MemoryAICASUpdate,
    MemoryRecordCreate,
    MemoryRecordUpdate,
    VisibilityConfigResponse,
    VisibilityConfigUpdate,
)
from app.schemas.table_fill import (
    TableFillApplyRequest,
    TableFillApplyResult,
    TableFillRequest,
    TableFillResponse,
)
from app.services.table_fill import apply_fill_instructions, generate_fill_instructions
from app.services.memory import (
    VALID_TABLE_NAMES,
    ai_cas_update_record,
    create_record,
    delete_record,
    get_model_class,
    get_record,
    list_audit_logs,
    list_records,
    search_records,
    user_update_record,
)

router = APIRouter(prefix="/api/v1/memory", tags=["memory"])


def _validate_table(table_name: str):
    if table_name not in VALID_TABLE_NAMES:
        raise HTTPException(status_code=400, detail=f"Invalid table: {table_name}")
    return get_model_class(table_name)


# --- Table Fill ---


@router.post("/table-fill/generate", response_model=TableFillResponse)
async def generate_table_fill(
    body: TableFillRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await generate_fill_instructions(
            db, user.id, body.character_id,
            conversation_id=body.conversation_id,
            table_names=body.table_names,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Table fill generation failed: {str(e)}")


@router.post("/table-fill/apply", response_model=TableFillApplyResult)
async def apply_table_fill(
    body: TableFillApplyRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        result = await apply_fill_instructions(
            db, user.id, body.character_id, body.instructions,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Table fill apply failed: {str(e)}")


# --- Memory CRUD ---


@router.get("/audit-log/{character_id}", response_model=list[AuditLogResponse])
async def get_audit_log(
    character_id: uuid.UUID,
    table_name: str | None = None,
    limit: int = 50,
    offset: int = 0,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logs = await list_audit_logs(db, user.id, character_id, table_name, limit, offset)
    return logs


@router.get("/{table_name}/{character_id}/search")
async def search_memory_records(
    table_name: str,
    character_id: uuid.UUID,
    q: str = "",
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    model_cls = _validate_table(table_name)
    if not q.strip():
        return []
    records = await search_records(db, model_cls, user.id, character_id, q.strip(), table_name)
    return records


@router.get("/{table_name}/{character_id}")
async def list_memory_records(
    table_name: str,
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    model_cls = _validate_table(table_name)
    records = await list_records(db, model_cls, user.id, character_id)
    return records


@router.post("/{table_name}/{character_id}", status_code=status.HTTP_201_CREATED)
async def create_memory_record(
    table_name: str,
    character_id: uuid.UUID,
    body: MemoryRecordCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    model_cls = _validate_table(table_name)
    typed_fields = body.model_dump(exclude={"content"}, exclude_unset=True)
    record = await create_record(
        db, model_cls, user.id, character_id, body.content, table_name,
        typed_fields=typed_fields,
    )
    return record


@router.patch("/{table_name}/{record_id}")
async def update_memory_record(
    table_name: str,
    record_id: uuid.UUID,
    body: MemoryRecordUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    model_cls = _validate_table(table_name)
    typed_fields = body.model_dump(exclude={"content"}, exclude_unset=True)
    record = await user_update_record(
        db, model_cls, record_id, user.id, body.content, table_name,
        typed_fields=typed_fields,
    )
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    return record


@router.post("/{table_name}/{record_id}/ai-update")
async def ai_cas_update(
    table_name: str,
    record_id: uuid.UUID,
    body: MemoryAICASUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    model_cls = _validate_table(table_name)
    success, record = await ai_cas_update_record(
        db, model_cls, record_id, user.id,
        body.content, body.expected_version, table_name,
    )
    if not success:
        raise HTTPException(
            status_code=409,
            detail="Version conflict: record was modified by user",
        )
    return record


@router.delete("/{table_name}/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_memory_record(
    table_name: str,
    record_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    model_cls = _validate_table(table_name)
    deleted = await delete_record(db, model_cls, record_id, user.id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Record not found")


# --- Visibility Config (5.4) ---


@router.get("/visibility/{character_id}", response_model=list[VisibilityConfigResponse])
async def get_visibility_config(
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(MemoryVisibilityConfig)
        .where(
            MemoryVisibilityConfig.user_id == user.id,
            MemoryVisibilityConfig.character_id == character_id,
        )
        .order_by(MemoryVisibilityConfig.display_order)
    )
    return result.scalars().all()


@router.patch("/visibility/{character_id}/{table_name}", response_model=VisibilityConfigResponse)
async def update_visibility_config(
    character_id: uuid.UUID,
    table_name: str,
    body: VisibilityConfigUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if table_name not in VALID_TABLE_NAMES:
        raise HTTPException(status_code=400, detail=f"Invalid table: {table_name}")

    result = await db.execute(
        select(MemoryVisibilityConfig).where(
            MemoryVisibilityConfig.user_id == user.id,
            MemoryVisibilityConfig.character_id == character_id,
            MemoryVisibilityConfig.table_name == table_name,
        )
    )
    config = result.scalar_one_or_none()

    if not config:
        config = MemoryVisibilityConfig(
            user_id=user.id,
            character_id=character_id,
            table_name=table_name,
        )
        db.add(config)

    update_data = body.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(config, key, value)

    await db.commit()
    await db.refresh(config)
    return config
