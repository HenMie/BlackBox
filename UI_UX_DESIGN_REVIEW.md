# BlackBox UI/UX 设计评审报告

**项目**: BlackBox — AI Companion with Long-term Memory
**评审日期**: 2026-02-11
**技术栈**: Next.js 16 / React 19 / Tailwind CSS 4 / shadcn/ui (new-york) / Framer Motion
**设计语言**: Apple-style Glassmorphism, OKLCH Color Space

---

## 1. 视觉设计与设计系统

### 当前优势

- **OKLCH 色彩空间的采用非常超前**。整个设计系统基于 OKLCH 定义颜色令牌，保证了在感知均匀性上的精确控制。亮色主题使用近零色度的中性灰，暗色主题使用暖色调炭灰（hue ~55），形成差异化的视觉温度，与"AI 陪伴"产品定位高度契合。
- **Glassmorphism 层次体系完整**。定义了四级玻璃效果（`glass` 40px / `glass-sm` 20px / `glass-panel` 组合态 / `glass-panel-solid` 60px），在 `frontend/src/app/globals.css` 中清晰定义，层次分明。
- **暗色模式的氛围光效果**。在 `frontend/src/components/app-layout.tsx` 中实现了绝对定位的模糊渐变圆，为暗色主题创造了温暖的环境光，增强了情感连接感。
- **图表颜色方案有辨识度**。5 个图表色涵盖蓝、青、暖、金、品红，在色相环上分布均匀。

### 发现的问题

**[High] ✅ 硬编码 OKLCH 值散落在组件中**

在 `app-layout.tsx` 和 `auth/layout.tsx` 中，氛围光效果的 OKLCH 值直接硬编码在 className 中（如 `bg-[oklch(0.20_0.03_45)]`），而非引用设计令牌。这导致：
- 主题一致性无法通过令牌系统管控
- 若需调整暖光色温，必须逐文件搜索修改

> **建议**: 在 `globals.css` 中为氛围光定义专用 CSS 变量（如 `--ambient-warm-1`, `--ambient-warm-2`），在明暗主题中分别赋值，组件引用变量而非裸值。

**[Medium] ✅ 排版尺寸缺乏系统化约束**

当前使用了 `text-xl`、`text-lg`、`text-sm`、`text-xs`、`text-[14px]`、`text-[15px]`、`text-[11px]`、`text-[10px]` 等混合 Tailwind 标准类和任意值。尤其在聊天区域：
- `message-item.tsx` 使用 `text-[14px]`
- `chat-input.tsx` 使用 `text-[15px]`
- `contact-list.tsx` 使用 `text-[10px]`

任意像素值打破了 Tailwind 的 4px 间距节奏，且无法通过主题令牌统一调整。

> **建议**: 建立明确的排版阶梯（如 body-lg=15px, body=14px, caption=12px, micro=11px），通过 Tailwind 的 `@theme` 扩展或 CSS 变量统一管控。限制任意值使用不超过 3 种尺寸。

**[Medium] ✅ 半透明背景值不一致**

Card 背景在暗色主题中定义为 `oklch(0.19 0.010 55 / 55%)`，但组件中存在多种不同透明度的临时写法：
- `bg-background/60`（social 页头部）
- `bg-background/70`（移动端底部导航）
- `bg-background/80`（移动端聊天头部）
- `bg-card/80`（聊天输入区）
- `bg-popover/95`（附件菜单）

> **建议**: 将常用的透明度层级收敛为 3-4 个语义化令牌（如 `--surface-overlay`, `--surface-panel`, `--surface-header`），避免组件间透明度漂移导致视觉层次混乱。

**[Low] ✅ 阴影系统缺乏统一令牌**

不同位置使用了 `shadow-lg`、`shadow-xl`、`shadow-2xl`、`shadow-sm`、`shadow-md`，以及自定义暗色阴影 `dark:shadow-black/30` 和 `dark:shadow-[0_0_16px_hsl(var(--primary)/0.25)]`。缺少统一的阴影语义层级。

---

## 2. 布局与响应式设计

### 当前优势

