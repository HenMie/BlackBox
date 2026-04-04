#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PUBLIC_AUTH_GATEWAY_VERIFICATION = (
    REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
)
ROLLBACK_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
AUTH_COMPAT_GATE = REPO_ROOT / "docs/backend-rust/auth-compat-gate-notes.md"


def now_utc_compact() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ensure_artifact_dir(path: Path | None) -> Path:
    if path is not None:
        artifact_dir = path if path.is_absolute() else (REPO_ROOT / path)
        artifact_dir = artifact_dir.resolve()
        artifact_dir.mkdir(parents=True, exist_ok=True)
        return artifact_dir
    artifact_dir = (
        REPO_ROOT
        / ".omx"
        / "artifacts"
        / f"backend-rust-auth-hybrid-truth-audit-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _read(path: Path) -> str:
    return path.read_text()


def _normalize(content: str) -> str:
    return " ".join(content.split())


def _has_all(content: str, *snippets: str) -> bool:
    return all(snippet in content for snippet in snippets)


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)

    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1

    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def _auth_manifest_row(manifest: str) -> dict[str, str]:
    domain_rows = _table_rows(manifest, "## Domain manifest v0")
    return next(
        row
        for row in domain_rows
        if "/api/v1/auth" in row["Route prefix / domain"]
    )


def audit_gateway(nginx_conf: str) -> dict[str, bool]:
    return {
        "auth_specific_location_present": "location ^~ /api/v1/auth/ {" in nginx_conf,
        "auth_upstream_proxy_present": "proxy_pass http://${AUTH_API_UPSTREAM};"
        in nginx_conf,
        "default_public_api_proxy_present": "location /api/ {" in nginx_conf
        and "proxy_pass http://${DEFAULT_API_UPSTREAM};" in nginx_conf,
    }


def audit_entrypoint(entrypoint: str) -> dict[str, bool]:
    return {
        "exports_default_public_api_upstream": 'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"'
        in entrypoint,
        "exports_auth_upstream_from_rust_default": 'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"'
        in entrypoint,
        "renders_both_public_and_auth_upstreams": _has_all(
            entrypoint,
            "${DEFAULT_API_UPSTREAM}",
            "${AUTH_API_UPSTREAM}",
            "${RUST_API_UPSTREAM}",
        ),
    }


def audit_manifest(manifest: str) -> dict[str, bool]:
    auth_row = _auth_manifest_row(manifest)
    evidence = auth_row["Evidence"]
    return {
        "auth_row_tracks_hybrid_owner": (
            auth_row["Traffic owner"] == "hybrid (gateway default → Rust)"
            and auth_row["DB write owner"]
            == "hybrid (Rust public handlers; Python router still mounted)"
            and auth_row["Rollback target"] == "Python"
        ),
        "auth_row_tracks_specific_gateway_boundary": _has_all(
            evidence,
            "location ^~ /api/v1/auth/",
            "AUTH_API_UPSTREAM",
            "DEFAULT_API_UPSTREAM",
            "location /api/",
        ),
        "auth_row_keeps_python_rollback_scope_narrow": _has_all(
            evidence,
            "Rollback: point `AUTH_API_UPSTREAM` back to the Python API",
            "without widening auth hybrid into broad `/api` owner flip",
            "backend/app/routers/auth.py",
        ),
    }


def audit_public_auth_verification(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "tracks_specific_gateway_boundary": _has_all(
            content,
            "AUTH_API_UPSTREAM",
            "location ^~ /api/v1/auth/",
            "DEFAULT_API_UPSTREAM",
        ),
        "tracks_repo_backed_audit_command": "audit_backend_rust_auth_hybrid_truth.py"
        in content,
        "keeps_broad_cutover_stop_line": _has_all(
            normalized,
            "This checklist verifies only the current auth route-family hybrid.",
            "does **not** prove broad public `/api` cutover or Python retirement.",
            "leave the broader `DEFAULT_API_UPSTREAM` public `/api/` default unchanged.",
        ),
    }


