from unittest.mock import AsyncMock, MagicMock

import pytest

from app.exceptions import ConflictError
from app.services.admin_model_task_default import (
    ensure_model_preset_update_compatible_with_task_defaults,
)


def _make_scalars_result(values):
    result = MagicMock()
    result.scalars = MagicMock(return_value=MagicMock(all=MagicMock(return_value=values)))
    return result


@pytest.mark.asyncio
async def test_ensure_model_preset_update_compatible_with_task_defaults_uses_rust_validation(monkeypatch, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalars_result(["embedding"]))
    monkeypatch.setattr(
        "app.services.admin_model_task_default.rust_candidate_write_enabled",
        lambda: True,
    )
    materialize = AsyncMock(
        return_value={
            "task_type": "embedding",
            "required_preset_type": "embedding",
            "actual_preset_type": "embedding",
            "compatible": True,
            "error": None,
        }
    )
    monkeypatch.setattr(
        "app.services.admin_model_task_default.materialize_candidate_settings_model_preset_validation",
        materialize,
    )

    await ensure_model_preset_update_compatible_with_task_defaults(
        mock_db,
        preset_id="00000000-0000-0000-0000-0000000000b1",
        provider="openai",
        model_name="text-embedding-3-large",
        preset_type="embed",
    )

    materialize.assert_awaited_once_with(
        task_type="embedding",
        preset_type="embedding",
        provider="openai",
        model_name="text-embedding-3-large",
    )


@pytest.mark.asyncio
async def test_ensure_model_preset_update_compatible_with_task_defaults_raises_conflict_from_rust_validation(monkeypatch, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalars_result(["embedding"]))
    monkeypatch.setattr(
        "app.services.admin_model_task_default.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.admin_model_task_default.materialize_candidate_settings_model_preset_validation",
        AsyncMock(
            return_value={
                "task_type": "embedding",
                "required_preset_type": "embedding",
                "actual_preset_type": "text",
                "compatible": False,
                "error": "Task embedding requires a embedding preset, got text",
            }
        ),
    )

    with pytest.raises(ConflictError, match="task_type=embedding"):
        await ensure_model_preset_update_compatible_with_task_defaults(
            mock_db,
            preset_id="00000000-0000-0000-0000-0000000000b1",
            provider="openai",
            model_name="gpt-4o-mini",
            preset_type="text",
        )
