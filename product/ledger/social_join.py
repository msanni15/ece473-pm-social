"""Join Misimi's social layer (social_posts, collection_windows) to official status changes.

Reuses, rather than re-implements:
- her matching / claims / de-duplication outputs (claim_player_id, availability_claim, relevance_pass, cluster_id);
- the analysis's own T_soc rule, stats/event_moves.first_social, so the app and the tests agree exactly.

Definitions (spec Amendment 01 §E):
- "social-first" = the earliest observed report on the *monitored* social platforms is >= 10 min before the
  official stamp. It is not "first on the internet".
- Kalshi is a market source (§F): its collection windows are ignored here.

social_posts is keyed by (post_id, query): one post found by several searches appears several times, so every
count here is over distinct post_id.
"""
from __future__ import annotations

import pandas as pd

from event_moves import SCALE, first_social

MONITORED = ("bluesky", "mastodon")          # Reddit only once authorised (Amendment 01 §C)
SOCIAL_LOOKBACK = pd.Timedelta(hours=24)
POST_WINDOW = pd.Timedelta(minutes=30)
SOCIAL_FIRST_MIN = pd.Timedelta(minutes=10)
BASIS = "first seen on monitored social platforms (Bluesky, Mastodon); not first on the internet"


def post_months(social_root) -> set[tuple[str, str]]:
    """{(platform, 'YYYY-MM')} for which a social_posts shard exists (Misimi's layout <platform>/<season>/<month>)."""
    from pathlib import Path
    root = Path(social_root)
    return {(f.parts[-3], f.name[:7]) for f in root.glob("*/*/*.csv*")} if root.exists() else set()


def coverage(windows: pd.DataFrame, posts_present: set[tuple[str, str]] | None = None) -> dict[str, dict[str, str]]:
    """{game_id: {platform: 'complete' | 'partial'}} from the tip-off runs ('<platform>-<game_id>').

    complete = every recorded window ok; partial = at least one failed or truncated window.
    Games with no run for a platform are absent from the inner dict (not collected).
    posts_present: if given, a game counts only when the post shard for its month was imported as well
    (windows without posts would otherwise read as "searched, nothing found").
    """
    if windows is None or not len(windows):
        return {}
    w = windows[windows.platform.isin(MONITORED)].copy()
    w = w[~w.run_id.str.contains("-preview-", regex=False)]
    w["game_id"] = [r[len(p) + 1:] for r, p in zip(w.run_id, w.platform)]
    if posts_present is not None:
        w = w[[(p, g[-10:-3]) in posts_present for p, g in zip(w.platform, w.game_id)]]
    out: dict[str, dict[str, str]] = {}
    for (gid, plat), g in w.groupby(["game_id", "platform"]):
        out.setdefault(gid, {})[plat] = "complete" if g.status.eq("ok").all() else "partial"
    return out


def matching_posts(social: pd.DataFrame, player_id: str, s: int, t_off: pd.Timestamp) -> pd.DataFrame:
    """Distinct relevant posts claiming the player's change in direction s, in (T_off - 24 h, T_off + 30 min]."""
    if social is None or not len(social) or s == 0:
        return social.iloc[0:0] if social is not None else pd.DataFrame()
    c = social[(social.claim_player_id == player_id) & social.platform.isin(MONITORED)
               & social.relevance_pass.astype(str).str.lower().eq("true")]
    if not len(c):
        return c
    t = pd.to_datetime(c.observable_utc, utc=True)
    d = c.availability_claim.map(lambda x: SCALE.get(x))
    keep = d.notna() & (t > t_off - SOCIAL_LOOKBACK) & (t <= t_off + POST_WINDOW)
    keep &= (d <= 2) if s < 0 else (d >= 3)
    c = c[keep].assign(_t=t[keep]).sort_values(["_t", "post_id"])
    return c.drop_duplicates("post_id")


def event_social(social: pd.DataFrame, cov: dict, game_id: str, player_id: str | None, s: int,
                 t_off: pd.Timestamp) -> dict:
    platforms = cov.get(game_id, {})
    base = {"basis": BASIS, "platforms_monitored": sorted(platforms), "coverage": platforms or None,
            "first_observable_utc": None, "first_platform": None, "first_url": None, "lead_minutes": None,
            "social_first": None, "n_posts": 0, "n_news_items": 0, "missing": None}
    if not platforms:
        base["missing"] = "not_collected"
        return base
    if not player_id or s == 0:
        base["missing"] = "not_applicable"
        return base
    m = matching_posts(social, player_id, s, t_off)
    t_soc = first_social(social[social.platform.isin(MONITORED)] if len(social) else social, player_id, s,
                         t_off - SOCIAL_LOOKBACK, t_off + POST_WINDOW)
    if pd.isna(t_soc):
        base["social_first"] = False
        return base
    first = m.iloc[0]
    assert first._t == t_soc, "social join disagrees with the analysis rule"
    base.update(first_observable_utc=first.observable_utc, first_platform=first.platform, first_url=first.url,
                lead_minutes=round((t_off - t_soc).total_seconds() / 60, 1),
                social_first=bool(t_soc <= t_off - SOCIAL_FIRST_MIN),
                n_posts=int(m.post_id.nunique()),
                n_news_items=int(m.cluster_id.replace("", pd.NA).dropna().nunique()))
    return base