- **桌面端的侧边栏双模式设计精巧**。左侧面板在有内容时展开为 340px（56px 图标栏 + 284px 内容面板），无内容时收缩为 56px 纯图标栏。这种自适应宽度方案避免了空白浪费。
- **移动端底部导航使用了安全区域适配**。通过 `safe-area-pb` 类和 `env(safe-area-inset-bottom)` 正确处理了 iPhone 底部安全区域。
- **h-dvh 取代 h-screen**。使用动态视口高度单位，正确处理了移动端浏览器地址栏收缩问题。
- **聊天页的移动端/桌面端分流清晰**。通过 `md:hidden` 和 `hidden md:flex` 分别渲染移动端和桌面端视图，配合 `mobileShowChat` 状态实现联系人列表与聊天视图的切换。

### 发现的问题

**[High] ✅ 移动端联系人列表被渲染两次**

在 `frontend/src/app/page.tsx` 中，`ContactList` 同时作为 `AppLayout` 的 `leftPanel` 属性传入（供桌面端使用），又在移动端分支重新渲染了一次。两个实例独立管理状态，可能导致：
- 初始加载时的数据请求重复
- 内存占用不必要的增加

> **建议**: 移动端应复用同一个 `ContactList` 实例，通过 CSS 可见性或条件渲染控制显示，而非创建两个独立组件实例。

**[Medium] ✅ 社交页日记视图在窄屏下的布局紧凑度不足**

日记采用 `flex-col md:flex-row` 布局，移动端时日历和日记内容垂直堆叠。日历组件固定 `md:w-72`，在 md 断点处（768px）左右分栏时，日记内容区仅剩 ~440px（扣除 padding），空间较紧张。

> **建议**: 将分栏断点提升至 `lg`（1024px），或在 `md` 断点下让日历以折叠/抽屉形式呈现，将更多横向空间留给日记内容阅读。

**[Medium] ✅ 设置页缺少分组导航**

设置页将所有设置项以平铺 `Separator` 分隔的方式垂直排列，共 9 个区块。在内容较长时缺乏快速跳转能力。

> **建议**: 增加顶部锚点导航或 sticky 分组标题，让用户可以快速定位到目标设置区块。或考虑将设置分为"通用"、"AI 模型"、"数据管理"三个顶级分组。

**[Low] ✅ 底部导航栏高度使用固定 3.5rem**

`app-layout.tsx` 的 `pb-[calc(3.5rem+env(safe-area-inset-bottom))]` 使用了硬编码的 3.5rem。如果底部导航的实际高度因内容变化而改变，padding 将与导航不匹配。

---

## 3. 交互设计

### 当前优势

- **动画库设计精良且克制**。`frontend/src/components/motion.tsx` 定义了 5 种动画原语（PageTransition、MessageSlideIn、CardReveal、LikeBounce、FadeIn），持续时间均在 0.2-0.4s 的最佳范围，easing 统一使用 `easeOut`，体验流畅不突兀。
- **LikeBounce 的弹性序列自然**。`scale: [1, 1.3, 0.9, 1.1, 1]` 模拟了真实的弹性物理效果。
- **聊天输入区的细节打磨到位**。`Plus` 图标在菜单打开时 `rotate-45` 变为关闭符号、发送按钮的 `active:scale-95` 按下反馈、暗色模式下发送按钮的主色辉光都是优秀的微交互。
- **流式消息的三点脉冲动画**。使用三个圆点搭配 `animation-delay` 实现了优雅的 AI 思考指示器。

### 发现的问题

**[High] ✅ 虚拟化列表中的 MessageSlideIn 动画会导致性能和视觉问题**

`message-list.tsx` 中每个 `MessageItem` 都包裹在 `MessageSlideIn`（Framer Motion）中。但在虚拟化列表（`@tanstack/react-virtual`）环境下：
- 当用户快速滚动时，进出视口的消息都会触发入场动画，造成视觉闪烁
- Framer Motion 的 `initial`/`animate` 会在每次虚拟化重新挂载时重新播放
- 动画的 transform 可能与虚拟化的 `translateY` 定位产生冲突

> **建议**: 在虚拟化列表中禁用 `MessageSlideIn` 动画，或仅对新增消息（通过消息 ID 比对）应用入场动画，对已有消息直接渲染最终状态。

