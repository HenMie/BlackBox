#!/usr/bin/env python3
"""BlackBox EvoLoop — Mechanical Golden Principles & Architectural Invariants Scanner.

Pure Python 3 standard library. Deterministic, fast (<2s), read-only.
Checks security, cross-layer contract, concurrency, accessibility contrast,
platform-boundary, i18n, and CI/Docker invariants across Rust, iOS, and Web.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class InvariantResult:
    id: str
    island: str
    severity: str  # P0 | P1 | P2
    passed: bool
    summary: str
    evidence: list[str]


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""


def _strip_code_comments(text: str) -> str:
    """Strip // line comments and /* ... */ block comments while preserving string/char/raw literals."""
    pattern = re.compile(
        r'\br(#*)"[\s\S]*?"\1|"(?:\\[\s\S]|[^"\\])*"|\'(?:\\.|[^\'\\\n])\'|//[^\n]*|/\*[\s\S]*?\*/'
    )
    return pattern.sub(
        lambda m: "" if (m.group(0).startswith("//") or m.group(0).startswith("/*")) else m.group(0),
        text,
    )


def _eval_rust_const_usize(code: str, name: str, env: dict[str, int] | None = None) -> int | None:
    """Safely evaluate simple Rust `const NAME: usize = <int/const expr>;` (+ and * only)."""
    m = re.search(rf"\bconst\s+{re.escape(name)}\s*:\s*usize\s*=\s*([^;]+);", code)
    if not m:
        return None
    expr = m.group(1)
    env_map = env or {}
    total = 0
    for add_part in expr.split("+"):
        prod = 1
        for factor in add_part.split("*"):
            tok = factor.strip()
            if not tok:
                return None
            if tok in env_map:
                prod *= env_map[tok]
            elif tok.replace("_", "").isdigit():
                prod *= int(tok.replace("_", ""))
            else:
                return None
        total += prod
    return total


def _extract_yaml_service_block(compose_text: str, service_name: str) -> str:
    m = re.search(
        rf"^  {re.escape(service_name)}:\s*\n([\s\S]*?)(?=^(?:  )?[a-zA-Z0-9_-]+:|\Z)",
        compose_text,
        re.M,
    )
    return m.group(0) if m else ""


