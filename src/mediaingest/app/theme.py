"""SteadyCard — dark theme in the Paseo visual language.

Vendored (adapted) from resolve-color-setup (``src/colorsetup/app/theme.py``),
itself vendored from gimbal-stability (``src/gimbal_stability/app/theme.py``).
Kept: the Paseo palette, geometry tokens and the QSS sections a one-page
utility needs (labels, cards, buttons, inputs, checkbox, progress, table,
tooltips).  Dropped as gyro-domain: the timeline/plot constants and their
QSS, sidebar/dock/slider sections.

D29 (owner): element styling re-synced with current SteadyTakes —
typography sizes (cardTitle/sectionHeader), accent hover/pressed states,
12px-radius inputs with focus border and custom combo arrow, pill progress
bar, 34px option-checkbox rows (``[exclude="true"]``) and flat nav buttons
(``[nav="true"]``, used by «О приложении» in the sidebar footer).
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

__all__ = ["apply_theme"]

# ---- Paseo palette --------------------------------------------------------
# Surface layers, from the lowest to the highest: sidebar -> window -> card ->
# hover -> selection -> strong border.
SIDEBAR = "#21252d"  # surfaceSidebar (side panels, SteadyTakes)
BG = "#282c34"  # surface0 (window / content)
SURFACE = "#2f333d"  # surface1 (cards, inputs, chips)
SURFACE_2 = "#383c48"  # surface2 (active tab, borders, hover)
SURFACE_3 = "#4a4f5e"  # surface3 (selection)
SURFACE_4 = "#5b6175"  # surface4 (strong borders)

BORDER = SURFACE_2  # borders share the hover layer by design
BORDER_STRONG = SURFACE_4

TEXT = "#fafafa"  # foreground
TEXT_MUTED = "#c8ccd8"  # foregroundMuted (captions)
TEXT_FAINT = "#a0a4b2"  # foregroundExtraMuted (meta)

ACCENT = "#3b6fcf"  # primary action / focus
ACCENT_HOVER = "#4a7fd8"
ACCENT_PRESSED = "#3563b8"
ACCENT_BRIGHT = "#7eaaeb"  # links / active icons
INFO_BRIGHT = "#b4d0fc"  # light blue
DANGER = "#c44a55"
CTA = "#dc2626"  # bright call-to-action
SUCCESS = "#4ade80"
WARN = "#f5c451"
ON_ACCENT = "#f7f9ff"  # text/icons on an accent-filled surface
ON_DANGER_TEXT = "#ffffff"  # text/icons on a danger-filled surface
ON_LIGHT = "#0b0d11"  # text/icons on a light chip / input selection (SteadyTakes)

# ---- geometry -------------------------------------------------------------
RADIUS = 8  # rows / buttons / tabs
RADIUS_CARD = 12  # cards / inputs / composer
RADIUS_PILL = 13  # chips
FONT_STACK = '-apple-system, "SF Pro Text", "Helvetica Neue", Arial, sans-serif'

STYLESHEET = f"""
* {{
    font-family: {FONT_STACK};
    font-size: 14px;
    color: {TEXT};
    outline: none;
}}
QWidget, QMainWindow, QDialog {{ background: {BG}; }}
/* the sidebars keep their own, darker surface (Paseo layer rule) */
QWidget#sidebarBody, QWidget#sidebarFooter, QWidget#sidebarViewport {{
    background: transparent;
}}

/* ---------- text ---------- */
QLabel {{ background: transparent; color: {TEXT_MUTED}; }}
QLabel#title {{ color: {TEXT}; font-size: 15px; font-weight: 600; }}
QLabel#breadcrumb {{ color: {TEXT_FAINT}; font-size: 13px; }}
QLabel#sectionHeader {{ color: {TEXT_FAINT}; font-size: 12.5px; font-weight: 600; }}
QLabel#meta {{ color: {TEXT_FAINT}; font-size: 12px; }}
QLabel#hint {{ color: {TEXT_MUTED}; font-size: 12px; padding: 4px 12px 0 12px; }}
QLabel#emptyState {{ color: {TEXT_FAINT}; padding: 16px; }}
QLabel#cardTitle {{ color: {TEXT_FAINT}; font-size: 12px; font-weight: 600; letter-spacing: 0.6px; }}
QLabel#statusText {{ color: {TEXT_MUTED}; font-size: 12px; }}

/* ---------- chips / badges ---------- */
QLabel#badge, QLabel#chip {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: {RADIUS_PILL}px;
    padding: 5px 12px; color: {TEXT_MUTED}; font-weight: 600; font-size: 12px;
}}

/* ---------- surfaces ---------- */
QFrame#sidebar {{ background: {SIDEBAR}; border: none; border-right: 1px solid {BORDER}; }}
QFrame#sidebarRight {{ background: {SIDEBAR}; border: none; border-left: 1px solid {BORDER}; }}
QLabel#navValue {{ color: {TEXT_FAINT}; font-size: 12px; }}
QFrame#topbar {{ background: {BG}; border: none; border-bottom: 1px solid {BORDER}; }}
QFrame#statusBar {{ background: {BG}; border: none; border-top: 1px solid {BORDER}; }}
QFrame#card {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: {RADIUS_CARD}px;
}}
QFrame#divider {{ background: {BORDER}; border: none; max-height: 1px; min-height: 1px; }}

