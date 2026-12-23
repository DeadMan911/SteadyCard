"""Steady themes: «Графит» (default) and «Аврора».

Vendored from SteadyTakes 3.0.0 (15d77b1, app/theme.py); keep in sync, app-specific
rules live in ``EXTRA``.

A single source of truth for the app's look. Both themes share geometry, type and
rules and differ in colours only (``THEMES``). ``select`` publishes the colours of
one theme as module constants (``theme.TEXT`` …) and rebuilds ``STYLESHEET``, so it
runs before the widgets are created: the choice applies on the next launch, like
the language.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPalette, QRadialGradient
from PySide6.QtWidgets import QApplication

DEFAULT_THEME = "graphite"


def _vertical(top: str, bottom: str) -> str:
    return f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {top}, stop:1 {bottom})"


def _horizontal(*stops: tuple[float, str]) -> str:
    parts = ", ".join(f"stop:{at:g} {color}" for at, color in stops)
    return f"qlineargradient(x1:0, y1:0, x2:1, y2:0, {parts})"


_COMMON = {
    "DANGER": "#c44a55",
    "CTA": "#dc2626",  # hover of a destructive button
    "ON_DANGER_TEXT": "#ffffff",
    "ON_LIGHT": "#0b0d11",  # text on a class colour
    "PURPLE": "#a855f7",  # class ORANGE -> Resolve "Purple"
    "TL_RED": "#ef4444",  # class ORANGE is red on the timeline
    "TL_AUDIO": "#2c5f51",  # unclassified audio clip: Resolve-like green
    "TL_AUDIO_WAVE": "#e8f5ef",
    # the scan beam: mint -> white -> amber
    "BEAM_LINE": ("#7ff0c0", "#ffffff", "#ffc46b"),
    "BEAM_TAIL": "#7cc7a0",
    "BEAM_HEAD": "#b9f3da",
    "BEAM_GLOW": "#d8fff0",
}

THEMES: dict[str, dict[str, object]] = {
    "graphite": {
        # surfaces, from the lowest to the highest
        "SIDEBAR": "#131212",
        "BG": "#1c1b1a",
        "SURFACE": "#282624",
        "SURFACE_2": "#393632",  # hover, borders, slider groove
        "SURFACE_3": "#4a4641",
        "SURFACE_4": "#756f66",  # strong borders
        "SIDE_FILL": "#131212",
        "LINE": "#2b2926",
        "TEXT": "#f7f3ea",
        "TEXT_MUTED": "#b9b3a9",
        "TEXT_FAINT": "#989288",
        "ACCENT": "#e6d4b1",
        "ACCENT_HOVER": "#f1e3c4",
        "ACCENT_PRESSED": "#cdbb97",
        "ACCENT_BRIGHT": "#f1e3c4",
        "INFO_BRIGHT": "#fbf2df",
        "ON_ACCENT": "#1d1810",
        "CHOICE": "#f7f3ea",  # radio dot, checked box
        "SUCCESS": "#6fe0a8",
        "WARN": "#f0ac50",
        "CARD_FILL": _vertical("#282624", "#201f1e"),
        "CARD_TOP": "#403c37",
        "BUTTON_FILL": _vertical("#312f2c", "#292725"),
        "BUTTON_HOVER": _vertical("#3b3834", "#33302d"),
        "BUTTON_LINE": "#3f3b36",
        "CTA_FILL": _vertical("#fbf2df", "#e6d4b1"),
        "CTA_HOVER": _vertical("#fffaf0", "#f0e0c0"),
        "CTA_LINE": "#f8ecd3",
        "SLIDER_FILL": _horizontal((0, "#b9a883"), (1, "#f1e3c4")),
        "KNOB": _vertical("#fffdf8", "#e6dccb"),
        "GLOWS": ((0.5, -0.06, 0.67, 0.6, "#282522", 255),),
        "SUMMARY_LINE": ("#8f8268", "#fbf2df", "#8f8268"),
        "TL_BG": "#121111",
        "TL_CARD": "#211f1e",  # the card under the rounded timeline corners
        "TL_BAR": "#3d3b38",
        "TL_BAR_DONE": "#292726",
        "TL_OLIVE": "#6fe0a8",
        "TL_APRICOT": "#f0ac50",
        "TL_STABLE_GRAD": ("#8cf2be", "#52cb90"),
        "TL_UNSTABLE_GRAD": ("#fbc06a", "#d68f35"),
    },
    "aurora": {
        "SIDEBAR": "#0a0d11",
        "BG": "#0f1216",
        "SURFACE": "#1c2126",
        "SURFACE_2": "#2b3238",
        "SURFACE_3": "#3a434a",
        "SURFACE_4": "#64717a",
        "SIDE_FILL": "rgba(7, 9, 12, 158)",
        "LINE": "#20262b",
        "TEXT": "#f3f7f8",
        "TEXT_MUTED": "#aab5bb",
        "TEXT_FAINT": "#87939a",
        "ACCENT": "#74e6bd",
        "ACCENT_HOVER": "#a9f0cf",
        "ACCENT_PRESSED": "#58c9a0",
        "ACCENT_BRIGHT": "#a9f0cf",
        "INFO_BRIGHT": "#cdf3e4",
        "ON_ACCENT": "#0b1512",
        "CHOICE": "#74e6bd",
        "SUCCESS": "#62e2a6",
        "WARN": "#ffb454",
        "CARD_FILL": _vertical("rgba(226, 240, 246, 18)", "rgba(226, 240, 246, 9)"),
        "CARD_TOP": "rgba(226, 240, 246, 44)",
        "BUTTON_FILL": _vertical("rgba(226, 240, 246, 27)", "rgba(226, 240, 246, 15)"),
        "BUTTON_HOVER": _vertical("rgba(226, 240, 246, 44)", "rgba(226, 240, 246, 28)"),
        "BUTTON_LINE": "#30383e",
        "CTA_FILL": _horizontal((0, "#74e6bd"), (0.48, "#cdf3d8"), (1, "#ffd08a")),
        "CTA_HOVER": _horizontal((0, "#92f0cf"), (0.48, "#def8e6"), (1, "#ffdca6")),
        "CTA_LINE": "#c3efd9",
        "SLIDER_FILL": _horizontal((0, "#4fcf9f"), (1, "#a9f0cf")),
        "KNOB": "#f6fbfa",
        "GLOWS": (
            (0.18, -0.08, 0.48, 0.55, "#4fd1aa", 43),
            (0.88, -0.06, 0.48, 0.55, "#f6ad55", 31),
        ),
        "SUMMARY_LINE": ("#62e2a6", "#ffffff", "#ffb454"),
        "TL_BG": "#080a0d",
        "TL_CARD": "#171b1f",
        "TL_BAR": "#353c42",
        "TL_BAR_DONE": "#20252a",
        "TL_OLIVE": "#62e2a6",
        "TL_APRICOT": "#ffb454",
        "TL_STABLE_GRAD": ("#7ff5bd", "#3fca8b"),
        "TL_UNSTABLE_GRAD": ("#ffc673", "#e8963a"),
    },
}

# ---- constants of the selected theme (filled by ``select``) ----------------
SIDEBAR = BG = SURFACE = SURFACE_2 = SURFACE_3 = SURFACE_4 = SIDE_FILL = LINE = ""
TEXT = TEXT_MUTED = TEXT_FAINT = ""
ACCENT = ACCENT_HOVER = ACCENT_PRESSED = ACCENT_BRIGHT = INFO_BRIGHT = ON_ACCENT = CHOICE = ""
SUCCESS = WARN = PURPLE = DANGER = CTA = ON_DANGER_TEXT = ON_LIGHT = ""
CARD_FILL = CARD_TOP = BUTTON_FILL = BUTTON_HOVER = BUTTON_LINE = ""
CTA_FILL = CTA_HOVER = CTA_LINE = SLIDER_FILL = KNOB = ""
GLOWS: tuple[tuple[float, float, float, float, str, int], ...] = ()
SUMMARY_LINE: tuple[str, str, str] = ("", "", "")
BORDER = BORDER_STRONG = ""
# timeline (custom-painted)
TL_BG = TL_CARD = TL_BAR = TL_BAR_DONE = TL_OLIVE = TL_APRICOT = TL_ORANGE = TL_RED = ""
TL_STABLE = TL_UNSTABLE = TL_AUDIO = TL_AUDIO_WAVE = TL_PLAYHEAD = TL_SELECT = TL_TEXT = ""
TL_STABLE_GRAD: tuple[str, str] = ("", "")
TL_UNSTABLE_GRAD: tuple[str, str] = ("", "")
TL_SEG_GRAD: dict[str, tuple[str, str]] = {}
TL_DIM_ALPHA = 70
BEAM_LINE: tuple[str, str, str] = ("", "", "")
BEAM_TAIL = BEAM_HEAD = BEAM_GLOW = ""

# ---- geometry -------------------------------------------------------------
RADIUS = 9  # rows / buttons / tabs
RADIUS_CARD = 14  # cards
RADIUS_PILL = 13  # chips (half of ~26px height)
#: Qt resolves ``-apple-system`` to Helvetica Neue; this name is the system font.
UI_FAMILIES = (
    ("Segoe UI", "Arial")
    if sys.platform.startswith("win")
    else (".AppleSystemUIFont", "SF Pro Text", "Helvetica Neue", "Arial")
)
FONT_STACK = ", ".join(f'"{name}"' for name in UI_FAMILIES) + ", sans-serif"

_UI_DIR = Path(__file__).resolve().parent.parent / "resources" / "ui"
CHECK_IMAGE = (_UI_DIR / "check.png").as_posix()
CHEVRON_IMAGE = (_UI_DIR / "chevron.png").as_posix()

STYLESHEET = ""
_current = ""


def current() -> str:
    """Id of the selected theme."""
    return _current


def select(name: str) -> str:
    """Publish the colours of ``name`` (an unknown one → the default); returns the id."""
    global STYLESHEET, _current
    _current = name if name in THEMES else DEFAULT_THEME
    values = {**_COMMON, **THEMES[_current]}
    scope = globals()
    scope.update(values)
    scope.update(
        BORDER=values["SURFACE_2"],
        BORDER_STRONG=values["SURFACE_4"],
        TL_STABLE=values["TL_OLIVE"],
        TL_UNSTABLE=values["TL_APRICOT"],
        TL_ORANGE=values["TL_RED"],
        TL_SELECT=values["TEXT"],
        TL_PLAYHEAD=values["TEXT"],
        TL_TEXT=values["TEXT_FAINT"],
        TL_SEG_GRAD={
            values["TL_OLIVE"]: values["TL_STABLE_GRAD"],
            values["TL_APRICOT"]: values["TL_UNSTABLE_GRAD"],
            values["TL_RED"]: ("#f87171", "#dc2626"),
        },
    )
    STYLESHEET = _build_stylesheet() + _extra()
    return _current


def paint_window(painter: QPainter, rect: QRectF) -> None:
    """Window background: the base colour with soft light from above."""
    painter.fillRect(rect, QColor(BG))
    for cx, cy, rx, ry, color, alpha in GLOWS:
        painter.save()
        painter.translate(rect.left() + cx * rect.width(), rect.top() + cy * rect.height())
        painter.scale(rx * rect.width(), ry * rect.height())
        glow = QRadialGradient(QPointF(0, 0), 1.0)
        inner, outer = QColor(color), QColor(color)
        inner.setAlpha(alpha)
        outer.setAlpha(0)
        glow.setColorAt(0.0, inner)
        glow.setColorAt(1.0, outer)
        painter.fillRect(QRectF(-1, -1, 2, 2), glow)
        painter.restore()


def line_gradient(width: float, middle: float) -> QLinearGradient:
    """The hairline over the summary; its light point sits at the stable share."""
    gradient = QLinearGradient(0, 0, width, 0)
    left, light, right = SUMMARY_LINE
    gradient.setColorAt(0.0, QColor(left))
    gradient.setColorAt(max(0.02, min(0.98, middle)), QColor(light))
    gradient.setColorAt(1.0, QColor(right))
    return gradient


def _build_stylesheet() -> str:
    return f"""
