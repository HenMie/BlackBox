#!/usr/bin/env python3
"""Generate a universal iOS software source (appstore.json + landing page) for BlackBox.

Compatible with:
- Chinese on-device signers: 万能签 (wnqapp), 全能签, 轻松签 (ESign), GBox
- AltStore-spec signers: AltStore, SideStore, Feather, TrollApps

Outputs into --output-dir:
- appstore.json  Canonical software source JSON (flat latest fields + versions[])
- icon.png       1024x1024 AppIcon copied from ios/BlackBox/Assets.xcassets
- index.html     Mobile-friendly Warm Paper landing page with one-click copy/import
- .nojekyll      Disable Jekyll processing on GitHub Pages
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import html
import ipaddress
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

TZ_SHANGHAI = datetime.timezone(datetime.timedelta(hours=8))
DEFAULT_REPO = "HenMie/BlackBox"
ACCENT_COLOR = "#A95536"
SOURCE_IDENTIFIER = "com.henmie.blackbox.source"
IPA_ASSET_RE = re.compile(r"^BlackBox-(?P<ver>.+)-unsigned\.ipa$")
SEMVER_RE = re.compile(r"^v?(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)(?:-(?P<pre>.+))?$")
UNSIGNED_NOTE_MARKER = "<!-- unsigned-ipa -->"


@dataclasses.dataclass(frozen=True)
class ProjectMetadata:
    bundle_identifier: str
    min_os_version: str
    marketing_version: str
    build_version: str
    display_name: str
    privacy_permissions: dict[str, str]


@dataclasses.dataclass(frozen=True)
class ReleaseEntry:
    tag_name: str
    version: str
    build_version: str
    published_at: datetime.datetime
    date_iso: str
    date_display: str
    release_url: str
    asset_name: str
    download_url: str
    size: int
    sha256: str | None
    sha256_url: str | None
    description: str
    prerelease: bool


def validate_https_url(url: str, label: str) -> str:
    cleaned = url.strip()
    if not cleaned:
        raise ValueError(f"{label} must not be empty")
    if any(ch.isspace() or ord(ch) < 0x20 for ch in cleaned):
        raise ValueError(f"{label} must not contain whitespace or control characters")
    parsed = urllib.parse.urlsplit(cleaned)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"{label} must be an absolute https:// URL, got: {cleaned!r}")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"{label} must not embed credentials")
    return cleaned


def validate_download_proxy_prefix(prefix: str) -> str:
    cleaned = prefix.strip()
    if not cleaned:
        return ""
    validate_https_url(cleaned, "download_proxy_prefix")
    parsed = urllib.parse.urlsplit(cleaned)
    if parsed.query or parsed.fragment:
        raise ValueError("download_proxy_prefix must not include query parameters or fragments")
    host = (parsed.hostname or "").lower()
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith((".local", ".internal", ".localhost")):
        raise ValueError(f"download_proxy_prefix must target a public host, got: {host!r}")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (
        ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved
    ):
        raise ValueError(f"download_proxy_prefix must not target a private/local IP: {host!r}")
    return cleaned.rstrip("/") + "/"


def rewrite_download_url(raw_url: str, proxy_prefix: str) -> str:
    validated = validate_https_url(raw_url, "downloadURL")
    if not proxy_prefix:
        return validated
    return f"{proxy_prefix}{validated}"


def default_site_base_url(repo: str) -> str:
    parts = repo.strip().split("/")
    if len(parts) != 2 or not all(parts):
        raise ValueError(f"repo must look like owner/name, got: {repo!r}")
    owner, name = parts
    return f"https://{owner.lower()}.github.io/{name}"


def _extract_single_yaml_scalar(text: str, key: str) -> str:
    pattern = re.compile(rf"^\s*{re.escape(key)}:\s*['\"]?([^'\"#\r\n]+?)['\"]?\s*(?:#.*)?$", re.MULTILINE)
    matches = sorted({m.group(1).strip() for m in pattern.finditer(text) if m.group(1).strip()})
    if len(matches) != 1:
        raise ValueError(f"Expected unique {key} in ios/project.yml, found: {matches}")
    return matches[0]


def _extract_app_bundle_identifier(yml_text: str) -> str:
    match = re.search(
        r"^  BlackBox:\s*\n(?P<body>(?:^(?:    .*|\s*)\n)*)",
        yml_text,
        re.MULTILINE,
    )
    if not match:
        raise ValueError("Could not locate 'BlackBox:' target block in ios/project.yml")
    return _extract_single_yaml_scalar(match.group("body"), "PRODUCT_BUNDLE_IDENTIFIER")


def _parse_plist_string_entries(plist_text: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    pattern = re.compile(
        r"<key>\s*([^<]+?)\s*</key>\s*<string>\s*([^<]*?)\s*</string>",
        re.DOTALL,
    )
    for match in pattern.finditer(plist_text):
        key = html.unescape(match.group(1)).strip()
        value = html.unescape(match.group(2)).strip()
        if key:
            entries[key] = value
    return entries


def read_project_metadata(repo_root: Path) -> ProjectMetadata:
    project_yml = repo_root / "ios" / "project.yml"
    info_plist_path = repo_root / "ios" / "BlackBox" / "Info-Prod.plist"
    if not project_yml.is_file():
        raise FileNotFoundError(f"Missing {project_yml}")
    if not info_plist_path.is_file():
        raise FileNotFoundError(f"Missing {info_plist_path}")

    yml_text = project_yml.read_text(encoding="utf-8")
    bundle_id = _extract_app_bundle_identifier(yml_text)
    min_os = _extract_single_yaml_scalar(yml_text, "IPHONEOS_DEPLOYMENT_TARGET")
    marketing = _extract_single_yaml_scalar(yml_text, "MARKETING_VERSION")
    build = _extract_single_yaml_scalar(yml_text, "CURRENT_PROJECT_VERSION")

    plist_data = _parse_plist_string_entries(info_plist_path.read_text(encoding="utf-8"))
    display_name = plist_data.get("CFBundleDisplayName") or "BlackBox"
    privacy = {
        k: v
        for k, v in sorted(plist_data.items())
        if k.startswith("NS") and k.endswith("UsageDescription") and v
    }
    return ProjectMetadata(
        bundle_identifier=bundle_id,
        min_os_version=min_os,
        marketing_version=marketing,
        build_version=build,
        display_name=display_name,
        privacy_permissions=privacy,
    )


def parse_iso_timestamp(value: str) -> datetime.datetime:
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.timezone.utc)
    return dt.astimezone(TZ_SHANGHAI)


def semver_sort_key(tag_or_version: str) -> tuple[int, int, int, int, str]:
    match = SEMVER_RE.match(tag_or_version.strip())
    if not match:
        return (0, 0, 0, 0, tag_or_version)
    major = int(match.group("major"))
    minor = int(match.group("minor"))
    patch = int(match.group("patch"))
    pre = match.group("pre") or ""
    # Stable release (pre == "") ranks above prerelease of same x.y.z
    return (major, minor, patch, 1 if not pre else 0, pre)


def extract_build_version(body: str, version: str, meta: ProjectMetadata) -> str:
    escaped = re.escape(version)
    match = re.search(rf"\({escaped}\s*\((\d+)\)\)", body)
    if match:
        return match.group(1)
    if version == meta.marketing_version:
        return meta.build_version
    return "1"


def extract_sha256(asset: dict[str, Any]) -> str | None:
    digest = asset.get("digest")
    if isinstance(digest, str):
        m = re.fullmatch(r"sha256:([0-9a-fA-F]{64})", digest.strip())
        if m:
            return m.group(1).lower()
    return None


def clean_release_notes(
    body: str,
    version: str,
    build_version: str,
    sha256: str | None,
    max_length: int = 900,
) -> str:
    primary = body.split(UNSIGNED_NOTE_MARKER, 1)[0] if body else ""
    lines: list[str] = []
    changelog_line: str | None = None
    for raw_line in primary.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("<!--") and line.endswith("-->"):
            continue
        # Strip simple markdown emphasis/headings for clean plain-text rendering in signer apps
        line = re.sub(r"^#+\s*", "", line)
        line = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)
        line = re.sub(r"`([^`]+)`", r"\1", line)
        if line.lower().startswith("full changelog:"):
            changelog_line = line
            continue
        lines.append(line)

    parts: list[str] = []
    if lines:
        parts.append("\n".join(lines))
    else:
        parts.append(
            f"BlackBox {version} (Build {build_version}) 无签名安装包。"
            "未预置后端地址，首次启动进入服务器设置页填写你的自托管地址。"
        )
    if changelog_line:
        parts.append(changelog_line)
    if sha256:
        parts.append(f"SHA-256: {sha256}")

    combined = "\n\n".join(parts).strip()
    if len(combined) > max_length:
        suffix = f"\n\nSHA-256: {sha256}" if sha256 else ""
        budget = max(120, max_length - len(suffix) - 1)
        combined = combined[:budget].rstrip() + "…" + suffix
    return combined


def format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def fetch_github_releases(repo: str, token: str | None = None) -> list[dict[str, Any]]:
    releases: list[dict[str, Any]] = []
    page = 1
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "BlackBox-iOS-Source-Builder/1.0",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    while True:
        url = f"https://api.github.com/repos/{repo}/releases?per_page=100&page={page}"
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                batch = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise RuntimeError(f"GitHub API error {exc.code} for {url}: {detail}") from exc
        if not isinstance(batch, list):
            raise RuntimeError(f"Unexpected GitHub API payload for {url}: {type(batch).__name__}")
        if not batch:
            break
        releases.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return releases


def select_ipa_releases(
    raw_releases: list[dict[str, Any]],
    meta: ProjectMetadata,
    proxy_prefix: str,
    include_prereleases: bool = False,
) -> list[ReleaseEntry]:
    parsed_entries: list[ReleaseEntry] = []
    for rel in raw_releases:
        if rel.get("draft"):
            continue
        tag_name = str(rel.get("tag_name") or "").strip()
        if not tag_name:
            continue
        assets = rel.get("assets") or []
        if not isinstance(assets, list):
            continue

        ipa_asset: dict[str, Any] | None = None
        for asset in assets:
            name = str(asset.get("name") or "")
            if IPA_ASSET_RE.match(name):
                ipa_asset = asset
                break
        if ipa_asset is None:
            for asset in assets:
                name = str(asset.get("name") or "")
                if name.endswith(".ipa"):
                    ipa_asset = asset
                    break
        if ipa_asset is None:
            continue

        raw_size = ipa_asset.get("size")
        if not isinstance(raw_size, int) or raw_size <= 0:
            continue
        raw_download_url = str(ipa_asset.get("browser_download_url") or "").strip()
        if not raw_download_url:
            continue
        download_url = rewrite_download_url(raw_download_url, proxy_prefix)

        asset_name = str(ipa_asset["name"])
        sha256_url: str | None = None
        for asset in assets:
            if str(asset.get("name") or "") == f"{asset_name}.sha256":
                candidate = str(asset.get("browser_download_url") or "").strip()
                if candidate:
                    sha256_url = rewrite_download_url(candidate, proxy_prefix)
                break

        version = tag_name[1:] if tag_name.startswith("v") else tag_name
        body = str(rel.get("body") or "")
        build_version = extract_build_version(body, version, meta)
        sha256 = extract_sha256(ipa_asset)
        timestamp_str = (
            str(ipa_asset.get("updated_at") or "").strip()
            or str(rel.get("published_at") or "").strip()
            or str(rel.get("created_at") or "").strip()
        )
        if not timestamp_str:
            continue
        dt = parse_iso_timestamp(timestamp_str)
        release_url = validate_https_url(
            str(rel.get("html_url") or f"https://github.com/{DEFAULT_REPO}/releases/tag/{tag_name}"),
            "release html_url",
        )
        parsed_entries.append(
            ReleaseEntry(
                tag_name=tag_name,
                version=version,
                build_version=build_version,
                published_at=dt,
                date_iso=dt.isoformat(timespec="seconds"),
                date_display=dt.strftime("%Y-%m-%d %H:%M"),
                release_url=release_url,
                asset_name=asset_name,
                download_url=download_url,
                size=raw_size,
                sha256=sha256,
                sha256_url=sha256_url,
                description=clean_release_notes(body, version, build_version, sha256),
                prerelease=bool(rel.get("prerelease")),
            )
        )

    if not include_prereleases:
        stable = [entry for entry in parsed_entries if not entry.prerelease]
        selected = stable if stable else parsed_entries
    else:
        selected = parsed_entries

    selected.sort(
        key=lambda e: (semver_sort_key(e.tag_name), e.published_at),
        reverse=True,
    )
    if not selected:
        raise ValueError("No published GitHub Releases containing a valid .ipa asset were found.")
    return selected


def build_source_payload(
    entries: list[ReleaseEntry],
    meta: ProjectMetadata,
    repo: str,
    site_base_url: str,
) -> dict[str, Any]:
    base = validate_https_url(site_base_url, "site_base_url").rstrip("/")
    source_url = f"{base}/appstore.json"
    icon_url = f"{base}/icon.png"
    repo_url = f"https://github.com/{repo}"
    latest = entries[0]

    versions_payload: list[dict[str, Any]] = []
    for entry in entries:
        ver_obj: dict[str, Any] = {
            "version": entry.version,
            "buildVersion": entry.build_version,
            "date": entry.date_iso,
            "localizedDescription": entry.description,
            "downloadURL": entry.download_url,
            "size": entry.size,
            "minOSVersion": meta.min_os_version,
        }
        if entry.sha256:
            ver_obj["sha256"] = entry.sha256
        if entry.prerelease:
            ver_obj["beta"] = True
        versions_payload.append(ver_obj)

    app_description = (
        f"{meta.display_name}（BlackBox）是一款自托管的关系型 AI 伴侣 iOS 客户端，支持长期记忆、自然对话、日记与动态。\n\n"
        "安装说明：\n"
        "- 本源提供由 GitHub Actions 自动构建的无签名 IPA，请通过万能签、全能签、轻松签、Feather、AltStore 或 SideStore 使用个人证书自签名安装。\n"
        "- 安装包未预置后端地址，首次启动将进入服务器设置页填写你的自托管 BlackBox 服务地址。"
    )

    app_entry: dict[str, Any] = {
        "name": "BlackBox",
        "bundleIdentifier": meta.bundle_identifier,
        "developerName": repo.split("/")[0],
        "subtitle": f"{meta.display_name} · 自托管 AI 伴侣客户端",
        "localizedDescription": app_description,
        "iconURL": icon_url,
        "tintColor": ACCENT_COLOR,
        "category": "social",
        # Flat latest-version fields required by 万能签 / 全能签 / 轻松签 (ESign) / AltStore 1.x
        "version": latest.version,
        "buildVersion": latest.build_version,
        "versionDate": latest.date_iso,
        "versionDescription": latest.description,
        "downloadURL": latest.download_url,
        "size": latest.size,
        "minOSVersion": meta.min_os_version,
        "type": 1,
        "isLanZouCloud": 0,
        "lock": "0",
        # Nested version history required by AltStore 2.0 / SideStore / Feather / TrollApps
        "versions": versions_payload,
        "appPermissions": {
            "entitlements": [],
            "privacy": meta.privacy_permissions,
        },
    }

    news_payload = [
        {
            "title": f"BlackBox {entry.tag_name} 已发布",
            "identifier": f"{meta.bundle_identifier}.release.{entry.tag_name}",
            "caption": (
                f"无签名 IPA（{format_bytes(entry.size)}）已同步至软件源，可直接下载并自签名安装。"
            ),
            "date": entry.date_iso,
            "tintColor": ACCENT_COLOR,
            "appID": meta.bundle_identifier,
            "url": entry.release_url,
            "notify": False,
        }
        for entry in entries[:5]
    ]

    payload: dict[str, Any] = {
        "name": "BlackBox 官方源",
        "subtitle": f"{meta.display_name}（BlackBox）iOS 客户端官方发布源",
        "description": (
            "BlackBox 自托管 AI 伴侣 iOS 客户端官方无签名 IPA 发布源，"
            "兼容万能签、全能签、轻松签、Feather、AltStore 与 SideStore。"
        ),
        "message": (
            f"{meta.display_name}（BlackBox）官方软件源\n"
            "所有安装包均由 GitHub Actions 自动构建（无签名 IPA），请使用自己的证书自签名安装。\n"
            "首次启动请填写你的自托管 BlackBox 后端地址。"
        ),
        "identifier": SOURCE_IDENTIFIER,
        "sourceURL": source_url,
        "iconURL": icon_url,
        "sourceicon": icon_url,
        "website": repo_url,
        "tintColor": ACCENT_COLOR,
        "apps": [app_entry],
        "news": news_payload,
        "userInfo": {},
    }
    validate_source_payload(payload)
    return payload


def validate_source_payload(payload: dict[str, Any]) -> None:
    validate_https_url(str(payload.get("sourceURL") or ""), "sourceURL")
    validate_https_url(str(payload.get("iconURL") or ""), "iconURL")
    validate_https_url(str(payload.get("sourceicon") or ""), "sourceicon")
    apps = payload.get("apps")
    if not isinstance(apps, list) or not apps:
        raise ValueError("Source payload must include a non-empty apps list")

    seen_bundle_ids: set[str] = set()
    for app in apps:
        bid = str(app.get("bundleIdentifier") or "").strip()
        if not bid or bid in seen_bundle_ids:
            raise ValueError(f"Invalid or duplicate bundleIdentifier: {bid!r}")
        seen_bundle_ids.add(bid)
        validate_https_url(str(app.get("downloadURL") or ""), "app.downloadURL")
        validate_https_url(str(app.get("iconURL") or ""), "app.iconURL")
        if not isinstance(app.get("size"), int) or app["size"] <= 0:
            raise ValueError(f"app.size must be a positive integer, got: {app.get('size')!r}")
        parse_iso_timestamp(str(app.get("versionDate") or ""))

        versions = app.get("versions")
        if not isinstance(versions, list) or not versions:
            raise ValueError("app.versions must be a non-empty list")
        first = versions[0]
        if first.get("version") != app.get("version") or first.get("downloadURL") != app.get("downloadURL"):
            raise ValueError("Top-level flat fields must stay synchronized with versions[0]")
        if first.get("size") != app.get("size") or first.get("date") != app.get("versionDate"):
            raise ValueError("Top-level size/versionDate must match versions[0]")
        for ver in versions:
            validate_https_url(str(ver.get("downloadURL") or ""), "version.downloadURL")
            if not isinstance(ver.get("size"), int) or ver["size"] <= 0:
                raise ValueError(f"version.size must be a positive integer, got: {ver.get('size')!r}")
            parse_iso_timestamp(str(ver.get("date") or ""))


def render_landing_page(
    entries: list[ReleaseEntry],
    meta: ProjectMetadata,
    repo: str,
    site_base_url: str,
) -> str:
    base = site_base_url.rstrip("/")
    source_url = f"{base}/appstore.json"
    repo_url = f"https://github.com/{repo}"
    latest = entries[0]

    encoded_source = urllib.parse.quote(source_url, safe="")
    altstore_href = f"altstore://source?url={encoded_source}"
    sidestore_href = f"sidestore://source?url={encoded_source}"
    feather_href = f"feather://source/{source_url}"

    history_items: list[str] = []
    for entry in entries:
        sha_block = (
            f'<div class="meta-hash">SHA-256: <code>{html.escape(entry.sha256)}</code></div>'
            if entry.sha256
            else ""
        )
        badge = '<span class="tag tag-beta">Pre-release</span>' if entry.prerelease else ""
        sha_link = (
            f' · <a href="{html.escape(entry.sha256_url, quote=True)}">.sha256</a>'
            if entry.sha256_url
            else ""
        )
        history_items.append(
            f"""
            <li class="release-item">
              <div class="release-head">
                <div class="release-title">
                  <strong>{html.escape(entry.tag_name)}</strong>
                  <span class="muted">Build {html.escape(entry.build_version)}</span>
                  {badge}
                </div>
                <span class="muted">{html.escape(entry.date_display)} · {html.escape(format_bytes(entry.size))}</span>
              </div>
              <div class="release-links">
                <a href="{html.escape(entry.download_url, quote=True)}">下载无签名 IPA</a>{sha_link}
                · <a href="{html.escape(entry.release_url, quote=True)}" target="_blank" rel="noopener noreferrer">Release 详情</a>
              </div>
              {sha_block}
            </li>
            """.strip()
        )

    history_html = "\n".join(history_items)
    latest_sha_html = (
        f'<div class="sha-row"><span class="label">SHA-256</span><code>{html.escape(latest.sha256)}</code></div>'
        if latest.sha256
        else ""
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{html.escape(meta.display_name)}（BlackBox）iOS 软件源</title>
  <link rel="icon" type="image/png" href="./icon.png">
  <style>
    :root {{
      --bg: #FAF7F2;
      --card: #FFFFFF;
      --ink: #2B2622;
      --muted: #635B55;
      --accent: #A95536;
      --accent-soft: rgba(169, 85, 54, 0.12);
      --border: #E8E2D9;
      --ok: #4F6344;
      color-scheme: light dark;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{
        --bg: #1C1A17;
        --card: #26231F;
        --ink: #EDE8E0;
        --muted: #ADA49B;
        --accent: #D98F6B;
        --accent-soft: rgba(217, 143, 107, 0.16);
        --border: #3B352E;
        --ok: #A7BA9B;
      }}
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.55;
      padding: 24px 16px 48px;
    }}
    main {{
      max-width: 680px;
      margin: 0 auto;
      display: grid;
      gap: 16px;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 16px;
      padding: 20px;
    }}
    .hero {{
      display: flex;
      align-items: center;
      gap: 16px;
    }}
    .hero img {{
      width: 68px;
      height: 68px;
      border-radius: 16px;
      border: 1px solid var(--border);
      flex-shrink: 0;
    }}
    h1 {{
      margin: 0 0 4px;
      font-size: 22px;
      line-height: 1.25;
    }}
    h2 {{
      margin: 0 0 12px;
      font-size: 16px;
    }}
    .muted {{ color: var(--muted); font-size: 14px; }}
    .url-box {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 14px;
      margin: 14px 0 12px;
    }}
    .url-box code {{
      flex: 1 1 240px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 13px;
      word-break: break-all;
      user-select: all;
    }}
    .btn {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 44px;
      padding: 0 18px;
      border-radius: 999px;
      border: 1px solid transparent;
      font-size: 15px;
      font-weight: 600;
      text-decoration: none;
      cursor: pointer;
    }}
    .btn-primary {{
      background: var(--accent);
      color: #FFFFFF;
    }}
    @media (prefers-color-scheme: dark) {{
      .btn-primary {{ color: #1C1A17; }}
    }}
    .btn-secondary {{
      background: var(--accent-soft);
      color: var(--accent);
      border-color: transparent;
    }}
    .btn-ghost {{
      background: transparent;
      color: var(--ink);
      border-color: var(--border);
    }}
    .actions {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 12px;
    }}
    .copy-status {{
      font-size: 13px;
      color: var(--ok);
      min-height: 20px;
      margin-top: 6px;
    }}
    .meta-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: 10px;
      margin-top: 14px;
    }}
    .meta-cell {{
      background: var(--bg);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 10px 12px;
    }}
    .label {{
      display: block;
      font-size: 12px;
      color: var(--muted);
    }}
    .sha-row {{
      margin-top: 12px;
      padding-top: 12px;
      border-top: 1px solid var(--border);
      font-size: 12px;
      word-break: break-all;
    }}
    .sha-row code, .meta-hash code {{
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 12px;
    }}
    ol.steps {{
      margin: 0;
      padding-left: 20px;
      display: grid;
      gap: 6px;
      font-size: 14px;
    }}
    ul.releases {{
      list-style: none;
      margin: 0;
      padding: 0;
      display: grid;
      gap: 12px;
    }}
    .release-item {{
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 14px;
      display: grid;
      gap: 6px;
    }}
    .release-head {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 6px;
      align-items: baseline;
    }}
    .release-title {{
      display: flex;
      gap: 8px;
      align-items: baseline;
    }}
    .release-links {{ font-size: 14px; }}
    .release-links a, footer a {{
      color: var(--accent);
      text-decoration: none;
    }}
    .release-links a:hover, footer a:hover {{ text-decoration: underline; }}
    .meta-hash {{
      font-size: 12px;
      color: var(--muted);
      word-break: break-all;
    }}
    .tag {{
      display: inline-block;
      font-size: 11px;
      padding: 1px 8px;
      border-radius: 999px;
      background: var(--accent-soft);
      color: var(--accent);
      font-weight: 600;
    }}
    footer {{
      text-align: center;
      font-size: 13px;
      color: var(--muted);
    }}
  </style>
</head>
<body>
  <main>
    <section class="card">
      <div class="hero">
        <img src="./icon.png" alt="BlackBox 图标" width="68" height="68">
        <div>
          <h1>{html.escape(meta.display_name)}（BlackBox）iOS 软件源</h1>
          <div class="muted">自托管 AI 伴侣客户端 · 无签名 IPA 自动同步源</div>
        </div>
      </div>

      <div class="url-box">
        <code id="source-url">{html.escape(source_url)}</code>
        <button type="button" class="btn btn-primary" id="copy-btn">复制软件源地址</button>
      </div>
      <div class="copy-status" id="copy-status" role="status" aria-live="polite"></div>

      <div class="actions">
        <a class="btn btn-secondary" href="{html.escape(latest.download_url, quote=True)}">直接下载 {html.escape(latest.tag_name)} IPA</a>
        <a class="btn btn-ghost" href="{html.escape(feather_href, quote=True)}">添加到 Feather</a>
        <a class="btn btn-ghost" href="{html.escape(altstore_href, quote=True)}">添加到 AltStore</a>
        <a class="btn btn-ghost" href="{html.escape(sidestore_href, quote=True)}">添加到 SideStore</a>
      </div>

      <div class="meta-grid">
        <div class="meta-cell"><span class="label">最新版本</span><strong>{html.escape(latest.tag_name)} (Build {html.escape(latest.build_version)})</strong></div>
        <div class="meta-cell"><span class="label">安装包大小</span><strong>{html.escape(format_bytes(latest.size))}</strong></div>
        <div class="meta-cell"><span class="label">最低系统</span><strong>iOS {html.escape(meta.min_os_version)}+</strong></div>
        <div class="meta-cell"><span class="label">更新时间</span><strong>{html.escape(latest.date_display)}</strong></div>
      </div>
      {latest_sha_html}
    </section>

    <section class="card">
      <h2>在万能签 / 全能签 / 轻松签中添加</h2>
      <ol class="steps">
        <li>点击上方「复制软件源地址」按钮，复制 <code>appstore.json</code> 链接。</li>
        <li>打开手机上的<strong>万能签</strong>（或全能签、轻松签），进入「资源 → 软件源 → 添加第三方软件源」。</li>
        <li>粘贴地址并确认添加，进入「BlackBox 官方源」即可直接下载并调用本地证书自签名安装。</li>
        <li>安装包未内置后端地址，首次打开将进入服务器设置页填写你的自托管 BlackBox 地址。</li>
      </ol>
    </section>

    <section class="card">
      <h2>历史版本</h2>
      <ul class="releases">
        {history_html}
      </ul>
    </section>

    <footer>
      <a href="./appstore.json">查看 appstore.json</a> ·
      <a href="{html.escape(repo_url, quote=True)}" target="_blank" rel="noopener noreferrer">GitHub 仓库</a>
    </footer>
  </main>

  <script>
    (function () {{
      var btn = document.getElementById("copy-btn");
      var status = document.getElementById("copy-status");
      var urlText = document.getElementById("source-url").textContent;
      function show(msg) {{
        status.textContent = msg;
      }}
      btn.addEventListener("click", function () {{
        if (navigator.clipboard && navigator.clipboard.writeText) {{
          navigator.clipboard.writeText(urlText).then(function () {{
            show("已复制软件源地址，可直接粘贴到万能签「添加第三方软件源」。");
          }}, fallbackCopy);
        }} else {{
          fallbackCopy();
        }}
      }});
      function fallbackCopy() {{
        var area = document.createElement("textarea");
        area.value = urlText;
        area.setAttribute("readonly", "");
        area.style.position = "fixed";
        area.style.opacity = "0";
        document.body.appendChild(area);
        area.select();
        try {{
          document.execCommand("copy");
          show("已复制软件源地址，可直接粘贴到万能签「添加第三方软件源」。");
        }} catch (err) {{
          show("自动复制失败，请长按上方地址手动复制。");
        }}
        document.body.removeChild(area);
      }}
    }})();
  </script>
</body>
</html>
"""


