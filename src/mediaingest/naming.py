"""Folder naming contract for ingested media (pure stdlib, no I/O).

Contract v2 — owner decision D9 (2026-12-10, hand-written style from the
live archive ``/Volumes/Sources/!2026``: ``cam1 a7s3 slog3 4K``):

* video:   ``cam<N> <model> <gamma-short> <resolution class>``
* audio:   ``rec<N> <model> <bit depth>``
* unknown: unknown facet renders as the token ``unknown`` in its own
  segment (never guessed); unknown media kind uses the ``dev`` prefix.

``<N>`` is the device number in order of first appearance, unpadded; groups
and numbers come from the same key logic as v1 (serial identity, per-device
folders).  Channels/bit depth stay out of video/audio names (owner decision)
but remain in the plan, ledger and report.  Gamma tokens are lowercase short
slugs of the vendor wording (S-Log3 → slog3); models are lowercase slugs of
the metadata value (ILME-FX3 → ilmefx3).
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

__all__ = [
    "DeviceKey",
    "FileProfile",
    "MediaKind",
    "assign_numbers",
    "device_identity",
    "folder_name",
    "gamma_short_token",
    "group_key",
    "is_proxy_file",
    "is_sidecar_of",
    "proxy_master_stems",
    "proxy_original_stem",
    "model_token",
    "plan_folders",
    "resolution_class",
    "sanitize_component",
]

_ILLEGAL: Final = re.compile(r'[\\/:*?"<>|]')
_WHITESPACE: Final = re.compile(r"\s+")
_SLUG_STRIP: Final = re.compile(r"[^0-9a-z]+")
_SIDECAR_TAIL_RE: Final = re.compile(r"(?:M\d+|[ _-]?\d+)?", re.IGNORECASE)


def is_proxy_file(path: Path, sibling_suffixes: Iterable[str] | None = None) -> bool:
    """Is this video a proxy (sub camera copy), not a master clip?

    Vendor conventions (official sources, verified 2026-12-13; see
    ``docs/ARCHITECTURE.md`` D51):

    * Sony — proxy in ``SUB``/``Sub`` (``M4ROOT``/``XDROOT``) with an
      ``S<NN>`` clip-name tail: ``Air9471S03.MP4`` ↔ ``Air9471.MP4``
      (live-verified on the owner's XAVC-S card; naming per Sony BRC-AM7
      Help Guide — ``S03``; VENICE manual — ``S02``).
    * Canon — ``_Proxy`` appended to the master stem (EOS R5 II, C400,
      C80 manuals): ``MVI_1234_Proxy.MP4`` ↔ ``MVI_1234.MP4``.
    * Panasonic Lumix — proxies in a sibling ``xxx_PRXY`` folder (or the
      CINE-style ``<number>S`` folder) on the other card; the proxy file
      name equals the master name (DC-GH7 manual).
    * Panasonic P2 — proxies in ``CONTENTS/PROXY`` (P2 card structure).
    * Nikon — proxy ``.MP4`` carries the master stem (official Z8 manual);
      only a same-stem ``.MOV`` master is used here — ``.NEV`` masters are
      not probed by this tool, so their ``.MP4`` stays a master (no data
      loss).
    * GoPro / Insta360 — ``.LRV`` low-res proxy next to the clip (GoPro
      ``GL010001.LRV`` ↔ ``GX010001.MP4``/``GH010001.MP4``; Insta360
      ``LRV_…`` ↔ ``VID_…`` and ``PRO_LRV_…`` ↔ ``PRO_VID_…``, see
      :func:`proxy_master_stems`).
    * DJI — ``.LRF`` low-res preview of the same-stem clip (D19).
    * Blackmagic — camera proxies may be ``.m4v`` in a ``Proxy`` folder or
      next to their ``.braw`` master (URSA Cine production guide); the
      Blackmagic Proxy Generator writes the usual ``Proxy`` subfolder too and
      its output is ``.mov`` (ProRes Proxy/LT) or ``.mp4``/``.m4v``
      (H.264/H.265) — all of them pair with the same-stem ``.braw`` master.

    ``sibling_suffixes`` feeds the same-stem conventions that need the
    card listing (name, not I/O, so this module stays pure): the suffixes
    of all files sharing the proxy stem in the same folder.
    """
    suffix = path.suffix.lower()
    if suffix in {".lrf", ".lrv"}:
        return True
    parent = path.parent.name
    if parent.upper() in {"SUB", "PROXY"}:
        return True
    if _LUMIX_PROXY_FOLDER_RE.search(parent) or _LUMIX_CINE_FOLDER_RE.fullmatch(parent):
        return True
    if _PROXY_TAIL_RE.search(path.stem):
        return True
    if _CANON_PROXY_STEM_RE.search(path.stem):
        return True
    if _INSTA360_PROXY_STEM_RE.fullmatch(path.stem):
        return True
    if sibling_suffixes is not None:
        siblings = {item.lower() for item in sibling_suffixes}
        for master_suffix, proxy_suffixes in _PROXY_BY_MASTER_SUFFIX.items():
            if suffix in proxy_suffixes and master_suffix in siblings:
                return True
    return False


_PROXY_TAIL_RE: Final = re.compile(r"S\d{2}$", re.IGNORECASE)
_CANON_PROXY_STEM_RE: Final = re.compile(r"_proxy$", re.IGNORECASE)
_LUMIX_PROXY_FOLDER_RE: Final = re.compile(r"_PRXY$", re.IGNORECASE)
_LUMIX_CINE_FOLDER_RE: Final = re.compile(r"\d{3}S$", re.IGNORECASE)
_INSTA360_PROXY_STEM_RE: Final = re.compile(r"(PRO_)?LRV_(\d{8}_\d{6})_(\d{2})_(\d+)$", re.IGNORECASE)
_INSTA360_LENS_TO_MASTER: Final[dict[str, str]] = {"01": "00", "11": "10"}
# GoPro chapters the low-res preview under a different letter than the master
# (``GL010001.LRV`` ↔ ``GX010001.MP4`` H.264 / ``GH010001.MP4`` HEVC).
# Open-source reference: Kdenlive ``data/externalproxies.rc`` (upstream).
_GOPRO_CHAPTER_PREFIXES: Final[dict[str, tuple[str, ...]]] = {"gl": ("gx", "gh")}
# Master suffix → proxy suffixes that share its stem in the same folder.
# Nikon only: a same-stem ``.MOV`` master has a ``.MP4`` proxy (official
# manual).  ``.NEV``/``.R3D`` masters are not ingested, so they are left out
# on purpose — their low-res companion must not vanish from the plan.
_PROXY_BY_MASTER_SUFFIX: Final[dict[str, frozenset[str]]] = {
    ".mov": frozenset({".mp4"}),
    # Blackmagic Proxy Generator: ProRes Proxy/LT → .mov, H.264/H.265 →
    # .mp4, camera-side URSA Cine proxies → .m4v; master is the .braw.
    ".braw": frozenset({".m4v", ".mov", ".mp4"}),
}


def proxy_master_stems(path: Path) -> tuple[str, ...]:
    """Candidate master stems of a proxy, most specific first.

    One stem is not always enough: GoPro chaptered proxies use ``GL`` for the
    preview and ``GX``/``GH`` for the master, Insta360 uses ``LRV_`` vs
    ``VID_`` (and ``PRO_LRV_`` vs ``PRO_VID_``).  The last candidate is always
    the proxy's own stem, which covers same-name conventions (DJI, Canon,
    Nikon, GOPR/GP).
    """
    stem = path.stem
    candidates: list[str] = []
    insta = _INSTA360_PROXY_STEM_RE.fullmatch(stem)
    if insta is not None:
        prefix, date, lens, seq = insta.groups()
        master_lens = _INSTA360_LENS_TO_MASTER.get(lens, lens)
        candidates.append(f"{prefix or ''}VID_{date}_{master_lens}_{seq}")
    else:
        canon = _CANON_PROXY_STEM_RE.sub("", stem)
        candidates.append(_PROXY_TAIL_RE.sub("", canon))
    if path.suffix.lower() == ".lrv" and stem[:2].lower() in _GOPRO_CHAPTER_PREFIXES:
        upper = stem[:2].isupper()
        chaptered = [
            (master_prefix.upper() if upper else master_prefix) + stem[2:]
            for master_prefix in _GOPRO_CHAPTER_PREFIXES[stem[:2].lower()]
        ]
        candidates[:0] = chaptered
    candidates.append(stem)
    unique: list[str] = []
    for candidate in candidates:
        if candidate and candidate not in unique:
            unique.append(candidate)
    return tuple(unique)


def proxy_original_stem(path: Path) -> str:
    """Master-clip stem of a proxy (``Air9471S03`` → ``Air9471``).

    Insta360 maps the preview name to its master: the ``LRV_`` prefix and the
    lens digit differ (``LRV_20250719_131555_01_012.lrv`` ↔
    ``VID_20250719_131555_00_012.insv``, ``PRO_LRV_…`` ↔ ``PRO_VID_…``);
    GoPro keeps the digits and swaps ``GL`` for ``GX``/``GH``; Canon/DJI keep
    the stem (Canon loses its ``_Proxy`` tail).  This returns the first
    candidate — see :func:`proxy_master_stems` for the full list.
    """
    return proxy_master_stems(path)[0]


def is_sidecar_of(video: Path, candidate: Path) -> bool:
    """Does ``candidate`` (XML sidecar) belong to ``video``?

    Proven tail patterns (owner archive 2026-12-10): same stem; Sony
    ``Air9265.MP4`` → ``Air9265M01.XML`` (stem + ``M<NN>``); DJI numeric
    tails ``_NNN``.  Unrelated XML never matches.
    """
    stem = video.stem.lower()
    other = candidate.stem.lower()
    if not other.startswith(stem):
        return False
    tail = other[len(stem) :]
    return bool(_SIDECAR_TAIL_RE.fullmatch(tail))


class MediaKind(StrEnum):
    VIDEO = "video"
    AUDIO = "audio"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class DeviceKey:
    """Physical-device identity: role + vendor + model (+ serial when read)."""

    role: str  # "cam" | "rec" | "dev"
    vendor: str | None
    model: str
    serial: str | None = None


@dataclass(frozen=True)
class FileProfile:
    """Proven metadata facets of one media file (unknowns stay ``None``)."""

    path: Path
    device: DeviceKey
    kind: MediaKind
    gamma_label: str | None = None
    width: int | None = None
    height: int | None = None
    audio_channels: int | None = None
    audio_bit_depth: int | None = None
    sample_rate: int | None = None  # report-only facet; not part of folder names (Q1)
    record_date: str | None = None  # proven date: BWF bext (audio filter) / ISO mvhd (video, D46)

    @property
    def resolution(self) -> str:
        return resolution_class(self.width, self.height)


def resolution_class(width: int | None, height: int | None) -> str:
    """Resolution class by the long edge: 8K / 4K / FullHD / HD / SD / unknown."""
    if not width or not height:
        return "unknown"
    long_edge = max(width, height)
    if long_edge >= 7680:
        return "8K"
    if long_edge >= 3840:
        return "4K"
    if long_edge >= 1920:
        return "FullHD"
    if long_edge >= 1280:
        return "HD"
    return "SD"


def sanitize_component(text: str | None, *, fallback: str) -> str:
    """Make one name segment filesystem-safe (illegal chars become ``_``)."""
    if text is None:
        return fallback
    cleaned = _WHITESPACE.sub(" ", _ILLEGAL.sub("_", text)).strip().strip(".").strip()
    return cleaned or fallback


def _slug(text: str | None) -> str:
    """Lowercase alphanumeric slug (``ILME-FX3`` → ``ilmefx3``)."""
    if not text:
        return ""
    return _SLUG_STRIP.sub("", text.lower())


def gamma_short_token(label: str | None) -> str:
    """Short lowercase gamma token: vendor wording → owner-style slug.

    Proven mappings live in ``_GAMMA_SHORT`` (S-Log3 → slog3, D-Log → dlog,
    Rec.2100 HLG → hlg, …); BMD wording gets short tokens (D15:
    «Blackmagic Design Film Gen 5» → ``bmdfilm5``); any other proven vendor
    label slugs generically.  No label → ``unknown`` (never guessed from
    filenames).
    """
    if not label:
        return "unknown"
    bmd = _BMD_GAMMA_RE.fullmatch(label.strip())
    if bmd:
        return f"bmd{bmd.group(1).lower()}{bmd.group(3) or ''}"
    short = _GAMMA_SHORT.get(label.strip())
    if short:
        return short
    return _slug(label) or "unknown"


_BMD_GAMMA_RE: Final = re.compile(
    r"^Blackmagic Design (Film|Video|Extended Video|Broadcast Film)( Gen (\d+))?$", re.IGNORECASE
)


_GAMMA_SHORT: Final[dict[str, str]] = {
    "S-Log3.Cine": "slog3cine",
    "S-Log3": "slog3",
    "S-Log2": "slog2",
    "V-Log": "vlog",
    "D-Log": "dlog",
    "D-Log M": "dlogm",
    "D-Log2": "dlog2",
    "D-Cinelike": "dcinelike",
    "Rec.2100 HLG": "hlg",
    "PQ": "pq",
    "Rec.709": "rec709",
}


def model_token(model: str | None) -> str:
    """Short lowercase model token from metadata (``Pocket 4P`` → ``pocket4p``).

    Proven aliases (owner archive / live cards, 2026-12-10): Sony
    ``ILCE-7SM3`` → ``a7s3``, ``ILME-FX3`` → ``fx3``, Zoom ``ZOOM F3`` →
    ``f3``, Panasonic ``DC-GH7`` → ``gh7``, Blackmagic ``Blackmagic Pocket
    Cinema Camera 4K`` → ``bmpcc4k`` (owner decision D15 — «pocket4k»
    rejected: confused with DJI Osmo Pocket), Insta360 ``Insta360 X4`` →
    ``x4`` (D47).  Aliases affect the folder token only — device identity
    (:class:`DeviceKey`) keeps the full metadata string, so grouping/serial
    logic never changes.
    """
    if not model:
        return "unknown"
    aliased = _MODEL_ALIAS_RE.sub(lambda m: f"a7s{m.group(1)}", model.strip())
    aliased = _FX_MODEL_ALIAS_RE.sub(lambda m: f"fx{m.group(1)}", aliased)
    aliased = _ZOOM_MODEL_ALIAS_RE.sub("", aliased)  # live 2026-12-10: "ZOOM F3" → f3
    aliased = _PANA_MODEL_ALIAS_RE.sub("", aliased)  # live 2026-12-10: "DC-GH7" → gh7
    aliased = _BMD_MODEL_ALIAS_RE.sub(lambda m: f"bmpcc{m.group(1)}{(m.group(2) or '').lower()}", aliased)
    aliased = _DJI_MODEL_ALIAS_RE.sub(
        "osmopocket4p", aliased
    )  # D16 (владелец, 2026-12-10: PP-041 = Pocket 4P)
    aliased = _DJI_NAME_ALIAS_RE.sub("", aliased)  # djmd names: "DJI Osmo Nano" → osmonano
    aliased = _DJI_COMPACT_ALIAS_RE.sub("", aliased)  # ©too product: "DJIMavic3" → mavic3
    aliased = _INSTA360_MODEL_ALIAS_RE.sub("", aliased)  # INSV: "Insta360 X4" → x4
    return _slug(aliased) or "unknown"


_MODEL_ALIAS_RE: Final = re.compile(r"^ILCE-7SM(\d)$", re.IGNORECASE)
_FX_MODEL_ALIAS_RE: Final = re.compile(r"^ILME-FX(\d+)$", re.IGNORECASE)
_ZOOM_MODEL_ALIAS_RE: Final = re.compile(r"^ZOOM\s+", re.IGNORECASE)
_PANA_MODEL_ALIAS_RE: Final = re.compile(r"^DC-", re.IGNORECASE)
_BMD_MODEL_ALIAS_RE: Final = re.compile(r"^Blackmagic Pocket Cinema Camera (\d+K)( Pro)?$", re.IGNORECASE)
_DJI_MODEL_ALIAS_RE: Final = re.compile(r"^PP-041$", re.IGNORECASE)
_DJI_NAME_ALIAS_RE: Final = re.compile(r"^DJI\s+", re.IGNORECASE)
_DJI_COMPACT_ALIAS_RE: Final = re.compile(r"^DJI(?=[A-Z])")
_INSTA360_MODEL_ALIAS_RE: Final = re.compile(r"^Insta360\s+", re.IGNORECASE)


def folder_name(profile: FileProfile, number: int) -> str:
    """Folder name for one file's group; ``number`` is the device number."""
    n = str(number)
    model = model_token(profile.device.model)
    if profile.kind is MediaKind.AUDIO:
        bit = f"{profile.audio_bit_depth}bit" if profile.audio_bit_depth else "unknown"
        return f"rec{n} {model} {bit}"
    prefix = "cam" if profile.kind is MediaKind.VIDEO else "dev"
    return f"{prefix}{n} {model} {gamma_short_token(profile.gamma_label)} {profile.resolution}"


