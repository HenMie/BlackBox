# BlackBox EvoLoop — Autonomous Self-Evolution Report

- **Generated**: `2026-12-20T00:41:13+08:00`
- **Generations Logged**: `15` (`BASELINE`: 1, `KEEP`: 13, `META`: 1, `REVERT`: 0)
- **Fitness Trajectory**: `293.13` → **`903.22`** / `1000.00` (**`+610.09`**)
- **Mechanical Invariants**: **`40/40`** passing (`P0=0`, `P1=0`, `P2=0`)
- **Backlog Closure**: **`14/21`** verified closed (7 remaining)

## Generation Ledger

| Gen | Target | Island | Verdict | Score | Delta | Invariants | Tests | Commit | Summary |
|---:|---|---|---|---:|---:|---|---:|---|---|
| 0 | `BASELINE` | `all` | **BASELINE** | 293.13 | +0.00 | 3/34 | 680 | `c85e64ba` | Initial Gen 0 baseline before EvoLoop practice (3/34 invariants, 680 passed / 2 failed tests) |
| 1 | `EVO-RUST-02` | `rust-security` | **KEEP** | 337.26 | +44.13 | 8/34 | 737 | `56e8a294` | Hardened provider SSRF (IPv4-mapped IPv6/.local/.localhost), moved Gemini probe key to header + redaction, disabled Bark redirects + 502 mapping, bounded Hindsight timeouts/wait + resource_id validation, audited legacy preset decrypt |
| 2 | `EVO-RUST-01` | `rust-security` | **KEEP** | 390.05 | +52.79 | 11/34 | 746 | `b366bcc6` | Enforced same-user storage_key confinement across restore/import, media::serve_media_file, and stickers::auto_tag (bounded reads, symlink/traversal rejection); refined via Adversarial Critic catch |
| 3 | `EVO-RUST-04` | `rust-reliability` | **KEEP** | 602.34 | +212.29 | 13/34 | 765 | `72a84792` | Raised /conversations/{id}/import DefaultBodyLimit to 51 MiB with pre-body ownership check, bounded SseDecoder to 16 MiB, wired OpenAiCompatLiteLlm + Claude checked_add, sanitized sqlx/redis ApiErrors, made exp_to_utc panic-free, fixed loopback test proxy |
| 4 | `EVO-RUST-03` | `rust-reliability` | **KEEP** | 625.75 | +23.41 | 14/34 | 773 | `75a43fc1` | Fixed daily backup cron lock key to deterministic UTC midnight with 25h default TTL, bounded daemon iteration_summaries to O(1), and reused/closed PgPool cleanly |
| 5 | `EVO-RUST-05` | `rust-reliability` | **KEEP** | 662.28 | +36.53 | 15/34 | 781 | `77f7b460` | Wired shared restore_hindsight_bank_archives into async /data/restore, enforced BoundedGzipReader & entry/byte decompression bomb caps across restore_archive, removed dead empty rust/crates/memory-rag |
| 6 | `EVO-IOS-01` | `ios-core` | **KEEP** | 702.27 | +39.99 | 18/34 | 783 | `632fba35` | Retain UsageStore via @State; fix ChatStore cancel fallback self-cancellation, lifecycle race, and FIFO queue drain; add explicit bark_url: null clearing end-to-end across iOS/OpenAPI/Rust auth.rs; isolate secondary profile edits and reorder default-identity save to prevent 422 split-brain (Critic REJECT->PASS; 248/248 iOS BlackBoxTests + 34/34 Networking SPM + 625/625 Rust tests). |
| 7 | `EVO-IOS-02` | `ios-core` | **KEEP** | 746.21 | +43.94 | 20/34 | 783 | `4640ff46` | Moved Backup/ChatImport file I/O off MainActor; hardened BackupStore export filename sanitization & temp-dir containment; added ChatTree.activePath cycle guards; fenced pagination & ChatStore.loadEarlierIfNeeded catch blocks by generation/owner; serialized switchBranch sync tasks & eliminated force unwraps; surfaced Keychain clear error on signOutLocally (Critic REJECT->PASS; 261/261 iOS BlackBoxTests, 0 warnings). |
| 8 | `EVO-IOS-03` | `ios-core` | **KEEP** | 772.54 | +26.33 | 20/34 | 783 | `01313e36` | Surfaced & searched custom conversation titles; fixed Discover deep-link .task(id:) self-cancellation via .onChange + coalesced DiscoverStore refresh & Moments characterId routing; fixed ConversationListStore delete cascade with strict ownerUserId scoping & rollback; wired CharacterDetailView onCharacterDeleted; fixed ChatView haptic, ConversationTimeFormatter/UsageView timeZone, disabled preset filtering, and secondary identity display (Critic REJECT->PASS; 277/277 iOS BlackBoxTests, 0 warnings). |
| 9 | `EVO-IOS-04` | `ios-ux-a11y` | **KEEP** | 812.53 | +39.99 | 23/34 | 785 | `b00ae8e2` | Aligned MomentCardTextMetrics lineSpacing & fixed vertical clipping; synced SocialAcceptanceTests pickerWheels & restored StreamingAcceptanceTests contrast/textClipped audits; hardened FullscreenImageView Reduce Transparency/Motion, retry UI & double-tap gesture order; achieved >9:1 WCAG AA contrast on BBAvatar & glass-compatible BBEmptyState; added Dynamic Type sheet detents; localized English 4xx APIErrors with mixed-prose guard and mapped 401 auth_session_expired to .unauthenticated (Critic REJECT->PASS; DesignSystem 3/3, Networking 36/36, BlackBoxTests 282/282, 8/8 iOS invariants PASS). |
| 10 | `EVO-WEB-01` | `web-admin-ops` | **KEEP** | 837.32 | +24.79 | 24/34 | 801 | `0e0b66a7` | Formatted Admin Error Logs dates as RFC3339 UTC bounds with rollover & inverted-range checks; validated Admin Audit Logs admin_id UUIDs with row click-to-filter/copy & model_preset.decrypt i18n; preserved provider & preset is_valid on non-connection edits and added explicit base_url & capability null clearing across Rust admin_model_providers.rs and ModelProvidersWorkspace plus positive-integer max_output_tokens validation (Critic PASS first-shot; 801 standard tests passed, 0 P0 invariants failing). |
| 11 | `EVO-WEB-02` | `web-admin-ops` | **KEEP** | 895.04 | +57.72 | 27/34 | 829 | `533d116e` | Hardened logoutAllSessions with 401 refresh, sessionEpoch isolation & fallback refresh revocation; hardened cross-tab token refresh with SecurityError-safe Web Locks, superseded retry & JWT sub guard; added ModelProvidersWorkspace registerSessionReset, decrypt/import sessionGeneration guards & presetsLoading/Error forwarding; unified isHindsightHealthy; pruned dead exports & all 6 orphan i18n keys (Critic REJECT->PASS; Vitest 158/158, Next.js build exit 0, 4/4 Web Admin invariants PASS). |
| 12 | `EVO-INFRA-01` | `infra-e2e-ci` | **KEEP** | 952.33 | +57.29 | 32/34 | 829 | `904b189e` | Fixed Playwright make target (dev-api), strict-mode table locator & unmaskable cleanup try/catch, and global regex replace; trimmed .dockerignore context; added ESLint + tsc + infra unit tests to CI; hardened non-root Dockerfile + production blackbox-storage-init bind-mount ownership init, Nginx security headers/dynamic resolver/WebSocket map & trailing-slash stripping, loopback-only docker-compose.dev.yml ports, and updated frontend/README.md & scripts/AGENTS.md (Critic REJECT->PASS; 32/34 invariants, 5/5 infra invariants PASS, 12/12 tests/infra PASS). |
| 13 | `EVO-META-01` | `meta-harness` | **META** | 986.67 | +34.34 | 40/40 | 849 | `bc59fd01` | Calibrated 2 Rust scanners with multiline/raw-string-safe comment stripping and numeric limit checks, promoted 6 Wave 1-3 Critic catches to 40/40 permanent invariants, wired tests/infra (12 tests) as a permanent hard gate in evaluate_fitness.py, protected all 4 harness/verifier files, and enforced unconditional invariant-count & hard-gate name-set monotonic ratchets (Critic REJECT->PASS across 2 rounds; 40/40 invariants PASS, 849/849 standard tests, 13/13 backlog closed). |
| 14 | `EVO-S2-01` | `rust-reliability` | **KEEP** | 903.22 | -83.45 | 40/40 | 867 | `32993a2e` | Fixed P0 social_notifications t.job_id SQL join (verified via live Postgres EXPLAIN), wired all 8 extended sampling/reasoning params into social generation & effective_config with Gemini reasoning_budget protection, added backend 5xx error_logs capture + ios/web error-report source, and added trimmed admin username audit logging; XHigh Critic caught 3 blockers fixed before merge. |

