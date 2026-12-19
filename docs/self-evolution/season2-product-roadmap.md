# BlackBox EvoLoop 第二季：产品经理视角调研、体验打磨与新功能路线图

- **日期**：2026-12-19
- **定位基准**：[PRODUCT.md](../../PRODUCT.md)（iOS 100% 消费端 / Web 100% 管理员台）· [DESIGN.md](../../DESIGN.md)（冬日茶室里的浮光素笺 / Warm Paper Beneath Liquid Glass / iOS 27 HIG）· 自用及小圈子自签分发（零商业化变现噪音、零陌生人增长、零游戏化数值焦虑）
- **延续基座**：沿用第一季建成的 **BlackBox EvoLoop v1.1** 闭环（每代新鲜上下文 `evo-generator` → 独立只读 `evo-critic` 对抗评审 → 不可变评估器与全平台单测棘轮 → 原子本地提交与台账沉淀）

---

## 1. 产品经理视角调研与定位取舍

### 1.1 竞品与行业最佳实践洞察（2025–2026）

| 参考维度 | 行业标杆做法（Nomi / Kindroid / SillyTavern / Apple HIG） | 对 BlackBox 的启发与克制取舍 |
|---|---|---|
| **透明长期记忆** | Nomi 以可视化 Mind Map 呈现 AI 对用户的持续认知并支持纠偏；Kindroid 提供显式 Key Memories 锚定；用户最反感「黑盒失忆」。 | **重度采纳**：Rust 后端已内置 Hindsight `mental-models`（关系画像）、`query(recall/reflect)`（语义回忆/反思）、`operations`（异步入库追踪）与来源标签，仅未接入 OpenAPI/iOS——第二季直接打通为**「TA 眼中的我」+「问问 TA 记得什么」+ 记忆筛选与回收站**。 |
| **长周期聊天检索与珍藏** | SillyTavern 的核心留存优势在于全文检索、重要对话锚定与可导出归档；现代 iOS 通讯工具把「草稿持久化 + `[草稿]` 预览 + 回到底部胶囊 + 珍藏/搜索跳转 + 非破坏性归档」视为日用底线。 | **重度采纳**：补齐 SwiftData 对话草稿持久化、非破坏性刷新合并、悬浮液态玻璃回底胶囊、服务端对话全文搜索、消息「珍藏（书签）」、单对话 Markdown/JSON 导出与对话归档。 |
| **双向生活感与日常陪伴** | 顶级陪伴产品不仅能「被动问答」，更在共同生活流中形成双向呼应（日记回看、纪念日倒计时、生活动态互动）。 | **克制采纳**：补齐动态配图渲染，上线**「用户发动态 → TA 主动评论点赞并同步记忆」**双向互动，同时精修日记翻篇/重生成/检索与日历跳月/倒计时；**坚决拒绝**好感度进度条、抽奖/抽卡、3D 换装等游戏化噪音。 |
| **管理员运维可观测性** | 生产级自托管控制台需要「单屏看清成本/消耗、后台队列健康、用户诊断抽屉、错误与审计日志双向关联」，且不可靠颜色单通道表达状态。 | **重度采纳**：在纯管理台 `/admin/*` 内补齐平台 Token/费用汇总与后台任务健康度、用户详情抽屉与一键强踢会话、服务商模型删除影响计数与双通道状态标签、错误/审计日志深度筛选与原始 JSON 检查器。 |

### 1.2 明确不做的反方向（Anti-Goals）

- ❌ 不做商业化/订阅墙、公开角色广场、陌生人引导或好感度数值条；
- ❌ 不往 `frontend/` 回流任何消费端页面；
- ❌ 不碰已退役 `backend/`、历史 `docs/magi-goal/spiral-log.md` 或 `.env*` 凭据；
- ❌ 不引入第三方 Python 依赖，不破坏 iOS 27 Liquid Glass 材质分层、WCAG AA 三态对比度或「Token 数值不加 `~` 前缀」规范。

---

## 2. 第二季全代码库盘点核心发现

1. **生产级 P0 阻断缺陷（首代即修）**：`rust/crates/api-shell/src/social_notifications.rs:182` 中 `LEFT JOIN social_generation_tasks t ON t.id = n.task_id` 引用了不存在的列 `t.id`（实际主键为 `job_id`），导致 `blackbox-worker` 首次调度即 SQL 报错并 panic 退出；同时 `social_generation.rs:113-120` 丢弃了 8 项扩展采样/思考参数，`error_logs` 缺乏 `backend`/`ios` 来源记录，`admin.rs` 修改用户名漏写审计日志。
2. **高价值「后端已有、客户端未接」红利**：Hindsight `query`/`mental-models`/`operations`/`types+tags+status`、对话归档（`status_filter=archived`）、每对话 `generation_config` 独立调参、消息就地修正（不强制重生成）、`MomentResponse.media` 配图字段、`display_settings`（时间戳格式）、`vision` 贴纸模型、`GET /api/v1/media` 媒体库均已存在于 Rust 后端。
3. **12 项高感知 iOS 体验断层**：聊天草稿不落盘、切回前台刷新抹掉已翻阅的历史页、无回到底部胶囊、Markdown 原样裸露、全屏看图缩放后无法拖拽平移与保存、`Chat → 伙伴主页 → Chat` 无限叠栈且改名不刷新、模型切换清空对话采样参数并把 `max_tokens` 打到 65K、手动记忆盲等 3.5 秒、日历跨月闪屏且 `+` 预填旧月份并误放开未来日期写日记、日记缺上下篇翻阅且无重生成/删除、多身份在对话列表无快速切换入口、用量页切月全屏闪屏且无趋势图。

