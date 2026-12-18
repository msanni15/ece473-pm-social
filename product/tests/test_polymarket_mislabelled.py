"""Game-winner markets that Polymarket tagged 'totals' (2024-25 Thunder games) are recognised only by a narrow rule."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "collectors" / "market"))
import polymarket_collect as pc  # noqa: E402

WIN = {"question": "Thunder vs. Raptors", "outcomes": '["Thunder", "Raptors"]', "clobTokenIds": '["t_okc", "t_tor"]',
       "conditionId": "0xabc", "sportsMarketType": "totals", "volume": "1"}


def test_accepts_plain_winner_market_and_maps_tokens_by_label():
    m = pc.mislabelled_moneyline([WIN], home="tor", away="okc")
    assert m["condition_id"] == "0xabc" and m["token_home"] == "t_tor" and m["token_away"] == "t_okc"
    assert m["listing"] == "game_mislabelled_type"


def test_rejects_spreads_totals_and_ambiguity():
    spread = dict(WIN, question="Spread: Thunder (-7.5)")
    total = dict(WIN, question="Thunder vs. Raptors: O/U 221.5", outcomes='["Over", "Under"]')
    assert pc.mislabelled_moneyline([spread], "tor", "okc") is None
    assert pc.mislabelled_moneyline([total], "tor", "okc") is None
    assert pc.mislabelled_moneyline([WIN, dict(WIN, conditionId="0xdef")], "tor", "okc") is None
    assert pc.mislabelled_moneyline([WIN], "tor", "den") is None
