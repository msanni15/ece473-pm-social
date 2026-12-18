"""Human spot-check sheet for modern (space-less) injury reports, which have no independent table to check.

    python product/eval/sample_parser_check.py [--n 20]

Draws n reports from 2023 onwards (seed 473) and writes $COURTSIDE_DATA/eval/parser_check_sheet.csv: one row
per parsed line with the PDF link and blank columns `correct` (y/n) and `fix`. A reviewer opens each PDF and
marks every row. Scoring = share of rows marked correct, plus rows missing from the parse (added as new rows
with correct = missing). Report both.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product" / "collectors" / "official"))
from injury_pdf import parse  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
BASE = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    a = ap.parse_args()
    pdfs = sorted(p for p in (DATA / "raw" / "nba_injury_pdf").glob("*.pdf") if p.stem[:4] >= "2023")
    rng = np.random.default_rng(473)
    pick = sorted(rng.choice(len(pdfs), size=min(a.n, len(pdfs)), replace=False))
    rows = []
    for i in pick:
        p = pdfs[i]
        _, d = parse(p)
        for r in d.itertuples():
            rows.append({"report": p.stem, "pdf_url": f"{BASE}{p.stem}.pdf", "game_date": r.game_date,
                         "matchup": r.matchup, "team": r.team, "player": r.player, "status": r.status,
                         "reason": r.reason, "correct": "", "fix": ""})
    out = DATA / "eval" / "parser_check_sheet.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"{len(pick)} reports, {len(rows)} rows -> {out}")


if __name__ == "__main__":
    main()
