---
name: BlackBox
description: 淡雅、温暖、可信的关系型对话产品——符合 iOS 27 HIG 与 Liquid Glass 材质纪律的统一设计语言
colors:
  apricot-tea: "#A95536"
  apricot-tea-dark: "#D98F6B"
  apricot-tea-hc: "#843A1F"
  apricot-tea-dark-hc: "#F0B190"
  moss: "#7A8B6F"
  moss-hc: "#4F6344"
  moss-dark-hc: "#A7BA9B"
  ink: "#2B2622"
  ink-dark: "#EDE8E0"
  ink-hc: "#14110F"
  ink-dark-hc: "#FFFFFF"
  grey-brown: "#635B55"
  grey-brown-dark: "#ADA49B"
  grey-brown-hc: "#47403B"
  grey-brown-dark-hc: "#D4CCC3"
  warm-paper: "#FAF7F2"
  warm-ink-dark: "#1C1A17"
  warm-white: "#FFFFFF"
  card-dark: "#26231F"
  hairline: "#E8E2D9"
  hairline-dark: "#3B352E"
  hairline-hc: "#B8AEA1"
  hairline-dark-hc: "#6B6258"
  clay-red: "#A23E2B"
  clay-red-dark: "#DB8E77"
  clay-red-hc: "#7D2516"
  clay-red-dark-hc: "#F2B09B"
typography:
  display:
    fontFamily: "-apple-system, 'PingFang SC', sans-serif"
    fontSize: "28px"
    fontWeight: 600
    lineHeight: 1.2
  title:
    fontFamily: "-apple-system, 'PingFang SC', sans-serif"
    fontSize: "17px"
    fontWeight: 600
    lineHeight: 1.3
  list-title:
    fontFamily: "-apple-system, 'PingFang SC', sans-serif"
    fontSize: "16px"
    fontWeight: 500
    lineHeight: 1.35
  body:
    fontFamily: "-apple-system, 'PingFang SC', sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.45
  caption:
    fontFamily: "-apple-system, 'PingFang SC', sans-serif"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.35
rounded:
  composer: "24px"
  bubble: "18px"
  card: "16px"
  button: "12px"
  capsule: "999px"
  inline-error: "10px"
spacing:
  cluster-inner: "3px"
  cluster-gap: "12px"
  card-padding: "14px"
  page-gutter: "16px"
  empty-padding: "32px"
  touch-min: "44px"
components:
  bubble-outgoing:
    backgroundColor: "rgba(169, 85, 54, 0.15)"
    textColor: "{colors.ink}"
    typography: body
    rounded: "{rounded.bubble}"
    padding: "10px 14px"
  bubble-incoming:
    backgroundColor: "{colors.warm-white}"
    textColor: "{colors.ink}"
    typography: body
    rounded: "{rounded.bubble}"
    padding: "10px 14px"
  button-primary:
    backgroundColor: "{colors.apricot-tea}"
    textColor: "{colors.warm-white}"
    typography: title
    rounded: "{rounded.capsule}"
    padding: "13px 24px"
  button-primary-disabled:
    backgroundColor: "{colors.hairline}"
    textColor: "{colors.grey-brown}"
    typography: title
    rounded: "{rounded.capsule}"
    padding: "13px 24px"
  toast:
    backgroundColor: "rgba(255, 255, 255, 0.78)"
    textColor: "{colors.ink}"
    typography: caption
    rounded: "{rounded.capsule}"
    padding: "10px 16px"
  inline-error:
    backgroundColor: "rgba(162, 62, 43, 0.08)"
    textColor: "{colors.clay-red}"
    typography: caption
    rounded: "{rounded.inline-error}"
    padding: "10px 12px"
  avatar-fallback:
    backgroundColor: "rgba(169, 85, 54, 0.15)"
    textColor: "{colors.ink}"
    rounded: "{rounded.capsule}"
    size: "44px"
---

# Design System: BlackBox

## Overview

**Creative North Star: "冬日茶室里的浮光素笺（Warm Paper Beneath Liquid Glass）"**

黑匣子是一个长期陪伴的关系型对话与陪伴产品，视觉体验优先服务于继续对话、阅读近况与维系连续记忆：层级清楚、触达自然、留白克制、日常久看而不疲倦。温暖来自低饱和的杏茶陶土与纸面呼吸感；可信来自状态、记忆、消耗与错误恢复路径的明确呈现。