## Backlog Status

| ID | Severity | Island | Status | Gen | Commit | Title |
|---|---|---|---|---:|---|---|
| `EVO-RUST-01` | `P0` | `rust-security` | **done** | 2 | `b366bcc6` | Enforce same-user storage_key confinement on restore/import, media serve, and sticker auto-tag |
| `EVO-RUST-02` | `P0` | `rust-security` | **done** | 1 | `56e8a294` | Harden SSRF checks, disable redirects/add timeouts on Bark & Hindsight, stop Gemini key leakage in errors, audit legacy preset decrypt |
| `EVO-RUST-03` | `P0` | `rust-reliability` | **done** | 4 | `75a43fc1` | Fix backup cron distributed lock key (prevent 1440 backups/day) and unbounded iteration_summaries memory leak |
| `EVO-RUST-04` | `P1` | `rust-reliability` | **done** | 3 | `72a84792` | Fix chat import >2 MiB body limit, bound SSE frame decoder, fix openai_compat_litellm & Claude checked_add, sanitize SQLx/Redis errors |
| `EVO-RUST-05` | `P1` | `rust-reliability` | **done** | 5 | `77f7b460` | Restore Hindsight banks in async /data/restore, add archive decompression bomb limits, remove dead empty memory-rag crate |
| `EVO-IOS-01` | `P0` | `ios-core` | **done** | 6 | `632fba35` | Fix UsageView stuck loading skeleton, ChatStore cancel-reconcile queue trap, Bark URL clear privacy bug, and secondary-identity username overwrite |
| `EVO-IOS-02` | `P0` | `ios-core` | **done** | 7 | `4640ff46` | Move Backup/ChatImport file reads off MainActor, sanitize export temp filenames, guard ChatTree cycles, fence pagination & branch sync races |
| `EVO-IOS-03` | `P1` | `ios-core` | **done** | 8 | `01313e36` | Surface renamed conversation titles, fix Discover stale cache & Moments deep link characterId, fix conversation delete cleanup & haptics/timezone |
| `EVO-IOS-04` | `P1` | `ios-ux-a11y` | **done** | 9 | `b00ae8e2` | Resolve Moments iPhone textClipped residual, fix SocialAcceptanceTests month picker, fix FullscreenImageView Reduce Transparency & BBAvatar WCAG AA contrast, localize English 4xx errors |
| `EVO-WEB-01` | `P0` | `web-admin-ops` | **done** | 10 | `0e0b66a7` | Fix Admin Error Logs HTTP 400 date filter, Audit admin_id filter validation, provider PATCH invalidation & base_url/capabilities clearing |
| `EVO-WEB-02` | `P1` | `web-admin-ops` | **done** | 11 | `533d116e` | Harden Admin logoutAllSessions, cross-tab token refresh, ModelProvidersWorkspace secret/session isolation, Hindsight health parity & i18n/dead-code cleanup |
| `EVO-INFRA-01` | `P1` | `infra-e2e-ci` | **done** | 12 | `904b189e` | Repair E2E config & strict-mode locator, trim 33.5GB .dockerignore context, harden Dockerfile/Nginx/Compose/CI, and garden stale docs |
| `EVO-META-01` | `P1` | `meta-harness` | **done** | 13 | `bc59fd01` | Meta-Harness Evolution: promote Wave 1-3 root causes into permanent invariants, verify isolated-worktree autonomous KEEP/REVERT/anti-gaming loop, and run live Postgres-backed backend tests |
| `EVO-S2-01` | `P0` | `rust-reliability` | **done** | 14 | `32993a2e` | Season 2 Backend Reliability & Observability: fix P0 social_notifications t.job_id worker crasher, wire 8 extended social sampling params, record backend 5xx & iOS error-report source, and audit admin username edits |
| `EVO-S2-02` | `P0` | `ios-core` | **open** | - | - | Season 2 iOS Chat Craft Polish: persistent per-conversation drafts with list preview, non-destructive refresh merging, ScrollViewReader + floating jump-to-bottom pill, Markdown assistant bubbles, zoomable fullscreen pan/save/share, generation_config preservation on model switch, and Chat-to-CharacterDetail nav & avatar sync |
| `EVO-S2-03` | `P0` | `ios-core` | **open** | - | - | Season 2 Feature #1 — Server-Side Chat Search, Message Bookmarks (Keepsakes), Conversation Archiving, Single-Chat Export, In-Place Edit & Per-Chat Quick Tuning |
| `EVO-S2-04` | `P0` | `ios-core` | **open** | - | - | Season 2 Feature #2 — Transparent Memory 2.0: Mental Models ('TA 眼中的我'), Semantic Recall/Reflect ('问问 TA 记得什么'), Source/Type Filter Ribbon, Forgotten-Memory Restore Bin, and Real Async Operation Polling |
| `EVO-S2-05` | `P1` | `ios-ux-a11y` | **open** | - | - | Season 2 Feature #3 — Two-Way Moments (User-Authored Moments + Media Grid Rendering + Delete), Plus Diary/Calendar Experience Polish & Upcoming Anniversary Countdown |
| `EVO-S2-06` | `P1` | `ios-ux-a11y` | **open** | - | - | Season 2 Profile, Usage Trend Chart, Media Gallery, Display Settings, Vision Model & Multi-Identity Polish |
| `EVO-S2-07` | `P1` | `web-admin-ops` | **open** | - | - | Season 2 Web Admin Operations Upgrade: Platform Usage & Pipeline Health Overview, User Diagnostics Drawer & Force Logout, Provider Dual-Channel Status / Delete Impact / Capabilities Parity, and Deep Error/Audit Log Triage |
| `EVO-S2-08` | `P1` | `meta-harness` | **open** | - | - | Season 2 Meta-Harness v1.2 Consolidation: promote Season 2 product & reliability invariants (40 -> 48+), live Postgres migration & test verification, and full multi-platform release gate |