* {{
    font-family: {FONT_STACK};
    font-size: 14px;
    color: {TEXT};
    outline: none;
}}
QWidget, QMainWindow, QDialog {{ background: {BG}; }}
QWidget[clear="true"] {{ background: transparent; }}
QMainWindow::separator {{ background: {BORDER}; width: 1px; height: 1px; }}
/* the sidebar keeps its own, darker surface (Paseo layer rule) */
QWidget#sidebarBody, QWidget#leverGrid, QWidget#sidebarFooter, QWidget#sidebarViewport {{
    background: transparent;
}}

/* ---------- text ---------- */
QLabel {{ background: transparent; color: {TEXT_MUTED}; }}
QLabel#title {{ color: {TEXT}; font-size: 15px; font-weight: 600; }}
QLabel#pageTitle {{ color: {TEXT}; font-size: 21px; font-weight: 600; }}
QLabel#dropTitle {{ color: {TEXT}; font-size: 25px; font-weight: 600; }}
QLabel#breadcrumb {{ color: {TEXT_FAINT}; font-size: 13px; }}
QLabel#sectionHeader {{ color: {TEXT_FAINT}; font-size: 12px; font-weight: 600; }}
QLabel#metricCaption {{ color: {TEXT_FAINT}; font-size: 11px; }}
QLabel#rowLabel {{ color: {TEXT_MUTED}; font-size: 12px; }}
QLabel#railCaption {{ color: {TEXT_MUTED}; font-size: 14px; }}
QLabel#rowValue {{ color: {TEXT}; font-size: 12.5px; font-weight: 600; }}
QLabel#rowValueBig {{ color: {TEXT}; font-size: 16px; font-weight: 500; }}
QLabel#meta {{ color: {TEXT_FAINT}; font-size: 12px; }}
QLabel#hint {{ color: {TEXT_MUTED}; font-size: 12px; padding: 4px 12px 0 12px; }}
QLabel#emptyState {{ color: {TEXT_FAINT}; padding: 16px; }}
QLabel#cardTitle {{ color: {TEXT_FAINT}; font-size: 11px; font-weight: 600; letter-spacing: 1px; }}
QLabel#metricBig {{ color: {TEXT}; font-size: 28px; font-weight: 500; }}
QLabel#summaryValue {{ color: {TEXT}; font-size: 34px; font-weight: 500; }}
QLabel#summaryValueSoft {{ color: {TEXT_MUTED}; font-size: 34px; font-weight: 500; }}
QLabel#metricUnit {{ color: {TEXT_FAINT}; font-size: 11px; }}
QLabel#metricMid {{ color: {TEXT}; font-size: 18px; font-weight: 500; }}
QLabel#navValue {{ color: {TEXT_FAINT}; font-size: 12px; }}
QLabel#popupTitle {{ color: {TEXT}; font-size: 13px; font-weight: 600; }}
QLabel#popupSub {{ color: {TEXT_FAINT}; font-size: 12px; }}
QLabel#popupLabel {{ color: {TEXT_MUTED}; font-size: 12px; }}
QLabel#popupValue {{ color: {TEXT}; font-size: 14px; font-weight: 600; }}

