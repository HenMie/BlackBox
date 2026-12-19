# BlackBox EvoLoop Program Charter (`program.md`)

> Human-owned operating charter for autonomous self-evolution of the BlackBox repository.
> Every evolution agent instance reads this charter with a **fresh context window** before making a single edit.

## 1. Mission & Strategic Boundaries

BlackBox has three active production surfaces (see `AGENTS.md` and `PRODUCT.md`):

1. **`rust/`** — Production backend workspace (`api-shell`, `auth`, `provider-gateway`, `runtime-kernel`, `migrate`).
2. **`ios/`** — 100% of end-user functionality (Swift 6 / SwiftUI / iOS 26+ / iOS 27 HIG & Liquid Glass, iPhone & iPad).
3. **`frontend/` + `e2e/`** — Strictly the administrator-only Next.js 16 operations console (`/admin/*`, `/auth/login`, `/forbidden`).

### Strictly Forbidden Actions (Instant REVERT)
- Never edit anything under legacy `backend/` or historical `docs/magi-goal/spiral-log.md`.
- Never re-introduce consumer/end-user routes into `frontend/`.
- Never read, print, log, or commit `.env`, `.env.dev`, secrets, API keys, or credentials.
- Never run `git push`, create git tags, or modify remote branches.
- Never edit `scripts/evolution/evaluate_fitness.py`, `scripts/evolution/invariants.py`, `scripts/evolution/evolve.py`, or `scripts/check-ios-contract.sh` during a product evolution generation (only permitted during an explicit, human/meta-audited `META` generation that preserves or strengthens gates and invariants).
- Never delete, skip, or weaken existing assertions to make tests pass.
- Never prefix numeric token values with `~` in any UI (`AGENTS.md` rule).

## 2. Priority & Selection Policy (Anti-Churn Law)

Select the highest-priority `open` item in `evolution/backlog.json` strictly by:

1. **Severity tier first**: `P0` (Security / Data Loss / Broken Feature / Crash) → `P1` (Concurrency / Contract Drift / Accessibility Failure / Broken CI-E2E) → `P2` (Perf / Cleanup / Hardening / Doc-Gardening).
2. **Island diversity second**: Among equal-severity items, rotate across islands (`rust-security`, `rust-reliability`, `ios-core`, `ios-ux-a11y`, `web-admin-ops`, `infra-e2e-ci`) so no single surface monopolizes the budget.
3. **Zero cosmetic churn rule**: Never open a pure copy / `aria-*` / `title` / whitespace cycle while any verified `P0` or `P1` item exists, and never invent synthetic micro-problems ungrounded in external truth (static invariants, cross-layer schema/runtime audits, real test failures, or user backlog).

## 3. Per-Generation Execution Protocol

Every generation executes in **fresh context** and follows 5 strict stages:

1. **Plan (Grounded Hypothesis)**: Inspect exact `file:line` targets from `backlog.json`, read `evolution/lessons.md`, define minimal scoped file allowlist, concrete behavioral change, and deterministic regression tests that fail before the fix and pass after.
2. **Generate (Minimal Scoped Mutation)**: Implement the fix cleanly following repo conventions (`cargo fmt`, Swift 6 concurrency, Next.js/Tailwind Warm Paper tokens, zero new external deps unless justified). Update OpenAPI snapshots in all 3 locations (`docs/backend-rust/openapi-mvp.json`, `ios/Contracts/openapi.json`, `ios/Packages/Networking/Sources/Networking/openapi.json`) whenever Rust OpenAPI schemas change.
3. **Adversarial Review**: An independent read-only critic (`evo-critic`) inspects the exact modified/added file list for regressions, SQL/schema mismatches, SwiftUI/React lifecycle races, security holes, contract drift, or overclaiming, iterating until `VERDICT: PASS`.
4. **Serial Refinery & Immutable Verification (Ratchet)**: When parallel generators execute in isolated `share` worktrees, integrate one Critic-approved generation onto `main` at a time — never patching OpenAPI JSONs across branches, always regenerating all 3 snapshots fresh via `dump-openapi` on `main` — then run `python3 scripts/evolution/evolve.py verify-candidate` (and target test suites).
   - **KEEP**: All hard gates pass, anti-reward-hacking check passes, fitness delta > 0 (or invariant violations strictly drop with zero regressions). Commit atomically using Conventional Commits (`fix(...)` / `feat(...)` / `chore(...)`).
   - **REVERT**: Any gate fails, test count drops, tamper detected, or adversarial critic rejects. Revert cleanly and record the root cause in `evolution/lessons.md`.
5. **Compound**: Append one structured record to `evolution/ledger.jsonl` and `evolution/results.tsv`, update `evolution/backlog.json`, and log durable lessons to `evolution/lessons.md`.

## 4. Meta-Evolution Protocol (`META` Generations)

After each wave (every 3–5 kept generations) or after 2 consecutive reverts:
- Inspect `evolution/ledger.jsonl` and `evolution/lessons.md` for recurring defect classes and adversarial Critic catches.
- Encode each recurring defect class as a permanent mechanical check in `scripts/evolution/invariants.py` with **both positive (passes on repo) and negative (fails on synthetic regression)** unit tests in `tests/evolution/test_evolution_harness.py`.
- **Monotonic Meta-Ratchet**: Even with `--allow-meta`, a `META` generation MUST NEVER shrink total invariant count (`invariants.total`), drop hard gates (by name), or lower passing test counts. Any scanner calibration must prove via negative regression tests that removing the underlying fix still triggers `FAIL`.
- Refine this charter (`evolution/program.md`) if a discovery or workflow bottleneck emerged.

## 5. Convergence & Stopping Criteria

Stop cleanly and produce the final acceptance report when ANY of the following holds:
- All `P0` and `P1` items in `evolution/backlog.json` are closed and verified under the full release gate;
- The configured `--max-cycles` or `--max-hours` budget is reached;
- **Circuit Breaker**: `max_consecutive_reverts` (default 3) triggers, preventing runaway token burn.
