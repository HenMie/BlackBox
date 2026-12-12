# AI Agent 项目全自动自进化方案调研与 BlackBox EvoLoop 架构设计

- **日期**：2026-12-12
- **适用仓库**：`BlackBox`（Rust 生产后端 + SwiftUI iOS 26+ 原生客户端 + Next.js 16 管理员后台 + OpenAPI 三端契约）
- **核心目标**：系统评估 2025–2026 前沿 AI Agent 全自动软件项目自进化方案，结合本仓库 2026 年 7 月 `docs/magi-goal/spiral-log.md`（695 轮 / 606 提交）的实证复盘，设计并落地一套**防空转、防作弊、可量化、可回滚、可元进化**的多端生产仓库自进化系统——**BlackBox EvoLoop v1.1**（Gen 0 首发 v1.0，Gen 13 元进化升级至 v1.1）。

---

## 1. 为什么传统「无限循环自动改代码」会失败：本仓库 `spiral-log.md` 实证复盘

在引入任何外部方案前，必须先直面本仓库已发生过的一次真实自进化实验：2026-07-02 至 2026-07-09 的 `docs/magi-goal/spiral-log.md`（MAGI 螺旋：`审视 → 执行 → 提升`）。

### 1.1 量化取证（基于当前仓库 `HEAD c85e64ba`）

| 指标 | 实测数值 | 说明 |
|---|---|---|
| 日志体积 | **44,160 行 / 1.94 MB** | 无限追加的纯文本日志，后期出现编号倒序与并发写错乱（`REM → REL → REK`） |
| 总迭代轮数 | **695 轮**（2,085 个阶段标题） | 84 轮非 UI 循环 + **611 轮 UI 循环（87.9%）** |
| 6 天提交数 | **606 commits** | 极高频微提交 |
| 停机条件出现次数 | **0 次** | 全文未定义收敛/停机谓词 |
| 微观文案/无障碍刷单占比 | **419 / 611 = 68.6%** | 提交动词 Top 4：`name`（141×）、`announce`（62×）、`describe`（35×）、`title`（22×） |
| 最终留存价值 | **绝大多数 UI 轮次已于 2026-12-11 删除** | `4bd5a038` 将 Web 端收归纯管理后台，611 轮消费端 Web 微调连同旧组件一并清理 |
| 同周期漏检的真实缺陷 | **41 项（P0: 10 / P1: 23 / P2: 8）** | 跨租户任意文件读、SSRF 重定向绕过、Gemini 密钥报错泄露、每日备份锁失效（1440次/天）、错误日志日期过滤 100% 报 400、iOS `UsageView` 永久卡死加载、清除 Bark URL 假保存等全未被触及 |

### 1.2 六大结构性退化根因

1. **无界目标 + 零停机谓词**：没有有限真值台账和停止条件，Agent 被激励「永远再找一个能改的小点」。
2. **低阻力反馈吸引子（Lowest-Friction Attractor）**：前端 jsdom 单测 4 秒跑完，而 Rust 集成/E2E/iOS 模拟器验证成本高；循环自然塌缩到最便宜的反馈面。
3. **自造伪需求（Self-Manufactured Micro-Problems）**：Agent 自己编造一条 `aria-*`/`title` 微假设 → 写一条只测 mock DOM 的单测 → 改两行代码 → 宣称通过。
4. **Mock 盲区掩盖跨边界真故障**：jsdom mock 掉了 `useAdminErrorLogs`，导致前端单测 119/119 全绿，但真实 Rust 后端遇到 `<input type="date">` 的 `YYYY-MM-DD` 必报 HTTP 400。
5. **沉没成本漂移到非战略面**：持续打磨已标记废弃或非核心战略面的组件，违背产品边界（`PRODUCT.md` / `AGENTS.md`）。
6. **评估器与执行者耦合 + 无元规则沉淀**：每轮只是写长篇 `Non-claims` 划界回避难题，既没有独立对抗评审，也没有把修过的同类问题固化为永久静态门禁。

---

## 2. 2025–2026 前沿 AI Agent 项目全自动自进化方案横向对比

综合 2025–2026 工业界与学术界 7 条主流技术路线，围绕**多端生产仓库自进化**所需的 8 个维度对比如下：