**[Medium] ✅ 附件菜单缺少动画退出效果**

附件弹出菜单已替换为 shadcn/ui 的 `DropdownMenu` 组件，自带 Radix UI 的进场/退场动画。

> **建议**: 使用 Framer Motion 的 `AnimatePresence` 包裹附件菜单，添加对应的 `exit` 动画。

**[Medium] ✅ 页面切换缺少 AnimatePresence 协调**

`PageTransition` 组件只有入场动画，没有包裹在 `AnimatePresence` 中进行新旧页面的协调过渡。当在 Messages/Social/Settings 三个 Tab 之间切换时，旧页面直接消失，新页面淡入，缺乏连贯性。

> **建议**: 在 `AppLayout` 的内容区域添加 `AnimatePresence mode="wait"`，使页面切换具有出场+入场的完整过渡。

**[Low] ✅ 联系人列表 FadeIn 延迟在重新渲染时会重复播放**

使用 `FadeIn delay={i * 0.03}` 为每个联系人添加级联淡入。但列表因搜索过滤或对话更新而重新渲染时，所有项目都会重新播放动画，造成不必要的视觉干扰。

---

## 4. 导航与信息架构

### 当前优势

- **三 Tab 导航架构简洁清晰**。Messages / Social / Settings 的顶层分类符合同类应用的用户心智模型。
- **桌面端图标栏 + 面板的双层导航**。56px 图标栏提供全局导航，展开的 340px 面板提供上下文导航（联系人列表），空间利用高效。
- **社交页的子 Tab 切换无 URL 变化**。Moments / Diary / Calendar 通过状态切换，避免了不必要的路由跳转和页面重载。
- **角色头像行作为内容过滤器**。Instagram Stories 风格的头像选择器同时承担了角色切换和视觉识别功能。

### 发现的问题

**[High] ✅ 社交页子 Tab 的 ARIA 语义缺失**

三个子 Tab 按钮使用了裸 `<button>` 元素，缺少：
- 容器的 `role="tablist"`
- 各按钮的 `role="tab"`、`aria-selected`
- 内容区域的 `role="tabpanel"`、`aria-labelledby`

屏幕阅读器用户无法理解这是一个选项卡导航。

> **建议**: 使用 shadcn/ui 的 `Tabs` 组件（已存在于 `src/components/ui/tabs.tsx`）重构社交页子 Tab，或手动添加完整的 ARIA 属性。

**[Medium] ✅ 桌面端图标导航缺少文字标签可见性**

图标栏使用 `title` 属性提供文字提示，但 `title` 属性在触控设备上不可用，且桌面端需要鼠标悬停等待才能看到。

> **建议**: 使用 shadcn/ui 的 `Tooltip` 组件替代 `title` 属性，提供即时的悬停提示。或在图标下方添加 10px 的微型文字标签（类似 iOS Tab Bar）。

**[Medium] ✅ 设置子页面缺少面包屑或层级指示**

设置的子页面（prompts、memory、tokens、stickers、characters/[id]）仅有一个返回按钮，缺少当前位置的文字指示。

> **建议**: 在设置子页面的顶部添加简洁的面包屑路径（如"设置 > 角色 > [角色名]"），或至少在返回按钮旁显示父页面名称。

**[Low] ✅ 没有 404 / 未找到页面的处理**

当前路由结构中未发现 `not-found.tsx` 页面。用户访问无效路由时的体验未知。

---

## 5. 可访问性与包容性

### 当前优势

- **focus-visible 环全局配置**。通过 `outline-ring/50` 为所有元素提供了焦点指示器。
- **触控目标尺寸保障**。使用 `@media (pointer: coarse)` 确保按钮在触控设备上至少 44px。
- **Radix UI 原语的 ARIA 支持**。shadcn/ui 的 Dialog、Select、Sheet、Popover 等组件内置了完整的 ARIA 属性。
- **sr-only 文本**。Sheet 组件关闭按钮附带了 `sr-only` 的"关闭"文本。
- **prefers-reduced-motion 尊重**。仅在非减弱动画偏好下启用平滑滚动。

