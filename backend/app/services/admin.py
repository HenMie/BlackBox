import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import hash_password
from app.constants import UserRole, UserStatus
from app.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.models.admin_audit_log import AdminAuditLog
from app.models.conversation import Conversation, ChatMessage
from app.models.model_catalog import ModelCatalogModel, ModelCatalogProvider
from app.models.model_task_default import AdminModelTaskDefault
from app.models.provider import ModelPreset, UserModelProfile
from app.models.user import User
from app.schemas.model_preset import ModelPresetCreate, ModelPresetUpdate
from app.services.crypto import encrypt_api_key, make_key_hint
from app.services.model_preset import resolve_request_preset_type
from app.services.rust_candidate_write import (
    CandidateWriteClientError,
    materialize_candidate_model_preset_not_found_detail,
    rust_candidate_write_enabled,
)
from app.services.token_usage_pricing import reprice_model_preset_usage


# ── Audit Logging ─────────────────────────────────────────────────


async def _audit(
    db: AsyncSession,
    *,
    admin_id: uuid.UUID,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    detail: dict | None = None,
    ip_address: str | None = None,
) -> None:
    log = AdminAuditLog(
        admin_id=admin_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id else None,
        detail=detail,
        ip_address=ip_address,
    )
    db.add(log)


def _validate_model_preset_http_error_detail(
    payload: dict[str, object],
    *,
    error_message: str,
) -> str:
    status_code = payload.get("status_code")
    detail = payload.get("detail")
    if not isinstance(status_code, int) or not isinstance(detail, str):
        raise CandidateWriteClientError(
            error_message,
            status_code=502,
            body={"error": error_message},
        )
    return detail


async def _materialize_model_preset_not_found_detail() -> str:
    payload = await materialize_candidate_model_preset_not_found_detail()
    return _validate_model_preset_http_error_detail(
        payload,
        error_message="Rust model preset not-found response validation failed",
    )


# ── User Management ──────────────────────────────────────────────


