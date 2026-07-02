from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
BLOCKERS_PATH = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_PATH = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


def _read(path: Path) -> str:
    return path.read_text()


def test_phase5_blocker_matrix_stays_nonclaiming_after_rust_default_ingress():
    content = _read(BLOCKERS_PATH)

    assert "Status: evidence-grounding draft (not a decommission approval)" in content
    assert "This artifact does **not** approve Phase 5 decommission." in content
    assert "Broad public `/api` route ownership now defaults to Rust" in content
    assert "Broad public `/api` ingress no longer blocks Phase 5" in content
    assert "Auth route-family Python rollback dependency is retired" in content
    assert "Candidate-write routing is still narrow and hybrid" in content
    assert "Runtime/scheduler ownership is source-bound Rust default" in content
    assert "Storage / artifact ownership still remains Python" in content
    assert "Approval and shadow-review gates remain open" in content
    assert "Broader expansion beyond the reviewed narrow lanes is still unapproved" in content
    assert "completed Phase 5 Python decommission" in content


def test_phase5_blocker_matrix_names_exact_repo_truth_files():
    content = _read(BLOCKERS_PATH)

    for needle in [
        "backend/app/main.py",
        "nginx.conf",
        "docker-entrypoint.sh",
        "rust/crates/api-shell/src/public_api/auth.rs",
        "backend/app/services/rust_candidate_write.py",
        "rust/crates/api-shell/src/runtime_domain_ownership.rs",
        "backend/app/taskiq_broker.py",
        "backend/app/taskiq_scheduler.py",
        "backend/app/services/backup.py",
        "docs/backend-rust/job-semantics-adr-template.md",
        "backend/app/services/backup_catalog.py",
        "backend/app/services/backup_restore.py",
        "backend/app/services/media.py",
        "docs/backend-rust/storage-migration-adr-template.md",
        "docs/backend-rust/public-backup-read-gateway-verification.md",
        "docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md",
        "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md",
        "scripts/audit_backend_rust_cleanup_authority_live_evidence.py",
        "scripts/audit_backend_rust_backup_public_read_live_rollback.py",
        "docs/backend-rust/public-auth-gateway-verification.md",
        "docs/backend-rust/control-plane-rollback-runbook.md",
        "scripts/audit_backend_rust_backup_restore_followup_truth.py",
        "scripts/audit_backend_rust_backup_public_helper_truth.py",
        "scripts/audit_backend_rust_backup_public_read_hybrid_truth.py",
        "scripts/audit_backend_rust_backup_public_read_review_evidence.py",
        "scripts/audit_backend_rust_auth_hybrid_truth.py",
        "scripts/audit_backend_rust_auth_review_evidence.py",
        "docs/backend-rust/route-owner-approval-packet-20260328.md",
        "docs/backend-rust/shadow-mirror-policy.md",
        "docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md",
        "scripts/audit_backend_rust_phase_a_signoff_scaffolds.py",
        "scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py",
        "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py",
        "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py",
        "scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py",
        "docs/backend-rust/deploy-split-review.md",
        "docs/backend-rust/published-release-image-audit-20260401.md",
        "scripts/audit_backend_rust_gate_b5_release_proof.py",
        "docs/backend-rust/route-owner-switch-live-exercise-20260328.md",
        "docs/backend-rust/chat-message-stream-rollback-drill-20260328.md",
        "docs/backend-rust/token-usage-rollback-drill-20260328.md",
        "docs/backend-rust/memory-writeback-rollback-drill-20260328.md",
    ]:
        assert needle in content


def test_phase5_blocker_matrix_mentions_backup_shadow_control_plane_as_internal_only():
    content = _read(BLOCKERS_PATH)

    assert "BACKUP_READ_API_UPSTREAM" in content
    assert "backup public-read shadow lookup" in content
    assert "GET /api/v1/data/backups" in content
    assert (
        "backup/export/restore writes outside exact public ingress rows, "
        "restore/import runtime closeout, storage ownership, and broad rollback "
        "authority remain separate Python-owned residuals"
        in content
    )
    assert (
        "Exact export trigger/download, exact backup trigger, exact restore "
        "trigger, and exact import trigger are now narrow Rust gateway exceptions "
        "only"
        in content
    )


