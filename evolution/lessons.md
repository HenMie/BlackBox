# BlackBox EvoLoop — Institutional Lessons (`lessons.md`)

> Compound Engineering knowledge store. Updated after every wave, revert, adversarial catch, or meta-evolution generation so future fresh-context agents inherit verified operational truth instead of repeating mistakes.

## Seed Lessons (Baseline Gen 0 — 2026-12-12)

### L-001: Why July 2026's `MAGI Spiral` Devolved into Churn
- **Observed**: `docs/magi-goal/spiral-log.md` ran 695 cycles (606 commits in 6 days), of which 87.9% were consumer-web UI cycles and 68.6% were `aria-*`/`title`/`label`/copy micro-tweaks—nearly all later deleted on 2026-12-11—while 41 real defects (10 P0, 23 P1, 8 P2) across Rust, iOS, Web Admin, and Infra survived untouched.
- **Rule**: Never allow cosmetic micro-cycles while P0/P1 defects exist; ground every backlog item in external evidence (cross-layer schema/runtime diff, static invariant violation, live test failure, or security audit).

### L-002: Mocked Frontend Tests Hide Cross-Layer Contract Failures
- **Observed**: Frontend Vitest passed 119/119 while `/admin/errors` sent raw `YYYY-MM-DD` to a Rust Axum `Option<DateTime<Utc>>` query parameter (100% HTTP 400 in production).
- **Rule**: Whenever editing API request/response serialization or query formatting on Frontend or iOS, cross-check the exact Rust handler struct in `rust/crates/api-shell/src/public_api/` and `docs/backend-rust/openapi-mvp.json`.

### L-003: Local Shell `HTTP_PROXY` Breaks Loopback `reqwest` Tests Without `.no_proxy()`
- **Observed**: On macOS dev shells with `HTTP_PROXY=http://127.0.0.1:...`, `hindsight::tests` failed with `400 Direct IP access is not allowed` because `HttpHindsightClient` constructed `reqwest::Client::new()` without `.no_proxy()` for loopback hosts (unlike `tests/bark_http.rs`).
- **Rule**: Internal/loopback HTTP clients (or clients targeting loopback hosts) must bypass ambient HTTP proxies and always configure explicit connect + request timeouts.

### L-004: Explicit JSON `null` vs Omitted Field in PATCH Endpoints
- **Observed**: Both iOS (`BarkSettingsView` / `BlackBoxClient.updateMe`) and Web Admin (`ModelProvidersWorkspace` capabilities & `base_url`) suffered from the same bug class: omitting a field during PATCH leaves the old value permanently stuck on the server.
- **Rule**: Any clearable field in a PATCH API must distinguish absent (leave unchanged) from explicit `null` (clear), with round-trip tests covering `set → clear → verify cleared`.

### L-005: Three-Way OpenAPI Synchronization Invariant
- **Observed**: `make check-ios-contract` enforces structural equality across `docs/backend-rust/openapi-mvp.json`, `ios/Contracts/openapi.json`, and `ios/Packages/Networking/Sources/Networking/openapi.json`.
- **Rule**: Keep all 3 snapshots synchronized in the same atomic commit whenever Rust OpenAPI annotations or DTO schemas change.

### L-006: `blackbox-migrate` Embeds Migrations at Compile Time
- **Observed**: Per `AGENTS.md`, `sqlx::migrate!` embeds migration files at compile time.
- **Rule**: If adding a SQLx migration, run `touch rust/crates/migrate/src/main.rs` before `make dev-migrate`.

### L-007: Centralize Security Validators & Enforce Mixed-Owner Preflight (Gen 2 Critic Catch) (2026-12-12T05:25:18+08:00)
- **Observed**: Initial Gen 2 duplicated path hygiene guards across callers while leaving shared `validate_media_upload_same_user_storage_path` weaker than callers, and missed mixed-owner `media_assets` when `data.json` omitted `user`.
- **Rule**: Always harden the single shared security validator at its root so every caller (`serve_media_file`, `delete_media_upload`, `stickers::auto_tag`, `restore_archive`) automatically inherits identical guarantees.

### L-008: Never Cancel a Self-Referencing Task Reference & Pair Client Null-Clear with Server Double-Option (Gen 6 Critic Catch) (2026-12-12T06:41:00+08:00)
- **Observed**: In `ChatStore.scheduleCancelFallback`, leaving `self.cancelFallbackTask` populated while awaiting `reconcileCancelledRun` caused `cancelFallbackTask?.cancel()` to cancel its own executing Task right before `refreshFromNetwork()` and `drainQueueIfNeeded()`. Separately, iOS encoding `"bark_url": null` had no effect until Rust `auth.rs` `UserUpdate.bark_url` was upgraded from `Option<String>` to `Option<Option<String>>`.
- **Rule**: Always nil out stored `Task` handles at the start of their own callback before invoking cleanup methods that cancel that handle; always verify explicit-null clearing end-to-end across both client serializer and Rust serde handler.

