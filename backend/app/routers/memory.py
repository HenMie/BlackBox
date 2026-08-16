import logging
import re as _re
import uuid
from collections.abc import Awaitable, Callable
from typing import NoReturn

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sse_starlette import EventSourceResponse
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.constants import JobStatus
from app.db import get_db
from app.deps import get_current_user
from app.models.ai_character import AICharacter
from app.models.memory_config import MemoryVisibilityConfig
from app.models.user import User
from app.shortcuts import get_or_404
from app.schemas.memory import (
    AuditLogResponse,
    MemoryAICASUpdate,
    MemoryHealthResponse,
    MemoryPaginatedResponse,
    MemoryRecordCreate,
    MemoryRecordResponse,
    MemoryRecordUpdate,
    MemoryRebuildEstimate,
    MemoryRebuildJobResponse,
    MemoryRebuildRequest,
    MemoryRebuildStatusResponse,
    VectorPaginatedResponse,
    VectorRecordResponse,
    VisibilityConfigResponse,
    VisibilityConfigUpdate,
    WritebackStatusResponse,
)
from app.schemas.table_fill import (
    AutoFillConfigResponse,
    AutoFillConfigUpsert,
    BlockReorderRequest,
    TableFillApplyRequest,
    TableFillApplyResult,
    TableFillSchemeBlockCreate,
    TableFillSchemeBlockResponse,
    TableFillSchemeBlockUpdate,
    TableFillSchemeCreate,
    TableFillSchemeResponse,
    TableFillSchemeUpdate,
    TableFillRequest,
    TableFillResponse,
)
from app.schemas.table_scheme import (
    TableSchemeCreate,
    TableSchemeResponse,
    TableSchemeUpdate,
)
from app.services.table_fill import (
    apply_fill_instructions,
    create_block,
    create_table_fill_scheme,
    delete_block,
    delete_table_fill_scheme,
    duplicate_table_fill_scheme,
    generate_fill_instructions,
    get_auto_fill_config,
    list_table_fill_schemes,
    reorder_blocks,
    update_block,
    update_table_fill_scheme,
    upsert_auto_fill_config,
)
from app.services.table_scheme import (
    create_table_scheme as create_table_scheme_svc,
    delete_table_scheme as delete_table_scheme_svc,
    duplicate_table_scheme as duplicate_table_scheme_svc,
    list_table_schemes as list_table_schemes_svc,
    update_table_scheme as update_table_scheme_svc,
)
from app.services.memory import (
    ai_cas_update_record,
    clear_character_vectors,
    create_record,
    delete_record,
    get_model_class,
    list_audit_logs,
    list_character_vectors,
    list_character_vectors_page,
    list_records,
    search_records,
    user_update_record,
)
from app.services.memory_health import get_memory_health_summary
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    get_candidate_memory_rebuild_active,
    get_candidate_memory_rebuild_estimate,
    get_candidate_memory_rebuild_status,
    materialize_candidate_character_not_found_detail,
    materialize_candidate_memory_table_fill_block_not_found_detail,
    materialize_candidate_memory_table_fill_scheme_not_found_detail,
    materialize_candidate_memory_rebuild_cancel_not_found_error,
    materialize_candidate_memory_rebuild_start_conflict_error,
    materialize_candidate_memory_rebuild_start_enqueue_failure_error,
    materialize_candidate_memory_rebuild_status_not_found_error,
    orchestrate_candidate_memory_rebuild_cancel,
    orchestrate_candidate_memory_rebuild_start,
    preflight_candidate_memory_table_fill_auto_config_upsert,
    preflight_candidate_memory_vector_clear,
    preflight_candidate_memory_table_scheme_create,
    preflight_candidate_memory_table_scheme_delete,
    preflight_candidate_memory_table_scheme_duplicate,
    preflight_candidate_memory_table_scheme_update,
    preflight_candidate_memory_table_fill_scheme_block_create,
    preflight_candidate_memory_table_fill_scheme_block_delete,
    preflight_candidate_memory_table_fill_scheme_block_reorder,
    preflight_candidate_memory_table_fill_scheme_block_update,
    preflight_candidate_memory_table_fill_scheme_create,
    preflight_candidate_memory_table_fill_scheme_update,
    rust_candidate_write_enabled,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/memory", tags=["memory"])

_TABLE_NAME_RE = _re.compile(r'^[a-zA-Z_][a-zA-Z0-9_]{0,99}$')

_VECTOR_PREVIEW_CHARS = 180


def _build_vector_preview(content: str | None, max_chars: int = _VECTOR_PREVIEW_CHARS) -> str:
    text = (content or "").replace("\n", " ").strip()
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rstrip() + "…"