### 发现的问题

**[Critical] ✅ 缺少 Skip-to-content 跳转链接**

整个应用没有 Skip-to-content 链接。键盘用户每次页面加载都必须 Tab 过侧边栏的所有导航元素才能到达主内容区域。这是 WCAG 2.1 AA 级别的 2.4.1 "绕过块" 准则的违规。

> **建议**: 在 `app-layout.tsx` 的 root div 内部最前方添加一个视觉隐藏但可聚焦的 Skip 链接：
> ```html
> <a href="#main-content" class="sr-only focus:not-sr-only focus:absolute ...">
>   跳到主要内容
> </a>
> ```
> 并在 `<main>` 元素上添加 `id="main-content"`。

**[Critical] ✅ 流式消息缺少 ARIA Live Region**

AI 回复通过 SSE 流式传输，内容逐字追加到消息气泡中。但消息列表和流式内容区域没有 `aria-live` 属性。屏幕阅读器用户完全无法感知 AI 正在回复或回复的内容。

> **建议**: 在消息列表末尾添加一个 `aria-live="polite"` 的隐藏区域，当流式消息完成时，将完整回复文本注入该区域供屏幕阅读器播报。避免在流式传输过程中频繁更新 live region。

**[High] ✅ Moment Card 图片的 alt 文本为空**

`moment-card.tsx` 的 `<img alt="">` 使用了空 alt。对于社交动态中 AI 生成的图片，空 alt 意味着屏幕阅读器用户完全无法了解图片内容。

> **建议**: 使用 moment 的 `content` 文本作为图片的 `alt` 描述，或提供"AI 生成的配图"等通用描述。

**[High] ✅ 消息操作按钮缺少 aria-label**

消息的复制、编辑、重新生成、删除按钮仅使用 `title` 属性，但 `title` 不等同于 `aria-label`。部分屏幕阅读器不会读出 `title`。

> **建议**: 为所有图标按钮添加 `aria-label` 属性，或在按钮内部添加 `<span className="sr-only">` 文本。

**[Medium] ✅ 暗色主题下 muted-foreground 的对比度可能不足**

暗色主题的 `--muted-foreground` 为 `oklch(0.55 0.010 55)`，背景为 `oklch(0.14 0.010 55)`。经过 OKLCH 亮度差估算，对比度约为 3.5:1，可能未达到 WCAG AA 要求的 4.5:1（普通文本）。

> **建议**: 将暗色主题的 `--muted-foreground` 亮度从 0.55 提升至 0.60-0.62，以确保 4.5:1 以上的对比度。

**[Medium] ✅ 自定义日历组件缺少键盘导航**

日历格使用裸 `<button>` 元素，虽然可以 Tab 聚焦，但缺少箭头键在日期之间移动的键盘支持（WCAG grid pattern）。42 个日期格的 Tab 导航效率极低。

> **建议**: 实现 roving tabindex 模式，使日历格只有一个 Tab stop，通过方向键在日期间移动焦点。

---

## 6. 组件设计

### 当前优势

- **shadcn/ui 基础组件覆盖全面**。20 个 UI 原语为上层组件提供了坚实的基础设施。
- **自定义组件的职责边界清晰**。`ContactList`、`MessageItem`、`ChatInput`、`MomentCard`、`DiaryCalendar` 等组件各自封装了明确的业务领域。
- **动画组件的复用性设计**。`motion.tsx` 中的 5 个动画原语作为通用包裹组件，不与具体业务逻辑耦合。

### 发现的问题

**[High] ✅ 认证守卫模式在每个页面重复实现**

在 `page.tsx`、`social/page.tsx`、`settings/page.tsx` 中，认证检查逻辑完全相同：
```typescript
const [authed, setAuthed] = useState(false);
useEffect(() => {
  if (!isAuthenticated()) { router.replace("/auth/login"); }
  else { setAuthed(true); }
}, [router]);
if (!authed) return null;
```

这段代码在至少 3 个页面组件中逐字重复，违反 DRY 原则。

> **建议**: 提取 `useAuthGuard()` 自定义 Hook 或创建 `AuthGuard` 高阶组件/包裹组件，统一认证守卫逻辑。

