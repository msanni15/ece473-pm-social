"""Assemble the deployable static site: product/app/web (code) + product/app/site/data/v1 (exported data).

    python product/app/export_v1.py          # build data/v1 from $COURTSIDE_DATA
    python product/app/export_will_play.py   # add stats/will_play.json (run after export_v1, which clears data/v1)
    python product/app/build_site.py         # -> product/app/dist/ (git-ignored), then deploy that folder

Privacy gate (the build fails rather than publishing):
- no wallet addresses (0x + 40 hex) or transaction hashes (0x + 64 hex);
- no author identifiers or handles, no full post text (keys author_id, author_handle, _text, text);
- excerpts at most 280 characters;
- confirmatory seasons: no price series or reaction values before the spec is frozen.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

APP = Path(__file__).resolve().parent
WEB, DATA, DIST = APP / "web", APP / "site" / "data" / "v1", APP / "dist"
sys.path.insert(0, str(APP))

WALLET = re.compile(r"0x[0-9a-fA-F]{40}(?![0-9a-fA-F])|0x[0-9a-fA-F]{64}")
BANNED_KEYS = {"author_id", "author_handle", "_text", "text", "wallet", "tx_hash", "proxy_wallet"}


def scan(obj, path, errs, locked_seasons, frozen):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in BANNED_KEYS:
                errs.append(f"{path}: private key '{k}'")
            if k == "excerpt" and isinstance(v, str) and len(v) > 280:
                errs.append(f"{path}: excerpt longer than 280 characters")
            scan(v, path, errs, locked_seasons, frozen)
        if not frozen and obj.get("season") in locked_seasons:
            rx = obj.get("reaction")
            if isinstance(rx, dict) and (rx.get("pre") or rx.get("post")):
                errs.append(f"{path}: confirmatory reaction values before freeze")
    elif isinstance(obj, list):
        for v in obj:
            scan(v, path, errs, locked_seasons, frozen)
    elif isinstance(obj, str) and WALLET.search(obj):
        errs.append(f"{path}: wallet-like string")


def check(data_dir: Path) -> list[str]:
    meta = json.loads((data_dir / "meta.json").read_text())
    locked, frozen = set(meta.get("confirmatory_seasons", [])), bool(meta.get("frozen"))
    games = {}
    for s in locked:
        f = data_dir / "seasons" / s / "games.json"
        if f.exists():
            games.update({g["game_id"]: s for g in json.loads(f.read_text())})
    errs: list[str] = []
    for f in data_dir.rglob("*.json"):
        rel = str(f.relative_to(data_dir))
        obj = json.loads(f.read_text())
        scan(obj, rel, errs, locked, frozen)
        if not frozen and rel.startswith("games/") and rel.endswith("/prices.json") and obj.get("series") \
                and games.get(obj.get("game_id")):
            errs.append(f"{rel}: confirmatory price series before freeze")
    return errs


def main():
    if not (DATA / "meta.json").exists():
        raise SystemExit("No export found: run product/app/export_v1.py first.")
    errs = check(DATA)
    if errs:
        print("\n".join(errs[:30]))
        raise SystemExit(f"Privacy gate failed: {len(errs)} problem(s). Nothing was built.")
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(WEB, DIST)
    shutil.copytree(DATA, DIST / "data" / "v1")
    (DIST / "vercel.json").write_text(json.dumps({
        "cleanUrls": True,
        "headers": [{"source": "/data/(.*)", "headers": [{"key": "Cache-Control", "value": "public, max-age=300"}]},
                    {"source": "/(.*)", "headers": [{"key": "X-Content-Type-Options", "value": "nosniff"},
                                                    {"key": "Referrer-Policy", "value": "no-referrer"}]}]}, indent=2))
    n = sum(1 for _ in DIST.rglob("*") if _.is_file())
    size = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file()) / 1e6
    print(f"dist: {n} files, {size:.1f} MB, privacy gate passed -> {DIST}")


if __name__ == "__main__":
    main()
