"""Real probe (M1) on synthetic containers: gamma, identity, tracks, WAV."""

from __future__ import annotations

from pathlib import Path

from mediaingest.copyplan import build_plan, execute_copy
from mediaingest.headers import probe_file
from mediaingest.naming import MediaKind

from .conftest import (
    make_apple_mov_bytes,
    make_braw_bytes,
    make_canon_xf_mp4_bytes,
    make_dji_mp4_bytes,
    make_djmd_bytes,
    make_djmd_mp4_bytes,
    make_gopro_mov_bytes,
    make_insta360_v3_bytes,
    make_mp4_with_mvhd_creation,
    make_plain_mp4_bytes,
    make_sony_nrt_mp4_bytes,
    make_wav_bytes,
)


def test_dji_full_profile(tmp_path: Path) -> None:
    path = tmp_path / "DJI_0001.MP4"
    path.write_bytes(make_dji_mp4_bytes())
    result = probe_file(path)
    profile = result.profile
    assert profile.kind is MediaKind.VIDEO
    assert profile.device.vendor == "DJI"
    assert profile.device.model == "Pocket 4P"
    assert profile.device.serial == "ANHXP7B002CM9X2"
    assert profile.gamma_label == "D-Log"
    assert result.gamma_source == "dji-meta"
    assert (profile.width, profile.height) == (3840, 2160)
    assert profile.resolution == "4K"
    assert profile.audio_channels == 2
    assert profile.audio_bit_depth == 24
    assert profile.sample_rate == 48000
    assert result.unknown_reasons == {}


def test_dji_without_serial_keeps_device_per_card(tmp_path: Path) -> None:
    """D2: no serial → serial stays None (device per card, report notes it)."""
    path = tmp_path / "DJI_0002.MP4"
    path.write_bytes(make_dji_mp4_bytes(serial=None))
    profile = probe_file(path).profile
    assert profile.device.model == "Pocket 4P"
    assert profile.device.serial is None


def test_dji_no_gamma_key_stays_unknown_with_reason(tmp_path: Path) -> None:
    path = tmp_path / "DJI_0003.MP4"
    path.write_bytes(make_dji_mp4_bytes(gamma=None))
    result = probe_file(path)
    assert result.profile.gamma_label is None
    assert result.gamma_reason is not None and result.gamma_reason.strip()
    assert result.profile.device.model == "Pocket 4P"  # identity is independent


def test_plain_mp4_is_honest_unknown(tmp_path: Path) -> None:
    path = tmp_path / "C0001.mp4"
    path.write_bytes(make_plain_mp4_bytes())
    result = probe_file(path)
    profile = result.profile
    assert profile.gamma_label is None
    assert profile.device.model == "Unknown"
    assert profile.device.serial is None
    # resolution and audio ARE proven container headers — must be read
    assert (profile.width, profile.height) == (1920, 1080)
    assert profile.audio_channels == 2
    assert result.unknown_reasons == {"gamma": result.gamma_reason, "model": result.model_reason}


def test_wav_probe(tmp_path: Path) -> None:
    path = tmp_path / "REC_0001.WAV"
    path.write_bytes(make_wav_bytes(channels=6, bits=32, rate=48000))
    result = probe_file(path)
    profile = result.profile
    assert profile.kind is MediaKind.AUDIO
    assert profile.device.role == "rec"
    assert profile.audio_channels == 6
    assert profile.audio_bit_depth == 32
    assert profile.sample_rate == 48000
    assert profile.width is None and profile.height is None
    assert "у звука нет разрешения" in (result.resolution_reason or "")