/* ---------- surfaces ---------- */
QFrame#sidebar {{ background: {SIDE_FILL}; border: none; border-right: 1px solid {LINE}; }}
QFrame#sidebarRight {{ background: {SIDE_FILL}; border: none; border-left: 1px solid {LINE}; }}
QWidget#centerColumn {{ background: transparent; }}
QFrame#topbar {{ background: {BG}; border: none; border-bottom: 1px solid {BORDER}; }}
QFrame#statusBar {{ background: transparent; border: none; }}
QLabel#statusText {{ color: {TEXT_FAINT}; font-size: 12px; }}
QFrame#card {{
    background: {CARD_FILL}; border: 1px solid {BORDER}; border-top-color: {CARD_TOP};
    border-radius: {RADIUS_CARD}px;
}}
/* empty screen: the drop zone (its dashed frame is painted by StartPanel) */
QFrame#dropCard {{
    background: {CARD_FILL}; border: 1px solid {BORDER}; border-top-color: {CARD_TOP};
    border-radius: 18px;
}}
QFrame#progressNote {{ background: transparent; border: none; }}
QFrame#clipPopup {{
    background: {SURFACE}; border: 1px solid {SURFACE_4}; border-radius: {RADIUS_CARD}px;
}}
QFrame#divider {{ background: {LINE}; border: none; max-height: 1px; min-height: 1px; }}

