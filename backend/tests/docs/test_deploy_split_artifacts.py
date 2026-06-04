from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
DOCKER_COMPOSE = REPO_ROOT / "docker-compose.yml"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
NGINX_CONF = REPO_ROOT / "nginx.conf"
DEPLOY_REVIEW = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
DEPLOY_INVENTORY = REPO_ROOT / "docs/backend-rust/deploy-unit-inventory.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
DEPLOY_UNIT_RESTART_DRILL = (
    REPO_ROOT / "docs/backend-rust/deploy-unit-restart-drill-20260331.md"
)
PUBLISHED_RELEASE_IMAGE_AUDIT = (
    REPO_ROOT / "docs/backend-rust/published-release-image-audit-20260401.md"
)
ROLLBACK_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
JOB_SEMANTICS_ADR = REPO_ROOT / "docs/backend-rust/job-semantics-adr-template.md"
STORAGE_MIGRATION_ADR = REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
AUTH_COMPAT_GATE = REPO_ROOT / "docs/backend-rust/auth-compat-gate-notes.md"
PUBLIC_AUTH_GATEWAY_VERIFICATION = (
    REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
)
ENV_EXAMPLE = REPO_ROOT / ".env.example"
ENV_DEV_EXAMPLE = REPO_ROOT / ".env.dev.example"
ROLLBACK_DRY_RUN_TEMPLATE = (
    REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
)
ROLLBACK_PLAN = REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
CHAT_MESSAGE_STREAM_ROLLBACK_DRILL = (
    REPO_ROOT / "docs/backend-rust/chat-message-stream-rollback-drill-20260328.md"
)
MEMORY_WRITEBACK_ROLLBACK_DRILL = (
    REPO_ROOT / "docs/backend-rust/memory-writeback-rollback-drill-20260328.md"
)
TOKEN_USAGE_ROLLBACK_DRILL = (
    REPO_ROOT / "docs/backend-rust/token-usage-rollback-drill-20260328.md"
)


def _read(path: Path) -> str:
    return path.read_text()


def test_compose_defines_split_runtime_services_and_healthchecks():
    content = _read(DOCKER_COMPOSE)

    required_services = [
        "blackbox-api:",
        "blackbox-worker:",
        "blackbox-scheduler:",
        "blackbox-frontend:",
        "blackbox-gateway:",
        "blackbox-rust-api:",
        "blackbox-rust-memory-writeback-worker:",
        "blackbox-rust-memory-rebuild-worker:",
        "blackbox-rust-export-worker:",
        "blackbox-rust-backup-worker:",
        "blackbox-rust-backup-cron-scheduler-once:",
    ]
    for service in required_services:
        assert service in content

    assert content.count("healthcheck:") >= 8
    assert "BLACKBOX_RUNTIME_ROLE: api" in content
    assert "BLACKBOX_RUNTIME_ROLE: worker" in content
    assert "BLACKBOX_RUNTIME_ROLE: scheduler" in content
    assert "BLACKBOX_RUNTIME_ROLE: gateway" in content
    assert "BLACKBOX_RUNTIME_ROLE: rust-api" in content
    assert "BLACKBOX_RUNTIME_ROLE: rust-memory-writeback-worker" in content
    assert "BLACKBOX_RUNTIME_ROLE: rust-memory-rebuild-worker" in content
    assert "BLACKBOX_RUNTIME_ROLE: rust-export-worker" in content
    assert "BLACKBOX_RUNTIME_ROLE: rust-backup-worker" in content
    assert "BLACKBOX_RUNTIME_ROLE: rust-backup-cron-scheduler-once" in content
    assert "target: ${BLACKBOX_API_BUILD_TARGET:-api-runtime}" in content
    assert "target: ${BLACKBOX_WORKER_BUILD_TARGET:-worker-runtime}" in content
    assert "target: ${BLACKBOX_SCHEDULER_BUILD_TARGET:-scheduler-runtime}" in content
    assert "target: ${BLACKBOX_FRONTEND_BUILD_TARGET:-frontend-runtime}" in content
    assert "target: ${BLACKBOX_GATEWAY_BUILD_TARGET:-gateway-runtime}" in content
    assert "target: ${BLACKBOX_RUST_API_BUILD_TARGET:-rust-api-runtime}" in content
    assert (
        "target: ${BLACKBOX_RUST_MEMORY_WRITEBACK_WORKER_BUILD_TARGET:-"
        "rust-memory-writeback-worker-runtime}" in content
    )
    assert (
        "target: ${BLACKBOX_RUST_MEMORY_REBUILD_WORKER_BUILD_TARGET:-"
        "rust-memory-rebuild-worker-runtime}" in content
    )
    assert (
        "target: ${BLACKBOX_RUST_EXPORT_WORKER_BUILD_TARGET:-"
        "rust-export-worker-runtime}" in content
    )
    assert (
        "target: ${BLACKBOX_RUST_BACKUP_WORKER_BUILD_TARGET:-"
        "rust-backup-worker-runtime}" in content
    )
    assert (
        "target: ${BLACKBOX_RUST_BACKUP_CRON_SCHEDULER_ONCE_BUILD_TARGET:-"
        "rust-backup-cron-scheduler-once-runtime}" in content
    )
    assert 'restart: "no"' in content
    assert 'PYTHON_BACKUP_CRON_ENABLED: "false"' in content
    assert (
        "image: ${BLACKBOX_RUST_BACKUP_CRON_SCHEDULER_ONCE_IMAGE:-"
        "chouann/blackbox-rust-backup-cron-scheduler-once:${BLACKBOX_VERSION:-latest}}"
        in content
    )

    assert "image: ${BLACKBOX_API_IMAGE:-chouann/blackbox-api:${BLACKBOX_VERSION:-latest}}" in content
    assert "image: ${BLACKBOX_GATEWAY_IMAGE:-chouann/blackbox-gateway:${BLACKBOX_VERSION:-latest}}" in content


