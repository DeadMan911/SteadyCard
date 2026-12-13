"""Card-volume discovery and classification (M3 core, no Qt).

Owner decisions feeding this module (docs/ARCHITECTURE.md §5 + §8):

* the card-vs-SSD call is never made by a single signal — ``diskutil``
  protocol is only a helper voice (a Thunderbolt reader looks exactly like
  an NVMe SSD), the decisive voice is a root-content sniff (card catalogs
  like ``DCIM/``, ``M4ROOT/``, ``PRIVATE/``, ``SONY/``, ``AVF_INFO/``);
* live-verified 2026-12-10 (Q4): ``RemovableMedia`` is ``false`` for both
  a CFexpress card and a WD SSD — useless; ExFAT vs APFS is a strong
  helper signal;
* nothing is offered silently: the verdict only decides whether to ASK;
  operator override lists (always-ask / never) win over the heuristic.
"""

from __future__ import annotations

import os
import plistlib
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "VolumeInfo",
    "classify_volume",
    "eject_volume",
    "poll_volumes",
    "read_volume_info",
]

CARD_FILESYSTEMS: frozenset[str] = frozenset({"exfat", "fat32", "ms-dos", "fat16"})
CARD_ROOT_DIRS: frozenset[str] = frozenset(
    {"dcim", "private", "m4root", "sony", "avf_info", "p2", "contents", "msdc", "misc", "dcim_backup"}
)
NOISE_VOLUME_NAMES: frozenset[str] = frozenset(
    {"no name", "untitled", "cfexpress", "sd card", "lumix", "eos digital", "gopro", "disk"}
)


@dataclass
class VolumeInfo:
    """Everything the classifier knows about one mounted volume."""

    name: str
    mount: Path
    bus_protocol: str = ""
    filesystem: str = ""
    ejectable: bool = False
    internal: bool = False
    total_size: int = 0
    root_dirs: list[str] = field(default_factory=list)


def read_volume_info(
    mount: str | Path,
    *,
    diskutil_cmd: tuple[str, ...] = ("diskutil", "info", "-plist"),
) -> VolumeInfo:
    """`diskutil info -plist` + root sniff for one mounted volume (read-only)."""
    mount = Path(mount)
    info = VolumeInfo(name=mount.name, mount=mount)
    try:
        info.root_dirs = sorted(
            entry for entry in os.listdir(mount) if not entry.startswith(".") and (mount / entry).is_dir()
        )
    except OSError:
        info.root_dirs = []
    try:
        out = subprocess.run(
            [*diskutil_cmd, str(mount)],
            capture_output=True,
            check=True,
            timeout=10,
        ).stdout
        plist = plistlib.loads(out)
    except (OSError, subprocess.SubprocessError, ValueError):
        return info
    info.bus_protocol = str(plist.get("BusProtocol", "") or "")
    info.filesystem = str(plist.get("FilesystemName", "") or "").lower()
    info.ejectable = bool(plist.get("Ejectable", False))
    info.internal = bool(plist.get("Internal", False))
    size = plist.get("TotalSize")
    info.total_size = int(size) if isinstance(size, int) else 0
    return info


def classify_volume(
    info: VolumeInfo,
    *,
    always_ask: frozenset[str] | set[str] = frozenset(),
    never: frozenset[str] | set[str] = frozenset(),
) -> tuple[str, list[str]]:
    """Verdict for one volume: ``"card"`` / ``"ask"`` / ``"ignore"`` + reasons.

    Operator override lists (volume names, lowercased) win over the
    heuristic: ``never`` silences, ``always_ask`` forces the dialog even
    for an ignored volume.
    """
    name = info.name.strip().lower()
    if name in {n.strip().lower() for n in never}:
        return "ignore", ["в списке «никогда» (настройки)"]
    if name in {n.strip().lower() for n in always_ask}:
        return "ask", ["в списке «всегда спрашивать»"]

    card_dirs = {d.lower() for d in info.root_dirs} & CARD_ROOT_DIRS
    card_score, against, reasons = 0, 0, []

    if card_dirs:
        card_score += 2
        reasons.append(f"карточные каталоги: {', '.join(sorted(card_dirs))}")
    if info.filesystem in CARD_FILESYSTEMS:
        card_score += 1
        reasons.append(f"файловая система {info.filesystem}")
    if info.ejectable:
        card_score += 1
        reasons.append("съёмный внешний том")
    if name in NOISE_VOLUME_NAMES:
        card_score += 1
        reasons.append("типовое имя карты")

    # Live case (2026-12-10): the built-in MacBook SD slot reports
    # Internal=true for a real card — «internal» is one against-voice,
    # never an instant ignore (DCIM/ExFAT outvote it).
    if info.internal:
        against += 2
        reasons.append("внутренний том (встроенный слот тоже так помечен)")
    if info.filesystem == "apfs":
        against += 2
        reasons.append("APFS — картовые камеры так не пишут")
    if not card_dirs and info.total_size > 2_000_000_000_000:
        against += 1
        reasons.append("большой том без карточной структуры")

    if card_score >= 2 and card_score > against:
        return "card", reasons
    if card_score >= 2 and card_score <= against <= card_score + 1:
        return "ask", reasons
    return "ignore", reasons


def eject_volume(
    mount: str | Path,
    *,
    runner=subprocess.run,
) -> tuple[bool, str]:
    """``diskutil eject`` one volume (never touches card files).

    Returns ``(True, "")`` on success and ``(False, reason)`` otherwise;
    the caller shows the operator-facing message.  ``diskutil eject``
    flushes pending writes and unmounts — the safe way to release a card.
    """
    try:
        proc = runner(
            ["diskutil", "eject", str(mount)],
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    if getattr(proc, "returncode", 1) == 0:
        return True, ""
    detail = (getattr(proc, "stderr", "") or getattr(proc, "stdout", "") or "").strip()
    return False, detail.splitlines()[0] if detail else "diskutil eject failed"


def poll_volumes(
    mount_root: str | Path = "/Volumes",
    *,
    info_reader=read_volume_info,
    classifier=classify_volume,
    always_ask: frozenset[str] | set[str] = frozenset(),
    never: frozenset[str] | set[str] = frozenset(),
) -> list[tuple[Path, str, list[str]]]:
    """One poll pass: mounted volumes with non-ignore verdicts (read-only)."""
    root = Path(mount_root)
    results: list[tuple[Path, str, list[str]]] = []
    try:
        entries = sorted(entry for entry in os.listdir(root) if not entry.startswith("."))
    except OSError:
        return results
    for entry in entries:
        mount = root / entry
        if not mount.is_dir():
            continue
        info = info_reader(mount)
        verdict, reasons = classifier(info, always_ask=always_ask, never=never)
        if verdict != "ignore":
            results.append((mount, verdict, reasons))
    return results
