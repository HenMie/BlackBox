from unittest.mock import AsyncMock, patch

import pytest

from app.services.model_preset import resolve_request_preset_type
from app.services.rust_candidate_write import CandidateWriteClientError


@pytest.mark.asyncio
async def test_resolve_request_preset_type_uses_rust_control_plane_when_candidate_write_enabled():
    with patch("app.services.model_preset.rust_candidate_write_enabled", return_value=True), patch(
        "app.services.model_preset.materialize_candidate_model_preset_request_filter",
        new=AsyncMock(return_value={"preset_type": "image_generation"}),
    ) as mock_materialize:
        result = await resolve_request_preset_type("image_generation")

    assert result == "image_generation"
    mock_materialize.assert_awaited_once_with(preset_type="image_generation")


@pytest.mark.asyncio
async def test_resolve_request_preset_type_rejects_invalid_rust_payload():
    with patch("app.services.model_preset.rust_candidate_write_enabled", return_value=True), patch(
        "app.services.model_preset.materialize_candidate_model_preset_request_filter",
        new=AsyncMock(return_value={"preset_type": None}),
    ):
        with pytest.raises(CandidateWriteClientError, match="invalid preset_type"):
            await resolve_request_preset_type("image_generation")
