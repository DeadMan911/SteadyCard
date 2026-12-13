"""Folder naming contract v2 (D9): owner-style segments, numbering, grouping."""

from __future__ import annotations

from pathlib import Path

import pytest

from mediaingest.naming import (
    DeviceKey,
    FileProfile,
    MediaKind,
    assign_numbers,
    device_identity,
    folder_name,
    gamma_short_token,
    group_key,
    is_proxy_file,
    model_token,
    plan_folders,
    proxy_master_stems,
    proxy_original_stem,
    resolution_class,
    sanitize_component,
)

FX3 = DeviceKey(role="cam", vendor="Sony", model="FX3", serial="SN001")
FX3_B = DeviceKey(role="cam", vendor="Sony", model="FX3", serial="SN002")
A7S3 = DeviceKey(role="cam", vendor="Sony", model="ILME-A7S3", serial="SN010")
H6 = DeviceKey(role="rec", vendor="Zoom", model="Zoom H6")
F3 = DeviceKey(role="rec", vendor="Zoom", model="Zoom F3")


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
        (None, 2160, "unknown"),
        (3840, None, "unknown"),
        (0, 0, "unknown"),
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


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("S-Log3", "slog3"),
        ("S-Log3.Cine", "slog3cine"),
        ("S-Log2", "slog2"),
        ("V-Log", "vlog"),
        ("D-Log", "dlog"),
        ("D-Log M", "dlogm"),
        ("D-Log2", "dlog2"),
        ("D-Cinelike", "dcinelike"),
        ("Rec.2100 HLG", "hlg"),
        ("PQ", "pq"),
        ("Rec.709", "rec709"),
        (None, "unknown"),
        ("", "unknown"),
        ("Some New Gamma", "somenewgamma"),  # proven but unmapped → generic slug
    ],
)
def test_gamma_short_token(label: str | None, expected: str) -> None:
    assert gamma_short_token(label) == expected


def test_model_token() -> None:
    assert model_token("FX3") == "fx3"
    assert model_token("ILME-A7S3") == "ilmea7s3"
    assert model_token("Zoom F3") == "f3"  # live alias 2026-12-10: ZOOM prefix stripped
    assert model_token(None) == "unknown"
    assert model_token("///") == "unknown"


def test_model_token_sony_marketing_aliases() -> None:
    """Live-verified 2026-12-10 (owner's XAVC-S card): ILCE-7SM3 → a7s3."""
    assert model_token("ILCE-7SM3") == "a7s3"
    assert model_token("ILME-FX3") == "fx3"
    assert model_token("ILME-FX30") == "fx30"
    assert model_token("ILCE-7SM4") == "a7s4"  # same deterministic pattern
    assert model_token("Pocket 4P") == "pocket4p"  # non-Sony untouched


def test_model_token_vendor_prefix_aliases() -> None:
    """Live-verified 2026-12-10: ZOOM F3 → f3 (recorder card), DC-GH7 → gh7."""
    assert model_token("ZOOM F3") == "f3"
    assert model_token("DC-GH7") == "gh7"
    assert model_token("DC-S5M2") == "s5m2"


def test_model_token_bmd_alias_d15() -> None:
    """D15 (owner): BMPCC 4K → bmpcc4k; «pocket4k» rejected (DJI Osmo Pocket)."""
    assert model_token("Blackmagic Pocket Cinema Camera 4K") == "bmpcc4k"
    assert model_token("Blackmagic Pocket Cinema Camera 6K Pro") == "bmpcc6kpro"
    assert model_token("Blackmagic URSA Mini Pro 12K") == "blackmagicursaminipro12k"  # pattern-free


def test_gamma_short_token_bmd_d15() -> None:
    """D15: BMD gamma wording → short tokens (live BMPCC 4K archive)."""
    assert gamma_short_token("Blackmagic Design Film Gen 5") == "bmdfilm5"
    assert gamma_short_token("Blackmagic Design Video") == "bmdvideo"
    assert gamma_short_token("Blackmagic Design Film") == "bmdfilm"


# ---- D9 rendering (owner hand-style, live archive /Volumes/Sources/!2026) --


def test_video_folder_name() -> None:
    assert folder_name(_video(), 1) == "cam1 fx3 slog3 4K"


def test_video_folder_name_has_no_channels_suffix() -> None:
    """Owner decision: channels stay in plan/ledger/report, not in the name."""
    assert folder_name(_video(channels=4), 1) == "cam1 fx3 slog3 4K"
    assert folder_name(_video(channels=None), 1) == "cam1 fx3 slog3 4K"


def test_audio_folder_name_uses_bit_depth() -> None:
    assert folder_name(_audio(device=F3), 1) == "rec1 f3 32bit"


