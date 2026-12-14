"""Manufacturer registry (D20): canon families + local official-spec extensions."""

from __future__ import annotations

from mediaingest.families import FamilyStatus, families


def test_merged_registry_contains_canon_and_extensions() -> None:
    merged = families()
    for family_id in ("sony", "bmd", "dji", "panasonic", "colr", "canon", "fujifilm"):
        assert family_id in merged, family_id
    for family_id in ("gopro", "nikon", "insta360"):
        assert family_id in merged, family_id


def test_ready_and_needs_sample_split() -> None:
    merged = families()
    assert merged["gopro"].status is FamilyStatus.READY  # official GPMF spec
    assert merged["gopro"].default_enabled is True
    assert merged["insta360"].status is FamilyStatus.READY  # INSV spec + live X4
    assert merged["insta360"].default_enabled is True
    # Canon became READY 2026-12-14 (CNOP/CNLG live samples in SteadyColor);
    # Nikon and Fujifilm still wait for a live sample.
    assert merged["canon"].status is FamilyStatus.READY
    assert merged["canon"].default_enabled is True
    for family_id in ("nikon", "fujifilm"):
        assert merged[family_id].status is FamilyStatus.NEEDS_SAMPLE
        assert merged[family_id].default_enabled is False


def test_default_families_include_gopro_and_insta360() -> None:
    from mediaingest.headers import default_families

    assert "gopro" in default_families()
    assert "insta360" in default_families()
    assert "nikon" not in default_families()