def group_key(profile: FileProfile) -> tuple[DeviceKey, str, str, str]:
    """Files sharing this key land in one folder (device, profile slot, res, audio).

    Grouping logic is unchanged from v1: the audio slot keeps files with
    different channel layouts apart even though the rendered name (owner
    decision D9) no longer shows channels — they simply share a folder.
    """
    if profile.kind is MediaKind.AUDIO:
        bit = f"{profile.audio_bit_depth}bit" if profile.audio_bit_depth else "unknown"
        return (profile.device, "", bit, "")
    return (
        profile.device,
        profile.gamma_label or "unknown",
        profile.resolution,
        str(profile.audio_channels) if profile.audio_channels else "unknown",
    )


def assign_numbers(profiles: list[FileProfile]) -> dict[DeviceKey, int]:
    """Device numbers in order of first appearance (1-based)."""
    numbers: dict[DeviceKey, int] = {}
    for profile in profiles:
        if profile.device not in numbers:
            numbers[profile.device] = len(numbers) + 1
    return numbers


def device_identity(device: DeviceKey) -> str:
    """Stable camera identity for global folder numbering (D50).

    Owner decision 2026-12-13: every new camera takes the next number in the
    destination (cam1, cam2, …), while the same camera on another card keeps
    its number.  A proven serial is the identity; without one the only honest
    evidence is vendor+model — two serial-less bodies of one model cannot be
    told apart and share a folder (documented limitation, never a guess).
    """
    base = f"{device.role}|{device.vendor or ''}|{device.model}"
    return f"{base}|{device.serial}" if device.serial else base


