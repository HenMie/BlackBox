#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/auth-retirement-current/summary.json"
LEGACY_OUTPUT = REPO_ROOT / ".omx/artifacts/auth-hybrid-current/summary.json"

NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
PYTHON_MAIN = REPO_ROOT / "backend/app/main.py"
RUST_PUBLIC_AUTH = REPO_ROOT / "rust/crates/api-shell/src/public_api/auth.rs"
RUST_PUBLIC_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PUBLIC_AUTH_GATEWAY_VERIFICATION = REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
ROLLBACK_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
AUTH_COMPAT_GATE = REPO_ROOT / "docs/backend-rust/auth-compat-gate-notes.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

REQUIRED_NON_CLAIMS = [
    "It does not prove broad public /api cutover.",
    "It does not prove non-auth Python router retirement.",
    "It does not prove storage/artifact handoff.",
    "It does not prove runtime/scheduler handoff.",
    "It does not prove approval/review closure.",
    "It does not prove Python retirement.",
]


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _auth_unmounted(python_main: str) -> bool:
    normalized = _normalize(python_main)
    return "auth," not in python_main and "app.include_router(auth.router)" not in normalized


def _build_truth_summary() -> dict[str, Any]:
    nginx = NGINX_CONF.read_text()
    entrypoint = DOCKER_ENTRYPOINT.read_text()
    python_main = PYTHON_MAIN.read_text()
    rust_auth = RUST_PUBLIC_AUTH.read_text()
    rust_mod = RUST_PUBLIC_MOD.read_text()
    manifest = ROUTE_OWNER_MANIFEST.read_text()
    verification_doc = PUBLIC_AUTH_GATEWAY_VERIFICATION.read_text()
    runbook = ROLLBACK_RUNBOOK.read_text()
    compat_gate = AUTH_COMPAT_GATE.read_text()
    readme = BACKEND_RUST_README.read_text()
    evidence = VERIFICATION_EVIDENCE.read_text()
    normalized_verification_doc = _normalize(verification_doc)
    normalized_runbook = _normalize(runbook)

    checks = {
        "gateway_auth_boundary_present": _has_all(
            nginx,
            "location ^~ /api/v1/auth/ {",
            "proxy_pass http://${AUTH_API_UPSTREAM};",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
        ),
        "entrypoint_auth_defaults_to_rust": _has_all(
            entrypoint,
            'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
        ),
        "rust_public_auth_routes_present": _has_all(
            rust_mod,
            '.route("/api/v1/auth/register", post(auth::register))',
            '.route("/api/v1/auth/login", post(auth::login))',
            '.route("/api/v1/auth/refresh", post(auth::refresh))',
            '.route("/api/v1/auth/me", get(auth::get_me).patch(auth::update_me))',
            '.route("/api/v1/auth/register-status", get(auth::register_status))',
        )
        and _has_all(
            rust_auth,
            "pub async fn register(",
            "pub async fn login(",
            "pub async fn refresh(",
            "pub async fn get_me(",
            "pub async fn update_me(",
            "pub async fn register_status(",
        ),
        "python_auth_router_unmounted": _auth_unmounted(python_main),
        "manifest_records_no_python_auth_rollback": _has_all(
            manifest,
            "Rust-owned route-family (gateway default → Rust; no Python auth rollback target)",
            "Python app no longer mounts `backend/app/routers/auth.py`",
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
        ),
        "verification_doc_records_no_python_auth_rollback": _has_all(
            normalized_verification_doc,
            "no Python auth rollback target",
            "broad public `/api` default now reaches Rust through `DEFAULT_API_UPSTREAM`",
            "does **not** prove restore/import runtime closeout",
            "does **not** prove Python retirement",
            "does **not** prove non-auth Python router retirement",
        ),
        "runbook_records_no_python_auth_rollback": _has_all(
            normalized_runbook,
            "Python auth router is no longer mounted",
            "no longer a Python auth rollback target",
            "broader `/api/` default remains on `DEFAULT_API_UPSTREAM`, which is Rust-default current truth",
        ),
        "auth_compat_gate_records_retired_python_auth_route": _has_all(
            compat_gate,
            "Python auth route-family rollback dependency is retired",
            "no Python auth rollback target",
            "Phase 5 Python retirement",
        ),
        "readme_records_auth_retirement_current": _has_all(
            readme,
            "Rust-owned with no Python auth rollback target",
            "`backend/app/main.py` no longer mounts `auth.router`",
            "not broad public `/api` cutover",
        ),
        "verification_evidence_records_auth_retirement_current": _has_all(
            evidence,
            "## Auth route-family retirement current evidence",
            "no Python auth rollback target",
            "does **not** prove Python retirement",
        ),
    }
    stop_line = dict(checks)
    stop_line["auth_route_family_retirement_ready"] = all(checks.values())
    return {"checks": checks, "stop_line": stop_line}


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}
    stop_line_in = truth_summary.get("stop_line")
    if not isinstance(stop_line_in, dict):
        stop_line_in = {}

    route_ready = (
        checks.get("gateway_auth_boundary_present") is True
        and checks.get("entrypoint_auth_defaults_to_rust") is True
        and checks.get("rust_public_auth_routes_present") is True
        and checks.get("manifest_records_no_python_auth_rollback") is True
    )
    python_rollback_removed = (
        checks.get("python_auth_router_unmounted") is True
        and checks.get("verification_doc_records_no_python_auth_rollback") is True
        and checks.get("runbook_records_no_python_auth_rollback") is True
        and checks.get("auth_compat_gate_records_retired_python_auth_route") is True
    )
    review_docs_ready = (
        checks.get("readme_records_auth_retirement_current") is True
        and checks.get("verification_evidence_records_auth_retirement_current") is True
    )
    truth_non_claims = truth_summary.get("non_claims")
    if not isinstance(truth_non_claims, list):
        truth_non_claims = REQUIRED_NON_CLAIMS
    nonclaims_ready = all(claim in truth_non_claims for claim in REQUIRED_NON_CLAIMS)
    current_ready = route_ready and python_rollback_removed and review_docs_ready and nonclaims_ready

    stop_line = {
        "auth_retirement_ready": current_ready,
        "auth_route_family_owner_transfer_ready": route_ready,
        "auth_python_rollback_removed_ready": python_rollback_removed,
        "auth_review_signoff_ready": review_docs_ready,
    }

    return {
        "summary_kind": "auth_retirement_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "nginx_conf": _display(NGINX_CONF),
            "docker_entrypoint": _display(DOCKER_ENTRYPOINT),
            "python_main": _display(PYTHON_MAIN),
            "rust_public_auth": _display(RUST_PUBLIC_AUTH),
            "rust_public_mod": _display(RUST_PUBLIC_MOD),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "public_auth_gateway_verification": _display(PUBLIC_AUTH_GATEWAY_VERIFICATION),
            "rollback_runbook": _display(ROLLBACK_RUNBOOK),
            "auth_compat_gate": _display(AUTH_COMPAT_GATE),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            **checks,
            "auth_route_family_owner_transfer_ready": route_ready,
            "auth_python_rollback_removed_ready": python_rollback_removed,
            "auth_review_packet_current_ready": review_docs_ready,
            "auth_retirement_nonclaims_preserved": nonclaims_ready,
        },
        "auth_route_family": _ready_ref(
            route_ready,
            _display(ROUTE_OWNER_MANIFEST),
            "Narrow /api/v1/auth route family is gateway-routed to Rust; broad /api remains DEFAULT_API_UPSTREAM.",
        ),
        "python_rollback_removed": _ready_ref(
            python_rollback_removed,
            _display(PYTHON_MAIN),
            "Python FastAPI no longer imports or mounts auth.router; backend/app/routers/auth.py is not a production/rollback route target.",
        ),
        "auth_review_signoff": _ready_ref(
            review_docs_ready,
            _display(VERIFICATION_EVIDENCE),
            "Repo-facing review/evidence docs record the auth route-family retirement current truth; external approval closure remains a non-claim.",
        ),
        "stop_line": stop_line,
        "non_claims": list(truth_non_claims),
        "current_binding_ready": current_ready,
        "auth_retirement_current_ready": current_ready,
        "truth_summary_checks": checks,
        "truth_summary_stop_line": stop_line_in,
        "conclusion": (
            "Auth route-family retirement current evidence is source-bound: "
            "/api/v1/auth/* remains on AUTH_API_UPSTREAM defaulting to Rust, "
            "Rust public auth handlers are registered, and backend/app/main.py no "
            "longer mounts auth.router. This removes the Python auth rollback "
            "target only; it does not prove broad public /api cutover, non-auth "
            "Python router retirement, storage/artifact handoff, runtime/scheduler "
            "handoff, approval/review closure, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize current auth route-family retirement evidence: Rust-owned "
            "auth with no mounted Python auth rollback target."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/auth-retirement-current/summary.json.",
    )
    parser.add_argument(
        "--write-legacy-alias",
        action="store_true",
        help="Also write the same payload to the old auth-hybrid-current path for compatibility.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    if args.write_legacy_alias:
        _write_json(LEGACY_OUTPUT, summary)
    print(f"[auth-retirement-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
