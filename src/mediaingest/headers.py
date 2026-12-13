"""Real header probing of media files (M1).

``probe_file`` is the single entry point that turns a file on a card into a
:class:`~mediaingest.naming.FileProfile`.  Every facet is read from *proven*
container structures only (tier T1, ``docs/ARCHITECTURE.md`` §4):

* gamma/primaries — vendored vendor detectors (``mediaingest.detect``, synced
  from resolve-color-setup): Sony NRT XML, Panasonic P2 XML, DJI keys/djmd,
  BRAW slate, colr/CICP — gated by enabled families;
* model/serial — proven metadata keys only: DJI ``com.dji.camera.*`` keys,
  BRAW slate ``camera_type``/``manufacturer``, Panasonic P2 ``<ModelName>``.
  Sony NRT carries no proven device field → model stays unknown;
* resolution — video-track header: ``stsd`` visual sample entry (encoded
  dimensions), fallback ``tkhd`` (display dimensions, 16.16 fixed point);
* audio — ``stsd`` audio sample entry (channels / sample size / rate); for
  WAV/BWF the ``fmt `` chunk (+ ``bext`` marks BWF).  Anything else (mp3,
  flac, aiff) is not parsed → honest unknowns.

Unknown facets stay ``None`` with a human-readable reason on
:class:`ProbeResult` — never guessed from filenames.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO, Final

from .detect import Detection, detect
from .detect import boxes as boxes_mod
from .detect.registry import FamilyStatus
from .detect_ext import apple as apple_ext
from .detect_ext import gopro as gopro_ext
from .detect_ext import insta360 as insta360_ext
from .families import FAMILIES
from .naming import DeviceKey, FileProfile, MediaKind, is_sidecar_of

__all__ = [
    "ProbeResult",
    "AUDIO_SUFFIXES",
    "MEDIA_SUFFIXES",
    "VIDEO_SUFFIXES",
    "default_families",
    "probe_file",
]

_VIDEO_SUFFIXES: Final = frozenset(
    {
        ".mp4",
        ".mov",
        ".m4v",
        ".mxf",
        ".mts",
        ".m2ts",
        ".avi",
        ".mkv",
        ".webm",
        ".braw",
        ".osv",
        ".lrf",
        ".lrv",
        ".insv",
        ".insp",
    }
)

_AUDIO_SUFFIXES: Final = frozenset({".wav", ".bwf", ".mp3", ".flac", ".aif", ".aiff", ".m4a"})
MEDIA_SUFFIXES = _VIDEO_SUFFIXES | _AUDIO_SUFFIXES
VIDEO_SUFFIXES = _VIDEO_SUFFIXES
AUDIO_SUFFIXES = _AUDIO_SUFFIXES

# Vendor wording for proven canon gamma ids (mirrors ColorSetup inspector).
_GAMMA_LABELS: Final[dict[str, str]] = {
    "s-log3-cine": "S-Log3.Cine",
    "s-log3": "S-Log3",
    "s-log2": "S-Log2",
    "v-log": "V-Log",
    "d-log": "D-Log",
    "d-log-m": "D-Log M",
    "d-log2": "D-Log2",
    "d-cinelike": "D-Cinelike",
    "hlg": "Rec.2100 HLG",
    "pq": "PQ",
    "rec709": "Rec.709",
    # Panasonic P2 XML writes the standard gamma as ``HD``; on a live GH7 clip
    # it is always paired with ``CaptureGamut=BT.709`` (2026-12-12) — the
    # standard Rec.709 pair, not a log profile.
    "hd": "Rec.709",
    # Sony NRT XML writes Cine4 as ``ex-cine4`` (owner decision 2026-12-12:
    # show the human-readable profile in the folder token → ``cine4``).
    "ex-cine4": "Cine4",
}

# Proven device-identity keys (T1): DJI keys verified on live Pocket 4P
# samples in resolve-color-setup tests; BRAW slate ``camera_type``/``
# manufacturer`` proven on live BRAW files; P2 ``<ModelName>`` sits in the
# same XML the gamma detector reads.
_DJI_MODEL_KEY: Final = "com.dji.camera.CameraModel"
_DJI_SERIAL_KEY: Final = "com.dji.camera.CameraSerialNumber"
_P2_MODEL_RE: Final = re.compile(r"<ModelName>\s*([^<]+?)\s*</ModelName>", re.IGNORECASE)
_GLOBAL_CLIP_ID_RE: Final = re.compile(r"<GlobalClipID>\s*([0-9A-Fa-f]+)\s*</GlobalClipID>", re.IGNORECASE)
_P2_MANUFACTURER_RE: Final = re.compile(r"<Manufacturer>\s*([^<]+?)\s*</Manufacturer>", re.IGNORECASE)
_DATE_RE: Final = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass(frozen=True)
class ProbeResult:
    """Probe outcome: the profile plus why each unknown facet stayed unknown."""

    profile: FileProfile
    gamma_source: str | None = None  # e.g. "nrt", "p2-xml", "dji-meta", "colr"
    gamma_reason: str | None = None
    model_reason: str | None = None
    resolution_reason: str | None = None
    audio_reason: str | None = None
    date_reason: str | None = None  # why the BWF record date is unknown

    @property
    def unknown_reasons(self) -> dict[str, str]:
        """Facet → reason map for the report (only facets that are unknown).

        Gamma and resolution have no slot in the audio-recorder folder
        contract (``rec_<NN>…``), so their unknowns are not reported.
        """
        out: dict[str, str] = {}
        if self.gamma_reason and self.profile.kind is not MediaKind.AUDIO:
            out["gamma"] = self.gamma_reason
        if self.model_reason:
            out["model"] = self.model_reason
        if self.resolution_reason and self.profile.kind is not MediaKind.AUDIO:
            out["resolution"] = self.resolution_reason
        if self.audio_reason:
            out["audio"] = self.audio_reason
        return out


def default_families() -> frozenset[str]:
    """Families proven and enabled by default (merged manufacturer view).

    Canon rule: READY + default_enabled.  Local spec-derived extensions
    (GoPro) are included; NEEDS_SAMPLE manufacturers are not probed until
    the owner provides a sample.
    """
    return frozenset(
        family_id
        for family_id, info in FAMILIES.items()
        if info.status is FamilyStatus.READY and info.default_enabled
    )


def probe_file(
    path: str | Path,
    *,
    enabled_families: frozenset[str] | None = None,
) -> ProbeResult:
    """Probe one file into a profile; unknown facets stay ``None`` + reason."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in _VIDEO_SUFFIXES:
        kind, role = MediaKind.VIDEO, "cam"
    elif suffix in _AUDIO_SUFFIXES:
        kind, role = MediaKind.AUDIO, "rec"
    else:
        kind, role = MediaKind.UNKNOWN, "dev"

    if kind is MediaKind.UNKNOWN:
        return _unknown_container(p, role)

    gamma_label, gamma_source, gamma_reason = _probe_gamma(p, enabled_families)
    vendor, model, serial, model_reason = _probe_identity(p)
    if kind is MediaKind.AUDIO and suffix in {".wav", ".bwf"} and model is None:
        originator, scene = _read_bext_identity(p)
        if originator:
            # Live-verified (Zoom F3 card, 2026-12-10): BWF Originator carries
            # the recorder model ("ZOOM F3"); vendor prefix split off.
            if originator.upper().startswith("ZOOM"):
                vendor, model = "Zoom", originator[4:].strip()
            else:
                model = originator
            model_reason = None
        # D44 (owner): Zoom writes no recorder serial anywhere (Originator-
        # Reference empty — live-verified; EBU R99 reserves it for exactly
        # that serial, BWFMetaEdit/H6 dumps confirm Zoom blanks it).  The
        # separator the owner chose instead: the exact scene name, which is
        # written into every file (bext zSCENE, mirrored in iXML <SCENE>).
        # Zoom's scene already carries the user-defined file-name prefix
        # (e.g. ZOOM_F3_MIC vs ZOOM_F3_SUM), so scene+filename-template is
        # one metadata fact, not two — the filename itself is never read.
        # Different exact scenes on same-model recorders therefore separate
        # into rec1/rec2 — audio only, video identity untouched.
        if vendor == "Zoom" and serial is None:
            serial = _scene_serial(scene) or _scene_serial(_read_ixml_scene(p) or "")
    if vendor is None and kind is MediaKind.AUDIO:
        model_reason = model_reason or "WAV/BWF-заголовок не содержит модели устройства"

    record_date: str | None = None
    resolution_reason: str | None
    if kind is MediaKind.AUDIO and suffix in {".wav", ".bwf"}:
        channels, bit_depth, sample_rate, record_date, audio_reason = _probe_wav(p)
        width = height = None
        resolution_reason = "у звука нет разрешения"
    else:
        width, height, resolution_reason = _probe_iso_video(p)
        channels, bit_depth, sample_rate, audio_reason = _probe_iso_audio(p)
        if (
            width
            and height
            and width == height
            and suffix in {".osv", ".insv"}
            and (suffix == ".osv" or _video_track_count(p) >= 2)
        ):
            # D19/D47: a square container is one lens half; the stitched 360
            # frame is 2:1.  .OSV (DJI Osmo 360) is always the lens pair;
            # .INSV only when the file really carries two video tracks — a
            # split-file half or a single-lens recording is not a pair and
            # keeps its own geometry.
            width *= 2
        if kind is MediaKind.AUDIO:
            resolution_reason = "у звука нет разрешения"
            width = height = None
        # D46 (owner): proven container creation date for the plan-table
        # «Дата» column — ISO-BMFF mvhd creation_time (Mac epoch, UTC).
        # Display facet only; the audio date filter above still applies
        # to WAV/BWF bext dates (kind check there), video stays unfiltered.
        record_date = _iso_creation_date(p)

    profile = FileProfile(
        path=p,
        device=DeviceKey(role=role, vendor=vendor, model=model or "Unknown", serial=serial),
        kind=kind,
        gamma_label=gamma_label,
        width=width,
        height=height,
        audio_channels=channels,
        audio_bit_depth=bit_depth,
        sample_rate=sample_rate,
        record_date=record_date,
    )
    return ProbeResult(
        profile=profile,
        gamma_source=gamma_source,
        gamma_reason=gamma_reason,
        model_reason=model_reason,
        resolution_reason=resolution_reason,
        audio_reason=audio_reason,
        date_reason=None if record_date else "дата записи в заголовке не читается",
    )


