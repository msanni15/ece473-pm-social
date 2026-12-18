"""Courtside data contract: the one source of truth for every table exchanged between collectors.

Both halves of the team build against these schemas. A file is accepted into the ledger only if
`validate(df, table)` returns no errors. Change a schema only by agreement, bump CONTRACT_VERSION,
and update product/fixtures and CONTRACT.md in the same commit.

Conventions (all tables):
  * Files are UTF-8 CSV (gzip allowed) with a header row, one table per file.
  * Every *_utc column is ISO-8601 UTC with an explicit offset, e.g. 2025-11-03T23:12:05Z.
  * game_id = "nba-{away}-{home}-{YYYY-MM-DD}" (lower-case team keys as in src/pmsocial/config.py
    TEAMS, local game date) -- the same form as Polymarket NBA slugs.
  * Empty cell = unknown / not applicable. Never write 0 for a count you failed to collect.
  * Multi-valued cells are pipe-separated ("a|b").
"""
from __future__ import annotations

import re

import pandas as pd

CONTRACT_VERSION = "1.1.0"  # 1.1.0: official_events.is_initial_listing

TEAMS = {"atl", "bos", "bkn", "cha", "chi", "cle", "dal", "den", "det", "gsw", "hou", "ind", "lac", "lal",
         "mem", "mia", "mil", "min", "nop", "nyk", "okc", "orl", "phi", "phx", "por", "sac", "sas", "tor",
         "uta", "was"}
GAME_ID = re.compile(r"^nba-[a-z]{3}-[a-z]{3}-\d{4}-\d{2}-\d{2}$")
SEASON = re.compile(r"^\d{4}-\d{2}$")
STATUS = {"out", "doubtful", "questionable", "probable", "available", "not_listed"}