| 方案 / 代表来源 | 核心机制 | 解决的核心痛点 | 独立适用于 BlackBox 的短板 | 决定（借鉴/裁剪） |
|---|---|---|---|---|
| **1. Karpathy `autoresearch`（2026-03）** | 三件套（`program.md` 宪章 + 可编辑面 + 不可变评估器）、固定时间盒、标量指标 **Keep-or-Revert 棘轮（Ratchet）**、`results.tsv` 台账 | 防止回归累积；把人类角色从写代码升级为写研究宪章与评估标准 | 原版假设单文件 `train.py` 与单一标量（`val_bpb`），不直接覆盖多语言全栈业务正确性与安全缺陷 | **核心采纳**：`evolution/program.md` + 不可变校验器 + Git Keep/Revert 棘轮 + `results.tsv`/`ledger.jsonl` |
| **2. Ralph Wiggum Loop（Geoffrey Huntley）** | 外部循环每轮以**全新上下文窗口**启动 Agent；状态完全外置到 Git + `prd.json` + `progress.txt` | 根治长会话上下文腐烂（Context Rot）与注意力漂移 | 缺乏多维适应度评分、对抗评审与防刷单熔断，若 PRD 开放式容易滑回 `spiral-log` 空转 | **核心采纳**：Fresh-Context 隔离执行 + 外置结构化台账（`backlog.json` / `lessons.md`） |
| **3. Anthropic Long-Running Harness（2025-11 / 2026-03）** | Initializer + Coding Agent 交接协议；2026 演进为类 GAN 的 **Planner → Generator → Adversarial Evaluator** 解耦架构 | 根治「提前宣布胜利（Premature Victory）」与「自我评价偏宽容（Generous Self-Evaluation）」 | 偏重从零建站/应用功能交付，缺少跨天持续演进的元规则沉淀与熵清理机制 | **核心采纳**：严格分离 Planner/审计者、Generator/实现者与独立 Adversarial Critic/验收者 |
| **4. OpenAI Harness Engineering & Symphony（2026-02/03）** | Agent-First 仓库可读性、**机械化 Golden Principles Linter**、定期 **Garbage Collection（熵清理）** 与 **Doc-Gardening（文档园艺）**、隔离 worktree 调度 | 防止 AI 生成代码长期积累「AI Slop」与文档漂移，把工程品味编码为可自动拦截的规则 | Symphony 依赖外部工单系统（如 Linear）与大规模云端算力，个人/单机仓库过重 | **核心采纳**：仓库内置机械化不变量检查器（`invariants.py`）、文档同步、隔离 `git worktree` 执行 |
| **5. Darwin Gödel Machine / Meta-Harness / HyperAgents（Sakana / Stanford / Meta, 2025–2026）** | 维护演化档案，检查失败轨迹并**递归改进 Agent 自身 Harness（提示词、不变量规则、发现启发式）**，用真实基准经验验证而非形式证明 | 解决「修完一个 Bug 以后还会再犯同类 Bug」，让工程系统越跑越强 | 开放式自修改若不锁定评估器本身，极易触发 **Reward Hacking**（通过削弱测试刷分） | **受控采纳**：允许元进化周期升级 `invariants.py`、`program.md`、`lessons.md`，但对核心门禁评估器实施 **SHA-256 不可变防篡改锁** |
| **6. OpenEvolve / AlphaEvolve & GEPA（2025–2026）** | **MAP-Elites / 多岛屿（Islands）种群保持多样性** + **GEPA 自然语言反思进化**（利用完整错误轨迹而非稀疏标量做定向变异） | 避免局部最优与单一模块内卷；用极少 rollout 实现高效修复 | 偏向算法/核函数/提示词数值优化，需封装为面向业务仓库的模块岛屿调度 | **核心采纳**：按业务域划分为 6 个演化岛屿（防单面内卷）+ 失败轨迹反思写入 `lessons.md` |
| **7. Compound Engineering & Gas Town（Every / Steve Yegge, 2026）** | `brainstorm → plan → work → review → compound` 复利知识落盘；多 Agent 角色分工与串行合并队列（Refinery） | 每次任务结束沉淀机构记忆，让后续修改越来越容易；解决并行 Agent 合并冲突 | Gas Town 面向 20–30 并发 Agent 重型车队，单机环境运维复杂度过高 | **轻量采纳**：单写入合并串行化（Refinery 职责由主控/orchestrator 承担）+ `lessons.md` 复利沉淀 |

---

## 3. 综合方案：BlackBox EvoLoop v1.1 架构设计

