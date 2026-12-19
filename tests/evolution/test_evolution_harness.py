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

    def test_real_repo_passes_all_51_invariants(self) -> None:
        report = invariants.run_all_invariants(REPO_ROOT)
        self.assertEqual(report["total"], 51)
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

    def test_season2_rust_social_notifications_and_quota_invariants_isolated_single_faults(self) -> None:
        good_notif = (
            'pub(crate) const CLAIM_PENDING_DELIVERY_SQL: &str =\n'
            '    "SELECT n.id FROM bark_notification_deliveries n LEFT JOIN social_generation_tasks t ON t.job_id=n.task_id";\n'
        )
        good_sched = (
            "async fn schedule_character() {\n"
            "    let _ = sqlx::query_scalar(MOMENT_DAILY_QUOTA_QUERY);\n"
            "}\n"
            'pub(crate) const MOMENT_DAILY_QUOTA_QUERY: &str =\n'
            '    "SELECT (SELECT COUNT(*) FROM ai_moments WHERE user_id=$1 AND character_id=$2 AND trigger_type <> \'user\') + (SELECT COUNT(*) FROM social_generation_tasks)";\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write(repo, "rust/crates/api-shell/src/social_notifications.rs", good_notif)
            self._write(repo, "rust/crates/api-shell/src/social_scheduler.rs", good_sched)
            res = invariants.check_rust_security_and_reliability(repo)
            self.assertTrue(self._find_check(res, "reliability.rust_social_notifications_job_id_join").passed)
            self.assertTrue(self._find_check(res, "reliability.rust_social_quota_excludes_user_moments").passed)

            # Single fault 1: t.id = n.task_id in CLAIM_PENDING_DELIVERY_SQL -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_notifications.rs",
                good_notif.replace("t.job_id=n.task_id", "t.id=n.task_id"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_notifications_job_id_join",
                ).passed
            )

            # Single fault 2: different alias s.id = n.task_id elsewhere in prod code -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_notifications.rs",
                good_notif + 'const OTHER: &str = "LEFT JOIN social_generation_tasks s ON s.id = n.task_id";\n',
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_notifications_job_id_join",
                ).passed
            )
            self._write(repo, "rust/crates/api-shell/src/social_notifications.rs", good_notif)

            # Single fault 3: quota omits AND trigger_type <> 'user' -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_scheduler.rs",
                good_sched.replace(" AND trigger_type <> 'user'", ""),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_quota_excludes_user_moments",
                ).passed
            )

            # Single fault 4: quota uses OR trigger_type <> 'user' instead of AND -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_scheduler.rs",
                good_sched.replace("AND trigger_type <> 'user'", "OR trigger_type <> 'user'"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_quota_excludes_user_moments",
                ).passed
            )

            # Single fault 5: schedule_character stops using MOMENT_DAILY_QUOTA_QUERY -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_scheduler.rs",
                good_sched.replace("sqlx::query_scalar(MOMENT_DAILY_QUOTA_QUERY)", 'sqlx::query_scalar("SELECT 0")'),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_quota_excludes_user_moments",
                ).passed
            )

    def test_season2_rust_social_generation_params_and_gemini_budget_isolated_single_faults(self) -> None:
        good_sg = """
pub(crate) fn social_generation_options(generation: &Cfg) -> Opts {
    Opts {
        presence_penalty: generation.presence_penalty,
        frequency_penalty: generation.frequency_penalty,
        seed: generation.seed,
        top_k: generation.top_k,
        reasoning_budget: generation.reasoning_budget,
        reasoning_enabled: generation.reasoning_enabled,
        response_format: generation.response_format.as_ref(),
        parallel_tool_calls: generation.parallel_tool_calls,
    }
}
pub(crate) fn social_usage_request(generation: Cfg) -> Req {
    Req {
        presence_penalty: generation.presence_penalty,
        frequency_penalty: generation.frequency_penalty,
        seed: generation.seed,
        top_k: generation.top_k,
        reasoning_budget: generation.reasoning_budget,
        reasoning_enabled: generation.reasoning_enabled,
        response_format: generation.response_format,
        parallel_tool_calls: generation.parallel_tool_calls,
    }
}
#[async_trait]
impl SocialTextModel for GatewaySocialTextModel<'_> {
    async fn generate(&self) {
        let _ = social_generation_options(&generation);
        let _ = social_usage_request(generation);
        // Trailing distraction fields to ensure brace-scoped function extraction does not leak:
        let _ = Other { seed: generation.seed, response_format: generation.response_format };
    }
}
"""
        good_tr = """
match kind {
    AdapterKind::Gemini => {
        if let Some(reasoning_budget) = options.reasoning_budget {
            thinking_config["thinkingBudget"] = serde_json::json!(reasoning_budget);
        } else if options.thinking_mode == "enabled" {
            thinking_config["thinkingBudget"] = serde_json::json!(-1);
        } else if options.thinking_mode == "disabled" {
            thinking_config["thinkingBudget"] = serde_json::json!(0);
        }
    }
    AdapterKind::Claude => {}
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write(repo, "rust/crates/api-shell/src/social_generation.rs", good_sg)
            self._write(repo, "rust/crates/provider-gateway/src/text_runtime.rs", good_tr)
            self.assertTrue(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_generation_extended_params_and_gemini_budget",
                ).passed
            )

            # Single fault 1: social_generation_options sets response_format: None -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_generation.rs",
                good_sg.replace("response_format: generation.response_format.as_ref(),", "response_format: None,"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_generation_extended_params_and_gemini_budget",
                ).passed
            )

            # Single fault 2: social_usage_request sets seed: None (even though impl block later has seed: generation.seed!) -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_generation.rs",
                good_sg.replace("        seed: generation.seed,\n        top_k: generation.top_k,\n        reasoning_budget: generation.reasoning_budget,\n        reasoning_enabled: generation.reasoning_enabled,\n        response_format: generation.response_format,", "        seed: None,\n        top_k: generation.top_k,\n        reasoning_budget: generation.reasoning_budget,\n        reasoning_enabled: generation.reasoning_enabled,\n        response_format: generation.response_format,"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_generation_extended_params_and_gemini_budget",
                ).passed
            )

            # Single fault 3: generate() stops calling social_usage_request -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_generation.rs",
                good_sg.replace("let _ = social_usage_request(generation);", ""),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_generation_extended_params_and_gemini_budget",
                ).passed
            )
            self._write(repo, "rust/crates/api-shell/src/social_generation.rs", good_sg)

            # Single fault 4: Gemini checks thinking_mode == "enabled" before reasoning_budget -> FAIL
            flipped_tr = """