/* ---------- chips / badges ---------- */
QLabel#badge, QLabel#chip {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: {RADIUS_PILL}px;
    padding: 5px 12px; color: {TEXT_MUTED}; font-weight: 600; font-size: 12px;
}}
QLabel#chipMuted {{
    background: transparent; border: 1px solid {BORDER}; border-radius: {RADIUS_PILL}px;
    padding: 4px 12px; color: {TEXT_FAINT}; font-size: 12px;
}}
QPushButton[pill="true"] {{
    background: transparent; border: none; border-radius: {RADIUS}px;
    padding: 6px 12px; color: {TEXT_FAINT};
}}
QPushButton[pill="true"]:hover {{ background: {SURFACE_2}; color: {TEXT_MUTED}; }}
QPushButton[pill="true"]:checked {{ background: {SURFACE_2}; color: {TEXT}; }}

/* ---------- buttons ---------- */
QPushButton {{
    background: {BUTTON_FILL}; border: 1px solid {BUTTON_LINE}; border-radius: {RADIUS}px;
    padding: 8px 12px; color: {TEXT};
}}
QPushButton:hover {{ background: {BUTTON_HOVER}; border-color: {SURFACE_4}; }}
QPushButton:pressed {{ background: {SURFACE}; }}
QPushButton:focus {{ border-color: {ACCENT_BRIGHT}; }}
QPushButton:disabled {{ color: {TEXT_FAINT}; background: {SURFACE}; border-color: {LINE}; }}
QPushButton[accent="true"] {{
    background: {CTA_FILL}; border-color: {CTA_LINE}; color: {ON_ACCENT}; font-weight: 600;
}}
QPushButton[accent="true"]:hover {{ background: {CTA_HOVER}; border-color: {CTA_LINE}; }}
QPushButton[accent="true"]:pressed {{ background: {ACCENT_PRESSED}; }}
QPushButton[accent="true"]:disabled {{ background: {SURFACE}; border-color: {BORDER}; color: {TEXT_FAINT}; }}
QPushButton[danger="true"] {{ background: {DANGER}; border-color: {DANGER}; color: {ON_DANGER_TEXT}; }}
QPushButton[danger="true"]:hover {{ background: {CTA}; border-color: {CTA}; }}

