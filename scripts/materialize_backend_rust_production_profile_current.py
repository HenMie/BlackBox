#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/rust-only-production-profile-current/summary.json"

SCAN_PATHS = (
    "Dockerfile",
    "docker-compose.yml",
    "docker-entrypoint.sh",
    "docker-entrypoint-rust.sh",
    "docker-entrypoint-web.sh",
    "nginx.conf",
    "Makefile",
    ".env.example",
    ".env.dev.example",
    ".github/workflows/ci.yml",
    ".github/workflows/release.yml",
)


@dataclass(frozen=True)
class Pattern:
    category: str
    regex: re.Pattern[str]
    description: str
    blocks_production_retirement: bool = True


PATTERNS = (
    Pattern(
        "python_fastapi_runtime",
        re.compile(r"\buvicorn\s+app\.main:app\b"),
        "Python FastAPI/uvicorn runtime command remains present.",
    ),
    Pattern(
        "python_taskiq_worker_runtime",
        re.compile(r"\btaskiq\s+worker\b"),
        "Python TaskIQ worker runtime command remains present.",
    ),
    Pattern(
        "python_taskiq_scheduler_runtime",
        re.compile(r"\btaskiq\s+scheduler\b"),
        "Python TaskIQ scheduler runtime command remains present.",
    ),
    Pattern(
        "python_migration_runtime",
        re.compile(r"\balembic\s+upgrade\b|\bpython(?:3)?\s+-m\s+alembic\b"),
        "Python Alembic migration command remains present.",
    ),
    Pattern(
        "python_dependency_install",
        re.compile(r"requirements\.txt|\bpip\s+install\b.*\s-r\b"),
        "Python requirements/pip dependency installation remains present.",
    ),
    Pattern(
        "backend_app_runtime_reference",
        re.compile(r"backend/app|/app/backend|PYTHONPATH=/app/backend|COPY\s+backend/"),
        "backend/app runtime or copied Python backend tree remains present.",
    ),
    Pattern(
        "python_runtime_base_or_command",
        re.compile(r"FROM\s+python:|\bpython(?:3)?\b"),
        "Python runtime image or Python command remains present.",
    ),
    Pattern(
        "python_venv_or_local_dependency",
        re.compile(r"backend/\.venv|\.venv/|python\s+-m\s+venv"),
        "Local/dev Python virtualenv wiring remains present.",
        blocks_production_retirement=False,
    ),
    Pattern(
        "python_rollback_profile_marker",
        re.compile(r"python-rollback|PYTHON_ROLLBACK_"),
        "Explicit Python rollback profile marker remains present.",
        blocks_production_retirement=False,
    ),
    Pattern(
        "rust_runtime_unit_marker",
        re.compile(r"blackbox-rust-|BLACKBOX_RUNTIME_ROLE=rust-|BLACKBOX_RUST_ROLE|rust-[a-z0-9-]+-runtime"),
        "Rust runtime unit marker is present.",
        blocks_production_retirement=False,
    ),
)

PRODUCTION_CONFIG_PATHS = {
    "Dockerfile",
    "docker-compose.yml",
    "docker-entrypoint.sh",
    "nginx.conf",
    ".env.example",
    ".env.dev.example",
}

BLOCKING_CATEGORIES = {
    pattern.category
    for pattern in PATTERNS
    if pattern.blocks_production_retirement
}

REQUIRED_NON_CLAIMS = [
    "It does not prove Phase 5 decommission.",
    "It does not prove completed Python retirement.",
    "It does not authorize deleting historical Python docs or tests.",
    "It does not authorize removing offline migration history.",
    "It does not treat rollback-profile Python references as production-ready retirement evidence.",
]

RUST_RUNTIME_TARGETS = (
    "rust-api-runtime",
    "rust-memory-writeback-worker-runtime",
    "rust-memory-rebuild-worker-runtime",
    "rust-export-worker-runtime",
    "rust-backup-worker-runtime",
    "rust-backup-cron-scheduler-once-runtime",
    "rust-backup-cron-scheduler-runtime",
    "rust-moments-diary-cron-scheduler-preview-runtime",
    "rust-moments-diary-cron-scheduler-enqueue-once-runtime",
    "rust-moments-diary-cron-scheduler-duplicate-probe-runtime",
    "rust-moments-diary-cron-scheduler-runtime",
    "rust-moments-diary-worker-claim-once-runtime",
    "rust-moments-diary-worker-dispose-once-runtime",
    "rust-moments-diary-worker-runtime",
    "rust-restore-worker-runtime",
    "rust-maintenance-worker-runtime",
)