**[Medium] Button 的自定义 size 变体需要验证**

`message-item.tsx` 使用了 `size="xs"` 和 `size="icon-xs"` 变体。标准 shadcn/ui new-york 风格的 Button 不包含这些尺寸。如果这些是自定义扩展，需要确保在 Button 组件中正确定义。

> **建议**: 确认 `button.tsx` 中是否包含这些自定义变体。如果缺失，消息操作按钮可能无法获得预期的样式。

**[Medium] ✅ 附件菜单使用了自定义浮层而非 Popover/DropdownMenu**

`chat-input.tsx` 手动实现了一个弹出菜单（通过绝对定位 + fixed 遮罩），而非使用已有的 `Popover` 或 `DropdownMenu` 组件。这导致：
- 缺失 Radix UI 的焦点管理和 Escape 键关闭
- 缺失 ARIA 弹出菜单语义
- 手动管理的遮罩层事件处理容易出错

> **建议**: 使用 `DropdownMenu` 组件重构附件菜单，获得开箱即用的可访问性和交互支持。

**[Low] ✅ MomentCard 中 "MoreHorizontal" 按钮无实际功能**

渲染了一个更多操作按钮（三个点），但没有绑定任何 `onClick` 处理函数。这是一个不可操作的 UI 元素，可能误导用户。

> **建议**: 如果暂无更多操作功能，暂时移除该按钮；或添加 `disabled` 状态和 tooltip 说明。

---

## 7. 表单与输入体验

### 当前优势

- **登录/注册表单使用了语义化 HTML**。`<form onSubmit>` + `required` + `type="email"` 利用了浏览器原生验证能力。
- **错误信息样式统一美观**。`rounded-xl bg-destructive/10 border border-destructive/20 p-3 text-sm text-destructive` 的错误框在视觉上醒目但不刺眼。
- **Input 高度在认证页面增大至 h-11**。44px 的输入框高度在移动端触控友好。
- **Label 与 Input 的 htmlFor/id 正确关联**。

### 发现的问题

**[High] 表单全部使用手动状态管理，无统一验证策略**

整个前端没有使用 React Hook Form、Zod 或其他表单验证库。每个表单都是手动 `useState` + `handleSubmit` + 内联错误设置。

存在的风险：
- 缺乏客户端预验证（如密码强度、邮箱格式提示）
- 错误状态管理不一致
- 无法处理复杂的字段级验证

> **建议**: 对于简单的 2-3 字段表单（登录、注册），当前模式可以接受。但对于设置页中的多字段编辑表单，建议引入 React Hook Form + Zod schema 验证，统一错误显示和 dirty 检测逻辑。

**[Medium] ✅ 密码字段没有显示/隐藏切换**

登录和注册页面的密码输入框是标准的 `type="password"`，没有"显示密码"的切换按钮。在移动端输入密码时，用户无法确认输入内容，增加了错误率。

> **建议**: 在密码 Input 右侧添加 Eye/EyeOff 切换图标按钮。

**[Medium] ✅ 备份恢复和导入使用了 `confirm()` 原生对话框**

使用了浏览器原生 `confirm()`，这破坏了 glassmorphism 设计语言的沉浸感，且无法被样式化。

> **建议**: 使用 shadcn/ui 的 `AlertDialog` 组件替代 `confirm()`，保持视觉一致性。

**[Low] ✅ 聊天评论输入框的 focus-visible ring 被移除**

`moment-card.tsx` 的评论 Input 使用了 `focus-visible:ring-0`，移除了焦点指示器。这使键盘用户无法判断输入框是否已获得焦点。

> **建议**: 使用更柔和但可见的焦点样式（如底部下划线变色），而非完全移除焦点指示器。

---

## 8. 性能感知

### 当前优势

- **消息列表虚拟化**。使用 `@tanstack/react-virtual` 实现了消息列表的窗口渲染。
- **Moments 图片懒加载**。使用了 `loading="lazy"` 属性。
- **图片生成占位符**。在图片加载前显示了加载指示器。
- **流式消息实时显示**。SSE 逐字显示 AI 回复，减少了用户等待感。

