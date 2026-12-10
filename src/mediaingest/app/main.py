"""GUI entry point: ``mediaingest-gui`` (or ``python -m mediaingest.app``)."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from PySide6.QtWidgets import QApplication

from .i18n import set_language
from .settings import GuiSettings
from .theme import apply_theme
from .window import MainWindow

__all__ = ["main"]


def main(argv: Sequence[str] | None = None) -> int:
    app = QApplication(list(argv) if argv is not None else sys.argv)
    app.setApplicationName("MediaIngest")
    app.setOrganizationName("MediaIngest")
    settings = GuiSettings.load()
    set_language(settings.language)
    apply_theme(app)
    window = MainWindow(settings)
    window.resize(1100, 680)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
