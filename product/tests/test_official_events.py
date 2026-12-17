"""Offline tests for the official-report diff (synthetic parsed reports; no network, no PDFs)."""
import sys
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parents[1]
for sub in ("", "ledger", "collectors/official", "collectors/reference"):
    sys.path.insert(0, str(P / sub))
sys.path.insert(0, str(P.parent / "src"))
import contract  # noqa: E402
from official_events import build  # noqa: E402
from injury_pdf import tidy_name, tidy_team  # noqa: E402

GAMES = pd.DataFrame([{"game_id": "nba-uta-det-2025-01-10", "tipoff_utc": "2025-01-11T00:00:00Z"}])
PLAYERS = pd.DataFrame([
    {"player_id": "espn:1", "name": "Killian Hayes", "name_normalized": "killian hayes", "team": "det",
     "valid_from": "2024-10-01", "valid_to": None},
    {"player_id": "espn:2", "name": "Otto Porter Jr.", "name_normalized": "otto porter jr", "team": "det",
     "valid_from": "2024-10-01", "valid_to": None},
    {"player_id": "espn:4", "name": "Yang Hansen", "name_normalized": "yang hansen", "team": "det",
     "valid_from": "2024-10-01", "valid_to": None},
    {"player_id": "espn:3", "name": "Jaden McDaniels", "name_normalized": "jaden mcdaniels", "team": "det",
     "valid_from": "2024-10-01", "valid_to": None},
])


def rep(file, ts, rows, team="Detroit Pistons"):
    return [{"game_date": "01/10/2025", "game_time": "07:00 (ET)", "matchup": "UTA@DET", "team": team,
             "player": p, "status": s, "reason": "x", "not_submitted": p is None, "report_ts_utc": ts, "file": file}
            for p, s in rows]


def run(reports):
    return build(pd.DataFrame(reports), GAMES, PLAYERS)


def test_initial_change_and_drop():
    r = (rep("a", "2025-01-10T18:30:00Z", [("Hayes, Killian", "questionable"), ("Porter Jr., Otto", "out")])
         + rep("b", "2025-01-10T19:30:00Z", [("Hayes, Killian", "out"), ("Porter Jr., Otto", "out")])
         + rep("c", "2025-01-10T20:30:00Z", [("Hayes, Killian", "out")]))
    ev, _ = run(r)
    ini = ev[ev.is_initial_listing]
    assert set(ini.player_id) == {"espn:1", "espn:2"} and (ini.status_before == "not_listed").all()
    ch = ev[~ev.is_initial_listing].sort_values("report_ts_utc")
    assert list(zip(ch.player_id, ch.status_before, ch.status_after)) == [
        ("espn:1", "questionable", "out"), ("espn:2", "out", "not_listed")]
    assert not contract.validate(ev.astype(object).where(ev.notna(), None), "official_events")


def test_not_submitted_reports_carry_no_information():
    r = (rep("a", "2025-01-10T17:30:00Z", [(None, None)])                       # team not yet submitted
         + rep("b", "2025-01-10T18:30:00Z", [("Hayes, Killian", "questionable")])
         + rep("c", "2025-01-10T19:30:00Z", [(None, None)])                     # does not mean "dropped"
         + rep("d", "2025-01-10T20:30:00Z", [("Hayes, Killian", "questionable")]))
    ev, _ = run(r)
    assert len(ev) == 1 and ev.is_initial_listing.iloc[0] and ev.report_ts_utc.iloc[0] == "2025-01-10T18:30:00Z"


def test_reports_after_tipoff_are_ignored():
    r = (rep("a", "2025-01-10T18:30:00Z", [("Hayes, Killian", "questionable")])
         + rep("b", "2025-01-11T00:30:00Z", [("Hayes, Killian", "out")]))
    ev, _ = run(r)
    assert (ev.status_after != "out").all()


def test_unmatched_name_kept_without_id():
    ev, stats = run(rep("a", "2025-01-10T18:30:00Z", [("Nobody, Some", "out")]))
    assert ev.player_id.isna().all() and stats["player_rows_unmatched"] == 1


def test_name_and_team_tidying_for_spaceless_pdfs():
    assert tidy_name("PaytonII,Gary") == "Gary Payton II"
    assert tidy_name("Porter Jr., Otto") == "Otto Porter Jr"
    assert tidy_team("GoldenStateWarriors") == "Golden State Warriors"
    assert tidy_team("Philadelphia76ers") == "Philadelphia 76ers"


def test_camel_case_surnames_match_without_spaces():
    ev, stats = run(rep("a", "2025-01-10T18:30:00Z", [("McDaniels,Jaden", "out"), ("PorterJr.,Otto", "out")]))
    assert set(ev.player_id) == {"espn:3", "espn:2"} and stats["player_rows_unmatched"] == 0


def test_surname_first_names_match():
    ev, stats = run(rep("a", "2025-01-10T18:30:00Z", [("Yang, Hansen", "out")]))
    assert list(ev.player_id) == ["espn:4"] and stats["player_rows_unmatched"] == 0
