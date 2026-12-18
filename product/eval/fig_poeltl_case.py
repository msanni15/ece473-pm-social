"""Case-study figure (exploratory, development 2024-25): Jakob Poeltl, Raptors vs Thunder, Dec 5 2024.

    python product/eval/fig_poeltl_case.py

Shows the Raptors' Polymarket win price (last trade per minute, as used by the analysis), the monitored Bluesky
posts claiming Poeltl's status (from the pipeline; links hand-checked by Misimi in the worked example), the
official report changes and tip-off. Writes <data>/results/figures/fig_poeltl_case.png and a CSV of every
plotted point and marker. Times in ET.
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for sub in ("stats", "ledger", ""):
    sys.path.insert(0, str(ROOT / sub))
import run_analysis as ra  # noqa: E402
from event_moves import team_prices  # noqa: E402

GAME, TEAM, PLAYER = "nba-okc-tor-2024-12-05", "tor", "espn:3134908"
ET = "America/New_York"
PRICE, SOCIAL, OFFICIAL, TEXT, TEXT2 = "#257de0", "#f47230", "#191919", "#191919", "#666666"


def main():
    games = pd.read_csv(ra.DATA / "reference" / "games.csv", dtype=str).set_index("game_id")
    tip = pd.Timestamp(games.tipoff_utc[GAME]).tz_convert(ET)
    px = team_prices(ra.read_table("market_prices"), GAME, TEAM)
    px["t"] = px.ts.dt.tz_convert(ET)
    lo = tip.normalize() + pd.Timedelta(hours=10)
    px = px[(px.t >= lo) & (px.t <= tip)]
    soc = ra.read_table("social_posts")
    soc = soc[(soc.game_id == GAME) & (soc.claim_player_id == PLAYER) & soc.platform.isin(ra.MONITORED)
              & soc.relevance_pass.astype(str).str.lower().eq("true")].drop_duplicates("post_id")
    soc = soc.assign(t=pd.to_datetime(soc.observable_utc, utc=True).dt.tz_convert(ET)).sort_values("t")
    off = ra.read_table("official_events")
    off = off[(off.game_id == GAME) & (off.player_id == PLAYER)]
    off = off.assign(t=pd.to_datetime(off.report_ts_utc, utc=True).dt.tz_convert(ET)).sort_values("t")
    if not len(px) or not len(off):
        raise SystemExit("Missing prices or official events for the case study.")

    fig, ax = plt.subplots(figsize=(6.4, 3.4), dpi=200)
    ax.step(px.t, 100 * px.p_team, where="post", color=PRICE, lw=2, label="Raptors win price (Polymarket)")
    ymin, ymax = 10, 30
    ax.set_ylim(ymin, ymax)
    marks = []
    for claim, g in soc.groupby("availability_claim", sort=False):
        ax.scatter(g.t, [ymin + 1.2] * len(g), marker="|", s=120, color=SOCIAL, lw=2, zorder=4)
        first = g.iloc[0]
        ax.annotate(f"First Bluesky '{claim}'\n{first.t:%-I:%M %p}", (first.t, ymin + 1.2), xytext=(0, 14),
                    textcoords="offset points", ha="center", fontsize=6.5, color=TEXT,
                    arrowprops=dict(arrowstyle="-", color=TEXT2, lw=0.6))
        marks += [{"kind": f"bluesky_{claim}", "time_et": t.isoformat(), "url": u} for t, u in zip(g.t, g.url)]
    for i, r in enumerate(off.itertuples()):
        last = i == len(off) - 1
        ax.axvline(r.t, color=OFFICIAL, lw=1, ls="--", zorder=2)
        txt = "listed" if r.status_before in ("not_listed", None) or str(r.is_initial_listing).lower() == "true" else r.status_before
        ax.text(r.t, ymax - 0.5, (f"Official: {txt} → {r.status_after} \n{r.t:%-I:%M %p} " if last else
                                  f" Official: {txt} → {r.status_after}\n {r.t:%-I:%M %p}"), fontsize=6.5,
                color=TEXT, va="top", ha="right" if last else "left")
        marks.append({"kind": f"official_{r.status_after}", "time_et": r.t.isoformat(), "url": r.source_url})
    ax.axvline(tip, color=TEXT2, lw=1, zorder=2)
    ax.text(tip, ymin + 5, "Tip-off ", fontsize=6.5, color=TEXT2, ha="right")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%-I %p", tz=px.t.dt.tz))
    ax.set_xlim(lo, tip + pd.Timedelta(minutes=10))
    ax.set_ylabel("Raptors win probability (%)", fontsize=8, color=TEXT)
    ax.set_xlabel("Dec 5, 2024 (ET). Orange ticks: monitored Bluesky posts claiming Poeltl's status", fontsize=7, color=TEXT2)
    ax.tick_params(colors=TEXT2, labelsize=7)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#cccccc")
    ax.grid(axis="y", color="#eeeeee", lw=0.6)
    mid = px.iloc[len(px) // 3]
    ax.text(mid.t, 100 * mid.p_team + 1.6, "Raptors win price (Polymarket)", fontsize=7, color=TEXT)
    ax.set_title("Case study (exploratory, development 2024-25): Jakob Poeltl, Thunder at Raptors",
                 fontsize=7, color=TEXT2, loc="left")
    out = ra.DATA / "results" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out / "fig_poeltl_case.png")
    pts = px.assign(time_et=px.t.map(lambda t: t.isoformat()), raptors_pct=100 * px.p_team)[["time_et", "raptors_pct"]]
    pd.concat([pts.assign(kind="price"), pd.DataFrame(marks)], ignore_index=True).to_csv(out / "fig_poeltl_case.csv", index=False)
    print(f"{len(px)} price minutes, {len(soc)} posts, {len(off)} official changes -> {out / 'fig_poeltl_case.png'}")


if __name__ == "__main__":
    main()
