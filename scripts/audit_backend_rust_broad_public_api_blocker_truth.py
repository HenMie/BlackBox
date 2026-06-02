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
    / "p0-p3-after-phase5-blocker-broad-readiness-fields-v2"
    / "summary.json"
)

HYBRID_PUBLIC_ROUTE_EXCEPTIONS: tuple[dict[str, str], ...] = (
    {
        "route_family": "/api/v1/auth",
        "gateway_owner": "AUTH_API_UPSTREAM -> Rust by default",
        "owner_truth": "hybrid route-family; Python router remains rollback target",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/error-reports",
        "gateway_owner": "ERROR_REPORTS_API_UPSTREAM -> Rust by default",
        "owner_truth": "hybrid single create route; Python router remains rollback target and cleanup task owner",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/usage/tokens",
        "gateway_owner": "TOKEN_USAGE_API_UPSTREAM -> Rust by default",
        "owner_truth": "hybrid public token usage read/manual aggregate prefix; Python router remains rollback target",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/user-profiles",
        "gateway_owner": "RUST_API_UPSTREAM exact-prefix exception",
        "owner_truth": "hybrid user profile CRUD/default prefix; Python router remains rollback target",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/media metadata list",
        "gateway_owner": "RUST_API_UPSTREAM exact-match GET/OPTIONS exception",
        "owner_truth": "hybrid media metadata-list read only; Python owns upload/delete/file-serving and generated-image/storage runtime",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/providers/credentials CRUD + official validation",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex provider credential CRUD/official-validation exceptions",
        "owner_truth": "hybrid provider credential list/detail/create/delete/official-validation; prompt/model residual writes remain Python-owned; public model-preset validation and settings assignment PATCH are tracked on the model/settings Rust exception",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/prompts variables catalog",
        "gateway_owner": "RUST_API_UPSTREAM exact-match GET/OPTIONS exception",
        "owner_truth": "hybrid variable/template/scheme reads only; Python owns prompt templates/render-preview writes, prompt schemes writes, and model-preset CRUD writes; public model-preset validation and settings assignment PATCH are tracked on the model/settings Rust exception",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/model-presets + /api/v1/settings/models read/assignment",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/OPTIONS plus model-preset validation POST and settings assignment PATCH exceptions",
        "owner_truth": "hybrid model-preset/settings-model reads, model-preset validation POST, and settings assignment PATCH only; Python owns model-preset CRUD writes",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/data backup public-read GET family",
        "gateway_owner": "BACKUP_READ_API_UPSTREAM -> Rust by default",
        "owner_truth": "hybrid GET/read surface; Python remains rollback/storage target",
        "phase_f_status": "exception only; not broad cutover",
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
        "route_family": "/api/v1/characters memory-toggle writes",
        "gateway_owner": "RUST_API_UPSTREAM regex exception",
        "owner_truth": "hybrid memory-toggle write path only; Python router remains rollback/CRUD owner",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/characters list/detail + exact DELETE",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/DELETE/OPTIONS exception",
        "owner_truth": "hybrid character list/detail reads plus exact DELETE; Python router remains rollback/create-update owner",
        "phase_f_status": "exception only; not broad cutover",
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
        "route_family": "/api/v1/stickers CRUD/search/match except auto-tag",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex exceptions; auto-tag remains DEFAULT_API_UPSTREAM",
        "owner_truth": "hybrid sticker CRUD/search/match path only; Python router remains auto-tag and rollback owner",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/moments + /api/v1/diary read-only",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/OPTIONS exceptions",
        "owner_truth": "hybrid diary/moments read paths only; Python router remains generation/write/cron and rollback owner",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/conversations read-only",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/OPTIONS exceptions",
        "owner_truth": "hybrid conversation read paths only; Python router remains chat import/SSE/write/regeneration/branch-switch and rollback owner",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/memory GET reads + vector-clear DELETE",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/DELETE/OPTIONS vector-clear plus GET/OPTIONS read exceptions",
        "owner_truth": "hybrid memory vector/table-scheme/table-fill-scheme reads plus exact vector-clear DELETE; Python owns other CRUD/table-scheme/table-fill writes, rebuild/status/runtime, table_fill/all, and rollback",
        "phase_f_status": "exception only; not broad cutover",
    },
    {
        "route_family": "/api/v1/admin read plus system-settings PATCH, error-log delete, cleanup trigger, and task-default assignment",
        "gateway_owner": "RUST_API_UPSTREAM exact/regex GET/OPTIONS plus system-settings/task-default PATCH, error-log DELETE, and cleanup POST trigger exceptions",
        "owner_truth": "hybrid admin reads plus system-settings PATCH, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH; Python owns residual admin writes, admin model-preset validation, broad audit-write side effects, error-log cleanup worker/runtime, maintenance tasks, and rollback",
        "phase_f_status": "exception only; not broad cutover",
    },
)

