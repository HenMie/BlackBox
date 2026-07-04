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
PUBLIC_BACKUP_READ_GATEWAY_VERIFICATION = (
    REPO_ROOT / "docs/backend-rust/public-backup-read-gateway-verification.md"
)
ROLLBACK_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
BACKUP_PUBLIC_READ_SMOKE = (
    REPO_ROOT / "backend/tests/integration/test_rust_public_backup_read_contract.py"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
BACKUP_PUBLIC_READ_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/backup-public-read-current/summary.json"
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
        / f"backend-rust-backup-public-read-hybrid-truth-{now_utc_compact()}"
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


def _find_domain_row(manifest: str, fragment: str) -> dict[str, str] | None:
    return next(
        (
            row
            for row in _table_rows(manifest, "## Domain manifest v0")
            if fragment in row["Route prefix / domain"]
        ),
        None,
    )


def _backup_manifest_row(manifest: str) -> dict[str, str] | None:
    return _find_domain_row(manifest, "backup public-read/download/status GET family")


def audit_gateway(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "backup_public_read_locations_present": _has_all(
            normalized,
            "location = /api/v1/data/backups {",
            "location = /api/v1/data/exports {",
            "location ~ \"^/api/v1/data/jobs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "proxy_pass http://${BACKUP_READ_API_UPSTREAM};",
        ),
        "broader_public_api_uses_default_api_upstream": _has_all(
            normalized,
            "location /api/ {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
        ),
    }


def audit_entrypoint(content: str) -> dict[str, bool]:
    return {
        "exports_backup_public_read_upstream_from_rust_default": _has_all(
            content,
            'export BACKUP_READ_API_UPSTREAM="${BACKUP_READ_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            "${BACKUP_READ_API_UPSTREAM}",
            "${RUST_API_UPSTREAM}",
        ),
    }


def audit_manifest(content: str) -> dict[str, bool]:
    row = _backup_manifest_row(content)
    if row is None:
        return {
            "manifest_tracks_backup_public_read_current_owner": False,
            "manifest_keeps_rollback_scope_narrow": False,
        }

    evidence = row["Evidence"]
    return {
        "manifest_tracks_backup_public_read_current_owner": (
            row["Traffic owner"]
            == "Rust-owned route-family (backup public-read/download/status GETs → Rust; no mounted Python /api/v1/data public ingress rollback target)"
            and row["DB write owner"]
            == "n/a for read/download/status GETs; POST backup/export/restore/import writes remain outside this row"
            and row["Job emitter owner"]
            == "Rust for exact public /api/v1/data backup/export/restore/import ingress rows; Python residual runtime/services remain below the public ingress boundary"
            and row["Scheduler owner"]
            == "Python for scheduler/runtime ownership outside this read/download/status row"
            and row["Storage / artifact owner"] == "Python"
            and row["Rollback target"] == "n/a"
        ),
        "manifest_keeps_rollback_scope_narrow": _has_all(
            evidence,
            "BACKUP_READ_API_UPSTREAM",
            "broad location /api/ remains DEFAULT_API_UPSTREAM",
            "No mounted Python /api/v1/data public ingress rollback target",
            "restore reviewed Python route mount or approved data-ingress service",
            "restore/import runtime closeout",
            "storage/artifact handoff",
            "Python retirement remain nonclaims",
        ),
    }


def audit_public_backup_verification(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "tracks_backup_public_read_gateway_boundary": _has_all(
            normalized,
            "BACKUP_READ_API_UPSTREAM",
            "/api/v1/data/backups",
            "/api/v1/data/exports",
            "/api/v1/data/jobs/{job_id}",
            "broader `DEFAULT_API_UPSTREAM` public `/api/` default unchanged",
        ),
        "tracks_opt_in_smoke_and_nonclaims": _has_all(
            normalized,
            "backend/tests/integration/test_rust_public_backup_read_contract.py",
            "BACKUP_PUBLIC_READ_GATEWAY_TEST_URL",
            "BACKUP_PUBLIC_READ_TEST_EMAIL",
            "BACKUP_PUBLIC_READ_TEST_PASSWORD",
            "does **not** prove broad public `/api` cutover",
            "does **not** prove broad public `/api` cutover, backup/export/restore write ownership handoff",
            "storage/artifact ownership handoff",
            "Phase 5 decommission",
            "Python retirement",
        ),
    }


def audit_runbook(content: str) -> dict[str, bool]:
    section = _normalize(
        _section(content, "## Backup public-read GET family gateway rollback")
    )
    return {
        "tracks_backup_public_read_rollback_path": _has_all(
            section,
            "BACKUP_READ_API_UPSTREAM",
            "without rebuilding images",
            "/api/v1/data/backups",
            "/api/v1/data/exports",
            "/api/v1/data/jobs/{random-missing-uuid}",
            "`DEFAULT_API_UPSTREAM` stayed unchanged",
        ),
        "keeps_backup_public_read_rollback_nonclaims_explicit": _has_all(
            section,
            "route-family-specific",
            "POST backup/export/restore/import ownership outside exact Rust public ingress rows",
            "restore/import runtime closeout",
            "storage/artifact ownership remain separate nonclaims",
            "not broad public `/api` cutover",
            "write ownership handoff",
            "Phase 5 proof",
        ),
    }


def audit_smoke_test(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "tracks_gateway_login_and_backup_get_family": _has_all(
            normalized,
            "BACKUP_PUBLIC_READ_GATEWAY_TEST_URL",
            "BACKUP_PUBLIC_READ_TEST_EMAIL",
            "BACKUP_PUBLIC_READ_TEST_PASSWORD",
            "/api/v1/auth/login",
            "/api/v1/data/backups",
            "/api/v1/data/exports",
            "/api/v1/data/jobs/",
        ),
        "keeps_missing_job_stop_line_explicit": _has_all(
            normalized,
            'assert response.status_code == 404',
            'assert body["detail"] == "Async Job not found"',
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    backup_status = _normalize(
        _section(content, "## Current backup public-read route-family status")
    )
    return {
        "indexes_backup_public_read_truth_audit": _has_all(
            execution_addendum,
            "`public-backup-read-gateway-verification.md`",
            "`backend/tests/integration/test_rust_public_backup_read_contract.py`",
            "`audit_backend_rust_backup_public_read_hybrid_truth.py`",
        ),
        "keeps_backup_public_read_summary_stop_line_narrow": _has_all(
            backup_status,
            "`audit_backend_rust_backup_public_read_hybrid_truth.py`",
            "route-family-specific confidence only",
            "The backup public-read/download/status GET truth audit is **not** broad public `/api`",
            "**not** POST backup/export/restore/import ownership outside exact trigger exceptions",
            "**not** restore/import runtime closeout",
            "**not** scheduler/runtime handoff",
            "**not** storage/artifact ownership handoff",
            "**not** Phase 5 decommission",
            "**not** Python retirement.",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _section(content, "## Backup public-read hybrid truth audit")
    normalized = _normalize(section)
    return {
        "tracks_backup_public_read_truth_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_backup_public_read_hybrid_truth.py --artifacts-dir .omx/artifacts/backup-public-read-hybrid-truth-audit",
            "nginx.conf",
            "docker-entrypoint.sh",
            "route-owner-manifest-v0.md",
            "public-backup-read-gateway-verification.md",
            "control-plane-rollback-runbook.md",
            "backend/tests/integration/test_rust_public_backup_read_contract.py",
        ),
        "keeps_backup_public_read_verification_stop_line": _has_all(
            section,
            "does **not** prove broad public `/api` cutover",
            "does **not** prove backup/export/restore write ownership handoff",
            "does **not** prove restore/import runtime closeout",
            "does **not** prove storage/artifact ownership handoff",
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


def backup_public_read_current_summary_gates(
    backup_public_read_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not backup_public_read_summary:
        return {
            "backup_public_read_current_ready": False,
            "gateway_boundary_ready": False,
            "no_mounted_public_ingress_rollback_ready": False,
            "opt_in_smoke_current_ready": False,
            "backup_public_read_dependency_chain_ready": False,
            "backup_public_read_nonclaims_preserved": False,
        }

    gateway_ready = _evidence_ref_ready(
        backup_public_read_summary.get("gateway_boundary")
    )
    rollback_ready = _evidence_ref_ready(
        backup_public_read_summary.get("no_mounted_public_ingress_rollback")
    )
    smoke_ready = _evidence_ref_ready(
        backup_public_read_summary.get("opt_in_smoke")
    )

    stop_line = backup_public_read_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("backup_public_read_hybrid_truth_ready") is True
        and stop_line.get("broad_api_default_unchanged") is True
        and stop_line.get("write_download_storage_boundaries_preserved") is True
    )

    non_claims = " ".join(backup_public_read_summary.get("non_claims", []))
    nonclaims_preserved = (
        "It does not prove broad public /api cutover." in non_claims
        and "It does not prove backup/export/restore write ownership handoff."
        in non_claims
        and "It does not prove restore/import runtime closeout." in non_claims
        and "It does not prove storage/artifact ownership handoff." in non_claims
        and "It does not prove Phase 5 decommission." in non_claims
        and "It does not prove Python retirement." in non_claims
    )
    current_ready = (
        gateway_ready
        and rollback_ready
        and smoke_ready
        and dependency_ready
        and nonclaims_preserved
    )

    return {
        "backup_public_read_current_ready": current_ready,
        "gateway_boundary_ready": gateway_ready,
        "no_mounted_public_ingress_rollback_ready": rollback_ready,
        "opt_in_smoke_current_ready": smoke_ready,
        "backup_public_read_dependency_chain_ready": dependency_ready,
        "backup_public_read_nonclaims_preserved": nonclaims_preserved,
    }


def build_summary(
    *,
    nginx_conf: str,
    entrypoint: str,
    manifest: str,
    public_backup_verification: str,
    rollback_runbook: str,
    backup_public_read_smoke: str,
    backend_rust_readme: str,
    verification_evidence: str,
    backup_public_read_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    gateway = audit_gateway(nginx_conf)
    entrypoint_audit = audit_entrypoint(entrypoint)
    manifest_audit = audit_manifest(manifest)
    verification_doc = audit_public_backup_verification(public_backup_verification)
    runbook = audit_runbook(rollback_runbook)
    smoke = audit_smoke_test(backup_public_read_smoke)
    readme = audit_readme(backend_rust_readme)
    verification_map = audit_verification_evidence(verification_evidence)
    backup_public_read_current = backup_public_read_current_summary_gates(
        backup_public_read_summary
    )
    stop_line = {
        "gateway_backup_public_read_boundary_present": all(gateway.values()),
        "entrypoint_backup_public_read_defaults_present": all(entrypoint_audit.values()),
        "manifest_backup_public_read_boundary_present": all(manifest_audit.values()),
        "verification_doc_boundary_present": all(verification_doc.values()),
        "runbook_backup_public_read_rollback_present": all(runbook.values()),
        "opt_in_smoke_ready": all(smoke.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification_map.values()),
    }
    stop_line["backup_public_read_hybrid_truth_audit_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "backup_public_read_hybrid_truth_audit_ready" and not ok
    ]
    if stop_line["backup_public_read_hybrid_truth_audit_ready"]:
        conclusion = (
            "The repo-backed backup public-read hybrid truth sources now agree on a narrow "
            "route-family boundary: nginx keeps the public backup read GET family on "
            "`BACKUP_READ_API_UPSTREAM`, broader public `/api/` stays on "
            "`DEFAULT_API_UPSTREAM`, no mounted Python public data ingress rollback target remains, "
            "and the repo-facing docs keep the explicit stop line that this is not broad public `/api` cutover "
            "or broad public `/api` completion proof, "
            "backup/export/restore write handoff, restore/import runtime closeout, "
            "storage/artifact ownership handoff, Phase 5 decommission, or Python retirement."
        )
    else:
        conclusion = (
            "Backup public-read hybrid truth-source drift remains: "
            + ", ".join(failing_checks)
            + ". The repo is not yet ready to treat backup public-read hybrid evidence as a "
            "trustworthy narrow rollback/verification surface."
        )

    return {
        "files": {
            "nginx_conf": display_path(NGINX_CONF),
            "docker_entrypoint": display_path(DOCKER_ENTRYPOINT),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "public_backup_read_gateway_verification": display_path(
                PUBLIC_BACKUP_READ_GATEWAY_VERIFICATION
            ),
            "rollback_runbook": display_path(ROLLBACK_RUNBOOK),
            "backup_public_read_smoke": display_path(BACKUP_PUBLIC_READ_SMOKE),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "backup_public_read_current_summary": display_path(
                BACKUP_PUBLIC_READ_CURRENT_SUMMARY
            ),
        },
        "checks": {
            "gateway": gateway,
            "docker_entrypoint": entrypoint_audit,
            "route_owner_manifest": manifest_audit,
            "public_backup_read_gateway_verification": verification_doc,
            "rollback_runbook": runbook,
            "backup_public_read_smoke": smoke,
            "backend_rust_readme": readme,
            "verification_evidence": verification_map,
            "backup_public_read_current": backup_public_read_current,
        },
        "backup_public_read_current": backup_public_read_current,
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the current backup public-read gateway hybrid truth sources stay "
            "narrow, executable, and rollback-safe."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        nginx_conf=_read(NGINX_CONF),
        entrypoint=_read(DOCKER_ENTRYPOINT),
        manifest=_read(ROUTE_OWNER_MANIFEST),
        public_backup_verification=_read(PUBLIC_BACKUP_READ_GATEWAY_VERIFICATION),
        rollback_runbook=_read(ROLLBACK_RUNBOOK),
        backup_public_read_smoke=_read(BACKUP_PUBLIC_READ_SMOKE),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        backup_public_read_summary=_read_json_if_exists(
            BACKUP_PUBLIC_READ_CURRENT_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[backup-public-read-hybrid-truth-audit] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["backup_public_read_hybrid_truth_audit_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