WEB_RUNTIME_TARGETS = (
    "frontend-runtime",
    "gateway-runtime",
)


def _now_utc() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path.resolve())


def _source_scope(path: Path) -> str:
    rel = _display(path)
    if rel in PRODUCTION_CONFIG_PATHS:
        return "production_config"
    if rel.startswith(".github/"):
        return "ci"
    if rel == "Makefile":
        return "dev_orchestration"
    return "supporting_config"


def _is_blocking(
    pattern: Pattern, *, path: Path, line_text: str, rollback_context: bool = False
) -> bool:
    scope = _source_scope(path)
    if not pattern.blocks_production_retirement:
        return False
    if scope not in {"production_config", "supporting_config"}:
        return False
    if rollback_context:
        return False
    if pattern.category == "backend_app_runtime_reference":
        # Shared storage is intentionally mounted at the historical path until
        # storage/artifact handoff is approved; the path string alone is not a
        # Python runtime owner. Likewise, compile-time Rust include_str JSON
        # resources do not put backend/app into a shipped Rust runtime image.
        if "/app/backend/storage" in line_text or "STORAGE_PATH" in line_text:
            return False
        if _display(path) == "Dockerfile" and (
            "backend/app/services/" in line_text
            or "RUN mkdir -p /app/backend/app/services" in line_text
        ):
            return False
    # Python rollback env flags and profile markers are evidence of rollback support,
    # not proof that the default production profile is Python-free.
    if "PYTHON_ROLLBACK_" in line_text or "python-rollback" in line_text:
        return False
    return True


def _compose_python_rollback_line_numbers(text: str) -> set[int]:
    rollback_lines: set[int] = set()
    current_start: int | None = None
    current_has_rollback_profile = False

    def finish(end_exclusive: int) -> None:
        if current_start is not None and current_has_rollback_profile:
            rollback_lines.update(range(current_start, end_exclusive))

    for line_number, line in enumerate(text.splitlines(), 1):
        if re.match(r"^  [A-Za-z0-9_-]+:\s*$", line):
            finish(line_number)
            current_start = line_number
            current_has_rollback_profile = False
        elif current_start is not None and "profiles:" in line and "python-rollback" in line:
            current_has_rollback_profile = True

    finish(len(text.splitlines()) + 1)
    return rollback_lines


def _dockerfile_python_rollback_line_numbers(text: str) -> set[int]:
    rollback_lines: set[int] = set()
    current_start: int | None = None
    current_has_rollback_profile = False

    def finish(end_exclusive: int) -> None:
        if current_start is not None and current_has_rollback_profile:
            rollback_lines.update(range(current_start, end_exclusive))

    lines = text.splitlines()
    for line_number, line in enumerate(lines, 1):
        if re.match(r"^FROM\s+\S+\s+AS\s+\S+\s*$", line):
            finish(line_number)
            current_start = line_number
            current_has_rollback_profile = False
        elif (
            current_start is not None
            and 'io.blackbox.runtime-profile="python-rollback"' in line
        ):
            current_has_rollback_profile = True

    finish(len(lines) + 1)
    return rollback_lines


def _entrypoint_python_rollback_line_numbers(text: str) -> set[int]:
    if "PYTHON_ROLLBACK_ENTRYPOINT" not in text:
        return set()
    return set(range(1, len(text.splitlines()) + 1))


def scan_paths(
    paths: Iterable[Path],
    *,
    default_compose_python_api_split_ready: bool = False,
) -> list[dict[str, Any]]:
    matches: list[dict[str, Any]] = []
    for path in paths:
        if not path.exists() or not path.is_file():
            continue
        text = path.read_text(errors="ignore")
        rel = _display(path)
        rollback_lines: set[int]
        if rel == "docker-compose.yml":
            rollback_lines = _compose_python_rollback_line_numbers(text)
        elif default_compose_python_api_split_ready and rel == "Dockerfile":
            rollback_lines = _dockerfile_python_rollback_line_numbers(text)
        elif default_compose_python_api_split_ready and rel == "docker-entrypoint.sh":
            rollback_lines = _entrypoint_python_rollback_line_numbers(text)
        else:
            rollback_lines = set()
        for line_number, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if not stripped:
                continue
            for pattern in PATTERNS:
                if not pattern.regex.search(stripped):
                    continue
                matches.append(
                    {
                        "path": _display(path),
                        "line": line_number,
                        "category": pattern.category,
                        "scope": _source_scope(path),
                        "blocking": _is_blocking(
                            pattern,
                            path=path,
                            line_text=stripped,
                            rollback_context=line_number in rollback_lines,
                        ),
                        "rollback_context": line_number in rollback_lines,
                        "description": pattern.description,
                        "text": stripped,
                    }
                )
    return matches


