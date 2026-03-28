from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
JOB_SEMANTICS_ADR = REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
STORAGE_MIGRATION_ADR = REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
DEPLOY_REVIEW = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
EXECUTION_PLAN = REPO_ROOT / "docs/backend-rust/phase3-prereq-execution-plan.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_job_semantics_adr_stays_approval_ready_until_signoff_exists():
    job_adr = _read(JOB_SEMANTICS_ADR)
    deploy_review = _read(DEPLOY_REVIEW)
    readme = _read(README_PATH)
    execution_plan = _read(EXECUTION_PLAN)

    assert "Status: approval-ready draft" in job_adr
    assert "Adopt **Option A as the Phase 3 gate**" in job_adr
    assert "## Approval checklist" in job_adr
    assert "- [ ] parity or replay evidence exists for the first migrated job domain" in job_adr
    assert "- [ ] old-emitter shutdown proof template is linked from the rollback drill" in job_adr
    assert "- [ ] approver names and sign-off recorded" in job_adr
    assert "- `job-semantics-adr-template.md` — approval-ready draft ADR" in readme
    assert "- [ ] job semantics ADR approved" in deploy_review
    assert "job semantics ADR is approval-ready" in execution_plan
    assert "job semantics ADR or storage migration ADR is still less than approval-ready" in execution_plan


def test_storage_migration_adr_stays_approval_ready_until_signoff_exists():
    storage_adr = _read(STORAGE_MIGRATION_ADR)
    deploy_review = _read(DEPLOY_REVIEW)
    readme = _read(README_PATH)
    execution_plan = _read(EXECUTION_PLAN)

    assert "Status: approval-ready draft" in storage_adr
    assert "Adopt **Option A** for Phase 3 prerequisites." in storage_adr
    assert "## Approval checklist" in storage_adr
    assert "- [ ] mixed old/new artifact drill evidence recorded" in storage_adr
    assert "- [ ] approver names and sign-off recorded" in storage_adr
    assert "- `storage-migration-adr-template.md` — approval-ready draft ADR" in readme
    assert "- [ ] storage migration ADR approved" in deploy_review
    assert "storage migration ADR is approval-ready" in execution_plan
    assert "job semantics ADR or storage migration ADR is still less than approval-ready" in execution_plan
