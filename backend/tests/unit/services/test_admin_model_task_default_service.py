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
    mock_db.execute = AsyncMock(return_value=_make_scalars_result(["image_generation"]))
    monkeypatch.setattr(
        "app.services.admin_model_task_default.rust_candidate_write_enabled",
        lambda: True,
    )
    materialize = AsyncMock(
        return_value={
            "task_type": "image_generation",
            "required_preset_type": "image_generation",
            "actual_preset_type": "image_generation",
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
        preset_type="image_generation",
    )

    materialize.assert_awaited_once_with(
        task_type="image_generation",
        preset_type="image_generation",
    )


@pytest.mark.asyncio
async def test_ensure_model_preset_update_compatible_with_task_defaults_raises_conflict_from_rust_validation(monkeypatch, mock_db):
    mock_db.execute = AsyncMock(return_value=_make_scalars_result(["image_generation"]))
    monkeypatch.setattr(
        "app.services.admin_model_task_default.rust_candidate_write_enabled",
        lambda: True,
    )
    monkeypatch.setattr(
        "app.services.admin_model_task_default.materialize_candidate_settings_model_preset_validation",
        AsyncMock(
            return_value={
                "task_type": "image_generation",
                "required_preset_type": "image_generation",
                "actual_preset_type": "text",
                "compatible": False,
                "error": "Task image_generation requires a image_generation preset, got text",
            }
        ),
    )

    with pytest.raises(ConflictError, match="task_type=image_generation"):
        await ensure_model_preset_update_compatible_with_task_defaults(
            mock_db,
            preset_id="00000000-0000-0000-0000-0000000000b1",
            preset_type="text",
        )
