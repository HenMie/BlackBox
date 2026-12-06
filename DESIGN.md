---
name: BlackBox
description: 淡雅、温暖、可信的关系型对话产品——iOS 客户端主导的统一设计语言
colors:
  apricot-tea: "#A95536"
  apricot-tea-dark: "#D98F6B"
  moss: "#7A8B6F"
  ink: "#2B2622"
  ink-dark: "#EDE8E0"
  grey-brown: "#635B55"
  grey-brown-dark: "#ADA49B"
  warm-paper: "#FAF7F2"
  warm-ink-dark: "#1C1A17"
  warm-white: "#FFFFFF"
  card-dark: "#26231F"
  hairline: "#E8E2D9"
  hairline-dark: "#3B352E"
  clay-red: "#A23E2B"
  clay-red-dark: "#DB8E77"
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
  bubble: "18px"
  card: "16px"
  button: "12px"
  capsule: "999px"
  inline-error: "10px"
components:
  bubble-outgoing:
    backgroundColor: "rgba(201, 111, 74, 0.15)"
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
    height: "50px"
    padding: "0 24px"
  toast:
    backgroundColor: "{colors.warm-white}"
    textColor: "{colors.ink}"
    typography: caption
    rounded: "{rounded.capsule}"
    padding: "10px 16px"
  inline-error:
    backgroundColor: "rgba(176, 82, 63, 0.08)"
    textColor: "{colors.clay-red}"
    typography: caption
    rounded: "{rounded.inline-error}"
    padding: "10px 12px"
  avatar-fallback:
    backgroundColor: "rgba(201, 111, 74, 0.15)"
    textColor: "{colors.apricot-tea}"
    rounded: "{rounded.capsule}"
    size: "44px"
---

# Design System: BlackBox

## Overview

**产品方向：优雅、轻盈、精致的聊天与社交体验**

BlackBox 是一个长期陪伴的关系型对话产品。界面优先服务于继续聊天、阅读近况和维护关系：层级清楚，常用动作容易触达，留白不挤占内容。温暖来自克制的杏茶色与自然节奏；可信来自状态、记忆、消耗和错误的明确呈现。纸张或档案隐喻不再作为页面结构依据。

材质纪律是系统的骨架:底层是纯色纸面,Apple 的 Liquid Glass 只留给导航栏、输入栏、Tab 栏和弹层,消息流本身不用玻璃。阴影几乎不用,层级靠材质和留白区分。动效是呼吸不是表演:全部弹簧动画(0.25–0.4s),流式回复逐段淡入,像有人在写而不是打印机在吐;系统"减弱动效"打开时,装饰性动效一律降级为淡入淡出。

标志性时刻有三个:聊天页顶栏头像 tap 进伙伴主页用系统 zoom 转场(头像放大展开成主页,像翻开 TA 的笔记本);新消息从输入栏方向"长"出来(上浮 + 淡入 + 角落展开);发送与流式落地各有一次轻触觉反馈。页面与区块首次出现错落入场(50ms 步进),伙伴主页的杏茶光环带 2.8s 慢呼吸。

已确认的视觉反参照:通用 AI SaaS 仪表盘、后台控制台气质、紫白 AI 风、霓虹未来感、喧宾夺主的玻璃拟态、对微信/Instagram 的直接克隆、猎奇式"中国风"拼贴。

**Key Characteristics:**

- 杏茶暖调纸面 + 单一陶土杏点缀,每屏主色不超过 2 处装饰性使用
- Liquid Glass 只做导航/输入栏/弹层,内容区保持纯色纸感
- 深色模式是重新设计的暖深灰,不是浅色的简单反色
- 系统字体 + 动态字体,数字等宽,可信感来自"不装"
- 关键状态双通道表达:图标/符号 + 文案,绝不只靠颜色
- 品牌签名是极淡的 ✦(透明度 ≤20%),只做页脚落款,不做主视觉

## Colors

2026-09-07 无障碍校准：浅色主色调整为 `#A95536`、辅助文字为 `#746B64`，使主按钮白字和普通辅助文字达到 WCAG AA。深色 token 不变；颜色资源与自动化对比度测试为验收依据。

2026-12-06 无障碍校准：辅助文字收紧至 `#635B55`（深色 `#ADA49B`）、错误色调整为 `#A23E2B`（深色 `#DB8E77`），确保在浅色/深色基础表面及系统分组/弹层抬升表面均满足 WCAG AA（灰褐 ≥ 6.2:1，陶红 ≥ 4.5:1），并由 `DesignAccessibilityTests` 覆盖基础与抬升双层级校验；主色 `#A95536` / `#D98F6B` 保持不变。

