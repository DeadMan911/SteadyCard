import os
import struct
import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

# Qt tests run without a display (PySide6 offscreen platform).
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

# ---- synthetic container factories (pattern from resolve-color-setup) -------
# Byte layouts mirror real XAVC-S / DJI keys / BRAW / WAV files probed live in
# the sibling project, shrunk to a few bytes.  No real card media in the repo.


def _box(btype: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload) + 8) + btype + payload


def _hdlr(handler: bytes) -> bytes:
    return _box(b"hdlr", b"\x00" * 8 + handler + b"\x00" * 12)


def _keys(names: list[str]) -> bytes:
    body = b"".join(struct.pack(">I", 8 + len(name)) + b"mdta" + name.encode() for name in names)
    return _box(b"keys", b"\x00" * 4 + struct.pack(">I", len(names)) + body)


def _ilst(values: list[str]) -> bytes:
    items = []
    for index, value in enumerate(values, start=1):
        data = _box(b"data", struct.pack(">II", 1, 0) + value.encode("latin-1"))
        items.append(struct.pack(">I", len(data) + 8) + struct.pack(">I", index) + data)
    return _box(b"ilst", b"".join(items))


def _quicktime_meta(names: list[str], values: list[str]) -> bytes:
    """QuickTime flavour meta (no version/flags before children)."""
    return _box(b"meta", _hdlr(b"mdta") + _keys(names) + _ilst(values))


def _video_trak(width: int, height: int, colr: tuple[int, int, int] | None = None) -> bytes:
    """Video track: tkhd (display dims) + stsd/hvc1 (encoded dims)."""
    tkhd_v0 = (
        struct.pack(">BBBB", 0, 0, 0, 7)
        + b"\x00" * 20  # times, track id, reserved, duration (v0)
        + b"\x00" * 8  # layer, alt group, volume, reserved (v0)
        + b"\x00" * 36  # matrix
        + struct.pack(">II", width * 65536, height * 65536)
    )
    entry_body = b"\x00" * 6 + b"\x00\x01" + b"\x00" * 16 + struct.pack(">HH", width, height) + b"\x00" * 50
    if colr is not None:
        # nclx colour tags (primaries, transfer, matrix) — live iPhone layout.
        entry_body += _box(b"colr", b"nclx" + struct.pack(">HHH", *colr) + b"\x00")
    stsd = _box(b"stsd", b"\x00" * 4 + struct.pack(">I", 1) + _box(b"hvc1", entry_body))
    stbl = _box(b"stbl", stsd)
    mdia = _box(b"mdia", _box(b"tkhd", tkhd_v0) + _hdlr(b"vide") + _box(b"minf", stbl))
    return _box(b"trak", mdia)


def _audio_trak(channels: int, sample_size: int, rate: int) -> bytes:
    entry_body = (
        b"\x00" * 6
        + b"\x00\x01"  # data reference index
        + b"\x00" * 8  # version, revision, vendor
        + struct.pack(">HH", channels, sample_size)
        + b"\x00" * 4  # pre-defined, reserved
        + struct.pack(">I", rate * 65536)  # 16.16 fixed
    )
    stsd = _box(b"stsd", b"\x00" * 4 + struct.pack(">I", 1) + _box(b"mp4a", entry_body))
    stbl = _box(b"stbl", stsd)
    mdia = _box(b"mdia", _hdlr(b"soun") + _box(b"minf", stbl))
    return _box(b"trak", mdia)