match kind {
    AdapterKind::Gemini => {
        if options.thinking_mode == "enabled" {
            thinking_config["thinkingBudget"] = serde_json::json!(-1);
        } else if let Some(reasoning_budget) = options.reasoning_budget {
            thinking_config["thinkingBudget"] = serde_json::json!(reasoning_budget);
        }
    }
    AdapterKind::Claude => {}
}
"""
            self._write(repo, "rust/crates/provider-gateway/src/text_runtime.rs", flipped_tr)
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_generation_extended_params_and_gemini_budget",
                ).passed
            )

            # Single fault 5: Gemini has a subsequent unconditional thinkingBudget = -1 clobber -> FAIL
            clobber_tr = good_tr.replace(
                'thinking_config["thinkingBudget"] = serde_json::json!(0);\n        }',
                'thinking_config["thinkingBudget"] = serde_json::json!(0);\n        }\n        if options.thinking_mode == "enabled" { thinking_config["thinkingBudget"] = serde_json::json!(-1); }',
            )
            self._write(repo, "rust/crates/provider-gateway/src/text_runtime.rs", clobber_tr)
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_generation_extended_params_and_gemini_budget",
                ).passed
            )

    def test_season2_rust_export_ai_characters_and_cte_cycle_guard_isolated_single_faults(self) -> None:
        good_cte = (
            '"WITH RECURSIVE effective_active_messages AS ('
            "SELECT root.id, ARRAY[root.id] FROM chat_messages root "
            "UNION ALL SELECT parent.id, child.path || parent.id FROM chat_messages parent "
            "WHERE NOT (parent.id = ANY(child.path))) "
            'SELECT * FROM effective_active_messages"'
        )
        good_conv = (
            f"fn search_conversation_messages_sql() -> &'static str {{ {good_cte} }}\n"
            f"fn list_bookmarks_sql() -> &'static str {{ {good_cte} }}\n"
            'fn export_conversation_meta_sql() -> &\'static str { "SELECT c.id FROM conversations c JOIN ai_characters ch ON ch.id = c.character_id" }\n'
            f"fn export_active_messages_sql() -> &'static str {{ {good_cte} }}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write(repo, "rust/crates/api-shell/src/public_api/conversations.rs", good_conv)
            self.assertTrue(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_export_joins_ai_characters_and_cte_cycle_guard",
                ).passed
            )

            # Single fault 1: bare JOIN characters -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/conversations.rs",
                good_conv.replace("JOIN ai_characters", "JOIN characters"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_export_joins_ai_characters_and_cte_cycle_guard",
                ).passed
            )

            # Single fault 2: list_bookmarks_sql drops CTE -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/conversations.rs",
                good_conv.replace(
                    f"fn list_bookmarks_sql() -> &'static str {{ {good_cte} }}",
                    'fn list_bookmarks_sql() -> &\'static str { "SELECT * FROM chat_messages" }',
                ),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_export_joins_ai_characters_and_cte_cycle_guard",
                ).passed
            )

            # Single fault 3: search_conversation_messages_sql drops cycle guard NOT (parent.id = ANY(child.path)) -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/conversations.rs",
                good_conv.replace("WHERE NOT (parent.id = ANY(child.path))", "WHERE TRUE", 1),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_export_joins_ai_characters_and_cte_cycle_guard",
                ).passed
            )

            # Single fault 4: export_active_messages_sql drops child.path || parent.id -> FAIL
            parts = good_conv.rsplit("child.path || parent.id", 1)
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/conversations.rs",
                "child.path".join(parts),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_export_joins_ai_characters_and_cte_cycle_guard",
                ).passed
            )

    def test_season2_ios_draft_fence_social_scope_and_usage_chart_isolated_single_faults(self) -> None:
        valid_plist = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<plist version="1.0"><dict>'
            "<key>NSPhotoLibraryAddUsageDescription</key><string>Save images</string>"
            "</dict></plist>\n"
        )
        good_chat_view = """