# ---- unknown containers ----------------------------------------------------


def _unknown_container(p: Path, role: str) -> ProbeResult:
    return ProbeResult(
        profile=FileProfile(
            path=p,
            device=DeviceKey(role=role, vendor=None, model="Unknown"),
            kind=MediaKind.UNKNOWN,
        ),
        gamma_reason="тип контейнера не распознан",
        model_reason="тип контейнера не распознан",
        resolution_reason="тип контейнера не распознан",
        audio_reason="тип контейнера не распознан",
    )


# ---- gamma (vendored detector registry) ------------------------------------


def _probe_gamma(
    p: Path,
    enabled_families: frozenset[str] | None,
) -> tuple[str | None, str | None, str | None]:
    families = default_families() if enabled_families is None else enabled_families
    det: Detection = detect(p, enabled_families=families)
    if det.detected:
        label = det.note or _GAMMA_LABELS.get(det.gamma or "") or det.gamma
        return label, det.source, None
    # D48: Apple Log / Log 2 are signalled only by the colr attachment set
    # (unspecified transfer + BT.2020 matrix) plus Apple's own identity keys,
    # so they are read after the vendor registry, never guessed from names.
    apple_log = apple_ext.apple_log_gamma(p)
    if apple_log is not None:
        return apple_log[0], "colr", None
    return None, None, det.skip_reason or "профиль не найден в файле"