def make_dji_mp4_bytes(
    *,
    model: str = "Pocket 4P",
    serial: str | None = "ANHXP7B002CM9X2",
    gamma: str | None = "D-Log",
    width: int = 3840,
    height: int = 2160,
    channels: int = 2,
    sample_size: int = 24,
    rate: int = 48000,
) -> bytes:
    """DJI MP4: video+audio tracks plus proven qtmeta keys (live-sample layout)."""
    names = ["com.dji.camera.CameraModel"]
    values = [model]
    if serial is not None:
        names.append("com.dji.camera.CameraSerialNumber")
        values.append(serial)
    if gamma is not None:
        names.append("com.dji.camera.ColorGammaSxS")
        values.append(gamma)
    meta = _quicktime_meta(names, values)
    body = _box(b"ftyp", b"isom") + _box(b"mdat", b"\x00" * 32)
    body += _box(
        b"moov",
        _video_trak(width, height) + _audio_trak(channels, sample_size, rate) + _box(b"udta", meta),
    )
    return body


def make_mp4_with_mvhd_creation(*, created_unix: int) -> bytes:
    """Plain MP4 whose moov carries an mvhd with a Mac-epoch creation_time."""
    mac_created = created_unix + 2_082_844_800
    mvhd_payload = struct.pack(">BBBBII", 0, 0, 0, 0, mac_created, mac_created) + b"\x00" * 80
    return (
        _box(b"ftyp", b"isom")
        + _box(b"mdat", b"\x00" * 16)
        + _box(
            b"moov",
            _box(b"mvhd", mvhd_payload) + _video_trak(1920, 1080) + _audio_trak(2, 16, 48000),
        )
    )


def make_plain_mp4_bytes() -> bytes:
    """No metadata at all: every facet must stay unknown with a reason."""
    return (
        _box(b"ftyp", b"isom")
        + _box(b"mdat", b"\x00" * 16)
        + _box(b"moov", _video_trak(1920, 1080) + _audio_trak(2, 16, 48000))
    )


_CANON_UUID: bytes = bytes.fromhex("85c0b687820f11e08111f4ce462b6a48")


def make_canon_xf_mp4_bytes(*, log_enabled: int = 1, log_enum: int = 2, gamut_enum: int = 1) -> bytes:
    """Canon XF MP4 with the ``uuid``/``CNOP`` MakerNotes (CNLG/CNLC).

    Live layout per SteadyColor (2026-12-14): ``[enabled, enum]`` pairs, enum
    2 = Canon Log 2, 3 = Canon Log 3, ``[0, 0]`` = Log off; gamut enum 1 =
    Cinema Gamut.
    """
    cnop = _box(
        b"CNOP",
        _box(b"CNLG", struct.pack(">II", log_enabled, log_enum))
        + _box(b"CNLC", struct.pack(">II", 1, gamut_enum)),
    )
    uuid = _box(b"uuid", _CANON_UUID + cnop)
    return (
        _box(b"ftyp", b"isom") + _box(b"mdat", b"\x00" * 16) + _box(b"moov", uuid + _video_trak(1920, 1080))
    )


def make_braw_bytes(*, camera_type: str = "Blackmagic Pocket Cinema Camera 4K") -> bytes:
    """BRAW layout (live-verified in resolve-color-setup): wide+mdat head,
    tail-placed moov with the QuickTime mdta slate (no ftyp)."""
    meta = _quicktime_meta(
        ["camera_type", "manufacturer", "viewing_gamma", "viewing_gamut", "viewing_bmdgen"],
        [camera_type, "Blackmagic Design", "Blackmagic Design Film", "Blackmagic Design", "\x00\x05"],
    )
    return _box(b"wide", b"") + _box(b"mdat", b"\x00" * 4096) + _box(b"moov", _box(b"udta", meta))


def make_djmd_bytes(
    *,
    device_name: str | None = "DJI Osmo Nano",
    serial: str = "A27ZN8M00CCCQP",
    mode: int = 19,
) -> bytes:
    """djmd protobuf sample with identity fields (live-verified layout, 2026-12-10):
    ProductMeta(1).device(1).{5=serial, 10=device name} + ProductMeta(2) stream
    color_mode (canon gamma path).  ``device_name=None`` models drone clips
    whose djmd has no field 10 (Mavic 3) — identity then comes from ``©too``."""

    def _tag(field: int, wire: int) -> bytes:
        return bytes([(field << 3) | wire])

    device = _tag(5, 2) + bytes([len(serial)]) + serial.encode()
    if device_name is not None:
        device += _tag(10, 2) + bytes([len(device_name)]) + device_name.encode()
    inner = _tag(1, 2) + bytes([len(device)]) + device
    color_mode = _tag(1, 0) + bytes([mode])
    stream = _tag(4, 2) + bytes([len(color_mode)]) + color_mode
    product = _tag(1, 2) + bytes([len(inner)]) + inner + _tag(2, 2) + bytes([len(stream)]) + stream
    return product


