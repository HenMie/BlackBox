#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/cleanup-rollback-discoverability-current/summary.json"
DEFAULT_ARTIFACT_DIR = REPO_ROOT / ".omx/artifacts/cleanup-rollback-discoverability-current-materialized"
RUST_MANIFEST = REPO_ROOT / "rust/Cargo.toml"
RUST_PROBE_RS = REPO_ROOT / "rust/crates/api-shell/src/bin/cleanup_quarantine_rollback_drill_evidence.rs"
EXPECTED_ARTIFACT_CLASSES = (
    "backup",
    "export",
    "restore_artifact",
    "upload_media_generated_image",
)
REQUIRED_NON_CLAIMS = (
    "This records Rust cleanup quarantine rollback-drill evidence only.",
    "It does not disable Python cleanup.",
    "It does not prove old-cleaner disablement.",
    "It does not prove cleanup/storage/artifact handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove Phase 5 decommission.",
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


def _list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _all_ready_by_artifact_class(value: Any) -> bool:
    ready = _dict(value)
    return set(ready) == set(EXPECTED_ARTIFACT_CLASSES) and all(
        ready.get(artifact_class) is True for artifact_class in EXPECTED_ARTIFACT_CLASSES
    )


def _nonclaims_preserved(non_claims: Any, stop_line_text: Any) -> bool:
    joined = " ".join(claim for claim in _list(non_claims) if isinstance(claim, str))
    if isinstance(stop_line_text, str):
        joined = f"{joined} {stop_line_text}"
    return all(claim in joined for claim in REQUIRED_NON_CLAIMS)


def build_summary(*, drill_summary: dict[str, Any], source_ref: str) -> dict[str, Any]:
    checks = _dict(drill_summary.get("checks"))
    stop_line = _dict(drill_summary.get("stop_line"))
    patch_shape = _dict(drill_summary.get("cleanup_authority_current_patch_shape"))
    rollback_shape = _dict(patch_shape.get("rollback_discoverability"))
    old_python_shape = _dict(patch_shape.get("old_python_cleaner_disabled"))
    artifact_classes = tuple(
        artifact_class
        for artifact_class in _list(drill_summary.get("artifact_classes"))
        if isinstance(artifact_class, str)
    )
    ready_by_artifact_class = _dict(checks.get("ready_by_artifact_class"))

    summary_checks = {
        "rust_probe_source_exists": RUST_PROBE_RS.exists(),
        "drill_summary_shape_ready": (
            drill_summary.get("generated_by")
            == "blackbox-api-shell cleanup_quarantine_rollback_drill_evidence"
            and set(artifact_classes) == set(EXPECTED_ARTIFACT_CLASSES)
            and isinstance(drill_summary.get("storage_root"), str)
        ),
        "cleanup_quarantine_rollback_drill_ready": (
            checks.get("cleanup_quarantine_rollback_drill_ready") is True
            and stop_line.get("cleanup_quarantine_rollback_drill_ready") is True
        ),
        "all_artifact_classes_covered": (
            checks.get("all_artifact_classes_covered") is True
            and set(artifact_classes) == set(EXPECTED_ARTIFACT_CLASSES)
        ),
        "ready_by_artifact_class_all_ready": _all_ready_by_artifact_class(
            ready_by_artifact_class
        ),
        "rollback_discoverability_patch_shape_ready": (
            rollback_shape.get("ready") is True
            and set(rollback_shape.get("artifact_classes", []))
            == set(EXPECTED_ARTIFACT_CLASSES)
            and _all_ready_by_artifact_class(
                rollback_shape.get("ready_by_artifact_class")
            )
        ),
        "old_python_cleaner_not_disabled_by_drill": (
            old_python_shape.get("ready") is False
            and stop_line.get("old_python_cleaner_disabled") is False
        ),
        "final_stop_lines_preserved": (
            stop_line.get("cleanup_handoff") is False
            and stop_line.get("storage_artifact_handoff") is False
            and stop_line.get("broad_api_cutover") is False
            and stop_line.get("phase5_decommission") is False
            and stop_line.get("python_retirement") is False
        ),
        "nonclaims_preserved": _nonclaims_preserved(
            drill_summary.get("non_claims"), drill_summary.get("stop_line_text")
        ),
    }
    current_binding_ready = all(summary_checks.values())
    canonical_stop_line = {
        "cleanup_rollback_discoverability_current_ready": current_binding_ready,
        "rollback_discoverability_after_real_handoff_ready": current_binding_ready,
        "old_python_cleaner_disabled": False,
        "cleanup_handoff_evidence_ready": False,
        "live_cleanup_handoff_ready": False,
        "storage_artifact_handoff_ready": False,
        "approval_review_closure_ready": False,
        "phase5_completion_ready": False,
        "python_retirement_ready": False,
    }
    return {
        "summary_kind": "cleanup_rollback_discoverability_current",
        "checked_at": _now_utc(),
        "source_ref": source_ref,
        "source_probe": _display(RUST_PROBE_RS),
        "artifact_classes": list(EXPECTED_ARTIFACT_CLASSES),
        "rollback_discoverability": {
            "ready": current_binding_ready,
            "evidence_scope": (
                "Rust cleanup quarantine/restore rollback drill over required artifact "
                "classes; repo-local ref only, not external signoff and not handoff."
            ),
            "ready_by_artifact_class": {
                artifact_class: ready_by_artifact_class.get(artifact_class)
                for artifact_class in EXPECTED_ARTIFACT_CLASSES
            },
        },
        "drill_summary": drill_summary,
        "checks": summary_checks,
        "stop_line": canonical_stop_line,
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": current_binding_ready,
        "cleanup_rollback_discoverability_current_ready": current_binding_ready,
        "conclusion": (
            "Cleanup rollback discoverability current evidence is source-bound: Rust "
            "cleanup quarantine/restore rollback drills are ready for backup, export, "
            "restore_artifact, and upload_media_generated_image. This supplies a "
            "repo-local rollback_discoverability_after_real_handoff_ref only; it does "
            "not disable Python cleanup, does not provide external storage signoff, "
            "does not flip the route-owner manifest, does not approve storage/artifact "
            "handoff, and does not prove Phase 5 completion or Python retirement."
            if current_binding_ready
            else "Cleanup rollback discoverability current evidence is incomplete; inspect checks."
        ),
    }


def run_rust_drill(*, storage_root: Path | None = None) -> dict[str, Any]:
    command = [
        "cargo",
        "run",
        "--quiet",
        "--manifest-path",
        str(RUST_MANIFEST),
        "-p",
        "blackbox-api-shell",
        "--bin",
        "cleanup_quarantine_rollback_drill_evidence",
    ]
    if storage_root is not None:
        command.extend(["--", "--storage-root", str(storage_root)])
    result = subprocess.run(
        command,
        cwd=REPO_ROOT,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    payload = json.loads(result.stdout)
    if not isinstance(payload, dict):
        raise ValueError("Rust cleanup rollback drill returned non-object JSON")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize cleanup rollback-discoverability current evidence from the "
            "Rust cleanup_quarantine_rollback_drill_evidence binary without claiming "
            "storage/artifact handoff or Python retirement."
        )
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACT_DIR)
    parser.add_argument(
        "--drill-summary",
        type=Path,
        default=None,
        help="Optional precomputed Rust drill JSON; when omitted, cargo runs the drill.",
    )
    parser.add_argument(
        "--storage-root",
        type=Path,
        default=None,
        help="Optional storage root passed to the Rust drill; defaults to a temp root.",
    )
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    artifact_dir = args.artifacts_dir if args.artifacts_dir.is_absolute() else REPO_ROOT / args.artifacts_dir
    if args.drill_summary is not None:
        drill_path = args.drill_summary if args.drill_summary.is_absolute() else REPO_ROOT / args.drill_summary
        drill_summary = _read_json(drill_path)
        source_ref = _display(drill_path)
    else:
        drill_summary = run_rust_drill(storage_root=args.storage_root)
        source_ref = (
            "cargo run --manifest-path rust/Cargo.toml -p blackbox-api-shell "
            "--bin cleanup_quarantine_rollback_drill_evidence"
            + (f" -- --storage-root {args.storage_root}" if args.storage_root else "")
        )

    summary = build_summary(drill_summary=drill_summary, source_ref=source_ref)
    _write_json(output, summary)
    _write_json(artifact_dir / "summary.json", summary)
    _write_json(artifact_dir / "drill-summary.json", drill_summary)
    _write_json(
        artifact_dir / "command.json",
        {
            "checked_at": summary["checked_at"],
            "source_ref": source_ref,
            "output": _display(output),
            "materialized_summary": _display(artifact_dir / "summary.json"),
            "drill_summary": _display(artifact_dir / "drill-summary.json"),
        },
    )
    print(f"[cleanup-rollback-discoverability-current] wrote {_display(output)}")
    print(
        f"[cleanup-rollback-discoverability-current] mirrored "
        f"{_display(artifact_dir / 'summary.json')}"
    )
    print(json.dumps(summary["stop_line"], indent=2, ensure_ascii=False))
    print(summary["conclusion"])
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
