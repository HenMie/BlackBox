from pydantic_settings import BaseSettings
from functools import lru_cache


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
    ENCRYPTION_KEY: str = ""  # base64-encoded 32-byte key for AES-256-GCM
    DEBUG: bool = False

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
