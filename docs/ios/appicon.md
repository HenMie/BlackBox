# iOS App Icon:定案「匣 · 白文印章」

> 状态:**已定案并落库(2026-09-11,用户选定)**。本文是图标的唯一依据,
> 替代此前「匣中 ✦」方案(已废止)。
> 落库工具:`scripts/ios-appicon.py`;门禁:`scripts/archive-ios.sh`。

## 0. 品牌定值

**主色以图标定值为准**。图标是全产品第一个定稿的品牌色载体,其他端
(网页、iOS 界面)的历史色值(`#C96F4A` / `#b96e55`)不再作为图标依据,
后续如统一应向本表靠拢:

| 角色 | 浅色 | 深色 |
| --- | --- | --- |
| 图标底色(陶土 / 暖深灰) | `#A95536` | `#1C1A17` |
| 图标字形(暖米白 / 浅陶土) | `#FAF7F2` | `#D98F6B` |
| 着色(tinted)变体 | 由浅色主图按亮度转灰阶,系统套用用户色调 | — |

## 1. 命题

图标主体是中文单字 **「匣」**,白文印章式反白:

- **名字**:匣 = 匚(框)+ 甲(内容物),字形语义即「盒中藏物」,与
  BlackBox 同构,无需额外图形解释;
- **承诺**:印章形制端庄、可信,契合「记忆被妥善保管」;
- **气质**:宋体骨架(横细竖粗、顿角分明)承「淡雅可信」,
  艺术化笔画(见 §2)承「温暖、有手作温度」。

中文单字对非中文用户是纯几何图形——「匣」结构足够方正抽象,
这不是问题而是辨识度来源。

## 2. 字形规范

字形为**手工绘制矢量路径**(不依赖任何字体,无字体授权问题)。
母版:`design/app-icon/final/icon-{light,dark,tinted}.svg`,1024×1024 画布。

骨架(宋体规则):

| 项 | 值 |
| --- | --- |
| 横画 | 细,约 34px(画布坐标,缩放前) |
| 竖画 | 粗,约 56px |
| 顿角 | 起收笔带三角衬线,刀刻感,短促不拖泥 |

艺术化处理(本字形的签名特征,改动需重新评审):

1. **匚 右上收笔为上扬的弧「喙」**——像盒盖被掀起的一角;
2. **甲 中竖为悬针竖**——收笔尖细下伸,带纵深的呼吸感;
3. 左上 / 左下顿角为短促刀刻三角。

比例与位置:

- 字形整体放大 **1.2 倍**(`translate(512,512) scale(1.2)`),占画布约
  66% 宽 × 70% 高,四周留白约 170px;
- 居中方式为**视觉中心居中**(按字形边界框,非基线对齐):
  内层 `translate(17,8)` 即视觉中心补偿。字号/基线居中对中文不可靠,
  曾被用户指出偏下后改为此法;
- 圆角与裁切由 iOS 系统蒙版处理,图标本体为满幅方形,**无自带圆角**。

## 3. 变体与分层图标（Icon Composer `.icon`）

| 变体 | 文件 | 构成 |
| --- | --- | --- |
| default | `AppIcon.png` | 陶土 `#A95536` 底 + 米白 `#FAF7F2` 字 |
| dark | `AppIcon-Dark.png` | 暖深灰 `#1C1A17` 底 + 浅陶土 `#D98F6B` 字 |
| tinted | `AppIcon-Tinted.png` | 浅色主图按亮度转灰阶(脚本自动),系统上色 |
| Liquid Glass 分层包（iOS 26+/27） | `ios/BlackBox/AppIcon.icon/` | `icon.json`（fill + 镜面/玻璃分层）+ `Assets/seal-xia.svg`（统一顺时针绕向手工矢量「匣」），支持 Default / Dark / Tinted / Clear 动态镜面高光与视差 |

`Assets.xcassets/AppIcon.appiconset/` 与 `AppIcon.icon` 并存：`AppIcon.icon` 由 XcodeGen 自动纳入资源并供 iOS 26+/27 系统渲染分层 Liquid Glass 图标，单尺寸 1024² PNG 资产目录继续满足 `scripts/archive-ios.sh` 门禁与旧版回退。

## 4. 落库流程

```sh
# 1. 从母版 SVG 出 2048px 中间图(抗锯齿余量),例如:
#    qlmanage -t -s 2048 -o /tmp design/app-icon/final/icon-light.svg
# 2. 落库:去 alpha、缩放、写 Contents.json、出小尺寸对照条
python3 scripts/ios-appicon.py \
    --default /tmp/icon-light.svg.png \
    --dark    /tmp/icon-dark.svg.png \
    --tinted  /tmp/icon-light.svg.png \
    --preview /tmp/appicon-preview.png
# 3. 看对照条(40px 是主屏实际渲染尺寸,淘汰率最高的一档)
# 4. 跑门禁
IOS_API_BASE_URL='https://archive.invalid' \
  IOS_ARCHIVE_PATH=/tmp/blackbox/BlackBox.xcarchive make archive-ios
```

注意:脚本要求环境有 Pillow(如 `python3 -m venv /tmp/fontenv &&
/tmp/fontenv/bin/pip install pillow fonttools`,用虚拟环境里的 python 执行)。

新增资产目录后必须重跑 `xcodegen generate`(`make archive-ios` /
`make test-ios` 已内置)。

## 5. 验收清单(本次均已通过)

- [x] 1024×1024、`sips -g hasAlpha` 为 `no`(脚本复核)
- [x] 40px 下「匣」结构可辨,悬针尖与右上喙仍在
- [x] 三变体(default / dark / tinted)均过小尺寸检查
- [x] 满幅方形,无自带圆角、投影、渐变
- [x] `make archive-ios` 全程通过(含 `Assets.car` 与 `AppIcon*.png` 断言)

## 6. 已知事项

- `xcodebuild build`(generic simulator destination)会把
  swift-openapi-generator 的插件内部模块误编到 iOS 目标,触发其
  PlatformChecks 编译拦截——**既有问题,与图标无关**;正牌门禁
  (Prod archive / make test-ios)不受影响。
- 字体测量辅助:`fontTools` 可读取 `/System/Library/Fonts/Supplemental/Songti.ttc`
  的字形边界框,用于校准视觉居中(仅测量,不提取字形轮廓)。
