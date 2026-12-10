"""Donation prompt (owner decision D21).

Shown once per app run when the main window closes, until the operator
says «I already supported» (stored locally, honest honor system like
Cyberduck).  The text follows the app language (canonical RU + EN overlay,
same i18n rules as the rest of the UI).  The payment link is Prodamus
payform — the payer enters any amount themselves; the link carries no
secrets and lives in one constant.
"""

from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from .i18n import t

__all__ = ["DONATE_URL", "DonateDialog"]

DONATE_URL = "https://steadytakes.payform.ru"


class DonateDialog(QDialog):
    """Donation offer; «I already supported» calls the ``on_already`` callback
    (which stores the honor-system suppression flag)."""

    ALREADY = 2  # QDialog result code

    def __init__(self, on_already=None, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._on_already = on_already
        self.setObjectName("donateDialog")
        self.setWindowTitle(t("MediaIngest"))
        body = QVBoxLayout(self)
        body.setContentsMargins(20, 20, 20, 20)
        body.setSpacing(8)

        title = QLabel(t("Вам нравится MediaIngest?"), self)
        title.setObjectName("cardTitle")
        body.addWidget(title)
        text = QLabel(
            t(
                "Если он экономит вам время на каждой съёмке — вы можете поддержать разработку.\n"
                "Донаты помогают MediaIngest оставаться бесплатным и независимым."
            ),
            self,
        )
        text.setObjectName("meta")
        text.setWordWrap(True)
        body.addWidget(text)

        donate = QPushButton(t("Отблагодарить 💛"), self)
        donate.setProperty("accent", True)
        donate.clicked.connect(self._open_link)
        body.addWidget(donate)
        already = QPushButton(t("Я уже поддержал — больше не показывать"), self)
        already.clicked.connect(self._already)
        body.addWidget(already)
        close = QPushButton(t("Закрыть"), self)
        close.clicked.connect(self.reject)
        body.addWidget(close)

    def _already(self) -> None:
        if self._on_already is not None:
            self._on_already()
        self.done(self.ALREADY)

    def _open_link(self) -> None:
        QDesktopServices.openUrl(QUrl(DONATE_URL))