def test_wav_bext_originator_gives_model(tmp_path: Path) -> None:
    """Live-verified 2026-12-10 (owner's Zoom F3 card): Originator = "ZOOM F3"."""
    import struct

    from .conftest import _wave_chunk

    path = tmp_path / "ZOOM_F3_MIC_001.WAV"
    fmt = struct.pack("<HHIIHH", 1, 2, 48000, 48000 * 6, 6, 32)
    bext = b"\x00" * 256 + b"ZOOM F3".ljust(32, b"\x00") + b"2026-11-20" + b"16:58:56" + b"\x00" * 264
    body = (
        b"WAVE" + _wave_chunk(b"fmt ", fmt) + _wave_chunk(b"bext", bext) + _wave_chunk(b"data", b"\x00" * 32)
    )
    path.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)

    result = probe_file(path)
    assert result.profile.device.vendor == "Zoom"
    assert result.profile.device.model == "F3"
    assert result.model_reason is None
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "rec1 f3 32bit"


def test_zoom_scene_name_becomes_audio_device_token(tmp_path: Path) -> None:
    """D44 (owner): Zoom F3 WAVs carry no body serial; the exact scene name
    in every file (bext zSCENE) is the separator between same-model
    recorders.  The _MIC/_SUM user-defined prefix stays part of the token —
    it is the scene+filename-template combination already in metadata."""
    mic = tmp_path / "ZOOM_F3_MIC_001.WAV"
    mic.write_bytes(
        make_wav_bytes(
            bits=32,
            bwf=True,
            orig_date="2026-12-11",
            originator="ZOOM F3",
            scene="ZOOM_F3_MIC",
        )
    )
    summ = tmp_path / "ZOOM_F3_SUM_001.WAV"
    summ.write_bytes(
        make_wav_bytes(
            bits=32,
            bwf=True,
            orig_date="2026-12-11",
            originator="ZOOM F3",
            scene="ZOOM_F3_SUM",
        )
    )
    other = tmp_path / "ZOOM_F3_MIC_002.WAV"
    other.write_bytes(
        make_wav_bytes(
            bits=32,
            bwf=True,
            orig_date="2026-12-11",
            originator="ZOOM F3",
            scene="F3B_MIC",
        )
    )

    mic_result = probe_file(mic)
    assert mic_result.profile.device.vendor == "Zoom"
    assert mic_result.profile.device.model == "F3"
    assert mic_result.profile.device.serial == "scene:ZOOM_F3_MIC"
    # owner's second card writes the SUM prefix → different device token
    summ_result = probe_file(summ)
    assert summ_result.profile.device.serial == "scene:ZOOM_F3_SUM"
    assert summ_result.profile.device != mic_result.profile.device
    # a custom scene name → its own token (second recorder, deliberately set)
    assert probe_file(other).profile.device.serial == "scene:F3B_MIC"


def test_zoom_ixml_scene_fallback_when_bext_has_none(tmp_path: Path) -> None:
    """D44: if bext Description carries no zSCENE, iXML <SCENE> is used."""
    path = tmp_path / "ZOOM_F3_MIC_003.WAV"
    path.write_bytes(
        make_wav_bytes(
            bits=32,
            bwf=True,
            orig_date="2026-12-11",
            originator="ZOOM F3",
            ixml_scene="F3A_MIC",
        )
    )
    result = probe_file(path)
    assert result.profile.device.vendor == "Zoom"
    assert result.profile.device.serial == "scene:F3A_MIC"
    assert result.profile.record_date == "2026-12-11"


def test_bwf_bext_detected(tmp_path: Path) -> None:
    """BWF = WAV with ``bext``; date parsed, model stays honestly unknown."""
    path = tmp_path / "REC_0002.BWF"
    path.write_bytes(make_wav_bytes(channels=2, bits=24, bwf=True, orig_date="2026-12-09"))
    result = probe_file(path)
    assert result.profile.audio_channels == 2
    assert result.profile.audio_bit_depth == 24
    assert result.profile.record_date == "2026-12-09"
    assert result.date_reason is None
    assert result.model_reason is not None


def test_wav_without_bext_has_no_record_date(tmp_path: Path) -> None:
    path = tmp_path / "REC_0003.WAV"
    path.write_bytes(make_wav_bytes(channels=2, bits=16))
    result = probe_file(path)
    assert result.profile.record_date is None
    assert result.date_reason is not None