struct ChatView: View {
    private var canPersistDraft: Bool {
        guard let expectedGeneration = draftCacheGeneration else { return false }
        return appState.authState == .authenticated && appState.cacheGeneration == expectedGeneration
    }
    private func scheduleDraftSave(_ text: String) {
        draftSaveTask = Task {
            do { try await Task.sleep(for: .milliseconds(300)) } catch { return }
            guard appState.authState == .authenticated, appState.cacheGeneration == expectedGeneration else { return }
            chatDrafts.save(text: text, conversationId: id)
        }
    }
}
"""
        good_social_view = """
struct SocialGenerationView: View {
    var body: some View {
        let _ = "SocialGenerationScope(server: baseURL.absoluteString)" // string literal must NOT false-positive
        let scope = SocialGenerationScope(server: ServerIdentity.storageKey(for: appState.client.baseURL), userId: userId, characterId: id, kind: kind)
        Text(scope.key)
    }
}
"""
        good_usage_view = """
struct UsageDailyTrendChart: View {
    private var chartCalendar: Calendar {
        var calendar = Calendar(identifier: .gregorian)
        calendar.timeZone = timeZone
        return calendar
    }
    var body: some View {
        let calendar = chartCalendar
        Chart(points) { point in
            BarMark(x: .value("日期", point.date, unit: .day, calendar: calendar), y: .value("Token", point.totalTokens))
        }
        .environment(\\.calendar, calendar)
        .environment(\\.timeZone, timeZone)
        .chartXAxis {
            AxisMarks(values: .stride(by: .day, count: 5, calendar: calendar)) { _ in }
        }
        .chartYAxis {
            AxisMarks(values: .stride(by: 1000)) { _ in }
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write(repo, "ios/BlackBox/Info-Dev.plist", valid_plist)
            self._write(repo, "ios/BlackBox/Info-Prod.plist", valid_plist)
            self._write(repo, "ios/BlackBox/Chat/ChatView.swift", good_chat_view)
            self._write(repo, "ios/BlackBox/Social/SocialGenerationView.swift", good_social_view)
            self._write(repo, "ios/BlackBox/Profile/UsageView.swift", good_usage_view)
            res_ok = invariants.check_ios_invariants(repo)
            self.assertTrue(self._find_check(res_ok, "ios.chat_draft_logout_fence_and_photo_plist").passed)
            self.assertTrue(self._find_check(res_ok, "ios.social_generation_scope_canonical_server_key").passed)
            self.assertTrue(self._find_check(res_ok, "ios.usage_charts_explicit_calendar_and_timezone").passed)

            # Draft/Plist single fault 1: Info-Dev.plist has key ONLY inside XML comment -> FAIL
            commented_plist = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<plist version="1.0"><dict>'
                "<!-- <key>NSPhotoLibraryAddUsageDescription</key><string>Commented</string> -->"
                "</dict></plist>\n"
            )
            self._write(repo, "ios/BlackBox/Info-Dev.plist", commented_plist)
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.chat_draft_logout_fence_and_photo_plist").passed
            )
            self._write(repo, "ios/BlackBox/Info-Dev.plist", valid_plist)