色板气质:冬日下午的茶馆——暖米白纸面上一点陶土杏,温暖但不甜腻。

### Primary

- **杏茶 Apricot Tea** (`{colors.apricot-tea}`,深色提亮一档 `{colors.apricot-tea-dark}`):全产品唯一强调色。用于发送按钮、主按钮、自己的气泡淡染底、无图头像兜底、选中态。深色模式不是反色,而是提亮保持可读性。

### Secondary

- **苔绿 Moss** (`{colors.moss}`):极少量用于成功/在线等正向状态,与圆点+文字同现。不做大面积铺色,不进入消息流。

### Neutral

- **暖米白 Warm Paper** (`{colors.warm-paper}`):浅色模式主背景,像再生纸,不刺眼。
- **暖深灰 Warm Ink Dark** (`{colors.warm-ink-dark}`):深色模式主背景,刻意不用纯黑。
- **暖白 Warm White** (`{colors.warm-white}`):浅色卡片与 TA 的气泡;深色模式卡片用 `{colors.card-dark}`。
- **墨灰 Ink** (`{colors.ink}` / 深色 `{colors.ink-dark}`):正文色,不是纯黑,带一点暖。
- **灰褐 Grey Brown** (`{colors.grey-brown}` / 深色 `{colors.grey-brown-dark}`):元信息专用——时间、token 消耗、记忆提示。不做主色变体。
- **极浅暖灰 Hairline** (`{colors.hairline}` / 深色 `{colors.hairline-dark}`):分隔线,几乎看不见,只起节奏作用。
- **陶红 Clay Red** (`{colors.clay-red}` / 深色 `{colors.clay-red-dark}`):唯一错误色,杏茶同族压饱和,永远与"图标+文案"同现。

### Named Rules

**The Two-Touch Rule(主色克制纪律).** 每屏主色的装饰性出现不超过 2 处(如:发送按钮 + 自己的气泡)。功能性状态豁免此纪律:未读数字胶囊、流式呼吸点、开关 tint、选中态是功能不是装饰。

**The Dual-Channel Rule(不靠颜色单通道).** 在线 = 圆点 + 文字;错误 = 图标 + 文案;记忆召回 = ✦ + 文字。任何关键状态去掉颜色后必须仍然成立。

**The Warm Dark Rule(深色不是反色).** 深色模式逐 token 定值(暖深灰底、杏茶提亮),禁止机械反色或纯黑背景。

## Typography

**Display Font:** 系统字体 SF / 苹方(`-apple-system, 'PingFang SC'`)
**Body Font:** 同上——不引入任何自定义字体
**数字:** 所有 token 消耗、时间等数字场景叠加等宽数字样式(`.monospacedDigit()`),避免跳动

**Character:** 可信感来自"不装"。全部映射到系统动态字体层级,天然支持 Dynamic Type;布局按 130% 字重不爆版验收。

### Hierarchy

- **Display**(semibold,28px,1.2):伙伴主页名字等大标题,少用。
- **Title**(semibold,17px,1.3):顶部栏伙伴名字。
- **List Title**(medium,16px,1.35):会话列表标题、空状态标题、行动按钮文字。
- **Body**(regular,17px,1.45):消息正文。1.45 行高是长文阅读舒适度的硬指标。
- **Caption**(regular,13px,1.35):辅助信息——时间、消耗、记忆提示,永远配灰褐色。

### Named Rules

**The No-Costume Rule(不装原则).** 只用系统字体。任何"品牌字体"提案默认拒绝;个性靠色彩、圆角和留白表达。

**The Quiet Metadata Rule(元信息退后).** 时间/消耗/记忆提示一律 13px + 灰褐,不做主色变体、不加粗、不上主色。

## Layout

空间按沟通和阅读任务组织：iPhone 以自然单列为主，iPad 支持四个方向，正文宽度需约束，不能将手机表单横向拉满。当前日记阅读和动态流以 760pt 为最大内容宽度。间距节奏以 8 为基础网格，常见值为气泡内边距 14×10、浮层 16×10、空状态整版 32。布局必须在辅助功能字体下检查换行、裁切和操作可达性。

页面底层采用统一纯色暖纸底色（`bbPaperBackdrop` → `Color.bbBackground`），深色模式自动切换至暖深灰 `#1C1A17`，避免渐变底色在导航栏与弹层边缘降低辅助文案对比度，并与 Liquid Glass 层保持清晰材质边界。

## Elevation & Depth