def test_video_mvhd_creation_date_is_record_date(tmp_path: Path) -> None:
    """D46 (owner): proven ISO mvhd creation_time becomes the video record
    date (plan-table «Дата» column); zero/absent stays honestly unknown."""
    from datetime import UTC, datetime

    created = int(datetime(2026, 12, 9, 12, 0, tzinfo=UTC).timestamp())
    path = tmp_path / "CLIP_0001.MP4"
    path.write_bytes(make_mp4_with_mvhd_creation(created_unix=created))
    result = probe_file(path)
    assert result.profile.record_date == "2026-12-09"
    assert result.date_reason is None

    plain = tmp_path / "CLIP_0002.MP4"
    plain.write_bytes(make_plain_mp4_bytes())
    plain_result = probe_file(plain)
    assert plain_result.profile.record_date is None
    assert plain_result.date_reason is not None


def test_unknown_container_unknown_everything(tmp_path: Path) -> None:
    path = tmp_path / "notes.txt"
    path.write_text("x")
    result = probe_file(path)
    assert result.profile.kind is MediaKind.UNKNOWN
    assert len(result.unknown_reasons) == 4


def test_dji_osv_lrf_suffixes_are_video(tmp_path: Path) -> None:
    """Osmo 360 containers (.OSV/.LRF) are ISO-BMFF — live-verified 2026-12-10."""
    for name in ("CAM_20260906123039_0001_D_O001.OSV", "CAM_20260906123039_0001_D_O001.LRF"):
        path = tmp_path / name
        path.write_bytes(make_dji_mp4_bytes(serial=None))
        result = probe_file(path)
        assert result.profile.kind is MediaKind.VIDEO, name
        assert (result.profile.width, result.profile.height) == (3840, 2160)


def test_dji_osv_stitched_resolution_is_8k(tmp_path: Path) -> None:
    """D19 (owner): .OSV square container = two lens halves → stitched 2:1,
    3840×3840 → 7680×3840 → class 8K. .lrf/.mp4 are not doubled."""
    path = tmp_path / "CAM_20260906123039_0001_D_O001.OSV"
    path.write_bytes(make_dji_mp4_bytes(serial=None, width=3840, height=3840))
    result = probe_file(path)
    assert (result.profile.width, result.profile.height) == (7680, 3840)
    assert result.profile.resolution == "8K"
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 pocket4p dlog 8K"  # factory default model


def test_dji_lrf_is_proxy_d19(tmp_path: Path) -> None:
    """D19: .LRF is DJI's low-res preview of the same-stem master — skipped
    by default, rides the proxy system when enabled."""
    from mediaingest.naming import is_proxy_file

    card = tmp_path / "card"
    card.mkdir()
    stem = "CAM_20260906123039_0001_D_O001"
    (card / f"{stem}.OSV").write_bytes(make_dji_mp4_bytes(serial=None))
    (card / f"{stem}.LRF").write_bytes(make_dji_mp4_bytes(serial=None))
    assert is_proxy_file(card / f"{stem}.LRF")

    off = build_plan(card)
    lrf_off = next(e for e in off.entries if e.source.name.endswith(".LRF"))
    assert lrf_off.action == "skip-proxy"

    root = tmp_path / "root"
    resolve = build_plan(card, root, proxy_mode="resolve")
    lrf = next(e for e in resolve.entries if e.source.name.endswith(".LRF"))
    assert lrf.action == "copy"
    # D52: .LRF previews are H.264-in-MP4 — the proxy gets a plain .mp4 name
    # (Resolve links by base name, so the extension is not part of the match).
    assert lrf.dest == root / "cam1 pocket4p dlog 4K" / "Proxy" / f"{stem}.mp4"
    summary = execute_copy(resolve)
    assert summary.ok
    assert (root / "cam1 pocket4p dlog 4K" / "Proxy" / f"{stem}.mp4").is_file()


