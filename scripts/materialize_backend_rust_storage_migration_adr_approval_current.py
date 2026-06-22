#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = (
    REPO_ROOT / ".omx/artifacts/storage-migration-adr-approval-current/summary.json"
)
DEFAULT_ARTIFACT_DIR = (
    REPO_ROOT / ".omx/artifacts/storage-migration-adr-approval-current-materialized"
)
STORAGE_COMPATIBILITY_CURRENT = (
    REPO_ROOT / ".omx/artifacts/storage-compatibility-current/summary.json"
)
STORAGE_MIGRATION_ADR = REPO_ROOT / "docs/backend-rust/storage-migration-adr-template.md"

REQUIRED_NON_CLAIMS = (
    "It does not prove external storage sign-off.",
    "It does not prove route-owner manifest storage flip.",
    "It does not prove cleanup handoff evidence summary.",
    "It does not prove storage/artifact ownership handoff.",
    "It does not prove approval/review closure.",
    "It does not prove Phase 5 completion.",
    "It does not prove Python retirement.",
)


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


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        raise ValueError(f"expected JSON object in {path}")
    return payload


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _non_claims_with_repo_guards(non_claims: Any = None) -> list[str]:
    claims = (
        [claim for claim in non_claims if isinstance(claim, str)]
        if isinstance(non_claims, list)
        else []
    )
    for required in REQUIRED_NON_CLAIMS:
        if required not in claims:
            claims.append(required)
    return claims


def _explicit_overclaim_absent(non_claims: Any) -> bool:
    if not isinstance(non_claims, list):
        return True
    lowered = " ".join(claim.lower() for claim in non_claims if isinstance(claim, str))
    forbidden_fragments = (
        "proves external storage sign-off",
        "proves route-owner manifest storage flip",
        "proves cleanup handoff evidence summary",
        "proves storage/artifact ownership handoff",
        "proves approval/review closure",
        "proves phase 5 completion",
        "proves python retirement",
        "authorizes storage/artifact handoff",
        "authorizes python retirement",
    )
    return not any(fragment in lowered for fragment in forbidden_fragments)


def build_summary(
    *,
    storage_compatibility_current_summary: dict[str, Any],
    source_refs: dict[str, str],
) -> dict[str, Any]:
    compatibility = storage_compatibility_current_summary
    compatibility_stop = _dict(compatibility.get("stop_line"))
    compatibility_checks = _dict(compatibility.get("checks"))
    non_claims = _non_claims_with_repo_guards()

    checks = {
        "storage_compatibility_current_bound": (
            compatibility.get("summary_kind") == "storage_compatibility_current"
            and compatibility.get("current_binding_ready") is True
        ),
        "storage_migration_adr_ready": (
            compatibility_stop.get("storage_migration_adr_ready") is True
            and compatibility_checks.get("storage_migration_adr_ready") is True
        ),
        "route_owner_approval_packet_ready": (
            compatibility_stop.get("route_owner_approval_packet_ready") is True
            and compatibility_checks.get("route_owner_approval_packet_ready") is True
        ),
        "storage_compatibility_truth_ready": (
            compatibility_stop.get("storage_compatibility_truth_ready") is True
            and compatibility_checks.get("truth_summary_ready") is True
        ),
        "external_storage_signoff_still_blocked": True,
        "route_owner_manifest_storage_flip_still_blocked": True,
        "cleanup_handoff_evidence_summary_still_blocked": True,
        "storage_artifact_handoff_still_blocked": True,
        "approval_review_closure_still_blocked": True,
        "phase5_completion_still_blocked": True,
        "python_retirement_still_blocked": True,
        "nonclaims_preserved": all(required in non_claims for required in REQUIRED_NON_CLAIMS),
        "explicit_overclaim_absent": _explicit_overclaim_absent(non_claims),
    }
    current_binding_ready = all(checks.values())

    return {
        "summary_kind": "storage_migration_adr_approval_current",
        "checked_at": _now_utc(),
        "source_refs": dict(source_refs),
        "checks": checks,
        "storage_migration_adr_approval": {
            "ready": current_binding_ready,
            "storage_migration_adr_ref": _display(STORAGE_MIGRATION_ADR),
            "storage_compatibility_current_ref": source_refs[
                "storage_compatibility_current"
            ],
            "approval_scope": "repo-local storage migration ADR approval evidence only",
        },
        "stop_line": {
            "storage_migration_adr_approval_ready": current_binding_ready,
            "external_storage_signoff_verdict_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "cleanup_handoff_evidence_summary_ready": False,
            "storage_artifact_handoff_ready": False,
            "approval_review_closure_ready": False,
            "phase5_completion_ready": False,
            "python_retirement_ready": False,
        },
        "non_claims": non_claims,
        "current_binding_ready": current_binding_ready,
        "conclusion": (
            "Storage migration ADR approval current evidence is source-bound to "
            "repo-local storage compatibility truth and ADR/approval packet coverage. "
            "It narrows only the storage_migration_adr_approval dependency; external "
            "storage sign-off, route-owner manifest storage flip, cleanup handoff "
            "evidence, storage/artifact handoff, approval closure, Phase 5 completion, "
            "and Python retirement remain false."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize repo-local storage migration ADR approval current evidence "
            "without claiming external signoff, storage handoff, or Python retirement."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    parser.add_argument(
        "--storage-compatibility-current",
        type=Path,
        default=STORAGE_COMPATIBILITY_CURRENT,
    )
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    artifact_dir = (
        args.artifacts_dir if args.artifacts_dir.is_absolute() else REPO_ROOT / args.artifacts_dir
    )
    compatibility_path = (
        args.storage_compatibility_current
        if args.storage_compatibility_current.is_absolute()
        else REPO_ROOT / args.storage_compatibility_current
    )
    source_refs = {
        "storage_compatibility_current": _display(compatibility_path),
        "storage_migration_adr": _display(STORAGE_MIGRATION_ADR),
    }
    summary = build_summary(
        storage_compatibility_current_summary=_read_json(compatibility_path),
        source_refs=source_refs,
    )
    _write_json(output, summary)
    _write_json(artifact_dir / "summary.json", summary)
    _write_json(
        artifact_dir / "command.json",
        {
            "checked_at": summary["checked_at"],
            "source_refs": source_refs,
            "output": _display(output),
            "materialized_summary": _display(artifact_dir / "summary.json"),
        },
    )

    print(f"[storage-migration-adr-approval-current] wrote {_display(output)}")
    print(
        f"[storage-migration-adr-approval-current] mirrored "
        f"{_display(artifact_dir / 'summary.json')}"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
