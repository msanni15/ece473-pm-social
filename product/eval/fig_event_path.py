"""Figure 2 (exploratory, development 2024-25): mean signed price path around the official report.

    python product/eval/fig_event_path.py [--draws 1000]

For every eligible development event (spec section 3, same eligibility as run_analysis), the affected team's
Polymarket price is read each minute from T_off - 60 to T_off + 60 min, signed by the direction of the news
(s * change; up = moved the way the news implies) and indexed to 0 at T_off - 60. Events are restricted to the
H3 sample (games with complete coverage on every monitored platform) and split by social-first (spec section 4).
Lines are means; bands are 95% intervals from a bootstrap that resamples game dates (as in the analysis).
Writes <data>/results/figures/fig2_event_path.png and fig2_event_path.csv (the plotted values).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for sub in ("stats", "ledger", ""):
    sys.path.insert(0, str(ROOT / sub))
import run_analysis as ra  # noqa: E402
from event_moves import price_at, team_prices  # noqa: E402

TAU = np.arange(-60, 61)                       # minutes relative to the official report
COL = {True: "#f47230", False: "#257de0"}      # categorical slots 2 and 1 (validated defaults)
TEXT, TEXT2 = "#191919", "#666666"


def paths(m: pd.DataFrame, e: pd.DataFrame, prices: pd.DataFrame) -> np.ndarray:
    team = e.set_index("event_id").team
    out = np.full((len(m), len(TAU)), np.nan)
    for i, r in enumerate(m.itertuples()):
        px = team_prices(prices, r.game_id, team[r.event_id])
        if not len(px):
            continue
        t0 = pd.Timestamp(r.t_off)
        p = np.array([price_at(px, t0 + pd.Timedelta(minutes=int(k))) for k in TAU], dtype=float)
        out[i] = 100 * r.s * (p - p[0])         # percentage points, signed toward the news
    return out


def band(y: np.ndarray, dates: np.ndarray, draws: int, seed: int = 473):
    ok = ~np.isnan(y).any(axis=1)
    y, dates = y[ok], dates[ok]
    u = np.unique(dates)
    idx = {d: np.where(dates == d)[0] for d in u}
    rng = np.random.default_rng(seed)
    boots = np.empty((draws, y.shape[1]))
    for b in range(draws):
        pick = np.concatenate([idx[d] for d in rng.choice(u, len(u))])
        boots[b] = y[pick].mean(axis=0)
    return y.mean(axis=0), np.percentile(boots, 2.5, axis=0), np.percentile(boots, 97.5, axis=0), len(y), len(u)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--draws", type=int, default=1000)
    a = ap.parse_args()
    games = pd.read_csv(ra.DATA / "reference" / "games.csv", dtype=str)
    events, prices, social, trades = (ra.read_table(t) for t in ("official_events", "market_prices", "social_posts", "trades"))
    e, _ = ra.eligible(events, games, prices, ra.build_minutes(), ra.SEASONS["development"], None)
    h3 = ra.complete_coverage_games(ra.read_table("collection_windows"))
    e = e[e.game_id.isin(h3)]
    if not len(e):
        raise SystemExit("No development events in the H3 sample (social data not imported?).")
    from event_moves import moves
    m = moves(e, prices, social if len(social) else None, ra.prev_report_times(e), trades=None)
    y = paths(m, e, prices)
    rows, fig = [], plt.figure(figsize=(6.4, 3.6), dpi=200)
    ax = fig.add_subplot(111)
    ax.axvspan(-5, 0, color="#efefef", lw=0, zorder=0)
    ax.axvline(0, color=TEXT2, lw=1, zorder=1)
    ax.axhline(0, color="#cccccc", lw=0.8, zorder=1)
    ends = {}
    for sf in (False, True):
        sel = m.social_first.to_numpy() == sf
        mean, lo, hi, n, nd = band(y[sel], m.date.to_numpy()[sel], a.draws)
        label = f"First seen on monitored social (n={n})" if sf else f"Not seen first on social (n={n})"
        ax.fill_between(TAU, lo, hi, color=COL[sf], alpha=0.18, lw=0, zorder=2)
        ax.plot(TAU, mean, color=COL[sf], lw=2, zorder=3, label=label)
        ends[sf] = (mean[-1], label)
        rows += [{"group": "social_first" if sf else "not_social_first", "minute": int(t), "mean_pts": mu,
                  "ci95_lo": l, "ci95_hi": h, "n_events": n, "n_dates": nd} for t, mu, l, h in zip(TAU, mean, lo, hi)]
    ax.text(0.6, ax.get_ylim()[1], " Official report", color=TEXT2, fontsize=7, va="top")
    ax.set_xlim(TAU[0], TAU[-1])
    ax.set_xlabel("Minutes relative to the official injury report", color=TEXT, fontsize=8)
    ax.set_ylabel("Price move toward the news (pts)", color=TEXT, fontsize=8)
    ax.tick_params(colors=TEXT2, labelsize=7)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#cccccc")
    ax.grid(axis="y", color="#eeeeee", lw=0.6)
    ax.legend(frameon=False, fontsize=7, loc="upper left", labelcolor=TEXT)
    ax.set_title("Exploratory, development season 2024-25 (games covered on Bluesky and Reddit). "
                 "Bands: 95% CI, resampling dates.", fontsize=6.5, color=TEXT2, loc="left")
    out = ra.DATA / "results" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out / "fig2_event_path.png")
    pd.DataFrame(rows).to_csv(out / "fig2_event_path.csv", index=False)
    print(f"{len(m)} events ({int(m.social_first.sum())} social-first) -> {out / 'fig2_event_path.png'}")


if __name__ == "__main__":
    main()