### L-009: Never Mutate a SwiftUI `.task(id:)` Key Before `await` & Always Fence Error Paths (Gen 7–8 Critic Catches) (2026-12-12T07:38:00+08:00)
- **Observed**: Clearing `appState.pendingDeepLink = nil` inside `.task(id: appState.pendingDeepLink)` before awaiting `loadCharacters()` caused SwiftUI to cancel the running task at the first suspension point and wedge concurrent `DiscoverStore` loads. Similarly, `ChatStore.loadEarlierIfNeeded()` fenced its success and `defer` blocks by generation/owner while omitting the fence in its `catch` blocks.
- **Rule**: Consume one-shot `@Observable` deep links via `.onChange(of: ..., initial: true)` launching a lifecycle-managed `Task` (never `.task(id:)` when clearing the key before `await`), coalesce concurrent store loads, and fence EVERY exit path (success, `defer`, AND all `catch` blocks) by generation and `ownerUserId`.

### L-010: Fence Browser Session Mutations, Web Locks Fallback, and Ref Cleanup by `sessionEpoch` (Gen 11 Critic Catch) (2026-12-12T08:50:00+08:00)
- **Observed**: In Web Admin, `navigator.locks.request` can throw `SecurityError` in opaque origins/iframes; `logoutAllSessions()` reading `getRefreshToken()` and calling `clearTokens()` without capturing `sessionEpoch` could revoke/wipe a newly established cross-tab admin session; and releasing `importingModelKeysRef` outside `sessionGeneration === sessionGenerationRef.current` could unlock a newer session's active import.
- **Rule**: Guard Web Locks with pre-entry fallback (`entered` flag so task errors are never swallowed), capture `sessionEpoch` before async logout/refresh calls and use `clearTokensForSession(sessionEpoch)`, verify JWT `sub` on cross-tab token reuse, and gate ALL `finally` ref/state cleanups behind `sessionGeneration`.

### L-011: Non-Root Container Images Must Pair with Bind-Mount Ownership Init on Linux Hosts (Gen 12 Critic Catch) (2026-12-12T09:10:00+08:00)
- **Observed**: Switching `Dockerfile`'s `rust-runtime` to `USER blackbox` (`10001:10001`) passed named-volume smoke tests (`docker-compose.smoke.yml`) because Docker seeds named volumes from image ownership, but would fail with `EACCES` on Linux production `docker-compose.yml` host bind mounts (`./storage:/app/storage`).
- **Rule**: Whenever introducing a non-root container `USER`, audit every host bind mount in production `docker-compose.yml` and pair it with a dedicated one-shot ownership init container (`service_completed_successfully`) so both fresh and upgraded Linux hosts remain writable.

### L-012: Meta-Harness v1.1 — Adversarial Critic Catch Rate & Monotonic Invariant Ratchet (Gen 13 Meta-Evolution) (2026-12-12T09:25:00+08:00)
- **Observed**: Across the full 13-generation campaign (Gen 1–13), the decoupled read-only `evo-critic` returned `REJECT` on **8 of 13 generations** (Gen 2, 6, 7, 8, 9, 11, 12, and Gen 13 itself across 2 review rounds), intercepting real defects that passed compilers and existing tests — including duplicated security checks, self-cancelling `Task` handles, unfenced error paths, `.task(id:)` cancellation, gesture shadowing, mixed-prose 4xx leaks, Web Locks `SecurityError` / `sessionEpoch` races, non-root bind-mount `EACCES`, Rust `#[serde(default, deserialize_with)]` double-option requirements, hard-gate name-swap loopholes, and Rust `\`-continued multiline string quote-parity inversion in regex comment strippers.
- **Rule**: Distill high-severity Critic catches into permanent mechanical invariants (34 → 40), wire `tests/infra` into the immutable fitness evaluator, protect all 4 harness/verifier scripts in `PROTECTED_VERIFIER_FILES`, enforce unconditional monotonic `invariant_count_shrank` + `hard_gate_removed` (by name) ratchets, strip comments safely across Rust multiline/raw strings, and pair every calibrated or newly promoted invariant with positive + negative synthetic regression tests.