REMAINING_PUBLIC_PYTHON_ROUTE_FAMILIES: tuple[dict[str, str], ...] = (
    {
        "route_family": "/api/v1/conversations chat import/SSE/writes",
        "python_router": "backend/app/routers/conversations.py; backend/app/routers/chat_import.py",
        "phase_f_batch": "F-C conversations/SSE/write residual after read-only exception",
    },
    {
        "route_family": "/api/v1/characters create/update residual except memory toggles",
        "python_router": "backend/app/routers/characters.py",
        "phase_f_batch": "F-C character writes remaining after read-only/list-detail and memory-toggle exceptions",
    },
    {
        "route_family": "/api/v1/memory CRUD/table-scheme/table-fill/rebuild/status/runtime except vector-clear DELETE",
        "python_router": "backend/app/routers/memory.py",
        "phase_f_batch": "F-D memory residual after GET read and vector-clear DELETE exceptions",
    },
    {
        "route_family": "/api/v1/model-presets CRUD writes",
        "python_router": "backend/app/routers/model_presets.py; backend/app/routers/model_config.py",
        "phase_f_batch": "F-B model-preset CRUD residual after validation/settings assignment exceptions",
    },
    {
        "route_family": "/api/v1/prompts",
        "python_router": "backend/app/routers/prompts.py",
        "phase_f_batch": "F-B model/prompt/provider CRUD residual after variables catalog exception",
    },
    {
        "route_family": "/api/v1/prompt-schemes",
        "python_router": "backend/app/routers/prompt_schemes.py",
        "phase_f_batch": "F-B model/prompt/provider CRUD",
    },
    {
        "route_family": "/api/v1/media upload/delete/file-serving + generated-image runtime",
        "python_router": "backend/app/routers/media.py",
        "phase_f_batch": "F-F media residual after metadata-list exception",
    },
    {
        "route_family": "/api/v1/admin write/cleanup residual",
        "python_router": "backend/app/routers/admin*.py; backend/app/services/error_log.py",
        "phase_f_batch": "F-G admin residual after read plus task-default assignment exception",
    },
    {
        "route_family": "/api/v1/moments generation/write/cron + /api/v1/diary generation/cron",
        "python_router": "backend/app/routers/moments.py; backend/app/routers/diary.py",
        "phase_f_batch": "residual cron-backed writes after read-only exceptions",
    },
)

