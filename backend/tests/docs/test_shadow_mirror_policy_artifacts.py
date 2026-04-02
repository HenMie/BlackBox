from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SHADOW_POLICY = REPO_ROOT / "docs/backend-rust/shadow-mirror-policy.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
ROLLBACK_PLAN = REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
ROLLBACK_TEMPLATE = REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
DEPLOY_REVIEW = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
SHADOW_PACKET = (
    REPO_ROOT / "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md"
)


def _read(path: Path) -> str:
    return path.read_text()


def test_shadow_policy_stays_approval_ready_not_approved():
    policy = _read(SHADOW_POLICY)

    assert "Status: approval-ready draft" in policy
    assert "first-live-shadow-sample-set-packet-20260328.md" in policy
    assert "This policy only permits **read-only parity capture** or **shadow replay**." in policy
    assert "It does **not** permit:" in policy
    assert "- Rust becoming a production write owner" in policy
    assert "- [x] first live shadow sample-set review packet exists" in policy
    assert "- [ ] first live shadow sample set reviewed by approver" in policy


def test_summary_docs_keep_shadow_policy_as_pre_approval_artifact():
    readme = _read(BACKEND_RUST_README)
    rollback_plan = _read(ROLLBACK_PLAN)
    rollback_template = _read(ROLLBACK_TEMPLATE)
    deploy_review = _read(DEPLOY_REVIEW)

    assert "`shadow-mirror-policy.md` — approval-ready shadow / mirror" in readme
    assert "Related shadow policy:" in rollback_plan
    assert "`docs/backend-rust/shadow-mirror-policy.md`" in rollback_plan
    assert "This generated file is a preparation artifact only." in rollback_plan
    assert "- [ ] shadow / mirror policy approved for this candidate domain" in rollback_template
    assert "approval-ready draft job/storage/runbook docs now exist" in deploy_review
    assert "no approved ADR/runbook set for write-owner handoff" in deploy_review


def test_shadow_packet_is_linked_to_policy_and_stays_pre_approval():
    packet = _read(SHADOW_PACKET)

    assert "Status: review-ready packet (approver review pending)" in packet
    assert "shadow-mirror-policy.md" in packet
    assert "It is a reviewer-facing preparation artifact only." in packet
    assert "- [ ] first live shadow sample set reviewed by approver" in packet
