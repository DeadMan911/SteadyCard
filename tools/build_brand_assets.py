#!/usr/bin/env python3
"""Render the MediaIngest app icon from the SVG master into a full .icns.

Idempotent: cairosvg render (1024) → HIG squircle mask (radius 0.179, 4x
supersample) → all required sizes → ``iconutil`` → ``AppIcon.icns`` next to
the master.  Products live beside the master per repo convention (skill
macos-app-icon).
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import cairosvg
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ROOT / "src" / "mediaingest" / "resources"
MASTER = RESOURCES / "icon_master.svg"
ICNS = RESOURCES / "AppIcon.icns"


def squircle(img: Image.Image, radius_ratio: float = 0.179) -> Image.Image:
    size = img.size[0]
    ss = 4
    mask = Image.new("L", (size * ss, size * ss), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, size * ss, size * ss], radius=int(size * radius_ratio * ss), fill=255)
    mask = mask.resize((size, size), Image.LANCZOS)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(img, (0, 0), mask)
    return out


def main() -> int:
    if sys.platform != "darwin":
        print("iconutil требуется macOS", file=sys.stderr)
        return 1
    raw = RESOURCES / "icon_1024_raw.png"
    cairosvg.svg2png(url=str(MASTER), write_to=str(raw), output_width=1024, output_height=1024)
    icon = squircle(Image.open(raw).convert("RGBA"))
    icon.save(RESOURCES / "icon_1024.png")

    iconset = RESOURCES / "AppIcon.iconset"
    if iconset.exists():
        shutil.rmtree(iconset)
    iconset.mkdir(parents=True)
    pairs = (
        (16, "icon_16x16.png"),
        (32, "icon_16x16@2x.png"),
        (32, "icon_32x32.png"),
        (64, "icon_32x32@2x.png"),
        (128, "icon_128x128.png"),
        (256, "icon_128x128@2x.png"),
        (256, "icon_256x256.png"),
        (512, "icon_256x256@2x.png"),
        (512, "icon_512x512.png"),
        (1024, "icon_512x512@2x.png"),
    )
    for size, name in pairs:
        icon.resize((size, size), Image.LANCZOS).save(iconset / name)
    subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(ICNS)], check=True)
    shutil.rmtree(iconset)
    raw.unlink(missing_ok=True)
    print(f"готово: {ICNS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
