#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/narrow-rollback-current/summary.json"

NARROW_ROLLBACK_AUDIT = REPO_ROOT / "scripts/audit_backend_rust_narrow_rollback_truth.py"
STORAGE_ARTIFACT_BLOCKER_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_storage_artifact_blocker_truth.py"
)
ROUTE_OWNER_MANIFEST_SCHEMA_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_route_owner_manifest_schema_truth.py"
)
PHASE5_COMPLETION_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_phase5_completion_readiness_truth.py"
)

ROUTE_OWNER_SWITCH_LIVE_EXERCISE = (
    REPO_ROOT / "docs/backend-rust/route-owner-switch-live-exercise-20260328.md"
)
CHAT_MESSAGE_STREAM_DRILL = (
    REPO_ROOT / "docs/backend-rust/chat-message-stream-rollback-drill-20260328.md"
)
TOKEN_USAGE_DRILL = (
    REPO_ROOT / "docs/backend-rust/token-usage-rollback-drill-20260328.md"
)
MEMORY_WRITEBACK_DRILL = (
    REPO_ROOT / "docs/backend-rust/memory-writeback-rollback-drill-20260328.md"
)
ROLLBACK_DRILL_PLAN = REPO_ROOT / "docs/backend-rust/rollback-drill-plan.md"
CONTROL_PLANE_RUNBOOK = REPO_ROOT / "docs/backend-rust/control-plane-rollback-runbook.md"
ROUTE_OWNER_APPROVAL_PACKET = (
    REPO_ROOT / "docs/backend-rust/route-owner-approval-packet-20260328.md"
)
PHASE5_BLOCKERS = REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"

ROUTE_OWNER_SCHEMA_CURRENT = (
    REPO_ROOT / ".omx/artifacts/route-owner-manifest-schema-current/summary.json"
)
STORAGE_ARTIFACT_HANDOFF_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
)
STORAGE_ARTIFACT_BLOCKER_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-blocker-current/summary.json"
)
STORAGE_ARTIFACT_HANDOFF_MATRIX_CURRENT_RESTORE_PREREQS = (
    REPO_ROOT
    / ".omx/artifacts"
    / "storage-artifact-handoff-matrix-current-restore-prereqs"
    / "storage-artifact-handoff-matrix-truth-summary.json"
)
PHASE5_COMPLETION_CURRENT = (
    REPO_ROOT / ".omx/artifacts/phase5-completion-current/summary.json"
)
PHASE_E_G_CURRENT_PARTIAL_PROGRESS = (
    REPO_ROOT / ".omx/artifacts/phase-e-g-after-remaining-flow-blocker-fields-v3/summary.json"
)
STORAGE_ARTIFACT_BLOCKER_RESTORE_PREREQS = (
    REPO_ROOT / ".omx/artifacts/storage-artifact-blocker-after-restore-prereqs-binding/summary.json"
)

