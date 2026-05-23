from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.error_log import cleanup_error_logs_task


class _AsyncSessionContext:
    def __init__(self, session):
        self._session = session

    async def __aenter__(self):
        return self._session

    async def __aexit__(self, exc_type, exc, tb):
        return False


class TestCleanupErrorLogsTask:
    @pytest.mark.asyncio
    async def test_python_cleanup_worker_disabled_skips_without_database(self):
        with (
            patch(
                "app.services.error_log.get_settings",
                return_value=MagicMock(PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=False),
            ),
            patch("app.services.error_log.async_session") as mock_session,
            patch(
                "app.services.error_log.cleanup_old_error_logs",
                new_callable=AsyncMock,
            ) as mock_cleanup,
        ):
            result = await cleanup_error_logs_task(retention_days=45)

        assert result == {
            "status": "skipped",
            "reason": "python_error_log_cleanup_worker_disabled",
            "deleted_count": 0,
        }
        mock_session.assert_not_called()
        mock_cleanup.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_python_cleanup_worker_skips_when_rust_candidate_write_is_active(self):
        with (
            patch("app.services.error_log.rust_candidate_write_enabled", return_value=True),
            patch("app.services.error_log.async_session") as mock_session,
            patch(
                "app.services.error_log.cleanup_old_error_logs",
                new_callable=AsyncMock,
            ) as mock_cleanup,
        ):
            result = await cleanup_error_logs_task(retention_days=45)

        assert result == {
            "status": "skipped",
            "reason": "rust_candidate_write_enabled",
            "deleted_count": 0,
        }
        mock_session.assert_not_called()
        mock_cleanup.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_python_cleanup_worker_enabled_keeps_existing_delete_path(self):
        session = AsyncMock()
        async_session_factory = MagicMock(return_value=_AsyncSessionContext(session))

        with (
            patch(
                "app.services.error_log.get_settings",
                return_value=MagicMock(PYTHON_ERROR_LOG_CLEANUP_WORKER_ENABLED=True),
            ),
            patch("app.services.error_log.async_session", async_session_factory),
            patch(
                "app.services.error_log.cleanup_old_error_logs",
                new_callable=AsyncMock,
                return_value=7,
            ) as mock_cleanup,
        ):
            result = await cleanup_error_logs_task(retention_days=45)

        assert result == 7
        async_session_factory.assert_called_once_with()
        mock_cleanup.assert_awaited_once_with(session, retention_days=45)
