# BlackBox 全代码库业务能力审查（2026-06-29）

## 结论

本次审查按当前 main 分支、Rust 默认运行时和仓库根目录 .env.dev 执行。状态汇总：PASS 29，FAIL 11，BLOCKED 6，NOT_COVERED 0。

关键结论：前端 lint/Vitest、Python 兼容 pytest、认证、provider/model/prompt、媒体/贴纸、token、backup/export 控制面基本可用；Rust cargo tests、Playwright E2E 入口、/healthz、角色创建是当前主要失败面。角色创建 500 阻塞了会话聊天、SSE 真实聊天、角色相关记忆、日历和日记的端到端验证。

LLM 约束：只读取 `.env.dev` 的 `E2E_LLM_BASE_URL` / `E2E_LLM_API_KEY` 或 `LLM_BASE_URL` / `LLM_API_KEY`；模型固定 `gpt-5.5`；未使用 fallback 模型、mock 或伪成功。NovelAI 图像凭据缺失，图像供应商链路标为 BLOCKED。

## 命令证据

- `git status --short --branch` -> `## main...origin/main`
- `cd frontend && npm run lint` -> exit 0
- `cd frontend && npm test` -> 85 files / 383 tests passed
- `cd backend && .venv/bin/python -m pytest --tb=short -q` -> 1966 passed, 77 skipped, coverage 82%
- `cargo test --manifest-path rust/Cargo.toml` -> FAILED, 1714 passed / 16 failed in `blackbox-api-shell --lib`
- `make dev` -> Postgres/Redis/Rust API/Rust workers/frontend started; Python runtime explicitly not started
- `make test-e2e` -> FAILED before tests: Playwright webServer `cd ..backend` no such file or directory
- `backend/.venv/bin/python -m pytest tests/docs/test_deploy_split_artifacts.py --tb=short -q` -> 30 passed
- `docker build --target rust-api-runtime ...` -> BLOCKED by Docker Hub OAuth token i/o timeout
- `gh run list --workflow CI --branch main --limit 5` -> latest main CI success: `28009093593`
- `npx playwright screenshot http://localhost:3000 docs/audits/assets/business-capability-review-2026-06-29-login.png` -> screenshot saved

## 环境与凭据

- `.env.dev`: `E2E_LLM_BASE_URL` present length=23, `E2E_LLM_API_KEY` present length=67, `LLM_BASE_URL` present length=23, `LLM_API_KEY` present length=67
- `.env.dev`: `E2E_NOVELAI_API_KEY` / `NOVELAI_API_KEY` missing
- `RUST_API_PORT=8080`, `FRONTEND_PORT=3000`, `STORAGE_PATH=/Users/chouann/Documents/code/BlackBox/storage`

## 能力矩阵

