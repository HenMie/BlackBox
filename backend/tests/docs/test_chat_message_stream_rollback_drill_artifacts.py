from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DRILL_RECORD = (
    REPO_ROOT / "docs/backend-rust/chat-message-stream-rollback-drill-20260328.md"
)
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
DEPLOY_REVIEW_PATH = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
RUNBOOK_PATH = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
EXECUTION_PLAN_PATH = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_recorded_chat_message_stream_drill_keeps_narrow_stop_line():
    content = _read(DRILL_RECORD)

    assert (
        "Status: recorded live rollback drill for the narrow `chat_message_stream`"
        in content
    )
    assert (
        "Artifact bundle:" in content
        and ".omx/artifacts/backend-rust-chat-message-stream-rollback-drill-20260328T185915Z/"
        in content
    )
    assert "It does **not** approve:" in content
    assert "- broad public `/api` cutover" in content
    assert "- Phase 5 Python retirement" in content
    assert "The public `/api/v1/conversations` SSE surface" in content


def test_recorded_chat_message_stream_drill_captures_gateway_only_control_plane_change():
    content = _read(DRILL_RECORD)

    assert "up -d --no-deps blackbox-gateway" in content
    assert "Only `blackbox-gateway` changed container id" in content
    assert "`blackbox-api`, `blackbox-rust-api`, and `blackbox-frontend` stayed fixed" in content
    assert "sixth observed poll" in content


def test_recorded_chat_message_stream_drill_captures_narrow_write_path_proof():
    content = _read(DRILL_RECORD)

    assert "message-start" in content
    assert "message-content" in content
    assert "chat-finalize" in content
    assert "chat-rust-drill-finalize-baseline" in content
    assert "chat-python-drill-finalize-rollback" in content
    assert "chat-rust-drill-finalize-restored" in content
    assert "the finalize path also performs a real `token_usage_ledger` write" in content


def test_recorded_chat_message_stream_drill_is_linked_from_summary_docs_and_plan():
    readme = _read(README_PATH)
    deploy_review = _read(DEPLOY_REVIEW_PATH)
    runbook = _read(RUNBOOK_PATH)
    execution_plan = _read(EXECUTION_PLAN_PATH)

    assert "chat-message-stream-rollback-drill-20260328.md" in readme
    assert "chat-message-stream-rollback-drill-20260328.md" in deploy_review
    assert "chat-message-stream-rollback-drill-20260328.md" in runbook
    assert "chat_message_stream narrow live rollback drill" in execution_plan