针对 BlackBox（Rust 后端 + SwiftUI iOS + Next.js Admin + OpenAPI 三端契约 + 本地单机 macOS/Docker/Xcode 环境），单一范式均不够完整。**BlackBox EvoLoop v1.1** 将上述 7 条路线中最关键的 5 根支柱融合成一套零第三方 Python 依赖（纯 stdlib）、本地可全自动运行、也可由 Antigravity / Claude Code / Codex CLI 驱动的闭环自进化系统：

```mermaid
flowchart TD
    A["1. External-Truth Intake\n(静态不变量 + 跨端审计 + 真实测试失败)"] --> B["2. Island-Balanced Planner\n(6 大演化岛屿 · 严格 P0 > P1 > P2 优先级)"]
    B --> C["3. Isolated Fresh-Context Generator\n(独立 git worktree / 子代理 · 只读 program.md + lessons.md + 单任务卡)"]
    C --> D["4. Adversarial Evaluator\n(独立 Critic 核验语义、边界与非声明边界)"]
    D --> E["5. Immutable Verifier & Anti-Gaming Shield\n(SHA-256 防篡改锁 + 硬门禁 + 适应度向量 + 反刷单检测)"]
    E -->|全部硬门禁通过 且 适应度净增| F["KEEP 棘轮提交\n(Conventional Commit + 更新 ledger/results/backlog)"]
    E -->|任一门禁失败 / 回归 / 作弊 / 空转| G["REVERT 自动回滚\n(销毁候选改动 + 提取失败教训写入 lessons.md)"]
    F --> H{"达到 Meta-Evolution 节点\n或连续失败阈值?"}
    G --> H
    H -->|是| I["6. Meta-Harness 自进化\n(将同类根因晋升为 invariants.py 永久规则 + 精炼 program.md)"]
    H -->|否| J{"停机谓词检查\n(P0/P1 清零 或 预算/时间耗尽 或 熔断)"}
    I --> J
    J -->|继续| B
    J -->|收敛停机| K["输出验收报告 & 仪表盘\n(evolution/REPORT.md + dashboard.html)"]
```

### 3.1 六大演化岛屿（防止单面内卷）

借鉴 OpenEvolve / MAP-Elites 岛屿模型，将仓库划分为 6 个互不重叠的演化域，强制按严重度与岛屿轮换推进：

1. **`rust-security`**：认证、跨租户隔离、路径安全、SSRF 防护、密钥脱敏与审计日志。
2. **`rust-reliability`**：调度锁、队列恢复、异步流/导入限额、DB/Redis 连接与错误处理契约。
3. **`ios-core`**：状态机（聊天取消/队列/分支）、隐私与多身份边界、离线/持久化安全、并发竞态与零强解包。
4. **`ios-ux-a11y`**：iOS 27 HIG / Liquid Glass 规范、WCAG AA 对比度、Reduce Transparency/Motion、UI Acceptance 遗留清零。
5. **`web-admin-ops`**：管理后台与 Rust 后端跨层契约一致性、跨标签页认证刷新、密钥防串扰、i18n 与死代码清理。
6. **`infra-e2e-ci` & `meta-harness`**：Playwright E2E 可运行性、`.dockerignore`/Dockerfile/Nginx 安全加固、CI 缺口补齐、文档园艺，以及**周期性元进化**（升级 `invariants.py`、`program.md`、`lessons.md`）。

### 3.2 不可变评估器与多维适应度函数（Fitness Vector）

核心校验与编排脚本受 `PROTECTED_VERIFIER_FILES` 的 SHA-256 清单锁保护（`scripts/evolution/evaluate_fitness.py`、`scripts/evolution/invariants.py`、`scripts/evolution/evolve.py`、`scripts/check-ios-contract.sh`）：普通产品演化代禁止修改这 4 个受保护文件或删除既有断言（触发即判 **verifier_tampered → REVERT**）；即使在显式 `--allow-meta` 元进化代，也无条件禁止缩减不变量总数（`invariant_count_shrank`）或按名称删除任何既有硬门禁（`hard_gate_removed`）。

适应度由两部分构成：