def test_djmd_identity_osmo_nano_360(tmp_path: Path) -> None:
    """Live-verified 2026-12-10: djmd carries device name + serial
    (ProductMeta(1).device(1).{10=name, 5=serial}); aliases: osmonano."""
    path = tmp_path / "DJI_20260207122638_0001_D.MP4"
    path.write_bytes(make_djmd_mp4_bytes(make_djmd_bytes()))
    result = probe_file(path)
    assert result.profile.device.vendor == "DJI"
    assert result.profile.device.model == "DJI Osmo Nano"
    assert result.profile.device.serial == "A27ZN8M00CCCQP"
    assert result.profile.gamma_label == "D-Log M"  # canon djmd color_mode path (mode 19)
    from mediaingest.naming import folder_name

    assert (
        folder_name(result.profile, 1) == "cam1 osmonano dlogm unknown"
    )  # djmd-only factory: no video track


def test_gopro_gpmf_identity(tmp_path: Path) -> None:
    """Official GPMF spec (D20): gpmd track + DVNM device name → GoPro model.
    Gamma stays unknown (no proven GoPro container tag yet)."""
    path = tmp_path / "GX010001.MP4"
    path.write_bytes(make_gopro_mov_bytes(device_name="HERO13 Black"))
    result = probe_file(path)
    assert result.profile.device.vendor == "GoPro"
    assert result.profile.device.model == "HERO13 Black"
    assert result.profile.device.serial is None
    assert result.profile.gamma_label is None  # honest: GP-Log tag not proven
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 hero13black unknown unknown"


def test_insta360_suffix_recognized_as_video(tmp_path: Path) -> None:
    """.insv (Insta360) is ISO-BMFF video — kind is structural, identity honest unknown."""
    path = tmp_path / "VID_20260906_120000_00_001.insv"
    path.write_bytes(make_plain_mp4_bytes())  # plain ISOBMFF, no vendor keys
    result = probe_file(path)
    assert result.profile.kind is MediaKind.VIDEO
    assert result.profile.device.vendor is None
    assert result.profile.device.model == "Unknown"
    assert (result.profile.width, result.profile.height) == (1920, 1080)  # headers still read


def test_braw_probe(tmp_path: Path) -> None:
    path = tmp_path / "A047_08271058_C001.braw"
    path.write_bytes(make_braw_bytes())
    result = probe_file(path)
    profile = result.profile
    assert profile.kind is MediaKind.VIDEO
    assert profile.device.vendor == "Blackmagic"
    assert profile.device.model == "Blackmagic Pocket Cinema Camera 4K"
    assert profile.device.serial is None  # BRAW carries no serial (see ARCHITECTURE §8)
    assert profile.gamma_label == "Blackmagic Design Film Gen 5"
    assert profile.resolution == "unknown"  # slate factory has no video track headers
    assert result.gamma_source == "braw-slate"
    from mediaingest.naming import folder_name

    assert folder_name(profile, 1) == "cam1 bmpcc4k bmdfilm5 unknown"


def test_sony_sidecar_identity_from_live_layout(tmp_path: Path) -> None:
    """Live-verified 2026-12-10 on the owner's XAVC-S card (Air9265 + M01.xml):
    the sidecar NRT XML carries Device manufacturer/modelName; the serial
    4294967295 (0xFFFFFFFF) is a placeholder and is ignored."""
    clip = tmp_path / "M4ROOT" / "CLIP"
    clip.mkdir(parents=True)
    (clip / "Air9265.MP4").write_bytes(make_plain_mp4_bytes())
    (clip / "Air9265M01.XML").write_bytes(
        b'<?xml version="1.0"?><NonRealTimeMeta>'
        b'<Device manufacturer="Sony" modelName="ILCE-7SM3" serialNo="4294967295"/>'
        b"</NonRealTimeMeta>"
    )
    result = probe_file(clip / "Air9265.MP4")
    assert result.profile.device.vendor == "Sony"
    assert result.profile.device.model == "ILCE-7SM3"
    assert result.profile.device.serial is None  # placeholder ignored
    assert result.model_reason is None


