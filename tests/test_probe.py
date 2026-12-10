"""Real probe (M1) on synthetic containers: gamma, identity, tracks, WAV."""

from __future__ import annotations

from pathlib import Path

from mediaingest.copyplan import build_plan, execute_copy
from mediaingest.headers import probe_file
from mediaingest.naming import MediaKind

from .conftest import (
    make_braw_bytes,
    make_dji_mp4_bytes,
    make_djmd_bytes,
    make_djmd_mp4_bytes,
    make_gopro_mov_bytes,
    make_mp4_with_mvhd_creation,
    make_plain_mp4_bytes,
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
    assert lrf.dest == root / "cam1 pocket4p dlog 4K" / "Proxy" / f"{stem}.LRF"
    summary = execute_copy(resolve)
    assert summary.ok
    assert (root / "cam1 pocket4p dlog 4K" / "Proxy" / f"{stem}.LRF").is_file()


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