系统几乎不用阴影。深度由三层材质表达:底层纯色纸面背景;导航栏、输入栏、Tab 栏用系统 Liquid Glass;长按菜单、确认框等弹层用玻璃。唯一允许的投影是浮层胶囊(Toast)上的一层极淡投影(墨灰 8% 透明度,模糊 8,偏移 2),用来把它从纸面上轻轻托起。

暖白表面(气泡、卡片、玻璃输入栏)落在暖米白底上时,边缘靠一圈 0.5pt 发丝线(`{colors.hairline}`)托住——这是本系统的勾边笔法,与阴影二选一,绝不同时出现。

### Shadow Vocabulary

- **浮层微影**(`box-shadow: 0 2px 8px rgba(43, 38, 34, 0.08)`):仅用于 Toast 等浮在内容上方的胶囊。其他场景一律不用阴影。

### Named Rules

**The Glass Discipline(材质分层纪律).** Liquid Glass 只属于导航栏、输入栏、Tab 栏和弹层。消息流、卡片、列表项保持纯色——内容一上玻璃,笔记本就变成了控制台。

## Shapes

形式语言是"柔和的纸物":聊天气泡 18px 连续圆角,卡片 16px,按钮 12px 或全胶囊,头像一律正圆形,行内错误条 10px。圆角是温暖感的主要来源之一,禁止尖锐直角出现在任何可交互元素上。图标用 SF Symbols,字重以 regular/light 为主,避免 bold 的笨重感。

## Components

### Chat Bubble(签名组件)

- **性格:** 笔记本上的两段对话,一淡染一素白,安静地区分你我。
- **我的气泡:** 主色淡染底(杏茶 15% 透明度,深色 20%)+ 墨灰文字。
- **TA 的气泡:** 暖白纯色(深色用卡片色)+ 墨灰文字 + 0.5pt 发丝线(`{colors.hairline}`)勾边;消息流不用玻璃。
- **形状:** 18px 连续圆角,内边距 14×10,正文 17px + 1.45 行高。
- **成簇节奏:** 同侧连续消息聚成一簇——簇内间距收紧(3),簇间松开(12);TA 侧头像只落在簇尾一条,中间条头像位留空保持气泡列对齐。最新一条从输入栏方向"长"出来(上浮 + 淡入 + 从角落 0.92 展开);历史分页插入的行不吃定向转场。
- **时间标:** >5 分钟间隔处落一枚居中胶囊(暖白底 + 发丝线 + 13px 灰褐等宽数字),是消息流的节拍器。

### Buttons

- **性格:** 一颗温润的陶土胶囊,全宽时像笔记本末页的落款。
- **Primary:** 杏茶实心胶囊（基准高度 50），文字使用 bbOnAccent；加载态保留文字占位并显示进度。禁用态通过系统 disabled 语义和命中行为表达，不降低正文对比度；当前加载态透明度为 0.75。大字体下必须确认文字未被固定高度裁切。
- **Ghost / 文字按钮:** 杏茶文字无底色,用于空状态行动点等次级场景。

### Toast(浮层反馈)

- **风格:** 暖白胶囊浮在内容顶部,图标 + 13px 文案;错误态图标与文字用陶红,成功态用墨灰 + 对勾。
- **行为:** 约 2.4s 自动消失;弹簧动画入场(0.3s),减弱动效时降级为淡入淡出。只用于轻量反馈,不打断流程。

### Sticker Suggestion(贴纸智能推荐条)

- **风格:** 输入栏上方浮出的小胶囊(暖白 + 发丝线,Toast 同族但更轻):40pt 贴纸缩略图 + "发这张贴纸?"13px 灰褐 + 关闭 ×;点缩略图即发送,不动输入框草稿。
- **行为:** 草稿 trim 后 2–20 字才匹配(防抖 400ms),只取 match 端点的一张最佳;× 关闭后同关键词不再打扰,换词重置;推荐失败一律静默。
- **动效:** 0.25s 弹簧浮出/收起(透明度 + 0.95 缩放),减弱动效时直出直没。

### Inline Error(行内错误条)

- **风格:** 陶红 8% 透明度底 + 陶红图标与 13px 文案,10px 圆角;图标与文案永远同现,不做颜色单通道。

### Empty State(空状态)

- **风格:** ✦ 签名(≤20% 透明度)+ 伙伴头像 + 一句话标题 + 一句说明 + 可选行动。聊天空态的破冰提示词用 TA 位气泡样式(暖白 + 发丝线),像 TA 递过来的第一句话。
- **纪律:** 图标浓度沿用 ✦ 签名纪律——淡、小、不做主视觉;禁止用 emoji 当页面文案;每个空状态一句话文案,不说教。