def test_sony_sidecar_real_serial_is_kept(tmp_path: Path) -> None:
    clip = tmp_path / "CLIP"
    clip.mkdir(parents=True)
    (clip / "C0001.MP4").write_bytes(make_plain_mp4_bytes())
    (clip / "C0001M01.XML").write_bytes(
        b'<NonRealTimeMeta><Device manufacturer="Sony"'
        b' modelName="ILME-FX30" serialNo="0123456"/></NonRealTimeMeta>'
    )
    result = probe_file(clip / "C0001.MP4")
    assert result.profile.device.model == "ILME-FX30"
    assert result.profile.device.serial == "0123456"


def test_sony_embedded_klv_serial_when_sidecar_is_placeholder(tmp_path: Path) -> None:
    """D41 (owner): Sony sidecars carry the 0xFFFFFFFF placeholder, but the
    MP4's KLV camera metadata embeds «<model> <body serial>» — live-verified
    on the owner's two a7s3 bodies (4500307 / 3786497)."""
    clip = tmp_path / "CLIP"
    clip.mkdir(parents=True)
    klv = b"\x06\x0e+4\x04\x01\x01\x01\x04\x01\x01\x01\x02\x02\x00\x00\x81\x14\x00?ILCE-7SM3 4500307\x00"
    (clip / "C0001.MP4").write_bytes(make_plain_mp4_bytes() + klv)
    (clip / "C0001M01.XML").write_bytes(
        b'<NonRealTimeMeta><Device manufacturer="Sony" modelName="ILCE-7SM3"'
        b' serialNo="4294967295"/></NonRealTimeMeta>'
    )
    result = probe_file(clip / "C0001.MP4")
    assert result.profile.device.vendor == "Sony"
    assert result.profile.device.serial == "4500307"


def test_sony_embedded_identity_without_sidecar(tmp_path: Path) -> None:
    """D41: a Sony clip copied without its sidecar still identifies itself."""
    clip = tmp_path / "CLIP"
    clip.mkdir(parents=True)
    (clip / "C0002.MP4").write_bytes(make_plain_mp4_bytes() + b"ILME-FX3 7654321\x00")
    result = probe_file(clip / "C0002.MP4")
    assert result.profile.device.vendor == "Sony"
    assert result.profile.device.model == "ILME-FX3"
    assert result.profile.device.serial == "7654321"


def test_panasonic_umid_body_fingerprint(tmp_path: Path) -> None:
    """D41: P2 XML has no serial; the GlobalClipID body segment (chars
    32:48) is constant across clips/cards of one GH7 (live-verified)."""
    from mediaingest.headers import _read_p2_identity

    from .conftest import _box

    xml = (
        b'<?xml version="1.0"?><ClipMain><ClipContent>'
        b"<GlobalClipID>060A2B340101010501010D2113000000BF5567430B0000044A4B0C6129C70035</GlobalClipID>"
        b"<ClipMetadata><Device><Manufacturer>Panasonic</Manufacturer>"
        b"<ModelName>DC-GH7</ModelName></Device></ClipMetadata>"
        b"</ClipContent></ClipMain>"
    )
    path = tmp_path / "P1000001.MP4"
    path.write_bytes(_box(b"meta", b"\x00" * 4 + _box(b"xml ", xml)))
    vendor, model, serial = _read_p2_identity(path)
    assert (vendor, model) == ("Panasonic", "DC-GH7")
    assert serial == "UMIDBF5567430B000004"


def test_gopro_dvid_body_serial(tmp_path: Path) -> None:
    """D41: GoPro GPMF ``DVID`` entry is the body serial (spec structure)."""
    path = tmp_path / "GH010001.MP4"
    path.write_bytes(make_gopro_mov_bytes(device_name="HERO13 Black", device_id="C3456789012345"))
    result = probe_file(path)
    assert result.profile.device.vendor == "GoPro"
    assert result.profile.device.serial == "C3456789012345"


