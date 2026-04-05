# BlackBox backend-rust 剩余替换全流程规划（2026-04-01 auth hybrid 纠偏版）

## RALPLAN-DR Summary

### Principles
1. **终局不变，现场纠偏**：终局仍是 Rust 完整替换 Python backend，但计划必须以 2026-04-01 的 repo 真相为准，而不是继续沿用“`/api/v1/auth` 仍是 Python-only”的旧叙述。
2. **先关 gate，再扩 owner**：当前主短板仍是 approval/review gate、剩余 Python-owned runtime/storage/public route families，而不是继续堆孤立 micro-slice。
3. **auth 已进入 public-route hybrid 态，不再是纯 planning 项**：`/api/v1/auth` 现在已经通过 gateway 默认指向 Rust；后续工作应是收口、验证、审批和最终退役 Python auth，而不是把它继续当作“未来才开始”的假想阶段。
4. **deploy split 基线已大幅前进，但 broader rollback proof 仍未结束**：per-unit build target / image / service-scoped restart evidence 已存在；剩余 gate 是“更大 route family / 更大 owner flip 的独立回滚与版本化证据”，不是再重复证明 runtime role separation。
5. **owner chain 必须保持单链**：traffic owner、DB write owner、job emitter owner、scheduler owner、storage/artifact owner 不得出现未声明双活；任何 hybrid 都必须写清边界、rollback target、和最终收敛方向。
6. **Python 仍持有任一生产写路径时，Alembic 仍是唯一 schema migration author**：Rust 可以消费 schema，但不得与 Python 并行 author migration。

### Decision Drivers
1. 当前 verified state 已不是“早期 prereq 阶段”，而是：Phase 1/1.1 complete、narrow candidate-write implemented、auth public route hybrid landed、Phase 4 planning artifacts ready、Phase 5 仍 blocked。
2. `docs/backend-rust/route-owner-manifest-v0.md` 已把 `/api/v1/auth` 改成 `hybrid (gateway default → Rust)`；这直接让旧计划里“auth 仍未 handoff”的阶段定义失真。
3. `nginx.conf` + `docker-entrypoint.sh` + `rust/crates/api-shell/src/public_api/mod.rs` 已证明 auth public route 不是只停留在 helper parity，而是有真实 gateway traffic 入口。
4. `docs/backend-rust/deploy-split-review.md` 与 `docs/backend-rust/deploy-unit-restart-drill-20260331.md` 已证明 Gate B.5 的一大部分基线工作完成；剩余问题集中在更强的 rollback / release-proof，而不是是否存在 split runtime units。
5. `docs/backend-rust/phase5-decommission-blockers-20260329.md` 仍表明 Python retirement 被 public `/api`、job runtime/scheduler、storage/artifact、approval/review gates 阻塞；auth hybrid 并没有改变这个总结论，只是改变了 auth 在总计划里的位置。

### Viable Options

#### Option A：继续沿 2026-03-31 旧计划执行，不修 auth 状态（不推荐）
- 做法：保留“Phase B 里 auth 只做 read-only parity、更晚阶段才处理 auth public write handoff”的旧结构。
- Pros：少改计划文本。
- Cons：与当前 repo 真相冲突；会导致团队持续围绕已落地的 auth hybrid 做错误阶段判断。

#### Option B：**approval-first + auth-aware domain-batched replacement**（推荐）
- 做法：把 auth 从“未来 handoff”改成“已 landed 的 hybrid route family，需要 closeout/approval/rollback/最终 retirement”；其余 remaining public route、runtime、storage 继续按域批次推进。
- Pros：最贴合现场；能让剩余计划重新围绕真实 blocker，而不是围绕过时想象。
- Cons：需要同步重排阶段、优先级和 team 拆分边界。

#### Option C：直接把 auth hybrid 扩大解释成 broad public `/api` cutover（不推荐）
- 做法：把 auth gateway 默认 Rust 当成“public route cutover 已证明”，然后直接推进 Python retirement。
- Pros：表面上显得进度快。
- Cons：会 overclaim；其余 route families、job runtime、storage ownership 仍未迁出。

