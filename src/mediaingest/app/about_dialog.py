"""«О приложении» — версия из бандла и ссылки (D25).

То же окно, что в SteadyTakes (``gimbal_stability.app.about_dialog``):
название из бандла, версия со сборкой, описание, ссылки на сайт /
Telegram / поддержку и строка кнопок. Версия читается из бандла
(``Contents/Info.plist`` → ``CFBundleShortVersionString`` /
``CFBundleVersion``), а не из хардкода; в dev-режиме — фолбэк на
``mediaingest.app.version.__version__``. Отличие от эталона: лицензии
нет (программа бесплатная), на её месте кнопка поддержки (D21).
"""

from __future__ import annotations

import plistlib
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .i18n import t
from .version import __build__, __version__, display_version

__all__ = ["AboutDialog", "app_display_name", "app_version", "bundle_info"]

_SITE = "https://steadytakes.com"
_TG = "https://t.me/steadytakes"
_MAIL = "SteadyTakes@yandex.com"
_DONATE = "https://steadytakes.payform.ru"


def bundle_info() -> tuple[str, str] | None:
    """Return ``(short_version, build)`` from the app bundle, or ``None``."""
    exe = Path(sys.executable).resolve()
    for parent in exe.parents:
        if parent.name != "Contents":
            continue
        plist = parent / "Info.plist"
        if not plist.exists():
            continue
        try:
            data = plistlib.loads(plist.read_bytes())
        except (OSError, plistlib.InvalidFileException):
            return None
        short = str(data.get("CFBundleShortVersionString") or "").strip()
        build = str(data.get("CFBundleVersion") or "").strip()
        if short:
            return short, build
    return None


def app_version() -> str:
    """Full display version, read from the bundle (falls back to the package
    version).  Includes the build number when one is stamped (D34):
    ``0.1.0-dev+b59`` — so the sidebar footer never shows the same string
    for two different builds."""
    info = bundle_info()
    if info is not None:
        short, build = info
        if build and build != short:
            return f"{short}+b{build}"
        return short
    return display_version()


def app_display_name() -> str:
    """User-visible app name from the bundle (``CFBundleDisplayName``);
    falls back to "SteadyCard" in dev."""
    exe = Path(sys.executable).resolve()
    for parent in exe.parents:
        if parent.name != "Contents":
            continue
        plist = parent / "Info.plist"
        if not plist.exists():
            continue
        try:
            data = plistlib.loads(plist.read_bytes())
        except (OSError, plistlib.InvalidFileException):
            return "SteadyCard"
        name = str(data.get("CFBundleDisplayName") or data.get("CFBundleName") or "").strip()
        return name or "SteadyCard"
    return "SteadyCard"


class AboutDialog(QDialog):
    """Modal «О приложении»: версия, сборка, ссылки (как в SteadyTakes)."""

    def __init__(self, parent=None) -> None:  # noqa: ANN001 - Qt parent
        super().__init__(parent)
        self.setWindowTitle(t("О приложении"))
        self.setMinimumWidth(420)
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(10)

        title = QLabel(app_display_name())
        title.setObjectName("title")
        layout.addWidget(title)

        info = bundle_info()
        short = info[0] if info else __version__
        build = info[1] if info else __build__
        suffix = f" ({t('сборка')} {build})" if build and build != short else ""
        vline = f"{t('Версия')} {short}{suffix}"
        ver = QLabel(vline)
        ver.setObjectName("meta")
        layout.addWidget(ver)

        desc = QLabel(t("Сортировка карт памяти в папки по метаданным файлов"))
        desc.setObjectName("meta")
        desc.setWordWrap(True)
        layout.addWidget(desc)

        layout.addSpacing(6)
        for label, url in (
            (t("Сайт: "), _SITE),
            (t("Telegram: "), _TG),
            (t("Поддержка: "), f"mailto:{_MAIL}"),
        ):
            link = QLabel(f'{label}<a href="{url}">{url.replace("mailto:", "")}</a>')
            link.setOpenExternalLinks(True)
            link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            layout.addWidget(link)

        layout.addSpacing(8)
        row = QHBoxLayout()
        donate_btn = QPushButton(t("Отблагодарить 💛"))
        donate_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(_DONATE)))
        row.addWidget(donate_btn)
        row.addStretch(1)
        close_btn = QPushButton(t("Закрыть"))
        close_btn.clicked.connect(self.accept)
        row.addWidget(close_btn)
        layout.addLayout(row)
