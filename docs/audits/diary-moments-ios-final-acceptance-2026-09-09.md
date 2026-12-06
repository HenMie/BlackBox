# 日记与动态闭环最终验收（2026-09-09 基线，2026-12-06 复验更新）

状态：模拟器可验证尾项已收口；仅余需物理真机的 VoiceOver 与端到端真机复验边界。

## 已有充分证据

- Rust 任务模型、幂等、认领租约、worker 恢复和 Redis/PostgreSQL 故障：正常链路、5 项故障注入、旧队列隔离、clippy 均通过。
- 日记/动态生成、评论回复：iPhone/iPad 真实 API/worker 下离页、前后台、重启恢复通过；结果引用、身份归属和用量不重复。
- 响应丢失与断网：动态、评论、日记指定日期均可用原幂等键恢复，任务和结果不重复。
- 账号与服务器：真实退出/登录、服务器地址表单切换后，任务和草稿按账号/服务器隔离并可恢复。
- 回复期间换账号：iPhone/iPad 均验证甲账号回复在乙账号使用期间完成，乙不可见；切回甲恢复原评论及单条回复，任务、身份归属不变，上游调用和用量各一次。
- 主要页面方向切换：发现、日历、会话列表、聊天、伙伴主页、自动规则、动态评论、我的、设置和任务模型十个页面在 iPhone/iPad 浅色横竖屏均完成关键控件可操作及水平边界检查，归档 40 张截图与对应 AX 树。
- 千条动态：双设备实际分页、三轮滚动测量和滚动后的评论草稿输入通过；峰值物理内存分别为 86.97 MB / 91.92 MB，保留原始 CPU/内存/时钟指标。这是模拟器基线，未设真机性能结论。
- 配置：日记/动态任务模型保存、重启重读、非法参数恢复；自动规则定时/概率/随机时间段字段；日记/动态模板 Picker 绑定均通过双设备。
- 错误状态：无效服务器配置、冷启动不可达、模型准备失败、结果待核实均有中文稳定文案和恢复动作。
- 工程门禁（2026-12-06 最新复验）：`make test-ios`（Networking SwiftPM + iPhone/iPad 全量单测）、`make test-ios-prod`、`make check-ios-contract`、`make archive-ios` 与 `make package-ios-ipa` 均通过（见下方复验更新）。

## 2026-12-06 尾项收口与双模拟器复验

本次围绕 2026-09-09 遗留的 4 项模拟器可验证尾项完成根因修复与 iPhone 17 / iPad Pro 13-inch (M5) 双设备复验（全过程未添加任何 XCTest 无障碍忽略规则）：

1. **原生 UI 无障碍审计（`contrast`、`textClipped`、`sufficientElementDescription`）**
   - 色板与表单根因修复：校准 `bbSubtext`（`#635B55` / `#ADA49B`）与 `bbDanger`（`#A23E2B` / `#DB8E77`），覆盖基础与抬升表单表面双层级 WCAG AA 校验；将自动规则、任务模型与日期选择弹层的 `.confirmationAction`（iOS 26 深色液态玻璃白字对比度仅 2.25:1）替换为高对比 `.topBarTrailing` 杏茶文案按钮；为 `DiaryDetailView`、`CharacterAutomationView`、`TaskModelView` 补齐顶部导航渐变避让与区段标题密度校准（`模型`→`模型配置`）；为 `DiaryListView`/`CharacterDetailView` 预览文案引入字符级安全截断；`MomentCardView` 改按标准 `.large` 基准字号判定长文折叠（避免无障碍大字体下短动态被强行裁切）。
   - **iPad Pro 13-inch (M5)**：`testSocialLight()` 与 `testSocialDarkLarge()` 全套页面 **0 findings** 全部通过。
   - **iPhone 17**：`contrast` 与 `sufficientElementDescription` 在浅色与深色大字体下全部 **0 findings**；`partner`、`automation`、`automation-bottom`、`diary`、`diary-bottom`、`task-model` 均 **0 findings**；仅 `moments` 与 `comment-restored` 仍存在 1 条 iOS 26 XCTest 对 `SwiftUI.AccessibilityNode` 两行 CJK 正文的 `textClipped` 启发式告警（像素级边缘扫描 `IN=0/0/0/0, OUT=0/0/0/0` 确认无视觉裁切，iPad 同卡片 0 告警；按零忽略规则约束如实保留记录，待真机 VoiceOver 复核）。
