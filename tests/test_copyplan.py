"""Copy plan and execution: contract folders, ledger, idempotence, safety."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pytest

from mediaingest import copyplan
from mediaingest.copyplan import CopyError, build_plan, check_free_space, execute_copy

from .conftest import (
    make_braw_bytes,
    make_dji_mp4_bytes,
    make_djmd_bytes,
    make_djmd_mp4_bytes,
    make_gopro_mov_bytes,
    make_insta360_v3_bytes,
    make_wav_bytes,
)


def test_two_serials_two_folders(dji_card) -> None:
    """Acceptance criterion: two same-model cameras with different serials
    must land in different folders (cam1 / cam2)."""
    card = dji_card()
    plan = build_plan(card)
    folders = plan.folders
    # Numbers follow first appearance in sorted path order: AUDIO < DCIM.
    assert folders == [
        "rec1 unknown 32bit",
        "cam2 pocket4p dlog 4K",
        "cam3 pocket4p dlog 4K",
    ]


def test_copy_and_rerun_is_already_copied(dji_card, tmp_path: Path) -> None:
    card = dji_card()
    root = tmp_path / "root"
    plan = build_plan(card, root)
    summary = execute_copy(plan)
    assert len(summary.copied) == 3
    assert summary.ok
    video_dir = root / "cam2 pocket4p dlog 4K"
    assert (video_dir / "DJI_0001.MP4").is_file()
    assert (root / "cam3 pocket4p dlog 4K" / "DJI_0002.MP4").is_file()
    assert (root / "rec1 unknown 32bit" / "REC_0001.WAV").is_file()
    # ledger is valid JSON and matches copied files
    ledger = json.loads((root / copyplan.LEDGER_NAME).read_text(encoding="utf-8"))
    assert len(ledger["entries"]) == 3
    assert (root / copyplan.REPORT_NAME).is_file()

    # originals untouched (size + mtime)
    before = {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in card.rglob("*") if p.is_file()}

    # second run: everything already-copied, nothing rewritten
    plan2 = build_plan(card, root)
    assert all(e.action == "already-copied" for e in plan2.entries)
    assert plan2.total_bytes == 0
    rerun = execute_copy(plan2)
    assert rerun.copied == [] and rerun.ok
    after = {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in card.rglob("*") if p.is_file()}
    assert before == after


def test_collision_never_overwrites(dji_card, tmp_path: Path) -> None:
    card = dji_card()
    root = tmp_path / "root"
    dest_dir = root / "cam2 pocket4p dlog 4K"
    dest_dir.mkdir(parents=True)
    keeper = dest_dir / "DJI_0001.MP4"
    keeper.write_bytes(b"existing bytes")
    before = keeper.stat()

    plan = build_plan(card, root)
    entry = next(e for e in plan.entries if e.source.name == "DJI_0001.MP4")
    assert entry.dest.name == "DJI_0001_dup1.MP4"
    execute_copy(plan)
    assert keeper.read_bytes() == b"existing bytes"
    assert keeper.stat().st_size == before.st_size
    assert (dest_dir / "DJI_0001_dup1.MP4").read_bytes() == (
        card / "DCIM" / "100MEDIA" / "DJI_0001.MP4"
    ).read_bytes()


def test_free_space_check(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()

    class FakeUsage:
        free = 10

    monkeypatch.setattr(copyplan.shutil, "disk_usage", lambda _p: FakeUsage())
    fits, free = check_free_space(root, 100)
    assert not fits and free == 10
    monkeypatch.setattr(copyplan.shutil, "disk_usage", lambda _p: type("U", (), {"free": 1000})())
    assert check_free_space(root, 100)[0] is True


def test_no_space_aborts_before_copying(dji_card, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    card = dji_card()
    root = tmp_path / "root"
    plan = build_plan(card, root)
    monkeypatch.setattr(copyplan.shutil, "disk_usage", lambda _p: type("U", (), {"free": 1})())
    with pytest.raises(CopyError):
        execute_copy(plan)
    assert not root.exists() or not any(root.rglob("*.MP4"))


def test_copy2_preserves_mtime(dji_card, tmp_path: Path) -> None:
    card = dji_card()
    root = tmp_path / "root"
    execute_copy(build_plan(card, root))
    source = card / "DCIM" / "100MEDIA" / "DJI_0001.MP4"
    dest = root / "cam2 pocket4p dlog 4K" / "DJI_0001.MP4"
    assert dest.stat().st_mtime_ns == source.stat().st_mtime_ns


def test_ledger_lost_same_size_at_dest_is_already_copied(dji_card, tmp_path: Path) -> None:
    """D38 (owner, live Panasonic case): the destination files themselves
    are ground truth — a lost/unreadable ledger must NOT re-copy them as
    _dup<N> when the planned target already holds the exact size."""
    card = dji_card()
    root = tmp_path / "root"
    execute_copy(build_plan(card, root))
    (root / copyplan.LEDGER_NAME).unlink()
    plan = build_plan(card, root)
    assert plan.entries and all(e.action == "already-copied" for e in plan.entries)
    summary = execute_copy(plan)
    assert summary.copied == [] and summary.ok
    assert not list(root.rglob("*_dup*"))


def test_ledger_lost_wrong_size_at_dest_copies_as_dup(dji_card, tmp_path: Path) -> None:
    """D38: same name but different size at the planned path is NOT the
    copy — it copies beside it as _dup1 and leaves the file untouched."""
    card = dji_card()
    root = tmp_path / "root"
    execute_copy(build_plan(card, root))
    (root / copyplan.LEDGER_NAME).unlink()
    truncated = root / "cam2 pocket4p dlog 4K" / "DJI_0001.MP4"
    short = truncated.read_bytes()[:10]
    truncated.write_bytes(short)
    plan = build_plan(card, root)
    entry = next(e for e in plan.entries if e.source.name == "DJI_0001.MP4")
    assert entry.action == "copy" and entry.dest.name == "DJI_0001_dup1.MP4"
    execute_copy(plan)
    assert entry.dest.read_bytes() == (card / "DCIM" / "100MEDIA" / "DJI_0001.MP4").read_bytes()
    assert truncated.read_bytes() == short


def test_report_lists_unknowns(dji_card, tmp_path: Path) -> None:
    card = dji_card()
    (card / "AUDIO" / "REC_0002.WAV").write_bytes(make_wav_bytes(channels=2, bits=24))
    root = tmp_path / "root"
    execute_copy(build_plan(card, root))
    text = (root / copyplan.REPORT_NAME).read_text(encoding="utf-8")
    assert "cam2 pocket4p dlog 4K" in text
    # audio facets without a folder slot (gamma/resolution) are not reported
    assert "у звука нет разрешения" not in text
    assert "model" in text


def test_audio_date_filter_skips_other_dates(dji_card, tmp_path: Path) -> None:
    """Owner rule (2026-12-10): audio is filtered by record date, video is not."""
    card = dji_card()
    (card / "AUDIO" / "REC_0002.WAV").write_bytes(
        make_wav_bytes(channels=2, bits=24, bwf=True, orig_date="2026-12-09")
    )
    (card / "AUDIO" / "REC_0003.WAV").write_bytes(make_wav_bytes(channels=2, bits=16))  # no bext date
    plan = build_plan(card, date_filter="2026-12-10")
    actions = {e.source.name: e.action for e in plan.entries}
    assert actions["REC_0001.WAV"] == "copy"
    assert actions["REC_0002.WAV"] == "skip-date"
    assert actions["REC_0003.WAV"] == "skip-date"
    assert all(a == "copy" for name, a in actions.items() if name.endswith(".MP4"))
    skipped = {e.source.name: e.reason for e in plan.entries if e.action == "skip-date"}
    assert "2026-12-09 ≠ 2026-12-10" in skipped["REC_0002.WAV"]
    assert "не читается" in skipped["REC_0003.WAV"]


def test_date_filter_video_is_never_filtered(dji_card) -> None:
    plan = build_plan(dji_card(), date_filter="2000-01-01")
    assert all(e.action == "copy" for e in plan.entries if e.source.name.endswith(".MP4"))
    assert all(e.action == "skip-date" for e in plan.entries if e.source.name.endswith(".WAV"))


def test_sidecar_xml_travels_with_video(dji_card, tmp_path: Path) -> None:
    """Service XML rides along into the video's folder (Sony M01 verified)."""
    card = dji_card()
    clip_dir = card / "DCIM" / "100MEDIA"
    (clip_dir / "DJI_0001.xml").write_bytes(b"<metadata/>")  # same stem
    (clip_dir / "DJI_0001M01.xml").write_bytes(b"<sony-like/>")  # Sony M01 tail
    (clip_dir / "DJI_0002_001.xml").write_bytes(b"<dji-like/>")  # numeric tail
    (clip_dir / "OTHER.xml").write_bytes(b"<other/>")  # different stem → stays
    root = tmp_path / "root"
    plan = build_plan(card, root)
    sidecars = [e for e in plan.entries if e.is_sidecar]
    assert [e.source.name for e in sidecars] == [
        "DJI_0001.xml",
        "DJI_0001M01.xml",
        "DJI_0002_001.xml",
    ]
    assert all(e.folder.startswith("cam") for e in sidecars)
    assert all(e.action == "copy" for e in sidecars)
    summary = execute_copy(plan)
    assert summary.ok
    assert (root / sidecars[0].folder / "DJI_0001.xml").read_bytes() == b"<metadata/>"
    assert (root / sidecars[0].folder / "DJI_0001M01.xml").read_bytes() == b"<sony-like/>"
    assert not (root / sidecars[0].folder / "OTHER.xml").exists()
    # rerun: video already-copied → sidecar too (ledger)
    plan2 = build_plan(card, root)
    again = [e for e in plan2.entries if e.is_sidecar]
    assert all(e.action == "already-copied" for e in again)


