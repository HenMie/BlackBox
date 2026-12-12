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

    def test_verify_candidate_meta_ratchet_blocks_shrinking_invariants_gate_swaps_and_invariants_tamper(self) -> None:
        base_eval = {
            "all_hard_gates_passed": True,
            "composite_score": 950.0,
            "tests_summary": {"passed": 820, "failed": 0},
            "invariants": {"passed": 32, "total": 34, "failed": 2},
            "verifier_checksums": {
                "scripts/evolution/evaluate_fitness.py": "sha-base",
                "scripts/evolution/invariants.py": "sha-inv",
                "scripts/evolution/evolve.py": "sha-evo",
                "scripts/check-ios-contract.sh": "sha-ios",
            },
            "gates": [
                {"name": "invariants_scan", "passed": True},
                {"name": "rust_clippy", "passed": True},
                {"name": "rust_tests", "passed": True},
            ],
        }
        # 1. Shrinking total invariants during META must REVERT
        cand_shrink_inv = {
            **base_eval,
            "composite_score": 990.0,
            "invariants": {"passed": 32, "total": 32, "failed": 0},
            "verifier_checksums": {**base_eval["verifier_checksums"], "scripts/evolution/invariants.py": "sha-new"},
        }
        r_inv = evolve.verify_candidate(
            base_eval=base_eval,
            cand_eval=cand_shrink_inv,
            changed_files=["scripts/evolution/invariants.py"],
            backlog={"items": []},
            allow_meta=True,
        )
        self.assertEqual(r_inv["verdict"], "REVERT")
        self.assertTrue(any("invariant_count_shrank" in f for f in r_inv["anti_gaming_flags"]))

        # 2. Swapping a real hard gate for a dummy gate (same count!) during META must REVERT
        cand_swap_gate = {
            **base_eval,
            "composite_score": 980.0,
            "invariants": {"passed": 36, "total": 36, "failed": 0},
            "gates": [
                {"name": "invariants_scan", "passed": True},
                {"name": "rust_clippy", "passed": True},
                {"name": "dummy_noop_gate", "passed": True},
            ],
        }
        r_swap = evolve.verify_candidate(
            base_eval=base_eval,
            cand_eval=cand_swap_gate,
            changed_files=["scripts/evolution/evaluate_fitness.py"],
            backlog={"items": []},
            allow_meta=True,
        )
        self.assertEqual(r_swap["verdict"], "REVERT")
        self.assertTrue(any("hard_gate_removed:rust_tests" in f for f in r_swap["anti_gaming_flags"]))

        # 3. Non-META tampering with invariants.py or shrinking invariants must REVERT
        cand_non_meta_tamper = {
            **base_eval,
            "composite_score": 995.0,
            "invariants": {"passed": 32, "total": 32, "failed": 0},
            "verifier_checksums": {**base_eval["verifier_checksums"], "scripts/evolution/invariants.py": "sha-hacked"},
        }
        r_tamper = evolve.verify_candidate(
            base_eval=base_eval,
            cand_eval=cand_non_meta_tamper,
            changed_files=["scripts/evolution/invariants.py"],
            backlog={"items": []},
            allow_meta=False,
        )
        self.assertEqual(r_tamper["verdict"], "REVERT")
        self.assertTrue(any("verifier_tampered:scripts/evolution/invariants.py" in f for f in r_tamper["anti_gaming_flags"]))
        self.assertTrue(any("invariant_count_shrank" in f for f in r_tamper["anti_gaming_flags"]))

        # 4. Strengthening invariants + preserving all existing hard gates + adding a new hard gate during META must KEEP
        cand_stronger = {
            **base_eval,
            "composite_score": 995.0,
            "tests_summary": {"passed": 845, "failed": 0},
            "invariants": {"passed": 40, "total": 40, "failed": 0},
            "gates": [
                {"name": "invariants_scan", "passed": True},
                {"name": "rust_clippy", "passed": True},
                {"name": "rust_tests", "passed": True},
                {"name": "infra_config_tests", "passed": True},
            ],
        }
        r_ok = evolve.verify_candidate(
            base_eval=base_eval,
            cand_eval=cand_stronger,
            changed_files=["scripts/evolution/invariants.py", "scripts/evolution/evaluate_fitness.py"],
            backlog={"items": []},
            allow_meta=True,
        )
        self.assertEqual(r_ok["verdict"], "KEEP")