def audit_runbook(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "tracks_specific_gateway_boundary": _has_all(
            content,
            "location ^~ /api/v1/auth/",
            "AUTH_API_UPSTREAM",
            "DEFAULT_API_UPSTREAM",
        ),
        "keeps_python_rollback_scope_narrow": _has_all(
            normalized,
            "without rebuilding images",
            "route-family-specific",
            "broader `/api/` default remains on `DEFAULT_API_UPSTREAM`",
        ),
    }


def audit_auth_compat_gate(content: str) -> dict[str, bool]:
    return {
        "tracks_specific_gateway_boundary": _has_all(
            content,
            "location ^~ /api/v1/auth/",
            "AUTH_API_UPSTREAM",
            "DEFAULT_API_UPSTREAM",
        ),
        "keeps_route_family_stop_line": _has_all(
            content,
            "route-family-specific exception",
            "public `/api` route is Rust-owned",
            "Phase 5 Python retirement",
        ),
    }


def build_summary(
    *,
    nginx_conf: str,
    entrypoint: str,
    manifest: str,
    public_auth_verification: str,
    rollback_runbook: str,
    auth_compat_gate: str,
) -> dict[str, Any]:
    gateway = audit_gateway(nginx_conf)
    entrypoint_audit = audit_entrypoint(entrypoint)
    manifest_audit = audit_manifest(manifest)
    verification = audit_public_auth_verification(public_auth_verification)
    runbook = audit_runbook(rollback_runbook)
    auth_gate = audit_auth_compat_gate(auth_compat_gate)

    stop_line = {
        "gateway_auth_boundary_present": all(gateway.values()),
        "entrypoint_auth_defaults_present": all(entrypoint_audit.values()),
        "manifest_auth_boundary_present": all(manifest_audit.values()),
        "verification_doc_boundary_present": all(verification.values()),
        "runbook_auth_rollback_present": all(runbook.values()),
        "auth_compat_boundary_present": all(auth_gate.values()),
    }
    stop_line["auth_hybrid_truth_audit_ready"] = all(stop_line.values())

    failing_checks = [
        name for name, ok in stop_line.items() if name != "auth_hybrid_truth_audit_ready" and not ok
    ]
    if stop_line["auth_hybrid_truth_audit_ready"]:
        conclusion = (
            "The repo-backed auth hybrid truth sources now agree on a narrow "
            "route-family boundary: nginx keeps `/api/v1/auth/*` on "
            "`AUTH_API_UPSTREAM`, broader public `/api/` stays on "
            "`DEFAULT_API_UPSTREAM`, rollback still targets Python, and the "
            "operator docs keep the explicit stop line that this is not broad "
            "public `/api` cutover or Python retirement."
        )
    else:
        conclusion = (
            "Auth hybrid truth-source drift remains: "
            + ", ".join(failing_checks)
            + ". The repo is not yet ready to treat auth hybrid evidence as a "
            "trustworthy narrow rollback/approval surface."
        )

    return {
        "files": {
            "nginx_conf": display_path(NGINX_CONF),
            "docker_entrypoint": display_path(DOCKER_ENTRYPOINT),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "public_auth_gateway_verification": display_path(
                PUBLIC_AUTH_GATEWAY_VERIFICATION
            ),
            "rollback_runbook": display_path(ROLLBACK_RUNBOOK),
            "auth_compat_gate": display_path(AUTH_COMPAT_GATE),
        },
        "checks": {
            "gateway": gateway,
            "docker_entrypoint": entrypoint_audit,
            "route_owner_manifest": manifest_audit,
            "public_auth_gateway_verification": verification,
            "rollback_runbook": runbook,
            "auth_compat_gate": auth_gate,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the current auth gateway hybrid truth sources stay "
            "narrow, executable, and rollback-safe."
        )
    )
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        help="Optional artifact directory path.",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        nginx_conf=_read(NGINX_CONF),
        entrypoint=_read(DOCKER_ENTRYPOINT),
        manifest=_read(ROUTE_OWNER_MANIFEST),
        public_auth_verification=_read(PUBLIC_AUTH_GATEWAY_VERIFICATION),
        rollback_runbook=_read(ROLLBACK_RUNBOOK),
        auth_compat_gate=_read(AUTH_COMPAT_GATE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[auth-hybrid-truth-audit] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["auth_hybrid_truth_audit_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
