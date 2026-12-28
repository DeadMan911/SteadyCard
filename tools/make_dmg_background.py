#!/usr/bin/env python3
"""Generate the branded SteadyCard DMG background (1x + 2x).

Same visual style as SteadyTakes Build 204: warm graphite gradient with a soft
top light, top icon+wordmark lockup, two rounded drop-target cards joined by a
mint→white→amber scan beam, and the bilingual drag caption.  Only Pillow is
needed (no cairo), and the app icon itself supplies the lockup symbol.

Run from the repository root:
    .venv/bin/python tools/make_dmg_background.py
Outputs: tools/dmg_background.png (900x652) and
         tools/dmg_background@2x.png (1800x1304), checked in for build_dmg.py.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ICON = ROOT / "src" / "mediaingest" / "resources" / "icon_1024.png"
OUT_1X = ROOT / "tools" / "dmg_background.png"
OUT_2X = ROOT / "tools" / "dmg_background@2x.png"

W, H = 900, 652
NAME = "SteadyCard"
CAPTION = "Drag to Applications  ·  Перетащите в Applications"
SF = "/System/Library/Fonts/SFNS.ttf"

FG = (247, 243, 234)


def _font(size: int, weight: int = 400) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(SF, size)
    values = []
    for axis in font.get_variation_axes():
        name = axis["name"].decode() if isinstance(axis["name"], bytes) else axis["name"]
        value = axis["default"]
        if "weight" in name.lower():
            value = weight
        elif "optical" in name.lower():
            value = size
        values.append(min(max(value, axis["minimum"]), axis["maximum"]))
    font.set_variation_by_axes(values)
    return font


def _hex(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def _vertical_gradient(w: int, h: int, stops: list[tuple[float, str]]) -> Image.Image:
    """One-pixel column interpolated across stops, stretched to width."""
    column = Image.new("RGB", (1, h))
    px = column.load()
    parsed = [(pos, _hex(colour)) for pos, colour in stops]
    for y in range(h):
        t = y / max(1, h - 1)
        left, right = parsed[0], parsed[-1]
        for i in range(len(parsed) - 1):
            if parsed[i][0] <= t <= parsed[i + 1][0]:
                left, right = parsed[i], parsed[i + 1]
                break
        span = right[0] - left[0] or 1.0
        k = min(max((t - left[0]) / span, 0.0), 1.0)
        px[0, y] = tuple(round(left[1][c] + (right[1][c] - left[1][c]) * k) for c in range(3))
    return column.resize((w, h), Image.Resampling.NEAREST)


def _radial_glow(
    w: int,
    h: int,
    cx: float,
    cy: float,
    radius: float,
    colour: tuple[int, int, int],
    opacity: float,
) -> Image.Image:
    """Soft radial glow rendered small and upscaled (bicubic)."""
    down = 4
    gw, gh = max(1, w // down), max(1, h // down)
    mask = Image.new("L", (gw, gh), 0)
    px = mask.load()
    gx, gy, gr = cx / down, cy / down, radius / down
    for y in range(gh):
        for x in range(gw):
            d = math.hypot(x - gx, y - gy) / gr if gr else 2.0
            if d < 1.0:
                px[x, y] = round(255 * (1.0 - d))
    mask = mask.resize((w, h), Image.Resampling.BICUBIC)
    mask = mask.point(lambda v: round(v * opacity))
    layer = Image.new("RGBA", (w, h), (*colour, 255))
    layer.putalpha(mask)
    return layer


def build(scale: int) -> Image.Image:
    """Render at 2x the requested pixel density, then downsample for clean AA."""
    s = scale * 2
    w, h = W * s, H * s

    img = _vertical_gradient(w, h, [(0.0, "#262421"), (0.55, "#1c1b1a"), (1.0, "#131212")]).convert("RGBA")
    img = Image.alpha_composite(img, _radial_glow(w, h, 450 * s, -60 * s, 560 * s, _hex("#e6d4b1"), 0.17))

    # Top hairline (ivory fading at the edges), like the SteadyTakes background.
    line = Image.new("RGBA", (w, max(1, round(1.5 * s))), (0, 0, 0, 0))
    lpx = line.load()
    for x in range(w):
        t = x / max(1, w - 1)
        alpha = 0.5 * (t * 2) if t < 0.5 else 0.5 * (1 - (t - 0.5) * 2)
        colour = _hex("#fbf2df") if 0.35 <= t <= 0.65 else _hex("#e6d4b1")
        for y in range(line.height):
            lpx[x, y] = (*colour, round(255 * alpha))
    img.alpha_composite(line, (0, 0))

    # Two rounded drop-target cards behind the Finder icons.
    for cx in (230, 670):
        card_w, card_h, radius = 216 * s, 216 * s, 26 * s
        x0, y0 = (cx - 108) * s, 152 * s
        card = _vertical_gradient(round(card_w), round(card_h), [(0.0, "#312e2b"), (1.0, "#211f1e")])
        card = card.convert("RGBA")
        mask = Image.new("L", card.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=radius, fill=255)
        card.putalpha(mask)
        img.alpha_composite(card, (round(x0), round(y0)))
        edge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ed = ImageDraw.Draw(edge)
        ed.rounded_rectangle(
            (x0, y0, x0 + card_w - 1, y0 + card_h - 1),
            radius=radius,
            outline=(251, 242, 223, 48),
            width=max(1, round(1.0 * s)),
        )
        img = Image.alpha_composite(img, edge)

    # Scan-beam arrow between the two cards: mint → white → amber.
    beam_y = 260 * s
    bx1, bx2 = 364 * s, 538 * s
    beam_mask = Image.new("L", (w, h), 0)
    bd = ImageDraw.Draw(beam_mask)
    stroke = max(2, round(4 * s))
    radius_cap = stroke / 2
    bd.line((bx1, beam_y, 536 * s, beam_y), fill=255, width=stroke)
    for cap_x in (bx1, 536 * s):
        bd.ellipse(
            (cap_x - radius_cap, beam_y - radius_cap, cap_x + radius_cap, beam_y + radius_cap),
            fill=255,
        )
    stops = [
        (0.0, _hex("#7ff0c0"), 0.0),
        (0.3, _hex("#7ff0c0"), 1.0),
        (0.65, (255, 255, 255), 1.0),
        (1.0, _hex("#ffc46b"), 1.0),
    ]
    x_span = max(1, bx2 - bx1)
    strip = Image.new("RGB", (x_span, 1))
    spx = strip.load()
    alpha_strip = Image.new("L", (x_span, 1))
    apx = alpha_strip.load()
    for x in range(x_span):
        t = x / x_span
        left, right = stops[0], stops[-1]
        for i in range(len(stops) - 1):
            if stops[i][0] <= t <= stops[i + 1][0]:
                left, right = stops[i], stops[i + 1]
                break
        k = 0.0 if right[0] == left[0] else (t - left[0]) / (right[0] - left[0])
        colour = tuple(round(left[1][c] + (right[1][c] - left[1][c]) * k) for c in range(3))
        spx[x, 0] = colour  # type: ignore[assignment]
        apx[x, 0] = round(255 * (left[2] + (right[2] - left[2]) * k))
    beam_alpha = Image.new("L", (w, h), 0)
    beam_alpha.paste(alpha_strip.resize((x_span, h), Image.Resampling.NEAREST), (bx1, 0))
    beam_grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    beam_grad.paste(strip.resize((x_span, h), Image.Resampling.NEAREST), (bx1, 0))
    beam_grad.putalpha(ImageChops.multiply(beam_mask, beam_alpha))
    img = Image.alpha_composite(img, beam_grad)

    arrow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ad = ImageDraw.Draw(arrow)
    amber = (*_hex("#ffc46b"), 255)
    ad.line(
        [(520 * s, 244 * s), (536 * s, 260 * s), (520 * s, 276 * s)],
        fill=amber,
        width=stroke,
        joint="curve",
    )
    for px, py in ((520 * s, 244 * s), (536 * s, 260 * s), (520 * s, 276 * s)):
        ad.ellipse((px - radius_cap, py - radius_cap, px + radius_cap, py + radius_cap), fill=amber)
    img = Image.alpha_composite(img, arrow)

    # Top lockup: app icon + «SteadyCard» (San Francisco Semibold, ivory).
    icon_size = round(86 * s)
    gap = round(14 * s)
    font = _font(round(35 * s), 600)
    text_w = font.getlength(NAME)
    total = icon_size + gap + text_w
    x = (w - total) / 2
    top = round(37 * s)
    icon = Image.open(ICON).convert("RGBA").resize((icon_size, icon_size), Image.Resampling.LANCZOS)
    img.alpha_composite(icon, (round(x), top))
    draw = ImageDraw.Draw(img)
    bbox = font.getbbox("H")
    centre_y = top + icon_size / 2
    text_y = centre_y - (bbox[1] + bbox[3]) / 2
    # Keep the natural kerning by drawing the whole string once.
    draw.text((x + icon_size + gap, text_y), NAME, font=font, fill=FG)

    # Drag caption (same place and colour as SteadyTakes Build 204).
    cap_font = _font(round(16 * s), 400)
    cap_w = cap_font.getlength(CAPTION)
    draw.text(((w - cap_w) / 2, 402 * s), CAPTION, font=cap_font, fill=_hex("#b9b3a9"))

    return img.convert("RGB").resize((W * scale, H * scale), Image.Resampling.LANCZOS)


def main() -> None:
    OUT_1X.parent.mkdir(parents=True, exist_ok=True)
    build(1).save(OUT_1X, optimize=True)
    build(2).save(OUT_2X, optimize=True)
    print(f"wrote {OUT_1X} ({OUT_1X.stat().st_size} B)")
    print(f"wrote {OUT_2X} ({OUT_2X.stat().st_size} B)")


if __name__ == "__main__":
    main()