def test_unknowns_render_as_unknown_token() -> None:
    profile = _video(gamma=None, width=None, height=None, channels=None)
    assert folder_name(profile, 3) == "cam3 fx3 unknown unknown"
    audio = _audio(bit_depth=None, channels=None)
    assert folder_name(audio, 2) == "rec2 h6 unknown"


def test_unknown_kind_uses_dev_prefix() -> None:
    profile = FileProfile(
        path=Path("mystery.bin"),
        device=DeviceKey(role="dev", vendor=None, model=""),
        kind=MediaKind.UNKNOWN,
    )
    assert folder_name(profile, 1) == "dev1 unknown unknown unknown"


def test_numbering_follows_first_appearance() -> None:
    profiles = [_video("a.mp4"), _video("b.mp4", device=FX3_B), _video("c.mp4")]
    numbers = assign_numbers(profiles)
    assert numbers[FX3] == 1
    assert numbers[FX3_B] == 2


def test_same_model_different_serials_get_different_folders() -> None:
    profiles = [_video("a.mp4"), _video("b.mp4", device=FX3_B)]
    folders = plan_folders(profiles)
    names = set(folders.values())
    assert names == {"cam1 fx3 slog3 4K", "cam2 fx3 slog3 4K"}


def test_grouping_same_profile_same_folder() -> None:
    profiles = [
        _video("a.mp4"),
        _video("b.mp4", device=A7S3),
        _video("c.mp4", gamma="Rec.709", width=1920, height=1080),
    ]
    folders = plan_folders(profiles)
    assert len(folders) == 3
    assert folders[group_key(profiles[0])] == "cam1 fx3 slog3 4K"
    assert folders[group_key(profiles[1])] == "cam2 ilmea7s3 slog3 4K"
    # same device, different profile slot → neighboring folder, same number
    assert folders[group_key(profiles[2])] == "cam1 fx3 rec709 FullHD"


def test_audio_grouping_by_bit_depth_and_channels() -> None:
    profiles = [_audio("a.wav"), _audio("b.wav"), _audio("c.wav", bit_depth=24)]
    folders = plan_folders(profiles)
    assert len(folders) == 2
    assert folders[group_key(profiles[0])] == "rec1 h6 32bit"
    assert folders[group_key(profiles[2])] == "rec1 h6 24bit"


def test_different_channel_groups_render_same_name() -> None:
    """Audio slot stays in the key; D9 renders identical names for both."""
    profiles = [_video("a.mp4", channels=2), _video("b.mp4", channels=4)]
    folders = plan_folders(profiles)
    assert len(folders) == 2
    assert folders[group_key(profiles[0])] == folders[group_key(profiles[1])]


def test_d50_new_model_takes_next_free_number() -> None:
    """D50 (owner, 2026-12-13): destination folders form one camera
    sequence — a new camera of another model takes cam2, not cam1."""
    profiles = [_video("a.mp4", device=A7S3)]
    folders = plan_folders(
        profiles,
        existing={("cam", "fx3 slog3 4K"): {1}},
        identity_numbers={device_identity(FX3): 1},
    )
    assert folders == {group_key(profiles[0]): "cam2 ilmea7s3 slog3 4K"}


def test_d50_known_camera_reuses_ledger_identity_number() -> None:
    """D50: the same camera on another card keeps the number the ledger
    recorded for its identity (here proven by serial)."""
    profiles = [_video("a.mp4", device=FX3)]
    identity = device_identity(FX3)
    folders = plan_folders(
        profiles,
        existing={("cam", "fx3 slog3 4K"): {1, 3}},
        identity_numbers={identity: 3},
    )
    assert folders == {group_key(profiles[0]): "cam3 fx3 slog3 4K"}


def test_d50_legacy_destination_is_never_renumbered() -> None:
    """D50: a destination with no recorded body identities (pre-D41 layout
    or a lost ledger) keeps its plain first-appearance numbering."""
    profiles = [_video("a.mp4"), _video("b.mp4", device=FX3_B)]
    folders = plan_folders(profiles, existing={("cam", "fx3 slog3 4K"): {2, 3}})
    assert folders == {
        group_key(profiles[0]): "cam1 fx3 slog3 4K",
        group_key(profiles[1]): "cam2 fx3 slog3 4K",
    }


# ---- D51 proxy conventions (official sources, 2026-12-13) -------------------


