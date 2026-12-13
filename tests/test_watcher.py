"""Watcher M3: volume classification (live-data tables) + dialog queue logic."""

from __future__ import annotations

from pathlib import Path

import pytest

from mediaingest.app.watcher_gui import WatcherThread, media_file_count
from mediaingest.watcher import VolumeInfo, classify_volume, poll_volumes, read_volume_info

from .conftest import make_dji_mp4_bytes


def _cfexpress_a() -> VolumeInfo:
    """Live Q4 data: Sony CFexpress Type A 320 GB in a USB reader."""
    return VolumeInfo(
        name="Untitled",
        mount=Path("/Volumes/Untitled"),
        bus_protocol="USB",
        filesystem="exfat",
        ejectable=True,
        internal=False,
        total_size=320_005_996_544,
        root_dirs=["AVF_INFO", "M4ROOT", "PRIVATE", "SONY"],
    )


def _wd_ssd() -> VolumeInfo:
    return VolumeInfo(
        name="WD4TB",
        mount=Path("/Volumes/WD4TB"),
        bus_protocol="PCI-Express",
        filesystem="apfs",
        ejectable=True,
        internal=False,
        total_size=4_000_577_273_856,
        root_dirs=["2026.11.21", "2026.10.23", "project"],
    )


def _builtin_sd() -> VolumeInfo:
    """Live: built-in MacBook SD slot reports Internal=true — still a card."""
    return VolumeInfo(
        name="LUMIX",
        mount=Path("/Volumes/LUMIX"),
        bus_protocol="Secure Digital",
        filesystem="exfat",
        ejectable=True,
        internal=True,
        total_size=256_003_801_088,
        root_dirs=["DCIM", "PRIVATE", "System Volume Information"],
    )


def _system_volume() -> VolumeInfo:
    return VolumeInfo(
        name="MacOS 27",
        mount=Path("/Volumes/MacOS 27"),
        bus_protocol="Apple Fabric",
        filesystem="apfs",
        ejectable=False,
        internal=True,
        total_size=900_000_000_000,
        root_dirs=["private", "usr", "System"],
    )


@pytest.mark.parametrize(
    ("info", "expected"),
    [
        (_cfexpress_a(), "card"),
        (_wd_ssd(), "ignore"),
        (_builtin_sd(), "card"),
        (_system_volume(), "ignore"),
    ],
)
def test_classify_live_tables(info: VolumeInfo, expected: str) -> None:
    verdict, reasons = classify_volume(info)
    assert verdict == expected, reasons


def test_classify_ask_on_tie() -> None:
    """Mixed signals of equal strength → ask, never silent copy."""
    info = VolumeInfo(
        name="WeirdCard",
        mount=Path("/Volumes/WeirdCard"),
        filesystem="exfat",  # not in CARD_FILESYSTEMS check? exfat IS card → +1
        ejectable=False,
        internal=True,
        root_dirs=["DCIM"],
    )
    # card: dirs 2 + fs 1 = 3, against: internal 2 → card wins…
    verdict, _ = classify_volume(info)
    assert verdict == "card"
    # exact tie: dirs only vs internal, no fs/ejectable/noise voices
    info.filesystem = "ntfs"
    verdict, reasons = classify_volume(info)
    assert verdict == "ask", reasons


def test_override_lists() -> None:
    verdict, _ = classify_volume(_wd_ssd(), always_ask={"wd4tb"})
    assert verdict == "ask"
    verdict, _ = classify_volume(_cfexpress_a(), never={"untitled"})
    assert verdict == "ignore"


def test_read_volume_info_live_smoke() -> None:
    """Real diskutil on this machine (read-only): root_dirs are listed."""
    info = read_volume_info("/Volumes")
    assert info.name == "Volumes" or info.root_dirs == []


def test_poll_with_fake_reader(tmp_path: Path) -> None:
    (tmp_path / "CFexpress").mkdir()
    (tmp_path / "SomeDisk").mkdir()
    (tmp_path / ".hidden").mkdir()

    def fake_reader(mount: Path) -> VolumeInfo:
        if mount.name == "CFexpress":
            return _cfexpress_a()
        return VolumeInfo(name=mount.name, mount=mount, filesystem="apfs", internal=True)

    results = poll_volumes(tmp_path, info_reader=fake_reader)
    assert [mount.name for mount, _, _ in results] == ["CFexpress"]


def test_media_file_count_and_empty(tmp_path: Path) -> None:
    card = tmp_path / "card"
    card.mkdir()
    (card / "._junk.MP4").write_bytes(b"x")
    (card / "clip.MP4").write_bytes(make_dji_mp4_bytes())
    (card / "notes.txt").write_text("x")
    assert media_file_count(card) == 1  # AppleDouble junk excluded, txt not media
    assert media_file_count(tmp_path / "empty") == 0


def test_watcher_thread_skips_empty_and_never(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Offered only for non-empty card volumes; never-list silences."""
    card = tmp_path / "CARDFULL"
    card.mkdir()
    (card / "clip.MP4").write_bytes(make_dji_mp4_bytes())
    empty = tmp_path / "CARDEMPTY"
    empty.mkdir()
    nevered = tmp_path / "NEVERED"
    nevered.mkdir()
    (nevered / "clip.MP4").write_bytes(make_dji_mp4_bytes())

    offers: list[str] = []
    thread = WatcherThread(mount_root=str(tmp_path))
    thread.volume_offered.connect(lambda mount, verdict, reasons: offers.append(mount))
    never = {"nevered"}

    def fake_classify(mount: Path) -> tuple[str, list[str]]:
        info = VolumeInfo(name=mount.name, mount=mount, filesystem="exfat", ejectable=True)
        return classify_volume(info, never=never)

    monkeypatch.setattr(thread, "_classify", fake_classify)
    thread._poll_once()  # one pass; run() loops _poll_once() every 1.5 s

    # already-connected volumes are offered at startup too (owner request)
    assert any(mount.endswith("CARDFULL") for mount in offers)
    assert not any("CARDEMPTY" in m for m in offers)
    assert not any("NEVERED" in m for m in offers)


def test_eject_volume_reports_success_and_failure() -> None:
    """D49: eject is `diskutil eject`; the caller gets (ok, reason)."""
    from mediaingest.watcher import eject_volume

    class _Ok:
        returncode = 0
        stdout = ""
        stderr = ""

    assert eject_volume("/Volumes/CARD", runner=lambda *a, **k: _Ok()) == (True, "")

    class _Busy:
        returncode = 1
        stdout = ""
        stderr = "Unable to unmount volume for repair\nmore"

    ok, reason = eject_volume("/Volumes/CARD", runner=lambda *a, **k: _Busy())
    assert ok is False
    assert reason == "Unable to unmount volume for repair"

    def _boom(*args: object, **kwargs: object) -> None:
        raise OSError("diskutil missing")

    ok, reason = eject_volume("/Volumes/CARD", runner=_boom)
    assert ok is False
    assert "diskutil missing" in reason
