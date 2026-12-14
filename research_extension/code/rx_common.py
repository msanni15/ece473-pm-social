"""Shared data loading for the research extension.

Builds one in-game minute panel per cohort from the project's existing processed
files (never modified), using the corrected exact game boundaries of the final
replication: a forecast cutoff (end of minute t) must be after ESPN's first play
and no later than ESPN's final play.

Cohorts (strictly chronological):
    pilot  8 games, Oct 21-26   (development; inspected repeatedly)
    oct24  24 games, Oct 28-30  (first extension; inspected)
    nov34  34 games, Nov 1-10   (replication test; inspected -> used here as validation)
    fresh  new games, Nov 11-Dec 12 (collected by this extension; confirmatory)

Post timing. The original pipeline bins a post at sort_at = min(created_at,
indexed_at). created_at is set by the posting client, and a post cannot be
found before Bluesky indexes it, so the extension's primary convention is
observable_at = max(created_at, indexed_at). Posts are only counted in minute t if
observable_at falls inside or before minute t.
"""
from __future__ import annotations

import glob
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
EXT = ROOT / "research_extension"
sys.path.insert(0, str(ROOT / "src"))
from pmsocial.config import TEAMS  # noqa: E402
from pmsocial.ingame import logit  # noqa: E402

P = ROOT / "data/processed"
RAWD = ROOT / "data/raw"
SEED = 473
COHORT_ORDER = ["pilot", "oct24", "nov34", "fresh"]

COHORTS = {
    "pilot": dict(dir=P, market="ingame_market_minute.parquet", checks="ingame_market_checks.csv",
                  social="ingame_bluesky_minute.parquet", posts="ingame_bluesky_posts.parquet",
                  events="ingame_events.parquet", games="markets.csv",
                  raw=[RAWD / "bluesky_ingame"]),
    "oct24": dict(dir=P / "final_social", market="market_minute.parquet", checks="collection_checks.csv",
                  social="bluesky_minute.parquet", posts="bluesky_posts.parquet",
                  events="events.parquet", games="selected_games.csv",
                  raw=[RAWD / "final_social/bluesky"]),
    "nov34": dict(dir=P / "final_replication", market="market_minute.parquet", checks="collection_checks.csv",
                  social="bluesky_minute.parquet", posts="bluesky_posts.parquet",
                  events="events.parquet", games="selected_games.csv",
                  raw=[RAWD / "final_social/bluesky"]),
    "fresh": dict(dir=EXT / "data/processed/fresh_holdout", market="market_minute.parquet",
                  checks="collection_checks.csv", social="bluesky_minute.parquet",
                  posts="bluesky_posts.parquet", events="events.parquet", games="selected_games.csv",
                  raw=[EXT / "data/raw/fresh_holdout/bluesky"]),
}


def utc(x):
    return pd.to_datetime(x, utc=True, errors="coerce", format="ISO8601").astype("datetime64[ns, UTC]")


def cohort_available(name):
    c = COHORTS[name]
    return (c["dir"] / c["market"]).exists() and (c["dir"] / c["social"]).exists()


@lru_cache(maxsize=None)
def games(name) -> pd.DataFrame:
    c = COHORTS[name]
    g = pd.read_csv(c["dir"] / c["games"])
    if "selected" in g.columns:
        g = g[g.selected.astype(str).str.lower() == "true"]
    g["game_start_utc"] = utc(g.game_start_utc)
    checks = pd.read_csv(c["dir"] / c["checks"])
    if "status" in checks.columns:
        checks = checks[checks.status == "collected"]
    checks = checks.dropna(subset=["tip_utc", "final_play_utc"])
    g = g.merge(checks[["slug", "tip_utc", "final_play_utc", "final_score"]], on="slug", how="inner")
    g["tip_utc"], g["final_play_utc"] = utc(g.tip_utc), utc(g.final_play_utc)
    g["cohort"] = name
    return g.sort_values(["game_start_utc", "slug"]).reset_index(drop=True)


@lru_cache(maxsize=None)
def events(name) -> pd.DataFrame:
    c = COHORTS[name]
    e = pd.read_parquet(c["dir"] / c["events"])
    e["ts"] = utc(e.ts)
    return e[e.slug.isin(games(name).slug)].reset_index(drop=True)