2. **真实系统 Reduce Motion 实测**
   - 源码补全 `BBStaggeredEntrance`、`BBToast`、`CharacterDetailView` 光环呼吸、`ChatView` 空状态、`ConversationRowView` 呼吸点在 `accessibilityReduceMotion` 下的瞬时/淡入降级与运行中动态切换。
   - 双模拟器开启真实系统 `com.apple.Accessibility ReduceMotionEnabled=1`（测试内断言 `UIAccessibility.isReduceMotionEnabled == true`，结束后恢复为 `0`），运行 `testReduceMotionFlowAndLongMomentReversibility`：长动态展开/收起可逆、评论展开、伙伴主页、自动规则、日记详情在 iPhone 17 与 iPad Pro 13-inch (M5) 均通过。
3. **深色 + AccessibilityM 大字体 + 横竖屏 + 键盘组合**
   - 新增 `testDarkLargeLandscapeAndKeyboardReachability` 覆盖动态评论输入与旋转保草稿（发送钮 ≥ 44×44 可点击）、日记阅读（宽 ≤ 760pt）、任务模型参数输入。
   - 实测捕获并修复真实交互缺陷：无障碍大字体下 `TaskModelView` 的 `LabeledContent` 参数行会自动折行，导致点击整行中央无法聚焦 `TextField`；已为三个参数行补全整行点击聚焦（`.contentShape(Rectangle())` + `.onTapGesture` + 全宽输入框），双设备复跑全部通过。
4. **大数据量记忆列表分页与滚动性能基线（500 条）**
   - `MemoryListStore` 引入 `MemoryTransporting` 协议与真实 `offset` 分页（每页 50 条、跨页去重、跳过全 `invalidated` 页、预览模式保持单页 3 条），`MemoryListView` 接入触底加载与总数展示，新增 `MemoryListStorePaginationTests` 3 项单测通过。
   - `scripts/social-ui-fixtures.cjs` 新增 `memoryCount` 参数（按 Rust `memory_bank_id` 公式向隔离 Hindsight 桩灌数并记录真实分页请求）。
   - `testLargeMemoryListScrollPerformanceAndPagination`（500 条记忆，伙伴主页 3 条预览 + 列表 3×8 次上滑基准）双设备通过：
     - **iPhone 17**：实际触发 1 次预览（`limit=3`）+ 5 次分页（`offset=0,50,100,150,200`）；Clock 平均 **21.99 s**（RSD 2.40%）、CPU Time 平均 **3.26 s**（RSD 0.90%）、峰值物理内存 **85.71 MB**（RSD 0.12%）。
     - **iPad Pro 13-inch (M5)**：实际触发 1 次预览（`limit=3`）+ 6 次分页（`offset=0,50,100,150,200,250`）；Clock 平均 **21.64 s**（RSD 1.98%）、CPU Time 平均 **3.66 s**（RSD 0.67%）、峰值物理内存 **81.08 MB**（RSD 6.25%）。

## 仍需物理真机的验收边界

- **VoiceOver 真机实测**：Apple 明确说明 iOS Simulator 不提供 VoiceOver；真实朗读、焦点顺序与手势必须使用物理设备。现有 AX 树和自动审计仅作预检，不能替代真机验收（连同上述 iPhone `MomentCardView` 单条 `textClipped` 启发式告警一并在真机上复核）。依据：[Apple 无障碍测试文档](https://developer.apple.com/documentation/accessibility/performing-accessibility-testing-for-your-app)。
- **真机性能与端到端推送**：千条动态与 500 条记忆滚动基线均为模拟器数据，不替代真机性能结论；APNs/Bark 物理设备送达与签名分发需另行真机验证。

## 交付限制

- 隔离夹具不调用真实 LLM/外部 Hindsight；真实后端集成与推送链路另有后端测试覆盖。
- 本地提交不自动执行 `git push` 或远程标签创建，推送与发布由维护者显式触发。