@pytest.mark.parametrize(
    ("proxy", "master_stem"),
    [
        # Sony: SUB/Sub folder + S<NN> tail (live XAVC-S; BRC-AM7 S03, VENICE S02)
        ("/card/PRIVATE/M4ROOT/SUB/Air9471S03.MP4", "Air9471"),
        ("/card/PRIVATE/XDROOT/SUB/C0001S02.MP4", "C0001"),
        # Canon: "_Proxy" appended to the master stem (EOS R5 II / C400 / C80)
        ("/card/DCIM/100CANON/MVI_1234_Proxy.MP4", "MVI_1234"),
        # Panasonic P2: CONTENTS/PROXY folder
        ("/card/CONTENTS/PROXY/0001AB.MP4", "0001AB"),
        # Panasonic Lumix: xxx_PRXY folder on the other card (DC-GH7 manual)
        ("/card/DCIM/100_PRXY/P1000001.MP4", "P1000001"),
        ("/card/DCIM/100S/P1000001.MP4", "P1000001"),
        # GoPro: .LRV low-res proxy, same stem
        ("/card/DCIM/100GOPRO/GX010001.LRV", "GX010001"),
        # DJI: .LRF preview, same stem (D19)
        ("/card/DCIM/DJI_0001.LRF", "DJI_0001"),
        # Blackmagic: camera proxy .m4v (URSA Cine production guide)
        ("/card/Proxy/A001_0101.m4v", "A001_0101"),
        # Blackmagic Proxy Generator: .mov (ProRes) / .mp4 (H.264) in Proxy
        ("/card/Proxy/A001_0101.mov", "A001_0101"),
        ("/card/Proxy/A001_0101.mp4", "A001_0101"),
        # Insta360: LRV_ preview maps onto the VID_ master (lens digit differs)
        ("/card/DCIM/LRV_20250719_131555_01_012.lrv", "VID_20250719_131555_00_012"),
        ("/card/DCIM/LRV_20250719_131555_11_012.lrv", "VID_20250719_131555_10_012"),
    ],
)
def test_d51_proxy_conventions(proxy: str, master_stem: str) -> None:
    """Every officially documented proxy marker is a proxy and points to its
    master stem; the proxies of the same take never become separate cameras."""
    path = Path(proxy)
    assert is_proxy_file(path)
    assert proxy_original_stem(path) == master_stem


def test_d51_masters_and_thumbnails_are_not_proxies() -> None:
    for master in (
        "/card/PRIVATE/M4ROOT/CLIP/Air9471.MP4",
        "/card/DCIM/100CANON/MVI_1234.MP4",
        "/card/DCIM/100GOPRO/GX010001.MP4",
        "/card/DCIM/VID_20250719_131555_00_012.insv",
    ):
        assert not is_proxy_file(Path(master))


def test_d51_nikon_same_name_proxy_needs_supported_mov_master() -> None:
    """Nikon proxy .MP4 takes the master stem (official Z8 manual).  Only a
    .MOV master is used: .NEV masters are not ingested, so their .MP4 must
    stay a master instead of silently disappearing from the plan."""
    proxy = Path("/card/DCIM/Z8_0001.MP4")
    assert is_proxy_file(proxy, {".mp4", ".mov"})
    assert not is_proxy_file(proxy, {".mp4", ".nev"})
    assert not is_proxy_file(proxy, {".mp4", ".xml"})
    # Blackmagic .m4v is a proxy only in a Proxy folder or beside the .braw.
    assert is_proxy_file(Path("/card/Proxy/A001.m4v"))
    assert is_proxy_file(Path("/card/A001.m4v"), {".m4v", ".braw"})
    assert not is_proxy_file(Path("/card/A001.m4v"), {".m4v"})
    # Blackmagic Proxy Generator also writes .mov (ProRes) / .mp4 (H.264)
    # next to the .braw master: same stem, same-folder rule.
    assert is_proxy_file(Path("/card/A001.mov"), {".braw", ".mov"})
    assert is_proxy_file(Path("/card/A001.mp4"), {".braw", ".mp4"})
    assert not is_proxy_file(Path("/card/A001.mov"), {".mov"})


def test_d51_gopro_chaptered_preview_maps_to_gx_gh() -> None:
    """GoPro chapters the preview as ``GL`` while the master is ``GX`` (H.264)
    or ``GH`` (HEVC) — Kdenlive's open-source ``externalproxies.rc`` lists the
    same pairs; community sources agree."""
    assert proxy_master_stems(Path("/card/DCIM/100GOPRO/GL010001.LRV")) == (
        "GX010001",
        "GH010001",
        "GL010001",
    )
    assert proxy_original_stem(Path("GL010001.LRV")) == "GX010001"
    # Non-chaptered clips keep the stem.
    assert proxy_master_stems(Path("GOPR0001.LRV")) == ("GOPR0001",)


def test_d51_insta360_pro_preview_maps_to_pro_master() -> None:
    """Insta360 AcePro writes ``PRO_LRV_…`` for the preview of ``PRO_VID_…``
    (Kdenlive ``externalproxies.rc``); regular clips use ``LRV_…``/``VID_…``."""
    path = Path("PRO_LRV_20250719_131555_01_012.lrv")
    assert proxy_original_stem(path) == "PRO_VID_20250719_131555_00_012"
    assert proxy_master_stems(path)[-1] == "PRO_LRV_20250719_131555_01_012"