def _canonical_json_sha256(path: Path) -> str | None:
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    canonical = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _flatten_json_keys(obj: Any, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            if isinstance(v, dict):
                out.update(_flatten_json_keys(v, key))
            else:
                out[key] = v
    return out


def _parse_hex_rgb(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.strip().lstrip("#")
    if len(h) == 6:
        return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)
    raise ValueError(f"Unsupported hex color: {hex_str}")


def _load_xcasset_color(assets_dir: Path, name: str) -> dict[str, tuple[float, float, float, float]]:
    """Return {'light': (r,g,b,a), 'dark': (r,g,b,a)} from an Xcode colorset."""
    contents = assets_dir / f"{name}.colorset" / "Contents.json"
    if not contents.exists():
        return {}
    data = json.loads(_read_text(contents))
    out: dict[str, tuple[float, float, float, float]] = {}
    for entry in data.get("colors", []):
        appearances = entry.get("appearances", [])
        # Skip high-contrast overrides for base AA measurement
        if any(a.get("appearance") == "contrast" for a in appearances):
            continue
        is_dark = any(
            a.get("appearance") == "luminosity" and a.get("value") == "dark"
            for a in appearances
        )
        comp = entry.get("color", {}).get("components", {})
        if not comp:
            continue
        def _val(v: str) -> float:
            s = str(v).strip()
            if s.startswith("0x") or s.startswith("0X"):
                return int(s, 16) / 255.0
            f = float(s)
            return f / 255.0 if f > 1.0 else f
        rgba = (
            _val(comp.get("red", "0")),
            _val(comp.get("green", "0")),
            _val(comp.get("blue", "0")),
            _val(comp.get("alpha", "1")),
        )
        out["dark" if is_dark else "light"] = rgba
    return out


def _alpha_composite(
    fg: tuple[float, float, float, float], bg: tuple[float, float, float, float]
) -> tuple[float, float, float]:
    a = fg[3]
    return (
        fg[0] * a + bg[0] * (1.0 - a),
        fg[1] * a + bg[1] * (1.0 - a),
        fg[2] * a + bg[2] * (1.0 - a),
    )


def _rel_luminance(rgb: tuple[float, float, float]) -> float:
    def _lin(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else math.pow((c + 0.055) / 1.055, 2.4)
    return 0.2126 * _lin(rgb[0]) + 0.7152 * _lin(rgb[1]) + 0.0722 * _lin(rgb[2])


def _contrast_ratio(rgb1: tuple[float, float, float], rgb2: tuple[float, float, float]) -> float:
    l1 = _rel_luminance(rgb1)
    l2 = _rel_luminance(rgb2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def check_platform_boundaries(repo: Path) -> list[InvariantResult]:
    results: list[InvariantResult] = []

    # 1. Admin-only web route boundary
    app_dir = repo / "frontend" / "src" / "app"
    allowed_entries = {
        "admin", "auth", "forbidden", "healthz", "globals.css", "layout.tsx",
        "not-found.tsx", "page.tsx", "favicon.ico", "icon.svg", "icon.png",
    }
    unexpected = []
    if app_dir.exists():
        for child in sorted(app_dir.iterdir()):
            if child.name.startswith("."):
                continue
            if child.name not in allowed_entries:
                unexpected.append(str(child.relative_to(repo)))
    results.append(InvariantResult(
        id="platform.admin_only_web_routes",
        island="web-admin-ops",
        severity="P0",
        passed=len(unexpected) == 0,
        summary="frontend/src/app contains strictly admin/auth/system routes (zero consumer routes)",
        evidence=unexpected,
    ))

    # 2. Three-way OpenAPI sync
    openapi_paths = [
        repo / "docs" / "backend-rust" / "openapi-mvp.json",
        repo / "ios" / "Contracts" / "openapi.json",
        repo / "ios" / "Packages" / "Networking" / "Sources" / "Networking" / "openapi.json",
    ]
    hashes = {str(p.relative_to(repo)): _canonical_json_sha256(p) for p in openapi_paths}
    unique_hashes = set(hashes.values())
    synced = len(unique_hashes) == 1 and None not in unique_hashes
    results.append(InvariantResult(
        id="platform.openapi_three_way_sync",
        island="infra-e2e-ci",
        severity="P0",
        passed=synced,
        summary="OpenAPI snapshots match structurally across docs, ios/Contracts, and Networking SPM",
        evidence=[f"{k}: {v}" for k, v in hashes.items()] if not synced else [],
    ))

    # 3. No '~' prefix on numeric token values (AGENTS.md rule)
    tilde_hits: list[str] = []
    tilde_re = re.compile(r"~\s*(?:\d+|\$\{|\{\w|\(\w)[^\n]{0,30}(?:token|Token)")
    for root in [repo / "frontend" / "src", repo / "ios" / "BlackBox"]:
        if not root.exists():
            continue
        for ext in ("*.ts", "*.tsx", "*.swift"):
            for fp in sorted(root.rglob(ext)):
                text = _read_text(fp)
                for idx, line in enumerate(text.splitlines(), 1):
                    if tilde_re.search(line):
                        tilde_hits.append(f"{fp.relative_to(repo)}:{idx}: {line.strip()[:80]}")
    results.append(InvariantResult(
        id="platform.no_tilde_token_prefix",
        island="ios-ux-a11y",
        severity="P2",
        passed=len(tilde_hits) == 0,
        summary="Token UI values never prefix numeric counts with '~' (AGENTS.md)",
        evidence=tilde_hits[:10],
    ))

    return results


def check_rust_security_and_reliability(repo: Path) -> list[InvariantResult]:
    results: list[InvariantResult] = []
    api_shell = repo / "rust" / "crates" / "api-shell" / "src"
    pgw = repo / "rust" / "crates" / "provider-gateway" / "src"

    # 1. Sticker auto_tag storage confinement (no raw PathBuf::from(&state.storage_path).join(&asset.storage_path))
    stickers_rs = _read_text(api_shell / "public_api" / "stickers.rs")
    unsafe_sticker_join = bool(
        re.search(r"PathBuf::from\([^)]*storage_path[^)]*\)\.join\([^)]*storage_path", stickers_rs)
    )
    results.append(InvariantResult(
        id="security.rust_sticker_storage_confinement",
        island="rust-security",
        severity="P0",
        passed=not unsafe_sticker_join,
        summary="stickers::auto_tag must resolve media through confined storage resolver, never raw PathBuf::join",
        evidence=["rust/crates/api-shell/src/public_api/stickers.rs uses raw PathBuf::join"] if unsafe_sticker_join else [],
    ))

    # 2. media::serve_media_file same-user storage_key check
    media_rs = _read_text(api_shell / "public_api" / "media.rs")
    serve_fn_match = re.search(r"async fn serve_media_file\b[\s\S]*?(?=\n(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn |\Z)", media_rs)
    serve_body = serve_fn_match.group(0) if serve_fn_match else ""
    serve_checked = "validate_media_upload_same_user_storage_path" in serve_body
    results.append(InvariantResult(
        id="security.rust_media_serve_same_user_check",
        island="rust-security",
        severity="P0",
        passed=serve_checked,
        summary="media::serve_media_file enforces validate_media_upload_same_user_storage_path",
        evidence=["rust/crates/api-shell/src/public_api/media.rs::serve_media_file missing same-user storage_key check"] if not serve_checked else [],
    ))

    # 3. Restore/import normalization validates media_assets storage_key
    backend_runtime_rs = _read_text(api_shell / "backend_runtime.rs")
    norm_match = re.search(r"fn normalize_restore_import_rows\b[\s\S]*?(?=\n(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn |\Z)", backend_runtime_rs)
    norm_body = norm_match.group(0) if norm_match else ""
    norm_checked = (
        "validate_media_upload_same_user_storage_path" in norm_body
        or "validate_restore_media_storage_key" in norm_body
        or "validate_restore_media_storage_key" in backend_runtime_rs
    )
    results.append(InvariantResult(
        id="security.rust_import_storage_key_validation",
        island="rust-security",
        severity="P0",
        passed=norm_checked,
        summary="Restore/import rejects cross-tenant or traversal media_assets.storage_key values",
        evidence=["rust/crates/api-shell/src/backend_runtime.rs::normalize_restore_import_rows does not validate media_assets storage_key"] if not norm_checked else [],
    ))

    # 4. Provider validation blocks IPv4-mapped IPv6 and .localhost/.local, no Gemini ?key= query leakage
    validation_rs = _read_text(pgw / "validation.rs")
    has_v4_mapped = "to_ipv4_mapped" in validation_rs
    has_local_suffix = ".localhost" in validation_rs and ".local" in validation_rs
    results.append(InvariantResult(
        id="security.rust_provider_ssrf_hardening",
        island="rust-security",
        severity="P0",
        passed=has_v4_mapped and has_local_suffix,
        summary="provider-gateway validation blocks IPv4-mapped IPv6 and .localhost/.local hosts",
        evidence=[
            x for x, ok in [
                ("missing to_ipv4_mapped check in validation.rs", has_v4_mapped),
                ("missing .localhost/.local check in validation.rs", has_local_suffix),
            ] if not ok
        ],
    ))

    # Only check non-test section of validation.rs for ?key=
    validation_prod = validation_rs.split("#[cfg(test)]", 1)[0]
    has_gemini_query_key = "?key=" in validation_prod
    results.append(InvariantResult(
        id="security.rust_no_gemini_query_key_leak",
        island="rust-security",
        severity="P0",
        passed=not has_gemini_query_key,
        summary="Gemini provider validation sends key via header (x-goog-api-key), never ?key= URL query param",
        evidence=["rust/crates/provider-gateway/src/validation.rs embeds ?key= in probe URL"] if has_gemini_query_key else [],
    ))

    # 5. Bark push disables redirects & sets timeouts (no bare reqwest::Client::new() in notify.rs or auth.rs::test_bark)
    notify_prod = _read_text(api_shell / "notify.rs").split("#[cfg(test)]", 1)[0]
    auth_prod = _read_text(api_shell / "public_api" / "auth.rs").split("#[cfg(test)]", 1)[0]
    bare_bark = (
        "reqwest::Client::new()" in notify_prod
        or "reqwest::Client::new()" in auth_prod
    )
    results.append(InvariantResult(
        id="security.rust_bark_no_bare_client",
        island="rust-security",
        severity="P0",
        passed=not bare_bark,
        summary="Bark push HTTP clients disable redirects and enforce timeouts (zero bare reqwest::Client::new())",
        evidence=[
            p for p, hit in [
                ("rust/crates/api-shell/src/notify.rs uses reqwest::Client::new()", "reqwest::Client::new()" in notify_prod),
                ("rust/crates/api-shell/src/public_api/auth.rs uses reqwest::Client::new()", "reqwest::Client::new()" in auth_prod),
            ] if hit
        ],
    ))

    # 6. Legacy admin model preset decrypt must be audited
    admin_rs = _read_text(api_shell / "public_api" / "admin.rs")
    decrypt_match = re.search(r"async fn decrypt_admin_model_preset_key\b[\s\S]*?(?=\n(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn |\Z)", admin_rs)
    decrypt_body = decrypt_match.group(0) if decrypt_match else ""
    decrypt_audited = "audit" in decrypt_body
    results.append(InvariantResult(
        id="security.rust_legacy_preset_decrypt_audited",
        island="rust-security",
        severity="P0",
        passed=decrypt_audited,
        summary="POST /admin/model-presets/{id}/decrypt writes an admin audit log row",
        evidence=["rust/crates/api-shell/src/public_api/admin.rs::decrypt_admin_model_preset_key has no audit logging"] if not decrypt_audited else [],
    ))

    # 7. Backup cron lock key must not embed per-millisecond timestamp
    backup_once_match = re.search(
        r"pub async fn run_backup_cron_scheduler_once\b[\s\S]*?(?=\npub async fn |\Z)",
        backend_runtime_rs,
    )
    backup_once_body = backup_once_match.group(0) if backup_once_match else ""
    has_millis_lock_bug = "timestamp_millis()" in backup_once_body
    results.append(InvariantResult(
        id="reliability.rust_backup_cron_lock_deterministic",
        island="rust-reliability",
        severity="P0",
        passed=not has_millis_lock_bug,
        summary="Daily backup cron lock key is deterministic per target_date (never timestamp_millis())",
        evidence=["rust/crates/api-shell/src/backend_runtime.rs::run_backup_cron_scheduler_once embeds timestamp_millis() in lock key"] if has_millis_lock_bug else [],
    ))

    # 8. Hindsight client timeouts, loopback no_proxy, bounded wait_for_operation, resource_id dot check
    hindsight_prod = _read_text(api_shell / "hindsight.rs").split("#[cfg(test)]", 1)[0]
    memory_prod = _read_text(api_shell / "public_api" / "memory.rs").split("#[cfg(test)]", 1)[0]
    hindsight_has_timeout = "timeout(" in hindsight_prod and "reqwest::Client::new()" not in hindsight_prod
    hindsight_has_wait_cap = "MAX_OPERATION_WAIT" in hindsight_prod or "wait_deadline" in hindsight_prod or "max_wait" in hindsight_prod
    memory_validates_resource_id = "validate_hindsight_resource_id" in memory_prod or "validate_resource_id" in memory_prod
    results.append(InvariantResult(
        id="reliability.rust_hindsight_timeouts_and_path_safety",
        island="rust-security",
        severity="P0",
        passed=hindsight_has_timeout and hindsight_has_wait_cap and memory_validates_resource_id,
        summary="Hindsight client configures timeouts & bounded operation wait; memory routes reject dot/slash resource_id",
        evidence=[
            msg for msg, ok in [
                ("hindsight.rs uses bare Client::new() or lacks timeout", hindsight_has_timeout),
                ("hindsight.rs wait_for_operation lacks deadline cap", hindsight_has_wait_cap),
                ("memory.rs lacks resource_id dot/path validation", memory_validates_resource_id),
            ] if not ok
        ],
    ))

    # 9. Chat import body limit > 2 MiB (via router layer or per-request DefaultBodyLimit::max)
    conv_prod = _strip_code_comments(
        _read_text(api_shell / "public_api" / "conversations.rs").split("#[cfg(test)]", 1)[0]
    )
    import_fn_match = re.search(
        r"pub async fn import_chat_history\b[\s\S]*?(?=\n(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn |\Z)",
        conv_prod,
    )
    import_fn_body = import_fn_match.group(0) if import_fn_match else ""
    parse_mp_match = re.search(
        r"async fn parse_chat_import_multipart\b[\s\S]*?(?=\n(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn |\Z)",
        conv_prod,
    )
    parse_mp_body = parse_mp_match.group(0) if parse_mp_match else ""
    load_after_owner_match = re.search(
        r"async fn load_chat_import_upload_after_ownership_check\b[\s\S]*?(?=\n(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn |\Z)",
        conv_prod,
    )
    load_after_owner_body = load_after_owner_match.group(0) if load_after_owner_match else ""

    const_env: dict[str, int] = {}
    import_size = _eval_rust_const_usize(conv_prod, "MAX_IMPORT_SIZE_BYTES", const_env)
    if import_size is not None:
        const_env["MAX_IMPORT_SIZE_BYTES"] = import_size
    envelope_size = _eval_rust_const_usize(conv_prod, "MAX_IMPORT_MULTIPART_ENVELOPE_BYTES", const_env)
    if envelope_size is not None:
        const_env["MAX_IMPORT_MULTIPART_ENVELOPE_BYTES"] = envelope_size
    body_limit_bytes = _eval_rust_const_usize(conv_prod, "MAX_IMPORT_BODY_LIMIT_BYTES", const_env)
    limit_above_axum_default = (
        import_size is not None
        and import_size > 2 * 1024 * 1024
        and body_limit_bytes is not None
        and body_limit_bytes >= import_size
    )
    via_per_request_limit = (
        limit_above_axum_default
        and bool(re.search(r"DefaultBodyLimit::max\(\s*MAX_IMPORT_BODY_LIMIT_BYTES\s*\)\s*\.apply\(", parse_mp_body))
        and "parse_chat_import_multipart(" in load_after_owner_body
        and "load_chat_import_upload_after_ownership_check(" in import_fn_body
    )
    import_route_has_limit = bool(
        re.search(r"/conversations/\{conversation_id\}/import[\s\S]{0,240}DefaultBodyLimit", conv_prod)
        or via_per_request_limit
    )
    results.append(InvariantResult(
        id="reliability.rust_chat_import_body_limit",
        island="rust-reliability",
        severity="P1",
        passed=import_route_has_limit,
        summary="POST /conversations/{id}/import overrides Axum 2 MiB DefaultBodyLimit to match 50 MiB limit",
        evidence=["rust/crates/api-shell/src/public_api/conversations.rs /import route missing applied DefaultBodyLimit > 2 MiB"] if not import_route_has_limit else [],
    ))

    # 10. Bounded SSE decoder in provider-gateway
    text_stream_prod = _read_text(pgw / "text_stream.rs").split("#[cfg(test)]", 1)[0]
    unbounded_sse = "NonZeroUsize::MAX" in text_stream_prod
    results.append(InvariantResult(
        id="reliability.rust_sse_decoder_bounded",
        island="rust-reliability",
        severity="P1",
        passed=not unbounded_sse,
        summary="provider-gateway SseDecoder uses a finite byte bound instead of NonZeroUsize::MAX",
        evidence=["rust/crates/provider-gateway/src/text_stream.rs uses NonZeroUsize::MAX"] if unbounded_sse else [],
    ))

    # 11. Sanitize SQLx & Redis errors in ApiError
    error_prod = _read_text(api_shell / "public_api" / "error.rs").split("#[cfg(test)]", 1)[0]
    leaks_raw_driver = bool(
        re.search(r'format!\(\s*"(?:database|redis)\s+error:\s*\{', error_prod, re.I)
    )
    results.append(InvariantResult(
        id="security.rust_error_sanitizes_db_redis",
        island="rust-reliability",
        severity="P1",
        passed=not leaks_raw_driver,
        summary="ApiError From<sqlx::Error>/From<RedisError> never leaks raw driver internals in HTTP responses",
        evidence=["rust/crates/api-shell/src/public_api/error.rs interpolates raw sqlx/redis error strings into HTTP responses"] if leaks_raw_driver else [],
    ))

    # 12. Async restore imports Hindsight banks & restore_archive caps decompressed bytes
    # Inspect concrete impl body/bodies in comment-stripped production code, skipping the default trait "not configured" stub.
    backend_runtime_prod = _strip_code_comments(backend_runtime_rs.split("#[cfg(test)]", 1)[0])
    exec_restore_bodies = [
        m.group(0)
        for m in re.finditer(
            r"async fn execute_restore_runtime_import\b[^;{]*\{[\s\S]*?(?=\n    (?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn |\n\}|\Z)",
            backend_runtime_prod,
        )
        if "restore runtime execution is not configured" not in m.group(0)
    ]
    restores_hindsight = bool(exec_restore_bodies) and all(
        ("import_bank_archive(" in body or "restore_hindsight_bank_archives(" in body)
        for body in exec_restore_bodies
    )
    restore_archive_prod = _strip_code_comments(
        _read_text(api_shell / "restore_archive.rs").split("#[cfg(test)]", 1)[0]
    )
    has_decomp_cap = "MAX_ARCHIVE_ENTRIES" in restore_archive_prod or "MAX_DECOMPRESSED" in restore_archive_prod or "read_bounded" in restore_archive_prod
    results.append(InvariantResult(
        id="reliability.rust_restore_hindsight_and_bomb_cap",
        island="rust-reliability",
        severity="P1",
        passed=restores_hindsight and has_decomp_cap,
        summary="Async /data/restore imports Hindsight banks and restore_archive enforces decompression limits",
        evidence=[
            msg for msg, ok in [
                ("backend_runtime.rs::execute_restore_runtime_import drops hindsight_bank_archives", restores_hindsight),
                ("restore_archive.rs lacks bounded decompression/entry-count limits", has_decomp_cap),
            ] if not ok
        ],
    ))

    # 13. Dead empty memory-rag directory removed
    memory_rag_dir = repo / "rust" / "crates" / "memory-rag"
    has_dead_dir = memory_rag_dir.exists()
    results.append(InvariantResult(
        id="reliability.rust_no_dead_memory_rag_dir",
        island="rust-reliability",
        severity="P2",
        passed=not has_dead_dir,
        summary="Dead empty directory rust/crates/memory-rag is removed",
        evidence=["rust/crates/memory-rag still exists as an unwired empty crate directory"] if has_dead_dir else [],
    ))

    # 14. Promoted (Gen 6 Critic Catch): PATCH /auth/me supports explicit null clearing for bark_url
    auth_prod_clean = _strip_code_comments(auth_prod)
    user_update_match = re.search(r"pub struct UserUpdate\b[\s\S]*?\n\}", auth_prod_clean)
    user_update_body = user_update_match.group(0) if user_update_match else ""
    update_me_match = re.search(
        r"pub async fn update_me\b[\s\S]*?(?=\n(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn |\Z)",
        auth_prod_clean,
    )
    update_me_body = update_me_match.group(0) if update_me_match else ""
    bark_double_option_serde = bool(re.search(
        r"#\[serde\([^)]*(?:default[^)]*deserialize_with\s*=|deserialize_with\s*=[^)]*default)[^)]*\)\]\s*"
        r"(?:#\[[^\]]*\]\s*)*"
        r"pub\s+bark_url\s*:\s*Option<\s*Option<String>\s*>",
        user_update_body,
    ))
    bark_clears_sql = '"bark_url = NULL"' in update_me_body
    results.append(InvariantResult(
        id="security.rust_auth_bark_url_double_option_clear",
        island="rust-security",
        severity="P1",
        passed=bark_double_option_serde and bark_clears_sql,
        summary="PATCH /auth/me distinguishes omitted vs explicit null bark_url via serde(default, deserialize_with) and writes bark_url = NULL",
        evidence=[
            msg for msg, ok in [
                ("auth.rs::UserUpdate.bark_url missing #[serde(default, deserialize_with = ...)] on Option<Option<String>>", bark_double_option_serde),
                ("auth.rs::update_me missing 'bark_url = NULL' clear clause", bark_clears_sql),
            ] if not ok
        ],
    ))

    # 15. Promoted (Gen 10): Provider config update supports explicit null base_url & capability key removal
    amp_prod_clean = _strip_code_comments(
        _read_text(api_shell / "public_api" / "admin_model_providers.rs").split("#[cfg(test)]", 1)[0]
    )
    prov_update_match = re.search(r"pub struct ProviderConfigUpdateRequest\b[\s\S]*?\n\}", amp_prod_clean)
    prov_update_body = prov_update_match.group(0) if prov_update_match else ""
    merge_cap_match = re.search(
        r"fn merge_capabilities\b[\s\S]*?(?=\n(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn |\Z)",
        amp_prod_clean,
    )
    merge_cap_body = merge_cap_match.group(0) if merge_cap_match else ""
    update_prov_match = re.search(
        r"pub async fn update_provider_config\b[\s\S]*?(?=\n(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn |\Z)",
        amp_prod_clean,
    )
    update_prov_body = update_prov_match.group(0) if update_prov_match else ""
    prov_base_url_double_opt_serde = bool(re.search(
        r"#\[serde\([^)]*(?:default[^)]*deserialize_with\s*=|deserialize_with\s*=[^)]*default)[^)]*\)\]\s*"
        r"(?:#\[[^\]]*\]\s*)*"
        r"pub\s+base_url\s*:\s*Option<\s*Option<String>\s*>",
        prov_update_body,
    ))
    prov_sql_clears_base_url = bool(
        re.search(r"base_url\s*=\s*\$\d+", update_prov_body)
        and not re.search(r"base_url\s*=\s*COALESCE\(", update_prov_body, re.I)
    )
    merge_cap_removes_null = bool(re.search(r"\bif\s+value\.is_null\(\)\s*\{[^}]*merged\.remove\(", merge_cap_body))
    results.append(InvariantResult(
        id="reliability.rust_provider_capability_null_removal",
        island="rust-reliability",
        severity="P1",
        passed=prov_base_url_double_opt_serde and prov_sql_clears_base_url and merge_cap_removes_null,
        summary="Admin provider update supports explicit null base_url clear (serde + SQL) and removes Value::Null capability overrides",
        evidence=[
            msg for msg, ok in [
                ("admin_model_providers.rs::ProviderConfigUpdateRequest.base_url missing #[serde(default, deserialize_with = ...)] on Option<Option<String>>", prov_base_url_double_opt_serde),
                ("admin_model_providers.rs::update_provider_config SQL uses COALESCE for base_url or omits direct base_url=$N bind", prov_sql_clears_base_url),
                ("admin_model_providers.rs::merge_capabilities does not remove keys inside `if value.is_null() { ... merged.remove(...) }`", merge_cap_removes_null),
            ] if not ok
        ],
    ))

    return results


def check_ios_invariants(repo: Path) -> list[InvariantResult]:
    results: list[InvariantResult] = []
    ios_app = repo / "ios" / "BlackBox"
    net_pkg = repo / "ios" / "Packages" / "Networking" / "Sources" / "Networking"
    ds_pkg = repo / "ios" / "Packages" / "DesignSystem" / "Sources" / "DesignSystem"

    # 1. UsageView retains UsageStore with @State
    usage_swift = _read_text(ios_app / "Profile" / "UsageView.swift")
    usage_uses_state = bool(re.search(r"@State\s+(?:private\s+)?var\s+store:\s*UsageStore", usage_swift))
    results.append(InvariantResult(
        id="ios.usage_view_state_retention",
        island="ios-core",
        severity="P0",
        passed=usage_uses_state,
        summary="UsageView retains UsageStore via @State (never recreated on parent re-render)",
        evidence=["ios/BlackBox/Profile/UsageView.swift uses `let store: UsageStore` instead of `@State`"] if not usage_uses_state else [],
    ))

    # 2. ChatTree.activePath cycle guard
    chat_tree_swift = _read_text(ios_app / "Chat" / "ChatTree.swift")
    active_path_match = re.search(r"static func activePath\b[\s\S]*?(?=\n\s*(?:public\s+|internal\s+|private\s+)?(?:static\s+)?func |\Z)", chat_tree_swift)
    active_path_body = active_path_match.group(0) if active_path_match else ""
    has_cycle_guard = "visited" in active_path_body
    results.append(InvariantResult(
        id="ios.chat_tree_cycle_guard",
        island="ios-core",
        severity="P0",
        passed=has_cycle_guard,
        summary="ChatTree.activePath guards against parent reference cycles",
        evidence=["ios/BlackBox/Chat/ChatTree.swift::activePath has no visited cycle guard"] if not has_cycle_guard else [],
    ))

    # 3. Bark URL clear uses ExplicitNullPatchEncoding
    client_swift = _read_text(net_pkg / "BlackBoxClient.swift")
    update_me_match = re.search(r"public func updateMe\b[\s\S]*?(?=\n\s*public func |\Z)", client_swift)
    update_me_body = update_me_match.group(0) if update_me_match else ""
    bark_explicit_null = "clearBarkUrl" in update_me_body or "ExplicitNullPatchEncoding" in update_me_body
    results.append(InvariantResult(
        id="ios.bark_clear_explicit_null",
        island="ios-core",
        severity="P0",
        passed=bark_explicit_null,
        summary="BlackBoxClient.updateMe supports explicit JSON null for clearing bark_url",
        evidence=["ios/Packages/Networking/Sources/Networking/BlackBoxClient.swift::updateMe omits null bark_url"] if not bark_explicit_null else [],
    ))

    # 4. ProfileEditView gates updateAccountUsername on isDefault
    profile_edit_swift = _read_text(ios_app / "Profile" / "ProfileEditView.swift")
    gates_account_name = bool(
        re.search(r"targetIdentity\.isDefault[\s\S]{0,160}updateAccountUsername", profile_edit_swift)
        or re.search(r"isDefault\s*&&[\s\S]{0,120}updateAccountUsername", profile_edit_swift)
    )
    results.append(InvariantResult(
        id="ios.profile_edit_default_identity_guard",
        island="ios-core",
        severity="P0",
        passed=gates_account_name,
        summary="ProfileEditView only updates auth/me username when editing the default identity",
        evidence=["ios/BlackBox/Profile/ProfileEditView.swift calls updateAccountUsername even for secondary identities"] if not gates_account_name else [],
    ))

    # 5. BackupStore no rawName! force unwrap & sanitizes traversal
    backup_swift = _read_text(ios_app / "Profile" / "BackupStore.swift")
    backup_safe = "rawName!" not in backup_swift and (".." in backup_swift or "sanitizeExportFilename" in backup_swift)
    results.append(InvariantResult(
        id="ios.backup_store_safe_filenames",
        island="ios-core",
        severity="P0",
        passed=backup_safe,
        summary="BackupStore eliminates rawName! force unwrap and sanitizes path-traversal filenames",
        evidence=["ios/BlackBox/Profile/BackupStore.swift contains rawName! or lacks '..' filename sanitization"] if not backup_safe else [],
    ))

    # 6. BBAvatar WCAG AA contrast (>= 4.5:1 for light & dark over bbBackground and bbCard)
    bb_avatar_swift = _read_text(ds_pkg / "Components" / "BBAvatar.swift")
    assets_dir = ds_pkg / "Resources" / "Colors.xcassets"
    accent = _load_xcasset_color(assets_dir, "bbAccent")
    ink = _load_xcasset_color(assets_dir, "bbInk")
    bg = _load_xcasset_color(assets_dir, "bbBackground")
    card = _load_xcasset_color(assets_dir, "bbCard")

    fg_token = "bbInk" if re.search(r"foregroundStyle\(\s*Color\.bbInk\s*\)", bb_avatar_swift) else "bbAccent"
    fg_map = ink if fg_token == "bbInk" else accent
    contrast_failures: list[str] = []
    if fg_map and accent and bg and card:
        for mode, tint_alpha in (("light", 0.15), ("dark", 0.20)):
            if mode not in fg_map or mode not in accent:
                continue
            fg_rgb = fg_map[mode][:3]
            tint_rgba = (accent[mode][0], accent[mode][1], accent[mode][2], tint_alpha)
            for surface_name, surface_map in (("bbBackground", bg), ("bbCard", card)):
                if mode not in surface_map:
                    continue
                blended_bg = _alpha_composite(tint_rgba, surface_map[mode])
                ratio = _contrast_ratio(fg_rgb, blended_bg)
                if ratio < 4.5:
                    contrast_failures.append(
                        f"BBAvatar ({fg_token} on bbAccentTint/{surface_name}, {mode}): {ratio:.2f}:1 < 4.5:1"
                    )
    results.append(InvariantResult(
        id="ios.bbavatar_wcag_aa_contrast",
        island="ios-ux-a11y",
        severity="P1",
        passed=len(contrast_failures) == 0,
        summary="BBAvatar fallback initials achieve >= 4.5:1 WCAG AA contrast on bbBackground and bbCard (light & dark)",
        evidence=contrast_failures,
    ))

    # 7. SocialAcceptanceTests matches DiaryListView wheel picker (not stale app.datePickers)
    social_acc_swift = _read_text(repo / "ios" / "BlackBoxUIAcceptanceTests" / "SocialAcceptanceTests.swift")
    stale_date_picker = "app.datePickers.firstMatch" in social_acc_swift
    results.append(InvariantResult(
        id="ios.social_acceptance_month_picker_synced",
        island="ios-ux-a11y",
        severity="P1",
        passed=not stale_date_picker,
        summary="SocialAcceptanceTests uses pickerWheels matching DiaryListView month selector",
        evidence=["ios/BlackBoxUIAcceptanceTests/SocialAcceptanceTests.swift still queries stale app.datePickers.firstMatch"] if stale_date_picker else [],
    ))

    # 8. FullscreenImageView Reduce Transparency contrast safety
    chat_sheets_swift = _read_text(ios_app / "Chat" / "ChatSheets.swift")
    fs_match = re.search(r"struct FullscreenImageView\b[\s\S]*?(?=\nstruct |\Z)", chat_sheets_swift)
    fs_body = fs_match.group(0) if fs_match else ""
    fs_rt_safe = "accessibilityReduceTransparency" in fs_body and "accessibilityReduceMotion" in fs_body
    results.append(InvariantResult(
        id="ios.fullscreen_image_accessibility",
        island="ios-ux-a11y",
        severity="P1",
        passed=fs_rt_safe,
        summary="FullscreenImageView respects Reduce Transparency (visible close control) and Reduce Motion",
        evidence=["ios/BlackBox/Chat/ChatSheets.swift::FullscreenImageView lacks Reduce Transparency / Reduce Motion handling"] if not fs_rt_safe else [],
    ))

    # 9. Promoted (Gen 6 Critic Catch): ChatStore cancel fallback clears handle before reconcile & drains queue
    chat_store_swift = _strip_code_comments(_read_text(ios_app / "Chat" / "ChatStore.swift"))
    fallback_match = re.search(
        r"private func scheduleCancelFallback\b[\s\S]*?(?=\n    private func |\n    func |\Z)",
        chat_store_swift,
    )
    fallback_code = fallback_match.group(0) if fallback_match else ""
    reconcile_match = re.search(
        r"private func reconcileCancelledRun\b[\s\S]*?(?=\n    private func |\n    func |\Z)",
        chat_store_swift,
    )
    reconcile_code = reconcile_match.group(0) if reconcile_match else ""
    task_pos = fallback_code.find("cancelFallbackTask = Task")
    nil_pos = fallback_code.find("self.cancelFallbackTask = nil", max(0, task_pos))
    rec_pos = fallback_code.find("reconcileCancelledRun(", max(0, task_pos))
    clears_before_reconcile = task_pos != -1 and nil_pos != -1 and rec_pos != -1 and task_pos < nil_pos < rec_pos
    active_nil_pos = reconcile_code.find("activeRun = nil")
    refresh_pos = reconcile_code.find("refreshFromNetwork(")
    drain_pos = reconcile_code.find("drainQueueIfNeeded()")
    clears_active_before_refresh = active_nil_pos != -1 and refresh_pos != -1 and active_nil_pos < refresh_pos
    drains_after_reconcile = drain_pos != -1 and refresh_pos != -1 and refresh_pos < drain_pos
    results.append(InvariantResult(
        id="ios.chat_store_cancel_fallback_no_self_cancel",
        island="ios-core",
        severity="P0",
        passed=clears_before_reconcile and clears_active_before_refresh and drains_after_reconcile,
        summary="ChatStore clears cancelFallbackTask inside Task before reconcileCancelledRun, clears activeRun before refresh, and drains queued sends after refresh",
        evidence=[
            msg for msg, ok in [
                ("ChatStore.scheduleCancelFallback does not nil cancelFallbackTask inside Task before reconcileCancelledRun", clears_before_reconcile),
                ("ChatStore.reconcileCancelledRun does not clear activeRun before refreshFromNetwork", clears_active_before_refresh),
                ("ChatStore.reconcileCancelledRun missing drainQueueIfNeeded() after refreshFromNetwork", drains_after_reconcile),
            ] if not ok
        ],
    ))

    # 10. Promoted (Gen 8 Critic Catch): DiscoverView never uses self-cancelling .task(id: appState.pendingDeepLink)
    discover_swift = _strip_code_comments(_read_text(ios_app / "Discover" / "DiscoverView.swift"))
    has_bad_deeplink_task = bool(re.search(r"\.task\(\s*id:\s*appState\.pendingDeepLink\b", discover_swift))
    uses_onchange_deeplink = bool(
        re.search(r"\.onChange\(\s*of:\s*appState\.pendingDeepLink\s*,\s*initial:\s*true\s*\)", discover_swift)
    )
    results.append(InvariantResult(
        id="ios.discover_no_self_cancelling_deeplink_task",
        island="ios-core",
        severity="P1",
        passed=(not has_bad_deeplink_task) and uses_onchange_deeplink,
        summary="DiscoverView consumes pendingDeepLink via .onChange(of: ..., initial: true) instead of self-cancelling .task(id: appState.pendingDeepLink)",
        evidence=[
            msg for msg, ok in [
                ("DiscoverView.swift uses self-cancelling .task(id: appState.pendingDeepLink...)", not has_bad_deeplink_task),
                ("DiscoverView.swift missing .onChange(of: appState.pendingDeepLink, initial: true)", uses_onchange_deeplink),
            ] if not ok
        ],
    ))

    return results


def check_web_and_infra_invariants(repo: Path) -> list[InvariantResult]:
    results: list[InvariantResult] = []
    fe_src = repo / "frontend" / "src"

    # 1. Error logs date filter formats RFC3339 timestamps instead of raw YYYY-MM-DD
    err_hook = _read_text(fe_src / "hooks" / "use-admin-error-logs.ts")
    err_page = _read_text(fe_src / "app" / "admin" / "errors" / "page.tsx")
    date_formatted = (
        "toISOString()" in err_hook
        or "T00:00:00" in err_hook
        or "toISOString()" in err_page
        or "T00:00:00" in err_page
    )
    results.append(InvariantResult(
        id="web.error_logs_rfc3339_date_filter",
        island="web-admin-ops",
        severity="P0",
        passed=date_formatted,
        summary="Admin Error Logs date filter converts YYYY-MM-DD inputs into RFC3339 UTC bounds for Rust DateTime<Utc>",
        evidence=["frontend/src/hooks/use-admin-error-logs.ts sends raw YYYY-MM-DD strings (HTTP 400 from Axum)"] if not date_formatted else [],
    ))

    # 2. ModelProvidersWorkspace registers session reset
    mpw = _read_text(fe_src / "components" / "admin" / "model-providers-workspace.tsx")
    mpw_reset = "registerSessionReset" in mpw
    results.append(InvariantResult(
        id="web.model_providers_session_reset",
        island="web-admin-ops",
        severity="P1",
        passed=mpw_reset,
        summary="ModelProvidersWorkspace registers registerSessionReset to isolate secrets & drafts across admin sessions",
        evidence=["frontend/src/components/admin/model-providers-workspace.tsx missing registerSessionReset"] if not mpw_reset else [],
    ))

    # 3. logoutAllSessions uses 401-refresh-aware api() instead of raw fetch
    auth_ts = _read_text(fe_src / "lib" / "auth.ts")
    logout_all_match = re.search(r"export async function logoutAllSessions\b[\s\S]*?(?=\nexport |\Z)", auth_ts)
    logout_all_body = logout_all_match.group(0) if logout_all_match else ""
    logout_all_safe = "fetch(" not in logout_all_body or ("res.ok" in logout_all_body and "refresh" in logout_all_body.lower())
    results.append(InvariantResult(
        id="web.logout_all_handles_expired_access_token",
        island="web-admin-ops",
        severity="P1",
        passed=logout_all_safe,
        summary="logoutAllSessions retries on 401 refresh or falls back to refresh-token revocation instead of silently succeeding",
        evidence=["frontend/src/lib/auth.ts::logoutAllSessions ignores HTTP 401 from raw fetch()"] if not logout_all_safe else [],
    ))

    # 4. i18n parity & zero orphan keys
    en_path = repo / "frontend" / "messages" / "en.json"
    zh_path = repo / "frontend" / "messages" / "zh-CN.json"
    en_flat = _flatten_json_keys(json.loads(_read_text(en_path))) if en_path.exists() else {}
    zh_flat = _flatten_json_keys(json.loads(_read_text(zh_path))) if zh_path.exists() else {}
    parity_diff = sorted(set(en_flat.keys()) ^ set(zh_flat.keys()))
    src_corpus = "\n".join(_read_text(p) for p in fe_src.rglob("*.ts*")) if fe_src.exists() else ""
    orphans: list[str] = []
    for full_key in sorted(en_flat.keys()):
        parts = full_key.split(".")
        leaf = parts[-1]
        sub_key = ".".join(parts[1:]) if len(parts) > 1 else full_key
        # Dynamic lookup tables (e.g. errors.${code}, admin.logTable.actions.${action}, catalogStatus_${status})
        if (
            parts[0] == "errors"
            or leaf.startswith("catalogStatus_")
            or (len(parts) >= 3 and parts[1] == "logTable" and parts[2] == "actions")
            or (len(parts) >= 3 and parts[1] == "errorTable" and parts[2] in ("levels", "sources"))
            or (len(parts) >= 2 and parts[1] in ("auditActions", "errorLevels", "errorSources", "roleLabels", "statusLabels"))
        ):
            continue
        if (
            f'"{sub_key}"' not in src_corpus
            and f"'{sub_key}'" not in src_corpus
            and f'"{full_key}"' not in src_corpus
            and f"'{full_key}'" not in src_corpus
            and f'"{leaf}"' not in src_corpus
            and f"'{leaf}'" not in src_corpus
            and f".{leaf}" not in src_corpus
        ):
            orphans.append(full_key)
    results.append(InvariantResult(
        id="web.i18n_parity_and_no_orphans",
        island="web-admin-ops",
        severity="P2",
        passed=len(parity_diff) == 0 and len(orphans) == 0,
        summary="en.json and zh-CN.json maintain exact key parity with zero orphan message keys",
        evidence=(
            [f"parity diff: {k}" for k in parity_diff[:10]]
            + [f"orphan key: {k}" for k in orphans[:10]]
        ),
    ))

    # 5. E2E Playwright config targets existing Makefile targets
    pw_cfg = _read_text(repo / "e2e" / "playwright.config.ts")
    makefile = _read_text(repo / "Makefile")
    make_targets = set(re.findall(r"^([a-zA-Z0-9_-]+):", makefile, re.M))
    invoked_targets = re.findall(r"\bmake\s+([a-zA-Z0-9_-]+)", pw_cfg)
    missing_targets = [t for t in invoked_targets if t not in make_targets]
    results.append(InvariantResult(
        id="infra.e2e_makefile_targets_valid",
        island="infra-e2e-ci",
        severity="P1",
        passed=len(missing_targets) == 0,
        summary="Every `make <target>` referenced by e2e/playwright.config.ts exists in Makefile",
        evidence=[f"missing Makefile target: {t}" for t in missing_targets],
    ))

    # 6. .dockerignore excludes heavy/local build & data paths
    dockerignore = _read_text(repo / ".dockerignore")
    di_lines = {line.strip().rstrip("/") for line in dockerignore.splitlines() if line.strip() and not line.strip().startswith("#")}
    required_ignores = ["rust/target", "ios", "data", "storage", "backend"]
    missing_ignores = [entry for entry in required_ignores if entry not in di_lines]
    results.append(InvariantResult(
        id="infra.dockerignore_excludes_heavy_and_data",
        island="infra-e2e-ci",
        severity="P1",
        passed=len(missing_ignores) == 0,
        summary=".dockerignore excludes heavy/sensitive local paths (rust/target, ios, data, storage, backend)",
        evidence=[f".dockerignore missing: {entry}" for entry in missing_ignores],
    ))

    # 7. CI test-frontend runs lint and tsc --noEmit
    ci_yml = _read_text(repo / ".github" / "workflows" / "ci.yml")
    fe_job_match = re.search(r"test-frontend:[\s\S]*?(?=\n  [a-zA-Z0-9_-]+:|\Z)", ci_yml)
    fe_job = fe_job_match.group(0) if fe_job_match else ""
    ci_has_lint_tsc = "npm run lint" in fe_job and "tsc --noEmit" in fe_job
    results.append(InvariantResult(
        id="infra.ci_frontend_lint_and_typecheck",
        island="infra-e2e-ci",
        severity="P1",
        passed=ci_has_lint_tsc,
        summary="CI test-frontend job executes both ESLint (npm run lint) and TypeScript check (tsc --noEmit)",
        evidence=["ci.yml test-frontend missing npm run lint and/or tsc --noEmit"] if not ci_has_lint_tsc else [],
    ))

    # 8. Nginx security headers & dynamic resolver
    nginx = _read_text(repo / "nginx.conf")
    nginx_ok = (
        "X-Frame-Options" in nginx
        and "X-Content-Type-Options" in nginx
        and "Referrer-Policy" in nginx
        and "server_tokens off" in nginx
    )
    results.append(InvariantResult(
        id="infra.nginx_security_headers",
        island="infra-e2e-ci",
        severity="P2",
        passed=nginx_ok,
        summary="nginx.conf configures server_tokens off and core HTTP security headers",
        evidence=["nginx.conf missing server_tokens off / X-Frame-Options / X-Content-Type-Options / Referrer-Policy"] if not nginx_ok else [],
    ))

    # 9. docker-compose.dev.yml binds local dev services to 127.0.0.1
    dev_compose = _read_text(repo / "docker-compose.dev.yml")
    exposed_ports = re.findall(r'^\s*-\s*"?(?!127\.0\.0\.1:)(\d+:\d+)"?', dev_compose, re.M)
    results.append(InvariantResult(
        id="infra.compose_dev_loopback_ports",
        island="infra-e2e-ci",
        severity="P2",
        passed=len(exposed_ports) == 0,
        summary="docker-compose.dev.yml binds dev infra ports exclusively to 127.0.0.1",
        evidence=[f"0.0.0.0 port binding: {p}" for p in exposed_ports],
    ))

    # 10. Promoted (Gen 11 Critic Catch): Web Locks SecurityError fallback + sessionEpoch-fenced logoutAllSessions
    api_ts_clean = _strip_code_comments(_read_text(fe_src / "lib" / "api.ts"))
    auth_ts_clean = _strip_code_comments(auth_ts)
    lock_fn_match = re.search(
        r"async function withCrossTabRefreshLock\b[\s\S]*?(?=\n(?:export\s+)?(?:async\s+)?function |\Z)",
        api_ts_clean,
    )
    lock_fn_body = lock_fn_match.group(0) if lock_fn_match else ""
    locks_has_fallback = bool(
        "navigator.locks" in lock_fn_body
        and re.search(
            r"if\s*\(\s*entered\s*\)\s*\{\s*throw\s+error\s*;\s*\}\s*return\s+task\(\)\s*;",
            lock_fn_body,
        )
    )
    logout_all_clean_match = re.search(r"export async function logoutAllSessions\b[\s\S]*?(?=\nexport |\Z)", auth_ts_clean)
    logout_all_clean_body = logout_all_clean_match.group(0) if logout_all_clean_match else ""
    logout_uses_epoch_clear = "clearTokensForSession(sessionEpoch)" in logout_all_clean_body
    results.append(InvariantResult(
        id="web.cross_tab_locks_security_error_fallback",
        island="web-admin-ops",
        severity="P1",
        passed=locks_has_fallback and logout_uses_epoch_clear,
        summary="Web Admin guards navigator.locks against SecurityError without swallowing task errors and fences logoutAllSessions by sessionEpoch",
        evidence=[
            msg for msg, ok in [
                ("frontend/src/lib/api.ts::withCrossTabRefreshLock missing pre-entry SecurityError fallback (`if (entered) { throw error; } return task();`)", locks_has_fallback),
                ("frontend/src/lib/auth.ts::logoutAllSessions missing clearTokensForSession(sessionEpoch)", logout_uses_epoch_clear),
            ] if not ok
        ],
    ))

    # 11. Promoted (Gen 12 Critic Catch): Non-root Dockerfile (both runtime stages) paired with production bind-mount ownership init
    dockerfile = _read_text(repo / "Dockerfile")
    prod_compose = _read_text(repo / "docker-compose.yml")
    web_stage_match = re.search(r"FROM\s+\S+\s+AS\s+web-runtime\b[\s\S]*?(?=^FROM\s+|\Z)", dockerfile, re.M)
    rust_stage_match = re.search(r"FROM\s+\S+\s+AS\s+rust-runtime\b[\s\S]*?(?=^FROM\s+|\Z)", dockerfile, re.M)
    web_non_root = bool(web_stage_match and re.search(r"^\s*USER\s+blackbox\b", web_stage_match.group(0), re.M))
    rust_non_root = bool(rust_stage_match and re.search(r"^\s*USER\s+blackbox\b", rust_stage_match.group(0), re.M))

    init_block = _extract_yaml_service_block(prod_compose, "blackbox-storage-init")
    init_valid = bool(
        init_block
        and re.search(r'^\s*user:\s*"?0:0"?\s*$', init_block, re.M)
        and "./storage:/app/storage" in init_block
        and "chown -R 10001:10001 /app/storage" in init_block
    )
    missing_storage_deps: list[str] = []
    for svc in ("blackbox-api", "blackbox-worker", "blackbox-scheduler"):
        svc_block = _extract_yaml_service_block(prod_compose, svc)
        if not re.search(
            r"blackbox-storage-init:\s*\n\s+condition:\s*service_completed_successfully\b",
            svc_block,
        ):
            missing_storage_deps.append(svc)

    results.append(InvariantResult(
        id="infra.compose_prod_storage_init_for_non_root",
        island="infra-e2e-ci",
        severity="P1",
        passed=web_non_root and rust_non_root and init_valid and len(missing_storage_deps) == 0,
        summary="Non-root Dockerfile USER blackbox (web-runtime & rust-runtime) is paired with production blackbox-storage-init chown init and service dependencies",
        evidence=[
            msg for msg, ok in [
                ("Dockerfile web-runtime stage missing USER blackbox", web_non_root),
                ("Dockerfile rust-runtime stage missing USER blackbox", rust_non_root),
                ("docker-compose.yml blackbox-storage-init missing user: '0:0', ./storage:/app/storage, or chown -R 10001:10001 /app/storage", init_valid),
                (f"docker-compose.yml services missing blackbox-storage-init service_completed_successfully dependency: {', '.join(missing_storage_deps)}", len(missing_storage_deps) == 0),
            ] if not ok
        ],
    ))

    return results


def run_all_invariants(repo: Path) -> dict[str, Any]:
    checks = (
        check_platform_boundaries(repo)
        + check_rust_security_and_reliability(repo)
        + check_ios_invariants(repo)
        + check_web_and_infra_invariants(repo)
    )
    passed = [c for c in checks if c.passed]
    failed = [c for c in checks if not c.passed]
    by_sev = {"P0": 0, "P1": 0, "P2": 0}
    for c in failed:
        by_sev[c.severity] = by_sev.get(c.severity, 0) + 1
    return {
        "total": len(checks),
        "passed": len(passed),
        "failed": len(failed),
        "failed_by_severity": by_sev,
        "pass_rate": round(len(passed) / len(checks), 4) if checks else 1.0,
        "checks": [asdict(c) for c in checks],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="BlackBox EvoLoop Invariants Scanner")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", action="store_true", help="Emit JSON report")
    parser.add_argument("--strict", action="store_true", help="Exit 1 if any invariant fails")
    args = parser.parse_args()

    report = run_all_invariants(args.repo.resolve())
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(
            f"Invariants: {report['passed']}/{report['total']} passed "
            f"(failed: P0={report['failed_by_severity']['P0']}, "
            f"P1={report['failed_by_severity']['P1']}, "
            f"P2={report['failed_by_severity']['P2']})"
        )
        for c in report["checks"]:
            mark = "PASS" if c["passed"] else "FAIL"
            print(f"  [{mark}] [{c['severity']}] {c['id']} — {c['summary']}")
            if not c["passed"]:
                for ev in c["evidence"]:
                    print(f"         -> {ev}")

    if args.strict and report["failed"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
