import uuid
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import get_settings
from app.redis import redis_client

settings = get_settings()

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=settings.BCRYPT_COST,
)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def _create_token(data: dict, expires_delta: timedelta) -> str:
    to_encode = data.copy()
    to_encode["exp"] = datetime.now(timezone.utc) + expires_delta
    to_encode["jti"] = str(uuid.uuid4())
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user_id: str, role: str = "user") -> str:
    return _create_token(
        {"sub": user_id, "type": "access", "role": role},
        timedelta(minutes=settings.JWT_ACCESS_TTL_MINUTES),
    )


def create_refresh_token(user_id: str, role: str = "user") -> str:
    return _create_token(
        {"sub": user_id, "type": "refresh", "role": role},
        timedelta(days=settings.JWT_REFRESH_TTL_DAYS),
    )


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
        )
    except JWTError:
        return None


async def blacklist_refresh_token(jti: str) -> None:
    """将已使用的 refresh token 加入 Redis 黑名单"""
    ttl = settings.JWT_REFRESH_TTL_DAYS * 86400
    await redis_client.set(f"used_rt:{jti}", "1", ex=ttl)


async def is_refresh_token_used(jti: str) -> bool:
    """检查 refresh token 是否已被使用（重放检测）"""
    return await redis_client.exists(f"used_rt:{jti}") > 0


async def mark_refresh_token_used_once(jti: str) -> bool:
    """Atomically mark refresh token as used; returns False if already used."""
    ttl = settings.JWT_REFRESH_TTL_DAYS * 86400
    result = await redis_client.set(f"used_rt:{jti}", "1", ex=ttl, nx=True)
    return bool(result)
