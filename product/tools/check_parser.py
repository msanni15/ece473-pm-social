"""Cross-check the positional injury-report parser against pdfplumber's table extraction.

    python product/tools/check_parser.py [PDF ...]      # default: every downloaded report with a usable table

On the older (spaced) layout pdfplumber.extract_table() reads the grid directly, an independent method.
For each PDF, compares the set of (player, status) rows from both methods; reports agreement and differences.
Modern (space-less) reports have no usable table; those are checked by the human spot-check in eval/.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product" / "collectors" / "official"))
from injury_pdf import parse  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
STATUSES = {"out", "doubtful", "questionable", "probable", "available"}
norm = lambda s: re.sub(r"\s+", "", s or "").lower()  # noqa: E731


def table_rows(path) -> set | None:
    rows = set()
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            for t in page.extract_tables() or []:
                for r in t:
                    if r and len(r) >= 6 and r[4] and r[5] and r[5].strip().lower() in STATUSES:
                        rows.add((norm(r[4]), r[5].strip().lower()))
    return rows or None


def main():
    paths = [Path(p) for p in sys.argv[1:]] or sorted((DATA / "raw" / "nba_injury_pdf").glob("*.pdf"))
    checked, perfect, diffs = 0, 0, []
    for p in paths:
        t = table_rows(p)
        if t is None:
            continue  # modern layout: no usable table
        _, d = parse(p)
        mine = {(norm(r.player), r.status) for r in d.itertuples() if isinstance(r.player, str) and isinstance(r.status, str)}
        checked += 1
        if mine == t:
            perfect += 1
        else:
            diffs.append({"file": p.name, "only_parser": sorted(mine - t)[:5], "only_table": sorted(t - mine)[:5],
                          "n_parser": len(mine), "n_table": len(t)})
    res = {"checked": checked, "identical": perfect, "share_identical": perfect / checked if checked else None,
           "differences": diffs[:20]}
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
