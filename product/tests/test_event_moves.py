"""Synthetic checks for the pre-registered move definitions and inference helpers."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stats"))
from event_moves import cluster_bootstrap, design_effect, direction, holm, moves, one_sided_p, price_at  # noqa: E402

PRICES = pd.DataFrame({
    "venue": "polymarket", "game_id": "nba-uta-det-2025-01-10", "outcome_team": "det",
    "ts_utc": ["2025-01-10T17:00:00Z", "2025-01-10T18:00:00Z", "2025-01-10T18:25:00Z", "2025-01-10T18:50:00Z"],
    "price": ["0.60", "0.58", "0.55", "0.50"]})
EVENT = pd.DataFrame([{"event_id": "e1", "game_id": "nba-uta-det-2025-01-10", "team": "det", "player_id": "espn:1",
                       "status_before": "questionable", "status_after": "out",
                       "report_ts_utc": "2025-01-10T18:30:00Z"}])
PREV = pd.Series({"e1": "2025-01-10T17:30:00Z"})
SOCIAL = pd.DataFrame([{"claim_player_id": "espn:1", "relevance_pass": "true", "availability_claim": "out",
                        "observable_utc": "2025-01-10T18:05:00Z"}])


def test_direction_scale():
    assert direction("questionable", "out") == -1 and direction("out", "not_listed") == 1
    assert direction("available", "not_listed") == 0


def test_moves_are_signed_and_social_first_detected():
    m = moves(EVENT, PRICES, SOCIAL, PREV).iloc[0]
    # p(17:30)=0.60, p(18:25)=0.55, p(19:00)=0.50 ; s=-1 -> pre=+0.05, post=+0.05
    assert np.isclose(m.pre, 0.05) and np.isclose(m.post, 0.05)
    # social post at 18:05, official at 18:30 -> social first by 25 minutes
    assert m.social_first and np.isclose(m.lead_min, 25)


def test_stale_price_is_missing():
    px = pd.DataFrame({"ts": pd.to_datetime(["2025-01-10T17:00:00Z"]), "p_team": [0.6]})
    assert np.isnan(price_at(px, pd.Timestamp("2025-01-10T17:31:00Z")))


def test_wrong_direction_claim_is_not_social_first():
    s = SOCIAL.assign(availability_claim="available")
    assert not moves(EVENT, PRICES, s, PREV).iloc[0].social_first


def test_bootstrap_detects_effect_and_null():
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"date": np.repeat(np.arange(60), 5), "x": rng.normal(0.01, 0.02, 300)})
    est, b = cluster_bootstrap(df, lambda d: d.x.mean(), draws=2000)
    assert one_sided_p(est, b) < 0.01
    df0 = df.assign(x=rng.normal(0, 0.02, 300))
    est0, b0 = cluster_bootstrap(df0, lambda d: d.x.mean(), draws=2000)
    assert one_sided_p(est0, b0) > 0.01


def test_holm_and_design_effect():
    adj = holm({"H1": 0.01, "H2": 0.04, "H3": 0.03})
    assert np.isclose(adj["H1"], 0.03) and np.isclose(adj["H3"], 0.06) and np.isclose(adj["H2"], 0.06)
    rng = np.random.default_rng(2)
    shared = np.repeat(rng.normal(0, 1, 50), 4)
    df = pd.DataFrame({"date": np.repeat(np.arange(50), 4), "x": shared + rng.normal(0, 0.3, 200)})
    icc, neff = design_effect(df, "x")
    assert icc > 0.8 and neff < 70


def test_pre_window_capped_at_two_hours():
    prev = pd.Series({"e1": "2025-01-10T08:00:00Z"})          # previous report 10.5 h earlier
    px = PRICES.copy()
    px.loc[len(px)] = ["polymarket", "nba-uta-det-2025-01-10", "det", "2025-01-10T08:00:00Z", "0.90"]
    m = moves(EVENT, px, None, prev).iloc[0]
    # T_start = 16:30 -> no trade within 30 min before 16:30 -> pre is missing, not the 0.90 -> 0.55 drift
    assert np.isnan(m.pre)


def test_lp_loss_sign():
    from event_moves import lp_loss
    tr = pd.DataFrame({"game_id": "g", "outcome_team": ["det", "det"], "side": ["SELL", "BUY"],
                       "price": ["0.58", "0.57"], "size": ["100", "10"], "ts_utc": ["2025-01-10T18:00:00Z"] * 2})
    # news: det player out (s=-1), price ends at 0.50. A taker who sold det at 0.58 gained 100*0.08 = 8;
    # a taker who bought det at 0.57 lost 10*0.07 = 0.7. Makers' net loss = 8 - 0.7 = 7.3
    v = lp_loss(tr, "g", "det", -1, pd.Timestamp("2025-01-10T17:00Z"), pd.Timestamp("2025-01-10T18:30Z"), 0.50)
    assert np.isclose(v, 7.3)


def test_stratified_difference_removes_confounding():
    from event_moves import stratified_diff
    # stars move 4 pts, others 1 pt; social-first only among stars; within strata no difference
    df = pd.DataFrame({"stratum": ["star"] * 4 + ["role"] * 4,
                       "social_first": [True, True, False, False, False, False, False, False],
                       "post": [0.04, 0.04, 0.04, 0.04, 0.01, 0.01, 0.01, 0.01]})
    assert np.isclose(stratified_diff(df), 0.0)
    raw = df[df.social_first].post.mean() - df[~df.social_first].post.mean()
    assert raw > 0.01   # the unadjusted comparison would wrongly show a difference


def test_minute_bars_have_no_look_ahead():
    """A 'last trade of the minute' row stamped 20:00 was only known at 20:01; price_at(20:00:30) must not see it."""
    import pandas as pd
    from event_moves import price_at, team_prices
    px = pd.DataFrame([
        {"venue": "polymarket", "game_id": "g", "outcome_team": "bos", "ts_utc": "2025-01-10T19:59:00Z", "price": "0.50", "source": "trade"},
        {"venue": "polymarket", "game_id": "g", "outcome_team": "bos", "ts_utc": "2025-01-10T20:00:00Z", "price": "0.60", "source": "trade"},
        {"venue": "polymarket", "game_id": "g", "outcome_team": "bos", "ts_utc": "2025-01-10T20:02:00Z", "price": "0.70", "source": "trade_minute_end"}])
    t = team_prices(px, "g", "bos")
    assert price_at(t, pd.Timestamp("2025-01-10T20:00:30Z")) == 0.50
    assert price_at(t, pd.Timestamp("2025-01-10T20:01:00Z")) == 0.60
    assert price_at(t, pd.Timestamp("2025-01-10T20:02:00Z")) == 0.70     # already stamped at the minute's end


def test_holm_keeps_the_registered_family_size():
    from event_moves import holm
    assert holm({"H1": 0.01, "H2": 0.02}, family=3)["H1"] == 0.03     # H3 not estimable still counts
    assert holm({"H1": 0.01, "H2": 0.02})["H1"] == 0.02