### Deliberate Mode Pre-mortem
1. **继续把 auth 当 Python-only future work**
   - 失败表现：计划、审批包、执行顺序互相打架，团队围绕错误阶段反复劳动。
   - 防护：把 auth 调整为“已 landed hybrid family”，后续只讨论 closeout / approval / retirement。
2. **把 auth hybrid 误当 broad cutover 证据**
   - 失败表现：提前宣布 Phase E/F readiness，但其余 public route families、runtime、storage 仍在 Python。
   - 防护：明确 auth 只是 first public-route-family hybrid，不等于 broad `/api` cutover。
3. **把 deploy split 剩余 gate 误判成“未完成任何基线”**
   - 失败表现：重复做已经完成的 build target / restart drill，而不推进真正剩余的 rollback proof。
   - 防护：把 Gate B.5 重写成“remaining broader rollback/release proof”。
4. **auth hybrid 没有被纳入 approval/rollback 体系**
   - 失败表现：代码落地了，但 route-owner packet、blocker matrix、verification path 没跟上，后面很难安全扩大。
   - 防护：把 auth closeout 设为独立优先阶段，明确 exit criteria 和证据链。

### Expanded Test Plan

#### Unit
- Rust auth request validation、bcrypt/JWT/refresh replay helper 行为。
- runtime ownership / route-owner docs truth-source guards。
- candidate-write / gateway upstream env selection guards。

#### Integration
- Rust public auth contract smoke（`RUST_PUBLIC_API_TEST_URL`）。
- Python vs Rust auth parity spot-check：register/login/refresh/me/update_me。
- runtime-domain owner flip drills：单域 queue inspection、cancel、rollback、shutdown proof。
- mixed old/new artifact drill：Python/Rust 双向 discoverability / readability。

#### E2E
- gateway auth flow（`E2E_GATEWAY_ORIGIN`）覆盖 register → login → refresh → GET/PATCH `/me`。
- broad `/api` cutover 前后的 Python-only / hybrid / Rust-owner 三态回放。

#### Observability
- 每个 handoff 域必须记录 owner tag（python/rust/hybrid）、rollback target、switch timestamp、queue origin。
- auth hybrid 必须有 gateway upstream 值、rollback 命令、成功/失败语义 spot-check。
- job runtime replacement 必须有 old-emitter shutdown proof、attempt/status attribution、queue uniqueness evidence。

## Requirements Summary

### Goal
根据 2026-04-01 当前现场，产出一份从“已有 narrow candidate-write + auth public-route hybrid + open approval/review gates”推进到“Rust 完整替换 Python backend”的完整剩余计划，并明确哪些工作应 leader 串行、哪些适合 team 并行。

### Current-state evidence
- 原始 phase matrix / ownership rules 仍来自 `.omx/plans/ralplan-backend-rust-rewrite-deliberative-20260325.md`。
- 当前总体状态仍由 `docs/backend-rust/README.md` 描述为：Phase 1/1.1 complete、narrow Phase 3 implemented、Phase 4 planning complete、Phase 5 blocked。
- auth public route 已进入 hybrid：`docs/backend-rust/route-owner-manifest-v0.md`、`nginx.conf`、`docker-entrypoint.sh`、`rust/crates/api-shell/src/public_api/mod.rs`、`rust/crates/api-shell/src/public_api/auth.rs`。
- public `/api` 默认 upstream 仍是 Python，auth 只是更具体 location 的例外：`nginx.conf`。
- Python 仍持有 TaskIQ broker / scheduler：`backend/app/taskiq_broker.py`、`backend/app/taskiq_scheduler.py`。
- Python 仍持有 storage/artifact helpers 与 cleanup authority：`backend/app/services/backup_catalog.py`、`backend/app/services/backup_restore.py`、`backend/app/services/media.py`。
- approval packet / shadow review / ADR sign-off 仍未闭合：`docs/backend-rust/route-owner-approval-packet-20260328.md`、`docs/backend-rust/first-live-shadow-sample-set-packet-20260328.md`、`docs/backend-rust/job-semantics-adr-template.md`、`docs/backend-rust/storage-migration-adr-template.md`。
- auth closeout 证据已新增：`docs/backend-rust/public-auth-gateway-verification.md`、`backend/tests/integration/test_rust_public_auth_contract.py`、`e2e/tests/auth-gateway.spec.ts`。
- Gate B.5 已有基线证据：`docs/backend-rust/deploy-split-review.md`、`docs/backend-rust/deploy-unit-restart-drill-20260331.md`。

