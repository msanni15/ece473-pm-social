"""Descriptive scoring event study with game-cluster uncertainty."""

import numpy as np
import pandas as pd

from .ingame import asof_trade_indices

SECONDS = np.arange(-60, 121)
DRAWS = 10_000
SEED = 473


def _times(series):
    return series.dt.tz_convert(None).to_numpy(dtype="datetime64[ns]")


def match_game(events, trades, tip, final):
    """Return an eligibility audit and complete price paths for one verified game."""
    if pd.isna(tip) or pd.isna(final) or final <= tip:
        raise ValueError("Invalid game boundaries")
    if events.slug.nunique() != 1 or not trades.slug.eq(events.slug.iloc[0]).all():
        raise ValueError("Mixed games in event matching")
    if events.play_id.isna().any() or events.play_id.duplicated().any():
        raise ValueError("Missing or duplicate play ID")

    events = events.loc[events.scoring_play, ["slug", "play_id", "ts", "points", "scoring_side"]]
    events = events.sort_values("ts", kind="stable").reset_index(drop=True)
    observed_times = _times(events.ts.dropna())
    gaps = np.diff(observed_times) / np.timedelta64(1, "s")
    # Check against all timestamped scoring plays, including excluded plays and ties.
    nearest = np.minimum(np.r_[np.inf, gaps], np.r_[gaps, np.inf])
    events["nearest_score_gap_s"] = np.nan
    if len(observed_times):
        events.loc[events.ts.notna(), "nearest_score_gap_s"] = nearest

    missing = events.ts.isna()
    invalid = ~events.scoring_side.isin(["home", "away"]) | ~events.points.isin([1, 2, 3])
    pre_tip = events.ts + pd.Timedelta(seconds=int(SECONDS[0])) < tip
    post_final = events.ts + pd.Timedelta(seconds=int(SECONDS[-1])) > final
    events["status"] = np.select(
        [missing, invalid, pre_tip, post_final],
        ["missing_wallclock", "invalid_scoring_metadata", "window_before_tip", "window_after_final"],
        default="eligible",
    )
    candidates = events.loc[events.status.eq("eligible")]
    trades = trades.loc[trades.ts.between(tip, final)].sort_values("ts", kind="stable")
    stamp = _times(trades.ts)
    cutoffs = _times(candidates.ts)[:, None] + SECONDS * np.timedelta64(1, "s")
    indices = asof_trade_indices(stamp, cutoffs)
    has_baseline = indices[:, 0] >= 0
    events.loc[candidates.index[~has_baseline], "status"] = "no_in_game_baseline_trade"

    indices = indices[has_baseline]
    matched = stamp[indices]
    cutoffs = cutoffs[has_baseline]
    if (matched > cutoffs).any():
        raise ValueError("Trade matched after its cutoff")
    ages = (cutoffs - matched) / np.timedelta64(1, "s")
    eligible = candidates.loc[has_baseline]
    events["baseline_trade_age_s"] = np.nan
    events["max_trade_age_s"] = np.nan
    events.loc[eligible.index, "baseline_trade_age_s"] = ages[:, 0]
    events.loc[eligible.index, "max_trade_age_s"] = ages.max(axis=1)
    prices = trades.price_home.to_numpy()[indices]
    sign = np.where(eligible.scoring_side.eq("home"), 1, -1)
    paths = (prices - prices[:, :1]) * sign[:, None] * 100
    return events, pd.DataFrame(paths, index=pd.Index(eligible.play_id, name="play_id"), columns=SECONDS)


def cluster_curve(paths, *, draws=DRAWS, seed=SEED):
    """Bootstrap rows of game totals and counts with a common draw across offsets."""
    if paths.empty or not np.isfinite(paths.to_numpy()).all() or draws < 1:
        raise ValueError("Expected finite complete reaction paths and positive draw count")
    games = paths.groupby(level="slug", sort=True)
    totals = games.sum().to_numpy()
    counts = games.size().to_numpy()
    game_means = totals / counts[:, None]
    # Multinomial multiplicities are equivalent to drawing G game IDs with replacement.
    n_games = len(counts)
    multiplicities = np.random.default_rng(seed).multinomial(
        n_games, np.full(n_games, 1 / n_games), size=draws
    )
    blocks = []
    for name, estimate, replicates in (
        ("event", totals.sum(axis=0) / counts.sum(),
         (multiplicities @ totals) / (multiplicities @ counts)[:, None]),
        ("equal_game", game_means.mean(axis=0), (multiplicities @ game_means) / n_games),
    ):
        low, high = np.percentile(replicates, [2.5, 97.5], axis=0)
        blocks.append(pd.DataFrame({
            "weighting": name, "second": paths.columns, "estimate_pp": estimate,
            "lo95_pp": low, "hi95_pp": high, "plays": len(paths), "games": n_games,
        }))
    return pd.concat(blocks, ignore_index=True)


def speed_metrics(path):
    """Describe a mean path over 0–30 seconds, allowing nonmonotone paths."""
    incremental = path.loc[0:30] - path.loc[0]
    gain = incremental.loc[30]
    return {
        "gain_0_to_10_pp": incremental.loc[10],
        "gain_0_to_30_pp": gain,
        "first_half_gain_s": incremental.index[incremental >= gain / 2][0] if gain > 0 else np.nan,
    }
