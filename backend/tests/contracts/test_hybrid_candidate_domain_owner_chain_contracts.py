import json
from pathlib import Path

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
OWNER_CHAIN_FIXTURE = json.loads(
    (FIXTURES_DIR / "hybrid_candidate_domain_owner_chain_contracts.json").read_text()
)


def test_hybrid_candidate_domain_owner_chain_domains_are_exact():
    domains = [item["domain"] for item in OWNER_CHAIN_FIXTURE["candidate_domains"]]
    assert domains == [
        "chat_message_stream",
        "token_usage_ledger",
        "memory_writeback",
        "export_artifact",
        "backup_artifact",
    ]


def test_hybrid_candidate_domain_owner_chain_keeps_python_traffic_owner():
    assert all(
        item["traffic_owner"] == "python"
        for item in OWNER_CHAIN_FIXTURE["candidate_domains"]
        if item["domain"] not in {"export_artifact", "backup_artifact"}
    )
    export_artifact = next(item for item in OWNER_CHAIN_FIXTURE["candidate_domains"] if item["domain"] == "export_artifact")
    assert export_artifact["traffic_owner"] == "hybrid_exact_export_trigger"
    backup_artifact = next(item for item in OWNER_CHAIN_FIXTURE["candidate_domains"] if item["domain"] == "backup_artifact")
    assert backup_artifact["traffic_owner"] == "hybrid_exact_backup_trigger"
    assert all(item["rollback_target"] == "python" for item in OWNER_CHAIN_FIXTURE["candidate_domains"])


def test_hybrid_candidate_domain_owner_chain_marks_memory_writeback_emitter_as_rust():
    memory_writeback = next(
        item
        for item in OWNER_CHAIN_FIXTURE["candidate_domains"]
        if item["domain"] == "memory_writeback"
    )
    assert memory_writeback["job_emitter_owner"] == "rust"
    assert memory_writeback["db_write_owner"] == "rust"


def test_hybrid_candidate_domain_owner_chain_marks_backup_artifact_as_internal_runtime_only():
    backup_artifact = next(
        item
        for item in OWNER_CHAIN_FIXTURE["candidate_domains"]
        if item["domain"] == "backup_artifact"
    )
    assert backup_artifact["traffic_owner"] == "hybrid_exact_backup_trigger"
    assert backup_artifact["db_write_owner"] == "rust"
    assert backup_artifact["job_emitter_owner"] == "rust"
    assert backup_artifact["scheduler_owner"] == "rust"
    assert backup_artifact["rollback_target"] == "python"
    assert "gateway exact-match public POST /api/v1/data/backup can land on Rust" in backup_artifact["notes"]
    assert "broad storage/artifact owner flip remains Python-owned" in backup_artifact["notes"]


def test_hybrid_candidate_domain_owner_chain_marks_export_artifact_as_internal_rust_runtime_only():
    export_artifact = next(
        item
        for item in OWNER_CHAIN_FIXTURE["candidate_domains"]
        if item["domain"] == "export_artifact"
    )
    assert export_artifact["traffic_owner"] == "hybrid_exact_export_trigger"
    assert export_artifact["db_write_owner"] == "rust"
    assert export_artifact["job_emitter_owner"] == "rust"
    assert export_artifact["scheduler_owner"] == "rust"
    assert export_artifact["rollback_target"] == "python"
    assert "gateway exact-match public POST /api/v1/data/export plus GET /api/v1/data/export/{job_id}/download can land on Rust" in export_artifact["notes"]
    assert "broad storage/artifact owner flip remains Python-owned" in export_artifact["notes"]