/* ---------- buttons ---------- */
QPushButton {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: {RADIUS}px;
    padding: 8px 12px; color: {TEXT};
}}
QPushButton:hover {{ background: {SURFACE_2}; border-color: {SURFACE_4}; }}
QPushButton:pressed {{ background: {SURFACE}; }}
QPushButton:disabled {{ color: {TEXT_FAINT}; background: {SURFACE}; border-color: {BORDER}; }}
QPushButton[accent="true"] {{
    background: {ACCENT}; border-color: {ACCENT}; color: {ON_ACCENT}; font-weight: 600;
}}
QPushButton[accent="true"]:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton[accent="true"]:pressed {{ background: {ACCENT_PRESSED}; }}
QPushButton[accent="true"]:disabled {{ background: {SURFACE}; border-color: {BORDER}; color: {TEXT_FAINT}; }}
QPushButton[danger="true"] {{ background: {DANGER}; border-color: {DANGER}; color: {ON_DANGER_TEXT}; }}
QPushButton[danger="true"]:hover {{ background: {CTA}; border-color: {CTA}; }}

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

/* sidebar navigation rows (SteadyTakes footer buttons, e.g. «О приложении») */
QPushButton[nav="true"] {{
    background: transparent; border: none; border-radius: {RADIUS}px;
    padding: 8px 12px; color: {TEXT_MUTED}; text-align: left;
}}
QPushButton[nav="true"]:hover {{ background: {SURFACE_2}; color: {TEXT}; }}
QPushButton[nav="true"]:checked {{ background: {SURFACE_2}; color: {TEXT}; font-weight: 600; }}
QPushButton[nav="true"]:disabled {{ color: {TEXT_FAINT}; background: transparent; }}
/* D38/D40 flow highlight: the next step in the sequence (source at open,
   destination right after a source was picked) glows accent until taken. */
QPushButton[nav="true"][flowActive="true"] {{
    color: {ACCENT}; font-weight: 600; background: {SURFACE_2};
}}
QLineEdit[flowActive="true"] {{ border-color: {ACCENT}; }}
QPushButton[nav="true"][flowActive="true"]:hover {{ color: {ACCENT_HOVER}; }}

/* ---------- checkboxes ---------- */
QCheckBox {{ background: transparent; color: {TEXT_MUTED}; spacing: 10px; }}
QCheckBox:hover {{ color: {TEXT}; }}
QCheckBox:disabled {{ color: {TEXT_FAINT}; }}
/* sidebar option checkboxes (SteadyTakes [exclude="true"]): a flat indicator
   matching the panel surface, in a 34 px row like the nav buttons */
QCheckBox[exclude="true"] {{
    color: {TEXT_MUTED}; spacing: 10px; background: none;
    padding: 8px 0px;
}}
QCheckBox[exclude="true"]::indicator {{
    width: 15px; height: 15px; border: 1px solid {BORDER_STRONG};
    border-radius: 3px; background: {SURFACE};
}}
QCheckBox[exclude="true"]::indicator:hover {{ border-color: {ACCENT}; }}
QCheckBox[exclude="true"]::indicator:checked {{
    background: {ACCENT}; border-color: {ACCENT};
}}
QCheckBox[exclude="true"]:disabled {{ color: {TEXT_FAINT}; }}
QCheckBox[exclude="true"]:disabled::indicator {{
    border-color: {BORDER}; background: {SURFACE};
}}
/* D31 (owner): sidebar/card checkboxes must never paint a filled strip over
   the panel — the widget itself stays transparent, only the indicator box
   carries a fill (verified by pixel sample: row = sidebar colour). */
QWidget#sidebarBody QCheckBox, QFrame#card QCheckBox {{
    background-color: transparent;
}}

/* ---------- radio buttons (D32: mutually exclusive copy-verify modes) --- */
QRadioButton {{
    background: transparent; color: {TEXT_MUTED}; spacing: 10px; padding: 8px 0px;
}}
QRadioButton:hover {{ color: {TEXT}; }}
QRadioButton:disabled {{ color: {TEXT_FAINT}; }}
QRadioButton::indicator {{
    width: 15px; height: 15px; border: 1px solid {BORDER_STRONG};
    border-radius: 8px; background: {SURFACE};
}}
QRadioButton::indicator:hover {{ border-color: {ACCENT}; }}
QRadioButton::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}
QRadioButton::indicator:disabled {{ border-color: {BORDER}; background: {SURFACE}; }}
/* same no-strip rule as the checkboxes, for the right sidebar (D32) */
QFrame#sidebarRight QRadioButton, QFrame#sidebarRight QCheckBox {{
    background-color: transparent;
}}

/* ---------- inputs ---------- */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: {RADIUS_CARD}px;
    padding: 6px 12px; selection-background-color: {ACCENT}; selection-color: {ON_LIGHT};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT_BRIGHT}; }}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {{ color: {TEXT_FAINT}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox::down-arrow {{
    width: 0; height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid {TEXT_MUTED};
}}
QComboBox::down-arrow:disabled {{ border-top-color: {TEXT_FAINT}; }}
QComboBox QAbstractItemView {{
    background: {SURFACE}; border: 1px solid {SURFACE_4}; border-radius: {RADIUS}px;
    padding: 4px; selection-background-color: {ACCENT}; selection-color: {ON_ACCENT};
}}

/* ---------- progress ---------- */
QProgressBar {{
    background: {SURFACE}; border: 1px solid {BORDER}; border-radius: {RADIUS_PILL}px;
    text-align: center; height: 12px; color: {TEXT_FAINT};
}}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: {RADIUS_PILL}px; }}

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

QToolTip {{
    background: {SURFACE}; color: {TEXT}; border: 1px solid {SURFACE_4};
    border-radius: {RADIUS}px; padding: 4px 8px;
}}

QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {SURFACE_4}; border-radius: 5px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {ACCENT_BRIGHT}; }}
QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {SURFACE_4}; border-radius: 5px; min-width: 24px; }}
QScrollBar::handle:horizontal:hover {{ background: {ACCENT_BRIGHT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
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
    current = app if app is not None else QApplication.instance()
    if not isinstance(current, QApplication):
        return
    app = current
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
