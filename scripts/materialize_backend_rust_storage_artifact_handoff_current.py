#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/storage-artifact-handoff-current/summary.json"
STORAGE_SPLIT_GATE_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/storage-split-after-cleanup-summary-bind-20260602/storage-artifact-split-gate-truth-summary.json"
)
STORAGE_HANDOFF_MATRIX_CURRENT = (
    REPO_ROOT
    / ".omx/artifacts/storage-artifact-handoff-matrix-current-restore-prereqs/storage-artifact-handoff-matrix-truth-summary.json"
)
EXPECTED_DOMAINS = (
    "export_artifact",
    "backup_artifact",
    "restore_artifact",
    "upload_media_generated_image",
    "cleanup_authority",
)
REQUIRED_NON_CLAIMS = (
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove Phase E completion.",
    "It does not prove broad public /api cutover.",
    "It does not prove Python retirement.",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _split_domain_ready(domain: dict[str, Any]) -> bool:
    return domain.get("handoff_ready") is True


def _domain_evidence_ref(domain: str, split_gates: dict[str, Any]) -> str:
    row = _dict(split_gates.get(domain))
    if row.get("handoff_ready") is True:
        return ""
    return "storage split gate keeps this domain below handoff: " + str(
        row.get("stop_line", "missing split-gate row")
    )


def _source_checks(
    *,
    split_gate_summary: dict[str, Any],
    handoff_matrix_summary: dict[str, Any],
) -> dict[str, bool]:
    split_stop = _dict(split_gate_summary.get("stop_line"))
    split_gates = _dict(split_gate_summary.get("split_gates"))
    matrix_stop = _dict(handoff_matrix_summary.get("stop_line"))
    matrix_current = _dict(handoff_matrix_summary.get("storage_artifact_handoff_current"))
    restore_partial = _dict(handoff_matrix_summary.get("restore_artifact_partial_prerequisites"))
    restore_rows = _dict(restore_partial.get("rows"))

    return {
        "split_gate_truth_ready": split_stop.get("storage_artifact_split_gate_truth_ready")
        is True,
        "split_gate_handoff_still_blocked": split_stop.get(
            "storage_artifact_handoff_ready"
        )
        is False,
        "split_gate_external_signoff_still_blocked": split_stop.get(
            "external_storage_signoff_ready"
        )
        is False,
        "all_split_domains_still_below_handoff": all(
            isinstance(split_gates.get(domain), dict)
            and not _split_domain_ready(split_gates[domain])
            for domain in EXPECTED_DOMAINS
        ),
        "handoff_matrix_truth_ready": matrix_stop.get(
            "storage_artifact_handoff_matrix_truth_ready"
        )
        is True,
        "handoff_matrix_current_still_blocked": matrix_current.get(
            "storage_artifact_handoff_current_ready"
        )
        is False,
        "restore_partial_prerequisites_bound_below_handoff": restore_partial.get(
            "restore_artifact_partial_prerequisites_ready"
        )
        is True
        and bool(restore_rows),
    }


def build_summary(
    *,
    split_gate_summary: dict[str, Any],
    handoff_matrix_summary: dict[str, Any],
    source_refs: dict[str, str],
) -> dict[str, Any]:
    checks = _source_checks(
        split_gate_summary=split_gate_summary,
        handoff_matrix_summary=handoff_matrix_summary,
    )
    split_gates = _dict(split_gate_summary.get("split_gates"))
    domains: dict[str, dict[str, Any]] = {}
    for domain in EXPECTED_DOMAINS:
        split_row = _dict(split_gates.get(domain))
        domains[domain] = {
            "handoff_ready": False,
            "evidence_ref": "",
            "blocker_ref": _domain_evidence_ref(domain, split_gates),
            "source_handoff_ready": split_row.get("handoff_ready"),
        }

    stop_line = {
        "storage_artifact_handoff_ready": False,
        "cleanup_handoff_evidence_summary_ready": False,
        "route_owner_manifest_storage_flip_ready": False,
        "storage_approval_verdict_ready": False,
        "rollback_discoverability_ready": False,
    }
    non_claims = list(REQUIRED_NON_CLAIMS)
    ready = all(checks.values())

    return {
        "summary_kind": "storage_artifact_handoff_current",
        "checked_at": _now_utc(),
        "source_refs": source_refs,
        "checks": checks,
        "domains": domains,
        "artifact_domains": domains,
        "approval_ref": "",
        "manifest_ref": "",
        "stop_line": stop_line,
        "non_claims": non_claims,
        "current_binding_ready": ready,
        "conclusion": (
            "Storage/artifact handoff current evidence is source-bound as a blocked "
            "current state: every tracked storage/artifact domain remains below "
            "handoff, cleanup ownership and external sign-off remain missing, route-owner "
            "manifest storage flip remains absent, and restore evidence is partial prep "
            "only. This artifact is a blocker binding, not a handoff authorization."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize the current storage/artifact handoff artifact as a blocked "
            "evidence binding without claiming storage/artifact owner transfer."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/storage-artifact-handoff-current/summary.json.",
    )
    args = parser.parse_args()

    source_refs = {
        "storage_split_gate_current": _display(STORAGE_SPLIT_GATE_CURRENT),
        "storage_handoff_matrix_current": _display(STORAGE_HANDOFF_MATRIX_CURRENT),
    }
    summary = build_summary(
        split_gate_summary=_read_json(STORAGE_SPLIT_GATE_CURRENT),
        handoff_matrix_summary=_read_json(STORAGE_HANDOFF_MATRIX_CURRENT),
        source_refs=source_refs,
    )
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[storage-artifact-handoff-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "stop_line": summary["stop_line"]}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
