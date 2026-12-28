"""GUI tests (M2): i18n completeness, window behaviors, offscreen self-test.

Runs fully offscreen (QT_QPA_PLATFORM=offscreen set in conftest).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QRect, QSettings

from mediaingest.app import i18n
from mediaingest.app.settings import GuiSettings
from mediaingest.app.window import (
    TABLE_HEADERS,
    UI_STRINGS,
    MainWindow,
    _RowProgressDelegate,
)
from mediaingest.copyplan import (
    LEDGER_NAME,
    LEGACY_LEDGER_NAME,
    LEGACY_REPORT_NAME,
    REPORT_NAME,
    CopySummary,
    build_plan,
    execute_copy,
)

from .conftest import make_dji_mp4_bytes, make_wav_bytes


def _pump_worker(qapp, worker, timeout_ms: int = 30000) -> None:  # noqa: ANN001
    """Wait for a worker while spinning the GUI loop (confirm signal needs it)."""
    import time

    deadline = time.monotonic() + timeout_ms / 1000
    while worker.isRunning() and time.monotonic() < deadline:
        qapp.processEvents()
        worker.wait(25)
    qapp.processEvents()


@pytest.fixture
def store(tmp_path: Path):
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)


@pytest.fixture
def card(tmp_path: Path) -> Path:
    root = tmp_path / "card"
    root.mkdir()
    (root / "DJI_0001.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))
    (root / "DJI_0002.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9Y7"))
    (root / "REC_0001.WAV").write_bytes(make_wav_bytes(channels=6, bits=32, bwf=True, orig_date="2026-12-01"))
    return root


def test_i18n_overlay_is_complete() -> None:
    """Every canonical GUI string must have an EN translation (0.2.4 rule)."""
    missing = [s for s in (*UI_STRINGS, *TABLE_HEADERS) if s not in i18n._en]
    assert not missing, f"missing EN overlay entries: {missing}"


def test_window_opens_and_shows_contract(qapp, card: Path, store) -> None:  # noqa: ANN001
    window = MainWindow(GuiSettings(), store=store)
    assert "SteadyCard" in window.windowTitle()
    assert window._table.columnCount() == len(TABLE_HEADERS)  # D46: «Дата» column added
    assert not window._copy_btn.isEnabled()  # D38: nothing to copy before source+destination
    assert not window._choose_root_btn.isEnabled()  # D38: destination unlocks after a source
    assert not window._verify_sha_radio.isEnabled()  # D38: verify unlocks after a destination
    assert not hasattr(window, "_master_copy")
    assert not hasattr(window, "_watcher_check")  # D25: insert-popup offer removed
    assert window._watcher is None  # watcher thread is not started (D25)
    # D29: SteadyTakes element styling hooks
    assert window._about_btn.property("nav") is True
    # D32: copy verification lives in the right panel as exclusive radios
    assert window._verify_size_radio.isChecked()  # size-only by default (M4)
    assert not window._verify_sha_radio.isChecked()
    assert window._copy_btn.minimumHeight() == 40
    assert window._progress.height() <= 4 or window._progress.maximumHeight() == 4
    # D31: camera families live on the «Настройки» page, not the sidebar
    assert window._settings_toggle.property("nav") is True
    assert window._main_stack.currentIndex() == 0
    assert window._settings_page.isAncestorOf(window._family_checks["sony"])
    assert not window._sidebar_body.isAncestorOf(window._family_checks["sony"])
    window._settings_toggle.click()
    assert window._main_stack.currentIndex() == 1
    window._settings_toggle.click()
    assert window._main_stack.currentIndex() == 0
    assert window._settings.verify_hashes is False  # sha256 off by default (M4)
    assert window.isAncestorOf(window._verify_sha_radio)
    assert not window._sidebar_body.isAncestorOf(window._verify_sha_radio)
    assert window._right_panel.isAncestorOf(window._verify_sha_radio)
    assert window._settings_page.isAncestorOf(window._language_combo)
    # D56 (owner): audio date filter moved from settings to the left panel
    assert window._sidebar_body.isAncestorOf(window._date_edit)
    assert window._sidebar_body.isAncestorOf(window._date_caption)
    assert not window._settings_page.isAncestorOf(window._date_edit)
    # D56 (owner): «Создать папку» removed — only «Выбрать папку»
    assert not hasattr(window, "_create_root_btn")
    window._verify_sha_radio.setChecked(True)
    assert window._settings.verify_hashes is True  # radio persists to settings
    assert not window._verify_size_radio.isChecked()  # mutually exclusive (D32)
    window._verify_size_radio.setChecked(True)
    assert window._settings.verify_hashes is False
    assert not window._verify_sha_radio.isChecked()
    # both READY families are offered as checkboxes
    assert {"sony", "dji", "panasonic", "bmd", "colr"} <= set(window._family_checks)
    window.close()


def test_root_lock_after_choice(qapp, tmp_path: Path, store) -> None:  # noqa: ANN001
    root = tmp_path / "shoot"
    root.mkdir()
    window = MainWindow(GuiSettings(), store=store, root_dir=str(root))
    assert window._root == root
    assert window._root_locked
    assert not window._choose_root_btn.isEnabled()
    assert window._root_locked_label.isVisibleTo(window) or window._root_locked_label.text()
    window.close()


def test_scan_fills_plan_table(qapp, card: Path, tmp_path: Path, store) -> None:  # noqa: ANN001
    window = MainWindow(GuiSettings(), store=store)
    window._card_edit.setText(str(card))
    window._on_scan()
    # wait for the worker thread to finish; deliver queued signals
    worker = window._worker
    assert worker is not None
    worker.wait(10000)
    qapp.processEvents()
    rows = window._table.rowCount()
    assert rows == 3
    folders = {window._table.item(r, 3).text() for r in range(rows)}  # Папка col (D46: Дата at 2)
    assert folders == {"cam1 pocket4p dlog 4K", "cam2 pocket4p dlog 4K", "rec3 unknown 32bit"}
    # D46 (owner): «Дата» column — bext date for the WAV row, file mtime
    # date for the synthetic MP4s (no mvhd in the factory bytes).
    from datetime import date

    assert window._table.horizontalHeaderItem(2).text() == i18n.t("Дата")
    dates_by_file = {window._table.item(r, 0).text(): window._table.item(r, 2).text() for r in range(rows)}
    assert dates_by_file["REC_0001.WAV"] == "2026-12-01"  # card fixture bext date
    assert dates_by_file["DJI_0001.MP4"] == date.today().isoformat()
    assert dates_by_file["DJI_0002.MP4"] == date.today().isoformat()
    window.close()


def test_progress_bytes_updates_bar(qapp, store) -> None:  # noqa: ANN001
    """D24/D25: byte progress drives the bar; the bar is always visible,
    disabled (inactive) while idle, enabled while running."""
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    # D27 (owner): left panel is headed «Источник» (card), right «Назначение» (root)
    assert window._card_caption.text() == "ИСТОЧНИК"  # SteadyTakes block header (D30)
    assert window._root_caption.text() == "НАЗНАЧЕНИЕ"
    assert window._root_locked_label.wordWrap()  # D35/m1: RU hint must not clip
    assert not hasattr(window, "_options_card")  # no «Опции» card in SteadyTakes (D30)
    assert not window._progress.isHidden()  # D25: visible even when idle
    assert not window._progress.isEnabled()  # ...but inactive
    window._status.setText("Готово")
    window._on_progress_bytes(50, 100, "DJI_0001.MP4", 25, 100, 0)
    assert window._progress.maximum() == 1000  # D33: permille scale
    assert window._progress.value() == 500
    assert window._progress.isEnabled()
    assert "50 B" not in window._status.text()  # D33: no counters bottom-right
    # byte totals over 2 GiB must not overflow (the old Qt-int signal
    # wrapped them negative and the bar stayed in busy mode)
    window._on_progress_bytes(3_000_000_000, 6_000_000_000, "F.MP4", 1, 1, 0)
    assert window._progress.value() == 500
    # D33: the current file's table row fills gradually
    window._todo_rows = [0]
    window._on_progress_bytes(10, 100, "F.MP4", 25, 100, 0)
    assert window._row_delegate.fraction(0) == 0.25
    window._set_busy(False)  # back to idle: inactive and reset
    assert not window._progress.isEnabled()
    assert window._progress.value() == 0
    assert window._row_delegate.fraction(0) == 0.0
    window.close()
    i18n.set_language("system")


def test_about_dialog_shows_version_and_links(qapp, store) -> None:  # noqa: ANN001
    """D25: «О приложении» mirrors the SteadyTakes about window."""
    from mediaingest.app.about_dialog import AboutDialog, app_version
    from mediaingest.app.version import __version__

    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    assert window._about_btn.text() == "О приложении"
    dialog = AboutDialog(parent=window)
    assert dialog.windowTitle() == "О приложении"
    from PySide6.QtWidgets import QLabel, QPushButton

    texts = " ".join(lbl.text() for lbl in dialog.findChildren(QLabel))
    assert "SteadyCard" in texts
    assert __version__ in texts  # dev fallback version line
    assert app_version() == __version__
    assert "steadytakes.com" in texts
    assert "t.me/steadytakes" in texts
    assert dialog.findChild(QPushButton) is not None  # donate + close buttons
    dialog.close()
    window.close()
    i18n.set_language("system")


def test_copy_flow_end_to_end(qapp, card: Path, tmp_path: Path, store) -> None:  # noqa: ANN001
    root = tmp_path / "shoot"
    root.mkdir()
    settings = GuiSettings(language="ru", card_autodetect=False)
    window = MainWindow(settings, store=store, root_dir=str(root))
    window._card_edit.setText(str(card))  # D38: «Копировать» starts at once, no dialog
    window._on_copy()
    worker = window._worker
    assert worker is not None
    _pump_worker(qapp, worker)
    dest = root / "cam1 pocket4p dlog 4K" / "DJI_0001.MP4"
    assert dest.is_file()
    assert (root / LEDGER_NAME).is_file()  # D37: hidden dotfiles
    assert (root / REPORT_NAME).is_file()
    # after copy the table shows the honest already-copied state (D36: RU words)
    statuses = [window._table.item(r, 4).text() for r in range(window._table.rowCount())]
    assert sum(1 for s in statuses if s.startswith("Уже скопировано")) == 3
    window.close()
    i18n.set_language("system")


def test_audio_date_filter_via_ui(qapp, card: Path, tmp_path: Path, store) -> None:  # noqa: ANN001
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    window._card_edit.setText(str(card))
    window._date_edit.setText("2026-12-10")
    window._on_scan()
    window._worker.wait(10000)
    qapp.processEvents()
    actions = [window._table.item(r, 4).text() for r in range(window._table.rowCount())]
    assert any(a.startswith("Пропустить (") for a in actions)  # D36: localized action
    assert any(a.startswith("Будет скопирован") for a in actions)  # D38: Статус column
    window.close()
    i18n.set_language("system")


@pytest.fixture(scope="module")
def themed_app(qapp):  # noqa: ANN001
    """Apply the Paseo theme once for realistic screenshots."""
    from mediaingest.app.theme import apply_theme

    apply_theme(qapp)
    return qapp


def test_watcher_dialog_queue_flow(qapp, tmp_path: Path, store) -> None:  # noqa: ANN001
    """M3: offered cards form a dialog queue; no root → copy gated; never works."""
    card_a = tmp_path / "CARD_A"
    card_b = tmp_path / "CARD_B"
    for card in (card_a, card_b):
        card.mkdir()
        (card / "DJI_0001.MP4").write_bytes(make_dji_mp4_bytes(serial="SN001"))

    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    window._on_volume_offered(str(card_a), "card", ["тест"])
    window._on_volume_offered(str(card_b), "card", ["тест"])  # queued behind A

    assert window._dialog is not None
    assert Path(window._dialog.mount).name == "CARD_A"
    assert window._queue == [(str(card_b), "card", ["тест"])]
    assert not window._dialog._copy_btn.isEnabled()  # no root chosen → gated (D23)

    window._close_dialog_next()  # skip A → B shows next
    assert window._dialog is not None and Path(window._dialog.mount).name == "CARD_B"

    window._on_dialog_never(window._dialog)  # «никогда» → closes + persists
    assert window._dialog is None
    assert window._queue == []
    assert "card_b" in window._never_set()

    window._on_volume_offered(str(card_b), "card", ["тест"])  # never silences
    assert window._dialog is None
    window.close()
    i18n.set_language("system")


def test_watcher_dialog_copy_runs_copy(qapp, tmp_path: Path, store) -> None:  # noqa: ANN001
    card = tmp_path / "CARDC"
    card.mkdir()
    (card / "DJI_0001.MP4").write_bytes(make_dji_mp4_bytes(serial="SN001"))
    root = tmp_path / "shoot"
    root.mkdir()

    settings = GuiSettings(language="ru", card_autodetect=False)
    window = MainWindow(settings, store=store, root_dir=str(root))
    window._on_volume_offered(str(card), "card", ["тест"])
    assert window._dialog is not None
    assert window._dialog._copy_btn.isEnabled()
    window._dialog.copy_requested.emit()
    worker = window._worker
    assert worker is not None
    _pump_worker(qapp, worker)
    assert (root / "cam1 pocket4p dlog 4K" / "DJI_0001.MP4").is_file()
    assert window._dialog is None
    window.close()
    i18n.set_language("system")


def test_dialog_scan_updates_summary_and_caption(qapp, tmp_path: Path, store) -> None:  # noqa: ANN001
    """D23: dialog «Сканировать» → plan arrives async into the still-open
    dialog summary and the table caption names its card (no stale numbers)."""
    card = tmp_path / "CARDD"
    card.mkdir()
    (card / "DJI_0001.MP4").write_bytes(make_dji_mp4_bytes(serial="SN001"))
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    window._on_volume_offered(str(card), "card", ["тест"])
    assert window._dialog is not None
    assert window._dialog._plan_btn.text() == "Сканировать"
    assert "На карте" in window._dialog._info.text()  # raw counts first
    assert "План не построен" in window._plan_caption.text()
    window._dialog.plan_requested.emit()
    assert window._worker is not None
    _pump_worker(qapp, window._worker)
    assert "К плану" in window._dialog._info.text()  # fresh plan numbers, not stale
    assert "План для карты" in window._plan_caption.text()
    assert "CARDD" in window._plan_caption.text()
    window.close()
    i18n.set_language("system")


def test_donate_dialog_flow(qapp, tmp_path: Path, store) -> None:  # noqa: ANN001
    """D21: donation prompt on close, follows the app language, suppressed
    after «I already supported»."""
    from mediaingest.app import i18n
    from mediaingest.app.donate import DonateDialog

    # fresh settings → close shows the non-modal offer (never blocks)
    window = MainWindow(GuiSettings(language="en"), store=store)
    assert not window._settings.donate_thanked
    window.close()
    assert window._donate_asked is True
    assert window._settings.donate_thanked is False  # honor system, not yet
    # D33: the offer is a real visible top-level window after the close
    assert window._donate_dialog is not None and window._donate_dialog.isVisible()
    window._donate_dialog.close()
    # D33: Cmd+Q (Quit event, no closeEvent) is swallowed once for the
    # offer; the next Quit passes through so the app can actually exit
    from PySide6.QtCore import QEvent

    window2 = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    assert window2.eventFilter(qapp, QEvent(QEvent.Type.Quit)) is True
    assert window2._donate_asked is True
    assert window2.eventFilter(qapp, QEvent(QEvent.Type.Quit)) is False
    assert window2._donate_dialog is not None
    window2._donate_dialog.close()
    window2.close()

    i18n.set_language("en")
    captured: list[bool] = []

    def on_already() -> None:
        captured.append(True)

    dialog = DonateDialog(on_already=on_already)
    texts = [
        b.text()
        for b in dialog.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPushButton"]).QPushButton)
    ]
    assert "Donate 💛" in texts
    assert "I already supported — don't show again" in texts
    assert "Close" in texts
    dialog._already()
    assert captured == [True]
    assert dialog.result() == DonateDialog.ALREADY

    i18n.set_language("ru")
    dialog_ru = DonateDialog(on_already=on_already)
    texts_ru = [
        b.text()
        for b in dialog_ru.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPushButton"]).QPushButton)
    ]
    assert "Отблагодарить 💛" in texts_ru
    assert "Я уже поддержал — больше не показывать" in texts_ru
    dialog_ru._already()
    i18n.set_language("system")


def test_donate_suppressed_after_flag(qapp, tmp_path: Path, store) -> None:  # noqa: ANN001
    window = MainWindow(GuiSettings(donate_thanked=True, card_autodetect=False), store=store)
    window.close()
    assert window._donate_asked is False  # flag set → prompt skipped entirely


def test_donate_url() -> None:
    from mediaingest.app.donate import DONATE_URL

    assert DONATE_URL == "https://steadytakes.payform.ru"


def test_screenshot(themed_app, card: Path, tmp_path: Path, store) -> None:  # noqa: ANN001
    """Offscreen self-test render → reports/gui/m2_window.png (owner check)."""
    qapp = themed_app
    root = tmp_path / "shoot"
    root.mkdir()
    window = MainWindow(GuiSettings(), store=store, root_dir=str(root))
    window._card_edit.setText(str(card))
    window._on_scan()
    window._worker.wait(10000)
    qapp.processEvents()
    window.show()
    qapp.processEvents()
    out_dir = Path(__file__).resolve().parents[1] / "reports" / "gui"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "m2_window.png"
    assert window.grab().save(str(out))
    assert out.is_file() and out.stat().st_size > 0
    window.close()
    i18n.set_language("system")


def test_scan_without_card_asks_for_card(qapp, store) -> None:  # noqa: ANN001
    """D36: a missing card says «choose a card», not «choose a destination»."""
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    window._card_edit.setText("")
    window._on_scan()
    assert window._status.text() == "Сначала выберите карту"
    window.close()
    i18n.set_language("system")


def test_choose_root_refreshes_plan_to_already_copied(qapp, card: Path, tmp_path: Path, store) -> None:  # noqa: ANN001
    """D36 (owner): after choosing a destination the plan must visibly flip
    to «already copied» for files a previous session put there — no stale
    destination-blind table, and scanning never pops the copy confirm."""
    root = tmp_path / "shoot"
    root.mkdir()
    execute_copy(build_plan(card, root))  # «previous session» already copied
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    window._card_edit.setText(str(card))
    window._on_scan()  # no destination yet: honest «ready» everywhere
    _pump_worker(qapp, window._worker)
    actions = [window._table.item(r, 4).text() for r in range(window._table.rowCount())]
    assert actions and all(a.startswith("Будет скопирован") for a in actions)

    window._choose_root(root)  # D38: auto re-plan against the destination
    assert window._worker is not None
    _pump_worker(qapp, window._worker)
    actions = [window._table.item(r, 4).text() for r in range(window._table.rowCount())]
    assert all(a == "Уже скопировано" for a in actions)
    assert window._metrics[1].value.text() == "3"  # already copied
    assert window._metrics[0].value.text() == "0"
    assert window._verify_sha_radio.isEnabled()  # D38: unlocked by destination
    assert not window._copy_btn.isEnabled()  # nothing left to copy
    window.close()
    i18n.set_language("system")


def test_copy_when_all_already_copied_is_noop(qapp, card: Path, tmp_path: Path, store) -> None:  # noqa: ANN001
    """D38 (owner): «Копировать» starts at once (no dialog at all); when
    everything is already in the destination it is a plain no-op with a
    clear status — and it still hides legacy service files (D37)."""
    root = tmp_path / "shoot"
    root.mkdir()
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store, root_dir=str(root))
    window._card_edit.setText(str(card))
    window._on_copy()
    _pump_worker(qapp, window._worker)
    assert (root / LEDGER_NAME).is_file()  # copied at once, no confirmation
    # simulate a pre-D37 destination: visible service-file names
    (root / LEDGER_NAME).replace(root / LEGACY_LEDGER_NAME)
    (root / REPORT_NAME).replace(root / LEGACY_REPORT_NAME)

    window._on_copy()
    _pump_worker(qapp, window._worker)
    # D37: even the no-op copy hides legacy service files (dotfile names)
    assert (root / LEDGER_NAME).is_file() and (root / REPORT_NAME).is_file()
    assert not (root / LEGACY_LEDGER_NAME).exists()
    assert not (root / LEGACY_REPORT_NAME).exists()
    assert "Уже скопировано" in window._status.text()
    assert "копировать нечего" in window._status.text()
    window.close()
    i18n.set_language("system")


def test_flow_stages_and_copy_pause_button(qapp, card: Path, tmp_path: Path, store) -> None:  # noqa: ANN001
    """D38 (owner sequence): source first → destination glows/unlocks →
    verify unlocks; while copying the primary button reads «Пауза» and
    toggles to «Продолжить» without losing the worker."""
    root = tmp_path / "shoot"
    root.mkdir()
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    # stage 0: only source + settings usable; source controls glow (D40)
    assert window._card_edit.isEnabled() and window._card_pick.isEnabled()
    assert window._card_pick.property("flowActive") is True
    assert window._card_edit.property("flowActive") is True
    assert not window._choose_root_btn.isEnabled()
    assert not window._verify_sha_radio.isEnabled()
    assert not window._copy_btn.isEnabled()

    window._card_edit.setText(str(card))
    window._on_scan()
    _pump_worker(qapp, window._worker)
    # stage 1: destination highlighted + enabled, verify still locked;
    # the source glow turned off once a card exists (D40)
    assert window._card_pick.property("flowActive") is False
    assert window._choose_root_btn.isEnabled()
    assert window._choose_root_btn.property("flowActive")
    assert not window._verify_sha_radio.isEnabled()
    assert not window._copy_btn.isEnabled()  # no destination yet

    window._choose_root(root)
    _pump_worker(qapp, window._worker)
    assert window._verify_sha_radio.isEnabled()  # «Сверка копий» unlocked (D38)
    assert not window._choose_root_btn.property("flowActive")
    assert window._copy_btn.isEnabled()
    assert window._copy_btn.text() == "Копировать"

    window._on_copy()
    worker = window._worker
    assert worker is not None
    # while «copying», the primary button pauses/resumes the same worker
    window._busy = True
    window._worker_was_copy = True
    window._on_copy_action()
    assert window._paused is True and not worker._resume_event.is_set()
    assert window._copy_btn.text() == "Продолжить"
    window._on_copy_action()
    assert window._paused is False and worker._resume_event.is_set()
    assert window._copy_btn.text() == "Пауза"
    _pump_worker(qapp, worker)
    assert (root / "cam1 pocket4p dlog 4K" / "DJI_0001.MP4").is_file()
    window.close()
    i18n.set_language("system")


def test_one_main_button_at_a_time(qapp, card: Path, tmp_path: Path, store) -> None:  # noqa: ANN001
    root = tmp_path / "shoot"
    root.mkdir()
    window = MainWindow(GuiSettings(language="ru"), store=store)

    def main_buttons() -> list:
        buttons = [window._card_pick, window._choose_root_btn, window._copy_btn]
        if window._plan_stack.currentIndex() == 0:
            buttons.append(window._start.button)
        return [button for button in buttons if button.property("accent")]

    assert main_buttons() == [window._start.button]
    window._card_edit.setText(str(card))
    window._on_scan()
    _pump_worker(qapp, window._worker)
    assert main_buttons() == [window._choose_root_btn]
    window._choose_root(root)
    _pump_worker(qapp, window._worker)
    assert main_buttons() == [window._copy_btn]
    window._on_copy()
    _pump_worker(qapp, window._worker)
    assert main_buttons() == []
    assert window._stepper.states == ["done", "done", "done"]
    window.close()
    i18n.set_language("system")


def test_row_fill_geometry_and_repaint(qapp, card: Path, tmp_path: Path, store) -> None:  # noqa: ANN001
    """D36 (owner): the per-file fill spans the whole row continuously
    (content coordinates, scroll-aware) and progress repaints every
    column — not just column 0 until a resize forces a repaint."""
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    window._card_edit.setText(str(card))
    window._on_scan()
    _pump_worker(qapp, window._worker)
    table = window._table
    for col, width in enumerate((100, 120, 140, 160, 180)):  # D46: 5 cols, total = 700
        table.setColumnWidth(col, width)
    hbar = table.horizontalScrollBar()
    hbar.setRange(0, 10000)
    hbar.setValue(0)
    col2 = QRect(220, 0, 140, 20)  # content-x of column 2 = 100+120
    seg = _RowProgressDelegate._fill_segment(table, col2, 0.5)
    assert (seg.x(), seg.width()) == (220, 130)  # 350 of 700 filled → 130 into col2
    assert _RowProgressDelegate._fill_segment(table, col2, 0.75).width() == 140
    assert _RowProgressDelegate._fill_segment(table, col2, 0.25).isEmpty()
    # scrolled by 150: same content window must give the same fill width
    hbar.setValue(150)
    seg = _RowProgressDelegate._fill_segment(table, QRect(70, 0, 140, 20), 0.5)
    assert (seg.x(), seg.width()) == (70, 130)
    hbar.setValue(0)

    captured: list[tuple[int, int]] = []
    table.update = lambda index: captured.append((index.row(), index.column()))  # type: ignore[method-assign]
    window._todo_rows = [1]
    window._on_progress_bytes(10, 100, "F.MP4", 25, 100, 0)
    assert sorted(captured) == [(1, 0), (1, 1), (1, 2), (1, 3), (1, 4)]  # whole row repaints
    window.close()
    i18n.set_language("system")


def test_cancelled_copy_marks_copied_rows(
    qapp, card: Path, tmp_path: Path, store, monkeypatch: pytest.MonkeyPatch
) -> None:  # noqa: ANN001
    """D39 (gate M3): cancelling mid-copy must not leave the table claiming
    «ready» for files the ledger already proves copied before the stop."""
    import mediaingest.app.window as window_mod

    root = tmp_path / "shoot"
    root.mkdir()

    def fake_execute(plan, **kwargs: object) -> CopySummary:
        todo = plan.copy_entries()
        return CopySummary(copied=todo[:1], cancelled=True)

    monkeypatch.setattr(window_mod, "execute_copy", fake_execute)
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store, root_dir=str(root))
    window._card_edit.setText(str(card))
    window._on_copy()
    _pump_worker(qapp, window._worker)
    assert "остановлено" in window._status.text()
    statuses = [window._table.item(r, 4).text() for r in range(window._table.rowCount())]
    assert sum(1 for s in statuses if s.startswith("Уже скопировано")) == 1
    assert window._copy_btn.isEnabled()  # the rest stays copyable
    window.close()
    i18n.set_language("system")


def test_finished_file_status_flips_during_copy(qapp, card: Path, store) -> None:  # noqa: ANN001
    """D40 (owner): when the worker reports a file complete, its Status
    cell flips to «Уже скопировано» immediately — mid-run, not at the end."""
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    window._card_edit.setText(str(card))
    window._on_scan()
    _pump_worker(qapp, window._worker)
    rows = window._table.rowCount()
    assert rows >= 2
    assert window._table.item(0, 4).text().startswith("Будет скопирован")
    window._todo_rows = list(range(rows))
    window._copy_phase = True  # D42: flip only in the copy phase, not probing
    window._on_progress(1, rows, "first")
    assert window._table.item(0, 4).text() == "Уже скопировано"
    assert window._table.item(1, 4).text().startswith("Будет скопирован")  # not finished yet
    window.close()
    i18n.set_language("system")


def test_scan_progress_moves_bar_without_flipping_status(qapp, card: Path, store) -> None:  # noqa: ANN001
    """D42 (owner): probing progress (after source pick / destination pick)
    moves the bar — but must never flip Status cells like a finished copy."""
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store)
    window._card_edit.setText(str(card))
    window._on_scan()
    _pump_worker(qapp, window._worker)
    assert window._copy_phase is False
    window._todo_rows = list(range(window._table.rowCount()))
    window._on_progress(1, 2, "probing")  # probing-phase signal, as the worker sends
    assert window._progress.value() == 500  # bar moved: 1 of 2 probed
    assert window._table.item(0, 4).text().startswith("Будет скопирован")  # not flipped
    window.close()
    i18n.set_language("system")


def test_destination_without_space_warns_and_disables_copy(
    qapp, card: Path, tmp_path: Path, store, monkeypatch: pytest.MonkeyPatch
) -> None:  # noqa: ANN001
    """D43 (owner): a destination that cannot hold the plan must say so
    explicitly (need vs free) and disable «Копировать» — before any press."""
    import mediaingest.app.window as window_mod

    monkeypatch.setattr(window_mod, "check_free_space", lambda _root, _needed: (False, 1))
    root = tmp_path / "shoot"
    root.mkdir()
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store, root_dir=str(root))
    window._card_edit.setText(str(card))
    window._on_scan()
    _pump_worker(qapp, window._worker)
    assert window._status.text().startswith("Не хватает места: нужно ")
    assert "свободно 0.0 ГБ" in window._status.text()
    assert not window._copy_btn.isEnabled()
    window.close()
    i18n.set_language("system")


def test_copy_worker_refuses_before_executing_when_space_shrank(
    qapp, card: Path, tmp_path: Path, store, monkeypatch: pytest.MonkeyPatch
) -> None:  # noqa: ANN001
    """D43: if space vanished after the plan, the worker fails with the same
    explicit warning and never calls execute_copy (no pretend progress)."""
    import mediaingest.app.window as window_mod

    monkeypatch.setattr(window_mod, "check_free_space", lambda _root, _needed: (False, 1))
    called = {"execute": False}

    def fake_execute(plan, **kwargs: object) -> CopySummary:
        called["execute"] = True
        return CopySummary()

    monkeypatch.setattr(window_mod, "execute_copy", fake_execute)
    root = tmp_path / "shoot"
    root.mkdir()
    window = MainWindow(GuiSettings(language="ru", card_autodetect=False), store=store, root_dir=str(root))
    window._card_edit.setText(str(card))
    window._on_copy()  # programmatic press — the worker preflight must refuse
    _pump_worker(qapp, window._worker)
    assert called["execute"] is False
    assert window._status.text().startswith("Не хватает места: нужно ")
    assert not (root / LEDGER_NAME).exists()
    window.close()
    i18n.set_language("system")


def test_auto_detect_is_off_by_default_and_disables_picker(
    qapp, store, monkeypatch: pytest.MonkeyPatch
) -> None:  # noqa: ANN001
    """D49 (owner): auto-detection is OFF by default; ON disables the source
    picker and persists the choice, OFF restores it."""
    started: list[int] = []
    stopped: list[int] = []
    monkeypatch.setattr(MainWindow, "_start_watcher", lambda self: started.append(1))
    monkeypatch.setattr(MainWindow, "_stop_watcher", lambda self: stopped.append(1))

    window = MainWindow(GuiSettings(language="ru"), store=store)
    assert window._auto_detect.isChecked() is False
    assert window._card_edit.isEnabled() and window._card_pick.isEnabled()

    window._auto_detect.setChecked(True)
    assert window._settings.card_autodetect is True
    assert bool(store.value("options/card_autodetect", False, type=bool)) is True
    assert not window._card_edit.isEnabled()
    assert not window._card_pick.isEnabled()
    assert window._status.text() == "Ожидание карты памяти…"
    assert started == [1]

    window._auto_detect.setChecked(False)
    assert window._settings.card_autodetect is False
    assert window._card_edit.isEnabled() and window._card_pick.isEnabled()
    assert stopped == [1]
    window.close()
    i18n.set_language("system")


def test_auto_detect_offers_one_compact_dialog_per_card(
    qapp, tmp_path: Path, store, monkeypatch: pytest.MonkeyPatch
) -> None:  # noqa: ANN001
    """D49: two cards inserted together → two dialogs, each with only the
    card name and «Отмена» (no Scan/Copy buttons)."""
    from mediaingest.app.watcher_gui import CardOfferDialog

    monkeypatch.setattr(MainWindow, "_start_watcher", lambda self: None)
    monkeypatch.setattr(MainWindow, "_stop_watcher", lambda self: None)
    card_a = tmp_path / "CARD_A"
    card_b = tmp_path / "CARD_B"
    for card in (card_a, card_b):
        card.mkdir()
        (card / "clip.MP4").write_bytes(make_dji_mp4_bytes(serial="SN001"))

    window = MainWindow(GuiSettings(language="ru", card_autodetect=True), store=store)
    window._on_volume_offered(str(card_a), "card", ["тест"])
    window._on_volume_offered(str(card_b), "card", ["тест"])

    dialog = window._dialog
    assert isinstance(dialog, CardOfferDialog)
    assert Path(dialog.mount).name == "CARD_A"
    assert dialog._name_btn.text() == "CARD_A"
    assert dialog._cancel_btn.text() == "Отмена"
    assert not hasattr(dialog, "_copy_btn")  # compact: name / cancel only
    assert window._queue == [(str(card_b), "card", ["тест"])]

    window._close_dialog_next()  # cancel A → B is offered next
    assert window._dialog is not None
    assert Path(window._dialog.mount).name == "CARD_B"
    window._close_dialog_next()
    assert window._dialog is None and window._queue == []
    window.close()
    i18n.set_language("system")


def test_auto_detect_card_name_becomes_source(
    qapp, tmp_path: Path, store, monkeypatch: pytest.MonkeyPatch
) -> None:  # noqa: ANN001
    """D49: pressing the card name makes it the source and builds the plan."""
    card = tmp_path / "CARDE"
    card.mkdir()
    (card / "DJI_0001.MP4").write_bytes(make_dji_mp4_bytes(serial="SN001"))

    monkeypatch.setattr(MainWindow, "_start_watcher", lambda self: None)
    monkeypatch.setattr(MainWindow, "_stop_watcher", lambda self: None)
    window = MainWindow(GuiSettings(language="ru", card_autodetect=True), store=store)
    window._on_volume_offered(str(card), "card", [])
    window._dialog.chosen.emit()
    assert window._card_edit.text() == str(card)
    assert window._dialog is None
    _pump_worker(qapp, window._worker)
    assert window._table.rowCount() == 1
    window.close()
    i18n.set_language("system")


def test_eject_card_shows_confirmation(qapp, store, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    """D49: «Извлечь карту» ejects the offered card and says so; failure is
    reported honestly and the dialog stays."""
    import mediaingest.app.window as window_mod

    monkeypatch.setattr(MainWindow, "_start_watcher", lambda self: None)
    monkeypatch.setattr(MainWindow, "_stop_watcher", lambda self: None)
    calls: list[str] = []

    def fake_eject(mount: Path, **kwargs: object) -> tuple[bool, str]:
        calls.append(str(mount))
        return True, ""

    monkeypatch.setattr(window_mod, "eject_volume", fake_eject)
    window = MainWindow(GuiSettings(language="ru", card_autodetect=True), store=store)
    window._on_volume_offered("/Volumes/CARDX", "card", [])
    assert window._eject_btn.isEnabled()
    window._on_eject()
    assert calls == ["/Volumes/CARDX"]
    assert window._status.text() == "Карта «CARDX» извлечена"
    assert window._dialog is None

    monkeypatch.setattr(window_mod, "eject_volume", lambda mount, **kw: (False, "volume is busy"))
    window._on_volume_offered("/Volumes/CARDY", "card", [])
    window._on_eject()
    assert window._status.text() == "Не удалось извлечь карту «CARDY»: volume is busy"
    assert window._dialog is not None and Path(window._dialog.mount).name == "CARDY"
    window.close()
    i18n.set_language("system")


def test_eject_button_disabled_without_mounted_source(qapp, tmp_path: Path, store) -> None:  # noqa: ANN001
    """A regular folder source is not a volume — nothing to eject."""
    folder = tmp_path / "plain"
    folder.mkdir()
    window = MainWindow(GuiSettings(language="ru"), store=store)
    window._card_edit.setText(str(folder))
    window._update_flow_state()
    assert not window._eject_btn.isEnabled()
    window.close()
    i18n.set_language("system")


def test_volume_removed_closes_dialog_and_confirms(qapp, store, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    """D49: a pulled/ejected card closes its offer and is reported as ejected."""
    monkeypatch.setattr(MainWindow, "_start_watcher", lambda self: None)
    monkeypatch.setattr(MainWindow, "_stop_watcher", lambda self: None)
    window = MainWindow(GuiSettings(language="ru", card_autodetect=True), store=store)
    window._on_volume_offered("/Volumes/CARDZ", "card", [])
    assert window._dialog is not None
    window._on_volume_removed("/Volumes/CARDZ")
    assert window._dialog is None
    assert window._status.text() == "Карта «CARDZ» извлечена"
    window.close()
    i18n.set_language("system")
