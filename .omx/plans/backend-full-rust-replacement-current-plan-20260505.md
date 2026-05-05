# Backend 完全 Rust 化当前规划（2026-05-05）

Status: planning artifact only; **not implementation authorization**.  
Mode: `$plan` direct planning; do not execute source changes from this file alone.  
Scope: turn BlackBox backend from the current Python + Rust hybrid into a Rust-only backend/runtime/storage owner, then retire Python safely.

## 1. Requirements Summary

1. 目标终局：Rust 成为唯一 backend HTTP ingress、DB write owner、job emitter、scheduler、storage/artifact owner、rollback-authoritative runtime；Python/FastAPI/TaskIQ 从生产路径移除。
2. 当前必须 truthful：不能把 Phase E storage/artifact 的 narrow progress 或 Phase F planning artifact 说成完成；不能在 Phase E/approval/rollback/runtime/storage gates 关闭前切 broad `/api`。
3. 迁移策略必须保护：
   - 路由契约兼容、SSE 事件顺序、错误 shape、分页/filter 行为。
   - 单写者原则：同一生产写路径不能 Python 与 Rust 双写。
   - 可回滚：每个 owner flip 前后都要有 Python rollback target 和 drill evidence，直到对应 bake window 结束。
   - 存储安全：backup/export/restore/upload/generated-image/cleanup 不能只靠 helper parity；必须证明 stop-writing、discoverability、cleanup single-chain、rollback discoverability。
4. 计划要以当前 repo truth 为准，旧 `.omx/plans/phase-e-*`、`phase-f-*` 只作为阶段输入，不作为“可切流授权”。

## 2. Current State / Evidence Map

### 2.1 默认 owner 仍是 Python

- Route-owner manifest 的默认规则仍写明：未明确批准迁移的 domain，traffic / DB write / job emitter / scheduler / storage-artifact / rollback target 全部为 Python：`docs/backend-rust/route-owner-manifest-v0.md:12-21`。
- Broad public `/api` 仍落到 `DEFAULT_API_UPSTREAM`：`nginx.conf:356-357`。
- `docker-entrypoint.sh` 在 gateway render 时仍默认 `DEFAULT_API_UPSTREAM` 为 Python API，并把 `RUST_API_UPSTREAM` 单独设置为 Rust sidecar：`docker-entrypoint.sh:29-49`。
- Compose gateway 也显式把 `DEFAULT_API_UPSTREAM` 指向 `blackbox-api`，把 auth/backup/data narrow lanes 指向 Rust：`docker-compose.yml:339-358`。

### 2.2 Rust 已有真实基础，但还不是全后端

- Rust workspace 已有 6 个 crate：`runtime-kernel`、`auth`、`provider-gateway`、`memory-rag`、`api-shell`、`chat-shadow`：`rust/Cargo.toml:1-9`。
- Rust API shell 使用 Axum/sqlx/postgres/redis/tokio/tower-http 等核心依赖：`rust/Cargo.toml:17-38`。
- Rust binary 已可作为 API 或多个 worker role 启动：memory-writeback、memory-rebuild、export、backup：`rust/crates/api-shell/src/main.rs:9-47`。
- Rust app state 已具备 DB pool、Redis client、auth settings、storage path、candidate write ports、backup/export lookup ports 等基础承载能力：`rust/crates/api-shell/src/app.rs:135-149`。
- Rust public/internal contract surface 很大，但 `parity_contracts_payload` 仍声明默认 `write_owner: "python"`、`production_write_allowed: false`：`rust/crates/api-shell/src/app.rs:253-258`。

### 2.3 当前 Rust public route 只是窄例外

- Auth `/api/v1/auth` 是 gateway default → Rust hybrid，但 Python router 仍 mounted 作为 rollback target：`docs/backend-rust/route-owner-manifest-v0.md:39`，`backend/app/main.py:63`。
- Backup public-read GET family 是 gateway → Rust hybrid，rollback target 仍 Python：`docs/backend-rust/route-owner-manifest-v0.md:44`。
- Data exact-match exceptions 已存在，但仍窄：export trigger/download、backup trigger、restore trigger ingress/job-emitter：`docs/backend-rust/route-owner-manifest-v0.md:45-47`。
- Restore except trigger、media、moments、diary、admin、long-tail CRUD 等仍 Python-owned：`docs/backend-rust/route-owner-manifest-v0.md:48-53`。

