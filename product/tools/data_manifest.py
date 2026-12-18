"""Write product/DATA_MANIFEST.csv: SHA-256, size and row count of every collected data file (not raw caches).

    python product/tools/data_manifest.py            # write the manifest
    python product/tools/data_manifest.py --check    # verify local files against the committed manifest

The data itself is private (Drive); the manifest is committed so anyone with the shared copy can prove they
hold exactly the data the results were computed from.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
MANIFEST = ROOT / "product" / "DATA_MANIFEST.csv"
TABLES = ["reference", "official_events", "social_posts", "collection_windows", "market_prices", "trades", "results"]


def rows(path: Path) -> int | None:
    try:
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8", errors="replace") as f:
            return max(sum(1 for _ in f) - 1, 0)
    except OSError:
        return None


def build() -> pd.DataFrame:
    out = []
    for t in TABLES:
        for f in sorted((DATA / t).rglob("*")) if (DATA / t).exists() else []:
            if f.is_file() and f.suffix in (".csv", ".gz", ".json"):
                out.append({"path": str(f.relative_to(DATA)), "bytes": f.stat().st_size,
                            "rows": rows(f) if f.suffix != ".json" else None,
                            "sha256": hashlib.sha256(f.read_bytes()).hexdigest()})
    pdfs = sorted((DATA / "raw" / "nba_injury_pdf").glob("*.pdf"))
    if pdfs:  # one combined hash for the PDF archive (order-independent listing of name:hash)
        h = hashlib.sha256("".join(f"{p.name}:{hashlib.sha256(p.read_bytes()).hexdigest()}\n" for p in pdfs).encode()).hexdigest()
        out.append({"path": "raw/nba_injury_pdf/*.pdf", "bytes": sum(p.stat().st_size for p in pdfs), "rows": len(pdfs), "sha256": h})
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    cur = build()
    if a.check:
        ref = pd.read_csv(MANIFEST, dtype=str)
        m = ref.merge(cur.astype(str), on="path", how="outer", suffixes=("_ref", "_cur"), indicator=True)
        bad = m[(m._merge != "both") | (m.sha256_ref != m.sha256_cur)]
        print("all files match the manifest" if bad.empty else bad[["path", "_merge", "sha256_ref", "sha256_cur"]].to_string())
        sys.exit(0 if bad.empty else 1)
    cur.to_csv(MANIFEST, index=False)
    print(f"{len(cur)} files -> {MANIFEST}")


if __name__ == "__main__":
    main()