### 发现的问题

**[High] ✅ 多处加载状态使用纯文本而非骨架屏**

- 设置页的 `EmbeddingImageConfigSection` 加载状态仅显示 `<p>` 文本
- 备份管理的加载状态同样是纯文本
- MemoryHUD 的加载状态是 Badge 内的三个点（`...`）
- DiaryEntryView 的加载使用了自定义 spinner

不同位置的加载指示器风格不统一（spinner / 文本 / 三点），且缺少骨架屏来维持布局稳定性。

> **建议**: 创建统一的 `LoadingSection` 组件（含骨架屏变体），至少包含：卡片骨架、列表项骨架、文本块骨架三种模式。将 `Skeleton` 组件加入组件库。

**[Medium] ✅ 空状态设计不够统一**

已创建统一的 `EmptyState` 组件（`frontend/src/components/empty-state.tsx`），接受 icon、title、description、action 参数。

> **建议**: 创建一个统一的 `EmptyState` 组件，接受 icon、title、description、action（可选的 CTA 按钮）参数。

**[Medium] ✅ 联系人列表缺少初始加载状态**

调用了 `loadConversations()` 但没有对应的加载状态 UI。首次加载时，列表区域可能短暂显示空状态然后突然填充内容。

> **建议**: 在对话数据加载完成前显示联系人卡片骨架屏。

---

## 9. 移动端特定体验

### 当前优势

- **底部导航的 glassmorphism 效果**。毛玻璃底部栏在内容滚动时保持了视觉层次。
- **安全区域全面适配**。底部导航和内容区域都正确处理了 safe-area。
- **聊天视图的沉浸式全屏**。移动端聊天时隐藏底部导航，最大化内容空间。
- **触控反馈**。`-webkit-tap-highlight-color: transparent` + `active:scale-95` 提供了原生级触控感。

### 发现的问题

**[High] ✅ 移动端聊天返回没有手势支持**

当前移动端从聊天视图返回联系人列表只能通过顶部的 `ChevronLeft` 按钮。缺少从左边缘右滑返回的手势支持，这在即时通讯类应用中是用户高度期望的交互模式。

> **建议**: 使用 Framer Motion 的 `drag` 特性或专门的手势库，为聊天视图添加从左边缘向右滑动返回的手势。设定触发阈值为 100px 或屏幕宽度的 30%。

**[Medium] ✅ 社交页角色头像行在多角色时缺少边缘渐隐**

角色头像行使用 `overflow-x-auto scrollbar-none`，当角色数量超出屏幕宽度时可以横向滚动。但缺少边缘的渐隐遮罩，用户可能不知道右侧还有更多角色。

> **建议**: 在头像行容器的右侧添加一个 `pointer-events-none` 的渐变遮罩层，视觉提示还有更多内容可滚动。

**[Medium] ✅ PWA 安装体验未被引导**

项目支持 PWA（manifest.json + sw.js），但在 UI 中没有发现安装提示或引导。

> **建议**: 监听 `beforeinstallprompt` 事件，在首次访问时通过一个柔和的 Banner 或 Toast 提示用户安装到主屏幕。

**[Low] ✅ 移动端聊天头部信息密度略高**

当同时显示 Memory HUD + Memory Status Strip + Token Display 时，顶部固定区域约占 17-20% 垂直空间，压缩了消息阅读区域。

> **建议**: 在移动端考虑将 Memory Status Strip 和 Token Display 合并为一行，或默认折叠并通过轻触展开。

---

## 10. 内容与国际化

### 当前优势

- **next-intl 的架构实现规范**。基于 cookie 的语言检测、`messages/*.json` 的消息文件组织、组件内通过 `useTranslations(namespace)` 获取翻译。
- **支持中英双语**。zh-CN 为默认语言，en 为备选。
- **翻译命名空间按功能域划分**。~17 个命名空间覆盖完整。
- **日期格式本地化**。使用 `toLocaleDateString(locale, ...)` 进行日期格式化。

### 发现的问题

**[Medium] ✅ 相对时间格式化使用了手动计算而非 Intl.RelativeTimeFormat**