### 2.4 Python public app、worker、scheduler 仍 active

- Python FastAPI app 仍 include 全部 public/admin routers：`backend/app/main.py:63-86`。
- Python TaskIQ broker 仍 import writeback、diary、moments、backup、memory_rebuild、error_log tasks：`backend/app/taskiq_broker.py:1-20`。
- Python scheduler 仍使用 `TaskiqScheduler` + `LabelScheduleSource`：`backend/app/taskiq_scheduler.py:1-8`。
- Compose 仍启动 `blackbox-api`、`blackbox-worker`、`blackbox-scheduler` 三个 Python runtime units：`docker-compose.yml:38-144`。

### 2.5 Phase E / F / Phase 5 当前 stop-lines

- Phase 5 blocker matrix 明确：broad public `/api`、auth retirement、candidate-write narrow hybrid、job runtime/scheduler、storage/artifact、approval/shadow-review、broader expansion 都仍 blocked：`docs/backend-rust/phase5-decommission-blockers-20260329.md:16-27`。
- Phase E execution board 的目标是迁移 uploads/exports/backups/restores/cleanup authority，但它也明确 current storage lanes 仍缺完整 owner transfer：`docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md:10-16`。
- Phase E 的 restore 当前只是 exact-match ingress/job-emitter；restore worker/runtime、import closeout、archive/import execution、uploads extraction、storage/artifact rollback 仍 Python-owned：`docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md:120-135`。
- Phase E 的 cleanup handoff 仍缺 owner switch proof、live docker inspect evidence、post-handoff rollback drill 等关键原语：`docs/backend-rust/phase-e-storage-artifact-handoff-execution-board-20260411.md:151-166`。
- Phase F 计划自己写明：planning artifact only，不是 executable cutover authorization；不要在 Phase E、route-family approval、rollback proof、runtime/scheduler、storage/artifact、external sign-off gates 关闭前 flip broad `/api`：`.omx/plans/phase-f-broad-api-cutover-20260411.md:8-16`。
- Phase F F3 当前明确禁止执行 broad cutover，只能做 F1/F2/F4 的 matrix/parity/rollback evidence prep：`.omx/plans/phase-f-broad-api-cutover-20260411.md:96-107`。

## 3. Principles

1. **Truth before progress**：每次推进先更新 route-owner manifest / blocker matrix / evidence，再 claim 状态。
2. **Single writer, explicit rollback**：任何 domain owner flip 都必须证明旧 Python producer/consumer stop-writing；rollback target 明确且 drill 可复现。
3. **Vertical slice over broad rewrite**：先按 route/runtime/storage domain 做端到端 Rust-owned slice，再做 broad `/api` default flip。
4. **Contract parity as hard gate**：Rust 不以“能跑”为验收，而以 Python contract + frontend/e2e + operational metrics parity 为验收。
5. **Retirement only after bake**：Python 保留为热回滚 target，直到 Rust-owned domains 经 bake window 和 rollback drill 证明稳定后再删除。

## 4. Decision Drivers

1. **数据安全 / 可回滚性**：storage、restore、cleanup、scheduler 是最高风险；任何错误都可能造成数据丢失或 orphan artifact。
2. **公共 API 兼容性**：前端/移动/现有客户端依赖 FastAPI response shape、错误 detail、SSE 事件、pagination/filter 语义。
3. **执行吞吐**：route-family parity 可并行，但 gateway default flip、schema authority、Python retirement 必须串行。

## 5. Viable Options

### Option A — Big-bang Rust rewrite then switch all traffic

