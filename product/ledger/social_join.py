"""Join Misimi's social layer (social_posts, collection_windows) to official status changes.

Reuses, rather than re-implements:
- her matching / claims / de-duplication outputs (claim_player_id, availability_claim, relevance_pass, cluster_id);
- the analysis's own T_soc rule, stats/event_moves.first_social, so the app and the tests agree exactly.

Definitions (spec §4 and §4a):
- "social-first" = the earliest observed report on the *monitored* social platforms is >= 10 min before the
  official stamp. It is not "first on the internet".
- Kalshi is a market source (§4a): its collection windows are ignored here.

social_posts is keyed by (post_id, query): one post found by several searches appears several times, so every
count here is over distinct post_id.
"""
from __future__ import annotations

import pandas as pd

from event_moves import SCALE, claim_beyond, direction, first_social, social_window

MONITORED = ("bluesky", "reddit")  # spec §4a (Mastodon dropped Dec 18, before any H3 statistic)
SOCIAL_LOOKBACK = pd.Timedelta(hours=24)
POST_WINDOW = pd.Timedelta(minutes=30)
SOCIAL_FIRST_MIN = pd.Timedelta(minutes=10)
BASIS = "first seen on monitored social platforms (Bluesky, Reddit); not first on the internet"


def post_months(social_root) -> set[tuple[str, str]]:
    """{(platform, 'YYYY-MM')} for which a social_posts shard exists (Misimi's layout <platform>/<season>/<month>)."""
    from pathlib import Path
    root = Path(social_root)
    return {(f.parts[-3], f.name[:7]) for f in root.glob("*/*/*.csv*")} if root.exists() else set()


def coverage(windows: pd.DataFrame, posts_present: set[tuple[str, str]] | None = None,
             games: pd.DataFrame | None = None) -> dict[str, dict[str, str]]:
    """{game_id: {platform: 'complete' | 'partial'}}.

    Two kinds of collection runs:
      * per-game runs ('<platform>-<game_id>', Bluesky): complete = every recorded window ok; partial = at least
        one failed or truncated window;
      * range runs (any other run_id, e.g. Reddit's 'reddit-archive-YYYY-MM': one window per subreddit per month).
        Needs `games` (game_id, tipoff_utc). For a game's whole social window (tip-off - 24 h, tip-off + 30 min],
        the run is complete only if, for every source (query) the platform searches, ok windows cover that span with
        no gap; any failed window overlapping it, or a gap, makes it partial; no overlapping window = not collected.
    Games with no run for a platform are absent from the inner dict (not collected).
    posts_present: if given, a game counts only when the post shard for its month was imported as well
    (windows without posts would otherwise read as "searched, nothing found").
    """
    if windows is None or not len(windows):
        return {}
    w = windows[windows.platform.isin(MONITORED)].copy()
    w = w[~w.run_id.str.contains("-preview-", regex=False)]
    w["game_id"] = [r[len(p) + 1:] for r, p in zip(w.run_id, w.platform)]
    per_game = w.game_id.str.match(r"^nba-[a-z]{3}-[a-z]{3}-\d{4}-\d{2}-\d{2}$")
    ranges, w = w[~per_game], w[per_game]
    if posts_present is not None and len(w):
        w = w[[(p, g[-10:-3]) in posts_present for p, g in zip(w.platform, w.game_id)]]
    out: dict[str, dict[str, str]] = {}
    for (gid, plat), g in w.groupby(["game_id", "platform"]):
        out.setdefault(gid, {})[plat] = "complete" if g.status.eq("ok").all() else "partial"
    if len(ranges) and games is not None and len(games):
        _range_coverage(ranges, games, posts_present, out)
    return out


def _range_coverage(ranges: pd.DataFrame, games: pd.DataFrame, posts_present, out: dict) -> None:
    r = ranges.drop_duplicates(["platform", "query", "window_start_utc", "window_end_utc", "status"]).copy()
    r["a"] = pd.to_datetime(r.window_start_utc, utc=True)
    r["b"] = pd.to_datetime(r.window_end_utc, utc=True)
    tips = pd.to_datetime(games.tipoff_utc, utc=True)
    for plat, pw in r.groupby("platform"):
        by_q = {q: g.sort_values("a") for q, g in pw.groupby("query")}
        for gid, tip in zip(games.game_id, tips):
            if pd.isna(tip) or (posts_present is not None and (plat, gid[-10:-3]) not in posts_present):
                continue
            lo, hi = tip - SOCIAL_LOOKBACK, tip + POST_WINDOW
            seen, ok = False, True
            for g in by_q.values():
                ov = g[(g.a < hi) & (g.b > lo)]
                if not len(ov):
                    ok = False
                    continue
                seen = True
                if not ov.status.eq("ok").all():
                    ok = False
                    continue
                reach = lo                       # ok windows must cover (lo, hi] without a gap
                for a, b in zip(ov.a, ov.b):
                    if a > reach:
                        break
                    reach = max(reach, b)
                if reach < hi:
                    ok = False
            if seen:
                out.setdefault(gid, {})[plat] = "complete" if ok else "partial"