def test_dockerfile_exposes_independent_runtime_targets():
    content = _read(REPO_ROOT / "Dockerfile")

    assert "FROM python:3.12-slim AS runtime-base" in content
    assert "FROM runtime-base AS api-runtime" in content
    assert "FROM runtime-base AS worker-runtime" in content
    assert "FROM runtime-base AS scheduler-runtime" in content
    assert "FROM runtime-base AS frontend-runtime" in content
    assert "FROM runtime-base AS gateway-runtime" in content
    assert "FROM runtime-base AS rust-api-runtime" in content
    assert "FROM runtime-base AS rust-memory-writeback-worker-runtime" in content
    assert "FROM runtime-base AS rust-memory-rebuild-worker-runtime" in content
    assert "FROM runtime-base AS rust-export-worker-runtime" in content
    assert "FROM runtime-base AS rust-backup-worker-runtime" in content
    assert "FROM runtime-base AS rust-backup-cron-scheduler-once-runtime" in content
    assert "COPY rust/crates ./crates" in content
    assert "COPY backend/app/services/prompt_template_defaults.json /app/backend/app/services/prompt_template_defaults.json" in content
    assert "RUN cargo build --release -p blackbox-api-shell" in content
    assert 'LABEL io.blackbox.runtime-unit="api"' in content
    assert 'LABEL io.blackbox.runtime-unit="rust-memory-writeback-worker"' in content
    assert 'LABEL io.blackbox.runtime-unit="rust-memory-rebuild-worker"' in content
    assert 'LABEL io.blackbox.runtime-unit="rust-export-worker"' in content
    assert 'LABEL io.blackbox.runtime-unit="rust-backup-worker"' in content
    assert 'LABEL io.blackbox.runtime-unit="rust-backup-cron-scheduler-once"' in content


def test_entrypoint_exposes_role_specific_launch_paths():
    content = _read(DOCKER_ENTRYPOINT)

    required_cases = [
        "api)",
        "worker)",
        "scheduler)",
        "frontend)",
        "gateway)",
        "rust-api)",
        "rust-memory-writeback-worker)",
        "rust-memory-rebuild-worker)",
        "rust-export-worker)",
        "rust-backup-worker)",
        "rust-backup-cron-scheduler-once)",
    ]
    for case in required_cases:
        assert case in content

    assert 'ROLE="${BLACKBOX_RUNTIME_ROLE:-all}"' in content
    assert "run_rust_memory_writeback_worker()" in content
    assert "run_rust_memory_rebuild_worker()" in content
    assert 'BLACKBOX_RUST_ROLE="memory-writeback-worker"' in content
    assert 'BLACKBOX_RUST_ROLE="memory-rebuild-worker"' in content
    assert 'BLACKBOX_RUST_ROLE="export-worker"' in content
    assert 'BLACKBOX_RUST_ROLE="backup-worker"' in content
    assert 'BLACKBOX_RUST_ROLE="backup-cron-scheduler-once"' in content
    assert "run_rust_backup_cron_scheduler_once()" in content
    assert "PYTHON_BACKUP_CRON_ENABLED" in content
    assert 'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"' in content
    assert "${AUTH_API_UPSTREAM}" in content