- Pros: 最终架构干净，切流步骤少。
- Cons: 与当前 repo truth 不匹配；会绕过 Phase E/F stop-lines，难以证明 storage/restore/cleanup rollback；出错 blast radius 是全后端。
- Verdict: **Reject**。当前 broad `/api` 仍 Python default，Phase E/F gates 未闭合；big-bang 会制造不可验证风险。

### Option B — Current hybrid lane continuation: domain-by-domain Rust owner flip, then broad `/api`, then retirement

- Pros: 与现有 Rust sidecar、route-owner manifest、candidate-write/audit corpus匹配；每个 domain 可独立证明 parity、stop-writing、rollback。
- Cons: 阶段多，文档/证据维护成本高；可能出现 hybrid drift，需要严格 manifest truth sync。
- Verdict: **Recommended**。

### Option C — Keep Python public ingress as permanent facade, only move internals to Rust

- Pros: 最低切流风险，Python rollback 自然存在。
- Cons: 不满足“后端完全做成 Rust”；FastAPI/TaskIQ/scheduler 仍是永久运行时依赖；不能完成 Phase G retirement。
- Verdict: **Reject as final state**，但可作为 Phase C/D/E 的临时中间态。

## 6. Recommended Phased Plan

### Phase 0 — Truth freeze and readiness baseline

Goal: 冻结当前 owner truth，防止后续团队把 narrow progress 误报成 complete。

Implementation steps:
1. 生成 current owner matrix：从 `docs/backend-rust/route-owner-manifest-v0.md`、`backend/app/main.py`、`nginx.conf`、`docker-entrypoint.sh`、`docker-compose.yml` 派生一份 machine-checkable matrix。
2. 把 Phase E/F/G 的 open gates 转成 checklist：每项必须有 owner、evidence file、test command、rollback proof artifact。
3. 建立 no-overclaim audits：确保 exact restore trigger 不被描述为 restore runtime handoff；exact backup/export trigger 不被描述为 storage/artifact handoff；auth hybrid 不被描述为 auth retirement。
4. 建立 planning drift guard：`.omx/plans/phase-e-*`、`phase-f-*` 与 `docs/backend-rust/*execution-board*` 的关键 stop-lines 不允许漂移。

Acceptance criteria:
- `scripts/audit_backend_rust_phase5_completion_readiness_truth.py` 或等效脚本返回 `completion_ready=false` 且列出当前 blockers。
- `scripts/audit_backend_rust_broad_public_api_blocker_truth.py` 证明 broad `/api` 仍 Python default，直到后续 Phase F cutover。
- `git status --short` 在 planning-only lane 保持 clean，除新计划文件外无 source diff。

### Phase 1 — Rust foundation hardening: app boundary, config, observability, DB/migrations strategy

Goal: 让 Rust API shell 从 sidecar/candidate host 进化为可承载所有 public route 的 authoritative app boundary，但仍不切 broad traffic。

Implementation steps:
1. API shell boundary:
   - 在 `rust/crates/api-shell/src/app.rs` 建立 route modules 的清晰 public namespace，避免所有 public/internal handlers 堆在单文件。
   - 为每个 public route-family 加入 readiness flag：`disabled` / `shadow` / `candidate_write` / `rust_owner`。
   - 保留 `/_internal/*` contract endpoints，但把 public endpoints 与 internal adapters 在 module 和 metrics 上分开。
2. Config parity:
   - 把 FastAPI settings 中影响安全/路由/存储/LLM provider 的配置映射到 Rust config，默认仍使用 env-compatible names。
   - 对 provider custom `base_url` validation 保持 public HTTPS-only、安全语义，不扩大成功 HTTP code。
3. DB/migration authority:
   - 在 Python 写路径完全退出前，Alembic 仍是唯一 schema author。
   - Rust 使用 sqlx offline/query-check 或 equivalent schema snapshot 做 read/write compile-time guard。
   - 规划最终迁移到 Rust migration tool 的 cutover window，但不在 Phase 1 启用。
4. Error/trace/metrics:
   - Rust 加入 request id、structured logs、domain owner tags、route-owner mode metrics。
   - 每个 candidate/rust_owner route 输出可观测维度：domain、owner_mode、rollback_target、producer。

