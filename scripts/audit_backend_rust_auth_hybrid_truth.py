#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
NGINX_CONF = Path("nginx.conf")
DOCKER_ENTRYPOINT = Path("docker-entrypoint.sh")
ROUTE_OWNER_MANIFEST = Path("docs/backend-rust/route-owner-manifest-v0.md")
PUBLIC_AUTH_GATEWAY_VERIFICATION = Path(
    "docs/backend-rust/public-auth-gateway-verification.md"
)
ROLLBACK_RUNBOOK = Path("docs/backend-rust/control-plane-rollback-runbook.md")
AUTH_COMPAT_GATE = Path("docs/backend-rust/auth-compat-gate-notes.md")
AUTH_OWNER_BOUNDARY_PRD = Path(
    ".omx/plans/prd-backend-rust-auth-session-compatibility-owner-boundary-re-evaluation.md"
)
AUTH_OWNER_BOUNDARY_TEST_SPEC = Path(
    ".omx/plans/test-spec-backend-rust-auth-session-compatibility-owner-boundary-re-evaluation.md"
)
AUTH_GUARDRAILS_PRD = Path(
    ".omx/plans/prd-backend-rust-auth-session-contract-only-parity-guardrails.md"
)
AUTH_GUARDRAILS_TEST_SPEC = Path(
    ".omx/plans/test-spec-backend-rust-auth-session-contract-only-parity-guardrails.md"
)
BACKEND_RUST_README = Path("docs/backend-rust/README.md")
VERIFICATION_EVIDENCE = Path("docs/backend-rust/verification-evidence.md")
AUTH_HYBRID_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/auth-retirement-current/summary.json"
)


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


def repo_path(path: Path) -> Path:
    return REPO_ROOT / path


def resolve_repo_overlay(path: Path) -> Path:
    for base in (REPO_ROOT, *REPO_ROOT.parents):
        candidate = base / path
        if candidate.exists():
            return candidate
    return repo_path(path)


def _read(path: Path) -> str:
    return path.read_text()


def _read_optional(path: Path) -> str:
    return path.read_text() if path.exists() else ""


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _normalize(content: str) -> str:
    return " ".join(content.split())


def _has_all(content: str, *snippets: str) -> bool:
    return all(snippet in content for snippet in snippets)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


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
        "auth_row_tracks_rust_owned_no_python_rollback": (
            auth_row["Traffic owner"]
            == "Rust-owned route-family (gateway default → Rust; no Python auth rollback target)"
            and auth_row["DB write owner"]
            == "Rust public auth handlers only; Python app no longer mounts `backend/app/routers/auth.py`"
            and auth_row["Rollback target"] == "n/a"
        ),
        "auth_row_tracks_specific_gateway_boundary": _has_all(
            evidence,
            "location ^~ /api/v1/auth/",
            "AUTH_API_UPSTREAM",
            "DEFAULT_API_UPSTREAM",
            "location /api/",
        ),
        "auth_row_records_no_mounted_python_rollback_target": _has_all(
            evidence,
            "no longer a mounted production/rollback route target",
            "restore a reviewed Python auth route target",
            "do not use broad `/api` fallback",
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
            "This checklist verifies only the current Rust-owned auth route-family with no Python auth rollback target.",
            "does **not** prove Python retirement",
            "does **not** prove non-auth Python router retirement",
            "does **not** prove storage/artifact handoff",
            "does **not** prove runtime/scheduler handoff",
            "does **not** prove approval/review closure",
            "broader public `/api/` default unchanged",
            "The Python auth router is no longer mounted.",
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
            "route-family-specific",
            "broader `/api/` default remains on `DEFAULT_API_UPSTREAM`",
            "Python auth router is no longer mounted",
            "no longer a Python auth rollback target",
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
            "no Python auth rollback target",
            "Phase 5 Python retirement",
        ),
    }


