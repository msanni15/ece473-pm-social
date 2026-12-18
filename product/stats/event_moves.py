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


def claim_beyond(claim: str | None, s: int, before: str | None) -> bool:
    """Spec §4 (claim rule): a post's claim is news of a change in direction s only if it goes beyond the status
    the player had *before* the change. questionable -> out: "doubtful" or "out" counts, "questionable" does not
    (that was already public). Without a known before-status, falls back to the side of the 2|3 split."""
    c = SCALE.get(claim)
    if c is None or s == 0:
        return False
    b = SCALE.get(before)
    if b is None:
        return c <= 2 if s < 0 else c >= 3
    return c < b if s < 0 else c > b


def price_at(px: pd.DataFrame, t: pd.Timestamp) -> float:
    """Last price at or before t; NaN if none within STALE. px: ts (datetime64, sorted), p_team."""
    i = px.ts.searchsorted(t, side="right") - 1
    if i < 0 or t - px.ts.iloc[i] > STALE:
        return np.nan
    return float(px.p_team.iloc[i])


def vwap_prices(trades: pd.DataFrame, game_id: str, team: str) -> pd.DataFrame:
    """Sensitivity: 10-minute trailing VWAP on the team's probability scale, one point per trade."""
    t = _trades_of(trades, game_id).copy()
    if t.empty:
        return pd.DataFrame(columns=["ts", "p_team"])
    t["ts"] = pd.to_datetime(t.ts_utc, utc=True)
    p = t.price.astype(float)
    t["p"] = np.where(t.outcome_team == team, p, 1 - p)
    t["w"] = t["size"].astype(float)
    t = t.sort_values("ts").set_index("ts")
    num = (t.p * t.w).rolling("10min").sum()
    den = t.w.rolling("10min").sum()
    return pd.DataFrame({"ts": t.index, "p_team": (num / den).to_numpy()}).reset_index(drop=True)


_PRICE_GROUPS: dict = {}
_TRADE_GROUPS: dict = {}
_SOCIAL_GROUPS: dict = {}


def _social_of(social: pd.DataFrame, player_id: str) -> pd.DataFrame:
    """One player's posts; the social table is grouped once per table instead of filtered per event."""
    key = id(social)
    hit = _SOCIAL_GROUPS.get(key)
    if hit is None or hit[0] is not social:
        _SOCIAL_GROUPS.clear()
        hit = _SOCIAL_GROUPS[key] = (social, dict(tuple(social.groupby("claim_player_id"))) if len(social) else {})
    g = hit[1].get(player_id)
    return g if g is not None else social.iloc[0:0]


def _trades_of(trades: pd.DataFrame, game_id: str) -> pd.DataFrame:
    """One game's trades; the table is grouped once per table instead of filtered per event."""
    key = id(trades)
    hit = _TRADE_GROUPS.get(key)
    if hit is None or hit[0] is not trades:
        _TRADE_GROUPS.clear()
        hit = _TRADE_GROUPS[key] = (trades, dict(tuple(trades.groupby("game_id"))) if len(trades) else {})
    g = hit[1].get(game_id)
    return g if g is not None else trades.iloc[0:0]
MINUTE = pd.Timedelta(minutes=1)


def _polymarket_by_game(prices: pd.DataFrame) -> dict:
    """Group the price table once per table (moves() is called for thousands of events)."""
    key = id(prices)
    hit = _PRICE_GROUPS.get(key)
    if hit is None or hit[0] is not prices:
        pm = prices[prices.venue == "polymarket"] if len(prices) else prices
        _PRICE_GROUPS.clear()
        hit = _PRICE_GROUPS[key] = (prices, dict(tuple(pm.groupby("game_id"))) if len(pm) else {})
    return hit[1]