### What remains valid vs outdated
#### Still valid
1. 原始 ralplan 的终局、phase matrix、hard stop rules、Alembic ownership boundary 仍有效。
2. `phase3-prereq-execution-plan.md` 的 artifact taxonomy（manifest、ADR、shadow policy、rollback drills、deploy split）仍适用。
3. approval / runtime / storage / route-owner 四类 gate 仍是后续执行框架。

#### Outdated or partially outdated
1. “`/api/v1/auth` 被视为后续才会 handoff 的 Python-only route”这一旧前提已经过时。
2. “Phase B 里的 auth 只做 read-only parity adjuncts”已经过时；auth 已经是 live gateway hybrid family。
3. “把 auth 视为更晚阶段才开始的 public write handoff”已经过时；现在应改为 auth hybrid closeout 与最终 retirement 收敛。
4. “Gate B.5 主要任务还是证明 split topology 是否存在”已部分过时；该基线已基本建立，剩余是 stronger rollback/release proof。

## Recommended Strategy

### Decision
采用 **approval-first + auth-aware domain-batched replacement**。

### Why chosen
- 它与当前 repo 真相一致：auth 已 landed、deploy split 基线已前进、真正剩余的是 approval + remaining owners + broader rollback proof。
- 它能把“如何从 partial hybrid 走到 full Rust replacement”变成主线，而不是继续围绕过时阶段定义空转。

### Scope guardrail
- 这份 remaining-flow 计划是执行顺序、owner 边界、team staffing 的真相源，不是已完成状态记录。
- 它不是 Phase A approval/review closeout 已完成，不是 Phase B auth/session hybrid closeout 已完成，也不是 Gate B.5 remaining rollback/release proof 已闭合。
- 它不证明 broad public `/api` cutover、storage/artifact ownership handoff、或 Python retirement 已发生。
- 在后续真实执行 slice 分别落地并带着独立验证证据关闭前，本计划中的各阶段都只能被引用为 blocker-burn-down sequencing，而不能被叙述为已完成迁移进度。

## Remaining Flow Plan

### Phase A — Approval / review closeout（必须优先，leader 主导，可 team 并行准备）
**目标**：把当前 artifact set 从 approval-ready 推到真正可执行的 reviewer packet，并把 auth hybrid 纳入 packet 真相。

**必须完成**
1. route-owner approval packet 补齐 auth hybrid 当前范围、rollback target、pending sign-off 项。
2. first live shadow sample-set approver review packet 收口。
3. job semantics ADR sign-off metadata 收口。
4. storage migration ADR sign-off metadata 收口。
5. blocker matrix / README / packet 对 auth 与 deploy split 的叙述同步，不再残留旧阶段措辞。

**进入条件**
- 现有 packet/ADR/policy docs 已存在。

**退出条件**
- route-owner packet、shadow packet、两份 ADR 都写清 approver action / pending fields。
- auth hybrid 范围已被 reviewer-facing 文档准确接纳，而不是散落在多个文档中。
- 无 broad cutover overclaim。

**验证**
- cross-doc truth alignment
- markdown lint
- docs tests / targeted grep

