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


def test_pre_share_and_strata_helpers():
    import pandas as pd
    ra = importlib.import_module("run_analysis")
    m = pd.DataFrame({"pre": [0.02, 0.0, 0.01], "post": [0.01, 0.005, -0.02]})
    s = ra.pre_share(m)
    assert round(s.iloc[0], 3) == 0.667 and pd.isna(s.iloc[1]) and pd.isna(s.iloc[2])   # < 1 tick total: undefined


def test_placebo_events_use_a_no_change_game_at_the_same_lead():
    import pandas as pd
    ra = importlib.import_module("run_analysis")
    games = pd.DataFrame([
        {"game_id": "g1", "season": "2024-25", "home": "bos", "away": "nyk", "tipoff_utc": "2025-01-10T00:30:00Z"},
        {"game_id": "g2", "season": "2024-25", "home": "bos", "away": "mia", "tipoff_utc": "2025-01-12T00:30:00Z"},
        {"game_id": "g3", "season": "2024-25", "home": "bos", "away": "lal", "tipoff_utc": "2025-01-11T00:30:00Z"}])
    ev = pd.DataFrame([{"event_id": "e1", "game_id": "g1", "team": "bos", "report_ts_utc": "2025-01-09T22:30:00Z",
                        "status_before": "questionable", "status_after": "out", "player_id": "p", "stratum": "x", "mins": 25}])
    allev = pd.concat([ev, pd.DataFrame([{"event_id": "e3", "game_id": "g3", "team": "bos"}])])
    pe = ra.placebo_events(ev, allev, games)
    assert list(pe.game_id) == ["g2"] and list(pe.report_ts_utc) == ["2025-01-11T22:30:00Z"]   # g3 had a change


def test_h3_recompute_refuses_without_all_platforms_and_runs_once(tmp_path, monkeypatch):
    import pandas as pd
    rp = importlib.import_module("recompute_h3_power")
    ra = importlib.import_module("run_analysis")
    monkeypatch.setattr(ra, "DATA", tmp_path)
    monkeypatch.setattr(rp, "DATA", tmp_path)
    monkeypatch.setattr(rp, "OUT", tmp_path / "results" / "h3_power_recompute.json")
    games = pd.DataFrame({"season": ["2024-25"], "game_date_local": ["2024-11-02"], "tipoff_utc": ["2024-11-03T00:00:00Z"]})
    d = tmp_path / "social_posts" / "bluesky" / "2024-25"
    d.mkdir(parents=True)
    (d / "2024-11.csv.gz").write_bytes(b"")
    probs = rp.gates(games)
    assert any(p.startswith("reddit") for p in probs) and not any(p.startswith("mastodon") for p in probs)
    assert not any(p.startswith("bluesky") for p in probs)
    rp.OUT.parent.mkdir(parents=True)
    rp.OUT.write_text("{}")
    assert any("already run once" in p for p in rp.gates(games))


def test_h3_recompute_refuses_until_confirmatory_inputs_are_complete(tmp_path, monkeypatch):
    """Its one-time output includes the confirmatory eligible count: it must wait for 2025-26 official events,
    confirmatory social posts and box scores, not only for the 2024-25 inputs."""
    import pandas as pd
    rp = importlib.import_module("recompute_h3_power")
    ra = importlib.import_module("run_analysis")
    monkeypatch.setattr(ra, "DATA", tmp_path)
    monkeypatch.setattr(rp, "DATA", tmp_path)
    games = pd.DataFrame({"game_id": ["g1", "g2"], "season": ["2025-26", "2025-26"],
                          "game_date_local": ["2025-11-02", "2025-11-03"],
                          "tipoff_utc": ["2025-11-03T00:00:00Z", "2025-11-04T00:00:00Z"],
                          "espn_event_id": ["1", "2"]})
    now = pd.Timestamp("2026-12-18", tz="UTC")
    probs = rp.confirmatory_input_gaps(games, pd.DataFrame(), now)
    assert any(p.startswith("bluesky") for p in probs) and any(p.startswith("reddit") for p in probs)
    assert any("official events" in p for p in probs) and any("box scores" in p for p in probs)
    for platform in ra.MONITORED:
        d = tmp_path / "social_posts" / platform / "2025-26"
        d.mkdir(parents=True)
        (d / "2025-11.csv.gz").write_bytes(b"")
    assert any("collection windows" in p for p in rp.confirmatory_input_gaps(games, pd.DataFrame(), now))
    for platform in ra.MONITORED:
        w = tmp_path / "collection_windows" / platform / "2025-26"
        w.mkdir(parents=True)
        (w / "2025-11.csv.gz").write_bytes(b"")
    box = tmp_path / "raw" / "espn" / "summary"
    box.mkdir(parents=True)
    for i in ("1", "2"):
        (box / f"{i}.json").write_text("{}")
    events = pd.DataFrame({"game_id": ["g1", "g2"]})
    assert rp.confirmatory_input_gaps(games, events, now) == []
    assert any("official events" in p for p in rp.confirmatory_input_gaps(games, events.iloc[:1], now))


def test_h3_recompute_refuses_and_writes_nothing_when_2025_26_events_missing(tmp_path, monkeypatch):
    import pandas as pd
    rp = importlib.import_module("recompute_h3_power")
    ra = importlib.import_module("run_analysis")
    monkeypatch.setattr(ra, "DATA", tmp_path)
    monkeypatch.setattr(rp, "DATA", tmp_path)
    monkeypatch.setattr(rp, "OUT", tmp_path / "results" / "h3_power_recompute.json")
    games = pd.DataFrame({"game_id": ["g1"], "season": ["2025-26"], "game_date_local": ["2025-11-02"],
                          "tipoff_utc": ["2025-11-03T00:00:00Z"], "espn_event_id": ["1"]})
    games.to_csv(tmp_path / "games.csv", index=False)
    (tmp_path / "reference").mkdir()
    games.to_csv(tmp_path / "reference" / "games.csv", index=False)
    import pytest
    with pytest.raises(SystemExit) as e:
        rp.main()
    assert "official events" in str(e.value)
    assert not rp.OUT.exists()
