from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PACKET_PATH = (
    REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
)
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
DEPLOY_REVIEW_PATH = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
SHADOW_POLICY_PATH = REPO_ROOT / "docs/backend-rust/shadow-mirror-policy.md"
APPROVAL_PACKET_PATH = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)


def _read(path: Path) -> str:
    return path.read_text()


def test_first_live_shadow_sample_set_packet_stays_pre_approval_and_review_only():
    content = _read(PACKET_PATH)

    assert "Status: review-ready packet (approver review pending)" in content
    assert "It is a reviewer-facing preparation artifact only." in content
    assert "It does **not** by itself approve or prove:" in content
    assert "- live shadow enablement" in content
    assert "- broad public `/api` cutover" in content
    assert "- Phase 5 Python retirement" in content


def test_first_live_shadow_sample_set_packet_points_to_stable_sample_sources():
    content = _read(PACKET_PATH)

    assert "provider_validation_contracts.json" in content
    assert "memory_retrieve_contracts.json" in content
    assert "chat_sse_contracts.json" in content
    assert "async_job_contracts.json" in content
    assert "`not_attempted`" in content
    assert "`blocked_by_policy`" in content


def test_first_live_shadow_sample_set_packet_links_boundary_evidence():
    content = _read(PACKET_PATH)

    assert "shadow-mirror-policy.md" in content
    assert "route-owner-manifest-v0.md" in content
    assert "route-owner-switch-live-exercise-20260328.md" in content
    assert "chat-message-stream-rollback-drill-20260328.md" in content
    assert "token-usage-rollback-drill-20260328.md" in content
    assert "memory-writeback-rollback-drill-20260328.md" in content
    assert "not missing reviewer-packet" in content


def test_first_live_shadow_sample_set_packet_is_linked_from_summary_docs():
    readme = _read(README_PATH)
    deploy_review = _read(DEPLOY_REVIEW_PATH)
    shadow_policy = _read(SHADOW_POLICY_PATH)
    approval_packet = _read(APPROVAL_PACKET_PATH)

    assert "first-live-shadow-sample-set-packet-20260328.md" in readme
    assert "first-live-shadow-sample-set-packet-20260328.md" in deploy_review
    assert "first-live-shadow-sample-set-packet-20260328.md" in shadow_policy
    assert "first-live-shadow-sample-set-packet-20260328.md" in approval_packet


def test_first_live_shadow_sample_set_packet_keeps_review_metadata_scaffold_explicit():
    content = _read(PACKET_PATH)
    normalized = " ".join(content.split())

    assert "## Approver review metadata scaffold" in content
    assert "External approver (name not yet recorded in repo)" in content
    assert "Review-ready; external review pending" in content
    assert "approver name, review date, verdict, accepted sample sets, blocked sample sets" in content
    assert (
        "Until that record exists, this packet must be described as **review-ready**,\n"
        "not reviewed or approved."
        in content
    )
    assert "the remaining blocker is now **approver review**, not missing reviewer-packet preparation" in normalized
