"""CLI acceptance (M1): dry scan, copy --root, idempotent rerun."""

from __future__ import annotations

from pathlib import Path

import pytest

from mediaingest.cli import main
from mediaingest.copyplan import LEDGER_NAME, REPORT_NAME

from .conftest import make_dji_mp4_bytes, make_wav_bytes


@pytest.fixture
def card(tmp_path: Path) -> Path:
    """Test card: two cameras of one model (different serials) + a recorder."""
    root = tmp_path / "card"
    (root / "PRIVATE").mkdir(parents=True)
    (root / "DJI_0001.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9X2"))
    (root / "DJI_0002.MP4").write_bytes(make_dji_mp4_bytes(serial="ANHXP7B002CM9Y7"))
    (root / "REC_0001.WAV").write_bytes(make_wav_bytes(channels=6, bits=32, bwf=True, orig_date="2026-12-01"))
    return root


def test_scan_prints_contract_folders(card: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scan", str(card)]) == 0
    out = capsys.readouterr().out
    assert "cam1 pocket4p dlog 4K" in out
    assert "cam2 pocket4p dlog 4K" in out
    assert "rec3 unknown 32bit" in out
    assert "already-copied 0" in out


def test_scan_writes_nothing(card: Path) -> None:
    snapshot = {p.name: p.read_bytes() for p in card.rglob("*") if p.is_file()}
    main(["scan", str(card)])
    assert {p.name: p.read_bytes() for p in card.rglob("*") if p.is_file()} == snapshot


def test_copy_to_root_and_rerun(card: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = tmp_path / "shoot"
    assert main(["copy", str(card), "--root", str(root), "--yes"]) == 0
    out = capsys.readouterr().out
    assert "Скопировано 3 файл(ов)" in out
    assert (root / "cam1 pocket4p dlog 4K" / "DJI_0001.MP4").is_file()
    assert (root / "rec3 unknown 32bit" / "REC_0001.WAV").is_file()
    assert (root / LEDGER_NAME).is_file()  # D37: hidden dotfiles
    assert (root / REPORT_NAME).is_file()
    assert not list(root.rglob("_mediaingest_*"))

    assert main(["copy", str(card), "--root", str(root), "--yes"]) == 0
    out2 = capsys.readouterr().out
    assert out2.count("already-copied") >= 3
    assert "Копировать нечего" in out2


def test_copy_verify_flag(card: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """M4: --verify flows into the copy and the ledger records sha256."""
    import json

    root = tmp_path / "shoot"
    assert main(["copy", str(card), "--root", str(root), "--yes", "--verify"]) == 0
    out = capsys.readouterr().out
    assert "sha256" in out
    ledger = json.loads((root / LEDGER_NAME).read_text(encoding="utf-8"))
    assert all(rec.get("verified") == "sha256" for rec in ledger["entries"].values())


def test_copy_without_root_is_plan_only(
    card: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["copy", str(card)]) == 0
    out = capsys.readouterr().out
    assert "только план" in out
    assert not list(tmp_path.rglob("*mediaingest_*"))  # plan-only writes no service files


def test_scan_unknown_path_errors(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        main(["scan", "/nonexistent/path/xyz"])
    assert "not a directory" in capsys.readouterr().err


def test_scan_date_filter_only_touches_audio(card: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["scan", str(card), "--date", "2026-12-10"]) == 0
    out = capsys.readouterr().out
    assert "cam1 pocket4p dlog 4K" in out
    assert "REC_0001.WAV" in out and "[skip: дата записи 2026-12-01 ≠ 2026-12-10]" in out


def test_copy_date_filter_copies_video_skips_audio(
    card: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "shoot"
    assert main(["copy", str(card), "--root", str(root), "--yes", "--date", "2026-12-10"]) == 0
    out = capsys.readouterr().out
    assert "проверка размеров: OK" in out
    assert (root / "cam1 pocket4p dlog 4K" / "DJI_0001.MP4").is_file()
    assert not (root / "rec3 unknown 32bit").exists()
    report = (root / REPORT_NAME).read_text(encoding="utf-8")
    assert "не скопировано по дате: 1" in report
    assert "Проверка размеров копий: OK 2, ошибок 0" in report