def _too_meta(value: str) -> bytes:
    """Classic QuickTime ``©too`` under ``udta/meta/ilst`` (live DJI layout)."""
    data = _box(b"data", struct.pack(">II", 1, 0) + value.encode())
    too = _box(b"\xa9too", data)
    ilst = _box(b"ilst", too)
    meta = _box(b"meta", b"\x00" * 4 + _hdlr(b"mdir") + ilst)
    return _box(b"udta", meta)


def make_djmd_mp4_bytes(sample: bytes, *, product_name: str | None = None) -> bytes:
    """DJI MP4 with a ``djmd`` sample-description track (sibling live layout)."""
    stsd_entry = _box(b"djmd", b"\x00" * 6 + b"\x00\x01" + b"\x00" * 70)
    stsd = _box(b"stsd", b"\x00" * 4 + struct.pack(">I", 1) + stsd_entry)
    stsz = _box(b"stsz", b"\x00" * 4 + struct.pack(">II", 0, 1) + struct.pack(">I", len(sample)))
    sample_offset = 8 + 28 + 8  # ftyp + mdat header + video trak (patched below)
    stco = _box(b"stco", b"\x00" * 4 + struct.pack(">II", 1, 0))
    stbl = _box(b"stbl", stsd + stsz + stco)
    djmd_trak = _box(b"trak", _box(b"mdia", _box(b"minf", stbl)))
    body_head = _box(b"ftyp", b"isom") + _box(b"mdat", sample)
    moov = _box(b"moov", djmd_trak)
    # recompute stco: mdat payload starts after ftyp + mdat header
    sample_offset = len(_box(b"ftyp", b"isom")) + 8
    stco = _box(b"stco", b"\x00" * 4 + struct.pack(">II", 1, sample_offset))
    stbl = _box(b"stbl", stsd + stsz + stco)
    djmd_trak = _box(b"trak", _box(b"mdia", _box(b"minf", stbl)))
    children = djmd_trak
    if product_name is not None:
        children += _too_meta(product_name)
    moov = _box(b"moov", children)
    return body_head + moov


def make_sony_nrt_mp4_bytes(
    *,
    model: str = "ILCE-7M3",
    vendor: str = "Sony",
    serial: str = "4294967295",
    klv: bytes = b"",
    gamma: str | None = None,
) -> bytes:
    """Plain MP4 + the in-file NRT XML tail Sony appends to every clip.

    Live-verified 2026-12-12: a6500/a7 III/a7S III archive clips have no M01
    sidecar, but the clip itself ends with ``<NonRealTimeMeta>…<Device …/>``.
    """
    item = f'<Item name="CaptureGammaEquation" value="{gamma}"/>'.encode() if gamma is not None else b""
    xml = (
        b'<?xml version="1.0"?><NonRealTimeMeta>'
        + f'<Device manufacturer="{vendor}" modelName="{model}" serialNo="{serial}"/>'.encode()
        + item
        + b"</NonRealTimeMeta>"
    )
    return make_plain_mp4_bytes() + klv + _box(b"meta", b"\x00" * 4 + xml)


