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


def _plist_string_value(path: Path, key: str) -> str | None:
    """Extract a top-level XML plist <string> value for `key` with nesting awareness (no pyexpat)."""
    if not path.exists():
        return None
    text = re.sub(r"<!--[\s\S]*?-->", "", _read_text(path))
    token_re = re.compile(
        r"<dict\s*/>"
        r"|<dict(?:\s[^>]*)?>"
        r"|</dict>"
        r"|<key>([\s\S]*?)</key>"
        r"|<string>([\s\S]*?)</string>"
        r"|<(?:array|data|date|integer|real|true|false)(?:\s[^>]*)?/?>",
    )
    dict_depth = 0
    pending_key: str | None = None
    for m in token_re.finditer(text):
        tok = m.group(0)
        if tok.startswith("<dict") and tok.endswith("/>"):
            if dict_depth == 1:
                pending_key = None
        elif tok.startswith("<dict"):
            if dict_depth == 1:
                pending_key = None
            dict_depth += 1
        elif tok == "</dict>":
            dict_depth = max(0, dict_depth - 1)
            if dict_depth < 1:
                pending_key = None
        elif m.group(1) is not None:
            if dict_depth == 1:
                pending_key = m.group(1).strip()
        elif m.group(2) is not None:
            if dict_depth == 1:
                if pending_key == key:
                    return m.group(2).strip()
                pending_key = None
        else:
            if dict_depth == 1:
                pending_key = None
    return None


def _skip_string_literal(text: str, idx: int) -> int | None:
    """If a Rust/Swift/TS string or char literal starts at `idx`, return the index right after it."""
    n = len(text)
    ch = text[idx]
    # Rust raw string r#*"..."#*
    if ch == "r" and (idx == 0 or not (text[idx - 1].isalnum() or text[idx - 1] == "_")):
        j = idx + 1
        while j < n and text[j] == "#":
            j += 1
        if j < n and text[j] == '"':
            hashes = j - (idx + 1)
            end_seq = '"' + ("#" * hashes)
            end_pos = text.find(end_seq, j + 1)
            return end_pos + len(end_seq) if end_pos != -1 else n
    # Swift raw string #+"..."#+ or #+"""..."""#+
    if ch == "#":
        j = idx
        while j < n and text[j] == "#":
            j += 1
        hashes = j - idx
        if text.startswith('"""', j):
            end_seq = '"""' + ("#" * hashes)
            end_pos = text.find(end_seq, j + 3)
            return end_pos + len(end_seq) if end_pos != -1 else n
        if j < n and text[j] == '"':
            end_seq = '"' + ("#" * hashes)
            end_pos = text.find(end_seq, j + 1)
            return end_pos + len(end_seq) if end_pos != -1 else n
    # Swift multiline string """...""" (with Swift \(...) interpolation awareness)
    if text.startswith('"""', idx):
        j = idx + 3
        while j < n:
            if text.startswith('"""', j):
                return j + 3
            if text[j] == "\\":
                if j + 1 < n and text[j + 1] == "(":
                    j = _skip_balanced_parens(text, j + 2)
                    continue
                j += 2
                continue
            j += 1
        return n
    # Standard double-quoted string "..." (supporting Swift \(...) interpolation)
    if ch == '"':
        j = idx + 1
        while j < n:
            if text[j] == "\\":
                if j + 1 < n and text[j + 1] == "(":
                    j = _skip_balanced_parens(text, j + 2)
                    continue
                j += 2
                continue
            if text[j] == '"':
                return j + 1
            j += 1
        return n
    # Single-quoted TS/JS string or Rust char literal (never confuse Rust lifetimes like 'de or 'static)
    if ch == "'":
        if idx + 1 < n and text[idx + 1] == "\\":
            # Escaped char literal like '\n' or '\u{...}'
            end_pos = text.find("'", idx + 2)
            if end_pos != -1 and end_pos - idx <= 12:
                return end_pos + 1
        elif idx + 2 < n and text[idx + 2] == "'":
            return idx + 3
    return None


def _skip_balanced_parens(text: str, idx: int) -> int:
    """Advance past matching ')' starting right after '('."""
    depth = 1
    n = len(text)
    while idx < n and depth > 0:
        nxt = _skip_string_literal(text, idx)
        if nxt is not None:
            idx = nxt
            continue
        if text[idx] == "(":
            depth += 1
        elif text[idx] == ")":
            depth -= 1
        idx += 1
    return idx


def _code_span_mask(text: str) -> list[bool]:
    """Return a mask marking which character positions lie OUTSIDE string literals."""
    n = len(text)
    mask = [True] * n
    idx = 0
    while idx < n:
        nxt = _skip_string_literal(text, idx)
        if nxt is not None:
            for k in range(idx, min(nxt, n)):
                mask[k] = False
            idx = nxt
        else:
            idx += 1
    return mask


