"""Per-event price moves and inference for the pre-registered tests (product/spec/PREREGISTRATION_DRAFT.md).

Pure functions over contract tables; no I/O, so the same code runs on synthetic tests, the development
season and (once, after the freeze) the confirmatory seasons.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SCALE = {"out": 0, "doubtful": 1, "questionable": 2, "probable": 3, "available": 4, "not_listed": 4}
STALE = pd.Timedelta(minutes=30)


def direction(before: str, after: str) -> int:
    d = SCALE[after] - SCALE[before]
    return int(np.sign(d))


def price_at(px: pd.DataFrame, t: pd.Timestamp) -> float:
    """Last price at or before t; NaN if none within STALE. px: ts (datetime64, sorted), p_team."""
    i = px.ts.searchsorted(t, side="right") - 1
    if i < 0 or t - px.ts.iloc[i] > STALE:
        return np.nan
    return float(px.p_team.iloc[i])


def team_prices(prices: pd.DataFrame, game_id: str, team: str) -> pd.DataFrame:
    """Polymarket prices for one game as P(team wins), sorted by time."""
    g = prices[(prices.game_id == game_id) & (prices.venue == "polymarket")].copy()
    g["ts"] = pd.to_datetime(g.ts_utc, utc=True)
    g["p"] = g.price.astype(float)
    g["p_team"] = np.where(g.outcome_team == team, g.p, 1 - g.p)
    return g.sort_values("ts")[["ts", "p_team"]].reset_index(drop=True)


def first_social(social: pd.DataFrame, player_id: str, s: int, lo: pd.Timestamp, hi: pd.Timestamp):
    """Earliest observable time of a relevant post claiming a change in direction s for player in (lo, hi]."""
    if social is None or social.empty:
        return pd.NaT
    c = social[(social.claim_player_id == player_id) & social.relevance_pass.astype(str).str.lower().eq("true")]
    if c.empty:
        return pd.NaT
    t = pd.to_datetime(c.observable_utc, utc=True)
    # direction of the claim relative to the official change: a claim pointing the same way as s
    claim_dir = c.availability_claim.map(lambda x: SCALE.get(x))
    ok = claim_dir.notna() & (t > lo) & (t <= hi)
    ok &= np.where(s < 0, claim_dir.fillna(9) <= 2, claim_dir.fillna(-1) >= 3)
    return t[ok].min() if ok.any() else pd.NaT


def moves(events: pd.DataFrame, prices: pd.DataFrame, social: pd.DataFrame | None, prev_report: pd.Series,
          off_shift: pd.Timedelta = pd.Timedelta(0)) -> pd.DataFrame:
    """events: eligible change events (already filtered per spec section 3). prev_report: event_id -> T_prev."""
    out = []
    for e in events.itertuples():
        s = direction(e.status_before, e.status_after)
        if s == 0:
            continue
        px = team_prices(prices, e.game_id, e.team)
        t_off = pd.Timestamp(e.report_ts_utc) + off_shift
        t_prev = pd.Timestamp(prev_report.get(e.event_id)) if e.event_id in prev_report else pd.NaT
        p_prev = price_at(px, t_prev) if pd.notna(t_prev) else np.nan
        p_off = price_at(px, t_off - pd.Timedelta(minutes=5))
        p_post = price_at(px, t_off + pd.Timedelta(minutes=30))
        t_soc = first_social(social, e.player_id, s, t_prev if pd.notna(t_prev) else t_off - pd.Timedelta(hours=24),
                             t_off + pd.Timedelta(minutes=30))
        social_first = pd.notna(t_soc) and t_soc <= t_off - pd.Timedelta(minutes=10)
        p_soc = price_at(px, t_soc - pd.Timedelta(minutes=5)) if social_first else np.nan
        out.append({"event_id": e.event_id, "game_id": e.game_id, "date": e.game_id[-10:], "s": s,
                    "pre": s * (p_off - p_prev), "post": s * (p_post - p_off),
                    "social_to_official": s * (p_off - p_soc), "social_first": bool(social_first),
                    "lead_min": (t_off - t_soc).total_seconds() / 60 if pd.notna(t_soc) else np.nan})
    return pd.DataFrame(out)


def cluster_bootstrap(df: pd.DataFrame, stat, cluster: str = "date", draws: int = 10_000, seed: int = 473):
    """Resample whole clusters with replacement; returns (estimate, draws array)."""
    rng = np.random.default_rng(seed)
    groups = {k: g for k, g in df.groupby(cluster)}
    keys = np.array(list(groups))
    est = stat(df)
    boots = np.empty(draws)
    for b in range(draws):
        pick = rng.choice(keys, size=len(keys), replace=True)
        boots[b] = stat(pd.concat([groups[k] for k in pick], ignore_index=True))
    return est, boots


def one_sided_p(est: float, boots: np.ndarray, greater: bool = True) -> float:
    """Bootstrap p for H0: effect <= 0 (greater) using the shifted-null approach, floored at 1/(B+1)."""
    centred = boots - boots.mean()
    tail = np.mean(centred >= est) if greater else np.mean(centred <= est)
    return max(tail, 1 / (len(boots) + 1))


def holm(pvals: dict[str, float]) -> dict[str, float]:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


def design_effect(df: pd.DataFrame, col: str, cluster: str = "date") -> tuple[float, float]:
    """(ICC, n_eff) using the one-way ANOVA ICC estimator and mean cluster size."""
    d = df.dropna(subset=[col])
    sizes = d.groupby(cluster).size()
    k, n = len(sizes), len(d)
    if k < 2 or n <= k:
        return np.nan, float(n)
    m0 = (n - (sizes ** 2).sum() / n) / (k - 1)
    grand = d[col].mean()
    msb = (sizes * (d.groupby(cluster)[col].mean() - grand) ** 2).sum() / (k - 1)
    msw = ((d[col] - d.groupby(cluster)[col].transform("mean")) ** 2).sum() / (n - k)
    icc = max(0.0, (msb - msw) / (msb + (m0 - 1) * msw)) if (msb + (m0 - 1) * msw) > 0 else 0.0
    return icc, n / (1 + (sizes.mean() - 1) * icc)


def mde(sd: float, n_eff: float, alpha: float = 0.05, power: float = 0.8, one_sided: bool = True) -> float:
    from scipy.stats import norm
    za = norm.ppf(1 - alpha) if one_sided else norm.ppf(1 - alpha / 2)
    return (za + norm.ppf(power)) * sd / np.sqrt(n_eff)