def test_sony_nrt_identity_from_infile_xml(tmp_path: Path) -> None:
    """D47: archive clips carry the NRT XML inside the file, so the model is
    readable even when the M01 sidecar was not copied.  Live-verified
    2026-12-12 on a6500/a7 III/a7S III clips (serial stays the placeholder)."""
    path = tmp_path / "C0001.MP4"
    path.write_bytes(make_sony_nrt_mp4_bytes(model="ILCE-6500"))
    result = probe_file(path)
    assert result.profile.device.vendor == "Sony"
    assert result.profile.device.model == "ILCE-6500"
    assert result.profile.device.serial is None
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 ilce6500 unknown FullHD"


def test_sony_nrt_model_plus_klv_serial(tmp_path: Path) -> None:
    """D47: when the KLV pair is present, the in-file NRT model is paired
    with the real body serial (same rule as D41)."""
    path = tmp_path / "C0003.MP4"
    path.write_bytes(make_sony_nrt_mp4_bytes(model="ILME-FX30", klv=b"ILME-FX30 7654321\x00"))
    result = probe_file(path)
    assert result.profile.device.model == "ILME-FX30"
    assert result.profile.device.serial == "7654321"


def test_apple_identity_native_and_blackmagic_app(tmp_path: Path) -> None:
    """D47: official QuickTime keys ``make``/``model`` name the iPhone.

    Live-verified 2026-12-12: native Camera writes ``make=Apple`` and
    ``model=iPhone 17 Pro``; Blackmagic Cam writes no make but
    ``model=Apple iPhone 17 Pro 100mm`` (lens suffix).  Both are one body.
    """
    native = tmp_path / "IMG_9958.MOV"
    native.write_bytes(make_apple_mov_bytes())
    native_result = probe_file(native)
    assert native_result.profile.device.vendor == "Apple"
    assert native_result.profile.device.model == "iPhone 17 Pro"

    bmd = tmp_path / "I001_C020.mov"
    bmd.write_bytes(
        make_apple_mov_bytes(model="Apple iPhone 17 Pro 100mm", make=None, software="Blackmagic Cam 3.3")
    )
    bmd_result = probe_file(bmd)
    assert bmd_result.profile.device.vendor == "Apple"
    assert bmd_result.profile.device.model == "iPhone 17 Pro"  # lens suffix stripped
    assert bmd_result.profile.device == native_result.profile.device


def test_dji_drone_identity_from_udta_too(tmp_path: Path) -> None:
    """D47: Mavic 3-style clips have no mdta keys; ``djmd`` proves DJI and
    ``©too`` («DJIMavic3») names the product (live-verified 2026-12-12)."""
    path = tmp_path / "DJI_0901.MOV"
    path.write_bytes(make_djmd_mp4_bytes(make_djmd_bytes(device_name=None), product_name="DJIMavic3"))
    result = probe_file(path)
    assert result.profile.device.vendor == "DJI"
    assert result.profile.device.model == "DJIMavic3"
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 mavic3 dlogm unknown"


def test_dji_udta_too_is_ignored_without_djmd(tmp_path: Path) -> None:
    """``©too`` is an encoder atom — never a model on its own."""
    path = tmp_path / "C0001.MP4"
    path.write_bytes(make_plain_mp4_bytes() + b"\xa9too")
    result = probe_file(path)
    assert result.profile.device.vendor is None
    assert result.profile.device.model == "Unknown"


def test_insta360_insv_identity_and_stitched_resolution(tmp_path: Path) -> None:
    """D47: INSV ExtraInfo v3 record 1 names the camera and carries the body
    serial (community spec + live X4 sample 2026-12-12).  Two square lens
    tracks stitch to 2:1 → 8K, same rule as D19 for .OSV."""
    path = tmp_path / "VID_20241004_093028_00_001.insv"
    path.write_bytes(make_insta360_v3_bytes())
    result = probe_file(path)
    assert result.profile.device.vendor == "Insta360"
    assert result.profile.device.model == "Insta360 X4"
    assert result.profile.device.serial == "IBMEA24035SMUE"
    assert result.profile.gamma_label is None  # no proven colour field yet
    assert (result.profile.width, result.profile.height) == (7680, 3840)
    assert result.profile.resolution == "8K"
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 x4 unknown 8K"


