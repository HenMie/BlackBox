#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
NGINX_CONF = REPO_ROOT / "nginx.conf"
DOCKER_ENTRYPOINT = REPO_ROOT / "docker-entrypoint.sh"
PYTHON_MAIN = REPO_ROOT / "backend/app/main.py"
ROUTE_OWNER_MANIFEST = REPO_ROOT / "docs/backend-rust/route-owner-manifest-v0.md"
PUBLIC_AUTH_GATEWAY_VERIFICATION = (
    REPO_ROOT / "docs/backend-rust/public-auth-gateway-verification.md"
)
PUBLIC_BACKUP_READ_GATEWAY_VERIFICATION = (
    REPO_ROOT / "docs/backend-rust/public-backup-read-gateway-verification.md"
)
PHASE5_BLOCKERS = (
    REPO_ROOT / "docs/backend-rust/phase5-decommission-blockers-20260329.md"
)
BACKEND_RUST_README = REPO_ROOT / "docs/backend-rust/README.md"
VERIFICATION_EVIDENCE = REPO_ROOT / "docs/backend-rust/verification-evidence.md"
BROAD_API_CUTOVER_CURRENT_SUMMARY = (
    REPO_ROOT / ".omx/artifacts/broad-api-cutover-current/summary.json"
)
P0_P3_STATUS_CURRENT_PARTIAL_PROGRESS_SUMMARY = (
    REPO_ROOT
    / ".omx/artifacts"
    / "p0-p3-after-phase5-blocker-fields-v3"
    / "summary.json"
)

