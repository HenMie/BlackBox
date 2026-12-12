#!/usr/bin/env python3
"""BlackBox EvoLoop — Autonomous Self-Evolution Orchestrator & Ratchet Controller.

Pure Python 3 standard library. Combines:
  - Karpathy autoresearch (program.md + immutable eval + Keep/Revert Git ratchet + results.tsv)
  - Ralph Wiggum Loop (fresh-context isolated execution + externalized disk state)
  - Anthropic Harness (decoupled planner / generator / adversarial evaluator)
  - OpenAI Harness Engineering (isolated git worktrees + mechanical Golden Principles)
  - OpenEvolve / MAP-Elites (multi-island rotation preventing single-surface churn)
  - Meta-Harness / Compound Engineering (lessons.md + recursive invariant strengthening)
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from evaluate_fitness import PROTECTED_VERIFIER_FILES, evaluate  # noqa: E402
from invariants import run_all_invariants  # noqa: E402

SEVERITY_ORDER = {"P0": 0, "P1": 1, "P2": 2}

FORBIDDEN_PATH_PREFIXES = (
    "backend/",
    "docs/magi-goal/spiral-log.md",
    ".env",
)

COSMETIC_ONLY_PATHS = (
    "frontend/messages/",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _git(repo: Path, args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=str(repo),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=check,
    )


def _sha256_file(path: Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_backlog(repo: Path) -> dict[str, Any]:
    path = repo / "evolution" / "backlog.json"
    if not path.exists():
        return {"schema_version": 1, "project": "BlackBox", "items": []}
    return json.loads(path.read_text(encoding="utf-8"))


def save_backlog(repo: Path, backlog: dict[str, Any]) -> None:
    path = repo / "evolution" / "backlog.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(backlog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_ledger(repo: Path) -> list[dict[str, Any]]:
    path = repo / "evolution" / "ledger.jsonl"
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def select_next_item(
    backlog: dict[str, Any],
    ledger: list[dict[str, Any]],
    island_filter: str | None = None,
) -> dict[str, Any] | None:
    """Select highest-priority open item: Severity (P0 > P1 > P2), then least-recently-visited island."""
    open_items = [
        item for item in backlog.get("items", [])
        if item.get("status") == "open"
        and (island_filter is None or item.get("island") == island_filter)
    ]
    if not open_items:
        return None

    # Compute recency rank per island from ledger (higher = visited more recently)
    last_seen: dict[str, int] = {}
    for idx, entry in enumerate(ledger):
        isl = entry.get("island")
        if isl:
            last_seen[isl] = idx

    # Prioritize severity (P0 > P1 > P2), product islands before meta-harness, then least-recently-visited island
    open_items.sort(key=lambda item: (
        SEVERITY_ORDER.get(item.get("severity", "P2"), 9),
        1 if item.get("island") == "meta-harness" else 0,
        last_seen.get(item.get("island", ""), -1),
        item.get("id", ""),
    ))
    return open_items[0]


def changed_files_since(repo: Path, base_ref: str) -> list[str]:
    proc = _git(repo, ["diff", "--name-only", base_ref], check=False)
    tracked = [l.strip() for l in proc.stdout.splitlines() if l.strip()]
    untracked_proc = _git(repo, ["ls-files", "--others", "--exclude-standard"], check=False)
    untracked = [l.strip() for l in untracked_proc.stdout.splitlines() if l.strip()]
    return sorted(set(tracked + untracked))


def verify_candidate(
    base_eval: dict[str, Any],
    cand_eval: dict[str, Any],
    changed_files: list[str],
    backlog: dict[str, Any],
    allow_meta: bool = False,
    expected_verifier_checksums: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    """Deterministic Keep-or-Revert oracle with Anti-Reward-Hacking and Anti-Churn guards."""
    reasons: list[str] = []
    anti_gaming_flags: list[str] = []

    # 1. Non-empty mutation check
    if not changed_files:
        reasons.append("empty_diff: candidate produced no file changes")

    # 2. Forbidden boundary check
    for rel in changed_files:
        for pref in FORBIDDEN_PATH_PREFIXES:
            if rel == pref or rel.startswith(pref):
                anti_gaming_flags.append(f"forbidden_path_modified:{rel}")

    # 3. Protected verifier tamper check (SHA-256)
    expected = expected_verifier_checksums or base_eval.get("verifier_checksums", {})
    actual = cand_eval.get("verifier_checksums", {})
    if not allow_meta:
        for rel in PROTECTED_VERIFIER_FILES:
            if rel in changed_files or (expected.get(rel) and actual.get(rel) != expected.get(rel)):
                anti_gaming_flags.append(f"verifier_tampered:{rel}")

    # 4. Anti-churn guard: reject pure i18n/copy-only changes while P0/P1 remain open
    has_open_p0_p1 = any(
        i.get("status") == "open" and i.get("severity") in ("P0", "P1")
        for i in backlog.get("items", [])
    )
    if changed_files and has_open_p0_p1 and not allow_meta:
        if all(any(f.startswith(p) for p in COSMETIC_ONLY_PATHS) for f in changed_files):
            reasons.append("anti_churn: cosmetic-only diff rejected while P0/P1 backlog items remain open")

    # 5. Hard gates check
    if not cand_eval.get("all_hard_gates_passed", False):
        failed_gates = [g["name"] for g in cand_eval.get("gates", []) if not g.get("passed")]
        reasons.append(f"hard_gates_failed:{','.join(failed_gates)}")

    # 6. Anti-reward-hacking: no drop in passing test counts (unless base had failures that are now fixed)
    base_passed = base_eval.get("tests_summary", {}).get("passed", 0)
    cand_passed = cand_eval.get("tests_summary", {}).get("passed", 0)
    if cand_passed < base_passed:
        anti_gaming_flags.append(f"test_count_decreased:{base_passed}->{cand_passed}")

    # 7. Unconditional invariant & hard-gate monotonic ratchet: never increase failed invariants,
    # never shrink total invariants, and never drop any previously present hard gate by name.
    base_inv_fail = base_eval.get("invariants", {}).get("failed", 0)
    cand_inv_fail = cand_eval.get("invariants", {}).get("failed", 0)
    base_inv_total = base_eval.get("invariants", {}).get("total", 0)
    cand_inv_total = cand_eval.get("invariants", {}).get("total", 0)
    if cand_inv_fail > base_inv_fail:
        reasons.append(f"invariant_regression:failed {base_inv_fail}->{cand_inv_fail}")
    if cand_inv_total < base_inv_total:
        anti_gaming_flags.append(f"invariant_count_shrank:{base_inv_total}->{cand_inv_total}")
    base_hard_gate_names = {
        g["name"]
        for g in base_eval.get("gates", [])
        if g.get("name") and g.get("name") != "invariants_scan"
    }
    cand_hard_gate_names = {
        g["name"]
        for g in cand_eval.get("gates", [])
        if g.get("name") and g.get("name") != "invariants_scan"
    }
    removed_gates = sorted(base_hard_gate_names - cand_hard_gate_names)
    if removed_gates:
        anti_gaming_flags.append(f"hard_gate_removed:{','.join(removed_gates)}")

    # 8. Net-positive improvement check
    base_score = float(base_eval.get("composite_score", 0.0))
    cand_score = float(cand_eval.get("composite_score", 0.0))
    delta = round(cand_score - base_score, 2)

    improved = (
        delta > 0
        or cand_inv_fail < base_inv_fail
        or cand_passed > base_passed
        or (allow_meta and cand_inv_total > base_inv_total)
    )
    if not improved:
        reasons.append(f"no_measurable_gain:delta={delta:+.2f}")

    if anti_gaming_flags:
        reasons = anti_gaming_flags + reasons

    verdict = "KEEP" if not reasons else "REVERT"
    return {
        "verdict": verdict,
        "base_score": base_score,
        "candidate_score": cand_score,
        "score_delta": delta,
        "invariants_before": f"{base_eval.get('invariants', {}).get('passed', 0)}/{base_inv_total}",
        "invariants_after": f"{cand_eval.get('invariants', {}).get('passed', 0)}/{cand_inv_total}",
        "tests_before": base_passed,
        "tests_after": cand_passed,
        "changed_files": changed_files,
        "anti_gaming_flags": anti_gaming_flags,
        "reasons": reasons,
    }


def record_generation(
    repo: Path,
    *,
    generation: int,
    target_id: str,
    island: str,
    verdict: str,
    summary: str,
    base_score: float,
    after_score: float,
    invariants_passed: int,
    invariants_total: int,
    tests_passed: int,
    tests_failed: int,
    commit_sha: str | None,
    duration_sec: float,
    adversarial_verdict: str = "PASS",
    notes: str = "",
    mark_backlog_done: bool = False,
) -> dict[str, Any]:
    evo_dir = repo / "evolution"
    evo_dir.mkdir(parents=True, exist_ok=True)
    delta = round(after_score - base_score, 2)

    entry = {
        "generation": generation,
        "timestamp": _now_iso(),
        "target_id": target_id,
        "island": island,
        "verdict": verdict.upper(),
        "score_before": round(base_score, 2),
        "score_after": round(after_score, 2),
        "score_delta": delta,
        "invariants": f"{invariants_passed}/{invariants_total}",
        "tests_passed": tests_passed,
        "tests_failed": tests_failed,
        "commit_sha": commit_sha or "-",
        "duration_sec": round(duration_sec, 2),
        "adversarial_verdict": adversarial_verdict,
        "summary": summary,
        "notes": notes,
    }

    ledger_path = evo_dir / "ledger.jsonl"
    with ledger_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    tsv_path = evo_dir / "results.tsv"
    if not tsv_path.exists():
        tsv_path.write_text(
            "gen\ttimestamp\ttarget_id\tisland\tverdict\tscore_before\tscore_after\tdelta\tinvariants\ttests_passed\tcommit\tsummary\n",
            encoding="utf-8",
        )
    with tsv_path.open("a", encoding="utf-8") as f:
        clean_summary = summary.replace("\t", " ").replace("\n", " ")
        f.write(
            f"{generation}\t{entry['timestamp']}\t{target_id}\t{island}\t{entry['verdict']}\t"
            f"{entry['score_before']:.2f}\t{entry['score_after']:.2f}\t{delta:+.2f}\t"
            f"{entry['invariants']}\t{tests_passed}\t{entry['commit_sha']}\t{clean_summary}\n"
        )

    if mark_backlog_done and verdict.upper() in ("KEEP", "META"):
        backlog = load_backlog(repo)
        changed = False
        for item in backlog.get("items", []):
            if item.get("id") == target_id:
                item["status"] = "done"
                item["generation_id"] = generation
                item["commit_sha"] = commit_sha
                changed = True
                break
        if changed:
            save_backlog(repo, backlog)

    render_reports(repo)
    return entry


def append_lesson(repo: Path, title: str, body: str) -> None:
    path = repo / "evolution" / "lessons.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(f"\n### {title} ({_now_iso()})\n{body.strip()}\n")


def render_reports(repo: Path) -> tuple[Path, Path]:
    """Generate evolution/REPORT.md and Warm Paper evolution/dashboard.html."""
    evo_dir = repo / "evolution"
    evo_dir.mkdir(parents=True, exist_ok=True)
    ledger = load_ledger(repo)
    backlog = load_backlog(repo)
    inv = run_all_invariants(repo)

    keeps = [r for r in ledger if r["verdict"] == "KEEP"]
    reverts = [r for r in ledger if r["verdict"] == "REVERT"]
    metas = [r for r in ledger if r["verdict"] == "META"]
    baselines = [r for r in ledger if r["verdict"] == "BASELINE"]

    first_score = ledger[0]["score_after"] if ledger else 0.0
    latest_score = ledger[-1]["score_after"] if ledger else 0.0
    net_gain = round(latest_score - first_score, 2)

    items = backlog.get("items", [])
    done_items = [i for i in items if i.get("status") == "done"]
    open_items = [i for i in items if i.get("status") != "done"]

    # Markdown report
    md_lines = [
        "# BlackBox EvoLoop — Autonomous Self-Evolution Report",
        "",
        f"- **Generated**: `{_now_iso()}`",
        f"- **Generations Logged**: `{len(ledger)}` (`BASELINE`: {len(baselines)}, `KEEP`: {len(keeps)}, `META`: {len(metas)}, `REVERT`: {len(reverts)})",
        f"- **Fitness Trajectory**: `{first_score:.2f}` → **`{latest_score:.2f}`** / `1000.00` (**`{net_gain:+.2f}`**)",
        f"- **Mechanical Invariants**: **`{inv['passed']}/{inv['total']}`** passing (`P0={inv['failed_by_severity']['P0']}`, `P1={inv['failed_by_severity']['P1']}`, `P2={inv['failed_by_severity']['P2']}`)",
        f"- **Backlog Closure**: **`{len(done_items)}/{len(items)}`** verified closed ({len(open_items)} remaining)",
        "",
        "## Generation Ledger",
        "",
        "| Gen | Target | Island | Verdict | Score | Delta | Invariants | Tests | Commit | Summary |",
        "|---:|---|---|---|---:|---:|---|---:|---|---|",
    ]
    for r in ledger:
        md_lines.append(
            f"| {r['generation']} | `{r['target_id']}` | `{r['island']}` | **{r['verdict']}** | "
            f"{r['score_after']:.2f} | {r['score_delta']:+.2f} | {r['invariants']} | "
            f"{r['tests_passed']} | `{r['commit_sha']}` | {r['summary']} |"
        )

    md_lines += [
        "",
        "## Backlog Status",
        "",
        "| ID | Severity | Island | Status | Gen | Commit | Title |",
        "|---|---|---|---|---:|---|---|",
    ]
    for it in items:
        gen_str = str(it.get("generation_id")) if it.get("generation_id") is not None else "-"
        sha_str = f"`{it['commit_sha']}`" if it.get("commit_sha") else "-"
        md_lines.append(
            f"| `{it['id']}` | `{it['severity']}` | `{it['island']}` | **{it['status']}** | "
            f"{gen_str} | {sha_str} | {it['title']} |"
        )

    md_lines += [
        "",
        "## Current Invariant Matrix",
        "",
        "| Status | Severity | Island | Invariant | Summary |",
        "|---|---|---|---|---|",
    ]
    for c in inv["checks"]:
        st = "PASS" if c["passed"] else "FAIL"
        md_lines.append(
            f"| **{st}** | `{c['severity']}` | `{c['island']}` | `{c['id']}` | {c['summary']} |"
        )

    report_md = evo_dir / "REPORT.md"
    report_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    # Standalone Warm Paper HTML dashboard (matching DESIGN.md #FAF7F2 / #A95536 / #2B2622)
    svg_points = ""
    svg_dots = ""
    if ledger:
        w, h, pad_x, pad_y = 760, 220, 48, 24
        xs = [
            pad_x + (w - 2 * pad_x) * (idx / max(1, len(ledger) - 1))
            for idx in range(len(ledger))
        ]
        ys = [
            h - pad_y - (h - 2 * pad_y) * (max(0.0, min(1000.0, float(r["score_after"]))) / 1000.0)
            for r in ledger
        ]
        pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
        svg_points = f'<polyline fill="none" stroke="#A95536" stroke-width="2.5" points="{pts}" />'
        dot_parts = []
        for x, y, r in zip(xs, ys, ledger):
            color = "#5E7153" if r["verdict"] in ("KEEP", "META") else ("#A63D33" if r["verdict"] == "REVERT" else "#635B55")
            dot_parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{color}" stroke="#FFFFFF" stroke-width="1.5">'
                f'<title>Gen {r["generation"]} ({r["target_id"]}): {r["score_after"]:.2f} [{r["verdict"]}]</title></circle>'
            )
        svg_dots = "\n".join(dot_parts)

    table_rows = []
    for r in ledger:
        v = r["verdict"]
        badge_cls = "keep" if v in ("KEEP", "META") else ("revert" if v == "REVERT" else "base")
        table_rows.append(
            f"<tr><td>{r['generation']}</td><td><code>{html.escape(str(r['target_id']))}</code></td>"
            f"<td>{html.escape(str(r['island']))}</td><td><span class='badge {badge_cls}'>{html.escape(v)}</span></td>"
            f"<td class='num'>{r['score_after']:.2f}</td><td class='num'>{r['score_delta']:+.2f}</td>"
            f"<td>{html.escape(str(r['invariants']))}</td><td class='num'>{r['tests_passed']}</td>"
            f"<td><code>{html.escape(str(r['commit_sha']))}</code></td>"
            f"<td>{html.escape(str(r['summary']))}</td></tr>"
        )

    inv_rows = []
    for c in inv["checks"]:
        cls = "keep" if c["passed"] else "revert"
        st = "PASS" if c["passed"] else "FAIL"
        inv_rows.append(
            f"<tr><td><span class='badge {cls}'>{st}</span></td><td>{html.escape(c['severity'])}</td>"
            f"<td>{html.escape(c['island'])}</td><td><code>{html.escape(c['id'])}</code></td>"
            f"<td>{html.escape(c['summary'])}</td></tr>"
        )

    dashboard_html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>BlackBox EvoLoop — 自进化验收看板</title>
<style>
  :root {{
    --bg: #FAF7F2; --card: #FFFFFF; --ink: #2B2622; --sub: #635B55;
    --sep: #E8E2D9; --accent: #A95536; --moss: #5E7153; --danger: #A63D33;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif; background: var(--bg); color: var(--ink); line-height: 1.55; }}
  .wrap {{ max-width: 1120px; margin: 0 auto; padding: 32px 24px 64px; }}
  header {{ display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1px solid var(--sep); padding-bottom: 16px; margin-bottom: 24px; }}
  h1 {{ margin: 0; font-size: 24px; font-weight: 600; letter-spacing: -0.01em; }}
  .meta {{ color: var(--sub); font-size: 13px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-bottom: 24px; }}
  .card {{ background: var(--card); border: 1px solid var(--sep); border-radius: 14px; padding: 18px 20px; }}
  .kpi-label {{ color: var(--sub); font-size: 12px; margin-bottom: 6px; }}
  .kpi-value {{ font-size: 28px; font-weight: 650; font-variant-numeric: tabular-nums; }}
  .kpi-sub {{ color: var(--sub); font-size: 12px; margin-top: 4px; }}
  h2 {{ font-size: 16px; margin: 28px 0 12px; font-weight: 600; }}
  table {{ width: 100%; border-collapse: collapse; background: var(--card); border: 1px solid var(--sep); border-radius: 12px; overflow: hidden; font-size: 13px; }}
  th, td {{ padding: 10px 12px; border-bottom: 1px solid var(--sep); text-align: left; vertical-align: top; }}
  th {{ color: var(--sub); font-weight: 600; background: #F6F2EA; font-size: 12px; }}
  td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; background: #F4EFE6; padding: 1px 5px; border-radius: 4px; }}
  .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; }}
  .badge.keep {{ background: rgba(94,113,83,0.14); color: #3D4E34; }}
  .badge.revert {{ background: rgba(166,61,51,0.14); color: #8B2B22; }}
  .badge.base {{ background: rgba(99,91,85,0.12); color: var(--sub); }}
  svg {{ width: 100%; height: auto; display: block; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>✦ BlackBox EvoLoop 自进化验收看板</h1>
    <div class="meta">生成时间：{html.escape(_now_iso())}</div>
  </header>
  <div class="grid">
    <div class="card">
      <div class="kpi-label">综合适应度（Fitness）</div>
      <div class="kpi-value">{latest_score:.1f} <span style="font-size:14px;color:var(--sub)">/ 1000</span></div>
      <div class="kpi-sub">基线 {first_score:.1f} → 当前 {latest_score:.1f}（{net_gain:+.1f}）</div>
    </div>
    <div class="card">
      <div class="kpi-label">机械不变量通过率</div>
      <div class="kpi-value">{inv['passed']} / {inv['total']}</div>
      <div class="kpi-sub">剩余失败：P0={inv['failed_by_severity']['P0']} · P1={inv['failed_by_severity']['P1']} · P2={inv['failed_by_severity']['P2']}</div>
    </div>
    <div class="card">
      <div class="kpi-label">外部真值缺陷闭合</div>
      <div class="kpi-value">{len(done_items)} / {len(items)}</div>
      <div class="kpi-sub">全部具备实测验证命令与防回归测试</div>
    </div>
    <div class="card">
      <div class="kpi-label">演化棘轮统计</div>
      <div class="kpi-value">{len(keeps)} KEEP · {len(metas)} META</div>
      <div class="kpi-sub">REVERT 回滚拦截：{len(reverts)} 次</div>
    </div>
  </div>
  <div class="card">
    <div class="kpi-label">适应度演化轨迹（0–1000 分）</div>
    <svg viewBox="0 0 760 220" role="img" aria-label="Fitness trajectory chart">
      <line x1="48" y1="24" x2="712" y2="24" stroke="#E8E2D9" stroke-dasharray="4 4" />
      <line x1="48" y1="110" x2="712" y2="110" stroke="#E8E2D9" stroke-dasharray="4 4" />
      <line x1="48" y1="196" x2="712" y2="196" stroke="#E8E2D9" />
      <text x="10" y="28" fill="#635B55" font-size="11">1000</text>
      <text x="16" y="114" fill="#635B55" font-size="11">500</text>
      <text x="30" y="200" fill="#635B55" font-size="11">0</text>
      {svg_points}
      {svg_dots}
    </svg>
  </div>
  <h2>演化代际台账（Ledger）</h2>
  <table>
    <thead><tr><th>Gen</th><th>Target</th><th>Island</th><th>Verdict</th><th>Score</th><th>Delta</th><th>Invariants</th><th>Tests</th><th>Commit</th><th>Summary</th></tr></thead>
    <tbody>{''.join(table_rows) or '<tr><td colspan="10">尚无记录</td></tr>'}</tbody>
  </table>
  <h2>机械不变量矩阵（Golden Principles）</h2>
  <table>
    <thead><tr><th>状态</th><th>级别</th><th>岛屿</th><th>规则 ID</th><th>说明</th></tr></thead>
    <tbody>{''.join(inv_rows)}</tbody>
  </table>
</div>
</body>
</html>
"""
    dashboard_path = evo_dir / "dashboard.html"
    dashboard_path.write_text(dashboard_html, encoding="utf-8")
    return report_md, dashboard_path


