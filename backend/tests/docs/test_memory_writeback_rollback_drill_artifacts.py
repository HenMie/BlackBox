from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DRILL_RECORD = (
    REPO_ROOT / "docs/backend-rust/memory-writeback-rollback-drill-20260328.md"
)
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
DEPLOY_REVIEW_PATH = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
RUNBOOK_PATH = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
EXECUTION_PLAN_PATH = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_recorded_memory_writeback_drill_keeps_narrow_stop_line():
    content = _read(DRILL_RECORD)

    assert (
        "Status: recorded live rollback drill for the narrow `memory_writeback`"
        in content
    )
    assert (
        "Artifact bundle:" in content
        and ".omx/artifacts/backend-rust-memory-writeback-rollback-drill-20260328T171512Z/"
        in content
    )
    assert "It does **not** approve:" in content
    assert "- broad public `/api` cutover" in content
    assert "- storage/artifact ownership transfer" in content
    assert "- Phase 5 Python retirement" in content


def test_recorded_memory_writeback_drill_captures_gateway_only_flip_and_probe_parity():
    content = _read(DRILL_RECORD)

    assert "up -d --no-deps blackbox-gateway" in content
    assert "Only `blackbox-gateway` changed container id" in content
    assert "`blackbox-api`, `blackbox-rust-api`, and `blackbox-frontend` stayed fixed" in content
    assert "`store`, `progress`, `embed`, `execute`, and `compress` all matched" in content
    assert "sixth observed poll" in content


def test_recorded_memory_writeback_drill_captures_expected_hybrid_emitter_boundary():
    content = _read(DRILL_RECORD)

    assert "`LPUSH taskiq` + `app.services.rag.writeback:memory_writeback_task`" in content
    assert "`LPUSH rust-memory-writeback` + `rust.memory_writeback.execute`" in content
    assert (
        "`LPUSH taskiq` +\n  `app.services.rag.writeback:memory_writeback_finalize_task`"
        in content
    )
    assert "expected hybrid boundary, not unexpected dual-writer evidence" in content


def test_recorded_memory_writeback_drill_is_linked_from_summary_docs_and_plan():
    readme = _read(README_PATH)
    deploy_review = _read(DEPLOY_REVIEW_PATH)
    runbook = _read(RUNBOOK_PATH)
    execution_plan = _read(EXECUTION_PLAN_PATH)

    assert "memory-writeback-rollback-drill-20260328.md" in readme
    assert "memory-writeback-rollback-drill-20260328.md" in deploy_review
    assert "memory-writeback-rollback-drill-20260328.md" in runbook
    assert "memory_writeback narrow live rollback drill" in execution_plan
    assert "Rust worker now closes terminal skipped/error statuses directly" in execution_plan
    assert "local `auto_fill_if_due(...)`" in execution_plan
    assert "remaining auto-fill/result-shaping subset" in execution_plan
