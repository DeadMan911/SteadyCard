"""GUI entry point: ``mediaingest-gui`` (or ``python -m mediaingest.app``)."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from .i18n import set_language
from .settings import GuiSettings
from .theme import apply_theme
from .window import MainWindow

__all__ = ["main"]


def _app_icon() -> QIcon | None:
    """AppIcon.icns from package resources (dev) or the bundle (_MEIPASS)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    for candidate in (
        base / "resources" / "AppIcon.icns",
        base.parent / "resources" / "AppIcon.icns",
    ):
        if candidate.is_file():
            return QIcon(str(candidate))
    return None


def main(argv: Sequence[str] | None = None) -> int:
    app = QApplication(list(argv) if argv is not None else sys.argv)
    app.setApplicationName("MediaIngest")
    app.setOrganizationName("MediaIngest")
    icon = _app_icon()
    if icon is not None:
        app.setWindowIcon(icon)
    settings = GuiSettings.load()
    set_language(settings.language)
    apply_theme(app)
    window = MainWindow(settings)
    if icon is not None:
        window.setWindowIcon(icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