材质纪律是整套系统对齐 **iOS 27 HIG** 的骨架：底层内容画布坚持纯色暖纸（`#FAF7F2` / `#1C1A17`），Apple 的原生 **Liquid Glass**（`.glassEffect`、系统导航栏、悬浮输入栏、可折叠 Tab 栏与半屏弹层）严格留给悬浮控制与导航层，绝不侵占消息流、卡片与列表内容。系统不再覆盖导航栏底色（禁用已废弃的 `.toolbarBackground(_:for:)`），让系统透明度滑块、边缘扩散与高光折射自然生效。动效是呼吸而非表演：全部弹簧动画（0.25–0.4s），流式回复逐段淡入；开启「减弱动态效果」时装饰性动效一律降级为淡入淡出或瞬时到位。

标志性时刻有三个：聊天页顶栏头像点按进伙伴主页走系统 `.zoom` 共享元素转场；新消息从悬浮玻璃输入栏下方柔和上浮长出；发送、流式落地、点赞与关键保存均伴随克制的 `.sensoryFeedback` 轻触觉反馈。页面与区块按数据加载完成时机错落入场（50ms 步进），伙伴主页的杏茶光环以 2.8s 慢呼吸。

已确认的视觉反参照：通用 AI SaaS 仪表盘、后台控制台气质、紫白 AI 风、霓虹未来感、喧宾夺主的玻璃拟态、对微信/Instagram 的直接克隆、猎奇式「中国风」拼贴。

**Key Characteristics:**

- 杏茶暖调纸面 + 单一陶土杏点缀，每屏主色装饰性出现不超过 2 处
- 原生 iOS 27 Liquid Glass 严格限定在导航栏、悬浮输入栏、Tab 栏、轻浮层与半屏弹层，内容区保持纯色纸感
- 深色模式是逐 token 定值的暖深灰（`#1C1A17`），并配备高对比度（Increase Contrast）与降低透明度（Reduce Transparency）回退方案
- 全套系统动态字体（Dynamic Type）+ 同心圆角几何（`ConcentricRectangle`）+ ≥ 44×44pt 触控底线
- 关键状态双通道表达：图形/符号 + 文案，绝不只靠颜色
- 品牌签名是极淡的 `✦`（透明度 ≤ 20%），只做页脚与空态落款，不做主视觉

## Colors

色板气质：冬日下午的茶馆——暖米白纸面上一点陶土杏，温暖克制，并在浅色、深色与增强对比度三态下全量满足 WCAG AA。

2026-09-07 无障碍校准：浅色主色收紧为 `#A95536`，主按钮白字达到 WCAG AA。

2026-12-06 无障碍与 iOS 27 校准：辅助文字收紧至 `#635B55`（深色 `#ADA49B`）、错误色定为 `#A23E2B`（深色 `#DB8E77`），覆盖基础与抬升表单表面双层级 WCAG AA（`DesignAccessibilityTests` 锁定）；同步为全部 9 组 `Colors.xcassets` token 补齐 **High Contrast（增强对比度）** 浅/深色变体，并补齐主按钮禁用态对比度安全的表面组合（`bbSeparator` 底 + `bbSubtext` 字，AA ≥ 4.5:1）。

2026-12-20 无障碍与全端校准：`BBAvatar` 无图兜底字色收紧至墨灰（`#2B2622` / 深色 `#EDE8E0`）以在 15%/20% 杏茶淡染底上保持 WCAG AA 对比度；聊天搜索/珍藏/归档、记忆心智模型、双向动态与媒体库、以及 Web 管理台日用量趋势图均沿用同一暖纸、0.5pt 发丝线与等宽数字纪律。

### Primary

- **杏茶 Apricot Tea** (`{colors.apricot-tea}` / 深色 `{colors.apricot-tea-dark}` / 高对比 `{colors.apricot-tea-hc}` & `{colors.apricot-tea-dark-hc}`): 全产品唯一强调色。用于发送按钮、主按钮、自己的气泡淡染底、无图头像兜底与选中态。

### Secondary

- **苔绿 Moss** (`{colors.moss}` / 高对比 `{colors.moss-hc}` & `{colors.moss-dark-hc}`): 极少量用于成功/在线等正向状态，永远与图标+文案同现，不做大面积铺色，不进入消息流。

### Tertiary