`moment-card.tsx` 和 `contact-list.tsx` 中各自独立实现了相对时间计算（"刚刚"、"X分钟前"等），且两处实现不同。

> **建议**: 创建统一的 `useRelativeTime(dateStr)` Hook，内部使用 `Intl.RelativeTimeFormat` 并结合 next-intl 的翻译系统。

**[Medium] ✅ 部分 UI 文本可能遗漏翻译**

- `moment-card.tsx` 硬编码了 "AI" 字符串作为显示名
- `message-item.tsx` 硬编码了 "U" 和 "AI" 作为头像文字

> **建议**: 将角色的显示名从翻译文件或角色数据中获取，而非硬编码。

**[Low] ✅ 翻译 key 的回退策略不明确**

当翻译 key 不存在时，next-intl 默认显示 key 本身。项目中未发现 `onError` 或 `getMessageFallback` 的自定义配置。

> **建议**: 在开发环境中配置 next-intl 的 `onError` 回调，当翻译缺失时在控制台打印警告。

---

## 总体评分与优先级矩阵

| 维度 | 评分 (1-5) | 关键改进 |
|------|-----------|---------|
| 视觉设计与设计系统 | 4.2 | 令牌化氛围光色值，统一透明度层级 |
| 布局与响应式 | 3.8 | 消除 ContactList 双实例，优化日记分栏断点 |
| 交互设计 | 4.0 | 修复虚拟化列表动画冲突，添加退出动画 |
| 导航与信息架构 | 3.7 | 社交 Tab ARIA 语义，设置页分组导航 |
| 可访问性与包容性 | 2.8 | 添加 Skip 链接，ARIA live region，对比度修复 |
| 组件设计 | 3.9 | 提取认证守卫，统一弹出菜单模式 |
| 表单与输入 | 3.5 | 密码显示切换，替换 confirm()，统一验证 |
| 性能感知 | 3.6 | 骨架屏替换文本加载，统一空状态组件 |
| 移动端体验 | 3.8 | 添加滑动返回手势，头像行渐隐提示 |
| 国际化 | 4.0 | 统一相对时间格式，消除硬编码文本 |

---

## 按优先级排列的改进建议（Top 10）

| 优先级 | 严重性 | 改进项 | 影响范围 | 状态 |
|--------|--------|--------|---------|------|
| P0 | Critical | 添加 Skip-to-content 跳转链接 | 全局可访问性 | ✅ 已完成 |
| P0 | Critical | 为流式消息添加 ARIA live region | 聊天核心体验 | ✅ 已完成 |
| P1 | High | 修复虚拟化列表中的动画冲突 | 聊天性能 | ✅ 已完成 |
| P1 | High | 社交页子 Tab 添加完整 ARIA 语义 | 社交页可访问性 | ✅ 已完成 |
| P1 | High | 消除 ContactList 双实例渲染 | 首页性能 | ✅ 已完成 |
| P1 | High | 引入骨架屏替换纯文本加载状态 | 全局感知性能 | ✅ 已完成 |
| P2 | Medium | 暗色主题 muted-foreground 对比度提升 | 全局可读性 | ✅ 已完成 |
| P2 | Medium | 提取认证守卫为统一 Hook/组件 | 代码可维护性 | ✅ 已完成 |
| P2 | Medium | 移动端添加滑动返回手势 | 聊天移动体验 | ✅ 已完成 |
| P2 | Medium | 附件菜单改用 DropdownMenu 组件 | 聊天输入可访问性 | ✅ 已完成 |

---

## 关键文件路径索引

| 文件 | 涉及的问题维度 |
|------|---------------|
| `frontend/src/app/globals.css` | 设计令牌、对比度、排版 |
| `frontend/src/components/app-layout.tsx` | 布局、导航、Skip 链接、氛围光 |
| `frontend/src/app/page.tsx` | ContactList 双实例、移动端布局 |
| `frontend/src/components/chat/message-item.tsx` | ARIA label、动画、排版 |
| `frontend/src/components/chat/message-list.tsx` | 虚拟化动画冲突、ARIA live |
| `frontend/src/components/chat/chat-input.tsx` | 附件菜单、DropdownMenu |
| `frontend/src/app/social/page.tsx` | Tab ARIA、日记分栏、头像行 |
| `frontend/src/components/moment-card.tsx` | alt 文本、相对时间、空功能按钮 |
| `frontend/src/components/diary.tsx` | 日历键盘导航 |
| `frontend/src/components/motion.tsx` | 动画原语 |
| `frontend/src/app/settings/page.tsx` | 分组导航、confirm()、表单验证 |
| `frontend/src/app/auth/login/page.tsx` | 密码显示切换 |
| `frontend/src/components/contact-list.tsx` | 加载状态、FadeIn 重复 |

