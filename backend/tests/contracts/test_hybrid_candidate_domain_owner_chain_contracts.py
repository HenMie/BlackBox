import json
from pathlib import Path


FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "rust_parity"
OWNER_CHAIN_FIXTURE = json.loads(
    (FIXTURES_DIR / "hybrid_candidate_domain_owner_chain_contracts.json").read_text()
)


def _row(domain: str) -> dict:
    return next(
        item for item in OWNER_CHAIN_FIXTURE["candidate_domains"] if item["domain"] == domain
    )


def test_hybrid_candidate_domain_owner_chain_domains_are_exact():
    domains = [item["domain"] for item in OWNER_CHAIN_FIXTURE["candidate_domains"]]
    assert domains == [
        "chat_message_stream",
        "token_usage_ledger",
        "export_artifact",
        "backup_artifact",
        "restore_trigger",
    ]
    assert "memory_writeback" not in domains


def test_hybrid_candidate_domain_owner_chain_marks_chat_and_token_usage_as_rust():
    chat = _row("chat_message_stream")
    assert chat["traffic_owner"] == "rust public conversation/chat-import route-family"
    assert chat["db_write_owner"] == "rust"
    assert chat["job_emitter_owner"] == "rust route emits"
    assert "no mounted Python conversation/chat-import rollback target" in chat["notes"]

    usage = _row("token_usage_ledger")
    assert usage["db_write_owner"] == "rust"
    assert usage["rollback_target"] == "n/a"
    assert "writes token_usage_ledger directly" in usage["notes"]


def test_artifact_domains_keep_explicit_python_rollback_targets():
    expected_owners = {
        "export_artifact": "hybrid_exact_export_trigger",
        "backup_artifact": "hybrid_exact_backup_trigger",
        "restore_trigger": "hybrid_exact_restore_trigger",
    }
    for domain, traffic_owner in expected_owners.items():
        row = _row(domain)
        assert row["traffic_owner"] == traffic_owner
        assert row["rollback_target"] == "python"
