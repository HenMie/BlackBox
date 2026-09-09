# 原生日记与动态界面验收

本报告是进行中的整改清单，不是 UI 通过报告。目标见[执行计划](../plans/diary-moments-ios-completion-2026-09-07.md)。测试使用真实 Rust API 与隔离数据库的明确夹具，不使用生产模拟成功路径；这些页面测试不调用模型。

## 已执行

- iPhone 17 浅色：登录、发现 → 动态、评论键盘、重启后的草稿恢复、伙伴主页、自动规则、关闭自动生成后读取历史日记、日记模型页均执行到达。发送按钮的 44pt 宽高断言和草稿原文断言通过。
- iPad Pro 13-inch (M5) 浅色、深色辅助功能字体：同一流程均执行到达，并调用横屏日记检查。横屏截图存在旋转过渡帧，不能以这张截图证明最终横屏排版正确；下一轮需等待窗口方向稳定再捕获。
- XCTest contrast/textClipped/sufficientElementDescription 审计收集全部问题后统一失败；没有忽略问题后宣称通过。当前尚无人工 VoiceOver 全遍历、Reduce Motion 实际设备设置或长列表性能通过证据。
- xcresult：`/tmp/blackbox-social-native-phone-verified.xcresult`、`/tmp/blackbox-social-native-ipad.xcresult`。截图及 accessibility tree 已导出到 [native-baseline](assets/diary-moments-20260908/native-baseline)。当前主导航实际为对话、伙伴、发现、我的四个 Tab，动态在发现页内；未凭计划中的旧“动态 Tab”描述擅自替换既有导航。

## 具体问题

| 优先级 | 页面与问题 | 影响及证据 | 状态 |
| --- | --- | --- | --- |
| P1 | 发现页加载失败被当作没有伙伴 | 原 `DiscoverView.loadCharacters` catch 清空列表，随后引导创建伙伴，掩盖网络失败 | 已改为 DiscoverStore 显式失败/重试，保留已知伙伴；首次失败禁用历史入口，3 项状态测试通过 |
| P1 | 评论恢复后输入框没有稳定的可访问名称 | 已恢复文本存在，但 accessibility tree 中 TextField 只有 value，没有 label | 已补“评论内容”名称；原生重启恢复断言通过 |
| P1 | 评论发送按钮可访问区域只有 22pt | 恢复场景树中按钮 frame 为 22×22，未覆盖标签预留的 44pt | 已补 contentShape，后续原生用例宽高 ≥44 断言通过 |
| P2 | 动态头像与姓名重复朗读 | header 原合并结果是同一姓名两次 | 已隐藏装饰头像的独立可访问项 |
| P1 | 自动规则、任务模型的次级值/分组文字对比度不足 | 系统 secondary 灰色偏淡，原选择值在大字体中触发裁切报告 | 已应用语义前景色、明确分组标题颜色及导航式 Picker；原选择值裁切报告消失，残余 contrast 报告仍需核对 |
| P1 | 日记阅读对比度审计失败 | iPhone 与 iPad（含横屏）均报告 contrast；Markdown 链接与正文的视觉区分也需复核 | 未完成 |
| P1 | 多页面文本裁切报告 | 动态（iPhone）、伙伴主页（iPad）、自动规则和任务模型均报告 textClipped | 未完成；测试已增加 detailedDescription 与 element 输出以定位确切元素 |
| P2 | iPad 伙伴主页过度拉宽 | 主操作及各区块几乎横跨整屏，阅读摘要过长 | 已对齐 760pt 阅读宽度，更新后的双外观截图已归档 |
| P1 | 日记大字体被重复缩放 | 页面 ScaledMetric 的结果再次经过 MarkdownUI 内部 ScaledFontSizeModifier；正文段落实际 214pt，超过单次缩放计算的 145.41pt 容差上限 | 已改为传入 17pt 基准值，由 MarkdownUI 缩放；先复现失败，再通过 iPhone/iPad 原生字号回归 |
| P2 | 日记缺少日期跳转、动态长文无法收起 | 原日记只有逐月箭头，原动态始终显示完整正文 | 已补系统日期选择器和按实际六行排版的可逆展开，双设备 UI 用例通过 |
| P1 | iPhone 配置只声明竖屏 | Dev/Prod 的 UISupportedInterfaceOrientations 都只有 portrait，无法满足计划中的横屏阅读 | 已同时增加左右横屏；独立旋转/返回竖屏用例通过，并核对整屏截图 |

## 正向证据与边界

页面使用 SwiftUI 系统导航、表单、开关、日期控件与 SF Symbols；日记及动态的正常竖屏截图未见内容互相覆盖。历史阅读在自动生成关闭时仍可进入，评论草稿在真实 App 重启后恢复。状态层最终 `make test-ios` 在 iPhone 17 与专用同型号 iPad 模拟器各 182 项通过，Networking 28 项通过；这不能抵消上述 UI 审计失败。

默认 iPad 模拟器出现截图超时及无法启动，未抹掉它的数据；另建 `BlackBox Social iPad`（`21828298-9AC7-4CF3-91EE-ED634F32310E`）完成上述测试。测试夹具账号已删除，隔离库 users 数回到 0。早期密码系统视图和错误导航定位造成的失败保留在 `/tmp/blackbox-social-native-*` 日志，不计为产品通过证据。