Acceptance criteria:
- `cargo test --manifest-path rust/Cargo.toml`、`cargo fmt --manifest-path rust/Cargo.toml --all --check`、`cargo clippy --manifest-path rust/Cargo.toml --all-targets --all-features -- -D warnings` pass。
- Rust `/health` 和 `/runtime/state` 能同时报告 global mode 与 per-domain owner state。
- 新增 config parity tests 覆盖至少 auth/provider/storage/redis/database 四类关键配置。
- 不改变 `DEFAULT_API_UPSTREAM` 和 broad `/api` owner。

### Phase 2 — Runtime / scheduler replacement before storage and broad cutover

Goal: 移除 Python TaskIQ 作为生产 job runtime/scheduler owner，但保留 Python rollback window。

Domain order:
1. Already-partial lanes: memory writeback / vectors-only rebuild / export / backup workers。
2. Remaining memory rebuild: `table_fill` / `all` / auto-fill orchestration。
3. Backup/export/restore execution closeout。
4. Moments / diary scheduled jobs。
5. Error log / maintenance / cleanup jobs。

Implementation steps:
1. Rust queue contract:
   - 定义 Redis queue payload schema、idempotency key、retry/backoff、dead-letter、visibility timeout、job status transition contract。
   - 与现有 `AsyncJob` states 对齐。
2. Rust scheduler:
   - 实现 single-instance scheduled job leader election / lock。
   - 为每个 cron domain 加入 duplicate-suppression proof。
3. Domain transfer:
   - 每个 task domain 先 shadow read/plan，再 Rust emitter，再 Rust worker closeout。
   - 禁止 Python `@broker.task` 和 Rust worker 同时消费同一生产队列。
4. Python stop-writing:
   - 对每个 task domain 加环境开关和 audit：Python emitter disabled，Python worker 不消费该 domain。
5. Rollback:
   - 保留 route/env rollback 到 Python worker/scheduler；记录 Rust-produced jobs 在 Python rollback target 下的 closeout behavior。

Acceptance criteria:
- `backend/app/taskiq_broker.py` 的 production discovery 对已迁移 domains 不再 active；但 rollback mode 可恢复。
- `backend/app/taskiq_scheduler.py` 的 scheduled domains 全部有 Rust equivalent 和 duplicate lock proof 后，Python scheduler 才能关闭。
- Focused audits：`audit_backend_rust_runtime_scheduler_blocker_truth.py`、`audit_backend_rust_backup_creation_cron_owner_truth.py`、`audit_backend_rust_moments_diary_cron_owner_truth.py`、`audit_backend_rust_table_fill_auto_fill_owner_truth.py` 逐项从 blocker 转为 closed，并保留 evidence。
- Live drill：Rust scheduler/worker restart 不丢 job，不重复执行 cron；rollback 到 Python 后 Rust-created pending job 可被安全处理或明确标记 unsupported with no data loss。

### Phase 3 — Storage / artifact handoff (Phase E done correctly)

Goal: 把 exports / backups / restore / media uploads / generated images / cleanup authority 从 Python owner 转成 Rust owner。此阶段完成前禁止 broad `/api` cutover。

Batch E-A: Export / Backup final handoff
1. Export:
   - Rust owns trigger、archive write、download/file serving、history/list discoverability、job status closeout。
   - Python stop-writing proof：Python `export_user_task` 不再生产 artifact；rollback mode explicitly re-enables。
   - Rust-produced export 在 Python rollback target 下可 discover/list/download。
2. Backup:
   - Rust owns manual + cron producer、archive writer、list visibility、retention cleanup coupling。
   - Python stop-writing proof：Python `create_backup` / cron branch 不再写 archive。
   - Backup cleanup-coupled acceptance：retention 只由一方执行。

Batch E-B: Restore / Import
1. Rust restore runtime:
   - 从 exact-match ingress/job-emitter 扩展到 Rust restore executor。
   - 实现 archive readability、stage-and-swap、import row normalization、uploads extraction、post-restore vector rebuild enqueue、status closeout。
