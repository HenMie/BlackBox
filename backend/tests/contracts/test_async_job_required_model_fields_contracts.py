import json
from pathlib import Path

from app.models.token_usage import AsyncJob

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
ASYNC_JOB_FIXTURE = json.loads(
    (FIXTURES_DIR / "async_job_required_model_fields_contracts.json").read_text()
)


def test_async_job_required_model_fields_contract():
    required_fields = ASYNC_JOB_FIXTURE["required_model_fields"]
    for field_name in required_fields:
        assert hasattr(AsyncJob, field_name)
