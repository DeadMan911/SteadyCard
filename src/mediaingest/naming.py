"""Folder naming contract for ingested media (pure stdlib, no I/O).

Folders are named from *proven* file metadata only (see
``docs/ARCHITECTURE.md`` §3):

* video: ``cam_<NN>_<model> - <gamma> - <resolution class> - <N>ch``
* audio recorder: ``rec_<NN>_<model> - <bit depth> - <N>ch``
* unknown source: ``dev_<NN>_<model> - unknown-gamma - unknown-res - unknown-ch``

``<NN>`` is the device number in order of first appearance; different
physical devices (different serials) never share a number.  Resolution
classes are taken by the long edge, so vertical 2160x3840 counts as 4K.
Unknown facets stay ``unknown-*`` — never guessed from filenames.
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
    "group_key",
    "plan_folders",
    "resolution_class",
    "sanitize_component",
]

_ILLEGAL: Final = re.compile(r'[\\/:*?"<>|]')
_WHITESPACE: Final = re.compile(r"\s+")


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
    """Resolution class by the long edge: 8K / 4K / FullHD / HD / SD."""
    if not width or not height:
        return "unknown-res"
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


def _model_label(device: DeviceKey) -> str:
    return sanitize_component(device.model, fallback="Unknown")


def _gamma_label(profile: FileProfile) -> str:
    return sanitize_component(profile.gamma_label, fallback="unknown-gamma")


def _audio_label(profile: FileProfile) -> str:
    if profile.audio_channels is None:
        return "unknown-ch"
    return f"{profile.audio_channels}ch"


def _bit_depth_label(profile: FileProfile) -> str:
    if profile.audio_bit_depth is None:
        return "unknown-bitdepth"
    return f"{profile.audio_bit_depth}bit"


def folder_name(profile: FileProfile, number: int) -> str:
    """Folder name for one file's group; ``number`` is the device number."""
    model = _model_label(profile.device)
    nn = f"{number:02d}"
    if profile.kind is MediaKind.AUDIO:
        return f"rec_{nn}_{model} - {_bit_depth_label(profile)} - {_audio_label(profile)}"
    prefix = "cam" if profile.kind is MediaKind.VIDEO else "dev"
    return f"{prefix}_{nn}_{model} - {_gamma_label(profile)} - {profile.resolution} - {_audio_label(profile)}"


def group_key(profile: FileProfile) -> tuple[DeviceKey, str, str, str]:
    """Files sharing this key land in one folder (device, profile slot, res, audio)."""
    if profile.kind is MediaKind.AUDIO:
        return (profile.device, _bit_depth_label(profile), "", _audio_label(profile))
    return (profile.device, _gamma_label(profile), profile.resolution, _audio_label(profile))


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
