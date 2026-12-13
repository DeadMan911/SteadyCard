"""Scaffold smoke gates: version, i18n system mode, settings defaults."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from mediaingest.app import i18n
from mediaingest.app.settings import GuiSettings
from mediaingest.app.version import __version__
from mediaingest.app.window import MainWindow
from mediaingest.headers import probe_file
from mediaingest.naming import MediaKind


def test_version() -> None:
    """`version.py` is the single source; pyproject must mirror it and the
    released line is a plain x.y.z (no ``-dev`` suffix on a stable build)."""
    import re
    import tomllib

    pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
    declared = tomllib.loads(pyproject.read_text(encoding="utf-8"))["project"]["version"]
    assert __version__ == declared
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)


def test_i18n_system_mode_resolves() -> None:
    i18n.set_language("system")
    assert i18n.language() == "system"
    assert i18n.effective_language() in {"ru", "en"}
    i18n.set_language("en")
    assert i18n.t("Сканировать") == "Scan"
    assert i18n.t("строка без перевода") == "строка без перевода"
    i18n.set_language("ru")


def test_i18n_unknown_mode_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    from PySide6.QtCore import QLocale

    monkeypatch.setattr(QLocale, "system", staticmethod(lambda: QLocale("C")))
    assert i18n.resolve_language("system") == "en"
    assert i18n.resolve_language("xx") == "en"
    monkeypatch.setattr(QLocale, "system", staticmethod(lambda: QLocale("ru_RU")))
    assert i18n.resolve_language("system") == "ru"
    i18n.set_language("system")


def _store(tmp_path: Path) -> QSettings:
    return QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)


def test_settings_defaults_are_safe(tmp_path: Path) -> None:
    loaded = GuiSettings.load(_store(tmp_path))
    assert loaded.language == "system"
    GuiSettings(language="en", root_path="/tmp/shoot").save(_store(tmp_path))
    again = GuiSettings.load(_store(tmp_path))
    assert again.language == "en"
    assert again.root_path == "/tmp/shoot"


def test_probe_kinds(tmp_path: Path) -> None:
    video = probe_file(tmp_path / "C0001.mp4")
    audio = probe_file(tmp_path / "REC0001.wav")
    other = probe_file(tmp_path / "notes.txt")
    assert video.profile.kind is MediaKind.VIDEO
    assert audio.profile.kind is MediaKind.AUDIO
    assert other.profile.kind is MediaKind.UNKNOWN
    assert video.profile.gamma_label is None  # plain mp4: no proven gamma tags
    assert video.gamma_reason is not None  # unknown stays honest with a reason


def test_window_opens(qapp: QApplication) -> None:
    window = MainWindow()
    assert "SteadyCard" in window.windowTitle()
    window.close()
    i18n.set_language("system")
