from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT_PATH = (
    REPO_ROOT / "scripts" / "render_backend_rust_route_owner_switch_bundle.py"
)
README_PATH = REPO_ROOT / "docs/backend-rust/README.md"
RUNBOOK_PATH = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
TEMPLATE_PATH = REPO_ROOT / "docs/backend-rust/route-owner-switch-dry-run-template.md"
ROUTE_OWNER_MANIFEST_PATH = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
DEPLOY_REVIEW_PATH = REPO_ROOT / "docs/backend-rust/deploy-split-review.md"
NGINX_CONF_PATH = REPO_ROOT / "nginx.conf"
DOCKER_COMPOSE_PATH = REPO_ROOT / "docker-compose.yml"
ENV_EXAMPLE_PATH = REPO_ROOT / ".env.example"


def _load_renderer_module():
    spec = importlib.util.spec_from_file_location(
        "route_owner_switch_bundle_renderer",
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
            "reviewed `.env.example` value: `blackbox-rust-api:8080`",
            "Public conversations SSE traffic still lands on Python; only the narrow write-producing internals are switchable.",
        ),
        "token_usage_ledger": (
            "Candidate domain: token usage ledger write path",
            "`TOKEN_USAGE_API_UPSTREAM`",
            "`/api/v1/usage/tokens`",
            "reviewed `.env.example` value: `blackbox-rust-api:8080`",
            "The public token-usage read/manual aggregate prefix is now rollback-scoped through TOKEN_USAGE_API_UPSTREAM; the broader token ledger write lane remains narrow and does not transfer chat/conversation ownership, broad /api, scheduler ownership, or Python retirement.",
        ),
        "memory_writeback": (
            "Candidate domain: memory writeback producer / consumer primitives",
            "`MEMORY_WRITEBACK_API_UPSTREAM`",
            "`/api/v1/memory`",
            "reviewed `.env.example` value: `blackbox-rust-api:8080`",
            "Python still owns memory CRUD, rebuild runtime, and the auto-fill/result-shaping follow-up subset; Rust already closes terminal skipped/error statuses directly, and only the narrow writeback internals are switchable.",
        ),
    }

    for candidate_domain, expected_fragments in cases.items():
        rendered = _render(candidate_domain)
        for fragment in expected_fragments:
            assert fragment in rendered
        assert "approved route-owner / rollback-owner artifact gate by itself" in rendered


def test_docs_reference_the_rendered_route_owner_switch_artifact():
    readme = README_PATH.read_text()
    deploy_review = DEPLOY_REVIEW_PATH.read_text()
    runbook = RUNBOOK_PATH.read_text()

    assert "route-owner-switch-dry-run-template.md" in readme
    assert "route-owner-switch-live-exercise-20260328.md" in readme
    assert "render_backend_rust_route_owner_switch_bundle.py" in readme
    assert "route-owner-switch-dry-run-template.md" in runbook
    assert "route-owner-switch-live-exercise-20260328.md" in deploy_review


def test_route_owner_switch_template_requires_auth_hybrid_truth_audit():
    template = TEMPLATE_PATH.read_text()

    assert "Auth hybrid truth audit: `scripts/audit_backend_rust_auth_hybrid_truth.py`" in template
    assert (
        "- [ ] auth hybrid truth audit still passes and confirms `/api/v1/auth/*` "
        "stays on `AUTH_API_UPSTREAM` while broader `/api/` remains on "
        "`DEFAULT_API_UPSTREAM`" in template
    )
    assert "python3 scripts/audit_backend_rust_auth_hybrid_truth.py --artifacts-dir .omx/artifacts/auth-hybrid-truth-audit" in template
    assert "auth hybrid truth audit artifact: `.omx/artifacts/auth-hybrid-truth-audit/summary.json`" in template