def make_apple_mov_bytes(
    *,
    model: str = "iPhone 17 Pro",
    make: str | None = "Apple",
    software: str = "27.0",
    colr: tuple[int, int, int] | None = None,
) -> bytes:
    """QuickTime meta keys Apple writes (official QuickTime metadata keys).

    Native Camera: ``make=Apple``, ``model=iPhone 17 Pro``.  Blackmagic Cam:
    no make, ``model=Apple iPhone 17 Pro 100mm``.  Live-verified 2026-12-12.
    ``colr`` adds the nclx (primaries, transfer, matrix) triple.
    """
    names = ["com.apple.quicktime.model", "com.apple.quicktime.software"]
    values = [model, software]
    if make is not None:
        names.append("com.apple.quicktime.make")
        values.append(make)
    meta = _quicktime_meta(names, values)
    body = _box(b"ftyp", b"qt  ") + _box(b"mdat", b"\x00" * 16)
    return body + _box(b"moov", _video_trak(3840, 2160, colr) + _box(b"udta", meta))


_INSTA360_SIGNATURE = b"8db42d694ccc418790edff439fe026bf"


def _proto_str(field: int, value: str) -> bytes:
    raw = value.encode()
    if len(raw) >= 128:
        raise ValueError("test values stay in the single-byte varint range")
    return bytes([(field << 3) | 2, len(raw)]) + raw


def make_insta360_v3_bytes(
    *,
    model: str = "Insta360 X4",
    serial: str = "IBMEA24035SMUE",
    firmware: str = "v1.2.31_build1",
    width: int = 3840,
    height: int = 3840,
    video_tracks: int = 2,
    sequential: bool = False,
) -> bytes:
    """INSV with the V3 ExtraInfo tail: record 1 (protobuf) + directory.

    Structure per OpenSpeleo/insta360-rs ``docs/INSV_FORMAT.md``; live-verified
    on the owner's X4 clip (indexed) and Go 3S .mp4 (sequential), 2026-12-12.
    """
    metadata = _proto_str(1, serial) + _proto_str(2, model) + _proto_str(3, firmware)
    record = metadata + struct.pack("<BBI", 1, 1, len(metadata))
    tracks = b"".join(_video_trak(width, height) for _ in range(video_tracks))
    base = _box(b"ftyp", b"isom") + _box(b"mdat", b"\x00" * 16) + _box(b"moov", tracks)
    if sequential:
        extra = len(record) + 72
        terminal = b"\x00" * 32 + struct.pack("<II", extra, 3) + _INSTA360_SIGNATURE
        return base + record + terminal
    directory = struct.pack("<BBII", 1, 1, len(metadata), 0)
    directory_footer = struct.pack("<BBI", 0, 0, len(directory))
    extra = len(record) + len(directory) + len(directory_footer) + 72
    terminal = b"\x00" * 32 + struct.pack("<II", extra, 3) + _INSTA360_SIGNATURE
    return base + record + directory + directory_footer + terminal


def make_gopro_mov_bytes(*, device_name: str = "HERO13 Black", device_id: str | None = None) -> bytes:
    """GoPro MOV with a GPMF (``gpmd``) metadata track (official GPMF spec):
    top-level ``DVNM`` entry names the device; ``DVID`` carries the body
    serial when given (D41)."""
    gpmf = b"DVNM" + bytes([0x63, 1]) + struct.pack(">H", len(device_name)) + device_name.encode()
    gpmf += b"\x00" * ((4 - len(gpmf) % 4) % 4)
    if device_id is not None:
        dvid = b"DVID" + bytes([0x63, 1]) + struct.pack(">H", len(device_id)) + device_id.encode()
        dvid += b"\x00" * ((4 - len(dvid) % 4) % 4)
        gpmf += dvid
    entry_body = b"\x00" * 6 + b"\x00\x01" + b"\x00" * 70
    stsd = _box(b"stsd", b"\x00" * 4 + struct.pack(">I", 1) + _box(b"gpmd", entry_body))
    stsz = _box(b"stsz", b"\x00" * 4 + struct.pack(">II", 0, 1) + struct.pack(">I", len(gpmf)))
    body_head = _box(b"ftyp", b"isom") + _box(b"mdat", gpmf)
    sample_offset = len(_box(b"ftyp", b"isom")) + 8
    stco = _box(b"stco", b"\x00" * 4 + struct.pack(">II", 1, sample_offset))
    stbl = _box(b"stbl", stsd + stsz + stco)
    trak = _box(b"trak", _box(b"mdia", _box(b"minf", stbl)))
    return body_head + _box(b"moov", trak)