**适合 team 的 lane**
- A1：route-owner packet + manifest sync（含 auth hybrid）
- A2：shadow sample-set packet closeout
- A3：job semantics ADR sign-off prep
- A4：storage ADR sign-off prep
- A5：blocker matrix / README / verification index sync

**不适合 team**
- 最终 approval wording / scope freeze

---

### Phase B — Auth/session hybrid closeout（高优先级，leader 主导，team 可并行验证）
**目标**：把已经 landed 的 `/api/v1/auth` gateway→Rust hybrid，从“代码已切入”推进到“有清晰 gate、回滚、验证、approval scope 的受控 route family”。

**为什么单列**
- auth 不再是未来 handoff；它已经是当前唯一进入 public-route hybrid 的 family。
- 若不先把 auth closeout 做扎实，后续 public route family 迁移会缺少第一条真实路线模板。

**必须完成**
1. auth gateway success-path verification bundle（register/login/refresh/me/update_me/register-status）。
2. direct FastAPI vs gateway→Rust parity/差异边界说明。
3. refresh replay / JWT / bcrypt / provider credential decrypt stop-line 明确化。
4. auth rollback drill 固化为 operator-ready 路径（`AUTH_API_UPSTREAM -> Python`）。
5. 明确 auth 的最终收敛策略：
   - 短期：保持 gateway hybrid + Python rollback target
   - 长期：在 broad cutover / Python retirement 前移除 Python auth router 依赖

**进入条件**
- Phase A 至少完成 packet truth alignment。

**退出条件**
- auth hybrid 的 owner chain、rollback path、verification path、approval scope 全部明确。
- opt-in smoke / E2E 入口已就绪，且 docs/test 能约束 auth hybrid 不被误写为 broad cutover。
- Python auth 仍作为 rollback target 时，这一事实被明确记录。

**验证**
- `backend/tests/integration/test_rust_public_auth_contract.py`
- `e2e/tests/auth-gateway.spec.ts`
- Rust auth unit tests
- gateway manual checklist 文档核对

**适合 team 的 lane**
- B1：auth docs/packet/rollback/runbook sync
- B2：auth contract / integration verification lane
- B3：auth E2E / operator checklist lane
- B4：security/compatibility review lane

**不适合 team**
- 最终 auth owner-scope freeze
- direct Python auth removal decision

---

### Gate B.5 — Deploy split remaining rollback/release proof（leader 主导，team 可并行支持）
**目标**：在已完成 per-unit target/image/restart 基线之上，补齐后续 broader owner expansion 真正需要的 rollback/release proof。

**当前已完成的基线**
- per-unit Docker targets
- per-unit image refs / release tags
- service-scoped `--no-deps --force-recreate` restart evidence

**剩余必须完成**
1. 证明 migrated route family / runtime domain 的 rollback 不只依赖 gateway env flip。
2. 证明跨 distinct published units / versions 的回滚路径可操作。
3. 证明 broader owner expansion 不要求共享镜像整体回切。

**退出条件**
- broader route-family 或 runtime-domain 的 rollback proof 超越“只改 upstream env 并重建 gateway”。
- deploy docs 明确区分：已完成基线 vs 剩余 stronger proof。

**验证**
- per-unit rollback drills
- release topology review
- operator runbook walkthrough

**适合 team 的 lane**
- B5-1：release/build topology review
- B5-2：rollback drill evidence
- B5-3：deploy docs / operator runbook 收口

---

### Phase C — Remaining public read + control-plane contract internalization（适合 team 并行）
**目标**：在不扩大 public write owner 的前提下，继续把剩余 Python public read / control-plane contracts 系统化迁入 Rust parity/control-plane。

**优先域**
1. backup public read shadow contracts
2. remaining memory public read/control-plane
3. provider / prompt / model-policy read-heavy contracts
4. 其他适合 shadow/internalization 的 public read families

**进入条件**
- Phase A 完成
- auth hybrid closeout 已收口，不再与“auth 未来 handoff”混淆