def test_gateway_config_exposes_narrow_candidate_write_switches():
    content = _read(NGINX_CONF)

    assert "env DEFAULT_API_UPSTREAM;" in content
    assert "env CHAT_API_UPSTREAM;" in content
    assert "env TOKEN_USAGE_API_UPSTREAM;" in content
    assert "env MEMORY_WRITEBACK_API_UPSTREAM;" in content
    assert "env AUTH_API_UPSTREAM;" in content
    assert "location ^~ /api/v1/auth/ {" in content
    assert "proxy_pass http://${AUTH_API_UPSTREAM};" in content
    assert "location /api/ {" in content
    assert "proxy_pass http://${DEFAULT_API_UPSTREAM};" in content
    assert "location = /_internal/candidate-write/message-start {" in content
    assert "proxy_pass http://${CHAT_API_UPSTREAM};" in content
    assert "proxy_pass http://${TOKEN_USAGE_API_UPSTREAM};" in content
    assert "proxy_pass http://${MEMORY_WRITEBACK_API_UPSTREAM};" in content


def test_candidate_write_client_uses_same_domain_scoped_switch_envs_as_gateway():
    content = _read(BACKEND_RUST_README)
    deploy_review = _read(DEPLOY_REVIEW)
    normalized_content = " ".join(content.split())
    normalized_deploy_review = " ".join(deploy_review.split())

    assert "Python candidate-write client now consumes the same domain-scoped" in content
    assert (
        "switch envs (`CHAT_API_UPSTREAM`, `TOKEN_USAGE_API_UPSTREAM`, and "
        "`MEMORY_WRITEBACK_API_UPSTREAM`)" in normalized_content
    )
    assert "BACKUP_READ_API_UPSTREAM" in deploy_review
    assert "route-owner switch surface for the approved narrow candidate lanes is therefore executable end-to-end" in normalized_deploy_review


def test_backup_public_read_shadow_switch_stays_separate_from_narrow_candidate_write_switches():
    content = _read(BACKEND_RUST_README)
    normalized_content = " ".join(content.split())

    assert "BACKUP_READ_API_UPSTREAM" in content
    assert "backup public-read shadow compare lookups plus the narrow public backup-read GET family separately" in normalized_content
    assert (
        "RUST_CANDIDATE_WRITE_BASE_URL` remains the generic fallback for the remaining "
        "non-switch-scaffold internal control-plane lookups" in normalized_content
    )


def test_backup_public_read_shadow_switch_is_seeded_in_example_envs():
    assert "BACKUP_READ_API_UPSTREAM=blackbox-rust-api:8080" in _read(ENV_EXAMPLE)
    assert "BACKUP_READ_API_UPSTREAM=127.0.0.1:8080" in _read(ENV_DEV_EXAMPLE)
    assert "AUTH_API_UPSTREAM=blackbox-rust-api:8080" in _read(ENV_EXAMPLE)
    assert "AUTH_API_UPSTREAM=127.0.0.1:8080" in _read(ENV_DEV_EXAMPLE)
    assert "BLACKBOX_API_BUILD_TARGET=api-runtime" in _read(ENV_EXAMPLE)
    assert "BLACKBOX_GATEWAY_BUILD_TARGET=gateway-runtime" in _read(ENV_EXAMPLE)
    assert "BLACKBOX_RUST_EXPORT_WORKER_BUILD_TARGET=rust-export-worker-runtime" in _read(ENV_EXAMPLE)
    assert "RUST_EXPORT_QUEUE_NAME=rust-export-artifact" in _read(ENV_EXAMPLE)
    assert "BLACKBOX_RUST_BACKUP_WORKER_BUILD_TARGET=rust-backup-worker-runtime" in _read(ENV_EXAMPLE)
    assert "RUST_BACKUP_QUEUE_NAME=rust-backup-artifact" in _read(ENV_EXAMPLE)
    assert "BLACKBOX_API_BUILD_TARGET=api-runtime" in _read(ENV_DEV_EXAMPLE)
    assert "BLACKBOX_GATEWAY_BUILD_TARGET=gateway-runtime" in _read(ENV_DEV_EXAMPLE)
    assert "BLACKBOX_RUST_EXPORT_WORKER_BUILD_TARGET=rust-export-worker-runtime" in _read(ENV_DEV_EXAMPLE)
    assert "RUST_EXPORT_QUEUE_NAME=rust-export-artifact" in _read(ENV_DEV_EXAMPLE)
    assert "BLACKBOX_RUST_BACKUP_WORKER_BUILD_TARGET=rust-backup-worker-runtime" in _read(ENV_DEV_EXAMPLE)
    assert "RUST_BACKUP_QUEUE_NAME=rust-backup-artifact" in _read(ENV_DEV_EXAMPLE)