def audit_auth_plans(
    owner_boundary_prd: str,
    owner_boundary_test_spec: str,
    guardrails_prd: str,
    guardrails_test_spec: str,
) -> dict[str, bool]:
    if not any(
        [
            owner_boundary_prd,
            owner_boundary_test_spec,
            guardrails_prd,
            guardrails_test_spec,
        ]
    ):
        return {
            "historical_owner_boundary_docs_are_marked_superseded": True,
            "guardrails_docs_now_sit_beneath_current_auth_hybrid_truth": True,
        }

    normalized_owner_prd = _normalize(owner_boundary_prd)
    normalized_owner_test_spec = _normalize(owner_boundary_test_spec)
    normalized_guardrails_prd = _normalize(guardrails_prd)
    normalized_guardrails_test_spec = _normalize(guardrails_test_spec)
    return {
        "historical_owner_boundary_docs_are_marked_superseded": _has_all(
            normalized_owner_prd,
            "保留此文件仅作为历史快照",
            "gateway default → Rust 的 hybrid route-family",
            "Historical Resolution (superseded)",
            "当前 auth 真相不再是 Python-only，而是 **gateway default → Rust 的 hybrid route-family**。",
        )
        and _has_all(
            normalized_owner_test_spec,
            "历史验证记录",
            "当前现场已变成 auth gateway hybrid",
            "当前 auth closeout 应改看：gateway hybrid owner chain、rollback target、opt-in smoke、gateway E2E、manual verification checklist。",
        ),
        "guardrails_docs_now_sit_beneath_current_auth_hybrid_truth": _has_all(
            normalized_guardrails_prd,
            "已落地 auth gateway hybrid 之下",
            "gateway default → Rust 的 hybrid route-family",
            "不能回退成 “`/api/v1/auth` 仍完全 Python-owned” 的过时叙述",
            "当前 public auth 真相应以 `route-owner-manifest-v0.md`",
            "`public-auth-gateway-verification.md`",
            "`audit_backend_rust_auth_hybrid_truth.py` 为准",
        )
        and "Python-owned stop line。" not in normalized_guardrails_prd
        and _has_all(
            normalized_guardrails_test_spec,
            "auth gateway hybrid 下的 helper/parity guardrails test spec",
            "gateway default → Rust hybrid",
            "本 spec 不得再被 解释为 “`/api/v1/auth` 仍完全 Python-owned”",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    auth_status = _normalize(_section(content, "## Current auth route-family status"))
    return {
        "indexes_auth_hybrid_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_auth_hybrid_truth.py`",
            "`public-auth-gateway-verification.md`",
            "`auth-compat-gate-notes.md`",
        ),
        "marks_historical_auth_owner_boundary_docs_as_superseded": _has_all(
            auth_status,
            "historical auth owner-boundary PRD/test-spec now remain superseded snapshots only",
            "must not be used to revert current auth truth back to Python-only",
        ),
        "keeps_auth_summary_stop_line_narrow": _has_all(
            auth_status,
            "`audit_backend_rust_auth_hybrid_truth.py`",
            "Rust-owned auth with no Python auth rollback target",
            "not broad public `/api` cutover",
            "not Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Auth hybrid truth audit")
    normalized = _normalize(section)
    return {
        "tracks_auth_hybrid_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_auth_hybrid_truth.py --artifacts-dir .omx/artifacts/auth-hybrid-truth-audit",
            "nginx.conf",
            "docker-entrypoint.sh",
            "route-owner-manifest-v0.md",
            "public-auth-gateway-verification.md",
            "control-plane-rollback-runbook.md",
            "auth-compat-gate-notes.md",
        ),
        "keeps_auth_hybrid_verification_stop_line": _has_all(
            section,
            "current success condition is Rust-owned `/api/v1/auth/*` with no mounted",
            "Python auth rollback target",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove non-auth Python router retirement",
            "does **not** prove approval/review closure",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def _evidence_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def auth_hybrid_current_summary_gates(
    auth_hybrid_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not auth_hybrid_summary:
        return {
            "auth_hybrid_current_ready": False,
            "auth_gateway_boundary_ready": False,
            "auth_python_rollback_ready": False,
            "auth_review_packet_ready": False,
            "auth_hybrid_dependency_chain_ready": False,
            "auth_hybrid_nonclaims_preserved": False,
        }

    gateway_ready = _evidence_ref_ready(auth_hybrid_summary.get("auth_route_family"))
    rollback_ready = _evidence_ref_ready(auth_hybrid_summary.get("python_rollback_removed"))
    review_ready = _evidence_ref_ready(auth_hybrid_summary.get("auth_review_signoff"))

    stop_line = auth_hybrid_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("auth_retirement_ready") is True
        and stop_line.get("auth_route_family_owner_transfer_ready") is True
        and stop_line.get("auth_python_rollback_removed_ready") is True
        and stop_line.get("auth_review_signoff_ready") is True
    )

    non_claims = " ".join(auth_hybrid_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove non-auth Python router retirement." in non_claims
        and "It does not prove approval/review closure." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        gateway_ready
        and rollback_ready
        and review_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "auth_hybrid_current_ready": current_ready,
        "auth_gateway_boundary_ready": gateway_ready,
        "auth_python_rollback_ready": rollback_ready,
        "auth_review_packet_ready": review_ready,
        "auth_hybrid_dependency_chain_ready": dependency_ready,
        "auth_hybrid_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    nginx_conf: str,
    entrypoint: str,
    manifest: str,
    public_auth_verification: str,
    rollback_runbook: str,
    auth_compat_gate: str,
    auth_owner_boundary_prd: str,
    auth_owner_boundary_test_spec: str,
    auth_guardrails_prd: str,
    auth_guardrails_test_spec: str,
    backend_rust_readme: str,
    verification_evidence: str,
    auth_hybrid_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    gateway = audit_gateway(nginx_conf)
    entrypoint_audit = audit_entrypoint(entrypoint)
    manifest_audit = audit_manifest(manifest)
    verification = audit_public_auth_verification(public_auth_verification)
    runbook = audit_runbook(rollback_runbook)
    auth_gate = audit_auth_compat_gate(auth_compat_gate)
    auth_plans = audit_auth_plans(
        auth_owner_boundary_prd,
        auth_owner_boundary_test_spec,
        auth_guardrails_prd,
        auth_guardrails_test_spec,
    )
    readme = audit_readme(backend_rust_readme)
    verification_map = audit_verification_evidence(verification_evidence)
    auth_hybrid_current = auth_hybrid_current_summary_gates(auth_hybrid_summary)

    stop_line = {
        "gateway_auth_boundary_present": all(gateway.values()),
        "entrypoint_auth_defaults_present": all(entrypoint_audit.values()),
        "manifest_auth_boundary_present": all(manifest_audit.values()),
        "verification_doc_boundary_present": all(verification.values()),
        "runbook_auth_rollback_present": all(runbook.values()),
        "auth_compat_boundary_present": all(auth_gate.values()),
        "auth_plan_reconciliation_present": all(auth_plans.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification_map.values()),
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
            "`DEFAULT_API_UPSTREAM`, no mounted Python auth rollback target "
            "remains, this is route-family-specific confidence only, and the "
            "repo-facing docs keep the explicit stop line that this is not "
            "broad public `/api` cutover, non-auth Python "
            "router retirement, approval/review closure, Phase 5 "
            "decommission, or Python retirement."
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
            "nginx_conf": display_path(repo_path(NGINX_CONF)),
            "docker_entrypoint": display_path(repo_path(DOCKER_ENTRYPOINT)),
            "route_owner_manifest": display_path(repo_path(ROUTE_OWNER_MANIFEST)),
            "public_auth_gateway_verification": display_path(
                repo_path(PUBLIC_AUTH_GATEWAY_VERIFICATION)
            ),
            "rollback_runbook": display_path(repo_path(ROLLBACK_RUNBOOK)),
            "auth_compat_gate": display_path(repo_path(AUTH_COMPAT_GATE)),
            "auth_owner_boundary_prd": display_path(repo_path(AUTH_OWNER_BOUNDARY_PRD)),
            "auth_owner_boundary_test_spec": display_path(
                repo_path(AUTH_OWNER_BOUNDARY_TEST_SPEC)
            ),
            "auth_guardrails_prd": display_path(repo_path(AUTH_GUARDRAILS_PRD)),
            "auth_guardrails_test_spec": display_path(repo_path(AUTH_GUARDRAILS_TEST_SPEC)),
            "backend_rust_readme": display_path(repo_path(BACKEND_RUST_README)),
            "verification_evidence": display_path(repo_path(VERIFICATION_EVIDENCE)),
            "auth_hybrid_current_summary": display_path(AUTH_HYBRID_CURRENT_SUMMARY),
        },
        "checks": {
            "gateway": gateway,
            "docker_entrypoint": entrypoint_audit,
            "route_owner_manifest": manifest_audit,
            "public_auth_gateway_verification": verification,
            "rollback_runbook": runbook,
            "auth_compat_gate": auth_gate,
            "auth_plans": auth_plans,
            "backend_rust_readme": readme,
            "verification_evidence": verification_map,
            "auth_hybrid_current": auth_hybrid_current,
        },
        "auth_hybrid_current": auth_hybrid_current,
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
        nginx_conf=_read(repo_path(NGINX_CONF)),
        entrypoint=_read(repo_path(DOCKER_ENTRYPOINT)),
        manifest=_read(repo_path(ROUTE_OWNER_MANIFEST)),
        public_auth_verification=_read(repo_path(PUBLIC_AUTH_GATEWAY_VERIFICATION)),
        rollback_runbook=_read(repo_path(ROLLBACK_RUNBOOK)),
        auth_compat_gate=_read(repo_path(AUTH_COMPAT_GATE)),
        auth_owner_boundary_prd=_read_optional(resolve_repo_overlay(AUTH_OWNER_BOUNDARY_PRD)),
        auth_owner_boundary_test_spec=_read_optional(resolve_repo_overlay(AUTH_OWNER_BOUNDARY_TEST_SPEC)),
        auth_guardrails_prd=_read_optional(resolve_repo_overlay(AUTH_GUARDRAILS_PRD)),
        auth_guardrails_test_spec=_read_optional(resolve_repo_overlay(AUTH_GUARDRAILS_TEST_SPEC)),
        backend_rust_readme=_read(repo_path(BACKEND_RUST_README)),
        verification_evidence=_read(repo_path(VERIFICATION_EVIDENCE)),
        auth_hybrid_summary=_read_json_if_exists(AUTH_HYBRID_CURRENT_SUMMARY),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[auth-hybrid-truth-audit] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["auth_hybrid_truth_audit_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
