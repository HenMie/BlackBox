#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/backup-public-helper-current/summary.json"
BACKUP_PUBLIC_HELPER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_backup_public_helper_truth.py"
)

BACKUP_ROUTER = REPO_ROOT / "backend/app/routers/backup.py"
BACKUP_ROUTER_TEST = REPO_ROOT / "backend/tests/api/test_backup_router.py"
RUST_CANDIDATE_WRITE = REPO_ROOT / "backend/app/services/rust_candidate_write.py"
RUST_API_APP = REPO_ROOT / "rust/crates/api-shell/src/app.rs"
RUST_PUBLIC_BACKUP_API = REPO_ROOT / "rust/crates/api-shell/src/public_api/backup.rs"
RUST_PUBLIC_API_MOD = REPO_ROOT / "rust/crates/api-shell/src/public_api/mod.rs"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

RUST_CONTRACT_FILES = {
    "export_start": REPO_ROOT / "rust/crates/api-shell/src/async_job_export_start.rs",
    "restore_start": REPO_ROOT / "rust/crates/api-shell/src/async_job_restore_start.rs",
    "import_success": REPO_ROOT / "rust/crates/api-shell/src/async_job_import_success.rs",
    "export_download_not_ready": (
        REPO_ROOT / "rust/crates/api-shell/src/async_job_export_download_not_ready.rs"
    ),
    "export_download_missing_file": (
        REPO_ROOT / "rust/crates/api-shell/src/async_job_export_download_missing_file.rs"
    ),
    "import_error": REPO_ROOT / "rust/crates/api-shell/src/async_job_import_error.rs",
    "restore_error": REPO_ROOT / "rust/crates/api-shell/src/async_job_restore_error.rs",
}

