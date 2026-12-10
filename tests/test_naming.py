"""Folder naming contract: classes, segments, numbering, grouping."""

from __future__ import annotations

from pathlib import Path

import pytest

from mediaingest.naming import (
    DeviceKey,
    FileProfile,
    MediaKind,
    assign_numbers,
    folder_name,
    group_key,
    plan_folders,
    resolution_class,
    sanitize_component,
)

FX3 = DeviceKey(role="cam", vendor="Sony", model="FX3", serial="SN001")
FX3_B = DeviceKey(role="cam", vendor="Sony", model="FX3", serial="SN002")
H6 = DeviceKey(role="rec", vendor="Zoom", model="Zoom H6")


def _video(
    name: str = "C0001.mp4",
    device: DeviceKey = FX3,
    gamma: str | None = "S-Log3",
    width: int | None = 3840,
    height: int | None = 2160,
    channels: int | None = 2,
) -> FileProfile:
    return FileProfile(
        path=Path(name),
        device=device,
        kind=MediaKind.VIDEO,
        gamma_label=gamma,
        width=width,
        height=height,
        audio_channels=channels,
    )


def _audio(
    name: str = "REC0001.wav",
    device: DeviceKey = H6,
    bit_depth: int | None = 32,
    channels: int | None = 6,
) -> FileProfile:
    return FileProfile(
        path=Path(name),
        device=device,
        kind=MediaKind.AUDIO,
        audio_bit_depth=bit_depth,
        audio_channels=channels,
    )


@pytest.mark.parametrize(
    ("width", "height", "expected"),
    [
        (7680, 4320, "8K"),
        (3840, 2160, "4K"),
        (2160, 3840, "4K"),  # vertical: long edge decides
        (1920, 1080, "FullHD"),
        (1080, 1920, "FullHD"),  # vertical FHD
        (1280, 720, "HD"),
        (720, 480, "SD"),
        (None, 2160, "unknown-res"),
        (3840, None, "unknown-res"),
        (0, 0, "unknown-res"),
    ],
)
def test_resolution_class(width: int | None, height: int | None, expected: str) -> None:
    assert resolution_class(width, height) == expected


def test_sanitize_component() -> None:
    assert sanitize_component("FX3", fallback="Unknown") == "FX3"
    assert sanitize_component("  a/b:c  ", fallback="Unknown") == "a_b_c"
    assert sanitize_component("dir...", fallback="Unknown") == "dir"
    assert sanitize_component(None, fallback="Unknown") == "Unknown"
    assert sanitize_component("   ", fallback="Unknown") == "Unknown"
    assert sanitize_component("Zoom  H6", fallback="Unknown") == "Zoom H6"


def test_video_folder_name() -> None:
    assert folder_name(_video(), 1) == "cam_01_FX3 - S-Log3 - 4K - 2ch"


def test_audio_folder_name_uses_bit_depth() -> None:
    assert folder_name(_audio(), 1) == "rec_01_Zoom H6 - 32bit - 6ch"


def test_unknowns_stay_unknown() -> None:
    profile = _video(gamma=None, width=None, height=None, channels=None)
    assert folder_name(profile, 3) == "cam_03_FX3 - unknown-gamma - unknown-res - unknown-ch"
    audio = _audio(bit_depth=None, channels=None)
    assert folder_name(audio, 2) == "rec_02_Zoom H6 - unknown-bitdepth - unknown-ch"


def test_unknown_kind_uses_dev_prefix() -> None:
    profile = FileProfile(
        path=Path("mystery.bin"),
        device=DeviceKey(role="dev", vendor=None, model=""),
        kind=MediaKind.UNKNOWN,
    )
    assert folder_name(profile, 1) == "dev_01_Unknown - unknown-gamma - unknown-res - unknown-ch"


def test_numbering_follows_first_appearance() -> None:
    profiles = [_video("a.mp4"), _video("b.mp4", device=FX3_B), _video("c.mp4")]
    numbers = assign_numbers(profiles)
    assert numbers[FX3] == 1
    assert numbers[FX3_B] == 2


def test_same_model_different_serials_get_different_folders() -> None:
    profiles = [_video("a.mp4"), _video("b.mp4", device=FX3_B)]
    folders = plan_folders(profiles)
    names = set(folders.values())
    assert names == {"cam_01_FX3 - S-Log3 - 4K - 2ch", "cam_02_FX3 - S-Log3 - 4K - 2ch"}


def test_grouping_same_profile_same_folder() -> None:
    profiles = [_video("a.mp4"), _video("b.mp4"), _video("c.mp4", gamma="Rec.709", width=1920, height=1080)]
    folders = plan_folders(profiles)
    assert len(folders) == 2
    assert folders[group_key(profiles[0])] == "cam_01_FX3 - S-Log3 - 4K - 2ch"
    assert folders[group_key(profiles[2])] == "cam_01_FX3 - Rec.709 - FullHD - 2ch"


def test_audio_grouping_by_bit_depth_and_channels() -> None:
    profiles = [_audio("a.wav"), _audio("b.wav"), _audio("c.wav", bit_depth=24)]
    folders = plan_folders(profiles)
    assert len(folders) == 2
    assert folders[group_key(profiles[0])] == "rec_01_Zoom H6 - 32bit - 6ch"