2. Safety:
   - 非 basename `.tar.gz`、path traversal、oversized archive、bad uploads entry、partial import failure 全部有 Rust parity tests。
   - `user.status restoring -> active` 的 completed/failed closeout 与 Python 语义一致。
3. Rollback:
   - Rust-restored data 在 Python rollback target 下可继续运行；Python restore disabled until rollback mode。

Batch E-C: Upload / Media / Generated Images
1. Rust route-family owns `/api/v1/media` list/upload/serve/delete and generated-image storage/link path。
2. MIME detection:
   - Rust 达成 full libmagic-equivalent 或明确替代策略；常见 signature guard 不足以 close handoff。
3. Filesystem boundary:
   - 证明 storage root confinement、dangerous extension rejection、same-user ownership、visibility gate、delete cleanup。

Batch E-D: Cleanup authority single-chain
1. Rust cleanup owner switch scaffold 从 prep 变成 live owner。
2. Python old cleaner disablement proof: `PYTHON_STORAGE_CLEANUP_ENABLED=False` 或等效开关被 live inspect 证明。
3. Post-handoff rollback drill: 切回 Python 后 Rust-produced artifacts 仍可 discover，cleanup 不误删。
4. External storage sign-off: storage migration ADR reviewer sign-off 不可伪造。

Acceptance criteria:
- Phase E handoff table 中 exports/backups/restores/uploads/cleanup 每列都满足：Rust write proof、Python stop-writing proof、rollback discoverability、external sign-off；cleanup 额外满足 old-cleaner disablement。
- `audit_backend_rust_storage_artifact_blocker_truth.py` 从 blocker 转为 closed；`audit_backend_rust_cleanup_handoff_missing_primitives.py` 不再列出 5 missing primitives。
- Live artifact drills 记录 job ids、artifact filenames、owner attribution、rollback target response codes，且同一 acceptance artifact 不混用不同 job id 组。
- 仍不修改 broad `location /api/` default，直到 Phase 4 route-family parity 完成。

### Phase 4 — Public route-family migration and parity matrix

Goal: 把 remaining public route families 全部做成 Rust-owned，先 per-family owner flip，再 broad default flip。

Recommended batch order:
1. F-A simple / low-risk:
   - `/api/v1/calendar` read、`/api/v1/error-reports` create、`/api/v1/stickers`、`/api/v1/user-profiles`。
2. F-B model/prompt/provider:
   - `/api/v1/providers/credentials` + validation、`/api/v1/prompts`、`/api/v1/prompt-schemes`、`/api/v1/model-presets`、`/api/v1/model-config`、settings models。
3. F-C characters/conversations:
   - characters CRUD、conversation CRUD/import/SSE/chat stream、token usage、prompt inspector interactions。
4. F-D memory:
   - memory CRUD、retrieve、writeback status、rebuild all/table_fill after Phase 2 runtime closure。
5. F-E data/media:
   - fold Phase E data/media owners into normal Rust public route-owner instead of gateway exact-match special cases。
6. F-F moments/diary:
   - public API + scheduled side effects after Phase 2 scheduler closure。
7. F-G admin:
   - admin/model task defaults/system settings; migrate late due broad blast radius。

Per-family implementation steps:
1. Contract inventory:
   - Extract Python route request/response/error/pagination/filter semantics.
   - Add Rust route module and parity fixture corpus.
2. Shadow mode:
   - Rust handles mirrored request or internal lookup without public ownership.
3. Candidate mode:
   - Gateway exact/location or Python facade sends one family to Rust with Python rollback.
4. Owner mode:
   - Rust public handler is production owner; Python route stops writing for that family.
5. Bake + retire fallback:
   - After metrics and rollback drill pass, mark Python route fallback-only, then removable.

Acceptance criteria:
- Every route family has a row in route-owner manifest with traffic/DB/job/scheduler/storage/rollback owner.
- Parity suite covers success, auth failure, validation failure, not found, pagination/filter, permission boundaries, and idempotency where relevant.
- Conversation SSE contract: event names/order, token usage side effects, memory recall progress, image job events pass against fixture corpus and e2e.
- Provider validation contract preserves security restrictions for custom base_url.
- Admin migration has explicit operator rollback and audit trail.

