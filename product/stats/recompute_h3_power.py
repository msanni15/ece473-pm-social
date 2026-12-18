"""The single H3 power recomputation (spec §6, "Rules for recomputing H3 power").

    python product/stats/recompute_h3_power.py

Refuses unless:
  * every monitored platform (Bluesky, Reddit) has imported posts for every 2024-25 game month;
  * results/development/summary.json comes from a development run made after the newest social import and
    contains a complete-coverage H3 sample;
  * it has not run before (results/h3_power_recompute.json is written once and never overwritten).
Inputs follow the spec: sigma and the design effect from development H1_post; q = the 2024-25 social-first share
in the complete-coverage H3 sample; the only confirmatory quantity is a count of eligible events in
complete-coverage games (timestamps and market existence only; no price is read).
It never changes H3 (rule 3): it states how a non-significant H3 must be worded (rule 4).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "product" / "stats"))
import run_analysis as ra  # noqa: E402
from power import ALPHA, K_HOLM, mde_two_group  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
OUT = DATA / "results" / "h3_power_recompute.json"
DELTA_REF = 0.005   # spec §6: 0.5 pts


MIN_EVENT_SHARE = 0.9    # 2024-25: every month has official events for >= 97% of completed games
MIN_MINUTES_SHARE = 0.99


def confirmatory_input_gaps(games: pd.DataFrame, events: pd.DataFrame, now: pd.Timestamp | None = None) -> list[str]:
    """The output includes a confirmatory count of eligible events in complete-coverage games, so every input of
    that count must be complete for the confirmatory games played so far: imported posts on each monitored
    platform, official events (injury reports parsed) and box-score minutes (rotation filter)."""
    now = now or pd.Timestamp.now(tz="UTC")
    g = games[games.season.isin(ra.SEASONS["confirmatory"])]
    g = g[pd.to_datetime(g.tipoff_utc, utc=True) < now].copy()
    problems = []
    for p in ra.MONITORED:
        gaps = ra.missing_social_months(games, ra.SEASONS["confirmatory"], None, platform=p)
        if gaps:
            problems.append(f"{p}: no imported confirmatory posts for {gaps}")
        have_win = {(f.parts[-2], f.name[:7]) for f in (DATA / "collection_windows" / p).glob("*/*.csv*")}
        months = sorted({(s, d[:7]) for s, d in zip(g.season, g.game_date_local)})
        no_win = [f"{s}/{m}" for s, m in months if (s, m) not in have_win]
        if no_win:
            problems.append(f"{p}: no imported confirmatory collection windows for {no_win}")
    if g.empty:
        return problems
    g["month"] = g.season + "/" + g.game_date_local.str[:7]
    have = g.game_id.isin(set(events.game_id)) if len(events) else pd.Series(False, index=g.index)
    share = have.groupby(g.month).mean()
    thin = sorted(m for m, v in share.items() if v < MIN_EVENT_SHARE)
    if thin:
        problems.append(f"official events cover < {MIN_EVENT_SHARE:.0%} of completed games in {thin}: "
                        "finish the injury-report download and rebuild official_events")
    ids = g.espn_event_id.dropna()
    box = ids.map(lambda i: (DATA / "raw" / "espn" / "summary" / f"{i}.json").exists())
    if len(box) and box.mean() < MIN_MINUTES_SHARE:
        problems.append(f"box scores for only {box.mean():.1%} of completed confirmatory games: "
                        "run product/collectors/reference/espn_summaries.py")
    return problems


def gates(games: pd.DataFrame) -> list[str]:
    problems = []
    if OUT.exists():
        problems.append(f"already run once ({OUT}); the spec allows a single recomputation")
    for p in ra.MONITORED:
        gaps = ra.missing_social_months(games, ["2024-25"], None, platform=p)
        if gaps:
            problems.append(f"{p}: no imported posts for {gaps}")
    summ = DATA / "results" / "development" / "summary.json"
    if not summ.exists():
        problems.append("no development summary: run run_analysis.py --role development first")
    else:
        used, now = json.loads(summ.read_text()).get("social_import"), ra.social_import()
        if used != now:
            problems.append("development summary was not computed on the current social import: rerun the development analysis")
        elif not json.loads(summ.read_text()).get("H3_sample", {}).get("with_complete_coverage"):
            problems.append("development summary has no complete-coverage H3 sample")
    problems += confirmatory_input_gaps(games, ra.read_table("official_events"))
    return problems


def main():
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    problems = gates(games)
    if problems:
        raise SystemExit("Refusing:\n  - " + "\n  - ".join(problems))
    dev = DATA / "results" / "development"
    summ = json.loads((dev / "summary.json").read_text())
    m = pd.read_csv(dev / "event_moves.csv")
    complete = ra.complete_coverage_games(ra.read_table("collection_windows"))
    mh = m[m.game_id.isin(complete)].dropna(subset=["post"])
    q = float(mh.social_first.astype(str).str.lower().eq("true").mean())
    h1 = summ["H1_post"]
    sigma, n_dev, deff = h1["sd"], h1["n"], h1["n"] / h1["n_eff"]
    # confirmatory count of eligible events in complete-coverage games: no prices or outcomes are read
    events, prices = ra.read_table("official_events"), ra.read_table("market_prices")
    today = pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d")    # no future games: the count respects the as-of date
    e, _ = ra.eligible(events, games, prices, ra.build_minutes(), ra.SEASONS["confirmatory"], today)
    n_conf = int(e.game_id.isin(complete).sum())
    out = {"spec": "§6 rules for recomputing H3 power", "spec_sha256": ra.spec_hash(),
           "inputs": {"q_social_first_share_2024_25": q, "events_in_dev_h3_sample": int(len(mh)), "sigma_post": sigma,
                      "deff": deff, "n_confirmatory_eligible_complete_coverage": n_conf},
           "mde_pts": {}}
    n_dev = int(len(mh))    # the H3 sample (complete coverage), not the H1 sample
    out["inputs"]["note_n"] = "development MDE uses the complete-coverage H3 sample size"
    for label, n in (("development_h3_n", n_dev), ("confirmatory_n", n_conf)):
        if n and 0 < q < 1:
            out["mde_pts"][label] = {
                "one_sided_holm_strictest": round(100 * mde_two_group(sigma, n, q, deff, ALPHA / K_HOLM, 1), 3),
                "two_sided_holm_strictest_reference": round(100 * mde_two_group(sigma, n, q, deff, ALPHA / K_HOLM, 2), 3)}
    mde = out["mde_pts"].get("confirmatory_n", {}).get("one_sided_holm_strictest")
    out["rule_4"] = ("MDE exceeds 0.5 pts: H3 is still run once and reported in full; a non-significant result is "
                     "'inconclusive (underpowered)', not 'no effect'." if mde is None or mde > 100 * DELTA_REF else
                     "MDE is within 0.5 pts: the TOST rule in §5 applies as written.")
    out["unchanged"] = "H3 hypothesis, statistic, strata, eligibility, windows and Holm family (rule 3)."
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