async def list_users(
    db: AsyncSession,
    *,
    page: int = 1,
    per_page: int = 20,
    search: str | None = None,
    role: str | None = None,
    status: str | None = None,
) -> tuple[list[User], int]:
    query = select(User)
    count_query = select(func.count()).select_from(User)

    if search:
        pattern = f"%{search}%"
        filter_clause = or_(
            User.email.ilike(pattern),
            User.username.ilike(pattern),
        )
        query = query.where(filter_clause)
        count_query = count_query.where(filter_clause)

    if role:
        query = query.where(User.role == role)
        count_query = count_query.where(User.role == role)

    if status:
        query = query.where(User.status == status)
        count_query = count_query.where(User.status == status)

    total = await db.scalar(count_query) or 0

    query = query.order_by(User.created_at.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    users = list(result.scalars().all())

    return users, total


async def get_user_detail(db: AsyncSession, user_id: uuid.UUID) -> User:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFoundError("User not found")
    return user


async def create_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    username: str,
    role: str = "user",
    admin_id: uuid.UUID,
    ip_address: str | None = None,
) -> User:
    user = User(
        email=email.lower(),
        password_hash=hash_password(password),
        username=username,
        role=role,
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ConflictError("Email already registered")

    await _audit(
        db,
        admin_id=admin_id,
        action="user.create",
        target_type="user",
        target_id=user.id,
        detail={"email": email, "role": role},
        ip_address=ip_address,
    )
    await db.commit()
    await db.refresh(user)
    return user


async def update_user(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    admin_id: uuid.UUID,
    ip_address: str | None = None,
    role: str | None = None,
    status: str | None = None,
    username: str | None = None,
) -> User:
    user = await get_user_detail(db, user_id)
    changes: dict = {}

    # Guard: cannot self-modify role
    if role is not None and user_id == admin_id:
        raise ForbiddenError("Cannot change your own role")

    # Role change
    if role is not None and role != user.role:
        # Guard: cannot remove last admin
        if user.role == UserRole.ADMIN and role != UserRole.ADMIN:
            admin_count = await db.scalar(
                select(func.count()).select_from(User).where(User.role == UserRole.ADMIN)
            )
            if admin_count is not None and admin_count <= 1:
                raise ValidationError("Cannot remove the last admin")
        changes["role"] = {"from": user.role, "to": role}
        user.role = role

    # Status change
    if status is not None and status != user.status:
        # Guard: cannot disable self
        if user_id == admin_id:
            raise ForbiddenError("Cannot change your own status")
        changes["status"] = {"from": user.status, "to": status}
        user.status = status

    if username is not None:
        user.username = username

    if changes:
        action = "user.role_change" if "role" in changes else "user.status_change"
        await _audit(
            db,
            admin_id=admin_id,
            action=action,
            target_type="user",
            target_id=user_id,
            detail=changes,
            ip_address=ip_address,
        )

    await db.commit()
    await db.refresh(user)
    return user


async def delete_user(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    admin_id: uuid.UUID,
    ip_address: str | None = None,
) -> None:
    if user_id == admin_id:
        raise ForbiddenError("Cannot delete yourself")

    user = await get_user_detail(db, user_id)

    # Guard: cannot delete last admin
    if user.role == UserRole.ADMIN:
        admin_count = await db.scalar(
            select(func.count()).select_from(User).where(User.role == UserRole.ADMIN)
        )
        if admin_count is not None and admin_count <= 1:
            raise ValidationError("Cannot delete the last admin")

    await _audit(
        db,
        admin_id=admin_id,
        action="user.delete",
        target_type="user",
        target_id=user_id,
        detail={"email": user.email, "role": user.role},
        ip_address=ip_address,
    )

    await db.delete(user)
    await db.commit()


# ── Model Preset Management ───────────────────────────────────


async def _catalog_preset_values(
    db: AsyncSession,
    *,
    provider_id: str,
    model_id: str,
) -> dict[str, object]:
    result = await db.execute(
        select(ModelCatalogModel, ModelCatalogProvider)
        .join(
            ModelCatalogProvider,
            ModelCatalogProvider.provider_id == ModelCatalogModel.provider_id,
        )
        .where(
            ModelCatalogModel.provider_id == provider_id,
            ModelCatalogModel.model_id == model_id,
            ModelCatalogModel.available.is_(True),
            ModelCatalogProvider.available.is_(True),
        )
    )
    row = result.one_or_none()
    if row is None:
        raise NotFoundError("Model catalog entry not found or unavailable")
    model, provider = row
    npm = str(provider.metadata_.get("npm") or "")
    if provider_id == "openai" or "openai" in npm:
        runtime_provider = "openai"
    elif provider_id == "anthropic" or "anthropic" in npm:
        runtime_provider = "claude"
    elif provider_id in {"google", "google-vertex"} or "google" in npm:
        runtime_provider = "gemini"
    elif provider_id == "novelai":
        runtime_provider = "novelai"
    else:
        raise ValidationError(
            f"Catalog provider {provider_id} has no supported runtime adapter"
        )
    if model.max_output_tokens is None:
        raise ValidationError("Catalog model has no maximum output limit")
    pricing = model.pricing or {}
    return {
        "provider": runtime_provider,
        "base_url": provider.api_url,
        "model_name": model.model_id,
        "max_output_tokens": model.max_output_tokens,
        "capabilities": model.capabilities,
        "input_price_per_million": float(pricing.get("input") or 0),
        "cache_read_input_price_per_million": float(pricing.get("cache_read") or 0),
        "output_price_per_million": float(pricing.get("output") or 0),
    }


async def list_model_presets(
    db: AsyncSession,
    *,
    preset_type: str | None = None,
) -> list[ModelPreset]:
    canonical_filter = await resolve_request_preset_type(preset_type) if preset_type is not None else None

    result = await db.execute(
        select(ModelPreset)
        .where(ModelPreset.user_id.is_(None))
        .order_by(ModelPreset.created_at)
    )
    presets = list(result.scalars().all())

    return [
        preset
        for preset in presets
        if canonical_filter is None or preset.preset_type == canonical_filter
    ]


async def get_model_preset(
    db: AsyncSession,
    preset_id: uuid.UUID,
) -> ModelPreset:
    result = await db.execute(
        select(ModelPreset).where(
            ModelPreset.id == preset_id,
            ModelPreset.user_id.is_(None),
        )
    )
    preset = result.scalar_one_or_none()
    if not preset:
        if rust_candidate_write_enabled():
            detail = await _materialize_model_preset_not_found_detail()
            raise NotFoundError(detail)
        raise NotFoundError("Model Preset not found")

    return preset


async def create_model_preset(
    db: AsyncSession,
    *,
    body: ModelPresetCreate,
    admin_id: uuid.UUID,
    ip_address: str | None = None,
) -> ModelPreset:
    catalog_values: dict[str, object] = {}
    if body.catalog_provider_id is not None and body.catalog_model_id is not None:
        catalog_values = await _catalog_preset_values(
            db,
            provider_id=body.catalog_provider_id,
            model_id=body.catalog_model_id,
        )
    preset = ModelPreset(
        user_id=None,
        name=body.name,
        provider=str(catalog_values.get("provider", body.provider)),
        base_url=catalog_values.get("base_url", body.base_url),
        encrypted_key=encrypt_api_key(body.api_key),
        key_hint=make_key_hint(body.api_key),
        model_name=str(catalog_values.get("model_name", body.model_name)),
        catalog_provider_id=body.catalog_provider_id,
        catalog_model_id=body.catalog_model_id,
        max_output_tokens=int(catalog_values.get("max_output_tokens", body.max_output_tokens)),
        capabilities=dict(catalog_values.get("capabilities", body.capabilities)),
        is_enabled=body.is_enabled,
        preset_type=await resolve_request_preset_type(body.preset_type),
        input_price_per_million=float(
            catalog_values.get("input_price_per_million", body.input_price_per_million)
        ),
        cache_write_input_price_per_million=body.cache_write_input_price_per_million,
        cache_read_input_price_per_million=float(
            catalog_values.get(
                "cache_read_input_price_per_million",
                body.cache_read_input_price_per_million,
            )
        ),
        output_price_per_million=float(
            catalog_values.get("output_price_per_million", body.output_price_per_million)
        ),
    )
    db.add(preset)
    await db.flush()
    await reprice_model_preset_usage(db, preset)

    await _audit(
        db,
        admin_id=admin_id,
        action="model_preset.create",
        target_type="model_preset",
        target_id=preset.id,
        detail={
            "name": preset.name,
            "provider": preset.provider,
            "model_name": preset.model_name,
            "preset_type": preset.preset_type,
            "input_price_per_million": preset.input_price_per_million,
            "cache_write_input_price_per_million": preset.cache_write_input_price_per_million,
            "cache_read_input_price_per_million": preset.cache_read_input_price_per_million,
            "output_price_per_million": preset.output_price_per_million,
        },
        ip_address=ip_address,
    )

    await db.commit()
    await db.refresh(preset)
    return preset


async def update_model_preset(
    db: AsyncSession,
    *,
    preset_id: uuid.UUID,
    body: ModelPresetUpdate,
    admin_id: uuid.UUID,
    ip_address: str | None = None,
) -> ModelPreset:
    preset = await get_model_preset(db, preset_id)
    changes: dict[str, dict[str, object]] = {}

    if body.name is not None and body.name != preset.name:
        changes["name"] = {"from": preset.name, "to": body.name}
        preset.name = body.name

    if body.provider is not None and body.provider != preset.provider:
        changes["provider"] = {"from": preset.provider, "to": body.provider}
        preset.provider = body.provider

    if body.base_url is not None and body.base_url != preset.base_url:
        changes["base_url"] = {"from": preset.base_url, "to": body.base_url}
        preset.base_url = body.base_url

    if body.api_key is not None:
        preset.encrypted_key = encrypt_api_key(body.api_key)
        preset.key_hint = make_key_hint(body.api_key)
        changes["api_key"] = {"updated": True}

    if body.model_name is not None and body.model_name != preset.model_name:
        changes["model_name"] = {"from": preset.model_name, "to": body.model_name}
        preset.model_name = body.model_name

    if (
        body.max_output_tokens is not None
        and body.max_output_tokens != preset.max_output_tokens
    ):
        changes["max_output_tokens"] = {
            "from": preset.max_output_tokens,
            "to": body.max_output_tokens,
        }
        preset.max_output_tokens = body.max_output_tokens
    if body.capabilities is not None and body.capabilities != preset.capabilities:
        changes["capabilities"] = {
            "from": preset.capabilities,
            "to": body.capabilities,
        }
        preset.capabilities = dict(body.capabilities)
    if body.is_enabled is not None and body.is_enabled != preset.is_enabled:
        changes["is_enabled"] = {
            "from": preset.is_enabled,
            "to": body.is_enabled,
        }
        preset.is_enabled = body.is_enabled

    if body.preset_type is not None:
        canonical_type = await resolve_request_preset_type(body.preset_type)
        if canonical_type != preset.preset_type:
            changes["preset_type"] = {"from": preset.preset_type, "to": canonical_type}
            preset.preset_type = canonical_type

    if body.input_price_per_million is not None and body.input_price_per_million != preset.input_price_per_million:
        changes["input_price_per_million"] = {
            "from": preset.input_price_per_million,
            "to": body.input_price_per_million,
        }
        preset.input_price_per_million = body.input_price_per_million

    if (
        body.cache_write_input_price_per_million is not None
        and body.cache_write_input_price_per_million
        != preset.cache_write_input_price_per_million
    ):
        changes["cache_write_input_price_per_million"] = {
            "from": preset.cache_write_input_price_per_million,
            "to": body.cache_write_input_price_per_million,
        }
        preset.cache_write_input_price_per_million = (
            body.cache_write_input_price_per_million
        )
    if (
        body.cache_read_input_price_per_million is not None
        and body.cache_read_input_price_per_million
        != preset.cache_read_input_price_per_million
    ):
        changes["cache_read_input_price_per_million"] = {
            "from": preset.cache_read_input_price_per_million,
            "to": body.cache_read_input_price_per_million,
        }
        preset.cache_read_input_price_per_million = (
            body.cache_read_input_price_per_million
        )

    if body.output_price_per_million is not None and body.output_price_per_million != preset.output_price_per_million:
        changes["output_price_per_million"] = {
            "from": preset.output_price_per_million,
            "to": body.output_price_per_million,
        }
        preset.output_price_per_million = body.output_price_per_million

    await db.flush()
    await reprice_model_preset_usage(db, preset)

    await _audit(
        db,
        admin_id=admin_id,
        action="model_preset.update",
        target_type="model_preset",
        target_id=preset.id,
        detail=changes,
        ip_address=ip_address,
    )

    await db.commit()
    await db.refresh(preset)
    return preset


async def delete_model_preset(
    db: AsyncSession,
    *,
    preset_id: uuid.UUID,
    admin_id: uuid.UUID,
    ip_address: str | None = None,
) -> None:
    preset = await get_model_preset(db, preset_id)

    cleared_task_defaults_result = await db.execute(
        delete(AdminModelTaskDefault)
        .where(AdminModelTaskDefault.model_preset_id == preset_id)
        .returning(AdminModelTaskDefault.task_type)
    )
    cleared_task_defaults = sorted(cleared_task_defaults_result.scalars().all())

    await _audit(
        db,
        admin_id=admin_id,
        action="model_preset.delete",
        target_type="model_preset",
        target_id=preset_id,
        detail={
            "name": preset.name,
            "provider": preset.provider,
            "model_name": preset.model_name,
            "cleared_task_defaults": cleared_task_defaults,
        },
        ip_address=ip_address,
    )

    invalidated_at = datetime.now(timezone.utc)
    await db.execute(
        update(Conversation)
        .where(Conversation.model_preset_id == preset_id)
        .values(model_configuration_invalidated_at=invalidated_at)
    )
    await db.execute(
        update(UserModelProfile)
        .where(UserModelProfile.model_preset_id == preset_id)
        .values(selection_invalidated_at=invalidated_at)
    )

    await db.delete(preset)
    await db.commit()


# ── Audit Logs ────────────────────────────────────────────────────


async def list_audit_logs(
    db: AsyncSession,
    *,
    page: int = 1,
    per_page: int = 20,
    action: str | None = None,
    admin_id: uuid.UUID | None = None,
) -> tuple[list[AdminAuditLog], int]:
    query = select(AdminAuditLog)
    count_query = select(func.count()).select_from(AdminAuditLog)

    if action:
        query = query.where(AdminAuditLog.action == action)
        count_query = count_query.where(AdminAuditLog.action == action)

    if admin_id:
        query = query.where(AdminAuditLog.admin_id == admin_id)
        count_query = count_query.where(AdminAuditLog.admin_id == admin_id)

    total = await db.scalar(count_query) or 0

    query = query.order_by(AdminAuditLog.created_at.desc())
    query = query.offset((page - 1) * per_page).limit(per_page)
    result = await db.execute(query)
    logs = list(result.scalars().all())

    return logs, total


# ── System Stats ──────────────────────────────────────────────────


async def get_system_stats(db: AsyncSession) -> dict:
    total_users = await db.scalar(select(func.count()).select_from(User)) or 0
    active_users = await db.scalar(
        select(func.count()).select_from(User).where(User.status == UserStatus.ACTIVE)
    ) or 0
    disabled_users = await db.scalar(
        select(func.count()).select_from(User).where(User.status == UserStatus.DISABLED)
    ) or 0
    admin_users = await db.scalar(
        select(func.count()).select_from(User).where(User.role == UserRole.ADMIN)
    ) or 0
    total_conversations = await db.scalar(
        select(func.count()).select_from(Conversation)
    ) or 0
    total_messages = await db.scalar(
        select(func.count()).select_from(ChatMessage)
    ) or 0

    return {
        "total_users": total_users,
        "active_users": active_users,
        "disabled_users": disabled_users,
        "admin_users": admin_users,
        "total_conversations": total_conversations,
        "total_messages": total_messages,
    }
