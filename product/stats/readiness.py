"""What is still missing before each remaining step. Reads only file presence, counts and timestamps.

    python product/stats/readiness.py

Writes $COURTSIDE_DATA/results/READINESS.md (private) and prints it. Steps checked, in order:
  1. social data per monitored platform x season (posts and collection windows by month)
  2. the one-time H3 power recomputation (stats/recompute_h3_power.py gates)
  3. gold labels (sample drawn after Reddit 2024-25; both sheets filled)
  4. user-study kit (built after Reddit 2024-25; key verified)
  5. freeze (spec/FROZEN.txt) and the single confirmatory run (run_analysis gates)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product" / "stats"))
import run_analysis as ra  # noqa: E402
import recompute_h3_power as rp  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
SEASONS = ("2024-25", "2025-26", "2026-27")


def mark(ok: bool) -> str:
    return "ready" if ok else "**missing**"


def main():
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    lines = ["# Readiness", "", "## 1. Social data (months with games and no imported posts)", "",
             "| Platform | " + " | ".join(SEASONS) + " |", "|---|" + "---|" * len(SEASONS)]
    for p in ra.MONITORED:
        cells = []
        for s in SEASONS:
            gaps = ra.missing_social_months(games, [s], None, platform=p)
            cells.append("complete" if not gaps else f"{len(gaps)} missing ({gaps[0][-7:]}…)")
        lines.append(f"| {p} | " + " | ".join(cells) + " |")
    probs = rp.gates(games)
    lines += ["", "## 2. H3 power recomputation (once)", "",
              "done" if rp.OUT.exists() else ("ready to run" if not probs else "blocked:\n" + "\n".join(f"- {x}" for x in probs))]
    ev = DATA / "eval"
    sheets = [ev / f"label_sheet_{w}.csv" for w in ("alicia", "misimi")]
    filled = []
    for f in sheets:
        if f.exists():
            d = pd.read_csv(f, dtype=str)
            filled.append(int(d.relevant.fillna("").str.strip().ne("").sum()))
    lines += ["", "## 3. Gold labels", "",
              f"- sample drawn: {mark((ev / 'gold_sample.csv').exists())}",
              f"- rows labelled (alicia, misimi): {filled or 'no sheets'}",
              f"- scored: {mark((ev / 'gold_scores.json').exists())}"]
    us = ev / "user_study"
    lines += ["", "## 4. User study", "",
              f"- kit built: {mark(any(us.glob('answer_key_*.json')) if us.exists() else False)}",
              f"- key checked against raw PDFs: {mark((us / 'key_verification.json').exists())}",
              f"- sessions recorded: {mark((us / 'results.csv').exists())}"]
    conf_gaps = {p: ra.missing_social_months(games, ra.SEASONS["confirmatory"], None, platform=p) for p in ra.MONITORED}
    lines += ["", "## 5. Freeze and confirmatory run", "",
              f"- spec frozen (spec/FROZEN.txt): {mark(ra.FROZEN.exists())}",
              f"- confirmatory social months missing: { {p: len(g) for p, g in conf_gaps.items()} }",
              f"- confirmatory run done: {mark((DATA / 'results' / 'confirmatory' / 'summary.json').exists())}"]
    text = "\n".join(lines) + "\n"
    out = DATA / "results" / "READINESS.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    print(text)


if __name__ == "__main__":
    main()
