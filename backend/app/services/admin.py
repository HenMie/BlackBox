import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import hash_password
from app.constants import UserRole, UserStatus
from app.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.models.admin_audit_log import AdminAuditLog
from app.models.conversation import Conversation, Message
from app.models.user import User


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
    display_name: str | None = None,
    role: str = "user",
    admin_id: uuid.UUID,
    ip_address: str | None = None,
) -> User:
    user = User(
        email=email.lower(),
        password_hash=hash_password(password),
        username=username,
        display_name=display_name,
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
    display_name: str | None = None,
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
    if display_name is not None:
        user.display_name = display_name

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
        select(func.count()).select_from(Message)
    ) or 0

    return {
        "total_users": total_users,
        "active_users": active_users,
        "disabled_users": disabled_users,
        "admin_users": admin_users,
        "total_conversations": total_conversations,
        "total_messages": total_messages,
    }