def _folder_key(profile: FileProfile) -> tuple[str, str]:
    """(prefix, suffix) of a folder name with the number stripped (D41)."""
    name = folder_name(profile, 1)
    prefix, _, suffix = name.partition(" ")
    return prefix.rstrip("1"), suffix


def plan_folders(
    profiles: list[FileProfile],
    existing: dict[tuple[str, str], set[int]] | None = None,
    serial_numbers: dict[str, int] | None = None,
    folder_owners: dict[tuple[tuple[str, str], int], str] | None = None,
    identity_numbers: dict[str, int] | None = None,
) -> dict[tuple[DeviceKey, str, str, str], str]:
    """Map each group key to its folder name (representative = first file seen).

    D41 (owner): two bodies of one model must land in different folders —
    also across separate runs into the same destination.  ``existing`` maps
    (prefix, suffix) of already-present destination folders to their numbers;
    ``serial_numbers`` maps body serials recorded in the destination ledger
    to the number they already own there; ``folder_owners`` maps
    ((prefix, suffix), number) to the serial proven to own that folder.

    D50 (owner, 2026-12-13): numbers form ONE global camera sequence in the
    destination — any new camera takes the next free number (cam1, cam2,
    cam3 …) regardless of its model, and the same camera on another card
    keeps its number (``identity_numbers`` from the ledger, serial or
    vendor+model).  Legacy destinations without recorded identities keep a
    serial-less body on the single matching folder instead of duplicating it.
    """
    numbers = _assign_numbers(profiles, existing, serial_numbers, folder_owners, identity_numbers)
    folders: dict[tuple[DeviceKey, str, str, str], str] = {}
    for profile in profiles:
        key = group_key(profile)
        if key not in folders:
            folders[key] = folder_name(profile, numbers[profile.device])
    return folders