def team_prices(prices: pd.DataFrame, game_id: str, team: str) -> pd.DataFrame:
    """Polymarket prices for one game as P(team wins), sorted by time.

    No look-ahead: rows with source 'trade' are the last trade of a minute but were stamped at the minute's
    start, so they are moved to the minute's end (when that price was known). New collections stamp the end
    directly (source 'trade_minute_end') and are not shifted."""
    g = _polymarket_by_game(prices).get(game_id)
    if g is None:
        return pd.DataFrame(columns=["ts", "p_team"])
    g = g.copy()
    g["ts"] = pd.to_datetime(g.ts_utc, utc=True)
    if "source" in g:
        g.loc[g.source.eq("trade"), "ts"] += MINUTE
    g["p"] = g.price.astype(float)
    g["p_team"] = np.where(g.outcome_team == team, g.p, 1 - g.p)
    return g.sort_values("ts")[["ts", "p_team"]].reset_index(drop=True)


def social_window(t_off: pd.Timestamp, tip=None) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Spec §4: T_soc interval (lo, hi]. lo = the later of T_off - 24 h and tip-off - 24 h (the searched window
    starts at tip-off - 24 h, so earlier time was never searched and cannot count); hi = T_off + 30 min."""
    lo = t_off - pd.Timedelta(hours=24)
    if tip is not None and pd.notna(tip):
        lo = max(lo, pd.Timestamp(tip) - pd.Timedelta(hours=24))
    return lo, t_off + pd.Timedelta(minutes=30)


def first_social(social: pd.DataFrame, player_id: str, s: int, lo: pd.Timestamp, hi: pd.Timestamp,
                 before: str | None = None, game_id: str | None = None):
    """Earliest observable time of a relevant post claiming a change in direction s for player in (lo, hi].
    before: the player's status before the change; the claim must go beyond it (claim_beyond)."""
    if social is None or social.empty:
        return pd.NaT
    c = _social_of(social, player_id)
    c = c[c.relevance_pass.astype(str).str.lower().eq("true")]
    if game_id is not None and "game_id" in c:
        c = c[c.game_id == game_id]          # spec §4: a post about another game never counts
    if c.empty:
        return pd.NaT
    t = pd.to_datetime(c.observable_utc, utc=True)
    ok = (t > lo) & (t <= hi) & c.availability_claim.map(lambda x: claim_beyond(x, s, before)).astype(bool)
    return t[ok].min() if ok.any() else pd.NaT


PRE_CAP = pd.Timedelta(hours=2)
SOCIAL_LOOKBACK = pd.Timedelta(hours=24)


def lp_loss(trades: pd.DataFrame | None, game_id: str, team: str, s: int, lo: pd.Timestamp, hi: pd.Timestamp,
            p_after: float) -> float:
    """Spec 7: dollars gained by taker trades in (lo, hi] once the price reached p_after, i.e. what resting
    quotes gave up. Positive = liquidity providers lost to trades positioned for the news."""
    if trades is None or trades.empty or np.isnan(p_after):
        return np.nan
    t = _trades_of(trades, game_id)
    if t.empty:
        return 0.0
    ts = pd.to_datetime(t.ts_utc, utc=True)
    t = t[(ts > lo) & (ts <= hi)]
    if t.empty:
        return 0.0
    price = t.price.astype(float)
    p_team = np.where(t.outcome_team == team, price, 1 - price)        # trade price on the team's scale
    size = t["size"].astype(float).to_numpy()
    long_team = (t.outcome_team == team).to_numpy() == (t.side == "BUY").to_numpy()   # taker long `team`
    gain_long = size * (p_after - p_team)                               # value change of a long-team share
    return float(np.sum(np.where(long_team, gain_long, -gain_long)))


def roll_spread(px: pd.DataFrame) -> float:
    """Roll (1984) effective spread from consecutive price changes; NaN if autocovariance is non-negative."""
    d = px.p_team.diff().dropna()
    if len(d) < 20:
        return np.nan
    c = np.cov(d.iloc[1:], d.iloc[:-1])[0, 1]
    return float(2 * np.sqrt(-c)) if c < 0 else np.nan


