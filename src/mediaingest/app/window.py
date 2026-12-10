"""Main window skeleton (M2 grows the full one-page Paseo-style layout).

M0 proves only that the themed window opens offscreen and follows the
persisted language (``system`` by default).  The real layout — session
root picker, plan table, copy controls, card-watch dialogs — lands in
M2/M3 per ``docs/PLAN.md``.
"""

from __future__ import annotations

from PySide6.QtWidgets import QMainWindow, QWidget

from .i18n import set_language, t
from .settings import GuiSettings

__all__ = ["MainWindow"]


class MainWindow(QMainWindow):
    def __init__(self, settings: GuiSettings | None = None) -> None:
        super().__init__()
        self._settings = settings or GuiSettings()
        set_language(self._settings.language)
        self.setObjectName("mainWindow")
        self.setWindowTitle(t("MediaIngest — сортировка карт памяти"))
        central = QWidget(self)
        central.setObjectName("centralWidget")
        self.setCentralWidget(central)