def test_deploy_split_review_tracks_split_service_reality():
    content = _read(DEPLOY_REVIEW)
    normalized_content = " ".join(content.split())

    assert "compose now defines separate runtime services" in content
    assert "each runtime service now has its own healthcheck" in content
    assert "runtime-base-plus-per-unit-target topology" in content
    assert "runtime units now have independent build targets and release tags" in content
    assert "blackbox-rust-backup-cron-scheduler-once" in content
    assert "one-shot `blackbox-rust-backup-cron-scheduler-once` runtime unit" in content
    assert "deploy-unit-restart-drill-20260331.md" in content
    assert "service-scoped `docker compose ..." in content
    assert "per-service `BLACKBOX_*_IMAGE` overrides" in normalized_content
    assert "default public `/api/` upstream still points to Python" in content
    assert "chat-message-stream-rollback-drill-20260328.md" in content
    assert "memory-writeback-rollback-drill-20260328.md" in content
    assert "token-usage-rollback-drill-20260328.md" in content
    assert "narrow chat_message_stream rollback drill evidence recorded" in content
    assert "narrow memory_writeback rollback drill evidence recorded" in content
    assert "narrow token_usage_ledger rollback drill evidence recorded" in content
    assert "first live shadow sample-set packet" in content


def test_deploy_unit_inventory_tracks_stage_targeted_runtime_base():
    content = _read(DEPLOY_INVENTORY)
    normalized_content = " ".join(content.split())

    assert "Stage-targeted runtime base plus split runtime roles" in content
    assert "blackbox-rust-memory-writeback-worker" in content
    assert "blackbox-rust-memory-rebuild-worker" in content
    assert "blackbox-rust-export-worker" in content
    assert "blackbox-rust-backup-worker" in content
    assert "blackbox-rust-backup-cron-scheduler-once" in content
    assert "one-shot scheduler lane" in normalized_content
    assert "BACKUP_READ_API_UPSTREAM" in content
    assert "deploy-unit-restart-drill-20260331.md" in content
    assert "backup public-read shadow lookup traffic is a separate internal" in content
    assert "GET /api/v1/data/backups" in content
    assert "writes, download/file-serving" in content
    assert "explicit Docker build target / release" in content
    assert "public route-owner split is still narrow" in content
    assert "service-scoped runtime-unit restartability" in normalized_content


def test_deploy_unit_restart_drill_records_live_no_deps_restart_evidence():
    content = _read(DEPLOY_UNIT_RESTART_DRILL)
    normalized = " ".join(content.split())

    assert "Status: recorded live deploy-split restart drill" in content
    assert "scripts/run_backend_rust_deploy_unit_restart_drill.py" in content
    assert "compose-effective.env" in content
    assert "DATABASE_URL" in content
    assert "REDIS_URL" in content
    assert "blackbox-api" in content
    assert "blackbox-worker" in content
    assert "blackbox-scheduler" in content
    assert "blackbox-frontend" in content
    assert "blackbox-rust-api" in content
    assert "blackbox-rust-memory-writeback-worker" in content
    assert "blackbox-rust-memory-rebuild-worker" in content
    assert "blackbox-gateway" in content
    assert "blackbox-rust-export-worker" not in content
    assert "blackbox-rust-backup-cron-scheduler-once" not in content
    assert "postgres" in content
    assert "redis" in content
    assert "changed container id" in content
    assert "does **not** prove" in content
    assert "broad public `/api` cutover" in content
    assert "storage/artifact ownership transfer" in content
    assert "Python retirement" in content
    assert "--baseline-service-image blackbox-api=chouann/blackbox-api:<baseline-tag>" in content
    assert "--rollback-service-image blackbox-api=chouann/blackbox-api:<rollback-tag>" in content
    assert "baseline image selection" in content
    assert "before_image` / `after_image`" in content
    assert "image_tag_rollback_proof" in content
    assert "--baseline-tag v0.2.9" in content
    assert "--rollback-tag v0.2.11" in content
    assert "published-release-audit/" in content
    assert "audit_backend_rust_published_release_images.py" in content
    assert "auth-hybrid-truth-audit/" in content
    assert "audit_backend_rust_auth_hybrid_truth.py" in content
    assert "auth_hybrid_truth_preflight_artifact_dir" in content
    assert "auth_hybrid_truth_preflight_summary" in content
    assert "auth_hybrid_truth_audit_ready" in content
    assert "deploy restart evidence cannot silently proceed once the narrow auth route-family boundary drifts" in normalized
    assert "published_tag_preflight_artifact_dir" in content
    assert "published_tag_preflight_summary" in content
    assert "2026-04-01 follow-up: recorded local distinct-image rollback proof" in content
    assert "backend-rust-deploy-unit-restart-drill-20260401T155925Z-auth-image-swap-v2" in content
    assert "gate-b5-base-b2698aa" in content
    assert "gate-b5-head-8bd1e56" in content
    assert 'changed_image_services = ["blackbox-api", "blackbox-gateway", "blackbox-rust-api"]' in content
    assert "real local distinct-image rollback evidence" in content


