"""Figures and tables for the student-written report (evidence pack).

Reads only derived results; never raw data. Writes PNGs and CSVs to
<data>/results/figures/. Missing inputs are skipped and reported, never faked.

    python product/eval/evidence_figures.py
"""
import json
import os
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "data_private"))
RES = DATA / "results"
OUT = RES / "figures"

RATES = [
    ("questionable_to_out", "Questionable → Out"),
    ("questionable_to_playing_status", "Questionable → playing"),
    ("share_with_a_change", "Listings with a change"),
    ("reversal_rate_among_changed", "Reversals among changed"),
    ("share_last_change_within_90min", "Last change ≤ 90 min pre-tip"),
]


def base_rates_figure():
    f = RES / "base_rates.json"
    if not f.exists():
        return "base_rates.json missing (run stats/base_rates.py)"
    seasons = json.loads(f.read_text())["by_season"]
    rows = []
    for season, d in sorted(seasons.items()):
        for key, label in RATES:
            if key in d:
                est, lo, hi = d[key]
                rows.append(dict(season=season, measure=label, estimate=est, lo=lo, hi=hi,
                                 games=d.get("games")))
    tab = pd.DataFrame(rows)
    tab.to_csv(OUT / "base_rates_table.csv", index=False)

    fig, ax = plt.subplots(figsize=(7, 0.5 + 0.45 * len(RATES) * max(1, len(seasons))))
    y = 0
    ticks, labels = [], []
    for label in [l for _, l in RATES]:
        sub = tab[tab.measure == label]
        for _, r in sub.iterrows():
            ax.errorbar(r.estimate, y, xerr=[[r.estimate - r.lo], [r.hi - r.estimate]],
                        fmt="o", color="#2f5d8a", capsize=3)
            ticks.append(y)
            labels.append(f"{label} ({r.season})")
            y -= 1
        y -= 0.5
    ax.set_yticks(ticks, labels, fontsize=8)
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share, Wilson 95% CI (assumes independent listings: too narrow)", fontsize=8)
    ax.set_title("Official injury-report base rates (descriptive)")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "base_rates.png", dpi=200)
    plt.close(fig)
    return f"base_rates.png ({len(tab)} estimates)"


def moves_figure(role):
    d = RES / role
    f = d / "event_moves.csv"
    if not f.exists():
        return f"{role}: event_moves.csv missing (run stats/run_analysis.py --role {role})"
    try:
        m = pd.read_csv(f)
    except pd.errors.EmptyDataError:
        return f"{role}: no eligible events yet"
    if m.empty or not {"pre", "post"} <= set(m.columns):
        return f"{role}: no eligible events yet"
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    axes[0].hist(m["pre"].dropna() * 100, bins=40, alpha=0.6, label="before report")
    axes[0].hist(m["post"].dropna() * 100, bins=40, alpha=0.6, label="after report (30 min)")
    axes[0].set_xlabel("Signed price move (points, + = expected direction)")
    axes[0].set_ylabel("Events")
    axes[0].legend(fontsize=8)
    tot = (m["pre"] + m["post"]).abs()
    share = (m["pre"].abs() / tot).where(tot > 0.005)
    axes[1].hist(share.dropna(), bins=20, color="#8a5d2f")
    axes[1].set_xlabel("Share of |move| that happened before the report")
    axes[1].set_title(f"n = {share.notna().sum()} events with ≥ 0.5 pt total move", fontsize=9)
    label = "Exploratory (development, 2024-25)" if role == "development" else "Confirmatory (independent evaluation)"
    fig.suptitle(f"Price moves around official status changes: {label}", fontsize=10)
    fig.tight_layout()
    fig.savefig(OUT / f"moves_{role}.png", dpi=200)
    plt.close(fig)
    return f"moves_{role}.png ({len(m)} events)"


def tests_table(role):
    f = RES / role / "summary.json"
    if not f.exists():
        return f"{role}: summary.json missing"
    t = json.loads(f.read_text())
    rows = []
    for name, r in t.items():
        if not name.startswith("H"):
            continue
        if isinstance(r, dict):
            rows.append({"test": name, **{k: v for k, v in r.items() if not isinstance(v, (dict, list))}})
    pd.DataFrame(rows).to_csv(OUT / f"tests_{role}.csv", index=False)
    return f"tests_{role}.csv ({len(rows)} rows)"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for msg in [base_rates_figure(), moves_figure("development"), tests_table("development"),
                moves_figure("confirmatory"), tests_table("confirmatory")]:
        print(" -", msg)
    print("written to", OUT)


if __name__ == "__main__":
    sys.exit(main())