/* sidebar navigation rows */
QPushButton[nav="true"] {{
    background: transparent; border: none; border-radius: {RADIUS}px;
    padding: 8px 12px; color: {TEXT_MUTED}; text-align: left;
}}
QPushButton[nav="true"]:hover {{ background: {SURFACE_2}; color: {TEXT}; }}
QPushButton[nav="true"]:checked {{ background: {SURFACE_2}; color: {TEXT}; font-weight: 600; }}
QPushButton[nav="true"]:disabled {{ color: {TEXT_FAINT}; background: transparent; }}

/* sidebar mode checkboxes (2.2.0 «exclude unstable»): a flat indicator that
   matches the sidebar surface — the native one paints its own lighter row */
QCheckBox[exclude="true"] {{
    color: {TEXT_MUTED}; spacing: 10px; background: transparent;
    /* same 34 px row height as the nav buttons above (owner 2026-12-10:
       14 px text on a 17 px row read larger than the nav rows) */
    padding: 8px 0px;
}}
QCheckBox[exclude="true"]::indicator {{
    width: 15px; height: 15px; border: 1px solid {BORDER_STRONG};
    border-radius: 4px; background: transparent;
}}
QCheckBox[exclude="true"]::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox[exclude="true"]::indicator:checked {{
    background: {CHOICE}; border-color: {CHOICE}; image: url("{CHECK_IMAGE}");
}}
QCheckBox[exclude="true"]:disabled {{ color: {TEXT_FAINT}; }}
QCheckBox[exclude="true"]::indicator:disabled {{
    border-color: {BORDER}; background: {SURFACE};
}}
QCheckBox[exclude="true"]::indicator:checked:disabled {{ background: {TEXT_FAINT}; }}

/* GUI audit U7: import-option checkboxes keep their compact native row but get
   the same contrasted flat indicator as the destination checkboxes (the native
   unchecked box was a dark square without a border on the sidebar surface). */
QCheckBox[importOpt="true"] {{
    color: {TEXT}; background: transparent; spacing: 9px; padding: 3px 0px;
}}
QCheckBox[importOpt="true"]::indicator {{
    width: 15px; height: 15px; border: 1px solid {BORDER_STRONG};
    border-radius: 4px; background: transparent;
}}
QCheckBox[importOpt="true"]::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox[importOpt="true"]::indicator:checked {{
    background: {CHOICE}; border-color: {CHOICE}; image: url("{CHECK_IMAGE}");
}}
QCheckBox[importOpt="true"]:disabled {{ color: {TEXT_FAINT}; }}
QCheckBox[importOpt="true"]::indicator:disabled {{
    border-color: {BORDER}; background: {SURFACE};
}}
QCheckBox[importOpt="true"]::indicator:checked:disabled {{ background: {TEXT_FAINT}; }}