**退出条件**
- 对应 public read contracts 在 Rust internal control-plane / parity payload 中稳定暴露。
- route-family docs/test 不 overclaim public write ownership。

**验证**
- focused pytest + cargo test/check/clippy
- contract map / shared fixture sync

**适合 team 的 lane**
- C1：backup read contracts
- C2：memory public read/control-plane
- C3：provider/model-policy read contracts
- C4：docs + contract verification

---

### Phase D — Python job runtime replacement by domain（强约束 team；准备可并行，owner flip 串行）
**目标**：把仍在 Python TaskIQ / scheduler 下的 job domains 逐域迁出。

**推荐顺序**
1. `memory_rebuild_runtime` remaining modes（`table_fill` / `all`）
2. backup/export/restore runtime domains
3. cron domains：moments / diary / backup cron
4. admin cleanup / long-tail background jobs

**当前 stop-line 纠偏**
- `memory_rebuild_runtime` remaining modes 仍是推荐顺序里的第一大域，但**不是当前 ready-now 的窄切片**。
- 当前 repo 真相只支持 vectors-only runtime owner transfer；`table_fill` / `all` 深度绑定 Python 的 table mutation / audit / token usage / per-instruction commit 语义。
- 因此在 Gate B.5 剩余 stronger rollback/release proof 继续推进的同时，若要重新打开 `table_fill` / `all`，前置不应是假装“再补一点 start/cancel/worker 胶水即可”，而应先收敛 table-fill mutation/audit foundation 或等价的单 owner 设计。

**进入条件**
- job semantics ADR 至少 approval-ready，最好已 sign-off
- Gate B.5 剩余 proof 不阻塞目标域的独立 rollback

**退出条件**
- Python 对目标域的 enqueue / consumer / scheduler responsibilities 已停用。
- Rust 对目标域成为唯一 producer/runtime owner。
- 无 dual producer / dual consumer。

**验证**
- queue inspection
- shutdown proof
- rollback / restore drill
- `AsyncJob` attribution parity

**适合 team 的 lane**
- D1：selected runtime domain implementation
- D2：shutdown / queue anomaly lane
- D3：verification / rollback lane
- D4：docs / owner-chain lane

**不适合 team**
- 最终某一 job domain 的 owner flip

---

### Phase E — Storage / artifact ownership handoff（leader 主导，team 做 compatibility/drill/evidence）
**目标**：把 uploads / exports / backups / restores / cleanup authority 从 Python 迁到 Rust。

**执行顺序**
1. export discoverability compatibility
2. backup archive compatibility
3. restore readability + stage-and-swap parity
4. uploads/media path compatibility
5. cleanup authority handoff（最后）

**进入条件**
- storage ADR 至少 approval-ready，最好已 sign-off
- mixed old/new artifact drill 已记录
- 相关 runtime domains 已迁出

**退出条件**
- Python rollback 后仍能发现、读取、下载、恢复 Rust-produced artifacts。
- old cleaner disablement proof 完整。
- cleanup authority 单链明确。

**验证**
- mixed old/new artifact drills
- export/download/list/restore e2e
- cleanup disablement proof

**适合 team 的 lane**
- E1：export/archive compatibility
- E2：backup/restore compatibility
- E3：uploads/media parity
- E4：cleanup handoff verification

---

### Phase F — Remaining public route-family migration + broad `/api` cutover（严格串行，leader 主导）
**目标**：在 auth 已 hybrid closeout、其他必要 route families 已有 matrix/approval 后，把 broad public `/api` traffic owner 从 Python 迁到 Rust。

**前置**
- Phase A-E 完成
- auth hybrid 已收口，并明确其如何从 hybrid 进入最终 Rust-owned end-state
- remaining public route families 已有 batch matrix / approval / rollback target / dependency annotations
- Gate B.5 剩余 broader rollback proof 完成