def test_phase5_blocker_matrix_names_published_release_image_gap_explicitly():
    content = _read(BLOCKERS_PATH)

    assert "truthful split-runtime pair `v0.2.9` and `v0.2.11` exists for the auth-lane trio" in content
    assert "recorded published-image rollback artifact proves that pair can be exercised" in content
    assert "published auth-lane rollback proof is now closed for the reviewed trio" in content
    assert "broader expansion remains unapproved because storage/artifact ownership, shipped-path write/stop-writing/real-handoff rollback proof, and approval/review gates remain open" in content


def test_backend_rust_readme_links_exact_phase5_blocker_matrix():
    readme = _read(README_PATH)
    normalized_readme = " ".join(readme.split())

    assert "phase5-decommission-blockers-20260329.md" in readme
    assert "Phase 5 decommission is still blocked." in readme
    assert "future reviews name exact Python-owned files and open approval gates" in readme
    assert "current narrow switch/drill evidence plus the Rust-owned auth evidence as route-family-specific confidence only" in normalized_readme
    assert "not as approval for broader route-owner" in normalized_readme
    assert (
        "backup public-read shadow compare remains a Rust **internal control-plane only** surface"
        in normalized_readme
    )


def test_phase5_blocker_matrix_treats_auth_truth_audit_as_route_family_confidence_only():
    content = _read(BLOCKERS_PATH)
    normalized = " ".join(content.split())

    assert "scripts/audit_backend_rust_auth_hybrid_truth.py" in content
    assert (
        "treat the executable auth truth audit as route-family-specific confidence "
        "only, not as approval for broader route-owner expansion, broad public "
        "`/api` cutover, non-auth Python router retirement, or Phase 5 "
        "decommission."
        in normalized
    )


def test_phase5_blocker_matrix_keeps_backup_restore_followup_anchor_narrow():
    content = _read(BLOCKERS_PATH)
    normalized = " ".join(content.split())

    assert "scripts/audit_backend_rust_backup_restore_followup_truth.py" in content
    assert (
        "The landed `backup_restore_vector_rebuild_followup` anchor plus "
        "candidate_write restore-start job-emitter prep helper plus its "
        "route-level non-basename archive filename guard before service lookup plus internal restore archive "
        "preflight adapter plus internal restore closeout-plan adapter plus "
        "public restore trigger exact-match ingress/job-emitter helper plus its route-level invalid "
        "filename guard before backup-list lookup plus restore_archive "
        "readability/import/profile/normalization/preflight/stage prep "
        "(including Python import-row normalization for legacy sticker tags, "
        "AICharacter profile-field clears, default conversation profile "
        "backfill, and restorable user metadata fields) plus "
        "restore_closeout_plan completed/failed closeout shape plus "
        "user-status reset prep still stay beneath those Python-owned "
        "export/restore worker-closeout and storage/artifact stop lines; they "
        "are internal prep reductions only, not restore execution handoff, "
        "public `/api/v1/data` cutover, or storage/artifact rollback handoff."
        in normalized
    )


def test_phase5_blocker_matrix_keeps_backup_public_helper_truth_narrow():
    content = _read(BLOCKERS_PATH)
    normalized = " ".join(content.split())

    assert "scripts/audit_backend_rust_backup_public_helper_truth.py" in content
    assert (
        "Rust now serves the public `/api/v1/data` backup/export/restore/import/read "
        "ingress routes (`/backups`, `/exports`, `/export/{job_id}/download`, "
        "`/jobs/{job_id}`, `/backup`, `/export`, `/restore`, and `/import`) "
        "through exact gateway-scoped Rust routing with no mounted Python "
        "`/api/v1/data` public ingress rollback target."
        in normalized
    )
    assert (
        "Restore/import runtime closeout beyond exact trigger routes, scheduler/runtime, "
        "storage/artifact safety, and broad `/api` ownership stay below that public "
        "ingress boundary and remain separate nonclaims."
        in normalized
    )


def test_phase5_blocker_matrix_keeps_backup_public_read_hybrid_operator_evidence_narrow():
    content = _read(BLOCKERS_PATH)
    normalized = " ".join(content.split())

    assert "docs/backend-rust/public-backup-read-gateway-verification.md" in content
    assert "scripts/audit_backend_rust_backup_public_read_hybrid_truth.py" in content
    assert (
        "The backup public-read hybrid now also has an explicit operator checklist and "
        "opt-in smoke coverage, but that evidence remains route-family-specific "
        "confidence only, not write/download/storage handoff or Phase 5 proof."
        in normalized
    )