### Phase 5 — Broad `/api` cutover (Phase F F3, only after gates)

Entry conditions:
- Phase 2 runtime/scheduler closed.
- Phase 3 storage/artifact closed.
- Phase 4 all public route families Rust-owned or explicitly removed from public surface.
- Route-owner approvals, job semantics ADR, storage migration ADR, shadow review, rollback proof all signed off.
- Gateway rollback drill proves Python target can still serve during rollback window.

Cutover steps:
1. Freeze deploy window and baseline metrics: 5xx, p95/p99, SSE failure, job queue depth, storage errors, restore/import errors。
2. Leader-only change:
   - `docker-compose.yml` gateway `DEFAULT_API_UPSTREAM` -> `blackbox-rust-api`.
   - `docker-entrypoint.sh` default `DEFAULT_API_UPSTREAM` -> Rust for gateway role.
   - `nginx.conf` keep or simplify special-case blocks only after proving broad default handles them identically.
3. Keep Python `blackbox-api` running as hot rollback target during bake window, but no normal public ingress.
4. Run rollback drill: Rust-owner -> Python rollback -> Rust-owner restore。
5. Record exact evidence: commit SHA, image tags, container ids, route probe matrix, metrics window, rollback time。

Acceptance criteria:
- `nginx.conf` broad `location /api/` proxies to Rust default in deployed config.
- Python receives zero normal public ingress during bake except explicit rollback probes.
- E2E suites pass under Rust default.
- Metrics stay within thresholds from Phase F plan: 5xx <= Python baseline + 0.2pp, P95 <= 120%, P99 <= 130%, SSE failure <= baseline + 0.2pp.

### Phase 6 — Python retirement / Phase G decommission

Goal: 删除 Python runtime dependency after bake and evidence closure。

Steps:
1. Bake window:
   - Run Rust-only normal traffic with Python hot standby for agreed period.
   - Record no rollback needed or exact rollback outcomes.
2. Remove Python public ingress:
   - Compose no longer starts `blackbox-api` for production path.
   - Gateway no longer points any public route to Python by default.
3. Remove Python workers/scheduler:
   - `blackbox-worker`、`blackbox-scheduler` removed from production compose after all task domains Rust-owned。
4. Migration authority transfer:
   - Only after Python has no writes, transfer schema migration authoring to Rust tool or retain Alembic as offline historical artifact with no runtime dependency.
5. Code retirement:
   - Delete or archive FastAPI routers/services/tests in controlled passes.
   - Keep contract fixtures and historical rollback docs.
6. Final decommission audit:
   - `phase5-decommission-blockers` all closed with evidence, not narrative.

Acceptance criteria:
- `docker compose up` production profile has no Python backend/worker/scheduler container.
- No public route in gateway points to `blackbox-api`.
- `rg "taskiq|uvicorn|FastAPI|backend/app/main.py"` in production runtime path returns none or docs-only historical refs.
- Full backend/frontend/e2e verification passes against Rust-only backend.
- Rollback strategy changes from Python hot rollback to previous Rust image/database backup rollback and is documented.

## 7. Cross-phase Acceptance Criteria

1. **Ownership evidence**: every migrated domain has exact owner row and evidence artifact for traffic, DB write, job emitter, scheduler, storage/artifact, rollback target。
2. **No dual writer**: automated audit proves no migrated domain has active Python and Rust production producer simultaneously。
3. **Parity**: route-family parity fixtures + Rust tests + Python contract tests agree before owner flip。
4. **Rollback**: each owner flip has a live rollback drill or explicit reason why rollback is image/database-level only after Python retirement。
5. **Observability**: Rust exposes health, runtime state, domain owner mode, request metrics, job queue metrics, storage metrics。
6. **Docs truth sync**: `route-owner-manifest-v0.md`、`phase5-decommission-blockers-20260329.md`、`verification-evidence.md` updated after each phase。