- **陶红 Clay Red** (`{colors.clay-red}` / 深色 `{colors.clay-red-dark}` / 高对比 `{colors.clay-red-hc}` & `{colors.clay-red-dark-hc}`): 唯一错误与破坏性语义色，杏茶同族压低饱和，永远与图标+文案同现。

### Neutral

- **暖米白 Warm Paper** (`{colors.warm-paper}`): 浅色模式主背景，温润不刺眼。
- **暖深灰 Warm Ink Dark** (`{colors.warm-ink-dark}`): 深色模式主背景，刻意不用纯黑。
- **暖白 Warm White** (`{colors.warm-white}` / 深色 `{colors.card-dark}`): 浅/深色卡片与 TA 的气泡表面。
- **墨灰 Ink** (`{colors.ink}` / 深色 `{colors.ink-dark}` / 高对比 `{colors.ink-hc}` & `{colors.ink-dark-hc}`): 正文色，略带暖意。
- **灰褐 Grey Brown** (`{colors.grey-brown}` / 深色 `{colors.grey-brown-dark}` / 高对比 `{colors.grey-brown-hc}` & `{colors.grey-brown-dark-hc}`): 元信息专用——时间、消耗、记忆提示与禁用按钮文案。
- **极浅暖灰 Hairline** (`{colors.hairline}` / 深色 `{colors.hairline-dark}` / 高对比 `{colors.hairline-hc}` & `{colors.hairline-dark-hc}`): 0.5pt 发丝线与禁用主按钮中性底色；增强对比度下自动加深以维持轮廓清晰。

### Named Rules

**The Two-Touch Rule（主色克制纪律）.** 每屏主色的装饰性出现不超过 2 处（如：发送按钮 + 自己的气泡）；且每张卡片/页面只保留一颗主按钮。功能性状态豁免此纪律：未读数字胶囊、流式呼吸点、开关 tint、选中态是功能不是装饰。

**The Dual-Channel Rule（不靠颜色单通道）.** 在线 = 圆点 + 文字；错误 = 图标 + 文案；日历事件 = 区分形状（心形/星形/圆点）+ 当日详情文案；记忆召回 = `✦` + 文字。任何关键状态去掉颜色后必须仍然成立。

**The Warm Dark & Contrast Rule（暖深与高对比纪律）.** 深色模式与增强对比度模式均逐 token 定值，禁止机械反色或纯黑背景；降低透明度（Reduce Transparency）开启时，所有 `.glassEffect` 浮层回退至纯色暖白/暖灰卡片 + 0.5pt 发丝线。

## Typography

**Display Font:** 系统字体 SF Pro / 苹方（`-apple-system, 'PingFang SC'`）
**Body Font:** 同上——不引入任何自定义字体
**Numeric Style:** 所有时间、计数、用量、百分比、滑块与参数输入统一叠加 `.monospacedDigit()`，防止实时变动抖动。

**Character:** 可信感来自「不装」。全部映射到系统动态字体层级（Dynamic Type），所有按钮与输入框采用 `minHeight` 而非固定 `height`，图标列与日历格采用 `@ScaledMetric`，确保 AX1–AX5 无障碍大字体下绝不裁切或重叠。

### Hierarchy

- **Display**（semibold, 28pt / `.title.weight(.semibold)`, 1.2）: 伙伴主页名字、用量主数字等大标题，少用。
- **Title**（semibold, 17pt / `.headline`, 1.3）: 顶部栏伙伴名字与主按钮文字。
- **List Title**（medium, 16pt / `.callout.weight(.medium)`, 1.35）: 对话列表标题、空状态标题、卡片标题。
- **Body**（regular, 17pt / `.body`, 1.45）: 消息正文与日记正文，1.45 行高是长文阅读舒适度的硬指标。
- **Caption**（regular, 13pt / `.footnote`, 1.35）: 辅助信息——时间、消耗、记忆提示，永远配灰褐色。

### Named Rules

**The No-Costume Rule（不装原则）.** 只用系统字体。任何「品牌字体」提案默认拒绝；个性靠色彩、同心圆角、材质分层与留白表达。

**The Fluid Floor Rule（弹性底线原则）.** 严禁对承载正文或按钮文字的控件写死 `.frame(height:)` 或 `.font(.system(size:))`；最低字号不低于 11pt（`.caption2`），最低触控命中面积不低于 44×44pt。

## Layout