# ---- device identity (proven keys only) ------------------------------------


def _probe_identity(p: Path) -> tuple[str | None, str | None, str | None, str | None]:
    """Return ``(vendor, model, serial, model_reason)`` from proven keys."""
    keys = _read_keys(p)
    apple_model = _apple_model(keys)  # QuickTime keys: native iPhone + BMD Cam
    if apple_model is not None:
        return "Apple", apple_model, None, None
    if _DJI_MODEL_KEY in keys or _DJI_SERIAL_KEY in keys:
        return (
            "DJI",
            keys.get(_DJI_MODEL_KEY),
            keys.get(_DJI_SERIAL_KEY),
            None if _DJI_MODEL_KEY in keys else "ключи DJI есть, модели в них нет",
        )
    if keys.get("camera_type") and "Blackmagic" in keys.get("manufacturer", ""):
        return "Blackmagic", keys["camera_type"], None, None
    vendor, model, p2_serial = _read_p2_identity(p)
    if vendor is not None:
        return vendor, model, p2_serial, None
    sidecar = _read_sony_sidecar_identity(p)
    if sidecar is not None:
        # D41 (owner): Sony writes the sidecar serial as the 0xFFFFFFFF
        # placeholder, but the MP4's own KLV camera metadata carries the
        # real body serial («ILCE-7SM3 4500307») — two bodies of one model
        # separate by it (live-verified on the owner's archive).
        if sidecar[2] is None:
            embedded = _read_sony_mp4_identity(p)
            if embedded is not None and embedded[0] == sidecar[1]:
                return sidecar[0], sidecar[1], embedded[1], None
        return sidecar
    nrt = _read_sony_nrt_identity(p)  # D47: in-file NRT XML, no sidecar needed
    if nrt is not None:
        vendor, model = nrt
        embedded = _read_sony_mp4_identity(p)
        serial = embedded[1] if embedded is not None and embedded[0] == model else None
        return vendor, model, serial, None
    embedded = _read_sony_mp4_identity(p)  # D41: no sidecar on the card
    if embedded is not None:
        return "Sony", embedded[0], embedded[1], None
    djmd = _read_djmd_identity(p)
    if djmd is not None:
        name, serial = djmd
        if name is None:
            # Live-verified (Mavic 3, owner archive 2026-12-12): DJI MOV
            # clips without mdta keys still write the product id into the
            # classic QuickTime ``©too`` atom («DJIMavic3»); use it only
            # when a DJI ``djmd`` track already proves the vendor.
            product = _read_udta_product_name(p)
            if product is not None and product.upper().startswith("DJI"):
                name = product
        vendor = "DJI" if name or serial else None
        return (
            vendor,
            name,
            serial,
            None if name else "djmd есть, имени устройства в нём нет",
        )
    gopro_model, gopro_serial = gopro_ext.gopro_body_identity(p)  # DVNM + DVID
    if gopro_model is not None:
        # Official GPMF spec (DVNM/DVID); no live GoPro sample yet (D41).
        return "GoPro", gopro_model, gopro_serial, None
    insta_model, insta_serial, _firmware = insta360_ext.insta360_identity(p)
    if insta_model is not None or insta_serial is not None:
        # INSV ExtraInfo v3, record 1 (community spec + live X4 sample, D47).
        return "Insta360", insta_model, insta_serial, None
    return None, None, None, "ключи модели/серийника в контейнере отсутствуют"