## 8. Verification Plan

Baseline / always:
```bash
pwd
git rev-parse --show-toplevel
git status --short
cargo fmt --manifest-path rust/Cargo.toml --all --check
cargo clippy --manifest-path rust/Cargo.toml --all-targets --all-features -- -D warnings
cargo test --manifest-path rust/Cargo.toml
```

Backend contract / docs truth:
```bash
cd backend
uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 \
  --with-requirements requirements-test.txt pytest tests/contracts -q
uv run --python /opt/homebrew/opt/python@3.13/libexec/bin/python3 \
  --with-requirements requirements-test.txt pytest tests/docs -q
```

Focused backend-rust audits by phase:
```bash
python scripts/audit_backend_rust_broad_public_api_blocker_truth.py
python scripts/audit_backend_rust_runtime_scheduler_blocker_truth.py
python scripts/audit_backend_rust_storage_artifact_blocker_truth.py
python scripts/audit_backend_rust_cleanup_handoff_missing_primitives.py
python scripts/audit_backend_rust_phase5_completion_readiness_truth.py
```

Frontend/e2e cutover confidence:
```bash
make test-frontend
make test-e2e
# For Phase F/G only: run e2e against Rust default API upstream and again after rollback drill.
```

Operational drills:
- Per-domain owner flip drill: Python -> Rust -> Python rollback -> Rust restore。
- Runtime restart drill: restart Rust API / worker / scheduler units without losing jobs。
- Storage drill: Rust-produced artifacts discoverable by Rust and Python rollback target。
- Python retirement drill: Rust-only compose profile starts clean; no Python containers; health/e2e pass。

## 9. Risks and Mitigations

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Phase E helper parity 被误报为 owner handoff | 数据/rollback claim 失真 | 每个 artifact 必须有 write proof + stop-writing + rollback discoverability + sign-off |
| Broad `/api` prematurely flips to Rust | 全站 API outage | Phase F F3 leader-only；preflight audit blocks unless gates closed |
| Task runtime duplicate producer/consumer | 重复任务、数据污染 | per-domain queue ownership lock、Python stop-writing audit、job idempotency |
| Restore/import semantic drift | 数据丢失或不完整恢复 | destructive restore staged drills + fixture tar corpus + rollback proof |
| MIME/storage boundary drift | 任意文件写/读取风险 | Rust byte-level detection parity + path confinement tests + same-user gate tests |
| Hybrid state drifts for months | 难以判断当前真相 | route-owner manifest machine audit + verification-evidence update on every lane |
| Python retirement deletes rollback target too early | 无热回滚 | bake window + sign-off + image/database rollback strategy before deletion |

## 10. ADR

Decision: Adopt Option B — continue domain-by-domain Rust owner transfer, then broad `/api` cutover, then Python retirement.

Drivers:
- Current repo is already hybrid with narrow Rust exceptions and Rust worker sidecars, not a blank rewrite.
- Phase E/F blockers are real and safety-critical.
- User goal requires Rust-only end-state, but not at the cost of unverifiable data/storage/runtime risk.

Alternatives considered:
- Option A big-bang rewrite: rejected because it bypasses current stop-lines and has unacceptable blast radius.
- Option C permanent Python facade: rejected as final state because it leaves Python runtime as backend owner.

Why chosen:
- It maximizes reuse of existing Rust crates, audit scripts, route-owner manifest, and Phase E/F plans while preserving truth and rollback.

Consequences:
- More phases and evidence work, but lower risk and clearer ownership.
- Broad `/api` cutover is deliberately late.
- Python code deletion is last, not a progress shortcut.

Follow-ups:
- Convert this plan into PRD + test-spec artifacts if `$ralph` requires planning gate.
- Launch execution with bounded lanes: runtime/scheduler, Phase E storage/artifact, route-family parity, approval/evidence truth sync.

## 11. Available-Agent-Types Roster

