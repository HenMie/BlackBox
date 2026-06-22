#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/storage-compatibility-current/summary.json"
STORAGE_COMPATIBILITY_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_storage_compatibility_truth.py"
STORAGE_MIXED_DRILL = REPO_ROOT / "docs/backend-rust/storage-mixed-old-new-artifact-drill-20260331.md"
STORAGE_MIGRATION_ADR = REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"
ROUTE_OWNER_APPROVAL_PACKET = REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
STORAGE_COMPATIBILITY_READINESS_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/storage_compatibility_readiness.rs"
)
STORAGE_COMPATIBILITY_READINESS_PROBE_RS = (
    REPO_ROOT / "rust/crates/api-shell/src/bin/storage_compatibility_readiness_probe.rs"
)

REQUIRED_NON_CLAIMS = [
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove cleanup-handoff proof.",
    "It does not prove broad public /api cutover.",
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
        "audit_backend_rust_storage_compatibility_truth", STORAGE_COMPATIBILITY_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {STORAGE_COMPATIBILITY_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        storage_mixed_drill=STORAGE_MIXED_DRILL.read_text(),
        storage_migration_adr=STORAGE_MIGRATION_ADR.read_text(),
        route_owner_approval_packet=ROUTE_OWNER_APPROVAL_PACKET.read_text(),
        route_owner_manifest=ROUTE_OWNER_MANIFEST.read_text(),
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        storage_compatibility_readiness_rs=(
            STORAGE_COMPATIBILITY_READINESS_RS.read_text()
        ),
        storage_compatibility_readiness_probe_rs=(
            STORAGE_COMPATIBILITY_READINESS_PROBE_RS.read_text()
        ),
        storage_compatibility_summary=None,
    )


def _ready_ref(ready: bool, evidence_ref: str) -> dict[str, Any]:
    return {"ready": bool(ready), "evidence_ref": evidence_ref if ready else ""}


def build_summary(*, truth_summary: dict[str, Any]) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    checks = truth_summary.get("checks")
    if not isinstance(checks, dict):
        checks = {}

    mixed_ready = stop_line.get("storage_mixed_drill_ready") is True
    adr_ready = stop_line.get("storage_migration_adr_ready") is True
    approval_ready = stop_line.get("route_owner_approval_packet_ready") is True
    truth_ready = stop_line.get("storage_compatibility_truth_ready") is True
    manifest_ready = stop_line.get("route_owner_manifest_ready") is True
    phase5_ready = stop_line.get("phase5_blockers_ready") is True
    readme_ready = stop_line.get("readme_ready") is True
    verification_ready = stop_line.get("verification_evidence_ready") is True

    rollback_ready = mixed_ready and manifest_ready and phase5_ready
    cleanup_boundary_ready = mixed_ready and adr_ready and approval_ready and phase5_ready
    dependency_ready = mixed_ready and adr_ready and approval_ready and truth_ready
    nonclaims_ready = truth_ready
    current_ready = (
        mixed_ready
        and rollback_ready
        and cleanup_boundary_ready
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "storage_compatibility_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "storage_compatibility_audit": _display(STORAGE_COMPATIBILITY_AUDIT),
            "storage_mixed_drill": _display(STORAGE_MIXED_DRILL),
            "storage_migration_adr": _display(STORAGE_MIGRATION_ADR),
            "route_owner_approval_packet": _display(ROUTE_OWNER_APPROVAL_PACKET),
            "route_owner_manifest": _display(ROUTE_OWNER_MANIFEST),
            "phase5_blockers": _display(PHASE5_BLOCKERS),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
            "storage_compatibility_readiness_rs": _display(
                STORAGE_COMPATIBILITY_READINESS_RS
            ),
            "storage_compatibility_readiness_probe_rs": _display(
                STORAGE_COMPATIBILITY_READINESS_PROBE_RS
            ),
        },
        "checks": {
            "truth_summary_ready": truth_ready,
            "storage_mixed_drill_ready": mixed_ready,
            "storage_migration_adr_ready": adr_ready,
            "route_owner_approval_packet_ready": approval_ready,
            "route_owner_manifest_ready": manifest_ready,
            "phase5_blockers_ready": phase5_ready,
            "readme_ready": readme_ready,
            "verification_evidence_ready": verification_ready,
            "python_rollback_visibility_bound": rollback_ready,
            "python_cleanup_boundary_bound": cleanup_boundary_ready,
            "storage_compatibility_dependency_chain_ready": dependency_ready,
            "storage_compatibility_nonclaims_preserved": nonclaims_ready,
        },
        "mixed_artifact_drill": _ready_ref(
            mixed_ready,
            _display(STORAGE_MIXED_DRILL),
        ),
        "python_rollback_visibility": _ready_ref(
            rollback_ready,
            _display(STORAGE_MIXED_DRILL),
        ),
        "python_cleanup_boundary": {
            **_ready_ref(cleanup_boundary_ready, _display(STORAGE_MIXED_DRILL)),
            "cleanup_owner": "Python" if cleanup_boundary_ready else "",
        },
        "stop_line": {
            "storage_mixed_drill_ready": mixed_ready,
            "storage_migration_adr_ready": adr_ready,
            "route_owner_approval_packet_ready": approval_ready,
            "storage_compatibility_truth_ready": truth_ready,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_checks": checks,
        "conclusion": (
            "Storage compatibility current evidence is source-bound as compatibility-only "
            "support: mixed old/new artifact compatibility is recorded, Python rollback "
            "visibility stays explicit, and cleanup authority remains Python-owned. This "
            "does not authorize cleanup handoff, storage/artifact ownership handoff, broad "
            "/api cutover, Phase 5 decommission, or Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize current storage compatibility evidence without claiming "
            "storage/artifact owner transfer."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/storage-compatibility-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[storage-compatibility-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
