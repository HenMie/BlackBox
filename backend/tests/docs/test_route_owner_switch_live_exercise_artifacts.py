from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SUMMARY_PATH = (
    REPO_ROOT / "docs/backend-rust/route-owner-switch-live-exercise-20260328.md"
)
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
DEPLOY_REVIEW_PATH = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
RUNBOOK_PATH = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_route_owner_switch_live_exercise_summary_keeps_pre_approval_stop_line():
    content = _read(SUMMARY_PATH)

    assert (
        "Status: recorded live exercise for the current draft narrow candidate-write"
        in content
    )
    assert "This document is **not** an approved cutover artifact." in content
    assert "does **not** prove:" in content
    assert "- broad public `/api` route-owner cutover" in content
    assert "- approved route-owner / rollback-owner sign-off" in content
    assert "- Phase 5 Python retirement" in content


def test_route_owner_switch_live_exercise_summary_tracks_all_three_candidate_domains():
    content = _read(SUMMARY_PATH)

    assert "`CHAT_API_UPSTREAM`" in content
    assert "`TOKEN_USAGE_API_UPSTREAM`" in content
    assert "`MEMORY_WRITEBACK_API_UPSTREAM`" in content
    assert "chat-message-stream-rollback-drill-20260328.md" in content
    assert "token-usage-rollback-drill-20260328.md" in content
    assert "memory-writeback-rollback-drill-20260328.md" in content
    assert "only `blackbox-gateway` changed container id" in content


def test_route_owner_switch_live_exercise_summary_is_linked_from_summary_docs():
    readme = _read(README_PATH)
    deploy_review = _read(DEPLOY_REVIEW_PATH)
    runbook = _read(RUNBOOK_PATH)

    assert "route-owner-switch-live-exercise-20260328.md" in readme
    assert "route-owner-switch-live-exercise-20260328.md" in deploy_review
    assert "route-owner-switch-live-exercise-20260328.md" in runbook
