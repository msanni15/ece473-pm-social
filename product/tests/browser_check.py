"""Real-browser check of the built site (product/app/dist) with headless Chromium.

    python product/tests/browser_check.py [--shots DIR]

For each module and three screen sizes it loads the page, waits for rendering, and fails on:
JavaScript errors, failed same-origin requests other than expected 404s, "undefined"/"NaN"/"[object Object]"
in visible text, horizontal overflow on mobile, or a replay leak (an event visible before its report time, or a
social report labelled confirmed/contradicted before the deciding official report was public).
It also measures load time and saves screenshots (to a private folder by default).
"""
from __future__ import annotations

import argparse
import functools
import http.server
import json
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "app" / "dist"
SIZES = {"desktop": (1440, 900), "tablet": (820, 1180), "mobile": (390, 844)}
BAD_TEXT = ("undefined", "NaN", "[object Object]", "Could not render")


def serve(path: Path):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(path))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def pick_routes(data: Path) -> dict[str, str]:
    """Choose real targets: a game with a ledger, social feed and prices; a feed month; an event."""
    routes = {"home": "#/", "center": "#/games", "feed": "#/feed", "lab": "#/lab", "willplay": "#/willplay", "willplay_team": "#/willplay?status=doubtful&team=bos&season=2025-26"}
    best = None
    for f in (data / "games").glob("*.json"):
        d = json.loads(f.read_text())
        led = [r for r in d.get("ledger", []) if not r["initial_listing"]]
        score = len(led) + 3 * len(d.get("feed", [])) + (5 if (data / "games" / f.stem / "prices.json").exists() else 0)
        if led and (best is None or score > best[0]):
            best = (score, d)
    if best:
        g = best[1]["game"]
        ev = [r for r in best[1]["ledger"] if not r["initial_listing"]][0]
        routes.update(game=f"#/game/{g['game_id']}", center_day=f"#/games?date={g['date']}", event=f"#/event/{ev['event_id']}")
        routes["_replay_event"] = ev
    # a game where a social cluster was public before the report that later confirmed or contradicted it
    for f in (data / "games").glob("*.json"):
        d = json.loads(f.read_text())
        res = [c for c in d.get("feed", []) if c.get("resolved_utc")]
        if not res:
            continue
        first_resolved = min(c["resolved_utc"] for c in res)
        t = datetime.fromisoformat(first_resolved.replace("Z", "+00:00")) - timedelta(minutes=1)
        if any(datetime.fromisoformat(c["knowable_utc"].replace("Z", "+00:00")) <= t for c in d["feed"]):
            routes["_status_game"] = (f"#/game/{d['game']['game_id']}", t.strftime("%Y-%m-%dT%H:%M:%SZ"))
            break
    return routes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shots", default=str(ROOT / "data_private" / "results" / "screenshots"))
    a = ap.parse_args()
    shots = Path(a.shots)
    shots.mkdir(parents=True, exist_ok=True)
    srv, base = serve(DIST)
    routes = pick_routes(DIST / "data" / "v1")
    ev = routes.pop("_replay_event", None)
    status_game = routes.pop("_status_game", None)
    results, bad = [], 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for size, (w, h) in SIZES.items():
            ctx = browser.new_context(viewport={"width": w, "height": h})
            page = ctx.new_page()
            errors, failed = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "404" not in m.text else None)
            page.on("requestfailed", lambda r: failed.append(r.url))
            for name, hash_ in routes.items():
                errors.clear(); failed.clear()
                t0 = time.time()
                page.goto(base + "index.html" + hash_)
                page.wait_for_function("document.querySelector('#view') && !document.querySelector('#view').innerText.startsWith('Loading')", timeout=20000)
                page.wait_for_timeout(250)
                ms = round((time.time() - t0) * 1000)
                text = page.inner_text("#view")
                bad_text = [b for b in BAD_TEXT if b in text]
                overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
                ok = not errors and not failed and not bad_text and not (overflow and size == "mobile") and len(text) > 40
                bad += not ok
                results.append({"size": size, "page": name, "ms": ms, "ok": ok, "errors": errors[:3], "failed": failed[:3],
                                "bad_text": bad_text, "overflow": overflow})
                page.screenshot(path=str(shots / f"{name}_{size}.png"), full_page=(size == "desktop"))
            # interaction: change the team filter and the feed status filter
            if size == "desktop":
                page.goto(base + "index.html#/feed"); page.wait_for_timeout(800)
                n0 = page.locator("tbody tr").count()
                page.select_option("#fs", "official"); page.wait_for_timeout(800)
                n1 = page.locator("tbody tr").count()
                rows_ok = page.evaluate("[...document.querySelectorAll('tbody tr')].every(r => r.innerText.includes('NBA report'))")
                results.append({"size": size, "page": "feed filter (source=official)", "ok": bool(rows_ok) and n1 <= max(n0, 60),
                                "rows_before": n0, "rows_after": n1})
                bad += not rows_ok
            # replay leak: one minute before the event's report it must not be listed on its game page
            if ev:
                k = datetime.fromisoformat(ev["knowable_utc"].replace("Z", "+00:00"))
                t = (k - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
                page.goto(base + f"index.html{routes['game']}?asof={t}"); page.wait_for_timeout(800)
                leak = page.locator(f"a[href*='/event/{ev['event_id']}']").count() > 0
                after = (k + timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
                page.goto(base + f"index.html{routes['game']}?asof={after}"); page.wait_for_timeout(800)
                shown = page.locator(f"a[href*='/event/{ev['event_id']}']").count() > 0
                results.append({"size": size, "page": "replay leak check", "ok": (not leak) and shown, "leak": leak, "shown_after": shown})
                bad += leak or not shown
            # status leak: before any deciding report is public, no cluster may read "Confirmed later" or "Contradicted"
            if status_game:
                page.goto(base + f"index.html{status_game[0]}?asof={status_game[1]}"); page.wait_for_timeout(800)
                txt = page.inner_text("#view")
                leaked = [w for w in ("Confirmed later", "Contradicted", "never confirmed") if w in txt]
                pending = "Not yet official" in txt
                results.append({"size": size, "page": "replay status check", "ok": not leaked and pending, "leaked": leaked,
                                "pending_shown": pending})
                bad += bool(leaked) or not pending
            ctx.close()
        browser.close()
    srv.shutdown()
    for r in results:
        print(f"{r['size']:8} {r['page']:32} {'ok ' if r['ok'] else 'FAIL'} {r.get('ms', ''):>6} "
              f"{'' if r['ok'] else json.dumps({k: v for k, v in r.items() if k not in ('size', 'page', 'ok', 'ms')})}")
    (shots / "browser_check.json").write_text(json.dumps(results, indent=1))
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