def test_verification_size_mismatch_fails_entry(
    dji_card, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Copied file must match the source size; mismatch → deleted, no ledger."""
    card = dji_card()
    root = tmp_path / "root"
    plan = build_plan(card, root)

    real_commit = copyplan._commit_part

    def corrupted_commit(tmp: Path, dst: Path) -> bool:
        committed = real_commit(tmp, dst)
        if committed:
            dst.write_bytes(dst.read_bytes()[:-1])  # simulate truncated copy
        return committed

    monkeypatch.setattr(copyplan, "_commit_part", corrupted_commit)
    summary = execute_copy(plan)
    assert not summary.ok
    assert {e.source.name for e, _ in summary.failed} == {
        "DJI_0001.MP4",
        "DJI_0002.MP4",
        "REC_0001.WAV",
    }
    ledger_text = (
        (root / copyplan.LEDGER_NAME).read_text(encoding="utf-8")
        if (root / copyplan.LEDGER_NAME).is_file()
        else "{}"
    )
    assert "DJI" not in ledger_text
    assert all(not e.dest.is_file() for e, _ in summary.failed)
    report = (root / copyplan.REPORT_NAME).read_text(encoding="utf-8")
    assert "Ошибки копирования" in report


def test_verification_ok_goes_to_ledger(dji_card, tmp_path: Path) -> None:
    card = dji_card()
    root = tmp_path / "root"
    summary = execute_copy(build_plan(card, root))
    assert summary.ok
    ledger = json.loads((root / copyplan.LEDGER_NAME).read_text(encoding="utf-8"))
    assert all(rec.get("verified") == "size" for rec in ledger["entries"].values())


def test_verify_sha256_ok_and_recorded(dji_card, tmp_path: Path) -> None:
    """M4 --verify: hashes recorded in ledger, report names sha256."""
    card = dji_card()
    root = tmp_path / "root"
    summary = execute_copy(build_plan(card, root), verify=True)
    assert summary.ok
    assert summary.sha256_checked == len(summary.copied) == 3
    ledger = json.loads((root / copyplan.LEDGER_NAME).read_text(encoding="utf-8"))
    for rec in ledger["entries"].values():
        assert rec.get("verified") == "sha256"
        assert len(rec.get("sha256", "")) == 64
    report = (root / copyplan.REPORT_NAME).read_text(encoding="utf-8")
    assert "sha256" in report


def test_verify_sha256_mismatch_deletes_copy(
    dji_card, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M4 --verify: a hash mismatch deletes the copy and skips the ledger."""
    card = dji_card()
    root = tmp_path / "root"
    real = copyplan._file_sha256

    def lying(path: Path, *args: object) -> str | None:  # noqa: ANN401 - fake hash
        return "0" * 64 if path.parent == root or root in path.parents else real(path, *args)  # type: ignore[arg-type]

    monkeypatch.setattr(copyplan, "_file_sha256", lying)
    summary = execute_copy(build_plan(card, root), verify=True)
    assert not summary.ok
    assert len(summary.failed) == 3
    assert summary.copied == []
    assert not list(root.rglob("*.MP4"))
    assert not list(root.rglob("*.WAV"))


def test_execute_copy_reports_byte_progress(dji_card, tmp_path: Path) -> None:
    """D24: cumulative byte progress is monotonic and ends at the grand total."""
    card = dji_card()
    root = tmp_path / "root"
    plan = build_plan(card, root)
    seen: list[tuple[int, int]] = []
    summary = execute_copy(plan, progress_bytes=lambda d, t, e: seen.append((d, t)))
    assert summary.ok
    grand = sum(e.size for e in plan.copy_entries())
    assert seen, "byte progress must be reported"
    assert all(t == grand for _, t in seen)
    assert seen == sorted(seen)
    assert seen[-1][0] == grand


def test_execute_copy_cancel_mid_file(dji_card, tmp_path: Path) -> None:
    """D24: stop during a file cleans the partial and stays out of the ledger."""
    card = dji_card()
    root = tmp_path / "root"
    plan = build_plan(card, root)
    stop = {"on": False}

    def on_bytes(done: int, total: int, entry) -> None:  # noqa: ANN001
        stop["on"] = True

    summary = execute_copy(plan, progress_bytes=on_bytes, should_stop=lambda: stop["on"])
    assert summary.cancelled
    assert summary.copied == []
    assert not list(root.rglob("*.part"))
    assert not list(root.rglob("DJI_0001.MP4"))


def test_copy_cancel_between_files(dji_card, tmp_path: Path) -> None:
    """GUI cancel: stop between files, ledger stays honest, nothing torn."""
    card = dji_card()
    root = tmp_path / "root"
    plan = build_plan(card, root)
    seen: list[str] = []

    def stop_after_first() -> bool:
        return len(seen) >= 1

    summary = execute_copy(plan, progress=lambda e: seen.append(e.source.name), should_stop=stop_after_first)
    assert summary.cancelled
    assert 1 <= len(summary.copied) <= 2
    ledger = json.loads((root / copyplan.LEDGER_NAME).read_text(encoding="utf-8"))
    assert len(ledger["entries"]) == len(summary.copied)
    assert not any(p.name.endswith(".part") for p in root.rglob("*"))


# ---- proxies (owner decisions 2026-12-10) -----------------------------------


@pytest.fixture
def proxy_card(tmp_path: Path) -> Path:
    """Sony-style card: CLIP masters + SUB proxies (live-verified layout)."""
    card = tmp_path / "card"
    clip = card / "M4ROOT" / "CLIP"
    sub = card / "M4ROOT" / "SUB"
    clip.mkdir(parents=True)
    sub.mkdir(parents=True)
    (clip / "Air9265.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))
    (sub / "Air9265S03.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))
    (sub / "Air9999S03.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))  # orphan
    return card


def test_proxy_detection_and_master_stem() -> None:
    from mediaingest.naming import is_proxy_file, proxy_original_stem

    assert is_proxy_file(Path("/x/M4ROOT/SUB/Air9265S03.MP4"))
    assert is_proxy_file(Path("/x/ANY/Air9265S03.MP4"))  # tail S<NN> works outside SUB too
    assert not is_proxy_file(Path("/x/M4ROOT/CLIP/Air9265.MP4"))
    assert proxy_original_stem(Path("Air9265S03.MP4")) == "Air9265"


def test_proxies_stay_by_default(proxy_card: Path) -> None:
    plan = build_plan(proxy_card)
    proxies = [e for e in plan.entries if e.is_proxy]
    assert proxies
    assert all(e.action == "skip-proxy" for e in proxies)


def test_proxy_sub_mode_sibling_folder(proxy_card: Path, tmp_path: Path) -> None:
    card = proxy_card
    root = tmp_path / "root"
    plan = build_plan(card, root, proxy_mode="sub")
    proxy = next(e for e in plan.entries if e.is_proxy and e.source.name == "Air9265S03.MP4")
    assert proxy.action == "copy"
    assert proxy.dest.parent.name == "cam1 pocket4p dlog 4K SUB"
    assert proxy.dest.name == "Air9265S03.MP4"  # unchanged
    summary = execute_copy(plan)
    assert summary.ok
    assert (root / "cam1 pocket4p dlog 4K SUB" / "Air9265S03.MP4").is_file()


def test_proxy_resolve_mode(proxy_card: Path, tmp_path: Path) -> None:
    card = proxy_card
    root = tmp_path / "root"
    plan = build_plan(card, root, proxy_mode="resolve")
    proxy = next(e for e in plan.entries if e.is_proxy and e.source.name == "Air9265S03.MP4")
    assert proxy.action == "copy"
    assert proxy.dest.parent == root / "cam1 pocket4p dlog 4K" / "Proxy"
    assert proxy.dest.name == "Air9265.MP4"  # renamed to the master's name
    summary = execute_copy(plan)
    assert summary.ok
    assert (root / "cam1 pocket4p dlog 4K" / "Proxy" / "Air9265.MP4").is_file()
    report = (root / copyplan.REPORT_NAME).read_text(encoding="utf-8")
    assert "копия (прокси):" in report and "Proxy/Air9265.MP4" in report


def test_orphan_proxy_is_skipped_with_reason(proxy_card: Path) -> None:
    plan = build_plan(proxy_card, proxy_mode="sub")
    orphan = next(e for e in plan.entries if e.source.name == "Air9999S03.MP4")
    assert orphan.action == "skip-proxy"
    assert "не найден" in (orphan.reason or "")


# ---- D51: vendor proxy conventions on a card (official sources) -------------


def test_canon_proxy_suffix_rides_with_master(tmp_path: Path) -> None:
    """Canon writes ``<master>_Proxy.MP4`` (EOS R5 II / C400 / C80 manuals);
    Resolve mode drops the suffix so the proxy carries the master name."""
    card = tmp_path / "card"
    canon = card / "DCIM" / "100CANON"
    canon.mkdir(parents=True)
    (canon / "MVI_0001.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))
    (canon / "MVI_0001_Proxy.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))
    root = tmp_path / "root"
    plan = build_plan(card, root, proxy_mode="resolve")
    master = next(e for e in plan.entries if e.source.name == "MVI_0001.MP4")
    proxy = next(e for e in plan.entries if e.source.name == "MVI_0001_Proxy.MP4")
    assert not master.is_proxy
    assert proxy.is_proxy and proxy.action == "copy"
    assert proxy.dest == root / master.folder / "Proxy" / "MVI_0001.MP4"


def test_nikon_same_name_proxy_keeps_name_in_sub_mode(tmp_path: Path) -> None:
    """Nikon proxy MP4 (same stem as the MOV master, Z8 manual) rides into the
    ``SUB`` folder unchanged; the master stays the planned clip."""
    card = tmp_path / "card"
    dcim = card / "DCIM"
    dcim.mkdir(parents=True)
    (dcim / "Z8_0001.MOV").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))
    (dcim / "Z8_0001.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))
    root = tmp_path / "root"
    plan = build_plan(card, root, proxy_mode="sub")
    master = next(e for e in plan.entries if e.source.name == "Z8_0001.MOV")
    proxy = next(e for e in plan.entries if e.source.name == "Z8_0001.MP4")
    assert not master.is_proxy and master.action == "copy"
    assert proxy.is_proxy and proxy.action == "copy"
    assert proxy.dest == root / f"{master.folder} SUB" / "Z8_0001.MP4"
    assert execute_copy(plan).ok


def test_insta360_lrv_maps_to_insv_master(tmp_path: Path) -> None:
    """Insta360 preview name differs from the master; the mapper resolves the
    VID_ stem (official online manual naming, lens digit 01/11 → 00/10)."""
    card = tmp_path / "card"
    dcim = card / "DCIM"
    dcim.mkdir(parents=True)
    master_name = "VID_20250719_131555_00_012.insv"
    proxy_name = "LRV_20250719_131555_01_012.lrv"
    (dcim / master_name).write_bytes(make_insta360_v3_bytes())
    (dcim / proxy_name).write_bytes(make_insta360_v3_bytes())
    root = tmp_path / "root"
    plan = build_plan(card, root, proxy_mode="resolve")
    master = next(e for e in plan.entries if e.source.name == master_name)
    proxy = next(e for e in plan.entries if e.source.name == proxy_name)
    assert not master.is_proxy
    assert proxy.is_proxy and proxy.action == "copy"
    assert proxy.dest == root / master.folder / "Proxy" / "VID_20250719_131555_00_012.mp4"


def test_gopro_gl_preview_pairs_with_gx_master(tmp_path: Path) -> None:
    """GoPro preview ``GL010001.LRV`` rides with the ``GX010001.MP4`` master;
    Resolve mode names the proxy after the master (Kdenlive naming pairs)."""
    card = tmp_path / "card"
    gopro = card / "DCIM" / "100GOPRO"
    gopro.mkdir(parents=True)
    (gopro / "GX010001.MP4").write_bytes(make_gopro_mov_bytes())
    (gopro / "GL010001.LRV").write_bytes(make_gopro_mov_bytes())
    root = tmp_path / "root"
    plan = build_plan(card, root, proxy_mode="resolve")
    master = next(e for e in plan.entries if e.source.name == "GX010001.MP4")
    proxy = next(e for e in plan.entries if e.source.name == "GL010001.LRV")
    assert not master.is_proxy and master.action == "copy"
    assert proxy.is_proxy and proxy.action == "copy"
    assert proxy.dest == root / master.folder / "Proxy" / "GX010001.mp4"


def test_blackmagic_proxy_generator_mov_and_mp4_pair_with_braw(tmp_path: Path) -> None:
    """Blackmagic Proxy Generator writes ProRes ``.mov`` (and H.264 ``.mp4``)
    into a ``Proxy`` subfolder; both pair with the same-stem ``.braw`` master
    and land in the Resolve layout under the master name."""
    card = tmp_path / "card"
    (card / "Proxy").mkdir(parents=True)
    (card / "A001_0101.braw").write_bytes(make_braw_bytes())
    (card / "Proxy" / "A001_0101.mov").write_bytes(make_gopro_mov_bytes())
    (card / "Proxy" / "A001_0102.mp4").write_bytes(make_dji_mp4_bytes())
    (card / "A001_0102.braw").write_bytes(make_braw_bytes())
    root = tmp_path / "root"
    plan = build_plan(card, root, proxy_mode="resolve")
    master = next(e for e in plan.entries if e.source.name == "A001_0101.braw")
    mov = next(e for e in plan.entries if e.source.name == "A001_0101.mov")
    mp4 = next(e for e in plan.entries if e.source.name == "A001_0102.mp4")
    assert not master.is_proxy and master.action == "copy"
    assert mov.is_proxy and mov.action == "copy"
    assert mov.dest == root / master.folder / "Proxy" / "A001_0101.mov"
    assert mp4.is_proxy and mp4.action == "copy"
    assert mp4.dest.parent == root / master.folder / "Proxy"
    assert mp4.dest.name == "A001_0102.mp4"


def test_p2_proxy_folder_same_stem_pairs_with_master(tmp_path: Path) -> None:
    """P2 cards keep proxies in ``CONTENTS/PROXY`` (P2 card structure); a
    same-stem master in ``CONTENTS/VIDEO`` is found card-wide."""
    card = tmp_path / "card"
    contents = card / "CONTENTS"
    (contents / "VIDEO").mkdir(parents=True)
    (contents / "PROXY").mkdir(parents=True)
    (contents / "VIDEO" / "0001AB.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))
    (contents / "PROXY" / "0001AB.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))
    root = tmp_path / "root"
    plan = build_plan(card, root, proxy_mode="sub")
    master = next(e for e in plan.entries if e.source == contents / "VIDEO" / "0001AB.MP4")
    proxy = next(e for e in plan.entries if e.source == contents / "PROXY" / "0001AB.MP4")
    assert not master.is_proxy and master.action == "copy"
    assert proxy.is_proxy and proxy.action == "copy"
    assert proxy.dest.parent.name.endswith(" SUB")


# ---- live-card findings (Osmo 360, 2026-12-10) ------------------------------


def test_appledouble_junk_is_not_media(tmp_path: Path) -> None:
    """`._X.MP4` resource-fork junk must never enter the plan (live Osmo 360)."""
    card = tmp_path / "card"
    card.mkdir()
    (card / "._CAM_001.MP4").write_bytes(make_dji_mp4_bytes())
    (card / "CAM_001.MP4").write_bytes(make_dji_mp4_bytes())
    plan = build_plan(card)
    assert [e.source.name for e in plan.entries] == ["CAM_001.MP4"]


def test_audio_inherits_device_from_video_sibling(tmp_path: Path) -> None:
    """Live Osmo 360: per-take trio shares the stem; WAV has no device name —
    it inherits the video sibling's identity (D18). Owner note: the WAV is
    the take's audio (lavalier or the video track's sound), possibly in a
    different channel layout."""
    card = tmp_path / "card"
    card.mkdir()
    stem = "CAM_20261004152909_0018_D_O001"
    (card / f"{stem}.OSV").write_bytes(make_djmd_mp4_bytes(make_djmd_bytes()))
    (card / f"{stem}.WAV").write_bytes(make_wav_bytes(channels=2, bits=16))
    (card / "ORPHAN.WAV").write_bytes(make_wav_bytes(channels=2, bits=16))
    plan = build_plan(card)
    entries = {e.source.name: e for e in plan.entries}
    assert entries[f"{stem}.WAV"].folder.endswith("osmonano 16bit")
    assert entries["ORPHAN.WAV"].folder.endswith("unknown 16bit")  # no sibling → honest
    assert entries[f"{stem}.WAV"].folder != entries["ORPHAN.WAV"].folder


# ---- D35 gate fixes: race guard, honest ledger match, fsync ----------------


def test_race_dest_created_after_plan_is_never_overwritten(dji_card, tmp_path: Path) -> None:
    """B1: a file landing at dest after planning (confirmation dialog is
    open meanwhile) must survive byte-for-byte; the entry fails honestly."""
    card = dji_card()
    root = tmp_path / "root"
    plan = build_plan(card, root)
    entry = next(e for e in plan.entries if e.source.name == "DJI_0001.MP4")
    entry.dest.parent.mkdir(parents=True, exist_ok=True)
    entry.dest.write_bytes(b"USER FILE")

    summary = execute_copy(plan)

    assert entry.dest.read_bytes() == b"USER FILE"
    assert any(failed is entry for failed, _reason in summary.failed)
    assert len(summary.copied) == 2
    ledger = json.loads((root / copyplan.LEDGER_NAME).read_text(encoding="utf-8"))
    rel = entry.dest.relative_to(root).as_posix()
    assert rel not in ledger["entries"]
    report = (root / copyplan.REPORT_NAME).read_text(encoding="utf-8")
    assert "Назначение:" in report and "Корень" not in report  # M3


def test_cancel_mid_file_preserves_race_created_dest(dji_card, tmp_path: Path) -> None:
    """B1: cancelling mid-file cleans only our .part, never a user file
    that appeared at dest while we were copying."""
    card = dji_card()
    root = tmp_path / "root"
    plan = build_plan(card, root)
    entry = next(e for e in plan.entries if e.source.name == "DJI_0001.MP4")
    stop = {"on": False}

    def on_bytes(done: int, total: int, e) -> None:  # noqa: ANN001
        if e is entry and not stop["on"]:
            entry.dest.parent.mkdir(parents=True, exist_ok=True)
            entry.dest.write_bytes(b"USER FILE")
            stop["on"] = True

    summary = execute_copy(plan, progress_bytes=on_bytes, should_stop=lambda: stop["on"])
    assert summary.cancelled
    assert entry.dest.read_bytes() == b"USER FILE"
    assert not list(root.rglob("*.part"))


def test_cross_card_same_relpath_and_size_is_not_already_copied(dji_card, tmp_path: Path) -> None:
    """M1: ledger identity is the source path — another physical card with
    the same relpath and size must still be copied (as _dup1)."""
    card = dji_card()
    root = tmp_path / "root"
    execute_copy(build_plan(card, root))
    original = (card / "DCIM" / "100MEDIA" / "DJI_0001.MP4").read_bytes()

    # second physical card: identical layout (same folders), one byte flipped
    card2 = tmp_path / "card2"
    shutil.copytree(card, card2)
    flipped = bytearray(original)
    flipped[30] ^= 0xFF  # inside the mdat payload: same size, new content
    (card2 / "DCIM" / "100MEDIA" / "DJI_0001.MP4").write_bytes(bytes(flipped))

    plan2 = build_plan(card2, root)
    entry2 = next(e for e in plan2.entries if e.source.name == "DJI_0001.MP4")
    assert entry2.action == "copy"
    execute_copy(plan2)
    assert entry2.dest.read_bytes() == bytes(flipped)
    assert entry2.dest.name == "DJI_0001_dup1.MP4"
    kept = root / "cam2 pocket4p dlog 4K" / "DJI_0001.MP4"
    assert kept.read_bytes() == original


def test_truncated_copy_is_not_already_copied(dji_card, tmp_path: Path) -> None:
    """M1/M2: a copy truncated by a power loss (ledger survived, bytes did
    not) must be re-copied, not silently skipped forever."""
    card = dji_card()
    root = tmp_path / "root"
    execute_copy(build_plan(card, root))
    dest = root / "cam2 pocket4p dlog 4K" / "DJI_0001.MP4"
    full = dest.read_bytes()
    dest.write_bytes(full[:10])

    plan2 = build_plan(card, root)
    entry = next(e for e in plan2.entries if e.source.name == "DJI_0001.MP4")
    assert entry.action == "copy"
    execute_copy(plan2)
    assert entry.dest.read_bytes() == full
    assert dest.read_bytes() == full[:10]  # truncated file itself untouched


def test_same_size_source_edit_is_not_already_copied(dji_card, tmp_path: Path) -> None:
    """M1: same size, changed bytes — the recorded source mtime tripwire
    must reject the match."""
    card = dji_card()
    root = tmp_path / "root"
    execute_copy(build_plan(card, root))
    src = card / "DCIM" / "100MEDIA" / "DJI_0001.MP4"
    data = bytearray(src.read_bytes())
    data[30] ^= 0xFF
    src.write_bytes(bytes(data))
    stat = src.stat()
    os.utime(src, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))

    plan2 = build_plan(card, root)
    entry = next(e for e in plan2.entries if e.source.name == "DJI_0001.MP4")
    assert entry.action == "copy"


def test_copy_fsyncs_before_commit(dji_card, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """M2: file data (and ledger/dir) are fsynced, not just renamed."""
    card = dji_card()
    root = tmp_path / "root"
    calls: list[int] = []
    monkeypatch.setattr(os, "fsync", lambda fd: calls.append(fd))
    execute_copy(build_plan(card, root))
    assert calls


# ---- D37: hidden service files + legacy migration ---------------------------


def test_service_files_are_hidden_dotfiles(dji_card, tmp_path: Path) -> None:
    """D37 (owner): ledger/report live as dotfiles in the destination root;
    no visible underscore-named service files are created."""
    assert copyplan.LEDGER_NAME == ".mediaingest_ledger.json"
    assert copyplan.REPORT_NAME == ".mediaingest_report.txt"
    card = dji_card()
    root = tmp_path / "root"
    execute_copy(build_plan(card, root))
    assert (root / copyplan.LEDGER_NAME).is_file()
    assert (root / copyplan.REPORT_NAME).is_file()
    assert not list(root.rglob("_mediaingest_*"))


def test_legacy_service_files_are_read_then_migrated(dji_card, tmp_path: Path) -> None:
    """D37: a pre-D37 destination keeps working — the visible ledger is
    honored by the (dry) plan, and the next real copy renames it (and the
    report) to the dotfile names without touching the copied media."""
    card = dji_card()
    root = tmp_path / "root"
    execute_copy(build_plan(card, root))
    os.replace(root / copyplan.LEDGER_NAME, root / copyplan.LEGACY_LEDGER_NAME)
    os.replace(root / copyplan.REPORT_NAME, root / copyplan.LEGACY_REPORT_NAME)
    dest = root / "cam2 pocket4p dlog 4K" / "DJI_0001.MP4"
    original = dest.read_bytes()
    dest.unlink()  # one file needs a real re-copy → execute_copy runs

    plan = build_plan(card, root)  # dry: legacy ledger read, nothing renamed
    assert (root / copyplan.LEGACY_LEDGER_NAME).is_file()
    assert not (root / copyplan.LEDGER_NAME).exists()
    others = [e for e in plan.entries if e.source.name != "DJI_0001.MP4"]
    assert others and all(e.action == "already-copied" for e in others)

    execute_copy(plan)
    assert dest.read_bytes() == original  # media intact
    assert not (root / copyplan.LEGACY_LEDGER_NAME).exists()  # migrated away
    assert not (root / copyplan.LEGACY_REPORT_NAME).exists()
    ledger = json.loads((root / copyplan.LEDGER_NAME).read_text(encoding="utf-8"))
    assert len(ledger["entries"]) == 3  # migrated record + re-copied file


# ---- D38: renamed mountpoint + pause ----------------------------------------


def test_ledger_from_renamed_mountpoint_still_matches(dji_card, tmp_path: Path) -> None:
    """D38: same card remounted under another name («LUMIX 1») — the
    recorded source path differs, but relpath tail + recorded mtime +
    on-disk size still prove the copy."""
    card = dji_card()
    root = tmp_path / "root"
    execute_copy(build_plan(card, root))
    path = root / copyplan.LEDGER_NAME
    data = json.loads(path.read_text(encoding="utf-8"))
    for rec in data["entries"].values():
        rec["source"] = str(rec["source"]).replace(str(card), "/Volumes/RENAMED-CARD")
    path.write_text(json.dumps(data), encoding="utf-8")

    plan = build_plan(card, root)
    assert plan.entries and all(e.action == "already-copied" for e in plan.entries)


def test_pause_blocks_copy_until_resumed(dji_card, tmp_path: Path) -> None:
    """D38: should_pause holds the copy before the next chunk; resuming
    finishes normally and cancel still wins over a pause."""
    import threading

    card = dji_card()
    root = tmp_path / "root"
    allowed = threading.Event()  # clear = paused
    outcome: dict[str, object] = {}

    def run() -> None:
        outcome["summary"] = execute_copy(build_plan(card, root), should_pause=lambda: not allowed.is_set())

    thread = threading.Thread(target=run)
    thread.start()
    thread.join(timeout=0.6)
    assert thread.is_alive()  # held by the pause, nothing committed yet
    assert not list(root.rglob("*.MP4")) and not list(root.rglob("*.WAV"))
    allowed.set()
    thread.join(timeout=10)
    assert not thread.is_alive()
    assert outcome["summary"].ok  # type: ignore[attr-defined]
    assert len(outcome["summary"].copied) == 3  # type: ignore[attr-defined]


def test_sha256_verify_honours_stop(dji_card, tmp_path: Path) -> None:
    """D39 (gate M8): hashing polls stop between chunks — a stopped verify
    returns None (→ cancelled run) instead of hashing to completion deaf."""
    import hashlib

    card = dji_card()
    src = card / "DCIM" / "100MEDIA" / "DJI_0001.MP4"
    expected = hashlib.sha256(src.read_bytes()).hexdigest()
    assert copyplan._file_sha256(src) == expected
    assert copyplan._file_sha256(src, should_stop=lambda: True) is None

    root = tmp_path / "root"
    armed = {"on": False}

    def progress_bytes(done: int, grand: int, entry: object) -> None:
        armed["on"] = True  # stop from the next poll on

    summary = execute_copy(
        build_plan(card, root),
        verify=True,
        progress_bytes=progress_bytes,
        should_stop=lambda: armed["on"],
    )
    assert summary.cancelled and summary.failed == []


# ---- D41: same-model bodies separate, also across runs ----------------------


def _one_body_card(tmp_path: Path, name: str, serial: str) -> Path:
    card = tmp_path / name
    media = card / "DCIM" / "100MEDIA"
    media.mkdir(parents=True)
    (media / "DJI_0001.MP4").write_bytes(make_dji_mp4_bytes(serial=serial))
    return card


def test_second_body_same_model_gets_next_folder_across_runs(tmp_path: Path) -> None:
    """D41 (owner): two Pocket 4P bodies unloaded in separate runs into one
    destination must not merge — body B takes cam2, body A keeps cam1."""
    root = tmp_path / "root"
    card_a = _one_body_card(tmp_path, "cardA", "ANHXP7B002CM9X2")
    card_b = _one_body_card(tmp_path, "cardB", "ANHXP7B002CM9Y7")

    execute_copy(build_plan(card_a, root))
    assert (root / "cam1 pocket4p dlog 4K" / "DJI_0001.MP4").is_file()

    plan_b = build_plan(card_b, root)
    assert plan_b.folders == ["cam2 pocket4p dlog 4K"]
    execute_copy(plan_b)
    assert (root / "cam2 pocket4p dlog 4K" / "DJI_0001.MP4").is_file()

    # body A again: still cam1 (ledgered serial reuses its number), no recopy
    plan_a2 = build_plan(card_a, root)
    entry = next(e for e in plan_a2.entries if e.source.name == "DJI_0001.MP4")
    assert entry.folder == "cam1 pocket4p dlog 4K"
    assert entry.action == "already-copied"
    # body B again: still cam2
    plan_b2 = build_plan(card_b, root)
    entry_b = next(e for e in plan_b2.entries if e.source.name == "DJI_0001.MP4")
    assert entry_b.folder == "cam2 pocket4p dlog 4K" and entry_b.action == "already-copied"


def test_build_plan_reports_probe_progress(dji_card, tmp_path: Path) -> None:
    """D42 (owner): build_plan reports per-file probing progress (done,
    total, name) so the GUI bar moves during scans and destination checks."""
    card = dji_card()
    calls: list[tuple[int, int, str]] = []
    build_plan(card, tmp_path / "root", probe_progress=lambda d, t, n: calls.append((d, t, n)))
    assert calls and calls[-1][0] == calls[-1][1] == len(calls)
    assert all(d == i + 1 for i, (d, _t, _n) in enumerate(calls))


def test_ledger_records_body_serial(tmp_path: Path) -> None:
    """D41: copied records carry the body serial for cross-run numbering."""
    root = tmp_path / "root"
    card = _one_body_card(tmp_path, "cardA", "ANHXP7B002CM9X2")
    execute_copy(build_plan(card, root))
    ledger = json.loads((root / copyplan.LEDGER_NAME).read_text(encoding="utf-8"))
    assert any(rec.get("serial") == "ANHXP7B002CM9X2" for rec in ledger["entries"].values())


# ---- D44: same-model Zoom recorders separate by scene name (audio only) ----


def _f3_scene_card(tmp_path: Path, name: str, scene: str) -> Path:
    card = tmp_path / name
    card.mkdir(parents=True)
    (card / "ZOOM_F3_MIC_001.WAV").write_bytes(
        make_wav_bytes(
            bits=32,
            bwf=True,
            orig_date="2026-12-11",
            originator="ZOOM F3",
            scene=scene,
        )
    )
    return card


def test_same_model_recorders_separate_by_scene_across_runs(tmp_path: Path) -> None:
    """D44 (owner): two Zoom F3 bodies unload in separate runs into one
    destination.  Each recorder gets a different scene name, so body B
    takes rec2 and body A keeps rec1 (scene token ledgered like D41)."""
    root = tmp_path / "root"
    card_a = _f3_scene_card(tmp_path, "cardA", "F3A_MIC")
    card_b = _f3_scene_card(tmp_path, "cardB", "F3B_MIC")

    execute_copy(build_plan(card_a, root))
    assert (root / "rec1 f3 32bit" / "ZOOM_F3_MIC_001.WAV").is_file()

    plan_b = build_plan(card_b, root)
    assert plan_b.folders == ["rec2 f3 32bit"]
    entry_b = next(e for e in plan_b.entries if e.source.name.endswith(".WAV"))
    assert entry_b.serial == "scene:F3B_MIC#rec2" and entry_b.action == "copy"
    execute_copy(plan_b)
    assert (root / "rec2 f3 32bit" / "ZOOM_F3_MIC_001.WAV").is_file()

    # recorder A again: still rec1, already copied, token reused from ledger
    plan_a2 = build_plan(card_a, root)
    entry_a2 = next(e for e in plan_a2.entries if e.source.name.endswith(".WAV"))
    assert entry_a2.folder == "rec1 f3 32bit"
    assert entry_a2.action == "already-copied"
    assert entry_a2.serial == "scene:F3A_MIC#rec1"

    ledger = json.loads((root / copyplan.LEDGER_NAME).read_text(encoding="utf-8"))
    serials = {rec.get("serial") for rec in ledger["entries"].values()}
    assert {"scene:F3A_MIC#rec1", "scene:F3B_MIC#rec2"} <= serials


def test_owner_set_mic_sum_scenes_separate_across_runs(tmp_path: Path) -> None:
    """D44 (owner): MIC/SUM are names the owner entered in his recorder
    settings (not a Zoom default), so his two cards write different exact
    scenes (ZOOM_F3_MIC vs ZOOM_F3_SUM — the scene+filename-template
    combination in metadata) and separate across runs.  Only an
    *identical* exact scene on both recorders would merge."""
    root = tmp_path / "root"
    card_a = _f3_scene_card(tmp_path, "cardA", "ZOOM_F3_MIC")
    card_b = _f3_scene_card(tmp_path, "cardB", "ZOOM_F3_SUM")
    execute_copy(build_plan(card_a, root))
    plan_b = build_plan(card_b, root)
    assert plan_b.folders == ["rec2 f3 32bit"]
    entry_b = next(e for e in plan_b.entries if e.source.name.endswith(".WAV"))
    assert entry_b.serial == "scene:ZOOM_F3_SUM#rec2" and entry_b.action == "copy"


# ---- D45: recorder-only accumulating batch counter (identical defaults) ----


def test_identical_default_scene_recorders_separate_by_source_batch(
    tmp_path: Path,
) -> None:
    """D45 (owner): both recorders left on the identical default scene —
    metadata cannot prove the body, so each new recognised source batch
    accumulates the next recN in this destination; a recognised source
    keeps its number on later plans."""
    root = tmp_path / "root"
    card_a = _f3_scene_card(tmp_path, "cardA", "ZOOM_F3")
    card_b = _f3_scene_card(tmp_path, "cardB", "ZOOM_F3")

    execute_copy(build_plan(card_a, root))
    assert (root / "rec1 f3 32bit" / "ZOOM_F3_MIC_001.WAV").is_file()

    plan_b = build_plan(card_b, root)
    assert plan_b.folders == ["rec2 f3 32bit"]
    entry_b = next(e for e in plan_b.entries if e.source.name.endswith(".WAV"))
    assert entry_b.serial == "scene:ZOOM_F3#rec2" and entry_b.action == "copy"
    execute_copy(plan_b)
    assert (root / "rec2 f3 32bit" / "ZOOM_F3_MIC_001.WAV").is_file()

    plan_a2 = build_plan(card_a, root)
    entry_a2 = next(e for e in plan_a2.entries if e.source.name.endswith(".WAV"))
    assert entry_a2.folder == "rec1 f3 32bit"
    assert entry_a2.action == "already-copied"
    assert entry_a2.serial == "scene:ZOOM_F3#rec1"


def test_recognised_source_new_file_stays_in_its_batch(tmp_path: Path) -> None:
    """D45: the same card re-planned after recording more files — old files
    strongly match the ledger, so the batch number is recognised and the
    new file joins the same recN instead of taking the next one."""
    root = tmp_path / "root"
    card = _f3_scene_card(tmp_path, "cardA", "ZOOM_F3")
    execute_copy(build_plan(card, root))

    (card / "ZOOM_F3_MIC_002.WAV").write_bytes(
        make_wav_bytes(
            bits=32,
            bwf=True,
            orig_date="2026-12-11",
            originator="ZOOM F3",
            scene="ZOOM_F3",
        )
    )
    plan = build_plan(card, root)
    assert plan.folders == ["rec1 f3 32bit"]
    new_entry = next(e for e in plan.entries if e.source.name.endswith("_002.WAV"))
    assert new_entry.action == "copy" and new_entry.serial == "scene:ZOOM_F3#rec1"


def test_generic_recorder_wav_without_scene_uses_batch_counter(tmp_path: Path) -> None:
    """D45 isolation: a vendor-less WAV (no scene, no serial) is a recorder
    by role and gets the batch counter; video identity paths untouched."""
    root = tmp_path / "root"
    card_a = tmp_path / "cardA"
    card_b = tmp_path / "cardB"
    for card in (card_a, card_b):
        card.mkdir(parents=True)
        (card / "REC_0001.WAV").write_bytes(
            make_wav_bytes(channels=2, bits=24, bwf=True, orig_date="2026-12-11")
        )
    execute_copy(build_plan(card_a, root))
    assert (root / "rec1 unknown 24bit" / "REC_0001.WAV").is_file()
    plan_b = build_plan(card_b, root)
    assert plan_b.folders == ["rec2 unknown 24bit"]
    entry_b = next(e for e in plan_b.entries if e.source.name.endswith(".WAV"))
    assert entry_b.serial == "recorder#rec2" and entry_b.action == "copy"


def _one_clip_card(base: Path, name: str, filename: str, *, model: str = "Pocket 4P", serial: str) -> Path:
    card = base / name
    (card / "DCIM" / "100MEDIA").mkdir(parents=True)
    (card / "DCIM" / "100MEDIA" / filename).write_bytes(make_dji_mp4_bytes(model=model, serial=serial))
    return card


def test_d50_same_camera_next_card_keeps_its_number(tmp_path: Path) -> None:
    """D50 (owner, 2026-12-13): a camera already numbered in the destination
    keeps its folder when its next card arrives."""
    root = tmp_path / "root"
    first = _one_clip_card(tmp_path, "card-a", "DJI_0001.MP4", serial="ANHXP7B002CM9X2")
    execute_copy(build_plan(first, root))
    assert (root / "cam1 pocket4p dlog 4K" / "DJI_0001.MP4").is_file()

    second = _one_clip_card(tmp_path, "card-b", "DJI_0009.MP4", serial="ANHXP7B002CM9X2")
    plan = build_plan(second, root)
    assert plan.folders == ["cam1 pocket4p dlog 4K"]
    execute_copy(plan)
    assert (root / "cam1 pocket4p dlog 4K" / "DJI_0009.MP4").is_file()
    assert not (root / "cam2 pocket4p dlog 4K").exists()


def test_d50_new_body_takes_next_number(tmp_path: Path) -> None:
    """D50: a different body of the same model gets the next number."""
    root = tmp_path / "root"
    first = _one_clip_card(tmp_path, "card-a", "DJI_0001.MP4", serial="ANHXP7B002CM9X2")
    execute_copy(build_plan(first, root))

    second = _one_clip_card(tmp_path, "card-b", "DJI_0001.MP4", serial="ANHXP7B002CM9Y7")
    plan = build_plan(second, root)
    assert plan.folders == ["cam2 pocket4p dlog 4K"]


def test_d50_new_camera_model_takes_next_number(tmp_path: Path) -> None:
    """D50: numbering is one destination-wide sequence, not per model."""
    root = tmp_path / "root"
    first = _one_clip_card(tmp_path, "card-a", "DJI_0001.MP4", serial="ANHXP7B002CM9X2")
    execute_copy(build_plan(first, root))

    second = _one_clip_card(tmp_path, "card-b", "DJI_0001.MP4", model="Mavic 3", serial="A27ZN8M00CCCQP")
    plan = build_plan(second, root)
    assert plan.folders == ["cam2 mavic3 dlog 4K"]
