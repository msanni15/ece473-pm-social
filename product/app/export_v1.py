"""Static JSON API v1 for the frontend (docs/FRONTEND_INTEGRATION.md). Writes product/app/site/data/v1/.

    python product/app/export_v1.py

Same safeguards as export.py, from the same functions:
  * FREEZE LOCK (export.locked_season): no reactions or price paths for confirmatory seasons before the freeze.
  * PRIVACY: no wallet addresses, author ids, handles or full post text.
Every timestamp is UTC 'Z'. Missing values are null plus a `missing` reason, never 0.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for sub in ("product", "product/app", "product/ledger", "product/stats", "product/collectors/official",
            "product/collectors/reference", "src"):
    sys.path.insert(0, str(ROOT / sub))
import contract  # noqa: E402
import export as v0  # noqa: E402  (locks, readers, wallet flow, moves)
from categories import CATEGORIES, category_of  # noqa: E402
from event_moves import direction, team_prices  # noqa: E402
import social_join  # noqa: E402  (Misimi's social layer -> events)
from pmsocial.config import TEAMS  # noqa: E402

API_VERSION = "1.0.0"
DATA = v0.DATA
OUT = v0.SITE / "data" / "v1"
POST_WINDOW = pd.Timedelta(minutes=30)


def kalshi_home(prices: pd.DataFrame, game_id: str, home: str) -> pd.Series:
    """Kalshi one-minute candle closes as P(home wins) (Misimi's collector, venue = kalshi).

    Kalshi lists one market per team; the home team's market is used, else 1 - the away team's.
    """
    if not len(prices):
        return pd.Series(dtype=float)
    k = prices[(prices.venue == "kalshi") & (prices.game_id == game_id)]
    if not len(k):
        return pd.Series(dtype=float)
    side = k[k.outcome_team == home]
    p = side.price.astype(float) if len(side) else 1 - k.price.astype(float)
    src = side if len(side) else k
    out = pd.Series(p.to_numpy(), index=pd.to_datetime(src.ts_utc, utc=True)).sort_index()
    return out[~out.index.duplicated(keep="last")]
STALE = pd.Timedelta(minutes=30)
MIN_N_RATE = 10  # player summaries below this n show "too few events"
CATEGORY_TIMING = {c: "report_stamp" for c in CATEGORIES}
CATEGORY_TIMING.update({"context.officials": "rule", "context.lineup": "none", "context.schedule": "known_in_advance",
                        "context.sportsbook_line": "open_close_only", "social.claim": "observable"})


def utc(t) -> str | None:
    if t is None or (isinstance(t, float) and math.isnan(t)) or pd.isna(t):
        return None
    return pd.Timestamp(t).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ") if pd.Timestamp(t).tzinfo else \
        pd.Timestamp(t).strftime("%Y-%m-%dT%H:%M:%SZ")


def clean(x):
    """JSON-safe: NaN -> None, numpy scalars -> Python."""
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, (np.floating, float)):
        return None if math.isnan(float(x)) else round(float(x), 6)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def write(rel: str, obj) -> None:
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(clean(obj), separators=(",", ":"), default=str))


def missing(code: str, detail: str | None = None) -> dict:
    return {"code": code, **({"detail": detail} if detail else {})}


def player_key(pid: str) -> str:
    return pid.replace(":", "-")


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str) if path.exists() and path.stat().st_size > 1 else pd.DataFrame()


def reaction(e, mv, prices, trades, tip) -> dict:
    if v0.locked_season(e.season):
        return {"missing": missing("locked_until_freeze")}
    if str(e.is_initial_listing).lower() == "true":
        return {"missing": missing("not_applicable", "initial listing, not a change")}
    if direction(e.status_before, e.status_after) == 0:
        return {"missing": missing("not_applicable", "no clear price direction")}
    if e.event_id not in mv.index:
        return {"missing": missing("no_market")}
    m = mv.loc[e.event_id]
    t_off, t_start = pd.Timestamp(m.t_off), pd.Timestamp(m.t_start)
    t_end = t_off + POST_WINDOW
    px = team_prices(prices, e.game_id, e.team)
    if px.empty:
        return {"missing": missing("no_market")}
    ts = px.ts
    n_pre = int(((ts > t_start) & (ts <= t_off)).sum())
    n_post = int(((ts > t_off) & (ts <= t_end)).sum())
    before = ts[ts <= t_off]
    age = (t_off - before.iloc[-1]).total_seconds() if len(before) else None
    stale = age is None or age > STALE.total_seconds()
    vals = (m.p_start, m.p_off, m.p_post)
    if any(pd.isna(v) for v in vals):
        code = "no_trades_in_window" if n_pre + n_post == 0 else "stale_price"
        return {"missing": missing(code), "window": {"start_utc": utc(t_start), "report_utc": utc(t_off),
                                                    "end_utc": utc(t_end)}}
    tot = abs(m.pre) + abs(m.post)
    return {"venue": "polymarket",
            "window": {"start_utc": utc(t_start), "report_utc": utc(t_off), "end_utc": utc(t_end)},
            "knowable_utc": utc(t_end),
            "p_team": {"start": m.p_start, "report": m.p_off, "end": m.p_post},
            "pre": {"value": m.pre, "unit": "probability"}, "post": {"value": m.post, "unit": "probability"},
            # display measure: |pre| / (|pre| + |post|), absolute movement in either direction. The analysis's H3b
            # share is signed, pre / (pre + post) in the news direction (spec §5); the two are labelled differently.
            "share_before_report": (abs(m.pre) / tot) if tot > 0.005 else None,
            "quality": {"minutes_with_trades_pre": n_pre, "minutes_with_trades_post": n_post,
                        "last_trade_age_s_at_report": age, "stale": stale},
            "flow_before_report_usd": v0.wallet_flow(trades, e.game_id, e.team, t_off - pd.Timedelta(hours=2), t_off),
            "lp_loss_usd": {"value": m.lp_loss_usd, "tier": "exploratory"},
            "missing": None}


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return max(0.0, c - h), min(1.0, c + h)


def estimate(v, ci=None, n=0, unit="share", method="wilson", tier="descriptive", caveat=None, miss=None):
    out = {"value": v, "ci95": ci, "n": n, "unit": unit, "method": method, "tier": tier}
    if caveat:
        out["caveat"] = caveat
    if miss:
        out["missing"] = miss
    return out


def main():
    if OUT.exists():
        shutil.rmtree(OUT)  # files are fully regenerated; stale event or game files must not linger
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    players = pd.read_csv(DATA / "reference" / "players.csv", dtype=str)
    events = v0.read_all("official_events")
    prices = v0.read_all("market_prices")
    trades = v0.read_all("trades")
    social = v0.read_all("social_posts")
    # index claim posts by player once: event_social filters by player anyway, so passing the subset is equivalent
    if len(social):
        claims = social[(social.availability_claim.fillna("none") != "none") & social.claim_player_id.fillna("").ne("")]
        soc_by_player = {k: v for k, v in claims.groupby("claim_player_id")}
    else:
        soc_by_player = {}
    cov = social_join.coverage(v0.read_all("collection_windows"), social_join.post_months(DATA / "social_posts"), games)
    ctx = {n: read_csv(DATA / "context" / f"{n}.csv") for n in ("sportsbook_lines", "officials", "starters", "schedule_context")}
    pub = read_csv(DATA / "raw" / "nba_injury_published.csv")
    now = pd.Timestamp.now(tz="UTC")
    season_of = games.set_index("game_id").season
    tip_of = games.set_index("game_id").tipoff_utc.map(pd.Timestamp)
    names = players.drop_duplicates("player_id", keep="last").set_index("player_id").name

    events = events.assign(season=events.game_id.map(season_of)).sort_values("report_ts_utc")
    mv = v0.compute_moves(events, games, prices, social, trades)
    pub_by_name = {}
    if len(pub):
        pub_by_name = dict(zip(pub.iloc[:, 0], pub.iloc[:, 1]))

    # ---- events
    ev_rows, ev_by_game, ev_by_player = [], {}, {}
    knowable_by_event = {}   # official event -> time the report was public (used to resolve social clusters in replay)
    for e in events.itertuples():
        tip = tip_of.get(e.game_id)
        stem = str(e.source_url).rsplit("Injury-Report_", 1)[-1].removesuffix(".pdf")
        published = pub_by_name.get(stem)
        published = utc(published) if published and pd.notna(published) else None
        stamp = e.report_ts_utc
        knowable = published if published and published >= stamp else stamp
        knowable_by_event[e.event_id] = knowable
        cat = category_of(e.reason_raw)
        locked = v0.locked_season(e.season)
        row = {"event_id": e.event_id, "game_id": e.game_id, "season": e.season, "team": e.team,
               "player_id": e.player_id if isinstance(e.player_id, str) else None,
               "player": names.get(e.player_id, e.player_name_raw) if isinstance(e.player_id, str) else e.player_name_raw,
               "player_matched": isinstance(e.player_id, str), "category": cat,
               "before": e.status_before, "after": e.status_after,
               "initial_listing": str(e.is_initial_listing).lower() == "true",
               "reason": e.reason_raw if isinstance(e.reason_raw, str) else None,
               "direction": direction(e.status_before, e.status_after),
               "report_stamp_utc": stamp, "published_utc": published, "knowable_utc": knowable,
               "minutes_before_tip": round((tip - pd.Timestamp(stamp)).total_seconds() / 60) if tip is not None else None,
               "source_url": e.source_url,
               "social": social_join.event_social(
                   soc_by_player.get(e.player_id, social.iloc[0:0]) if isinstance(e.player_id, str) else social.iloc[0:0], cov, e.game_id, e.player_id if isinstance(e.player_id, str) else None,
                   0 if str(e.is_initial_listing).lower() == "true" else direction(e.status_before, e.status_after),
                   pd.Timestamp(stamp), before=e.status_before, tip=tip)}
        row["reaction"] = reaction(e, mv, prices, trades, tip)
        if locked:
            row["eligible_for_tests"] = {"value": None, "reasons": ["confirmatory season: shown after freeze"]}
        ev_rows.append(row)
        ev_by_game.setdefault(e.game_id, []).append(e.event_id)
        if row["player_id"]:
            ev_by_player.setdefault(row["player_id"], []).append(row)

    ev = pd.DataFrame(ev_rows)
    for season, d in ev.groupby("season"):
        months = {}
        for month, m in d.groupby(d.report_stamp_utc.str[:7]):
            recs = m.to_dict("records")
            write(f"seasons/{season}/events/{month}.json", recs)
            months[month] = len(recs)
        write(f"seasons/{season}/events/index.json", {"season": season, "months": months})
    # ---- cross-platform feed: Misimi's claim clusters tied to the official record (social_join.game_clusters)
    clusters_by_game, clusters_by_event = {}, {}
    if len(social):
        soc_g = social[social.game_id.fillna("").ne("")]
        ev_g = events.groupby("game_id")
        for gid, posts in soc_g.groupby("game_id"):
            if gid not in cov:            # posts without their collection windows are not shown as coverage
                continue
            off = ev_g.get_group(gid) if gid in ev_g.groups else events.iloc[0:0]
            cl = social_join.game_clusters(posts, off)
            for c in cl:
                c["game_id"] = gid
                # when the status label became knowable: before this, replay must show "not yet official"
                c["resolved_utc"] = knowable_by_event.get(c["official_event_id"]) if c["status"] in ("confirmed_later", "contradicted") else None
                c["player"] = names.get(c["player_id"]) if c["player_id"] else None
                if c["official_event_id"]:
                    clusters_by_event.setdefault(c["official_event_id"], []).append(c)
            clusters_by_game[gid] = cl
    feed_months = {}
    for gid, cl in clusters_by_game.items():
        season = season_of.get(gid)
        for c in cl:
            feed_months.setdefault((season, c["first_observable_utc"][:7]), []).append(
                {k: v for k, v in c.items() if k != "posts"})
    for (season, month), items in feed_months.items():
        write(f"feed/{season}/{month}.json", sorted(items, key=lambda c: c["first_observable_utc"]))
    write("feed/index.json", {"basis": social_join.BASIS,
                              "months": sorted(f"{s}/{m}" for s, m in feed_months),
                              "statuses": ["confirmed_later", "already_official", "contradicted", "unconfirmed"]})

    for r in ev_rows:
        if not r["initial_listing"]:
            write(f"events/{r['event_id']}.json", {
                "event": r,
                "provenance": [{"kind": "official_report", "url": r["source_url"],
                                "report_stamp_utc": r["report_stamp_utc"], "published_utc": r["published_utc"],
                                "parser_version": __import__("injury_pdf").PARSER_VERSION,
                                "previous_status": r["before"]}],
                "clusters": clusters_by_event.get(r["event_id"], []), "reaction": r["reaction"]})

    # ---- games
    lines = ctx["sportsbook_lines"].set_index("game_id") if len(ctx["sportsbook_lines"]) else pd.DataFrame()
    refs = ctx["officials"].groupby("game_id").name.apply(list).to_dict() if len(ctx["officials"]) else {}
    st = ctx["starters"]
    sched = ctx["schedule_context"].set_index(["game_id", "team"]) if len(ctx["schedule_context"]) else pd.DataFrame()
    px_games = set(prices.game_id) if len(prices) else set()
    rows_by_game = {}
    for r in ev_rows:
        rows_by_game.setdefault(r["game_id"], []).append(r)
    by_season = {}
    for g in games.itertuples():
        tip = pd.Timestamp(g.tipoff_utc)
        mine = rows_by_game.get(g.game_id, [])
        market = {"venue": "polymarket", "p_home_last": None, "p_home_last_utc": None, "missing": missing("no_market")}
        series = None
        kseries = kalshi_home(prices, g.game_id, g.home) if g.game_id in px_games else pd.Series(dtype=float)
        if g.game_id in px_games:
            px = team_prices(prices, g.game_id, g.home)
            if len(px):
                market = {"venue": "polymarket", "p_home_last": float(px.p_team.iloc[-1]),
                          "p_home_last_utc": utc(px.ts.iloc[-1]), "missing": None}
                series = px
        if len(kseries):
            market["kalshi"] = {"p_home_last": round(float(kseries.iloc[-1]), 4), "p_home_last_utc": utc(kseries.index[-1])}
        ctxt = {}
        if len(sched):
            for side, team in (("home", g.home), ("away", g.away)):
                if (g.game_id, team) in sched.index:
                    r = sched.loc[(g.game_id, team)]
                    ctxt[f"{side}_rest_days"] = None if pd.isna(r.rest_days) else int(float(r.rest_days))
                    ctxt[f"{side}_back_to_back"] = str(r.back_to_back) == "True"
        rec = {"game_id": g.game_id, "season": g.season, "date": g.game_date_local, "tipoff_utc": g.tipoff_utc,
               "phase": g.phase, "away": g.away, "home": g.home, "status": "final" if tip < now else "scheduled",
               "counts": {"changes": sum(not r["initial_listing"] for r in mine),
                          "initial_listings": sum(r["initial_listing"] for r in mine),
                          "social_first": sum(1 for r in mine if r["social"]["social_first"])},
               "market": market, "context": ctxt}
        by_season.setdefault(g.season, []).append(rec)
        detail = {"game": rec, "events": ev_by_game.get(g.game_id, []),
                  "ledger": sorted(mine, key=lambda r: r["report_stamp_utc"]),
                  "feed": clusters_by_game.get(g.game_id, []),
                  "social_coverage": cov.get(g.game_id) or None,
                  "officials": {"names": refs.get(g.game_id), "knowable_utc": utc(
                      pd.Timestamp(f"{g.game_date_local} 09:00", tz="America/New_York")) if refs.get(g.game_id) else None,
                                "timing_basis": "NBA posts crews at 9 a.m. ET on game day (league practice, not observed)"},
                  "starters": {"home": st[(st.game_id == g.game_id) & (st.team == g.home)].player_id.tolist() if len(st) else [],
                               "away": st[(st.game_id == g.game_id) & (st.team == g.away)].player_id.tolist() if len(st) else [],
                               "knowable_utc": None,
                               "timing_basis": "from the box score after the game; announcement time unknown"},
                  "sportsbook": None}
        if len(lines) and g.game_id in lines.index:
            ln = lines.loc[g.game_id]
            detail["sportsbook"] = {"provider": ln.provider, "p_home_open_novig": pd.to_numeric(ln.p_home_open_novig, errors="coerce"),
                                    "p_home_close_novig": pd.to_numeric(ln.p_home_close_novig, errors="coerce"),
                                    "spread_home": pd.to_numeric(ln.spread_home, errors="coerce"),
                                    "total": pd.to_numeric(ln.total, errors="coerce"),
                                    "timing_basis": "open and close only, no timestamps"}
        write(f"games/{g.game_id}.json", detail)
        if series is not None or len(kseries):
            if v0.locked_season(g.season):
                write(f"games/{g.game_id}/prices.json", {"game_id": g.game_id, "outcome_team": g.home,
                                                          "missing": missing("locked_until_freeze")})
            else:
                def thin(s):
                    late = s[s.index > tip - pd.Timedelta(hours=6)]
                    # label each 5-min bin at its end: the last price in a bin was only known by then
                    early = s[s.index <= tip - pd.Timedelta(hours=6)].resample("5min", label="right", closed="left").last().dropna()
                    return [[utc(t), round(float(v), 4)] for t, v in pd.concat([early, late]).items()]
                pm = ({"resolution": "5min before tip-6h, then every trade", "source": "trade",
                       "points": thin(series.set_index("ts").p_team)} if series is not None
                      else {"missing": missing("no_market")})
                ks = ({"resolution": "5min before tip-6h, then 1min candle closes", "source": "candle_close",
                       "points": thin(kseries)} if len(kseries) else {"missing": missing("no_market")})
                write(f"games/{g.game_id}/prices.json", {
                    "game_id": g.game_id, "outcome_team": g.home,
                    "series": {"polymarket": pm, "kalshi": ks}, "missing": None})
    for season, recs in by_season.items():
        write(f"seasons/{season}/games.json", recs)
    upcoming = [r for recs in by_season.values() for r in recs
                if now <= pd.Timestamp(r["tipoff_utc"]) <= now + pd.Timedelta(hours=36)]
    write("tonight.json", upcoming)
    write("seasons.json", [{"season": s, "games": len(r), "by_phase": pd.Series([x["phase"] for x in r]).value_counts().to_dict(),
                            "role": {"2024-25": "development", "2025-26": "confirmatory", "2026-27": "confirmatory"}.get(s, "official layer only")}
                           for s, r in sorted(by_season.items())])

    # ---- players
    idx = []
    for pid, sp in players.groupby("player_id"):
        sp = sp.sort_values("valid_from")
        cur = sp[sp.valid_to.isna()]
        idx.append({"player_id": pid, "name": sp.name.iloc[-1],
                    "current_team": cur.team.iloc[-1] if len(cur) else None, "active": bool(len(cur))})
        evs = ev_by_player.get(pid, [])
        changes = [r for r in evs if not r["initial_listing"]]
        with_soc = [r for r in changes if r["social"]["social_first"] is not None]
        if len(with_soc) >= MIN_N_RATE:
            k = sum(1 for r in with_soc if r["social"]["social_first"])
            lo, hi = wilson(k, len(with_soc))
            sf = estimate(k / len(with_soc), [lo, hi], len(with_soc))
        else:
            sf = estimate(None, None, len(with_soc), miss=missing("insufficient_data" if len(social) else "not_collected"))
        write(f"players/{player_key(pid)}.json", {
            "player_id": pid, "name": sp.name.iloc[-1],
            "spells": [{"team": r.team, "valid_from": r.valid_from, "valid_to": r.valid_to if isinstance(r.valid_to, str) else None}
                       for r in sp.itertuples()],
            "events": [r["event_id"] for r in evs],
            "summary": {"changes": {"value": len(changes), "unit": "count"}, "social_first_share": sf}})
    write("players/index.json", idx)

    # ---- stats (reshape existing outputs into Estimate objects)
    br_path = DATA / "results" / "base_rates.json"
    if br_path.exists():
        br = json.loads(br_path.read_text())
        out = {"tier": "descriptive", "note": br.get("note"), "by_season": {}}
        for season, d in br.get("by_season", {}).items():
            o = {k: v for k, v in d.items() if not isinstance(v, list)}
            for k, v in d.items():
                if isinstance(v, list) and len(v) == 3:
                    o[k] = estimate(v[0], [v[1], v[2]], d.get("questionable_first") if k.startswith("questionable") else
                                    d.get("player_game_listings"),
                                    caveat="listings treated as independent: CI too narrow")
            out["by_season"][season] = o
        write("stats/base_rates.json", out)
    ev_path = DATA / "results" / "development" / "summary.json"
    tests = []
    # confirmatory first (shown only once the spec is frozen and the single run exists), then development
    roles = [("confirmatory", "confirmatory", "Confirmatory (2025-26 + 2026-27, pre-registered, run once)")] if v0.FROZEN else []
    roles.append(("development", "exploratory", "Exploratory (development, 2024-25)"))
    if ev_path.exists():
        sm = json.loads(ev_path.read_text())
        for role, tier, label in roles:
            path = DATA / "results" / role / "summary.json"
            if not path.exists():
                continue
            rs = json.loads(path.read_text())
            for h in ("H1_post", "H2_pre", "H3_post_diff"):
                r = rs.get(h) or {}
                # H3 is a difference of two groups: its n is both groups together
                n = r.get("n") or ((r.get("n_social_first") or 0) + (r.get("n_other") or 0))
                tests.append({"id": h, "tier": tier, "label": label, "seasons": rs.get("seasons"),
                              "estimate": estimate(r.get("estimate"), r.get("ci95"), n, unit="probability",
                                                   method="date-cluster bootstrap", tier=tier,
                                                   miss=None if n else missing("insufficient_data")),
                              "p_one_sided": r.get("p_one_sided"), "p_holm": (rs.get("holm") or {}).get(h),
                              "mde": r.get("mde"), "n_social_first": r.get("n_social_first"), "n_other": r.get("n_other"),
                              "roll_spread_pts": None if rs.get("exploratory_roll_spread_median") is None else 100 * rs["exploratory_roll_spread_median"]})
        write("stats/evidence.json", {"spec": {"frozen": v0.FROZEN}, "tests": tests,
                                      "eligibility_funnel": [{"step": k, "n": v} for k, v in (sm.get("eligibility") or {}).items()],
                                      "sensitivities": sm.get("sensitivities")})
    else:
        write("stats/evidence.json", {"spec": {"frozen": v0.FROZEN}, "tests": [],
                                      "missing": missing("insufficient_data", "development analysis not run yet")})

    # ---- research lab: comparisons and distributions (reactions from unlocked seasons only)
    lab = {"basis_social": social_join.BASIS, "by_season_category": [], "lead_minutes_hist": [], "first_platform": {},
           "reaction_hist": {}, "reaction_by_category": [], "cluster_status": {}}
    chg = pd.DataFrame([{"season": r["season"], "category": r["category"], "sf": r["social"]["social_first"],
                         "lead": r["social"]["lead_minutes"], "plat": r["social"]["first_platform"],
                         "pre": (r["reaction"].get("pre") or {}).get("value"), "post": (r["reaction"].get("post") or {}).get("value"),
                         "locked": v0.locked_season(r["season"])}
                        for r in ev_rows if not r["initial_listing"] and r["direction"]])
    if len(chg):
        for (season, cat), g in chg.groupby(["season", "category"]):
            cov_n = int(g.sf.notna().sum())
            k = int((g.sf == True).sum())  # noqa: E712
            sf = (estimate(k / cov_n, list(wilson(k, cov_n)), cov_n) if cov_n >= MIN_N_RATE else
                  estimate(None, None, cov_n, miss=missing("insufficient_data" if cov_n else "not_collected")))
            lab["by_season_category"].append({"season": season, "category": cat, "changes": int(len(g)),
                                              "with_social_coverage": cov_n, "social_first_share": sf})
        leads = chg.lead[chg.sf == True].dropna()  # noqa: E712
        edges = [10, 30, 60, 120, 240, 480, 1440]
        lab["lead_minutes_hist"] = [{"from": a, "to": b, "n": int(((leads >= a) & (leads < b)).sum())}
                                    for a, b in zip(edges[:-1], edges[1:])]
        lab["first_platform"] = chg.plat[chg.sf == True].value_counts().to_dict()  # noqa: E712
        dev = chg[~chg.locked].dropna(subset=["pre", "post"])
        bins = np.arange(-0.10, 0.1001, 0.01)
        for col in ("pre", "post"):
            h, _ = np.histogram(dev[col].clip(-0.0999, 0.0999), bins=bins)
            lab["reaction_hist"][col] = {"edges_pts": [round(b * 100, 1) for b in bins], "n": h.tolist(),
                                         "seasons": sorted(dev.season.unique()), "tier": "exploratory"}
        for cat, g in dev.groupby("category"):
            for col in ("pre", "post"):
                v = g[col].astype(float)
                if len(v) >= MIN_N_RATE:
                    se = v.std(ddof=1) / math.sqrt(len(v))
                    est = estimate(float(v.mean()), [float(v.mean() - 1.96 * se), float(v.mean() + 1.96 * se)], int(len(v)),
                                   unit="probability", method="mean, normal CI (events treated as independent)",
                                   tier="exploratory", caveat="ignores date clustering: CI too narrow")
                else:
                    est = estimate(None, None, int(len(v)), unit="probability", tier="exploratory",
                                   miss=missing("insufficient_data"))
                lab["reaction_by_category"].append({"category": cat, "move": col, "estimate": est})
    for cl in clusters_by_game.values():
        for c in cl:
            lab["cluster_status"][c["status"]] = lab["cluster_status"].get(c["status"], 0) + 1
    write("stats/lab.json", lab)

    # ---- taxonomy, teams, sources, meta
    write("categories.json", [{"category": c, "timing": CATEGORY_TIMING[c]} for c in CATEGORY_TIMING])
    write("teams.json", {k: {"name": v[0], "nickname": v[1]} for k, v in TEAMS.items()})
    dq = DATA / "results" / "data_report.json"
    write("sources.json", json.loads(dq.read_text()) if dq.exists() else {"missing": missing("not_collected")})
    def last(df, col):  # noqa: E306
        return utc(pd.to_datetime(df[col], utc=True).max()) if len(df) and col in df else None
    write("meta.json", {"api_version": API_VERSION, "contract_version": contract.CONTRACT_VERSION,
                        "generated_utc": utc(now), "frozen": v0.FROZEN,
                        "confirmatory_seasons": sorted(v0.CONFIRMATORY), "development_seasons": ["2024-25"],
                        "seasons": sorted(by_season),
                        "data_through_utc": {"nba_injury_report": last(events, "report_ts_utc"),
                                             "polymarket": last(prices[prices.venue == "polymarket"] if len(prices) else prices, "ts_utc"),
                                             "kalshi": last(prices[prices.venue == "kalshi"] if len(prices) else prices, "ts_utc"),
                                             "bluesky": last(social[social.platform == "bluesky"] if len(social) else social, "observable_utc"),
                                             "reddit": last(social[social.platform == "reddit"] if len(social) else social, "observable_utc")},
                        "counts": {"games": len(games), "events": len(ev_rows),
                                   "changes": int(sum(not r["initial_listing"] for r in ev_rows)),
                                   "posts": int(len(social))}})
    n_files = sum(1 for _ in OUT.rglob("*.json"))
    size = sum(p.stat().st_size for p in OUT.rglob("*.json")) / 1e6
    print(f"v1 export: {n_files} files, {size:.1f} MB -> {OUT}")


if __name__ == "__main__":
    main()