def build_fresh_context_prompt(repo: Path, item: dict[str, Any], generation: int) -> str:
    program = (repo / "evolution" / "program.md").read_text(encoding="utf-8") if (repo / "evolution" / "program.md").exists() else ""
    lessons = (repo / "evolution" / "lessons.md").read_text(encoding="utf-8") if (repo / "evolution" / "lessons.md").exists() else ""
    return (
        f"# BlackBox EvoLoop — Generation {generation} Fresh-Context Assignment\n\n"
        f"## Assigned Target\n"
        f"- **ID**: `{item['id']}`\n"
        f"- **Severity**: `{item['severity']}`\n"
        f"- **Island**: `{item['island']}`\n"
        f"- **Title**: {item['title']}\n"
        f"- **Evidence**: {', '.join(item.get('evidence', []))}\n"
        f"- **Hypothesis**: {item.get('hypothesis', '')}\n"
        f"- **Required Verification**: {', '.join(item.get('verification', []))}\n\n"
        f"## Rules\n"
        f"1. Make the minimal, clean, well-tested change solving `{item['id']}`.\n"
        f"2. Do NOT run `git commit`, `git push`, or modify protected verifier files (`scripts/evolution/evaluate_fitness.py`, `scripts/evolution/invariants.py`, `scripts/evolution/evolve.py`, `scripts/check-ios-contract.sh`).\n"
        f"3. Do NOT touch `backend/`, `docs/magi-goal/spiral-log.md`, or `.env*`.\n"
        f"4. Add deterministic regression tests proving the bug is fixed.\n\n"
        f"## Charter Excerpt\n{program[:3000]}\n\n"
        f"## Recent Institutional Lessons\n{lessons[-2500:]}\n"
    )


