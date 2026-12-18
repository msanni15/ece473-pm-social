"""Download official NBA injury-report PDFs politely, then parse them.

    python product/collectors/official/injury_download.py --seasons 2025-26 --cadence 60 [--interval 3]

The files live at ak-static.cms.nba.com/referee/injury/Injury-Report_<date>_<time>.pdf with no index, so
candidate names are generated for each game day (US Eastern):
  * hourly names   Injury-Report_2024-01-10_05PM.pdf      (2019-20 .. about Nov 2025)
  * 15-minute names Injury-Report_2026-12-16_05_15PM.pdf  (about Dec 2025 onwards)
Both forms are tried for days near the switch. Candidate times run from 11 AM ET on the game day to the
day's last tipoff, every --cadence minutes.

Access safety (learned Dec 17, 2026, when fast probing triggered a block on this laptop):
  * single-threaded, one request every --interval seconds (default 3);
  * the server answers 403 both for "no such file" and for "blocked", so a canary file known to exist is
    re-fetched every 25 requests and at every 403 streak of 20; if the canary fails, the run STOPS;
  * every attempted name is logged to collection_windows (status ok / failed), so nothing is re-requested.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[3]
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
PDF_DIR = DATA / "raw" / "nba_injury_pdf"
LOG = DATA / "collection_windows" / "nba_pdf" / "attempts.csv"
PUBLISHED = DATA / "raw" / "nba_injury_published.csv"  # report name, server Last-Modified (UTC)
BASE = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_"
CANARY = "2021-01-10_05PM"  # verified to exist on Dec 17, 2026
SWITCH = pd.Timestamp("2025-12-01")  # approximate start of 15-minute file names
S = requests.Session()
S.headers["User-Agent"] = "courtside-research/0.1 (university course project)"


class Blocked(RuntimeError):
    pass


class Unreachable(RuntimeError):
    pass


def name_for(ts: pd.Timestamp, fifteen: bool) -> str:
    hh = ts.hour % 12 or 12
    ap = "AM" if ts.hour < 12 else "PM"
    return f"{ts:%Y-%m-%d}_{hh:02d}_{ts.minute:02d}{ap}" if fifteen else f"{ts:%Y-%m-%d}_{hh:02d}{ap}"


def name_time(name: str) -> pd.Timestamp:
    """'2024-01-10_05PM' or '2026-12-16_05_15PM' -> naive US-Eastern timestamp."""
    day, rest = name.split("_", 1)
    ap, hm = rest[-2:], rest[:-2].split("_")
    h, m = int(hm[0]) % 12 + (12 if ap == "PM" else 0), int(hm[1]) if len(hm) > 1 else 0
    return pd.Timestamp(day) + pd.Timedelta(hours=h, minutes=m)


def candidates(games: pd.DataFrame, cadence: int | None) -> list[str]:
    """cadence None = auto: every 15 min in the 15-minute era (near/after SWITCH), hourly before it."""
    out = []
    games = games.assign(tip_et=pd.to_datetime(games.tipoff_utc).dt.tz_convert("America/New_York"))
    for day, g in games.groupby("game_date_local"):
        d = pd.Timestamp(day)
        last = g.tip_et.max().tz_localize(None)
        step = cadence or (15 if d >= SWITCH - pd.Timedelta(days=21) else 60)
        times = pd.date_range(d + pd.Timedelta(hours=11), last, freq=f"{step}min")
        forms = [d >= SWITCH - pd.Timedelta(days=21), d < SWITCH + pd.Timedelta(days=21)]  # (fifteen, hourly)
        for t in times:
            if forms[0]:
                out.append(name_for(t, True))
            if forms[1] and t.minute == 0:
                out.append(name_for(t, False))
    return list(dict.fromkeys(out))


class Client:
    def __init__(self, interval: float):
        self.interval, self.last, self.n, self.streak = interval, 0.0, 0, 0

    def fetch(self, name: str):
        """(body or None, Last-Modified or None). Network errors are retried; after 4 failures the run stops
        (Unreachable) rather than recording the report as missing."""
        for attempt in range(4):
            wait = self.interval - (time.time() - self.last)
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            self.n += 1
            try:
                r = S.get(BASE + name + ".pdf", timeout=45)
            except requests.RequestException:
                time.sleep(10 * (attempt + 1))
                continue
            if r.status_code == 200 and r.content[:4] == b"%PDF":
                return r.content, r.headers.get("Last-Modified")
            return None, None
        raise Unreachable(f"network errors fetching {name}")

    def canary_ok(self) -> bool:
        return self.fetch(CANARY)[0] is not None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seasons", nargs="+", required=True)
    ap.add_argument("--cadence", type=int, default=None, help="minutes between candidate times (default: auto, 15 in the 15-minute era, else 60)")
    ap.add_argument("--interval", type=float, default=3.0, help="seconds between requests")
    ap.add_argument("--max-requests", type=int, default=None)
    ap.add_argument("--oldest-first", action="store_true",
                    help="walk candidates oldest first, so a second process can meet a newest-first run in the middle; "
                         "files already on disk (from either process) are skipped at fetch time")
    a = ap.parse_args()
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    now_et = pd.Timestamp.now(tz="America/New_York").tz_localize(None)
    today = now_et.strftime("%Y-%m-%d")
    games = games[games.season.isin(a.seasons) & (games.game_date_local <= today)]
    # only report times already in the past (20 min grace for publication)
    names = [n for n in candidates(games, a.cadence) if name_time(n) <= now_et - pd.Timedelta(minutes=20)]
    names = sorted(names, reverse=not a.oldest_first)  # newest first unless --oldest-first
    done = set(pd.read_csv(LOG)["query"].str.replace("pdf:", "")) if LOG.exists() else set()
    todo = [n for n in names if n not in done and not (PDF_DIR / f"{n}.pdf").exists()]
    print(f"{len(names)} candidate reports, {len(todo)} not yet attempted; ~{len(todo) * a.interval / 3600:.1f} h", flush=True)
    c = Client(a.interval)
    if not c.canary_ok():
        raise SystemExit("Canary report is not reachable: the server is refusing this machine. Not starting.")
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    rows, found = [], 0
    run_id = "pdf-" + pd.Timestamp.now(tz="UTC").strftime("%Y%m%dT%H%M%SZ")

    def flush():
        if rows:
            pd.DataFrame(rows).to_csv(LOG, mode="a", header=not LOG.exists(), index=False)
            rows.clear()

    try:
        for i, n in enumerate(todo):
            if a.max_requests and c.n >= a.max_requests:
                break
            if i and i % 25 == 0:
                if not c.canary_ok():
                    raise Blocked("canary failed")
                flush()  # results are written only after a canary confirms the server was still answering
                print(f"  {i}/{len(todo)} tried, {found} reports found", flush=True)
            if (PDF_DIR / f"{n}.pdf").exists():  # fetched meanwhile by a parallel run
                continue
            body, last_mod = c.fetch(n)
            t = pd.Timestamp.now(tz="UTC").floor("s")
            now, end = t.strftime("%Y-%m-%dT%H:%M:%SZ"), (t + pd.Timedelta(seconds=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
            if body is None:
                c.streak += 1
                if c.streak % 20 == 0 and not c.canary_ok():
                    raise Blocked("canary failed during a 403 streak")
            else:
                c.streak = 0
                found += 1
                (PDF_DIR / f"{n}.pdf").write_bytes(body)
                if last_mod:  # the server's upload time = when the report became public (sensitivity analysis)
                    with open(PUBLISHED, "a") as fh:
                        fh.write(f"{n},{pd.Timestamp(last_mod).tz_convert('UTC').strftime('%Y-%m-%dT%H:%M:%SZ')}\n")
            # a missing name is logged as 'ok' with 0 items: the request worked and the file does not exist
            # (the canary rules out a block); a found file is 'ok' with 1 item
            if body is None and name_time(n) > now_et - pd.Timedelta(hours=3):
                continue  # a recent report may still be published late: do not record it as missing
            rows.append({"run_id": run_id, "platform": "nba_pdf", "query": f"pdf:{n}",
                         "window_start_utc": now, "window_end_utc": end,
                         "status": "ok", "n_items": int(body is not None)})
    except (Blocked, Unreachable) as e:
        # the requests since the last successful canary may have been refused, so they are not logged
        rows.clear()
        print(f"STOPPED: {e}. The last unverified batch was discarded and will be retried. Try again later.", flush=True)
        raise SystemExit(2)
    if c.canary_ok():
        flush()
    print(f"done: {c.n} requests, {found} reports saved to {PDF_DIR}")


if __name__ == "__main__":
    main()
