"""Official injury reports -> official_events (contract table): one row per player status change.

    python product/ledger/official_events.py [--pdf-dir DIR]

Steps
  1. Parse every PDF (cached per file as CSV next to the parsed-reports folder).
  2. Map each row to game_id (report game date + matchup, e.g. 01/10/2021 + UTA@DET -> nba-uta-det-2021-01-10)
     and team key; match the player name to players.csv (same team, date inside the roster spell; then a
     unique name match on any team; otherwise player_id stays empty).
  3. For each (game, team) walk the reports issued before tipoff in time order:
       * the team's first submitted report for the game -> rows with is_initial_listing = true
         (status_before = not_listed);
       * later, a status that differs from the previous submitted report -> a change event;
       * a listed player missing from a later submitted report -> status_after = not_listed.
     Reports in which the team is "NOT YET SUBMITTED" carry no information for that team and are skipped.
"""
from __future__ import annotations

import argparse
import re
import hashlib
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))
sys.path.insert(0, str(ROOT / "product" / "collectors" / "official"))
sys.path.insert(0, str(ROOT / "product" / "collectors" / "reference"))
sys.path.insert(0, str(ROOT / "src"))
import contract  # noqa: E402
from espn_reference import normalize  # noqa: E402  (same normaliser as players.csv)
from injury_pdf import PARSER_VERSION, parse, tidy_name, tidy_team  # noqa: E402
from pmsocial.config import TEAMS  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
PARSED = DATA / "raw" / "nba_injury_parsed" / f"v{PARSER_VERSION}"  # cache is per parser version
BASE = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_"
FULL_TO_KEY = {v[0].lower(): k for k, v in TEAMS.items()} | {"la clippers": "lac"}
ABBR_FIX = {"gs": "gsw", "no": "nop", "ny": "nyk", "sa": "sas", "uth": "uta", "pho": "phx", "nor": "nop", "brk": "bkn"}


def parsed_reports(pdf_dir: Path) -> pd.DataFrame:
    PARSED.mkdir(parents=True, exist_ok=True)
    frames = []
    for pdf in sorted(pdf_dir.glob("*.pdf")):
        out = PARSED / (pdf.stem + ".csv")
        if out.exists():
            d = pd.read_csv(out, dtype=str)
        else:
            try:
                ts, d = parse(pdf)
            except Exception as e:  # a corrupt file is reported, never silently dropped
                print(f"  parse failed {pdf.name}: {e}")
                continue
            if ts is None:
                print(f"  no report time in {pdf.name}")
                continue
            d["report_ts_utc"] = ts.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
            d["file"] = pdf.stem
            d.to_csv(out, index=False)
        frames.append(d)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def game_id(row) -> str | None:
    try:
        date = pd.Timestamp(row.game_date).strftime("%Y-%m-%d")
        away, home = [ABBR_FIX.get(x.strip().lower(), x.strip().lower()) for x in row.matchup.split("@")]
    except Exception:
        return None
    return f"nba-{away}-{home}-{date}" if away in TEAMS and home in TEAMS else None


SUFFIX = re.compile(r"(jr|sr|ii|iii|iv)$")


def _key(name: str) -> str:
    return normalize(name).replace(" ", "")


