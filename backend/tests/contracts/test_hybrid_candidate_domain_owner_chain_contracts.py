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