# --------------------------------------------------------------------------- posts
def _raw_index(name) -> pd.DataFrame:
    """Author / structure fields from the cached raw search payloads (one row per slug, side, uri)."""
    rows = []
    slugs = set(games(name).slug)
    for d in COHORTS[name]["raw"]:
        for f in glob.glob(str(d / "nba-*.json")):
            w = json.loads(Path(f).read_text())
            if w.get("slug") not in slugs or w.get("status") != "ok":
                continue
            for p in w["posts"]:
                rec, au = p.get("record", {}), p.get("author", {})
                embed = rec.get("embed") or {}
                etype = embed.get("$type", "")
                rows.append({
                    "slug": w["slug"], "side": w["side"], "uri": p["uri"],
                    "author_did": au.get("did"), "handle": (au.get("handle") or "").lower(),
                    "display_name": au.get("displayName") or "",
                    "author_created": au.get("createdAt"),
                    "is_reply": "reply" in rec,
                    "is_quote": "record" in etype,
                    "has_external_link": "external" in etype or bool(re.search(r"https?://", rec.get("text", ""))),
                    "has_media": ("images" in etype) or ("video" in etype),
                    "langs": ",".join(rec.get("langs") or []),
                    # Engagement is as of retrieval (weeks later): retrospective only, never a predictor.
                    "retro_likes": p.get("likeCount", 0), "retro_reposts": p.get("repostCount", 0),
                })
    out = pd.DataFrame(rows).drop_duplicates(["slug", "side", "uri"])
    out["author_created"] = utc(out.author_created)
    return out


@lru_cache(maxsize=None)
def posts(name) -> pd.DataFrame:
    c = COHORTS[name]
    p = pd.read_parquet(c["dir"] / c["posts"])
    p = p[p.slug.isin(games(name).slug)].copy()
    for col in ("created_at", "indexed_at", "sort_at"):
        p[col] = utc(p[col])
    p["observable_at"] = p[["created_at", "indexed_at"]].max(axis=1)
    raw = _raw_index(name)
    p = p.merge(raw, on=["slug", "side", "uri"], how="left", validate="one_to_one")
    g = games(name).set_index("slug")
    p["tip_utc"] = p.slug.map(g.tip_utc)
    p["cohort"] = name
    return p.reset_index(drop=True)


# --------------------------------------------------------------------------- market panel
@lru_cache(maxsize=None)
def market_panel(name) -> pd.DataFrame:
    """Full 330-minute grid per game, exact in-game flag, Bluesky coverage flag."""
    c = COHORTS[name]
    g = games(name)
    m = pd.read_parquet(c["dir"] / c["market"])
    m = m[m.slug.isin(g.slug)].copy()
    m["minute"] = utc(m.minute)
    s = pd.read_parquet(c["dir"] / c["social"])[["slug", "minute", "bsky_ok", "posts_home", "posts_away",
                                                  "abn_home", "abn_away", "imbalance", "injury_home",
                                                  "injury_away"]]
    s["minute"] = utc(s.minute)
    m = m.merge(s, on=["slug", "minute"], how="left", validate="one_to_one")
    gi = g.set_index("slug")
    tip, final = m.slug.map(gi.tip_utc), m.slug.map(gi.final_play_utc)
    cutoff = m.minute + pd.Timedelta(minutes=1)
    m["in_game"] = (cutoff > tip) & (cutoff <= final)
    m["pregame"] = cutoff <= tip
    m["home_win"] = m.slug.map(_home_win(name))
    m["cohort"] = name
    m["game_date"] = m.slug.map(gi.game_date_local)
    m["game_start_utc"] = m.slug.map(gi.game_start_utc)
    return m.sort_values(["slug", "minute"]).reset_index(drop=True)


def _home_win(name):
    e = events(name).sort_values(["slug", "ts"], kind="stable")
    last = e.groupby("slug")[["score_home", "score_away"]].last()
    return (last.score_home > last.score_away).astype(float)


def team_aliases(abbr):
    full, nick, _ = TEAMS[abbr]
    city = full[: -len(nick)].strip()
    names = {nick.lower(), full.lower(), abbr.upper()}
    if city and city not in ("Los Angeles", "New York"):
        names.add(city.lower())
    extra = {"phi": ["sixers"], "okc": ["okc"], "lal": ["la lakers"], "lac": ["la clippers"],
             "gsw": ["dubs"], "min": ["wolves", "twolves"], "por": ["blazers"], "nyk": ["knicks"],
             "cle": ["cavs"], "dal": ["mavs"], "sas": ["spurs"], "nop": ["pels"]}
    names.update(extra.get(abbr, []))
    return names


def mentions(text, abbr):
    t = text or ""
    for a in team_aliases(abbr):
        if a.isupper():
            if re.search(rf"\b{a}\b", t):
                return True
        elif re.search(rf"\b{re.escape(a)}\b", t.lower()):
            return True
    return False