def test_route_owner_switch_artifact_stays_preparation_only_without_approval():
    deploy_review = DEPLOY_REVIEW_PATH.read_text()
    template = TEMPLATE_PATH.read_text()

    assert "Status: dry-run switch template only (not an approved cutover)" in template
    assert "stop line: this template does **not** approve broad `/api` cutover" in template
    assert "storage/artifact ownership transfer" in template
    assert "Phase 5 Python retirement" in template
    assert (
        "does **not** satisfy the approved route-owner / rollback-owner artifact gate by itself."
        in template
    )
    assert "default public `/api/` upstream now defaults to Rust" in deploy_review
    assert "public ingress only" in deploy_review
    assert "runtime/scheduler handoff" in deploy_review
    assert "approval/review closure" in deploy_review
    assert "Python retirement" in deploy_review
    assert "current draft narrow route-owner switch scaffold has now been exercised" in deploy_review
    assert "no **approved** route-owner manifest / switch artifact" in deploy_review
    assert "remaining gap is approval status" in deploy_review


def test_route_owner_switch_template_keeps_python_public_route_boundary_explicit():
    template = TEMPLATE_PATH.read_text()

    assert "public route still owned by Python: `/api/v1/conversations`" in template
    assert (
        "current owner note: Public conversations SSE traffic still lands on Python; "
        "only the narrow write-producing internals are switchable." in template
    )
    assert (
        "route-owner manifest still names Python as traffic owner and Python as "
        "rollback target for this domain" in template
    )


def test_route_owner_switch_evidence_placeholders_stay_explicit():
    template = TEMPLATE_PATH.read_text()

    assert "- [ ] deploy split artifacts reviewed" in template
    assert "- [ ] route-owner / rollback-owner runbook approval status checked" in template
    assert "- [ ] matching rollback drill bundle template prepared for this domain" in template
    assert (
        "- [ ] operator names, env injection method, and evidence output location "
        "chosen" in template
    )
    assert "reviewed switch env: `CHAT_API_UPSTREAM`" in template
    assert "reviewed Rust-owner value: `blackbox-rust-api:${RUST_API_PORT:-8080}`" in template
    assert "`.env.example` currently seeds `CHAT_API_UPSTREAM=blackbox-rust-api:8080`" in template
    assert (
        "operator command placeholder: `<fill with reviewed command that sets "
        "CHAT_API_UPSTREAM=blackbox-rust-api:${RUST_API_PORT:-8080} without "
        "rebuilding images>`" in template
    )
    assert "reviewed rollback target: `python`" in template
    assert "reviewed Python-owner value: `blackbox-api:${BACKEND_PORT:-8000}`" in template
    assert "route-owner manifest revision: `<fill-me>`" in template
    assert "control-plane change reference: `<fill-me>`" in template
    assert "healthcheck output links: `<fill-me>`" in template
    assert "parity or shadow verdict link: `<fill-me>`" in template
    assert "active writer / emitter proof: `<fill-me>`" in template
    assert "pass/fail verdict: `<fill-me>`" in template
    assert "before/after config proof reference: `<fill-me>`" in template
    assert "rollback proof reference: `<fill-me>`" in template
    assert (
        "operator command placeholder: `<fill with reviewed command that sets "
        "CHAT_API_UPSTREAM=blackbox-api:${BACKEND_PORT:-8000} without rebuilding "
        "images>`" in template
    )


def test_renderer_candidate_domains_stay_aligned_with_manifest_and_gateway_truth():
    module = _load_renderer_module()
    manifest = ROUTE_OWNER_MANIFEST_PATH.read_text()
    nginx_conf = NGINX_CONF_PATH.read_text()
    docker_compose = DOCKER_COMPOSE_PATH.read_text()
    env_example = ENV_EXAMPLE_PATH.read_text()

    for domain in module.CANDIDATE_DOMAINS.values():
        assert domain["label"] in manifest
        assert domain["switch_env"] in nginx_conf
        assert domain["switch_env"] in docker_compose
        assert f"{domain['switch_env']}=blackbox-rust-api:8080" in env_example

        for route in domain["internal_routes"].split(", "):
            if "*" in route:
                route_prefix = route.rstrip("*")
                assert route_prefix in nginx_conf
            else:
                assert f"location = {route} {{" in nginx_conf