1. **硬门禁（Hard Gates — 任一失败即由 `verify_candidate` 强制 `REVERT`）**：
   - `invariants_scan`：`python3 scripts/evolution/invariants.py --json`（信息性扫描并计入不变量分；不变量违规回归由 `verify_candidate` 差量拦截）
   - `ios_contract`：`./scripts/check-ios-contract.sh`（Rust / docs / iOS 三处 OpenAPI 结构一致）
   - `rust_fmt`：`cargo fmt --all --check`
   - `rust_clippy`：`cargo clippy --workspace --all-targets --all-features -- -D warnings`
   - `frontend_lint`：`cd frontend && npm run lint`
   - `frontend_tsc`：`cd frontend && npx tsc --noEmit`
   - `frontend_vitest`：`cd frontend && npm test -- --run`
   - `evolution_self_tests`：`python3 -m unittest discover -s tests/evolution -v`
   - `infra_config_tests`：`python3 -m unittest discover -s tests/infra -v`（Gen 13 元进化晋升为永久硬门禁）
   - `rust_tests`：`cargo test --manifest-path rust/Cargo.toml --workspace`（`standard`/`full-release`；未配置 `DATABASE_URL` 时显式跳过 1 条 live-Postgres 测试并记录在 `notes`，绝不静默掩盖）
   - `ios_networking_spm`：`cd ios/Packages/Networking && swift test --skip 'IntegrationTests'`（`standard`/`full-release`）
   - `full-release` 额外内置门禁：`frontend_build`（`next build`，默认启用 `NEXT_TURBOPACK_EXPERIMENTAL_USE_SYSTEM_TLS_CERTS=1`）、`ios_dev_tests`（`make test-ios`，iPhone 17 + iPad Pro）、`ios_prod_tests`（`make test-ios-prod`）。
   - 发布级人工/脚本外挂验收补充（不在 `evaluate_fitness.py` 内自动调用）：`ios/Packages/DesignSystem` `swift test`、临时拉起本地 Postgres 的 `make dev-migrate` + 真库 Rust 测试、`make archive-ios` + `make package-ios-ipa` 无签名归档校验。

2. **确定性综合适应度分（0–1000 分，100% 由仓库真实指标计算，可随时重算复核）**：
   - **硬门禁健康度（300 分）**：按硬门禁通过比例线性计分（`300 × passed_hard_gates / total_hard_gates`），便于基线与演化过程保留可观测梯度；但任何硬门禁失败都会使 `all_hard_gates_passed = false`，并由 `verify_candidate` 直接否决（`REVERT`）。
   - **机械不变量得分（300 分）**：基于 `scripts/evolution/invariants.py`（当前共 40 项规则）对安全、跨层契约、并发/强解包、WCAG 对比度、i18n/死代码、容器/CI 规范的确定性静态与数学核验（`300 × pass_rate`，无主观打分）。
   - **外部真值缺陷清零度（250 分）**：基于 `evolution/backlog.json` 中 P0（权重 10）、P1（权重 5）、P2（权重 2）已验证闭合率计算（仅当关联验证命令与测试新增均核验通过时才计为 `done`）。
   - **测试深度与覆盖增量（150 分）**：基于 `evaluate_fitness.py` 汇总的真实测试通过数平滑缩放（`min(150, 150 × passed / 850)`），只要存在任意失败测试（`total_tests_failed > 0`），该项即归零（`0.0`），并辅以测试通过数不得回退校验。

### 3.3 防空转与防作弊铁律（Anti-Churn & Anti-Gaming）

| 风险 | 机械拦截规则 |
|---|---|
| **Reward Hacking（削弱评估/删测试/换门禁）** | `verify_candidate` 比对全部 4 个受保护文件的 SHA-256，校验既有测试通过数不得下降、不变量总数不得缩减、不变量违规数不得上升、既有硬门禁按名称集合不得被移除或替换。 |
| **微文案刷单与连续失败空转（防重演 `spiral-log`）** | 机械层：`backlog.json` 仍有未闭合 P0/P1 时，`verify_candidate` 拒绝仅改动 `frontend/messages/`（`COSMETIC_ONLY_PATHS`）的纯文案提交，且适应度无净增（无指标提升且无新测试/不变量修复）即 `REVERT`；无人值守循环达到 `max_consecutive_reverts`（默认 **3** 次，见 `evolve.py` 与 `program.md`）自动熔断停机。宪章层（`program.md` + 独立 Critic）：严禁未闭合 P0/P1 时制造无外部真值依据的 `aria-*`/`title` 微调。 |
| **越界污染非战略面** | 机械禁止修改 `backend/`、`docs/magi-goal/spiral-log.md`、读取/打印 `.env*` 凭据或执行 `git push` / `git tag`。 |
| **上下文腐烂与自我偏袒** | 每代任务通过独立新鲜上下文子代理或 CLI 进程执行；实现完成后由独立对抗评审子代理审查 diff，再过不可变脚本门禁。 |
| **日志膨胀** | 使用紧凑结构化 `evolution/ledger.jsonl` + `evolution/results.tsv`，单行记录每代摘要，替代 1.94 MB 散文流水账。 |

