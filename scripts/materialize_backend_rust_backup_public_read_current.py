#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/backup-public-read-current/summary.json"
BACKUP_PUBLIC_READ_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_backup_public_read_hybrid_truth.py"
)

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

REQUIRED_NON_CLAIMS = [
    "It does not prove broad public /api cutover.",
    "It does not prove backup/export/restore write ownership handoff.",
    "It does not prove restore/import runtime closeout.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove Phase 5 decommission.",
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


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_backup_public_read_hybrid_truth", BACKUP_PUBLIC_READ_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {BACKUP_PUBLIC_READ_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        nginx_conf=NGINX_CONF.read_text(),
        entrypoint=DOCKER_ENTRYPOINT.read_text(),
        manifest=ROUTE_OWNER_MANIFEST.read_text(),
        public_backup_verification=PUBLIC_BACKUP_READ_GATEWAY_VERIFICATION.read_text(),
        rollback_runbook=ROLLBACK_RUNBOOK.read_text(),
        backup_public_read_smoke=BACKUP_PUBLIC_READ_SMOKE.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        backup_public_read_summary=None,
    )


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}

    truth_ready = stop_line.get("backup_public_read_hybrid_truth_audit_ready") is True
    gateway_ready = stop_line.get("gateway_backup_public_read_boundary_present") is True
    entrypoint_ready = (
        stop_line.get("entrypoint_backup_public_read_defaults_present") is True
    )
    manifest_ready = stop_line.get("manifest_backup_public_read_boundary_present") is True
    verification_doc_ready = stop_line.get("verification_doc_boundary_present") is True
    rollback_ready = stop_line.get("runbook_backup_public_read_rollback_present") is True
    smoke_ready = stop_line.get("opt_in_smoke_ready") is True
    readme_ready = stop_line.get("readme_ready") is True
    verification_ready = stop_line.get("verification_evidence_ready") is True

    gateway_boundary_ready = gateway_ready and entrypoint_ready and manifest_ready
    no_mounted_public_ingress_rollback_ready = rollback_ready and manifest_ready
    opt_in_smoke_ready = smoke_ready and verification_doc_ready
    broad_api_default_unchanged = gateway_ready and entrypoint_ready and manifest_ready
    write_download_storage_boundaries_preserved = (
        manifest_ready and rollback_ready and readme_ready and verification_ready
    )
    dependency_ready = (
        truth_ready
        and broad_api_default_unchanged
        and write_download_storage_boundaries_preserved
    )
    nonclaims_ready = truth_ready
    current_ready = (
        gateway_boundary_ready
        and no_mounted_public_ingress_rollback_ready
        and opt_in_smoke_ready
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "backup_public_read_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "backup_public_read_audit": _display(BACKUP_PUBLIC_READ_AUDIT),
            "nginx_conf": _display(NGINX_CONF),
            "docker_entrypoint": _display(DOCKER_ENTRYPOINT),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "public_backup_read_gateway_verification": _display(
                PUBLIC_BACKUP_READ_GATEWAY_VERIFICATION
            ),
            "rollback_runbook": _display(ROLLBACK_RUNBOOK),
            "backup_public_read_smoke": _display(BACKUP_PUBLIC_READ_SMOKE),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "backup_public_read_hybrid_truth_ready": truth_ready,
            "gateway_backup_public_read_boundary_present": gateway_ready,
            "entrypoint_backup_public_read_defaults_present": entrypoint_ready,
            "manifest_backup_public_read_boundary_present": manifest_ready,
            "verification_doc_boundary_present": verification_doc_ready,
            "runbook_backup_public_read_rollback_present": rollback_ready,
            "opt_in_smoke_ready": smoke_ready,
            "readme_ready": readme_ready,
            "verification_evidence_ready": verification_ready,
            "gateway_boundary_current_ready": gateway_boundary_ready,
            "no_mounted_public_ingress_rollback_current_ready": (
                no_mounted_public_ingress_rollback_ready
            ),
            "opt_in_smoke_current_ready": opt_in_smoke_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "write_download_storage_boundaries_preserved": (
                write_download_storage_boundaries_preserved
            ),
            "backup_public_read_dependency_chain_ready": dependency_ready,
            "backup_public_read_nonclaims_preserved": nonclaims_ready,
        },
        "gateway_boundary": _ready_ref(
            gateway_boundary_ready,
            _display(NGINX_CONF),
            (
                "Narrow backup public-read GET family uses BACKUP_READ_API_UPSTREAM; "
                "broader /api remains DEFAULT_API_UPSTREAM."
            ),
        ),
        "no_mounted_public_ingress_rollback": _ready_ref(
            no_mounted_public_ingress_rollback_ready,
            _display(ROLLBACK_RUNBOOK),
            (
                "No mounted Python public /api/v1/data ingress rollback target remains; "
                "rollback requires restoring a reviewed Python route target or approved "
                "data-ingress service without changing write/download/storage ownership."
            ),
        ),
        "opt_in_smoke": _ready_ref(
            opt_in_smoke_ready,
            _display(BACKUP_PUBLIC_READ_SMOKE),
            (
                "Opt-in smoke covers login, backup read endpoints, and missing-job "
                "404 contract; it is not full live cutover proof."
            ),
        ),
        "stop_line": {
            "backup_public_read_hybrid_truth_ready": truth_ready,
            "broad_api_default_unchanged": broad_api_default_unchanged,
            "write_download_storage_boundaries_preserved": (
                write_download_storage_boundaries_preserved
            ),
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Backup public-read current evidence is source-bound to the narrow "
            "BACKUP_READ_API_UPSTREAM GET family, no-mounted-public-ingress rollback "
            "boundary, and opt-in smoke contract. It preserves boundaries for broad /api, write "
            "ownership, restore/import runtime closeout, storage/artifact ownership, "
            "Phase 5 decommission, and Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize backup public-read current evidence without claiming broad "
            "API cutover or backup/export/restore write/storage handoff."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/backup-public-read-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[backup-public-read-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