def test_deploy_split_review_keeps_image_tag_rollback_as_remaining_stop_line():
    content = _read(DEPLOY_REVIEW)
    normalized = " ".join(content.split())

    assert "local distinct-image" in normalized
    assert "executed local distinct-image" in normalized
    assert "published-release-image-audit-20260401.md" in content
    assert "recent GitHub release tags/workflows exist for the audited set" in normalized
    assert "split-runtime publication shape applies" in normalized
    assert "v0.2.9` → `v0.2.11`" in content
    assert "recorded auth-lane published-image rollback artifact" in normalized
    assert "published image-tag rollback" in normalized
    assert (
        "still lacks broader route-family rollback evidence beyond the reviewed auth-lane trio"
        in normalized
    )


def test_ci_and_release_publish_each_runtime_unit_separately():
    ci = _read(REPO_ROOT / ".github/workflows/ci.yml")
    release = _read(REPO_ROOT / ".github/workflows/release.yml")

    assert "matrix:" in ci
    assert "- api-runtime" in ci
    assert "- rust-memory-writeback-worker-runtime" in ci
    assert "- rust-memory-rebuild-worker-runtime" in ci
    assert "- rust-export-worker-runtime" in ci
    assert "- rust-backup-worker-runtime" in ci
    assert "- rust-backup-cron-scheduler-once-runtime" in ci
    assert "target: ${{ matrix.runtime_target }}" in ci

    assert "runtime_target: api-runtime" in release
    assert "image_suffix: api" in release
    assert "runtime_target: rust-memory-writeback-worker-runtime" in release
    assert "image_suffix: rust-memory-writeback-worker" in release
    assert "runtime_target: rust-memory-rebuild-worker-runtime" in release
    assert "image_suffix: rust-memory-rebuild-worker" in release
    assert "runtime_target: rust-export-worker-runtime" in release
    assert "image_suffix: rust-export-worker" in release
    assert "runtime_target: rust-backup-worker-runtime" in release
    assert "image_suffix: rust-backup-worker" in release
    assert "runtime_target: rust-backup-cron-scheduler-once-runtime" in release
    assert "image_suffix: rust-backup-cron-scheduler-once" in release
    assert "images: ${{ env.IMAGE }}-${{ matrix.image_suffix }}" in release
    assert "target: ${{ matrix.runtime_target }}" in release


def test_backend_rust_readme_tracks_current_phase_boundary_truthfully():
    content = _read(BACKEND_RUST_README)

    assert "## Current truthful boundary" in content
    assert "/api/v1/auth` is now a gateway default → Rust hybrid route-family" in content
    assert "Phase 4 owner-boundary planning is complete." in content
    assert "Phase 5 decommission is still blocked." in content
    assert "deploy-unit-restart-drill-20260331.md" in content
    assert "published-release-image-audit-20260401.md" in content
    assert "public-auth-gateway-verification.md" in content
    assert "## Current Gate B.5 deploy split status" in content
    assert "audit_backend_rust_gate_b5_release_proof.py" in content
    assert "record a rollback drill with real operator evidence" in content
    assert "first-live-shadow-sample-set-packet-20260328.md" in content
    assert "The older “next planned increment is Phase 2a — Chat SSE shadow” boundary" in content
    assert "## Next phase boundary" not in content


def test_published_release_image_audit_doc_keeps_gate_b5_claim_truthful():
    content = _read(PUBLISHED_RELEASE_IMAGE_AUDIT)
    normalized = " ".join(content.split())

    assert "Status: recorded Gate B.5 published release rollback proof audit" in content
    assert "does **not** prove" in content
    assert "published-tag rollback rehearsal" in content
    assert "v0.2.9" in content
    assert "v0.2.11" in content
    assert "Release & Publish Docker" in content
    assert "chouann/blackbox-api:0.2.9" in content
    assert "chouann/blackbox-rust-api:0.2.11" in content
    assert "chouann/blackbox-gateway:0.2.11" in content
    assert "published_release_evidence_present = true" in content
    assert "published_image_manifests_present = true" in content
    assert "requested_runtime_publication_compatible = true" in content
    assert "compatible_local_release_tags_present = true" in content
    assert "published_tag_rollback_ready = true" in content
    assert "truthful split-runtime published baseline/rollback pair" in normalized
    assert "published release tags and per-unit Docker manifests are both present for" in content


