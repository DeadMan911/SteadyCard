"""Real probe (M1) on synthetic containers: gamma, identity, tracks, WAV."""

from __future__ import annotations

from pathlib import Path

from mediaingest.headers import probe_file
from mediaingest.naming import MediaKind

from .conftest import make_dji_mp4_bytes, make_plain_mp4_bytes, make_wav_bytes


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


def test_unknown_container_unknown_everything(tmp_path: Path) -> None:
    path = tmp_path / "notes.txt"
    path.write_text("x")
    result = probe_file(path)
    assert result.profile.kind is MediaKind.UNKNOWN
    assert len(result.unknown_reasons) == 4
