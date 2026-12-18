"""Serve Courtside locally for user-study sessions (no deployment; data never leaves this laptop).

    python product/app/serve_local.py                    # build dist (privacy gate runs) and serve it
    python product/app/serve_local.py --no-build         # serve the existing dist as it is
    python product/app/serve_local.py --day 2025-01-15   # also print each game's replay link (clock at tip-off)

Serves product/app/dist on http://127.0.0.1:8473 (this machine only), with caching off so a rebuilt export
shows up on reload. --day reads $COURTSIDE_DATA/eval/user_study/answer_key_<day>.json only for each game's
id and tip-off time (the clock FACILITATOR_SCRIPT.md uses): it prints no answers.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import os
import sys
import webbrowser
from datetime import datetime
from pathlib import Path

APP = Path(__file__).resolve().parent
DIST = APP / "dist"
STUDY = Path(os.environ.get("COURTSIDE_DATA", APP.parent / "data_private")) / "eval" / "user_study"


class Handler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *args):  # quiet: sessions should not scroll a log
        pass


def replay_links(day: str, port: int) -> list[str]:
    key = STUDY / f"answer_key_{day}.json"
    if not key.exists():
        raise SystemExit(f"No study kit for {day} ({key} missing): run eval/user_study/make_study_kit.py first.")
    out = []
    for g in json.loads(key.read_text()):
        tip = datetime.fromisoformat(str(g["tipoff_utc"]).replace("Z", "+00:00"))
        out.append(f"{g['game_id']}  tip-off {tip:%Y-%m-%d %H:%M} UTC  "
                   f"http://127.0.0.1:{port}/#/game/{g['game_id']}?asof={tip:%Y-%m-%dT%H:%M:00Z}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8473)
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--day", help="study day (YYYY-MM-DD) to print replay links for")
    a = ap.parse_args()
    if not a.no_build:
        sys.path.insert(0, str(APP))
        import build_site
        build_site.main()
    if not (DIST / "index.html").exists():
        raise SystemExit("No dist: run without --no-build.")
    meta = json.loads((DIST / "data" / "v1" / "meta.json").read_text())
    print(f"Data built {meta.get('generated_utc')} | frozen={meta.get('frozen')} | reddit through {meta.get('data_through_utc', {}).get('reddit')}")
    if a.day:
        print("\n".join(replay_links(a.day, a.port)))
    url = f"http://127.0.0.1:{a.port}/"
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), functools.partial(Handler, directory=str(DIST)))
    print(f"Serving {DIST} at {url}  (Ctrl+C to stop)")
    if not a.no_open:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
