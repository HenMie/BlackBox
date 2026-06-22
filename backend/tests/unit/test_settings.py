"""后端 Settings 配置校验测试。"""

import os

import pytest
from pydantic import ValidationError

from app.config import Settings


@pytest.fixture(autouse=True)
def _base_env():
    previous = {
        "DATABASE_URL": os.environ.get("DATABASE_URL"),
        "REDIS_URL": os.environ.get("REDIS_URL"),
        "SECRET_KEY": os.environ.get("SECRET_KEY"),
        "ENCRYPTION_KEY": os.environ.get("ENCRYPTION_KEY"),
        "RUST_RUNTIME_MODE": os.environ.get("RUST_RUNTIME_MODE"),
        "RUST_RESTORE_EXECUTOR_ENABLED": os.environ.get(
            "RUST_RESTORE_EXECUTOR_ENABLED"
        ),
        "PYTHON_BACKUP_CRON_ENABLED": os.environ.get("PYTHON_BACKUP_CRON_ENABLED"),
        "PYTHON_MOMENTS_CRON_ENABLED": os.environ.get("PYTHON_MOMENTS_CRON_ENABLED"),
        "PYTHON_DIARY_CRON_ENABLED": os.environ.get("PYTHON_DIARY_CRON_ENABLED"),
        "PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED": os.environ.get(
            "PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED"
        ),
        "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED": os.environ.get(
            "PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED"
        ),
        "PYTHON_MEMORY_REBUILD_WORKER_ENABLED": os.environ.get(
            "PYTHON_MEMORY_REBUILD_WORKER_ENABLED"
        ),
        "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED": os.environ.get(
            "PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED"
        ),
        "PYTHON_BACKUP_WORKER_ENABLED": os.environ.get("PYTHON_BACKUP_WORKER_ENABLED"),
        "PYTHON_EXPORT_WORKER_ENABLED": os.environ.get("PYTHON_EXPORT_WORKER_ENABLED"),
        "PYTHON_RESTORE_WORKER_ENABLED": os.environ.get("PYTHON_RESTORE_WORKER_ENABLED"),
        "PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED": os.environ.get(
            "PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED"
        ),
        "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED": os.environ.get(
            "PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED"
        ),
        "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED": os.environ.get(
            "PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED"
        ),
        "PYTHON_MOMENTS_WORKER_ENABLED": os.environ.get("PYTHON_MOMENTS_WORKER_ENABLED"),
        "PYTHON_MOMENTS_EMITTER_ENABLED": os.environ.get(
            "PYTHON_MOMENTS_EMITTER_ENABLED"
        ),
        "PYTHON_DIARY_WORKER_ENABLED": os.environ.get("PYTHON_DIARY_WORKER_ENABLED"),
        "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED": os.environ.get(
            "PYTHON_MEMORY_REBUILD_EMITTER_ENABLED"
        ),
    }
    os.environ["DATABASE_URL"] = "postgresql+asyncpg://blackbox:blackbox@localhost:5432/blackbox"
    os.environ["REDIS_URL"] = "redis://localhost:6379/0"
    os.environ["SECRET_KEY"] = "test-secret"
    os.environ.pop("RUST_RUNTIME_MODE", None)
    os.environ.pop("RUST_RESTORE_EXECUTOR_ENABLED", None)
    yield

    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


def test_settings_requires_encryption_key():
    """ENCRYPTION_KEY 缺失时应直接报错。"""
    os.environ.pop("ENCRYPTION_KEY", None)

    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None)

    assert "ENCRYPTION_KEY" in str(exc.value)


def test_settings_rejects_invalid_base64_encryption_key():
    """ENCRYPTION_KEY 非 base64 时应报错。"""
    os.environ["ENCRYPTION_KEY"] = "not-base64"

    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None)

    assert "valid base64" in str(exc.value)


def test_settings_rejects_wrong_length_encryption_key():
    """ENCRYPTION_KEY 解码后长度不是 32 字节时应报错。"""
    os.environ["ENCRYPTION_KEY"] = "AAAAAAAAAAAAAAAAAAAAAA=="

    with pytest.raises(ValidationError) as exc:
        Settings(_env_file=None)

    assert "32 bytes" in str(exc.value)


def test_settings_accepts_valid_encryption_key():
    """合法 ENCRYPTION_KEY 应能正常初始化 Settings。"""
    os.environ["ENCRYPTION_KEY"] = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="

    settings = Settings(_env_file=None)

    assert settings.ENCRYPTION_KEY == "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="


def test_settings_defaults_python_storage_cleanup_enabled_true():
    """默认仍保持 Python cleanup 开启，避免无显式切换时静默改变 owner。"""
    os.environ["ENCRYPTION_KEY"] = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="

    settings = Settings(_env_file=None)

    assert settings.PYTHON_STORAGE_CLEANUP_ENABLED is True
    assert settings.RUST_STORAGE_CLEANUP_OWNER_ENABLED is False
    assert settings.RUST_RESTORE_EXECUTOR_ENABLED is True


