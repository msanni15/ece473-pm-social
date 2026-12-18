import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "collectors" / "context"))
from espn_context import american_to_prob, lines_row, no_vig_home, schedule_context  # noqa: E402


def test_american_odds():
    assert american_to_prob(-200) == pytest.approx(2 / 3)
    assert american_to_prob("+150") == pytest.approx(0.4)
    assert american_to_prob(None) is None and american_to_prob("EVEN") is None


def test_no_vig_sums_to_one():
    h = no_vig_home(-110, -110)
    assert h == pytest.approx(0.5)
    assert no_vig_home(-265, 221) == pytest.approx(american_to_prob(-265) / (american_to_prob(-265) + american_to_prob(221)))


def test_lines_prefer_explicit_close_and_keep_open():
    pc = [{"provider": {"name": "DraftKings"}, "homeTeamOdds": {"moneyLine": -125}, "awayTeamOdds": {"moneyLine": 106},
           "moneyline": {"home": {"close": {"odds": "-130"}, "open": {"odds": "-120"}},
                         "away": {"close": {"odds": "+110"}, "open": {"odds": "+100"}}}, "spread": -1.5, "overUnder": 226.5}]
    r = lines_row("g", pc)
    assert r["ml_home_close"] == "-130" and r["ml_home_open"] == "-120"
    assert r["p_home_open_novig"] is not None
    assert lines_row("g", []) is None


def test_schedule_context_back_to_back():
    g = pd.DataFrame({"game_id": ["a", "b", "c"], "season": ["s"] * 3, "phase": ["regular"] * 3,
                      "game_date_local": ["2024-01-01", "2024-01-02", "2024-01-05"],
                      "home": ["bos", "bos", "nyk"], "away": ["nyk", "mia", "bos"]})
    c = schedule_context(g).set_index(["game_id", "team"])
    assert bool(c.loc[("b", "bos"), "back_to_back"]) and c.loc[("c", "bos"), "rest_days"] == 2
    assert pd.isna(c.loc[("a", "bos"), "rest_days"])
    assert c.loc[("c", "bos"), "games_last_7d"] == 2