def make_wav_bytes(
    *,
    channels: int = 2,
    bits: int = 24,
    rate: int = 48000,
    bwf: bool = False,
    orig_date: str | None = None,
    originator: str | None = None,
    scene: str | None = None,
    ixml_scene: str | None = None,
) -> bytes:
    """RIFF/WAVE with ``fmt `` chunk; ``bext`` chunk (with OriginationDate) marks BWF.

    D44 test hooks: ``originator`` fills bext Originator[32], ``scene`` the
    Zoom ``zSCENE=`` Description line, ``ixml_scene`` an iXML ``<SCENE>``.
    """
    frame = channels * (bits // 8)
    fmt = struct.pack("<HHIIHH", 1, channels, rate, rate * frame, frame, bits)
    chunks = _wave_chunk(b"fmt ", fmt)
    if bwf:
        date_field = (orig_date or "0000-00-00").encode("ascii")[:10].ljust(10, b"\x00")
        description = f"zTAKE=001\r\nzSCENE={scene}\r\n" if scene else ""
        desc_field = description.encode("ascii")[:256].ljust(256, b"\x00")
        originator_field = (originator or "").encode("ascii")[:32].ljust(32, b"\x00")
        # Description[256] Originator[32] OriginatorReference[32] Date[10] Time[8] … → 602 bytes
        bext = desc_field + originator_field + b"\x00" * 32 + date_field + b"00:00:00"
        bext = bext.ljust(602, b"\x00")
        chunks += _wave_chunk(b"bext", bext)
    if ixml_scene is not None:
        xml = f'<?xml version="1.0" encoding="UTF-8"?><BWFXML><SCENE>{ixml_scene}</SCENE></BWFXML>'.encode()
        chunks += _wave_chunk(b"iXML", xml)
    chunks += _wave_chunk(b"data", b"\x00" * 32)
    body = b"WAVE" + chunks
    return b"RIFF" + struct.pack("<I", len(body)) + body


def _wave_chunk(cid: bytes, payload: bytes) -> bytes:
    data = payload + (b"\x00" if len(payload) & 1 else b"")
    return cid + struct.pack("<I", len(payload)) + data


# ---- fixtures ---------------------------------------------------------------


@pytest.fixture
def dji_card(tmp_path: Path):
    """Factory: a card folder with DJI clips and WAVs under a subdirectory."""

    def _make(
        *,
        first_model: str = "Pocket 4P",
        second_model: str | None = "Pocket 4P",
        second_serial: str | None = "ANHXP7B002CM9Y7",
        with_wav: bool = True,
    ) -> Path:
        card = tmp_path / "card"
        (card / "DCIM" / "100MEDIA").mkdir(parents=True)
        (card / "DCIM" / "100MEDIA" / "DJI_0001.MP4").write_bytes(
            make_dji_mp4_bytes(model=first_model, serial="ANHXP7B002CM9X2")
        )
        if second_model is not None:
            (card / "DCIM" / "100MEDIA" / "DJI_0002.MP4").write_bytes(
                make_dji_mp4_bytes(model=second_model, serial=second_serial)
            )
        if with_wav:
            (card / "AUDIO").mkdir(parents=True, exist_ok=True)
            (card / "AUDIO" / "REC_0001.WAV").write_bytes(
                make_wav_bytes(channels=6, bits=32, bwf=True, orig_date="2026-12-10")
            )
        return card

    return _make


@pytest.fixture(scope="module")
def qapp() -> QApplication:
    """Shared offscreen QApplication for GUI smoke tests."""
    return QApplication.instance() or QApplication([])