PHASE_F_BLOCKED_BY: tuple[str, ...] = (
    "Phase E storage/artifact handoff is not complete",
    "runtime/scheduler ownership still remains partly Python",
    "route-owner / storage / shadow-review sign-offs remain pending",
    "remaining public route-family parity matrix is not approved",
    "DEFAULT_API_UPSTREAM and broad location /api/ still point to Python",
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
        "location ~ \"^/api/v1/data/export/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/download$\" {",
        "location ~ \"^/api/v1/data/jobs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location = /api/v1/error-reports {",
        "location ^~ /api/v1/usage/tokens/ {",
        "location ^~ /api/v1/user-profiles {",
        "location = /api/v1/media {",
        "location = /api/v1/providers/credentials {",
        "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/providers/credentials/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
        "location = /api/v1/prompts/variables {",
        "location = /api/v1/prompts/templates {",
        "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/prompts/templates/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/blocks$\" {",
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
        "location = /api/v1/moments/feed {",
        "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/interactions$\" {",
        "location = /api/v1/conversations {",
        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages$\" {",
        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches$\" {",
        "location = /api/v1/memory/table-schemes {",
        "location = /api/v1/memory/table-fill/schemes {",
        "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/page$\" {",
        "location ~ \"^/api/v1/memory/vectors/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        *ADMIN_READ_ONLY_LOCATION_LINES,
        "location ^~ /api/v1/auth/ {",
        "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/memory-toggles$\" {",
        "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries$\" {",
        "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/anniversaries/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
        "location /api/ {",
    }
    return {
        "keeps_default_public_api_upstream_python_scoped": _has_all(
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
            "location = /api/v1/admin/system-settings {",
            "location = /api/v1/admin/stats {",
            "location = /api/v1/admin/users {",
            "location ~ \"^/api/v1/admin/users/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/admin/model-presets {",
            "location ~ \"^/api/v1/admin/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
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
            "location = /api/v1/model-presets {",
            "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/validate$\" {",
            "location = /api/v1/settings/models {",
            "location ~ \"^/api/v1/settings/models/(main_chat|embedding|memory_query|memory_rerank|image_generation|vision|table_fill)$\" {",
            "location = /api/v1/characters {",
            "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/calendar/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/stickers/auto-tag {",
            "proxy_pass http://${DEFAULT_API_UPSTREAM};",
            "location = /api/v1/stickers/packs {",
            "location ~ \"^/api/v1/stickers/packs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/stickers/packs/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/stickers$\" {",
            "location ~ \"^/api/v1/stickers/stickers/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location = /api/v1/stickers/search {",
            "location = /api/v1/stickers/match {",
            "location = /api/v1/diary {",
            "location = /api/v1/diary/list {",
            "location = /api/v1/diary/dates {",
            "location = /api/v1/moments/feed {",
            "location ~ \"^/api/v1/moments/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/interactions$\" {",
            "location = /api/v1/conversations {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages$\" {",
            "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/branches$\" {",
            "location = /api/v1/memory/table-schemes {",
            "location = /api/v1/memory/table-fill/schemes {",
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
                    "location = /api/v1/prompts/variables {",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/media {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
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
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/model-presets/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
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
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/characters/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|DELETE|OPTIONS)$) {",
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
                _location_has_proxy(
                    nginx_conf,
                    "location = /api/v1/stickers/auto-tag {",
                    "proxy_pass http://${DEFAULT_API_UPSTREAM};",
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
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(
                        nginx_conf,
                        "location ~ \"^/api/v1/conversations/[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}/messages$\" {",
                    ),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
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
                    _location_block(nginx_conf, "location = /api/v1/memory/table-schemes {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
                    "return 418;",
                    "proxy_pass http://${RUST_API_UPSTREAM};",
                ),
                _has_all(
                    _location_block(nginx_conf, "location = /api/v1/memory/table-fill/schemes {"),
                    "error_page 418 = @default_api_upstream;",
                    "if ($request_method !~ ^(GET|OPTIONS)$) {",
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
        "keeps_default_public_api_upstream_on_python": _has_all(
            normalized,
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export TOKEN_USAGE_API_UPSTREAM="${TOKEN_USAGE_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export BACKUP_READ_API_UPSTREAM="${BACKUP_READ_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export ERROR_REPORTS_API_UPSTREAM="${ERROR_REPORTS_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'default_api_upstream="blackbox-api:${PYTHON_API_PORT:-8000}"',
        )
        or _has_all(
            normalized,
            'export DEFAULT_API_UPSTREAM="${DEFAULT_API_UPSTREAM:-$default_api_upstream}"',
            'export AUTH_API_UPSTREAM="${AUTH_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export TOKEN_USAGE_API_UPSTREAM="${TOKEN_USAGE_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export BACKUP_READ_API_UPSTREAM="${BACKUP_READ_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'export ERROR_REPORTS_API_UPSTREAM="${ERROR_REPORTS_API_UPSTREAM:-$RUST_API_UPSTREAM}"',
            'default_api_upstream="127.0.0.1:${PYTHON_API_PORT:-8000}"',
        ),
    }


def audit_python_main(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    return {
        "keeps_python_public_router_mounts_active": _has_all(
            normalized,
            "app.include_router(auth.router)",
            "app.include_router(backup.router)",
            "app.include_router(conversations.router)",
            "app.include_router(media.router)",
            "app.include_router(memory.router)",
            "app.include_router(prompts.router)",
            "app.include_router(model_presets.router)",
        ),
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
    character_read_row = next(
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
        if "/api/v1/stickers` CRUD/search/match except auto-tag" in row["Route prefix / domain"]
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
        if "backup public-read GET family" in row["Route prefix / domain"]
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
    return {
        "keeps_default_rule_python_until_explicit_approval": _has_all(
            normalized,
            "Until a domain is explicitly approved for migration:",
            "- traffic owner = Python",
            "- storage/artifact owner = Python",
            "- rollback target = Python",
        ),
        "keeps_auth_and_backup_rows_as_exceptions_only": (
            auth_row["Traffic owner"] == "hybrid (gateway default → Rust)"
            and backup_read_row["Traffic owner"] == "hybrid (gateway default → Rust)"
            and export_trigger_row["Traffic owner"] == "hybrid (gateway exact-match → Rust)"
            and backup_trigger_row["Traffic owner"] == "hybrid (gateway exact-match → Rust)"
            and restore_trigger_row["Traffic owner"] == "hybrid (gateway exact-match → Rust)"
            and error_reports_row["Traffic owner"] == "hybrid (gateway exact-match → Rust)"
            and token_usage_row["Traffic owner"] == "hybrid (gateway prefix → Rust)"
            and user_profiles_row["Traffic owner"] == "hybrid (gateway prefix → Rust)"
            and media_row["Traffic owner"] == "hybrid (gateway exact-match GET/OPTIONS → Rust)"
            and provider_credentials_row["Traffic owner"]
            == "hybrid (gateway exact/regex → Rust for provider credential CRUD/official-validation)"
            and prompt_variables_row["Traffic owner"]
            == "hybrid (gateway exact/regex GET/OPTIONS → Rust)"
            and model_settings_row["Traffic owner"]
            == "hybrid (gateway exact/regex GET/OPTIONS plus validation POST → Rust)"
            and character_read_row["Traffic owner"]
            == "hybrid (gateway exact/regex GET/DELETE/OPTIONS → Rust)"
            and calendar_month_row["Traffic owner"]
            == "hybrid (gateway regex GET/OPTIONS → Rust)"
            and stickers_row["Traffic owner"]
            == "hybrid (gateway exact/regex → Rust; auto-tag exact → Python)"
            and moments_row["Traffic owner"]
            == "hybrid (gateway exact/regex GET/OPTIONS → Rust for feed/interactions reads)"
            and diary_row["Traffic owner"]
            == "hybrid (gateway exact GET/OPTIONS → Rust for diary reads)"
            and conversation_row["Traffic owner"]
            == "hybrid (gateway exact/regex GET/OPTIONS → Rust)"
            and memory_row["Traffic owner"]
            == "hybrid (gateway exact/regex GET/DELETE/OPTIONS vector-clear pilot + GET/OPTIONS reads → Rust)"
            and memory_row["Rollback target"] == "Python"
            and memory_row["Storage / artifact owner"] == "Python"
            and memory_row["DB write owner"].startswith("Rust owns exact `DELETE /api/v1/memory/vectors/{character_id}`")
            and any(
                "/api/v1/calendar` anniversary write routes" in row["Route prefix / domain"]
                and row["Traffic owner"] == "hybrid (gateway regex → Rust)"
                and row["Rollback target"] == "Python"
                and row["Storage / artifact owner"] == "n/a"
                for row in rows
            )
            and auth_row["Rollback target"] == "Python"
            and error_reports_row["Rollback target"] == "Python"
            and token_usage_row["Rollback target"] == "Python"
            and user_profiles_row["Rollback target"] == "Python"
            and media_row["Rollback target"] == "Python"
            and provider_credentials_row["Rollback target"] == "Python"
            and prompt_variables_row["Rollback target"] == "Python"
            and model_settings_row["Rollback target"] == "Python"
            and character_read_row["Rollback target"] == "Python"
            and calendar_month_row["Rollback target"] == "Python"
            and stickers_row["Rollback target"] == "Python"
            and moments_row["Rollback target"] == "Python"
            and diary_row["Rollback target"] == "Python"
            and conversation_row["Rollback target"] == "Python"
            and backup_read_row["Rollback target"] == "Python"
            and export_trigger_row["Rollback target"] == "Python"
            and backup_trigger_row["Rollback target"] == "Python"
            and restore_trigger_row["Rollback target"] == "Python"
            and export_trigger_row["Storage / artifact owner"] == "Python"
            and backup_trigger_row["Storage / artifact owner"] == "Python"
            and restore_trigger_row["Storage / artifact owner"] == "Python"
            and error_reports_row["Storage / artifact owner"] == "n/a"
            and token_usage_row["Storage / artifact owner"] == "n/a"
            and user_profiles_row["Storage / artifact owner"] == "n/a"
            and media_row["Storage / artifact owner"].startswith("Python")
            and provider_credentials_row["Storage / artifact owner"] == "Python"
            and provider_credentials_row["DB write owner"].startswith("hybrid (Rust for provider credential")
            and prompt_variables_row["Storage / artifact owner"] == "n/a"
            and model_settings_row["Storage / artifact owner"] == "n/a"
            and character_read_row["Storage / artifact owner"] == "n/a"
            and calendar_month_row["Storage / artifact owner"] == "n/a"
            and stickers_row["Storage / artifact owner"] == "Python"
            and moments_row["Storage / artifact owner"] == "n/a"
            and diary_row["Storage / artifact owner"] == "n/a"
            and conversation_row["Storage / artifact owner"] == "Python"
            and conversation_row["DB write owner"].startswith("Python for conversation/message writes")
            and memory_row["Job emitter owner"].startswith("Python for public rebuild/status/table_fill/all")
            and _has_all(
                memory_row["Evidence"],
                "GET/DELETE/OPTIONS /api/v1/memory/vectors/{character_id}",
                "GET/OPTIONS /api/v1/memory/vectors/{character_id}/page",
                "GET/OPTIONS /api/v1/memory/vectors/{character_id}/{vector_id}",
                "GET/OPTIONS /api/v1/memory/table-schemes",
                "GET/OPTIONS /api/v1/memory/table-fill/schemes",
                "non-allowed-method fallback to `DEFAULT_API_UPSTREAM`",
                "only vector-clear DELETE is Rust-owned among memory writes",
                "memory CRUD/table-scheme/table-fill/rebuild/status/runtime and broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
                "without widening into memory CRUD/table-scheme/table-fill writes",
                "broad `/api` cutover",
                "Python retirement",
            )
            and admin_row["Traffic owner"]
            == "hybrid (gateway exact/regex GET/OPTIONS plus system-settings/task-default PATCH, error-log DELETE, and cleanup POST trigger → Rust)"
            and admin_row["DB write owner"].startswith("Rust for admin reads, system-settings PATCH, error-log delete, and task-default assignment PATCH")
            and admin_row["Job emitter owner"]
            == "Rust for error-log cleanup trigger enqueue; Python where admin maintenance worker/runtime tasks execute"
            and admin_row["Rollback target"] == "Python"
            and admin_row["Storage / artifact owner"] == "Python"
        )
        and _has_all(
            auth_row["Evidence"],
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "without widening auth hybrid into broad `/api` owner flip",
        )
        and _has_all(
            backup_read_row["Evidence"],
            "broader `/api/` default remains on `DEFAULT_API_UPSTREAM`",
            "without widening into POST/download/file-serving cutover",
        )
        and _has_all(
            error_reports_row["Evidence"],
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "without widening into long-tail CRUD cutover",
            "admin/error-log cleanup worker ownership",
        )
        and _has_all(
            token_usage_row["Evidence"],
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "without widening into conversations/chat ownership",
            "scheduler ownership",
        )
        and _has_all(
            user_profiles_row["Evidence"],
            "broader public `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "without widening into calendar/remaining sticker auto-tag and storage/character CRUD beyond memory toggles/prompt/model route-family cutover",
            "conversations/chat ownership",
        )
        and _has_all(
            media_row["Evidence"],
            "GET/OPTIONS /api/v1/media",
            "non-GET/OPTIONS fallback to `DEFAULT_API_UPSTREAM`",
            "`/api/v1/media/{media_id}` file-serving",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into upload/delete/file-serving, generated-image storage, storage/artifact owner handoff, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            provider_credentials_row["Evidence"],
            "GET/POST/OPTIONS /api/v1/providers/credentials",
            "GET/DELETE/OPTIONS /api/v1/providers/credentials/{credential_id}",
            "POST/OPTIONS /api/v1/providers/credentials/{credential_id}/validate",
            "non-matching methods falling back to `DEFAULT_API_UPSTREAM`",
            "provider credential validation uses stored credentials with `base_url=None`",
            "model-preset CRUD writes",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into model-preset CRUD write ownership, prompt/model/settings writes, broad `/api` cutover, storage/artifact ownership, or Python retirement",
        )
            and _has_all(
                prompt_variables_row["Evidence"],
                "GET/OPTIONS /api/v1/prompts/variables",
                "GET/OPTIONS /api/v1/prompts/templates",
                "GET/OPTIONS /api/v1/prompts/templates/{template_id}",
                "GET/OPTIONS /api/v1/prompt-schemes",
                "GET/OPTIONS /api/v1/prompt-schemes/{scheme_id}",
                "non-GET/OPTIONS fallback to `DEFAULT_API_UPSTREAM`",
                "`/api/v1/prompts/render-preview`",
                "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
                "without widening into prompt template CRUD write ownership, render-preview/token truth, prompt-scheme write ownership, model-preset CRUD write ownership, settings assignment full ownership, broad `/api` cutover, or Python retirement",
        )

        and _has_all(
            model_settings_row["Evidence"],
            "GET/OPTIONS /api/v1/model-presets",
            "GET/OPTIONS /api/v1/model-presets/{preset_id}",
            "GET/OPTIONS /api/v1/settings/models",
            "GET/PATCH/OPTIONS /api/v1/settings/models/{task_type}",
            "non-matching methods falling back to `DEFAULT_API_UPSTREAM`",
            "POST/OPTIONS /api/v1/model-presets/{preset_id}/validate",
            "GET/PATCH/OPTIONS /api/v1/settings/models/{task_type}",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into model-preset CRUD write gateway ownership, settings assignment full settings ownership, prompt template CRUD, prompt-scheme production ownership, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            character_read_row["Evidence"],
            "GET/OPTIONS /api/v1/characters",
            "GET/DELETE/OPTIONS /api/v1/characters/{character_id}",
            "non-allowed-method fallback to `DEFAULT_API_UPSTREAM`",
            "character create/update",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into character create/update ownership, memory-write side effects beyond DB cascade, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            calendar_month_row["Evidence"],
            "GET/OPTIONS /api/v1/calendar/{character_id}",
            "non-GET/OPTIONS fallback to `DEFAULT_API_UPSTREAM`",
            "anniversary writes use their own regex exceptions",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into Vision auto-tag runtime ownership, MediaAsset storage/artifact ownership transfer, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            stickers_row["Evidence"],
            "/api/v1/stickers/packs",
            "/api/v1/stickers/packs/{pack_id}/stickers",
            "/api/v1/stickers/stickers/{sticker_id}",
            "GET/OPTIONS `/api/v1/stickers/search`",
            "GET/OPTIONS `/api/v1/stickers/match`",
            "exact `/api/v1/stickers/auto-tag` stays on `DEFAULT_API_UPSTREAM`",
            "broader `/api/` remains on `DEFAULT_API_UPSTREAM`",
            "without widening into Vision auto-tag runtime ownership, MediaAsset storage/artifact ownership transfer, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            moments_row["Evidence"],
            "GET/OPTIONS /api/v1/moments/feed",
            "GET/OPTIONS /api/v1/moments/{moment_id}/interactions",
            "non-GET/OPTIONS fallback to `DEFAULT_API_UPSTREAM`",
            "`POST /api/v1/moments/{moment_id}/like`",
            "`POST /api/v1/moments/{moment_id}/comment`",
            "`POST /api/v1/moments/generate`",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into like/comment/generate ownership, scheduler/cron ownership, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            diary_row["Evidence"],
            "GET/OPTIONS /api/v1/diary",
            "GET/OPTIONS /api/v1/diary/list",
            "GET/OPTIONS /api/v1/diary/dates",
            "non-GET/OPTIONS fallback to `DEFAULT_API_UPSTREAM`",
            "`POST /api/v1/diary/generate`",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into diary generation ownership, scheduler/cron ownership, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            conversation_row["Evidence"],
            "GET/OPTIONS /api/v1/conversations",
            "GET/OPTIONS /api/v1/conversations/{conversation_id}",
            "GET/OPTIONS /api/v1/conversations/{conversation_id}/messages",
            "GET/OPTIONS /api/v1/conversations/{conversation_id}/branches",
            "non-GET/OPTIONS fallback to `DEFAULT_API_UPSTREAM`",
            "chat import, SSE, message write/regeneration, branch switching, and conversation writes remain on `DEFAULT_API_UPSTREAM`",
            "without widening into conversation POST ownership, chat import, SSE event ownership, message send/write/regeneration ownership, branch-switch mutation, gateway-routed message PATCH/DELETE/delete-from/message regenerate ownership, or gateway-routed conversation CRUD write transfer, cleanup ownership transfer, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            admin_row["Evidence"],
            "GET/PATCH/OPTIONS /api/v1/admin/system-settings",
            "GET/DELETE/OPTIONS /api/v1/admin/error-logs",
            "POST/OPTIONS /api/v1/admin/error-logs/cleanup",
            "/api/v1/admin/error-logs/{error_id}",
            "non-allowed-method fallback to `DEFAULT_API_UPSTREAM`",
            "admin user create/update/delete",
            "admin model-preset writes/validation",
            "error-log cleanup",
            "broader `/api/` remain on `DEFAULT_API_UPSTREAM`",
            "without widening into broad admin user/model/settings write ownership, broad admin audit-write transfer, error-log cleanup worker/runtime, admin/auth boundary merge, broad `/api` cutover, or Python retirement",
        )
        and _has_all(
            export_trigger_row["Evidence"],
            "broader `/api/` default remains on `DEFAULT_API_UPSTREAM`",
            "without widening into broad `/api` cutover or storage/artifact owner handoff",
        )
        and _has_all(
            backup_trigger_row["Evidence"],
            "broader `/api/` default remains on `DEFAULT_API_UPSTREAM`",
            "without widening into broad `/api` cutover or storage/artifact owner handoff",
        )
        and _has_all(
            restore_trigger_row["Evidence"],
            "broader `/api/` default remains on `DEFAULT_API_UPSTREAM`",
            "without widening into broad `/api` cutover, restore execution handoff, import/status closeout handoff, or storage/artifact owner handoff",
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
            "does **not** prove broad public `/api` cutover",
            "Rolling auth back by changing `AUTH_API_UPSTREAM` should leave the broader `DEFAULT_API_UPSTREAM` public `/api/` default unchanged.",
        )
        and _has_all(
            backup,
            "broader `location /api/` still points to `DEFAULT_API_UPSTREAM`",
            "does **not** prove broad public `/api` cutover",
            "`BACKUP_READ_API_UPSTREAM` should leave the broader `DEFAULT_API_UPSTREAM` public `/api/` default unchanged",
        ),
    }


def audit_phase5_blockers(content: str) -> dict[str, bool]:
    rows = _table_rows(content, "## Current blocker matrix")
    broad_row = next(
        row
        for row in rows
        if row["Blocker"] == "Broad public `/api` route ownership still lands on Python"
    ) if any(
        row["Blocker"] == "Broad public `/api` route ownership still lands on Python"
        for row in rows
    ) else None
    truthful_statement = _normalize(_section(content, "## Truthful current statement"))
    if broad_row is None:
        return {
            "keeps_broad_public_api_blocker_row_explicit": False,
            "keeps_broad_public_api_blocker_narrow_from_hybrid_exceptions": False,
        }
    return {
        "keeps_broad_public_api_blocker_row_explicit": _has_all(
            broad_row["Current ownership truth"],
            "default public traffic owner",
            "gateway default/prefix/exact-match → Rust hybrid exceptions",
            "narrow backup public-read GET family",
            "token usage public read/manual aggregate prefix",
            "calendar anniversary write regex exception",
            "calendar month/festival GET/OPTIONS regex exception",
            "sticker CRUD/search/match exact/regex exceptions",
            "sticker CRUD/search/match exact/regex exceptions with auto-tag Python fallback",
            "diary/moments read-only exact/regex GET/OPTIONS exceptions",
            "conversation read-only exact/regex GET/OPTIONS exceptions",
            "character memory-toggle regex exception",
            "character list/detail exact/regex GET/OPTIONS plus exact DELETE exceptions",
            "provider credential list/detail/create/delete/official-validation exact/regex exceptions",
            "model-preset/settings-model exact/regex GET/OPTIONS plus settings assignment PATCH exceptions",
            "admin GET/OPTIONS exact/regex plus task-default PATCH exception",
            "exact backup/export/restore trigger exceptions",
        )
        and _has_all(
            broad_row["Exact repo evidence"],
            "backend/app/main.py",
            "nginx.conf",
            "docker-entrypoint.sh",
            "docs/backend-rust/route-owner-manifest-v0.md",
            "docs/backend-rust/public-auth-gateway-verification.md",
            "docs/backend-rust/public-backup-read-gateway-verification.md",
            "scripts/audit_backend_rust_broad_public_api_blocker_truth.py",
        )
        and _has_all(
            broad_row["Why Phase 5 is still blocked"],
            "Rust has not taken broad public route ownership",
            "Python cannot be retired",
        )
        and _has_all(
            truthful_statement,
            "default public `/api` gateway surface still lands on Python",
            "route-family-specific exceptions only",
        ),
        "keeps_broad_public_api_blocker_narrow_from_hybrid_exceptions": _has_all(
            truthful_statement,
            "The auth route-family is materially in hybrid operation, but still has Python rollback dependency and lacks final retirement proof",
            "Rust now serves the narrow public `/api/v1/data` backup public-read GET",
            "Rust now serves the public `/api/v1/usage/tokens/*` read/manual aggregate prefix as a rollback-scoped exception",
            "exact export trigger/download plus exact backup/restore triggers remain route-family-specific exceptions",
            "calendar anniversary write routes now land on Rust as a rollback-scoped regex exception",
            "calendar month/festival GET/OPTIONS reads now land on Rust as a rollback-scoped read-only exception",
            "sticker CRUD/search/match routes now land on Rust as rollback-scoped exact/regex exceptions while auto-tag remains Python-owned",
            "diary/moments GET/OPTIONS reads now land on Rust as rollback-scoped read-only exceptions",
            "conversation GET/OPTIONS reads now land on Rust as rollback-scoped read-only exceptions",
            "memory GET/OPTIONS reads plus exact vector-clear DELETE now land on Rust as rollback-scoped hybrid exceptions",
            "character memory-toggle writes now land on Rust as a rollback-scoped regex exception",
            "character list/detail GET/OPTIONS plus exact DELETE now land on Rust as rollback-scoped read-only exceptions",
            "provider credential list/detail/create/delete/official-validation now lands on Rust as a rollback-scoped exception",
            "prompt variables/templates/schemes GET/OPTIONS reads now land on Rust as rollback-scoped read-only exceptions",
            "model-preset/settings-model GET/OPTIONS reads plus settings assignment PATCH now land on Rust as rollback-scoped exceptions",
            "admin GET/OPTIONS reads plus the system-settings PATCH, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH now land on Rust as rollback-scoped exceptions",
            "memory GET/OPTIONS reads plus exact vector-clear DELETE now land on Rust as rollback-scoped hybrid exceptions",
            "route-family-specific confidence only",
        ),
    }


def audit_readme(content: str) -> dict[str, bool]:
    normalized = _normalize(content)
    execution_addendum = _normalize(_section(content, "## Current execution addendum"))
    return {
        "indexes_broad_public_api_blocker_truth_audit": _has_all(
            execution_addendum,
            "`audit_backend_rust_broad_public_api_blocker_truth.py`",
            "`nginx.conf`",
            "`docker-entrypoint.sh`",
            "`backend/app/main.py`",
            "`route-owner-manifest-v0.md`",
            "`public-auth-gateway-verification.md`",
            "`public-backup-read-gateway-verification.md`",
            "the broad public `/api` Python-default stop-line stays executable",
        ),
        "keeps_broad_public_api_nonclaims_explicit": _has_all(
            normalized,
            "Treat the auth hybrid evidence as route-family-specific confidence only, not as approval for broader route-owner expansion or broad public `/api` cutover.",
            "The auth hybrid truth audit is **not** broad public `/api` cutover",
            "The backup public-read hybrid truth audit is **not** broad public `/api` cutover",
            "`audit_backend_rust_broad_public_api_blocker_truth.py` now also emits the current Phase F readiness matrix directly",
            "Phase F broad cutover remains `phase_f_broad_cutover_ready=false`",
            "F3 broad `/api` owner flip is not leader-allowed now",
            "Remaining public route-family work should stay in matrix/parity/rollback prep",
            "P0-P3 status current partial-progress context",
            "phase5_blocker_current_partial_progress",
            "broad_api_readiness_current_partial_progress_ready=true",
            "broad_api_readiness_gate_truth_ready=true",
            "phase_f_broad_cutover_still_blocked=true",
            "leader_only_f3_cutover_still_blocked=true",
            "broad public `/api`, storage/artifact ownership handoff, and Python retirement remain blocked",
        ),
    }


def audit_verification_evidence(content: str) -> dict[str, bool]:
    section = _normalize(_section(content, "## Broad public `/api` blocker truth audit"))
    return {
        "indexes_broad_public_api_blocker_truth_command": _has_all(
            section,
            "python3 scripts/audit_backend_rust_broad_public_api_blocker_truth.py --artifacts-dir .omx/artifacts/broad-public-api-blocker-truth-audit",
            "nginx.conf",
            "docker-entrypoint.sh",
            "backend/app/main.py",
            "route-owner-manifest-v0.md",
            "public-auth-gateway-verification.md",
            "public-backup-read-gateway-verification.md",
            "phase5-decommission-blockers-20260329.md",
            "calendar anniversary write regex exception",
            "calendar month/festival GET/OPTIONS regex exception",
            "character memory-toggle regex exception",
            "character list/detail exact/regex GET/OPTIONS plus exact DELETE exceptions",
            "diary/moments read-only exact/regex GET/OPTIONS exceptions",
            "conversation read-only exact/regex GET/OPTIONS exceptions",
            "memory GET/DELETE/OPTIONS vector-clear plus GET/OPTIONS read exact/regex exceptions",
            "admin GET/OPTIONS exact/regex plus task-default PATCH exception",
            "exact export trigger/download",
            "exact backup/restore triggers",
            "remaining public route-family matrix and parity/rollback prep",
            "P0-P3 status current partial-progress context",
            "phase5_blocker_current_partial_progress",
            "broad_api_readiness_current_partial_progress_ready=true",
            "broad_api_readiness_gate_truth_ready=true",
            "phase_f_broad_cutover_still_blocked=true",
            "leader_only_f3_cutover_still_blocked=true",
            "broad public `/api`, storage/artifact ownership handoff, and Python retirement remain blocked",
        ),
        "keeps_broad_public_api_verification_nonclaims_explicit": _has_all(
            section,
            "does **not** prove broad public `/api` cutover",
            "does **not** prove auth retirement",
            "does **not** prove backup/export/restore write ownership handoff",
            "does **not** prove storage/artifact ownership handoff",
            "does **not** prove Phase 5 decommission",
            "does **not** prove Python retirement",
        ),
    }


def phase_f_readiness() -> dict[str, Any]:
    return {
        "phase_f_broad_cutover_ready": False,
        "leader_only_f3_cutover_allowed_now": False,
        "current_default_public_api_owner": "Python via DEFAULT_API_UPSTREAM",
        "safe_current_phase_f_lane": (
            "F1/F2/F4 prep only: route-family matrix, parity coverage, and "
            "rollback evidence; do not run F3 broad /api owner flip"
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
            "broad_public_api_cutover_current_ready": False,
            "gateway_default_cutover_ready": False,
            "route_family_owner_transfer_ready": False,
            "cutover_dependency_chain_ready": False,
            "broad_public_api_nonclaims_preserved": False,
        }

    gateway_ready = _gateway_cutover_summary_ready(broad_api_cutover_summary)
    route_family_transfer = broad_api_cutover_summary.get("route_family_owner_transfer")
    route_family_transfer_ready = _summary_ref_ready(route_family_transfer)

    stop_line = broad_api_cutover_summary.get("stop_line", {})
    if not isinstance(stop_line, dict):
        stop_line = {}
    dependency_ready = (
        stop_line.get("broad_api_cutover_ready") is True
        and stop_line.get("route_family_owner_transfer_ready") is True
        and stop_line.get("storage_artifact_handoff_ready") is True
        and stop_line.get("runtime_scheduler_handoff_ready") is True
        and stop_line.get("production_security_signoff_ready") is True
    )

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
        "Broad public `/api` blocker truth is now explicit and executable across "
        "gateway wiring, entrypoint defaults, Python router mounting, owner "
        "manifest, route-family exception docs, the Phase 5 blocker matrix, "
        "README index, and verification map: the default public `/api` surface "
        "still lands on Python while auth, token usage read/manual aggregate, "
        "diary/moments read-only GET/OPTIONS, conversation read-only GET/OPTIONS, media metadata-list GET/OPTIONS, provider credential list/detail/create/delete/official-validation, prompt variables/templates/schemes GET/OPTIONS, admin GET/OPTIONS read plus system-settings PATCH, error-log DELETE, cleanup trigger POST, and task-default assignment PATCH, backup public-read, exact export trigger/download, and exact backup/restore triggers remain narrow hybrid "
        "exceptions only."
        if stop_line["broad_public_api_blocker_truth_ready"]
        else "Broad public `/api` blocker truth still drifts across repo-facing artifacts."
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
            "Audit whether the broad public `/api` Python-default blocker stays "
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
