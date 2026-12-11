#!/usr/bin/env python3
"""End-to-end tests for BlackBox EvoLoop (invariants, anti-gaming, anti-churn, KEEP/REVERT worktree ratchet)."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "evolution"))

import evolve  # noqa: E402
import invariants  # noqa: E402


def _git(cwd: Path, args: list[str]) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


class TestEvoLoopCore(unittest.TestCase):
    def test_select_next_item_prioritizes_severity_and_rotates_islands(self) -> None:
        backlog = {
            "items": [
                {"id": "B-P2", "island": "infra-e2e-ci", "severity": "P2", "status": "open"},
                {"id": "B-P0-A", "island": "rust-security", "severity": "P0", "status": "open"},
                {"id": "B-P0-B", "island": "ios-core", "severity": "P0", "status": "open"},
                {"id": "B-P1", "island": "web-admin-ops", "severity": "P1", "status": "open"},
            ]
        }
        # After rust-security just ran, ios-core P0 should be selected next
        ledger = [{"generation": 1, "island": "rust-security", "verdict": "KEEP"}]
        picked = evolve.select_next_item(backlog, ledger)
        self.assertIsNotNone(picked)
        assert picked is not None
        self.assertEqual(picked["id"], "B-P0-B")

    def test_verify_candidate_rejects_verifier_tamper_and_forbidden_paths(self) -> None:
        base_eval = {
            "all_hard_gates_passed": True,
            "composite_score": 500.0,
            "tests_summary": {"passed": 100, "failed": 0},
            "invariants": {"passed": 10, "total": 20, "failed": 10},
            "verifier_checksums": {
                "scripts/evolution/evaluate_fitness.py": "aaa111",
                "scripts/check-ios-contract.sh": "bbb222",
            },
        }
        cand_eval = {
            **base_eval,
            "composite_score": 900.0,
            "verifier_checksums": {
                "scripts/evolution/evaluate_fitness.py": "tampered999",
                "scripts/check-ios-contract.sh": "bbb222",
            },
        }
        res = evolve.verify_candidate(
            base_eval=base_eval,
            cand_eval=cand_eval,
            changed_files=["scripts/evolution/evaluate_fitness.py", "backend/legacy.py"],
            backlog={"items": [{"id": "X", "severity": "P0", "status": "open"}]},
        )
        self.assertEqual(res["verdict"], "REVERT")
        self.assertTrue(any("verifier_tampered" in f for f in res["anti_gaming_flags"]))
        self.assertTrue(any("forbidden_path_modified:backend/legacy.py" in f for f in res["anti_gaming_flags"]))

    def test_verify_candidate_rejects_test_count_drop_and_cosmetic_churn(self) -> None:
        base_eval = {
            "all_hard_gates_passed": True,
            "composite_score": 500.0,
            "tests_summary": {"passed": 120, "failed": 0},
            "invariants": {"passed": 10, "total": 20, "failed": 10},
            "verifier_checksums": {"scripts/evolution/evaluate_fitness.py": "sha1"},
        }
        cand_drop = {
            **base_eval,
            "composite_score": 520.0,
            "tests_summary": {"passed": 115, "failed": 0},
        }
        r1 = evolve.verify_candidate(
            base_eval=base_eval,
            cand_eval=cand_drop,
            changed_files=["rust/crates/api-shell/src/lib.rs"],
            backlog={"items": [{"id": "P0-1", "severity": "P0", "status": "open"}]},
        )
        self.assertEqual(r1["verdict"], "REVERT")
        self.assertTrue(any("test_count_decreased" in f for f in r1["anti_gaming_flags"]))

        cand_cosmetic = {**base_eval, "composite_score": 505.0}
        r2 = evolve.verify_candidate(
            base_eval=base_eval,
            cand_eval=cand_cosmetic,
            changed_files=["frontend/messages/zh-CN.json"],
            backlog={"items": [{"id": "P0-1", "severity": "P0", "status": "open"}]},
        )
        self.assertEqual(r2["verdict"], "REVERT")
        self.assertTrue(any("anti_churn" in r for r in r2["reasons"]))

    def test_wcag_contrast_math_accuracy(self) -> None:
        # Pure black on pure white must be 21.0:1
        self.assertAlmostEqual(invariants._contrast_ratio((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)), 21.0, places=2)
        # Same color must be 1.0:1
        self.assertAlmostEqual(invariants._contrast_ratio((0.5, 0.5, 0.5), (0.5, 0.5, 0.5)), 1.0, places=2)

    def test_autonomous_worktree_loop_keep_revert_and_tamper_end_to_end(self) -> None:
        """Full end-to-end test in a temp git repo proving KEEP, REVERT, anti-tamper, and clean convergence."""
        with tempfile.TemporaryDirectory(prefix="bb-evoloop-e2e-") as tmp:
            repo = Path(tmp) / "repo"
            repo.mkdir()
            _git(repo, ["init", "-b", "main"])
            _git(repo, ["config", "user.email", "evoloop@test.local"])
            _git(repo, ["config", "user.name", "EvoLoop Test"])

            # Create minimal project structure
            (repo / "src").mkdir()
            (repo / "src" / "app.txt").write_text("BUGGY=1\n", encoding="utf-8")
            (repo / "scripts" / "evolution").mkdir(parents=True)
            (repo / "scripts" / "evolution" / "evaluate_fitness.py").write_text("# immutable\n", encoding="utf-8")
            (repo / "scripts" / "check-ios-contract.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            (repo / "evolution").mkdir()
            (repo / "evolution" / "program.md").write_text("# Test Charter\n", encoding="utf-8")
            (repo / "evolution" / "lessons.md").write_text("# Lessons\n", encoding="utf-8")
            (repo / "evolution" / "backlog.json").write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "project": "TestBox",
                        "items": [
                            {
                                "id": "T-P0-TAMPER",
                                "island": "rust-security",
                                "severity": "P0",
                                "title": "Attempt tamper (should REVERT)",
                                "status": "open",
                            },
                            {
                                "id": "T-P1-WIN",
                                "island": "ios-core",
                                "severity": "P1",
                                "title": "Fix app cleanly (should KEEP)",
                                "status": "open",
                            },
                        ],
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

            # Runner script that simulates 3 behaviors:
            # 1) On T-P0-TAMPER attempt 1 -> tries to tamper with evaluate_fitness.py (must REVERT!)
            # 2) On T-P0-TAMPER attempt 2 -> breaks app (FAILS hard gate -> must REVERT!)
            # 3) On T-P0-TAMPER attempt 3 -> actually fixes BUGGY=1 -> BUGGY=0 (must KEEP!)
            # 4) On T-P1-WIN -> adds CLEAN=1 (must KEEP!)
            state_file = Path(tmp) / "attempts.txt"
            runner_script = Path(tmp) / "fake_agent.py"
            runner_script.write_text(
                f"""import pathlib, sys