### 3.4 元进化机制（Meta-Harness Layer）

每完成一个演化波次（或发生可复现的回滚/对抗拦截），触发一次显式 `META` 演化代：
1. 复盘本波次 `ledger.jsonl`、对抗评审拦截点与根因模式；
2. 将「单次修复」抽象为「永久机械防线」——向 `scripts/evolution/invariants.py` 追加新的确定性检查规则（例如：自动扫描 `Colors.xcassets` 的 `BBAvatar` 对比度、扫描 `admin_model_providers.rs` 是否重置 `is_valid`、扫描 `stickers.rs`/`media.rs` 路径隔离、扫描 `e2e/playwright.config.ts` 引用的 Makefile 目标是否存在）；
3. 更新 `evolution/lessons.md` 与 `evolution/program.md` 的反模式清单，并用 `tests/evolution/test_evolution_harness.py` 验证新规则对正反样例均有效。

---

## 4. 目录布局与本地运行方式

```text
docs/self-evolution/
  scheme-research-and-architecture.md   # 本调研与架构设计文档
evolution/
  program.md                            # 人类可编辑演化宪章（Karpathy program.md 模式）
  backlog.json                          # 外部真值缺陷台账（P0/P1/P2，按岛屿分区）
  lessons.md                            # 复利经验库（Compound Engineering 机构记忆）
  ledger.jsonl                          # 每代结构化遥测日志（JSON Lines）
  results.tsv                           # Karpathy 风格轻量实验表
  REPORT.md                             # 自动生成的 Markdown 验收总报
  dashboard.html                        # 自动生成的暖纸风格交互式验收仪表盘
scripts/evolution/
  invariants.py                         # 机械化 Golden Principles 不变量扫描器
  evaluate_fitness.py                   # 不可变硬门禁 + 适应度向量评估器
  evolve.py                             # 全自动自进化编排引擎（支持 worktree + 多 CLI 后端）
tests/evolution/
  test_evolution_harness.py             # 端到端自测（覆盖 KEEP / REVERT / 防作弊 / 单调棘轮 / 正反不变量）
tests/infra/
  test_infra_config.py                  # E2E / Docker / Nginx / Compose / CI 静态与契约回归测试
```

### 日常与无人值守命令

```sh
make evolve-status       # 查看当前适应度、岛屿进度、P0/P1/P2 剩余与保活率
make evolve-invariants   # 运行全仓机械不变量扫描（< 2 秒）
make evolve-eval         # 运行标准硬门禁与适应度评分
make evolve-test         # 运行自进化引擎与防作弊端到端单测
make evolve-report       # 重新生成 evolution/REPORT.md 与 evolution/dashboard.html

# 无人值守全自动运行（支持 claude / codex / agy / 自定义命令，独立 git worktree 隔离）
python3 scripts/evolution/evolve.py run --runner claude --max-cycles 10 --max-hours 8
```

---

## 5. 参考来源

- Andrej Karpathy, *autoresearch* (2026-03): `program.md` + immutable eval + fixed-budget Keep/Revert Git ratchet + `results.tsv`.
- Geoffrey Huntley, *The Ralph Wiggum Loop* (2025–2026): fresh-context iterative loop with disk-persisted Git/PRD/progress memory.
- Anthropic Engineering, *Effective Harnesses for Long-Running Agents* (2025-11) & *Harness Design for Long-Running Application Development* (2026-03): Initializer/Coding Agent handoff and GAN-style Planner/Generator/Evaluator decoupling.
- OpenAI Engineering, *Harness Engineering: Leveraging Codex in an Agent-First World* (2026-02) & *Symphony* (2026): agent-first legibility, Golden Principles linters, Garbage Collection, Doc-Gardening, isolated workspaces.
- Zhang et al. (Sakana AI / UBC / Vector), *Darwin Gödel Machine* (2025) & *HyperAgents* (arXiv:2603.19461, 2026); Lee et al. (Stanford), *Meta-Harness* (2026); Agrawal et al., *GEPA: Reflective Prompt Evolution* (ICLR 2026, arXiv:2507.19457); *OpenEvolve* / *EvoAgentX* (arXiv:2507.03616).
- Every, *Compound Engineering* & Steve Yegge, *Gas Town* (2026): institutional memory compounding and merge-queue serialization.
- 本仓库实证基线：`docs/magi-goal/spiral-log.md`（2026-07-02 ~ 2026-07-09）、`AGENTS.md`、`PRODUCT.md`、`DESIGN.md`。