| Domain | Capability | Status | Evidence | Notes |
|---|---|---:|---|---|
| 基础运行面 | git baseline | PASS | ## main...origin/main |  |
| 基础运行面 | make dev 启动边界 | PASS | ports 5432/6379 by OrbStack, 8080 by blackbox-api-shell, 3000 by node; ps shows make dev-rust-api/memory-writeback/memory-rebuild/export/backup/restore/maintenance/frontend; no uvicorn/taskiq/8000 listener |  |
| 基础运行面 | health endpoints | FAIL | 8080 /health => 200 {status:ok}; 8080 /healthz => 404; 3000 /healthz => 404 rendered not-found HTML |  |
| 基础运行面 | register-status | PASS | {"status":200,"body":{"allow_public_registration":true}} |  |
| 认证与用户 | 注册 | PASS | {"status":201,"token_type":"bearer","access_len":265,"refresh_len":267} |  |
| 认证与用户 | 重复注册拒绝 | PASS | {"status":409,"body":{"detail":"Email already registered"}} |  |
| 认证与用户 | 登录 | PASS | {"status":200,"token_type":"bearer","access_len":265,"refresh_len":267} |  |
| 认证与用户 | 刷新 token | PASS | {"status":200,"token_type":"bearer","access_len":265,"refresh_len":267} |  |
| 认证与用户 | 读取/更新 me | PASS | {"before_status":200,"patch_status":200,"user_id":"e16ad097-721a-4efe-b219-90287bf86358","username":"audit-updated-1782736420543-58669","role":"user"} |  |
| 认证与用户 | 无效 token 拒绝 | PASS | {"status":401,"body":{"detail":"Invalid or expired token"}} |  |
| 认证与用户 | 管理员权限边界 | PASS | {"status":403,"body":{"detail":"Admin access required"}} |  |
| 模型与供应商 | provider credential CRUD | PASS | {"create_status":201,"list_status":200,"credential_id":"32f89492-10d2-4b4d-85ed-f353cc7cc146","provider":"openai","key_hint":"ah-6...6061","raw_key_leaked":false} |  |
| 模型与供应商 | user model preset + base_url 校验 | PASS | {"create_status":201,"validate_status":200,"preset_id":"e198130a-6c58-4087-90fb-e01e151d18b4","provider":"openai","model_name":"gpt-5.5","base_url_present":true,"validation":{"id":"e198130a-6c58-4087-90fb-e01e151d18b4","is_valid":true,"message":"API key is valid"}} |  |
| 模型与供应商 | task model assignment | PASS | {"check":"settings model assignment custom","status":200,"body":{"id":"546f267a-1cd3-4fad-ac47-7f5af8716e57","task_type":"main_chat","assignment_mode":"custom","provider":"openai","model":"gpt-5.5","config":{"model_preset_id":"5d92830b-6750-4add-baa7-7c63bb72cc48"},"effective_preset_id":"5d92830b-6750-4add-baa7-7c63bb72cc48","effective_preset_name":"Audit Corrected gpt-5.5 1782736611901","admin_preset_id":"ae2a3030-409d-472c-8fd6-60ecffc855f9","admin_preset_name":"gpt-5.4","is_admin_default_configured":true,"is_legacy_custom_config":false,"created_at":"2026-06-29T12:36:52.801236Z","updated_at":"2026-06-29T12:36:52.801236Z","warning":null}} |  |
| 模型与供应商 | 真实聊天/embedding 最小冒烟 | BLOCKED | gpt-5.5 preset create 201 and validate 200 is_valid true; POST /api/v1/characters returns 500 even with {name}; no conversation could be created, so SSE chat and character-scoped memory/embedding smoke blocked |  |
| 模型与供应商 | 图像供应商凭据 | BLOCKED | E2E_NOVELAI_API_KEY and NOVELAI_API_KEY missing in .env.dev; no mock/fallback image provider used |  |
| Prompt 系统 | template/block CRUD + preview token metadata | PASS | {"template_id":"94f7842d-8d87-4eb6-a741-6aee7a10c6ba","block_id":"ee0fd212-6a88-491e-8329-663a2fbd46f3","preview_status":200,"rendered_blocks":1,"total_chars":27,"total_token_estimate":6} |  |
| Prompt 系统 | scheme CRUD + bound character | PASS | {"scheme_id":"3d632f5d-1168-4279-97e9-c8454f954f46","patch_status":200,"variables_status":200,"variable_namespaces_count":1} |  |
| 角色与会话聊天 | 角色 CRUD | FAIL | POST /api/v1/characters returned 500 {detail:"Failed to create character"}; focused repro with current Rust schema {name}, {name, chat_scheme_id}, and disabled auto flags all returned 500 |  |
| 角色与会话聊天 | 会话 CRUD | FAIL | {"error":"Cannot read properties of null (reading 'id')"} | Cascades from character create failure; no valid character_id/conversation_id available in this audit run. |
| 角色与会话聊天 | SSE 真实聊天 gpt-5.5 | BLOCKED | {"reason":"conversation/model preset unavailable"} | Cascades from character create failure; no valid character_id/conversation_id available in this audit run. |
| 角色与会话聊天 | 消息编辑/删除/分支/重生成 | FAIL | {"error":"Cannot read properties of null (reading 'id')"} | Cascades from character create failure; no valid character_id/conversation_id available in this audit run. |
| 角色与会话聊天 | 聊天导入 | FAIL | {"error":"Cannot read properties of null (reading 'id')"} | Cascades from character create failure; no valid character_id/conversation_id available in this audit run. |
| 记忆/RAG | memory CRUD/search/visibility/audit | FAIL | {"error":"Cannot read properties of null (reading 'id')"} | Character-scoped memory verification blocked/fails because character create returned 500. |
| 记忆/RAG | table scheme / fill / rebuild control plane | FAIL | {"error":"Cannot read properties of null (reading 'id')"} | Character-scoped memory verification blocked/fails because character create returned 500. |
| 媒体与贴纸 | media upload/list/serve/delete/empty reject | PASS | {"upload_status":201,"media_id":"2b74ebc8-bcff-496b-905c-6e9bb704d9f0","list_status":200,"serve_status":200,"serve_content_type":"image/png","empty_upload_status":400} |  |
| 媒体与贴纸 | sticker pack CRUD/search/match | PASS | {"pack_id":"601a086b-15a8-42c3-92b0-41e118dabfe4","sticker_id":"a88ea3db-ae3a-4718-9cbb-4c59b95adaa2","search_status":200,"search_count":1,"match_status":200,"patch_status":200} |  |
| 日历、日记、动态、Token | calendar anniversary CRUD + month | FAIL | {"error":"Cannot read properties of null (reading 'id')"} | Character-scoped route could not be exercised because character create returned 500. |
| 日历、日记、动态、Token | diary list/generate | FAIL | {"error":"Cannot read properties of null (reading 'id')"} | Character-scoped route could not be exercised because character create returned 500. |
| 日历、日记、动态、Token | moments feed/like/comment/interactions | BLOCKED | {"feed_status":200,"reason":"no moment item available for like/comment smoke"} |  |
| 日历、日记、动态、Token | token history/summary/aggregate | PASS | {"history_status":200,"history_count":0,"summary_status":200,"summary_count":0,"aggregate_status":200} |  |
| 数据与后台 | backup/export jobs/status/download error | PASS | {"backup":{"check":"backup trigger with target_date","status":200,"body":{"job_id":"b065166f-8350-435f-b900-36932c244b94","status":"pending","message":"Backup job started. Check status with GET /api/v1/data/jobs/{job_id}.","target_date":"2026-06-29"}},"backup_status":{"check":"backup job status","status":200,"body":{"id":"b065166f-8350-435f-b900-36932c244b94","job_type":"backup","status":"pending","result":null,"error_message":null,"created_at":"2026-06-29T12:36:52Z","updated_at":"2026-06-29T12:36:52Z"}},"export":{"check":"export trigger","status":200,"body":{"job_id":"b512e39f-e769-482e-8646-9a7c0efbae54","status":"pending","message":"Export job started. Check status with GET /api/v1/data/j |  |
| 数据与后台 | admin read surfaces blocked for normal user | PASS | {"results":[{"path":"/api/v1/admin/stats","status":403},{"path":"/api/v1/admin/users","status":403},{"path":"/api/v1/admin/audit-logs","status":403},{"path":"/api/v1/admin/error-logs","status":403},{"path":"/api/v1/admin/model-presets","status":403}]} |  |
| 数据与后台 | admin positive CRUD/stats | BLOCKED | No E2E_ADMIN_TOKEN in .env.dev; audit verified normal-user 403 boundary but did not have an admin credential to verify positive admin CRUD. |  |
| 部署与回归 | frontend lint | PASS | exit 0 |  |
| 部署与回归 | frontend Vitest | PASS | 85 test files passed, 383 tests passed; warnings: Node DEP0205/localStorage/scrollTo not implemented |  |
| 部署与回归 | backend pytest | PASS | 1966 passed, 77 skipped, coverage 82% |  |
| 部署与回归 | Rust cargo tests | FAIL | blackbox-api-shell lib: 1714 passed, 16 failed. Failed tests include runtime ownership/metrics/state, parity contract text drift, public import trigger error semantics, memory route family truth source drift. |  |
| 部署与回归 | Playwright E2E | FAIL | Exit 2. Playwright webServer failed: /bin/sh: cd: ..backend: No such file or directory. Config still targets Python localhost:8000/health with Windows-style ..\backend command, not Rust 8080. |  |
| 部署与回归 | Docker/CI matrix structure | PASS | tests/docs/test_deploy_split_artifacts.py: 30 passed; CI matrix includes api/worker/scheduler/frontend/gateway/rust-* targets; release matrix mirrors targets. |  |
| 部署与回归 | Docker build sample | BLOCKED | Failed before build: Docker Hub OAuth token fetch i/o timeout while loading rust:1.90-slim/debian:bookworm-slim metadata. |  |
| 部署与回归 | latest CI | PASS | Latest CI on main: run 28009093593 completed success, commit fix(ci): keep Backend Tests aligned with Rust-first route ownership, 2026-06-23T07:15:14Z. |  |
| 部署与回归 | frontend screenshot | PASS | docs/audits/assets/business-capability-review-2026-06-29-login.png |  |
| 对抗场景 | malformed/missing/illegal/oversize inputs | PASS | {"malformed_json_status":400,"missing_field_status":422,"illegal_uuid_status":400,"oversize_status":422} |  |
| 对抗场景 | misleading success output / no fallback | PASS | {"llm_model_for_all_real_checks":"gpt-5.5","env_source":".env.dev only","fallback_model_used":false,"mock_success_used":false} |  |
| 清理 | created resource cleanup | PASS | {"cleanup":[{"label":"stickerPack","status":204},{"label":"media","status":204},{"label":"providerCredential","status":204},{"label":"template","status":204},{"label":"modelPreset","status":204}]} |  |

## 失败项

- 基础运行面 / health endpoints: 8080 /health => 200 {status:ok}; 8080 /healthz => 404; 3000 /healthz => 404 rendered not-found HTML
- 角色与会话聊天 / 角色 CRUD: POST /api/v1/characters returned 500 {detail:"Failed to create character"}; focused repro with current Rust schema {name}, {name, chat_scheme_id}, and disabled auto flags all returned 500
- 角色与会话聊天 / 会话 CRUD: {"error":"Cannot read properties of null (reading 'id')"}
- 角色与会话聊天 / 消息编辑/删除/分支/重生成: {"error":"Cannot read properties of null (reading 'id')"}
- 角色与会话聊天 / 聊天导入: {"error":"Cannot read properties of null (reading 'id')"}
- 记忆/RAG / memory CRUD/search/visibility/audit: {"error":"Cannot read properties of null (reading 'id')"}
- 记忆/RAG / table scheme / fill / rebuild control plane: {"error":"Cannot read properties of null (reading 'id')"}
- 日历、日记、动态、Token / calendar anniversary CRUD + month: {"error":"Cannot read properties of null (reading 'id')"}
- 日历、日记、动态、Token / diary list/generate: {"error":"Cannot read properties of null (reading 'id')"}
- 部署与回归 / Rust cargo tests: blackbox-api-shell lib: 1714 passed, 16 failed. Failed tests include runtime ownership/metrics/state, parity contract text drift, public import trigger error semantics, memory route family truth source drift.
- 部署与回归 / Playwright E2E: Exit 2. Playwright webServer failed: /bin/sh: cd: ..backend: No such file or directory. Config still targets Python localhost:8000/health with Windows-style ..\backend command, not Rust 8080.

## 阻塞项

- 模型与供应商 / 真实聊天/embedding 最小冒烟: gpt-5.5 preset create 201 and validate 200 is_valid true; POST /api/v1/characters returns 500 even with {name}; no conversation could be created, so SSE chat and character-scoped memory/embedding smoke blocked
- 模型与供应商 / 图像供应商凭据: E2E_NOVELAI_API_KEY and NOVELAI_API_KEY missing in .env.dev; no mock/fallback image provider used
- 角色与会话聊天 / SSE 真实聊天 gpt-5.5: {"reason":"conversation/model preset unavailable"}
- 日历、日记、动态、Token / moments feed/like/comment/interactions: {"feed_status":200,"reason":"no moment item available for like/comment smoke"}
- 数据与后台 / admin positive CRUD/stats: No E2E_ADMIN_TOKEN in .env.dev; audit verified normal-user 403 boundary but did not have an admin credential to verify positive admin CRUD.
- 部署与回归 / Docker build sample: Failed before build: Docker Hub OAuth token fetch i/o timeout while loading rust:1.90-slim/debian:bookworm-slim metadata.

## 复现入口

- 角色创建失败：启动 `make dev` 后执行 `POST http://127.0.0.1:8080/api/v1/characters`，body `{ "name": "Audit Character" }`，带有效 bearer token，返回 500 `{ "detail": "Failed to create character" }`。
- Rust 测试失败：`cargo test --manifest-path rust/Cargo.toml -p blackbox-api-shell --lib`。
- E2E 失败：`make test-e2e`，查看 `e2e/playwright.config.ts` 的 `webServer` Python/Windows 路径与 `8000/health`。
- healthz 失败：`curl -i http://127.0.0.1:8080/healthz` 和 `curl -i http://127.0.0.1:3000/healthz`。

## 审查边界

本轮没有修改产品 API、数据库 schema 或运行时代码。临时审查探针位于 `tmp/business-capability-review/`；正式产物为本 Markdown、JSON 矩阵和截图。