# column -> (kind, required, allowed values or None)
#   kinds: str, int, float, prob, bool, utc, date, game_id, season, team, enum
SCHEMAS: dict[str, dict[str, tuple]] = {
    # ---- reference tables (Alicia) ------------------------------------------------------------
    "games": {
        "game_id": ("game_id", True, None),
        "season": ("season", True, None),
        "game_date_local": ("date", True, None),
        "away": ("team", True, None),
        "home": ("team", True, None),
        "tipoff_utc": ("utc", True, None),
        "phase": ("enum", True, {"regular", "playin", "playoffs", "cup_final"}),
        "espn_event_id": ("str", False, None),
        "polymarket_condition_id": ("str", False, None),
        "kalshi_event_ticker": ("str", False, None),
    },
    "players": {
        "player_id": ("str", True, None),          # "espn:<id>"
        "name": ("str", True, None),
        "name_normalized": ("str", True, None),    # lower-case ASCII, punctuation removed
        "aliases": ("str", False, None),           # pipe-separated, e.g. "shai|sga"
        "team": ("team", True, None),
        "valid_from": ("date", True, None),        # roster spell start
        "valid_to": ("date", False, None),         # empty = still on roster
    },
    # ---- official layer (Alicia) --------------------------------------------------------------
    "official_events": {
        "event_id": ("str", True, None),           # sha1 of game_id|player_id|status_after|report_ts_utc
        "game_id": ("game_id", True, None),
        "player_id": ("str", False, None),         # empty if the name could not be matched
        "player_name_raw": ("str", True, None),
        "team": ("team", True, None),
        "status_before": ("enum", True, STATUS),
        "status_after": ("enum", True, STATUS),
        "reason_raw": ("str", False, None),
        "report_ts_utc": ("utc", True, None),      # the report's own timestamp (when it was due)
        "source_url": ("str", True, None),
        "is_initial_listing": ("bool", True, None),  # the team's first report for this game, not a change
    },
    # ---- social layer (Misimi) ----------------------------------------------------------------
    "social_posts": {
        "post_id": ("str", True, None),            # "<platform>:<native id>"
        "platform": ("enum", True, {"bluesky", "reddit", "mastodon"}),
        "url": ("str", True, None),
        "author_id": ("str", True, None),
        "author_handle": ("str", False, None),
        "created_utc": ("utc", True, None),        # author-claimed time
        "observable_utc": ("utc", True, None),     # earliest time we can show it was public (Bluesky indexedAt,
                                                   # Reddit created_utc, Mastodon created_at); used for all timing
        "retrieved_utc": ("utc", True, None),
        "text_excerpt": ("str", False, None),      # <= 280 chars; full text stays in private raw files only
        "text_sha256": ("str", True, None),
        "query": ("str", True, None),
        "query_type": ("enum", True, {"player", "team", "game_thread", "subreddit_listing", "hashtag"}),
        "game_id": ("game_id", False, None),
        "team": ("team", False, None),
        "player_ids": ("str", False, None),        # pipe-separated players.player_id mentioned
        "relevance_pass": ("bool", True, None),
        "relevance_rule": ("str", True, None),     # e.g. "rx_relevance@2370b48+player_v1"
        "availability_claim": ("enum", True, STATUS | {"none"}),
        "claim_player_id": ("str", False, None),
        "near_duplicate": ("bool", True, None),
        "duplicate_of": ("str", False, None),      # post_id of the first post in the duplicate group
        "cluster_id": ("str", False, None),        # same-information cluster (repeats of one news item)
        "run_id": ("str", True, None),
    },
    "collection_windows": {                         # one row per query window: proves what was searched
        "run_id": ("str", True, None),
        "platform": ("enum", True, {"bluesky", "reddit", "mastodon", "kalshi", "polymarket", "nba_pdf"}),
        "query": ("str", True, None),
        "window_start_utc": ("utc", True, None),
        "window_end_utc": ("utc", True, None),
        "status": ("enum", True, {"ok", "truncated", "failed"}),
        "n_items": ("int", False, None),           # MUST be empty when status == failed
    },
    # ---- market layer (Alicia: polymarket, Misimi: kalshi) ------------------------------------
    "market_prices": {
        "venue": ("enum", True, {"polymarket", "kalshi"}),
        "game_id": ("game_id", True, None),
        "market_id": ("str", True, None),          # condition_id or Kalshi market ticker
        "outcome_team": ("team", True, None),      # price is P(outcome_team wins)
        "ts_utc": ("utc", True, None),
        "price": ("prob", True, None),
        "bid": ("prob", False, None),
        "ask": ("prob", False, None),
        "volume": ("float", False, None),
        "source": ("enum", True, {"trade", "trade_minute_end", "midpoint", "price_history", "candle_close"}),
    },
    "trades": {
        "venue": ("enum", True, {"polymarket", "kalshi"}),
        "game_id": ("game_id", True, None),
        "market_id": ("str", True, None),
        "token_id": ("str", False, None),
        "outcome_team": ("team", True, None),
        "ts_utc": ("utc", True, None),
        "side": ("enum", True, {"BUY", "SELL"}),   # taker side
        "price": ("prob", True, None),
        "size": ("float", True, None),
        "wallet": ("str", False, None),            # Polymarket proxy_wallet; private, never published raw
        "tx_hash": ("str", False, None),
    },
}

KEYS = {
    "games": ["game_id"], "players": ["player_id", "team", "valid_from"], "official_events": ["event_id"],
    "social_posts": ["post_id", "query"], "collection_windows": ["run_id", "platform", "query", "window_start_utc"],
    "market_prices": ["venue", "market_id", "outcome_team", "ts_utc", "source"],
    "trades": ["venue", "market_id", "tx_hash", "token_id", "side", "size", "price", "ts_utc"],
}