def _domain(ready: bool, evidence_ref: str, blocker_ref: str) -> dict[str, Any]:
    return {
        "ready": ready,
        "evidence_ref": evidence_ref if evidence_ref else "",
        "blocker_ref": "" if ready else blocker_ref,
    }


def _rust_runtime_image_split_checks(
    *,
    dockerfile: str,
    docker_compose: str,
    rust_entrypoint: str,
) -> dict[str, Any]:
    runtime_target_checks = {
        target: f"FROM rust-runtime-base AS {target}" in dockerfile
        for target in RUST_RUNTIME_TARGETS
    }
    rust_healthcheck_python_refs = [
        line.strip()
        for line in docker_compose.splitlines()
        if "python -c" in line
        and ("BLACKBOX_RUST_ROLE" in line or "${RUST_API_PORT" in line)
    ]
    rust_entrypoint_python_refs = [
        line.strip()
        for line in rust_entrypoint.splitlines()
        if re.search(r"\b(?:python|uvicorn|taskiq|alembic)\b", line)
    ]
    rust_runtime_base_present = (
        "AS rust-runtime-base" in dockerfile
        and "COPY docker-entrypoint-rust.sh" in dockerfile
        and "CMD [\"./docker-entrypoint-rust.sh\"]" in dockerfile
    )
    rust_runtime_base_uses_python_image = bool(
        re.search(r"FROM\s+python:[^\n]+AS\s+rust-runtime-base", dockerfile)
    )
    ready = (
        rust_runtime_base_present
        and not rust_runtime_base_uses_python_image
        and all(runtime_target_checks.values())
        and not rust_healthcheck_python_refs
        and not rust_entrypoint_python_refs
    )
    return {
        "ready": ready,
        "rust_runtime_base_present": rust_runtime_base_present,
        "rust_runtime_base_uses_python_image": rust_runtime_base_uses_python_image,
        "rust_runtime_targets_use_rust_runtime_base": all(runtime_target_checks.values()),
        "runtime_target_checks": runtime_target_checks,
        "rust_healthcheck_python_refs": rust_healthcheck_python_refs,
        "rust_entrypoint_python_refs": rust_entrypoint_python_refs,
        "evidence_refs": [
            "Dockerfile",
            "docker-compose.yml",
            "docker-entrypoint-rust.sh",
        ],
    }


def _web_runtime_image_split_checks(
    *,
    dockerfile: str,
    web_entrypoint: str,
    docker_compose: str,
) -> dict[str, Any]:
    runtime_target_checks = {
        target: f"FROM web-runtime-base AS {target}" in dockerfile
        for target in WEB_RUNTIME_TARGETS
    }
    web_runtime_base_present = (
        "AS web-runtime-base" in dockerfile
        and "COPY docker-entrypoint-web.sh" in dockerfile
        and "CMD [\"./docker-entrypoint-web.sh\"]" in dockerfile
    )
    web_runtime_base_uses_python_image = bool(
        re.search(r"FROM\s+python:[^\n]+AS\s+web-runtime-base", dockerfile)
    )
    web_entrypoint_python_refs = [
        line.strip()
        for line in web_entrypoint.splitlines()
        if re.search(r"\b(?:python|uvicorn|taskiq|alembic)\b", line)
    ]
    web_healthcheck_python_refs = [
        line.strip()
        for line in docker_compose.splitlines()
        if "python -c" in line and "blackbox-gateway" not in line
    ]
    ready = (
        web_runtime_base_present
        and not web_runtime_base_uses_python_image
        and all(runtime_target_checks.values())
        and not web_entrypoint_python_refs
    )
    return {
        "ready": ready,
        "web_runtime_base_present": web_runtime_base_present,
        "web_runtime_base_uses_python_image": web_runtime_base_uses_python_image,
        "web_runtime_targets_use_web_runtime_base": all(runtime_target_checks.values()),
        "runtime_target_checks": runtime_target_checks,
        "web_entrypoint_python_refs": web_entrypoint_python_refs,
        "web_healthcheck_python_refs": web_healthcheck_python_refs,
        "evidence_refs": [
            "Dockerfile",
            "docker-compose.yml",
            "docker-entrypoint-web.sh",
        ],
    }