_APPLE_LENS_SUFFIX_RE: Final = re.compile(r"\s+\d+(?:\.\d+)?mm$")


def _apple_model(keys: dict[str, str]) -> str | None:
    """iPhone/iPad model from the official QuickTime metadata keys.

    Apple documents ``com.apple.quicktime.make``/``.model`` (QuickTime
    Metadata Keys).  Live-verified 2026-12-12: native Camera writes
    ``make=Apple``, ``model=iPhone 17 Pro``; Blackmagic Cam writes no make
    but ``model=Apple iPhone 17 Pro 100mm`` (lens appended).  The lens token
    is stripped so the two apps group as one phone body.
    """
    raw = keys.get("com.apple.quicktime.model", "").strip()
    if not raw:
        return None
    make = keys.get("com.apple.quicktime.make", "").strip()
    if make.lower() != "apple" and not raw.lower().startswith("apple "):
        return None
    model = raw[6:].strip() if raw.lower().startswith("apple ") else raw
    model = _APPLE_LENS_SUFFIX_RE.sub("", model).strip()
    return model or None


def _read_djmd_identity(p: Path) -> tuple[str | None, str | None] | None:
    """Device name + serial from the DJI ``djmd`` protobuf stream.

    Live-verified (owner archive 2026-12-10, Osmo Nano / Osmo 360):
    ``ProductMeta(1).device(1)`` carries field 10 = device name
    («DJI Osmo Nano», «Osmo 360») and field 5 = serial.  Reading happens
    here, not in the vendored canon (gamma logic stays untouched).
    """
    from .detect.dji import _djmd_sample, _fields

    sample = _djmd_sample(p)
    if not sample:
        return None
    for field, wire, value in _fields(sample):
        if field != 1 or wire != 2 or not isinstance(value, bytes):
            continue
        for sub, sub_wire, sub_value in _fields(value):
            if sub != 1 or sub_wire != 2 or not isinstance(sub_value, bytes):
                continue
            name: str | None = None
            serial: str | None = None
            for leaf, leaf_wire, leaf_value in _fields(sub_value):
                if leaf_wire != 2 or not isinstance(leaf_value, bytes):
                    continue
                text = leaf_value.decode("ascii", "replace").strip()
                text = "".join(ch for ch in text if ch.isprintable()).strip()
                if leaf == 10 and text:
                    name = text
                elif leaf == 5 and text and _DJI_SN_RE.fullmatch(text):
                    serial = text
            if name or serial:
                return name, serial
    return None, None  # djmd track proven; identity fields absent (Mavic 3)


_DJI_SN_RE: Final = re.compile(r"[0-9A-Z]{13,20}")


_SONY_NRT_LIMIT: Final = 128 * 1024


def _read_sony_nrt_identity(p: Path) -> tuple[str, str] | None:
    """``(vendor, model)`` from the in-file NRT XML tail (D47).

    Sony appends the same NonRealTimeMeta XML to the clip itself — the
    ``<Device manufacturer modelName serialNo/>`` element.  Live-verified
    2026-12-12 on the owner's archive (a6500 ``ILCE-6500``, a7 III
    ``ILCE-7M3``, a7S III ``ILCE-7SM3``): the XML sits in the last ~2 KB;
    the serial is the 0xFFFFFFFF placeholder, so the model is the only
    proven fact.  Without this, archive clips copied away from their M01
    sidecar stayed ``Unknown``.
    """
    if p.suffix.lower() not in _VIDEO_SUFFIXES:
        return None
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            if end <= 0:
                return None
            fh.seek(max(0, end - _SONY_NRT_LIMIT))
            tail = fh.read(min(end, _SONY_NRT_LIMIT))
    except OSError:
        return None
    device = _SONY_DEVICE_RE.search(tail.decode("utf-8", "replace"))
    if device is None:
        return None
    return device.group("vendor"), device.group("model")