## Current Invariant Matrix

| Status | Severity | Island | Invariant | Summary |
|---|---|---|---|---|
| **PASS** | `P0` | `web-admin-ops` | `platform.admin_only_web_routes` | frontend/src/app contains strictly admin/auth/system routes (zero consumer routes) |
| **PASS** | `P0` | `infra-e2e-ci` | `platform.openapi_three_way_sync` | OpenAPI snapshots match structurally across docs, ios/Contracts, and Networking SPM |
| **PASS** | `P2` | `ios-ux-a11y` | `platform.no_tilde_token_prefix` | Token UI values never prefix numeric counts with '~' (AGENTS.md) |
| **PASS** | `P0` | `rust-security` | `security.rust_sticker_storage_confinement` | stickers::auto_tag must resolve media through confined storage resolver, never raw PathBuf::join |
| **PASS** | `P0` | `rust-security` | `security.rust_media_serve_same_user_check` | media::serve_media_file enforces validate_media_upload_same_user_storage_path |
| **PASS** | `P0` | `rust-security` | `security.rust_import_storage_key_validation` | Restore/import rejects cross-tenant or traversal media_assets.storage_key values |
| **PASS** | `P0` | `rust-security` | `security.rust_provider_ssrf_hardening` | provider-gateway validation blocks IPv4-mapped IPv6 and .localhost/.local hosts |
| **PASS** | `P0` | `rust-security` | `security.rust_no_gemini_query_key_leak` | Gemini provider validation sends key via header (x-goog-api-key), never ?key= URL query param |
| **PASS** | `P0` | `rust-security` | `security.rust_bark_no_bare_client` | Bark push HTTP clients disable redirects and enforce timeouts (zero bare reqwest::Client::new()) |
| **PASS** | `P0` | `rust-security` | `security.rust_legacy_preset_decrypt_audited` | POST /admin/model-presets/{id}/decrypt writes an admin audit log row |
| **PASS** | `P0` | `rust-reliability` | `reliability.rust_backup_cron_lock_deterministic` | Daily backup cron lock key is deterministic per target_date (never timestamp_millis()) |
| **PASS** | `P0` | `rust-security` | `reliability.rust_hindsight_timeouts_and_path_safety` | Hindsight client configures timeouts & bounded operation wait; memory routes reject dot/slash resource_id |
| **PASS** | `P1` | `rust-reliability` | `reliability.rust_chat_import_body_limit` | POST /conversations/{id}/import overrides Axum 2 MiB DefaultBodyLimit to match 50 MiB limit |
| **PASS** | `P1` | `rust-reliability` | `reliability.rust_sse_decoder_bounded` | provider-gateway SseDecoder uses a finite byte bound instead of NonZeroUsize::MAX |
| **PASS** | `P1` | `rust-reliability` | `security.rust_error_sanitizes_db_redis` | ApiError From<sqlx::Error>/From<RedisError> never leaks raw driver internals in HTTP responses |
| **PASS** | `P1` | `rust-reliability` | `reliability.rust_restore_hindsight_and_bomb_cap` | Async /data/restore imports Hindsight banks and restore_archive enforces decompression limits |
| **PASS** | `P2` | `rust-reliability` | `reliability.rust_no_dead_memory_rag_dir` | Dead empty directory rust/crates/memory-rag is removed |
| **PASS** | `P1` | `rust-security` | `security.rust_auth_bark_url_double_option_clear` | PATCH /auth/me distinguishes omitted vs explicit null bark_url via serde(default, deserialize_with) and writes bark_url = NULL |
| **PASS** | `P1` | `rust-reliability` | `reliability.rust_provider_capability_null_removal` | Admin provider update supports explicit null base_url clear (serde + SQL) and removes Value::Null capability overrides |
| **PASS** | `P0` | `ios-core` | `ios.usage_view_state_retention` | UsageView retains UsageStore via @State (never recreated on parent re-render) |
| **PASS** | `P0` | `ios-core` | `ios.chat_tree_cycle_guard` | ChatTree.activePath guards against parent reference cycles |
| **PASS** | `P0` | `ios-core` | `ios.bark_clear_explicit_null` | BlackBoxClient.updateMe supports explicit JSON null for clearing bark_url |
| **PASS** | `P0` | `ios-core` | `ios.profile_edit_default_identity_guard` | ProfileEditView only updates auth/me username when editing the default identity |
| **PASS** | `P0` | `ios-core` | `ios.backup_store_safe_filenames` | BackupStore eliminates rawName! force unwrap and sanitizes path-traversal filenames |
| **PASS** | `P1` | `ios-ux-a11y` | `ios.bbavatar_wcag_aa_contrast` | BBAvatar fallback initials achieve >= 4.5:1 WCAG AA contrast on bbBackground and bbCard (light & dark) |
| **PASS** | `P1` | `ios-ux-a11y` | `ios.social_acceptance_month_picker_synced` | SocialAcceptanceTests uses pickerWheels matching DiaryListView month selector |
| **PASS** | `P1` | `ios-ux-a11y` | `ios.fullscreen_image_accessibility` | FullscreenImageView respects Reduce Transparency (visible close control) and Reduce Motion |
| **PASS** | `P0` | `ios-core` | `ios.chat_store_cancel_fallback_no_self_cancel` | ChatStore clears cancelFallbackTask inside Task before reconcileCancelledRun, clears activeRun before refresh, and drains queued sends after refresh |
| **PASS** | `P1` | `ios-core` | `ios.discover_no_self_cancelling_deeplink_task` | DiscoverView consumes pendingDeepLink via .onChange(of: ..., initial: true) instead of self-cancelling .task(id: appState.pendingDeepLink) |
| **PASS** | `P0` | `web-admin-ops` | `web.error_logs_rfc3339_date_filter` | Admin Error Logs date filter converts YYYY-MM-DD inputs into RFC3339 UTC bounds for Rust DateTime<Utc> |
| **PASS** | `P1` | `web-admin-ops` | `web.model_providers_session_reset` | ModelProvidersWorkspace registers registerSessionReset to isolate secrets & drafts across admin sessions |
| **PASS** | `P1` | `web-admin-ops` | `web.logout_all_handles_expired_access_token` | logoutAllSessions retries on 401 refresh or falls back to refresh-token revocation instead of silently succeeding |
| **PASS** | `P2` | `web-admin-ops` | `web.i18n_parity_and_no_orphans` | en.json and zh-CN.json maintain exact key parity with zero orphan message keys |
| **PASS** | `P1` | `infra-e2e-ci` | `infra.e2e_makefile_targets_valid` | Every `make <target>` referenced by e2e/playwright.config.ts exists in Makefile |
| **PASS** | `P1` | `infra-e2e-ci` | `infra.dockerignore_excludes_heavy_and_data` | .dockerignore excludes heavy/sensitive local paths (rust/target, ios, data, storage, backend) |
| **PASS** | `P1` | `infra-e2e-ci` | `infra.ci_frontend_lint_and_typecheck` | CI test-frontend job executes both ESLint (npm run lint) and TypeScript check (tsc --noEmit) |
| **PASS** | `P2` | `infra-e2e-ci` | `infra.nginx_security_headers` | nginx.conf configures server_tokens off and core HTTP security headers |
| **PASS** | `P2` | `infra-e2e-ci` | `infra.compose_dev_loopback_ports` | docker-compose.dev.yml binds dev infra ports exclusively to 127.0.0.1 |
| **PASS** | `P1` | `web-admin-ops` | `web.cross_tab_locks_security_error_fallback` | Web Admin guards navigator.locks against SecurityError without swallowing task errors and fences logoutAllSessions by sessionEpoch |
| **PASS** | `P1` | `infra-e2e-ci` | `infra.compose_prod_storage_init_for_non_root` | Non-root Dockerfile USER blackbox (web-runtime & rust-runtime) is paired with production blackbox-storage-init chown init and service dependencies |
