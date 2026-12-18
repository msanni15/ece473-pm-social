"""Backfill the server upload time (Last-Modified) for injury PDFs downloaded before it was recorded.

    python product/collectors/official/backfill_published.py [--interval 3]

One header-only request (streamed GET, body not read) per PDF lacking a time, same politeness rules as the downloader (single-threaded, spaced,
canary-checked, stop on refusal). Appends to $COURTSIDE_DATA/raw/nba_injury_published.csv.
Run it after injury_download.py finishes, never alongside it, so the request rate never doubles.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from injury_download import BASE, CANARY, PDF_DIR, PUBLISHED, S  # noqa: E402


def head(name: str):
    for attempt in range(4):
        try:
            # HEAD and Range requests are refused by this CDN; a streamed GET reads headers only, then closes
            with S.get(BASE + name + ".pdf", timeout=45, stream=True) as r:
                return r.status_code, r.headers.get("Last-Modified")
        except requests.RequestException:
            time.sleep(10 * (attempt + 1))
    return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=float, default=3.0)
    a = ap.parse_args()
    have = set(pd.read_csv(PUBLISHED, names=["name", "t"]).name) if PUBLISHED.exists() else set()
    todo = [p.stem for p in sorted(PDF_DIR.glob("*.pdf")) if p.stem not in have]
    print(f"{len(todo)} PDFs without an upload time", flush=True)
    if head(CANARY)[0] != 200:
        raise SystemExit("Canary not reachable; not starting.")
    done = 0
    for i, n in enumerate(todo):
        if i and i % 25 == 0 and head(CANARY)[0] != 200:
            raise SystemExit(f"Canary failed after {done} updates; stopping. Rerun later.")
        time.sleep(a.interval)
        code, lm = head(n)
        if code == 200 and lm:
            with open(PUBLISHED, "a") as fh:
                fh.write(f"{n},{pd.Timestamp(lm).tz_convert('UTC').strftime('%Y-%m-%dT%H:%M:%SZ')}\n")
            done += 1
    print(f"done: {done} upload times added")


if __name__ == "__main__":
    main()