def _read_udta_product_name(p: Path) -> str | None:
    """Value of the classic QuickTime ``©too`` atom (DJI product id), or None.

    Live-verified on the owner's Mavic 3 clip (2026-12-12): the drone MOV has
    no mdta keys, but ``moov/udta/meta/ilst/©too`` carries «DJIMavic3».
    Kept as a *fallback only* — the caller has already proven a DJI ``djmd``
    track and the value must start with ``DJI``, so another camera's encoder
    string can never become a model.
    """
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            item = _find_too_box(fh, 0, end)
            if item is None:
                return None
            payload = boxes_mod.read_payload(fh, item, limit=4096)
            if payload is None or len(payload) < 16 or payload[4:8] != b"data":
                return None
            text = payload[16:].split(b"\x00")[0].decode("utf-8", "replace").strip()
            return text if text and all(ch.isprintable() for ch in text) else None
    except OSError:
        return None


def _find_too_box(fh: BinaryIO, start: int, end: int, *, depth: int = 0) -> boxes_mod.Box | None:
    """First ``©too`` box below ``start`` (nested ``meta`` may be a FullBox)."""
    if depth > 12:
        return None
    for box in boxes_mod.open_boxes(fh, start, end):
        if box.btype == b"\xa9too":
            return box
        if box.btype in boxes_mod.CONTAINER_TYPES:
            found = _find_too_box(fh, box.payload, box.end, depth=depth + 1)
            if found is not None:
                return found
        elif box.btype == b"meta":
            # Nested QuickTime meta occurs both plain and as a FullBox;
            # the wrong offset simply yields no boxes.
            for child in (box.payload, box.payload + 4):
                found = _find_too_box(fh, child, box.end, depth=depth + 1)
                if found is not None:
                    return found
    return None


def _read_sony_sidecar_identity(p: Path) -> tuple[str, str, str | None, str | None] | None:
    """``<Device manufacturer modelName serialNo/>`` from the Sony sidecar XML.

    Live-verified on the owner's XAVC-S card (2026-12-10, ``Air9265M01.XML``):
    Sony clips carry ``M01``-suffixed NRT sidecars whose Device element names
    the camera.  The serial ``4294967295`` (0xFFFFFFFF) is a placeholder, not
    a real serial — it is ignored (device stays card-scoped, D2).
    """
    try:
        for candidate in p.parent.iterdir():
            if candidate.suffix.lower() != ".xml" or not is_sidecar_of(p, candidate):
                continue
            text = candidate.read_text(encoding="utf-8", errors="replace")[:_SIDECAR_LIMIT]
            device = _SONY_DEVICE_RE.search(text)
            if device is None:
                continue
            serial = device.group("serial")
            if serial == "4294967295":
                serial = None
            return device.group("vendor"), device.group("model"), serial, None
    except OSError:
        return None
    return None


# D41: Sony KLV camera metadata inside the MP4 carries «<model> <serial>»
# (live-verified 2026-12-10 on the owner's card + archive: «ILCE-7SM3
# 4500307» at ~256 KiB into every clip of that body; a second body reads
# 3786497).  The sidecar serialNo is a 0xFFFFFFFF placeholder, so this
# embedded pair is the only per-body identity Sony provides.
_SONY_EMBEDDED_RE: Final = re.compile(rb"((?:ILCE|ILME|NEX|DSC)-[A-Z0-9]{2,}(?:-[A-Z0-9]+)?) (\d{7})\x00")
_SONY_EMBEDDED_LIMIT: Final = 4 * 1024 * 1024


def _read_sony_mp4_identity(p: Path) -> tuple[str, str] | None:
    """(model, body serial) from the KLV packet in the MP4 head (D41)."""
    try:
        with p.open("rb") as fh:
            budget = _SONY_EMBEDDED_LIMIT
            overlap = b""
            while budget > 0:
                chunk = fh.read(min(256 * 1024, budget))
                if not chunk:
                    break
                budget -= len(chunk)
                data = overlap + chunk
                match = _SONY_EMBEDDED_RE.search(data)
                if match is not None:
                    return match.group(1).decode("ascii"), match.group(2).decode("ascii")
                overlap = data[-64:]  # a match may straddle the chunk edge
    except OSError:
        return None
    return None