def test_phase5_blocker_matrix_keeps_backup_public_read_live_rollback_evidence_narrow():
    content = _read(BLOCKERS_PATH)
    normalized = " ".join(content.split())

    assert "docs/backend-rust/backup-public-read-live-rollback-drill-20260406.md" in content
    assert "scripts/audit_backend_rust_backup_public_read_live_rollback.py" in content
    assert (
        "The backup public-read live rollback drill now records a gateway-only Rust → "
        "Python rollback and Rust restore for the narrow GET-family hybrid, but that "
        "evidence remains route-family-specific live rollback confidence only, not "
        "write/download/storage handoff or Phase 5 proof."
        in normalized
    )
    assert (
        "That rollback record is the dedicated artifact-local "
        "`blackbox-backup-read-rollback-drill` compose stack using "
        "`compose-effective-baseline.env` / `compose-effective-rollback.env` at "
        "gateway origin `http://127.0.0.1:4301`, distinct from the current "
        "`blackbox-rust-drill` tmp cleanup probe."
        in normalized
    )


def test_phase5_blocker_matrix_keeps_backup_public_read_review_evidence_narrow():
    content = _read(BLOCKERS_PATH)
    normalized = " ".join(content.split())

    assert "scripts/audit_backend_rust_backup_public_read_review_evidence.py" in content
    assert (
        "The backup public-read reviewer-facing evidence audit now keeps the "
        "route-owner packet, blocker matrix, README index, and verification map "
        "synchronized around that same narrow GET-family hybrid, but it is still "
        "review evidence only, not write/download/storage handoff, broad public "
        "`/api` cutover, or Phase 5 proof."
        in normalized
    )


def test_phase5_blocker_matrix_keeps_storage_approval_gate_as_pending_only():
    content = _read(BLOCKERS_PATH)
    normalized = " ".join(content.split())

    assert (
        "The storage migration ADR still remains approval-ready plus "
        "approver-pending only: mixed old/new compatibility evidence exists, but "
        "cleanup authority stays Python-owned and cleaner-handoff proof is still "
        "missing."
        in normalized
    )


def test_phase5_blocker_matrix_keeps_cleanup_disablement_scaffold_narrow():
    content = _read(BLOCKERS_PATH)
    normalized = " ".join(content.split())

    assert (
        "`backend/app/config.py` now exposes `RUST_STORAGE_CLEANUP_OWNER_ENABLED` "
        "with default `False`"
        in normalized
    )
    assert (
        "`backend/app/config.py` still exposes `PYTHON_STORAGE_CLEANUP_ENABLED` "
        "with default `True`"
        in normalized
    )
    assert "`cleanup_old_backups_if_enabled(...)` / `cleanup_old_exports_if_enabled(...)`" in content
    assert (
        "That default-enabled scaffold is not old-cleaner disablement proof or "
        "cleanup-handoff completion."
        in normalized
    )


def test_phase5_blocker_matrix_keeps_live_cleanup_field_evidence_narrow():
    content = _read(BLOCKERS_PATH)
    normalized = " ".join(content.split())

    assert "docs/backend-rust/cleanup-authority-live-field-evidence-20260407.md" in content
    assert "scripts/audit_backend_rust_cleanup_authority_live_evidence.py" in content
    assert (
        "The cleanup-authority live field evidence now records current Python "
        "worker-backed cleanup execution against live storage mounts, but that "
        "evidence proves present Python ownership only, not cleaner-handoff / "
        "old-cleaner-disablement proof completion or storage/artifact handoff."
        in normalized
    )
    assert (
        "That same refresh also records the current Python storage-visible services "
        "`blackbox-rust-drill-blackbox-api-1`, "
        "`blackbox-rust-drill-blackbox-worker-1`, and "
        "`blackbox-rust-drill-blackbox-scheduler-1` still bind-mounted "
        "`/tmp/blackbox-rust-drill/storage` into `/app/backend/storage`"
        in normalized
    )
    assert (
        "while the current Rust services "
        "`blackbox-rust-drill-blackbox-rust-api-1`, "
        "`blackbox-rust-drill-blackbox-rust-memory-writeback-worker-1`, and "
        "`blackbox-rust-drill-blackbox-rust-memory-rebuild-worker-1` had no "
        "`/app/backend/storage` bind mount in `docker inspect`."
        in normalized
    )
    assert ".omx/artifacts/cleanup-authority-live-field-evidence-20260407-refresh/" in content
    assert (
        "were both `running` with docker inspect health `healthy`; postgres logs "
        "still retained the historical"
        in normalized
    )
    assert (
        "while the current API tail no longer showed "
        "`socket.gaierror: [Errno -2] Name or service not known`."
        in normalized
    )


