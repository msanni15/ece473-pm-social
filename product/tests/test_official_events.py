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


# ---- regression (Dec 17, 2026): 10 report names unmatched once 2024-25 was added
def _rep(rows):
    return pd.DataFrame(rows, columns=["player", "team_key", "date_key"])


def _pl(rows):
    d = pd.DataFrame(rows, columns=["player_id", "name", "team", "valid_from", "valid_to"])
    from espn_reference import normalize
    d["name_normalized"] = d.name.map(normalize)
    return d


def test_matcher_suffix_nickname_and_comma_suffix():
    from official_events import match_players
    pl = _pl([("espn:1", "Jimmy Butler III", "mia", "2019-10-01", None),
              ("espn:2", "Bub Carrington", "was", "2024-10-01", None),
              ("espn:3", "Alex Sarr", "was", "2024-10-01", None),
              ("espn:4", "Ernest Udeh Jr.", "cle", "2026-10-01", None),
              ("espn:5", "Brandon Boston Jr.", "nop", "2025-02-01", None),
              ("espn:6", "Jordan Poole", "was", "2024-10-01", None),
              ("espn:7", "Keegan Poole", "was", "2024-10-01", None)])
    rep = _rep([("Butler, Jimmy", "mia", "2024-11-10"),
                ("Carrington, Carlton", "was", "2024-10-26"),
                ("Sarr, Alexandre", "was", "2024-11-24"),
                ("Udeh, Jr., Ernest", "cle", "2026-10-31"),
                ("Boston, Brandon", "nop", "2025-02-10"),
                ("Poole, J.", "was", "2024-11-01"),        # two Pooles on the team: ambiguous -> None
                ("Carrington, Carlton", "bos", "2024-10-26")])  # wrong team: no surname fallback
    got = [None if pd.isna(x) else x for x in match_players(rep, pl)]
    assert got == ["espn:1", "espn:2", "espn:3", "espn:4", "espn:5", None, None]
