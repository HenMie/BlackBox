#!/usr/bin/env python3
"""BlackBox EvoLoop — Immutable Multi-Dimensional Fitness & Hard-Gate Verifier.

Pure Python 3 standard library. Computes a deterministic, reproducible fitness
vector from real repository signals (build/lint/test gates, invariants, backlog
closure, and test depth) plus SHA-256 tamper checksums for anti-reward-hacking.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from invariants import run_all_invariants  # noqa: E402

PROTECTED_VERIFIER_FILES = [
    "scripts/evolution/evaluate_fitness.py",
    "scripts/evolution/invariants.py",
    "scripts/evolution/evolve.py",
    "scripts/check-ios-contract.sh",
]

SEVERITY_WEIGHTS = {"P0": 10, "P1": 5, "P2": 2}


@dataclass
class GateResult:
    name: str
    command: str
    passed: bool
    exit_code: int
    duration_sec: float
    tests_passed: int | None = None
    tests_failed: int | None = None
    tests_ignored: int | None = None
    notes: str = ""


def _sha256_file(path: Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _run_cmd(
    name: str,
    cmd: list[str],
    cwd: Path,
    timeout: int = 300,
    env_override: dict[str, str] | None = None,
) -> tuple[GateResult, str]:
    t0 = time.monotonic()
    env = os.environ.copy()
    if env_override:
        env.update(env_override)
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
            check=False,
        )
        out = proc.stdout or ""
        return (
            GateResult(
                name=name,
                command=" ".join(cmd),
                passed=(proc.returncode == 0),
                exit_code=proc.returncode,
                duration_sec=round(time.monotonic() - t0, 2),
            ),
            out,
        )
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        return (
            GateResult(
                name=name,
                command=" ".join(cmd),
                passed=False,
                exit_code=124,
                duration_sec=round(time.monotonic() - t0, 2),
                notes=f"timeout after {timeout}s",
            ),
            out,
        )


def _parse_cargo_test_totals(output: str) -> tuple[int, int, int]:
    passed = failed = ignored = 0
    for m in re.finditer(
        r"test result:\s+\w+\.\s+(\d+)\s+passed;\s+(\d+)\s+failed;\s+(\d+)\s+ignored",
        output,
    ):
        passed += int(m.group(1))
        failed += int(m.group(2))
        ignored += int(m.group(3))
    return passed, failed, ignored


def _parse_vitest_totals(output: str) -> tuple[int, int]:
    m = re.search(r"Tests\s+(?:(\d+)\s+failed\s*\|\s*)?(\d+)\s+passed", output)
    if not m:
        return 0, 0
    failed = int(m.group(1) or 0)
    passed = int(m.group(2) or 0)
    return passed, failed


def _parse_swift_test_totals(output: str) -> tuple[int, int]:
    # XCTest summary lines: Executed 33 tests, with 0 failures
    matches = re.findall(r"Executed\s+(\d+)\s+tests?,\s+with\s+(\d+)\s+failures?", output)
    if not matches:
        return 0, 0
    # Use the final Selected/All tests summary line
    total, failed = int(matches[-1][0]), int(matches[-1][1])
    return max(0, total - failed), failed


def _parse_unittest_totals(output: str) -> tuple[int, int]:
    m = re.search(r"Ran\s+(\d+)\s+tests?\s+in", output)
    if not m:
        return 0, 0
    total = int(m.group(1))
    fail_m = re.search(r"FAILED\s+\(([^)]+)\)", output)
    failed = 0
    if fail_m:
        for num in re.findall(r"(?:failures|errors)=(\d+)", fail_m.group(1)):
            failed += int(num)
    return max(0, total - failed), failed


def _load_backlog_stats(repo: Path) -> dict[str, Any]:
    path = repo / "evolution" / "backlog.json"
    if not path.exists():
        return {"total": 0, "done": 0, "open": 0, "weighted_total": 0, "weighted_done": 0, "closure_ratio": 1.0}
    data = json.loads(path.read_text(encoding="utf-8"))
    items = data.get("items", [])
    w_total = sum(SEVERITY_WEIGHTS.get(i.get("severity", "P2"), 2) for i in items)
    w_done = sum(
        SEVERITY_WEIGHTS.get(i.get("severity", "P2"), 2)
        for i in items
        if i.get("status") == "done"
    )
    done = sum(1 for i in items if i.get("status") == "done")
    open_by_sev = {"P0": 0, "P1": 0, "P2": 0}
    for i in items:
        if i.get("status") != "done":
            sev = i.get("severity", "P2")
            open_by_sev[sev] = open_by_sev.get(sev, 0) + 1
    return {
        "total": len(items),
        "done": done,
        "open": len(items) - done,
        "open_by_severity": open_by_sev,
        "weighted_total": w_total,
        "weighted_done": w_done,
        "closure_ratio": round(w_done / w_total, 4) if w_total else 1.0,
    }


def _git_head(repo: Path) -> str:
    proc = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=str(repo),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        check=False,
    )
    return proc.stdout.strip() if proc.returncode == 0 else "unknown"


def evaluate(repo: Path, profile: str = "standard") -> dict[str, Any]:
    repo = repo.resolve()
    t_start = time.monotonic()
    gates: list[GateResult] = []

    # 1. Invariants (always run)
    inv_t0 = time.monotonic()
    invariants = run_all_invariants(repo)
    gates.append(GateResult(
        name="invariants_scan",
        command="python3 scripts/evolution/invariants.py --json",
        passed=True,  # Scored in fitness; regressions blocked by verify-candidate delta check
        exit_code=0,
        duration_sec=round(time.monotonic() - inv_t0, 2),
        notes=f"{invariants['passed']}/{invariants['total']} invariants passing",
    ))

    # 2. OpenAPI contract check
    g, _ = _run_cmd("ios_contract", ["./scripts/check-ios-contract.sh"], repo, timeout=60)
    gates.append(g)

    # 3. Rust fmt + clippy
    g, _ = _run_cmd("rust_fmt", ["cargo", "fmt", "--manifest-path", "rust/Cargo.toml", "--all", "--check"], repo, timeout=60)
    gates.append(g)
    g, _ = _run_cmd(
        "rust_clippy",
        ["cargo", "clippy", "--manifest-path", "rust/Cargo.toml", "--workspace", "--all-targets", "--all-features", "--", "-D", "warnings"],
        repo,
        timeout=240,
    )
    gates.append(g)

    # 4. Frontend lint + tsc + vitest
    fe_dir = repo / "frontend"
    g, _ = _run_cmd("frontend_lint", ["npm", "run", "lint"], fe_dir, timeout=120)
    gates.append(g)
    g, _ = _run_cmd("frontend_tsc", ["npx", "tsc", "--noEmit"], fe_dir, timeout=120)
    gates.append(g)
    g, out = _run_cmd("frontend_vitest", ["npm", "test", "--", "--run"], fe_dir, timeout=180)
    fp, ff = _parse_vitest_totals(out)
    g.tests_passed, g.tests_failed = fp, ff
    gates.append(g)

    # 5. Evolution harness & infrastructure self-tests (if present)
    evo_test_dir = repo / "tests" / "evolution"
    if evo_test_dir.exists() and list(evo_test_dir.glob("test_*.py")):
        g, out = _run_cmd("evolution_self_tests", ["python3", "-m", "unittest", "discover", "-s", "tests/evolution", "-v"], repo, timeout=120)
        ep, ef = _parse_unittest_totals(out)
        g.tests_passed, g.tests_failed = ep, ef
        gates.append(g)

    infra_test_dir = repo / "tests" / "infra"
    if infra_test_dir.exists() and list(infra_test_dir.glob("test_*.py")):
        g, out = _run_cmd("infra_config_tests", ["python3", "-m", "unittest", "discover", "-s", "tests/infra", "-v"], repo, timeout=120)
        ip_cfg, if_cfg = _parse_unittest_totals(out)
        g.tests_passed, g.tests_failed = ip_cfg, if_cfg
        gates.append(g)

    if profile in ("standard", "full-release"):
        # 6. Rust workspace tests (explicitly record whether DB test ran or was skipped due to absent DATABASE_URL)
        has_db_url = bool(os.environ.get("DATABASE_URL") or os.environ.get("BLACKBOX_TEST_DATABASE_URL"))
        cargo_cmd = ["cargo", "test", "--manifest-path", "rust/Cargo.toml", "--workspace"]
        notes = "all workspace tests including DB tests"
        if not has_db_url:
            cargo_cmd += ["--", "--skip", "conversation_sampling_columns_survive_create_list_detail_and_update_sql"]
            notes = "DATABASE_URL unset; skipped 1 live-Postgres conversation_sampling test explicitly"
        g, out = _run_cmd("rust_tests", cargo_cmd, repo, timeout=360)
        rp, rf, ri = _parse_cargo_test_totals(out)
        g.tests_passed, g.tests_failed, g.tests_ignored = rp, rf, ri
        g.notes = notes
        gates.append(g)

        # 7. iOS Networking SwiftPM unit tests
        net_dir = repo / "ios" / "Packages" / "Networking"
        g, out = _run_cmd("ios_networking_spm", ["swift", "test", "--skip", "IntegrationTests"], net_dir, timeout=240)
        sp, sf = _parse_swift_test_totals(out)
        g.tests_passed, g.tests_failed = sp, sf
        gates.append(g)

    if profile == "full-release":
        # 8. Frontend production build (preserve system TLS cert support under HTTPS proxies)
        build_env = (
            {"NEXT_TURBOPACK_EXPERIMENTAL_USE_SYSTEM_TLS_CERTS": "1"}
            if "NEXT_TURBOPACK_EXPERIMENTAL_USE_SYSTEM_TLS_CERTS" not in os.environ
            else None
        )
        g, _ = _run_cmd("frontend_build", ["npm", "run", "build"], fe_dir, timeout=240, env_override=build_env)
        gates.append(g)

        # 9. iOS Dev & Prod simulator tests
        g, out = _run_cmd("ios_dev_tests", ["make", "test-ios"], repo, timeout=900)
        ip, ifail = _parse_swift_test_totals(out)
        g.tests_passed, g.tests_failed = ip, ifail
        gates.append(g)

        g, out = _run_cmd("ios_prod_tests", ["make", "test-ios-prod"], repo, timeout=900)
        pp, pfail = _parse_swift_test_totals(out)
        g.tests_passed, g.tests_failed = pp, pfail
        gates.append(g)

    # Compute deterministic composite score (0..1000)
    hard_gates = [g for g in gates if g.name != "invariants_scan"]
    hard_gates_passed = sum(1 for g in hard_gates if g.passed)
    all_hard_gates_ok = hard_gates_passed == len(hard_gates)

    gate_score = round(300.0 * (hard_gates_passed / len(hard_gates)), 2) if hard_gates else 300.0
    invariant_score = round(300.0 * invariants["pass_rate"], 2)
    backlog = _load_backlog_stats(repo)
    backlog_score = round(250.0 * backlog["closure_ratio"], 2)

    total_tests_passed = sum(g.tests_passed or 0 for g in gates)
    total_tests_failed = sum(g.tests_failed or 0 for g in gates)
    # Test depth score scales cleanly up to 150 (baseline ~675 tests -> ~115, grows smoothly with real regression tests)
    test_depth_score = round(min(150.0, 150.0 * (total_tests_passed / 850.0)), 2) if total_tests_failed == 0 else 0.0

    composite_score = round(gate_score + invariant_score + backlog_score + test_depth_score, 2)

    verifier_checksums = {
        rel: _sha256_file(repo / rel) for rel in PROTECTED_VERIFIER_FILES
    }

    return {
        "timestamp": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "commit": _git_head(repo),
        "profile": profile,
        "duration_sec": round(time.monotonic() - t_start, 2),
        "all_hard_gates_passed": all_hard_gates_ok,
        "composite_score": composite_score,
        "score_breakdown": {
            "hard_gates": gate_score,
            "invariants": invariant_score,
            "backlog_closure": backlog_score,
            "test_depth": test_depth_score,
        },
        "tests_summary": {
            "passed": total_tests_passed,
            "failed": total_tests_failed,
        },
        "invariants": {
            "passed": invariants["passed"],
            "total": invariants["total"],
            "failed": invariants["failed"],
            "failed_by_severity": invariants["failed_by_severity"],
            "failed_ids": [c["id"] for c in invariants["checks"] if not c["passed"]],
        },
        "backlog": backlog,
        "verifier_checksums": verifier_checksums,
        "gates": [asdict(g) for g in gates],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="BlackBox EvoLoop Immutable Fitness Verifier")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--profile", choices=["fast", "standard", "full-release"], default="standard")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--output", type=Path, default=None, help="Optional path to write JSON result")
    args = parser.parse_args()

    result = evaluate(args.repo, profile=args.profile)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"=== BlackBox EvoLoop Fitness Evaluation ({result['profile']} @ {result['commit']}) ===")
        print(f"Composite Score : {result['composite_score']:.2f} / 1000.00")
        b = result["score_breakdown"]
        print(
            f"  Breakdown     : hard_gates={b['hard_gates']}/300 | invariants={b['invariants']}/300 | "
            f"backlog={b['backlog_closure']}/250 | test_depth={b['test_depth']}/150"
        )
        print(
            f"  Invariants    : {result['invariants']['passed']}/{result['invariants']['total']} passing "
            f"(failed: {result['invariants']['failed_by_severity']})"
        )
        print(
            f"  Tests         : {result['tests_summary']['passed']} passed, "
            f"{result['tests_summary']['failed']} failed"
        )
        print(
            f"  Backlog       : {result['backlog']['done']}/{result['backlog']['total']} done "
            f"(open: {result['backlog'].get('open_by_severity', {})})"
        )
        print("  Gates:")
        for g in result["gates"]:
            status = "PASS" if g["passed"] else "FAIL"
            extra = ""
            if g["tests_passed"] is not None:
                extra = f" ({g['tests_passed']} passed, {g['tests_failed']} failed)"
            if g["notes"]:
                extra += f" [{g['notes']}]"
            print(f"    [{status}] {g['name']:<22} rc={g['exit_code']} {g['duration_sec']:>5.1f}s{extra}")

    return 0 if result["all_hard_gates_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
