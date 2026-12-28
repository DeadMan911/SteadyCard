"""D34: per-build numbers — counter allocation, newest-build discovery."""

from __future__ import annotations

import importlib.util
import plistlib
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, filename: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / filename)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _counter(root: Path) -> int:
    return int((root / "tools" / "build_number.txt").read_text(encoding="utf-8").strip())


def test_next_build_number_increments_and_persists(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    build_app = _load("build_app_tool", "build_app.py")
    monkeypatch.setattr(build_app, "ROOT", tmp_path)
    monkeypatch.delenv("STEADYCARD_BUILD_NUMBER", raising=False)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "build_number.txt").write_text("59\n", encoding="utf-8")

    assert build_app.next_build_number("0.1.0-dev") == 59
    assert _counter(tmp_path) == 60  # stored value is the NEXT number to use
    assert build_app.next_build_number("0.1.0-dev") == 60
    assert _counter(tmp_path) == 61


def test_next_build_number_never_reuses_existing_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    build_app = _load("build_app_tool", "build_app.py")
    monkeypatch.setattr(build_app, "ROOT", tmp_path)
    monkeypatch.delenv("STEADYCARD_BUILD_NUMBER", raising=False)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "build_number.txt").write_text("59\n", encoding="utf-8")
    # a lost counter writeback must not resurrect b63 (folder scan wins)
    (tmp_path / "tools" / "builds" / "v0.1.0-dev+b63" / "SteadyCard.app").mkdir(parents=True)

    assert build_app.next_build_number("0.1.0-dev") == 64


def test_next_build_number_env_override_never_lowers_counter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    build_app = _load("build_app_tool", "build_app.py")
    monkeypatch.setattr(build_app, "ROOT", tmp_path)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "build_number.txt").write_text("59\n", encoding="utf-8")
    monkeypatch.setenv("STEADYCARD_BUILD_NUMBER", "7")

    assert build_app.next_build_number("0.1.0-dev") == 7
    assert _counter(tmp_path) == 59


def _make_app(builds: Path, dirname: str, build: str) -> Path:
    app = builds / dirname / "SteadyCard.app"
    contents = app / "Contents"
    contents.mkdir(parents=True)
    (contents / "Info.plist").write_bytes(
        plistlib.dumps({"CFBundleVersion": build, "CFBundleShortVersionString": "0.1.0-dev"})
    )
    return builds / dirname


def test_find_build_picks_newest_and_reads_bundle_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    build_dmg = _load("build_dmg_tool", "build_dmg.py")
    monkeypatch.setattr(build_dmg, "ROOT", tmp_path)
    builds = tmp_path / "tools" / "builds"
    _make_app(builds, "v0.1.0-dev+b59", "59")
    newest = _make_app(builds, "v0.1.0-dev+b61", "61")
    _make_app(builds, "v0.1.0-dev", "0.1.0-dev")  # legacy folder, must lose

    found = build_dmg.find_build("0.1.0-dev", None)
    assert found == newest
    assert build_dmg.bundle_build(found / "SteadyCard.app") == "61"
    assert build_dmg.display_version("0.1.0-dev", "61") == "0.1.0-dev+b61"
    assert build_dmg.folder_build(found) == "61"


def test_display_version_without_distinct_build() -> None:
    build_dmg = _load("build_dmg_tool", "build_dmg.py")
    assert build_dmg.display_version("0.1.0-dev", "") == "0.1.0-dev"
    assert build_dmg.display_version("0.1.0-dev", "0.1.0-dev") == "0.1.0-dev"


def test_dmg_branded_layout_contract() -> None:
    """D57: the DMG is packaged like SteadyTakes — background, 900x680
    Finder window, 160 pt icons and the bilingual guide below the arrow."""
    build_dmg = _load("build_dmg_tool", "build_dmg.py")
    from PIL import Image

    assert build_dmg.GUIDE_NAME == "How to install SteadyCard.html"
    assert build_dmg.WINDOW_BOUNDS == (100, 100, 1000, 780)
    assert build_dmg.ICON_SIZE == 160 and build_dmg.TEXT_SIZE == 15
    assert build_dmg.APP_POSITION == (230, 260)
    assert build_dmg.APPLICATIONS_POSITION == (670, 260)
    assert build_dmg.GUIDE_POSITION == (450, 500)
    with Image.open(build_dmg.BACKGROUND_1X) as one, Image.open(build_dmg.BACKGROUND_2X) as two:
        assert one.size == (900, 652)
        assert two.size == (1800, 1304)
    script = build_dmg.finder_layout_script("SteadyCard 1.0.1+b87")
    assert 'tell disk "SteadyCard 1.0.1+b87"' in script
    assert "set icon size of viewOptions to 160" in script
    assert "set the bounds of container window to {100, 100, 1000, 780}" in script
    assert 'item "How to install SteadyCard.html"' in script
    guide = build_dmg.GUIDE.read_text(encoding="utf-8")
    assert "{version}" in guide and "macOS 12" in guide and "SteadyCard" in guide


def test_app_version_includes_stamped_build(monkeypatch: pytest.MonkeyPatch) -> None:
    from mediaingest.app import about_dialog

    monkeypatch.setattr(about_dialog, "bundle_info", lambda: ("0.1.0-dev", "59"))
    assert about_dialog.app_version() == "0.1.0-dev+b59"
    monkeypatch.setattr(about_dialog, "bundle_info", lambda: ("0.1.0-dev", "0.1.0-dev"))
    assert about_dialog.app_version() == "0.1.0-dev"  # no duplicated suffix
