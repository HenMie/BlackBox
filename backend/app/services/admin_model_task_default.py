from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import TaskType
from app.exceptions import ConflictError
from app.models.admin_audit_log import AdminAuditLog
from app.models.model_task_default import AdminModelTaskDefault
from app.models.provider import ModelPreset
from app.schemas.model_task_default import AdminModelTaskDefaultResponse
from app.services.model_config import (
    expected_preset_type,
    get_global_model_preset,
    validate_preset_matches_task,
)
from app.services.model_preset import canonicalize_stored_preset_type
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_settings_model_preset_validation,
    rust_candidate_write_enabled,
)

TASK_TYPE_ORDER = tuple(str(task_type) for task_type in TaskType)


def _build_response(
    *,
    task_type: str,
    record: AdminModelTaskDefault | None,
    preset_name: str | None = None,
    provider: str | None = None,
    model_name: str | None = None,
    preset_type: str | None = None,
) -> AdminModelTaskDefaultResponse:
    return AdminModelTaskDefaultResponse(
        id=record.id if record else None,
        task_type=task_type,
        model_preset_id=record.model_preset_id if record else None,
        preset_name=preset_name,
        provider=provider,
        model_name=model_name,
        preset_type=preset_type,
        is_configured=record is not None,
        created_at=record.created_at if record else None,
        updated_at=record.updated_at if record else None,
    )


async def _audit(
    db: AsyncSession,
    *,
    admin_id: uuid.UUID,
    action: str,
    task_type: str,
    detail: dict,
    ip_address: str | None,
) -> None:
    db.add(
        AdminAuditLog(
            admin_id=admin_id,
            action=action,
            target_type="model_task_default",
            target_id=task_type,
            detail=detail,
            ip_address=ip_address,
        )
    )


async def list_admin_model_task_defaults(
    db: AsyncSession,
) -> list[AdminModelTaskDefaultResponse]:
    default_result = await db.execute(select(AdminModelTaskDefault))
    records = list(default_result.scalars().all())
    record_map = {record.task_type: record for record in records}

    preset_map: dict[uuid.UUID, tuple[str, str, str, str]] = {}
    preset_ids = [record.model_preset_id for record in records]
    if preset_ids:
        model_result = await db.execute(
            select(ModelPreset).where(ModelPreset.id.in_(preset_ids))
        )
        for preset in model_result.scalars().all():
            canonical_type = await canonicalize_stored_preset_type(
                preset.preset_type,
                preset.provider,
                preset.model_name,
            )
            preset_map[preset.id] = (
                preset.name,
                preset.provider,
                preset.model_name,
                canonical_type,
            )

    responses: list[AdminModelTaskDefaultResponse] = []
    for task_type in TASK_TYPE_ORDER:
        record = record_map.get(task_type)
        preset_info = preset_map.get(record.model_preset_id) if record else None
        responses.append(
            _build_response(
                task_type=task_type,
                record=record,
                preset_name=preset_info[0] if preset_info else None,
                provider=preset_info[1] if preset_info else None,
                model_name=preset_info[2] if preset_info else None,
                preset_type=preset_info[3] if preset_info else None,
            )
        )
    return responses


async def get_admin_model_task_default(
    db: AsyncSession,
    *,
    task_type: str,
) -> AdminModelTaskDefaultResponse:
    responses = await list_admin_model_task_defaults(db)
    for response in responses:
        if response.task_type == task_type:
            return response
    raise ValueError(f"Unsupported task_type: {task_type}")


async def ensure_model_preset_update_compatible_with_task_defaults(
    db: AsyncSession,
    *,
    preset_id: uuid.UUID,
    provider: str,
    model_name: str,
    preset_type: str,
) -> None:
    final_preset_type = await canonicalize_stored_preset_type(
        preset_type,
        provider,
        model_name,
    )
    result = await db.execute(
        select(AdminModelTaskDefault.task_type).where(
            AdminModelTaskDefault.model_preset_id == preset_id,
        )
    )
    task_types = list(result.scalars().all())
    for task_type in task_types:
        if rust_candidate_write_enabled():
            body = await materialize_candidate_settings_model_preset_validation(
                task_type=task_type,
                preset_type=final_preset_type,
                provider=provider,
                model_name=model_name,
            )
            compatible = body.get("compatible")
            if not isinstance(compatible, bool):
                raise CandidateWriteClientError(
                    "Rust settings-model validate-preset endpoint returned invalid compatible flag",
                    body=body,
                )
            if compatible:
                continue
            required_type = body.get("required_preset_type")
            if not isinstance(required_type, str) or not required_type:
                raise CandidateWriteClientError(
                    "Rust settings-model validate-preset endpoint returned invalid required_preset_type",
                    body=body,
                )
        else:
            required_type = expected_preset_type(task_type)
        if required_type != final_preset_type:
            raise ConflictError(
                "Preset is referenced by an admin task default for "
                f"task_type={task_type} and cannot be changed to "
                f"preset_type={final_preset_type}",
            )


async def set_admin_model_task_default(
    db: AsyncSession,
    *,
    task_type: str,
    model_preset_id: uuid.UUID,
    admin_id: uuid.UUID,
    ip_address: str | None = None,
) -> AdminModelTaskDefaultResponse:
    result = await db.execute(
        select(AdminModelTaskDefault).where(AdminModelTaskDefault.task_type == task_type)
    )
    record = result.scalar_one_or_none()

    preset = await get_global_model_preset(db, preset_id=model_preset_id)
    await validate_preset_matches_task(task_type, preset)
    preset_type = await canonicalize_stored_preset_type(
        preset.preset_type,
        preset.provider,
        preset.model_name,
    )

    if record is None:
        record = AdminModelTaskDefault(
            task_type=task_type,
            model_preset_id=preset.id,
        )
        db.add(record)
    else:
        record.model_preset_id = preset.id

    await _audit(
        db,
        admin_id=admin_id,
        action="model_task_default.update",
        task_type=task_type,
        detail={
            "task_type": task_type,
            "model_preset_id": str(preset.id),
            "name": preset.name,
            "provider": preset.provider,
            "model_name": preset.model_name,
            "preset_type": preset_type,
        },
        ip_address=ip_address,
    )
    await db.commit()
    await db.refresh(record)
    return _build_response(
        task_type=task_type,
        record=record,
        preset_name=preset.name,
        provider=preset.provider,
        model_name=preset.model_name,
        preset_type=preset_type,
    )
