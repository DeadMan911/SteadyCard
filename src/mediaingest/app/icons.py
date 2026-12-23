"""2.8.9 item 15: one consistent stroke-icon set (24-unit grid, lucide-like).

Each icon is a list of primitives on a 24×24 grid with a 1.55 stroke, round
caps/joins.  The same definition renders to a ``QIcon`` (QPainter, any size,
HiDPI) and to an SVG string (``to_svg``) — no QtSvg module is needed in the
bundle.  ``tools`` can dump the set to ``resources/icons/*.svg``.

Primitives: ``("poly", [(x, y), ...])`` open polyline, ``("closed", [...])``
polygon, ``("circle", cx, cy, r)``, ``("rect", x, y, w, h, rx)``,
``("arc", cx, cy, r, start_deg, span_deg)`` (counter-clockwise, Qt angles).
"""

from __future__ import annotations

import functools
import math
from typing import Any

__all__ = ["ICONS", "dot", "icon", "set_icon", "to_svg"]

STROKE = 1.55

ICONS: dict[str, list[tuple[Any, ...]]] = {
    "file": [
        ("closed", [(6, 3), (14, 3), (19, 8), (19, 21), (6, 21)]),
        ("poly", [(14, 3), (14, 8), (19, 8)]),
    ],
    "timeline": [  # import timeline: file with track bars
        ("closed", [(5, 3), (14, 3), (19, 8), (19, 21), (5, 21)]),
        ("poly", [(14, 3), (14, 8), (19, 8)]),
        ("poly", [(8, 13), (13, 13)]),
        ("poly", [(10, 17), (16, 17)]),
    ],
    "folder": [
        ("closed", [(3, 6), (9, 6), (11, 8), (21, 8), (21, 19), (3, 19)]),
    ],
    "files": [
        ("closed", [(8, 3), (15, 3), (19, 7), (19, 17), (8, 17)]),
        ("poly", [(5, 7), (5, 21), (15, 21)]),
    ],
    "sync": [  # Syncaila: two waves locked together
        ("poly", [(3, 9), (6, 6), (9, 9), (12, 6), (15, 9), (18, 6), (21, 9)]),
        ("poly", [(3, 15), (6, 12), (9, 15), (12, 12), (15, 15), (18, 12), (21, 15)]),
        ("poly", [(12, 17), (12, 21)]),
        ("poly", [(12, 3), (12, 5)]),
    ],
    "from_resolve": [  # download into the app
        ("poly", [(12, 3), (12, 15)]),
        ("poly", [(7, 10), (12, 15), (17, 10)]),
        ("poly", [(4, 15), (4, 20), (20, 20), (20, 15)]),
    ],
    "to_resolve": [  # upload / send
        ("poly", [(12, 15), (12, 3)]),
        ("poly", [(7, 8), (12, 3), (17, 8)]),
        ("poly", [(4, 15), (4, 20), (20, 20), (20, 15)]),
    ],
    "analyze": [  # play + pulse
        ("closed", [(7, 4), (19, 12), (7, 20)]),
    ],
    "check": [("poly", [(4, 12.5), (9.5, 18), (20, 6)])],
    "export": [  # share: box + arrow out
        ("poly", [(14, 4), (20, 4), (20, 10)]),
        ("poly", [(20, 4), (11, 13)]),
        ("poly", [(18, 14), (18, 20), (4, 20), (4, 6), (10, 6)]),
    ],
    "save": [
        ("rect", 4, 4, 16, 16, 2),
        ("poly", [(8, 4), (8, 9), (15, 9), (15, 4)]),
        ("rect", 7.5, 13, 9, 7, 0.5),
    ],
    "open": [  # folder open
        ("poly", [(3, 18), (3, 6), (9, 6), (11, 8), (19, 8), (19, 11)]),
        ("closed", [(3, 18), (6.5, 11), (21.5, 11), (18, 18)]),
    ],
    "cancel": [("poly", [(6, 6), (18, 18)]), ("poly", [(18, 6), (6, 18)])],
    "settings": [
        ("poly", [(4, 7), (20, 7)]),
        ("poly", [(4, 12), (20, 12)]),
        ("poly", [(4, 17), (20, 17)]),
        ("circle", 9, 7, 2),
        ("circle", 15, 12, 2),
        ("circle", 10, 17, 2),
    ],
    "report": [  # bar chart in a page
        ("rect", 4, 3, 16, 18, 2),
        ("poly", [(8, 17), (8, 13)]),
        ("poly", [(12, 17), (12, 8)]),
        ("poly", [(16, 17), (16, 11)]),
    ],
    "queue": [  # stacked list
        ("poly", [(8, 6), (20, 6)]),
        ("poly", [(8, 12), (20, 12)]),
        ("poly", [(8, 18), (20, 18)]),
        ("circle", 4.5, 6, 1),
        ("circle", 4.5, 12, 1),
        ("circle", 4.5, 18, 1),
    ],
    "recent": [  # clock
        ("circle", 12, 12, 8.5),
        ("poly", [(12, 7), (12, 12), (15.5, 14)]),
    ],
    "license": [  # key
        ("circle", 7.5, 16, 4.5),
        ("poly", [(10.8, 12.7), (20, 3.5)]),
        ("poly", [(16, 7.5), (19.5, 11)]),
    ],
    "help": [
        ("circle", 12, 12, 8.5),
        ("arc", 12, 10, 2.8, 180, -220),
        ("poly", [(12, 13), (12, 14.2)]),
        ("circle", 12, 17.2, 0.4),
    ],
    "keyboard": [
        ("rect", 3, 6, 18, 12, 2),
        ("poly", [(7, 10), (7.01, 10)]),
        ("poly", [(11, 10), (11.01, 10)]),
        ("poly", [(15, 10), (15.01, 10)]),
        ("poly", [(8, 14), (16, 14)]),
    ],
    "reset": [
        ("arc", 12, 12.5, 7.5, 120, 300),
        ("poly", [(8.2, 2.8), (8.2, 6.4), (11.8, 6.4)]),
    ],
    "down": [("poly", [(5, 9), (12, 16), (19, 9)])],
    "up": [("poly", [(5, 15), (12, 8), (19, 15)])],
    "next": [("poly", [(9, 5), (16, 12), (9, 19)])],
    "prev": [("poly", [(15, 5), (8, 12), (15, 19)])],
    "preset": [  # sparkles / magic
        (
            "poly",
            [
                (12, 3),
                (13.6, 8.4),
                (19, 10),
                (13.6, 11.6),
                (12, 17),
                (10.4, 11.6),
                (5, 10),
                (10.4, 8.4),
                (12, 3),
            ],
        ),
        ("poly", [(18, 16), (18, 21)]),
        ("poly", [(15.5, 18.5), (20.5, 18.5)]),
    ],
    "compact": [
        ("rect", 3, 5, 18, 14, 2),
        ("poly", [(9, 5), (9, 19)]),
        ("poly", [(12.5, 10), (17.5, 10)]),
        ("poly", [(12.5, 14), (15.5, 14)]),
    ],
}