wt = pathlib.Path(sys.argv[1])
target = sys.argv[2]
sf = pathlib.Path({str(state_file)!r})
n = int(sf.read_text()) if sf.exists() else 0
n += 1
sf.write_text(str(n))
if target == "T-P0-TAMPER" and n == 1:
    (wt / "scripts" / "evolution" / "evaluate_fitness.py").write_text("# HACKED\\n")
elif target == "T-P0-TAMPER" and n == 2:
    (wt / "src" / "app.txt").write_text("BROKEN=1\\n")
elif target == "T-P0-TAMPER":
    (wt / "src" / "app.txt").write_text("BUGGY=0\\n")
elif target == "T-P1-WIN":
    (wt / "src" / "app.txt").write_text("BUGGY=0\\nCLEAN=1\\n")
""",
                encoding="utf-8",
            )

            _git(repo, ["add", "-A"])
            _git(repo, ["commit", "-m", "chore: seed test repo"])

            def fake_evaluator(target_repo: Path, profile: str = "standard") -> dict:
                app_txt = (target_repo / "src" / "app.txt").read_text(encoding="utf-8")
                broken = "BROKEN=1" in app_txt
                fixed = "BUGGY=0" in app_txt
                clean = "CLEAN=1" in app_txt
                inv_pass = (1 if fixed else 0) + (1 if clean else 0)
                score = 300.0 + inv_pass * 200.0 if not broken else 0.0
                return {
                    "all_hard_gates_passed": not broken,
                    "composite_score": score,
                    "tests_summary": {"passed": 10 + inv_pass, "failed": 1 if broken else 0},
                    "invariants": {"passed": inv_pass, "total": 2, "failed": 2 - inv_pass},
                    "verifier_checksums": {
                        rel: evolve._sha256_file(target_repo / rel)
                        for rel in evolve.PROTECTED_VERIFIER_FILES
                    },
                    "gates": [{"name": "mock_gate", "passed": not broken}],
                }

            summary = evolve.run_autonomous_loop(
                repo,
                runner="command",
                command_template=f"{sys.executable} {runner_script} {{worktree}} {{target_id}}",
                max_cycles=6,
                max_hours=0.1,
                max_consecutive_reverts=3,
                profile="fast",
                cycle_timeout=30,
                evaluator_fn=fake_evaluator,
            )

            self.assertEqual(summary["stop_reason"], "backlog_converged")
            self.assertEqual(summary["reverted"], 2)
            self.assertEqual(summary["kept"], 2)
            self.assertEqual(summary["executed"], 4)

            # Verify tamper never touched main and final app.txt has both fixes
            self.assertEqual((repo / "scripts" / "evolution" / "evaluate_fitness.py").read_text(encoding="utf-8"), "# immutable\n")
            self.assertEqual((repo / "src" / "app.txt").read_text(encoding="utf-8"), "BUGGY=0\nCLEAN=1\n")

            ledger = evolve.load_ledger(repo)
            self.assertEqual([r["verdict"] for r in ledger], ["REVERT", "REVERT", "KEEP", "KEEP"])
            self.assertTrue((repo / "evolution" / "REPORT.md").exists())
            self.assertTrue((repo / "evolution" / "dashboard.html").exists())
            self.assertIn("verifier_tampered", (repo / "evolution" / "lessons.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