def test_settings_can_disable_rust_restore_executor_for_rollback_explicitly():
    """Rust restore executor 默认为开；回滚时可显式关闭。"""
    os.environ["ENCRYPTION_KEY"] = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
    os.environ["RUST_RESTORE_EXECUTOR_ENABLED"] = "false"

    settings = Settings(_env_file=None)

    assert settings.RUST_RESTORE_EXECUTOR_ENABLED is False


def test_settings_defaults_python_cron_emitters_off_after_runtime_handoff():
    """runtime/scheduler handoff 后 Python cron/worker emitters 默认关闭，仅显式回滚时再开启。"""
    os.environ["ENCRYPTION_KEY"] = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="

    settings = Settings(_env_file=None)

    assert settings.PYTHON_BACKUP_CRON_ENABLED is False
    assert settings.PYTHON_MOMENTS_CRON_ENABLED is False
    assert settings.PYTHON_DIARY_CRON_ENABLED is False
    assert settings.PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED is False
    assert settings.PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED is False
    assert settings.PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED is False
    assert settings.PYTHON_MEMORY_REBUILD_WORKER_ENABLED is False
    assert settings.PYTHON_BACKUP_WORKER_ENABLED is False
    assert settings.PYTHON_EXPORT_WORKER_ENABLED is False
    assert settings.PYTHON_RESTORE_WORKER_ENABLED is False
    assert settings.PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED is False
    assert settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED is False
    assert settings.PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED is False
    assert settings.PYTHON_MOMENTS_WORKER_ENABLED is False
    assert settings.PYTHON_MOMENTS_EMITTER_ENABLED is False
    assert settings.PYTHON_DIARY_WORKER_ENABLED is False
    assert settings.PYTHON_MEMORY_REBUILD_EMITTER_ENABLED is False


def test_settings_can_disable_python_cron_emitters_explicitly():
    """后续 owner flip 能显式关闭 Python cron/worker lanes 并保留回滚开关。"""
    os.environ["ENCRYPTION_KEY"] = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
    os.environ["PYTHON_BACKUP_CRON_ENABLED"] = "false"
    os.environ["PYTHON_MOMENTS_CRON_ENABLED"] = "false"
    os.environ["PYTHON_DIARY_CRON_ENABLED"] = "false"
    os.environ["PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED"] = "false"
    os.environ["PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED"] = "false"
    os.environ["PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED"] = "false"
    os.environ["PYTHON_MEMORY_REBUILD_WORKER_ENABLED"] = "false"
    os.environ["PYTHON_BACKUP_WORKER_ENABLED"] = "false"
    os.environ["PYTHON_EXPORT_WORKER_ENABLED"] = "false"
    os.environ["PYTHON_RESTORE_WORKER_ENABLED"] = "false"
    os.environ["PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED"] = "false"
    os.environ["PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED"] = "false"
    os.environ["PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED"] = "false"
    os.environ["PYTHON_MOMENTS_WORKER_ENABLED"] = "false"
    os.environ["PYTHON_MOMENTS_EMITTER_ENABLED"] = "false"
    os.environ["PYTHON_DIARY_WORKER_ENABLED"] = "false"
    os.environ["PYTHON_MEMORY_REBUILD_EMITTER_ENABLED"] = "false"

    settings = Settings(_env_file=None)

    assert settings.PYTHON_BACKUP_CRON_ENABLED is False
    assert settings.PYTHON_MOMENTS_CRON_ENABLED is False
    assert settings.PYTHON_DIARY_CRON_ENABLED is False
    assert settings.PYTHON_MEMORY_WRITEBACK_WORKER_ENABLED is False
    assert settings.PYTHON_MEMORY_WRITEBACK_FINALIZE_WORKER_ENABLED is False
    assert settings.PYTHON_MEMORY_REBUILD_VECTORS_WORKER_ENABLED is False
    assert settings.PYTHON_MEMORY_REBUILD_WORKER_ENABLED is False
    assert settings.PYTHON_BACKUP_WORKER_ENABLED is False
    assert settings.PYTHON_EXPORT_WORKER_ENABLED is False
    assert settings.PYTHON_RESTORE_WORKER_ENABLED is False
    assert settings.PYTHON_BACKUP_EXPORT_RESTORE_EMITTER_ENABLED is False
    assert settings.PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED is False
    assert settings.PYTHON_ERROR_LOG_CLEANUP_EMITTER_ENABLED is False
    assert settings.PYTHON_MOMENTS_WORKER_ENABLED is False
    assert settings.PYTHON_MOMENTS_EMITTER_ENABLED is False
    assert settings.PYTHON_DIARY_WORKER_ENABLED is False
    assert settings.PYTHON_MEMORY_REBUILD_EMITTER_ENABLED is False
