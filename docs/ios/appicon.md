# iOS App Icon：方案「匣中 ✦」

> 状态：**方案已定案（2026-09-10，用户选定），待出图**。本文是出图、落库与验收的
> 唯一依据。
> 配色取自设计基调（`tmp/ios-app-design-language.md`，**该文件不在版本控制内**），
> 因此关键定值与纪律例外在本文重述如下。
> 落库工具：`scripts/ios-appicon.py`；门禁：`scripts/archive-ios.sh`。

## 0. 品牌定值与 ✦ 纪律例外（重述自设计基调）

配色与形状语言沿用既有定稿，不另立一套：

| 角色 | 浅色 | 深色 |
| --- | --- | --- |
| 背景（暖纸 / 暖深灰） | `#FAF7F2` | `#1C1A17` |
| 卡片 / 暖白 | `#FFFFFF` | `#26231F` |
| 主色（杏茶） | `#C96F4A` | `#D98F6B` |
| 正文（墨灰） | `#2B2622` | `#EDE8E0` |
| 辅色（苔绿） | `#7A8B6F` | — |
| 次要文字（灰褐） | `#8A8078` | `#9A9188` |
| 分隔线 | `#E8E2D9` | `#3B352E` |

**✦ 纪律例外（重要）：**设计基调规定 ✦ "透明度 ≤20%、尺寸小，永远不做主视觉"。
本条修订为：

- **应用内**（启动页、空状态、加载动画）：纪律不变，仍是极淡的落款。
- **App Icon**：✦ 作为产品标志，可按**全浓度、大尺寸**使用。此例外不改变上述
  应用内纪律，也不意味着 ✦ 可以进入其他主视觉位（如首屏大插图）。

此外，✦ 目前在各处是 `Text("✦")`（Unicode U+2726，渲染随字体变化）。它一旦作为
标志使用，就应重绘为**几何路径**（凹边四角星）以保证各端一致——这是图标落库
之后的收尾项，不在本次范围内。

## 1. 命题：图标要同时说三件事

| 要说的 | 靠什么说 |
| --- | --- |
| 名字（黑匣子） | 一只**墨色小匣**，微倾，不悬空 |
| 承诺（装着记忆 / long-term memory） | 匣的**接缝里透出光**——它是满的 |
| 品牌符号（设计基调 §8 的 ✦） | 光是**一颗杏茶 ✦**，不是普通的亮缝 |

这也是选它而不是「只放 ✦」（符号单薄）或「只放匣子」（没有品牌符号承接）的原因：
把名字与符号叠在同一处。

## 2. 几何规范（出图与验收都按这张表）

| 项 | 值 | 为什么 |
| --- | --- | --- |
| 画布 | 1024×1024 | 门禁要求 |
| 底色 | `#FAF7F2` 暖纸 | 设计基调；**不留 alpha**（门禁拒 alpha） |
| 匣体 | `#2B2622` 墨灰 | 正文色，不是纯黑 |
| ✦ / 光 | `#C96F4A` 杏茶 | 主色 |
| 匣体尺寸 | 占画布 **44–50%**，居中（光学居中，允许 1–2% 上移） | 太大显笨重，太小在小尺寸糊成一团 |
| 匣体倾斜 | **2–4°**，顺时针 | 一点不规整才有手作温度；超过 6° 显得歪 |
| ✦ 尺寸 | 匣体边长的 **0.55–0.70** | 主图符号，不是装饰 |
| ✦ 位置 | **主推**骑在接缝上（一半在匣内、一半在匣外） | 「光溢出来」；退路是全在匣内 |
| ✦ 形状 | **凹边四角星**（4 尖 + 4 个极靠近中心的内凹点） | 现代、不是五角星、不是闪光 emoji |
| 接缝 | 匣体上三分之一处，宽约为匣宽的 70% | 小尺寸会消失，所以**不能承载唯一语义** |
| 圆角 | 连续圆角，偏软（设计基调 §4：气泡 18 / 卡片 16 的等比放大） | 圆角语言 |
| 安全边 | 各边 ≥ **10%** 留白（maskable 内容窗 ≤80%） | 前端 PWA 要 maskable；系统裁切也要 |
| 禁止 | 文字、字标、渐变噪声、3D、投影、描边、自带圆角遮罩 | Apple 规范 |

> 小尺寸实测经验：把匣体 + 星（**不含接缝**）缩到 40px 仍可识别；接缝那一笔在
> 40px 会完全消失，所以它只能是细节，不能是承重结构。

## 3. 提示词

### 主图（浅色）

```
flat vector app icon, a single small sealed box, slightly tilted 3 degrees,
matte deep warm charcoal box (#2B2622) on warm paper background (#FAF7F2),
a four-pointed star with concave edges (#C96F4A) glowing out of the box seam,
editorial, calm, soft, minimal, generous even margin,
box occupies about 46% of the canvas, strong silhouette, crisp edges,
no text, no letters, no logo, no watermark
```

负面词：

```
text, letters, words, typography, logo, watermark, glossy, neon, 3d render,
bevel, emboss, drop shadow, glow blur, noise, grain, gradient mesh,
baked-in rounded corners, frame, border, ui elements
```