def test_insta360_single_track_keeps_geometry(tmp_path: Path) -> None:
    """A single-lens INSV is not a 360 lens pair — no width doubling."""
    path = tmp_path / "VID_20241004_093028_10_001.insv"
    path.write_bytes(make_insta360_v3_bytes(video_tracks=1))
    result = probe_file(path)
    assert result.profile.device.model == "Insta360 X4"
    assert (result.profile.width, result.profile.height) == (3840, 3840)
    assert result.profile.resolution == "4K"


def test_insta360_sequential_tail_from_go3s_mp4(tmp_path: Path) -> None:
    """D47: Go 3S .mp4 writes sequential V3 (no directory) — walk the record
    chain backwards; 16:9 stays 4K, the model token is ``go3s``."""
    path = tmp_path / "VID_20250927_173113_00_015.mp4"
    path.write_bytes(
        make_insta360_v3_bytes(
            model="Insta360 GO 3S",
            serial="IBMEA24035SMUE",
            firmware="v8.4.56_build1",
            width=3840,
            height=2160,
            sequential=True,
        )
    )
    result = probe_file(path)
    assert result.profile.device.vendor == "Insta360"
    assert result.profile.device.model == "Insta360 GO 3S"
    assert (result.profile.width, result.profile.height) == (3840, 2160)
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 go3s unknown 4K"


def test_insta360_plain_mp4_is_not_claimed(tmp_path: Path) -> None:
    """A file without the V3 tail stays honestly unknown (no suffix guessing)."""
    path = tmp_path / "VID_20260906_120000_00_001.insv"
    path.write_bytes(make_plain_mp4_bytes())
    result = probe_file(path)
    assert result.profile.device.vendor is None
    assert result.profile.device.model == "Unknown"


def test_panasonic_hd_gamma_is_rec709(tmp_path: Path) -> None:
    """D47: P2 XML writes standard gamma as ``HD`` (paired with BT.709 on the
    live GH7 clip) — map it to Rec.709, not the raw slug."""
    from .conftest import _box

    xml = (
        b'<?xml version="1.0"?><ClipMain xmlns="urn:schemas-Professional-Plug-in:Semi-Pro:'
        b'ClipMetadata:v1.0"><ClipContent><ClipMetadata><Device>'
        b"<Manufacturer>Panasonic</Manufacturer><ModelName>DC-GH7</ModelName>"
        b"</Device><Shoot><CaptureGamma>HD</CaptureGamma><CaptureGamut>BT.709</CaptureGamut>"
        b"</Shoot></ClipMetadata></ClipContent></ClipMain>"
    )
    path = tmp_path / "P1000173.MP4"
    path.write_bytes(_box(b"meta", b"\x00" * 4 + _box(b"xml ", xml)))
    result = probe_file(path)
    assert result.profile.device.model == "DC-GH7"
    assert result.profile.gamma_label == "Rec.709"
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 gh7 rec709 unknown"


def test_apple_log_gamma_from_colr_attachment(tmp_path: Path) -> None:
    """D48: Apple Log uses BT.2020 primaries with an unspecified transfer and
    a BT.2020 matrix (9-2-9) — the tag Apple's own docs and the FCP inspector
    report.  Live-verified 2026-12-12 on the owner's iPhone 17 Pro clips."""
    path = tmp_path / "IMG_9001.MOV"
    path.write_bytes(make_apple_mov_bytes(colr=(9, 2, 9)))
    result = probe_file(path)
    assert result.profile.gamma_label == "Apple Log"
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 iphone17pro applelog 4K"


