"""Historical NBA replication: candidate universe and parallel data collection (branch historical-nba-replication).

Candidate universe: every moneyline market in the public snapshot epinnock/polymarket-nba (Hugging Face, snapshot
2026-10-08) for game seasons 2023-24 (playoffs), 2024-25 and 2025-26 (regular season, play-in, playoffs).
The 2026-27 games are the existing 351-game dataset (previously evaluated; never described as unseen).

Stages (separate processes so the per-source rate limits run concurrently; all cached and resumable):
  resolve : ESPN scoreboard per date -> home/away, ESPN tip time, season type (preseason / All-Star excluded)
  market  : ESPN play-by-play + complete Polymarket v2 trades (cursor chain) -> trade-only minute panel
            (frozen functions of collect_expanded.py, unchanged); trade-chain completeness recorded per game
  social  : Bluesky standardized queries std1 (frozen collect_expanded.collect_bluesky, unchanged)
Games are processed in one seeded random order (seed 473), so if collection stops early the completed games are a
random subset of every season rather than a selected one.

Raw posts and account data stay in research_extension/data/historical/ (git-ignored). No paid API is used.
    .venv/bin/python code/historical_collect.py resolve
    .venv/bin/python code/historical_collect.py market --workers 6
    .venv/bin/python code/historical_collect.py social --workers 4
"""
import argparse
import json
import re
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

import collect_expanded as ce
from pmsocial import apilog, espn, polymarket  # noqa: E402  (path set by collect_expanded)
from pmsocial.config import ESPN_API, TEAMS  # noqa: E402

EXT = ce.EXT
H = EXT / "data/historical"
HF = Path.home() / "Desktop/ece473-extension/historical/hf_raw/data"
RAW, OUT = H / "raw", H / "processed"
PER_GAME = OUT / "per_game"
CAND = OUT / "candidate_games.csv"
SLUG_RE = re.compile(r"^nba-([a-z]{3})-([a-z]{3})-(\d{4}-\d{2}-\d{2})$")
SEASONS = ["2023-24", "2024-25", "2025-26"]
SEED = 473


def setup(stage):
    for d in (RAW, PER_GAME):
        d.mkdir(parents=True, exist_ok=True)
    ce.RAW = RAW                                   # collect_bluesky / reference caches use this global
    polymarket.RAW, espn.RAW = RAW / "polymarket", RAW / "espn"
    apilog.LOGS = RAW / f"request_logs_{stage}"


ESPN_ALIASES = {"LA Clippers": "lac"}        # ESPN's current display name for the Clippers (same franchise)


def espn_abbr(display_name):
    return ESPN_ALIASES.get(display_name) or next((k for k, v in TEAMS.items() if v[0] == display_name), None)


def find_event_aliased(game):
    """Frozen espn.find_event rule (full team names and home/away) with ESPN's 'LA Clippers' name recognised."""
    date = game.game_date_local.replace("-", "")
    sb = espn._cached(f"scoreboard_{date}.json", f"{ESPN_API}/scoreboard", {"dates": date})
    for ev in sb.get("events", []):
        teams = {c["homeAway"]: espn_abbr(c["team"]["displayName"]) for c in ev["competitions"][0]["competitors"]}
        if teams == {"home": game.home, "away": game.away}:
            return ev
    raise LookupError(f"no ESPN event for {game.slug}")


espn.find_event = find_event_aliased


def nick_to_abbr():
    m = {v[1]: k for k, v in TEAMS.items()}
    m["Blazers"] = "por"
    return m


def scoreboard(date):
    return espn._cached(f"scoreboard_{date.replace('-', '')}.json", f"{ESPN_API}/scoreboard", {"dates": date.replace("-", "")})


