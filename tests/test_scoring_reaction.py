"""Synthetic checks for event matching and whole-game bootstrap estimators."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pmsocial import scoring_reaction as sr  # noqa: E402

TIP = pd.Timestamp("2026-10-21 23:00:00Z")


def times(seconds):
    return TIP + pd.to_timedelta(seconds, unit="s")


def test_match_game_uses_past_trades_and_preserves_distinct_tied_plays():
    events = pd.DataFrame({
        "slug": "game", "play_id": ["home", "away", "early", "late", "no_price", "no_time"],
        "ts": times([200, 200, 59, 281, 65, np.nan]),
        "scoring_play": True, "scoring_side": ["home", "away", "home", "home", "home", "home"],
        "points": 2,
    })
    trades = pd.DataFrame({
        "slug": "game", "ts": times([-10, 10, 140, 199, 200, 201, 401]),
        "price_home": [.12, .4, .50, .51, .53, .55, .99],
    })

    audit, paths = sr.match_game(events, trades, TIP, times(400))
    audit = audit.set_index("play_id")
    assert audit.status.to_dict() == {
        "early": "window_before_tip", "no_price": "no_in_game_baseline_trade",
        "home": "eligible", "away": "eligible", "late": "window_after_final",
        "no_time": "missing_wallclock",
    }
    assert list(paths.columns) == list(range(-60, 121))
    assert paths.loc["home", [-60, -1, 0, 1, 120]].tolist() == pytest.approx([0, 1, 3, 5, 5])
    np.testing.assert_array_equal(paths.loc["away"], -paths.loc["home"])
    assert audit.loc["home", "baseline_trade_age_s"] == 0
    assert audit.loc["home", "max_trade_age_s"] == 119
    assert audit.loc["home", "nearest_score_gap_s"] == 0
    with pytest.raises(ValueError, match="duplicate play ID"):
        sr.match_game(pd.concat([events, events.iloc[:1]]), trades, TIP, times(400))
    with pytest.raises(ValueError, match="Mixed games"):
        sr.match_game(events, trades.assign(slug="other"), TIP, times(400))


def test_match_game_uses_closed_window_overlap_even_for_excluded_events():
    events = pd.DataFrame({
        "slug": "game", "play_id": ["first", "touching", "isolated"],
        "ts": times([30, 210, 391]), "scoring_play": True, "scoring_side": "home", "points": 2,
    })
    trades = pd.DataFrame({"slug": ["game"], "ts": times([0]), "price_home": [.5]})
    audit, paths = sr.match_game(events, trades, TIP, times(600))
    assert audit.nearest_score_gap_s.tolist() == [180, 180, 181]
    assert list(paths.index) == ["touching", "isolated"]

    audit, paths = sr.match_game(events, trades.iloc[:0], TIP, times(600))
    assert paths.empty
    assert audit.status.tolist().count("no_in_game_baseline_trade") == 2


def test_cluster_curve_matches_direct_resampling_of_whole_games():
    index = pd.MultiIndex.from_tuples([("A", 1), ("B", 1), ("B", 2), ("B", 3)],
                                      names=["slug", "play_id"])
    paths = pd.DataFrame({0: [0, 0, 0, 0], 1: [1, 4, 4, 4], 2: [2, 8, 8, 8]}, index=index)
    result = sr.cluster_curve(paths)
    pd.testing.assert_frame_equal(result, sr.cluster_curve(paths))

    picks = np.random.default_rng(sr.SEED).multinomial(2, [.5, .5], size=sr.DRAWS)
    game_a = paths.loc["A"].to_numpy()
    game_b = paths.loc["B"].to_numpy()
    for weighting in ("event", "equal_game"):
        if weighting == "equal_game":
            game_a, game_b = game_a.mean(axis=0, keepdims=True), game_b.mean(axis=0, keepdims=True)
        draws = np.stack([np.concatenate([game_a] * a + [game_b] * b).mean(axis=0) for a, b in picks])
        actual = result.loc[result.weighting.eq(weighting)]
        np.testing.assert_allclose(actual.estimate_pp, np.concatenate([game_a, game_b]).mean(axis=0))
        np.testing.assert_allclose(actual[["lo95_pp", "hi95_pp"]].to_numpy().T,
                                   np.percentile(draws, [2.5, 97.5], axis=0))
        assert actual.games.eq(2).all() and actual.plays.eq(4).all()

    with pytest.raises(ValueError, match="finite complete"):
        sr.cluster_curve(paths.assign(missing=np.nan))


def test_speed_uses_first_crossing_and_requires_positive_thirty_second_gain():
    path = pd.Series({s: 1.0 for s in range(31)})
    path.loc[[3, 10, 30]] = [3.0, 2.0, 5.0]
    assert sr.speed_metrics(path) == {
        "gain_0_to_10_pp": 1.0, "gain_0_to_30_pp": 4.0, "first_half_gain_s": 3,
    }
    path.loc[30] = .5
    assert np.isnan(sr.speed_metrics(path)["first_half_gain_s"])