- `explore`: fast repo lookup, file/symbol/pattern mapping, owner matrix checks。
- `planner`: step sequencing, cross-phase dependency refinement。
- `architect`: route/runtime/storage architecture review and ADR tradeoff checks。
- `executor`: bounded implementation per route/runtime/storage lane。
- `debugger`: failing parity/runtime/storage drill root-cause。
- `test-engineer`: contract, e2e, rollback, and regression suite design。
- `verifier`: completion evidence, no-overclaim audits, final claim validation。
- `security-reviewer`: auth, provider validation, path traversal, MIME/storage boundary, credential/base_url trust boundary。
- `build-fixer`: Rust/Python/compose/toolchain breakages。
- `git-master`: commits, history hygiene, worker integration。
- `writer`: docs/evidence packets/runbooks only after code/evidence truth exists。

## 12. Follow-up Staffing Guidance

### `$ralph` single-owner path

Use when the next target is one bounded slice, e.g. “Phase E restore runtime parity preflight” or “F-A simple CRUD route family parity”.

Suggested prompt:
```text
$ralph 执行 .omx/plans/backend-full-rust-replacement-current-plan-20260505.md 的下一最小安全切片。
约束：不要 broad /api cutover；先证明 owner truth、parity、stop-writing、rollback evidence；完成前更新 docs/backend-rust evidence 并运行 focused audits。
```

Recommended Ralph staffing:
- Leader/Ralph: owns scope, edits, verification loop。
- Optional native subagents only for independent read-only mapping or post-change verification。

### `$team` coordinated path

Use when executing multiple independent lanes in parallel after a concrete phase scope is chosen.

Suggested team launch shape:
```text
$team 基于 .omx/plans/backend-full-rust-replacement-current-plan-20260505.md 推进 Phase 0/2/3/4 的 bounded lanes。
不要执行 Phase 5 broad /api cutover。
worker-1: owner truth/audit matrix, docs/backend-rust + scripts/backend tests only。
worker-2: runtime/scheduler domain mapping and first bounded Rust queue/scheduler prep, no storage edits。
worker-3: Phase E storage/artifact acceptance gap burn-down, export/backup/restore/media/cleanup evidence only。
worker-4: route-family parity matrix and simple CRUD first batch tests。
```

Team verification path before shutdown:
1. Every worker reports exact changed files, commands, PASS/FAIL output, commit SHA if committed。
2. Leader checks `git status --short` in main worktree and worker worktrees。
3. Leader integrates only reviewed diffs; no stale mailbox “done” without git/test evidence。
4. Verifier reruns focused audits and summarizes which blockers remain open。
5. Team may mark complete only for its bounded slice; never claim full Rust backend complete unless Phase 6 acceptance criteria pass。

## 13. Immediate Next Work Recommendation

Do **not** start with Phase F F3 broad `/api` cutover.

The smallest truthful next execution slice after commit `1679d1e3` is the
remaining Phase E backup cleanup-coupled handoff acceptance audit, with
external storage sign-off captured only if it is actually available. Keep the
already-landed export/backup stop-writing facts scoped only to the published
narrow artifacts; do not widen them into Phase E-wide storage/artifact
transfer.

Then continue with the broader safe lanes in order:
1. Phase 0 truth freeze: keep the owner matrix, blocker audits, README, and
   verification evidence synchronized as the living truth layer.
2. Phase 2 runtime/scheduler: close Python TaskIQ/scheduler domains one by one。
3. Phase 3 storage/artifact: continue restore runtime, upload/media, and
   cleanup blocker burn-down after the backup cleanup-coupled acceptance lane。
4. Phase 4 route-family parity: build and close simple CRUD/model-provider-prompt batches before conversations/memory/admin。

## 14. Changelog

- 2026-05-05: Created current-state plan from repo evidence on branch `spike/backend-rust-planning`; explicitly preserves Phase E/F stop-lines and recommends domain-by-domain Rust owner transfer before broad cutover.
- 2026-05-05: Refined the immediate next execution slice to the remaining Phase E backup cleanup-coupled handoff acceptance / external sign-off lane after commit `1679d1e3`; kept the export/backup stop-writing boundary narrow and preserved the Phase F block.