### 深色变体（`AppIcon-Dark.png`）

```
flat vector app icon, a small warm off-white box (#E8E2D9) on deep warm
charcoal background (#1C1A17), a four-pointed star with concave edges
(#D98F6B) glowing out of the box seam, slightly tilted 3 degrees,
editorial, calm, soft, minimal, generous even margin,
no text, no letters, no watermark
```

### 着色变体（`AppIcon-Tinted.png`）

给**灰阶**图即可：深色匣 + 浅底，形状与主图一致。系统按亮度上色，深色主体会被
着成深色调、浅底着成浅色调。

```
monochrome grayscale app icon, dark charcoal box on light background,
four-pointed star with concave edges merging out of the box seam,
flat vector, high contrast silhouette, no text, no color, no gradient
```

`scripts/ios-appicon.py` 也会把彩色输入按亮度自动转灰阶（保留形状），所以直接复用
主图当 `--tinted` 输入同样可用。

## 4. 交付尺寸

iOS 只交付单张 1024²，系统自行降采样（走资产目录，无遗留尺寸）。真正要盯的是
**前端 PWA**（`frontend/public/manifest.json`）：

| 目标 | 尺寸 | 说明 |
| --- | --- | --- |
| iOS AppIcon | 1024×1024 | 无 alpha；`AppIcon.png` |
| iOS 深色 | 1024×1024 | `AppIcon-Dark.png` |
| iOS 着色 | 1024×1024 | `AppIcon-Tinted.png` |
| PWA any | 192×192、512×512 | 与 iOS 同一母版导出 |
| PWA maskable | 512×512 | **内容窗 ≤80%**，各边留 10% 安全区，防圆形/超椭圆裁切 |

## 5. 落库流程

```sh
# 1. 生图 → /tmp/raw-default.png（+ dark / tinted）
# 2. 落库：自动去 alpha、按实际变体写 Contents.json、复核尺寸与 alpha
python3 scripts/ios-appicon.py \
    --default /tmp/raw-default.png \
    --dark    /tmp/raw-dark.png \
    --tinted  /tmp/raw-tinted.png \
    --preview /tmp/appicon-preview.png

# 3. 小尺寸审查（淘汰率最高的一步）：看 /tmp/appicon-preview.png
# 4. 重生成工程 + 跑门禁
IOS_API_BASE_URL='https://archive.invalid' \
  IOS_ARCHIVE_PATH=/tmp/blackbox/BlackBox.xcarchive make archive-ios
```

`--preview` 出的对照条是 **40 / 60 / 120 / 180px × 三变体**，画在中灰底上，浅色与
深色变体能同时看清。**40px 是主屏实际渲染尺寸，也是淘汰率最高的一档。**

> 新增资产目录后必须重跑 `xcodegen generate`（`make archive-ios` / `make test-ios`
> 已内置）。若跳过，工程不会把 `.xcassets` 当资源，归档里连 `Assets.car` 都不会有，
> 门禁会以 “Compiled AppIcon was not found in the archive.” 失败。

## 6. 验收清单

- [ ] 1024×1024、`sips -g hasAlpha` 为 `no`（脚本自动复核，会拒收不合格输入）
- [ ] 40px 下仍能看出「匣 + 星」两层结构，不是一团墨点
- [ ] 40px 下 ✦ 仍是凹边四角星，不是圆点 / 十字
- [ ] 描成纯色剪影后与同类产品不重样
- [ ] 三套变体（default / dark / tinted）都过一遍 40px 检查
- [ ] 无文字、无自带圆角、无投影渐变
- [ ] `make archive-ios` 全程通过（含 `Assets.car` 与 `AppIcon*.png` 断言）

## 7. 与门禁的关系

- `scripts/archive-ios.sh` 要求 `ios/BlackBox/Assets.xcassets/AppIcon.appiconset/AppIcon.png`
  恰好 1024×1024 且 `hasAlpha == no`；生图工具的输出一律带 alpha，所以**必须**
  经 `scripts/ios-appicon.py` 合成到纯色底再落库。
- 归档后的断言还会检查 app bundle 顶层存在 `Assets.car` 与 `AppIcon*.png`。
- 未签名的判定以 `_CodeSignature` / `embedded.mobileprovision` / `codesign --verify`
  为准；归档元数据里的 `ApplicationProperties.SigningIdentity` / `Team` 在 Xcode 26
  的 `CODE_SIGNING_ALLOWED=NO` 下会以**空串**出现，空值视为“无签名身份”，不算违规。

## 8. 当前状态

- 几何规范已用测试图跑通完整归档门禁（`Unsigned iOS archive gate passed`）。
- 仓库里**没有提交任何占位图**：`PRODUCT.md` 与 `ios/README.md` 明确禁止用占位图
  绕过门禁，因此真实母版出图前，`make archive-ios` 仍会在 AppIcon 检查处明确失败。
- 未落库的关联项（不在本方案范围内，另行决策）：`frontend/public/icons/` 的
  `icon-192.png` / `icon-512.png` 目前是空白图（实测整张只有 1 种像素值 `#FAF8F5`），
  `manifest.json` 却把它们声明为 PWA 图标与 maskable 图标；应使用同一母版重做。
