"""Vendored from resolve-color-setup commit de885dc
(`src/steadycolor/detect/registry.py`, synced by tools/sync_core.py).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum

__all__ = ["FAMILIES", "FamilyInfo", "FamilyStatus"]


class FamilyStatus(StrEnum):
    READY = "ready"
    NEEDS_SAMPLE = "needs_sample"


@dataclass(frozen=True)
class FamilyInfo:
    family_id: str
    label: str
    tier: int  # 1: provable container tags; 2: needs a live sample first
    status: FamilyStatus
    default_enabled: bool  # QSettings default once the family is READY


FAMILIES: Mapping[str, FamilyInfo] = {
    # Proven 2026-12-07..08: NRT XML inside XAVC containers.
    "sony": FamilyInfo("sony", "Sony", 1, FamilyStatus.READY, True),
    # BRAW slate proven 2026-12-08; detection only — Resolve assigns the
    # generation itself from the same tags, so the planner never writes.
    "bmd": FamilyInfo("bmd", "Blackmagic", 1, FamilyStatus.READY, True),
    # DJI: MP4 keys (Pocket 4P) and djmd protobuf (Pocket 3) proven 2026-12-08.
    "dji": FamilyInfo("dji", "DJI", 1, FamilyStatus.READY, True),
    # Panasonic: P2 ClipMain XML (GH7 V-Log) proven 2026-12-08.
    "panasonic": FamilyInfo("panasonic", "Panasonic", 1, FamilyStatus.READY, True),
    # colr/CICP: generic container colour tags (ISO/IEC 23001-8, QuickTime
    # File Format) — Blackmagic .mov, Atomos, iPhone ProRes. Spec-derived,
    # NOT verified on a live sample: detection only, mappings never write.
    "colr": FamilyInfo("colr", "Теги контейнера", 1, FamilyStatus.READY, True),
    "canon": FamilyInfo("canon", "Canon", 2, FamilyStatus.NEEDS_SAMPLE, False),
    "fujifilm": FamilyInfo("fujifilm", "Fujifilm", 2, FamilyStatus.NEEDS_SAMPLE, False),
}