def test_phase5_blocker_matrix_links_phase_a_and_gate_b5_executable_guards():
    content = _read(BLOCKERS_PATH)

    assert "scripts/audit_backend_rust_phase_a_signoff_scaffolds.py" in content
    assert "scripts/audit_backend_rust_gate_b5_release_proof.py" in content


def test_phase5_blocker_matrix_keeps_runtime_scheduler_blocker_decomposed():
    content = _read(BLOCKERS_PATH)
    normalized = " ".join(content.split())

    assert "scripts/audit_backend_rust_memory_rebuild_phase_c_truth.py" in content
    assert "scripts/audit_backend_rust_backup_creation_cron_owner_truth.py" in content
    assert "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py" in content
    assert "scripts/audit_backend_rust_table_fill_auto_fill_owner_truth.py" in content
    assert (
        "The runtime/scheduler handoff now points back to executable G100 current "
        "packets for scheduler_owner and worker_owner source-bound Rust defaults instead "
        "of a prose-only runtime blocker summary."
        in normalized
    )
    assert (
        "The runtime/scheduler handoff now also points back to executable "
        "`scripts/materialize_backend_rust_runtime_scheduler_handoff_current.py` truth"
        in normalized
    )
    assert (
        "runtime/scheduler handoff is now a completed source-bound readiness "
        "dependency for the runtime/scheduler lane only."
        in normalized
    )
    assert "scripts/audit_backend_rust_auth_review_evidence.py" in content
    assert (
        "approval/shadow-review, and broader expansion blockers now point back to executable repo-backed audits rather than prose-only summaries."
        in normalized
    )


def test_phase_d_cron_domain_prep_stays_prep_only_across_shared_sync_docs():
    blockers = _read(BLOCKERS_PATH)
    readme = _read(README_PATH)
    verification = _read(VERIFICATION_PATH)
    normalized_blockers = " ".join(blockers.split())
    normalized_readme = " ".join(readme.split())
    normalized_verification = " ".join(verification.split())

    assert "Runtime/scheduler ownership is source-bound Rust default" in normalized_blockers
    assert "Python cron/worker/emitter gates default off" in normalized_blockers
    assert (
        "persistent Rust scheduler/worker services default on for backup cron, "
        "moments/diary cron, and moments/diary worker execution"
        in normalized_blockers
    )
    assert "Runtime/scheduler handoff no longer blocks Phase 5 readiness" in normalized_blockers
    assert "**not** completed Python retirement" in normalized_blockers

    assert (
        "Phase D cron-domain prep remains prep-only in shared integration docs"
        in normalized_readme
    )
    assert "before a serial owner flip is reviewed" in normalized_readme

    assert (
        "Current shared Phase D cron-domain prep stays equally narrow"
        in normalized_verification
    )
    assert "That prep is **not** a serial owner flip, **not** a scheduler handoff, and **not** additional Phase 5 progress." in normalized_verification


def test_phase_d_backup_restore_runtime_prep_stays_prep_only_across_shared_sync_docs():
    blockers = _read(BLOCKERS_PATH)
    readme = _read(README_PATH)
    verification = _read(VERIFICATION_PATH)
    normalized_blockers = " ".join(blockers.split())
    normalized_readme = " ".join(readme.split())
    normalized_verification = " ".join(verification.split())

    assert (
        "Shared Phase D backup/export/restore runtime prep likewise stays beneath those same stop lines"
        in normalized_blockers
    )
    assert "trigger_export` still creates the public export `AsyncJob` and queues Python `export_user_task`" in normalized_blockers
    assert "This shared sync work is therefore **not** backup/export/restore runtime handoff, **not** storage/artifact handoff, and **not** public `/api/v1/data` cutover." in normalized_blockers

    assert (
        "Phase D backup/export/restore runtime prep also stays narrow in shared integration docs"
        in normalized_readme
    )
    assert "Shared D2 sync here is therefore **not** export or restore runtime handoff" in normalized_readme

    assert (
        "Current shared D2 runtime prep stays equally narrow"
        in normalized_verification
    )
    assert "This prep is **not** export runtime handoff, **not** restore runtime handoff, **not** storage/artifact handoff, and **not** public `/api` cutover." in normalized_verification