def _extract_brace_block(text: str, header_regex: str) -> str:
    """Extract `<header>...{ ... }` using balanced braces outside string literals."""
    mask = _code_span_mask(text)
    n = len(text)
    for match in re.finditer(header_regex, text):
        if match.start() < n and not mask[match.start()]:
            continue
        brace_idx = match.end()
        while brace_idx < n:
            if not mask[brace_idx]:
                brace_idx += 1
                continue
            if text[brace_idx] == "{":
                break
            if text[brace_idx] == ";":
                brace_idx = n
                break
            brace_idx += 1
        if brace_idx >= n or text[brace_idx] != "{":
            continue
        depth = 1
        idx = brace_idx + 1
        while idx < n and depth > 0:
            if not mask[idx]:
                idx += 1
                continue
            if text[idx] == "{":
                depth += 1
            elif text[idx] == "}":
                depth -= 1
            idx += 1
        if depth == 0:
            return text[match.start() : idx]
    return ""


def _extract_const_statement(text: str, name: str) -> str:
    """Extract `const <name>: &str = ...;` ending at the first ';' outside string literals."""
    mask = _code_span_mask(text)
    n = len(text)
    for match in re.finditer(rf"\bconst\s+{re.escape(name)}\s*:\s*&str\s*=", text):
        if match.start() < n and not mask[match.start()]:
            continue
        idx = match.end()
        while idx < n:
            if mask[idx] and text[idx] == ";":
                return text[match.start() : idx + 1]
            idx += 1
    return ""


