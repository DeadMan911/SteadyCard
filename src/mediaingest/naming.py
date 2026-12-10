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
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Final

__all__ = [
    "DeviceKey",
    "FileProfile",
    "MediaKind",
    "assign_numbers",
    "folder_name",
    "gamma_short_token",
    "group_key",
    "is_proxy_file",
    "is_sidecar_of",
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


def is_proxy_file(path: Path) -> bool:
    """Is this video a proxy (sub camera copy), not a master clip?

    Live-verified (owner's Sony XAVC-S card, 2026-12-10): proxies live in a
    ``SUB`` directory and carry an ``S<NN>`` name tail
    (``Air9471S03.MP4`` ↔ original ``Air9471.MP4``).  Osmo 360 ``.LRF`` is
    DJI's low-res preview file of the same-stem master (owner decision D19:
    skipped unless proxy transfer is enabled).  Other vendors' proxy markers
    stay NEEDS_SAMPLE.
    """
    if path.suffix.lower() == ".lrf":
        return True
    if path.parent.name.upper() == "SUB":
        return True
    return bool(_PROXY_TAIL_RE.search(path.stem))


_PROXY_TAIL_RE: Final = re.compile(r"S\d{2}$", re.IGNORECASE)


def proxy_original_stem(path: Path) -> str:
    """Master-clip stem of a proxy (``Air9471S03`` → ``Air9471``)."""
    return _PROXY_TAIL_RE.sub("", path.stem)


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
    record_date: str | None = None  # proven BWF bext OriginationDate (YYYY-MM-DD); audio date filter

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
    rejected: confused with DJI Osmo Pocket).  Aliases affect the folder
    token only — device identity (:class:`DeviceKey`) keeps the full
    metadata string, so grouping/serial logic never changes.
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
    return _slug(aliased) or "unknown"


_MODEL_ALIAS_RE: Final = re.compile(r"^ILCE-7SM(\d)$", re.IGNORECASE)
_FX_MODEL_ALIAS_RE: Final = re.compile(r"^ILME-FX(\d+)$", re.IGNORECASE)
_ZOOM_MODEL_ALIAS_RE: Final = re.compile(r"^ZOOM\s+", re.IGNORECASE)
_PANA_MODEL_ALIAS_RE: Final = re.compile(r"^DC-", re.IGNORECASE)
_BMD_MODEL_ALIAS_RE: Final = re.compile(r"^Blackmagic Pocket Cinema Camera (\d+K)( Pro)?$", re.IGNORECASE)
_DJI_MODEL_ALIAS_RE: Final = re.compile(r"^PP-041$", re.IGNORECASE)
_DJI_NAME_ALIAS_RE: Final = re.compile(r"^DJI\s+", re.IGNORECASE)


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


def plan_folders(profiles: list[FileProfile]) -> dict[tuple[DeviceKey, str, str, str], str]:
    """Map each group key to its folder name (representative = first file seen)."""
    numbers = assign_numbers(profiles)
    folders: dict[tuple[DeviceKey, str, str, str], str] = {}
    for profile in profiles:
        key = group_key(profile)
        if key not in folders:
            folders[key] = folder_name(profile, numbers[profile.device])
    return folders