空间按沟通和阅读任务组织，面向 **iPhone、iPad 与 iOS 27 可自由缩放窗口**以 `horizontalSizeClass` 响应式驱动（绝不依赖 `UIScreen.main` 或 `UIDevice.userInterfaceIdiom` 做布局分支）：

- **全局导航壳层**：4 栏 `TabView`（对话 / 伙伴 / 发现 / 我的）启用 `.tabViewStyle(.sidebarAdaptable)` 与 `.tabBarMinimizeBehavior(.onScrollDown)`；iPhone 底部悬浮 Liquid Glass Tab 栏随滚动收拢，iPad 顶部悬浮并可展开侧栏。
- **可读宽度约束**：阅读、对话、动态、日记、伙伴主页、日历与长列表内容列最大宽度 `760pt` 并居中；登录、注册、服务器配置等聚焦表单最大宽度 `520pt` 并居中；骨架屏与正文复用同一宽度容器避免加载跳变。
- **聊天滚入布局**：聊天输入栏通过 `.safeAreaInset(edge: .bottom)` 悬浮在 `ScrollView` 上方，让消息流自然从 Liquid Glass 输入栏后方滚过，避免生硬的实线切割。
- **弹层尺寸与键盘**：全部编辑/列表 Sheet 声明 `.presentationSizing(.form)` / `.presentationSizing(.page)` 与 `[.medium, .large]` 弹性高度；表单支持 `.scrollDismissesKeyboard(.interactively)`、`@FocusState` 回车流转及 iPad 外接键盘 `.keyboardShortcut`。
- **间距网格**：以 8pt 为基线（气泡 14×10、浮层胶囊 16×10、卡片内边距 14、空态 32、同侧消息簇内 3 / 簇间 12）。

## Elevation & Depth

本系统放弃「靠阴影堆层级」，完全依靠 **iOS 27 三层光学材质分层** 与 **0.5pt 发丝线勾边** 建立深度：

1. **纸面底景层**：纯色 `Color.bbBackground`（`#FAF7F2` / `#1C1A17`），无背景渐变漂移。
2. **纸面内容层**：纯色 `Color.bbCard`（`#FFFFFF` / `#26231F`）+ `0.5pt` 发丝线 `Color.bbSeparator` 内描边（`.strokeBorder`），用于 TA 的气泡、动态卡、日记卡、表单卡片。
3. **悬浮 Liquid Glass 层**：导航栏、Tab 栏、聊天输入栏、Toast、贴纸推荐条、全屏媒体关闭按钮与半屏 Sheet 均交由原生 Liquid Glass（`.glassEffect(.regular, in: ...)` / 系统栏与弹层）呈现，自动响应 iOS 27 系统透明度滑块、边缘扩散与高光；降低透明度时自动退化为纯色暖卡片 + 发丝线。

### Shadow Vocabulary

- **Web 管理端浮层微影**（`0 2px 8px rgba(43, 38, 34, 0.08)`）：仅用于不支持原生 Liquid Glass 的 Web 管理端悬浮胶囊；iOS 原生端统一以 `.glassEffect` 取代手工阴影。

### Named Rules

**The Glass Discipline（材质分层纪律）.** Liquid Glass 只属于导航栏、悬浮输入栏、Tab 栏、轻浮层与弹层。消息流、卡片、列表项保持纯色——内容一上玻璃，素笺就变成了控制台；且绝不把玻璃叠在玻璃上。

**The No-Override Bar Rule（系统栏不覆写纪律）.** 严禁使用 iOS 27 已废弃的 `.toolbarBackground(_:for:)` 强涂导航栏底色或旧 `.regularMaterial`；工具栏动作使用系统语义角色（`Button(role: .close)` / `Button(role: .confirm)` / `.cancellationAction` / `.confirmationAction`）并依托 `.tint(Color.bbAccent)`。

## Shapes

形式语言是「柔和且同心的素笺与玻璃」：

- **同心圆角几何**：所有外层圆角容器声明 `.containerShape(.rect(cornerRadius:, style: .continuous))`，内部嵌套输入框、子卡与缩略图使用 `ConcentricRectangle(corners: .concentric(minimum: 8), isUniform: true)`，保持视觉同心。
- **基准圆角**：悬浮输入栏 `24pt`、聊天气泡 `18pt`、内容卡片 `16pt`、独立输入/按钮 `12pt`、行内错误条 `10pt`、主按钮/胶囊浮层/头像全圆或胶囊。
- **图标与 AppIcon**：界面图标一律 SF Symbols（regular/light 为主，禁止 bold 笨重感）；AppIcon 为「匣 · 白文印章」多图层矢量（Icon Composer 分层 `.icon` 支持 Default / Dark / Mono 折射与透明模式，并保留无透明通道 1024px PNG 兼容归档）。

