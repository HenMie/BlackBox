import json
from pathlib import Path

from app.constants import JobStatus

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ASYNC_JOB_FIXTURE = json.loads((FIXTURES_DIR / "async_job_contracts.json").read_text())


def test_async_job_status_enum_matches_fixture():
    assert [status.value for status in JobStatus] == ASYNC_JOB_FIXTURE["job_statuses"]