**退出条件**
- `nginx.conf` 的 broad public `/api` 默认 upstream 指向 Rust owner surface，而不是 Python。
- Python 不再承载主 public ingress。
- auth 不再只是 gateway special-case hybrid，而是进入最终统一 public route-owner 结构。

**验证**
- Python-only → hybrid → Rust-owner 三态回放
- public API parity suite
- route-owner rollback drill

**适合 team 的 supporting lanes**
- F1：route-family migration matrix / approval prep
- F2：public API e2e parity suite
- F3：rollback rehearse / evidence lane

**不适合 team**
- broad `/api` owner flip 本身
- gateway default upstream 的最终改写与回切控制

---

### Phase G — Python retirement / Phase 5 decommission（最后单 owner 收尾）
**目标**：移除 Python backend、TaskIQ runtime、bridge envs、hybrid docs、fallback paths，使 Rust 成为唯一 backend/runtime/storage owner。

**进入条件**
- `phase5-decommission-blockers-20260329.md` 中 blocker 全部关闭
- public `/api` 已切到 Rust
- job runtime / scheduler 已迁完
- storage / artifact owner 已迁完
- approval/review gates 已关闭

**退出条件**
- Python backend 不再挂 public routers
- Python auth router / fallback 不再承担生产语义
- Python TaskIQ broker/scheduler 不再承担生产 runtime 语义
- bridge envs / candidate-write toggles / auth hybrid docs 退役
- Rust 成为唯一 uploads/storage/archive/cleanup owner

**验证**
- production-equivalent compose topology 不再依赖 Python runtime roles
- decommission checklist green
- final rollback decision 是“退役 Python”，而不是保留 silent fallback

## Cross-phase hard stop lines
1. **Alembic remains the sole schema migration author**，直到 Python 退出所有生产写路径。
2. **auth 当前是 hybrid route family，不等于 broad `/api` cutover**；不得把 auth closeout 描述成 public ingress 全部迁出。
3. **任何 runtime-domain owner flip 都不得留下 dual producer / dual consumer。**
4. **任何 storage cleanup handoff 都不得早于 mixed old/new artifact drill + old-cleaner disablement proof。**
5. **deploy split 已有基线，但 broader owner expansion 仍需 stronger rollback/release proof。**

## Priority Order (what to do first)
1. **P0：Phase A approval / review closeout**
2. **P1：Phase B auth/session hybrid closeout**
3. **P2：Gate B.5 remaining rollback/release proof**
4. **P3：Phase C remaining public read + control-plane internalization**
5. **P4：Phase D Python job runtime replacement by domain**（其中 `memory_rebuild_runtime` remaining modes 当前仍保持 stop line，不作为 ready-now 窄切片）
6. **P5：Phase E storage / artifact ownership handoff**
7. **P6：Phase F remaining public route-family migration + broad `/api` cutover**
8. **P7：Phase G Python retirement**

## What should be leader-driven vs team-splittable

### Leader-driven（单 owner 串行）
- approval packet 最终 scope freeze
- auth hybrid 的最终 owner-scope freeze
- 任何 domain owner flip
- broad public `/api` cutover
- cleanup authority handoff
- final Python retirement decision / removal sequence

### Good for team splitting
- docs/approval prep lanes
- auth verification / operator evidence / security review
- contract internalization by independent domain
- runtime replacement prep by domain
- storage compatibility drills by artifact class
- route-family matrix / parity verification / rollback evidence lanes

## Execution Staffing Guidance

### Available-agent-types roster
- `planner`：总计划修订、阶段排序、风险矩阵
- `architect`：owner boundary、runtime/storage/job semantics 设计审查
- `critic`：计划质量 gate、阶段进入/退出条件审查
- `executor`：某一 Rust/Python domain 的实现 lane
- `debugger`：queue/runtime/rollback 异常定位
- `test-engineer`：contract/integration/e2e/rollback verification 设计
- `verifier`：收口证据、完成定义与 claim 验证
- `writer`：approval packet / ADR / operator docs / runbook 整理
- `security-reviewer`：auth/session/credential/storage cleanup handoff review
- `explore`：窄 repo mapping / owner surface grounding
- `git-master`：分批提交与 history hygiene

