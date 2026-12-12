"""Manufacturer registry: vendored canon families + local extensions.

The vendored ``detect.registry`` (synced from resolve-color-setup) stays
untouched — new manufacturers live here so ``tools/sync_core.py --check``
stays clean.  The GUI and ``headers.default_families`` consume the merged
view.  Rules (owner 2026-12-10, D20):

* a family is READY only when its detector is proven — on a live sample
  (canon rule) or on an official container specification (marked below);
* NEEDS_SAMPLE families appear in the GUI as disabled manufacturer
  checkboxes and stay out of the default probe set.
"""

from __future__ import annotations

from . import detect_ext  # noqa: F401  (registers local extension detectors)
from .detect.registry import FAMILIES as CANON_FAMILIES
from .detect.registry import FamilyInfo, FamilyStatus  # noqa: F401  (re-export)

__all__ = ["FAMILIES", "FamilyInfo", "FamilyStatus", "families"]

# ---- local extensions (official specs / NEEDS_SAMPLE) ----------------------

EXTENSIONS: dict[str, FamilyInfo] = {
    # GoPro: official GPMF specification (github.com/gopro/gpmf-spec,
    # Apache-2.0): every GoPro video carries a ``gpmd`` metadata track whose
    # ``DVNM`` entry names the device (e.g. "HERO13 Black").  Structure-only
    # detection (vendor + model); gamma stays unknown until a live sample
    # proves a container tag (GP-Log has no proven container tag yet).
    "gopro": FamilyInfo("gopro", "GoPro", 1, FamilyStatus.READY, True),
    # Insta360: INSV ExtraInfo v3 tail (community format document from
    # OpenSpeleo/insta360-rs) + live X4 sample 2026-12-12: record 1 protobuf
    # carries serial/camera name/firmware.  Structure-only identity; gamma
    # stays unknown (no proven colour field).
    "insta360": FamilyInfo("insta360", "Insta360", 1, FamilyStatus.READY, True),
    # No official container spec available — recognized as honest unknowns
    # until the owner provides a sample (camera or transferred files).
    "nikon": FamilyInfo("nikon", "Nikon", 2, FamilyStatus.NEEDS_SAMPLE, False),
}

FAMILIES: dict[str, FamilyInfo] = {**dict(CANON_FAMILIES), **EXTENSIONS}


def families() -> dict[str, FamilyInfo]:
    """Merged manufacturer view (canon + local extensions)."""
    return dict(FAMILIES)
