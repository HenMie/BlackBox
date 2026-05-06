from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = REPO_ROOT / "scripts" / "render_backend_rust_rollback_drill_bundle.py"
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
DEPLOY_REVIEW_PATH = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
ROLLBACK_PLAN_PATH = REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
RUNBOOK_PATH = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
TEMPLATE_PATH = REPO_ROOT / "docs/backend-rust/rollback-drill-dry-run-template.md"
ROUTE_OWNER_MANIFEST_PATH = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
NGINX_CONF_PATH = REPO_ROOT / "nginx.conf"
DOCKER_COMPOSE_PATH = REPO_ROOT / "docker-compose.yml"


def _load_renderer_module():
    spec = importlib.util.spec_from_file_location(
        "rollback_drill_bundle_renderer",
        SCRIPT_PATH,
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _render(candidate_domain: str) -> str:
    return subprocess.check_output(
        [
            sys.executable,
            str(SCRIPT_PATH),
            "--candidate-domain",
            candidate_domain,
        ],
        text=True,
    )


def test_default_template_matches_rendered_chat_message_stream_bundle():
    rendered = _render("chat_message_stream")
    assert TEMPLATE_PATH.read_text() == rendered


def test_renderer_supports_all_current_candidate_domains():
    cases = {
        "chat_message_stream": (
            "Candidate domain: chat message stream write path",
            "`CHAT_API_UPSTREAM`",
            "`/api/v1/conversations`",
            "Public conversations SSE traffic still lands on Python; only the narrow write-producing internals are switchable.",
        ),
        "token_usage_ledger": (
            "Candidate domain: token usage ledger write path",
            "`TOKEN_USAGE_API_UPSTREAM`",
            "`/api/v1/usage/tokens`",
            "The public token-usage read/manual aggregate prefix is now rollback-scoped through TOKEN_USAGE_API_UPSTREAM; the broader token ledger write lane remains narrow and does not transfer chat/conversation ownership, broad /api, scheduler ownership, or Python retirement.",
        ),
        "memory_writeback": (
            "Candidate domain: memory writeback producer / consumer primitives",
            "`MEMORY_WRITEBACK_API_UPSTREAM`",
            "`/api/v1/memory`",
            "Python still owns memory CRUD, rebuild runtime, and the auto-fill/result-shaping follow-up subset; Rust already closes terminal skipped/error statuses directly, and only the narrow writeback internals are switchable.",
        ),
    }

    for candidate_domain, expected_fragments in cases.items():
        rendered = _render(candidate_domain)
        for fragment in expected_fragments:
            assert fragment in rendered
        assert "recorded rollback drill with real operator names and timestamps" in rendered


def test_docs_reference_the_rendered_rollback_bundle_artifact():
    readme = README_PATH.read_text()
    deploy_review = DEPLOY_REVIEW_PATH.read_text()
    rollback_plan = ROLLBACK_PLAN_PATH.read_text()
    runbook = RUNBOOK_PATH.read_text()

    assert "rollback-drill-dry-run-template.md" in readme
    assert "render_backend_rust_rollback_drill_bundle.py" in rollback_plan
    assert "rollback-drill-dry-run-template.md" in rollback_plan
    assert "rollback-drill-dry-run-template.md" in runbook
    assert "rollback drill evidence recorded" in deploy_review


def test_rollback_drill_template_requires_auth_hybrid_truth_audit():
    template = TEMPLATE_PATH.read_text()

    assert "Auth hybrid truth audit: `scripts/audit_backend_rust_auth_hybrid_truth.py`" in template
    assert (
        "- [ ] auth hybrid truth audit still passes so `/api/v1/auth/*` remains "
        "a narrow route-family exception instead of silent broad `/api/` drift"
        in template
    )
    assert "python3 scripts/audit_backend_rust_auth_hybrid_truth.py --artifacts-dir .omx/artifacts/auth-hybrid-truth-audit" in template
    assert "auth hybrid truth audit artifact: `.omx/artifacts/auth-hybrid-truth-audit/summary.json`" in template


def test_rollback_plan_stays_approval_ready_after_narrow_drill_is_recorded():
    rollback_plan = ROLLBACK_PLAN_PATH.read_text()
    template = TEMPLATE_PATH.read_text()

    assert "Status: approval-ready draft" in rollback_plan
    assert "This generated file is a preparation artifact only." in rollback_plan
    assert "It does **not** count as a" in rollback_plan
    assert (
        "- [x] one dry-run execution recorded with real operator names and timestamps"
        in rollback_plan
    )
    assert "chat-message-stream-rollback-drill-20260328.md" in rollback_plan
    assert "memory-writeback-rollback-drill-20260328.md" in rollback_plan
    assert "token-usage-rollback-drill-20260328.md" in rollback_plan
    assert "Status: dry-run template only (not an executed drill)" in template
    assert "storage/artifact ownership transfer" in template
    assert "Phase 5 Python retirement" in template
    assert (
        "does **not** satisfy the “recorded rollback drill with real operator names and timestamps” gate by itself."
        in template
    )


def test_rollback_drill_scope_and_single_writer_stop_lines_stay_explicit():
    rollback_plan = ROLLBACK_PLAN_PATH.read_text()
    template = TEMPLATE_PATH.read_text()
    runbook = RUNBOOK_PATH.read_text()
    normalized_plan = " ".join(rollback_plan.split())

    assert 'the candidate domain is narrower than "chat router as a whole"' in normalized_plan
    assert (
        "if the flip requires rebuilding API/worker images, the drill fails "
        "immediately because the deploy split prerequisite is not met."
        in normalized_plan
    )
    assert "stop any further ownership expansion for the candidate domain" in rollback_plan
    assert "only one active write owner exists before and after rollback" in rollback_plan
    assert (
        "route-owner manifest still names a single production owner and rollback "
        "target" in template
    )
    assert (
        "production public route owner must remain Python unless a separately "
        "approved cutover artifact exists" in template
    )
    assert "Python and Rust can both enqueue the same production job type" in runbook
    assert "scheduler uniqueness is unproven" in runbook
    assert "rollback requires image rebuild or multi-service manual surgery" in runbook
    assert "route owner is ambiguous" in runbook
    assert "storage cleanup owner is ambiguous" in runbook


def test_rollback_evidence_bundle_requirements_stay_explicit():
    rollback_plan = ROLLBACK_PLAN_PATH.read_text()
    template = TEMPLATE_PATH.read_text()
    runbook = RUNBOOK_PATH.read_text()

    assert "health-check output" in rollback_plan
    assert "emitter shutdown / reactivation proof" in rollback_plan
    assert "queue or job-state observation proving a single active writer" in rollback_plan
    assert "post-rollback request or replay verdict" in rollback_plan
    assert "linked command logs under approved team state artifacts" in rollback_plan
    assert "rollback dry-run or live rollback proof" in runbook
    assert "healthcheck output links: `<fill-me>`" in template
    assert "write-owner proof: `<fill-me>`" in template
    assert "post-rollback request or replay proof: `<fill-me>`" in template
    assert "pass/fail verdict: `<fill-me>`" in template


def test_runbook_keeps_old_emitter_shutdown_and_cutover_evidence_requirements():
    runbook = RUNBOOK_PATH.read_text()

    assert "disable Python producer path" in runbook
    assert "confirm no new Python enqueues for that domain" in runbook
    assert "confirm no duplicate cron producer remains enabled" in runbook
    assert "record proof command/log link" in runbook
    assert "route-owner manifest revision" in runbook
    assert "parity summary linked to truth-source corpus" in runbook
    assert "emitter shutdown proof" in runbook
    assert "healthcheck results for API / worker / scheduler" in runbook
    assert "rollback dry-run or live rollback proof" in runbook


def test_rollback_plan_and_template_keep_operator_evidence_capture_explicit():
    rollback_plan = ROLLBACK_PLAN_PATH.read_text()
    template = TEMPLATE_PATH.read_text()
    runbook = RUNBOOK_PATH.read_text()

    assert "route owner: `<fill-me>`" in template
    assert "write owner: `<fill-me>`" in template
    assert "rollback owner: `<fill-me>`" in template
    assert "observer: `<fill-me>`" in template
    assert "- [ ] deploy split artifacts reviewed" in template
    assert "- [ ] route-owner manifest still names a single production owner and rollback target" in template
    assert "- [ ] job semantics ADR approved" in template
    assert "- [ ] storage migration ADR approved" in template
    assert "- [ ] shadow / mirror policy approved for this candidate domain" in template
    assert "- [ ] operator names, timestamps, and evidence output location chosen" in template
    assert "current route-owner manifest revision" in rollback_plan
    assert "current traffic mode for the candidate domain" in rollback_plan
    assert "current write owner and job emitter owner" in rollback_plan
    assert "latest health checks for API / worker / scheduler lanes" in rollback_plan
    assert "latest shadow/parity verdict bundle for the candidate domain" in rollback_plan
    assert "verify old Python producer/emitter is the only active writer" in runbook
    assert "record rollback timestamp, operator, and evidence" in runbook
    assert "preferred initial mode: `shadow` or reviewed canary-only internal route selection" in template
    assert (
        "operator command placeholder: `<fill with reviewed command that changes "
        "CHAT_API_UPSTREAM without rebuilding images>`" in template
    )
    assert "route-owner manifest revision: `<fill-me>`" in template
    assert "control-plane change reference: `<fill-me>`" in template
    assert "rollback trigger used: `<fill-me>`" in template
    assert "trigger timestamp: `<fill-me>`" in template
    assert "rollback completion timestamp: `<fill-me>`" in template
    assert (
        "reset `CHAT_API_UPSTREAM` to `blackbox-api:${BACKEND_PORT:-8000}` or "
        "other reviewed Python-owned value" in template
    )
    assert "capture the exact rollback command/log reference: `<fill-me>`" in template


def test_rollback_plan_evidence_summary_requirements_stay_explicit():
    rollback_plan = ROLLBACK_PLAN_PATH.read_text()

    assert "operator names and roles" in rollback_plan
    assert "candidate domain name" in rollback_plan
    assert "rollback trigger used" in rollback_plan
    assert "control-plane change reference" in rollback_plan
    assert "overall pass/fail summary" in rollback_plan
    assert "checked-in markdown summary under `docs/backend-rust/`" in rollback_plan
    assert "linked parity evidence from fixture-backed or shadow-safe runs" in rollback_plan


def test_rollback_pass_fail_and_recovery_stop_lines_stay_explicit():
    rollback_plan = ROLLBACK_PLAN_PATH.read_text()
    template = TEMPLATE_PATH.read_text()

    assert "fresh requests or replay samples are served by Python again" in rollback_plan
    assert "the rollback target (Python) serves the candidate domain again" in rollback_plan
    assert "the Rust lane is visibly disabled or shadow-only after rollback" in rollback_plan
    assert (
        "the evidence bundle is complete enough for a reviewer to replay the "
        "decision" in rollback_plan
    )
    assert "revert route ownership to Python" in rollback_plan
    assert "keep Rust production-write ownership disabled" in rollback_plan
    assert "Python healthchecks green" in template
    assert "Rust lane disabled or shadow-only again" in template
    assert "fresh request or replay served by Python-owned lane again" in template
    assert "no dual writer / dual emitter evidence remains" in template
    assert "storage/artifact ownership still singular" in template


def test_rollback_trigger_and_required_step_guards_stay_explicit():
    template = TEMPLATE_PATH.read_text()
    runbook = RUNBOOK_PATH.read_text()

    assert "parity mismatch above threshold" in template
    assert "Rust lane healthcheck failed after flip" in template
    assert "evidence of dual producer / dual writer" in template
    assert "storage or cleanup authority ambiguity" in template
    assert "operator could not prove active write owner quickly enough" in template
    assert "disable any Rust write mode specific to this candidate domain" in template
    assert "operator control-plane change reference: `<fill-me>`" in template
    assert "flip route owner from Rust back to Python" in runbook
    assert "disable Rust write owner for that domain" in runbook
    assert "verify scheduler uniqueness for any cron-owned domain" in runbook
    assert "verify storage/artifact cleanup authority is singular" in runbook


def test_renderer_candidate_domains_stay_aligned_with_manifest_and_gateway_truth():
    module = _load_renderer_module()
    manifest = ROUTE_OWNER_MANIFEST_PATH.read_text()
    nginx_conf = NGINX_CONF_PATH.read_text()
    docker_compose = DOCKER_COMPOSE_PATH.read_text()

    for domain in module.CANDIDATE_DOMAINS.values():
        assert domain["label"] in manifest
        assert domain["switch_env"] in nginx_conf
        assert domain["switch_env"] in docker_compose

        for route in domain["internal_routes"].split(", "):
            if "*" in route:
                route_prefix = route.rstrip("*")
                assert route_prefix in nginx_conf
            else:
                assert f"location = {route} {{" in nginx_conf