### Named Rules

**The Concentricity Rule（同心圆角纪律）.** 容器内嵌子元素不得随意手写冲突圆角；外容器挂 `.containerShape`，内容器走 `ConcentricRectangle` 或满足 $R_{\text{inner}} = \max(8, R_{\text{outer}} - \text{padding})$。

## Components

### Chat Bubble（签名组件）

- **性格:** 素笺上的两段对话，一淡染一素白，安静地区分你我。
- **我的气泡:** 杏茶淡染底（浅色 15% / 深色 20%）+ 墨灰文字。
- **TA 的气泡:** 暖白纯色（深色 `#26231F`）+ 墨灰文字 + 0.5pt 发丝线内描边；消息流不用玻璃。
- **形状与节奏:** `18pt` 连续圆角，内边距 `14×10`，正文 `17pt` + 1.45 行高；同侧成簇（簇内 3pt / 簇间 12pt），TA 头像只落簇尾；仅存在多分支时才附加带左侧边缘保护的横向切换手势，分支切换器为 `44×44pt` 触控位并支持 VoiceOver `.accessibilityAdjustableAction`。
- **时间标:** >5 分钟间隔落一枚居中暖白胶囊（`13pt` 灰褐等宽数字 + 发丝线）。

### Composer（悬浮玻璃输入栏）

- **结构:** 通过 `.safeAreaInset(edge: .bottom)` 悬浮在聊天流之上，采用 `24pt` 连续圆角 Liquid Glass（`.glassEffect(.regular, in: ...)`，降低透明度时退化为暖白卡 + 发丝线）。
- **交互与触控:** 上半为 1–5 行自适应输入框；下半左侧依次为图片、贴纸按钮，右侧为杏茶实心发送圆钮——全部功能按钮命中区域 ≥ `44×44pt`，支持外接键盘 `⌘Return` 发送；对话模型切换收进顶部栏右侧原生 `Menu`（仅存在多个可用模型时显示），保持输入区零技术噪音。

### Buttons

- **Primary:** 杏茶实心胶囊（`minHeight: 50pt` + 垂直内边距，随 Dynamic Type 自适应增高不裁切），文字使用 `bbOnAccent`；加载态保留占位并居中显示 `ProgressView`。
- **Disabled:** 中性 `bbSeparator` 底 + `bbSubtext` 文字（WCAG AA ≥ 4.5:1），视觉可一眼辨识不可点而不损失可读性。
- **Secondary / Ghost:** 杏茶描边或无底色文字按钮（命中高度 ≥ `44pt`），与主按钮构成唯一主次层级。

### Toast & Floating Pill（浮层反馈与贴纸推荐）

- **风格:** 原生 Liquid Glass 胶囊（`.glassEffect(.regular, in: .capsule)`，降低透明度时退化为 `bbCard` + 发丝线），图标 + `13pt` 文案；错误态用陶红图标与文字，成功态用墨灰 + 对勾。
- **无障碍与行为:** 出现时自动调用 `AccessibilityNotification.Announcement` 播报，支持轻触立即关闭；普通提示约 2.8s 自动消失，错误提示延长至约 4.0s 留出阅读时间；弹簧入场（0.3s），减弱动效降级为淡入淡出。

### Inline Error（行内错误条）

- **风格:** 陶红 8% 底 + 陶红实心感叹号图标 + `13pt` 文案，`10pt` 连续圆角；所有模态 Sheet 内的表单提交失败必须在 Sheet 内部用 `BBInlineError` 就地展示，绝不依赖被弹层遮挡的父页 Toast。

### Sheets & Modals（模态表单）

- **表面:** 半屏与表单 Sheet 保留系统 Liquid Glass 材质底面，不在顶层强涂不透明 `bbBackground` 阻断玻璃层次；列表类 Sheet 设 `.scrollContentBackground(.hidden)` 与透明/卡片行底自然衔接。
- **安全与退出:** 具备显式关闭按钮（`Button(role: .close)`）与语义确认按钮；所有带编辑态或异步提交的 Sheet 强制配备 `.interactiveDismissDisabled(hasChanges || isSaving)` 与放弃修改确认对话框。