_SONY_DEVICE_RE: Final = re.compile(
    r'<Device\s+manufacturer="(?P<vendor>[^"]+)"\s+modelName="(?P<model>[^"]+)"'
    r'(?:\s+serialNo="(?P<serial>[^"]*)")?',
    re.IGNORECASE,
)
_SIDECAR_LIMIT: Final = 1024 * 1024


def _read_keys(p: Path) -> dict[str, str]:
    """QuickTime meta keys; for BRAW the ``moov`` sits at the tail."""
    from .detect.qtmeta import read_metadata_keys

    if p.suffix.lower() == ".braw":
        moov = boxes_mod.find_tail_box(p, b"moov")
        if moov is not None:
            return read_metadata_keys(p, start=moov)
    return read_metadata_keys(p)


def _read_p2_identity(p: Path) -> tuple[str | None, str | None, str | None]:
    """``<Manufacturer>``/``<ModelName>`` + UMID body fingerprint (D41).

    Panasonic writes no serial into the P2 XML, but the UMID
    ``<GlobalClipID>`` carries a body-constant segment (hex chars 32:48)
    that is identical across clips/cards/dates of one GH7 (live-verified
    2026-12-10 on four separate shoots); the per-clip counter sits in
    chars 48:56.  Used as the serial fingerprint: if a second body shared
    it, separation degrades to today's merge — never a false split.
    """
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            for box in boxes_mod.open_boxes(fh, 0, end):
                if box.btype != b"meta":
                    continue
                for inner in boxes_mod.open_boxes(fh, box.payload + 4, box.end):
                    if inner.btype != b"xml " or inner.size > 1024 * 1024:
                        continue
                    text = boxes_mod.read_payload(fh, inner).decode("utf-8", "replace")
                    if "P2:CameraMetadata" not in text and "Panasonic" not in text:
                        continue
                    manufacturer = _P2_MANUFACTURER_RE.search(text)
                    model = _P2_MODEL_RE.search(text)
                    if manufacturer or model:
                        umid = _GLOBAL_CLIP_ID_RE.search(text)
                        serial = f"UMID{umid.group(1)[32:48]}" if umid and len(umid.group(1)) >= 48 else None
                        return (
                            manufacturer.group(1) if manufacturer else "Panasonic",
                            model.group(1) if model else None,
                            serial,
                        )
    except OSError:
        return None, None, None
    return None, None, None


# ---- ISO-BMFF track headers ------------------------------------------------


@dataclass(frozen=True)
class _Track:
    handler: bytes
    tkhd_dims: tuple[int, int] | None
    entry: bytes | None  # stsd first-entry payload


def _iso_tracks(p: Path) -> list[_Track]:
    tracks: list[_Track] = []
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            if end <= 0:
                return tracks
            for top in boxes_mod.open_boxes(fh, 0, end):
                if top.btype != b"moov":
                    continue
                for trak in boxes_mod.open_boxes(fh, top.payload, top.end):
                    if trak.btype != b"trak":
                        continue
                    tracks.append(_read_trak(fh, trak))
    except OSError:
        return tracks
    return tracks


def _read_trak(fh: BinaryIO, trak: boxes_mod.Box) -> _Track:
    handler = b""
    tkhd_dims: tuple[int, int] | None = None
    entry: bytes | None = None
    for child in boxes_mod.open_boxes(fh, trak.payload, trak.end):
        if child.btype == b"tkhd":
            tkhd_dims = _tkhd_dims(boxes_mod.read_payload(fh, child, limit=256))
        elif child.btype == b"mdia":
            for media in boxes_mod.open_boxes(fh, child.payload, child.end):
                if media.btype == b"hdlr":
                    head = boxes_mod.read_payload(fh, media, limit=64)
                    handler = head[8:12] if len(head) >= 12 else b""
                elif media.btype == b"minf":
                    for info in boxes_mod.open_boxes(fh, media.payload, media.end):
                        if info.btype != b"stbl":
                            continue
                        for leaf in boxes_mod.open_boxes(fh, info.payload, info.end):
                            if leaf.btype == b"stsd":
                                entry = _stsd_entry(boxes_mod.read_payload(fh, leaf))
    return _Track(handler=handler, tkhd_dims=tkhd_dims, entry=entry)


def _tkhd_dims(payload: bytes) -> tuple[int, int] | None:
    """Track width/height from ``tkhd`` (16.16 fixed point per ISO 14496-12)."""
    if len(payload) < 76:
        return None
    offset = 80 if payload[0] == 1 else 68
    if len(payload) < offset + 8:
        return None
    width = int.from_bytes(payload[offset : offset + 4], "big")
    height = int.from_bytes(payload[offset + 4 : offset + 8], "big")
    if width == 0 and height == 0:
        return None
    return round(width / 65536), round(height / 65536)


