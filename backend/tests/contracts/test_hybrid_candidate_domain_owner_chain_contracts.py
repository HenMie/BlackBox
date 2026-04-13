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
    ]


def test_hybrid_candidate_domain_owner_chain_keeps_python_traffic_owner():
    assert all(item["traffic_owner"] == "python" for item in OWNER_CHAIN_FIXTURE["candidate_domains"])
    assert all(item["rollback_target"] == "python" for item in OWNER_CHAIN_FIXTURE["candidate_domains"])


def test_hybrid_candidate_domain_owner_chain_marks_memory_writeback_emitter_as_rust():
    memory_writeback = next(
        item
        for item in OWNER_CHAIN_FIXTURE["candidate_domains"]
        if item["domain"] == "memory_writeback"
    )
    assert memory_writeback["job_emitter_owner"] == "rust"
    assert memory_writeback["db_write_owner"] == "rust"


def test_hybrid_candidate_domain_owner_chain_marks_export_artifact_as_internal_rust_runtime_only():
    export_artifact = next(
        item
        for item in OWNER_CHAIN_FIXTURE["candidate_domains"]
        if item["domain"] == "export_artifact"
    )
    assert export_artifact["traffic_owner"] == "python"
    assert export_artifact["db_write_owner"] == "rust"
    assert export_artifact["job_emitter_owner"] == "rust"
    assert export_artifact["scheduler_owner"] == "rust"
    assert export_artifact["rollback_target"] == "python"
    assert "public /api/v1/data/export traffic still lands on Python" in export_artifact["notes"]
    assert "download/file-serving" in export_artifact["notes"]
    assert "broad storage/artifact owner flip remain Python-owned" in export_artifact["notes"]
