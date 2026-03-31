from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
BLOCKER_PATH = (
    REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
)
JOB_SEMANTICS_ADR = REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_memory_rebuild_phase_c_blocker_artifact_stays_vectors_only_and_nonclaiming():
    content = _read(BLOCKER_PATH)
    normalized = " ".join(content.split())

    assert "Status: repo-backed vectors-only cutover record" in content
    assert "This artifact **does** claim Rust runtime ownership for the **vectors-only**" in content
    assert "It does **not** claim full memory-domain migration" in content
    assert "The `vectors` mode of `memory_rebuild_runtime` is now Rust-owned." in content
    assert "public `/api/v1/memory` cutover" in normalized
    assert "Phase 5 Python retirement" in normalized


def test_memory_rebuild_phase_c_blocker_artifact_names_current_vectors_only_owner_chain():
    content = _read(BLOCKER_PATH)

    for needle in [
        "`backend/app/routers/memory.py`",
        "`backend/app/taskiq_broker.py`",
        "`backend/app/services/memory_rebuild.py`",
        "`rust/crates/api-shell/src/runtime_domain_ownership.rs`",
        "backend/tests/fixtures/rust_parity/runtime_domain_ownership_contracts.json",
        "`docker-compose.yml`",
        "`docker-entrypoint.sh`",
        "`rust/crates/api-shell/src/candidate_write.rs`",
        "`rust/crates/api-shell/src/main.rs`",
    ]:
        assert needle in content

    assert "direct Rust start orchestration return" in content
    assert "Rust queue emission to `rust-memory-rebuild`" in content
    assert "Rust-owned `running` transition and `attempts` increment" in content
    assert "Rust-owned `completed` / `failed` terminal writes" in content
    assert "Deploy topology now ships a dedicated Rust memory rebuild worker lane" in content
    assert "`table_fill` / `all` still rely on Python TaskIQ discovery and execution" in content


def test_memory_rebuild_phase_c_blocker_artifact_freezes_next_truthful_scope():
    content = _read(BLOCKER_PATH)
    normalized = " ".join(content.split())

    assert "highest-value repo targets are now" in normalized
    for needle in [
        "1. `docs/backend-rust/route-owner-manifest-v0.md`",
        "2. `docs/backend-rust/phase5-decommission-blockers-20260329.md`",
        "3. `docs/backend-rust/job-semantics-adr-template.md`",
    ]:
        assert needle in content

    assert "vectors-only runtime truth explicit" in normalized
    assert "without overclaiming that `memory_rebuild_runtime` as a whole is finished" in normalized


def test_memory_rebuild_phase_c_blocker_artifact_is_linked_from_summary_docs():
    blocker = _read(BLOCKER_PATH)
    readme = _read(README_PATH)
    job_adr = _read(JOB_SEMANTICS_ADR)

    assert "memory-rebuild-runtime-phase-c-blockers-20260331.md" in readme
    assert "memory-rebuild-runtime-phase-c-blockers-20260331.md" in job_adr
    assert "job-semantics-adr-template.md" in blocker