### Conversation Row(会话列表行)

- **风格:** 48px 圆头像 + 16px medium 名字 + 13px 摘要;右侧时间与状态(未读数字胶囊 / 流式呼吸点 / 置顶图钉)。
- **轻重:** 未读会话的摘要提到正文色(墨灰),已读退回灰褐;置顶行垫一抹极淡杏茶(6% 透明度,功能性状态,不占主色装饰预算)。

### Partner Home Hero(伙伴主页高潮区)

- **风格:** 头像垫一圈杏茶淡染光环(116px,全页唯一装饰性主色,2.8s 慢呼吸)+ 28px semibold 名字 + "✦ 共同记忆 X 条 · 相识于 <日期>"小字;主行动是杏茶胶囊 [和 TA 聊天]。
- **入场:** 从聊天页顶栏头像进入时走系统 zoom 转场(头像放大展开成本页);Hero → 主行动 → 各区块卡按 50ms 步进错落入场。
- **节奏:** Hero 是页面唯一的峰,下方区块卡(人格模板 / ✦ TA 的记忆 / TA 的日记 / TA 的动态)统一暖白 16px 圆角 + 发丝线,安静退后;记忆区块标题用 ✦ 代替 SF Symbol,呼应记忆召回语义。

### Avatar

- **风格:** 正圆形。有图显示图;无图兜底 = 名字首字(中/英文首字符)+ 主色淡染底,首字用杏茶 medium 字重。名字为空时回落到 ✦。

### Composer(聊天输入栏)

- **结构:** 上下两段式,一张玻璃卡(22px 连续圆角 + 发丝线):上半是输入区(17px,1–5 行自适应),下半是功能排——图片 / 贴纸 / 模型选择药丸居左,杏茶实心圆钮(发送)居右。
- **风格:** 功能图标灰褐 regular,38pt 触控位;模型药丸是功能排里唯一的胶囊(bbCard 底);发送钮可发时杏茶实心,不可发时灰褐 35%,0.25s 弹簧切换。
- **纪律:** 输入栏属于 Liquid Glass 三层之一,内容区气泡永不玻璃;推荐条、模型弹层等增强浮在输入栏上方,不嵌进输入区。

### Navigation

- **风格:** 导航栏、输入栏、Tab 栏使用系统 Liquid Glass 材质,不加自定义底色与之竞争;顶部栏伙伴名字用 17px semibold。页面转场以系统默认推拉为主;伙伴主页从聊天页进入时用头像共享元素的柔和放大,像翻开 TA 的笔记本。

## Do's and Don'ts

### Do:

- **Do** 浅色优先设计,再为深色模式逐 token 定值(暖深灰 `#1C1A17`,不反色、不纯黑)。
- **Do** 暖白气泡/卡片/玻璃输入栏落在暖米白底上时,勾 0.5pt 发丝线(`#E8E2D9`);勾边与阴影二选一。
- **Do** 消息流按"同侧成簇"排布:簇内收紧、簇间松开,TA 头像只落簇尾。
- **Do** 每屏主色装饰性使用控制在 2 处以内;状态用途(未读、呼吸点、开关、选中、置顶淡染)不计入。
- **Do** 关键状态永远双通道:图标/符号 + 文案,颜色只是加成。
- **Do** 元信息(时间、消耗、记忆提示)统一 13px + 灰褐。
- **Do** 动效只用 0.25–0.4s 弹簧动画;流式回复逐段淡入;尊重系统"减弱动效"并降级为淡入淡出。
- **Do** 把 ✦ 当作页脚落款:启动页、空状态、加载动画三处,透明度 ≤20%。
- **Do** 按 130% 动态字重验收布局,数字一律等宽。

### Don't:

- **Don't** 在消息流、卡片或列表项上使用玻璃材质——玻璃只给导航/输入栏/弹层。
- **Don't** 引入自定义字体、品牌字体或 bold 字重的 SF Symbols。
- **Don't** 用 emoji 当页面文案或状态图标;语义符号保持极简线条。
- **Don't** 给 Toast 以外的元素加投影;不用阴影堆层级。
- **Don't** 让错误、成功等语义色大面积铺底或单独靠颜色表达。
- **Don't** 把 ✦ 放大、加粗或做成 logo 墙;它永远是淡的、小的。
- **Don't** 做紫白 AI 风、霓虹、重玻璃拟态或对微信/Instagram 的视觉克隆。
