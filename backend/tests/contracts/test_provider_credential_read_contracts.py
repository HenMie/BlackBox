import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.models.provider import UserProviderCredential
from app.schemas.provider import CredentialResponse

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
PROVIDER_CREDENTIAL_READ_FIXTURE = json.loads(
    (FIXTURES_DIR / "provider_credential_read_contracts.json").read_text()
)


def _make_credential(payload: dict) -> UserProviderCredential:
    credential = UserProviderCredential()
    credential.id = uuid.UUID(payload["id"])
    credential.provider = payload["provider"]
    credential.key_hint = payload["key_hint"]
    credential.is_valid = payload["is_valid"]
    credential.created_at = datetime.fromisoformat(payload["created_at"].replace("Z", "+00:00"))
    credential.updated_at = datetime.fromisoformat(payload["updated_at"].replace("Z", "+00:00"))
    return credential


def test_provider_credential_list_read_contract_matches_shared_truth_source():
    payload = [
        CredentialResponse.model_validate(_make_credential(item)).model_dump(mode="json")
        for item in PROVIDER_CREDENTIAL_READ_FIXTURE["list_response"]
    ]

    assert payload == PROVIDER_CREDENTIAL_READ_FIXTURE["list_response"]


def test_provider_credential_detail_read_contract_matches_shared_truth_source():
    payload = CredentialResponse.model_validate(
        _make_credential(PROVIDER_CREDENTIAL_READ_FIXTURE["detail_response"])
    ).model_dump(mode="json")

    assert payload == PROVIDER_CREDENTIAL_READ_FIXTURE["detail_response"]