def build_site(
    repo: str,
    site_base_url: str,
    output_dir: Path,
    repo_root: Path,
    raw_releases: list[dict[str, Any]],
    download_proxy_prefix: str = "",
    include_prereleases: bool = False,
) -> dict[str, Any]:
    meta = read_project_metadata(repo_root)
    proxy_prefix = validate_download_proxy_prefix(download_proxy_prefix)
    entries = select_ipa_releases(
        raw_releases=raw_releases,
        meta=meta,
        proxy_prefix=proxy_prefix,
        include_prereleases=include_prereleases,
    )
    payload = build_source_payload(
        entries=entries,
        meta=meta,
        repo=repo,
        site_base_url=site_base_url,
    )

    icon_src = repo_root / "ios" / "BlackBox" / "Assets.xcassets" / "AppIcon.appiconset" / "AppIcon.png"
    if not icon_src.is_file():
        raise FileNotFoundError(f"Missing AppIcon asset: {icon_src}")

    output_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(icon_src, output_dir / "icon.png")
    (output_dir / ".nojekyll").write_text("", encoding="utf-8")
    (output_dir / "appstore.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "index.html").write_text(
        render_landing_page(entries=entries, meta=meta, repo=repo, site_base_url=site_base_url),
        encoding="utf-8",
    )
    return payload


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build BlackBox iOS software source (appstore.json + Pages site).")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPO))
    parser.add_argument("--site-base-url", default="")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--releases-json", default="", help="Optional local JSON file of GitHub releases (offline mode).")
    parser.add_argument(
        "--download-proxy-prefix",
        default=os.environ.get("IOS_SOURCE_DOWNLOAD_PROXY_PREFIX", ""),
        help="Optional HTTPS proxy prefix prepended to GitHub Release download URLs.",
    )
    parser.add_argument("--include-prereleases", action="store_true")
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parent.parent))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    repo_root = Path(args.repo_root).resolve()
    site_base_url = args.site_base_url.strip() or default_site_base_url(args.repo)

    if args.releases_json:
        raw_releases = json.loads(Path(args.releases_json).read_text(encoding="utf-8"))
        if not isinstance(raw_releases, list):
            raise ValueError("--releases-json must contain a JSON array of GitHub releases")
    else:
        token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or None
        raw_releases = fetch_github_releases(args.repo, token=token)

    payload = build_site(
        repo=args.repo,
        site_base_url=site_base_url,
        output_dir=Path(args.output_dir),
        repo_root=repo_root,
        raw_releases=raw_releases,
        download_proxy_prefix=args.download_proxy_prefix,
        include_prereleases=args.include_prereleases,
    )
    app = payload["apps"][0]
    print(
        f"Generated iOS source at {args.output_dir}/appstore.json "
        f"(latest={app['version']} build={app['buildVersion']}, versions={len(app['versions'])}, size={app['size']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
