#!/usr/bin/env python3
"""Offscreen window screenshots (synthetic card, no real media) → docs/mockups/."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from mediaingest.app.settings import GuiSettings  # noqa: E402
from mediaingest.app.theme import apply_theme  # noqa: E402
from mediaingest.app.window import MainWindow  # noqa: E402
from tests.conftest import make_dji_mp4_bytes, make_wav_bytes  # noqa: E402


def main() -> int:
    app = QApplication(sys.argv)
    apply_theme(app)
    out = ROOT / "docs" / "mockups"
    out.mkdir(parents=True, exist_ok=True)
    for lang in ("ru", "en"):
        work = Path(tempfile.mkdtemp(prefix="steadycard-capture-"))
        card, root = work / "POCKET_A", work / "2026.12.23 Wedding"
        card.mkdir()
        root.mkdir()
        for number in range(1, 8):
            serial = "ANHXP7B002CM9X2" if number < 5 else "ANHXP7B002CM9Y7"
            (card / f"DJI_{number:04d}.MP4").write_bytes(make_dji_mp4_bytes(serial=serial))
        for number in (1, 2):
            data = make_wav_bytes(channels=6, bits=32, bwf=True, orig_date="2026-12-23")
            (card / f"REC_{number:04d}.WAV").write_bytes(data)
        store = QSettings(str(work / "settings.ini"), QSettings.Format.IniFormat)
        window = MainWindow(GuiSettings(language=lang), store=store)
        window.show()

        def shot(name: str, window: MainWindow = window, lang: str = lang) -> None:
            while window._worker is not None and window._worker.isRunning():
                app.processEvents()
                window._worker.wait(20)
            for _ in range(4):
                app.processEvents()
            window.grab().save(str(out / f"app_v1_0_{name}{'' if lang == 'ru' else '_en'}.png"))

        shot("idle")
        window._card_edit.setText(str(card))
        window._on_scan()
        shot("plan")
        window._choose_root(root)
        shot("ready")
        window._on_copy()
        shot("done")
        window._settings_toggle.click()
        shot("settings")
        window._settings.donate_thanked = True
        window.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