def matching_posts(social: pd.DataFrame, player_id: str, s: int, t_off: pd.Timestamp,
                   before: str | None = None, game_id: str | None = None, tip=None) -> pd.DataFrame:
    """Distinct relevant posts claiming the player's change in direction s, in (T_off - 24 h, T_off + 30 min]."""
    if social is None or not len(social) or s == 0:
        return social.iloc[0:0] if social is not None else pd.DataFrame()
    c = social[(social.claim_player_id == player_id) & social.platform.isin(MONITORED)
               & social.relevance_pass.astype(str).str.lower().eq("true")]
    if not len(c):
        return c
    t = pd.to_datetime(c.observable_utc, utc=True)
    lo, hi = social_window(t_off, tip)
    keep = (t > lo) & (t <= hi)
    if game_id is not None and "game_id" in c:
        keep &= c.game_id.eq(game_id)
    keep &= c.availability_claim.map(lambda x: claim_beyond(x, s, before)).astype(bool)
    c = c[keep].assign(_t=t[keep]).sort_values(["_t", "post_id"])
    return c.drop_duplicates("post_id")


def event_social(social: pd.DataFrame, cov: dict, game_id: str, player_id: str | None, s: int,
                 t_off: pd.Timestamp, before: str | None = None, tip=None) -> dict:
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
    m = matching_posts(social, player_id, s, t_off, before, game_id=game_id, tip=tip)
    lo, hi = social_window(t_off, tip)
    t_soc = first_social(social[social.platform.isin(MONITORED)] if len(social) else social, player_id, s,
                         lo, hi, before=before, game_id=game_id)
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


def _dir(o) -> int:
    """Direction of an official change; an initial listing counts as a change from not listed."""
    before = getattr(o, "status_before", None)
    b = before if before in SCALE else "not_listed"
    return direction(b, o.status_after) if o.status_after in SCALE else 0


def _side(label) -> int | None:
    """-1 = out/doubtful/questionable, +1 = probable/available/not_listed (spec §3 scale, split at 2|3)."""
    v = SCALE.get(label)
    return None if v is None else (-1 if v <= 2 else 1)


def game_clusters(posts: pd.DataFrame, official: pd.DataFrame) -> list[dict]:
    """Misimi's claim clusters for one game, each tied to the official record.

    posts: social_posts rows of one game (any number of query rows per post).
    official: official_events rows of the same game (initial listings included: a first listing confirms too).
    status (same claim rule as the analysis, event_moves.claim_beyond):
      already_official - the claim equals the player's official status when the post appeared, or an earlier
                         official change already carried it (the post repeats official news)
      confirmed_later  - a later official change carried it (lead_minutes > 0: social was earlier)
      contradicted     - a later official change went the other way
      unconfirmed      - nothing official followed either way
    """
    if posts is None or not len(posts):
        return []
    p = posts[posts.platform.isin(MONITORED) & posts.cluster_id.fillna("").ne("")
              & posts.relevance_pass.astype(str).str.lower().eq("true")].drop_duplicates("post_id")
    if not len(p):
        return []
    p = p.assign(_t=pd.to_datetime(p.observable_utc, utc=True)).sort_values(["_t", "post_id"])
    off = official.assign(ts=pd.to_datetime(official.report_ts_utc, utc=True)).sort_values("ts") if len(official) else official
    out = []
    for cid, c in p.groupby("cluster_id", sort=False):
        first = c.iloc[0]
        pid, claim = first.claim_player_id, first.availability_claim
        side = _side(claim)
        rec = {"cluster_id": cid, "player_id": pid or None, "team": first.team or None, "claim": claim,
               "first_observable_utc": first.observable_utc, "knowable_utc": first.observable_utc,
               "first_platform": first.platform, "first_url": first.url,
               "excerpt": first.text_excerpt if isinstance(first.text_excerpt, str) else None,
               "n_posts": int(c.post_id.nunique()),
               "n_repeats": int(c.near_duplicate.astype(str).str.lower().eq("true").sum()),
               "platforms": sorted(c.platform.unique()),
               "posts": [{"platform": r.platform, "url": r.url, "observable_utc": r.observable_utc,
                          "repeat_of": r.duplicate_of or None} for r in c.itertuples()][:25],
               "status": "unconfirmed", "official_event_id": None, "lead_minutes": None}
        if len(off) and pid and side is not None:
            mine = off[off.player_id == pid]
            prior, later = mine[mine.ts < first._t], mine[mine.ts >= first._t]
            current = prior.iloc[-1].status_after if len(prior) else None
            def carries(o):
                return claim_beyond(claim, _dir(o), getattr(o, "status_before", None) or "not_listed")
            prior_match = [o for o in prior.itertuples() if carries(o)]
            later_match = [o for o in later.itertuples() if carries(o)]
            # the direction the claim implies relative to the official status at the time of the post
            implied = (-1 if SCALE[claim] < SCALE[current] else 1 if SCALE[claim] > SCALE[current] else 0) \
                if current in SCALE else side
            if (current in SCALE and SCALE[current] == SCALE[claim]) or (prior_match and not later_match):
                o = (prior_match or list(prior.itertuples()))[-1]
                rec.update(status="already_official", official_event_id=o.event_id,
                           lead_minutes=round((o.ts - first._t).total_seconds() / 60, 1))
            elif later_match:
                o = later_match[0]
                rec.update(status="confirmed_later", official_event_id=o.event_id,
                           lead_minutes=round((o.ts - first._t).total_seconds() / 60, 1))
            else:
                opp = [o for o in later.itertuples() if implied and _dir(o) == -implied]
                if opp:
                    rec.update(status="contradicted", official_event_id=opp[0].event_id)
        out.append(rec)
    return out