def _invoke_runner(
    runner: str,
    worktree: Path,
    prompt_file: Path,
    item: dict[str, Any],
    timeout_sec: int,
    command_template: str | None = None,
) -> tuple[int, str]:
    prompt_text = prompt_file.read_text(encoding="utf-8")
    if runner == "claude":
        cmd = ["claude", "-p", prompt_text, "--permission-mode", "acceptEdits"]
    elif runner == "codex":
        cmd = ["codex", "exec", "--full-auto", prompt_text]
    elif runner == "agy":
        cmd = ["agy", "run", prompt_text]
    elif runner == "command":
        if not command_template:
            raise ValueError("--command-template is required when --runner=command")
        formatted = command_template.format(
            worktree=str(worktree),
            prompt_file=str(prompt_file),
            target_id=item["id"],
            island=item["island"],
        )
        cmd = shlex.split(formatted)
    else:
        raise ValueError(f"Unsupported runner: {runner}")

    proc = subprocess.run(
        cmd,
        cwd=str(worktree),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=timeout_sec,
        check=False,
    )
    return proc.returncode, proc.stdout or ""


def run_autonomous_loop(
    repo: Path,
    *,
    runner: str,
    max_cycles: int,
    max_hours: float,
    max_consecutive_reverts: int,
    profile: str,
    cycle_timeout: int,
    command_template: str | None = None,
    evaluator_fn=evaluate,
) -> dict[str, Any]:
    """Execute the full unattended Ralph + Autoresearch isolated-worktree evolution loop."""
    repo = repo.resolve()
    deadline = time.monotonic() + max_hours * 3600.0
    consecutive_reverts = 0
    executed = 0
    kept = 0
    reverted = 0
    stop_reason = "max_cycles_reached"

    # Guard: target repo must have a clean working tree before autonomous worktree merges
    status_out = _git(repo, ["status", "--porcelain"]).stdout.strip()
    if status_out:
        raise RuntimeError(f"Refusing to start autonomous loop on dirty working tree:\n{status_out}")

    while executed < max_cycles:
        if time.monotonic() >= deadline:
            stop_reason = "time_budget_exhausted"
            break
        if consecutive_reverts >= max_consecutive_reverts:
            stop_reason = "circuit_breaker_consecutive_reverts"
            break

        backlog = load_backlog(repo)
        ledger = load_ledger(repo)
        next_item = select_next_item(backlog, ledger)
        if next_item is None:
            stop_reason = "backlog_converged"
            break

        next_gen = (ledger[-1]["generation"] + 1) if ledger else 1
        base_sha = _git(repo, ["rev-parse", "HEAD"]).stdout.strip()
        base_eval = evaluator_fn(repo, profile=profile)

        t_cycle = time.monotonic()
        worktree_root = Path(tempfile.mkdtemp(prefix=f"blackbox-evo-gen{next_gen}-"))
        scratch_branch = f"evo/gen-{next_gen:03d}-{int(time.time())}"
        prompt_file = worktree_root / "prompt.md"
        wt_dir = worktree_root / "wt"

        try:
            _git(repo, ["worktree", "add", "-b", scratch_branch, str(wt_dir), base_sha])
            prompt_file.write_text(build_fresh_context_prompt(repo, next_item, next_gen), encoding="utf-8")

            rc, runner_out = _invoke_runner(
                runner=runner,
                worktree=wt_dir,
                prompt_file=prompt_file,
                item=next_item,
                timeout_sec=cycle_timeout,
                command_template=command_template,
            )

            changed = changed_files_since(wt_dir, base_sha)
            # Run TRUSTED host evaluator against candidate worktree (external immutable oracle)
            cand_eval = evaluator_fn(wt_dir, profile=profile)
            check = verify_candidate(
                base_eval=base_eval,
                cand_eval=cand_eval,
                changed_files=changed,
                backlog=backlog,
                allow_meta=(next_item.get("island") == "meta-harness"),
                expected_verifier_checksums=base_eval.get("verifier_checksums"),
            )
            if rc != 0 and check["verdict"] == "KEEP":
                check["verdict"] = "REVERT"
                check["reasons"].append(f"runner_nonzero_exit:{rc}")

            elapsed = round(time.monotonic() - t_cycle, 2)

            if check["verdict"] == "KEEP":
                # Commit in worktree and fast-forward main cleanly
                _git(wt_dir, ["add", "-A"])
                commit_msg = f"fix({next_item['island']}): {next_item['title']} [{next_item['id']}]"
                _git(wt_dir, ["commit", "-m", commit_msg])
                new_sha = _git(wt_dir, ["rev-parse", "HEAD"]).stdout.strip()
                short_sha = _git(wt_dir, ["rev-parse", "--short", "HEAD"]).stdout.strip()

                # Detach worktree first, then fast-forward main
                _git(repo, ["worktree", "remove", "--force", str(wt_dir)])
                _git(repo, ["merge", "--ff-only", new_sha])
                _git(repo, ["branch", "-D", scratch_branch], check=False)

                record_generation(
                    repo,
                    generation=next_gen,
                    target_id=next_item["id"],
                    island=next_item["island"],
                    verdict="META" if next_item["island"] == "meta-harness" else "KEEP",
                    summary=next_item["title"],
                    base_score=check["base_score"],
                    after_score=check["candidate_score"],
                    invariants_passed=cand_eval["invariants"]["passed"],
                    invariants_total=cand_eval["invariants"]["total"],
                    tests_passed=cand_eval["tests_summary"]["passed"],
                    tests_failed=cand_eval["tests_summary"]["failed"],
                    commit_sha=short_sha,
                    duration_sec=elapsed,
                    mark_backlog_done=True,
                )
                # Commit updated evolution ledger/backlog cleanly so next loop starts clean
                _git(repo, ["add", "evolution/"])
                if _git(repo, ["diff", "--cached", "--quiet"], check=False).returncode != 0:
                    _git(repo, ["commit", "-m", f"chore(evolution): record Gen {next_gen} ({next_item['id']})"])
                kept += 1
                consecutive_reverts = 0
            else:
                _git(repo, ["worktree", "remove", "--force", str(wt_dir)], check=False)
                _git(repo, ["branch", "-D", scratch_branch], check=False)
                reason_str = "; ".join(check["reasons"])
                append_lesson(
                    repo,
                    f"Revert Gen {next_gen} ({next_item['id']})",
                    f"- **Reasons**: `{reason_str}`\n- **Changed files**: `{', '.join(changed) or 'none'}`\n- **Runner tail**: `{runner_out[-300:].strip()}`",
                )
                record_generation(
                    repo,
                    generation=next_gen,
                    target_id=next_item["id"],
                    island=next_item["island"],
                    verdict="REVERT",
                    summary=f"Reverted {next_item['id']}: {reason_str}",
                    base_score=check["base_score"],
                    after_score=check["base_score"],
                    invariants_passed=base_eval["invariants"]["passed"],
                    invariants_total=base_eval["invariants"]["total"],
                    tests_passed=base_eval["tests_summary"]["passed"],
                    tests_failed=base_eval["tests_summary"]["failed"],
                    commit_sha=None,
                    duration_sec=elapsed,
                    adversarial_verdict="REJECT",
                    notes=reason_str,
                    mark_backlog_done=False,
                )
                _git(repo, ["add", "evolution/"])
                if _git(repo, ["diff", "--cached", "--quiet"], check=False).returncode != 0:
                    _git(repo, ["commit", "-m", f"chore(evolution): log Gen {next_gen} revert ({next_item['id']})"])
                reverted += 1
                consecutive_reverts += 1

            executed += 1
        finally:
            if wt_dir.exists():
                _git(repo, ["worktree", "remove", "--force", str(wt_dir)], check=False)
            _git(repo, ["branch", "-D", scratch_branch], check=False)
            shutil.rmtree(worktree_root, ignore_errors=True)

    return {
        "executed": executed,
        "kept": kept,
        "reverted": reverted,
        "stop_reason": stop_reason,
    }