def test_apple_log2_gamma_from_colr_attachment(tmp_path: Path) -> None:
    """D48: Apple Log 2 sets primaries and transfer absent and the matrix to
    BT.2020 (2-2-9) — live Blackmagic Cam clips from the iPhone 17 Pro."""
    path = tmp_path / "I001_07201634_C100.mov"
    path.write_bytes(make_apple_mov_bytes(model="Apple iPhone 17 Pro 48mm", make=None, colr=(2, 2, 9)))
    result = probe_file(path)
    assert result.profile.device.model == "iPhone 17 Pro"
    assert result.profile.gamma_label == "Apple Log 2"
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 iphone17pro applelog2 4K"


def test_apple_log_tags_require_apple_identity(tmp_path: Path) -> None:
    """Bare 9-2-9 is also a generic Resolve «Rec.2020, undefined transfer»
    export tag — without Apple's own keys it is never called Apple Log."""
    path = tmp_path / "export.mov"
    path.write_bytes(make_apple_mov_bytes(model="Generic Camera", make=None, colr=(9, 2, 9)))
    result = probe_file(path)
    assert result.profile.gamma_label is None
    assert result.profile.device.vendor is None
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 unknown unknown 4K"


def test_apple_rec709_stays_rec709(tmp_path: Path) -> None:
    """A Rec.709 Blackmagic Cam clip keeps its plain nclc 1-1-1 tag."""
    path = tmp_path / "I001_06171553_C033.mov"
    path.write_bytes(make_apple_mov_bytes(model="Apple iPhone 17 Pro 100mm", make=None, colr=(1, 1, 1)))
    result = probe_file(path)
    assert result.profile.gamma_label == "Rec.709"


def test_sony_ex_cine4_shows_as_cine4(tmp_path: Path) -> None:
    """D48 (owner): raw Sony ``ex-cine4`` is shown as the human-readable
    profile — folder token ``cine4`` (a7 III live value)."""
    path = tmp_path / "C0001.MP4"
    path.write_bytes(make_sony_nrt_mp4_bytes(model="ILCE-7M3", gamma="ex-cine4"))
    result = probe_file(path)
    assert result.profile.gamma_label == "Cine4"
    from mediaingest.naming import folder_name

    assert folder_name(result.profile, 1) == "cam1 ilce7m3 cine4 FullHD"


def test_recorder_without_bext_stays_unknown(tmp_path: Path) -> None:
    """D48 (owner, general recorder rule): identity comes only from bext/iXML;
    a plain WAV (Tascam DR-40, DJI Mic) stays honestly unknown."""
    path = tmp_path / "TASCAM_0001.WAV"
    path.write_bytes(make_wav_bytes(channels=2, bits=16, rate=48000))
    result = probe_file(path)
    assert result.profile.kind is MediaKind.AUDIO
    assert result.profile.device.vendor is None
    assert result.profile.device.model == "Unknown"


# ---- Canon CNOP (synced from steady-color 2026-12-14) ----------------------


def test_canon_cnop_log2_and_log3_are_proven(tmp_path: Path) -> None:
    """Canon XF MP4 carries ``uuid/CNOP`` MakerNotes: CNLG enum 2/3 = Canon
    Log 2/3 (live EOS R5 Mark II + C80, SteadyColor 0.2.13).  The folder token
    is the generic slug of the proven label — no invented short alias."""
    from mediaingest.naming import folder_name

    log2 = tmp_path / "C001.MP4"
    log2.write_bytes(make_canon_xf_mp4_bytes(log_enum=2))
    res2 = probe_file(log2)
    assert res2.profile.gamma_label == "canon-log2"
    assert folder_name(res2.profile, 1) == "cam1 unknown canonlog2 FullHD"

    log3 = tmp_path / "C002.MP4"
    log3.write_bytes(make_canon_xf_mp4_bytes(log_enum=3))
    assert probe_file(log3).profile.gamma_label == "canon-log3"


def test_canon_log_off_stays_unknown(tmp_path: Path) -> None:
    """``CNLG`` [0, 0] = Log off: the detector must not guess a gamma."""
    path = tmp_path / "C003.MP4"
    path.write_bytes(make_canon_xf_mp4_bytes(log_enabled=0, log_enum=0))
    res = probe_file(path)
    assert res.profile.gamma_label is None