### Suggested team composition by phase
#### Phase A team
- worker 1 (`writer`)：route-owner packet + manifest sync
- worker 2 (`writer`)：shadow packet closeout
- worker 3 (`writer`)：job/storage ADR sign-off prep
- leader：scope freeze + blocker matrix sync

#### Phase B team
- worker 1 (`writer`)：auth docs/runbook/packet sync
- worker 2 (`test-engineer`)：auth contract/integration verification
- worker 3 (`security-reviewer`)：auth stop-line / compatibility review
- leader：auth owner-scope freeze

#### Gate B.5 team
- worker 1 (`architect`)：release/build topology review
- worker 2 (`executor`)：rollback drill support
- worker 3 (`verifier`)：deploy docs / operator evidence
- leader：remaining gate verdict

#### Phase C/D/E team
- worker 1 (`executor`)：implementation lane
- worker 2 (`debugger`)：runtime / queue / rollback lane
- worker 3 (`test-engineer` or `verifier`)：verification lane
- leader：owner flip sequencing

#### Phase F/G team
- worker 1 (`executor`)：public API parity / gateway prep
- worker 2 (`test-engineer`)：public API parity + rollback drills
- worker 3 (`verifier`)：decommission checklist / evidence
- leader：actual cutover and retirement orchestration

## Launch Hints

### Ralph path
```bash
$ralph --no-deslop "Execute P0/P1 from .omx/plans/ralplan-backend-rust-full-replacement-remaining-flow-20260331.md: close approval packet truth and auth hybrid closeout first"
```

### Team path
```bash
$team "Execute Phase A from .omx/plans/ralplan-backend-rust-full-replacement-remaining-flow-20260331.md: close route-owner packet, shadow packet, ADR sign-off prep, and blocker-matrix sync in parallel lanes"
```

```bash
$team "Execute Phase B from .omx/plans/ralplan-backend-rust-full-replacement-remaining-flow-20260331.md: harden auth hybrid docs/tests/runbook/evidence only; do not broaden to broad /api cutover"
```

```bash
$team "Execute Phase D from .omx/plans/ralplan-backend-rust-full-replacement-remaining-flow-20260331.md: replace Python runtime ownership for one selected job domain only, with shutdown proof and rollback evidence"
```

## Team Verification Path
1. 每个 worker lane 必须提交 exact changed files + exact verification commands + PASS evidence。
2. leader 只在以下条件同时满足时才收口：
   - lane scope 无越界
   - owner chain 清楚
   - rollback target 明确
   - 无 broad `/api` / Phase 5 overclaim
3. Team 结束后，leader/Ralph 再做二次验证：
   - targeted pytest / cargo / e2e / markdownlint
   - packet / ADR / manifest / blocker matrix / ownership truth source cross-check
4. 若只新增 docs 而未缩小真实 blocker，要标记为 `evidence prep`，不得汇报为 `replacement progress`。

## Acceptance Criteria
1. 计划明确纠正 auth 当前已是 public-route hybrid，不再把它写成 Python-only future work。
2. 计划保留原始 phase matrix / hard stop rules / Alembic boundary。
3. 计划按当前现场给出从 auth hybrid + narrow candidate-write 到 Python retirement 的完整流程。
4. 每个阶段都列出进入条件、退出条件、验证、team 边界。
5. 明确区分 deploy split 已完成的基线与仍未完成的 stronger rollback/release proof。
6. 不把 auth hybrid 夸大成 broad `/api` cutover 或 Python retirement。
7. 仍把 approval/review gates 放在最前，而不是被已 landed 的 auth 代码掩盖。
8. 明确哪些工作适合 team，哪些必须 leader 串行。
9. 包含 RALPLAN-DR、ADR、available-agent-types roster、staffing guidance、launch hints、team verification path。

