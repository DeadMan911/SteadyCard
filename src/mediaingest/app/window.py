"""SteadyCard main window (M2): one page in the Paseo visual language.

Layout (D25/D26/D30–D33, three panels like SteadyTakes): left flat sidebar
(«ИСТОЧНИК» block on top, proxy options, audio date filter, «Настройки»
toggle; pinned footer with brand + «О приложении» + version); middle
window — «Сканировать»/«Копировать» with the always-visible progress bar
on top, then the plan table (файл · устройство · папка · действие/причина;
camera families live on the «Настройки» page); right flat sidebar
(«НАЗНАЧЕНИЕ» block on top, «Сверка копий» radios, «Отчёт», language at
the bottom above the status text).  Probing and copying run
in a background :class:`WorkerThread`; copying can be cancelled between
files.  The session root locks after the first choice — a new choice needs
an app restart (safety contract, ARCHITECTURE §1.4).
"""

from __future__ import annotations

import threading
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import cast

from PySide6.QtCore import QEvent, QModelIndex, QPersistentModelIndex, QRect, Qt, QThread, QUrl, Signal
from PySide6.QtGui import QBrush, QCloseEvent, QColor, QDesktopServices, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QStackedWidget,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..copyplan import (
    LEGACY_REPORT_NAME,
    MEDIA_SUFFIXES,
    REPORT_NAME,
    CopyPlan,
    CopySummary,
    PlanEntry,
    build_plan,
    check_free_space,
    execute_copy,
    migrate_legacy_service_files,
)
from ..families import FAMILIES, FamilyStatus
from ..headers import default_families
from ..watcher import eject_volume
from . import i18n
from .about_dialog import app_display_name, app_version
from .donate import DonateDialog
from .settings import GuiSettings, make_settings
from .theme import ACCENT, SUCCESS, TEXT_FAINT
from .watcher_gui import CardDialog, CardOfferDialog, WatcherThread

# Strong references to parentless dialogs so they are not garbage-collected
# while visible (the main window may already be closed).
_DONATE_HOLDER: list[DonateDialog] = []

__all__ = ["MainWindow", "WorkerThread", "default_root_name"]

TABLE_HEADERS: tuple[str, ...] = ("Файл", "Устройство", "Дата", "Папка", "Статус")  # D38 + D46 date (owner)

# Canonical strings translated via i18n.t(); the completeness test (test_i18n)
# checks every one of them has an EN overlay entry.
UI_STRINGS: tuple[str, ...] = (
    "НАЗНАЧЕНИЕ",
    "ИСТОЧНИК",
    "Авто-определение карты памяти",
    "Извлечь карту",
    "Ожидание карты памяти…",
    "Авто-определение карты памяти выключено",
    "SteadyCard — карта памяти",
    "Обнаружена карта памяти",
    "Карта «{name}» извлечена",
    "Не удалось извлечь карту «{name}»: {detail}",
    "Каких вендоров искать в метаданных файлов; выключенное семейство даёт честный unknown",
    "Производители камер",
    "Настройки",
    "Показать/скрыть настройки камер",
    "Никогда не предлагать",
    "SteadyCard — карта",
    "Идёт подсчёт файлов…",
    " (нужен образец)",
    "Детектор ждёт живой образец камеры — до него честный unknown",
    "Фильтр даты аудио",
    "Оставить в плане только аудио за эту дату записи (из BWF); "
    "видео копируется целиком; пусто = без фильтра",
    "SteadyCard — сортировка карт памяти",
    "Назначение не выбрано",
    "Создать…",
    "Выбрать…",
    "Назначение заблокировано до перезапуска",
    "Прокси (камеры)",
    "Переносить Proxy",
    "Проверять sha256 копий",
    "Сверка копий",
    "Проверять только размер",
    "Формат DaVinci Resolve Studio",
    "Прокси остаются на карте",
    "Прокси: <папка оригинала>/Proxy/<имя оригинала> (расширение прокси)",
    "Прокси: соседняя папка «<папка> SUB», имена без изменений",
    "Язык интерфейса",
    "Сканировать",
    "Копировать",
    "Отчёт",
    "Отмена",
    "Пропустить",
    "Готово к копированию",
    "Пауза",
    "Продолжить",
    "О приложении",
    "О приложении: версия и ссылки",
    "Версия",
    "сборка",
    "Сортировка карт памяти в папки по метаданным файлов",
    "Сайт: ",
    "Telegram: ",
    "Поддержка: ",
    "План для карты",
    "План не построен",
    "К плану",
    "На карте",
    "Вам нравится SteadyCard?",
    "Отблагодарить 💛",
    "Я уже поддержал — больше не показывать",
    "Закрыть",
    "Готово",
    "Сканирование…",
    "Копирование…",
    "Копирование остановлено",
    "Сначала выберите назначение",
    "Сначала выберите карту",
    "Не хватает места: нужно {needed} ГБ, свободно {free} ГБ",
    "Уже скопировано",
    "уже скопировано",
    "пропущено по дате",
    "копировать нечего",
    "Копировать нечего",
    "Имя новой папки назначения:",
    "Создать назначение",
    "Не удалось создать папку назначения",
    "Отчёт не найден — сначала скопируйте файлы",
    "Выбор назначения заблокирован до перезапуска приложения",
    "Папка(и)",
    "Файлы не найдены",
    "Ошибок копирования",
    "Отчёт: проверка размеров",
    "Как в системе",
)


def default_root_name() -> str:
    """Owner decision (2026-12-10): new shoot root defaults to ``YYYY.MM.DD``."""
    return date.today().strftime("%Y.%m.%d")


def _gb(nbytes: int) -> str:
    """Bytes as decimal GB with one digit — for the space warning (D43)."""
    return f"{nbytes / 1_000_000_000:.1f}"


def _space_message(needed: int, free: int) -> str:
    """Localised «not enough space» warning with human sizes (D43, owner)."""
    return i18n.t("Не хватает места: нужно {needed} ГБ, свободно {free} ГБ").format(
        needed=_gb(needed), free=_gb(free)
    )