### Empty State（空状态）

- **风格:** `✦` 签名（透明度 ≤ 20%，`.accessibilityHidden(true)`）+ 伙伴头像或细线条符号 + 一句话标题 + 一句说明 + ≥ `44pt` 行动按钮；禁止用 emoji 当页面文案。

### Partner Home Hero（伙伴主页高潮区）

- **风格:** 头像垫一圈 `116pt` 杏茶淡染光环（2.8s 慢呼吸，减弱动效时常亮）+ `28pt` semibold 名字 + 等宽统计小字；主行动为居中限宽杏茶胶囊 `[和 TA 聊天]`；聊天页头像进入走 `.zoom` 转场，下方关系档案区块按 `TA 的记忆` → `TA 的日记` → `TA 的动态` → `TA 的日历` 排布，统一暖白 `16pt` 圆角 + 发丝线 + `760pt` 可读宽度；`表达模板` 与 `自动写日记与发动态` 归位至伙伴编辑页。

### Navigation

- **风格:** `MainTabView` 为 4 栏 `.sidebarAdaptable` Tab 栏 + `.tabBarMinimizeBehavior(.onScrollDown)`；顶级页采用大标题滚动收拢，二级详情页采用 `.inline` 标题并统一 `.toolbar(.hidden, for: .tabBar)`；列表行优先使用原生 `NavigationLink`、`.swipeActions` 与 `.searchable`，保持系统左滑返回手势畅通。

## Do's and Don'ts

### Do:

- **Do** 浅色优先设计，并为深色模式与增强对比度（Increase Contrast）逐 token 定值，确保浅/深/高对比全量满足 WCAG AA。
- **Do** 在悬浮导航、输入栏、Toast、贴纸推荐条与半屏弹层使用原生 Liquid Glass（`.glassEffect`），并在 `accessibilityReduceTransparency` 开启时平滑回退到暖纸卡片 + `0.5pt` 发丝线。
- **Do** 为所有外层卡片声明 `.containerShape` 并用 `ConcentricRectangle` 保证嵌套同心圆角；暖白内容卡落在暖米白底上时勾 `0.5pt` 发丝线。
- **Do** 保证所有可交互控件命中区域 ≥ `44×44pt`，承载文本的按钮与输入框使用 `minHeight` 而非固定 `height`。
- **Do** 关键状态永远双通道（图形/符号 + 文案），日历多事件区分几何图形，所有动态数值/时间/Token 统一 `.monospacedDigit()`。
- **Do** 为所有可编辑/提交中的 Sheet 配置 `.interactiveDismissDisabled`、显式关闭按钮与弹层内 `BBInlineError`。
- **Do** 用 `horizontalSizeClass` 与 `520pt`/`760pt` 可读宽度约束适配 iPhone、iPad 与可缩放窗口，并补全常用 `.keyboardShortcut`。
- **Do** 尊重系统「减弱动态效果」，并在聊天发送、流式落地、点赞、选日与保存等关键节点提供克制的 `.sensoryFeedback`。

### Don't:

- **Don't** 在消息流、卡片或列表项等正文内容层使用玻璃材质，也不把玻璃叠在玻璃上。
- **Don't** 使用已废弃的 `.toolbarBackground(_:for:)` 强涂导航栏底色，或用旧 `.regularMaterial` 替代 `.glassEffect`。
- **Don't** 把不透明 `Color.bbBackground` 整面覆盖到 `.medium` 半屏 Liquid Glass Sheet 上。
- **Don't** 在 `Button` 内嵌套 `Button`、用 `.onTapGesture` 替代可访问按钮、或把错误 Toast 挂在被当前 Sheet 遮住的父视图上。
- **Don't** 在容器外层写无效的 `.listRowBackground` / `.listRowSeparatorTint`，或对 `TextEditor` 漏加 `.scrollContentBackground(.hidden)`。
- **Don't** 引入自定义字体、粗体 SF Symbols、emoji 充当状态图标、或把后台管道术语（如「通知已提交 Bark」「已同步到记忆」）暴露在正常社交信息流中。
- **Don't** 做紫白 AI 风、霓虹、重玻璃拟态或对微信/Instagram 的视觉克隆。