def moves(events: pd.DataFrame, prices: pd.DataFrame, social: pd.DataFrame | None, prev_report: pd.Series,
          off_shift: pd.Timedelta = pd.Timedelta(0), trades: pd.DataFrame | None = None,
          published: pd.Series | None = None, use_vwap: bool = False) -> pd.DataFrame:
    """events: eligible change events (spec section 3). prev_report: event_id -> previous report time.
    published (optional): event_id -> server upload time, used for the T_off sensitivity analysis."""
    out = []
    for e in events.itertuples():
        s = direction(e.status_before, e.status_after)
        if s == 0:
            continue
        px = vwap_prices(trades, e.game_id, e.team) if use_vwap else team_prices(prices, e.game_id, e.team)
        t_off = pd.Timestamp(e.report_ts_utc) + off_shift
        if published is not None and e.event_id in published.index:
            pub = pd.Timestamp(published[e.event_id])
            if pd.Timedelta(0) <= pub - t_off <= pd.Timedelta(minutes=60):
                t_off = pub
        t_prev = pd.Timestamp(prev_report.get(e.event_id)) if e.event_id in prev_report.index else pd.NaT
        t_start = max(t_prev, t_off - PRE_CAP) if pd.notna(t_prev) else t_off - PRE_CAP
        p_start = price_at(px, t_start)
        p_off = price_at(px, t_off - pd.Timedelta(minutes=5))
        p_post = price_at(px, t_off + pd.Timedelta(minutes=30))
        # exploratory (spec §7): publication window vs strictly after it, and alternative horizons
        p_5, p_15, p_60 = (price_at(px, t_off + pd.Timedelta(minutes=k)) for k in (5, 15, 60))
        lo, hi = social_window(t_off, getattr(e, "tipoff_utc", None))
        t_soc = first_social(social, e.player_id, s, lo, hi, game_id=e.game_id,
                             before=e.status_before)
        social_first = pd.notna(t_soc) and t_soc <= t_off - pd.Timedelta(minutes=10)
        out.append({"event_id": e.event_id, "game_id": e.game_id, "date": e.game_id[-10:], "s": s,
                    "pre": s * (p_off - p_start), "post": s * (p_post - p_off),
                    "post_0_5": s * (p_5 - p_off), "post_5_30": s * (p_post - p_5),
                    "post_15": s * (p_15 - p_off), "post_60": s * (p_60 - p_off),
                    "social_first": bool(social_first),
                    "lead_min": (t_off - t_soc).total_seconds() / 60 if pd.notna(t_soc) else np.nan,
                    "lp_loss_usd": lp_loss(trades, e.game_id, e.team, s, t_start, t_off, p_post),
                    "roll_spread": roll_spread(px),
                    # reported for display only (same quantities the moves are built from)
                    "t_start": t_start, "t_off": t_off, "p_start": p_start, "p_off": p_off, "p_post": p_post})
    return pd.DataFrame(out)


def stratified_diff(df: pd.DataFrame, col: str = "post", flag: str = "social_first", strata: str = "stratum") -> float:
    """Spec H3: within-stratum mean difference (flag - not flag), weighted by flagged events per stratum."""
    num = den = 0.0
    for _, g in df.dropna(subset=[col]).groupby(strata):
        a, b = g[g[flag]], g[~g[flag]]
        if len(a) and len(b):
            num += len(a) * (a[col].mean() - b[col].mean())
            den += len(a)
    return num / den if den else np.nan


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


def holm(pvals: dict[str, float], family: int | None = None) -> dict[str, float]:
    """Holm step-down. family = the registered family size (spec: 3); a hypothesis that could not be estimated
    still counts, as if its p were 1, so the family never shrinks."""
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m, out, running = max(len(items), family or 0), {}, 0.0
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
