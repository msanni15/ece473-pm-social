"""Freeze lock also covers any dated post-freeze addendum (AMENDMENT_*.md); the power numbers in spec §6 are reproducible."""
import importlib
import json
import sys
from pathlib import Path

P = Path(__file__).resolve().parents[1]
for sub in ("stats", "", "ledger", "collectors/official", "collectors/reference"):
    sys.path.insert(0, str(P / sub))
sys.path.insert(0, str(P.parent / "src"))


def test_spec_hash_changes_when_an_amendment_changes(tmp_path, monkeypatch):
    ra = importlib.import_module("run_analysis")
    spec = tmp_path / "PREREGISTRATION_DRAFT.md"
    spec.write_text("draft")
    monkeypatch.setattr(ra, "SPEC", spec)
    base = ra.spec_hash()
    amend = tmp_path / "AMENDMENT_01_2026-12-18.md"
    amend.write_text("a")
    with_amend = ra.spec_hash()
    amend.write_text("b")
    assert len({base, with_amend, ra.spec_hash()}) == 3


def test_confirmatory_refuses_when_amendment_edited_after_freeze(tmp_path, monkeypatch):
    ra = importlib.import_module("run_analysis")
    spec = tmp_path / "PREREGISTRATION_DRAFT.md"
    spec.write_text("draft")
    (tmp_path / "AMENDMENT_01_x.md").write_text("a")
    frozen = tmp_path / "FROZEN.txt"
    monkeypatch.setattr(ra, "SPEC", spec)
    monkeypatch.setattr(ra, "FROZEN", frozen)
    monkeypatch.setattr(ra, "DATA", tmp_path / "data")
    frozen.write_text(f"{ra.spec_hash()} 2027-01-31\n")
    assert ra.check_lock("confirmatory") == "2027-01-31"
    (tmp_path / "AMENDMENT_01_x.md").write_text("edited")
    try:
        ra.check_lock("confirmatory")
        raise AssertionError("lock did not refuse")
    except SystemExit as e:
        assert "differs" in str(e)


def test_spec_section_6_power_numbers():
    pw = importlib.import_module("power")
    assert round(pw.n_eff_one_sample(0.025, 0.005)) == 155        # §6 inputs; an earlier draft said 620 (wrong)
    assert round(pw.n_eff_one_sample(0.05, 0.005)) == 618          # what 620 actually corresponds to (sigma = 5)
    assert round(pw.n_eff_one_sample(0.025, 0.005, 0.05 / 3)) == 220
    assert round(pw.n_eff_one_sample(0.04, 0.005, 0.05 / 3)) == 564
    s = {"H1_post": {"sd": 0.020543025367664943, "n": 1791, "n_eff": 1382.8418370620977}}
    t = pw.table(s)["h3_mde_holm_strictest_one_sided"]
    assert [round(t[k] * 100, 2) for k in ("share=0.05", "share=0.10", "share=0.20", "share=0.30")] == [0.75, 0.55, 0.41, 0.36]


def test_one_and_two_sided_are_distinct():
    pw = importlib.import_module("power")
    assert pw.z_sum(0.05, sided=2) > pw.z_sum(0.05, sided=1)
    assert round(pw.n_eff_one_sample(0.025, 0.005, sided=2)) == 196   # (1.96 + 0.84)^2 * 25
    assert round(pw.n_eff_one_sample(0.025, 0.005, 0.05 / 3, sided=2)) == 262
    try:
        pw.z_sum(0.05, sided=3)
        raise AssertionError
    except ValueError:
        pass


def test_missing_social_months_listed(tmp_path, monkeypatch):
    import pandas as pd
    ra = importlib.import_module("run_analysis")
    monkeypatch.setattr(ra, "DATA", tmp_path)
    d = tmp_path / "social_posts" / "bluesky" / "2025-26"
    d.mkdir(parents=True)
    (d / "2025-10.csv.gz").write_bytes(b"")
    games = pd.DataFrame({"season": ["2025-26"] * 3, "game_date_local": ["2025-10-22", "2025-11-02", "2026-12-01"],
                          "tipoff_utc": ["2025-10-23T00:00:00Z", "2025-11-03T00:00:00Z", "2099-01-01T00:00:00Z"]})
    assert ra.missing_social_months(games, ["2025-26"], None) == ["2025-26/2025-11"]   # future game ignored