def _extract_paren_calls(text: str, callee_regex: str) -> list[str]:
    """Return balanced argument substrings for every call matching `<callee_regex>(` outside string literals."""
    mask = _code_span_mask(text)
    n = len(text)
    calls: list[str] = []
    for match in re.finditer(rf"{callee_regex}\s*\(", text):
        if match.start() < n and not mask[match.start()]:
            continue
        start = match.end()
        end_after = _skip_balanced_parens(text, start)
        if end_after <= n and end_after > start and text[end_after - 1] == ")":
            calls.append(text[start : end_after - 1])
    return calls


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

    # 16. Promoted (Season 2 Gen 14): social_notifications joins social_generation_tasks on t.job_id (never nonexistent t.id)
    social_notif_prod = _strip_code_comments(
        _read_text(api_shell / "social_notifications.rs").split("#[cfg(test)]", 1)[0]
    )
    claim_sql_body = _extract_const_statement(social_notif_prod, "CLAIM_PENDING_DELIVERY_SQL")
    notif_uses_job_id = bool(
        re.search(
            r"social_generation_tasks\s+(?:AS\s+)?(\w+)\s+ON\s+(?:\1\.job_id\s*=\s*n\.task_id|n\.task_id\s*=\s*\1\.job_id)",
            claim_sql_body,
            re.I,
        )
    )
    notif_uses_bad_t_id = bool(
        re.search(
            r"social_generation_tasks\s+(?:AS\s+)?(\w+)\s+ON\s+(?:\1\.id\s*=\s*n\.task_id|n\.task_id\s*=\s*\1\.id)",
            social_notif_prod,
            re.I,
        )
    )
    results.append(InvariantResult(
        id="reliability.rust_social_notifications_job_id_join",
        island="rust-reliability",
        severity="P0",
        passed=notif_uses_job_id and not notif_uses_bad_t_id,
        summary="social_notifications::CLAIM_PENDING_DELIVERY_SQL joins social_generation_tasks on job_id = n.task_id (never nonexistent .id)",
        evidence=[
            msg for msg, ok in [
                ("social_notifications.rs::CLAIM_PENDING_DELIVERY_SQL missing `social_generation_tasks <alias> ON <alias>.job_id = n.task_id`", notif_uses_job_id),
                ("social_notifications.rs still references nonexistent `<alias>.id = n.task_id` join", not notif_uses_bad_t_id),
            ] if not ok
        ],
    ))

    # 17. Promoted (Season 2 Gen 14 Critic Catch): social_generation forwards all 8 extended sampling/reasoning params & Gemini preserves explicit reasoning_budget
    social_gen_prod = _strip_code_comments(
        _read_text(api_shell / "social_generation.rs").split("#[cfg(test)]", 1)[0]
    )
    sg_opts_body = _extract_brace_block(social_gen_prod, r"\bfn\s+social_generation_options\b")
    sg_usage_body = _extract_brace_block(social_gen_prod, r"\bfn\s+social_usage_request\b")
    sg_generate_body = _extract_brace_block(social_gen_prod, r"\basync\s+fn\s+generate\b")
    extended_fields = (
        "presence_penalty",
        "frequency_penalty",
        "seed",
        "top_k",
        "reasoning_budget",
        "reasoning_enabled",
        "response_format",
        "parallel_tool_calls",
    )
    missing_opts_fields = [
        f for f in extended_fields if not re.search(rf"\b{f}\s*:\s*generation\.{f}\b", sg_opts_body)
    ]
    missing_usage_fields = [
        f for f in extended_fields if not re.search(rf"\b{f}\s*:\s*generation\.{f}\b", sg_usage_body)
    ]
    generate_wires_helpers = (
        "social_generation_options(" in sg_generate_body
        and "social_usage_request(" in sg_generate_body
    )
    text_runtime_prod = _strip_code_comments(
        _read_text(pgw / "text_runtime.rs").split("#[cfg(test)]", 1)[0]
    )
    gemini_arm = _extract_brace_block(text_runtime_prod, r"\bAdapterKind::Gemini\s*=>")
    budget_chain_match = re.search(
        r"if\s+let\s+Some\(\s*(\w+)\s*\)\s*=\s*options\.reasoning_budget\s*\{[^}]*thinkingBudget[^}]*\1[^}]*\}\s*"
        r"else\s+if\s+options\.thinking_mode\s*==\s*\"enabled\"\s*\{[^}]*thinkingBudget[^}]*-1[^}]*\}",
        gemini_arm,
    )
    post_chain = gemini_arm[budget_chain_match.end() :] if budget_chain_match else ""
    post_chain_clobbers = bool(re.search(r'thinkingBudget[^;]*-1', post_chain))
    gemini_preserves_budget = bool(budget_chain_match) and not post_chain_clobbers
    results.append(InvariantResult(
        id="reliability.rust_social_generation_extended_params_and_gemini_budget",
        island="rust-reliability",
        severity="P1",
        passed=(
            not missing_opts_fields
            and not missing_usage_fields
            and generate_wires_helpers
            and gemini_preserves_budget
        ),
        summary="social_generation forwards all 8 extended sampling/reasoning params from generation.* into options & usage_write, and Gemini preserves explicit reasoning_budget over -1",
        evidence=[
            msg for msg, ok in [
                (f"social_generation.rs::social_generation_options missing `generation.<field>` forwarding for: {', '.join(missing_opts_fields)}", not missing_opts_fields),
                (f"social_generation.rs::social_usage_request missing `generation.<field>` forwarding for: {', '.join(missing_usage_fields)}", not missing_usage_fields),
                ("social_generation.rs::generate missing call to social_generation_options() or social_usage_request()", generate_wires_helpers),
                ("provider-gateway/src/text_runtime.rs Gemini adapter does not chain explicit `options.reasoning_budget` before `else if options.thinking_mode == \"enabled\"` without later -1 clobber", gemini_preserves_budget),
            ] if not ok
        ],
    ))

    # 18. Promoted (Season 2 Gen 20 Critic Catch): conversations export joins ai_characters (never bare characters) & active-branch CTEs guard cycles
    has_bad_characters_join = bool(re.search(r"\bJOIN\s+characters\b", conv_prod, re.I))
    export_meta_body = _extract_brace_block(conv_prod, r"\bfn\s+export_conversation_meta_sql\b")
    export_joins_ai_chars = bool(re.search(r"\bJOIN\s+ai_characters\b", export_meta_body, re.I))
    cte_failures: list[str] = []
    for fn_name in (
        "search_conversation_messages_sql",
        "list_bookmarks_sql",
        "export_active_messages_sql",
    ):
        fn_body = _extract_brace_block(conv_prod, rf"\bfn\s+{fn_name}\b")
        has_cte = bool(re.search(r"WITH\s+RECURSIVE\s+effective_active_messages\b", fn_body, re.I))
        has_path_append = bool(re.search(r"child\.path\s*\|\|\s*parent\.id", fn_body, re.I))
        has_cycle = bool(re.search(r"NOT\s*\(\s*parent\.id\s*=\s*ANY\s*\(\s*child\.path\s*\)\s*\)", fn_body, re.I))
        has_outer_from = bool(re.search(r"FROM\s+effective_active_messages\b", fn_body, re.I))
        if not (has_cte and has_path_append and has_cycle and has_outer_from):
            cte_failures.append(
                f"conversations.rs::{fn_name} missing cycle-protected effective_active_messages CTE (path append / ANY guard / FROM)"
            )
    results.append(InvariantResult(
        id="reliability.rust_export_joins_ai_characters_and_cte_cycle_guard",
        island="rust-reliability",
        severity="P0",
        passed=(not has_bad_characters_join) and export_joins_ai_chars and not cte_failures,
        summary="Conversation export joins ai_characters (never bare characters) and search/bookmarks/export use cycle-protected effective_active_messages CTEs",
        evidence=(
            (["conversations.rs contains invalid bare `JOIN characters` table reference"] if has_bad_characters_join else [])
            + (["conversations.rs::export_conversation_meta_sql missing `JOIN ai_characters`"] if not export_joins_ai_chars else [])
            + cte_failures
        ),
    ))

    # 19. Promoted (Season 2 Gen 17 Critic Catch): AI daily moment quota excludes user-authored moments
    social_sched_prod = _strip_code_comments(
        _read_text(api_shell / "social_scheduler.rs").split("#[cfg(test)]", 1)[0]
    )
    quota_sql = _extract_const_statement(social_sched_prod, "MOMENT_DAILY_QUOTA_QUERY")
    sched_fn_body = _extract_brace_block(social_sched_prod, r"\basync\s+fn\s+schedule_character\b")
    ai_moments_subquery_match = re.search(
        r"FROM\s+ai_moments\b[\s\S]*?(?=\)\s*\+|;\s*$|\Z)",
        quota_sql,
        re.I,
    )
    ai_moments_clause = ai_moments_subquery_match.group(0) if ai_moments_subquery_match else ""
    quota_excludes_user = bool(
        re.search(
            r"\bAND\s+trigger_type\s*(?:<>|!=|IS\s+DISTINCT\s+FROM)\s*'user'",
            ai_moments_clause,
            re.I,
        )
        and "MOMENT_DAILY_QUOTA_QUERY" in sched_fn_body
    )
    results.append(InvariantResult(
        id="reliability.rust_social_quota_excludes_user_moments",
        island="rust-reliability",
        severity="P1",
        passed=quota_excludes_user,
        summary="social_scheduler::MOMENT_DAILY_QUOTA_QUERY excludes user-authored moments (AND trigger_type <> 'user') in ai_moments subquery",
        evidence=["rust/crates/api-shell/src/social_scheduler.rs missing `AND trigger_type <> 'user'` in ai_moments subquery of MOMENT_DAILY_QUOTA_QUERY or unused in schedule_character"] if not quota_excludes_user else [],
    ))

    def _prod_before_mod_tests(path: Path) -> str:
        raw = _read_text(path)
        return _strip_code_comments(
            re.split(
                r"(?m)^#\[cfg\(test\)\](?:\s*#\[[^\]]*\])*\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+tests\b",
                raw,
                maxsplit=1,
            )[0]
        )

    def _extract_fn_body(text: str, fn_pattern: str) -> str:
        m = re.search(fn_pattern, text)
        if not m:
            return ""
        mask = _code_span_mask(text)
        idx = text.find("(", m.end())
        while idx != -1 and not mask[idx]:
            idx = text.find("(", idx + 1)
        if idx == -1:
            return ""
        depth = 0
        pos = idx
        while pos < len(text):
            if mask[pos]:
                ch = text[pos]
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        pos += 1
                        break
            pos += 1
        brace = text.find("{", pos)
        while brace != -1 and not mask[brace]:
            brace = text.find("{", brace + 1)
        if brace == -1:
            return ""
        bdepth = 0
        end = brace
        while end < len(text):
            if mask[end]:
                ch = text[end]
                if ch == "{":
                    bdepth += 1
                elif ch == "}":
                    bdepth -= 1
                    if bdepth == 0:
                        return text[brace : end + 1]
            end += 1
        return ""

    # 20. Promoted (Live Debug Fix #1): Manual Hindsight retain omits update_mode when non-null document_id is absent
    memory_prod = _prod_before_mod_tests(api_shell / "public_api" / "memory.rs")
    manual_retain_body = _extract_fn_body(memory_prod, r"\bfn\s+manual_memory_retain_body\b")
    create_manual_body = _extract_fn_body(memory_prod, r"\bpub\s+async\s+fn\s+create_manual_memory\b")
    has_manual_retain_fn = bool(manual_retain_body)
    create_calls_manual_retain = "manual_memory_retain_body(" in create_manual_body
    manual_retain_has_non_null_doc_id = bool(
        re.search(r'"document_id"\s*:\s*(?!null\b|None\b)\S', manual_retain_body)
    )
    manual_retain_sets_update_mode_without_doc_id = (
        not manual_retain_has_non_null_doc_id
        and '"update_mode"' in manual_retain_body
    )
    results.append(InvariantResult(
        id="reliability.rust_hindsight_manual_memory_no_append_without_doc_id",
        island="rust-reliability",
        severity="P0",
        passed=(
            has_manual_retain_fn
            and create_calls_manual_retain
            and not manual_retain_sets_update_mode_without_doc_id
        ),
        summary="memory::create_manual_memory uses manual_memory_retain_body and never sets update_mode without a non-null document_id (Hindsight 0.9+ requirement)",
        evidence=[
            msg for msg, ok in [
                ("public_api/memory.rs missing manual_memory_retain_body()", has_manual_retain_fn),
                ("public_api/memory.rs::create_manual_memory does not call manual_memory_retain_body()", create_calls_manual_retain),
                ("public_api/memory.rs::manual_memory_retain_body references \"update_mode\" without a non-null \"document_id\"", not manual_retain_sets_update_mode_without_doc_id),
            ] if not ok
        ],
    ))

    # 21. Promoted (Live Debug Fix #4 & Critic Hardening): Social worker wakes immediately via resilient bounded BRPOP + post-commit best-effort notifications
    social_worker_prod = _prod_before_mod_tests(api_shell / "social_worker.rs")
    receive_blocking_body = _extract_brace_block(social_worker_prod, r"\bpub\s+async\s+fn\s+receive_blocking\b")
    wait_consume_body = _extract_brace_block(social_worker_prod, r"\bpub\s+async\s+fn\s+wait_and_consume_once\b")
    notify_task_body = _extract_brace_block(social_worker_prod, r"\bpub\s+async\s+fn\s+notify_task_best_effort\b")
    backend_runtime_prod = _prod_before_mod_tests(api_shell / "backend_runtime.rs")
    domain_worker_body = _extract_brace_block(backend_runtime_prod, r"\basync\s+fn\s+run_moments_diary_domain_worker\b")
    diary_prod = _prod_before_mod_tests(api_shell / "public_api" / "diary.rs")
    moments_prod = _prod_before_mod_tests(api_shell / "public_api" / "moments.rs")
    social_api_prod = _prod_before_mod_tests(api_shell / "public_api" / "social.rs")
    social_sched_prod_full = _prod_before_mod_tests(api_shell / "social_scheduler.rs")
    gen_diary_body = _extract_brace_block(diary_prod, r"\bpub\s+async\s+fn\s+generate_diary\b")
    gen_moment_body = _extract_brace_block(moments_prod, r"\bpub\s+async\s+fn\s+generate_moment\b")
    comment_moment_body = _extract_brace_block(moments_prod, r"\bpub\s+async\s+fn\s+comment_on_moment\b")
    retry_social_body = _extract_brace_block(social_api_prod, r"\bpub\s+async\s+fn\s+retry_social_task\b")
    sched_run_body = _extract_brace_block(social_sched_prod_full, r"\bpub\s+async\s+fn\s+run\b")

    brpop_var_match = re.search(r"\blet\s+(\w+)\s*=\s*brpop_timeout_secs\s*\(", receive_blocking_body)
    brpop_var = brpop_var_match.group(1) if brpop_var_match else ""
    sw_brpop_ok = bool(
        brpop_var
        and re.search(rf"\.brpop\s*\([^,]+,\s*{re.escape(brpop_var)}\s*\)", receive_blocking_body)
        and ".set_connection_timeout(" in receive_blocking_body
        and ".set_response_timeout(" in receive_blocking_body
    )
    wait_id_match = re.search(
        r"\blet\s+Some\(\s*(\w+)\s*\)\s*=\s*queue\.receive_blocking\s*\(",
        wait_consume_body,
    )
    wait_id_var = wait_id_match.group(1) if wait_id_match else ""
    sw_wait_consume_ok = bool(
        wait_id_var
        and re.search(rf"\bexecute_received_task\s*\(\s*state\s*,\s*{re.escape(wait_id_var)}\s*\)", wait_consume_body)
    )
    queued_guard_match = re.search(
        r"if\s+task\.status\s*!=\s*SocialTaskStatus::Queued\s*\{\s*return\s*;\s*\}",
        notify_task_body,
    )
    notify_call_idx = notify_task_body.find("notify_queue_best_effort(")
    sw_notify_queued_guard = bool(
        queued_guard_match and notify_call_idx > queued_guard_match.end()
    )
    worker_uses_brpop = bool(
        "wait_and_consume_once(" in domain_worker_body
        and "SERVICE_UNAVAILABLE" in domain_worker_body
        and not re.search(r"\bsleep\s*\(\s*cadence\.idle_wait\s*\(", domain_worker_body)
    )

    def _notifies_after(fn_body: str, anchor_pattern: str) -> bool:
        anchor = re.search(anchor_pattern, fn_body)
        notify = re.search(r"\bnotify_task_best_effort\s*\(", fn_body)
        return bool(anchor and notify and notify.start() > anchor.end())

    endpoints_notify = (
        _notifies_after(gen_diary_body, r"tx\.commit\(\)\.await\?")
        and _notifies_after(gen_moment_body, r"tx\.commit\(\)\.await\?")
        and _notifies_after(comment_moment_body, r"tx\.commit\(\)\.await\?")
        and _notifies_after(retry_social_body, r"retry_task\s*\(")
    )
    sched_created_block = _extract_brace_block(
        sched_run_body,
        r'\bif\s+result\.decision\s*==\s*"created"[\s\S]*?result\.notify_queued',
    )
    scheduler_notifies_created = "notify_queue_best_effort(" in sched_created_block
    results.append(InvariantResult(
        id="reliability.rust_social_worker_fast_wakeup",
        island="rust-reliability",
        severity="P1",
        passed=(
            sw_brpop_ok
            and sw_wait_consume_ok
            and sw_notify_queued_guard
            and worker_uses_brpop
            and endpoints_notify
            and scheduler_notifies_created
        ),
        summary="Social worker waits on resilient bounded Redis BRPOP and all submit/retry/scheduler paths publish post-commit best-effort wakeups",
        evidence=[
            msg for msg, ok in [
                ("social_worker.rs::receive_blocking missing clamped timeout_secs passed to .brpop(), set_connection_timeout(), or set_response_timeout()", sw_brpop_ok),
                ("social_worker.rs::wait_and_consume_once missing receive_blocking() -> execute_received_task(state, id)", sw_wait_consume_ok),
                ("social_worker.rs::notify_task_best_effort missing `if task.status != SocialTaskStatus::Queued { return; }` before notify_queue_best_effort()", sw_notify_queued_guard),
                ("backend_runtime.rs::run_moments_diary_domain_worker missing wait_and_consume_once() + SERVICE_UNAVAILABLE fallback or still sleeps unconditionally", worker_uses_brpop),
                ("One of diary/moments/comment/retry handlers missing post-commit notify_task_best_effort()", endpoints_notify),
                ("social_scheduler.rs::run missing notify_queue_best_effort() inside `if result.decision == \"created\" && result.notify_queued` block", scheduler_notifies_created),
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

    # 11. Promoted (Season 2 Gen 15 Critic Catch): Info-{Dev,Prod}.plist declare NSPhotoLibraryAddUsageDescription & ChatView fences draft persistence on cacheGeneration
    plist_errors: list[str] = []
    for plist_name in ("Info-Dev.plist", "Info-Prod.plist"):
        plist_path = ios_app / plist_name
        if not plist_path.exists():
            plist_errors.append(f"missing ios/BlackBox/{plist_name}")
            continue
        desc = _plist_string_value(plist_path, "NSPhotoLibraryAddUsageDescription")
        if not desc:
            plist_errors.append(f"ios/BlackBox/{plist_name} missing non-empty NSPhotoLibraryAddUsageDescription")
    chat_view_clean = _strip_code_comments(_read_text(ios_app / "Chat" / "ChatView.swift"))
    can_persist_body = _extract_brace_block(chat_view_clean, r"\bvar\s+canPersistDraft\s*:\s*Bool\b")
    sched_draft_body = _extract_brace_block(chat_view_clean, r"\bfunc\s+scheduleDraftSave\b")
    can_persist_fenced = (
        "appState.authState == .authenticated" in can_persist_body
        and "appState.cacheGeneration == expectedGeneration" in can_persist_body
    )
    sleep_pos = sched_draft_body.find("Task.sleep")
    save_pos = sched_draft_body.find("chatDrafts.save(")
    post_sleep_slice = sched_draft_body[sleep_pos:save_pos] if (sleep_pos != -1 and save_pos > sleep_pos) else ""
    sched_guard_explicit = bool(
        re.search(
            r"\bguard\b[\s\S]*?appState\.authState\s*==\s*\.authenticated[\s\S]*?appState\.cacheGeneration\s*==\s*expectedGeneration[\s\S]*?else\s*\{\s*return\s*\}",
            post_sleep_slice,
        )
        or re.search(
            r"\bguard\b[\s\S]*?appState\.cacheGeneration\s*==\s*expectedGeneration[\s\S]*?appState\.authState\s*==\s*\.authenticated[\s\S]*?else\s*\{\s*return\s*\}",
            post_sleep_slice,
        )
        or re.search(r"\bguard\s+(?:self\.)?canPersistDraft\b[\s\S]*?else\s*\{\s*return\s*\}", post_sleep_slice)
    )
    results.append(InvariantResult(
        id="ios.chat_draft_logout_fence_and_photo_plist",
        island="ios-core",
        severity="P0",
        passed=not plist_errors and can_persist_fenced and sched_guard_explicit,
        summary="Info-{Dev,Prod}.plist declare top-level NSPhotoLibraryAddUsageDescription and ChatView fences draft persistence on authState + cacheGeneration",
        evidence=(
            plist_errors
            + (["ChatView.swift::canPersistDraft missing authState + cacheGeneration fence"] if not can_persist_fenced else [])
            + (["ChatView.swift::scheduleDraftSave missing post-sleep guard (authState + cacheGeneration -> return) before chatDrafts.save"] if not sched_guard_explicit else [])
        ),
    ))

    # 12. Promoted (Season 2 Gen 17 Critic Catch): Every SocialGenerationScope uses canonical ServerIdentity.storageKey(for:)
    scope_bad_calls: list[str] = []
    scope_total_calls = 0
    social_gen_view_calls = 0
    if ios_app.exists():
        for fp in sorted(ios_app.rglob("*.swift")):
            clean_swift = _strip_code_comments(_read_text(fp))
            calls = _extract_paren_calls(clean_swift, r"\bSocialGenerationScope(?:\s*\.\s*init)?")
            if not calls:
                continue
            rel = str(fp.relative_to(repo))
            for args_text in calls:
                scope_total_calls += 1
                if fp.name == "SocialGenerationView.swift":
                    social_gen_view_calls += 1
                has_canonical_server = bool(
                    re.search(r"\bserver\s*:\s*ServerIdentity\.storageKey\(\s*for\s*:", args_text)
                )
                if "baseURL.absoluteString" in args_text or not has_canonical_server:
                    scope_bad_calls.append(f"{rel}: SocialGenerationScope({args_text.strip()[:90]})")
    results.append(InvariantResult(
        id="ios.social_generation_scope_canonical_server_key",
        island="ios-core",
        severity="P1",
        passed=social_gen_view_calls > 0 and scope_total_calls > 0 and not scope_bad_calls,
        summary="All SocialGenerationScope(.init) constructions bind `server: ServerIdentity.storageKey(for:)` instead of raw URLs",
        evidence=(
            (["SocialGenerationView.swift missing SocialGenerationScope(...) construction"] if social_gen_view_calls == 0 else [])
            + scope_bad_calls[:10]
        ),
    ))

    # 13. Promoted (Season 2 Gen 18 Critic Catch): UsageDailyTrendChart builds a timeZone-bound Calendar and passes it to BarMark, chartXAxis .stride, and Chart environment
    usage_clean = _strip_code_comments(usage_swift)
    chart_body = _extract_brace_block(usage_clean, r"\bstruct\s+UsageDailyTrendChart\b")
    chart_cal_prop = _extract_brace_block(chart_body, r"\bvar\s+chartCalendar\s*:\s*Calendar\b")
    chart_cal_sets_tz = bool(re.search(r"\.\s*timeZone\s*=\s*timeZone\b", chart_cal_prop))
    cal_aliases = {"chartCalendar"}
    for m in re.finditer(r"\b(?:let|var)\s+(\w+)\s*=\s*chartCalendar\b", chart_body):
        cal_aliases.add(m.group(1))
    cal_alt_re = "|".join(re.escape(name) for name in sorted(cal_aliases))

    barmark_calls = _extract_paren_calls(chart_body, r"\bBarMark")
    barmark_has_calendar = bool(barmark_calls) and all(
        bool(re.search(rf"\bcalendar\s*:\s*(?:{cal_alt_re})\b", call))
        for call in barmark_calls
    )
    xaxis_body = _extract_brace_block(chart_body, r"\.chartXAxis\b")
    stride_calls = _extract_paren_calls(xaxis_body, r"\.stride")
    stride_has_calendar = bool(stride_calls) and all(
        bool(re.search(rf"\bcalendar\s*:\s*(?:{cal_alt_re})\b", call))
        for call in stride_calls
    )
    chart_env_tz = bool(
        re.search(r"\.environment\(\s*\\\.timeZone\s*,\s*timeZone\s*\)", chart_body)
        and re.search(rf"\.environment\(\s*\\\.calendar\s*,\s*(?:{cal_alt_re})\s*\)", chart_body)
    )
    results.append(InvariantResult(
        id="ios.usage_charts_explicit_calendar_and_timezone",
        island="ios-ux-a11y",
        severity="P1",
        passed=chart_cal_sets_tz and barmark_has_calendar and stride_has_calendar and chart_env_tz,
        summary="UsageDailyTrendChart sets chartCalendar.timeZone = timeZone and passes it to BarMark, chartXAxis .stride, and Chart environment",
        evidence=[
            msg for msg, ok in [
                ("UsageView.swift::UsageDailyTrendChart.chartCalendar missing `.timeZone = timeZone`", chart_cal_sets_tz),
                ("UsageView.swift::UsageDailyTrendChart BarMark missing `calendar: <chartCalendar>`", barmark_has_calendar),
                ("UsageView.swift::UsageDailyTrendChart .chartXAxis .stride missing `calendar: <chartCalendar>`", stride_has_calendar),
                ("UsageView.swift::UsageDailyTrendChart missing `.environment(\\.timeZone, timeZone)` and `.environment(\\.calendar, <chartCalendar>)`", chart_env_tz),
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

    # 12. Promoted (Season 2 Gen 19 Critic Catch): Admin task-default clear locks row FOR UPDATE, guards audit on rows_affected, and renders clearError inside AlertDialogContent
    admin_prod_clean = _strip_code_comments(
        _read_text(repo / "rust" / "crates" / "api-shell" / "src" / "public_api" / "admin.rs").split("#[cfg(test)]", 1)[0]
    )
    clear_detail_body = _extract_brace_block(
        admin_prod_clean,
        r"\bfn\s+admin_model_task_default_detail_for_clear_query\b",
    )
    audit_guard_fn_body = _extract_brace_block(
        admin_prod_clean,
        r"\bfn\s+should_audit_task_default_clear\b",
    )
    clear_fn_body = _extract_brace_block(
        admin_prod_clean,
        r"\bpub\s+async\s+fn\s+clear_admin_model_task_default\b",
    )
    clear_has_for_update = bool(re.search(r"FOR\s+UPDATE\s+OF\s+defaults\b", clear_detail_body, re.I))
    clear_uses_locked_detail = "admin_model_task_default_detail_for_clear_query()" in clear_fn_body
    audit_guard_checks_rows = bool(re.search(r"\brows_affected\s*(?:==\s*1|>\s*0)\b", audit_guard_fn_body))
    guard_pos = clear_fn_body.find("should_audit_task_default_clear(deleted.rows_affected())")
    audit_pos = clear_fn_body.find("admin_model_task_default_clear_audit_insert_query()")
    clear_guards_audit = guard_pos != -1 and audit_pos != -1 and guard_pos < audit_pos

    task_defaults_tsx = _strip_code_comments(
        _read_text(fe_src / "components" / "admin" / "model-task-defaults-section.tsx")
    )
    dialog_bodies = re.findall(r"<AlertDialogContent\b[\s\S]*?</AlertDialogContent>", task_defaults_tsx)
    clear_error_in_dialog = any(
        ("clearError" in body and "clearDefaultFailed" in body) for body in dialog_bodies
    )
    results.append(InvariantResult(
        id="web.admin_task_default_clear_lock_and_dialog_alert",
        island="web-admin-ops",
        severity="P1",
        passed=(
            clear_has_for_update
            and clear_uses_locked_detail
            and audit_guard_checks_rows
            and clear_guards_audit
            and clear_error_in_dialog
        ),
        summary="Admin task-default clear locks row FOR UPDATE OF defaults, guards audit on rows_affected == 1, and renders clearError inside AlertDialogContent",
        evidence=[
            msg for msg, ok in [
                ("admin.rs::admin_model_task_default_detail_for_clear_query missing `FOR UPDATE OF defaults`", clear_has_for_update),
                ("admin.rs::clear_admin_model_task_default does not call admin_model_task_default_detail_for_clear_query()", clear_uses_locked_detail),
                ("admin.rs::should_audit_task_default_clear does not check `rows_affected == 1` (or `> 0`)", audit_guard_checks_rows),
                ("admin.rs::clear_admin_model_task_default missing `should_audit_task_default_clear(deleted.rows_affected())` before audit insert", clear_guards_audit),
                ("model-task-defaults-section.tsx does not render clearError alert inside <AlertDialogContent>", clear_error_in_dialog),
            ] if not ok
        ],
    ))

    # 13. Hindsight compose version sync & curl-free Python healthcheck (Hindsight 1.x-slim dropped curl/wget)
    def _strip_yaml_comments(text: str) -> str:
        cleaned_lines: list[str] = []
        for raw_line in text.splitlines():
            in_single = False
            in_double = False
            escaped = False
            cut = len(raw_line)
            for idx, ch in enumerate(raw_line):
                if in_double:
                    if escaped:
                        escaped = False
                    elif ch == "\\":
                        escaped = True
                    elif ch == '"':
                        in_double = False
                elif in_single:
                    if ch == "'":
                        in_single = False
                else:
                    if ch == '"':
                        in_double = True
                    elif ch == "'":
                        in_single = True
                    elif ch == "#" and (idx == 0 or raw_line[idx - 1].isspace()):
                        cut = idx
                        break
            cleaned_lines.append(raw_line[:cut].rstrip())
        return "\n".join(cleaned_lines)

    def _extract_yaml_indented_block(block_text: str, key: str, indent: int) -> str:
        prefix = " " * indent
        lines = block_text.splitlines()
        out: list[str] = []
        capturing = False
        for line in lines:
            if not capturing:
                m = re.match(rf"^{prefix}{re.escape(key)}:[ \t]*(.*)$", line)
                if m:
                    capturing = True
                    if m.group(1):
                        out.append(m.group(1))
                continue
            if not line.strip():
                out.append("")
                continue
            leading = len(line) - len(line.lstrip(" "))
            if leading <= indent:
                break
            out.append(line)
        return "\n".join(out)

    hindsight_rs_prod = _strip_code_comments(
        _read_text(repo / "rust" / "crates" / "api-shell" / "src" / "hindsight.rs").split("#[cfg(test)]", 1)[0]
    )
    ver_match = re.search(r'const\s+DEFAULT_HINDSIGHT_VERSION\s*:\s*&str\s*=\s*"([^"]+)"', hindsight_rs_prod)
    default_hindsight_ver = ver_match.group(1) if ver_match else ""
    hindsight_compose_errors: list[str] = []
    if not default_hindsight_ver:
        hindsight_compose_errors.append("hindsight.rs missing DEFAULT_HINDSIGHT_VERSION constant")
    for compose_name, compose_text in (
        ("docker-compose.yml", prod_compose),
        ("docker-compose.dev.yml", dev_compose),
    ):
        svc_block = _strip_yaml_comments(_extract_yaml_service_block(compose_text, "hindsight"))
        if not svc_block:
            hindsight_compose_errors.append(f"{compose_name} missing hindsight service block")
            continue
        expected_image = f"ghcr.io/vectorize-io/hindsight:{default_hindsight_ver}-slim"
        if default_hindsight_ver and not re.search(
            rf"""^[ ]{{4}}image:[ \t]*["']?{re.escape(expected_image)}["']?[ \t]*$""",
            svc_block,
            re.M,
        ):
            hindsight_compose_errors.append(
                f"{compose_name} hindsight image does not match {expected_image}"
            )
        hc_block = _extract_yaml_indented_block(svc_block, "healthcheck", 4)
        if not hc_block.strip():
            hindsight_compose_errors.append(f"{compose_name} hindsight service missing healthcheck")
            continue
        if re.search(r"^[ ]{6}disable:[ \t]*true[ \t]*$", hc_block, re.M | re.I):
            hindsight_compose_errors.append(f"{compose_name} hindsight healthcheck is disabled")
            continue
        test_block = _extract_yaml_indented_block(hc_block, "test", 6)
        if not test_block.strip():
            hindsight_compose_errors.append(f"{compose_name} hindsight healthcheck missing test command")
            continue
        if re.search(r"\b(?:curl|wget)\b", test_block):
            hindsight_compose_errors.append(
                f"{compose_name} hindsight healthcheck invokes curl/wget (removed in Hindsight 1.x-slim)"
            )
        has_python_cmd = bool(re.search(r"""(?:["']|-\s+|\b)python3?(?:["']|\b)""", test_block))
        has_readiness_path = bool(
            re.search(r"""https?://(?:127\.0\.0\.1|localhost):8888/health(?:/ready)?(?=["'\s]|$)""", test_block)
        )
        has_proxy_bypass = bool(re.search(r"ProxyHandler\s*\(\s*\{\s*\}\s*\)", test_block))
        if not (has_python_cmd and has_readiness_path and has_proxy_bypass):
            hindsight_compose_errors.append(
                f"{compose_name} hindsight healthcheck test must probe /health (or /health/ready) with python and ProxyHandler({{}})"
            )
    results.append(InvariantResult(
        id="infra.compose_hindsight_version_and_python_healthcheck",
        island="infra-e2e-ci",
        severity="P0",
        passed=len(hindsight_compose_errors) == 0,
        summary="Hindsight compose images match DEFAULT_HINDSIGHT_VERSION and use a proxy-bypassing Python healthcheck (no curl/wget)",
        evidence=hindsight_compose_errors,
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
