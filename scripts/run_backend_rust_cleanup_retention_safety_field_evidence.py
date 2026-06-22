#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CURRENT_SUMMARY_PATH = (
    REPO_ROOT / ".omx/artifacts/cleanup-authority-current-materialized/summary.json"
)
RUST_BIN = "cleanup_retention_safety_field_evidence"

NON_CLAIMS = [
    "This records Rust candidate cleanup-retention safety evidence only.",
    "It does not disable Python cleanup.",
    "It does not prove old-cleaner disablement.",
    "It does not prove cleanup/storage/artifact handoff.",
    "It does not prove broad public /api cutover.",
    "It does not prove broad /api cutover.",
    "It does not prove storage/artifact ownership handoff by itself.",
    "It does not prove Phase 5 decommission.",
    "It does not prove Python retirement.",
]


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
        / f"cleanup-retention-safety-field-evidence-{now_utc_compact()}"
    )
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return artifact_dir


def display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def append_log(log_path: Path, title: str, payload: str) -> None:
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(f"\n## {title}\n")
        fh.write(payload)
        if not payload.endswith("\n"):
            fh.write("\n")


def run_command(
    cmd: list[str],
    *,
    log_path: Path,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    append_log(log_path, "command", " ".join(cmd))
    completed = subprocess.run(
        cmd,
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    append_log(log_path, "stdout", completed.stdout if completed.stdout else "<empty>\n")
    append_log(log_path, "stderr", completed.stderr if completed.stderr else "<empty>\n")
    append_log(log_path, "exit-code", f"{completed.returncode}\n")
    if check and completed.returncode != 0:
        raise subprocess.CalledProcessError(
            completed.returncode,
            completed.args,
            output=completed.stdout,
            stderr=completed.stderr,
        )
    return completed


def run_rust_evidence_binary(*, artifact_dir: Path, log_path: Path) -> dict[str, Any]:
    storage_root = artifact_dir / "rust-cleanup-retention-storage"
    if storage_root.exists():
        shutil.rmtree(storage_root)
    completed = run_command(
        [
            "cargo",
            "run",
            "--manifest-path",
            "rust/Cargo.toml",
            "-p",
            "blackbox-api-shell",
            "--bin",
            RUST_BIN,
            "--quiet",
            "--",
            "--storage-root",
            str(storage_root),
        ],
        log_path=log_path,
    )
    return json.loads(completed.stdout)


def _nested(payload: dict[str, Any], path: tuple[str, ...], default: Any = None) -> Any:
    value: Any = payload
    for key in path:
        if not isinstance(value, dict):
            return default
        value = value.get(key)
    return value


def rust_safety_fields_ready(rust_summary: dict[str, Any]) -> bool:
    checks = rust_summary.get("checks")
    stop_line = rust_summary.get("stop_line")
    return (
        isinstance(checks, dict)
        and isinstance(stop_line, dict)
        and stop_line.get("cleanup_retention_safety_field_evidence_ready") is True
        and checks.get("rust_cleanup_execution_ready") is True
        and checks.get("removed_candidates_confined_to_scope") is True
        and checks.get("owner_scope_enforced") is True
        and checks.get("outside_scope_skip_count_positive") is True
        and checks.get("outside_scope_candidate_preserved") is True
        and checks.get("other_user_candidate_preserved") is True
        and checks.get("unscoped_candidate_preserved") is True
        and checks.get("unscoped_missing_owner_scope_skip") is True
        and checks.get("stop_line_preserves_nonclaims") is True
    )


def nonclaims_preserved(non_claims: list[str]) -> bool:
    joined = " ".join(non_claims)
    return (
        "It does not prove broad public /api cutover." in joined
        and "It does not prove storage/artifact ownership handoff by itself." in joined
        and "It does not prove Phase 5 decommission." in joined
        and "It does not prove Python retirement." in joined
        and "It does not disable Python cleanup." in joined
        and "It does not prove old-cleaner disablement." in joined
    )


def build_cleanup_authority_current_summary(
    *,
    rust_summary: dict[str, Any],
    rust_summary_path: Path,
) -> dict[str, Any]:
    evidence_ref = display_path(rust_summary_path)
    ready = rust_safety_fields_ready(rust_summary)
    safety = _nested(rust_summary, ("response", "cleanup", "safety"), {})
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source": "run_backend_rust_cleanup_retention_safety_field_evidence.py",
        "old_python_cleaner_disabled": {
            "ready": False,
            "evidence_ref": "",
            "reason": "This runner executes Rust candidate cleanup-retention safety evidence only and does not disable or remove the old Python cleanup path.",
        },
        "rust_cleanup_execution": {
            "ready": ready,
            "evidence_ref": evidence_ref if ready else "",
            "removed_count": _nested(rust_summary, ("response", "removed_count"), 0),
            "skipped_count": _nested(rust_summary, ("response", "skipped_count"), 0),
        },
        "path_and_same_user_confinement": {
            "ready": ready,
            "evidence_ref": evidence_ref if ready else "",
            "removed_candidates_confined_to_scope": safety.get("removed_candidates_confined_to_scope"),
            "owner_scope_enforced": safety.get("owner_scope_enforced"),
            "outside_scope_skip_count": safety.get("outside_scope_skip_count"),
            "unscoped_candidate_preserved": _nested(
                rust_summary, ("unscoped_owner_scope_guard", "candidate_preserved")
            ),
            "unscoped_missing_owner_scope_skip": _nested(
                rust_summary, ("unscoped_owner_scope_guard", "missing_owner_scope_skip")
            ),
        },
        "rollback_discoverability": {
            "ready": False,
            "evidence_ref": "",
            "reason": "No rollback-discoverability drill or cleanup-handoff rollback control-plane proof is generated here.",
        },
        "stop_line": {
            "cleanup_authority_truth_ready": False,
            "storage_compatibility_current_ready": False,
            "storage_approval_current_ready": False,
            "route_owner_manifest_storage_flip_ready": False,
            "cleanup_authority_current_ready": False,
            "cleanup_retention_safety_field_evidence_ready": ready,
            "old_python_cleaner_disabled": False,
            "cleanup_handoff": False,
            "storage_artifact_handoff": False,
            "broad_api_cutover": False,
            "phase5_decommission": False,
            "python_retirement": False,
        },
        "non_claims": NON_CLAIMS,
    }


def build_summary(
    *,
    rust_summary: dict[str, Any],
    rust_summary_path: Path,
    current_summary_path: Path,
    artifact_dir: Path,
    log_path: Path,
) -> dict[str, Any]:
    ready = rust_safety_fields_ready(rust_summary)
    current_summary = build_cleanup_authority_current_summary(
        rust_summary=rust_summary,
        rust_summary_path=rust_summary_path,
    )
    checks = rust_summary.get("checks", {}) if isinstance(rust_summary.get("checks"), dict) else {}
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "artifact_dir": display_path(artifact_dir),
        "commands_log": display_path(log_path),
        "rust_summary_path": display_path(rust_summary_path),
        "cleanup_authority_current_summary_path": display_path(current_summary_path),
        "rust_summary": rust_summary,
        "cleanup_authority_current_summary": current_summary,
        "checks": {
            "rust_cleanup_execution_ready": checks.get("rust_cleanup_execution_ready") is True,
            "removed_candidates_confined_to_scope": checks.get("removed_candidates_confined_to_scope") is True,
            "owner_scope_enforced": checks.get("owner_scope_enforced") is True,
            "outside_scope_skip_count_positive": checks.get("outside_scope_skip_count_positive") is True,
            "outside_scope_candidate_preserved": checks.get("outside_scope_candidate_preserved") is True,
            "other_user_candidate_preserved": checks.get("other_user_candidate_preserved") is True,
            "unscoped_candidate_preserved": checks.get("unscoped_candidate_preserved") is True,
            "unscoped_missing_owner_scope_skip": checks.get("unscoped_missing_owner_scope_skip") is True,
            "nonclaims_preserved": nonclaims_preserved(current_summary["non_claims"]),
        },
        "stop_line": {
            "cleanup_retention_safety_field_evidence_ready": ready,
            "cleanup_authority_current_ready": False,
            "old_python_cleaner_disabled": False,
            "cleanup_handoff": False,
            "storage_artifact_handoff": False,
            "broad_api_cutover": False,
            "phase5_decommission": False,
            "python_retirement": False,
        },
        "non_claims": NON_CLAIMS,
        "conclusion": (
            "Rust candidate cleanup-retention safety fields were refreshed from executable Rust-side cleanup output. "
            "This records removed-path confinement, same-user owner scope, and outside-scope skip-count evidence only; old Python cleaner disablement, cleanup handoff, storage/artifact handoff, broad /api cutover, Phase 5 decommission, and Python retirement remain unproven."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Generate executable Rust cleanup-retention safety-field evidence and refresh "
            "the cleanup-authority-current summary with partial readiness only."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path)
    parser.add_argument(
        "--current-summary-path",
        type=Path,
        default=DEFAULT_CURRENT_SUMMARY_PATH,
        help="Path to write cleanup-authority-current compatible summary.",
    )
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    log_path = artifact_dir / "commands.log"
    rust_summary = run_rust_evidence_binary(artifact_dir=artifact_dir, log_path=log_path)
    rust_summary_path = artifact_dir / "rust-cleanup-retention-safety-summary.json"
    write_json(rust_summary_path, rust_summary)

    current_summary_path = (
        args.current_summary_path
        if args.current_summary_path.is_absolute()
        else (REPO_ROOT / args.current_summary_path)
    ).resolve()
    summary = build_summary(
        rust_summary=rust_summary,
        rust_summary_path=rust_summary_path,
        current_summary_path=current_summary_path,
        artifact_dir=artifact_dir,
        log_path=log_path,
    )
    summary_path = artifact_dir / "summary.json"
    write_json(summary_path, summary)
    write_json(current_summary_path, summary["cleanup_authority_current_summary"])

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(f"\n[cleanup-retention-safety-field-evidence] wrote {display_path(summary_path)}")
    print(
        "[cleanup-retention-safety-field-evidence] refreshed "
        f"{display_path(current_summary_path)}"
    )
    return 0 if summary["stop_line"]["cleanup_retention_safety_field_evidence_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
