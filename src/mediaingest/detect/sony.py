"""Vendored from resolve-color-setup commit de885dc
(`src/steadycolor/detect/sony.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

from pathlib import Path

from . import Detection, register, sony_scan

__all__ = ["SonyNrtDetector"]


class SonyNrtDetector:
    vendor = "Sony"
    family_id = "sony"

    def detect(self, path: Path) -> Detection:
        profile = sony_scan.detect_profile(path)
        if not profile.detected:
            return Detection(None, None, None, None)
        return Detection("Sony", profile.gamma, profile.primaries, profile.source)


register(SonyNrtDetector())