def resolve():
    """Candidate table (one row per moneyline market) with ESPN matching; exclusions recorded, never dropped."""
    setup("resolve")
    m = pd.read_parquet(HF / "markets.parquet")
    m = m[(m.market_type == "moneyline") & m.season.isin(SEASONS)].copy()
    n2a = nick_to_abbr()
    rows = []
    for r in m.itertuples():
        outcomes, tokens = list(r.outcomes), list(r.token_ids)
        row = {"condition_id": r.condition_id, "market_id": r.market_id, "event_id": r.event_id, "source_event_slug": r.event_slug,
               "question": r.question, "season": r.season, "volume": r.volume, "hf_trades_coverage": r.trades_coverage,
               "market_created_utc": r.created_at, "hf_game_start_time": r.game_start_time, "exclusion": None}
        if len(outcomes) != 2 or len(tokens) != 2 or any(o not in n2a for o in outcomes):
            row["exclusion"] = f"outcome labels {outcomes} are not two team nicknames"
            rows.append(row)
            continue
        teams = {n2a[o]: t for o, t in zip(outcomes, tokens)}
        mt = SLUG_RE.match(r.event_slug or "")
        if r.game_start_time is not None and not pd.isna(r.game_start_time):
            et_date = pd.Timestamp(r.game_start_time).tz_convert("America/New_York").strftime("%Y-%m-%d")
        else:
            d = re.search(r"(\d{4}-\d{2}-\d{2})", r.event_slug or "")
            et_date = mt.group(3) if mt else (d.group(1) if d else None)
        row.update({"teams": "|".join(sorted(teams)), "game_date_local": mt.group(3) if mt else et_date,
                    "slug_away": mt.group(1) if mt else None, "slug_home": mt.group(2) if mt else None, "_tokens": teams})
        rows.append(row)
    # ESPN resolution by date (the slug/ET date, then +-1 day for play-in markets without a start time)
    out = []
    for row in rows:
        row = dict(row)
        if row["exclusion"] or not row.get("game_date_local"):
            row["exclusion"] = row["exclusion"] or "no game date"
            out.append(row)
            continue
        want = set(row["teams"].split("|"))
        found = None
        # ESPN dates are US Eastern. Some slugs carry the UTC date, so the Eastern date of the scheduled tip is tried
        # first, then the slug date; play-in markets without a start time also try the next day.
        dates = list(dict.fromkeys(d for d in [et_date_of(row), row["game_date_local"]] if d))
        if not row["slug_home"]:
            dates.append((pd.Timestamp(row["game_date_local"]) + pd.Timedelta(days=1)).strftime("%Y-%m-%d"))
        for dt in dates:
            try:
                sb = scoreboard(dt)
            except RuntimeError as e:
                row["exclusion"] = f"ESPN scoreboard failed {dt}: {e}"[:200]
                break
            for ev in sb.get("events", []):
                comp = ev["competitions"][0]
                side = {}
                for cpt in comp["competitors"]:
                    side[cpt["homeAway"]] = espn_abbr(cpt["team"]["displayName"])
                if set(side.values()) == want:
                    found = (dt, ev, side)
                    break
            if found:
                break
        if found is None:
            row["exclusion"] = row["exclusion"] or "no matching ESPN event"
            out.append(row)
            continue
        dt, ev, side = found
        home, away = side["home"], side["away"]
        if row["slug_home"] and (row["slug_home"], row["slug_away"]) != (home, away):
            row["exclusion"] = "slug home/away disagrees with ESPN"
        tok = row.pop("_tokens")
        row.update({"home": home, "away": away, "game_date_local": dt, "slug": f"nba-{away}-{home}-{dt}",
                    "espn_event_id": ev["id"], "espn_start_utc": ev["date"], "season_type": ev.get("season", {}).get("type"),
                    "season_slug": ev.get("season", {}).get("slug"), "token_home": tok[home], "token_away": tok[away],
                    "outcome_home": TEAMS[home][1], "outcome_away": TEAMS[away][1]})
        gst = row["hf_game_start_time"]
        row["game_start_utc"] = pd.Timestamp(gst) if gst is not None and not pd.isna(gst) else pd.Timestamp(ev["date"])
        if row["season_type"] not in (2, 3, 5):
            row["exclusion"] = row["exclusion"] or f"not a regular-season, play-in or playoff game (ESPN season type {row['season_type']})"
        out.append(row)
    c = pd.DataFrame(out).drop(columns=["_tokens"], errors="ignore")
    # E1 per game: Polymarket sometimes re-lists a game as a second event ('-v2'). Data rule (fixed before any trade or
    # social data was collected; unrelated to outcomes): keep the listing with the largest listed volume if all other
    # listings of that game together hold < 1% of its volume; otherwise the game is ambiguous and excluded.
    ok = c.exclusion.isna()
    vol = c.volume.fillna(0)
    for slug, idx in c[ok].groupby("slug").groups.items():
        if len(idx) < 2:
            continue
        top = vol.loc[idx].idxmax()
        rest = [i for i in idx if i != top]
        if vol.loc[rest].sum() < 0.01 * vol.loc[top]:
            c.loc[rest, "exclusion"] = "duplicate re-listing of a game (other listing holds >= 99% of volume)"
        else:
            c.loc[idx, "exclusion"] = "more than one substantive moneyline market for this game"
    c["game_type"] = c.season_type.map({2: "regular", 3: "playoffs", 5: "play-in"})
    c["period"] = np.where(c.season_type.isin([3, 5]), c.season.astype(str) + " postseason", c.season.astype(str) + " regular")
    rng = np.random.default_rng(SEED)
    c["collection_order"] = rng.permutation(len(c))
    c.to_csv(CAND, index=False)
    v = c[c.exclusion.isna()]
    print("candidates", len(c), "| valid", len(v), "\n", v.groupby("period").size().to_string(), "\n",
          c[c.exclusion.notna()].exclusion.str[:60].value_counts().head(12).to_string())


