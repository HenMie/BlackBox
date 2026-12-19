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

<!-- impeccable:design-map -->
Name: BlackBox
Colors: primary: apricot-tea #A95536; secondary: moss #7A8B6F; tertiary: clay-red #A23E2B; neutral: ink #2B2622; neutral: warm-paper #FAF7F2; neutral: grey-brown #635B55; neutral: hairline #E8E2D9
Fonts: -apple-system (display, title, list-title, body, caption)
Type sizes: display 28px, title 17px, list-title 16px, body 17px, caption 13px
Spacing: cluster-inner 3px, cluster-gap 12px, card-padding 14px, page-gutter 16px, empty-padding 32px, touch-min 44px
Radius: composer 24px, bubble 18px, card 16px, button 12px, capsule 999px, inline-error 10px
North Star: "冬日茶室里的浮光素笺（Warm Paper Beneath Liquid Glass）"
Elevation:
- Web 管理端浮层微影（0 2px 8px rgba(43, 38, 34, 0.08)）：仅用于不支持原生 Liquid Glass 的 Web 管理端悬浮胶囊；iOS 原生端统一以 .glassEffect 取代手工阴影。
Don't:
- Don't 在消息流、卡片或列表项等正文内容层使用玻璃材质，也不把玻璃叠在玻璃上。
- Don't 使用已废弃的 `.toolbarBackground(_:for:)` 强涂导航栏底色，或用旧 `.regularMaterial` 替代 `.glassEffect`。
- Don't 把不透明 `Color.bbBackground` 整面覆盖到 `.medium` 半屏 Liquid Glass Sheet 上。
- Don't 在 `Button` 内嵌套 `Button`、用 `.onTapGesture` 替代可访问按钮、或把错误 Toast 挂在被当前 Sheet 遮住的父视图上。
- Don't 在容器外层写无效的 `.listRowBackground` / `.listRowSeparatorTint`，或对 `TextEditor` 漏加 `.scrollContentBackground(.hidden)`。
- Don't 引入自定义字体、粗体 SF Symbols、emoji 充当状态图标、或把后台管道术语（如「通知已提交 Bark」「已同步到记忆」）暴露在正常社交信息流中。
- Don't 做紫白 AI 风、霓虹、重玻璃拟态或对微信/Instagram 的视觉克隆。
Do:
- Do 浅色优先设计，并为深色模式与增强对比度（Increase Contrast）逐 token 定值，确保浅/深/高对比全量满足 WCAG AA。
- Do 在悬浮导航、输入栏、Toast、贴纸推荐条与半屏弹层使用原生 Liquid Glass（`.glassEffect`），并在 `accessibilityReduceTransparency` 开启时平滑回退到暖纸卡片 + `0.5pt` 发丝线。
- Do 为所有外层卡片声明 `.containerShape` 并用 `ConcentricRectangle` 保证嵌套同心圆角；暖白内容卡落在暖米白底上时勾 `0.5pt` 发丝线。
- (+5 more)
Components (14): Chat Bubble（签名组件）, Composer（悬浮玻璃输入栏）, Buttons, Inline Error（行内错误条）, Sheets & Modals（模态表单）, Empty State（空状态）, Partner Home Hero（伙伴主页高潮区）, Navigation, Primary Button, Floating Glass Composer, Liquid Glass Toast, Inline Error, Avatar — Fallback, Empty State
Full: .impeccable/design-full.md (read a section when you need its detail)