---

## 全量改进状态追踪（截至 2026-02-12）

### ✅ 全部完成（39 项）

| # | 严重性 | 改进项 | 文件 |
|---|--------|--------|------|
| 1 | Critical | Skip-to-content 跳转链接 | app-layout.tsx |
| 2 | Critical | 流式消息 ARIA live region | message-list.tsx |
| 3 | High | 虚拟化列表动画冲突修复 | message-list.tsx, message-item.tsx |
| 4 | High | 社交页子 Tab ARIA 语义 | social/page.tsx (Tabs 组件) |
| 5 | High | ContactList 双实例消除 | page.tsx (AppLayout leftPanel) |
| 6 | High | 骨架屏替换纯文本加载 | settings/page.tsx, contact-list.tsx |
| 7 | High | 认证守卫统一 Hook | use-auth-guard.ts |
| 8 | High | 硬编码 OKLCH → CSS 变量 | globals.css, app-layout.tsx |
| 9 | High | 消息操作按钮 aria-label | message-item.tsx |
| 10 | High | Moment Card 图片 alt | moment-card.tsx |
| 11 | High | 移动端滑动返回手势 | page.tsx (MobileSwipeContainer) |
| 12 | Medium | 排版尺寸令牌系统 | globals.css |
| 13 | Medium | Surface 透明度语义令牌 | globals.css |
| 14 | Medium | 日记断点 md→lg | social/page.tsx |
| 15 | Medium | 设置页锚点导航 | settings/page.tsx |
| 16 | Medium | 桌面图标 Tooltip | app-layout.tsx |
| 17 | Medium | muted-foreground 对比度 0.55→0.61 | globals.css |
| 18 | Medium | 附件菜单 DropdownMenu | chat-input.tsx |
| 19 | Medium | 密码显隐切换 | login/page.tsx, register/page.tsx |
| 20 | Medium | confirm()→AlertDialog | settings/page.tsx |
| 21 | Medium | 头像行渐隐遮罩 | social/page.tsx |
| 22 | Medium | 统一相对时间 Hook | use-relative-time.ts, moment-card.tsx |
| 23 | Medium | characterName 替代硬编码 AI | moment-card.tsx, moments-feed.tsx |
| 24 | Medium | AnimatePresence 页面过渡协调 | app-layout.tsx |
| 25 | Medium | 日历 roving tabindex + 方向键 | diary.tsx |
| 26 | Medium | 设置子页面面包屑 (prompts) | prompts/page.tsx |
| 27 | Medium | EmptyState 组件实际引用 | moments-feed.tsx, contact-list.tsx |
| 28 | Medium | "AI" 回退文本 i18n 化 | moment-card.tsx, zh-CN.json, en.json |
| 29 | Medium | PWA 安装引导 | use-pwa-install.ts, app-layout.tsx |
| 30 | Low | 阴影系统令牌 | globals.css |
| 31 | Low | 底部导航高度 CSS 变量 | globals.css, app-layout.tsx |
| 32 | Low | FadeIn 重渲染跳过 | contact-list.tsx |
| 33 | Low | 404 页面 | not-found.tsx |
| 34 | Low | MoreHorizontal 按钮移除 | moment-card.tsx |
| 35 | Low | 评论 focus ring | moment-card.tsx |
| 36 | Low | 联系人列表骨架屏 | contact-list.tsx |
| 37 | Low | 移动端头部密度合并 | page.tsx |
| 38 | Low | 翻译 key 回退策略 | i18n/request.ts |
| 39 | Medium | EmptyState 统一组件 | empty-state.tsx |
