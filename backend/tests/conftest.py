"""Shared test fixtures for the BlackBox backend test suite."""

import os
import sys
import uuid
import importlib.machinery
from datetime import datetime, timezone
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock

import pytest

# CRITICAL: Set environment variables BEFORE any app imports.
# This prevents real DB/Redis connections at import time.
# Must use os.environ[] (not setdefault) to override .env file values.
os.environ["DATABASE_URL"] = "postgresql+asyncpg://test:test@localhost:5432/test_blackbox"
os.environ["REDIS_URL"] = "redis://localhost:6379/15"
os.environ["SECRET_KEY"] = "test-secret-key-for-testing-only"
os.environ["ENCRYPTION_KEY"] = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
os.environ["STORAGE_PATH"] = "/tmp/blackbox-test-storage"
os.environ["RUST_RUNTIME_MODE"] = "shadow"

# Inject a fake 'magic' module into sys.modules.
# python-magic hangs on Windows when libmagic DLL is missing.
if "magic" not in sys.modules:
    _fake_magic = ModuleType("magic")
    _fake_magic.__spec__ = importlib.machinery.ModuleSpec("magic", loader=None)
    _fake_magic.from_file = MagicMock(return_value="application/octet-stream")
    _fake_magic.from_buffer = MagicMock(return_value="application/octet-stream")
    _fake_magic.Magic = MagicMock
    sys.modules["magic"] = _fake_magic

# Clear the lru_cache to force reload with test settings
from app.config import get_settings
get_settings.cache_clear()


# Mock redis at module level before any imports use it
import app.redis
app.redis.redis_client = AsyncMock()

# Mock the TaskIQ broker to prevent Redis connection
import app.taskiq_broker
app.taskiq_broker.broker = MagicMock()

# Now safe to import app modules
from app.models.user import User
from app.models.ai_character import AICharacter
from app.models.conversation import Conversation, ChatMessage


# ---------------------------------------------------------------------------
# Fixed IDs for deterministic tests
# ---------------------------------------------------------------------------
USER_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")
CHAR_ID = uuid.UUID("00000000-0000-0000-0000-000000000002")
CONV_ID = uuid.UUID("00000000-0000-0000-0000-000000000003")
MSG_ID = uuid.UUID("00000000-0000-0000-0000-000000000004")
PROFILE_ID = uuid.UUID("00000000-0000-0000-0000-000000000005")


# ---------------------------------------------------------------------------
# Mock AsyncSession
# ---------------------------------------------------------------------------
@pytest.fixture
def mock_db():
    """Return a fully-mocked AsyncSession."""
    session = AsyncMock()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    session.rollback = AsyncMock()
    session.flush = AsyncMock()
    session.close = AsyncMock()
    session.add = MagicMock()
    session.delete = AsyncMock()
    # .execute() returns a mock Result
    result = MagicMock()
    result.scalar_one_or_none = MagicMock(return_value=None)
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    result.rowcount = 0
    session.execute = AsyncMock(return_value=result)
    return session


# ---------------------------------------------------------------------------
# Mock User
# ---------------------------------------------------------------------------
@pytest.fixture
def mock_user():
    """Return a User object with fixed attributes."""
    user = User()
    user.id = USER_ID
    user.email = "test@example.com"
    user.password_hash = "$2b$12$fakehashfortest"
    user.username = "TestUser"
    user.timezone = "UTC"
    user.display_settings = {"font_scale": "md", "chat_timestamp_format": "time_only"}
    user.status = "active"
    user.last_online_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    user.created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    user.updated_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return user


# ---------------------------------------------------------------------------
# Mock Redis
# ---------------------------------------------------------------------------
@pytest.fixture
def mock_redis():
    """Return a mocked Redis client."""
    r = AsyncMock()
    r.set = AsyncMock()
    r.get = AsyncMock(return_value=None)
    r.exists = AsyncMock(return_value=0)
    r.delete = AsyncMock()
    return r


