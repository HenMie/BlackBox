import json
from pathlib import Path

import pytest

from tests.contracts.chat_contract_test_support import (
    assert_subset,
    collect_image_job_failed_events,
    collect_image_job_success_events,
    event_payloads,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
IMAGE_JOB_FIXTURE = json.loads(
    (FIXTURES_DIR / "chat_image_job_contracts.json").read_text()
)


@pytest.mark.asyncio
async def test_chat_image_job_success_contract(monkeypatch, mock_db):
    events = await collect_image_job_success_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == IMAGE_JOB_FIXTURE["image_job_reply"]
    image_jobs = event_payloads(events, "image_job")
    assert [payload["status"] for payload in image_jobs] == IMAGE_JOB_FIXTURE["image_job"]["statuses"]
    assert_subset(
        image_jobs[-1],
        IMAGE_JOB_FIXTURE["image_job_success"]["subset"],
        path="image_job[completed]",
    )


@pytest.mark.asyncio
async def test_chat_image_job_failed_contract(monkeypatch, mock_db):
    events = await collect_image_job_failed_events(monkeypatch, mock_db)
    assert [name for name, _ in events] == IMAGE_JOB_FIXTURE["image_job_failed_reply"]
    image_jobs = event_payloads(events, "image_job")
    assert [payload["status"] for payload in image_jobs] == IMAGE_JOB_FIXTURE["image_job_failed"]["statuses"]
    assert_subset(
        image_jobs[-1],
        IMAGE_JOB_FIXTURE["image_job_failed"]["subset"],
        path="image_job[failed]",
    )
