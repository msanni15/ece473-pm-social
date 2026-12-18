"""Run the event-level analysis defined in product/spec/PREREGISTRATION_DRAFT.md.

    python product/stats/run_analysis.py --role development            # 2024-25, exploratory, any time
    python product/stats/run_analysis.py --role confirmatory           # 2025-26 + 2026-27, ONLY after freezing

Lock: the confirmatory role refuses to run unless product/spec/FROZEN.txt exists and the SHA-256 recorded
there matches the spec file now, and unless no previous confirmatory output exists (it runs once).
Outputs: $COURTSIDE_DATA/results/<role>/ (event table, summary JSON) and, for the app, evidence.json rows.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for sub in ("product", "product/stats", "product/ledger", "product/collectors/official", "product/collectors/reference", "src"):
    sys.path.insert(0, str(ROOT / sub))
from event_moves import (cluster_bootstrap, design_effect, direction, holm, mde, moves,  # noqa: E402
                         one_sided_p)
from official_events import FULL_TO_KEY, game_id, parsed_reports  # noqa: E402
from injury_pdf import tidy_team  # noqa: E402
from player_minutes import build as build_minutes, rotation_flag  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
SPEC = ROOT / "product" / "spec" / "PREREGISTRATION_DRAFT.md"
FROZEN = ROOT / "product" / "spec" / "FROZEN.txt"
SEASONS = {"development": ["2024-25"], "confirmatory": ["2025-26", "2026-27"]}
EQUIV = 0.01  # +-1 percentage point equivalence bound (spec section 5)


def check_lock(role: str):
    if role != "confirmatory":
        return
    if not FROZEN.exists():
        raise SystemExit("Refusing: the pre-registration is not frozen (product/spec/FROZEN.txt missing).")
    want = FROZEN.read_text().split()[0]
    have = hashlib.sha256(SPEC.read_bytes()).hexdigest()
    if want != have:
        raise SystemExit(f"Refusing: spec hash {have[:12]} differs from frozen {want[:12]}.")
    if (DATA / "results" / "confirmatory" / "summary.json").exists():
        raise SystemExit("Refusing: the confirmatory analysis has already been run once.")


def read_table(table: str) -> pd.DataFrame:
    files = sorted((DATA / table).rglob("*.csv.gz")) if (DATA / table).exists() else []
    return pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False, na_values=[""]) for f in files],
                     ignore_index=True) if files else pd.DataFrame()


def prev_report_times(events: pd.DataFrame) -> pd.Series:
    """event_id -> time of the team's previous submitted report for the same game (spec: T_prev)."""
    rep = parsed_reports(DATA / "raw" / "nba_injury_pdf")
    rep["gid"] = rep.apply(game_id, axis=1)
    rep["tk"] = rep.team.fillna("").map(lambda t: FULL_TO_KEY.get(tidy_team(t).lower()))
    sub = rep[~((rep.not_submitted.astype(str).str.lower() == "true") & rep.player.isna())]
    times = sub.groupby(["gid", "tk"]).report_ts_utc.apply(lambda s: sorted(set(s)))
    out = {}
    for e in events.itertuples():
        ts = times.get((e.game_id, e.team), [])
        earlier = [t for t in ts if t < e.report_ts_utc]
        if earlier:
            out[e.event_id] = earlier[-1]
    return pd.Series(out, dtype=object)


def eligible(events, games, prices, minutes, seasons):
    """Spec section 3 filters; returns (eligible events, drop counts)."""
    g = games.set_index("game_id")
    e = events[events.game_id.map(g.season).isin(seasons)].copy()
    drops = {"events_in_seasons": len(e)}
    e = e[e.is_initial_listing.astype(str).str.lower() == "false"]; drops["changes"] = len(e)
    e = e[e.player_id.notna()]; drops["matched_player"] = len(e)
    e["s"] = [direction(b, a) for b, a in zip(e.status_before, e.status_after)]
    e = e[e.s != 0]; drops["clear_direction"] = len(e)
    tip = pd.to_datetime(e.game_id.map(g.tipoff_utc), utc=True)
    e = e[pd.to_datetime(e.report_ts_utc, utc=True) <= tip - pd.Timedelta(minutes=30)]; drops["30min_before_tip"] = len(e)
    with_market = set(prices.loc[prices.venue == "polymarket", "game_id"])
    e = e[e.game_id.isin(with_market)]; drops["has_polymarket"] = len(e)
    rot = [rotation_flag(minutes, p, t, g.tipoff_utc.get(gid)) for p, t, gid in zip(e.player_id, e.team, e.game_id)]
    e = e[[r is True for r in rot]]; drops["rotation_player"] = len(e)
    return e, drops


