import json
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.token_usage import AsyncJob
from app.services.image_gen import execute_image_job
from tests.conftest import USER_ID

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ASYNC_JOB_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_image_retry_contracts.json").read_text()
)
JOB_ID = uuid.UUID("00000000-0000-0000-0000-000000000099")
ASSET_ID = uuid.UUID("00000000-0000-0000-0000-000000000123")
MESSAGE_ID = uuid.UUID("00000000-0000-0000-0000-000000000456")
CONVERSATION_ID = uuid.UUID("00000000-0000-0000-0000-000000000789")


class _ScriptedAdapter:
    def __init__(self, scripted_outcomes):
        self._scripted_outcomes = list(scripted_outcomes)
        self._index = 0

    async def generate_image(self, *_args, **_kwargs):
        if self._index >= len(self._scripted_outcomes):
            raise AssertionError("scripted outcome missing")

        outcome = self._scripted_outcomes[self._index]
        self._index += 1

        if outcome == "success":
            return SimpleNamespace(image_data=b"png-bytes", content_type="image/png")

        raise RuntimeError(f"scripted-failure-{self._index}")


def _make_job(case):
    job = AsyncJob()
    job.id = JOB_ID
    job.user_id = USER_ID
    job.job_type = "image_generation"
    job.status = case["initial_status"]
    job.payload = {
        "provider_hint": "auto",
        "prompt": "draw a lantern at dusk",
        "negative_prompt": "",
        "width": 832,
        "height": 1216,
        "steps": 28,
        "cfg_scale": 5.0,
        "seed": None,
        "message_id": str(MESSAGE_ID),
        "conversation_id": str(CONVERSATION_ID),
    }
    job.result = None
    job.attempts = case["initial_attempts"]
    job.max_attempts = case["max_attempts"]
    job.error_message = None
    return job


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ASYNC_JOB_FIXTURE["cases"], ids=lambda case: case["name"])
async def test_async_job_image_retry_contract(case):
    db = MagicMock()
    db.commit = AsyncMock()
    db.add = MagicMock()
    job = _make_job(case)
    adapter = _ScriptedAdapter(case["scripted_outcomes"])
    asset = SimpleNamespace(id=ASSET_ID, width=832, height=1216)

    with (
        patch("app.services.image_gen._resolve_image_adapter", AsyncMock(return_value=adapter)),
        patch("app.services.image_gen._store_generated_image", AsyncMock(return_value=asset)),
    ):
        updated = await execute_image_job(db, job)

    assert updated.status == case["expected_final_status"]
    assert updated.attempts == case["expected_attempts"]
    assert updated.result == case["expected_result"]
    assert updated.error_message == case["expected_error_message"]

    if case["expected_result"] is not None:
        result_keys = ASYNC_JOB_FIXTURE["completed_result_keys"]
        assert set(result_keys).issubset(updated.result.keys())
        assert updated.result["media_asset_id"] == str(ASSET_ID)
