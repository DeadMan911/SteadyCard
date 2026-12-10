"""GUI watcher layer (M3): background poller + one-at-a-time card dialogs.

Safety contract (ARCHITECTURE §5): the heuristic never copies silently —
every offered card is a dialog with [План] [Копировать] [Пропустить];
multiple cards at once form a queue; empty-card and already-copied cards
are filtered before the dialog; the operator's «never» list wins.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from ..copyplan import MEDIA_SUFFIXES
from ..watcher import classify_volume, read_volume_info  # noqa: F401  (re-export)
from .i18n import files_word, t

__all__ = ["CardDialog", "WatcherThread", "media_file_count"]

_MEDIA_SUFFIXES = frozenset(MEDIA_SUFFIXES)


def media_file_count(mount: Path) -> int:
    """Fast count of media files on a volume (names only, no probing)."""
    count = 0
    try:
        for path in mount.rglob("*"):
            if path.is_file() and not path.name.startswith("._") and path.suffix.lower() in _MEDIA_SUFFIXES:
                count += 1
    except OSError:
        return 0
    return count


class WatcherThread(QThread):
    """Polls /Volumes and offers newly appeared card volumes."""

    volume_offered = Signal(str, str, list)  # mount path, verdict, reasons
    volume_removed = Signal(str)

    def __init__(self, mount_root: str = "/Volumes") -> None:
        super().__init__()
        self._mount_root = mount_root
        self._stop = False
        self._seen: set[str] = set()

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:
        from time import sleep

        # No initial-seen trick: volumes already mounted at launch are
        # offered too — the classifier filters out everything non-card
        # (system volumes, SSDs), and the operator decides per card.
        while not self._stop:
            self._poll_once()
            for _ in range(15):  # 15 × 100 ms — responsive to stop()
                if self._stop:
                    return
                sleep(0.1)

    def _poll_once(self) -> None:
        current = set(self._entries())
        for gone in sorted(self._seen - current):
            self.volume_removed.emit(gone)
        for fresh in sorted(current - self._seen):
            mount = Path(self._mount_root) / fresh
            verdict, reasons = self._classify(mount)
            if verdict == "ignore":
                continue
            if media_file_count(mount) == 0:
                continue  # empty card → silent (live Nano case)
            self.volume_offered.emit(str(mount), verdict, reasons)
        self._seen = current

    def _entries(self) -> list[str]:
        try:
            return [
                entry.name for entry in Path(self._mount_root).iterdir() if not entry.name.startswith(".")
            ]
        except OSError:
            return []

    def _classify(self, mount: Path) -> tuple[str, list[str]]:
        info = read_volume_info(mount)
        return classify_volume(info)


class CardDialog(QDialog):
    """One card's offer: [План] [Копировать] [Пропустить] (+ never-list).

    A Paseo-styled card over the main window (not an OS window).  The copy
    master switch stays in charge — without it «Копировать» is disabled and
    the hint explains why.
    """

    plan_requested = Signal()
    copy_requested = Signal()
    skip_requested = Signal()
    never_requested = Signal()

    def __init__(self, mount: str, verdict: str, reasons: list[str], parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._mount = mount
        self.setObjectName("cardDialog")
        self.setWindowTitle(t("MediaIngest — карта"))
        self.setModal(True)
        body = QVBoxLayout(self)
        body.setContentsMargins(16, 16, 16, 16)
        body.setSpacing(8)

        title = QLabel(f"{t('Карта')} «{Path(mount).name}»", self)
        title.setObjectName("cardTitle")
        body.addWidget(title)
        self._info = QLabel(t("Идёт подсчёт файлов…"), self)
        self._info.setObjectName("meta")
        self._info.setWordWrap(True)
        body.addWidget(self._info)
        why = QLabel("; ".join(reasons), self)
        why.setObjectName("hint")
        why.setWordWrap(True)
        body.addWidget(why)
        self._hint = QLabel("", self)
        self._hint.setObjectName("meta")
        self._hint.setWordWrap(True)
        body.addWidget(self._hint)

        plan_btn = QPushButton(t("План"), self)
        plan_btn.clicked.connect(self.plan_requested.emit)
        self._copy_btn = QPushButton(t("Копировать"), self)
        self._copy_btn.setProperty("accent", True)
        self._copy_btn.clicked.connect(self.copy_requested.emit)
        skip_btn = QPushButton(t("Пропустить"), self)
        skip_btn.clicked.connect(self.skip_requested.emit)
        never_btn = QPushButton(t("Никогда не предлагать"), self)
        never_btn.clicked.connect(self.never_requested.emit)
        body.addWidget(plan_btn)
        body.addWidget(self._copy_btn)
        body.addWidget(skip_btn)
        body.addWidget(never_btn)

    def set_summary(self, files: int, bytes_total: int) -> None:
        self._info.setText(f"{files} {files_word(files)} · {bytes_total} B")

    def set_copy_enabled(self, enabled: bool) -> None:
        self._copy_btn.setEnabled(enabled)
        self._hint.setText("" if enabled else t("Мастер «Копировать» выключен — включите его в опциях"))

    @property
    def mount(self) -> str:
        return self._mount
