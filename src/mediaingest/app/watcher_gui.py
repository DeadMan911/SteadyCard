"""GUI watcher layer (M3/D49): background poller + card dialogs.

Safety contract (ARCHITECTURE §5): the heuristic never copies silently.

D49 (owner, 2026-12-13): auto-detection is opt-in (sidebar checkbox, OFF by
default).  When it is on, the source picker is disabled and every newly
inserted card raises its own compact dialog — only the card name (choose it)
and «Отмена»; cards inserted together queue up one after another.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from ..copyplan import MEDIA_SUFFIXES
from ..watcher import classify_volume, read_volume_info  # noqa: F401  (re-export)
from .i18n import files_word, t

__all__ = ["CardDialog", "CardOfferDialog", "WatcherThread", "media_file_count"]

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
            if self._stop:
                return  # shutdown must not wait out the whole volume list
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


class CardOfferDialog(QDialog):
    """D49 compact offer: the card name (choose) and «Отмена» — nothing else.

    One dialog per detected card; cards that appear together are shown one
    after another from the main-window queue.  Non-modal, like the legacy
    CardDialog, so the operator can still reach the main window.
    """

    chosen = Signal()
    cancelled = Signal()

    def __init__(self, mount: str, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._mount = mount
        self.setObjectName("cardDialog")
        self.setModal(False)
        body = QVBoxLayout(self)
        body.setContentsMargins(16, 16, 16, 16)
        body.setSpacing(10)

        self._title = QLabel(self)
        self._title.setObjectName("cardTitle")
        body.addWidget(self._title)
        self._name_btn = QPushButton(self)
        self._name_btn.setProperty("accent", True)
        self._name_btn.setMinimumHeight(38)
        self._name_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._name_btn.clicked.connect(self.chosen.emit)
        body.addWidget(self._name_btn)
        self._cancel_btn = QPushButton(self)
        self._cancel_btn.clicked.connect(self.cancelled.emit)
        body.addWidget(self._cancel_btn)
        self.retranslate()

    def retranslate(self) -> None:
        self.setWindowTitle(t("SteadyCard — карта памяти"))
        self._title.setText(t("Обнаружена карта памяти"))
        self._name_btn.setText(Path(self._mount).name)
        self._cancel_btn.setText(t("Отмена"))

    @property
    def mount(self) -> str:
        return self._mount


class CardDialog(QDialog):
    """One card's offer: [Сканировать] [Копировать] [Пропустить] (+ never-list).

    A Paseo-styled card over the main window (not an OS window).  Copy is
    enabled only once a session root is chosen (D23: no master switch).
    """

    plan_requested = Signal()
    copy_requested = Signal()
    skip_requested = Signal()
    never_requested = Signal()

    def __init__(self, mount: str, verdict: str, reasons: list[str], parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._mount = mount
        self._reasons = reasons
        self._summary: tuple[int, int, bool] | None = None
        self.setObjectName("cardDialog")
        self.setWindowTitle(t("SteadyCard — карта"))
        # Non-modal: the operator may switch language / enable the copy
        # master / choose a root while the card offer stays on screen.
        self.setModal(False)
        body = QVBoxLayout(self)
        body.setContentsMargins(16, 16, 16, 16)
        body.setSpacing(8)

        self._title = QLabel(self)
        self._title.setObjectName("cardTitle")
        body.addWidget(self._title)
        self._info = QLabel(self)
        self._info.setObjectName("meta")
        self._info.setWordWrap(True)
        body.addWidget(self._info)
        self._why = QLabel(self)
        self._why.setObjectName("hint")
        self._why.setWordWrap(True)
        body.addWidget(self._why)
        self._hint = QLabel("", self)
        self._hint.setObjectName("meta")
        self._hint.setWordWrap(True)
        body.addWidget(self._hint)

        self._plan_btn = QPushButton(self)
        self._plan_btn.clicked.connect(self.plan_requested.emit)
        self._copy_btn = QPushButton(self)
        self._copy_btn.setProperty("accent", True)
        self._copy_btn.clicked.connect(self.copy_requested.emit)
        self._skip_btn = QPushButton(self)
        self._skip_btn.clicked.connect(self.skip_requested.emit)
        self._never_btn = QPushButton(self)
        self._never_btn.clicked.connect(self.never_requested.emit)
        body.addWidget(self._plan_btn)
        body.addWidget(self._copy_btn)
        body.addWidget(self._skip_btn)
        body.addWidget(self._never_btn)
        self.retranslate()

    def retranslate(self) -> None:
        """Re-apply the active language (called on the language switch)."""
        from .i18n import t_reason

        self.setWindowTitle(t("SteadyCard — карта"))
        self._title.setText(f"{t('Карта')} «{Path(self._mount).name}»")
        self._why.setText(t_reason("; ".join(self._reasons)))
        self._plan_btn.setText(t("Сканировать"))
        self._copy_btn.setText(t("Копировать"))
        self._skip_btn.setText(t("Пропустить"))
        self._never_btn.setText(t("Никогда не предлагать"))
        self._hint.setText("" if self._copy_btn.isEnabled() else t("Сначала выберите назначение"))
        if self._summary is not None:
            files, total, planned = self._summary
            self.set_summary(files, total, planned=planned)

    def set_summary(self, files: int, bytes_total: int, *, planned: bool = False) -> None:
        """Raw on-card counts (planned=False) vs plan numbers (planned=True) —
        the same label must never mean two different things (committee D23)."""
        from .i18n import format_size

        self._summary = (files, bytes_total, planned)
        prefix = f"{t('К плану')}:" if planned else f"{t('На карте')} «{Path(self._mount).name}»:"
        self._info.setText(f"{prefix} {files} {files_word(files)} · {format_size(bytes_total)}")

    def set_copy_enabled(self, enabled: bool) -> None:
        """Enabled only when a session root is chosen (D23: no master switch)."""
        self._copy_btn.setEnabled(enabled)
        self._hint.setText("" if enabled else t("Сначала выберите назначение"))

    @property
    def mount(self) -> str:
        return self._mount