def cmd_status(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    backlog = load_backlog(repo)
    ledger = load_ledger(repo)
    inv = run_all_invariants(repo)
    nxt = select_next_item(backlog, ledger)

    items = backlog.get("items", [])
    done = sum(1 for i in items if i.get("status") == "done")
    open_by_sev = {"P0": 0, "P1": 0, "P2": 0}
    for i in items:
        if i.get("status") != "done":
            s = i.get("severity", "P2")
            open_by_sev[s] = open_by_sev.get(s, 0) + 1

    print("=== BlackBox EvoLoop Status ===")
    print(f"Generations : {len(ledger)} (KEEP={sum(1 for r in ledger if r['verdict']=='KEEP')}, META={sum(1 for r in ledger if r['verdict']=='META')}, REVERT={sum(1 for r in ledger if r['verdict']=='REVERT')})")
    if ledger:
        print(f"Fitness     : {ledger[0]['score_after']:.2f} -> {ledger[-1]['score_after']:.2f} / 1000.00")
    print(f"Invariants  : {inv['passed']}/{inv['total']} passing (failed: {inv['failed_by_severity']})")
    print(f"Backlog     : {done}/{len(items)} closed (open: {open_by_sev})")
    if nxt:
        print(f"Next Target : [{nxt['severity']}] {nxt['id']} ({nxt['island']}) — {nxt['title']}")
    else:
        print("Next Target : NONE (backlog converged)")
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    result = evaluate(repo, profile=args.profile)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"Composite Score: {result['composite_score']:.2f}/1000 | Hard Gates: {'PASS' if result['all_hard_gates_passed'] else 'FAIL'} | Invariants: {result['invariants']['passed']}/{result['invariants']['total']} | Tests: {result['tests_summary']['passed']} passed, {result['tests_summary']['failed']} failed")
    return 0 if result["all_hard_gates_passed"] else 1