REQUIRED_NON_CLAIMS = [
    "not approved route-owner / rollback-owner sign-off",
    "not storage/artifact ownership handoff",
    "not public SSE route ownership transfer",
    "not Phase 5 decommission",
    "not Python retirement",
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


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


def _load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_narrow_truth_summary() -> dict[str, Any]:
    audit = _load_module(
        NARROW_ROLLBACK_AUDIT, "audit_backend_rust_narrow_rollback_truth"
    )
    return audit.build_summary(
        route_owner_switch_live_exercise=ROUTE_OWNER_SWITCH_LIVE_EXERCISE.read_text(),
        chat_message_stream_drill=CHAT_MESSAGE_STREAM_DRILL.read_text(),
        token_usage_drill=TOKEN_USAGE_DRILL.read_text(),
        memory_writeback_drill=MEMORY_WRITEBACK_DRILL.read_text(),
        rollback_drill_plan=ROLLBACK_DRILL_PLAN.read_text(),
        control_plane_runbook=CONTROL_PLANE_RUNBOOK.read_text(),
        route_owner_approval_packet=ROUTE_OWNER_APPROVAL_PACKET.read_text(),
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        rollback_summary=None,
    )


def _build_storage_artifact_blocker_summary() -> dict[str, Any]:
    current = _read_json_if_exists(STORAGE_ARTIFACT_BLOCKER_CURRENT)
    if current is not None:
        return current

    audit = _load_module(
        STORAGE_ARTIFACT_BLOCKER_AUDIT,
        "audit_backend_rust_storage_artifact_blocker_truth",
    )
    return audit.build_summary(
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        storage_artifact_handoff_current_summary_probe_rs=(
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/storage_artifact_handoff_current_summary_probe.rs"
        ).read_text(),
        backup_export_archive_storage_readiness_rs=(
            REPO_ROOT
            / "rust/crates/api-shell/src/backup_export_archive_storage_readiness.rs"
        ).read_text(),
        backup_export_archive_storage_readiness_probe_rs=(
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/backup_export_archive_storage_readiness_probe.rs"
        ).read_text(),
        media_generated_image_storage_readiness_rs=(
            REPO_ROOT
            / "rust/crates/api-shell/src/media_generated_image_storage_readiness.rs"
        ).read_text(),
        media_generated_image_storage_readiness_probe_rs=(
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/media_generated_image_storage_readiness_probe.rs"
        ).read_text(),
        storage_artifact_blocker_readiness_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/storage_artifact_blocker_readiness.rs"
        ).read_text(),
        storage_artifact_blocker_readiness_probe_rs=(
            REPO_ROOT
            / "rust/crates/api-shell/src/bin/storage_artifact_blocker_readiness_probe.rs"
        ).read_text(),
        storage_artifact_handoff_summary=_read_json_if_exists(
            STORAGE_ARTIFACT_HANDOFF_CURRENT
        ),
        handoff_matrix_summary=_read_json_if_exists(
            STORAGE_ARTIFACT_HANDOFF_MATRIX_CURRENT_RESTORE_PREREQS
        ),
    )


def _build_route_owner_manifest_schema_summary() -> dict[str, Any]:
    current = _read_json_if_exists(ROUTE_OWNER_SCHEMA_CURRENT)
    if current is not None:
        return current

    audit = _load_module(
        ROUTE_OWNER_MANIFEST_SCHEMA_AUDIT,
        "audit_backend_rust_route_owner_manifest_schema_truth",
    )
    return audit.build_summary(
        public_route_family_contracts_rs=(
            REPO_ROOT / "rust/crates/api-shell/src/public_route_family_contracts.rs"
        ).read_text(),
        public_route_family_fixture=(
            REPO_ROOT
            / "backend/tests/fixtures/rust_parity/public_route_family_migration_contracts.json"
        ).read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        nginx_conf=(REPO_ROOT / "nginx.conf").read_text(),
        entrypoint=(REPO_ROOT / "docker-entrypoint.sh").read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        route_owner_manifest_schema_summary=None,
    )