def et_date_of(row):
    g = row.get("hf_game_start_time")
    return None if g is None or pd.isna(g) else pd.Timestamp(g).tz_convert("America/New_York").strftime("%Y-%m-%d")


def games():
    c = pd.read_csv(CAND)
    c = c[c.exclusion.isna()].sort_values("collection_order")
    c["game_start_utc"] = pd.to_datetime(c.game_start_utc, utc=True)
    for col in ("token_home", "token_away"):
        c[col] = c[col].astype(str)
    return c


def trade_chain(game):
    p = polymarket.RAW / f"trades_v2_{game.condition_id}.json"
    if not p.exists():
        return {}
    d = json.loads(p.read_text())
    start, _ = ce.window(game)
    return {"chain_paged_back_to_utc": pd.Timestamp(d["paged_back_to"], unit="s", tz="UTC").isoformat(),
            "chain_reached_market_start": bool(d["complete"]), "n_trades_cached": len(d["trades"]),
            "chain_covers_window_start": bool(d["paged_back_to"] <= int(start.timestamp()))}


def market_one(game):
    d = PER_GAME / game.slug
    sp = d / "status_market.json"
    if sp.exists() and json.loads(sp.read_text()).get("complete"):
        return json.loads(sp.read_text())
    d.mkdir(parents=True, exist_ok=True)
    st = {"slug": game.slug, "complete": False}
    try:
        try:
            plays = espn.plays_table(game)
        except (LookupError, RuntimeError, KeyError) as e:
            st.update(stage="espn", reason=repr(e)[:300]); raise
        start, end = ce.window(game)
        ts = plays.ts.dropna()
        st["espn_inside_window"] = bool(len(ts) and ts.min() >= start and ts.max() < end)
        try:
            tr = ce.game_trades(game)
        except (RuntimeError, KeyError) as e:
            st.update(stage="trades", reason=repr(e)[:300]); raise
        market, checks = ce.market_minutes_trades_only(game, plays, tr)
        st.update(checks)
        st.update(trade_chain(game))
        plays.to_parquet(d / "plays.parquet", index=False)
        tr.to_parquet(d / "trades.parquet", index=False)
        market.to_parquet(d / "market_minute.parquet", index=False)
        st["complete"] = True
    except Exception as e:  # noqa: BLE001 - every failure recorded
        st.setdefault("stage", "unknown")
        st.setdefault("reason", repr(e)[:300])
        st["traceback"] = traceback.format_exc()[-600:]
    sp.write_text(json.dumps(st, default=str, indent=1))
    return st