REQUIRED_NON_CLAIMS = [
    "It does not prove backup/export/restore write ownership handoff.",
    "It does not prove backup/export/restore runtime ownership handoff.",
    "It does not prove export file-serving or archive/storage ownership handoff.",
    "It does not prove restore/import executor handoff.",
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
        "audit_backend_rust_backup_public_helper_truth", BACKUP_PUBLIC_HELPER_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {BACKUP_PUBLIC_HELPER_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        backup_router=BACKUP_ROUTER.read_text(),
        backup_router_tests=BACKUP_ROUTER_TEST.read_text(),
        rust_candidate_write=RUST_CANDIDATE_WRITE.read_text(),
        rust_api_app=RUST_API_APP.read_text(),
        rust_public_backup_api=RUST_PUBLIC_BACKUP_API.read_text(),
        rust_public_api_mod=RUST_PUBLIC_API_MOD.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        rust_contract_texts={name: path.read_text() for name, path in RUST_CONTRACT_FILES.items()},
        backup_public_helper_summary=None,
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

    truth_ready = stop_line.get("backup_public_helper_truth_ready") is True
    router_ready = stop_line.get("backup_router_ready") is True
    rust_client_ready = stop_line.get("rust_candidate_write_ready") is True
    rust_api_ready = stop_line.get("rust_api_app_ready") is True
    rust_contracts_ready = stop_line.get("rust_contracts_ready") is True
    rust_public_api_ready = stop_line.get("rust_public_api_ready") is True
    route_owner_manifest_ready = stop_line.get("route_owner_manifest_ready") is True
    phase5_ready = stop_line.get("phase5_blockers_ready") is True
    readme_ready = stop_line.get("readme_ready") is True
    verification_ready = stop_line.get("verification_evidence_ready") is True

    helper_materializers_ready = (
        router_ready and rust_client_ready and rust_api_ready and rust_contracts_ready
    )
    route_owner_boundary_ready = (
        route_owner_manifest_ready and phase5_ready and rust_public_api_ready
    )
    write_runtime_storage_boundary_ready = (
        route_owner_manifest_ready and phase5_ready and readme_ready and verification_ready
    )
    backup_public_read_gateway_ready = (
        rust_public_api_ready and route_owner_manifest_ready and phase5_ready
    )
    write_runtime_storage_boundaries_preserved = write_runtime_storage_boundary_ready
    dependency_ready = (
        truth_ready
        and backup_public_read_gateway_ready
        and write_runtime_storage_boundaries_preserved
    )
    nonclaims_ready = truth_ready
    current_ready = (
        helper_materializers_ready
        and route_owner_boundary_ready
        and write_runtime_storage_boundary_ready
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "backup_public_helper_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "backup_public_helper_audit": _display(BACKUP_PUBLIC_HELPER_AUDIT),
            "backup_router": _display(BACKUP_ROUTER),
            "backup_router_tests": _display(BACKUP_ROUTER_TEST),
            "rust_candidate_write": _display(RUST_CANDIDATE_WRITE),
            "rust_api_app": _display(RUST_API_APP),
            "rust_public_backup_api": _display(RUST_PUBLIC_BACKUP_API),
            "rust_public_api_mod": _display(RUST_PUBLIC_API_MOD),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": _display(PHASE5_BLOCKERS),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "backup_public_helper_truth_ready": truth_ready,
            "backup_router_ready": router_ready,
            "rust_candidate_write_ready": rust_client_ready,
            "rust_api_app_ready": rust_api_ready,
            "rust_contracts_ready": rust_contracts_ready,
            "rust_public_api_ready": rust_public_api_ready,
            "route_owner_manifest_ready": route_owner_manifest_ready,
            "phase5_blockers_ready": phase5_ready,
            "readme_ready": readme_ready,
            "verification_evidence_ready": verification_ready,
            "helper_materializers_current_ready": helper_materializers_ready,
            "route_owner_boundary_current_ready": route_owner_boundary_ready,
            "write_runtime_storage_boundary_ready": write_runtime_storage_boundary_ready,
            "backup_public_read_gateway_ready": backup_public_read_gateway_ready,
            "write_runtime_storage_boundaries_preserved": (
                write_runtime_storage_boundaries_preserved
            ),
            "backup_public_helper_dependency_chain_ready": dependency_ready,
            "backup_public_helper_nonclaims_preserved": nonclaims_ready,
        },
        "helper_materializers": _ready_ref(
            helper_materializers_ready,
            _display(BACKUP_ROUTER),
            (
                "Helper materializers ground POST/download public response semantics "
                "under Python routes and Rust internal contract helpers."
            ),
        ),
        "route_owner_boundary": _ready_ref(
            route_owner_boundary_ready,
            _display(ROUTE_OWNER_MANIFEST),
            (
                "Route-owner split stays explicit: narrow public-read GET family may "
                "be gateway-routed, while write/runtime/storage ownership is not "
                "transferred by helper evidence."
            ),
        ),
        "write_runtime_storage_boundary": _ready_ref(
            write_runtime_storage_boundary_ready,
            _display(PHASE5_BLOCKERS),
            (
                "Backup/export/restore writes, runtime, file-serving, archive/storage, "
                "restore/import executor, Phase 5 decommission, and Python retirement "
                "remain outside this artifact."
            ),
        ),
        "stop_line": {
            "backup_public_helper_truth_ready": truth_ready,
            "backup_public_read_gateway_ready": backup_public_read_gateway_ready,
            "write_runtime_storage_boundaries_preserved": (
                write_runtime_storage_boundaries_preserved
            ),
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Backup public-helper current evidence is source-bound to helper "
            "materializers and the current route-owner split. It keeps public-read "
            "GET gateway capability separate from backup/export/restore write "
            "ownership, runtime ownership, file-serving/archive/storage ownership, "
            "restore/import executor handoff, Phase 5 decommission, and Python "
            "retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize backup public-helper current evidence without claiming "
            "backup/export/restore write/runtime/storage handoff."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/backup-public-helper-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[backup-public-helper-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