def _build_phase5_completion_summary() -> dict[str, Any]:
    audit = _load_module(
        PHASE5_COMPLETION_AUDIT,
        "audit_backend_rust_phase5_completion_readiness_truth",
    )
    return audit.build_summary(
        phase5_blockers=PHASE5_BLOCKERS.read_text(),
        route_owner_manifest=(
            REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
        ).read_text(),
        phase_e_g_gap_audit=(
            REPO_ROOT / "scripts/audit_backend_rust_phase_e_g_gap_truth.py"
        ).read_text(),
        route_owner_readiness_audit=(
            REPO_ROOT
            / "scripts/audit_backend_rust_route_owner_artifact_readiness_truth.py"
        ).read_text(),
        phase5_blocker_audit=(
            REPO_ROOT / "scripts/audit_backend_rust_phase5_blocker_truth.py"
        ).read_text(),
        backend_rust_readme=BACKEND_RUST_README.read_text(),
        verification_evidence=VERIFICATION_EVIDENCE.read_text(),
        phase5_completion_summary=_read_json_if_exists(PHASE5_COMPLETION_CURRENT),
        phase_e_g_gap_partial_progress_summary=_read_json_if_exists(
            PHASE_E_G_CURRENT_PARTIAL_PROGRESS
        ),
        storage_artifact_blocker_summary=_read_json_if_exists(
            STORAGE_ARTIFACT_BLOCKER_RESTORE_PREREQS
        ),
    )


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def build_summary(
    *,
    narrow_truth_summary: dict[str, Any],
    storage_artifact_blocker_summary: dict[str, Any],
    route_owner_manifest_schema_summary: dict[str, Any],
    phase5_completion_summary: dict[str, Any],
) -> dict[str, Any]:
    narrow_stop = narrow_truth_summary.get("stop_line")
    if not isinstance(narrow_stop, dict):
        narrow_stop = {}
    storage_stop = storage_artifact_blocker_summary.get("stop_line")
    if not isinstance(storage_stop, dict):
        storage_stop = {}
    schema_stop = route_owner_manifest_schema_summary.get("stop_line")
    if not isinstance(schema_stop, dict):
        schema_stop = {}
    phase5_stop = phase5_completion_summary.get("stop_line")
    if not isinstance(phase5_stop, dict):
        phase5_stop = {}
    phase5_readiness = phase5_completion_summary.get("readiness")
    if not isinstance(phase5_readiness, dict):
        phase5_readiness = {}

    narrow_truth_ready = narrow_stop.get("narrow_rollback_truth_ready") is True
    storage_artifact_blocker_ready = (
        storage_stop.get("storage_artifact_blocker_truth_ready") is True
    )
    route_owner_schema_ready = schema_stop.get("g004_schema_gate_ready") is True
    phase5_completion_truth_ready = (
        phase5_stop.get("phase5_completion_truth_ready") is True
    )

    broad_public_api_cutover_ready = (
        phase5_readiness.get("broad_public_api_cutover_ready") is True
    )
    route_owner_rollback_signoff_approved = False
    storage_artifact_handoff_ready = (
        phase5_readiness.get("storage_artifact_handoff_ready") is True
    )
    python_retirement_ready = phase5_readiness.get("python_retirement_ready") is True

    dependency_ready = (
        narrow_truth_ready
        and storage_artifact_blocker_ready
        and route_owner_schema_ready
        and phase5_completion_truth_ready
        and broad_public_api_cutover_ready
        and not route_owner_rollback_signoff_approved
        and not storage_artifact_handoff_ready
        and not python_retirement_ready
    )

    stop_line = {
        "narrow_rollback_truth_ready": narrow_truth_ready,
        "storage_artifact_blocker_truth_ready": storage_artifact_blocker_ready,
        "route_owner_manifest_schema_truth_ready": route_owner_schema_ready,
        "phase5_completion_truth_ready": phase5_completion_truth_ready,
        "broad_public_api_cutover_ready": broad_public_api_cutover_ready,
        "route_owner_rollback_signoff_approved": route_owner_rollback_signoff_approved,
        "storage_artifact_handoff_ready": storage_artifact_handoff_ready,
        "python_retirement_ready": python_retirement_ready,
    }

    switch_live_ready = narrow_stop.get("route_owner_switch_live_exercise_ready") is True
    chat_ready = narrow_stop.get("chat_message_stream_drill_ready") is True
    token_ready = narrow_stop.get("token_usage_drill_ready") is True
    writeback_ready = narrow_stop.get("memory_writeback_drill_ready") is True
    nonclaims_ready = dependency_ready
    current_ready = (
        switch_live_ready
        and chat_ready
        and token_ready
        and writeback_ready
        and dependency_ready
        and nonclaims_ready
    )

    return {
        "summary_kind": "narrow_rollback_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "narrow_rollback_audit": _display(NARROW_ROLLBACK_AUDIT),
            "storage_artifact_blocker_audit": _display(STORAGE_ARTIFACT_BLOCKER_AUDIT),
            "route_owner_manifest_schema_audit": _display(
                ROUTE_OWNER_MANIFEST_SCHEMA_AUDIT
            ),
            "phase5_completion_audit": _display(PHASE5_COMPLETION_AUDIT),
            "route_owner_switch_live_exercise": _display(
                ROUTE_OWNER_SWITCH_LIVE_EXERCISE
            ),
            "chat_message_stream_drill": _display(CHAT_MESSAGE_STREAM_DRILL),
            "token_usage_drill": _display(TOKEN_USAGE_DRILL),
            "memory_writeback_drill": _display(MEMORY_WRITEBACK_DRILL),
            "rollback_drill_plan": _display(ROLLBACK_DRILL_PLAN),
            "control_plane_runbook": _display(CONTROL_PLANE_RUNBOOK),
            "route_owner_approval_packet": _display(ROUTE_OWNER_APPROVAL_PACKET),
            "phase5_blockers": _display(PHASE5_BLOCKERS),
            "backend_rust_readme": _display(BACKEND_RUST_README),
            "verification_evidence": _display(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "narrow_rollback_truth_ready": narrow_truth_ready,
            "switch_live_evidence_ready": switch_live_ready,
            "chat_rollback_evidence_ready": chat_ready,
            "token_rollback_evidence_ready": token_ready,
            "memory_writeback_rollback_evidence_ready": writeback_ready,
            "storage_artifact_blocker_truth_ready": storage_artifact_blocker_ready,
            "route_owner_manifest_schema_truth_ready": route_owner_schema_ready,
            "phase5_completion_truth_ready": phase5_completion_truth_ready,
            "broad_public_api_cutover_current_ready": broad_public_api_cutover_ready,
            "narrow_rollback_dependency_chain_ready": dependency_ready,
            "narrow_rollback_nonclaims_preserved": nonclaims_ready,
        },
        "switch_live_evidence": _ready_ref(
            switch_live_ready,
            _display(ROUTE_OWNER_SWITCH_LIVE_EXERCISE),
            (
                "Recorded no-deps gateway switch exercise for the narrow "
                "chat_message_stream, token_usage_ledger, and memory_writeback "
                "candidate-write lanes only."
            ),
        ),
        "chat_rollback_evidence": _ready_ref(
            chat_ready,
            _display(CHAT_MESSAGE_STREAM_DRILL),
            "Narrow chat_message_stream rollback/restore drill; not public SSE ownership transfer.",
        ),
        "token_rollback_evidence": _ready_ref(
            token_ready,
            _display(TOKEN_USAGE_DRILL),
            "Narrow token_usage_ledger rollback/restore drill; not broad token/chat ownership transfer.",
        ),
        "memory_writeback_rollback_evidence": _ready_ref(
            writeback_ready,
            _display(MEMORY_WRITEBACK_DRILL),
            "Narrow memory_writeback rollback drill; not full Rust-only writeback runtime ownership.",
        ),
        "stop_line": stop_line,
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_ready,
        "truth_summary_stop_line": narrow_stop,
        "conclusion": (
            "Narrow rollback current evidence is source-bound to recorded "
            "operator-exercisable switch/rollback drills for the three narrow "
            "candidate-write lanes after the broad public /api fallback became "
            "Rust-default current truth. It preserves stop lines for route-owner "
            "rollback sign-off, storage/artifact handoff, public SSE route ownership "
            "transfer, Phase 5 decommission, and Python retirement."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize narrow rollback current evidence without claiming broad "
            "cutover, route-owner sign-off, storage/artifact handoff, or Python retirement."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/narrow-rollback-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(
        narrow_truth_summary=_build_narrow_truth_summary(),
        storage_artifact_blocker_summary=_build_storage_artifact_blocker_summary(),
        route_owner_manifest_schema_summary=_build_route_owner_manifest_schema_summary(),
        phase5_completion_summary=_build_phase5_completion_summary(),
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[narrow-rollback-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
