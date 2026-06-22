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
        "restore_trigger",
    ]


def test_hybrid_candidate_domain_owner_chain_marks_chat_and_token_usage_as_rust_public_route_family():
    chat_message_stream = next(
        item
        for item in OWNER_CHAIN_FIXTURE["candidate_domains"]
        if item["domain"] == "chat_message_stream"
    )
    assert chat_message_stream["traffic_owner"] == "rust public conversation/chat-import route-family"
    assert chat_message_stream["db_write_owner"] == "rust"
    assert chat_message_stream["job_emitter_owner"] == "rust route emits"
    assert chat_message_stream["scheduler_owner"] == "n/a"
    assert chat_message_stream["rollback_target"] == "n/a"
    assert "no mounted Python conversation/chat-import rollback target" in chat_message_stream["notes"]

    token_usage_ledger = next(
        item
        for item in OWNER_CHAIN_FIXTURE["candidate_domains"]
        if item["domain"] == "token_usage_ledger"
    )
    assert token_usage_ledger["traffic_owner"] == "rust public conversation/chat-import route-family"
    assert token_usage_ledger["db_write_owner"] == "rust"
    assert token_usage_ledger["job_emitter_owner"] == "n/a"
    assert token_usage_ledger["scheduler_owner"] == "n/a"
    assert token_usage_ledger["rollback_target"] == "n/a"
    assert "writes token_usage_ledger directly through candidate_write.generate_text" in token_usage_ledger["notes"]
    assert "public /api/v1/usage/tokens read/manual aggregate routes are a separate Rust-owned route-family" in token_usage_ledger["notes"]


def test_hybrid_candidate_domain_owner_chain_keeps_hybrid_runtime_and_artifact_rollbacks_python_owned():
    export_artifact = next(item for item in OWNER_CHAIN_FIXTURE["candidate_domains"] if item["domain"] == "export_artifact")
    assert export_artifact["traffic_owner"] == "hybrid_exact_export_trigger"
    backup_artifact = next(item for item in OWNER_CHAIN_FIXTURE["candidate_domains"] if item["domain"] == "backup_artifact")
    assert backup_artifact["traffic_owner"] == "hybrid_exact_backup_trigger"
    restore_trigger = next(item for item in OWNER_CHAIN_FIXTURE["candidate_domains"] if item["domain"] == "restore_trigger")
    assert restore_trigger["traffic_owner"] == "hybrid_exact_restore_trigger"
    memory_writeback = next(item for item in OWNER_CHAIN_FIXTURE["candidate_domains"] if item["domain"] == "memory_writeback")
    assert memory_writeback["rollback_target"] == "rust"
    assert all(
        item["rollback_target"] == "python"
        for item in OWNER_CHAIN_FIXTURE["candidate_domains"]
        if item["domain"] in {"export_artifact", "backup_artifact", "restore_trigger"}
    )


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