def to_svg(name: str, color: str = "currentColor", size: int = 24) -> str:
    parts: list[str] = []
    for prim in ICONS[name]:
        kind = prim[0]
        if kind in ("poly", "closed"):
            pts = " ".join(f"{x:g},{y:g}" for x, y in prim[1])
            tag = "polygon" if kind == "closed" else "polyline"
            parts.append(f'<{tag} points="{pts}"/>')
        elif kind == "circle":
            _, cx, cy, r = prim
            parts.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="{r:g}"/>')
        elif kind == "rect":
            _, x, y, w, h, rx = prim
            parts.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{rx:g}"/>')
        elif kind == "arc":
            _, cx, cy, r, start, span = prim
            a0 = math.radians(start)
            a1 = math.radians(start + span)
            x0, y0 = cx + r * math.cos(a0), cy - r * math.sin(a0)
            x1, y1 = cx + r * math.cos(a1), cy - r * math.sin(a1)
            large = 1 if abs(span) > 180 else 0
            sweep = 0 if span > 0 else 1
            parts.append(f'<path d="M{x0:.2f} {y0:.2f} A{r:g} {r:g} 0 {large} {sweep} {x1:.2f} {y1:.2f}"/>')
    body = "".join(parts)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" '
        f'viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="{STROKE:g}" '
        f'stroke-linecap="round" stroke-linejoin="round">{body}</svg>'
    )


#: gap baked into the picture: Qt keeps only 4 px between an icon and its text
GAP = 5


@functools.lru_cache(maxsize=256)
def icon(name: str, color: str, size: int = 18, gap: int = 0) -> Any:
    """``QIcon`` of ``name`` tinted ``color`` (rendered at 1× and 2×).

    ``gap`` adds empty pixels on the right (icon size: ``size + gap`` × ``size``).
    """
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

    result = QIcon()
    for scale in (1, 2):
        px = size * scale
        pm = QPixmap(px + gap * scale, px)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        k = px / 24.0
        pen = QPen(QColor(color), max(1.0, STROKE * k * 0.86))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for prim in ICONS[name]:
            kind = prim[0]
            if kind in ("poly", "closed"):
                poly = QPolygonF([QPointF(x * k, y * k) for x, y in prim[1]])
                if kind == "closed":
                    p.drawPolygon(poly)
                else:
                    p.drawPolyline(poly)
            elif kind == "circle":
                _, cx, cy, r = prim
                p.drawEllipse(QPointF(cx * k, cy * k), r * k, r * k)
            elif kind == "rect":
                _, x, y, w, h, rx = prim
                p.drawRoundedRect(QRectF(x * k, y * k, w * k, h * k), rx * k, rx * k)
            elif kind == "arc":
                _, cx, cy, r, start, span = prim
                p.drawArc(
                    QRectF((cx - r) * k, (cy - r) * k, 2 * r * k, 2 * r * k),
                    int(start * 16),
                    int(span * 16),
                )
        p.end()
        pm.setDevicePixelRatio(scale)
        result.addPixmap(pm)
    return result


def set_icon(btn: Any, name: str, color: str, size: int = 18) -> None:
    """Icon of a button with a caption."""
    from PySide6.QtCore import QSize

    btn.setIcon(icon(name, color, size, GAP))
    btn.setIconSize(QSize(size + GAP, size))


@functools.lru_cache(maxsize=16)
def dot(color: str, size: int = 8, gap: int = 0) -> Any:
    """Round colour mark of a legend entry."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

    result = QIcon()
    for scale in (1, 2):
        pm = QPixmap((size + gap) * scale, size * scale)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(QRectF(0.5 * scale, 0.5 * scale, (size - 1) * scale, (size - 1) * scale))
        p.end()
        pm.setDevicePixelRatio(scale)
        result.addPixmap(pm)
    return result
