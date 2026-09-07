# 流式输出与 iOS 审校：逐项验收矩阵

依据：[原计划](../plans/streaming-and-ios-review-2026-09-06.md)。本矩阵将“实现存在”“确定性回归”“真实链路”“实际界面”分开判断；未直接验证的项目仍不算完成。

## 交付单元与实现要求

| 计划要求 | 当前证据 | 判定 / 剩余工作 |
| --- | --- | --- |
| B0 固定提交、未提交与新增文件范围；建立基线 | initial-status、initial-ios.patch、recent-ios-files；baseline-contract/ios 日志 | 已证实；原有变更保留 |
| B1 认证刷新/退出、服务器/账号隔离、媒体与恢复审校 | AuthSession/TokenStore/ClientSessionIsolation/MediaData/AccountCacheIsolation/ChatStoreRecovery 测试；审校报告 IOS-01–13 | 自动化与源码证据具备；真机/跨服务器实际操作仍缺 |
| A1 事件差量、序号、错误体、done 及终态 | chat-streaming-v1.md、openapi-mvp.md、chat_sse_contracts.json；Rust/iOS/Web 解码测试 | 已证实；状态转换表见流式契约 |
| A1 断线、主动取消、应用重启、服务进程中断分别处理 | run journal 所有权、原子收尾、取消、重建测试；iOS 持久化恢复测试 | 自动化已证实；真实设备网络/生命周期仍缺 |
| A1 新持久化结构的用途、升级及回退 | 0006_chat_run_journal.sql、流式契约“部署与回退”、iOS README | 文档及独立数据库迁移已证实；业务库未迁移 |
| A2 OpenAI 官方/兼容、Claude、Gemini 真正字节流读取 | provider-gateway text_stream；协议及 gated HTTP 测试 | 所有实现路径有确定性证据；各真实模型结果见下表 |
| A2 UTF-8/断包、空增量、结束标识、末尾 usage、HTTP/流内错误 | provider-gateway 27 项测试，含 shared request/image 参数一致性 | 已证实于确定性测试 |
| A2 不以完整结果切块替代；不支持路径显式失败 | stream_text 调用链、UnsupportedAdapter 分支及测试 | 已证实 |
| A2 日记/动态完整调用保留参数、认证与计费规则 | 完整和流式共用 text_generation_request；请求 parity 测试、Rust workspace 回归 | 源码/单元证据具备；真实 Swift 日记生成/回读与动态生成/评论/worker AI 回复通过；Terra 下聊天/日记记忆操作终态已完成 |
| A3 正文立即转发、传输及反向代理不整段缓冲 | handler gated test；production_nginx_forwards_first_text_before_generation_finishes | 仓库 Nginx + JWT + Rust HTTP 路径已证实；外部部署代理不能据此推定 |
| A3 背压与任务生命周期 | bounded channel、持久化 journal、断连继续及运行锁测试 | 普通流/断线、发送队列堵塞时取消、最终提交后释放运行锁均有专项证据 |
| A3 正文、最终消息、终态、重放及 usage 一致 | PostgreSQL 原子提交/回滚/重放、一次记账用例 | 已证实于数据库和 handler 集成 |
| A3 记忆写回一次，记忆失败不清空回复 | injected HindsightPort 集成：断线后完成、重放不重复 retain；失败 status=failed | 确定性集成通过；9 月 7 日切换 Terra 后，独立真实 Hindsight 抽取已 completed，失效模型配置已修正。新配置下完整聊天至记忆终态联调仍待补 |
| A3 未知 usage 不伪造实际零、各类中断明确失败 | provider/handler/iOS/Web 测试与 metadata | 已证实 |
| A4 iOS 即时正文、移除人为揭示延迟 | ChatStore 首段保持上游 gate 未释放时 text 已更新 | 状态层已证实；实际像素/UI 渲染仍待解锁验收 |
| A4 中文/emoji/Markdown内容、长回复、滚动、键盘与性能 | 正文/缓存/协议 Unicode 用例；气泡保持原有纯文本格式 | 内容一致性已证实；长文交互/渲染性能尚缺 |
| A4 同 run 去重、断网/前后台/页面重入/进程重启 | ChatStoreRecovery、PendingRunStore、RunStreamer 测试 | 自动化已证实；真实设备/网络操作尚缺 |
| A4 失败正文、重试分支、历史/缓存及身份隔离 | ChatMessageCache/ChatTree/ChatStoreRecovery/账号隔离测试 | 已证实于自动化；无归属旧 pending 需人工迁移 |
| A4 Web 同协议兼容 | 9 项协议测试、真实 Rust/Nginx API、892 项 Web 回归；专用 cancel 动作 | 数据/组件证据具备；浏览器实际操作待解锁 |
| B2 功能、并发、错误、生命周期审校与修复 | 审校报告 26 项问题；对应代码与针对性测试 | 已交付源码审校及修复结果；未声明穷尽每种未改动表单组合 |
| B2 深浅色、Dynamic Type、VoiceOver、减少动效、iPad | 模拟器应用测试可构建运行；CUA 返回 Mac locked | 缺实际视觉/辅助功能操作证据 |
| B3 范围、问题、根因、位置、修复、测试及剩余问题报告 | ios-review-2026-09-06.md | 报告已交付；最终联合通过结论仍不成立 |

