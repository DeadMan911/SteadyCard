"""Copy plan, ledger and report for card ingest (M1).

Flow per the safety contract (``docs/ARCHITECTURE.md`` §6):

* ``build_plan`` — dry grouping of a card into contract folders
  (:mod:`mediaingest.naming`), name-collision resolution and the
  ``already-copied`` check against the ledger.  Nothing is written.
* ``execute_copy`` — chunked writes (1 MiB) with ``copystat`` metadata
  (copy2 semantics; originals on the card are never modified), fsync before
  commit, per-file atomic writes (``*.part`` → commit without overwriting,
  D35), ledger updated atomically (tmp + fsync + rename) after every file,
  report written last.
* Collisions are never overwritten: a suffix ``_dup<N>`` is added and noted.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path

from .headers import MEDIA_SUFFIXES, ProbeResult, probe_file
from .naming import (
    DeviceKey,
    MediaKind,
    device_identity,
    folder_name,
    group_key,
    is_proxy_file,
    is_sidecar_of,
    model_token,
    plan_folders,
    proxy_master_stems,
)

__all__ = [
    "LEDGER_NAME",
    "LEGACY_LEDGER_NAME",
    "LEGACY_REPORT_NAME",
    "REPORT_NAME",
    "CopyPlan",
    "PlanEntry",
    "build_plan",
    "check_free_space",
    "execute_copy",
    "migrate_legacy_service_files",
]

# D37 (owner): service files are dotfiles — Finder hides them, they still
# sit next to the copies.  The ledger is load-bearing (already-copied
# detection); the report backs the «Отчёт» button.  Pre-D37 destinations
# carry the underscore names: read as fallback and renamed on the next
# real copy run (migration never touches the copied media).
LEDGER_NAME: str = ".mediaingest_ledger.json"
REPORT_NAME: str = ".mediaingest_report.txt"
LEGACY_LEDGER_NAME: str = "_mediaingest_ledger.json"
LEGACY_REPORT_NAME: str = "_mediaingest_report.txt"
_LEDGER_VERSION: int = 1

# Resolve mode is a rename, so the proxy may also get a decodable extension:
# ``.lrv``/``.lrf`` previews are H.264 in an MP4 container and open under a
# plain MP4 name (community-verified; no official statement).  Resolve links
# proxies by base name, so the extension never takes part in the match.
# Renaming only — the bytes are copied 1:1 (no remux/transcode).
_RESOLVE_PROXY_SUFFIX: dict[str, str] = {".lrv": ".mp4", ".lrf": ".mp4"}

# Media suffixes live in headers (single source: .osv/.lrf/.braw included).


@dataclass(frozen=True)
class PlanEntry:
    """One file of the plan: where it goes and why that action was chosen."""

    source: Path
    dest: Path  # final destination incl. collision suffix
    folder: str
    action: str  # "copy" | "already-copied" | "skip-date"
    reason: str | None  # ledger note / skip reason / nothing when copying
    size: int
    unknown_reasons: dict[str, str] = field(default_factory=dict)
    is_sidecar: bool = False  # service XML travelling with its video file
    device_label: str = "unknown"  # short model token for the plan table
    is_proxy: bool = False  # camera proxy (Sony SUB / S<NN> tail)
    serial: str | None = None  # D41: body serial (ledgered for numbering)
    identity: str | None = None  # D50: global camera identity (ledgered)
    record_date: str | None = None  # D46: date for the plan-table «Дата» column (display only)


@dataclass
class CopyPlan:
    """Whole-card plan (dry): folder contract plus per-file destinations."""

    card: Path
    root: Path | None
    entries: list[PlanEntry] = field(default_factory=list)
    folders: list[str] = field(default_factory=list)  # in first-appearance order
    total_bytes: int = 0  # bytes still to copy

    def copy_entries(self) -> list[PlanEntry]:
        return [e for e in self.entries if e.action == "copy"]


def build_plan(
    card: Path,
    root: Path | None = None,
    *,
    enabled_families: frozenset[str] | None = None,
    date_filter: str | None = None,
    proxy_mode: str = "off",
    probe_progress: Callable[[int, int, str], None] | None = None,
) -> CopyPlan:
    """Group a card into contract folders; resolve collisions when root given.

    ``date_filter`` (``YYYY-MM-DD``) applies to audio recordings (``rec``):
    proven BWF ``bext OriginationDate`` must match or the file is skipped
    with a reason — recorder cards mix sessions, video is copied in full.

    ``proxy_mode`` (owner decision 2026-12-10, applies to all video formats):
    ``off`` — proxies stay on the card (skip with reason); ``sub`` — proxies
    unchanged into a sibling folder ``<original folder> SUB``; ``resolve`` —
    DaVinci Resolve Studio layout: ``<original folder>/Proxy/<original
    name>.<proxy ext>`` (proxy renamed to the master clip's name, its own
    extension kept).
    """
    if proxy_mode not in {"off", "sub", "resolve"}:
        raise ValueError(f"proxy_mode must be off/sub/resolve, got: {proxy_mode}")
    card = Path(card)
    root = Path(root) if root is not None else None
    if date_filter is not None:
        try:
            datetime.strptime(date_filter, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(f"--date expects YYYY-MM-DD, got: {date_filter}") from exc
    all_files = sorted(p for p in card.rglob("*") if p.is_file() and not p.name.startswith("._"))
    files = [p for p in all_files if p.suffix.lower() in MEDIA_SUFFIXES]
    sibling_suffixes = _sibling_suffixes(all_files)
    # D42 (owner): probing is the long pole of scan / destination re-plan —
    # report it file by file so the GUI bar moves instead of looking idle.
    probed: list[ProbeResult] = []
    for index, path in enumerate(files):
        probed.append(probe_file(path, enabled_families=enabled_families))
        if probe_progress is not None:
            probe_progress(index + 1, len(files), path.name)
    probed = _inherit_audio_identity(probed)
    proxy_paths = _proxy_paths(probed, sibling_suffixes)
    ledger = _load_ledger(root) if root is not None else {}
    if root is not None:
        # D41 (owner): destination-aware numbering — a body already in this
        # destination keeps its folder number; a new same-model body gets
        # the next free one for its folder suffix.
        existing_numbers, serial_numbers, folder_owners, identity_numbers = _destination_numbering(
            root, ledger
        )
        folders_by_key = plan_folders(
            [r.profile for r in probed],
            existing=existing_numbers,
            serial_numbers=serial_numbers,
            folder_owners=folder_owners,
            identity_numbers=identity_numbers,
        )
        # D45 (owner): recorders whose scene/serial cannot prove the body
        # (identical defaults) take an accumulating per-source batch number.
        # Applied after plan_folders so video numbering is never shifted.
        probed = _apply_audio_batch_folders(probed, card, root, ledger, existing_numbers, folders_by_key)
    else:
        folders_by_key = plan_folders([r.profile for r in probed])
    existing_names: dict[Path, set[str]] = {}

    plan = CopyPlan(card=card, root=root)
    masters: dict[str, PlanEntry] = {}
    masters_by_dir: dict[tuple[Path, str], PlanEntry] = {}
    for result in probed:
        profile = result.profile
        if profile.path in proxy_paths:
            continue  # proxies are planned in a second pass, against masters
        folder = folders_by_key[group_key(profile)]
        action, reason = "copy", None
        size = _size_of(profile.path)
        if root is None:
            dest = profile.path
        else:
            dest_dir = root / folder
            name = profile.path.name
            existing = _existing_copy_target(
                root, dest_dir, name, size, ledger=ledger, card=card, source=profile.path
            )
            if existing is not None:
                dest = existing
                action, reason = "already-copied", "уже в назначении"
            else:
                # A different-size file with this name exists → _dup<N>,
                # never overwrite (docs/ARCHITECTURE.md §6).
                dest = dest_dir / _free_name(dest_dir, name, existing_names)
        if action == "copy" and date_filter is not None and profile.kind is MediaKind.AUDIO:
            if profile.record_date is None:
                action = "skip-date"
                reason = "дата записи не читается — пропущен по фильтру даты"
            elif profile.record_date != date_filter:
                action = "skip-date"
                reason = f"дата записи {profile.record_date} ≠ {date_filter}"
        entry = PlanEntry(
            source=profile.path,
            dest=dest,
            folder=folder,
            action=action,
            reason=reason,
            size=size,
            unknown_reasons=result.unknown_reasons,
            device_label=model_token(profile.device.model),
            serial=profile.device.serial,  # D41: body identity for the ledger
            identity=device_identity(profile.device),  # D50: same camera, other card
            record_date=_display_date(profile.path, profile.record_date),
        )
        plan.entries.append(entry)
        if action == "copy":
            plan.total_bytes += size
        if folder not in plan.folders:
            plan.folders.append(folder)
        if action == "copy":
            device = model_token(profile.device.model)
            plan.entries.extend(
                _sidecar_entries(
                    card,
                    root,
                    profile.path,
                    folder,
                    ledger,
                    existing_names,
                    device,
                    serial=profile.device.serial,
                    identity=device_identity(profile.device),
                )
            )
        masters[profile.path.stem.lower()] = entry
        masters_by_dir[(profile.path.parent, profile.path.stem.lower())] = entry
    plan.entries.extend(
        _proxy_entries(
            probed,
            plan,
            masters,
            masters_by_dir,
            root,
            proxy_mode,
            ledger,
            card,
            existing_names,
            proxy_paths,
        )
    )
    return plan


def _apply_audio_batch_folders(
    probed: list[ProbeResult],
    card: Path,
    root: Path,
    ledger: dict[str, dict[str, object]],
    existing: dict[tuple[str, str], set[int]],
    folders_by_key: dict[tuple[DeviceKey, str, str, str], str],
) -> list[ProbeResult]:
    """D45 (owner): accumulating ``recN`` per recognised recorder source.

    Separate audio-only rule for recorders that carry no provable body
    serial (Zoom with the identical default scene on two bodies, generic
    WAV): the body cannot be proven from metadata, so the *source batch*
    is recognised instead.  A source whose files strongly match ledger
    records already in this destination (D35 tripwires), or — ledger lost
    — already sit at an existing contract path with exact size (D38),
    keeps that batch number; a new source colliding with an existing
    folder suffix gets the next accumulating number for that suffix.
    Runs after ``plan_folders`` and only rewrites audio group folders +
    the ledger serial token, so video numbering is never shifted.
    """
    groups: dict[DeviceKey, list[int]] = {}
    for index, result in enumerate(probed):
        profile = result.profile
        if profile.kind is not MediaKind.AUDIO or profile.device.role != "rec":
            continue
        vendor = profile.device.vendor
        serial = profile.device.serial
        if vendor not in (None, "Zoom"):
            continue  # inherited/camera audio keeps its video identity
        if serial is not None and not serial.startswith("scene:"):
            continue  # real container serial — D41 path, untouched
        groups.setdefault(profile.device, []).append(index)
    if not groups:
        return probed

    assigned: dict[str, set[int]] = {}
    out = list(probed)
    for device, indices in groups.items():
        first = probed[indices[0]].profile
        base_folder = folders_by_key[group_key(first)]
        base_match = _FOLDER_NUMBER_RE.match(base_folder)
        base_number = int(base_match.group(2)) if base_match else 1
        base_suffix = base_match.group(3) if base_match else folder_name(first, 1).partition(" ")[2]
        matched: list[int] = []
        for index in indices:
            profile = probed[index].profile
            size = _size_of(profile.path)
            hit = _ledger_match(ledger, card, profile.path, size, root=root)
            if hit is not None:
                match = _FOLDER_NUMBER_RE.match(hit.split("/", 1)[0])
                if match is not None and match.group(1) == "rec":
                    matched.append(int(match.group(2)))
                continue
            if _ledger_has_relpath(ledger, card, profile.path):
                continue  # a non-matching record exists — never size-guess
            suffix = folder_name(profile, 1).partition(" ")[2]
            for number in sorted(existing.get(("rec", suffix), set())):
                candidate = root / f"rec{number} {suffix}" / profile.path.name
                if candidate.is_file() and _size_of(candidate) == size:
                    matched.append(number)
                    break
        if matched:
            number = min(matched)
        else:
            taken = set(existing.get(("rec", base_suffix), set())) | assigned.get(base_suffix, set())
            number = max(taken) + 1 if taken else base_number
        for index in indices:
            suffix = folder_name(probed[index].profile, 1).partition(" ")[2]
            assigned.setdefault(suffix, set()).add(number)
        token = f"{device.serial or 'recorder'}#rec{number}"
        for index in indices:
            old_profile = out[index].profile
            old_key = group_key(old_profile)
            new_profile = replace(old_profile, device=replace(old_profile.device, serial=token))
            new_key = group_key(new_profile)
            folders_by_key[new_key] = folder_name(new_profile, number)
            if old_key != new_key:
                folders_by_key.pop(old_key, None)
            out[index] = replace(out[index], profile=new_profile)
    return out


def _inherit_audio_identity(probed: list[ProbeResult]) -> list[ProbeResult]:
    """Audio files of a video/audio pair share the pair's device identity.

    Live case (Osmo 360, 2026-12-10): the camera writes a per-take trio
    (video + .LRF + .WAV) with the same stem, and the .WAV carries no device
    name of its own.  The pair stem proves the same camera — the audio file
    inherits the video sibling's identity (vendor/model/serial only; gamma
    and resolution have no slot in the audio contract).
    """
    video_by_stem: dict[tuple[Path, str], DeviceKey] = {}
    for result in probed:
        profile = result.profile
        if profile.kind is MediaKind.VIDEO and profile.device.model != "Unknown":
            video_by_stem[(profile.path.parent, profile.path.stem.lower())] = profile.device
    out: list[ProbeResult] = []
    for result in probed:
        profile = result.profile
        if (
            profile.kind is MediaKind.AUDIO
            and profile.device.model == "Unknown"
            and (sibling := video_by_stem.get((profile.path.parent, profile.path.stem.lower()))) is not None
        ):
            profile = replace(
                profile,
                device=DeviceKey(
                    role="rec", vendor=sibling.vendor, model=sibling.model, serial=sibling.serial
                ),
            )
            result = replace(result, profile=profile)
        out.append(result)
    return out


def _sibling_suffixes(files: list[Path]) -> dict[tuple[Path, str], set[str]]:
    """Suffixes of all files sharing a stem in one folder (proxy-name proof).

    Same-stem proxy conventions need the folder listing (Nikon ``.MP4`` next
    to a ``.MOV`` master).  The card walk already enumerates every file, so
    this map costs no extra I/O.
    """
    index: dict[tuple[Path, str], set[str]] = {}
    for path in files:
        index.setdefault((path.parent, path.stem.lower()), set()).add(path.suffix.lower())
    return index


def _proxy_paths(probed: list[ProbeResult], sibling_suffixes: dict[tuple[Path, str], set[str]]) -> set[Path]:
    """Video paths that are proxies; folder/stem context resolved once."""
    paths: set[Path] = set()
    for result in probed:
        profile = result.profile
        if profile.kind is not MediaKind.VIDEO:
            continue
        siblings = sibling_suffixes.get((profile.path.parent, profile.path.stem.lower()))
        if is_proxy_file(profile.path, siblings):
            paths.add(profile.path)
    return paths


def _proxy_entries(
    probed: list[ProbeResult],
    plan: CopyPlan,
    masters: dict[str, PlanEntry],
    masters_by_dir: dict[tuple[Path, str], PlanEntry],
    root: Path | None,
    proxy_mode: str,
    ledger: dict[str, dict[str, object]],
    card: Path,
    existing_names: dict[Path, set[str]],
    proxy_paths: set[Path],
) -> list[PlanEntry]:
    """Second pass: proxies ride with their master clips (owner rule 2026-12-10).

    ``sub`` — sibling folder ``<master folder> SUB``, proxy names unchanged;
    ``resolve`` — ``<master folder>/Proxy/<master name>.<proxy ext>`` so
    DaVinci Resolve Studio picks the proxies up (master name, proxy's own
    extension).  A proxy whose master is not on this card is skipped with a
    reason — renaming it would strand it without a master.

    Master lookup prefers the same folder (Canon ``_Proxy``, Nikon/GoPro/DJI
    same-name proxies) and falls back to a card-wide stem match (Sony ``SUB``,
    Panasonic ``PROXY``/``_PRXY`` — the latter sits on the other card and stays
    an orphan here).
    """
    entries: list[PlanEntry] = []
    for result in probed:
        profile = result.profile
        if profile.path not in proxy_paths:
            continue
        size = _size_of(profile.path)
        if proxy_mode == "off":
            entries.append(
                PlanEntry(
                    source=profile.path,
                    dest=profile.path,
                    folder="",
                    action="skip-proxy",
                    reason="перенос прокси выключен в опциях",
                    size=size,
                    device_label=model_token(profile.device.model),
                    is_proxy=True,
                    serial=profile.device.serial,
                    identity=device_identity(profile.device),
                    record_date=_display_date(profile.path, profile.record_date),
                )
            )
            continue
        master_stem, master = "", None
        for candidate in proxy_master_stems(profile.path):
            master = masters_by_dir.get((profile.path.parent, candidate.lower())) or masters.get(
                candidate.lower()
            )
            if master is not None:
                master_stem = candidate
                break
        if master is None:
            entries.append(
                PlanEntry(
                    source=profile.path,
                    dest=profile.path,
                    folder="",
                    action="skip-proxy",
                    reason="оригинал для прокси не найден на карте",
                    size=size,
                    device_label=model_token(profile.device.model),
                    is_proxy=True,
                    serial=profile.device.serial,
                    identity=device_identity(profile.device),
                    record_date=_display_date(profile.path, profile.record_date),
                )
            )
            continue
        folder = master.folder
        action, reason = "copy", None
        if root is None:
            dest = profile.path
        else:
            if proxy_mode == "resolve":
                dest_dir = root / folder / "Proxy"
                # Resolve links by base name (extension ignored) but must be
                # able to *decode* the file: .lrf/.lrv previews are H.264 in an
                # MP4 container and Resolve only opens them under a plain MP4
                # name (community-verified; no official statement).
                suffix = _RESOLVE_PROXY_SUFFIX.get(profile.path.suffix.lower(), profile.path.suffix)
                name = f"{master_stem}{suffix}"
            else:
                dest_dir = root / f"{folder} SUB"
                name = profile.path.name
            existing = _existing_copy_target(
                root, dest_dir, name, size, ledger=ledger, card=card, source=profile.path
            )
            if existing is not None:
                dest = existing
                action, reason = "already-copied", "уже в назначении"
            else:
                dest = dest_dir / _free_name(dest_dir, name, existing_names)
        entry = PlanEntry(
            source=profile.path,
            dest=dest,
            folder=folder,
            action=action,
            reason=reason,
            size=size,
            device_label=model_token(profile.device.model),
            is_proxy=True,
            serial=profile.device.serial,
            identity=device_identity(profile.device),
            record_date=_display_date(profile.path, profile.record_date),
        )
        entries.append(entry)
        if action == "copy":
            plan.total_bytes += size
    return entries


def _sidecar_entries(
    card: Path,
    root: Path | None,
    video: Path,
    folder: str,
    ledger: dict[str, dict[str, object]],
    existing_names: dict[Path, set[str]],
    device_label: str,
    serial: str | None = None,
    identity: str | None = None,
) -> list[PlanEntry]:
    """Service XML files travelling with their video (same stem, same dir).

    Cameras write per-clip sidecar metadata next to the video; the video's
    folder contract carries them along so the ingest stays self-contained.
    Verified on the owner's live archive: Sony writes ``Air9265.MP4`` →
    ``Air9265M01.XML`` (stem + ``M<NN>``), DJI writes ``_NNN`` numeric tails.
    Only stems extending the video stem in these proven patterns count —
    unrelated XML stays put.
    """
    sidecars = [
        p
        for p in video.parent.iterdir()
        if p.is_file() and p != video and p.suffix.lower() == ".xml" and is_sidecar_of(video, p)
    ]
    entries: list[PlanEntry] = []
    for sidecar in sorted(sidecars):
        action, reason = "copy", None
        size = _size_of(sidecar)
        dest = sidecar
        if root is not None:
            dest_dir = root / folder
            existing = _existing_copy_target(
                root, dest_dir, sidecar.name, size, ledger=ledger, card=card, source=sidecar
            )
            if existing is not None:
                dest = existing
                action, reason = "already-copied", "уже в назначении"
            else:
                dest = dest_dir / _free_name(dest_dir, sidecar.name, existing_names)
        entries.append(
            PlanEntry(
                source=sidecar,
                dest=dest,
                folder=folder,
                action=action,
                reason=reason,
                size=size,
                is_sidecar=True,
                device_label=device_label,
                serial=serial,
                identity=identity,
                record_date=_display_date(sidecar, None),
            )
        )
    return entries


def _display_date(path: Path, proven: str | None) -> str | None:
    """D46 (owner): the date shown in the plan table's «Дата» column.

    A proven container date (BWF bext / ISO mvhd) wins; otherwise the
    file's own modification date on the card (local YYYY-MM-DD) — display
    only, never used for filtering, ledger matches or naming decisions.
    """
    if proven:
        return proven
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).date().isoformat()
    except OSError:
        return None


def _size_of(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def check_free_space(root: Path, needed: int) -> tuple[bool, int]:
    """``(fits, free_bytes)`` — disk usage of the destination volume.

    A not-yet-created root is measured via its nearest existing ancestor.
    """
    probe = root
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    free = shutil.disk_usage(probe).free
    return free >= needed, free


class CopyError(RuntimeError):
    """Copy aborted before it started (no space, root is not writable…)."""


@dataclass
class CopySummary:
    """Outcome of one copy run: what landed, what failed verification."""

    copied: list[PlanEntry] = field(default_factory=list)
    failed: list[tuple[PlanEntry, str]] = field(default_factory=list)
    cancelled: bool = False  # stopped between files by the operator
    sha256_checked: int = 0  # entries whose copy hash matched the source (verify mode)

    @property
    def ok(self) -> bool:
        return not self.failed


def _file_sha256(
    path: Path,
    should_pause: Callable[[], bool] | None = None,
    should_stop: Callable[[], bool] | None = None,
) -> str | None:
    """SHA-256 of ``path``; None when stopped/paused-cancelled mid-read.

    D39 (gate M8): verification of multi-GB copies polls stop/pause between
    chunks like the copy loop does, so cancel stays responsive (and a pause
    holds verification too) instead of running to completion deaf.
    """
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            if _wait_while_paused(should_pause, should_stop):
                return None
            digest.update(chunk)
    return digest.hexdigest()


def _wait_while_paused(
    should_pause: Callable[[], bool] | None,
    should_stop: Callable[[], bool] | None,
) -> bool:
    """Block while paused (D38 GUI pause button); True means stop now."""
    while should_pause is not None and should_pause():
        if should_stop is not None and should_stop():
            return True
        time.sleep(0.05)
    return should_stop is not None and should_stop()


def _copy_with_progress(
    src: Path,
    tmp: Path,
    on_bytes: Callable[[int], None] | None,
    should_stop: Callable[[], bool] | None,
    should_pause: Callable[[], bool] | None = None,
) -> bool:
    """Chunked copy src→tmp (metadata via copystat, like copy2).

    ``on_bytes`` receives bytes copied within this file after each chunk.
    Returns False when ``should_stop`` fires mid-file (caller cleans up).
    Pausing (D38) merely waits before the next chunk — the ``.part`` file
    and progress stay intact, and cancel wakes the wait immediately.
    """
    copied = 0
    with src.open("rb") as fin, tmp.open("wb") as fout:
        while True:
            if _wait_while_paused(should_pause, should_stop):
                return False
            chunk = fin.read(1024 * 1024)
            if not chunk:
                break
            fout.write(chunk)
            copied += len(chunk)
            if on_bytes is not None:
                on_bytes(copied)
        # D35: flush + fsync before the commit rename — without it a power
        # loss can leave a renamed-but-empty file behind a lying ledger.
        fout.flush()
        os.fsync(fout.fileno())
    shutil.copystat(src, tmp)
    return True


def execute_copy(
    plan: CopyPlan,
    *,
    verify: bool = False,
    progress: Callable[[PlanEntry], None] | None = None,
    progress_bytes: Callable[[int, int, PlanEntry], None] | None = None,
    should_stop: Callable[[], bool] | None = None,
    should_pause: Callable[[], bool] | None = None,
) -> CopySummary:
    """Copy planned files into the plan root; update ledger and write report.

    Every copy is verified right after it lands: the destination size is
    compared against the source; with ``verify=True`` (M4 ``--verify``) the
    sha256 of source and copy must also match, and the digest is recorded in
    the ledger.  A mismatched copy is deleted, kept out of the ledger and
    reported as failed — the next run re-copies it, originals are never
    touched either way.  ``should_stop`` is polled between files and inside
    each file (GUI cancel): already-copied work stays honest in the ledger.
    ``progress_bytes(done, total, entry)`` reports cumulative copied bytes
    for a determinate progress bar (D24).
    """
    if plan.root is None:
        raise CopyError("назначение не задано: копирование требует выбранного назначения")
    root = plan.root
    todo = plan.copy_entries()
    if todo:
        needed = sum(e.size for e in todo)
        # D35: check BEFORE creating the root — a failed run must not leave
        # an empty destination folder behind (check_free_space probes the
        # nearest existing ancestor for a not-yet-created root).
        fits, free = check_free_space(root, needed)
        if not fits:
            raise CopyError(f"не хватает места: нужно {needed} байт, свободно {free}")
        root.mkdir(parents=True, exist_ok=True)
    migrate_legacy_service_files(root)  # D37: hide pre-D37 service files
    ledger = _load_ledger(root)
    summary = CopySummary()
    grand_total = sum(e.size for e in todo)
    done_before = 0
    for entry in todo:
        if _wait_while_paused(should_pause, should_stop):
            summary.cancelled = True
            break
        dest_dir = entry.dest.parent
        dest_dir.mkdir(parents=True, exist_ok=True)
        tmp = entry.dest.with_name(entry.dest.name + ".part")

        def _entry_bytes(n: int, _before: int = done_before, _entry: PlanEntry = entry) -> None:
            if progress_bytes is not None:
                progress_bytes(min(_before + n, grand_total), grand_total, _entry)

        try:
            finished = _copy_with_progress(
                entry.source,
                tmp,
                _entry_bytes if progress_bytes is not None else None,
                should_stop,
                should_pause,
            )
            if finished and not _commit_part(tmp, entry.dest):
                # D35: a file appeared at dest after planning — never
                # overwrite or delete it; this entry fails honestly and
                # the next run replans it as _dup<N>.
                _cleanup_partial(tmp)
                summary.failed.append(
                    (entry, "файл уже есть в назначении (появился после плана) — не перезаписан")
                )
                continue
        except OSError as exc:
            _cleanup_partial(tmp)
            summary.failed.append((entry, f"копирование не удалось: {exc}"))
            continue
        if not finished:
            _cleanup_partial(tmp)
            summary.cancelled = True
            break
        actual = _size_of(entry.dest)
        expected = _size_of(entry.source)
        if actual != expected:
            entry.dest.unlink(missing_ok=True)
            summary.failed.append(
                (entry, f"размер копии {actual} байт ≠ исходнику {expected} байт — копия удалена")
            )
            continue
        digest: str | None = ""
        if verify:
            try:
                digest = _file_sha256(entry.source, should_pause, should_stop)
                if digest is None:  # D39 (gate M8): stopped during verify
                    summary.cancelled = True
                    break
                dest_digest = _file_sha256(entry.dest, should_pause, should_stop)
                if dest_digest is None:
                    summary.cancelled = True
                    break
                hash_ok = digest == dest_digest
            except OSError as exc:
                entry.dest.unlink(missing_ok=True)
                summary.failed.append((entry, f"sha256 не вычислен: {exc} — копия удалена"))
                continue
            if not hash_ok:
                entry.dest.unlink(missing_ok=True)
                summary.failed.append((entry, "sha256 копии не совпадает с исходником — копия удалена"))
                continue
            summary.sha256_checked += 1
        rel = entry.dest.relative_to(root).as_posix()
        record: dict[str, object] = {
            "relpath": entry.source.relative_to(plan.card).as_posix(),
            "source": str(entry.source),
            "target": rel,
            "size": entry.size,
            "verified": "sha256" if verify else "size",
        }
        # D35: cheap content-change tripwire for the already-copied check —
        # same-size source edits change mtime.
        with contextlib.suppress(OSError):
            record["source_mtime_ns"] = entry.source.stat().st_mtime_ns
        if entry.serial:  # D41: body serial → cross-run folder numbering
            record["serial"] = entry.serial
        if entry.identity:  # D50: global camera number across cards
            record["identity"] = entry.identity
        if verify:
            record["sha256"] = digest
        ledger[rel] = record
        _write_ledger(root, ledger)
        summary.copied.append(entry)
        done_before += entry.size
        if progress is not None:
            progress(entry)
    _write_report(plan, summary)
    return summary


def _cleanup_partial(tmp: Path) -> None:
    """Remove a partially written ``.part`` copy.  D35: never the target —
    a file at ``dest`` may belong to the user (created after planning);
    only copies this run itself committed are deleted, explicitly, on
    verify mismatch."""
    with contextlib.suppress(OSError):
        tmp.unlink(missing_ok=True)


def _fsync_dir(path: Path) -> None:
    """Best-effort directory fsync so a committed rename itself is durable."""
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


def _commit_part(tmp: Path, dest: Path) -> bool:
    """Commit ``tmp`` to ``dest`` without overwriting (D35 race guard).

    The plan picked ``dest`` when it was free, but the file system is shared:
    something may have landed there since.  ``os.link`` fails atomically
    with ``FileExistsError`` when
    the target appeared, so the prestigious rename path cannot clobber it.
    Filesystems without hard links fall back to an existence check plus
    rename.  Returns False when ``dest`` is taken — caller cleans ``tmp``.
    """
    try:
        os.link(tmp, dest)
    except FileExistsError:
        return False
    except OSError:
        if dest.exists():
            return False
        _atomic_replace(tmp, dest)
        return True
    tmp.unlink(missing_ok=True)
    _fsync_dir(dest.parent)
    return True


# ---- collisions -------------------------------------------------------------


def _free_name(dest_dir: Path, name: str, seen: dict[Path, set[str]]) -> str:
    """First free name in ``dest_dir``, ``_dup<N>`` suffixes, never overwriting."""
    taken = seen.setdefault(dest_dir, set())
    if dest_dir.is_dir():
        taken.update(p.name for p in dest_dir.iterdir() if p.is_file())
    if name not in taken:
        taken.add(name)
        return name
    stem, dot, tail = name.rpartition(".")
    suffix = dot + tail if dot and stem else ""
    for i in range(1, 10000):
        candidate = f"{stem}_dup{i}{suffix}"
        if candidate not in taken:
            taken.add(candidate)
            return candidate
    raise CopyError(f"не найдено свободного имени для {name}")


# ---- ledger -----------------------------------------------------------------


def migrate_legacy_service_files(root: Path) -> None:
    """Rename pre-D37 visible service files to their dotfile names.

    Runs inside ``execute_copy`` and on the GUI copy-noop path (D36: a
    fully copied destination never reaches ``execute_copy``) — never in
    ``build_plan``, which stays dry and merely READS the legacy ledger
    as fallback.  A legacy
    file is renamed only when the dotfile does not exist yet, so nothing
    is ever overwritten; the copied media themselves are untouched.
    """
    if not root.is_dir():
        return
    renamed = False
    for legacy_name, name in (
        (LEGACY_LEDGER_NAME, LEDGER_NAME),
        (LEGACY_REPORT_NAME, REPORT_NAME),
    ):
        legacy = root / legacy_name
        if legacy.is_file() and not (root / name).exists():
            with contextlib.suppress(OSError):
                os.replace(legacy, root / name)
                renamed = True
    if renamed:
        _fsync_dir(root)


def _load_ledger(root: Path | None) -> dict[str, dict[str, object]]:
    if root is None:
        return {}
    path = root / LEDGER_NAME
    if not path.is_file():
        path = root / LEGACY_LEDGER_NAME  # D37: pre-D37 destination fallback
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    entries = data.get("entries", {}) if isinstance(data, dict) else {}
    return {str(k): dict(v) for k, v in entries.items()} if isinstance(entries, dict) else {}


_FOLDER_NUMBER_RE: re.Pattern[str] = re.compile(r"^(cam|rec|dev)(\d+)\s+(.*)$")


def _destination_numbering(
    root: Path,
    ledger: dict[str, dict[str, object]],
) -> tuple[
    dict[tuple[str, str], set[int]],
    dict[str, int],
    dict[tuple[tuple[str, str], int], str],
    dict[str, int],
]:
    """Existing folder numbers + serial→number + ownership + identity→number.

    Seeded from the destination's own contract folders and from ledger
    targets (records carry the body serial since D41 and the global camera
    identity since D50; older records simply contribute their folder numbers
    via the directory listing).
    """
    existing: dict[tuple[str, str], set[int]] = {}
    serial_numbers: dict[str, int] = {}
    folder_owners: dict[tuple[tuple[str, str], int], str] = {}
    identity_numbers: dict[str, int] = {}
    if root.is_dir():
        with contextlib.suppress(OSError):
            for child in root.iterdir():
                if not child.is_dir():
                    continue
                match = _FOLDER_NUMBER_RE.match(child.name)
                if match is not None:
                    existing.setdefault((match.group(1), match.group(3)), set()).add(int(match.group(2)))
    for rec in ledger.values():
        target = rec.get("target")
        if not isinstance(target, str):
            continue
        match = _FOLDER_NUMBER_RE.match(target.split("/", 1)[0])
        if match is None:
            continue
        number = int(match.group(2))
        serial = rec.get("serial")
        if isinstance(serial, str) and serial:
            serial_numbers[serial] = number
            folder_owners[((match.group(1), match.group(3)), number)] = serial
        identity = rec.get("identity")
        if isinstance(identity, str) and identity:
            identity_numbers[identity] = number
    return existing, serial_numbers, folder_owners, identity_numbers


def _ledger_match(
    ledger: dict[str, dict[str, object]],
    card: Path,
    source: Path,
    size: int,
    root: Path | None = None,
) -> str | None:
    """Target relpath when the ledger proves *this* source was copied intact.

    D35 (gate M1): relpath+size alone produced false ``already-copied``
    across different cards, after same-size source edits, and for copies
    truncated by a power loss.  A record now matches only when the recorded
    source path is this source (when recorded), the source mtime still
    matches (when recorded), and — given ``root`` — the target file exists
    with exactly the expected size.
    """
    try:
        rel = source.relative_to(card).as_posix()
    except ValueError:
        rel = source.name
    mtime_ns: int | None = None
    mtime_loaded = False
    for target, rec in ledger.items():
        if rec.get("relpath") != rel or str(rec.get("size")) != str(size):
            continue
        recorded_source = rec.get("source")
        # D38: the same card can remount under another name between sessions
        # (/Volumes/LUMIX → «LUMIX 1»).  Accept the same relpath tail only
        # when an mtime tripwire was recorded (checked just below); legacy
        # records without mtime keep the exact-path check.
        if (
            recorded_source
            and str(recorded_source) != str(source)
            and (rec.get("source_mtime_ns") is None or not str(recorded_source).endswith("/" + rel))
        ):
            continue
        if rec.get("source_mtime_ns") is not None:
            if not mtime_loaded:
                mtime_loaded = True
                with contextlib.suppress(OSError):
                    mtime_ns = source.stat().st_mtime_ns
            if mtime_ns is None or str(rec["source_mtime_ns"]) != str(mtime_ns):
                continue
        if root is not None:
            try:
                if (root / target).stat().st_size != size:
                    continue
            except OSError:
                continue
        return target
    return None


def _ledger_has_relpath(
    ledger: dict[str, dict[str, object]],
    card: Path,
    source: Path,
) -> bool:
    """True when the ledger holds ANY record for this card-relative path."""
    try:
        rel = source.relative_to(card).as_posix()
    except ValueError:
        rel = source.name
    return any(rec.get("relpath") == rel for rec in ledger.values())


def _existing_copy_target(
    root: Path,
    dest_dir: Path,
    name: str,
    size: int,
    *,
    ledger: dict[str, dict[str, object]],
    card: Path,
    source: Path,
) -> Path | None:
    """Where an already-present copy lives, or None (D38, owner).

    Ground truth is the destination itself, not the service ledger: a
    strong ledger match wins first; failing that, a file already sitting
    at the planned path with the source's exact size counts as copied —
    but only when the ledger holds no (non-matching) record for this
    relpath.  That last guard keeps a different card's same-name/same-size
    file from being silently skipped while its ledger record is present
    (D35/M1), while a lost/unreadable ledger no longer causes ``_dup<N>``
    copies of files that are visibly already there.
    """
    hit = _ledger_match(ledger, card, source, size, root=root)
    if hit is not None and (root / hit).is_file():
        return root / hit
    planned = dest_dir / name
    if planned.is_file() and _size_of(planned) == size and not _ledger_has_relpath(ledger, card, source):
        return planned
    return None


def _write_ledger(root: Path, ledger: dict[str, dict[str, object]]) -> None:
    """Atomic ledger write: tmp file + ``os.replace`` (never leaves a torn JSON)."""
    payload = {
        "version": _LEDGER_VERSION,
        "root": str(root),
        "updated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "entries": ledger,
    }
    path = root / LEDGER_NAME
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        fh.write(json.dumps(payload, ensure_ascii=False, indent=2))
        fh.flush()
        os.fsync(fh.fileno())  # D35: ledger bytes durable before the rename
    _atomic_replace(tmp, path)


def _atomic_replace(src: Path, dst: Path) -> None:
    src.replace(dst)
    _fsync_dir(dst.parent)


# ---- report -----------------------------------------------------------------


def _write_report(plan: CopyPlan, summary: CopySummary) -> None:
    if plan.root is None:
        return
    copied = summary.copied
    check_line = (
        f"Проверка размеров и sha256 копий: OK {len(copied)}, ошибок {len(summary.failed)}"
        if summary.sha256_checked
        else f"Проверка размеров копий: OK {len(copied)}, ошибок {len(summary.failed)}"
    )
    lines: list[str] = [
        "SteadyCard — отчёт о копировании",
        f"Дата: {datetime.now().isoformat(timespec='seconds')}",
        f"Карта: {plan.card}",
        f"Назначение: {plan.root}",
        f"Скопировано: {len(copied)} файл(ов), пропущено (already-copied): "
        f"{len([e for e in plan.entries if e.action == 'already-copied'])}, "
        f"не скопировано по дате: {len([e for e in plan.entries if e.action == 'skip-date'])}, "
        f"прокси не перенесены: {len([e for e in plan.entries if e.action == 'skip-proxy'])}",
        check_line,
        "",
    ]
    for folder in plan.folders:
        lines.append(f"Папка: {folder}")
        for entry in plan.entries:
            if entry.folder != folder:
                continue
            if entry.action == "copy":
                if entry.is_sidecar:
                    label = "копия (служебный XML)"
                elif entry.is_proxy:
                    label = "копия (прокси)"
                else:
                    label = "копия"
                target = entry.dest.relative_to(plan.root).as_posix()
                lines.append(f"  {label}:  {entry.source.name} -> {target}")
            else:
                lines.append(f"  пропуск: {entry.source.name} ({entry.reason})")
        lines.append("")
    skipped_proxies = [e for e in plan.entries if e.action == "skip-proxy"]
    if skipped_proxies:
        lines.append("Прокси не перенесены:")
        for entry in skipped_proxies:
            lines.append(f"  {entry.source.name}: {entry.reason}")
        lines.append("")
    if summary.failed:
        lines.append("Ошибки копирования (в ledger не записаны, перезапуск перескопирует):")
        for entry, reason in summary.failed:
            lines.append(f"  {entry.source.name}: {reason}")
        lines.append("")
    unknowns: list[str] = []
    for entry in plan.entries:
        for facet, reason in sorted(entry.unknown_reasons.items()):
            unknowns.append(f"  {entry.source.name}: {facet} — {reason}")
    if unknowns:
        lines.append("Неизвестные метаданные (честный unknown):")
        lines.extend(unknowns)
        lines.append("")
    path = plan.root / REPORT_NAME
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("\n".join(lines), encoding="utf-8")
    _atomic_replace(tmp, path)