# ---------------------------------------------------------------------------
# Compatibility FastAPI app for importable Python router tests
# ---------------------------------------------------------------------------
def create_compat_test_app(*, routers=None):
    """Build a local FastAPI app for Python compatibility-router tests.

    The shipped ``app.main`` intentionally keeps public Python route ownership
    narrow after Rust route-family cutovers. Most historical router tests still
    exercise importable Python modules as compatibility/reference surfaces, so
    they use this local app instead of re-mounting routers on the production
    FastAPI app. Mount-state tests should continue importing ``app.main``
    directly.
    """
    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse

    from app.exceptions import AppError

    compat_app = FastAPI()

    @compat_app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
        )

    if routers is None:
        from app.routers import (
            admin,
            admin_model_presets,
            admin_model_task_defaults,
            admin_system_settings,
            auth,
            error_reports,
            media,
            model_config,
            model_presets,
            prompt_schemes,
            prompts,
            providers,
            stickers,
            token_usage,
            user_profiles,
        )

        routers = (
            auth.router,
            admin.router,
            admin_model_presets.router,
            admin_model_task_defaults.router,
            admin_system_settings.router,
            media.router,
            providers.router,
            stickers.router,
            model_config.router,
            model_presets.router,
            prompt_schemes.router,
            prompts.router,
            token_usage.router,
            user_profiles.router,
            error_reports.router,
        )

    for router in routers:
        compat_app.include_router(router)

    return compat_app


# ---------------------------------------------------------------------------
# httpx AsyncClient with dependency overrides
# ---------------------------------------------------------------------------
@pytest.fixture
async def client(mock_db, mock_user):
    """httpx AsyncClient for Python compatibility-router tests."""
    from httpx import ASGITransport, AsyncClient

    from app.db import get_db
    from app.deps import get_current_user

    app = create_compat_test_app()

    async def _override_db():
        yield mock_db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: mock_user

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Factory helpers
# ---------------------------------------------------------------------------
def make_character(**overrides) -> AICharacter:
    defaults = dict(
        id=CHAR_ID,
        user_id=USER_ID,
        name="Test Character",
        avatar_url=None,
        is_default=False,
        memory_enabled=True,
        prompt_template_id=None,
        diary_template_id=None,
        moment_template_id=None,
        chat_scheme_id=None,
        diary_scheme_id=None,
        moment_scheme_id=None,
        diary_enabled=True,
        diary_auto_rule={"time": "23:00"},
        moment_enabled=True,
        moment_auto_rule={
            "mode": "fixed_time",
            "daily_max_posts": 1,
            "fixed_time": {"time": "20:00"},
            "probability": {"interval_minutes": 60, "probability": 0.3},
            "random_window": {
                "start_time": "09:00",
                "end_time": "22:00",
                "posts_per_day": 1,
            },
        },
        festivals_enabled=True,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    char = AICharacter()
    for k, v in defaults.items():
        setattr(char, k, v)
    return char


def make_conversation(**overrides) -> Conversation:
    defaults = dict(
        id=CONV_ID,
        user_id=USER_ID,
        character_id=CHAR_ID,
        title="Test Conversation",
        status="active",
        user_profile_id=PROFILE_ID,
        active_message_id=None,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    conv = Conversation()
    for k, v in defaults.items():
        setattr(conv, k, v)
    return conv


def make_message(**overrides) -> ChatMessage:
    defaults = dict(
        id=MSG_ID,
        conversation_id=CONV_ID,
        parent_id=None,
        role="user",
        parts=[{"type": "text", "text": "Hello world"}],
        metadata_={},
        status="complete",
        format_version=1,
        deleted_at=None,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    content = overrides.pop("content", None)
    thinking = overrides.pop("thinking", None)
    defaults.update(overrides)
    msg = ChatMessage()
    for k, v in defaults.items():
        setattr(msg, k, v)
    if content is not None:
        msg.content = content
    if thinking is not None:
        msg.thinking = thinking
    return msg
