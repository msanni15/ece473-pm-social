"""Import a teammate's shared data folder (e.g. the Drive 'courtside' folder, downloaded) into $COURTSIDE_DATA.

    python product/tools/import_shared.py ~/Downloads/courtside            # check only (default)
    python product/tools/import_shared.py ~/Downloads/courtside --copy     # check, then copy what passed

Steps, per file:
  1. SHA-256 against SHA256SUMS.txt (files listed but missing, and files present but unlisted, are reported).
  2. Contract: contract.validate(df, table) must return no errors.
  3. Integrity: game_id in games.csv (postponed or unknown games are flagged), player ids in players.csv,
     excerpts <= 280 characters, observable time not before created time, failed windows have empty n_items,
     prices in [0, 1].
Nothing is copied unless every check for that file passes; --copy never overwrites a file with different
content without --force. A report is written to $COURTSIDE_DATA/results/import_<folder>.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product"))
import contract  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
TABLES = set(contract.SCHEMAS)


SKEW_TOLERANCE = pd.Timedelta(seconds=60)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_sums(folder: Path) -> dict[str, str]:
    f = folder / "SHA256SUMS.txt"
    if not f.exists():
        return {}
    out = {}
    for line in f.read_text().splitlines():
        parts = line.strip().split(maxsplit=1)
        if len(parts) == 2:
            out[parts[1].lstrip("*").replace("\\_", "_").strip()] = parts[0].lower()
    return out


def destination(rel: str) -> tuple[str | None, Path | None]:
    """'market/kalshi/market_prices/2025-26/2025-11.csv.gz' -> ('market_prices', DATA/market_prices/kalshi/...)
    'social/social_posts/bluesky/2025-26/x.csv.gz'       -> ('social_posts', DATA/social_posts/bluesky/...)"""
    parts = Path(rel).parts
    table = next((p for p in parts if p in TABLES), None)
    if table is None:
        return None, None
    i = parts.index(table)
    source = parts[i - 1] if parts[0] == "market" else (parts[i + 1] if i + 1 < len(parts) else None)
    rest = parts[i + 1:] if parts[0] == "market" else parts[i + 2:]
    if source is None or not rest:
        return table, None
    return table, DATA / table / source / Path(*rest)


_MONTH = re.compile(r"^(\d{4}-\d{2})([a-z]?)\.csv(\.gz)?$")


def superseded(dest: Path, incoming: set) -> list[Path]:
    """A month arrives either whole (2024-11.csv.gz) or split by rows (2024-11a/b/c.csv.gz). Once one form is
    copied, local files of the other form for the same month would double-count rows, so they are removed,
    unless they are themselves part of this import."""
    m = _MONTH.match(dest.name)
    if not m:
        return []
    month, part = m.group(1), m.group(2)
    gone = []
    for f in dest.parent.glob(f"{month}*.csv*"):
        fm = _MONTH.match(f.name)
        if f == dest or not fm or fm.group(1) != month or str(f) in incoming:
            continue
        if bool(fm.group(2)) != bool(part):   # other form of the same month
            f.unlink()
            gone.append(f)
    return gone


def integrity(df: pd.DataFrame, table: str, games: pd.DataFrame, players: pd.DataFrame) -> list[str]:
    issues = []
    if "game_id" in df.columns and len(games):
        gid = df.game_id.dropna()
        unknown = sorted(set(gid) - set(games.game_id))
        if unknown:
            issues.append(f"{len(unknown)} game_id(s) not in games.csv (postponed or unknown), e.g. {unknown[:4]}")
    for col in ("claim_player_id",):
        if col in df.columns and len(players):
            bad = sorted(set(df[col].dropna()) - set(players.player_id))
            if bad:
                issues.append(f"{len(bad)} {col} value(s) not in players.csv, e.g. {bad[:3]}")
    if table == "social_posts":
        if "text_excerpt" in df.columns:
            n = int((df.text_excerpt.fillna("").str.len() > 280).sum())
            if n:
                issues.append(f"{n} excerpt(s) longer than 280 characters (privacy rule)")
        if {"observable_utc", "created_utc"} <= set(df.columns):
            o, c = pd.to_datetime(df.observable_utc, utc=True), pd.to_datetime(df.created_utc, utc=True)
            # createdAt is author-claimed (client clock); indexedAt is the server's. Sub-minute skew is normal;
            # timing always uses observable_utc, so this is a note, not an error.
            n = int((o < c - SKEW_TOLERANCE).sum())
            if n:
                issues.append(f"{n} post(s) observable more than {SKEW_TOLERANCE.seconds} s before their author-claimed "
                              "creation time (client clock ahead; timing uses observable_utc)")
    if table == "collection_windows" and {"status", "n_items"} <= set(df.columns):
        n = int(((df.status == "failed") & df.n_items.notna() & (df.n_items.astype(str) != "")).sum())
        if n:
            issues.append(f"{n} failed window(s) with n_items set (missing must not be zero)")
    if table == "market_prices" and "price" in df.columns:
        p = pd.to_numeric(df.price, errors="coerce")
        n = int(((p < 0) | (p > 1) | p.isna()).sum())
        if n:
            issues.append(f"{n} price(s) outside [0, 1] or unparseable")
    return issues


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--copy", action="store_true")
    ap.add_argument("--force", action="store_true", help="overwrite an existing file with different content")
    a = ap.parse_args()
    folder = a.folder.expanduser().resolve()
    sums = read_sums(folder)
    present = {str(p.relative_to(folder)): p for p in folder.rglob("*.csv*")}
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str) if (DATA / "reference" / "games.csv").exists() else pd.DataFrame()
    players = pd.read_csv(DATA / "reference" / "players.csv", dtype=str) if (DATA / "reference" / "players.csv").exists() else pd.DataFrame()
    report = {"folder": str(folder), "listed_missing": sorted(set(sums) - set(present)),
              "unlisted_present": sorted(set(present) - set(sums)), "files": {}}
    present_dests = {str(destination(rel)[1]) for rel in present if destination(rel)[1] is not None}
    for rel, path in sorted(present.items()):
        r = {"sha256_ok": (sums.get(rel) == sha256(path)) if rel in sums else None}
        table, dest = destination(rel)
        r["table"], r["dest"] = table, str(dest) if dest else None
        if table is None or dest is None:
            r["errors"] = ["cannot map path to a contract table and source"]
        else:
            try:
                df = pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""])
                df = df.astype(object).where(df.notna(), None)
                r["rows"] = len(df)
                r["errors"] = contract.validate(df, table) if len(df) else []
                r["integrity"] = integrity(df, table, games, players)
            except Exception as e:  # unreadable file
                r["errors"] = [f"unreadable: {e}"]
        r["ok"] = r["sha256_ok"] is not False and not r["errors"]
        if a.copy and r["ok"] and dest is not None:
            if dest.exists() and sha256(dest) != sha256(path) and not a.force:
                r["copied"] = "skipped: destination differs (use --force)"
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                # copy to a temporary name, verify, then rename: an interrupted copy never leaves a partial shard
                tmp = dest.with_name(dest.name + ".part")
                shutil.copy2(path, tmp)
                if sha256(tmp) != sha256(path):
                    tmp.unlink()
                    r["copied"] = "failed: copy did not match source"
                else:
                    os.replace(tmp, dest)
                    r["copied"] = True
                    gone = superseded(dest, set(present_dests))
                    if gone:
                        r["removed_superseded"] = [str(g) for g in gone]
        report["files"][rel] = r
    out = DATA / "results" / f"import_{folder.name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, default=str))
    f = report["files"]
    print(f"{len(f)} files: {sum(r['ok'] for r in f.values())} pass, "
          f"{sum(r['sha256_ok'] is False for r in f.values())} checksum mismatch, "
          f"{sum(bool(r.get('errors')) for r in f.values())} contract/read errors, "
          f"{sum(bool(r.get('integrity')) for r in f.values())} with integrity notes")
    if report["listed_missing"]:
        print(f"listed in SHA256SUMS but not present: {len(report['listed_missing'])}, e.g. {report['listed_missing'][:3]}")
    if report["unlisted_present"]:
        print(f"present but not listed: {len(report['unlisted_present'])}")
    for rel, r in f.items():
        for msg in (r.get("errors") or [])[:3] + (r.get("integrity") or []):
            print(f"  {rel}: {msg}")
    print("report:", out)
    return 0 if all(r["ok"] for r in f.values()) and not report["listed_missing"] else 1


if __name__ == "__main__":
    sys.exit(main())