def _stsd_entry(payload: bytes | None) -> bytes | None:
    """First sample-entry payload of ``stsd`` (``None`` when malformed)."""
    if payload is None or len(payload) < 16:
        return None
    size = int.from_bytes(payload[8:12], "big")
    if size < 16 or 8 + size > len(payload):
        return None
    return payload[16 : 8 + size]


def _entry_dims(entry: bytes) -> tuple[int, int] | None:
    """Encoded width/height of a visual sample entry (offsets per ISO 14496-12)."""
    if len(entry) < 28:
        return None
    width = int.from_bytes(entry[24:26], "big")
    height = int.from_bytes(entry[26:28], "big")
    if width == 0 and height == 0:
        return None
    return width, height


def _entry_audio(entry: bytes) -> tuple[int, int, int] | None:
    """``(channels, sample_size, sample_rate)`` of an audio sample entry.

    Layout per ISO 14496-12: SampleEntry header (8 bytes) + version/revision/
    vendor (8) → channels@16, sample size@18, rate@24 (16.16 fixed).
    """
    if len(entry) < 28:
        return None
    channels = int.from_bytes(entry[16:18], "big")
    sample_size = int.from_bytes(entry[18:20], "big")
    sample_rate = int.from_bytes(entry[24:28], "big") >> 16  # 16.16 fixed point
    if channels == 0:
        return None
    return channels, sample_size, sample_rate


_MAC_EPOCH_UNIX_DELTA: Final = 2_082_844_800  # seconds 1904-01-01 → 1970-01-01


def _iso_creation_date(p: Path) -> str | None:
    """Proven ``mvhd`` creation date (YYYY-MM-DD, UTC) or ``None``.

    ISO-BMFF FullBox: version/flags (4 B), then creation_time — u32 for
    version 0, u64 for version 1 — in seconds since 1904-01-01 UTC.
    Zero/absent/implausible values stay unknown (never guessed).
    """
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            end = fh.tell()
            if end <= 0:
                return None
            for top in boxes_mod.open_boxes(fh, 0, end):
                if top.btype != b"moov":
                    continue
                for child in boxes_mod.open_boxes(fh, top.payload, top.end):
                    if child.btype != b"mvhd":
                        continue
                    # limit bounds the whole box size (mvhd ≈ 100–120 B), not bytes read
                    payload = boxes_mod.read_payload(fh, child, limit=1024)
                    if payload is None or len(payload) < 8:
                        return None
                    if payload[0] == 1:
                        if len(payload) < 12:
                            return None
                        created = int.from_bytes(payload[4:12], "big")
                    else:
                        created = int.from_bytes(payload[4:8], "big")
                    unix_ts = created - _MAC_EPOCH_UNIX_DELTA
                    # Plausible recording window only; 0/garbage stays unknown.
                    if not 946_684_800 <= unix_ts <= 4_102_444_800:  # 2000..2100
                        return None
                    return datetime.fromtimestamp(unix_ts, tz=UTC).date().isoformat()
            return None
    except OSError:
        return None


def _video_track_count(p: Path) -> int:
    """Number of video tracks (used to tell a 360 lens pair from a half)."""
    return sum(1 for track in _iso_tracks(p) if track.handler == b"vide")


def _probe_iso_video(p: Path) -> tuple[int | None, int | None, str | None]:
    tracks = _iso_tracks(p)
    for track in tracks:
        if track.handler != b"vide":
            continue
        dims = _entry_dims(track.entry) if track.entry else None
        if dims is None:
            dims = track.tkhd_dims
        if dims is not None:
            return dims[0], dims[1], None
    if any(track.handler == b"vide" for track in tracks):
        return None, None, "видеодорожка есть, размеры в заголовках не читаются"
    return None, None, "видеодорожка в контейнере не найдена"


def _probe_iso_audio(p: Path) -> tuple[int | None, int | None, int | None, str | None]:
    tracks = _iso_tracks(p)
    for track in tracks:
        if track.handler != b"soun" or track.entry is None:
            continue
        audio = _entry_audio(track.entry)
        if audio is not None:
            channels, sample_size, sample_rate = audio
            return (
                channels,
                sample_size or None,
                sample_rate or None,
                None if sample_size else "каналы есть, битность в заголовке нулевая",
            )
    if any(track.handler == b"soun" for track in tracks):
        return None, None, None, "аудиодорожка есть, разметка в заголовке не читается"
    return None, None, None, "аудиодорожка в контейнере не найдена"


# ---- WAV/BWF ---------------------------------------------------------------


_SCENE_RE: Final = re.compile(r"<SCENE>\s*([^<]*?)\s*</SCENE>", re.IGNORECASE)