## 下一步

1. 核对剩余 contrast/textClipped 报告：动态正文和无模型提示截图未见实际裁切；日记关闭记忆状态浅色像素对比度为 4.83:1。保留原始报告，无忽略规则。Apple 也要求逐项调查可能的误报，不能把自动审计替代辅助技术实测：[官方审计说明](https://developer.apple.com/videos/play/wwdc2023/10035/)。
2. 修正 iPad 横屏验收：本轮 `app.windows.firstMatch` 的长宽等待未完成，测试在该处失败；当前尚无新的稳定横屏结果，已增加失败现场捕获。需要分辨窗口坐标与实际屏幕旋转，不能放宽为无条件通过。
3. 补日历/月列表、规则实际保存、任务模型有效配置及生成中前后台流程；补全主页面 VoiceOver、Reduce Motion、键盘和长列表验收。

![iPhone 评论恢复](assets/diary-moments-20260908/native-baseline/phone-light-comment-restored.png)

![iPad 伙伴主页基线](assets/diary-moments-20260908/native-baseline/ipad-light-partner.png)

## 本轮新增证据

- 2026-09-09：账号退出/重新登录与自定义服务器地址切换均在 iPhone/iPad 通过真实原生流程。任务、评论草稿按账号及服务器保持隔离，切回后恢复原状态；证据见 `native-updated/account-isolation-server-evidence.json`、`server-isolation-routing-evidence.json` 和对应 `server-switch-*` 结果。服务器不可达错误页、完整账号切换中的回复任务及辅助技术矩阵仍未完成。
- 2026-09-09：无效服务器配置、冷启动不可达重试、模型准备失败和结果待核实状态均已通过双设备原生验证。错误详情改为稳定中文，避免暴露 provider 原始英文和内部 error code；截图/结果见 `native-updated/startup-recovery-results.json`、`failure-recovery-results.json`。深色大字体、VoiceOver、横屏和全 App 性能仍需继续。
- 本地化后的失败/待核实用例已用全新构建和夹具在 iPhone/iPad 重新通过；当前错误截图显示稳定中文说明，旧 raw provider 文案仅作为修复前证据保留。
- 冷启动失败页同步移除 Networking 内部错误字符串，保留中文恢复动作；双设备回归通过。此项只覆盖会话恢复失败，完整网络错误/重试矩阵仍继续。
- 日记指定日期响应丢失后的重启重试已在 iPhone/iPad 通过，服务端任务和用量保持唯一；截图见 `native-updated/phone/ipad-light-diary-response-*`。这补齐了日记入口的传输故障证据，仍不覆盖所有物理网络与全辅助技术场景。
- 自动规则单测 8 项/双设备通过，覆盖三种模式和模板绑定；原生 UI 目前只实测开关与概率模式，随机时间段逐字段页面验收仍待补。
- 原生自动规则表单现已逐项检查定时、概率、随机时间段字段；iPhone 修正后通过，iPad 同一修改的首轮通过。仍需补模板选择的原生保存截图及深色大字体字段验收。
- 模板选择与规则保存现已在双设备通过，日记和动态各自的模板 ID 通过真实 API 返回值核对；仍需深色大字体下的表单和完整辅助技术审计。
- 最新完整审计仍暴露动态正文裁切报告、任务模型大字体空状态裁切、浅色记忆文字对比度以及 iPad 横屏未旋转；保留截图/AX 证据，不通过忽略规则关闭。
- 移除 `fixedSize` 后深色大字体仍给出同一正文 `textClipped` 报告，截图内容完整；归类为待真实辅助技术复核的未决项。
- 追加局部修复：关闭记忆状态使用正文色、模型空状态预留动态高度；设计颜色与 Moment 单测通过，完整大字体审计仍需重跑。
- 定位到对比度报告的日记来源并修复 `DiaryDetailView` 关闭状态颜色；下一轮需重新跑完整审计确认。
- 关闭记忆 Label 已改为显式正文色，模型空状态增加动态高度；最新深色审计仍未全绿，动态正文裁切和 iPad 横屏保持未决。

- 2026-09-09：生成/评论响应丢失后重启重试、任务观察离线后恢复，iPhone/iPad 均通过原生测试。真实 API 响应分别为 202/201，重试幂等键一致，任务/评论/用量未重复；截图与实际记录见 `native-updated/network-recovery-results.json` 及 `*-light-network-recovery-server-evidence.json`。这是隔离代理传输故障注入，账号/服务器切换和完整无障碍仍未覆盖。

- 2026-09-09：日记生成、动态生成及评论回复的离页/前后台/进程重启恢复通过双设备原生测试。真实 API/worker 配合测试专属可控 SSE，按任务 ID、结果引用、调用/用量和评论归因验收，浅色竖屏结果截图见 `native-updated/lifecycle-*-results.json` 及 `*-light-reply-complete-once.png`、`*-light-diary-reopened-existing-result.png`。断网、账号/服务器切换和完整辅助技术矩阵仍未完成；详细边界及初次测试失败原因见[执行记录](diary-moments-ios-completion-2026-09-07.md)。

- 2026-09-09：补齐自动规则保存/放弃修改与模型有效配置的真实 API 原生用例。自动规则 iPhone/iPad 各 1 项通过；模型保存/重启和无效参数恢复各 2 项通过，0 跳过。详见[执行记录](diary-moments-ios-completion-2026-09-07.md)与 `native-updated/settings-automation-results.json`、`settings-model-results.json`。
- 新发现并修复模型参数错误被键盘遮住：提交时移除焦点，失败滚动到错误行，保留输入；占位文字改用 bbSubtext。修复前 `phone-light-model-error-before.png` 与修复后 `phone/ipad-light-model-error-after.png` 已归档。该检查为浅色竖屏，不改变其余无障碍及生命周期未完成状态。

- `/tmp/blackbox-social-native-persisted-start.xcresult`：月份选择和长文展开/收起，iPhone/iPad 各 1 项通过。
- `/tmp/blackbox-social-month-design-tests.xcresult`：日记状态及颜色配对，iPhone/iPad 各 22 项通过，0 跳过。
- `/tmp/blackbox-diary-double-scale-repro.xcresult`：修改前原生测试复现重复字号缩放；`/tmp/blackbox-diary-single-scale.xcresult`：修改后同一测试 iPhone/iPad 各 1 项通过。
- `/tmp/blackbox-social-native-latest-audit.xcresult`：浅色/深色大字体共 4 次运行仍失败。iPhone 到达最终审计断言；iPad 在横屏等待处失败，未到达该轮任务模型页。此批发生于日记重复缩放修复前，不能冒充修复后的完整审计。
- [更新截图](assets/diary-moments-20260908/native-updated)包含双设备月份选择、长文展开前后、限宽主页和原生表单；日记深色大字体截图来自单次字号缩放回归通过后的版本。
- `/tmp/blackbox-diary-screen-orientation.xcresult`：iPhone 日记横屏、标题可操作/宽度检查及返回竖屏通过。原 app.screenshot() 在旋转后产生错误裁剪黑区，改采 XCUIScreen.main.screenshot() 后整屏证据正常，见 phone-light-diary-landscape.png。`/tmp/blackbox-diary-orientation.xcresult` 中 iPad 仍未旋转并最终达到 60s 测试期限，不计为通过；没有为了通过而延长等待或删除断言。
- 日记关闭记忆整行现固定正文色；动态正文裁切、模型空状态裁切和 iPad 横屏仍待真实复核。
- 日记状态/颜色双设备单测和 UIAcceptance 构建通过；完整审计仍保留裁切与 iPad 横屏未决。
- 聊天页未尊重 Reduce Motion 的两处位移/缩放转场已修复为减少动效时淡入；需要系统开关实测确认。

- 当前源码原生单元回归在 iPhone/iPad 各 183 项通过（366 次、0 跳过）；完整 UI 审计的裁切和 iPad 横屏问题仍单独保留。

- Reduce Motion 流程暴露 iPad 长文“展开全文”按钮未出现的问题，需修复几何测量/状态更新后重跑；不添加忽略规则。

- 长文展开按钮缺失的根因已修复：全文测量节点不再继承折叠行数限制；双设备长文展开/收起回归通过。Reduce Motion 系统开关仍需重新设置后做完整审计。

- 重启专用 iPad 模拟器后日记横屏/竖屏回归通过；此前失败归因于模拟器窗口状态，不代表全 App 横屏已完成。

- 登录页横屏和无障碍入口测试在 iPhone/iPad 通过；全 App 横屏矩阵仍未完成。

- 聊天空态 Reduce Motion 下的静态偏移已移除；普通模式入场动效保持。系统开关实测仍待完成。

- 伙伴主页记忆预览改为 LazyVStack，降低长列表一次性布局开销；仍需大数据量滚动实测。
- 完整原生单元回归在双设备通过 183×2；这不替代 UI 无障碍、横屏和长列表实际性能证据。

- 最近 UI 修复后的原生单元回归双设备通过 183×2；完整辅助功能审计残余仍保留。

- 后端 worker 故障矩阵和旧队列隔离测试重新通过，clippy 全 workspace 无警告；原生 UI 未决项不受此结果掩盖。

- 仓库级 make test 通过（Rust 503、前端 911），原生 UI 残余问题仍按设备与辅助技术证据单独记录。

- iOS 合同检查、Rust fmt 和仓库级测试门禁通过；Networking 独立 scheme 未配置 Test action，已记录为工具配置限制。

- StickerSearchTests 单独运行 6 项通过；上轮全量门禁的尾部挂起属于测试计划收尾问题。

- 重启 iPad 后完整浅色审计已成功进入横屏页面；剩余失败为具体无障碍报告，不再是窗口方向等待。

- 任务模型空状态改为可换行图标+文本容器；状态层测试通过，但完整深色审计仍需重新取得明确结果。

- 前端卸载竞态修复后的仓库级 make test 全部通过；原生 UI 未决项仍按独立证据记录。