def _normalize_source_message_ids(raw_ids) -> list[str] | None:
    if isinstance(raw_ids, list):
        return [str(v) for v in raw_ids]
    if isinstance(raw_ids, tuple):
        return [str(v) for v in raw_ids]
    return None


def _serialize_vector_record(record) -> dict:
    return {
        "id": record.id,
        "content": record.content,
        "source_type": record.source_type,
        "chunk_metadata": record.chunk_metadata,
        "user_profile_id": record.user_profile_id,
        "source_message_ids": _normalize_source_message_ids(record.source_message_ids),
        "content_preview": _build_vector_preview(record.content),
        "created_at": record.created_at,
    }


def _validate_table(table_name: str):
    """Return the ORM model class for a table name.

    Builtin tables return their dedicated model; custom tables return MemoryGeneric.
    Rejects malformed table names (empty, too long, special characters).
    """
    if not _TABLE_NAME_RE.match(table_name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid table name format: {table_name}",
        )
    return get_model_class(table_name)


def _raise_memory_rebuild_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _raise_memory_rebuild_emitter_disabled() -> NoReturn:
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Python memory rebuild emitter disabled",
    )


def _raise_memory_control_plane_error(err: CandidateWriteClientError) -> None:
    detail = None
    if isinstance(err.body, dict):
        detail = err.body.get("error") or err.body.get("detail")
    raise HTTPException(
        status_code=err.status_code or status.HTTP_502_BAD_GATEWAY,
        detail=detail or str(err),
    )