/* 2.9.0: one choice of several (after import · unstable parts) */
QRadioButton {{ background: transparent; color: {TEXT_MUTED}; spacing: 9px; padding: 4px 0; }}
QRadioButton:checked {{ color: {TEXT}; }}
QRadioButton:disabled {{ color: {TEXT_FAINT}; }}
QRadioButton::indicator {{
    width: 15px; height: 15px; border: 1px solid {BORDER_STRONG};
    border-radius: 8px; background: transparent;
}}
QRadioButton::indicator:hover {{ border-color: {ACCENT}; }}
QRadioButton::indicator:checked {{
    border: 1px solid {CHOICE};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 {CHOICE}, stop:0.46 {CHOICE}, stop:0.54 {SURFACE}, stop:1 {SURFACE});
}}
QRadioButton::indicator:checked:disabled {{
    border-color: {BORDER_STRONG};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 {TEXT_FAINT}, stop:0.42 {TEXT_FAINT}, stop:0.5 {SURFACE}, stop:1 {SURFACE});
}}
QPushButton[small="true"] {{ padding: 3px 10px; }}

/* lever reset buttons (↺): compact icon buttons next to the value */
QPushButton[iconReset="true"] {{ padding: 0px; font-size: 15px; }}

/* option pairs: two alternative paths side by side (each half the width) */
QPushButton[pair="true"] {{
    text-align: center;
    padding: 8px 8px;
    font-size: 13px;
}}

QGroupBox {{
    border: none;
    margin-top: 12px;
    padding-top: 8px;
    font-size: 12px;
    color: {TEXT_FAINT};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 0;
    padding: 0 0 4px 0;
}}

QPushButton#iconButton {{
    background: transparent; border: 1px solid transparent; border-radius: {RADIUS}px;
    padding: 4px 8px; color: {TEXT_FAINT}; font-size: 15px;
}}
QPushButton#iconButton:hover {{ background: {SURFACE_2}; color: {TEXT}; }}
QPushButton#iconButton:checked {{ background: {SURFACE_2}; color: {ACCENT_BRIGHT}; }}

/* ---------- inputs ---------- */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {BUTTON_FILL}; border: 1px solid {BUTTON_LINE}; border-radius: {RADIUS}px;
    padding: 6px 12px; selection-background-color: {ACCENT}; selection-color: {ON_LIGHT};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT_BRIGHT}; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: {TEXT_FAINT}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{CHEVRON_IMAGE}"); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE}; border: 1px solid {SURFACE_4}; border-radius: {RADIUS}px;
    padding: 4px; selection-background-color: {ACCENT}; selection-color: {ON_ACCENT};
}}

