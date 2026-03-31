from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
BLOCKER_PATH = (
    REPO_ROOT / "docs/backend-rust/memory-rebuild-runtime-phase-c-blockers-20260331.md"
)
JOB_SEMANTICS_ADR = REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_memory_rebuild_phase_c_blocker_artifact_stays_precutover_and_nonclaiming():
    content = _read(BLOCKER_PATH)
    normalized = " ".join(content.split())

    assert "Status: repo-backed blocker grounding" in content
    assert "does **not** claim Rust runtime ownership for memory rebuild" in content
    assert "Full `memory_rebuild_runtime` owner flip is **blocked**" in content
    assert "No safe code-only micro-slice exists" in content
    assert "single Rust producer/consumer lane plus rollback proof exists" in normalized


def test_memory_rebuild_phase_c_blocker_artifact_names_current_python_owner_chain():
    content = _read(BLOCKER_PATH)

    for needle in [
        "backend/app/routers/memory.py:644-730",
        "backend/app/routers/memory.py:734-927",
        "backend/app/taskiq_broker.py:1-20",
        "backend/app/services/memory_rebuild.py:610-700",
        "rust/crates/api-shell/src/runtime_domain_ownership.rs:37-54",
        "backend/tests/fixtures/rust_parity/runtime_domain_ownership_contracts.json",
        "docker-compose.yml:170-228",
        "docker-entrypoint.sh:93-103",
    ]:
        assert needle in content

    assert "advisory lock acquisition" in content
    assert "`AsyncJob` creation" in content
    assert "TaskIQ enqueue" in content
    assert "final `completed` / `cancelled` / `failed` status" in content
    assert "There is no dedicated Rust `memory_rebuild` worker service" in content


def test_memory_rebuild_phase_c_blocker_artifact_freezes_minimal_coupled_flip_scope():
    content = _read(BLOCKER_PATH)
    normalized = " ".join(content.split())

    assert "minimum code-bearing target set must be treated as one coupled runtime slice" in normalized
    for needle in [
        "- `docker-compose.yml`",
        "- `docker-entrypoint.sh`",
        "- Rust worker/runtime files under `rust/crates/api-shell/**` or a new Rust job",
        "- `backend/app/routers/memory.py`",
        "- `backend/app/services/memory_rebuild.py`",
        "- `backend/app/taskiq_broker.py`",
    ]:
        assert needle in content

    assert (
        "must remove Python runtime ownership for the domain rather than adding a second producer/consumer path"
        in normalized
    )


def test_memory_rebuild_phase_c_blocker_artifact_is_linked_from_summary_docs():
    blocker = _read(BLOCKER_PATH)
    readme = _read(README_PATH)
    job_adr = _read(JOB_SEMANTICS_ADR)

    assert "memory-rebuild-runtime-phase-c-blockers-20260331.md" in readme
    assert "memory-rebuild-runtime-phase-c-blockers-20260331.md" in job_adr
    assert "job-semantics-adr-template.md" in blocker