def _validate_memory_rebuild_http_error_detail(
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
    return _validate_memory_rebuild_http_error_detail(
        payload,
        error_message="Rust character not-found response validation failed",
    )


async def _ensure_owned_character_exists(
    db: AsyncSession,
    *,
    character_id: uuid.UUID,
    user_id: uuid.UUID,
) -> None:
    if not rust_candidate_write_enabled():
        await get_or_404(db, AICharacter, id=character_id, user_id=user_id)
        return

    result = await db.execute(
        select(AICharacter).where(AICharacter.id == character_id, AICharacter.user_id == user_id)
    )
    if result.scalar_one_or_none() is not None:
        return

    try:
        status_code, detail = await _materialize_character_not_found_detail()
    except CandidateWriteClientError as err:
        _raise_memory_control_plane_error(err)
    raise HTTPException(status_code=status_code, detail=detail)


async def _materialize_memory_rebuild_start_conflict_detail() -> tuple[int, str]:
    payload = await materialize_candidate_memory_rebuild_start_conflict_error()
    return _validate_memory_rebuild_http_error_detail(
        payload,
        error_message="Rust memory rebuild start-conflict response validation failed",
    )


async def _materialize_memory_rebuild_status_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_memory_rebuild_status_not_found_error()
    return _validate_memory_rebuild_http_error_detail(
        payload,
        error_message="Rust memory rebuild status-not-found response validation failed",
    )


async def _materialize_memory_rebuild_cancel_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_memory_rebuild_cancel_not_found_error()
    return _validate_memory_rebuild_http_error_detail(
        payload,
        error_message="Rust memory rebuild cancel-not-found response validation failed",
    )


async def _materialize_memory_rebuild_start_enqueue_failure_detail() -> tuple[int, str]:
    payload = await materialize_candidate_memory_rebuild_start_enqueue_failure_error()
    return _validate_memory_rebuild_http_error_detail(
        payload,
        error_message="Rust memory rebuild start-enqueue-failure response validation failed",
    )


async def _materialize_memory_table_fill_scheme_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_memory_table_fill_scheme_not_found_detail()
    return _validate_memory_rebuild_http_error_detail(
        payload,
        error_message="Rust memory table-fill scheme not-found response validation failed",
    )


async def _materialize_memory_table_fill_block_not_found_detail() -> tuple[int, str]:
    payload = await materialize_candidate_memory_table_fill_block_not_found_detail()
    return _validate_memory_rebuild_http_error_detail(
        payload,
        error_message="Rust memory table-fill block not-found response validation failed",
    )


async def _raise_materialized_memory_http_error(
    materialize: Callable[[], Awaitable[tuple[int, str]]],
) -> NoReturn:
    try:
        status_code, detail = await materialize()
    except CandidateWriteClientError as err:
        _raise_memory_control_plane_error(err)
    raise HTTPException(status_code=status_code, detail=detail)


async def _maybe_raise_table_fill_generate_not_found(detail: str) -> None:
    if not rust_candidate_write_enabled():
        return
    if detail in {"Character not found", "Ai Character not found"}:
        await _raise_materialized_memory_http_error(
            _materialize_character_not_found_detail
        )
    elif detail == "Scheme not found":
        await _raise_materialized_memory_http_error(
            _materialize_memory_table_fill_scheme_not_found_detail
        )


# --- Vector Management ---


@router.get("/vectors/{character_id}", response_model=list[VectorRecordResponse])
async def list_vectors(
    character_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List chat memory vectors for a character (without embedding data)."""
    await _ensure_owned_character_exists(db, character_id=character_id, user_id=user.id)
    records = await list_character_vectors(db, user.id, character_id, limit, offset)
    return [_serialize_vector_record(record) for record in records]


@router.get("/vectors/{character_id}/page", response_model=VectorPaginatedResponse)
async def list_vectors_page(
    character_id: uuid.UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    source_type: str | None = Query(default=None),
    q: str | None = Query(default=None),
    order: str = Query(default="desc", pattern=r"^(asc|desc)$"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List chat memory vectors with pagination and optional filters."""
    await _ensure_owned_character_exists(db, character_id=character_id, user_id=user.id)
    normalized_source = (source_type or "").strip().lower()
    if normalized_source in {"", "all"}:
        normalized_source = ""
    records, total = await list_character_vectors_page(
        db,
        user.id,
        character_id,
        limit=limit,
        offset=offset,
        source_type=normalized_source or None,
        keyword=q,
        order=order,
    )
    items = [_serialize_vector_record(record) for record in records]
    return VectorPaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.delete("/vectors/{character_id}", status_code=status.HTTP_204_NO_CONTENT)
async def clear_vectors(
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete all chat memory vectors for a character and reset its embedding lock."""
    await _ensure_owned_character_exists(db, character_id=character_id, user_id=user.id)
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_vector_clear(
                user_id=user.id,
                character_id=character_id,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    await clear_character_vectors(db, user.id, character_id)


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
            prompt_text=body.prompt_text,
            scheme_id=body.scheme_id,
            context_depth=body.context_depth,
            table_scheme_id=body.table_scheme_id,
        )
        return result
    except ValueError as e:
        await _maybe_raise_table_fill_generate_not_found(str(e))
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception:
        logger.exception("Table fill generation failed")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Table fill generation failed")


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
    except Exception:
        logger.exception("Table fill apply failed")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Table fill apply failed")


@router.get("/table-fill/schemes", response_model=list[TableFillSchemeResponse])
async def get_table_fill_schemes(
    locale: str | None = None,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_table_fill_schemes(db, user.id, locale=locale)


@router.post(
    "/table-fill/schemes",
    response_model=TableFillSchemeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_table_fill_scheme(
    body: TableFillSchemeCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    blocks_data = None
    if body.blocks:
        blocks_data = [b.model_dump() for b in body.blocks]
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_fill_scheme_create(
                user_id=user.id,
                name=body.name,
                prompt_text=body.prompt_text,
                temperature=body.temperature,
                blocks=blocks_data,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    return await create_table_fill_scheme(
        db, user.id, body.name, body.prompt_text,
        temperature=body.temperature, blocks_data=blocks_data,
    )


@router.patch("/table-fill/schemes/{scheme_id}", response_model=TableFillSchemeResponse)
async def edit_table_fill_scheme(
    scheme_id: uuid.UUID,
    body: TableFillSchemeUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    update_fields = list(body.model_dump(exclude_unset=True).keys())
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_fill_scheme_update(
                user_id=user.id,
                scheme_id=scheme_id,
                update_fields=update_fields,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    try:
        scheme = await update_table_fill_scheme(
            db,
            user.id,
            scheme_id,
            name=body.name,
            prompt_text=body.prompt_text,
            temperature=body.temperature,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    if not scheme:
        if rust_candidate_write_enabled():
            await _raise_materialized_memory_http_error(
                _materialize_memory_table_fill_scheme_not_found_detail
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheme not found")
    return scheme


@router.delete("/table-fill/schemes/{scheme_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_table_fill_scheme(
    scheme_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        deleted = await delete_table_fill_scheme(db, user.id, scheme_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    if not deleted:
        if rust_candidate_write_enabled():
            await _raise_materialized_memory_http_error(
                _materialize_memory_table_fill_scheme_not_found_detail
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheme not found")


@router.post(
    "/table-fill/schemes/{scheme_id}/duplicate",
    response_model=TableFillSchemeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def duplicate_scheme(
    scheme_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    duplicated = await duplicate_table_fill_scheme(db, user.id, scheme_id)
    if not duplicated:
        if rust_candidate_write_enabled():
            await _raise_materialized_memory_http_error(
                _materialize_memory_table_fill_scheme_not_found_detail
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheme not found")
    return duplicated


# --- Table Schemes ---


@router.get("/table-schemes", response_model=list[TableSchemeResponse])
async def get_table_schemes(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await list_table_schemes_svc(db, user.id)


@router.post(
    "/table-schemes",
    response_model=TableSchemeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_table_scheme(
    body: TableSchemeCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tables_data = {k: v.model_dump() for k, v in body.tables.items()} if body.tables else {}
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_scheme_create(
                user_id=user.id,
                name=body.name,
                description=body.description,
                tables=tables_data,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    return await create_table_scheme_svc(
        db, user.id, body.name,
        description=body.description,
        tables=tables_data,
    )


@router.patch("/table-schemes/{scheme_id}", response_model=TableSchemeResponse)
async def edit_table_scheme(
    scheme_id: uuid.UUID,
    body: TableSchemeUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    tables_data = None
    if body.tables is not None:
        tables_data = {k: v.model_dump() for k, v in body.tables.items()}
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_scheme_update(
                user_id=user.id,
                scheme_id=scheme_id,
                update_fields=list(body.model_dump(exclude_unset=True).keys()),
                name=body.name,
                description=body.description,
                tables=tables_data,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    return await update_table_scheme_svc(
        db, user.id, scheme_id,
        name=body.name,
        description=body.description,
        tables=tables_data,
    )


@router.delete("/table-schemes/{scheme_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_table_scheme(
    scheme_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_scheme_delete(
                user_id=user.id,
                scheme_id=scheme_id,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    await delete_table_scheme_svc(db, user.id, scheme_id)


@router.post(
    "/table-schemes/{scheme_id}/duplicate",
    response_model=TableSchemeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def duplicate_table_scheme_endpoint(
    scheme_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_scheme_duplicate(
                user_id=user.id,
                scheme_id=scheme_id,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    return await duplicate_table_scheme_svc(db, user.id, scheme_id)


# --- Auto Fill Config ---


@router.get("/table-fill/auto-config/{character_id}", response_model=AutoFillConfigResponse | None)
async def get_auto_fill_config_endpoint(
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_owned_character_exists(db, character_id=character_id, user_id=user.id)
    config = await get_auto_fill_config(db, user.id, character_id)
    return config


@router.put("/table-fill/auto-config/{character_id}", response_model=AutoFillConfigResponse)
async def upsert_auto_fill_config_endpoint(
    character_id: uuid.UUID,
    body: AutoFillConfigUpsert,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_owned_character_exists(db, character_id=character_id, user_id=user.id)
    table_configs_raw = {
        k: v.model_dump() for k, v in body.table_configs.items()
    } if body.table_configs else {}
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_fill_auto_config_upsert(
                user_id=user.id,
                character_id=character_id,
                enabled=body.enabled,
                scheme_id=body.scheme_id,
                table_scheme_id=body.table_scheme_id,
                context_depth=body.context_depth,
                update_frequency=body.update_frequency,
                table_configs=table_configs_raw,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    config = await upsert_auto_fill_config(
        db, user.id, character_id,
        enabled=body.enabled,
        scheme_id=body.scheme_id,
        table_scheme_id=body.table_scheme_id,
        context_depth=body.context_depth,
        update_frequency=body.update_frequency,
        table_configs=table_configs_raw,
    )
    return config


# --- Table Fill Scheme Blocks ---


@router.post(
    "/table-fill/schemes/{scheme_id}/blocks",
    response_model=TableFillSchemeBlockResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_block(
    scheme_id: uuid.UUID,
    body: TableFillSchemeBlockCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_fill_scheme_block_create(
                user_id=user.id,
                scheme_id=scheme_id,
                role=body.role,
                title=body.title,
                content=body.content,
                enabled=body.enabled,
                order_no=body.order_no,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    try:
        block = await create_block(
            db, user.id, scheme_id,
            role=body.role, title=body.title, content=body.content,
            enabled=body.enabled, order_no=body.order_no,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    if not block:
        if rust_candidate_write_enabled():
            await _raise_materialized_memory_http_error(
                _materialize_memory_table_fill_scheme_not_found_detail
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheme not found")
    return block


@router.patch(
    "/table-fill/schemes/blocks/{block_id}",
    response_model=TableFillSchemeBlockResponse,
)
async def edit_block(
    block_id: uuid.UUID,
    body: TableFillSchemeBlockUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    update_payload = body.model_dump(exclude_unset=True)
    update_fields = list(update_payload.keys())
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_fill_scheme_block_update(
                user_id=user.id,
                block_id=block_id,
                update_fields=update_fields,
                role=body.role,
                title=body.title,
                content=body.content,
                enabled=body.enabled,
                order_no=body.order_no,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    try:
        block = await update_block(
            db, user.id, block_id,
            role=body.role, title=body.title, content=body.content,
            enabled=body.enabled, order_no=body.order_no,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    if not block:
        if rust_candidate_write_enabled():
            await _raise_materialized_memory_http_error(
                _materialize_memory_table_fill_block_not_found_detail
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Block not found")
    return block


@router.delete(
    "/table-fill/schemes/blocks/{block_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_block(
    block_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_fill_scheme_block_delete(
                user_id=user.id,
                block_id=block_id,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    try:
        deleted = await delete_block(db, user.id, block_id)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    if not deleted:
        if rust_candidate_write_enabled():
            await _raise_materialized_memory_http_error(
                _materialize_memory_table_fill_block_not_found_detail
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Block not found")


@router.post("/table-fill/schemes/{scheme_id}/blocks/reorder")
async def reorder_scheme_blocks(
    scheme_id: uuid.UUID,
    body: BlockReorderRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if rust_candidate_write_enabled():
        try:
            await preflight_candidate_memory_table_fill_scheme_block_reorder(
                user_id=user.id,
                scheme_id=scheme_id,
                block_ids=body.block_ids,
            )
        except CandidateWriteClientError as err:
            _raise_memory_control_plane_error(err)
    try:
        success = await reorder_blocks(db, user.id, scheme_id, body.block_ids)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))
    if not success:
        if rust_candidate_write_enabled():
            await _raise_materialized_memory_http_error(
                _materialize_memory_table_fill_scheme_not_found_detail
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scheme not found")
    return {"ok": True}


# --- Memory CRUD ---


@router.get("/health/{character_id}", response_model=MemoryHealthResponse)
async def get_memory_health(
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _ensure_owned_character_exists(db, character_id=character_id, user_id=user.id)
    return await get_memory_health_summary(db, user.id, character_id)


@router.get("/audit-log/{character_id}", response_model=list[AuditLogResponse])
async def get_audit_log(
    character_id: uuid.UUID,
    table_name: str | None = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    logs = await list_audit_logs(db, user.id, character_id, table_name, limit, offset)
    return logs


# --- Visibility Config (5.4) ---
# NOTE: These routes MUST be defined before the generic /{table_name}/ routes
# to prevent FastAPI from matching "visibility" as a table_name parameter.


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
        .order_by(MemoryVisibilityConfig.table_name)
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

    if body.visible is not None:
        config.visible = body.visible

    await db.commit()
    await db.refresh(config)
    return config


# --- Memory Rebuild (must come before generic /{table_name}/ routes) ---


@router.get("/rebuild/{character_id}/estimate", response_model=MemoryRebuildEstimate)
async def get_rebuild_estimate_endpoint(
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return rebuild estimate (conversation count, message count)."""
    if rust_candidate_write_enabled():
        try:
            return await get_candidate_memory_rebuild_estimate(
                user_id=user.id,
                character_id=character_id,
            )
        except CandidateWriteClientError as err:
            _raise_memory_rebuild_control_plane_error(err)

    await _ensure_owned_character_exists(db, character_id=character_id, user_id=user.id)
    from app.services.memory_rebuild import get_rebuild_estimate
    result = await get_rebuild_estimate(db, user.id, character_id)
    return result


@router.post(
    "/rebuild/{character_id}",
    response_model=MemoryRebuildJobResponse,
    status_code=status.HTTP_201_CREATED,
)
async def start_rebuild(
    character_id: uuid.UUID,
    body: MemoryRebuildRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Start a memory rebuild job with atomic concurrency guard."""
    if rust_candidate_write_enabled():
        try:
            payload = await orchestrate_candidate_memory_rebuild_start(
                user_id=user.id,
                character_id=character_id,
                mode=body.mode,
                start_from=body.start_from,
            )
        except CandidateWriteClientError as err:
            _raise_memory_rebuild_control_plane_error(err)
        return MemoryRebuildJobResponse(
            job_id=payload["job_id"],
            status=payload["status"],
            mode=payload.get("mode", body.mode),
        )

    if not get_settings().PYTHON_MEMORY_REBUILD_EMITTER_ENABLED:
        _raise_memory_rebuild_emitter_disabled()

    if rust_candidate_write_enabled():
        try:
            payload = await orchestrate_candidate_memory_rebuild_start(
                user_id=user.id,
                character_id=character_id,
                mode=body.mode,
                start_from=body.start_from,
            )
        except CandidateWriteClientError as err:
            _raise_memory_rebuild_control_plane_error(err)
    else:
        await _ensure_owned_character_exists(db, character_id=character_id, user_id=user.id)
        payload = {
            "character_id": str(character_id),
            "mode": body.mode,
            "start_from": body.start_from if body.start_from is not None else 0,
        }

    from app.models.token_usage import AsyncJob
    from sqlalchemy import text as _text

    # Advisory lock to serialize concurrent requests for the same character
    lock_key = int.from_bytes(
        (str(user.id) + str(character_id)).encode()[:8], "big"
    ) & 0x7FFFFFFFFFFFFFFF
    await db.execute(_text("SELECT pg_advisory_xact_lock(:key)").bindparams(key=lock_key))

    # Check for existing active rebuild job
    active_stmt = (
        select(AsyncJob)
        .where(
            AsyncJob.job_type == "memory_rebuild",
            AsyncJob.status.in_([JobStatus.PENDING, JobStatus.RUNNING]),
            AsyncJob.user_id == user.id,
            _text("payload->>'character_id' = :cid").bindparams(cid=str(character_id)),
        )
        .limit(1)
    )
    existing = (await db.execute(active_stmt)).scalar_one_or_none()
    if existing:
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_memory_rebuild_start_conflict_detail()
            except CandidateWriteClientError as err:
                _raise_memory_rebuild_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A rebuild job is already active for this character",
        )

    # Create AsyncJob
    job = AsyncJob(
        user_id=user.id,
        job_type="memory_rebuild",
        status=JobStatus.PENDING,
        payload=payload,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    # Enqueue TaskIQ task
    try:
        from app.services.memory_rebuild import memory_rebuild_task

        await memory_rebuild_task.kiq(
            user_id=str(user.id),
            character_id=str(character_id),
            job_id=str(job.id),
            mode=body.mode,
            start_from=body.start_from if body.start_from is not None else 0,
        )
        logger.info("Rebuild task enqueued: job_id=%s, mode=%s", job.id, body.mode)
    except Exception as e:
        logger.error("Failed to enqueue rebuild task: %s", e)
        job.status = JobStatus.FAILED
        job.error_message = f"Failed to enqueue: {e}"
        await db.commit()
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_memory_rebuild_start_enqueue_failure_detail()
            except CandidateWriteClientError as err:
                _raise_memory_rebuild_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to start rebuild job",
        )

    return MemoryRebuildJobResponse(
        job_id=job.id, status=job.status, mode=body.mode,
    )


@router.get("/rebuild/{character_id}/active", response_model=MemoryRebuildStatusResponse | None)
async def get_active_rebuild_job(
    character_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return the latest rebuild job for this character (active or recently finished)."""
    if rust_candidate_write_enabled():
        try:
            return await get_candidate_memory_rebuild_active(
                user_id=user.id,
                character_id=character_id,
            )
        except CandidateWriteClientError as err:
            _raise_memory_rebuild_control_plane_error(err)

    from app.models.token_usage import AsyncJob
    from sqlalchemy import text as _text

    await _ensure_owned_character_exists(db, character_id=character_id, user_id=user.id)

    result = await db.execute(
        select(AsyncJob)
        .where(
            AsyncJob.job_type == "memory_rebuild",
            AsyncJob.user_id == user.id,
            _text("payload->>'character_id' = :cid").bindparams(cid=str(character_id)),
        )
        .order_by(AsyncJob.created_at.desc())
        .limit(1)
    )
    job = result.scalar_one_or_none()
    if not job:
        return None

    payload = job.payload or {}
    progress = None
    result_data = None
    if job.status == JobStatus.RUNNING and isinstance(job.result, dict) and "stage" in job.result:
        progress = job.result
    elif job.status in (JobStatus.COMPLETED, JobStatus.CANCELLED, JobStatus.FAILED):
        result_data = job.result if isinstance(job.result, dict) else None

    safe_error: str | None = None
    if job.error_message:
        err_lower = (job.error_message or "").lower()
        if "connection" in err_lower or "timeout" in err_lower or "unreachable" in err_lower:
            safe_error = "Embedding service connection failed. Please check your model preset configuration and try again."
        elif "no model configured" in err_lower:
            safe_error = "No embedding model configured. Please set up an embedding model in settings."
        elif "api key" in err_lower or "401" in err_lower or "403" in err_lower:
            safe_error = "Embedding API authentication failed. Please check your API key."
        elif "rate limit" in err_lower or "429" in err_lower:
            safe_error = "Embedding API rate limit exceeded. Please wait a moment and try again."
        else:
            safe_error = "Memory rebuild failed. Please try again or contact support."

    return MemoryRebuildStatusResponse(
        job_id=job.id,
        status=job.status,
        mode=payload.get("mode", "unknown"),
        progress=progress,
        result=result_data,
        error=safe_error,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("/rebuild/{character_id}/status/{job_id}", response_model=MemoryRebuildStatusResponse)
async def get_rebuild_status(
    character_id: uuid.UUID,
    job_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Query rebuild job progress."""
    if rust_candidate_write_enabled():
        try:
            return await get_candidate_memory_rebuild_status(
                user_id=user.id,
                character_id=character_id,
                job_id=job_id,
            )
        except CandidateWriteClientError as err:
            if err.status_code == status.HTTP_404_NOT_FOUND:
                try:
                    status_code, detail = await _materialize_memory_rebuild_status_not_found_detail()
                except CandidateWriteClientError as materialize_err:
                    _raise_memory_rebuild_control_plane_error(materialize_err)
                raise HTTPException(status_code=status_code, detail=detail)
            _raise_memory_rebuild_control_plane_error(err)

    from app.models.token_usage import AsyncJob
    from sqlalchemy import text as _text

    result = await db.execute(
        select(AsyncJob).where(
            AsyncJob.id == job_id,
            AsyncJob.user_id == user.id,
            AsyncJob.job_type == "memory_rebuild",
            _text("payload->>'character_id' = :cid").bindparams(cid=str(character_id)),
        )
    )
    job = result.scalar_one_or_none()
    if not job or (job.payload or {}).get("character_id") != str(character_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    payload = job.payload or {}
    progress = None
    result_data = None
    if job.status == JobStatus.RUNNING and isinstance(job.result, dict) and "stage" in job.result:
        progress = job.result
    elif job.status in (JobStatus.COMPLETED, JobStatus.CANCELLED, JobStatus.FAILED):
        result_data = job.result if isinstance(job.result, dict) else None

    # Categorize error message - provide useful info without leaking internals
    safe_error: str | None = None
    if job.error_message:
        err_lower = (job.error_message or "").lower()
        if "connection" in err_lower or "timeout" in err_lower or "unreachable" in err_lower:
            safe_error = "Embedding service connection failed. Please check your model preset configuration and try again."
        elif "no model configured" in err_lower:
            safe_error = "No embedding model configured. Please set up an embedding model in settings."
        elif "api key" in err_lower or "401" in err_lower or "403" in err_lower:
            safe_error = "Embedding API authentication failed. Please check your API key."
        elif "rate limit" in err_lower or "429" in err_lower:
            safe_error = "Embedding API rate limit exceeded. Please wait a moment and try again."
        else:
            safe_error = "Memory rebuild failed. Please try again or contact support."

    return MemoryRebuildStatusResponse(
        job_id=job.id,
        status=job.status,
        mode=payload.get("mode", "unknown"),
        progress=progress,
        result=result_data,
        error=safe_error,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.post("/rebuild/{character_id}/cancel/{job_id}", status_code=status.HTTP_200_OK)
async def cancel_rebuild(
    character_id: uuid.UUID,
    job_id: uuid.UUID,
    discard: bool = False,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Cancel a running rebuild job. If discard=True, also wipe all memory."""
    from app.models.token_usage import AsyncJob

    if rust_candidate_write_enabled():
        try:
            updated_payload = await orchestrate_candidate_memory_rebuild_cancel(
                user_id=user.id,
                character_id=character_id,
                job_id=job_id,
                discard=discard,
            )
        except CandidateWriteClientError as err:
            _raise_memory_rebuild_control_plane_error(err)

        if (
            isinstance(updated_payload, dict)
            and updated_payload.get("ok") is True
            and set(updated_payload.keys()).issubset({"ok", "discard"})
        ):
            return {
                "ok": True,
                "discard": bool(updated_payload.get("discard", discard)),
            }
    else:
        job = (
            await db.execute(
                select(AsyncJob).where(
                    AsyncJob.id == job_id,
                    AsyncJob.user_id == user.id,
                    AsyncJob.job_type == "memory_rebuild",
                )
            )
        ).scalar_one_or_none()
        if not job:
            if rust_candidate_write_enabled():
                try:
                    status_code, detail = await _materialize_memory_rebuild_cancel_not_found_detail()
                except CandidateWriteClientError as err:
                    _raise_memory_rebuild_control_plane_error(err)
                raise HTTPException(status_code=status_code, detail=detail)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job not found or not cancellable",
            )

        updated_payload = dict(job.payload or {})
        if job.status not in (JobStatus.PENDING, JobStatus.RUNNING):
            if rust_candidate_write_enabled():
                try:
                    status_code, detail = await _materialize_memory_rebuild_cancel_not_found_detail()
                except CandidateWriteClientError as err:
                    _raise_memory_rebuild_control_plane_error(err)
                raise HTTPException(status_code=status_code, detail=detail)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job not found or not cancellable",
            )
        if (job.payload or {}).get("character_id") != str(character_id):
            if rust_candidate_write_enabled():
                try:
                    status_code, detail = await _materialize_memory_rebuild_cancel_not_found_detail()
                except CandidateWriteClientError as err:
                    _raise_memory_rebuild_control_plane_error(err)
                raise HTTPException(status_code=status_code, detail=detail)
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job not found or not cancellable",
            )
        if discard:
            updated_payload["cancel_discard"] = True

    result = await db.execute(
        update(AsyncJob)
        .where(
            AsyncJob.id == job_id,
            AsyncJob.user_id == user.id,
            AsyncJob.job_type == "memory_rebuild",
            AsyncJob.status.in_([JobStatus.PENDING, JobStatus.RUNNING]),
        )
        .values(status=JobStatus.CANCELLED, payload=updated_payload)
    )
    if result.rowcount != 1:
        if rust_candidate_write_enabled():
            try:
                status_code, detail = await _materialize_memory_rebuild_cancel_not_found_detail()
            except CandidateWriteClientError as err:
                _raise_memory_rebuild_control_plane_error(err)
            raise HTTPException(status_code=status_code, detail=detail)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found or not cancellable",
        )

    await db.commit()

    return {"ok": True, "discard": discard}


# --- Writeback Status ---


@router.get(
    "/writeback-status/{message_id}",
    response_model=WritebackStatusResponse,
)
async def get_writeback_status(
    message_id: str,
    user: User = Depends(get_current_user),
):
    """Poll writeback task progress from Redis."""
    import json as _json
    from app.redis import redis_client

    key = f"memory_writeback:{user.id}:{message_id}"
    try:
        raw = await redis_client.get(key)
    except Exception as e:
        logger.warning("Writeback status read failed for %s: %s", key, e)
        raise HTTPException(status_code=404, detail="No writeback status found") from e
    if not raw:
        raise HTTPException(status_code=404, detail="No writeback status found")
    try:
        data = _json.loads(raw)
        return WritebackStatusResponse(**data)
    except Exception as e:
        logger.warning("Writeback status parse failed for %s: %s", key, e)
        raise HTTPException(status_code=404, detail="No writeback status found") from e


@router.get(
    "/{character_id}/writeback-status/{message_id}",
    response_model=WritebackStatusResponse,
    deprecated=True,
)
async def get_writeback_status_with_character(
    character_id: uuid.UUID,
    message_id: str,
    user: User = Depends(get_current_user),
):
    """Backward-compatible writeback status endpoint."""
    _ = character_id
    return await get_writeback_status(message_id, user)


@router.get("/writeback-progress/{message_id}")
async def stream_writeback_progress(
    message_id: str,
    user: User = Depends(get_current_user),
):
    """SSE stream for real-time writeback task progress.

    Subscribes to a Redis Pub/Sub channel that the writeback task
    publishes to.  The subscription is established *before* reading the
    snapshot key so that no events are lost in the gap between the two
    operations.  The frontend already deduplicates by step name, so a
    replayed snapshot that also arrives via Pub/Sub is harmless.
    """
    import asyncio
    import json as _json

    from app.redis import redis_client

    user_id = str(user.id)
    channel = f"writeback_progress:{user_id}:{message_id}"
    key = f"memory_writeback:{user_id}:{message_id}"

    async def _event_generator():
        # 1. Subscribe first — guarantees no events are missed
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(channel)

        try:
            # 2. Replay latest snapshot (in case we connected late)
            try:
                existing = await redis_client.get(key)
                if existing:
                    data = _json.loads(existing)
                    yield {"event": "writeback_progress", "data": _json.dumps(data, ensure_ascii=False)}
                    if data.get("step") == "done":
                        return
            except Exception:
                pass

            # 3. Consume Pub/Sub for live updates
            loop = asyncio.get_running_loop()
            deadline = loop.time() + 120  # 2-min timeout
            while loop.time() < deadline:
                msg = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=2.0,
                )
                if msg and msg["type"] == "message":
                    try:
                        data = _json.loads(msg["data"])
                    except Exception:
                        continue
                    yield {
                        "event": "writeback_progress",
                        "data": _json.dumps(data, ensure_ascii=False),
                    }
                    if data.get("step") == "done":
                        return
        finally:
            await pubsub.unsubscribe(channel)
            await pubsub.aclose()

    return EventSourceResponse(
        _event_generator(),
        ping=10,
        headers={"X-Accel-Buffering": "no"},
    )


# --- Generic table CRUD (must come after /visibility/ and /rebuild/ routes) ---


@router.get("/{table_name}/{character_id}/search", response_model=list[MemoryRecordResponse])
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


@router.get("/{table_name}/{character_id}", response_model=MemoryPaginatedResponse)
async def list_memory_records(
    table_name: str,
    character_id: uuid.UUID,
    limit: int = Query(20, ge=1, le=9999),
    offset: int = Query(0, ge=0),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    model_cls = _validate_table(table_name)
    records, total = await list_records(
        db, model_cls, user.id, character_id,
        table_name=table_name, limit=limit, offset=offset,
    )
    return MemoryPaginatedResponse(items=records, total=total, limit=limit, offset=offset)


@router.post("/{table_name}/{character_id}", status_code=status.HTTP_201_CREATED, response_model=MemoryRecordResponse)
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


@router.patch("/{table_name}/{record_id}", response_model=MemoryRecordResponse)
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
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
    return record


@router.post("/{table_name}/{record_id}/ai-update", response_model=MemoryRecordResponse)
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
            status_code=status.HTTP_409_CONFLICT,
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
    deleted = await delete_record(db, model_cls, record_id, user.id, table_name)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found")