class TestPromotedAndCalibratedInvariants(unittest.TestCase):
    @staticmethod
    def _write(root: Path, rel: str, content: str) -> None:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")

    @staticmethod
    def _find_check(results: list[invariants.InvariantResult], inv_id: str) -> invariants.InvariantResult:
        for r in results:
            if r.id == inv_id:
                return r
        raise AssertionError(f"Invariant not found: {inv_id}")

    def test_real_repo_passes_all_40_invariants(self) -> None:
        report = invariants.run_all_invariants(REPO_ROOT)
        self.assertEqual(report["total"], 40)
        failed = [c["id"] for c in report["checks"] if not c["passed"]]
        self.assertEqual(failed, [], f"Unexpected failing invariants on repo: {failed}")

    def test_strip_code_comments_handles_rust_multiline_and_raw_strings(self) -> None:
        sample = (
            'const SQL: &str = "INSERT INTO admin_audit_logs \\\n'
            '    VALUES ($1, $2)";\n'
            'const URL: &str = "https://example.com//not-a-comment";\n'
            'const RAW: &str = r#"raw "quote" // keep /* keep */"#;\n'
            "fn de<'de, D>(d: D) -> Result<(), D::Error> {\n"
            "    // #[serde(default, deserialize_with = \"foo\")]\n"
            "    /* merged.remove(key); */\n"
            "    Ok(())\n"
            "}\n"
        )
        stripped = invariants._strip_code_comments(sample)
        self.assertIn("https://example.com//not-a-comment", stripped)
        self.assertIn('r#"raw "quote" // keep /* keep */"#', stripped)
        self.assertIn("<'de, D>", stripped)
        self.assertNotIn("deserialize_with", stripped)
        self.assertNotIn("merged.remove(key)", stripped)

    def test_calibrated_rust_chat_import_body_limit_positive_and_negative(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Negative 1: commented-out DefaultBodyLimit must FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/conversations.rs",
                """
const MAX_IMPORT_SIZE_BYTES: usize = 50 * 1024 * 1024;
const MAX_IMPORT_BODY_LIMIT_BYTES: usize = MAX_IMPORT_SIZE_BYTES + 1024 * 1024;
async fn parse_chat_import_multipart(mut request: Request) -> Result<Multipart, ApiError> {
    // DefaultBodyLimit::max(MAX_IMPORT_BODY_LIMIT_BYTES).apply(&mut request);
    Multipart::from_request(request, &()).await.map_err(|_| todo!())
}
async fn load_chat_import_upload_after_ownership_check(request: Request) {
    let _ = parse_chat_import_multipart(request).await;
}
pub async fn import_chat_history(request: Request) {
    let _ = load_chat_import_upload_after_ownership_check(request).await;
}
""",
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_chat_import_body_limit",
                ).passed
            )

            # Negative 2: MAX_IMPORT_BODY_LIMIT_BYTES shrunk to 1 MiB (< 2 MiB default / < 50 MiB) must FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/conversations.rs",
                """
const MAX_IMPORT_SIZE_BYTES: usize = 50 * 1024 * 1024;
const MAX_IMPORT_BODY_LIMIT_BYTES: usize = 1024 * 1024;
async fn parse_chat_import_multipart(mut request: Request) -> Result<Multipart, ApiError> {
    DefaultBodyLimit::max(MAX_IMPORT_BODY_LIMIT_BYTES).apply(&mut request);
    Multipart::from_request(request, &()).await.map_err(|_| todo!())
}
async fn load_chat_import_upload_after_ownership_check(request: Request) {
    let _ = parse_chat_import_multipart(request).await;
}
pub async fn import_chat_history(request: Request) {
    let _ = load_chat_import_upload_after_ownership_check(request).await;
}
""",
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_chat_import_body_limit",
                ).passed
            )

            # Positive: 51 MiB applied on request via full call chain
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/conversations.rs",
                """
const MAX_IMPORT_SIZE_BYTES: usize = 50 * 1024 * 1024;
const MAX_IMPORT_MULTIPART_ENVELOPE_BYTES: usize = 1024 * 1024;
const MAX_IMPORT_BODY_LIMIT_BYTES: usize = MAX_IMPORT_SIZE_BYTES + MAX_IMPORT_MULTIPART_ENVELOPE_BYTES;
async fn parse_chat_import_multipart(mut request: Request) -> Result<Multipart, ApiError> {
    DefaultBodyLimit::max(MAX_IMPORT_BODY_LIMIT_BYTES).apply(&mut request);
    Multipart::from_request(request, &()).await.map_err(|_| todo!())
}
async fn load_chat_import_upload_after_ownership_check(request: Request) {
    let _ = parse_chat_import_multipart(request).await;
}
pub async fn import_chat_history(request: Request) {
    let _ = load_chat_import_upload_after_ownership_check(request).await;
}
""",
            )
            self.assertTrue(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_chat_import_body_limit",
                ).passed
            )

    def test_calibrated_rust_restore_hindsight_skips_trait_stub_and_catches_comment_or_drop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write(
                repo,
                "rust/crates/api-shell/src/restore_archive.rs",
                "const MAX_ARCHIVE_ENTRIES: usize = 10_000;\n",
            )
            # Negative: default trait stub + concrete impl with commented-out restore_hindsight_bank_archives
            self._write(
                repo,
                "rust/crates/api-shell/src/backend_runtime.rs",
                """
trait BackendRuntimeRepository {
    async fn execute_restore_runtime_import(&self) -> Result<(), Error> {
        Err(BackendRuntimeError::InvalidInput("restore runtime execution is not configured".to_string()))
    }
}
impl BackendRuntimeRepository for SqlxBackendRuntimeRepository {
    async fn execute_restore_runtime_import(&self) -> Result<(), Error> {
        // self.restore_hindsight_bank_archives(user_id, archives).await?;
        let _ = tx.commit().await?;
        Ok(())
    }
    /// Next helper mentions restore_hindsight_bank_archives() in doc comment.
    async fn restore_hindsight_bank_archives(&self) {}
}
""",
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_restore_hindsight_and_bomb_cap",
                ).passed
            )

            # Positive: default trait stub + concrete impl actively calling restore_hindsight_bank_archives
            self._write(
                repo,
                "rust/crates/api-shell/src/backend_runtime.rs",
                """
trait BackendRuntimeRepository {
    async fn execute_restore_runtime_import(&self) -> Result<(), Error> {
        Err(BackendRuntimeError::InvalidInput("restore runtime execution is not configured".to_string()))
    }
}
impl BackendRuntimeRepository for SqlxBackendRuntimeRepository {
    async fn execute_restore_runtime_import(&self) -> Result<(), Error> {
        self.restore_hindsight_bank_archives(user_id, archives).await?;
        Ok(())
    }
    async fn helper(&self) {}
}
""",
            )
            self.assertTrue(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_restore_hindsight_and_bomb_cap",
                ).passed
            )

    def test_promoted_rust_bark_and_provider_null_clear_invariants_catch_missing_serde_and_sql_regressions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Negative: Option<Option<String>> WITHOUT #[serde(default, deserialize_with = ...)] MUST FAIL!
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/auth.rs",
                """
pub struct UserUpdate {
    pub bark_url: Option<Option<String>>,
}
pub async fn update_me() {
    set_clauses.push("bark_url = NULL".to_owned());
}
""",
            )
            # Negative: missing deserialize_with AND only `!value.is_null()` without removal AND COALESCE SQL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/admin_model_providers.rs",
                """
pub struct ProviderConfigUpdateRequest {
    pub base_url: Option<Option<String>>,
}
fn merge_capabilities() {
    if !value.is_null() { merged.insert(k, v); }
    // merged.remove(key);
}
pub async fn update_provider_config() {
    sqlx::query("UPDATE model_provider_configs SET base_url=COALESCE($4, base_url) WHERE id=$10");
}
""",
            )
            res = invariants.check_rust_security_and_reliability(repo)
            self.assertFalse(self._find_check(res, "security.rust_auth_bark_url_double_option_clear").passed)
            self.assertFalse(self._find_check(res, "reliability.rust_provider_capability_null_removal").passed)

            # Negative 2 for provider: serde + merge_capabilities OK, but SQL regresses to COALESCE -> MUST FAIL!
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/admin_model_providers.rs",
                """
pub struct ProviderConfigUpdateRequest {
    #[serde(default, deserialize_with = "deserialize_double_option_string")]
    pub base_url: Option<Option<String>>,
}
fn merge_capabilities() {
    if value.is_null() { merged.remove(key); } else { merged.insert(k, v); }
}
pub async fn update_provider_config() {
    sqlx::query("UPDATE model_provider_configs SET base_url=COALESCE($4, base_url) WHERE id=$10");
}
""",
            )
            res2 = invariants.check_rust_security_and_reliability(repo)
            self.assertFalse(self._find_check(res2, "reliability.rust_provider_capability_null_removal").passed)

    def test_promoted_ios_chat_cancel_and_discover_deeplink_invariants_negative_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            # Sub-case A: cancelFallbackTask cleared AFTER reconcileCancelledRun -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Chat/ChatStore.swift",
                """
    private func scheduleCancelFallback(for run: ActiveRun, generation: Int) {
        cancelFallbackTask = Task {
            await self.reconcileCancelledRun(run, generation: generation)
            self.cancelFallbackTask = nil
        }
    }
    private func reconcileCancelledRun(_ run: ActiveRun, generation: Int) async {
        activeRun = nil
        _ = await refreshFromNetwork(preservingRun: run)
        await drainQueueIfNeeded()
    }
""",
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.chat_store_cancel_fallback_no_self_cancel").passed
            )

            # Sub-case B: activeRun cleared AFTER refreshFromNetwork -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Chat/ChatStore.swift",
                """
    private func scheduleCancelFallback(for run: ActiveRun, generation: Int) {
        cancelFallbackTask = Task {
            self.cancelFallbackTask = nil
            await self.reconcileCancelledRun(run, generation: generation)
        }
    }
    private func reconcileCancelledRun(_ run: ActiveRun, generation: Int) async {
        _ = await refreshFromNetwork(preservingRun: run)
        activeRun = nil
        await drainQueueIfNeeded()
    }
""",
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.chat_store_cancel_fallback_no_self_cancel").passed
            )

            # Sub-case C: missing drainQueueIfNeeded() after refreshFromNetwork -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Chat/ChatStore.swift",
                """
    private func scheduleCancelFallback(for run: ActiveRun, generation: Int) {
        cancelFallbackTask = Task {
            self.cancelFallbackTask = nil
            await self.reconcileCancelledRun(run, generation: generation)
        }
    }
    private func reconcileCancelledRun(_ run: ActiveRun, generation: Int) async {
        activeRun = nil
        _ = await refreshFromNetwork(preservingRun: run)
    }
""",
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.chat_store_cancel_fallback_no_self_cancel").passed
            )

            # DiscoverView sub-case A: .task(id: appState.pendingDeepLink, priority: .userInitiated) -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Discover/DiscoverView.swift",
                """
struct DiscoverView: View {
    var body: some View {
        Text("x")
            .task(id: appState.pendingDeepLink, priority: .userInitiated) { appState.pendingDeepLink = nil }
            .onChange(of: appState.pendingDeepLink, initial: true) { _, _ in }
    }
}
""",
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.discover_no_self_cancelling_deeplink_task").passed
            )

            # DiscoverView sub-case B: .onChange missing initial: true -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Discover/DiscoverView.swift",
                """
struct DiscoverView: View {
    var body: some View {
        Text("x").onChange(of: appState.pendingDeepLink) { _, _ in }
    }
}
""",
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.discover_no_self_cancelling_deeplink_task").passed
            )

    def test_promoted_web_locks_and_compose_storage_init_invariants_negative_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write(
                repo,
                "frontend/src/lib/api.ts",
                """
async function withCrossTabRefreshLock<T>(task: () => Promise<T>): Promise<T> {
    // if (entered) { throw error; } return task();
    return navigator.locks.request("lock", () => task());
}
""",
            )
            self._write(
                repo,
                "frontend/src/lib/auth.ts",
                """
export async function logoutAllSessions(): Promise<void> {
    // clearTokensForSession(sessionEpoch);
    clearTokens();
}
""",
            )
            # Negative 1: web-runtime has USER blackbox, rust-runtime reverted to root -> FAIL
            self._write(
                repo,
                "Dockerfile",
                "FROM node:22 AS web-runtime\nUSER blackbox\nFROM debian:bookworm-slim AS rust-runtime\nCMD [\"./run.sh\"]\n",
            )
            # Negative 2: blackbox-migrate has service_completed_successfully, but blackbox-api lacks blackbox-storage-init dep!
            self._write(
                repo,
                "docker-compose.yml",
                """services:
  blackbox-storage-init:
    user: "0:0"
    volumes:
      - ./storage:/app/storage
    command: ["mkdir -p /app/storage && chown -R 10001:10001 /app/storage"]
  blackbox-api:
    depends_on:
      blackbox-migrate:
        condition: service_completed_successfully
  blackbox-worker:
    depends_on:
      blackbox-storage-init:
        condition: service_completed_successfully
  blackbox-scheduler:
    depends_on:
      blackbox-storage-init:
        condition: service_completed_successfully
""",
            )
            res = invariants.check_web_and_infra_invariants(repo)
            self.assertFalse(self._find_check(res, "web.cross_tab_locks_security_error_fallback").passed)
            self.assertFalse(self._find_check(res, "infra.compose_prod_storage_init_for_non_root").passed)

            # Negative 3: Dockerfile fixed, dependencies fixed, but blackbox-storage-init missing user: "0:0" -> FAIL
            self._write(
                repo,
                "Dockerfile",
                "FROM node:22 AS web-runtime\nUSER blackbox\nFROM debian:bookworm-slim AS rust-runtime\nUSER blackbox\n",
            )
            self._write(
                repo,
                "docker-compose.yml",
                """services:
  blackbox-storage-init:
    volumes:
      - ./storage:/app/storage
    command: ["mkdir -p /app/storage && chown -R 10001:10001 /app/storage"]
  blackbox-api:
    depends_on:
      blackbox-storage-init:
        condition: service_completed_successfully
  blackbox-worker:
    depends_on:
      blackbox-storage-init:
        condition: service_completed_successfully
  blackbox-scheduler:
    depends_on:
      blackbox-storage-init:
        condition: service_completed_successfully
""",
            )
            res2 = invariants.check_web_and_infra_invariants(repo)
            self.assertFalse(self._find_check(res2, "infra.compose_prod_storage_init_for_non_root").passed)


if __name__ == "__main__":
    unittest.main()
