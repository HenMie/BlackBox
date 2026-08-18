import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
OWNERSHIP_FIXTURE = json.loads(
    (FIXTURES_DIR / "runtime_domain_ownership_contracts.json").read_text()
)


def _row(domain: str) -> dict:
    return next(
        item for item in OWNERSHIP_FIXTURE["ownership_surfaces"] if item["domain"] == domain
    )


def test_runtime_domain_ownership_contract_has_expected_domains():
    domains = [item["domain"] for item in OWNERSHIP_FIXTURE["ownership_surfaces"]]
    assert domains == [
        "chat_message_stream",
        "token_usage_ledger",
        "export_artifact",
        "backup_artifact",
        "backup_public_read_shadow_control_plane",
    ]
    assert not any("memory" in domain or "vector" in domain for domain in domains)


def test_runtime_domain_ownership_contract_marks_artifact_runtime_owners():
    export = _row("export_artifact")
    backup = _row("backup_artifact")
    assert export["surface"] == "split_public_trigger_plus_internal_runtime"
    assert export["owner"] == "rust"
    assert "broad storage/artifact owner flip remains Python-owned" in export["notes"]
    assert backup["surface"] == "split_public_trigger_plus_internal_runtime"
    assert backup["owner"] == "rust"
    assert "broad storage/artifact owner flip remains Python-owned" in backup["notes"]


def test_runtime_domain_ownership_contract_keeps_backup_read_control_plane_explicit():
    row = _row("backup_public_read_shadow_control_plane")
    assert row["surface"] == "internal_control_plane"
    assert row["owner"] == "rust"
    assert "rollback target" in row["notes"]
