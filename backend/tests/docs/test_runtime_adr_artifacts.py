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
    normalized_job_adr = " ".join(job_adr.split())

    assert "Status: approval-ready draft" in job_adr
    assert "Adopt **Option A as the Phase 3 gate**" in job_adr
    assert "## Approval checklist" in job_adr
    assert "- [x] parity or replay evidence is linked for the first reviewed" in job_adr
    assert "migrated-job candidate domain" in job_adr
    assert (
        "- [x] old-emitter shutdown proof linkage is present in the rollback drill bundle"
        in job_adr
    )
    assert "- [ ] approver names and sign-off recorded" in job_adr
    assert "### Memory rebuild runtime cutover prerequisites (not yet satisfied)" in job_adr
    assert "Rust runtime lane exists in shipped topology." in job_adr
    assert "Python old-emitter shutdown is explicit for vectors mode." in job_adr
    assert "Rust worker owns vectors-mode terminal runtime semantics." in job_adr
    assert "Remaining proof is now scope-specific rather than existence proof." in job_adr
    assert (
        "the smallest truthful coupled slice is still: - `backend/app/routers/memory.py` - "
        "`backend/app/services/memory_rebuild.py` - `backend/app/taskiq_broker.py` - "
        "`docker-compose.yml` - `docker-entrypoint.sh` - "
        "`rust/crates/api-shell/src/main.rs` - Rust runtime implementation files under "
        "`rust/crates/api-shell/src/**`" in normalized_job_adr
    )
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
    assert "- [x] mixed old/new artifact drill evidence recorded" in storage_adr
    assert "storage-mixed-old-new-artifact-drill-20260331.md" in storage_adr
    assert "- [ ] approver names and sign-off recorded" in storage_adr
    assert "- `storage-migration-adr-template.md` — approval-ready draft ADR" in readme
    assert "- [ ] storage migration ADR approved" in deploy_review
    assert "storage migration ADR is approval-ready" in execution_plan
    assert "job semantics ADR or storage migration ADR is still less than approval-ready" in execution_plan


def test_runtime_adrs_keep_phase_a_signoff_metadata_scaffolds_explicit():
    job_adr = _read(JOB_SEMANTICS_ADR)
    storage_adr = _read(STORAGE_MIGRATION_ADR)
    normalized_job = " ".join(job_adr.split())
    normalized_storage = " ".join(storage_adr.split())

    assert "## Phase A approval metadata scaffold" in job_adr
    assert "approval owner: external approver (name not yet recorded in repo)" in job_adr
    assert "sign-off record to capture: approver name, verdict, date, approved job domains" in normalized_job
    assert "current reviewed job-domain scope: the narrow `memory_writeback` candidate lane only" in normalized_job
    assert "keep broader `memory_rebuild_runtime` scope excluded" in normalized_job

    assert "## Phase A approval metadata scaffold" in storage_adr
    assert "approval owner: external approver (name not yet recorded in repo)" in storage_adr
    assert "cleaner-handoff / approver sign-off evidence still remain pending" in normalized_storage
    assert "sign-off record to capture: approver name, verdict, date, approved artifact classes" in normalized_storage
    assert "remaining cleanup-handoff preconditions" in normalized_storage
    assert "cleanup-authority stop-line confirmation" in normalized_storage
    assert "keep cleanup authority excluded from any current sign-off" in normalized_storage
    assert "`PYTHON_STORAGE_CLEANUP_ENABLED`" in normalized_storage
    assert "`RUST_STORAGE_CLEANUP_OWNER_ENABLED`" in normalized_storage
    assert "default-safe operator scaffolds for step 3" in normalized_storage
    assert (
        "`cleanup_old_backups_if_enabled(...)` / `cleanup_old_exports_if_enabled(...)`"
        in normalized_storage
    )
    assert (
        "`scripts/audit_backend_rust_cleanup_authority_truth.py`, "
        "`scripts/audit_backend_rust_cleanup_authority_live_evidence.py`, and "
        "`docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md` "
        "as the current present-state Python-owned cleanup stop line"
        in normalized_storage
    )
    assert "cleanup-authority-live-field-evidence-20260407.md" in storage_adr
    assert "cleanup-authority-live-field-evidence-20260523.md" in storage_adr
    assert "re-created the live `blackbox-rust-drill` Rust api and worker services" in normalized_storage
    assert "records a live worker-container probe proving that `cleanup_old_backups` and `cleanup_old_exports` still execute from Python `app.services.backup_catalog` against mounted storage" in normalized_storage
    assert (
        "That same refresh also now records that the current Python "
        "storage-visible services `blackbox-rust-drill-blackbox-api-1`, "
        "`blackbox-rust-drill-blackbox-worker-1`, and "
        "`blackbox-rust-drill-blackbox-scheduler-1` plus the current Rust "
        "services `blackbox-rust-drill-blackbox-rust-api-1`, "
        "`blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and "
        "`blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` all "
        "share the same `/app/backend/storage` bind mount source in "
        "`docker inspect`."
        in normalized_storage
    )
    assert "verified the Rust runtime shared `/app/backend/storage`" in normalized_storage
    assert (
        "`blackbox-rust-drill-postgres-1` kept restarting with "
        "`initdb: error: directory \"/var/lib/postgresql/data\" exists but is not empty`"
        in normalized_storage
    )
    assert (
        "`blackbox-rust-drill-blackbox-api-1` kept restarting with "
        "`socket.gaierror: [Errno -2] Name or service not known` in the current log tail."
        in normalized_storage
    )
    assert ".omx/artifacts/tmp-drill-live-repair-attempt-20260407T093410Z/" in storage_adr
    assert (
        "re-materialized `/tmp/blackbox-rust-drill.env` and "
        "`/tmp/blackbox-rust-drill.override.yml`" in normalized_storage
    )
    assert "`Running database migrations...` and `/health` 200." in normalized_storage
    assert (
        "same-stack operational context only; it does **not** prove "
        "cleaner-handoff completion, artifact ownership transfer, or approver "
        "sign-off." in normalized_storage
    )


def test_execution_plan_keeps_phase3_prerequisite_start_state_and_hard_stops_explicit():
    execution_plan = _read(EXECUTION_PLAN)

    assert "Rust write ownership is still disabled." in execution_plan
    assert (
        "Remaining blockers are deploy split, control-plane ownership artifacts, and"
        in execution_plan
    )
    assert "approval-grade ADRs." in execution_plan
    assert "route owner, write owner, or rollback owner is ambiguous" in execution_plan
    assert "Python and Rust can both enqueue the same production job domain" in execution_plan
    assert "storage/artifact cleanup authority is ambiguous" in execution_plan
    assert "job semantics ADR or storage migration ADR is still less than approval-ready" in execution_plan


def test_execution_plan_keeps_phase3_ready_gate_explicit():
    execution_plan = _read(EXECUTION_PLAN)
    normalized_execution_plan = " ".join(execution_plan.split())

    assert "Phase 3 can start only if all items below are true:" in execution_plan
    assert "deploy split artifacts exist and are reviewed" in execution_plan
    assert (
        "route-owner manifest v0 exists and names a single owner chain per migrated domain"
        in normalized_execution_plan
    )
    assert "auth compatibility gate remains accepted" in execution_plan
    assert "rollback drill plan exists" in execution_plan
    assert "truth-source corpus parity evidence remains green" in execution_plan


def test_runtime_adr_readme_indexes_new_cleanup_live_remount_refresh():
    readme = _read(README_PATH)

    assert "cleanup-authority-live-field-evidence-20260523.md" in readme