_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|\+00:00)$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _bad(series: pd.Series, kind: str, allowed) -> pd.Series:
    s = series.astype(str)
    if kind == "str":
        return pd.Series(False, index=series.index)
    if kind == "int":
        return ~s.str.fullmatch(r"-?\d+(\.0)?")
    if kind in ("float", "prob"):
        v = pd.to_numeric(series, errors="coerce")
        bad = v.isna()
        if kind == "prob":
            bad |= (v < 0) | (v > 1)
        return bad
    if kind == "bool":
        return ~s.str.lower().isin({"true", "false", "1", "0"})
    if kind == "utc":
        return ~s.str.fullmatch(_UTC)
    if kind == "date":
        return ~s.str.fullmatch(_DATE)
    if kind == "game_id":
        bad = ~s.str.fullmatch(GAME_ID)
        parts = s.str.split("-")
        return bad | ~parts.str[1].isin(TEAMS) | ~parts.str[2].isin(TEAMS)
    if kind == "season":
        return ~s.str.fullmatch(SEASON)
    if kind == "team":
        return ~s.isin(TEAMS)
    if kind == "enum":
        return ~s.isin(allowed)
    raise ValueError(kind)


def validate(df: pd.DataFrame, table: str) -> list[str]:
    """Return a list of human-readable errors; empty list = file accepted."""
    schema = SCHEMAS[table]
    errs = []
    missing = [c for c in schema if c not in df.columns]
    extra = [c for c in df.columns if c not in schema]
    if missing:
        errs.append(f"{table}: missing columns {missing}")
    if extra:
        errs.append(f"{table}: unexpected columns {extra} (add them to the contract first)")
    for col, (kind, required, allowed) in schema.items():
        if col not in df.columns:
            continue
        present = df[col].notna() & (df[col].astype(str) != "")
        if required and (~present).any():
            errs.append(f"{table}.{col}: {int((~present).sum())} empty values in a required column")
        bad = _bad(df.loc[present, col], kind, allowed)
        if bad.any():
            ex = df.loc[present, col][bad].astype(str).head(3).tolist()
            errs.append(f"{table}.{col}: {int(bad.sum())} values are not {kind}{' in ' + str(sorted(allowed)) if allowed else ''}; e.g. {ex}")
    if not missing and len(df):
        dup = df.duplicated(KEYS[table])
        if dup.any():
            errs.append(f"{table}: {int(dup.sum())} duplicate rows on key {KEYS[table]}")
    # table-specific rules
    if table == "collection_windows" and not missing:
        failed_with_count = (df.status == "failed") & df.n_items.notna() & (df.n_items.astype(str) != "")
        if failed_with_count.any():
            errs.append("collection_windows: failed windows must have empty n_items (missing is not zero)")
        if (pd.to_datetime(df.window_end_utc, utc=True) <= pd.to_datetime(df.window_start_utc, utc=True)).any():
            errs.append("collection_windows: window_end_utc must be after window_start_utc")
    if table == "social_posts" and not missing:
        if (df.text_excerpt.dropna().astype(str).str.len() > 280).any():
            errs.append("social_posts.text_excerpt: longer than 280 characters")
        early = pd.to_datetime(df.observable_utc, utc=True, errors="coerce") > pd.to_datetime(df.retrieved_utc, utc=True, errors="coerce")
        if early.any():
            errs.append("social_posts: observable_utc after retrieved_utc")
    if table == "market_prices" and not missing:
        b = pd.to_numeric(df.bid, errors="coerce"); a = pd.to_numeric(df.ask, errors="coerce")
        if ((b > a) & b.notna() & a.notna()).any():
            errs.append("market_prices: bid above ask")
    if table == "games" and not missing:
        if (df.away == df.home).any():
            errs.append("games: away == home")
    return errs


def read(path, table: str) -> pd.DataFrame:
    """Read a contract file as strings (no type guessing) and validate it; raise on errors."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
    errs = validate(df, table)
    if errs:
        raise ValueError(f"{path} failed the {table} contract:\n  " + "\n  ".join(errs))
    return df