## Risks and Mitigations
- **风险：围绕过时 auth 阶段继续执行。**
  - 缓解：把 auth 升级为独立 closeout phase，并同步 packet/blocker matrix/README。
- **风险：把 auth hybrid 误报成 broad cutover。**
  - 缓解：保留 explicit stop-line，并要求所有验证输出都写清 rollback target 仍是 Python。
- **风险：重复做已完成的 deploy split 基线工作。**
  - 缓解：把 Gate B.5 聚焦到剩余 rollback/release proof。
- **风险：runtime/storage/public route 迁移顺序颠倒。**
  - 缓解：坚持 A → B → B.5 → C → D → E → F → G。

## Verification Steps
1. 复核 auth hybrid 真相：`docs/backend-rust/route-owner-manifest-v0.md`、`nginx.conf`、`docker-entrypoint.sh`、`rust/crates/api-shell/src/public_api/{mod,auth}.rs`。
2. 复核 approval/blocker 真相：`docs/backend-rust/route-owner-approval-packet-20260328.md`、`docs/backend-rust/phase5-decommission-blockers-20260329.md`。
3. 复核 Gate B.5 当前状态：`docs/backend-rust/deploy-split-review.md`、`docs/backend-rust/deploy-unit-restart-drill-20260331.md`。
4. 复核 Python remaining owners：`backend/app/main.py`、`backend/app/taskiq_broker.py`、`backend/app/taskiq_scheduler.py`、`backend/app/services/backup_catalog.py`、`backend/app/services/backup_restore.py`、`backend/app/services/media.py`。
5. 复核 auth closeout verification assets：`docs/backend-rust/public-auth-gateway-verification.md`、`backend/tests/integration/test_rust_public_auth_contract.py`、`e2e/tests/auth-gateway.spec.ts`。
6. 确认阶段排序、priority、team lanes 已不再依赖“auth future handoff”旧假设。

## ADR
### Decision
采用 **approval-first + auth-aware domain-batched replacement** 作为 BlackBox backend-rust 剩余替换主线。

### Drivers
- auth public route hybrid 已 landed，旧阶段定义失真。
- deploy split 基线已大幅完成，剩余 gate 已变窄。
- Python retirement 的真正 blocker 仍是 approval + remaining public route/runtime/storage owners。

### Alternatives considered
- 保留旧计划结构（拒绝）
- 把 auth hybrid 直接等价为 broad cutover（拒绝）
- approval-first + auth-aware replacement（采纳）

### Why chosen
它最符合当前 repo 真相，并且最能把后续执行重新对准真正还没完成的 owner replacement 与 decommission blockers。

### Consequences
- 短期重点从“再解释 auth 会不会 handoff”转到“auth 如何 closeout、如何纳入 approval、何时 retire Python auth”。
- Gate B.5 的工作重点从 topology existence 转到 stronger rollback/release proof。
- 后续阶段汇报必须更强调 blocker burn-down，而不是 landed code 数量。

### Follow-ups
1. 先执行 Phase A 文档/packet 对齐。
2. 紧接着执行 Phase B auth hybrid closeout。
3. 然后推进 Gate B.5 剩余 proof，并保持 `memory_rebuild_runtime` remaining modes 的 truthful stop line。
4. 若后续继续 memory runtime 域，先收敛 table-fill mutation/audit foundation，再考虑 owner flip。
5. 每阶段完成后同步更新 blocker matrix，而不是只更新 narrative 文案。

## Changelog vs older plans
- 保留：原始 2026-03-25 ralplan 的终局、phase matrix、hard stop rules、Alembic boundary。
- 修正：把 auth 从“未来 public write handoff”改成“已 landed hybrid route-family，需要 closeout 与最终 retirement”。
- 修正：把 Gate B.5 从“证明 split topology 是否存在”改成“补 stronger rollback/release proof”。
- 新增：按 2026-04-01 现场重排优先级、team 拆分建议和剩余执行顺序。
