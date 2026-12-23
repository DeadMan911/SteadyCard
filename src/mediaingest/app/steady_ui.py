"""Building blocks of the Steady window: one main step, few words, soft light.

The same file is used by SteadyColor and SteadyCard; the look follows SteadyTakes
3.0.0 (source on the left, result in the middle, destination on the right).
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme

__all__ = ["Metric", "Sidebar", "StartPanel", "Stepper", "WindowSurface", "label", "nav_button", "set_accent"]

PENDING, ACTIVE, DONE, FAILED = "pending", "active", "done", "failed"
SIDEBAR_WIDTH = 248


def label(text: str, name: str, *, wrap: bool = False) -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    return widget


def set_accent(button: QPushButton, accent: bool, icon_name: str = "") -> None:
    """Exactly one button of the window is the light, main one."""
    button.setProperty("accent", accent)
    button.style().unpolish(button)
    button.style().polish(button)
    if icon_name:
        color = theme.ON_ACCENT if accent and button.isEnabled() else theme.TEXT_MUTED
        icons.set_icon(button, icon_name, color, 16)


def nav_button(text: str, icon_name: str, name: str = "") -> QPushButton:
    button = QPushButton(text)
    button.setObjectName(name)
    button.setProperty("nav", True)
    icons.set_icon(button, icon_name, theme.TEXT_MUTED, 16)
    return button


class WindowSurface(QWidget):
    """Window background with soft light from above."""

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802, ARG002 - Qt API
        painter = QPainter(self)
        theme.paint_window(painter, QRectF(self.rect()))
        painter.end()


class Sidebar(QFrame):
    def __init__(self, *, right: bool = False) -> None:
        super().__init__()
        self.setObjectName("sidebarRight" if right else "sidebar")
        self.setFixedWidth(SIDEBAR_WIDTH)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(14, 22, 14, 14)
        self.body.setSpacing(8)


class Stepper(QWidget):
    """Text steps; the state is a glyph plus a colour, never colour alone."""

    _GLYPH = {PENDING: "○", ACTIVE: "●", DONE: "✓", FAILED: "✕"}
    _COLOR = {PENDING: "TEXT_FAINT", ACTIVE: "TEXT", DONE: "SUCCESS", FAILED: "WARN"}

    def __init__(self, count: int = 3) -> None:
        super().__init__()
        self.setProperty("clear", True)
        self._titles = [""] * count
        self.states = [PENDING] * count
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self._labels: list[QLabel] = []
        for index in range(count):
            if index:
                line = QFrame()
                line.setFixedSize(16, 1)
                line.setStyleSheet(f"background: {theme.SURFACE_3}; border: none;")
                row.addWidget(line)
            item = QLabel()
            self._labels.append(item)
            row.addWidget(item)

    def set_titles(self, *titles: str) -> None:
        self._titles = list(titles)
        self.set_states(*self.states)

    def set_states(self, *states: str) -> None:
        self.states = list(states)
        for item, title, state in zip(self._labels, self._titles, states, strict=True):
            item.setText(f"{self._GLYPH[state]} {title}")
            weight = 600 if state in (ACTIVE, FAILED) else 400
            item.setStyleSheet(f"color: {getattr(theme, self._COLOR[state])}; font-weight: {weight};")
        self.setAccessibleName(", ".join(item.text() for item in self._labels))


class Metric(QWidget):
    """A big number with a short caption; ``color`` puts a round mark before it."""

    def __init__(self, color: str = "", *, soft: bool = True) -> None:
        super().__init__()
        self.setProperty("clear", True)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        self.value = label("0", "summaryValueSoft" if soft else "summaryValue")
        box.addWidget(self.value)
        row = QHBoxLayout()
        row.setSpacing(6)
        if color:
            mark = QLabel()
            mark.setPixmap(icons.dot(color).pixmap(8, 8))
            row.addWidget(mark)
        self.caption = label("", "meta")
        row.addWidget(self.caption)
        row.addStretch(1)
        box.addLayout(row)


class StartPanel(QWidget):
    """Empty window: what the app does and the only button to press."""

    def __init__(self, icon_name: str) -> None:
        super().__init__()
        self.setProperty("clear", True)
        outer = QVBoxLayout(self)
        outer.addStretch(2)
        card = QFrame()
        card.setObjectName("dropCard")
        card.setMaximumWidth(620)
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        box = QVBoxLayout(card)
        box.setContentsMargins(36, 40, 36, 40)
        box.setSpacing(10)
        picture = QLabel()
        picture.setPixmap(icons.icon(icon_name, theme.ACCENT, 38).pixmap(38, 38))
        picture.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box.addWidget(picture)
        self.title = label("", "dropTitle", wrap=True)
        self.text = label("", "railCaption", wrap=True)
        for item in (self.title, self.text):
            item.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.addWidget(item)
        box.addSpacing(12)
        self.button = QPushButton()
        self.button.setMinimumWidth(230)
        self.button.setMinimumHeight(42)
        box.addWidget(self.button, 0, Qt.AlignmentFlag.AlignCenter)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(card, 10)
        row.addStretch(1)
        outer.addLayout(row)
        self.note = label("", "meta", wrap=True)
        self.note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        outer.addSpacing(10)
        outer.addWidget(self.note)
        outer.addStretch(3)