def summarise(df: pd.DataFrame, col: str, greater=True, draws=10_000, subset=None) -> dict:
    d = df if subset is None else df[subset]
    d = d.dropna(subset=[col])
    if len(d) < 5:
        return {"n": int(len(d)), "note": "too few events"}
    est, boots = cluster_bootstrap(d, lambda x: x[col].mean(), draws=draws)
    icc, n_eff = design_effect(d, col)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    lo90, hi90 = np.percentile(boots, [5, 95])
    return {"n": int(len(d)), "n_dates": int(d.date.nunique()), "estimate": est, "ci95": [lo, hi],
            "p_one_sided": one_sided_p(est, boots, greater), "icc": icc, "n_eff": n_eff,
            "sd": float(d[col].std(ddof=1)), "mde": mde(float(d[col].std(ddof=1)), n_eff),
            "equivalent_within_1pt": bool(lo90 > -EQUIV and hi90 < EQUIV)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", choices=SEASONS, required=True)
    ap.add_argument("--draws", type=int, default=10_000)
    a = ap.parse_args()
    check_lock(a.role)
    seasons = SEASONS[a.role]
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    events = read_table("official_events")
    prices = read_table("market_prices")
    social = read_table("social_posts")
    minutes = build_minutes()
    e, drops = eligible(events, games, prices, minutes, seasons)
    prev = prev_report_times(e)
    m = moves(e, prices, social if len(social) else None, prev)
    out_dir = DATA / "results" / a.role
    out_dir.mkdir(parents=True, exist_ok=True)
    m.to_csv(out_dir / "event_moves.csv", index=False)
    res = {"role": a.role, "seasons": seasons, "spec_sha256": hashlib.sha256(SPEC.read_bytes()).hexdigest(),
           "eligibility": drops,
           "H1_post": summarise(m, "post", draws=a.draws),
           "H2_pre": summarise(m, "pre", draws=a.draws),
           "social_events": int(m.social_first.sum()) if len(m) else 0}
    if len(m) and m.social_first.sum() >= 5 and (~m.social_first).sum() >= 5:
        d = m.dropna(subset=["post"])
        est, boots = cluster_bootstrap(d, lambda x: x[x.social_first].post.mean() - x[~x.social_first].post.mean(), draws=a.draws)
        lo, hi = np.nanpercentile(boots, [2.5, 97.5])
        res["H3_post_diff"] = {"estimate": est, "ci95": [lo, hi], "p_one_sided": one_sided_p(est, boots, greater=False),
                               "n_social_first": int(d.social_first.sum()), "n_other": int((~d.social_first).sum())}
    else:
        res["H3_post_diff"] = {"note": "not enough social-first events (social layer not joined yet or too few)"}
    ps = {k: res[k]["p_one_sided"] for k in ("H1_post", "H2_pre", "H3_post_diff") if "p_one_sided" in res[k]}
    res["holm"] = holm(ps) if ps else {}
    (out_dir / "summary.json").write_text(json.dumps(res, indent=1, default=float))
    # evidence rows for the app
    tier = "exploratory (development season)" if a.role == "development" else "confirmatory (pre-registered)"
    rows = []
    for key, name in (("H1_post", "Price move in 30 min after the official report"), ("H2_pre", "Price move before the official report")):
        r = res[key]
        if "estimate" in r:
            verdict = ("moves in the news direction" if r["ci95"][0] > 0 else
                       "no meaningful effect (within ±1 pt)" if r["equivalent_within_1pt"] else "inconclusive")
            rows.append({"name": name, "tier": tier, "estimate": r["estimate"], "lo": r["ci95"][0], "hi": r["ci95"][1],
                         "n": r["n"], "n_eff": r["n_eff"], "mde": r["mde"], "verdict": verdict})
    ev_path = ROOT / "product" / "app" / "site" / "data" / "evidence.json"
    ev_path.parent.mkdir(parents=True, exist_ok=True)
    ev_path.write_text(json.dumps({"rows": rows, "note": f"Eligibility: {drops}. Moves are signed (positive = in the direction the news implies), in win-probability units."}, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