def _assign_numbers(
    profiles: list[FileProfile],
    existing: dict[tuple[str, str], set[int]] | None,
    serial_numbers: dict[str, int] | None,
    folder_owners: dict[tuple[tuple[str, str], int], str] | None,
    identity_numbers: dict[str, int] | None,
) -> dict[DeviceKey, int]:
    if existing is None:
        return assign_numbers(profiles)
    serial_numbers = serial_numbers or {}
    folder_owners = folder_owners or {}
    identity_numbers = identity_numbers or {}
    if not identity_numbers and not serial_numbers:
        # D50: a destination that recorded no body identity at all (pre-D41
        # layout, or a lost ledger) is legacy — keep its plain first-appearance
        # numbering instead of shifting existing folders to a new sequence.
        return assign_numbers(profiles)
    # representative (first-seen) profile per device, in first-appearance order
    reps: list[FileProfile] = []
    seen: set[DeviceKey] = set()
    for profile in profiles:
        if profile.device not in seen:
            seen.add(profile.device)
            reps.append(profile)
    # D50: one global sequence — numbers already on disk and numbers this
    # plan's known bodies will reuse are off limits for a *new* camera.
    used: set[int] = {n for nums in existing.values() for n in nums}
    reserved: set[int] = set(serial_numbers.values()) | set(identity_numbers.values())
    counter = max(used, default=0) + 1
    numbers: dict[DeviceKey, int] = {}
    for rep in reps:
        key = _folder_key(rep)
        ident = device_identity(rep.device)
        serial = rep.device.serial
        number: int | None = None
        if ident in identity_numbers:
            number = identity_numbers[ident]  # same camera, another card (D50)
        elif serial is not None and serial in serial_numbers:
            number = serial_numbers[serial]  # body serial ledgered before D50
        elif serial is None and rep.device.role != "rec":
            # Legacy destination: no identity recorded, no serial → the card
            # is the same model; reuse its single unowned folder if present.
            for candidate in sorted(existing.get(key, set())):
                if folder_owners.get((key, candidate)) is None:
                    number = candidate
                    break
        if number is None:
            number = counter
            while number in used or number in reserved:
                number += 1
            counter = number + 1
        numbers[rep.device] = number
        used.add(number)
        reserved.add(number)
    return numbers
