"""2023-24 game markets live inside one 'nba-dailies-<date>' event; tokens must follow labels, not position."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "collectors" / "market"))
from polymarket_collect import dailies_match  # noqa: E402


def mk(q, outcomes, tokens, cid):
    return {"question": q, "outcomes": json.dumps(outcomes), "clobTokenIds": json.dumps(tokens), "conditionId": cid}


MARKETS = [mk("Knicks vs. Celtics", ["Knicks", "Celtics"], ["t_nyk", "t_bos"], "c1"),
           mk("Trail Blazers vs. 76ers", ["Trail Blazers", "76ers"], ["t_por", "t_phi"], "c2")]


def test_tokens_follow_labels_not_position():
    m = dailies_match(MARKETS, home="nyk", away="bos")   # listed away-first in the market, reversed here
    assert m["condition_id"] == "c1" and m["token_home"] == "t_nyk" and m["token_away"] == "t_bos"
    m = dailies_match(MARKETS, home="bos", away="nyk")
    assert m["token_home"] == "t_bos" and m["token_away"] == "t_nyk"


def test_multiword_and_numeric_nicknames():
    m = dailies_match(MARKETS, home="phi", away="por")
    assert m["condition_id"] == "c2" and m["token_home"] == "t_phi"


def test_no_match_for_other_teams_or_malformed():
    assert dailies_match(MARKETS, home="lal", away="bos") is None
    assert dailies_match([{"outcomes": "not json"}], home="nyk", away="bos") is None


def test_markets_file_merges_across_runs(tmp_path):
    import pandas as pd
    from polymarket_collect import write_markets
    f = tmp_path / "m.csv"
    write_markets(pd.DataFrame({"game_id": ["a-2026", "b-2026"], "condition_id": ["x", "y"]}), f)
    write_markets(pd.DataFrame({"game_id": ["c-2024", "b-2026"], "condition_id": ["z", "y2"]}), f)
    out = pd.read_csv(f, dtype=str).set_index("game_id").condition_id.to_dict()
    assert out == {"a-2026": "x", "b-2026": "y2", "c-2024": "z"}


def test_malformed_market_is_an_exclusion_not_a_crash(monkeypatch):
    import polymarket_collect as pc
    from types import SimpleNamespace
    monkeypatch.setattr(pc, "cached", lambda name, fn, final=True: [{"markets": [{"question": "Heat vs. Bulls"}]}])
    m = pc.market_for(SimpleNamespace(game_id="nba-mia-chi-2026-01-08", game_date_local="2026-01-08", home="chi", away="mia"))
    assert m["exclusion"].startswith("malformed market")