def _default_compose_python_api_split_checks(docker_compose: str) -> dict[str, Any]:
    rollback_lines = _compose_python_rollback_line_numbers(docker_compose)
    lines = docker_compose.splitlines()
    default_python_api_refs = []
    gateway_or_frontend_python_api_depends = []
    for line_number, line in enumerate(lines, 1):
        stripped = line.strip()
        if line_number in rollback_lines:
            continue
        if re.search(r"\bblackbox-api:\s*$", stripped):
            default_python_api_refs.append(f"{line_number}: {stripped}")
        if stripped == "blackbox-api:":
            gateway_or_frontend_python_api_depends.append(f"{line_number}: {stripped}")

    return {
        "ready": not default_python_api_refs and not gateway_or_frontend_python_api_depends,
        "python_api_profiled_as_rollback": any(
            line.strip() == "profiles: [\"python-rollback\"]"
            for line in lines[:120]
        ),
        "default_python_api_refs": default_python_api_refs,
        "gateway_or_frontend_python_api_depends": gateway_or_frontend_python_api_depends,
        "evidence_refs": ["docker-compose.yml"],
    }


def build_summary(
    *,
    matches: list[dict[str, Any]],
    source_refs: dict[str, Any],
    output_ref: str,
    rust_runtime_image_split: dict[str, Any] | None = None,
    web_runtime_image_split: dict[str, Any] | None = None,
    default_compose_python_api_split: dict[str, Any] | None = None,
) -> dict[str, Any]:
    blocking_matches = [match for match in matches if match.get("blocking") is True]
    rollback_context_matches = [
        match for match in matches if match.get("rollback_context") is True
    ]
    rollback_context_blocking_matches = [
        match for match in rollback_context_matches if match.get("blocking") is True
    ]
    blocking_categories = {str(match.get("category")) for match in blocking_matches}
    all_categories = {str(match.get("category")) for match in matches}
    category_counts = {
        category: sum(1 for match in matches if match.get("category") == category)
        for category in sorted(all_categories)
    }
    blocking_category_counts = {
        category: sum(1 for match in blocking_matches if match.get("category") == category)
        for category in sorted(blocking_categories)
    }
    rust_runtime_units_present = "rust_runtime_unit_marker" in all_categories
    no_blocking_refs = not blocking_matches
    production_path_grep_ready = no_blocking_refs
    rust_only_production_profile_ready = no_blocking_refs and rust_runtime_units_present
    no_python_production_runtime_refs = no_blocking_refs
    evidence_ref = output_ref
    blockers = {
        "rust_only_production_profile_ready": (
            "Production profile is not Rust-only while production deployment/config "
            "entrypoints still contain Python FastAPI/TaskIQ/scheduler/migration/backend runtime references."
        ),
        "no_python_production_runtime_refs": (
            "Production-path grep is not clean; Python runtime references remain in production deployment/config entrypoints."
        ),
        "production_path_grep": (
            "Production-path grep is not clean; see blocking_matches for exact Python runtime references."
        ),
    }
    retirement_domains = {
        "rust_only_production_profile_ready": _domain(
            rust_only_production_profile_ready,
            evidence_ref,
            blockers["rust_only_production_profile_ready"],
        ),
        "no_python_production_runtime_refs": _domain(
            no_python_production_runtime_refs,
            evidence_ref,
            blockers["no_python_production_runtime_refs"],
        ),
    }
    production_path_grep = _domain(
        production_path_grep_ready,
        evidence_ref,
        blockers["production_path_grep"],
    )

    checks = {
        "scan_completed": True,
        "rust_runtime_units_present": rust_runtime_units_present,
        "rust_runtime_image_split_ready": (
            rust_runtime_image_split or {}
        ).get("ready")
        is True,
        "web_runtime_image_split_ready": (web_runtime_image_split or {}).get("ready")
        is True,
        "default_compose_python_api_split_ready": (
            default_compose_python_api_split or {}
        ).get("ready")
        is True,
        "python_fastapi_runtime_refs_absent": "python_fastapi_runtime" not in blocking_categories,
        "python_taskiq_worker_refs_absent": "python_taskiq_worker_runtime" not in blocking_categories,
        "python_taskiq_scheduler_refs_absent": "python_taskiq_scheduler_runtime" not in blocking_categories,
        "python_migration_refs_absent": "python_migration_runtime" not in blocking_categories,
        "python_dependency_refs_absent": "python_dependency_install" not in blocking_categories,
        "backend_app_runtime_refs_absent": "backend_app_runtime_reference" not in blocking_categories,
        "python_runtime_base_or_command_refs_absent": "python_runtime_base_or_command" not in blocking_categories,
        "no_blocking_python_production_refs": no_blocking_refs,
        "rust_only_production_profile_ready": rust_only_production_profile_ready,
        "no_python_production_runtime_refs": no_python_production_runtime_refs,
        "production_path_grep_ready": production_path_grep_ready,
        "python_rollback_context_preserved": bool(rollback_context_matches)
        and not rollback_context_blocking_matches,
        "python_retirement_nonclaims_preserved": True,
    }
    rollback_context = {
        "ready": checks["python_rollback_context_preserved"],
        "classified_match_count": len(rollback_context_matches),
        "blocking_rollback_match_count": len(rollback_context_blocking_matches),
        "evidence_refs": [
            "Dockerfile",
            "docker-entrypoint.sh",
            "docker-compose.yml",
        ],
        "guard": (
            "Dockerfile/docker-entrypoint Python refs are nonblocking only when "
            "docker-compose.yml keeps blackbox-api/worker/scheduler behind the "
            "python-rollback profile and the files carry explicit rollback markers."
        ),
    }
    conclusion = (
        "Rust-only production profile evidence is clean for default production "
        "deployment/config entrypoints. Python rollback/profile and migration-history "
        "contexts remain present but are classified as rollback-only; this does not "
        "prove Phase 5 decommission or completed Python retirement."
        if no_blocking_refs
        else (
            "Rust-only production profile evidence is source-bound. "
            "The artifact is a blocker/current-truth packet while blocking_matches is non-empty; "
            "it does not prove Phase 5 decommission or completed Python retirement."
        )
    )
    return {
        "summary_kind": "rust_only_production_profile_current",
        "checked_at": _now_utc(),
        "source_refs": source_refs,
        "checks": checks,
        "retirement_domains": retirement_domains,
        "production_path_grep": production_path_grep,
        "rust_runtime_image_split": rust_runtime_image_split or {},
        "web_runtime_image_split": web_runtime_image_split or {},
        "default_compose_python_api_split": default_compose_python_api_split or {},
        "python_rollback_context": rollback_context,
        "category_counts": category_counts,
        "blocking_category_counts": blocking_category_counts,
        "blocking_matches": blocking_matches,
        "matches": matches,
        "stop_line": {
            "rust_only_production_profile_ready": rust_only_production_profile_ready,
            "no_python_production_runtime_refs": no_python_production_runtime_refs,
            "production_path_grep_ready": production_path_grep_ready,
            "python_retirement_ready": False,
        },
        "non_claims": list(REQUIRED_NON_CLAIMS),
        "current_binding_ready": True,
        "rust_only_production_profile_current_ready": rust_only_production_profile_ready,
        "conclusion": conclusion,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize current Rust-only production-profile/Python runtime reference "
            "evidence for Python retirement without claiming retirement."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/rust-only-production-profile-current/summary.json.",
    )
    args = parser.parse_args()

    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    paths = [REPO_ROOT / rel for rel in SCAN_PATHS]
    source_refs = {"scan_scope": [rel for rel in SCAN_PATHS]}
    rust_runtime_image_split = _rust_runtime_image_split_checks(
        dockerfile=(REPO_ROOT / "Dockerfile").read_text(errors="ignore"),
        docker_compose=(REPO_ROOT / "docker-compose.yml").read_text(errors="ignore"),
        rust_entrypoint=(REPO_ROOT / "docker-entrypoint-rust.sh").read_text(errors="ignore")
        if (REPO_ROOT / "docker-entrypoint-rust.sh").exists()
        else "",
    )
    web_runtime_image_split = _web_runtime_image_split_checks(
        dockerfile=(REPO_ROOT / "Dockerfile").read_text(errors="ignore"),
        docker_compose=(REPO_ROOT / "docker-compose.yml").read_text(errors="ignore"),
        web_entrypoint=(REPO_ROOT / "docker-entrypoint-web.sh").read_text(errors="ignore")
        if (REPO_ROOT / "docker-entrypoint-web.sh").exists()
        else "",
    )
    default_compose_python_api_split = _default_compose_python_api_split_checks(
        (REPO_ROOT / "docker-compose.yml").read_text(errors="ignore")
    )
    summary = build_summary(
        matches=scan_paths(
            paths,
            default_compose_python_api_split_ready=(
                default_compose_python_api_split.get("ready") is True
            ),
        ),
        source_refs=source_refs,
        output_ref=_display(output),
        rust_runtime_image_split=rust_runtime_image_split,
        web_runtime_image_split=web_runtime_image_split,
        default_compose_python_api_split=default_compose_python_api_split,
    )
    _write_json(output, summary)
    print(f"[rust-only-production-profile-current] wrote {_display(output)}")
    print(json.dumps({"checks": summary["checks"], "blocking_count": len(summary["blocking_matches"])}, indent=2, ensure_ascii=False))
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