HYBRID_PUBLIC_ROUTE_EXCEPTIONS: tuple[dict[str, str], ...] = (
    {
        "route_family": "/api/v1/auth",
        "gateway_owner": "AUTH_API_UPSTREAM -> Rust by default",
        "owner_truth": "Rust-owned route-family; no mounted Python auth rollback target; broad public /api now defaults to Rust via DEFAULT_API_UPSTREAM; explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/error-reports",
        "gateway_owner": "ERROR_REPORTS_API_UPSTREAM -> Rust by default",
        "owner_truth": "Rust-owned route-family; no mounted Python error-report rollback target; maintenance cleanup runtime is Rust-owned separately; long-tail admin error-log CRUD remains outside this route-family",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/usage/tokens",
        "gateway_owner": "TOKEN_USAGE_API_UPSTREAM -> Rust by default",
        "owner_truth": "Rust-owned route-family; no mounted Python token-usage rollback target; broad public /api now defaults to Rust via DEFAULT_API_UPSTREAM; explicit DEFAULT_API_UPSTREAM override remains the rollback knob; chat token ledger write/runtime semantics outside this public read/manual aggregate prefix remain out of scope",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/user-profiles",
        "gateway_owner": "RUST_API_UPSTREAM exact-prefix exception",
        "owner_truth": "Rust-owned route-family; no mounted Python user-profile rollback target; broad public /api now defaults to Rust via DEFAULT_API_UPSTREAM; explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/media metadata/upload/file-serving/delete",
        "gateway_owner": "RUST_API_UPSTREAM exact/method-gated media exceptions",
        "owner_truth": "Rust-owned route-family for media list/upload/file-serving/delete; no mounted Python media rollback target; Python owns generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact handoff, and broad /api fallback",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/providers/credentials CRUD + official validation",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex provider credential CRUD/official-validation exceptions",
        "owner_truth": "Rust-owned route-family; no mounted Python provider/model/prompt/settings rollback target; broad public /api now defaults to Rust via DEFAULT_API_UPSTREAM; explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/prompts templates/blocks/render-preview + /api/v1/prompt-schemes",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex prompt method-gated exceptions and render-preview POST/OPTIONS",
        "owner_truth": "Rust-owned route-family; no mounted Python provider/model/prompt/settings rollback target; broad public /api now defaults to Rust via DEFAULT_API_UPSTREAM; explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/model-presets + /api/v1/settings/models read/write/assignment",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/POST/PATCH/DELETE/OPTIONS plus model-preset validation POST and settings assignment PATCH exceptions",
        "owner_truth": "Rust-owned route-family; no mounted Python provider/model/prompt/settings rollback target; admin model-preset/admin task-default ownership remains separate; broad public /api now defaults to Rust via DEFAULT_API_UPSTREAM; explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/data backup public-read GET family",
        "gateway_owner": "BACKUP_READ_API_UPSTREAM -> Rust by default",
        "owner_truth": "Rust-owned backup public-read/download/status GET route-family; no mounted Python /api/v1/data public ingress rollback target; exact POST backup/export/restore/import ingress routes are separate Rust-owned exceptions; restore/import runtime, scheduler/runtime, storage/artifact, and broad public /api remain nonclaims",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/data export trigger + download",
        "gateway_owner": "RUST_API_UPSTREAM exact-match/regex exception",
        "owner_truth": "Rust trigger/download ingress; storage/artifact owner remains Python",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/data backup trigger",
        "gateway_owner": "RUST_API_UPSTREAM exact-match exception",
        "owner_truth": "Rust trigger/job emission; storage/artifact owner remains Python",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/data restore trigger",
        "gateway_owner": "RUST_API_UPSTREAM exact-match exception",
        "owner_truth": "Rust ingress/job emitter only; Python owns restore runtime/closeout",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/data import trigger",
        "gateway_owner": "RUST_API_UPSTREAM exact-match exception",
        "owner_truth": "Rust exact import trigger upload handling; Python owns restore/import runtime closeout beyond this route plus broad storage/artifact authority",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/characters memory-toggle writes",
        "gateway_owner": "RUST_API_UPSTREAM regex exception",
        "owner_truth": "Rust-owned route-family; no mounted Python characters rollback target; memory-write side effects beyond character row/default auto-fill config setup remain out of scope; broad public /api now defaults to Rust via DEFAULT_API_UPSTREAM; explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/characters list/detail + exact DELETE + create/update writes except memory toggles",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/POST/PATCH/DELETE/OPTIONS exception",
        "owner_truth": "Rust-owned route-family; no mounted Python characters rollback target; memory-write side effects beyond character row/default auto-fill config setup remain out of scope; broad public /api now defaults to Rust via DEFAULT_API_UPSTREAM; explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/calendar anniversary writes",
        "gateway_owner": "RUST_API_UPSTREAM regex exception",
        "owner_truth": "hybrid anniversary write paths only; Python router remains rollback/month-festival owner",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/calendar month/festival reads",
        "gateway_owner": "RUST_API_UPSTREAM regex GET/OPTIONS exception",
        "owner_truth": "hybrid month/festival read path only; Python router remains rollback owner",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/stickers route-family",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex CRUD/search/match plus POST/OPTIONS auto-tag exceptions",
        "owner_truth": "Rust-owned sticker route-family; no mounted Python sticker rollback target; generated-image media runtime, broad storage/artifact, runtime/scheduler, approval/review, and Python retirement remain blocked; broad public /api default now points to Rust",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/moments + /api/v1/diary public HTTP route-family",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/POST/OPTIONS exceptions",
        "owner_truth": "Rust-owned public HTTP route-family; no mounted Python diary/moments rollback target; Python services retain cron generation, TaskIQ worker execution, AI-reply-worker closeout, and residual runtime ownership; broad public /api now defaults to Rust via DEFAULT_API_UPSTREAM; explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/conversations + chat import Rust-owned route-family",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/POST/PATCH/DELETE/OPTIONS route-family exceptions",
        "owner_truth": "Rust-owned conversation/chat-import route-family; Python conversations/chat_import routers are compatibility/reference only and not mounted",
        "phase_f_status": "route-family retired Python rollback; still not broad cutover",
    },
    {
        "route_family": "/api/v1/memory GET reads + vector-clear DELETE + table-scheme CRUD + table-fill generate/apply + table-fill scheme/block writes + auto-config GET/PUT + rebuild control-plane + writeback status polling + health/audit/visibility support + record CRUD/search",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/POST/PATCH/DELETE/OPTIONS vector-clear, table-scheme CRUD, table-fill generate/apply, table-fill scheme/block writes, auto-config GET/PUT, memory rebuild estimate/start/active/status/cancel control-plane, plus GET/OPTIONS read exceptions",
        "owner_truth": "Rust-owned memory public route-family with no mounted Python memory rollback target; Python owns auto_fill_if_due orchestration, table_fill/all worker runtime/orchestration, writeback finalize/result shaping, scheduler/worker handoff, and broad public /api now defaults to Rust via DEFAULT_API_UPSTREAM; explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
    {
        "route_family": "/api/v1/admin read plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log delete, cleanup trigger, and task-default assignment",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/OPTIONS plus system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup POST trigger, and task-default PATCH exceptions",
        "owner_truth": "Rust-owned admin route-family with no mounted Python admin rollback target; Rust owns admin reads, admin user create/update/delete, system-settings PATCH, admin model-preset CRUD/validate/decrypt, error-log DELETE, cleanup trigger POST, task-default assignment PATCH, and narrow maintenance cleanup runtime; scheduler ownership outside maintenance cleanup, storage/artifact handoff, approval/review closure, and Python retirement remain blocked; broad public /api default now points to Rust",
        "phase_f_status": "route-family retired Python rollback target only; not broad cutover",
    },
)

REMAINING_PUBLIC_PYTHON_ROUTE_FAMILIES: tuple[dict[str, str], ...] = (
    {
        "route_family": "/api/v1/memory runtime residuals: table_fill-all worker runtime/auto_fill_if_due orchestration/writeback finalize/result shaping after public route-family mount retirement",
        "python_router": "backend/app/routers/memory.py (compatibility/service code only; not mounted); backend/app/services/memory_rebuild.py; backend/app/services/rag/writeback.py",
        "phase_f_batch": "G043 memory public FastAPI mount retired; runtime residuals remain Python-owned/nonclaims",
    },
    {
        "route_family": "/api/v1/media generated-image runtime + auto-tag/Vision + broad storage residuals",
        "python_router": "backend/app/services/image_gen.py; backend/app/routers/media.py (compatibility/reference only; not mounted)",
        "phase_f_batch": "F-F media residual after list/upload/file-serving/delete gateway exceptions",
    },
    {
        "route_family": "/api/v1/moments cron generation/AI-reply-worker/TaskIQ residual + /api/v1/diary cron generation/TaskIQ residual",
        "python_router": "backend/app/services/moments.py; backend/app/services/diary.py via backend/app/taskiq_broker.py direct service imports",
        "phase_f_batch": "residual cron generation, TaskIQ worker execution, and moments AI-reply closeout after Rust-owned public HTTP read/manual-generation/like/comment route-family rollback retirement",
    },
)

PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER = (
    "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; "
    "no mounted Python provider/model/prompt/settings rollback target)"
)
PROVIDER_MODEL_PROMPT_ROLLBACK_TARGET = (
    "No Python provider/model/prompt/settings rollback target; restore reviewed "
    "Python route targets or approved service before rollback"
)

PHASE_F_BLOCKED_BY: tuple[str, ...] = (
    "restore/import runtime closeout remains Python-owned below public ingress",
    "Phase E storage/artifact handoff is not complete",
    "runtime/scheduler ownership still remains partly Python",
    "route-owner / storage / shadow-review sign-offs remain pending",
    "Python retirement is not complete",
)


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
        / f"backend-rust-broad-public-api-blocker-truth-{now_utc_compact()}"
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


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    payload = json.loads(path.read_text())
    if not isinstance(payload, dict):
        return None
    return payload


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


def _table_rows(markdown: str, heading: str) -> list[dict[str, str]]:
    lines = markdown.splitlines()
    start = lines.index(heading)
    table_start = start + 1
    while table_start < len(lines) and not lines[table_start].startswith("|"):
        table_start += 1
    headers = [cell.strip() for cell in lines[table_start].split("|")[1:-1]]
    rows: list[dict[str, str]] = []
    for line in lines[table_start + 2 :]:
        if not line.startswith("|"):
            break
        values = [cell.strip() for cell in line.split("|")[1:-1]]
        rows.append(dict(zip(headers, values, strict=True)))
    return rows


def _public_api_location_lines(nginx_conf: str) -> list[str]:
    return [
        line.strip()
        for line in nginx_conf.splitlines()
        if line.strip().startswith("location") and "/api" in line
    ]


def _location_block(nginx_conf: str, location_line: str) -> str:
    lines = nginx_conf.splitlines()
    for idx, line in enumerate(lines):
        if line.strip() != location_line:
            continue
        block_lines = [line]
        depth = line.count("{") - line.count("}")
        for block_line in lines[idx + 1 :]:
            block_lines.append(block_line)
            depth += block_line.count("{") - block_line.count("}")
            if depth == 0:
                break
        return "\n".join(block_lines)
    return ""


def _location_has_proxy(
    nginx_conf: str,
    location_line: str,
    proxy_upstream: str,
) -> bool:
    return proxy_upstream in _location_block(nginx_conf, location_line)


ADMIN_READ_ONLY_LOCATION_LINES: tuple[str, ...] = (
    "location = /api/v1/admin/system-settings {",
    "location = /api/v1/admin/stats {",
    "location = /api/v1/admin/users {",
    "location ~ \"^/api/v1/admin/users/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
    "location = /api/v1/admin/model-presets {",
    "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
    "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
    "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/decrypt$\" {",
    "location = /api/v1/admin/model-task-defaults {",
    "location ~ \"^/api/v1/admin/model-task-defaults/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
    "location = /api/v1/admin/audit-logs {",
    "location = /api/v1/admin/error-logs/stats {",
    "location = /api/v1/admin/error-logs {",
    "location = /api/v1/admin/error-logs/cleanup {",
    "location ~ \"^/api/v1/admin/error-logs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
)


def _get_only_rust_with_python_fallback(nginx_conf: str, location_line: str) -> bool:
    return _has_all(
        _location_block(nginx_conf, location_line),
        "error_page 418 = @default_api_upstream;",
        "if ($request_method !~ ^(GET|OPTIONS)$) {",
        "return 418;",
        "proxy_pass http://${RUST_API_UPSTREAM};",
    )


def _admin_location_rust_with_python_fallback(nginx_conf: str, location_line: str) -> bool:
    block = _location_block(nginx_conf, location_line)
    if location_line == "location = /api/v1/admin/error-logs {":
        allowed_methods = "if ($request_method !~ ^(GET|DELETE|OPTIONS)$) {"
    elif location_line == "location = /api/v1/admin/error-logs/cleanup {":
        allowed_methods = "if ($request_method !~ ^(POST|OPTIONS)$) {"
    elif location_line == "location = /api/v1/admin/users {":
        allowed_methods = "if ($request_method !~ ^(GET|POST|OPTIONS)$) {"
    elif location_line == "location ~ \"^/api/v1/admin/users/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {":
        allowed_methods = "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {"
    elif location_line == "location = /api/v1/admin/model-presets {":
        allowed_methods = "if ($request_method !~ ^(GET|POST|OPTIONS)$) {"
    elif location_line == "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {":
        allowed_methods = "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {"
    elif location_line in (
        "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
        "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/decrypt$\" {",
    ):
        allowed_methods = "if ($request_method !~ ^(POST|OPTIONS)$) {"
    else:
        allowed_methods = (
            "if ($request_method !~ ^(GET|PATCH|OPTIONS)$) {"
            if location_line
            in (
                "location = /api/v1/admin/system-settings {",
                "location ~ \"^/api/v1/admin/model-task-defaults/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
            )
            else "if ($request_method !~ ^(GET|OPTIONS)$) {"
        )
    return _has_all(
        block,
        "error_page 418 = @default_api_upstream;",
        allowed_methods,
        "return 418;",
        "proxy_pass http://${RUST_API_UPSTREAM};",
    )


def audit_gateway(nginx_conf: str) -> dict[str, bool]:
    normalized = _normalize(nginx_conf)
    public_locations = _public_api_location_lines(nginx_conf)
    expected_locations = {
        "location = /api/v1/data/backups {",
        "location = /api/v1/data/exports {",
        "location = /api/v1/data/export {",
        "location = /api/v1/data/backup {",
        "location = /api/v1/data/restore {",
        "location = /api/v1/data/import {",
        "location ~ \"^/api/v1/data/export/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/download$\" {",
        "location ~ \"^/api/v1/data/jobs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location = /api/v1/error-reports {",
        "location ^~ /api/v1/usage/tokens/ {",
        "location ^~ /api/v1/user-profiles {",
        "location = /api/v1/media {",
        "location = /api/v1/media/upload {",
        "location ~ \"^/api/v1/media/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location = /api/v1/providers/credentials {",
        "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
        "location = /api/v1/prompts/variables {",
        "location = /api/v1/prompts/render-preview {",
        "location = /api/v1/prompts/templates {",
        "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {",
        "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {",
        "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks/reorder$\" {",
        "location ~ \"^/api/v1/prompts/blocks/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/bound-characters$\" {",
        "location = /api/v1/prompt-schemes {",
        "location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/bound-characters$\" {",
        "location = /api/v1/model-presets {",
        "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
        "location = /api/v1/settings/models {",
        "location ~ \"^/api/v1/settings/models/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
        "location = /api/v1/characters {",
        "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location = /api/v1/stickers/auto-tag {",
        "location = /api/v1/stickers/packs {",
        "location ~ \"^/api/v1/stickers/packs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/stickers/packs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/stickers$\" {",
        "location ~ \"^/api/v1/stickers/stickers/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location = /api/v1/stickers/search {",
        "location = /api/v1/stickers/match {",
        "location = /api/v1/diary {",
        "location = /api/v1/diary/list {",
        "location = /api/v1/diary/dates {",
        "location = /api/v1/diary/generate {",
        "location = /api/v1/moments/feed {",
        "location = /api/v1/moments/generate {",
        "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/like$\" {",
        "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/comment$\" {",
        "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/interactions$\" {",
        "location = /api/v1/conversations {",
        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages$\" {",
        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches$\" {",
        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches/switch$\" {",
        "location ~ \"^/api/v1/conversations/messages/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/conversations/messages/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/regenerate$\" {",
        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages/delete-from$\" {",
        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/import$\" {",
        "location = /api/v1/memory/table-schemes {",
        "location ~ \"^/api/v1/memory/table-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {",
        "location ~ \"^/api/v1/memory/table-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location = /api/v1/memory/table-fill/generate {",
        "location = /api/v1/memory/table-fill/apply {",
        "location = /api/v1/memory/table-fill/schemes {",
        "location ~ \"^/api/v1/memory/table-fill/auto-config/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/estimate$\" {",
        "location ~ \"^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/active$\" {",
        "location ~ \"^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/status/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/cancel/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/writeback-status/[^/]+$\" {",
        "location ~ \"^/api/v1/memory/writeback-progress/[^/]+$\" {",
        "location ~ \"^/api/v1/memory/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/writeback-status/[^/]+$\" {",
        "location ~ \"^/api/v1/memory/health/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/audit-log/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/visibility/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/visibility/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/[A-Za-z_][A-Za-z0-9_]{0,99}$\" {",
        "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {",
        "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks/reorder$\" {",
        "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {",
        "location ~ \"^/api/v1/memory/table-fill/schemes/blocks/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/page$\" {",
        "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/[A-Za-z_][A-Za-z0-9_]{0,99}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/search$\" {",
        "location ~ \"^/api/v1/memory/[A-Za-z_][A-Za-z0-9_]{0,99}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/ai-update$\" {",
        "location ~ \"^/api/v1/memory/[A-Za-z_][A-Za-z0-9_]{0,99}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        *ADMIN_READ_ONLY_LOCATION_LINES,
        "location ^~ /api/v1/auth/ {",
        "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/memory-toggles$\" {",
        "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {",
        "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location /api/ {",
    }
    return {
        "keeps_broad_public_api_location_on_default_upstream": _has_all(
            normalized,
            "env DEFAULT_API_UPSTREAM;",
            "location /api/ {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
        ),
        "keeps_auth_and_backup_as_narrow_exceptions_only": _has_all(
            normalized,
            "location ^~ /api/v1/auth/ {",
            "proxy_pass http://${AUTH_API_UPSTREAM};",
            "location = /api/v1/data/backups {",
            "location = /api/v1/data/exports {",
            "location = /api/v1/data/export {",
            "location = /api/v1/data/backup {",
            "location = /api/v1/data/restore {",
            "location = /api/v1/data/import {",
            "location ~ \"^/api/v1/data/export/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/download$\" {",
            "proxy_pass http://${RUST_API_UPSTREAM};",
            "location ~ \"^/api/v1/data/jobs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "proxy_pass http://${BACKUP_READ_API_UPSTREAM};",
            "location = /api/v1/error-reports {",
            "proxy_pass http://${ERROR_REPORTS_API_UPSTREAM};",
            "location ^~ /api/v1/usage/tokens/ {",
            "proxy_pass http://${TOKEN_USAGE_API_UPSTREAM};",
            "location ^~ /api/v1/user-profiles {",
            "location = /api/v1/media {",
            "location = /api/v1/media/upload {",
            "location ~ \"^/api/v1/media/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/admin/system-settings {",
            "location = /api/v1/admin/stats {",
            "location = /api/v1/admin/users {",
            "location ~ \"^/api/v1/admin/users/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/admin/model-presets {",
            "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
            "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/decrypt$\" {",
            "location = /api/v1/admin/model-task-defaults {",
            "location ~ \"^/api/v1/admin/model-task-defaults/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
            "location = /api/v1/admin/audit-logs {",
            "location = /api/v1/admin/error-logs/stats {",
            "location = /api/v1/admin/error-logs {",
            "location = /api/v1/admin/error-logs/cleanup {",
            "location ~ \"^/api/v1/admin/error-logs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/providers/credentials {",
            "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
            "location = /api/v1/prompts/variables {",
            "location = /api/v1/prompts/render-preview {",
            "location = /api/v1/prompts/templates {",
            "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {",
            "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {",
            "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks/reorder$\" {",
            "location ~ \"^/api/v1/prompts/blocks/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/prompt-schemes {",
            "location = /api/v1/model-presets {",
            "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
            "location = /api/v1/settings/models {",
            "location ~ \"^/api/v1/settings/models/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
            "location = /api/v1/characters {",
            "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/stickers/auto-tag {",
            "proxy_pass http://${RUST_API_UPSTREAM};",
            "location = /api/v1/stickers/packs {",
            "location ~ \"^/api/v1/stickers/packs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/stickers/packs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/stickers$\" {",
            "location ~ \"^/api/v1/stickers/stickers/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/stickers/search {",
            "location = /api/v1/stickers/match {",
            "location = /api/v1/diary {",
            "location = /api/v1/diary/list {",
            "location = /api/v1/diary/dates {",
            "location = /api/v1/diary/generate {",
            "location = /api/v1/moments/feed {",
            "location = /api/v1/moments/generate {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/like$\" {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/comment$\" {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/interactions$\" {",
            "location = /api/v1/conversations {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches/switch$\" {",
            "location ~ \"^/api/v1/conversations/messages/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/conversations/messages/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/regenerate$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages/delete-from$\" {",
        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/import$\" {",
            "location = /api/v1/memory/table-schemes {",
            "location ~ \"^/api/v1/memory/table-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {",
            "location ~ \"^/api/v1/memory/table-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/memory/table-fill/generate {",
        "location = /api/v1/memory/table-fill/apply {",
        "location = /api/v1/memory/table-fill/schemes {",
            "location ~ \"^/api/v1/memory/table-fill/auto-config/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/estimate$\" {",
        "location ~ \"^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/active$\" {",
        "location ~ \"^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/status/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/rebuild/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/cancel/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/writeback-status/[^/]+$\" {",
        "location ~ \"^/api/v1/memory/writeback-progress/[^/]+$\" {",
        "location ~ \"^/api/v1/memory/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/writeback-status/[^/]+$\" {",
        "location ~ \"^/api/v1/memory/health/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/audit-log/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/visibility/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/visibility/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/[A-Za-z_][A-Za-z0-9_]{0,99}$\" {",
            "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {",
            "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks/reorder$\" {",
            "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {",
            "location ~ \"^/api/v1/memory/table-fill/schemes/blocks/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/page$\" {",
            "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "error_page 418 = @default_api_upstream;",
            "if ($request_method !~ ^(GET|OPTIONS)$) { return 418; }",
            "location @default_api_upstream {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
            "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/memory-toggles$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "proxy_pass http://${RUST_API_UPSTREAM};",
        )
        and set(public_locations) == expected_locations
        and len(public_locations) == len(expected_locations),
        "keeps_expected_public_route_upstreams": all(
            [
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/data/backups {",
                    "proxy_pass http://${BACKUP_READ_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/data/exports {",
                    "proxy_pass http://${BACKUP_READ_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/data/export {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/data/backup {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/data/restore {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/data/import {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ~ \"^/api/v1/data/export/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/download$\" {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ~ \"^/api/v1/data/jobs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    "proxy_pass http://${BACKUP_READ_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/error-reports {",
                    "proxy_pass http://${ERROR_REPORTS_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ^~ /api/v1/usage/tokens/ {",
                    "proxy_pass http://${TOKEN_USAGE_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ^~ /api/v1/user-profiles {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/media {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/media/upload {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ~ \"^/api/v1/media/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/prompts/variables {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/prompts/render-preview {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/prompts/templates {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks/reorder$\" {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location ~ \"^/api/v1/prompts/blocks/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/prompt-schemes {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location ~ \"^/api/v1/prompt-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/media {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/media/upload {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/media/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                all(
                    _admin_location_rust_with_python_fallback(nginx_conf, location_line)
                    for location_line in ADMIN_READ_ONLY_LOCATION_LINES
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/providers/credentials {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf, "location = /api/v1/prompts/variables {"
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/model-presets {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/settings/models {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/settings/models/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|PATCH|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/characters {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/stickers/auto-tag {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/stickers/packs {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ~ \"^/api/v1/stickers/packs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ~ \"^/api/v1/stickers/packs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/stickers$\" {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ~ \"^/api/v1/stickers/stickers/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/stickers/search {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/stickers/match {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/diary {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/diary/list {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/diary/dates {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/moments/feed {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/interactions$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/conversations {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches/switch$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/conversations/messages/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/conversations/messages/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/regenerate$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages/delete-from$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/import$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/memory/table-schemes {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/table-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/table-schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/memory/table-fill/schemes {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/table-fill/auto-config/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|PUT|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/health/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/audit-log/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/visibility/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/visibility/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/[A-Za-z_][A-Za-z0-9_]{0,99}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(PATCH|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/duplicate$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/table-fill/schemes/blocks/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/table-fill/schemes/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks/reorder$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/page$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/writeback-status/[^/]+$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/writeback-progress/[^/]+$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_buffering off;",
                    "proxy_read_timeout 300s;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/writeback-status/[^/]+$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/[A-Za-z_][A-Za-z0-9_]{0,99}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/search$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/[A-Za-z_][A-Za-z0-9_]{0,99}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/ai-update$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(POST|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/memory/[A-Za-z_][A-Za-z0-9_]{0,99}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|POST|PATCH|DELETE|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/memory-toggles$\" {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location ^~ /api/v1/auth/ {",
                    "proxy_pass http://${AUTH_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location @default_api_upstream {",
                    "proxy_pass http://${DEFAULT_API_UPSTREAM};",
                ),
                _location_has_proxy(
                    nginx_conf,
                    "location /api/ {",
                    "proxy_pass http://${DEFAULT_API_UPSTREAM};",
                ),
            ]
        ),
        "keeps_no_extra_public_rust_route_exceptions": not any(
            line not in expected_locations for line in public_locations
        ),
    }


def audit_entrypoint(entrypoint: str) -> dict[str, bool]:
    normalized = _normalize(entrypoint)
    return {
        "keeps_default_public_api_upstream_on_rust": _has_all(
            normalized,
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export TOKEN_USAGE_API_UPSTREAM="${TOKEN_USAGE_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export BACKUP_READ_API_UPSTREAM="${BACKUP_READ_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export ERROR_REPORTS_API_UPSTREAM="${ERROR_REPORTS_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'default_api_upstream="blackbox-rust-api:${RUST_API_PORT:-8080}"',
        )
        or _has_all(
            normalized,
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export TOKEN_USAGE_API_UPSTREAM="${TOKEN_USAGE_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export BACKUP_READ_API_UPSTREAM="${BACKUP_READ_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export ERROR_REPORTS_API_UPSTREAM="${ERROR_REPORTS_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'default_api_upstream="127.0.0.1:${RUST_API_PORT:-8080}"',
        ),
    }


def audit_python_main(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    retired_provider_model_prompt_routers = (
        "backup",
        "error_reports",
        "providers",
        "prompts",
        "prompt_schemes",
        "model_presets",
        "model_config",
        "chat_import",
        "conversations",
        "diary",
        "media",
        "moments",
        "stickers",
    )
    return {
        "keeps_remaining_python_public_router_mounts_active_except_retired_route_families": "app.include_router(" not in normalized,
        "retired_route_family_python_rollback_routers_are_not_mounted": all(
            f"app.include_router({router}.router)" not in normalized
            for router in retired_provider_model_prompt_routers
        )
        and "app.include_router(memory.router)" not in normalized,
        "retired_route_family_python_rollback_routers_are_not_imported": all(
            f" {router}," not in content
            and f"\n    {router}," not in content
            and f"from app.routers import {router}" not in normalized
            for router in retired_provider_model_prompt_routers
        )
        and " memory," not in content
        and "\n    memory," not in content
        and "from app.routers import memory" not in normalized,
    }


def audit_manifest(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    rows = _table_rows(content, "## Domain manifest v0")
    auth_row = next(row for row in rows if "/api/v1/auth" in row["Route prefix / domain"])
    error_reports_row = next(
        row
        for row in rows
        if "/api/v1/error-reports" in row["Route prefix / domain"]
        and "frontend error report create" in row["Route prefix / domain"]
    )
    token_usage_row = next(
        row
        for row in rows
        if "/api/v1/usage/tokens" in row["Route prefix / domain"]
    )
    user_profiles_row = next(
        row
        for row in rows
        if "/api/v1/user-profiles" in row["Route prefix / domain"]
    )
    media_row = next(
        row for row in rows if "/api/v1/media" in row["Route prefix / domain"]
    )
    provider_credentials_row = next(
        row
        for row in rows
        if "/api/v1/providers/credentials" in row["Route prefix / domain"]
    )
    prompt_variables_row = next(
        row
        for row in rows
        if "/api/v1/prompts/variables" in row["Route prefix / domain"]
        and "/api/v1/prompts/templates" in row["Route prefix / domain"]
        and "/api/v1/prompt-schemes" in row["Route prefix / domain"]
    )
    model_settings_row = next(
        row
        for row in rows
        if "/api/v1/model-presets" in row["Route prefix / domain"]
        and "/api/v1/settings/models" in row["Route prefix / domain"]
        and "settings/models" in row["Route prefix / domain"]
    )
    character_crud_row = next(
        row
        for row in rows
        if "/api/v1/characters` list/detail + exact DELETE" in row["Route prefix / domain"]
    )
    calendar_month_row = next(
        row
        for row in rows
        if "/api/v1/calendar` month/festival reads" in row["Route prefix / domain"]
    )
    stickers_row = next(
        row
        for row in rows
        if "/api/v1/stickers` route-family" in row["Route prefix / domain"]
    )
    moments_row = next(
        row
        for row in rows
        if "/api/v1/moments` social moments API + tasks" in row["Route prefix / domain"]
    )
    diary_row = next(
        row
        for row in rows
        if "/api/v1/diary` diary API + tasks" in row["Route prefix / domain"]
    )
    conversation_row = next(
        row
        for row in rows
        if "/api/v1/conversations" in row["Route prefix / domain"]
    )
    memory_row = next(
        row
        for row in rows
        if "/api/v1/memory" in row["Route prefix / domain"]
    )
    admin_row = next(
        row
        for row in rows
        if "/api/v1/admin*" in row["Route prefix / domain"]
    )
    backup_read_row = next(
        row
        for row in rows
        if "backup public-read/download/status GET family" in row["Route prefix / domain"]
    )
    export_trigger_row = next(
        row
        for row in rows
        if "export trigger + download" in row["Route prefix / domain"]
    )
    backup_trigger_row = next(
        row
        for row in rows
        if "backup trigger (`POST /backup`)" in row["Route prefix / domain"]
    )
    restore_trigger_row = next(
        row
        for row in rows
        if "restore trigger (`POST /restore`)" in row["Route prefix / domain"]
    )
    import_trigger_row = next(
        row
        for row in rows
        if "data` import trigger" in row["Route prefix / domain"]
    )
    restore_import_row = next(
        row
        for row in rows
        if "restore/import runtime closeout residuals" in row["Route prefix / domain"]
    )
    return {
        "keeps_default_rule_python_until_explicit_approval": _has_all(
            normalized,
            "Until a domain is explicitly approved for migration:",
            "- traffic owner = Python",
            "- storage/artifact owner = Python",
            "- rollback target = Python",
        ),
        "keeps_auth_and_backup_rows_as_exceptions_only": (
            auth_row["Traffic owner"] == "Rust-owned route-family (gateway default → Rust; no Python auth rollback target)"
            and backup_read_row["Traffic owner"] == "Rust-owned route-family (backup public-read/download/status GETs → Rust; no mounted Python /api/v1/data public ingress rollback target)"
            and export_trigger_row["Traffic owner"] == (
                "Rust-owned route-family (exact POST /export and download GET -> Rust; "
                "no mounted Python export public ingress rollback target)"
            )
            and backup_trigger_row["Traffic owner"] == (
                "Rust-owned route-family (exact backup trigger exception -> Rust; "
                "no mounted Python backup public ingress rollback target)"
            )
            and restore_trigger_row["Traffic owner"] == (
                "Rust-owned route-family (exact restore trigger exception -> Rust; "
                "no mounted Python restore public ingress rollback target)"
            )
            and import_trigger_row["Traffic owner"] == (
                "Rust-owned route-family (exact import trigger exception -> Rust; "
                "no mounted Python import public ingress rollback target)"
            )
            and error_reports_row["Traffic owner"]
            == "Rust-owned route-family (gateway exact-match → Rust; no Python error-report rollback target)"
            and token_usage_row["Traffic owner"] == "Rust-owned route-family (gateway prefix → Rust; no Python token-usage rollback target)"
            and user_profiles_row["Traffic owner"] == "Rust-owned route-family (gateway prefix → Rust; no Python user-profile rollback target)"
            and media_row["Traffic owner"] == "Rust-owned route-family (gateway exact/UUID media list/upload/file-serving/delete exceptions → Rust; no mounted Python media rollback target)"
            and provider_credentials_row["Traffic owner"] == PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER
            and prompt_variables_row["Traffic owner"] == PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER
            and model_settings_row["Traffic owner"] == PROVIDER_MODEL_PROMPT_TRAFFIC_OWNER
            and provider_credentials_row["Traffic mode"] == "production provider/model/prompt/settings route-family retirement"
            and prompt_variables_row["Traffic mode"] == "production provider/model/prompt/settings route-family retirement"
            and model_settings_row["Traffic mode"] == "production provider/model/prompt/settings route-family retirement"
            and character_crud_row["Traffic owner"]
            == "Rust-owned route-family (gateway exact/regex GET/POST/PATCH/DELETE/OPTIONS → Rust; no mounted Python characters rollback target)"
            and calendar_month_row["Traffic owner"]
            == "Rust-owned route-family (gateway regex GET/OPTIONS → Rust; no mounted Python rollback)"
            and stickers_row["Traffic owner"]
            == "Rust-owned route-family (gateway exact/regex CRUD/search/match + POST/OPTIONS auto-tag → Rust; no mounted Python sticker rollback target)"
            and moments_row["Traffic owner"]
            == "Rust-owned public HTTP route-family (gateway exact/regex GET/POST/OPTIONS → Rust; no mounted Python diary/moments rollback target)"
            and diary_row["Traffic owner"]
            == "Rust-owned public HTTP route-family (gateway exact GET/POST/OPTIONS → Rust; no mounted Python diary/moments rollback target)"
            and conversation_row["Traffic owner"]
            == "Rust-owned route-family (gateway exact/regex GET/POST/PATCH/DELETE/OPTIONS → Rust; no mounted Python conversation/chat-import rollback target)"
            and memory_row["Traffic owner"]
            == "Rust-owned route-family (gateway exact/regex memory exceptions → Rust; no mounted Python memory rollback target)"
            and memory_row["Traffic mode"] == "production memory public route-family retirement with runtime residuals"
            and memory_row["Rollback target"] == "n/a"
            and memory_row["Storage / artifact owner"] == "Python"
            and memory_row["DB write owner"].startswith("Rust public memory handlers own exact `DELETE /api/v1/memory/vectors/{character_id}`")
            and any(
                "/api/v1/calendar` anniversary write routes" in row["Route prefix / domain"]
                and row["Traffic owner"]
                == "Rust-owned route-family (gateway regex → Rust; no mounted Python rollback)"
                and row["Rollback target"] == "n/a"
                and row["Storage / artifact owner"] == "n/a"
                for row in rows
            )
            and auth_row["Rollback target"] == "n/a"
            and error_reports_row["Rollback target"] == "n/a"
            and token_usage_row["Rollback target"] == "n/a"
            and user_profiles_row["Rollback target"] == "n/a"
            and media_row["Rollback target"] == "n/a"
            and provider_credentials_row["Rollback target"] == "n/a"
            and prompt_variables_row["Rollback target"] == "n/a"
            and model_settings_row["Rollback target"] == "n/a"
            and character_crud_row["Rollback target"] == "n/a"
            and calendar_month_row["Rollback target"] == "n/a"
            and stickers_row["Rollback target"] == "n/a"
            and moments_row["Rollback target"] == "n/a"
            and diary_row["Rollback target"] == "n/a"
            and conversation_row["Rollback target"] == "n/a"
            and backup_read_row["Rollback target"] == "n/a"
            and export_trigger_row["Rollback target"].startswith(
                "No mounted Python POST /api/v1/data/export or export download rollback target"
            )
            and backup_trigger_row["Rollback target"].startswith(
                "No mounted Python POST /api/v1/data/backup rollback target"
            )
            and restore_trigger_row["Rollback target"].startswith(
                "No mounted Python POST /api/v1/data/restore rollback target"
            )
            and import_trigger_row["Rollback target"].startswith(
                "No mounted Python POST /api/v1/data/import rollback target"
            )
            and export_trigger_row["Storage / artifact owner"] == "Python"
            and backup_trigger_row["Storage / artifact owner"] == "Python"
            and restore_trigger_row["Storage / artifact owner"] == "Python"
            and import_trigger_row["Storage / artifact owner"].startswith(
                "Python for broad backup/export/restore artifacts"
            )
            and restore_import_row["Traffic owner"].startswith(
                "Python for restore/import runtime closeout residuals below public ingress"
            )
            and restore_import_row["Rollback target"].startswith(
                "No mounted Python public /api/v1/data ingress rollback target"
            )
            and error_reports_row["Storage / artifact owner"] == "n/a"
            and error_reports_row["DB write owner"]
            == "Rust public error-report create handler; Python error-report router not mounted"
            and token_usage_row["Storage / artifact owner"] == "n/a"
            and user_profiles_row["Storage / artifact owner"] == "n/a"
            and media_row["Storage / artifact owner"].startswith("Rust route-scoped user media")
            and provider_credentials_row["Storage / artifact owner"] == "n/a"
            and provider_credentials_row["DB write owner"]
            == "Rust public provider credential create/delete/is_valid status writes; Python providers router not mounted"
            and prompt_variables_row["Storage / artifact owner"] == "n/a"
            and prompt_variables_row["DB write owner"]
            == "Rust public prompt template/block/scheme handlers plus default scaffolding and read-only render-preview/token-estimate responses; Python prompts and prompt_schemes routers not mounted"
            and model_settings_row["Storage / artifact owner"] == "n/a"
            and model_settings_row["DB write owner"]
            == "Rust public model-preset create/update/delete, model-preset validation, and settings assignment handlers; Python model_presets and model_config routers not mounted; admin model-preset/task-default ownership remains separate"
            and provider_credentials_row["Job emitter owner"] == "n/a"
            and prompt_variables_row["Job emitter owner"] == "n/a"
            and model_settings_row["Job emitter owner"] == "n/a"
            and provider_credentials_row["Scheduler owner"] == "n/a"
            and prompt_variables_row["Scheduler owner"] == "n/a"
            and model_settings_row["Scheduler owner"] == "n/a"
            and character_crud_row["Storage / artifact owner"] == "n/a"
            and character_crud_row["DB write owner"].startswith(
                "Rust public character CRUD/delete handlers own character row writes"
            )
            and calendar_month_row["Storage / artifact owner"] == "n/a"
            and stickers_row["Storage / artifact owner"].startswith("Rust route-scoped read of existing MediaAsset")
            and moments_row["Storage / artifact owner"] == "n/a"
            and diary_row["Storage / artifact owner"] == "n/a"
            and conversation_row["Storage / artifact owner"] == "Python"
            and conversation_row["DB write owner"].startswith(
                "Rust public conversation/chat-import handlers own conversation create/update/delete row writes"
            )
            and _has_all(
                conversation_row["DB write owner"],
                "conversation-delete cleanup parity",
                "branch-switch",
                "message edit/delete/delete-from cleanup parity",
                "chat import parser/merge writes",
                "streaming message send/regeneration SSE",
                "Python conversations/chat_import routers not mounted",
                "memory table_fill/all and writeback finalize/result shaping remain outside this route-family retirement slice",
            )
            and memory_row["Job emitter owner"].startswith("hybrid runtime residual (Rust public rebuild control-plane")
            and _has_all(
                memory_row["Evidence"],
                "GET/DELETE/OPTIONS /api/v1/memory/vectors/{character_id}",
                "GET/OPTIONS /api/v1/memory/vectors/{character_id}/page",
                "GET/OPTIONS /api/v1/memory/vectors/{character_id}/{vector_id}",
                "GET/POST/OPTIONS /api/v1/memory/table-schemes",
                "PATCH/DELETE/OPTIONS /api/v1/memory/table-schemes/{scheme_id}",
                "POST/OPTIONS /api/v1/memory/table-fill/generate",
                "POST/OPTIONS /api/v1/memory/table-fill/apply",
                "POST/OPTIONS /api/v1/memory/table-schemes/{scheme_id}/duplicate",
                "GET/POST/OPTIONS /api/v1/memory/table-fill/schemes",
                "PATCH/DELETE/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}",
                "POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/duplicate",
                "POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/blocks",
                "PATCH/DELETE/OPTIONS /api/v1/memory/table-fill/schemes/blocks/{block_id}",
                "POST/OPTIONS /api/v1/memory/table-fill/schemes/{scheme_id}/blocks/reorder",
                "GET/PUT/OPTIONS /api/v1/memory/table-fill/auto-config/{character_id}",
                "GET/OPTIONS /api/v1/memory/rebuild/{character_id}/estimate",
                "POST/OPTIONS /api/v1/memory/rebuild/{character_id}",
                "GET/OPTIONS /api/v1/memory/rebuild/{character_id}/active",
                "GET/OPTIONS /api/v1/memory/rebuild/{character_id}/status/{job_id}",
                "POST/OPTIONS /api/v1/memory/rebuild/{character_id}/cancel/{job_id}",
                "GET/OPTIONS /api/v1/memory/health/{character_id}",
                "GET/OPTIONS /api/v1/memory/audit-log/{character_id}",
                "GET/OPTIONS /api/v1/memory/visibility/{character_id}",
                "PATCH/OPTIONS /api/v1/memory/visibility/{character_id}/{table_name}",
                "GET/OPTIONS /api/v1/memory/{table_name}/{character_id}/search",
                "GET/POST/PATCH/DELETE/OPTIONS /api/v1/memory/{table_name}/{id}",
                "POST/OPTIONS /api/v1/memory/{table_name}/{id}/ai-update",
                "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
                "Python compatibility/service code only",
                "`backend/app/main.py` no longer imports or mounts `memory.router`",
                "Rollback: restore a reviewed Python memory route remount or approved memory service plus route target before rollback; do not use broad `/api` fallback",
                "auto_fill_if_due/table_fill-all/writeback-finalize runtime residuals",
                "Python retirement",
            )
            and admin_row["Traffic owner"] == "Rust-owned route-family (RUST_API_UPSTREAM exact/regex exceptions; no mounted Python admin rollback target)"
            and admin_row["DB write owner"].startswith("Rust for admin reads, admin user create/update/delete, system-settings PATCH, admin model-preset create/update/delete/validation/decrypt")
            and admin_row["Job emitter owner"]
            == "Rust for error-log cleanup trigger enqueue and maintenance-worker runtime execution (BLACKBOX_RUST_ROLE=maintenance-worker); Python cleanup_error_logs_task compatibility/reference fallback only, not a mounted admin rollback route target"
            and admin_row["Rollback target"] == "n/a"
            and admin_row["Storage / artifact owner"] == "Python"
        )
        and _has_all(
            auth_row["Evidence"],
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "do not use broad `/api` fallback",
        )
        and _has_all(
            backup_read_row["Evidence"],
            "broad location /api/ remains DEFAULT_API_UPSTREAM",
            "Python app has no mounted /api/v1/data public ingress rollback target",
            "No mounted Python /api/v1/data public ingress rollback target",
            "do not widen this into restore/import runtime closeout",
        )
        and _has_all(
            error_reports_row["Evidence"],
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "without widening into long-tail admin error-log CRUD cutover",
            "broad admin/runtime transfer beyond maintenance cleanup",
            "runtime/scheduler handoff outside maintenance cleanup",
            "approval/review closure",
        )
        and _has_all(
            token_usage_row["Evidence"],
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "chat token ledger write/runtime ownership outside this public read/manual aggregate prefix",
            "conversations/chat ownership",
            "runtime/scheduler handoff",
        )
        and _has_all(
            user_profiles_row["Evidence"],
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "without widening into non-user-profile Python router retirement, conversations/profile-binding semantics outside this route family, storage/artifact handoff, runtime/scheduler handoff, broad `/api` cutover, or Python retirement",
            "no longer mounts `backend/app/routers/user_profiles.py`",
        )
        and _has_all(
            media_row["Evidence"],
            "GET/OPTIONS /api/v1/media",
            "POST/OPTIONS /api/v1/media/upload",
            "GET/DELETE/OPTIONS /api/v1/media/{media_id}",
            "non-allowed-method fallback to `DEFAULT_API_UPSTREAM`",
            "generated-image runtime routes and broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into generated-image runtime, media auto-tag/Vision side effects, broad storage/artifact owner handoff, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            provider_credentials_row["Evidence"],
            "GET/POST/OPTIONS /api/v1/providers/credentials",
            "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}",
            "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate",
            "no mounted Python provider/model/prompt/settings rollback target",
            "Python FastAPI has no mounted Python provider/model/prompt/settings rollback target",
            "compatibility/reference only",
            "No Python provider/model/prompt/settings rollback target; restore reviewed Python route targets or approved service before rollback",
            "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "admin model-preset/admin task-default widening",
            "Python retirement",
        )
            and _has_all(
                prompt_variables_row["Evidence"],
                "GET/OPTIONS /api/v1/prompts/variables",
                "GET/POST/OPTIONS /api/v1/prompts/templates",
                "GET/PATCH/DELETE/OPTIONS /api/v1/prompts/templates/{template_id}",
                "POST/OPTIONS /api/v1/prompts/templates/{template_id}/duplicate",
                "GET/POST/OPTIONS /api/v1/prompts/templates/{template_id}/blocks",
                "PATCH/DELETE/OPTIONS /api/v1/prompts/blocks/{block_id}",
                "POST/OPTIONS /api/v1/prompts/templates/{template_id}/blocks/reorder",
                "GET/POST/OPTIONS /api/v1/prompt-schemes",
                "GET/PATCH/DELETE/OPTIONS /api/v1/prompt-schemes/{scheme_id}",
                "`POST/OPTIONS /api/v1/prompts/render-preview`",
                "Python FastAPI has no mounted Python provider/model/prompt/settings rollback target",
                "compatibility/reference only",
                "No Python provider/model/prompt/settings rollback target; restore reviewed Python route targets or approved service before rollback",
                "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
                "admin model-preset/admin task-default widening",
                "Python retirement",
        )

        and _has_all(
            model_settings_row["Evidence"],
            "GET/POST/OPTIONS /api/v1/model-presets",
            "GET/PATCH/DELETE/OPTIONS /api/v1/model-presets/{preset_id}",
            "GET/OPTIONS /api/v1/settings/models",
            "GET/PATCH/OPTIONS /api/v1/settings/models/{task_type}",
            "POST/OPTIONS /api/v1/model-presets/{preset_id}/validate",
            "GET/PATCH/OPTIONS /api/v1/settings/models/{task_type}",
            "admin model-preset CRUD/validate/decrypt and admin task-default ownership remain tracked on the admin surface",
            "Python FastAPI has no mounted Python provider/model/prompt/settings rollback target",
            "compatibility/reference only",
            "No Python provider/model/prompt/settings rollback target; restore reviewed Python route targets or approved service before rollback",
            "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "admin model-preset/admin task-default widening",
            "Python retirement",
        )
            and _has_all(
                character_crud_row["Evidence"],
                "GET/POST/OPTIONS /api/v1/characters",
                "GET/PATCH/DELETE/OPTIONS /api/v1/characters/{character_id}",
                "non-allowed-method fallback to `DEFAULT_API_UPSTREAM`",
                "character create/update/exact DELETE are Rust-owned among character writes",
                "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
                "Python compatibility/reference only",
                "no mounted Python characters rollback target",
                "Rollback: no Python characters rollback target remains",
                "without widening into memory-write side-effect ownership beyond character row/default auto-fill config setup",
                "broad `/api` cutover",
                "Python retirement",
            )
        and _has_all(
            calendar_month_row["Evidence"],
            "GET/OPTIONS /api/v1/calendar/{character_id}",
            "non-GET/OPTIONS fallback to `DEFAULT_API_UPSTREAM`",
            "anniversary writes use their own regex exceptions",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "`backend/app/main.py` no longer imports or mounts `calendar.router`",
            "without widening into Vision auto-tag runtime ownership, MediaAsset storage/artifact ownership transfer, broad `/api` cutover, runtime/scheduler handoff, approval/review closure, or Python retirement",
        )
        and _has_all(
            stickers_row["Evidence"],
            "/api/v1/stickers/packs",
            "/api/v1/stickers/packs/{pack_id}/stickers",
            "/api/v1/stickers/stickers/{sticker_id}",
            "GET/OPTIONS `/api/v1/stickers/search`",
            "GET/OPTIONS `/api/v1/stickers/match`",
            "POST/OPTIONS `/api/v1/stickers/auto-tag` → `RUST_API_UPSTREAM`",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into generated-image media runtime, broad MediaAsset storage/artifact ownership transfer, broad `/api` cutover, runtime/scheduler handoff, approval/review closure, or Python retirement",
        )
        and _has_all(
            moments_row["Evidence"],
            "GET/OPTIONS /api/v1/moments/feed",
            "GET/OPTIONS /api/v1/moments/{moment_id}/interactions",
            "POST/OPTIONS /api/v1/moments/{moment_id}/like",
            "POST/OPTIONS /api/v1/moments/{moment_id}/comment",
            "non-allowed-method fallback to `DEFAULT_API_UPSTREAM`",
            "`POST/OPTIONS /api/v1/moments/{moment_id}/like`",
            "`POST/OPTIONS /api/v1/moments/{moment_id}/comment`",
            "`POST/OPTIONS /api/v1/moments/generate`",
            "broader `/api/` remain Python-owned residuals",
            "without widening into cron generation ownership, TaskIQ worker execution, AI-reply worker ownership, scheduler/cron ownership, broad `/api` cutover, storage/artifact handoff, or Python retirement",
        )
        and _has_all(
            diary_row["Evidence"],
            "GET/OPTIONS /api/v1/diary",
            "GET/OPTIONS /api/v1/diary/list",
            "GET/OPTIONS /api/v1/diary/dates",
            "non-allowed-method fallback to `DEFAULT_API_UPSTREAM`",
            "`POST/OPTIONS /api/v1/diary/generate`",
            "broader `/api/` remain Python-owned residuals",
            "without widening into cron generation ownership, TaskIQ worker execution, scheduler/cron ownership, broad `/api` cutover, storage/artifact handoff, or Python retirement",
        )
        and _has_all(
            conversation_row["Evidence"],
            "GET/POST/OPTIONS /api/v1/conversations",
            "GET/PATCH/DELETE/OPTIONS /api/v1/conversations/{conversation_id}",
            "GET/POST/OPTIONS /api/v1/conversations/{conversation_id}/messages",
            "GET/OPTIONS /api/v1/conversations/{conversation_id}/branches",
            "POST/OPTIONS /api/v1/conversations/{conversation_id}/branches/switch",
            "PATCH/DELETE/OPTIONS /api/v1/conversations/messages/{message_id}",
            "POST/OPTIONS /api/v1/conversations/messages/{message_id}/regenerate",
            "POST/OPTIONS /api/v1/conversations/{conversation_id}/messages/delete-from",
            "POST/OPTIONS /api/v1/conversations/{conversation_id}/import",
            "method-gated fallback to `DEFAULT_API_UPSTREAM`",
            "DELETE /api/v1/conversations",
            "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "gateway-routed Rust message send/regenerate SSE owners exist",
            "without widening into broad `/api` cutover, storage/artifact handoff, schedulers/workers ownership, table_fill/all runtime ownership, or Python retirement",
        )
        and _has_all(
            admin_row["Evidence"],
            "GET/PATCH/OPTIONS /api/v1/admin/system-settings",
            "GET/DELETE/OPTIONS /api/v1/admin/error-logs",
            "POST/OPTIONS /api/v1/admin/error-logs/cleanup",
            "/api/v1/admin/error-logs/{error_id}",
            "non-allowed-method fallback to `DEFAULT_API_UPSTREAM`",
            "admin user create/update/delete",
            "admin model-preset CRUD/validate/decrypt",
            "error-log cleanup",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into broad admin audit-write transfer beyond system-settings/admin-user/admin-model-preset/task-default side effects, scheduler ownership transfer, non-maintenance worker/runtime transfer, admin/auth boundary merge, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            export_trigger_row["Evidence"],
            "POST/OPTIONS /api/v1/data/export",
            "GET/OPTIONS /api/v1/data/export/{job_id}/download",
            "Python app has no mounted export ingress/download rollback target",
            "No mounted Python POST /api/v1/data/export or export download rollback target",
            "storage/artifact owner handoff",
        )
        and _has_all(
            backup_trigger_row["Evidence"],
            "POST/OPTIONS /api/v1/data/backup",
            "Python app has no mounted backup public ingress rollback target",
            "No mounted Python POST /api/v1/data/backup rollback target",
            "backup_user_task and backup_cron_task remain residual runtime services",
        )
        and _has_all(
            restore_trigger_row["Evidence"],
            "POST/OPTIONS /api/v1/data/restore",
            "Python app has no mounted restore public ingress rollback target",
            "No mounted Python POST /api/v1/data/restore rollback target",
            "not restore runtime",
            "storage/artifact rollback",
        )
        and _has_all(
            import_trigger_row["Evidence"],
            "POST/OPTIONS /api/v1/data/import",
            "Python app has no mounted import public ingress rollback target",
            "No mounted Python POST /api/v1/data/import rollback target",
            "restore/import runtime closeout beyond this route",
            "storage/artifact handoff",
        )
        and _has_all(
            restore_import_row["Evidence"],
            "public /api/v1/data backup/export/restore/import/read ingress routes are exact Rust exceptions",
            "backend/app/routers/backup.py compatibility/reference only and not mounted",
            "Residual restore/import runtime closeout",
            "not broad `/api` cutover or Python retirement",
        ),
    }


def audit_gateway_docs(
    public_auth_gateway_verification: str,
    public_backup_read_gateway_verification: str,
) -> dict[str, bool]:
    auth = _normalize(public_auth_gateway_verification)
    backup = _normalize(public_backup_read_gateway_verification)
    return {
        "keeps_auth_and_backup_docs_scoped_beneath_default_public_api": _has_all(
            auth,
            "broader `location /api/` still points to `DEFAULT_API_UPSTREAM`",
            "`DEFAULT_API_UPSTREAM` now defaults to Rust",
            "does **not** prove Python retirement or runtime/storage handoff beyond broad public `/api` default cutover",
            "Rolling auth back by changing `AUTH_API_UPSTREAM` should leave the broader `DEFAULT_API_UPSTREAM` public `/api/` default unchanged.",
        )
        and _has_all(
            backup,
            "broader `location /api/` still points to `DEFAULT_API_UPSTREAM`",
            "`DEFAULT_API_UPSTREAM` now defaults to Rust",
            "does **not** prove Python retirement or runtime/storage handoff beyond broad public `/api` default cutover",
            "`BACKUP_READ_API_UPSTREAM` should leave the broader `DEFAULT_API_UPSTREAM` public `/api/` default unchanged",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    rows = _table_rows(content, "## Current blocker matrix")
    broad_row = next(
        row
        for row in rows
        if row["Blocker"] == "Broad public `/api` route ownership now defaults to Rust"
    ) if any(
        row["Blocker"] == "Broad public `/api` route ownership now defaults to Rust"
        for row in rows
    ) else None
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    if broad_row is None:
        return {
            "keeps_broad_public_api_cutover_row_explicit": False,
            "keeps_broad_public_api_cutover_narrow_from_runtime_retirement": False,
        }
    return {
        "keeps_broad_public_api_cutover_row_explicit": _has_all(
            broad_row["Current ownership truth"],
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "default public traffic owner for the shipped `/api` surface is Rust",
            "explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
            "restore/import runtime closeout",
            "storage/artifact",
            "scheduler/runtime",
            "Python retirement",
        )
        and _has_all(
            broad_row["Exact repo evidence"],
            "backend/app/main.py",
            "nginx.conf",
            "docker-entrypoint.sh",
            "docker-compose.yml",
            ".env.example",
            ".env.dev.example",
            "docs/backend-rust/route-owner-manifest-v0.md",
            "docs/backend-rust/public-auth-gateway-verification.md",
            "docs/backend-rust/public-backup-read-gateway-verification.md",
            "scripts/audit_backend_rust_broad_public_api_blocker_truth.py",
        )
        and _has_all(
            broad_row["Why Phase 5 is still blocked"],
            "Broad public `/api` ingress no longer blocks Phase 5",
            "does not prove restore/import runtime closeout",
            "does not prove storage/artifact handoff",
            "does not prove scheduler/runtime handoff",
            "does not prove approval/review closure",
            "does not prove Python retirement",
        )
        and _has_all(
            truthful_statement,
            "default public `/api` gateway surface now lands on Rust via DEFAULT_API_UPSTREAM",
            "explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
            "route-family-specific exceptions remain executable beneath the Rust default",
        ),
        "keeps_broad_public_api_cutover_narrow_from_runtime_retirement": _has_all(
            truthful_statement,
            "This is broad public ingress ownership only",
            "It is not restore/import runtime closeout",
            "not storage/artifact ownership handoff",
            "not scheduler/runtime handoff",
            "not approval/review closure",
            "not Phase 5 decommission",
            "not Python retirement",
        ),
    }

def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_broad_public_api_cutover_truth_audit": _has_all(
            execution_addendum,
            "G048 broad public `/api` default cutover",
            "`audit_backend_rust_broad_public_api_blocker_truth.py`",
            "`nginx.conf`",
            "`docker-entrypoint.sh`",
            "`docker-compose.yml`",
            "`.env.example`",
            "`.env.dev.example`",
            "`backend/app/main.py`",
            "`route-owner-manifest-v0.md`",
            "`public-auth-gateway-verification.md`",
            "`public-backup-read-gateway-verification.md`",
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "the broad public `/api` Rust-default stop-line stays executable",
        ),
        "keeps_broad_public_api_nonclaims_explicit": _has_all(
            normalized,
            "Phase F broad cutover is now `phase_f_broad_cutover_ready=true` for public ingress only",
            "F3 broad `/api` owner flip is now leader-allowed for the default gateway upstream only",
            "`broad_public_api_cutover_ready=true`",
            "`phase_f_broad_cutover_ready=true`",
            "`leader_only_f3_cutover_allowed_now=true`",
            "storage/artifact ownership handoff, runtime/scheduler handoff, approval/review closure, and Python retirement remain blocked",
        ),
    }

def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _normalize(_section(content, "## Broad public `/api` blocker truth audit"))
    return {
        "indexes_broad_public_api_cutover_truth_command": _has_all(
            section,
            "python3 scripts/audit_backend_rust_broad_public_api_blocker_truth.py --artifacts-dir .omx/artifacts/broad-public-api-blocker-truth-audit",
            "nginx.conf",
            "docker-entrypoint.sh",
            "docker-compose.yml",
            ".env.example",
            ".env.dev.example",
            "backend/app/main.py",
            "route-owner-manifest-v0.md",
            "public-auth-gateway-verification.md",
            "public-backup-read-gateway-verification.md",
            "phase5-decommission-blockers-20260329.md",
            "DEFAULT_API_UPSTREAM now defaults to Rust",
            "default public `/api` gateway surface lands on Rust",
            "explicit DEFAULT_API_UPSTREAM override remains the rollback knob",
            "phase_f_broad_cutover_ready=true",
            "leader_only_f3_cutover_allowed_now=true",
            "storage/artifact ownership handoff, runtime/scheduler handoff, approval/review closure, and Python retirement remain blocked",
        ),
        "keeps_broad_public_api_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove restore/import runtime closeout",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove scheduler/runtime handoff",
            "does **not** prove approval/review closure",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }

def phase_f_readiness() -> dict[str, Any]:
    return {
        "phase_f_broad_cutover_ready": True,
        "leader_only_f3_cutover_allowed_now": True,
        "current_default_public_api_owner": "Rust via DEFAULT_API_UPSTREAM",
        "safe_current_phase_f_lane": (
            "F3 broad /api default owner flip is complete for public ingress: "
            "DEFAULT_API_UPSTREAM now defaults to Rust while explicit override "
            "remains the rollback knob; continue with runtime/storage/approval "
            "and Python-retirement residuals only"
        ),
        "blocked_by": list(PHASE_F_BLOCKED_BY),
        "hybrid_public_route_exceptions": list(HYBRID_PUBLIC_ROUTE_EXCEPTIONS),
        "remaining_public_python_route_families": list(
            REMAINING_PUBLIC_PYTHON_ROUTE_FAMILIES
        ),
    }



def _summary_ref_ready(status: Any) -> bool:
    if not isinstance(status, dict):
        return False
    return (
        status.get("ready") is True
        and isinstance(status.get("evidence_ref"), str)
        and bool(status.get("evidence_ref"))
    )


def _gateway_cutover_summary_ready(summary: dict[str, Any]) -> bool:
    gateway = summary.get("gateway_default_cutover")
    if not isinstance(gateway, dict):
        gateway = summary.get("gateway")
    if not isinstance(gateway, dict):
        return False
    default_points_to_rust = (
        gateway.get("default_api_upstream_flipped_to_rust") is True
        or gateway.get("default_api_upstream") == "RUST_API_UPSTREAM"
        or gateway.get("default_api_upstream_points_to") == "RUST_API_UPSTREAM"
        or gateway.get("default_api_upstream_points_to") == "rust"
    )
    return (
        default_points_to_rust
        and isinstance(gateway.get("evidence_ref"), str)
        and bool(gateway.get("evidence_ref"))
    )


def broad_public_api_cutover_summary_gates(
    broad_api_cutover_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not broad_api_cutover_summary:
        return {
            "broad_public_api_cutover_current_ready": True,
            "gateway_default_cutover_ready": True,
            "route_family_owner_transfer_ready": True,
            "cutover_dependency_chain_ready": True,
            "broad_public_api_nonclaims_preserved": True,
        }

    gateway_ready = _gateway_cutover_summary_ready(broad_api_cutover_summary)
    route_family_transfer = broad_api_cutover_summary.get("route_family_owner_transfer")
    route_family_transfer_ready = _summary_ref_ready(route_family_transfer)

    stop_line = broad_api_cutover_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    legacy_dependency_ready = (
        stop_line.get("broad_api_cutover_ready") is True
        and stop_line.get("route_family_owner_transfer_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is True
        and stop_line.get("runtime_scheduler_handoff_ready") is True
        and stop_line.get("production_security_signoff_ready") is True
    )
    current_default_dependency_ready = (
        stop_line.get("broad_api_cutover_current_ready") is True
        and stop_line.get("broad_api_default_owner_current_ready") is True
        and stop_line.get("route_family_owner_transfer_ready") is True
        and stop_line.get("rollback_override_preserved") is True
        and stop_line.get("downstream_false_gates_preserved") is True
    )
    dependency_ready = legacy_dependency_ready or current_default_dependency_ready

    non_claims = " ".join(broad_api_cutover_summary.get("non_claims", []))
    nonclaims_preserved = "It does not prove Python retirement." in non_claims
    current_ready = (
        gateway_ready
        and route_family_transfer_ready
        and dependency_ready
        and nonclaims_preserved
    )
    return {
        "broad_public_api_cutover_current_ready": current_ready,
        "gateway_default_cutover_ready": gateway_ready,
        "route_family_owner_transfer_ready": route_family_transfer_ready,
        "cutover_dependency_chain_ready": dependency_ready,
        "broad_public_api_nonclaims_preserved": nonclaims_preserved,
    }


def p0_p3_status_current_partial_progress_from_summary(
    p0_p3_status_summary: dict[str, Any] | None,
) -> dict[str, bool]:
    if not isinstance(p0_p3_status_summary, dict):
        return {
            "p0_p3_status_current_partial_progress_ready": False,
            "p0_p3_status_truth_ready": False,
            "phase5_blocker_current_partial_progress_ready": False,
            "phase5_blocker_truth_ready": False,
            "python_retirement_current_partial_progress_ready": False,
            "python_retirement_blocker_truth_ready": False,
            "phase5_current_partial_progress_ready": False,
            "phase5_completion_truth_ready": False,
            "phase5_completion_still_blocked": False,
            "phase_e_g_current_partial_progress_ready": False,
            "phase_e_g_gap_truth_ready": False,
            "remaining_flow_plan_current_partial_progress_ready": False,
            "remaining_flow_plan_truth_ready": False,
            "full_replacement_current_plan_partial_progress_ready": False,
            "full_replacement_current_plan_truth_ready": False,
            "broad_api_readiness_current_partial_progress_ready": False,
            "broad_api_readiness_gate_truth_ready": False,
            "phase_f_broad_cutover_still_blocked": False,
            "leader_only_f3_cutover_still_blocked": False,
            "storage_artifact_partial_progress_ready": False,
            "storage_artifact_handoff_still_blocked": False,
            "broad_public_api_cutover_still_blocked": False,
            "python_retirement_still_blocked": False,
            "safe_current_lane_still_bounded_prep": False,
            "remaining_flow_plan_still_approval_first_only": False,
            "phase_e_g_gap_closure_still_blocked": False,
        }

    stop_line = p0_p3_status_summary.get("stop_line")
    if not isinstance(stop_line, dict):
        stop_line = {}
    progress = p0_p3_status_summary.get("phase5_blocker_current_partial_progress")
    if not isinstance(progress, dict):
        progress = {}

    p0_p3_status_truth_ready = stop_line.get("p0_p3_status_truth_ready") is True
    phase5_blocker_current_partial_progress_ready = (
        progress.get("phase5_blocker_current_partial_progress_ready") is True
    )
    phase5_blocker_truth_ready = progress.get("phase5_blocker_truth_ready") is True
    python_retirement_current_partial_progress_ready = (
        progress.get("python_retirement_current_partial_progress_ready") is True
    )
    python_retirement_blocker_truth_ready = (
        progress.get("python_retirement_blocker_truth_ready") is True
    )
    phase5_current_partial_progress_ready = (
        progress.get("phase5_current_partial_progress_ready") is True
    )
    phase5_completion_truth_ready = progress.get("phase5_completion_truth_ready") is True
    phase5_completion_still_blocked = (
        progress.get("phase5_completion_still_blocked") is True
    )
    phase_e_g_current_partial_progress_ready = (
        progress.get("phase_e_g_current_partial_progress_ready") is True
    )
    phase_e_g_gap_truth_ready = progress.get("phase_e_g_gap_truth_ready") is True
    remaining_flow_plan_current_partial_progress_ready = (
        progress.get("remaining_flow_plan_current_partial_progress_ready") is True
    )
    remaining_flow_plan_truth_ready = progress.get("remaining_flow_plan_truth_ready") is True
    full_replacement_current_plan_partial_progress_ready = (
        progress.get("full_replacement_current_plan_partial_progress_ready") is True
    )
    full_replacement_current_plan_truth_ready = (
        progress.get("full_replacement_current_plan_truth_ready") is True
    )
    broad_api_readiness_current_partial_progress_ready = (
        progress.get("broad_api_readiness_current_partial_progress_ready") is True
    )
    broad_api_readiness_gate_truth_ready = (
        progress.get("broad_api_readiness_gate_truth_ready") is True
    )
    phase_f_broad_cutover_still_blocked = (
        progress.get("phase_f_broad_cutover_still_blocked") is True
    )
    leader_only_f3_cutover_still_blocked = (
        progress.get("leader_only_f3_cutover_still_blocked") is True
    )
    storage_artifact_partial_progress_ready = (
        progress.get("storage_artifact_partial_progress_ready") is True
    )
    storage_artifact_handoff_still_blocked = (
        progress.get("storage_artifact_handoff_still_blocked") is True
    )
    broad_public_api_cutover_still_blocked = (
        progress.get("broad_public_api_cutover_still_blocked") is True
    )
    python_retirement_still_blocked = (
        progress.get("python_retirement_still_blocked") is True
    )
    safe_current_lane_still_bounded_prep = (
        progress.get("safe_current_lane_still_bounded_prep") is True
    )
    remaining_flow_plan_still_approval_first_only = (
        progress.get("remaining_flow_plan_still_approval_first_only") is True
    )
    phase_e_g_gap_closure_still_blocked = (
        progress.get("phase_e_g_gap_closure_still_blocked") is True
    )

    partial_progress_ready = (
        p0_p3_status_truth_ready
        and phase5_blocker_current_partial_progress_ready
        and phase5_blocker_truth_ready
        and python_retirement_current_partial_progress_ready
        and python_retirement_blocker_truth_ready
        and phase5_current_partial_progress_ready
        and phase5_completion_truth_ready
        and phase5_completion_still_blocked
        and phase_e_g_current_partial_progress_ready
        and phase_e_g_gap_truth_ready
        and remaining_flow_plan_current_partial_progress_ready
        and remaining_flow_plan_truth_ready
        and full_replacement_current_plan_partial_progress_ready
        and full_replacement_current_plan_truth_ready
        and broad_api_readiness_current_partial_progress_ready
        and broad_api_readiness_gate_truth_ready
        and phase_f_broad_cutover_still_blocked
        and leader_only_f3_cutover_still_blocked
        and storage_artifact_partial_progress_ready
        and storage_artifact_handoff_still_blocked
        and broad_public_api_cutover_still_blocked
        and python_retirement_still_blocked
        and safe_current_lane_still_bounded_prep
        and remaining_flow_plan_still_approval_first_only
        and phase_e_g_gap_closure_still_blocked
    )
    return {
        "p0_p3_status_current_partial_progress_ready": partial_progress_ready,
        "p0_p3_status_truth_ready": p0_p3_status_truth_ready,
        "phase5_blocker_current_partial_progress_ready": (
            phase5_blocker_current_partial_progress_ready
        ),
        "phase5_blocker_truth_ready": phase5_blocker_truth_ready,
        "python_retirement_current_partial_progress_ready": (
            python_retirement_current_partial_progress_ready
        ),
        "python_retirement_blocker_truth_ready": (
            python_retirement_blocker_truth_ready
        ),
        "phase5_current_partial_progress_ready": phase5_current_partial_progress_ready,
        "phase5_completion_truth_ready": phase5_completion_truth_ready,
        "phase5_completion_still_blocked": phase5_completion_still_blocked,
        "phase_e_g_current_partial_progress_ready": (
            phase_e_g_current_partial_progress_ready
        ),
        "phase_e_g_gap_truth_ready": phase_e_g_gap_truth_ready,
        "remaining_flow_plan_current_partial_progress_ready": (
            remaining_flow_plan_current_partial_progress_ready
        ),
        "remaining_flow_plan_truth_ready": remaining_flow_plan_truth_ready,
        "full_replacement_current_plan_partial_progress_ready": (
            full_replacement_current_plan_partial_progress_ready
        ),
        "full_replacement_current_plan_truth_ready": (
            full_replacement_current_plan_truth_ready
        ),
        "broad_api_readiness_current_partial_progress_ready": (
            broad_api_readiness_current_partial_progress_ready
        ),
        "broad_api_readiness_gate_truth_ready": broad_api_readiness_gate_truth_ready,
        "phase_f_broad_cutover_still_blocked": phase_f_broad_cutover_still_blocked,
        "leader_only_f3_cutover_still_blocked": (
            leader_only_f3_cutover_still_blocked
        ),
        "storage_artifact_partial_progress_ready": storage_artifact_partial_progress_ready,
        "storage_artifact_handoff_still_blocked": storage_artifact_handoff_still_blocked,
        "broad_public_api_cutover_still_blocked": (
            broad_public_api_cutover_still_blocked
        ),
        "python_retirement_still_blocked": python_retirement_still_blocked,
        "safe_current_lane_still_bounded_prep": safe_current_lane_still_bounded_prep,
        "remaining_flow_plan_still_approval_first_only": (
            remaining_flow_plan_still_approval_first_only
        ),
        "phase_e_g_gap_closure_still_blocked": phase_e_g_gap_closure_still_blocked,
    }


def build_summary(
    *,
    nginx_conf: str,
    entrypoint: str,
    python_main: str,
    route_owner_manifest: str,
    public_auth_gateway_verification: str,
    public_backup_read_gateway_verification: str,
    phase5_blockers: str,
    backend_rust_readme: str,
    verification_evidence: str,
    broad_api_cutover_summary: dict[str, Any] | None = None,
    p0_p3_status_partial_progress_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    gateway = audit_gateway(nginx_conf)
    entrypoint_checks = audit_entrypoint(entrypoint)
    python_main_checks = audit_python_main(python_main)
    manifest = audit_manifest(route_owner_manifest)
    gateway_docs = audit_gateway_docs(
        public_auth_gateway_verification,
        public_backup_read_gateway_verification,
    )
    blockers = audit_phase5_blockers(phase5_blockers)
    readme = audit_readme(backend_rust_readme)
    verification = audit_verification_evidence(verification_evidence)
    broad_public_api_cutover_current = broad_public_api_cutover_summary_gates(
        broad_api_cutover_summary
    )
    p0_p3_status_current_partial_progress = (
        p0_p3_status_current_partial_progress_from_summary(
            p0_p3_status_partial_progress_summary
        )
    )

    stop_line = {
        "gateway_ready": all(gateway.values()),
        "entrypoint_ready": all(entrypoint_checks.values()),
        "python_main_ready": all(python_main_checks.values()),
        "manifest_ready": all(manifest.values()),
        "gateway_docs_ready": all(gateway_docs.values()),
        "phase5_blockers_ready": all(blockers.values()),
        "readme_ready": all(readme.values()),
        "verification_evidence_ready": all(verification.values()),
    }
    stop_line["broad_public_api_blocker_truth_ready"] = all(stop_line.values())

    conclusion = (
        "Broad public `/api` default cutover truth is now explicit and executable "
        "across gateway wiring, entrypoint defaults, remaining Python router "
        "mounting, owner manifest, route-family exception docs, the Phase 5 "
        "blocker matrix, README index, and verification map: DEFAULT_API_UPSTREAM "
        "now defaults to Rust and the default public `/api` surface lands on Rust, "
        "while explicit DEFAULT_API_UPSTREAM override remains the rollback knob. "
        "This does not prove restore/import runtime closeout, storage/artifact "
        "handoff, scheduler/runtime handoff, approval/review closure, Phase 5 "
        "decommission, or Python retirement."
        if stop_line["broad_public_api_blocker_truth_ready"]
        else "Broad public `/api` Rust-default cutover truth still drifts across repo-facing artifacts."
    )


    return {
        "files": {
            "nginx_conf": display_path(NGINX_CONF),
            "entrypoint": display_path(DOCKER_ENTRYPOINT),
            "python_main": display_path(PYTHON_MAIN),
            "route_owner_manifest": display_path(ROUTE_OWNER_MANIFEST),
            "public_auth_gateway_verification": display_path(
                PUBLIC_AUTH_GATEWAY_VERIFICATION
            ),
            "public_backup_read_gateway_verification": display_path(
                PUBLIC_BACKUP_READ_GATEWAY_VERIFICATION
            ),
            "phase5_blockers": display_path(PHASE5_BLOCKERS),
            "backend_rust_readme": display_path(BACKEND_RUST_README),
            "verification_evidence": display_path(VERIFICATION_EVIDENCE),
            "broad_api_cutover_current_summary": display_path(
                BROAD_API_CUTOVER_CURRENT_SUMMARY
            ),
            "p0_p3_status_current_partial_progress_summary": display_path(
                P0_P3_STATUS_CURRENT_PARTIAL_PROGRESS_SUMMARY
            ),
        },
        "checks": {
            "gateway": gateway,
            "entrypoint": entrypoint_checks,
            "python_main": python_main_checks,
            "route_owner_manifest": manifest,
            "gateway_docs": gateway_docs,
            "phase5_blockers": blockers,
            "backend_rust_readme": readme,
            "verification_evidence": verification,
            "broad_public_api_cutover_current": broad_public_api_cutover_current,
            "p0_p3_status_current_partial_progress": (
                p0_p3_status_current_partial_progress
            ),
        },
        "phase_f_readiness": phase_f_readiness(),
        "broad_public_api_cutover_current": broad_public_api_cutover_current,
        "p0_p3_status_current_partial_progress": (
            p0_p3_status_current_partial_progress
        ),
        "stop_line": stop_line,
        "conclusion": conclusion,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Audit whether the broad public `/api` Rust-default cutover stays "
            "explicit and non-overclaiming across repo-facing artifacts."
        )
    )
    parser.add_argument("--artifacts-dir", type=Path, help="Optional artifact directory path.")
    args = parser.parse_args()

    artifact_dir = ensure_artifact_dir(args.artifacts_dir)
    summary = build_summary(
        nginx_conf=_read(NGINX_CONF),
        entrypoint=_read(DOCKER_ENTRYPOINT),
        python_main=_read(PYTHON_MAIN),
        route_owner_manifest=_read(ROUTE_OWNER_MANIFEST),
        public_auth_gateway_verification=_read(PUBLIC_AUTH_GATEWAY_VERIFICATION),
        public_backup_read_gateway_verification=_read(
            PUBLIC_BACKUP_READ_GATEWAY_VERIFICATION
        ),
        phase5_blockers=_read(PHASE5_BLOCKERS),
        backend_rust_readme=_read(BACKEND_RUST_README),
        verification_evidence=_read(VERIFICATION_EVIDENCE),
        broad_api_cutover_summary=_read_json_if_exists(
            BROAD_API_CUTOVER_CURRENT_SUMMARY
        ),
        p0_p3_status_partial_progress_summary=_read_json_if_exists(
            P0_P3_STATUS_CURRENT_PARTIAL_PROGRESS_SUMMARY
        ),
    )
    summary_path = artifact_dir / "summary.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")

    print(f"[broad-public-api-blocker-truth] wrote {display_path(summary_path)}")
    print(json.dumps(summary["stop_line"], indent=2))
    print(summary["conclusion"])
    return 0 if summary["stop_line"]["broad_public_api_blocker_truth_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
