#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKUP_JOB_STATUS_CLOSEOUT = (
    REPO_ROOT / "docs/backend-rust/backup-job-status-shadow-compare-closeout.md"
)
EXPORT_HISTORY_CLOSEOUT = (
    REPO_ROOT / "docs/backend-rust/export-history-shadow-compare-closeout.md"
)
BACKUP_LIST_CLOSEOUT = (
    REPO_ROOT / "docs/backend-rust/backup-list-shadow-compare-closeout.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"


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
        / f"backend-rust-backup-shadow-closeouts-{now_utc_compact()}"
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


def _normalize(text: str) -> str:
    return " ".join(text.split())


def _has_all(text: str, *needles: str) -> bool:
    return all(needle in text for needle in needles)


def _section(markdown: str, heading: str) -> str:
    lines = markdown.splitlines()
    start = lines.index(heading) + 1
    end = len(lines)
    for idx in range(start, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return "\n".join(lines[start:end])


def _audit_closeout(
    content: str,
    *,
    public_owner_phrase: str,
    runtime_owner_phrase: str,
) -> dict[str, bool]:
    normalized = _normalize(content)
    owner_boundary = _normalize(_section(content, "## Owner boundary remains unchanged"))
    next_work = _normalize(_section(content, "## Next meaningful work"))
    return {
        "closeout_status_is_frozen": _has_all(
            normalized,
            "Status: contract-hardening lane closed for now",
            "This closeout does **not** change runtime ownership, public behavior, or Rust cutover scope.",
        ),
        "owner_boundary_stays_internal_only": _has_all(
            owner_boundary,
            public_owner_phrase,
            runtime_owner_phrase,
            "Rust remains limited to internal control-plane lookup / parity / candidate-write shadow surfaces in this lane",
            "This lane is **not** public `/api/v1/data` owner transfer, runtime handoff, or storage/artifact handoff.",
        ),
        "next_work_moves_to_new_capability": _has_all(
            next_work,
            "new capability or ownership question",
            "another remaining Phase 4 domain outside this already-hardened contract lane",
            "broader cutover/readiness question rather than another micro-guard",
        ),
    }


def audit_backup_job_status_closeout(content: str) -> dict[str, bool]:
    return _audit_closeout(
        content,
        public_owner_phrase="Python remains the public route owner for backup/export/restore job status",
        runtime_owner_phrase="Python remains the runtime and storage/artifact owner for these domains in the current phase",
    )


def audit_export_history_closeout(content: str) -> dict[str, bool]:
    return _audit_closeout(
        content,
        public_owner_phrase="Python remains the public route owner for export-history reads",
        runtime_owner_phrase="Python remains the runtime and storage/artifact owner for export jobs in the current phase",
    )


def audit_backup_list_closeout(content: str) -> dict[str, bool]:
    return _audit_closeout(
        content,
        public_owner_phrase="Python remains the public route owner for backup-list reads",
        runtime_owner_phrase="Python remains the runtime and storage owner for backup-list reads in the current phase",
    )


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    documents = _normalize(_section(content, "## Documents"))
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_backup_shadow_closeouts": _has_all(
            documents,
            "backup-job-status-shadow-compare-closeout.md",
            "export-history-shadow-compare-closeout.md",
            "backup-list-shadow-compare-closeout.md",
        ),
        "indexes_backup_shadow_audit_guard": _has_all(
            execution_addendum,
            "`audit_backend_rust_backup_shadow_closeouts.py`",
            "`backup-job-status-shadow-compare-closeout.md`",
            "`export-history-shadow-compare-closeout.md`",
            "`backup-list-shadow-compare-closeout.md`",
            "Rust internal-control-plane-only stop lines",
        ),
        "keeps_backup_shadow_index_truthful": _has_all(
            normalized,
            "internal-control-plane only, not public `/api/v1/data` owner transfer",
            "backup public-read shadow closeouts stay frozen as Rust internal-control-plane-only stop lines rather than being re-narrated as public `/api/v1/data` owner transfer or storage/runtime handoff.",
            "**not** storage/artifact ownership handoff",
            "**not** backup/export/restore runtime ownership handoff",
            "**not** Python retirement",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    closeout_section = _section(content, "## Backup public-read shadow closeout verification")
    normalized = _normalize(closeout_section)
    return {
        "tracks_backup_shadow_audit_command": _has_all(
            normalized,
            "python3 scripts/audit_backend_rust_backup_shadow_closeouts.py --artifacts-dir .omx/artifacts/backup-shadow-closeouts-audit",
            "backup-job-status-shadow-compare-closeout.md",
            "export-history-shadow-compare-closeout.md",
            "backup-list-shadow-compare-closeout.md",
        ),
        "keeps_backup_shadow_stop_line_truthful": _has_all(
            closeout_section,
            "does **not** prove public `/api/v1/data` owner transfer",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove backup/export/restore runtime ownership handoff",
            "does **not** prove Python retirement",
        ),
    }


def build_summary(
    *,
    backup_job_status_closeout: str,
    export_history_closeout: str,
    backup_list_closeout: str,
    backend_rust_readme: str,
    verification_evidence: str,
) -> dict[str, Any]:
    job_status = audit_backup_job_status_closeout(backup_job_status_closeout)
    export_history = audit_export_history_closeout(export_history_closeout)
    backup_list = audit_backup_list_closeout(backup_list_closeout)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    stop_line = {
        "backup_job_status_closeout_ready": all(job_status.values()),
        "export_history_closeout_ready": all(export_history.values()),
        "backup_list_closeout_ready": all(backup_list.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["backup_shadow_closeouts_ready"] = all(stop_line.values())

    failing_checks = [
        name
        for name, ok in stop_line.items()
        if name != "backup_shadow_closeouts_ready" and not ok
    ]
    if stop_line["backup_shadow_closeouts_ready"]:
        conclusion = (
            "Backup public-read shadow closeouts are now explicit and executable "
            "across the closeout docs, README index, and verification map. The "
            "repo keeps these lanes frozen as Rust internal-control-plane-only "
            "stop lines, not public `/api/v1/data` owner transfer, storage/"
            "artifact ownership handoff, backup/export/restore runtime "
            "ownership handoff, or Python retirement."
        )
    else:
        conclusion = (
            "Backup public-read shadow closeouts still drift across repo-facing "
            "artifacts: " + ", ".join(failing_checks) + "."
        )

    return {
        "files": {
            "backup_job_status_closeout": display_path(BACKUP_JOB_STATUS_CLOSEOUT),
            "export_history_closeout": display_path(EXPORT_HISTORY_CLOSEOUT),
            "backup_list_closeout": display_path(BACKUP_LIST_CLOSEOUT),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
        },
        "checks": {
            "backup_job_status_closeout": job_status,
            "export_history_closeout": export_history,
            "backup_list_closeout": backup_list,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
        },
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether backup public-read shadow closeout stop-lines remain "
            "explicit and truthful across docs and verification indexes."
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
        backup_job_status_closeout=_read(BACKUP_JOB_STATUS_CLOSEOUT),
        export_history_closeout=_read(EXPORT_HISTORY_CLOSEOUT),
        backup_list_closeout=_read(BACKUP_LIST_CLOSEOUT),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2) + "\n")

    print(f"[backup-shadow-closeouts] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["backup_shadow_closeouts_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