---

## 3. 第二季自进化代际排期（Gen 14 – Gen 21）

| 代际 | Backlog ID | 岛屿 | 级别 | 主题与核心交付 |
|---:|---|---|---|---|
| **Gen 14** | `EVO-S2-01` | `rust-reliability` | `P0` | **后端 P0 Worker 崩溃修复与可观测基座**：修复 `social_notifications.rs` `t.job_id` 致命 Bug（附真库验证）；透传社媒生成 8 项采样/思考参数；打通 `error_logs` 的 `backend` 5xx 记录与 `ios` 反馈来源；补齐管理员改名审计日志。 |
| **Gen 15** | `EVO-S2-02` | `ios-core` | `P0` | **iOS 聊天核心体验深度打磨**：SwiftData 对话草稿持久化 + 列表 `[草稿]` 标记；非破坏性 `refreshFromNetwork` 保留已翻阅历史页；`ScrollViewReader` + 悬浮液态玻璃「回到最新」胶囊；助手气泡暖纸 Markdown 渲染与安全复制选择；全屏图片缩放平移 + 保存/分享；模型切换保留 `generation_config`；修复 `Chat ↔ 伙伴主页` 无限叠栈与头像/名称即时同步。 |
| **Gen 16** | `EVO-S2-03` | `ios-core` | `P0` | **新功能 #1 — 对话全文搜索 + 消息珍藏（金句书签）+ 归档与导出 + 对话级微调**：Rust 新增消息搜索 / 书签切换 / 单对话 Markdown·JSON 导出接口并同步三份 OpenAPI；iOS 落地对话内搜索与跳转高亮、消息「珍藏」与珍藏列表、非破坏性对话归档与已归档视图、消息「仅修正文本」、单对话思考模式与采样快捷微调。 |
| **Gen 17** | `EVO-S2-04` | `ios-core` | `P0` | **新功能 #2 — 透明记忆 2.0（「TA 眼中的我」+「问问 TA 记得什么」+ 来源筛选与回收站）**：将 Rust 已有 Hindsight `query`/`mental-models`/`operations` 及 `types`/`tags`/`status` 参数完整接入 OpenAPI 与 iOS；落地「TA 眼中的我」心智画像卡片/编辑刷新、「问问 TA 记得什么」语义回忆/反思弹层、记忆来源/类型筛选条、准确计数与「已遗忘的记忆」一键恢复、手动记忆真实 `operationId` 轮询与重试。 |
| **Gen 18** | `EVO-S2-05` | `ios-ux-a11y` | `P1` | **新功能 #3 — 双向互动朋友圈 + 配图渲染 + 日记/日历深度打磨**：后端支持用户发布动态（可选配图并自动触发 TA 互动评论与记忆同步）、删除动态/评论、日记搜索与删除/强制重生成；iOS 补齐 `MomentCardView` 配图网格、用户「发一条动态」弹窗、混合流伙伴筛选与滚动收键盘；日记支持上下篇翻阅/复制分享/搜索/删除重生成；日历补齐年月滚轮直达、跨月平滑无闪屏、即将到来纪念日倒计时条、封堵未来日期写日记并统一走持久化生成意图。 |
| **Gen 19** | `EVO-S2-06` | `ios-ux-a11y` | `P1` | **个人中心、用量趋势图、媒体库与多身份闭环**：多身份模式下在对话列表顶栏增加轻巧身份切换胶囊；伙伴列表快捷发消息与防重复创建幂等保护；`UsageView` 原生 SwiftUI Charts 暖纸日趋势柱图 + 切月无闪屏 + 分类行点击筛选；接入后端既有 `display_settings`（时间戳风格）、`vision` 贴纸模型配置、批量设置拉取与「媒体与存储」共享相册清理页。 |
| **Gen 20** | `EVO-S2-07` | `web-admin-ops` | `P1` | **Web 管理台运维体验全面跃升**：新增平台用量汇总与后台任务健康接口、管理员强制登出会话接口、任务默认清空接口及错误/审计日志多维筛选与关联用户名；升级 `/admin` 总览可点钻取与健康面板、`/admin/users` 用户诊断抽屉与强踢会话、`/admin/model-presets` 双通道状态/删除影响计数/能力对齐/目录防重导入、`/admin/errors` 与 `/admin/logs` URL 状态同步/原始 JSON 详情检查器与一键复制（全量双语无孤儿键）。 |
| **Gen 21** | `EVO-S2-08` | `meta-harness` | `P1` | **Season 2 元进化收口与全平台发布门禁**：将第二季关键结构性防线晋升为 `invariants.py` 永久规则（40 → 48+ 项）并补齐正/反样例单测；临时拉起本地 Postgres 实测最新迁移与全量 Rust 测试；执行前端生产构建、iOS Dev/Prod（iPhone 17 + iPad Pro 13-inch M5）全量测试、无签名 Prod Archive & IPA 门禁与独立终审。 |