def social_one(game, cfg):
    d = PER_GAME / game.slug
    sp = d / "status_social.json"
    if sp.exists() and json.loads(sp.read_text()).get("complete"):
        return json.loads(sp.read_text())
    d.mkdir(parents=True, exist_ok=True)
    st = {"slug": game.slug, "complete": False}
    try:
        bs = ce.collect_bluesky(game, cfg)
        bs.to_csv(d / "bsky_windows.csv", index=False)
        st.update(bsky_windows=int(len(bs)), bsky_failed_windows=int((bs.status == "failed").sum()),
                  bsky_truncated_windows=int((bs.status == "truncated").sum()), bsky_posts_raw=int(bs.n_posts.sum()), complete=True)
    except Exception as e:  # noqa: BLE001
        st.update(stage="bluesky", reason=repr(e)[:300], traceback=traceback.format_exc()[-600:])
    sp.write_text(json.dumps(st, default=str, indent=1))
    return st


def market_eligible(st):
    """Frozen E2 and E3 (build_dataset.py) evaluated on a market status record."""
    return bool(st.get("complete") and (st.get("share_plays_with_wallclock") or 0) >= .95 and st.get("espn_inside_window")
                and st.get("trades_wrong_market") == 0 and st.get("trades_unknown_asset") == 0
                and (st.get("in_game_price_observed_share") or 0) >= .80)


def run_social_gated(workers):
    """Bluesky collection only for games that already passed E2/E3 (social data are useless for E3 failures),
    in the fixed random order; follows the market stage until it has finished."""
    import time
    setup("social")
    cfg = json.loads(ce.CONFIG.read_text())
    g = games()
    done, n = set(), 0
    print(f"SOCIAL-GATED {len(g)} candidate games, {workers} workers", flush=True)
    with ThreadPoolExecutor(workers) as ex:
        while True:
            market_finished = (PER_GAME.parent / "market_finished.flag").exists()
            queue = []
            for _, row in g.iterrows():
                if row.slug in done:
                    continue
                sp = PER_GAME / row.slug / "status_market.json"
                if not sp.exists():
                    continue
                st = json.loads(sp.read_text())
                if st.get("complete") is not None and not market_eligible(st):
                    done.add(row.slug)
                    continue
                queue.append(row)
            if not queue and market_finished:
                break
            if not queue:
                time.sleep(20)
                continue
            futs = [ex.submit(social_one, row, cfg) for row in queue[: workers * 6]]
            for f in as_completed(futs):
                st = f.result()
                done.add(st["slug"])
                n += 1
                if n % 25 == 0 or not st.get("complete"):
                    print(f"[{n}] {st['slug']} complete={st.get('complete')} {str(st.get('reason', ''))[:100]}", flush=True)
    print("DONE social", flush=True)


def run(stage, workers):
    setup(stage)
    cfg = json.loads(ce.CONFIG.read_text())
    g = games()
    print(f"{stage.upper()} {len(g)} games, {workers} workers", flush=True)
    done = 0
    with ThreadPoolExecutor(workers) as ex:
        futs = {ex.submit(market_one if stage == "market" else social_one, row, *(() if stage == "market" else (cfg,))): row.slug
                for _, row in g.iterrows()}
        for f in as_completed(futs):
            st = f.result()
            done += 1
            if done % 25 == 0 or not st.get("complete"):
                print(f"[{done}/{len(futs)}] {st['slug']} complete={st.get('complete')} {st.get('stage', '')} "
                      f"{str(st.get('reason', ''))[:100]}", flush=True)
    if stage == "market":
        (PER_GAME.parent / "market_finished.flag").write_text(pd.Timestamp.now(tz="UTC").isoformat())
    print("DONE", stage, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["resolve", "market", "social", "social-gated"])
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    if a.stage == "resolve":
        resolve()
    elif a.stage == "social-gated":
        run_social_gated(a.workers)
    else:
        run(a.stage, a.workers)


if __name__ == "__main__":
    main()