def test_control_plane_runbook_notes_manifest_exists_but_drill_is_missing():
    content = _read(ROLLBACK_RUNBOOK)
    normalized = " ".join(content.split())

    assert "Status: approval-ready draft grounded in current Python topology" in content
    assert "approval-ready draft for the current narrow candidate-write" in content
    assert "does **not** by itself approve broad public `/api/` cutover" in content
    assert "storage/artifact ownership transfer" in content
    assert "Phase 5 Python retirement." in content
    assert "route-owner-manifest-v0.md" in content
    assert "chat-message-stream-rollback-drill-20260328.md" in content
    assert "memory-writeback-rollback-drill-20260328.md" in content
    assert "token-usage-rollback-drill-20260328.md" in content
    assert "broader domain/public-route rollback coverage" in content
    assert "generated operator-facing switch scaffold" in content
    assert "readiness artifact, not an approved broader cutover" in content
    assert "gateway upstream env vars now provide a narrow executable switch surface" in content
    assert "recorded drill evidence" in content
    assert "location ^~ /api/v1/auth/" in content
    assert "DEFAULT_API_UPSTREAM" in content
    assert "route-family-specific" in content
    assert "broader `/api/` default remains on `DEFAULT_API_UPSTREAM`" in normalized


def test_runtime_gate_docs_distinguish_approval_ready_from_approved_state():
    readme = _read(BACKEND_RUST_README)
    deploy_review = _read(DEPLOY_REVIEW)
    runbook = _read(ROLLBACK_RUNBOOK)
    job_adr = _read(JOB_SEMANTICS_ADR)
    storage_adr = _read(STORAGE_MIGRATION_ADR)
    auth_gate = _read(AUTH_COMPAT_GATE)

    assert "approval-ready draft route-owner" in readme
    assert "accepted auth compatibility pre-write gate" in readme
    assert "public-auth-gateway-verification.md" in readme
    assert "backup-public-read-live-rollback-drill-20260406.md" in readme
    assert "approval-ready draft grounded in current Python topology" in runbook
    assert "Status: approval-ready draft" in job_adr
    assert "Status: approval-ready draft" in storage_adr
    assert "Status: accepted pre-write gate notes" in auth_gate
    assert "accepted as the current auth/session compatibility pre-write" in auth_gate
    assert (
        "do **not** by themselves approve Phase 5 Python retirement" in auth_gate
    )
    assert "approval-ready draft job/storage/runbook docs now exist" in deploy_review
    assert "no approved ADR/runbook set for write-owner handoff" in deploy_review
    assert "- [ ] route-owner / rollback-owner runbook approved" in deploy_review
    assert "- [x] auth compatibility notes accepted as pre-write gate" in deploy_review


def test_phase5_blocker_docs_stay_explicit_across_summary_artifacts():
    readme = _read(BACKEND_RUST_README)
    deploy_review = _read(DEPLOY_REVIEW)

    assert "Phase 5 decommission is still blocked." in readme
    assert "- [ ] job semantics ADR approved" in deploy_review
    assert "- [ ] storage migration ADR approved" in deploy_review
    assert "- [ ] route-owner / rollback-owner runbook approved" in deploy_review
    assert "- [x] narrow chat_message_stream rollback drill evidence recorded" in deploy_review
    assert "- [x] narrow memory_writeback rollback drill evidence recorded" in deploy_review
    assert "- [x] narrow token_usage_ledger rollback drill evidence recorded" in deploy_review
    assert "It is still not ready for broad Rust production-write ownership." in deploy_review
    assert "recorded narrow chat_message_stream, memory_writeback, and token_usage_ledger drills improve rollback confidence" in deploy_review
    assert "approver review of the first live shadow sample-set packet" in deploy_review
    assert "route-owner expansion beyond the currently narrow" in deploy_review


def test_auth_compat_gate_stays_pre_write_only_until_auth_handoff_is_approved():
    readme = _read(BACKEND_RUST_README)
    deploy_review = _read(DEPLOY_REVIEW)
    auth_gate = _read(AUTH_COMPAT_GATE)
    normalized_deploy_review = " ".join(deploy_review.split())
    normalized_auth_gate = " ".join(auth_gate.split())

    assert "accepted auth compatibility pre-write gate" in readme
    assert "- [x] auth compatibility notes accepted as pre-write gate" in deploy_review
    assert (
        "there is still no approved ADR/runbook set for write-owner handoff"
        in normalized_deploy_review
    )
    assert (
        "Compatibility gate notes do **not** by themselves constitute formal external"
        in normalized_auth_gate
    )
    assert (
        "sign-off for broad write-owner handoff beyond what is already implemented"
        in normalized_auth_gate
    )
    assert "Password-format upgrades are explicitly **not** allowed as" in auth_gate
    assert "an early cutover shortcut." in auth_gate