def match_players(rep: pd.DataFrame, players: pd.DataFrame) -> pd.Series:
    """Report name -> players.player_id. Fallbacks, in order, each accepted only if it gives exactly one
    player (on the reported team that day when that narrows it down):
      1. full name, spaces removed (modern PDFs drop spaces: McDaniels / Mc Daniels)
      2. surname-first order (report "Yang, Hansen" = ESPN "Yang Hansen")
      3. suffixes ignored on both sides (report "Butler, Jimmy" = ESPN "Jimmy Butler III")
      4. surname alone among players on that team that day (report "Carrington, Carlton" = ESPN
         "Bub Carrington"; "Sarr, Alexandre" = "Alex Sarr")
    """
    players = players.copy()
    players["valid_to"] = players.valid_to.fillna("9999-12-31")
    players["key"] = players.name_normalized.str.replace(" ", "", regex=False)
    players["key_nosfx"] = players.key.str.replace(SUFFIX, "", regex=True)
    players["sur"] = players.name_normalized.str.split().map(
        lambda w: "".join(w[1:]) if len(w) > 1 else "").str.replace(SUFFIX, "", regex=True)
    by = {c: players.groupby(c) for c in ("key", "key_nosfx")}

    def pick(cand, team, day):
        spell = cand[(cand.team == team) & (cand.valid_from <= day) & (cand.valid_to >= day)]
        if spell.player_id.nunique() == 1:
            return spell.player_id.iloc[0]
        ids = cand.player_id.unique()
        return ids[0] if len(ids) == 1 else None

    out = []
    for raw, team, day in zip(rep.player.fillna(""), rep.team_key, rep.date_key):
        if not raw:
            out.append(None); continue
        full = _key(tidy_name(raw))
        rev = _key(raw.replace(",", " "))
        pid = None
        for k, col in ((full, "key"), (rev, "key"), (SUFFIX.sub("", full), "key_nosfx"), (SUFFIX.sub("", rev), "key_nosfx")):
            if k and k in by[col].groups:
                pid = pick(by[col].get_group(k), team, day)
                if pid:
                    break
        if pid is None and "," in raw:
            sur = SUFFIX.sub("", _key(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", raw.split(",")[0])))
            onteam = players[(players.team == team) & (players.valid_from <= day) & (players.valid_to >= day)
                             & ((players.sur == sur) | players.key_nosfx.str.endswith(sur))]
            if sur and onteam.player_id.nunique() == 1:
                pid = onteam.player_id.iloc[0]
        out.append(pid)
    return pd.Series(out, index=rep.index)


def build(rep: pd.DataFrame, games: pd.DataFrame, players: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    rep = rep.copy()
    rep["game_id"] = rep.apply(game_id, axis=1)
    rep["team_key"] = rep.team.fillna("").map(lambda t: FULL_TO_KEY.get(tidy_team(t).lower()))
    rep["date_key"] = pd.to_datetime(rep.game_date, errors="coerce").dt.strftime("%Y-%m-%d")
    rep["not_submitted"] = rep.not_submitted.astype(str).str.lower() == "true"
    stats = {"rows": len(rep), "no_game_id": int(rep.game_id.isna().sum()), "no_team": int(rep.team_key.isna().sum())}
    rep = rep.dropna(subset=["game_id", "team_key"])
    tip = games.set_index("game_id").tipoff_utc
    stats["game_not_in_schedule"] = int((~rep.game_id.isin(tip.index)).sum())
    rep = rep[rep.game_id.isin(tip.index)]
    rep = rep[pd.to_datetime(rep.report_ts_utc) < pd.to_datetime(rep.game_id.map(tip))]  # pre-tipoff reports only
    rep["player_id"] = match_players(rep, players)
    rep["pkey"] = rep.player_id.fillna("name:" + rep.player.fillna("").map(lambda s: tidy_name(s).lower()))
    stats["player_rows_unmatched"] = int((rep.player.notna() & rep.player_id.isna()).sum())
    events = []
    for (gid, team), g in rep.groupby(["game_id", "team_key"]):
        prev: dict | None = None
        for (ts, f), r in g.groupby(["report_ts_utc", "file"], sort=True):
            if r.not_submitted.any() and r.player.isna().all():
                continue
            cur = {k: v for k, v in zip(r.pkey, zip(r.status, r.player, r.player_id, r.reason)) if pd.notna(v[0])}
            initial = prev is None
            keys = set(cur) | (set(prev) if prev else set())
            for k in sorted(keys):
                before = "not_listed" if initial or k not in prev else prev[k][0]
                after = cur[k][0] if k in cur else "not_listed"
                if before == after:
                    continue
                src = cur.get(k) or prev[k]
                events.append({"game_id": gid, "player_id": src[2] if pd.notna(src[2]) else None,
                               "player_name_raw": src[1], "team": team, "status_before": before,
                               "status_after": after, "reason_raw": src[3] if k in cur else None,
                               "report_ts_utc": ts, "source_url": f"{BASE}{f}.pdf", "is_initial_listing": initial})
            prev = cur
    ev = pd.DataFrame(events)
    if len(ev):
        ev.insert(0, "event_id", [hashlib.sha1(f"{r.game_id}|{r.player_id or r.player_name_raw}|{r.status_after}|{r.report_ts_utc}".encode()).hexdigest()[:16]
                                  for r in ev.itertuples()])
        ev = ev.drop_duplicates("event_id")
    stats["events"] = len(ev)
    stats["change_events"] = int((~ev.is_initial_listing).sum()) if len(ev) else 0
    return ev, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", default=str(DATA / "raw" / "nba_injury_pdf"))
    a = ap.parse_args()
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    players = pd.read_csv(DATA / "reference" / "players.csv", dtype=str)
    ev, stats = build(parsed_reports(Path(a.pdf_dir)), games, players)
    errs = contract.validate(ev.astype(object).where(ev.notna(), None), "official_events")
    if errs:
        raise SystemExit("\n".join(errs))
    out = DATA / "official_events" / "official_events.csv.gz"
    out.parent.mkdir(parents=True, exist_ok=True)
    ev.to_csv(out, index=False, compression="gzip")
    print(stats)


if __name__ == "__main__":
    main()