            # Draft/Plist single fault 2: Info-Prod.plist puts key inside nested <dict> -> FAIL
            nested_plist = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<plist version="1.0"><dict>'
                "<key>NSAppTransportSecurity</key><dict>"
                "<key>NSPhotoLibraryAddUsageDescription</key><string>Nested!</string>"
                "</dict></dict></plist>\n"
            )
            self._write(repo, "ios/BlackBox/Info-Prod.plist", nested_plist)
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.chat_draft_logout_fence_and_photo_plist").passed
            )
            self._write(repo, "ios/BlackBox/Info-Prod.plist", valid_plist)

            # Draft/Plist single fault 3: canPersistDraft omits cacheGeneration -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Chat/ChatView.swift",
                good_chat_view.replace(
                    "return appState.authState == .authenticated && appState.cacheGeneration == expectedGeneration",
                    "return appState.authState == .authenticated",
                ),
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.chat_draft_logout_fence_and_photo_plist").passed
            )

            # Draft/Plist single fault 4: scheduleDraftSave omits post-sleep guard -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Chat/ChatView.swift",
                good_chat_view.replace(
                    "guard appState.authState == .authenticated, appState.cacheGeneration == expectedGeneration else { return }",
                    "",
                ),
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.chat_draft_logout_fence_and_photo_plist").passed
            )
            self._write(repo, "ios/BlackBox/Chat/ChatView.swift", good_chat_view)

            # SocialGenerationScope single fault 1: SocialGenerationScope.init(server: baseURL.absoluteString, ...) -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Moments/MomentsFeedView.swift",
                "let s = SocialGenerationScope.init(server: appState.client.baseURL.absoluteString, userId: u, characterId: c, kind: k)\n",
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.social_generation_scope_canonical_server_key").passed
            )

            # SocialGenerationScope single fault 2: server: rawVar while ServerIdentity.storageKey appears in wrong arg -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Moments/MomentsFeedView.swift",
                "let s = SocialGenerationScope(server: rawHost, userId: ServerIdentity.storageKey(for: url), characterId: c, kind: k)\n",
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.social_generation_scope_canonical_server_key").passed
            )
            (repo / "ios/BlackBox/Moments/MomentsFeedView.swift").unlink()

            # UsageDailyTrendChart single fault 1: chartCalendar omits `.timeZone = timeZone` -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Profile/UsageView.swift",
                good_usage_view.replace("calendar.timeZone = timeZone", ""),
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.usage_charts_explicit_calendar_and_timezone").passed
            )

            # UsageDailyTrendChart single fault 2: BarMark passes calendar: .current instead of chartCalendar -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Profile/UsageView.swift",
                good_usage_view.replace("unit: .day, calendar: calendar", "unit: .day, calendar: .current"),
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.usage_charts_explicit_calendar_and_timezone").passed
            )

            # UsageDailyTrendChart single fault 3: chartXAxis .stride drops calendar: -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Profile/UsageView.swift",
                good_usage_view.replace("count: 5, calendar: calendar", "count: 5"),
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.usage_charts_explicit_calendar_and_timezone").passed
            )

            # UsageDailyTrendChart single fault 4: .environment(\.timeZone, timeZone) dropped -> FAIL
            self._write(
                repo,
                "ios/BlackBox/Profile/UsageView.swift",
                good_usage_view.replace(".environment(\\.timeZone, timeZone)", ""),
            )
            self.assertFalse(
                self._find_check(invariants.check_ios_invariants(repo), "ios.usage_charts_explicit_calendar_and_timezone").passed
            )

    def test_season2_web_admin_task_default_clear_lock_and_dialog_alert_isolated_single_faults(self) -> None:
        good_admin = """
fn admin_model_task_default_detail_for_clear_query() -> &'static str {
    "SELECT defaults.task_type FROM admin_model_task_defaults AS defaults WHERE defaults.task_type = $1 LIMIT 1 FOR UPDATE OF defaults"
}
fn should_audit_task_default_clear(rows_affected: u64) -> bool {
    rows_affected == 1
}
pub async fn clear_admin_model_task_default() {
    let _ = sqlx::query(admin_model_task_default_detail_for_clear_query());
    if should_audit_task_default_clear(deleted.rows_affected()) {
        let _ = sqlx::query(admin_model_task_default_clear_audit_insert_query());
    }
}
"""
        good_tsx = """
export function Section() {
  return (
    <AlertDialogContent>
      {clearError ? <Alert title={t("clearDefaultFailed")} detail={clearError} /> : null}
    </AlertDialogContent>
  );
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write(repo, "rust/crates/api-shell/src/public_api/admin.rs", good_admin)
            self._write(repo, "frontend/src/components/admin/model-task-defaults-section.tsx", good_tsx)
            self.assertTrue(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "web.admin_task_default_clear_lock_and_dialog_alert",
                ).passed
            )

            # Single fault 1: missing FOR UPDATE OF defaults -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/admin.rs",
                good_admin.replace(" FOR UPDATE OF defaults", ""),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "web.admin_task_default_clear_lock_and_dialog_alert",
                ).passed
            )

            # Single fault 2: should_audit_task_default_clear always returns true -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/admin.rs",
                good_admin.replace("rows_affected == 1", "true"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "web.admin_task_default_clear_lock_and_dialog_alert",
                ).passed
            )

            # Single fault 3: clear_admin_model_task_default removes guard call -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/admin.rs",
                good_admin.replace("if should_audit_task_default_clear(deleted.rows_affected())", "if true"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "web.admin_task_default_clear_lock_and_dialog_alert",
                ).passed
            )
            self._write(repo, "rust/crates/api-shell/src/public_api/admin.rs", good_admin)

            # Single fault 4: clearError rendered outside AlertDialogContent -> FAIL
            bad_tsx = """