## 原计划 A 的六项验收标准

| 编号 | 要求 | 判定 |
| --- | --- | --- |
| A-验收1 | 上游第一段受闸门控制，完成前下游与 iOS 已消费 | Rust handler、真实 Nginx HTTP、Swift Networking 和 ChatStore 状态层分别通过；iOS 实际屏幕仍缺 |
| A-验收2 | 长真实回复，开始/上游首段/下游首段/完成四时刻，多次更新 | 兼容协议与 Claude 原生的2048 token预算长回复分别成功，四时刻齐全，分别308/9次正文更新；Gemini/官方直连仍缺真实环境 |
| A-验收3 | 显示/持久化/重放一致，中文/emoji/Markdown不损坏 | 自动化及成功 Claude 请求通过；屏幕显示尚缺 |
| A-验收4 | 断线、409、过期认证、前后台与重启，无重复生成/消息/记账 | 确定性测试通过；真实设备场景尚缺 |
| A-验收5 | HTTP/流内错误、EOF、持久化失败不会成功 | 单元与数据库集成通过，实际上游缺终态时也确实报错 |
| A-验收6 | 分别记录各适配器单元、集成及真实结果；缺环境明确标出 | 记录已完成；Gemini/官方直连真实验证尚未完成；兼容长回复已通过 |

## 原计划七项验证与收尾

| 编号 | 要求 | 证据 / 判定 |
| --- | --- | --- |
| 收尾1 | 初始 contract/iOS 基线与针对性修复回归 | 基线日志与各 b1/a4/b2 日志，已执行 |
| 收尾2 | provider/api tests、fmt、workspace clippy/tests | continuation-rust-tests / continuation-rust-clippy 与数据库/代理专项，已执行 |
| 收尾3 | prompt-preview 及指定 lint 链 | 24 项定向测试与 final-frontend-lint，已执行 |
| 收尾4 | iPhone/iPad 自动化及受影响页面真实操作 | 两设备各115项全套通过，评论归属修复后各8项定向回归通过；桌面锁屏阻塞实际操作 |
| 收尾5 | 真实 Rust/provider；媒体、日记、动态和 Web 按范围回归 | 自动化及真实Swift认证/聊天链路已通过；真实媒体/日记/动态业务链已通过；真实 UI（模拟器）和 Hindsight Terra 终态已通过；真机及外部部署按用户要求暂缓 |
| 收尾6 | 协议、fixture、三份 OpenAPI 与说明同步 | make check-ios-contract 通过；协议和升级文档已同步 |
| 收尾7 | 联合报告与剩余项，区分自动化/模拟器/真机/真实模型 | 本矩阵及审校报告已交付；真机与完整联合验收未完成 |

当前结论：联合验收未完成。9 月 7 日按用户要求将流式/Swift 测试和 Hindsight 统一切换为上游有效 ID `gpt-5.6-terra`：Rust 真实流式 277 次增量、首段 5.8s、完成 16.7s；Hindsight 独立真实抽取 34.5s 后 completed。先前失效模型配置已修正。真机及 Gemini/官方直连真实调用按用户要求暂缓；代码逻辑/协议测试、Terra 真实流式和 Hindsight 终态已验证。