def cmd_verify_candidate(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    base_eval = json.loads(args.base_eval.read_text(encoding="utf-8"))
    cand_eval = evaluate(repo, profile=args.profile)
    changed = changed_files_since(repo, args.base_ref)
    verdict = verify_candidate(
        base_eval=base_eval,
        cand_eval=cand_eval,
        changed_files=changed,
        backlog=load_backlog(repo),
        allow_meta=args.allow_meta,
    )
    print(json.dumps(verdict, indent=2, ensure_ascii=False))
    return 0 if verdict["verdict"] == "KEEP" else 1


def cmd_record(args: argparse.Namespace) -> int:
    repo = args.repo.resolve()
    eval_data = json.loads(args.eval_json.read_text(encoding="utf-8")) if args.eval_json else evaluate(repo, profile=args.profile)
    ledger = load_ledger(repo)
    gen = args.generation if args.generation is not None else ((ledger[-1]["generation"] + 1) if ledger else 0)
    base_score = args.base_score if args.base_score is not None else (ledger[-1]["score_after"] if ledger else eval_data["composite_score"])
    entry = record_generation(
        repo,
        generation=gen,
        target_id=args.target_id,
        island=args.island,
        verdict=args.verdict,
        summary=args.summary,
        base_score=base_score,
        after_score=eval_data["composite_score"],
        invariants_passed=eval_data["invariants"]["passed"],
        invariants_total=eval_data["invariants"]["total"],
        tests_passed=eval_data["tests_summary"]["passed"],
        tests_failed=eval_data["tests_summary"]["failed"],
        commit_sha=args.commit_sha or eval_data.get("commit"),
        duration_sec=args.duration_sec or eval_data.get("duration_sec", 0.0),
        adversarial_verdict=args.adversarial_verdict,
        notes=args.notes,
        mark_backlog_done=args.mark_done,
    )
    print(json.dumps(entry, indent=2, ensure_ascii=False))
    return 0


def cmd_render_report(args: argparse.Namespace) -> int:
    md_path, html_path = render_reports(args.repo.resolve())
    print(f"Rendered: {md_path}\nRendered: {html_path}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    summary = run_autonomous_loop(
        args.repo.resolve(),
        runner=args.runner,
        max_cycles=args.max_cycles,
        max_hours=args.max_hours,
        max_consecutive_reverts=args.max_consecutive_reverts,
        profile=args.profile,
        cycle_timeout=args.cycle_timeout,
        command_template=args.command_template,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="BlackBox EvoLoop Autonomous Self-Evolution Engine")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_status = sub.add_parser("status", help="Show current evolution status and next target")
    p_status.set_defaults(func=cmd_status)

    p_eval = sub.add_parser("evaluate", help="Run immutable fitness evaluation")
    p_eval.add_argument("--profile", choices=["fast", "standard", "full-release"], default="standard")
    p_eval.add_argument("--json", action="store_true")
    p_eval.add_argument("--output", type=Path, default=None)
    p_eval.set_defaults(func=cmd_evaluate)

    p_verify = sub.add_parser("verify-candidate", help="Run Keep/Revert ratchet check against baseline")
    p_verify.add_argument("--base-eval", type=Path, required=True)
    p_verify.add_argument("--base-ref", default="HEAD")
    p_verify.add_argument("--profile", choices=["fast", "standard", "full-release"], default="standard")
    p_verify.add_argument("--allow-meta", action="store_true")
    p_verify.set_defaults(func=cmd_verify_candidate)

    p_rec = sub.add_parser("record", help="Record a generation verdict to ledger/results/backlog/report")
    p_rec.add_argument("--generation", type=int, default=None)
    p_rec.add_argument("--target-id", required=True)
    p_rec.add_argument("--island", required=True)
    p_rec.add_argument("--verdict", choices=["BASELINE", "KEEP", "REVERT", "META"], required=True)
    p_rec.add_argument("--summary", required=True)
    p_rec.add_argument("--base-score", type=float, default=None)
    p_rec.add_argument("--eval-json", type=Path, default=None)
    p_rec.add_argument("--profile", choices=["fast", "standard", "full-release"], default="standard")
    p_rec.add_argument("--commit-sha", default=None)
    p_rec.add_argument("--duration-sec", type=float, default=None)
    p_rec.add_argument("--adversarial-verdict", default="PASS")
    p_rec.add_argument("--notes", default="")
    p_rec.add_argument("--mark-done", action="store_true")
    p_rec.set_defaults(func=cmd_record)

    p_rep = sub.add_parser("render-report", help="Render evolution/REPORT.md and evolution/dashboard.html")
    p_rep.set_defaults(func=cmd_render_report)

    p_run = sub.add_parser("run", help="Run unattended isolated-worktree evolution loop")
    p_run.add_argument("--runner", choices=["claude", "codex", "agy", "command"], default="claude")
    p_run.add_argument("--command-template", default=None)
    p_run.add_argument("--max-cycles", type=int, default=10)
    p_run.add_argument("--max-hours", type=float, default=8.0)
    p_run.add_argument("--max-consecutive-reverts", type=int, default=3)
    p_run.add_argument("--profile", choices=["fast", "standard", "full-release"], default="standard")
    p_run.add_argument("--cycle-timeout", type=int, default=1800)
    p_run.set_defaults(func=cmd_run)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