export function Section() {
  return (
    <div>
      {clearError ? <Alert title={t("clearDefaultFailed")} detail={clearError} /> : null}
      <AlertDialogContent><AlertDialogFooter /></AlertDialogContent>
    </div>
  );
}
"""
            self._write(repo, "frontend/src/components/admin/model-task-defaults-section.tsx", bad_tsx)
            self.assertFalse(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "web.admin_task_default_clear_lock_and_dialog_alert",
                ).passed
            )

    def test_live_debug_hindsight_manual_memory_and_social_fast_wakeup_isolated_single_faults(self) -> None:
        good_memory = """
fn manual_memory_retain_body(content: &str) -> serde_json::Value {
    serde_json::json!({
        "items": [{ "content": content, "metadata": { "source": "manual" } }],
        "async": true
    })
}
pub async fn create_manual_memory() {
    let _ = manual_memory_retain_body("hello");
}
"""
        good_social_worker = """
impl RedisSocialTaskQueue {
    pub async fn receive_blocking(&self, kind: SocialTaskKind, timeout: StdDuration) -> Result<Option<Uuid>, ApiError> {
        let timeout_secs = brpop_timeout_secs(timeout);
        let conn_config = redis::AsyncConnectionConfig::new()
            .set_connection_timeout(BRPOP_CONNECTION_TIMEOUT)
            .set_response_timeout(StdDuration::from_secs_f64(timeout_secs + 5.0));
        let raw: Option<(String, String)> = connection.brpop(self.name(kind), timeout_secs).await?;
        Ok(None)
    }
}
pub async fn notify_task_best_effort(state: &AppState, task: &SocialGenerationTask) {
    if task.status != SocialTaskStatus::Queued { return; }
    notify_queue_best_effort(&queue, task.id, task.kind).await;
}
pub async fn wait_and_consume_once(config: &BackendRuntimeConfig, state: &AppState, kind: SocialTaskKind, wait: StdDuration) -> Result<bool, ApiError> {
    let Some(id) = queue.receive_blocking(kind, wait).await? else { return Ok(false); };
    execute_received_task(state, id).await?;
    Ok(true)
}
"""
        good_runtime = """
