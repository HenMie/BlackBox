from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PROOF_PATH = REPO_ROOT / "docs/backend-rust/phase5-blockers-proof-20260329.md"
DEPLOY_REVIEW_PATH = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
APPROVAL_PACKET_PATH = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
SHADOW_POLICY_PATH = REPO_ROOT / "docs/backend-rust/shadow-mirror-policy.md"
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_phase5_blockers_proof_keeps_scope_to_proof_not_cutover_claim():
    content = _read(PROOF_PATH)

    assert "Phase 5 Python retirement is still blocked." in content
    assert "remaining blocker set is **not** \"missing narrow switch/runtime scaffolding\"" in content
    assert "public `/api/` surface still lands on Python-owned routes" in content
    assert "owner-handoff approvals/review for broader cutover are still open" in content


def test_phase5_blockers_proof_cites_current_repo_blockers():
    content = _read(PROOF_PATH)

    assert "`nginx.conf:200-212` still sends the public `/api/` surface" in content
    assert "`docs/backend-rust/deploy-split-review.md:130-135` shows Gate C still open" in content
    assert "`docs/backend-rust/route-owner-approval-packet-20260328.md:50-55`" in content
    assert "`docs/backend-rust/shadow-mirror-policy.md:163-170`" in content
    assert "`docs/backend-rust/deploy-split-review.md:206-209`" in content


def test_phase5_blockers_proof_aligns_with_existing_summary_docs():
    proof = _read(PROOF_PATH)
    deploy_review = _read(DEPLOY_REVIEW_PATH)
    approval_packet = _read(APPROVAL_PACKET_PATH)
    shadow_policy = _read(SHADOW_POLICY_PATH)
    readme = _read(README_PATH)

    assert "Phase 5 decommission is still blocked." in readme
    assert "the current route-owner switch artifact is still narrow" in deploy_review
    assert "there is still no approved ADR/runbook set for write-owner handoff" in deploy_review
    assert "approver review of the first live shadow sample-set packet" in deploy_review
    assert "- [ ] route-owner / rollback-owner artifact approved" in approval_packet
    assert "- [ ] first live shadow sample set reviewed by approver" in approval_packet
    assert "- [ ] first live shadow sample set reviewed by approver" in shadow_policy
    assert "not blocked by a missing narrow candidate-write scaffold" in proof