def _scene_serial(scene: str | None) -> str | None:
    """D44 (owner): device-token from the exact Zoom scene name, or ``None``.

    Zoom writes no recorder serial into WAV/BWF (live-verified), so the
    owner-chosen separator is the scene name recorded in every file.  The
    scene is kept whole, whatever it contains: the owner's ``_MIC``/``_SUM``
    prefixes are his own recorder settings, not a Zoom default and not a
    special case in code.  Two recorders left on the identical default
    scene (and identical file-name template) yield identical tokens and
    merge — no scene+template combination can separate them either.
    The file name itself is never consulted.
    """
    if not scene:
        return None
    cleaned = re.sub(r"\s+", "_", scene.strip().strip("\x00").upper()).strip("_")
    return f"scene:{cleaned}" if cleaned else None


def _scene_from_bext_description(description: str) -> str | None:
    """Zoom ``zSCENE=`` line from the bext Description field (live F3)."""
    for line in re.split(r"\r\n|\r|\n", description):
        key, sep, value = line.partition("=")
        if sep and key.strip().strip("\x00").upper() == "ZSCENE":
            scene = value.strip().strip("\x00").strip()
            return scene or None
    return None


def _read_bext_identity(p: Path) -> tuple[str | None, str | None]:
    """``(bext Originator, bext zSCENE)`` for WAV/BWF, either may be ``None``.

    Layout (EBU Tech 3285): Description[256] Originator[32]
    OriginatorReference[32] … Zoom stores its scene in Description as a
    ``zSCENE=`` line (live-verified on the owner's F3 cards, 2026-12-11).
    """
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            pos = 12
            while pos + 8 <= size:
                fh.seek(pos)
                chunk_head = fh.read(8)
                if len(chunk_head) < 8:
                    break
                cid, csize = struct.unpack("<4sI", chunk_head)
                if cid == b"data":
                    break
                if cid == b"bext" and csize >= 288:
                    head = fh.read(288)
                    description = head[:256].decode("ascii", "replace")
                    originator = head[256:288].rstrip(b"\x00").decode("ascii", "replace").strip()
                    return originator or None, _scene_from_bext_description(description)
                pos += 8 + csize + (csize & 1)
    except OSError:
        return None, None
    return None, None


def _read_ixml_scene(p: Path) -> str | None:
    """``<SCENE>`` from the WAV ``iXML`` chunk (fallback for D44), or ``None``."""
    try:
        with p.open("rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            pos = 12
            while pos + 8 <= size:
                fh.seek(pos)
                chunk_head = fh.read(8)
                if len(chunk_head) < 8:
                    break
                cid, csize = struct.unpack("<4sI", chunk_head)
                if cid == b"data":
                    break
                if cid == b"iXML":
                    xml = fh.read(min(csize, 1_000_000)).decode("utf-8", "replace")
                    match = _SCENE_RE.search(xml)
                    return match.group(1).strip() or None if match else None
                pos += 8 + csize + (csize & 1)
    except OSError:
        return None
    return None


def _probe_wav(p: Path) -> tuple[int | None, int | None, int | None, str | None, str | None]:
    """``(channels, bit_depth, sample_rate, record_date, reason)`` from chunks.

    ``fmt `` carries channels/rate/depth; ``bext`` (BWF, EBU Tech 3285) carries
    the proven OriginationDate (YYYY-MM-DD) used by the audio date filter.
    """
    try:
        with p.open("rb") as fh:
            head = fh.read(12)
            if len(head) < 12 or head[:4] != b"RIFF" or head[8:12] != b"WAVE":
                return None, None, None, None, "файл не RIFF/WAVE"
            size = p.stat().st_size
            fmt: bytes | None = None
            bext_date: str | None = None
            pos = 12
            while pos + 8 <= size:
                fh.seek(pos)
                chunk_head = fh.read(8)
                if len(chunk_head) < 8:
                    break
                cid, csize = struct.unpack("<4sI", chunk_head)
                if cid == b"fmt " and fmt is None:
                    body = fh.read(min(csize, 40))
                    if len(body) >= 16:
                        fmt = body
                elif cid == b"bext" and csize >= 338:
                    # Description[256] Originator[32] OriginatorReference[32]
                    # OriginationDate[10] OriginationTime[8]
                    raw = fh.read(338)[320:330]
                    text = raw.decode("ascii", "replace").strip()
                    bext_date = text if _DATE_RE.fullmatch(text) else None
                pos += 8 + csize + (csize & 1)
            if fmt is None:
                return None, None, None, bext_date, "fmt -chunk не найден"
            channels, sample_rate, _avg, _block, bit_depth = struct.unpack("<HIIHH", fmt[2:16])
            return (
                channels or None,
                bit_depth or None,
                sample_rate or None,
                bext_date,
                None,
            )
    except OSError as exc:
        return None, None, None, None, f"файл не читается: {exc}"