/* ---------- slider ---------- */
QSlider {{ background: transparent; }}
QSlider::groove:horizontal {{ height: 3px; background: {SURFACE_2}; border-radius: 1px; }}
QSlider::sub-page:horizontal {{ background: {SLIDER_FILL}; border-radius: 1px; }}
QSlider::sub-page:horizontal:disabled {{ background: {SURFACE_3}; }}
QSlider::handle:horizontal {{
    background: {KNOB}; width: 14px; height: 14px; margin: -6px 0; border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{ background: {ACCENT_BRIGHT}; }}
QSlider::handle:horizontal:disabled {{ background: {SURFACE_4}; }}

/* ---------- progress ---------- */
QProgressBar {{
    background: {SURFACE_2}; border: none; border-radius: 2px;
    text-align: center; height: 4px; color: {TEXT_FAINT};
}}
QProgressBar::chunk {{ background: {SLIDER_FILL}; border-radius: 2px; }}

/* ---------- data views ---------- */
QTableWidget, QTableView, QTreeWidget, QTreeView {{
    background: {SURFACE}; alternate-background-color: {SURFACE_2}; border: none;
    gridline-color: transparent; selection-background-color: {ACCENT}; selection-color: {ON_ACCENT};
}}
QTableWidget::item, QTreeWidget::item {{ padding: 6px 8px; border: none; }}
QTableWidget::item:selected, QTreeWidget::item:selected {{
    background: {ACCENT}; color: {ON_ACCENT};
}}
QHeaderView::section {{
    background: transparent; color: {TEXT_FAINT}; border: none;
    border-bottom: 1px solid {BORDER}; padding: 6px 12px; font-weight: 600; font-size: 12px;
}}
QTableCornerButton::section {{ background: transparent; border: none; }}

/* ---------- docks ---------- */
QDockWidget {{ titlebar-close-icon: none; titlebar-normal-icon: none; }}
QDockWidget::title {{
    background: {BG}; border-bottom: 1px solid {BORDER};
    padding: 6px 12px; color: {TEXT_FAINT}; font-weight: 600; font-size: 12px;
}}

QSplitter::handle {{ background: {BORDER}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical {{ height: 1px; }}

QToolTip {{
    background: {SURFACE}; color: {TEXT}; border: 1px solid {SURFACE_4};
    border-radius: {RADIUS}px; padding: 4px 8px;
}}

QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {SURFACE_3}; border-radius: 4px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {ACCENT_BRIGHT}; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {SURFACE_3}; border-radius: 4px; min-width: 24px; }}
QScrollBar::handle:horizontal:hover {{ background: {ACCENT_BRIGHT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QMenu {{ background: {SURFACE}; border: 1px solid {SURFACE_3}; padding: 5px; }}
QMenu::item {{ background: transparent; color: {TEXT}; padding: 6px 22px 6px 10px; border-radius: 6px; }}
QMenu::item:selected {{ background: {SURFACE_2}; }}
QMenu::item:disabled {{ color: {TEXT_FAINT}; }}
QMenu::separator {{ height: 1px; background: {SURFACE_2}; margin: 5px 8px; }}
"""


def _extra() -> str:
    return f"""
QCheckBox {{ background: transparent; color: {TEXT_MUTED}; spacing: 9px; padding: 4px 0; }}
QCheckBox:hover, QCheckBox:checked {{ color: {TEXT}; }}
QCheckBox:disabled {{ color: {TEXT_FAINT}; }}
QCheckBox::indicator {{
    width: 15px; height: 15px; border: 1px solid {BORDER_STRONG};
    border-radius: 4px; background: transparent;
}}
QCheckBox::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox::indicator:checked {{
    background: {CHOICE}; border-color: {CHOICE}; image: url("{CHECK_IMAGE}");
}}
QCheckBox::indicator:disabled {{ border-color: {BORDER}; background: {SURFACE}; }}
QCheckBox::indicator:checked:disabled {{ background: {TEXT_FAINT}; }}
QTableWidget {{ background: transparent; alternate-background-color: transparent; }}
QTableWidget::item {{ border-bottom: 1px solid {LINE}; padding: 7px 10px; }}
QTableWidget::item:selected {{ background: {SURFACE_2}; color: {TEXT}; }}
QHeaderView {{ background: transparent; }}
QHeaderView::section {{ padding: 7px 10px; font-weight: 400; }}
QScrollArea {{ background: transparent; border: none; }}
"""


def _dark_palette() -> QPalette:
    p = QPalette()
    p.setColor(QPalette.ColorRole.Window, QColor(BG))
    p.setColor(QPalette.ColorRole.WindowText, QColor(TEXT))
    p.setColor(QPalette.ColorRole.Base, QColor(SURFACE))
    p.setColor(QPalette.ColorRole.AlternateBase, QColor(SURFACE_2))
    p.setColor(QPalette.ColorRole.Text, QColor(TEXT))
    p.setColor(QPalette.ColorRole.Button, QColor(SURFACE))
    p.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT))
    p.setColor(QPalette.ColorRole.Highlight, QColor(ACCENT))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor(ON_ACCENT))
    p.setColor(QPalette.ColorRole.ToolTipBase, QColor(SURFACE))
    p.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT))
    p.setColor(QPalette.ColorRole.PlaceholderText, QColor(TEXT_FAINT))
    return p


def apply_theme(app: QApplication | None = None) -> None:
    """Apply the dark theme to the application (idempotent)."""
    current_app = app or QApplication.instance()
    if not isinstance(current_app, QApplication):
        return
    app = current_app
    app.setStyle("Fusion")
    app.setPalette(_dark_palette())
    app.setStyleSheet(STYLESHEET)
    # Qt 6.8+: ask the platform for a dark colour scheme so the native macOS
    # title bar matches the dark app instead of staying light.
    try:
        hints = app.styleHints()
        if hasattr(hints, "setColorScheme"):
            hints.setColorScheme(Qt.ColorScheme.Dark)
    except Exception:  # noqa: BLE001 - older Qt / non-macOS platforms
        pass


select(DEFAULT_THEME)
