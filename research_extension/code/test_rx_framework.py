"""Synthetic tests for the Phase 1 framework.  Run: ../.venv/bin/python -m pytest -q test_rx_framework.py"""
import numpy as np
import pandas as pd

import rx_framework as fw
import rx_data as dd
from rx_relevance import passes_context


def _pred(n_games=10, n=50, seed=0):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({"slug": np.repeat([f"g{i}" for i in range(n_games)], n), "minute": np.tile(np.arange(n), n_games)})
    d["y"] = rng.normal(size=len(d))
    d["A"] = d.y * .5 + rng.normal(scale=.5, size=len(d))
    d["B"] = 0.0
    return d


def test_compare_identical_models_is_zero():
    d = _pred()
    d["C"] = d.B
    r = fw.compare(d, "C", "B")
    assert abs(r["rmse_change_pct"]) < 1e-12 and r["rmse_ci_low"] == 0 and r["p_signflip_rmse"] == 1.0


def test_better_model_detected_and_bootstrap_deterministic():
    d = _pred()
    r1, r2 = fw.compare(d, "A", "B"), fw.compare(d, "A", "B")
    assert r1["rmse_change_pct"] < 0 and r1["rmse_ci_high"] < 0 and r1["p_signflip_rmse"] < .01
    assert r1["rmse_ci_low"] == r2["rmse_ci_low"]


def test_holm_and_bh():
    p = np.array([.01, .04, .03, .5])
    assert np.allclose(fw.holm(p), [.04, .09, .09, .5])
    bh = fw.benjamini_hochberg(p)
    assert np.all(bh >= p) and bh.max() <= 1


def test_placebo_shift_preserves_values_within_game():
    d = _pred(n_games=3, n=100)
    s = fw.placebo_shift(d, ["A"], np.random.default_rng(1))
    for g in d.slug.unique():
        a, b = d[d.slug == g].A.to_numpy(), s[s.slug == g].A.to_numpy()
        assert np.allclose(np.sort(a), np.sort(b)) and not np.allclose(a, b)
        assert np.allclose(d[d.slug == g].y, s[s.slug == g].y)


def test_matched_controls_same_cell():
    rng = np.random.default_rng(2)
    df = pd.DataFrame({"x": rng.uniform(0, 1, 400), "c": rng.integers(0, 2, 400)})
    treated = pd.Series(rng.uniform(size=400) < .2, index=df.index)
    t, c = fw.matched_controls(df, treated, {"x": [0, .5, 1], "c": None})
    assert len(t) == len(c) and len(set(c)) == len(c)
    assert (pd.cut(df.x[t], [0, .5, 1], include_lowest=True).astype(str).to_numpy()
            == pd.cut(df.x[c], [0, .5, 1], include_lowest=True).astype(str).to_numpy()).all()
    assert (df.c[t].to_numpy() == df.c[c].to_numpy()).all() and not treated[c].any()


def test_social_minutes_uses_observable_time():
    start = pd.Timestamp("2026-11-01 18:00", tz="UTC")
    grid = pd.date_range(start, periods=130, freq="min")
    market = pd.DataFrame({"slug": "g", "minute": grid, "game_start_utc": start + pd.Timedelta(minutes=120)})
    posts = pd.DataFrame({"slug": ["g"], "side": ["home"], "uri": ["u"], "kw_injury": [False],
                          "sort_at": [grid[125] + pd.Timedelta(seconds=50)],
                          "observable_at": [grid[126] + pd.Timedelta(seconds=5)]})
    cov = pd.DataFrame({"slug": "g", "minute": grid, "bsky_ok": True})
    s_obs = dd.social_minutes(posts, market, "observable_at", cov).set_index("minute")
    s_sort = dd.social_minutes(posts, market, "sort_at", cov).set_index("minute")
    assert s_obs.loc[grid[125], "posts_home"] == 0 and s_obs.loc[grid[126], "posts_home"] == 1
    assert s_sort.loc[grid[125], "posts_home"] == 1


def test_build_panel_targets_do_not_cross_final_play():
    grid = pd.date_range("2026-11-01 18:00", periods=20, freq="min", tz="UTC")
    m = pd.DataFrame({"slug": "g", "minute": grid, "p_home": np.linspace(.4, .6, 20), "in_game": [False] * 3 + [True] * 14 + [False] * 3,
                      "n_trades": 1, "volume_usd": 1., "flow_home": 0., "score_diff": 0, "sec_remaining": 100.,
                      "pts_home": 0, "pts_away": 0, "espn_wp_home": .5})
    p = fw.build_panel(m, None)
    last_in = p[p.in_game].index.max()
    assert np.isnan(p.loc[last_in, "y1"]) and not np.isnan(p.loc[last_in - 1, "y1"])
    assert np.isnan(p.loc[last_in - 4, "y5"]) and not np.isnan(p.loc[last_in - 5, "y5"])


def test_relevance_rule_examples():
    assert passes_context("Heat up 10 at halftime", "mia", "nyk")
    assert not passes_context("record heat this week across the region", "mia", "nyk")
    assert not passes_context("Kings win in OT, great goalie performance", "sac", "lal")
    assert passes_context("Kings vs Lakers tonight", "sac", "lal")
