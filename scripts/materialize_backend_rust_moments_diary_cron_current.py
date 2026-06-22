#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = REPO_ROOT / ".omx/artifacts/moments-diary-cron-owner-current/summary.json"
MOMENTS_DIARY_CRON_AUDIT = (
    REPO_ROOT / "scripts/audit_backend_rust_moments_diary_cron_owner_truth.py"
)
RUNTIME_JOB_QUEUE_CURRENT = (
    REPO_ROOT / ".omx/artifacts/runtime-job-queue-handoff-current/summary.json"
)

REQUIRED_NON_CLAIMS = [
    "It does not prove moments cron runtime migration to Rust.",
    "It does not prove diary cron runtime migration to Rust.",
    "It does not prove scheduler owner transfer.",
    "It does not prove auto-post or auto-generation handoff.",
    "It does not prove moments/diary Python worker shutdown.",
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


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    return payload if isinstance(payload, dict) else None


def _load_audit_module():
    spec = importlib.util.spec_from_file_location(
        "audit_backend_rust_moments_diary_cron_owner_truth", MOMENTS_DIARY_CRON_AUDIT
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load {MOMENTS_DIARY_CRON_AUDIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _build_truth_summary() -> dict[str, Any]:
    audit = _load_audit_module()
    return audit.build_summary(
        moments_service=audit._read(audit.MOMENTS_SERVICE),
        diary_service=audit._read(audit.DIARY_SERVICE),
        backend_config=audit._read(audit.BACKEND_CONFIG),
        taskiq_scheduler=audit._read(audit.TASKIQ_SCHEDULER),
        diary_router=audit._read(audit.DIARY_ROUTER),
        diary_public_api_rs=audit._read(audit.DIARY_PUBLIC_API_RS),
        moments_router=audit._read(audit.MOMENTS_ROUTER),
        moments_public_api_rs=audit._read(audit.MOMENTS_PUBLIC_API_RS),
        moments_diary_cron_schedule_rs=audit._read(audit.MOMENTS_DIARY_CRON_SCHEDULE_RS),
        scheduler_domains_rs=audit._read(audit.SCHEDULER_DOMAINS_RS),
        candidate_write_rs=audit._read(audit.CANDIDATE_WRITE_RS),
        main_rs=audit._read(audit.MAIN_RS),
        scheduler_owner_flip_guard=audit._read(audit.SCHEDULER_OWNER_FLIP_GUARD),
        public_api_mod_rs=audit._read(audit.PUBLIC_API_MOD_RS),
        nginx_conf=audit._read(audit.NGINX_CONF),
        route_owner_manifest=audit._read(audit.ROUTE_OWNER_MANIFEST),
        phase3_execution_plan=audit._read(audit.PHASE3_EXECUTION_PLAN),
        backend_rust_readme=audit._read(audit.BACKEND_RUST_README),
        verification_evidence=audit._read(audit.VERIFICATION_EVIDENCE),
        public_route_family_fixture=audit._read(audit.PUBLIC_ROUTE_FAMILY_FIXTURE),
        moments_diary_cron_summary=None,
        dockerfile=audit._read(audit.DOCKERFILE),
        docker_compose=audit._read(audit.DOCKER_COMPOSE),
        docker_entrypoint=audit._read(audit.DOCKER_ENTRYPOINT),
        makefile=audit._read(audit.MAKEFILE),
        env_example=audit._read(audit.ENV_EXAMPLE),
        env_dev_example=audit._read(audit.ENV_DEV_EXAMPLE),
        ci_workflow=audit._read(audit.CI_WORKFLOW),
        release_workflow=audit._read(audit.RELEASE_WORKFLOW),
    )


def _ready_ref(ready: bool, evidence_ref: str, scope: str) -> dict[str, Any]:
    return {
        "ready": bool(ready),
        "evidence_ref": evidence_ref if ready else "",
        "evidence_scope": scope if ready else "",
    }


def _runtime_domain_ready(domains: dict[str, Any], domain: str) -> tuple[bool, str]:
    row = domains.get(domain)
    if not isinstance(row, dict):
        return False, ""
    ready = row.get("ready") is True and isinstance(row.get("evidence_ref"), str) and bool(
        row.get("evidence_ref")
    )
    return ready, row.get("evidence_ref", "") if ready else ""


def build_summary(
    *,
    truth_summary: dict[str, Any],
    runtime_job_queue_summary: dict[str, Any] | None = None,
    non_claims: list[str] | None = None,
) -> dict[str, Any]:
    stop_line = truth_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    truth_checks = truth_summary.get("checks")
    if not isinstance(truth_checks, dict):
        truth_checks = {}

    runtime_job_queue_summary = (
        runtime_job_queue_summary or _read_json_if_exists(RUNTIME_JOB_QUEUE_CURRENT)
    )
    if not isinstance(runtime_job_queue_summary, dict):
        runtime_job_queue_summary = {}
    runtime_domains = runtime_job_queue_summary.get("runtime_domains")
    if not isinstance(runtime_domains, dict):
        runtime_domains = {}
    runtime_checks = runtime_job_queue_summary.get("checks")
    if not isinstance(runtime_checks, dict):
        runtime_checks = {}

    truth_ready = stop_line.get("moments_diary_cron_owner_truth_ready") is True
    schedule_ready = stop_line.get("moments_diary_cron_schedule_ready") is True
    scheduler_guard_ready = stop_line.get("scheduler_owner_flip_guard_ready") is True
    route_family_ready = stop_line.get("public_route_family_contract_ready") is True
    backend_config_ready = stop_line.get("backend_config_ready") is True
    taskiq_scheduler_ready = stop_line.get("taskiq_scheduler_ready") is True
    moments_service_ready = stop_line.get("moments_service_ready") is True
    diary_service_ready = stop_line.get("diary_service_ready") is True
    preview_traceability_ready = (
        stop_line.get("moments_diary_cron_scheduler_preview_traceability_ready") is True
    )
    phase3_ready = stop_line.get("phase3_execution_plan_ready") is True
    readme_ready = stop_line.get("backend_rust_readme_ready") is True
    verification_ready = stop_line.get("verification_evidence_ready") is True

    moments_dispatch_ready, moments_dispatch_ref = _runtime_domain_ready(
        runtime_domains, "moments_publish_ai_reply"
    )
    diary_dispatch_ready, diary_dispatch_ref = _runtime_domain_ready(
        runtime_domains, "diary_generation"
    )

    python_cron_gates_ready = all(
        [
            truth_ready,
            backend_config_ready,
            taskiq_scheduler_ready,
            moments_service_ready,
            diary_service_ready,
        ]
    )
    python_worker_gates_ready = all(
        [truth_ready, backend_config_ready, moments_service_ready, diary_service_ready]
    )
    lease_dispatch_ready = all(
        [truth_ready, schedule_ready, preview_traceability_ready, scheduler_guard_ready]
    )
    dependency_ready = all(
        [
            truth_ready,
            schedule_ready,
            scheduler_guard_ready,
            route_family_ready,
            phase3_ready,
            readme_ready,
            verification_ready,
        ]
    )
    summary_non_claims = list(non_claims if non_claims is not None else REQUIRED_NON_CLAIMS)
    nonclaims_preserved = all(
        item in " ".join(summary_non_claims) for item in REQUIRED_NON_CLAIMS
    )
    current_ready = all(
        [
            moments_dispatch_ready,
            diary_dispatch_ready,
            python_cron_gates_ready,
            python_worker_gates_ready,
            lease_dispatch_ready,
            dependency_ready,
            nonclaims_preserved,
        ]
    )

    return {
        "summary_kind": "moments_diary_cron_owner_current",
        "checked_at": _now_utc(),
        "source_refs": {
            "moments_diary_cron_audit": _display(MOMENTS_DIARY_CRON_AUDIT),
            "runtime_job_queue_current": _display(RUNTIME_JOB_QUEUE_CURRENT),
        },
        "checks": {
            "moments_diary_cron_owner_truth_ready": truth_ready,
            "runtime_job_queue_contract_truth_ready": runtime_checks.get(
                "runtime_job_queue_contract_truth_ready"
            )
            is True,
            "moments_candidate_dispatch_current_ready": moments_dispatch_ready,
            "diary_candidate_dispatch_current_ready": diary_dispatch_ready,
            "python_cron_gates_current_ready": python_cron_gates_ready,
            "python_worker_gates_current_ready": python_worker_gates_ready,
            "scheduler_lease_dispatch_plan_current_ready": lease_dispatch_ready,
            "moments_diary_cron_dependency_chain_ready": dependency_ready,
            "moments_diary_cron_nonclaims_preserved": nonclaims_preserved,
            "moments_diary_cron_current_ready": current_ready,
        },
        "moments_candidate_dispatch": _ready_ref(
            moments_dispatch_ready,
            moments_dispatch_ref,
            "Rust moments-diary worker now surfaces moment_publish and moment_ai_reply closeout execution with success ack only after Rust closeout; Python worker shutdown and no-dual-consumer production proof remain blocked.",
        ),
        "diary_candidate_dispatch": _ready_ref(
            diary_dispatch_ready,
            diary_dispatch_ref,
            "Rust moments-diary worker now surfaces diary_generation closeout execution with success ack only after Rust closeout; Python worker shutdown and no-dual-consumer production proof remain blocked.",
        ),
        "python_cron_gates": _ready_ref(
            python_cron_gates_ready,
            "backend/app/config.py",
            "PYTHON_MOMENTS_CRON_ENABLED and PYTHON_DIARY_CRON_ENABLED remain explicit Python old-emitter stop-writing gates; they do not prove scheduler shutdown or ownership transfer.",
        ),
        "python_worker_gates": _ready_ref(
            python_worker_gates_ready,
            "backend/app/services/moments.py",
            "PYTHON_MOMENTS_WORKER_ENABLED and PYTHON_DIARY_WORKER_ENABLED remain explicit Python stop-consuming gates; they do not prove worker shutdown or ownership transfer.",
        ),
        "scheduler_lease_dispatch_plan": _ready_ref(
            lease_dispatch_ready,
            "rust/crates/api-shell/src/moments_diary_cron_schedule.rs",
            "Rust moments/diary lease-gated dispatch planning materializes schedule-key traceability and candidate dispatch inputs only; it does not prove scheduler owner transfer or Python retirement.",
        ),
        "stop_line": {
            "moments_diary_cron_owner_truth_ready": truth_ready,
            "moments_diary_cron_schedule_ready": schedule_ready,
            "scheduler_owner_flip_guard_ready": scheduler_guard_ready,
            "public_route_family_contract_ready": route_family_ready,
            "moments_diary_cron_current_ready": current_ready,
        },
        "non_claims": summary_non_claims,
        "moments_diary_cron_current_ready": current_ready,
        "current_binding_ready": current_ready,
        "truth_summary_checks": truth_checks,
        "runtime_job_queue_current": {
            "moments_publish_ai_reply_ready": moments_dispatch_ready,
            "diary_generation_ready": diary_dispatch_ready,
            "runtime_job_queue_contract_truth_ready": runtime_checks.get(
                "runtime_job_queue_contract_truth_ready"
            )
            is True,
            "moments_diary_worker_execution_foundation_ready": runtime_checks.get(
                "moments_diary_worker_execution_foundation_ready"
            )
            is True,
            "moments_diary_worker_closeout_readiness_bound": runtime_checks.get(
                "moments_diary_worker_closeout_readiness_bound"
            )
            is True,
        },
        "conclusion": (
            "Moments/diary cron current evidence binds candidate dispatch, Python cron/worker stop gates, and lease-gated scheduler dispatch planning into a source-bound packet. "
            "It keeps scheduler owner transfer, auto-post/auto-generation handoff, Python worker shutdown, Phase 5 decommission, and Python retirement as explicit non-claims."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Materialize moments/diary cron current evidence without claiming "
            "scheduler owner transfer or Python retirement."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output summary.json path. Defaults to .omx/artifacts/moments-diary-cron-owner-current/summary.json.",
    )
    args = parser.parse_args()

    summary = build_summary(truth_summary=_build_truth_summary())
    output = args.output if args.output.is_absolute() else REPO_ROOT / args.output
    _write_json(output, summary)
    print(f"[moments-diary-cron-owner-current] wrote {_display(output)}")
    print(
        json.dumps(
            {"checks": summary["checks"], "stop_line": summary["stop_line"]},
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0 if summary["current_binding_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