def test_current_truthful_boundary_stays_short_of_full_backend_rust_cutover():
    readme = _read(BACKEND_RUST_README)
    deploy_review = _read(DEPLOY_REVIEW)
    normalized_readme = " ".join(readme.split())
    normalized_deploy_review = " ".join(deploy_review.split())

    assert "the approved narrow Phase 3 candidate-write slice is materially implemented" in readme
    assert "gateway default → Rust hybrid route-family" in readme
    assert (
        "but this is still **not** a full backend-Rust completion, nor a full job runtime cutover"
        in normalized_readme
    )
    assert (
        "This is the first real public route-family hybrid in the repo; it is **not** broad public `/api` cutover, and it is **not** Python retirement."
        in normalized_readme
    )
    assert (
        "no recorded rollback drill yet proving broad Rust/public traffic can be removed from traffic without image rebuild"
        in normalized_deploy_review
    )
    assert "It is still not ready for broad Rust production-write ownership." in deploy_review


def test_readme_tracks_auth_hybrid_as_route_family_specific_and_not_broad_cutover():
    readme = _read(BACKEND_RUST_README)
    normalized_readme = " ".join(readme.split())

    assert "## Current auth route-family status" in readme
    assert "AUTH_API_UPSTREAM" in readme
    assert "backend/tests/integration/test_rust_public_auth_contract.py" in readme
    assert "e2e/tests/auth-gateway.spec.ts" in readme
    assert "audit_backend_rust_auth_review_evidence.py" in readme
    assert "backend/app/routers/auth.py` still remains mounted on the Python app" in readme
    assert (
        "the auth hybrid evidence as route-family-specific confidence only, not as approval for broader route-owner expansion or broad public `/api` cutover."
        in normalized_readme
    )
    assert (
        "The reviewer-facing auth packet/blocker audit is **not** broad public `/api` cutover, **not** auth retirement, **not** live approver sign-off, and **not** Python retirement."
        in normalized_readme
    )


def test_public_auth_gateway_verification_doc_tracks_happy_path_and_replay_guard():
    content = _read(PUBLIC_AUTH_GATEWAY_VERIFICATION)
    normalized = " ".join(content.split())

    assert "location ^~ /api/v1/auth/" in content
    assert "DEFAULT_API_UPSTREAM" in content
    assert "GET {gateway}/api/v1/auth/register-status" in content
    assert "allow_public_registration" in content
    assert "If it is `false`, stop here" in content
    assert "register → login → refresh → `GET /me` → `PATCH /me`" in content
    assert "backend/tests/integration/test_rust_public_auth_contract.py" in content
    assert "e2e/tests/auth-gateway.spec.ts" in content
    assert "audit_backend_rust_auth_hybrid_truth.py" in content
    assert "This checklist verifies only the current auth route-family hybrid." in content
    assert "one-time refresh replay rejection (`401`, `Token has been revoked`)" in content
    assert (
        "unknown-email login rejection (`401` with JSON error detail)" in normalized
    )
    assert (
        "does **not** prove broad public `/api` cutover, auth retirement, or Python retirement"
        in normalized
    )
    assert "leave the broader `DEFAULT_API_UPSTREAM` public `/api/` default unchanged" in normalized


def test_verification_evidence_indexes_reviewer_auth_audit_without_overclaim():
    verification = _read(REPO_ROOT / "docs/backend-rust/verification-evidence.md")
    normalized = " ".join(verification.split())

    assert "## Reviewer-facing auth evidence audit" in verification
    assert (
        "python3 scripts/audit_backend_rust_auth_review_evidence.py --artifacts-dir .omx/artifacts/auth-review-evidence-audit"
        in verification
    )
    assert "route-owner-approval-packet-20260328.md" in verification
    assert "phase5-decommission-blockers-20260329.md" in verification
    assert "audit_backend_rust_auth_hybrid_truth.py" in verification
    assert "does **not** prove broad public `/api` cutover" in normalized
    assert "does **not** prove auth retirement" in normalized
    assert "does **not** prove live approver sign-off" in normalized
    assert "does **not** prove Python retirement" in normalized


def test_verification_evidence_indexes_gate_b5_release_proof_without_overclaim():
    verification = _read(REPO_ROOT / "docs/backend-rust/verification-evidence.md")
    normalized = " ".join(verification.split())

    assert "## Gate B.5 release-proof verification" in verification
    assert "python3 scripts/audit_backend_rust_published_release_images.py" in verification
    assert "python3 scripts/audit_backend_rust_gate_b5_release_proof.py --artifacts-dir .omx/artifacts/gate-b5-release-proof-audit" in verification
    assert "deploy-unit-restart-drill-20260331.md" in verification
    assert "published-release-image-audit-20260401.md" in verification
    assert "does **not** prove a published-tag rollback rehearsal" in normalized
    assert "does **not** prove broad public `/api` cutover" in normalized
    assert "does **not** prove Python retirement" in normalized
    assert "published release pair is ready and recorded for the auth-lane trio only" in normalized