async fn run_moments_diary_domain_worker() {
    if !consumed {
        let wait = cadence.idle_wait(Instant::now());
        if let Err(error) = crate::social_worker::wait_and_consume_once(config, &state, social_kind, wait).await {
            if error.status == axum::http::StatusCode::SERVICE_UNAVAILABLE {
                tokio::time::sleep(wait.min(Duration::from_secs(1))).await;
            }
        }
    }
}
"""
        good_diary = "pub async fn generate_diary() { tx.commit().await?; crate::social_worker::notify_task_best_effort(&state, &task).await; }"
        good_moments = (
            "pub async fn generate_moment() { tx.commit().await?; crate::social_worker::notify_task_best_effort(&state, &task).await; }\n"
            "pub async fn comment_on_moment() { tx.commit().await?; crate::social_worker::notify_task_best_effort(&state, &task).await; }\n"
        )
        good_social_api = "pub async fn retry_social_task() { let task = social_tasks::retry_task(pool).await?; crate::social_worker::notify_task_best_effort(&state, &task).await; }"
        good_scheduler = """
pub async fn run() {
    if result.decision == "created" && result.notify_queued {
        crate::social_worker::notify_queue_best_effort(queue, task_id, result.kind).await;
    }
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._write(repo, "rust/crates/api-shell/src/public_api/memory.rs", good_memory)
            self._write(repo, "rust/crates/api-shell/src/social_worker.rs", good_social_worker)
            self._write(repo, "rust/crates/api-shell/src/backend_runtime.rs", good_runtime)
            self._write(repo, "rust/crates/api-shell/src/public_api/diary.rs", good_diary)
            self._write(repo, "rust/crates/api-shell/src/public_api/moments.rs", good_moments)
            self._write(repo, "rust/crates/api-shell/src/public_api/social.rs", good_social_api)
            self._write(repo, "rust/crates/api-shell/src/social_scheduler.rs", good_scheduler)

            self.assertTrue(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_hindsight_manual_memory_no_append_without_doc_id",
                ).passed
            )
            self.assertTrue(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_worker_fast_wakeup",
                ).passed
            )

            # Fault 1a: Hindsight manual memory reintroduces update_mode with null document_id -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/memory.rs",
                good_memory.replace('"metadata":', '"document_id": null, "update_mode": "append", "metadata":'),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_hindsight_manual_memory_no_append_without_doc_id",
                ).passed
            )
            # Fault 1b: create_manual_memory bypasses manual_memory_retain_body -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/memory.rs",
                good_memory.replace('manual_memory_retain_body("hello")', 'serde_json::json!({})'),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_hindsight_manual_memory_no_append_without_doc_id",
                ).passed
            )
            self._write(repo, "rust/crates/api-shell/src/public_api/memory.rs", good_memory)

            # Fault 2a: BRPOP uses literal 0 (infinite block) instead of timeout_secs -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_worker.rs",
                good_social_worker.replace(".brpop(self.name(kind), timeout_secs)", ".brpop(self.name(kind), 0.0)"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_worker_fast_wakeup",
                ).passed
            )
            # Fault 2b: wait_and_consume_once discards popped id without execute_received_task -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_worker.rs",
                good_social_worker.replace("execute_received_task(state, id).await?;", ""),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_worker_fast_wakeup",
                ).passed
            )
            self._write(repo, "rust/crates/api-shell/src/social_worker.rs", good_social_worker)

            # Fault 3: worker drops SERVICE_UNAVAILABLE fallback -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/backend_runtime.rs",
                good_runtime.replace("SERVICE_UNAVAILABLE", "INTERNAL_SERVER_ERROR"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_worker_fast_wakeup",
                ).passed
            )
            self._write(repo, "rust/crates/api-shell/src/backend_runtime.rs", good_runtime)

            # Fault 4: diary handler notifies BEFORE tx.commit() -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/public_api/diary.rs",
                "pub async fn generate_diary() { crate::social_worker::notify_task_best_effort(&state, &task).await; tx.commit().await?; }",
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_worker_fast_wakeup",
                ).passed
            )
            self._write(repo, "rust/crates/api-shell/src/public_api/diary.rs", good_diary)

            # Fault 5: scheduler calls notify_queue_best_effort outside created+notify_queued guard -> FAIL
            self._write(
                repo,
                "rust/crates/api-shell/src/social_scheduler.rs",
                'pub async fn run() { if result.decision == "created" && result.notify_queued {} crate::social_worker::notify_queue_best_effort(queue, task_id, result.kind).await; }',
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_rust_security_and_reliability(repo),
                    "reliability.rust_social_worker_fast_wakeup",
                ).passed
            )

    def test_hindsight_compose_version_and_python_healthcheck_invariant_catches_drift_and_curl(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            good_rs = 'const DEFAULT_HINDSIGHT_VERSION: &str = "1.3.3";\n'
            good_compose = (
                "services:\n"
                "  hindsight:\n"
                "    image: ghcr.io/vectorize-io/hindsight:1.3.3-slim\n"
                "    healthcheck:\n"
                '      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.build_opener(urllib.request.ProxyHandler({})).open(\'http://127.0.0.1:8888/health\', timeout=4).read()"]\n'
            )
            self._write(repo, "rust/crates/api-shell/src/hindsight.rs", good_rs)
            self._write(repo, "docker-compose.yml", good_compose)
            self._write(repo, "docker-compose.dev.yml", good_compose)

            # Baseline: synced version + proxy-bypassing Python healthcheck -> PASS
            self.assertTrue(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "infra.compose_hindsight_version_and_python_healthcheck",
                ).passed
            )

            # Fault 1: compose drifts to older image tag -> FAIL
            self._write(
                repo,
                "docker-compose.yml",
                good_compose.replace("1.3.3-slim", "0.9.1-slim"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "infra.compose_hindsight_version_and_python_healthcheck",
                ).passed
            )
            self._write(repo, "docker-compose.yml", good_compose)

            # Fault 2: dev compose reintroduces curl healthcheck -> FAIL
            self._write(
                repo,
                "docker-compose.dev.yml",
                "services:\n"
                "  hindsight:\n"
                "    image: ghcr.io/vectorize-io/hindsight:1.3.3-slim\n"
                "    healthcheck:\n"
                '      test: ["CMD", "curl", "-fsS", "http://localhost:8888/health"]\n',
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "infra.compose_hindsight_version_and_python_healthcheck",
                ).passed
            )

            # Fault 3: disable: true inside healthcheck -> FAIL
            self._write(
                repo,
                "docker-compose.dev.yml",
                good_compose + "      disable: true\n",
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "infra.compose_hindsight_version_and_python_healthcheck",
                ).passed
            )

            # Fault 4: /health/live (liveness-only, no DB check) -> FAIL
            self._write(
                repo,
                "docker-compose.dev.yml",
                good_compose.replace("/health", "/health/live"),
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "infra.compose_hindsight_version_and_python_healthcheck",
                ).passed
            )

            # Fault 5: missing ProxyHandler({}) -> FAIL
            self._write(
                repo,
                "docker-compose.dev.yml",
                "services:\n"
                "  hindsight:\n"
                "    image: ghcr.io/vectorize-io/hindsight:1.3.3-slim\n"
                "    healthcheck:\n"
                '      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen(\'http://127.0.0.1:8888/health\').read()"]\n',
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "infra.compose_hindsight_version_and_python_healthcheck",
                ).passed
            )

            # Fault 6: commented-out python/ProxyHandler bypass with CMD true -> FAIL
            self._write(
                repo,
                "docker-compose.dev.yml",
                "services:\n"
                "  hindsight:\n"
                "    image: ghcr.io/vectorize-io/hindsight:1.3.3-slim\n"
                "    healthcheck:\n"
                "      # python http://127.0.0.1:8888/health ProxyHandler({})\n"
                '      test: ["CMD", "true"]\n',
            )
            self.assertFalse(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "infra.compose_hindsight_version_and_python_healthcheck",
                ).passed
            )

            # Positive edge case: quoted image + comment mentioning curl/wget + YAML block-sequence - python -> PASS
            self._write(
                repo,
                "docker-compose.dev.yml",
                "services:\n"
                "  hindsight:\n"
                '    image: "ghcr.io/vectorize-io/hindsight:1.3.3-slim" # pinned\n'
                "    healthcheck: # curl and wget removed in 1.x-slim\n"
                "      test:\n"
                "        - CMD\n"
                "        - python3\n"
                "        - -c\n"
                "        - \"import urllib.request; urllib.request.build_opener(urllib.request.ProxyHandler({})).open('http://127.0.0.1:8888/health/ready', timeout=3).read()\"\n",
            )
            self.assertTrue(
                self._find_check(
                    invariants.check_web_and_infra_invariants(repo),
                    "infra.compose_hindsight_version_and_python_healthcheck",
                ).passed
            )


if __name__ == "__main__":
    unittest.main()