class _RowProgressDelegate(QStyledItemDelegate):
    """Per-file fill in the plan table (D33, owner): the row of the file
    currently copying fills left-to-right like a progress bar, so the plan
    stays visible and fills file by file instead of vanishing."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._fractions: dict[int, float] = {}

    def set_fraction(self, row: int, fraction: float) -> None:
        self._fractions[row] = max(0.0, min(1.0, fraction))

    def fraction(self, row: int) -> float:
        return self._fractions.get(row, 0.0)

    def clear(self) -> None:
        self._fractions.clear()

    @staticmethod
    def _fill_segment(view: QTableWidget, rect: QRect, fraction: float) -> QRect:
        """Cell part inside the row-wide filled span (D36).

        The span is measured in CONTENT coordinates (sum of column widths
        from the row's left edge), then shifted by the horizontal scroll
        offset into viewport coordinates.  Measuring from the viewport
        width instead (the old code) broke whenever the content was wider
        than the viewport or the window was resized — the fill only looked
        right after a resize repaint.
        """
        hbar = view.horizontalScrollBar()
        scroll_x = hbar.value() if hbar is not None else 0
        total_width = sum(view.columnWidth(col) for col in range(view.columnCount()))
        if total_width <= 0:
            return QRect()
        filled_end_view = int(total_width * fraction) - scroll_x
        band = QRect(-scroll_x, rect.y(), filled_end_view + scroll_x, rect.height())
        return rect.intersected(band)

    def paint(
        self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> None:
        fraction = self._fractions.get(index.row(), 0.0)
        if fraction > 0:
            # Continuous across the row: fill the part of THIS cell that
            # lies within the row-wide filled span (one alpha coat per cell,
            # so cell backgrounds still show through evenly).
            fill = QColor(ACCENT)
            fill.setAlpha(110)
            rect = option.rect
            view = self.parent()
            segment = rect
            if isinstance(view, QTableWidget):
                segment = self._fill_segment(view, rect, fraction)
            else:
                segment = rect.adjusted(0, 0, -int(rect.width() * (1.0 - fraction)), 0)
            if not segment.isEmpty():
                painter.save()
                painter.fillRect(segment, fill)
                painter.restore()
        super().paint(painter, option, index)


def _application() -> QApplication | None:
    """The running QApplication with widget-level typing (D33)."""
    instance = QApplication.instance()
    return cast("QApplication", instance) if instance is not None else None


class WorkerThread(QThread):
    """Background probe/copy; the GUI thread never blocks on disk work."""

    progressed = Signal(object, object, str)  # done, total, current file name
    # D33: Python ints (object) — Qt int is 32-bit and byte totals overflow
    # it (>2 GiB went negative, bar stuck busy). Payload: cumulative done,
    # grand total, current file name, bytes done in current file, its size,
    # its index in the copy todo list.
    progressed_bytes = Signal(object, object, str, object, object, object)
    plan_built = Signal(object)  # CopyPlan, as soon as it exists (D33)
    stage = Signal(str)
    done_ok = Signal(object)  # CopyPlan (scan) | CopySummary (copy)
    done_fail = Signal(str)

    def __init__(
        self,
        card: Path,
        root: Path | None,
        families: frozenset[str],
        date_filter: str | None,
        proxy_mode: str = "off",
        verify: bool = False,
        run_copy: bool = False,
    ) -> None:
        super().__init__()
        self._card = card
        self._root = root
        self._families = families
        self._date_filter = date_filter
        self._proxy_mode = proxy_mode
        self._verify = verify
        # D36: scan and copy are explicit modes — a scan WITH a destination
        # must report already-copied honestly without ever copying (the old
        # root=None-means-scan convention made scans destination-blind).
        self._run_copy = run_copy
        self._stop = False
        self._resume_event = threading.Event()  # D38: pause gate (set = running)
        self._resume_event.set()

    def cancel(self) -> None:
        self._stop = True
        self._resume_event.set()  # wake a paused copy so it can stop now

    def pause(self) -> None:
        """D38: hold the copy before the next chunk (GUI «Пауза» button)."""
        self._resume_event.clear()

    def resume(self) -> None:
        self._resume_event.set()

    def run(self) -> None:
        try:
            self.stage.emit(i18n.t("Сканирование…"))
            # D42 (owner): probing progress drives the bar during scan and
            # during the destination re-plan too (not only while copying).
            plan = build_plan(
                self._card,
                self._root,
                enabled_families=self._families,
                date_filter=self._date_filter,
                proxy_mode=self._proxy_mode,
                probe_progress=lambda done, total, name: self.progressed.emit(done, total, name),
            )
            self.plan_built.emit(plan)  # D33: table fills before confirm/copy
            if not self._run_copy or self._root is None:
                self.done_ok.emit(plan)
                return
            todo = plan.copy_entries()
            total = len(todo)
            if total == 0:
                # D36 (owner): everything is already in the destination (or
                # skipped) — no confirmation dialog for a no-op copy; the
                # GUI reports the plan status instead.
                # D37: still tidy our own service files (legacy visible
                # names → dotfiles) — this path never reaches execute_copy.
                migrate_legacy_service_files(self._root)
                self.done_ok.emit(plan)
                return
            # D43 (owner): explicit space preflight BEFORE the copying stage —
            # after D42 the probing bar reaches 100% first, so a late refusal
            # looked like a finished copy that silently wrote nothing.  The
            # GUI also blocks the button (see _space_shortage); this covers
            # space shrinking between the plan and the press.
            needed = sum(e.size for e in todo)
            fits, free = check_free_space(self._root, needed)
            if not fits:
                self.done_fail.emit(_space_message(needed, free))
                return
            # D38 (owner): pressing «Копировать» IS the go-ahead — copying
            # starts immediately (no extra confirmation dialog; the old
            # D23/D25 confirm gate is retired).  The button turns into
            # «Пауза» while running, «Отмена» stays beside it.
            self.stage.emit(i18n.t("Копирование…"))

            meta: dict[int, tuple[int, int, int]] = {}
            before = 0
            for idx, todo_entry in enumerate(todo):
                meta[id(todo_entry)] = (idx, before, todo_entry.size)
                before += todo_entry.size

            def progress(entry: PlanEntry) -> None:
                # D35: done-count via the id map built above (was todo.index
                # — O(n²) and equality-based, fragile with duplicate entries).
                idx = meta.get(id(entry), (0, 0, 0))[0]
                self.progressed.emit(idx + 1, total, entry.source.name)

            def progress_bytes(done: int, grand: int, entry: PlanEntry) -> None:
                idx, entry_before, entry_size = meta.get(id(entry), (0, 0, entry.size))
                self.progressed_bytes.emit(
                    done, grand, entry.source.name, max(done - entry_before, 0), entry_size, idx
                )

            summary = execute_copy(
                plan,
                verify=self._verify,
                progress=progress,
                progress_bytes=progress_bytes,
                should_stop=lambda: self._stop,
                should_pause=lambda: not self._resume_event.is_set(),
            )
            # D39 (gate M3): a cancelled summary still goes to done_ok so the
            # GUI can mark the files copied before the stop as already-copied
            # (the old done_fail dropped that, leaving stale «ready» rows).
            self.done_ok.emit(summary)
        except Exception as exc:  # surface any background failure in the UI
            self.done_fail.emit(str(exc))


def _block_header(text: str, parent: QWidget) -> QLabel:
    """Sidebar block title (SteadyTakes: «ИСТОЧНИК» / «НАЗНАЧЕНИЕ», D30)."""
    label = QLabel(text, parent)
    label.setObjectName("cardTitle")
    label.setContentsMargins(0, 0, 0, 0)
    return label


def _section_header(text: str, parent: QWidget) -> QLabel:
    """Settings-page section label (SteadyTakes ``_section_header``, D31)."""
    label = QLabel(text, parent)
    label.setObjectName("sectionHeader")
    label.setContentsMargins(0, 8, 0, 0)
    return label


def _row(*widgets: QWidget, stretch_last: bool = True) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(8)
    for widget in widgets:
        layout.addWidget(widget, 1 if stretch_last else 0)
    return layout


class MainWindow(QMainWindow):
    def __init__(
        self,
        settings: GuiSettings | None = None,
        *,
        store=None,  # noqa: ANN001 - QSettings store injected by tests
        root_dir: str | None = None,  # test hook: preselected session root
    ) -> None:
        super().__init__()
        self._settings = settings or GuiSettings()
        self._store = store
        self._root: Path | None = None
        self._root_locked = False
        self._plan: CopyPlan | None = None
        self._worker: WorkerThread | None = None
        self._worker_was_copy = False  # D36: distinguishes copy-noop status
        self._busy = False  # D38: flow-state source of truth (see _update_flow_state)
        self._paused = False  # D38: copy held via the «Пауза» button
        self._watcher: WatcherThread | None = None
        self._retiring_watchers: list[WatcherThread] = []  # stopped, still finishing
        self._dialog: CardDialog | CardOfferDialog | None = None
        self._summary_dialog: CardDialog | None = None  # awaiting plan numbers (D23 race fix)
        self._queue: list[tuple[str, str, list[str]]] = []
        self._donate_asked = False
        self._donate_dialog: DonateDialog | None = None
        self._todo_rows: list[int] = []  # D33: todo index -> plan table row
        self._copy_row = -1  # D33: table row currently filling
        self._byte_progress_seen = False
        self._copy_phase = False  # D42: True once this run's plan is being copied
        # D33: intercept Cmd+Q / Quit so the donation offer can appear before
        # the app actually exits (a plain closeEvent never fires there).
        app_instance = QApplication.instance()
        if app_instance is not None:
            app_instance.installEventFilter(self)
        i18n.set_language(self._settings.language)
        self.setObjectName("mainWindow")
        self._build_ui()
        if root_dir:
            self._choose_root(Path(root_dir), lock=True)
        self._retranslate()
        self.resize(1100, self._fit_height())
        # D49 (owner, 2026-12-13): detection is OFF by default; only the
        # sidebar checkbox (persisted) starts the watcher.  The legacy
        # card-dialog machinery stays for the manual/scripted path.
        if self._settings.card_autodetect:
            self._start_watcher()
            self._status.setText(i18n.t("Ожидание карты памяти…"))

    def _fit_height(self) -> int:
        """Startup height fits the whole options card (owner request 2026-12-10)."""
        hint = self._sidebar_body.sizeHint().height()
        return max(680, min(hint + 60, 1100))

    # ---- construction ------------------------------------------------------

    def _build_ui(self) -> None:
        central = QWidget(self)
        central.setObjectName("centralWidget")
        # D30: flush SteadyTakes sidebars (no window margins around them).
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.setCentralWidget(central)
        layout.addWidget(self._build_sidebar(central), 0)
        # D25/D26 (owner layout, three panels):
        #   left   — SteadyTakes-style sidebar, «ИСТОЧНИК» block on top;
        #   middle — Scan/Copy + always-visible progress bar on top, then
        #            the plan caption and the plan table;
        #   right  — «НАЗНАЧЕНИЕ» block on top, then «Отчёт»,
        #            status at the bottom.
        middle = QWidget(central)
        middle_layout = QVBoxLayout(middle)
        middle_layout.setContentsMargins(12, 12, 12, 12)
        middle_layout.setSpacing(10)  # D31: air between actions, caption, table
        middle_layout.addWidget(self._build_actions_block(middle))
        self._plan_caption = QLabel(i18n.t("План не построен"), middle)
        self._plan_caption.setObjectName("meta")
        middle_layout.addWidget(self._plan_caption)
        middle_layout.addWidget(self._build_table(), 1)
        # D31 (owner, SteadyTakes pattern): the centre column is a stack —
        # page 0 is the plan table, page 1 the «Настройки» page holding the
        # camera-family checkboxes (no longer always visible in the sidebar).
        self._main_stack = QStackedWidget(central)
        self._main_stack.addWidget(middle)
        self._main_stack.addWidget(self._build_settings_page(central))
        layout.addWidget(self._main_stack, 1)
        layout.addWidget(self._build_right_panel(central), 0)

    def _build_root_block(self, parent: QWidget) -> QWidget:
        """Destination (session root) block, top of the right panel (D26 —
        restored as its own panel; «Отчёт» sits right below it)."""
        block = QWidget(parent)
        block.setObjectName("sidebarBody")  # D31: unpainted container (SteadyTakes)
        block.setStyleSheet("background: none;")
        body = QVBoxLayout(block)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(6)
        self._root_caption = _block_header(i18n.t("НАЗНАЧЕНИЕ"), block)
        body.addWidget(self._root_caption)
        self._root_label = QLabel(i18n.t("Назначение не выбрано"), block)
        self._root_label.setObjectName("meta")  # D31: no outlined pill (SteadyTakes)
        self._root_label.setWordWrap(True)
        body.addWidget(self._root_label)
        self._root_locked_label = QLabel(i18n.t("Назначение заблокировано до перезапуска"), block)
        self._root_locked_label.setObjectName("meta")
        self._root_locked_label.setWordWrap(True)  # D35: RU hint clipped in the narrow panel
        self._root_locked_label.setVisible(False)
        body.addWidget(self._root_locked_label)

        self._create_root_btn = QPushButton(i18n.t("Создать…"), block)
        self._choose_root_btn = QPushButton(i18n.t("Выбрать…"), block)
        # D31: flat nav rows like SteadyTakes export buttons — no box/border.
        self._create_root_btn.setProperty("nav", True)
        self._choose_root_btn.setProperty("nav", True)
        self._create_root_btn.clicked.connect(self._on_create_root)
        self._choose_root_btn.clicked.connect(self._on_choose_root)
        # D31: stacked full-width nav rows, like SteadyTakes export buttons.
        body.addWidget(self._create_root_btn)
        body.addWidget(self._choose_root_btn)
        return block

    def _build_sidebar(self, parent: QWidget) -> QFrame:
        """Left sidebar exactly as in SteadyTakes (D30): a flat dark panel
        (``#sidebar``, fixed 246 px) — scrollable body on top and a pinned
        footer below (brand, divider, «О приложении» + version).  There is
        no options card and no «Опции» heading in SteadyTakes."""
        sidebar = QFrame(parent)
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(246)
        root = QVBoxLayout(sidebar)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea(sidebar)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        scroll.viewport().setObjectName("sidebarViewport")
        scroll.viewport().setAutoFillBackground(False)
        card = QWidget()
        card.setObjectName("sidebarBody")
        self._sidebar_body = card
        body = QVBoxLayout(card)
        body.setContentsMargins(12, 24, 12, 8)  # D32: more air above «ИСТОЧНИК»
        body.setSpacing(6)

        # D25/D27 (owner layout): «ИСТОЧНИК» first, at the top of the left
        # panel — the card path gets the full panel width (D27).
        self._card_caption = _block_header(i18n.t("ИСТОЧНИК"), card)
        body.addWidget(self._card_caption)
        self._card_edit = QLineEdit(card)
        self._card_edit.setPlaceholderText("/Volumes/…")
        self._card_edit.editingFinished.connect(self._maybe_refresh_plan)  # D38: typed path auto-plans
        self._card_pick = QPushButton(i18n.t("Выбрать…"), card)
        self._card_pick.setProperty("nav", True)  # D31: flat row, no box (SteadyTakes)
        self._card_pick.setCursor(Qt.CursorShape.PointingHandCursor)
        self._card_pick.clicked.connect(self._on_pick_card)
        body.addWidget(self._card_edit)
        body.addWidget(self._card_pick)
        # D49 (owner, 2026-12-13): opt-in automatic card detection.  ON =
        # the source picker is disabled and every inserted card raises its
        # own compact dialog (card name / Отмена), one per card in a queue.
        self._auto_detect = QCheckBox(i18n.t("Авто-определение карты памяти"), card)
        self._auto_detect.setProperty("exclude", True)
        self._auto_detect.setChecked(self._settings.card_autodetect)
        self._auto_detect.toggled.connect(self._on_auto_detect_toggled)
        body.addWidget(self._auto_detect)

        body.addSpacing(10)  # D31: air between sidebar blocks (SteadyTakes rhythm)
        self._proxy_caption = QLabel(i18n.t("Прокси (камеры)"), card)
        self._proxy_caption.setObjectName("cardTitle")
        body.addWidget(self._proxy_caption)
        # D31: checkboxes live in their own indented, unpainted box exactly
        # like SteadyTakes' exclude box — no filled strip behind a row.
        proxy_box = QWidget(card)
        proxy_box.setObjectName("sidebarBody")
        proxy_box.setStyleSheet("background: none;")
        proxy_lay = QVBoxLayout(proxy_box)
        proxy_lay.setContentsMargins(0, 2, 0, 2)
        proxy_lay.setSpacing(2)
        self._copy_proxy = QCheckBox(i18n.t("Переносить Proxy"), proxy_box)
        self._copy_proxy.setProperty("exclude", True)  # SteadyTakes option row (D29)
        self._copy_proxy.setChecked(self._settings.copy_proxy)
        self._copy_proxy.toggled.connect(self._on_copy_proxy_toggled)
        proxy_lay.addWidget(self._copy_proxy)
        self._proxy_resolve = QCheckBox(i18n.t("Формат DaVinci Resolve Studio"), proxy_box)
        self._proxy_resolve.setProperty("exclude", True)
        self._proxy_resolve.setChecked(self._settings.proxy_resolve)
        self._proxy_resolve.setEnabled(self._settings.copy_proxy)
        self._proxy_resolve.toggled.connect(self._on_proxy_resolve_toggled)
        proxy_lay.addWidget(self._proxy_resolve)
        # D32: copy verification moved to the right panel («Сверка копий»).
        body.addWidget(proxy_box)

        # D31: camera-family checkboxes moved to the «Настройки» page
        # (SteadyTakes pattern) — they no longer crowd the sidebar.

        body.addSpacing(10)
        self._date_caption = QLabel(i18n.t("Фильтр даты аудио"), card)
        self._date_caption.setObjectName("cardTitle")
        self._date_caption.setToolTip(
            i18n.t(
                "Оставить в плане только аудио за эту дату записи (из BWF); "
                "видео копируется целиком; пусто = без фильтра"
            )
        )
        body.addWidget(self._date_caption)
        self._date_edit = QLineEdit(card)
        self._date_edit.setPlaceholderText("YYYY-MM-DD")
        self._date_edit.editingFinished.connect(self._maybe_refresh_plan)  # D38: filter edit re-plans
        body.addWidget(self._date_edit)

        # D32: «Язык интерфейса» moved to the bottom of the right panel.

        # D31: SteadyTakes settings toggle — a flat checkable nav row that
        # swaps the centre stack to the «Настройки» page (camera families).
        body.addSpacing(10)
        self._settings_toggle = QPushButton(i18n.t("Настройки"), card)
        self._settings_toggle.setCheckable(True)
        self._settings_toggle.setChecked(False)
        self._settings_toggle.setProperty("nav", True)
        self._settings_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self._settings_toggle.setToolTip(i18n.t("Показать/скрыть настройки камер"))
        self._settings_toggle.clicked.connect(self._on_toggle_settings)
        body.addWidget(self._settings_toggle)

        body.addStretch(1)
        scroll.setWidget(card)
        root.addWidget(scroll, 1)

        # Pinned sidebar footer (SteadyTakes): brand, divider, then the
        # «О приложении» nav row with the version on the right (D30).
        footer = QWidget(sidebar)
        footer.setObjectName("sidebarFooter")
        footer_layout = QVBoxLayout(footer)
        footer_layout.setContentsMargins(12, 6, 12, 8)
        footer_layout.setSpacing(4)
        brand = QLabel(app_display_name(), footer)
        brand.setObjectName("title")
        footer_layout.addWidget(brand)
        divider = QFrame(footer)
        divider.setObjectName("divider")
        divider.setFixedHeight(1)
        footer_layout.addWidget(divider)
        self._about_btn = QPushButton(i18n.t("О приложении"), footer)
        self._about_btn.setProperty("nav", True)
        self._about_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._about_btn.setToolTip(i18n.t("О приложении: версия и ссылки"))
        self._about_btn.clicked.connect(self._open_about_dialog)
        version_label = QLabel(app_version(), footer)
        version_label.setObjectName("navValue")
        about_row = QHBoxLayout()
        about_row.setContentsMargins(0, 0, 0, 0)
        about_row.setSpacing(6)
        about_row.addWidget(self._about_btn, 1)
        about_row.addWidget(version_label)
        footer_layout.addLayout(about_row)
        root.addWidget(footer)
        return sidebar

    def _build_settings_page(self, parent: QWidget) -> QWidget:
        """«Настройки» page (D31), mirroring SteadyTakes: a scrollable form
        (24 px margins, 16 px rhythm, section header + card) swapped into
        the centre stack by the sidebar toggle.  Holds the camera-family
        checkboxes that used to crowd the sidebar."""
        page = QWidget(parent)
        self._settings_page = page
        page_lay = QVBoxLayout(page)
        page_lay.setContentsMargins(0, 0, 0, 0)
        page_lay.setSpacing(0)
        scroll = QScrollArea(page)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(16)

        self._families_caption = _section_header(i18n.t("Производители камер"), content)
        self._families_caption.setToolTip(
            i18n.t("Каких вендоров искать в метаданных файлов; выключенное семейство даёт честный unknown")
        )
        lay.addWidget(self._families_caption)

        card = QFrame(content)
        card.setObjectName("card")
        card.setMaximumWidth(760)
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(12, 10, 12, 10)
        card_lay.setSpacing(8)
        self._families_hint = QLabel(
            i18n.t("Каких вендоров искать в метаданных файлов; выключенное семейство даёт честный unknown"),
            card,
        )
        self._families_hint.setObjectName("meta")
        self._families_hint.setWordWrap(True)
        card_lay.addWidget(self._families_hint)
        self._family_checks: dict[str, QCheckBox] = {}
        for info in FAMILIES.values():
            check = QCheckBox(i18n.t(info.label), card)
            check.setProperty("exclude", True)
            check.setChecked(info.status is FamilyStatus.READY and info.default_enabled)
            check.setProperty("detectorReady", info.status is FamilyStatus.READY)  # D38 flow enablement
            check.toggled.connect(lambda _checked=False: self._maybe_refresh_plan())
            if info.status is not FamilyStatus.READY:
                check.setEnabled(False)
                check.setText(f"{i18n.t(info.label)}{i18n.t(' (нужен образец)')}")
                check.setToolTip(i18n.t("Детектор ждёт живой образец камеры — до него честный unknown"))
            self._family_checks[info.family_id] = check
            card_lay.addWidget(check)
        lay.addWidget(card)
        lay.addStretch(1)

        scroll.setWidget(content)
        page_lay.addWidget(scroll)
        return page

    def _on_toggle_settings(self) -> None:
        """SteadyTakes pattern (D31): swap the centre stack page."""
        show = self._settings_toggle.isChecked()
        self._main_stack.setCurrentIndex(1 if show else 0)

    def _build_table(self) -> QTableWidget:
        self._table = QTableWidget(0, len(TABLE_HEADERS), self)
        self._table.setObjectName("planTable")
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.setHorizontalHeaderLabels([i18n.t(h) for h in TABLE_HEADERS])
        self._row_delegate = _RowProgressDelegate(self._table)
        self._table.setItemDelegate(self._row_delegate)  # D33: per-file fill
        return self._table

    def _build_actions_block(self, parent: QWidget) -> QWidget:
        """Copy/Pause + Cancel at the top of the middle window, progress bar
        under them (D38 owner flow — no manual «Сканировать» button: picking
        a source (or changing options) re-plans automatically; ``_on_scan``
        remains the internal/carded-dialog re-plan entry).  The same primary
        button reads «Копировать» → «Пауза» → «Продолжить» by state."""
        block = QWidget(parent)
        body = QVBoxLayout(block)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(6)
        self._copy_btn = QPushButton(i18n.t("Копировать"), block)
        self._copy_btn.setMinimumHeight(38)
        self._copy_btn.setProperty("accent", True)
        self._copy_btn.clicked.connect(self._on_copy_action)
        self._cancel_btn = QPushButton(i18n.t("Отмена"), block)
        self._cancel_btn.setMinimumHeight(38)
        self._cancel_btn.setVisible(False)
        self._cancel_btn.clicked.connect(self._on_cancel)
        body.addLayout(_row(self._copy_btn, self._cancel_btn, stretch_last=False))
        self._progress = QProgressBar(block)
        self._progress.setMinimumHeight(16)  # SteadyTakes progress height (D29)
        self._progress.setEnabled(False)  # visible but inactive when idle (D25)
        body.addWidget(self._progress)
        return block

    def _build_right_panel(self, parent: QWidget) -> QFrame:
        """Right panel (D26 restored, D30 restyled as SteadyTakes
        ``#sidebarRight``): «НАЗНАЧЕНИЕ» block on top, then «Сверка копий»
        (D32: two mutually exclusive radios — sha256 or size only), the
        «Отчёт» flat nav row, and «Язык интерфейса» pinned at the bottom
        above the status text (D32)."""
        column = QFrame(parent)
        column.setObjectName("sidebarRight")
        self._right_panel = column
        column.setFixedWidth(246)
        body = QVBoxLayout(column)
        body.setContentsMargins(12, 24, 12, 8)  # D32: more air above «НАЗНАЧЕНИЕ»
        body.setSpacing(6)
        body.addWidget(self._build_root_block(column))

        body.addSpacing(10)
        self._verify_caption = QLabel(i18n.t("Сверка копий"), column)
        self._verify_caption.setObjectName("cardTitle")
        body.addWidget(self._verify_caption)
        verify_box = QWidget(column)
        verify_box.setObjectName("sidebarBody")
        verify_box.setStyleSheet("background: none;")
        verify_lay = QVBoxLayout(verify_box)
        verify_lay.setContentsMargins(0, 2, 0, 2)
        verify_lay.setSpacing(2)
        self._verify_sha_radio = QRadioButton(i18n.t("Проверять sha256 копий"), verify_box)
        self._verify_sha_radio.setChecked(self._settings.verify_hashes)
        self._verify_sha_radio.toggled.connect(self._on_verify_sha_toggled)
        verify_lay.addWidget(self._verify_sha_radio)
        self._verify_size_radio = QRadioButton(i18n.t("Проверять только размер"), verify_box)
        self._verify_size_radio.setChecked(not self._settings.verify_hashes)
        verify_lay.addWidget(self._verify_size_radio)
        body.addWidget(verify_box)

        body.addSpacing(8)  # D31: air before the «Отчёт» nav row
        self._report_btn = QPushButton(i18n.t("Отчёт"), column)
        self._report_btn.setProperty("nav", True)
        self._report_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._report_btn.clicked.connect(self._on_report)
        body.addWidget(self._report_btn)

        # D49 (owner): eject the card from the main window (right panel).
        # Enabled only for a mounted /Volumes volume (selected source or a
        # card currently offered in the watcher dialog).
        self._eject_btn = QPushButton(i18n.t("Извлечь карту"), column)
        self._eject_btn.setProperty("nav", True)
        self._eject_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._eject_btn.clicked.connect(self._on_eject)
        body.addWidget(self._eject_btn)
        body.addStretch(1)

        # D32: language selector pinned to the bottom of the right panel.
        body.addSpacing(10)
        self._language_caption = QLabel(i18n.t("Язык интерфейса"), column)
        self._language_caption.setObjectName("cardTitle")
        body.addWidget(self._language_caption)
        self._language_combo = QComboBox(column)
        for mode, label in i18n.LANGUAGES:
            self._language_combo.addItem(i18n.t(label), mode)
        self._language_combo.setCurrentIndex(max(self._language_combo.findData(self._settings.language), 0))
        self._language_combo.currentIndexChanged.connect(self._on_language_changed)
        body.addWidget(self._language_combo)
        body.addSpacing(10)
        self._status = QLabel(i18n.t("Готово"), column)
        self._status.setObjectName("statusText")
        self._status.setWordWrap(True)
        body.addWidget(self._status)
        return column

    # ---- behaviors ---------------------------------------------------------

    def _on_create_root(self) -> None:
        if self._root_locked:
            self._status.setText(i18n.t("Выбор назначения заблокирован до перезапуска приложения"))
            return
        parent = QFileDialog.getExistingDirectory(self, i18n.t("Выбрать…"))
        if not parent:
            return
        name, ok = QInputDialog.getText(
            self,
            i18n.t("Создать назначение"),
            i18n.t("Имя новой папки назначения:"),
            text=default_root_name(),
        )
        if not ok:
            return
        root = Path(parent) / (name.strip() or default_root_name())
        try:
            root.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            QMessageBox.warning(self, i18n.t("Не удалось создать папку назначения"), str(exc))
            return
        self._choose_root(root, lock=True)

    def _on_choose_root(self) -> None:
        if self._root_locked:
            self._status.setText(i18n.t("Выбор назначения заблокирован до перезапуска приложения"))
            return
        chosen = QFileDialog.getExistingDirectory(self, i18n.t("Выбрать…"))
        if chosen:
            self._choose_root(Path(chosen), lock=True)

    def _choose_root(self, root: Path, *, lock: bool = True) -> None:
        """Set the session root; ``lock=True`` fixes it until app restart."""
        self._root = root
        self._root_locked = lock
        self._root_label.setText(str(root))
        self._root_label.setStyleSheet(f"color: {SUCCESS};")
        self._root_locked_label.setVisible(lock)
        self._create_root_btn.setEnabled(not lock)
        self._choose_root_btn.setEnabled(not lock)
        self._settings.root_path = str(root)
        self._save_settings()
        if isinstance(self._dialog, CardDialog):
            self._dialog.set_copy_enabled(True)
        # D36 (owner): choosing a destination re-plans against its ledger
        # right away — statuses flip to «already copied» visibly, instead
        # of the table keeping the stale destination-blind plan.
        self._maybe_refresh_plan()
        self._update_flow_state()  # D38: verify radios etc. follow the stage

    def _on_pick_card(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, i18n.t("Выбрать…"))
        if chosen:
            self._card_edit.setText(chosen)
            # D36: mirror of _choose_root — picking a card builds the plan
            # immediately (destination-aware), whatever was chosen first.
            self._maybe_refresh_plan()

    def _maybe_refresh_plan(self) -> None:
        """Re-plan in the background when card/destination just changed."""
        if self._worker is not None and self._worker.isRunning():
            return
        card = self._current_card()
        if card is None:
            return
        self._start_worker(card, self._root, run_copy=False)

    def _on_copy_proxy_toggled(self, checked: bool) -> None:
        self._settings.copy_proxy = checked
        self._proxy_resolve.setEnabled(checked)
        if not checked:
            self._settings.proxy_resolve = False
            self._proxy_resolve.setChecked(False)
        self._save_settings()
        self._update_proxy_hint()
        self._maybe_refresh_plan()  # D38: options re-plan automatically

    def _on_proxy_resolve_toggled(self, checked: bool) -> None:
        self._settings.proxy_resolve = checked
        self._save_settings()
        self._update_proxy_hint()
        self._maybe_refresh_plan()  # D38: options re-plan automatically

    def _update_proxy_hint(self) -> None:
        # D24: explanations live in tooltips, not in always-visible labels.
        if not self._settings.copy_proxy:
            text = i18n.t("Прокси остаются на карте")
        elif self._settings.proxy_resolve:
            text = i18n.t("Прокси: <папка оригинала>/Proxy/<имя оригинала> (расширение прокси)")
        else:
            text = i18n.t("Прокси: соседняя папка «<папка> SUB», имена без изменений")
        self._proxy_caption.setToolTip(text)

    def _on_verify_sha_toggled(self, checked: bool) -> None:
        """D32: sha256 radio on -> verify_hashes; size radio on -> off."""
        self._settings.verify_hashes = checked
        self._save_settings()

    def _proxy_mode(self) -> str:
        if not self._settings.copy_proxy:
            return "off"
        return "resolve" if self._settings.proxy_resolve else "sub"

    def _open_about_dialog(self) -> None:
        """«О приложении» — same dialog as in SteadyTakes (D25)."""
        from .about_dialog import AboutDialog

        AboutDialog(parent=self).exec()

    def _start_watcher(self) -> None:
        if self._watcher is not None and self._watcher.isRunning():
            return
        watcher: WatcherThread = WatcherThread()
        self._watcher = watcher
        watcher.volume_offered.connect(self._on_volume_offered)
        watcher.volume_removed.connect(self._on_volume_removed)
        watcher.start()

    def _stop_watcher(self) -> None:
        watcher, self._watcher = self._watcher, None
        if watcher is None:
            return
        watcher.stop()
        if watcher.wait(2500):
            return
        # A diskutil call can outlast the grace period (10 s timeout inside
        # read_volume_info). Never drop the last reference to a running
        # QThread — that crashes the process; keep it until it finishes.
        self._retiring_watchers.append(watcher)

        def _retire() -> None:
            if watcher in self._retiring_watchers:
                self._retiring_watchers.remove(watcher)
            watcher.deleteLater()

        watcher.finished.connect(_retire)

    def _on_volume_offered(self, mount: str, verdict: str, reasons: list) -> None:  # noqa: ANN001
        name = Path(mount).name.strip().lower()
        if name in self._never_set():
            return
        if self._dialog is not None and self._dialog.isVisible():
            self._queue.append((mount, verdict, reasons))
            return
        self._show_volume_dialog(mount, verdict, reasons)

    def _show_volume_dialog(self, mount: str, verdict: str, reasons: list) -> None:  # noqa: ANN001
        """D49: auto-detect mode → compact name/Отмена dialog; otherwise the
        legacy rich card dialog (manual/scripted paths)."""
        if self._settings.card_autodetect:
            self._show_offer_dialog(mount)
        else:
            self._show_card_dialog(mount, verdict, reasons)

    def _show_offer_dialog(self, mount: str) -> None:
        dialog = CardOfferDialog(mount, parent=self)
        dialog.chosen.connect(lambda: self._on_offer_chosen(dialog))
        dialog.cancelled.connect(self._close_dialog_next)
        self._dialog = dialog
        dialog.show()
        self._update_flow_state()

    def _on_offer_chosen(self, dialog) -> None:  # noqa: ANN001
        """Card name pressed: make it the source and build the plan."""
        self._card_edit.setText(dialog.mount)
        self._dialog = None
        dialog.accept()
        self._update_flow_state()
        self._maybe_refresh_plan()
        self._close_dialog_next()  # show the next card, if any

    def _never_set(self) -> set[str]:
        return {n.strip().lower() for n in self._settings.never_volumes.split(",") if n.strip()}

    def _show_card_dialog(self, mount: str, verdict: str, reasons: list) -> None:  # noqa: ANN001
        from .watcher_gui import CardDialog

        dialog = CardDialog(mount, verdict, reasons, parent=self)
        dialog.set_copy_enabled(self._root is not None)
        dialog.plan_requested.connect(lambda: self._on_dialog_plan(dialog))
        dialog.copy_requested.connect(lambda: self._on_dialog_copy(dialog))
        dialog.skip_requested.connect(lambda: self._close_dialog_next())
        dialog.never_requested.connect(lambda: self._on_dialog_never(dialog))
        self._dialog = dialog
        dialog.show()
        self._count_dialog_media(dialog)
        self._update_flow_state()  # D49: eject button follows the offered card

    def _count_dialog_media(self, dialog) -> None:  # noqa: ANN001
        from .watcher_gui import media_file_count

        mount = Path(dialog.mount)
        files = media_file_count(mount)
        if files == 0:
            # card emptied meanwhile → close silently
            self._close_dialog_next()
            return
        total = sum(
            p.stat().st_size for p in mount.rglob("*") if p.is_file() and p.suffix.lower() in MEDIA_SUFFIXES
        )
        dialog.set_summary(files, total)

    def _on_dialog_plan(self, dialog) -> None:  # noqa: ANN001
        # D23 race fix: the worker is async — numbers arrive via
        # _on_worker_ok into the still-open dialog, never read synchronously.
        self._card_edit.setText(dialog.mount)
        self._summary_dialog = dialog
        self._on_scan()

    def _on_dialog_copy(self, dialog) -> None:  # noqa: ANN001
        if self._root is None:
            self._status.setText(i18n.t("Сначала выберите назначение"))
            return
        self._card_edit.setText(dialog.mount)
        self._close_dialog_next()
        self._on_copy()

    def _on_dialog_never(self, dialog) -> None:  # noqa: ANN001
        name = Path(dialog.mount).name
        current = [n for n in self._settings.never_volumes.split(",") if n.strip()]
        if name not in current:
            current.append(name)
        self._settings.never_volumes = ",".join(current)
        self._save_settings()
        self._close_dialog_next()

    def _on_volume_removed(self, mount: str) -> None:
        """D49: a card disappeared (eject button or physical pull) — close its
        dialog, drop it as the source and confirm honestly in the status line."""
        gone = Path(mount)
        if self._dialog is not None and Path(self._dialog.mount) == gone:
            self._close_dialog_next()
        elif self._queue:
            self._queue = [item for item in self._queue if Path(item[0]) != gone]
        if self._current_card() == gone:
            self._card_edit.clear()
            self._plan = None
            self._todo_rows = []
            self._row_delegate.clear()
            self._table.setRowCount(0)
            self._plan_caption.setText(i18n.t("План не построен"))
        self._status.setText(i18n.t("Карта «{name}» извлечена").format(name=gone.name))
        self._update_flow_state()

    def _close_dialog_next(self) -> None:
        if self._dialog is not None:
            self._dialog.accept()
            self._dialog = None
            self._summary_dialog = None
        if self._queue:
            mount, verdict, reasons = self._queue.pop(0)
            self._show_volume_dialog(mount, verdict, reasons)
        else:
            self._update_flow_state()

    def _on_auto_detect_toggled(self, checked: bool) -> None:
        """D49: opt-in watcher. ON disables the source picker and offers each
        inserted card; OFF stops the watcher and closes any offer dialogs."""
        self._settings.card_autodetect = checked
        self._save_settings()
        if checked:
            self._start_watcher()
            self._status.setText(i18n.t("Ожидание карты памяти…"))
        else:
            self._stop_watcher()
            while self._dialog is not None:
                self._dialog.accept()
                self._dialog = None
            self._queue.clear()
            self._summary_dialog = None
            self._status.setText(i18n.t("Авто-определение карты памяти выключено"))
        self._update_flow_state()

    def _is_mounted_volume(self, path: Path) -> bool:
        """A real card mount — a direct child of /Volumes (never a subfolder)."""
        return path.parent == Path("/Volumes")

    def _eject_target(self) -> Path | None:
        """The volume the eject button currently acts on (if any).

        Preference: the selected source when it is a /Volumes mount, else the
        card currently offered by the watcher dialog (so a card can be
        released without choosing it).
        """
        card = self._current_card()
        if card is not None and self._is_mounted_volume(card):
            return card
        if self._dialog is not None:
            mount = Path(self._dialog.mount)
            if self._is_mounted_volume(mount):
                return mount
        return None

    def _on_eject(self) -> None:
        """«Извлечь карту»: diskutil eject + operator-facing confirmation."""
        target = self._eject_target()
        if target is None:
            return
        ok, detail = eject_volume(target)
        name = target.name
        if not ok:
            self._status.setText(
                i18n.t("Не удалось извлечь карту «{name}»: {detail}").format(name=name, detail=detail)
            )
            return
        if self._dialog is not None and Path(self._dialog.mount) == target:
            self._close_dialog_next()
        if self._current_card() == target:
            self._card_edit.clear()
            self._plan = None
            self._todo_rows = []
            self._row_delegate.clear()
            self._table.setRowCount(0)
            self._plan_caption.setText(i18n.t("План не построен"))
        self._status.setText(i18n.t("Карта «{name}» извлечена").format(name=name))
        self._update_flow_state()

    def _on_language_changed(self) -> None:
        mode = self._language_combo.currentData() or "system"
        self._settings.language = mode
        self._save_settings()
        i18n.set_language(mode)
        self._retranslate()
        if self._dialog is not None:
            self._dialog.retranslate()

    def _save_settings(self) -> None:
        self._settings.save(self._store or make_settings())

    def _enabled_families(self) -> frozenset[str]:
        enabled = {fid for fid, check in self._family_checks.items() if check.isChecked()}
        return frozenset(enabled) if enabled else default_families()

    def _date_filter(self) -> str | None:
        text = self._date_edit.text().strip()
        return text or None

    def _current_card(self) -> Path | None:
        text = self._card_edit.text().strip()
        if not text:
            return None
        card = Path(text)
        return card if card.is_dir() else None

    def _on_scan(self) -> None:
        card = self._current_card()
        if card is None:
            self._status.setText(i18n.t("Сначала выберите карту"))
            return
        # D36: scan is destination-aware — with a root chosen, the ledger
        # marks already-copied files honestly (was: always root=None).
        self._start_worker(card, self._root, run_copy=False)

    def _on_copy_action(self) -> None:
        """D38: the primary button is Copy / Pause / Resume by state."""
        if self._busy and self._worker_was_copy and self._worker is not None:
            self._paused = not self._paused
            if self._paused:
                self._worker.pause()
                self._status.setText(i18n.t("Пауза"))
            else:
                self._worker.resume()
                self._status.setText(i18n.t("Копирование…"))
            self._update_flow_state()
            return
        self._on_copy()

    def _on_copy(self) -> None:
        if self._root is None:
            self._status.setText(i18n.t("Сначала выберите назначение"))
            return
        card = self._current_card()
        if card is None:
            self._status.setText(i18n.t("Сначала выберите карту"))
            return
        self._start_worker(card, self._root, run_copy=True)

    def _start_worker(self, card: Path, root: Path | None, *, run_copy: bool = False) -> None:
        if self._worker is not None and self._worker.isRunning():
            return  # D36: one worker at a time (auto-refresh races)
        self._worker_was_copy = run_copy
        self._paused = False
        self._set_busy(True)
        # D33 (owner): the plan must NOT vanish while copying.  Keep the
        # table when the same card is re-run; clear it only for a different
        # card (D23's stale-plan concern), until plan_built refills it.
        if self._plan is not None and self._plan.card != card:
            self._plan = None
            self._todo_rows = []
            self._row_delegate.clear()
            self._table.setRowCount(0)
            self._plan_caption.setText(i18n.t("План не построен"))
        self._byte_progress_seen = False
        self._copy_phase = False  # D42: probing progress must not flip Status cells
        self._copy_row = -1
        self._worker = WorkerThread(
            card,
            root,
            self._enabled_families(),
            self._date_filter(),
            self._proxy_mode(),
            verify=self._settings.verify_hashes,
            run_copy=run_copy,
        )
        self._worker.stage.connect(self._status.setText)
        self._worker.plan_built.connect(self._on_plan_built)
        self._worker.progressed.connect(self._on_progress)
        self._worker.progressed_bytes.connect(self._on_progress_bytes)
        self._progress.setRange(0, 1000)  # D33: determinate permille from the start
        self._progress.setValue(0)
        self._worker.done_ok.connect(self._on_worker_ok)
        self._worker.done_fail.connect(self._on_worker_fail)
        # D39 (gate M7): only THIS worker's finish clears busy — a stale
        # finished from a previous worker must not unlock the flow early.
        worker = self._worker
        worker.finished.connect(lambda w=worker: self._on_worker_finished(w))
        worker.start()

    def _on_worker_finished(self, worker: WorkerThread) -> None:
        if self._worker is worker:
            self._set_busy(False)

    def _space_shortage(self, plan: CopyPlan | None) -> str | None:
        """Localised warning when the destination cannot hold the plan (D43).

        ``None`` when there is nothing to copy or it fits — the copy button
        stays enabled only then, so the owner learns about a full
        destination from the plan itself, not from a failed run.
        """
        if plan is None or plan.root is None:
            return None
        todo = plan.copy_entries()
        if not todo:
            return None
        needed = sum(e.size for e in todo)
        fits, free = check_free_space(plan.root, needed)
        return None if fits else _space_message(needed, free)

    def _on_plan_built(self, plan: CopyPlan) -> None:
        """D33: fill the table as soon as the plan exists — during copying
        the rows are already there and fill file by file."""
        self._plan = plan
        self._fill_table(plan)
        row_by_id = {id(entry): row for row, entry in enumerate(plan.entries)}
        self._todo_rows = [row_by_id[id(entry)] for entry in plan.copy_entries()]
        self._copy_phase = self._worker_was_copy  # D42: copying starts after this
        if self._copy_phase:
            # D43: D42 probing just drove the bar to 100% — the copy phase
            # (bytes) starts from zero, or a refusal reads as «done».
            self._progress.setValue(0)

    def _on_progress(self, done: int, total: int, _name: str) -> None:
        # D33 (owner): no counters in the status line.  The bar fills by
        # file count until byte progress (the accurate one) takes over.
        if not self._byte_progress_seen and total > 0:
            self._progress.setRange(0, 1000)
            self._progress.setValue(min(1000, done * 1000 // total))
        # D40 (owner): a file the worker reports complete flips its Status
        # cell to «Уже скопировано» right away — not only when the whole
        # run ends (_refresh_plan_after_copy stays the final word).
        # D42: probing progress shares this signal — the flip is copy-phase
        # only, or a scan would mark rows of a stale table as copied.
        idx = done - 1  # worker reports done = 1-based count of finished files
        if self._copy_phase and 0 <= idx < len(self._todo_rows):
            row = self._todo_rows[idx]
            item = self._table.item(row, 4)  # Статус column (D46: Дата inserted at 2)
            if item is not None and not item.text().startswith(i18n.t("Уже скопировано")):
                item.setText(i18n.t("Уже скопировано"))
                self._row_delegate.set_fraction(row, 1.0)
                self._update_row(row)

    def _on_progress_bytes(
        self, done: int, grand: int, _name: str, file_done: int, file_size: int, todo_index: int
    ) -> None:
        """D33: determinate bar filled by copied/total bytes (permille —
        byte totals exceed the bar's 32-bit range, and the old Qt-int
        signal overflowed them to negative values), plus the current
        file's table row filling left-to-right."""
        self._byte_progress_seen = True
        if grand > 0:
            self._progress.setRange(0, 1000)
            self._progress.setValue(min(1000, max(0, done * 1000 // grand)))
        self._progress.setEnabled(True)
        if 0 <= todo_index < len(self._todo_rows):
            row = self._todo_rows[todo_index]
            if self._copy_row >= 0 and self._copy_row != row:
                self._row_delegate.set_fraction(self._copy_row, 1.0)
                self._update_row(self._copy_row)
            self._copy_row = row
            fraction = file_done / file_size if file_size > 0 else 1.0
            self._row_delegate.set_fraction(row, fraction)
            self._update_row(row)

    def _update_row(self, row: int) -> None:
        # D36: repaint EVERY cell of the row — updating only column 0 (the
        # old code) left the rest of the fill invisible until a resize
        # forced a full repaint (owner screenshot).
        model = self._table.model()
        if model is not None and 0 <= row < model.rowCount():
            for col in range(self._table.columnCount()):
                self._table.update(model.index(row, col))

    def _on_worker_ok(self, result: object) -> None:
        was_copy = self._worker_was_copy  # D36: copy-noop vs plain scan
        self._worker_was_copy = False
        if isinstance(result, CopyPlan):
            self._plan = result
            self._fill_table(result)
            dialog = self._summary_dialog
            self._summary_dialog = None
            if dialog is not None and dialog is self._dialog and result.card == Path(dialog.mount):
                dialog.set_summary(
                    len(result.copy_entries()),
                    sum(e.size for e in result.copy_entries()),
                    planned=True,
                )
            if not result.entries:
                self._status.setText(i18n.t("Файлы не найдены"))
                return
            todo = result.copy_entries()
            skipped = sum(1 for e in result.entries if e.action == "skip-date")
            before = sum(1 for e in result.entries if e.action == "already-copied")
            shortage = self._space_shortage(result)  # D43: explicit warning
            if shortage is not None:
                self._status.setText(shortage)
                return
            if was_copy and not todo:
                # D36 (owner): «Копировать» pressed with nothing to do —
                # no confirmation was shown; say so plainly.
                if before:
                    self._status.setText(
                        f"{i18n.t('Уже скопировано')}: {before} {i18n.files_word(before)} · "
                        f"{i18n.t('копировать нечего')}"
                    )
                else:
                    self._status.setText(i18n.t("Копировать нечего"))
                return
            total = sum(e.size for e in todo)
            self._status.setText(
                f"{len(result.entries)} {i18n.files_word(len(result.entries))} · "
                f"{len(self._deduped_folders(result))} {i18n.t('Папка(и)')} · "
                f"{total} B · {i18n.t('уже скопировано')}: {before} · "
                f"{i18n.t('пропущено по дате')}: {skipped}"
            )
            return
        summary = result
        if summary.cancelled:  # type: ignore[attr-defined]  # D39 (gate M3)
            self._status.setText(i18n.t("Копирование остановлено"))
            self._refresh_plan_after_copy(cast("CopySummary", summary))
            return
        copied = len(summary.copied)  # type: ignore[attr-defined]
        failed = len(summary.failed)  # type: ignore[attr-defined]
        verified = "" if failed else f" · {i18n.t('Отчёт: проверка размеров')} OK"
        if failed:
            self._status.setText(
                f"{i18n.t('Ошибок копирования')}: {failed}; "
                f"{i18n.t('Готово')}: {copied} {i18n.files_word(copied)}"
            )
        else:
            self._status.setText(f"{i18n.t('Готово')}: {copied} {i18n.files_word(copied)}{verified}")
        self._refresh_plan_after_copy(cast("CopySummary", summary))

    def _refresh_plan_after_copy(self, summary: CopySummary) -> None:
        """Show copied files as already-copied — without re-probing the card.

        D35 (gate m4): the old refresh re-ran ``build_plan`` synchronously in
        the GUI thread (seconds of freeze on real cards).  The summary
        already knows exactly which entries were committed and the ledger
        now proves them, so mark those entries already-copied (via
        ``replace`` — entries are frozen) and refill the table from the
        existing plan — no disk rescan.
        """
        copied_ids = {id(entry) for entry in summary.copied}
        if self._plan is None or not copied_ids:
            return
        # PlanEntry is frozen: rebuild the committed entries via replace().
        self._plan.entries = [
            replace(entry, action="already-copied", reason="уже скопирован (ledger)")
            if id(entry) in copied_ids
            else entry
            for entry in self._plan.entries
        ]
        self._fill_table(self._plan)

    def _on_worker_fail(self, message: str) -> None:
        self._summary_dialog = None
        self._worker_was_copy = False  # D38: flow state must not stick on Pause
        self._paused = False
        self._status.setText(message)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        # D25: the bar stays visible; disabled (inactive) when idle.
        if not busy:
            self._paused = False
            self._copy_phase = False  # D42
            self._progress.setRange(0, 1000)  # D33: permille scale
            self._progress.setValue(0)
            self._row_delegate.clear()
            self._copy_row = -1
        self._update_flow_state()

    def _update_flow_state(self) -> None:
        """D38 staged enablement (owner sequence): source+settings first;
        destination glows once a source exists; verify radios unlock after
        a destination; Copy enables only with something to copy, and while
        copying it reads Пауза/Продолжить.  Busy locks the option widgets."""
        busy = self._busy
        auto = self._settings.card_autodetect
        has_card = self._current_card() is not None
        has_root = self._root is not None
        copying = busy and self._worker_was_copy
        self._card_edit.setEnabled(not busy and not auto)
        self._card_pick.setEnabled(not busy and not auto)
        # D49: auto-detection owns the source — the picker is unavailable
        # while it is on; the eject button follows the offered/selected card.
        self._eject_btn.setEnabled(not busy and self._eject_target() is not None)
        # D40 (owner): at open (no source yet) the source controls glow as
        # the first step, exactly like the destination buttons do next.
        source_highlight = not busy and not auto and not has_card
        self._card_edit.setProperty("flowActive", source_highlight)
        self._card_edit.style().unpolish(self._card_edit)
        self._card_edit.style().polish(self._card_edit)
        self._card_pick.setProperty("flowActive", source_highlight)
        self._card_pick.style().unpolish(self._card_pick)
        self._card_pick.style().polish(self._card_pick)
        dest_step = not busy and has_card and not self._root_locked
        self._create_root_btn.setEnabled(dest_step)
        self._choose_root_btn.setEnabled(dest_step)
        highlight = dest_step and not has_root
        for btn in (self._create_root_btn, self._choose_root_btn):
            btn.setProperty("flowActive", highlight)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self._verify_sha_radio.setEnabled(not busy and has_root)
        self._verify_size_radio.setEnabled(not busy and has_root)
        self._copy_proxy.setEnabled(not busy)
        self._proxy_resolve.setEnabled(not busy and self._settings.copy_proxy)
        self._date_edit.setEnabled(not busy)
        for check in self._family_checks.values():
            check.setEnabled(not busy and bool(check.property("detectorReady")))
        self._report_btn.setEnabled(not busy)
        self._cancel_btn.setVisible(busy)
        self._progress.setEnabled(busy)
        if copying:
            self._copy_btn.setText(i18n.t("Продолжить") if self._paused else i18n.t("Пауза"))
            self._copy_btn.setEnabled(True)
        else:
            self._copy_btn.setText(i18n.t("Копировать"))
            todo = len(self._plan.copy_entries()) if self._plan is not None else 0
            # D43: a destination without room disables Copy up front — the
            # status line carries the explicit warning instead.
            self._copy_btn.setEnabled(
                not busy and has_card and has_root and todo > 0 and self._space_shortage(self._plan) is None
            )

    def _on_cancel(self) -> None:
        if self._worker is not None:
            self._worker.cancel()

    def _on_report(self) -> None:
        if self._root is None:
            self._status.setText(i18n.t("Отчёт не найден — сначала скопируйте файлы"))
            return
        report = self._root / REPORT_NAME
        if not report.is_file():
            legacy = self._root / LEGACY_REPORT_NAME  # D37: pre-D37 report
            if legacy.is_file():
                report = legacy
        if not report.is_file():
            self._status.setText(i18n.t("Отчёт не найден — сначала скопируйте файлы"))
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(report)))

    # ---- table -------------------------------------------------------------

    def _deduped_folders(self, plan: CopyPlan) -> list[str]:
        out: list[str] = []
        for folder in plan.folders:
            if folder not in out:
                out.append(folder)
        return out

    def _fill_table(self, plan: CopyPlan) -> None:
        self._row_delegate.clear()  # D33: a fresh plan starts unfilled
        self._copy_row = -1
        self._plan_caption.setText(f"{i18n.t('План для карты')}: {plan.card}")
        self._table.setRowCount(len(plan.entries))
        self._table.setHorizontalHeaderLabels([i18n.t(h) for h in TABLE_HEADERS])
        for row, entry in enumerate(plan.entries):
            self._table.setItem(row, 0, QTableWidgetItem(entry.source.name))
            self._table.setItem(row, 1, QTableWidgetItem(entry.device_label))
            # D46 (owner): record date so shoots are scannable at a glance;
            # «—» when neither container nor file carries a date.
            self._table.setItem(row, 2, QTableWidgetItem(entry.record_date or "—"))
            self._table.setItem(row, 3, QTableWidgetItem(entry.folder))
            # D36 (owner): action words are localized — the raw English
            # tokens (copy/already-copied) read as noise in the RU UI and
            # hid whether a file was already copied.
            if entry.action == "copy":
                action = i18n.t("Готово к копированию")  # D38 (owner): Статус column
            elif entry.action == "already-copied":
                action = i18n.t("Уже скопировано")
            else:
                action = f"{i18n.t('Пропустить')} ({i18n.t_reason(entry.reason or '')})"
            if entry.is_sidecar:
                action += " · XML"
            if entry.is_proxy:
                action += i18n.t(" · прокси")
            # D36: unknown-facet suffixes explain a «to copy» row's honest
            # unknown folder; on an «already copied» row they only blur the
            # status the owner scans for — keep that row one clear word.
            if entry.action == "copy":
                for facet, reason in sorted(entry.unknown_reasons.items()):
                    action += f" · {facet}: {i18n.t_reason(reason)}"
            item = QTableWidgetItem(action)
            item.setForeground(QBrush(QColor(TEXT_FAINT)))
            self._table.setItem(row, 4, item)
        self._table.resizeColumnsToContents()

    # ---- retranslate -------------------------------------------------------

    def _retranslate(self) -> None:
        self.setWindowTitle(i18n.t("SteadyCard — сортировка карт памяти"))
        self._cancel_btn.setText(i18n.t("Отмена"))  # copy button text: flow state (D38)
        self._report_btn.setText(i18n.t("Отчёт"))
        self._eject_btn.setText(i18n.t("Извлечь карту"))
        self._auto_detect.setText(i18n.t("Авто-определение карты памяти"))
        self._create_root_btn.setText(i18n.t("Создать…"))
        self._choose_root_btn.setText(i18n.t("Выбрать…"))
        self._card_pick.setText(i18n.t("Выбрать…"))
        self._proxy_caption.setText(i18n.t("Прокси (камеры)"))
        self._copy_proxy.setText(i18n.t("Переносить Proxy"))
        self._proxy_resolve.setText(i18n.t("Формат DaVinci Resolve Studio"))
        self._verify_caption.setText(i18n.t("Сверка копий"))
        self._verify_sha_radio.setText(i18n.t("Проверять sha256 копий"))
        self._verify_size_radio.setText(i18n.t("Проверять только размер"))
        self._card_caption.setText(i18n.t("ИСТОЧНИК"))
        self._root_caption.setText(i18n.t("НАЗНАЧЕНИЕ"))
        self._about_btn.setText(i18n.t("О приложении"))
        self._settings_toggle.setText(i18n.t("Настройки"))
        self._date_caption.setText(i18n.t("Фильтр даты аудио"))
        self._language_caption.setText(i18n.t("Язык интерфейса"))
        self._families_caption.setText(i18n.t("Производители камер"))
        self._families_hint.setText(
            i18n.t("Каких вендоров искать в метаданных файлов; выключенное семейство даёт честный unknown")
        )
        for info in FAMILIES.values():
            suffix = i18n.t(" (нужен образец)") if info.status is not FamilyStatus.READY else ""
            self._family_checks[info.family_id].setText(f"{i18n.t(info.label)}{suffix}")
        self._update_proxy_hint()
        self._root_locked_label.setText(i18n.t("Назначение заблокировано до перезапуска"))
        self._root_label.setText(str(self._root) if self._root else i18n.t("Назначение не выбрано"))
        self._plan_caption.setText(
            f"{i18n.t('План для карты')}: {self._plan.card}"
            if self._plan is not None
            else i18n.t("План не построен")
        )
        self._table.setHorizontalHeaderLabels([i18n.t(h) for h in TABLE_HEADERS])
        # D39 (gate M4): a language switch mid-copy must not claim «Готово».
        if self._paused:
            self._status.setText(i18n.t("Пауза"))
        elif self._busy:
            self._status.setText(i18n.t("Копирование…"))
        else:
            self._status.setText(i18n.t("Готово"))
        self._update_flow_state()  # D38: localized Copy/Pause/Resume label

    # ---- donation offer on exit (D21, hardened D33) ------------------------

    def _should_offer_donate(self) -> bool:
        return not self._settings.donate_thanked and not self._donate_asked

    def _offer_donate(self) -> None:
        """Show the non-modal offer (no parent: survives the main window).
        In the real app (main() sets quitOnLastWindowClosed(False)) the app
        quits only when the offer itself is closed — before D33 the main
        window was the last window and the process exited with it, so the
        offer could die unseen."""
        self._donate_asked = True

        def mark_donated() -> None:
            self._settings.donate_thanked = True
            self._save_settings()

        dialog = DonateDialog(on_already=mark_donated)
        app = _application()
        if app is not None and not app.quitOnLastWindowClosed():
            dialog.finished.connect(app.quit)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
        _DONATE_HOLDER.append(dialog)
        self._donate_dialog = dialog

    def eventFilter(self, watched: object, event: QEvent) -> bool:  # noqa: ARG002 - Qt signature
        # Cmd+Q / app quit never delivers a window closeEvent first — swallow
        # the first Quit, show the offer, and let its «finished» quit for real.
        if event.type() == QEvent.Type.Quit and self._should_offer_donate():
            self._offer_donate()
            return True
        return super().eventFilter(watched, event)  # type: ignore[arg-type]

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt naming
        if self._worker is not None and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait(2000)
        self._stop_watcher()
        if self._dialog is not None:
            self._dialog.close()
        offered = self._should_offer_donate()
        if offered:
            self._offer_donate()
        super().closeEvent(event)
        app = _application()
        if not offered and app is not None and not app.quitOnLastWindowClosed():
            app.quit()
