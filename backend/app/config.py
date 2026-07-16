import base64
import binascii
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox"
    REDIS_URL: str = "redis://localhost:6379/0"
    SECRET_KEY: str = "change-me-in-production"
    JWT_ACCESS_TTL_MINUTES: int = 15
    JWT_REFRESH_TTL_DAYS: int = 7
    JWT_ALGORITHM: str = "HS256"
    BCRYPT_COST: int = 12
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]
    STORAGE_PATH: str = "/app/storage"
    MAX_UPLOAD_SIZE_MB: int = 50
    ALLOWED_MIME_PREFIXES: list[str] = [
        "image/", "video/", "audio/", "application/pdf",
        "application/msword",
        "application/vnd.openxmlformats-officedocument",
        "text/plain",
    ]
    ENCRYPTION_KEY: str  # base64-encoded 32-byte key for AES-256-GCM
    ADMIN_EMAIL: str | None = None
    DEBUG: bool = False
    OPENAI_COMPAT_LITELLM_ENABLED: bool = False
    RUST_RUNTIME_MODE: str = "shadow"
    BLACKBOX_INTERNAL_SERVICE_TOKEN: str | None = None
    RUST_CANDIDATE_WRITE_BASE_URL: str | None = None
    CHAT_API_UPSTREAM: str | None = None
    TOKEN_USAGE_API_UPSTREAM: str | None = None
    MEMORY_WRITEBACK_API_UPSTREAM: str | None = None
    BACKUP_READ_API_UPSTREAM: str | None = None
    PYTHON_BACKUP_CRON_ENABLED: bool = False
    PYTHON_MOMENTS_CRON_ENABLED: bool = False
    PYTHON_DIARY_CRON_ENABLED: bool = False
    PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED: bool = False
    PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED: bool = False
    PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED: bool = False
    PYTHON_MEMORY_REBUILD_WORKER_ENABLED: bool = False
    PYTHON_BACKUP_WORKER_ENABLED: bool = False
    PYTHON_EXPORT_WORKER_ENABLED: bool = False
    PYTHON_RESTORE_WORKER_ENABLED: bool = False
    PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED: bool = False
    PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED: bool = False
    PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED: bool = False
    PYTHON_MOMENTS_WORKER_ENABLED: bool = False
    PYTHON_MOMENTS_EMITTER_ENABLED: bool = False
    PYTHON_DIARY_WORKER_ENABLED: bool = False
    PYTHON_MEMORY_REBUILD_EMITTER_ENABLED: bool = False
    PYTHON_STORAGE_CLEANUP_ENABLED: bool = True
    RUST_STORAGE_CLEANUP_OWNER_ENABLED: bool = False
    RUST_RESTORE_EXECUTOR_ENABLED: bool = True

    @field_validator("ENCRYPTION_KEY")
    @classmethod
    def validate_encryption_key(cls, value: str) -> str:
        key_b64 = value.strip()
        if not key_b64:
            raise ValueError("ENCRYPTION_KEY is required and cannot be empty")

        try:
            key = base64.b64decode(key_b64, validate=True)
        except binascii.Error as exc:
            raise ValueError("ENCRYPTION_KEY must be valid base64") from exc

        if len(key) != 32:
            raise ValueError("ENCRYPTION_KEY must decode to exactly 32 bytes (AES-256)")

        return key_b64

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
