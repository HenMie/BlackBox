#!/usr/bin/env python3
"""把生图产出的原始图落成 iOS AppIcon 资产集(含深色 / 着色变体)。

用法:

    python3 scripts/ios-appicon.py --default raw.png \\
        [--dark raw-dark.png] [--tinted raw-tinted.png] [--preview /tmp/appicon-preview.png]

为什么要这个脚本:`scripts/archive-ios.sh` 要求
`ios/BlackBox/Assets.xcassets/AppIcon.appiconset/AppIcon.png` 恰好 1024x1024
且 `hasAlpha == no`。生图工具输出的 PNG 一律带 alpha(门禁直接拒),而本机没有
ImageMagick,所以这里用 Pillow 按 alpha 精确合成到纯色底——不用 JPEG 往返,
避免压缩伪影。

变体约定(iOS 18+ 资产目录外观):

| 变体    | 文件名             | 底色      | 说明                                   |
| ------- | ------------------ | --------- | -------------------------------------- |
| default | AppIcon.png        | #FAF7F2   | 浅色桌面(暖纸)                        |
| dark    | AppIcon-Dark.png   | #1C1A17   | 深色桌面(暖深灰,非纯黑)              |
| tinted  | AppIcon-Tinted.png | #FFFFFF   | 着色模式按亮度上色;输入按亮度转灰阶    |

着色变体的输入给"深色主体 + 浅底"的灰阶图即可(与默认图同构),系统会把深色
主体着成深色调、浅底着成浅色调。彩色输入会先按亮度转灰阶(保留形状)。

只传需要的变体即可:Contents.json 按**实际存在的文件**生成,不会留下悬空引用。
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:  # pragma: no cover - 环境依赖提示
    sys.exit("需要 Pillow:python3 -m pip install Pillow")

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONSET = REPO_ROOT / "ios/BlackBox/Assets.xcassets/AppIcon.appiconset"
ROOT_CATALOG = ICONSET.parent

CANVAS = 1024
# 与 tmp/ios-app-design-language.md §2 同源:暖纸 / 暖深灰。
GROUND = {
    "default": (0xFA, 0xF7, 0xF2),
    "dark": (0x1C, 0x1A, 0x17),
    # 着色底用纯白:系统按亮度上色,浅底 → 浅色调。
    "tinted": (0xFF, 0xFF, 0xFF),
}
FILENAME = {
    "default": "AppIcon.png",
    "dark": "AppIcon-Dark.png",
    "tinted": "AppIcon-Tinted.png",
}
# 外观键:Xcode 16+/iOS 18+ 的 app icon 变体。
APPEARANCE = {"dark": "dark", "tinted": "tinted"}
# 小尺寸审查的档位(40pt 是主屏实际渲染尺寸,淘汰率最高的一档)。
PREVIEW_SIZES = (40, 60, 120, 180)


def load_raw(path: Path, variant: str, allow_upscale: bool) -> Image.Image:
    """读入原始图 → 正方形校验 → 缩放 → 按 alpha 合成到该变体的纯色底。"""
    if not path.is_file():
        sys.exit(f"{variant}: 找不到文件 {path}")
    image = Image.open(path)
    width, height = image.size
    if width != height:
        sys.exit(f"{variant}: 需要正方形输入,得到 {width}x{height}")
    if width < CANVAS and not allow_upscale:
        sys.exit(
            f"{variant}: 源图 {width}x{height} 小于 {CANVAS}x{CANVAS},"
            f"放大只会让边缘发虚。请出更大的图,或确实要放大时加 --allow-upscale"
        )
    if width < CANVAS:
        print(f"  ! {variant}: 源图偏小({width}px),按 {CANVAS}px 放大,边缘可能发虚")

    image = image.convert("RGBA").resize((CANVAS, CANVAS), Image.LANCZOS)
    if variant == "tinted":
        # 着色模式:系统按亮度上色。把彩色输入按亮度转灰阶、**保留 alpha**,
        # 于是"深色主体 + 浅底"会得到"深色被系统着成深色调、浅底着成浅色调",
        # 与默认图的结构一致。不猜"该不该反相",行为可预测。
        luminance = ImageOps.grayscale(image)
        image = Image.merge("RGBA", (luminance, luminance, luminance, image.getchannel("A")))
    # 按 alpha 合成到纯色底 → 转 RGB(→ PNG 无 alpha 通道)。
    ground = Image.new("RGB", image.size, GROUND[variant])
    ground.paste(image, mask=image.getchannel("A"))
    return ground


def verify(path: Path) -> None:
    """用门禁自己的工具(sips)复核,而不是只信 Pillow。"""
    with Image.open(path) as check:
        mode, size = check.mode, check.size
    if mode != "RGB" or size != (CANVAS, CANVAS):
        sys.exit(f"{path.name}: Pillow 复核失败 mode={mode} size={size}")
    out = subprocess.run(
        ["sips", "-g", "hasAlpha", "-g", "pixelWidth", "-g", "pixelHeight", str(path)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    fields = dict(
        line.strip().split(": ") for line in out.splitlines() if ": " in line
    )
    for key, expected in (("hasAlpha", "no"), ("pixelWidth", "1024"), ("pixelHeight", "1024")):
        if fields.get(key) != expected:
            sys.exit(f"{path.name}: sips 复核失败 {key}={fields.get(key)}(期望 {expected})")


def write_contents(written: list[str]) -> None:
    """按实际存在的文件生成 Contents.json(不留悬空引用)。"""
    ROOT_CATALOG.mkdir(parents=True, exist_ok=True)
    ICONSET.mkdir(parents=True, exist_ok=True)
    (ROOT_CATALOG / "Contents.json").write_text(
        json.dumps({"info": {"author": "xcode", "version": 1}}, indent=2) + "\n"
    )

    images: list[dict] = []
    for variant in ("default", "dark", "tinted"):
        name = FILENAME[variant]
        if name not in written:
            continue
        entry: dict = {"filename": name, "idiom": "universal", "platform": "ios", "size": "1024x1024"}
        if appearance := APPEARANCE.get(variant):
            entry["appearances"] = [{"appearance": "luminosity", "value": appearance}]
        images.append(entry)
    (ICONSET / "Contents.json").write_text(
        json.dumps({"images": images, "info": {"author": "xcode", "version": 1}}, indent=2) + "\n"
    )


def write_preview(paths: dict[str, Path], out: Path) -> None:
    """出小尺寸对照条:40/60/120/180px 横排,重底用中灰以便同时看清浅色与深色图标。"""
    cell = max(PREVIEW_SIZES)
    gap = 16
    width = gap + len(PREVIEW_SIZES) * (cell + gap)
    height = gap + len(paths) * (cell + gap)
    sheet = Image.new("RGB", (width, height), (0x9A, 0x91, 0x88))
    for row, (variant, source) in enumerate(paths.items()):
        with Image.open(source) as icon:
            for column, size in enumerate(PREVIEW_SIZES):
                small = icon.resize((size, size), Image.LANCZOS)
                x = gap + column * (cell + gap) + (cell - size) // 2
                y = gap + row * (cell + gap) + (cell - size) // 2
                sheet.paste(small, (x, y))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(f"\n小尺寸对照条:{out}")
    print(f"  列 = {', '.join(f'{s}px' for s in PREVIEW_SIZES)}")
    print(f"  行 = {', '.join(paths)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="落成 iOS AppIcon 资产集(含深色/着色变体)")
    parser.add_argument("--default", type=Path, help="浅色主图原始文件")
    parser.add_argument("--dark", type=Path, help="深色变体原始文件")
    parser.add_argument("--tinted", type=Path, help="着色变体原始文件(建议灰阶剪影)")
    parser.add_argument("--preview", type=Path, help="输出小尺寸对照条 PNG")
    parser.add_argument("--allow-upscale", action="store_true", help="允许把小于 1024 的源图放大")
    args = parser.parse_args()

    raws = {"default": args.default, "dark": args.dark, "tinted": args.tinted}
    if not any(raws.values()):
        parser.error("至少给一个变体:--default / --dark / --tinted")
    for tool in ("sips",):
        if not shutil.which(tool):
            sys.exit(f"缺少 {tool}")

    written: list[str] = []
    written_paths: dict[str, Path] = {}
    for variant in ("default", "dark", "tinted"):
        raw = raws[variant]
        if raw is None:
            continue
        print(f"{variant}: {raw}")
        target = ICONSET / FILENAME[variant]
        ICONSET.mkdir(parents=True, exist_ok=True)
        load_raw(raw, variant, args.allow_upscale).save(target)
        verify(target)
        written.append(FILENAME[variant])
        written_paths[variant] = target
        print(f"  → {target.relative_to(REPO_ROOT)}  (1024x1024, RGB, 无 alpha)")

    write_contents(written)
    print(f"\n资产集:{ICONSET.relative_to(REPO_ROOT)}")
    for name in written:
        print(f"  写入 {name}")
    print("  Contents.json(按实际存在的变体生成)")

    if args.preview:
        write_preview(written_paths, args.preview)

    print("\n下一步:")
    print("  cd ios && xcodegen generate        # 新增资产集后重生成工程")
    print("  IOS_API_BASE_URL=https://archive.invalid \\")
    print("    IOS_ARCHIVE_PATH=/tmp/blackbox/BlackBox.xcarchive make archive-ios")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