def test_storage_artifact_ownership_stays_python_until_storage_gate_changes():
    readme = _read(BACKEND_RUST_README)
    deploy_review = _read(DEPLOY_REVIEW)
    normalized_readme = " ".join(readme.split())
    normalized_deploy_review = " ".join(deploy_review.split())

    assert (
        "keep broad public `/api/` route ownership, storage/artifact ownership, and Python retirement blocked until those approval and rehearsal gates are satisfied."
        in normalized_readme
    )
    assert (
        "storage is still shared across Python-owned runtime services, so deploy split does not by itself imply storage/artifact owner transfer"
        in normalized_deploy_review
    )
    assert "- [ ] storage migration ADR approved" in deploy_review


def test_narrow_memory_writeback_rollback_drill_is_recorded_without_broad_cutover_claims():
    readme = _read(BACKEND_RUST_README)
    deploy_review = _read(DEPLOY_REVIEW)
    rollback_plan = _read(ROLLBACK_PLAN)
    drill_record = _read(MEMORY_WRITEBACK_ROLLBACK_DRILL)
    normalized_readme = " ".join(readme.split())
    normalized_deploy_review = " ".join(deploy_review.split())

    assert (
        "while still stopping short of claiming that a real drill has been recorded."
        in normalized_readme
    )
    assert "memory-writeback-rollback-drill-20260328.md" in readme
    assert "memory-writeback-rollback-drill-20260328.md" in deploy_review
    assert "Status: recorded live rollback drill for the narrow `memory_writeback`" in drill_record
    assert (
        "route-owner switch artifact executable and regenerable without claiming a broader public `/api` cutover."
        in normalized_readme
    )
    assert (
        "no recorded rollback drill yet proving broad Rust/public traffic can be removed from traffic without image rebuild"
        in normalized_deploy_review
    )
    assert "- rollback completes without image rebuild" in rollback_plan
    assert (
        "- [x] one dry-run execution recorded with real operator names and timestamps"
        in rollback_plan
    )


def test_narrow_chat_message_stream_rollback_drill_is_recorded_without_broad_cutover_claims():
    readme = _read(BACKEND_RUST_README)
    deploy_review = _read(DEPLOY_REVIEW)
    rollback_plan = _read(ROLLBACK_PLAN)
    drill_record = _read(CHAT_MESSAGE_STREAM_ROLLBACK_DRILL)
    normalized_deploy_review = " ".join(deploy_review.split())

    assert "chat-message-stream-rollback-drill-20260328.md" in readme
    assert "chat-message-stream-rollback-drill-20260328.md" in deploy_review
    assert "Status: recorded live rollback drill for the narrow `chat_message_stream`" in drill_record
    assert "public `/api/v1/conversations` SSE surface" in drill_record
    assert (
        "no recorded rollback drill yet proving broad Rust/public traffic can be removed from traffic without image rebuild"
        in normalized_deploy_review
    )
    assert (
        "- [x] one dry-run execution recorded with real operator names and timestamps\n"
        "  for the narrow chat_message_stream candidate lane"
        in rollback_plan
    )


def test_narrow_token_usage_rollback_drill_is_recorded_without_broad_cutover_claims():
    readme = _read(BACKEND_RUST_README)
    deploy_review = _read(DEPLOY_REVIEW)
    rollback_plan = _read(ROLLBACK_PLAN)
    drill_record = _read(TOKEN_USAGE_ROLLBACK_DRILL)
    normalized_deploy_review = " ".join(deploy_review.split())

    assert "token-usage-rollback-drill-20260328.md" in readme
    assert "token-usage-rollback-drill-20260328.md" in deploy_review
    assert "Status: recorded live rollback drill for the narrow `token_usage_ledger`" in drill_record
    assert "both sides now perform real `token_usage_ledger` writes" in drill_record
    assert (
        "no recorded rollback drill yet proving broad Rust/public traffic can be removed from traffic without image rebuild"
        in normalized_deploy_review
    )
    assert (
        "- [x] one dry-run execution recorded with real operator names and timestamps\n"
        "  for the narrow token_usage_ledger candidate lane"
        in rollback_plan
    )


def test_rollback_drill_artifacts_keep_preparation_only_stop_line():
    runbook = _read(ROLLBACK_RUNBOOK)
    template = _read(ROLLBACK_DRY_RUN_TEMPLATE)

    assert "Status: dry-run template only (not an executed drill)" in template
    assert "stop line: this template does **not** approve broad `/api` cutover" in template
    assert (
        "does **not** satisfy the “recorded rollback drill with real operator names and timestamps” gate by itself."
        in template
    )
    assert "it is a readiness artifact, not an executed drill record" in runbook
