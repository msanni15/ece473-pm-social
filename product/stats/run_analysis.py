"""Run the event-level analysis defined in product/spec/PREREGISTRATION_DRAFT.md.

    python product/stats/run_analysis.py --role development            # 2024-25, exploratory, any time
    python product/stats/run_analysis.py --role confirmatory           # 2025-26 + 2026-27, ONLY after freezing

Lock: the confirmatory role refuses to run unless product/spec/FROZEN.txt exists ("<sha256> <cutoff date>"),
the SHA-256 of the spec plus any dated addendum (spec_hash) matches, and no previous confirmatory output exists (it runs once).
Outputs: $COURTSIDE_DATA/results/<role>/ (event table, summary JSON) and the app's evidence.json rows.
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
                         one_sided_p, stratified_diff)
from injury_pdf import tidy_team  # noqa: E402
from official_events import FULL_TO_KEY, game_id, parsed_reports  # noqa: E402
from player_minutes import build as build_minutes, prior_minutes  # noqa: E402
import social_join  # noqa: E402
from event_moves import SCALE  # noqa: E402
from social_join import MONITORED  # noqa: E402

DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
SPEC = ROOT / "product" / "spec" / "PREREGISTRATION_DRAFT.md"
FROZEN = ROOT / "product" / "spec" / "FROZEN.txt"
HOLDOUT = ROOT / "research_extension" / "data" / "processed" / "expanded" / "split_manifest.csv"  # read only
SEASONS = {"development": ["2024-25"], "confirmatory": ["2025-26", "2026-27"]}
EQUIV = 0.01


def spec_hash() -> str:
    """SHA-256 over the draft and any dated post-freeze addendum (AMENDMENT_*.md, in name order; none exist now).

    An addendum written after freezing would change the binding spec, so the freeze covers it too.
    """
    h = hashlib.sha256(SPEC.read_bytes())
    for f in sorted(SPEC.parent.glob("AMENDMENT_*.md")):
        h.update(b"\0" + f.name.encode() + b"\0" + f.read_bytes())
    return h.hexdigest()
ASSIGNMENT = r"G\s*League|Two-?\s*Way|On\s*Assignment"


def check_lock(role: str) -> str | None:
    """Returns the confirmatory cutoff date (or None for development)."""
    if role != "confirmatory":
        return None
    if not FROZEN.exists():
        raise SystemExit("Refusing: the pre-registration is not frozen (product/spec/FROZEN.txt missing).")
    want, cutoff = FROZEN.read_text().split()[:2]
    have = spec_hash()
    if want != have:
        raise SystemExit(f"Refusing: spec hash {have[:12]} differs from frozen {want[:12]}.")
    if (DATA / "results" / "confirmatory" / "summary.json").exists():
        raise SystemExit("Refusing: the confirmatory analysis has already been run once.")
    return cutoff


def missing_social_months(games: pd.DataFrame, seasons, cutoff, platform: str = "bluesky") -> list[str]:
    """Game months (local date) in the given seasons, up to the cutoff, with no imported social_posts shard.

    H3 classifies an event as not social-first when no post is found, so a month whose posts were never imported
    would be silently misclassified. The confirmatory run refuses to start until this list is empty.
    """
    g = games[games.season.isin(seasons)]
    if cutoff:
        g = g[g.game_date_local <= cutoff]
    g = g[pd.to_datetime(g.tipoff_utc, utc=True) < pd.Timestamp.now(tz="UTC")]
    have = {(f.parts[-2], f.name[:7]) for f in (DATA / "social_posts" / platform).glob("*/*.csv*")}
    return sorted({f"{s}/{d[:7]}" for s, d in zip(g.season, g.game_date_local) if (s, d[:7]) not in have})


def read_table(table: str) -> pd.DataFrame:
    files = sorted((DATA / table).rglob("*.csv.gz")) if (DATA / table).exists() else []
    return pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False, na_values=[""]) for f in files],
                     ignore_index=True) if files else pd.DataFrame()


def prev_report_times(events: pd.DataFrame) -> pd.Series:
    rep = parsed_reports(DATA / "raw" / "nba_injury_pdf")
    rep["gid"] = rep.apply(game_id, axis=1)
    rep["tk"] = rep.team.fillna("").map(lambda t: FULL_TO_KEY.get(tidy_team(t).lower()))
    sub = rep[~((rep.not_submitted.astype(str).str.lower() == "true") & rep.player.isna())]
    times = sub.groupby(["gid", "tk"]).report_ts_utc.apply(lambda s: sorted(set(s)))
    out = {}
    for e in events.itertuples():
        earlier = [t for t in times.get((e.game_id, e.team), []) if t < e.report_ts_utc]
        if earlier:
            out[e.event_id] = earlier[-1]
    return pd.Series(out, dtype=object)


def published_times(events: pd.DataFrame) -> pd.Series:
    f = DATA / "raw" / "nba_injury_published.csv"
    if not f.exists():
        return pd.Series(dtype=object)
    pub = pd.read_csv(f, names=["name", "published_utc"], dtype=str).drop_duplicates("name", keep="last").set_index("name").published_utc
    names = events.source_url.str.extract(r"Injury-Report_(.+)\.pdf")[0]
    return pd.Series(names.map(pub).to_numpy(), index=events.event_id).dropna()


def eligible(events, games, prices, minutes, seasons, cutoff):
    g = games.set_index("game_id")
    e = events[events.game_id.map(g.season).isin(seasons)].copy()
    if cutoff:
        e = e[e.game_id.map(g.game_date_local) <= cutoff]
    drops = {"events_in_seasons": len(e)}
    e = e[e.is_initial_listing.astype(str).str.lower() == "false"]; drops["changes"] = len(e)
    e = e[e.player_id.notna()]; drops["matched_player"] = len(e)
    e = e[~e.reason_raw.fillna("").str.replace(" ", "").str.contains(ASSIGNMENT.replace(r"\s*", ""), case=False, regex=True)]
    drops["not_assignment"] = len(e)
    e["mins"] = [prior_minutes(minutes, p, t, g.tipoff_utc.get(gid)) for p, t, gid in zip(e.player_id, e.team, e.game_id)]
    e = e[e.mins.fillna(0) >= 20]; drops["rotation_player"] = len(e)
    e["s"] = [direction(b, a) for b, a in zip(e.status_before, e.status_after)]
    e = e[e.s != 0]; drops["clear_direction"] = len(e)
    tip = pd.to_datetime(e.game_id.map(g.tipoff_utc), utc=True)
    rep = pd.to_datetime(e.report_ts_utc, utc=True)
    e = e[rep <= tip - pd.Timedelta(minutes=30)]; drops["30min_before_tip"] = len(e)
    e = e[e.game_id.isin(set(prices.loc[prices.venue == "polymarket", "game_id"]))]; drops["has_polymarket"] = len(e)
    hours_to_tip = (pd.to_datetime(e.game_id.map(g.tipoff_utc), utc=True) - pd.to_datetime(e.report_ts_utc, utc=True)).dt.total_seconds() / 3600
    e["tipoff_utc"] = e.game_id.map(g.tipoff_utc)        # T_soc lookback starts no earlier than tip-off - 24 h
    jump = [abs(SCALE[a] - SCALE[b]) for b, a in zip(e.status_before, e.status_after)]
    # spec §5 H3 strata: minutes tier x time to tip x size of the status jump (1 step vs 2 or more)
    e["stratum"] = (np.where(e.mins >= 30, "star", "rotation") + "|" + np.where(hours_to_tip <= 3, "late", "early")
                    + "|" + np.where(np.array(jump) >= 2, "jump2+", "jump1"))
    return e, drops


def social_import() -> dict:
    """Fingerprint of the social data a run used: shard count and newest shard time (checked by the H3 recompute)."""
    files = list((DATA / "social_posts").rglob("*.csv*"))
    return {"shards": len(files), "newest_mtime": max((f.stat().st_mtime for f in files), default=0)}


def complete_coverage_games(windows: pd.DataFrame) -> set[str]:
    """Spec §5 (H3 sample): games with every T_soc window ok on every monitored platform, posts imported."""
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    cov = social_join.coverage(windows, social_join.post_months(DATA / "social_posts"), games)
    return {g for g, d in cov.items() if all(d.get(p) == "complete" for p in MONITORED)}


def placebo_events(e: pd.DataFrame, all_events: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Spec §8 placebo (i): for each event, the same team's nearest other game in the season with no status change
    for that team, with the report at the same time before tip-off and the same sign s."""
    g = games.set_index("game_id")
    real = all_events[all_events.is_initial_listing.astype(str).str.lower().eq("false")] \
        if "is_initial_listing" in all_events else all_events
    changed = set(zip(real.game_id, real.team))          # actual status changes; initial listings are not changes
    by_team = {}
    for gid, r in g.iterrows():
        for t in (r.home, r.away):
            by_team.setdefault((r.season, t), []).append((pd.Timestamp(r.tipoff_utc), gid))
    rows = []
    for ev in e.itertuples():
        tip = pd.Timestamp(g.tipoff_utc[ev.game_id])
        cands = [(abs((t - tip).total_seconds()), t, gid) for t, gid in by_team.get((g.season[ev.game_id], ev.team), [])
                 if gid != ev.game_id and (gid, ev.team) not in changed]
        if not cands:
            continue
        _, t2, gid2 = min(cands)
        rep = t2 - (tip - pd.Timestamp(ev.report_ts_utc))
        rows.append({**ev._asdict(), "event_id": f"placebo:{ev.event_id}", "game_id": gid2,
                     "report_ts_utc": rep.strftime("%Y-%m-%dT%H:%M:%SZ")})
    return pd.DataFrame(rows).drop(columns=["Index"], errors="ignore")


def pre_share(m: pd.DataFrame) -> pd.Series:
    """Spec §5 H3 secondary: share of the total signed move before the report, for events whose total move in the
    news direction is at least one tick (1 pt); undefined otherwise."""
    tot = m.pre + m.post
    return (m.pre / tot).where(tot >= 0.01)


def economic(m: pd.DataFrame, trades: pd.DataFrame | None, e: pd.DataFrame, games: pd.DataFrame) -> dict:
    """Spec §5/§7 economic significance: H1/H2 means next to half the effective spread (trade-side estimate)."""
    if trades is None or not len(trades) or not len(m):
        return {"note": "no trades"}
    from spread import signed_spread, team_scale
    tip = games.set_index("game_id").tipoff_utc
    team = e.set_index("event_id").team
    sp = {}
    for gid, tg in trades[trades.game_id.isin(set(m.game_id))].groupby("game_id"):
        evs = m[m.game_id == gid].event_id
        t0 = pd.Timestamp(tip[gid])
        sp[gid] = signed_spread(team_scale(tg, team[evs.iloc[0]]), t0 - pd.Timedelta(hours=2), t0)
    half = pd.Series(sp).dropna() / 2
    if half.empty:
        return {"note": "no game with both buyer- and seller-initiated trades"}
    hs = float(half.median())
    out = {"games_with_spread": int(half.size), "half_spread_median": hs}
    for key in ("post", "pre"):
        x = m[key].dropna()
        out[f"{key}_mean_minus_half_spread"] = float(x.mean() - hs)
        out[f"{key}_economically_significant_for_taker"] = bool(x.mean() > hs)
    return out


def summarise(d: pd.DataFrame, col: str, draws: int, cluster: str = "date") -> dict:
    if col not in d.columns:
        return {"n": 0, "note": "no eligible events"}
    d = d.dropna(subset=[col])
    if len(d) < 5:
        return {"n": int(len(d)), "note": "too few events"}
    est, boots = cluster_bootstrap(d, lambda x: x[col].mean(), cluster=cluster, draws=draws)
    icc, n_eff = design_effect(d, col, cluster)
    sd = float(d[col].std(ddof=1))
    lo, hi = np.percentile(boots, [2.5, 97.5]); lo90, hi90 = np.percentile(boots, [5, 95])
    return {"n": int(len(d)), "n_clusters": int(d[cluster].nunique()), "estimate": est, "ci95": [lo, hi],
            "p_one_sided": one_sided_p(est, boots, True), "icc": icc, "n_eff": n_eff, "sd": sd,
            "mde": mde(sd, n_eff), "equivalent_within_1pt": bool(lo90 > -EQUIV and hi90 < EQUIV)}


def h3(m: pd.DataFrame, draws: int, cluster: str = "date") -> dict:
    if "post" not in m.columns:
        return {"note": "no eligible events"}
    d = m.dropna(subset=["post"])
    if d.social_first.sum() < 5 or (~d.social_first).sum() < 5:
        return {"note": "not enough social-first events (social layer not joined yet or too few)",
                "n_social_first": int(d.social_first.sum())}
    est, boots = cluster_bootstrap(d, stratified_diff, cluster=cluster, draws=draws)
    raw = d[d.social_first].post.mean() - d[~d.social_first].post.mean()
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    return {"estimate": est, "ci95": [lo, hi], "p_one_sided": one_sided_p(est, boots[~np.isnan(boots)], greater=False),
            "unadjusted_difference": raw, "n_social_first": int(d.social_first.sum()), "n_other": int((~d.social_first).sum())}


def analyse(e, prices, social, trades, prev, draws, published=None, use_vwap=False, cluster="date",
            h3_games: set[str] | None = None, off_shift=pd.Timedelta(0)):
    m = moves(e, prices, social, prev, off_shift=off_shift, trades=trades, published=published, use_vwap=use_vwap)
    if len(m):
        m = m.merge(e[["event_id", "stratum", "mins"]], on="event_id")
    # H3 sample (spec §5): only games whose social coverage is complete on every monitored platform
    mh = m if h3_games is None or not len(m) else m[m.game_id.isin(h3_games)]
    res = {"H1_post": summarise(m, "post", draws, cluster), "H2_pre": summarise(m, "pre", draws, cluster),
           "H3_post_diff": h3(mh, draws, cluster) if len(mh) else {"note": "no events with complete social coverage"},
           "H3_sample": {"events": int(len(m)), "with_complete_coverage": int(len(mh)), "excluded": int(len(m) - len(mh))}}
    if len(mh) and "post" in mh.columns:
        sec = mh.assign(pre_share=pre_share(mh)).dropna(subset=["pre_share"])
        if sec.social_first.sum() >= 5 and (~sec.social_first).sum() >= 5:
            est, boots = cluster_bootstrap(sec, lambda d: stratified_diff(d, col="pre_share"), cluster=cluster, draws=draws)
            lo, hi = np.nanpercentile(boots, [2.5, 97.5])
            res["H3b_pre_share_diff"] = {"estimate": est, "ci95": [lo, hi], "n": int(len(sec)),
                                         "note": "secondary (not in the Holm family): social-first minus other"}
    ps = {k: res[k]["p_one_sided"] for k in res if "p_one_sided" in res[k]}
    res["holm"] = holm(ps, family=3) if ps else {}   # spec §5: Holm across three, even if one is not estimable
    return m, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--role", choices=SEASONS, required=True)
    ap.add_argument("--draws", type=int, default=10_000)
    a = ap.parse_args()
    cutoff = check_lock(a.role)
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    # spec §4: a month without collected posts is "not collected", never "no report" -> every monitored platform
    gaps = {p: missing_social_months(games, SEASONS[a.role], cutoff, platform=p) for p in MONITORED}
    gaps = {p: g for p, g in gaps.items() if g}
    if gaps and a.role == "confirmatory":
        raise SystemExit(f"Refusing: social posts not imported for {gaps} (H3 would misclassify those events).")
    events, prices, social, trades = (read_table(t) for t in ("official_events", "market_prices", "social_posts", "trades"))
    social = social if len(social) else None
    e, drops = eligible(events, games, prices, build_minutes(), SEASONS[a.role], cutoff)
    prev = prev_report_times(e)
    h3_games = complete_coverage_games(read_table("collection_windows"))
    m, res = analyse(e, prices, social, trades, prev, a.draws, h3_games=h3_games)
    res["economic"] = economic(m, trades, e, games)
    # exploratory (spec §7): publication window vs strictly after it, alternative horizons, paired pre vs post
    if len(m):
        m["pre_minus_post"] = m.pre - m.post
        res["exploratory_horizons"] = {c: {k: v for k, v in summarise(m, c, a.draws).items()
                                           if k in ("n", "estimate", "ci95", "n_eff")}
                                       for c in ("post_0_5", "post_5_30", "post_15", "post_60", "pre_minus_post")
                                       if c in m}
    if len(m):
        k = m.merge(e[["event_id", "team"]], on="event_id").groupby(["game_id", "team", "t_off"]).event_id.transform("size")
        res["overlap_diagnostic"] = {"events": int(len(m)), "events_sharing_a_report_and_team": int((k > 1).sum()),
                                     "distinct_report_team_windows": int(m.merge(e[["event_id", "team"]], on="event_id")
                                                                         .drop_duplicates(["game_id", "team", "t_off"]).shape[0])}
    res = {"role": a.role, "seasons": SEASONS[a.role], "cutoff": cutoff, "social_import": social_import(),
           "spec_sha256": spec_hash(), "eligibility": drops, **res}
    # exploratory: what resting quotes gave up, and trading costs
    if len(m) and "lp_loss_usd" in m.columns:
        lp = m.lp_loss_usd.dropna()
        # several players in one report share the same trades: count each (game, team, window, direction) once
        grp = m.merge(e[["event_id", "team"]], on="event_id").dropna(subset=["lp_loss_usd"]) \
            .drop_duplicates(["game_id", "team", "t_start", "t_off", "s"])
        res["exploratory_lp_loss"] = {"events": int(len(lp)), "total_usd_counting_each_trade_window_once": float(grp.lp_loss_usd.sum()),
                                      "distinct_trade_windows": int(len(grp)),
                                      "total_usd_naive_sum_over_events": float(lp.sum()), "mean_usd": float(lp.mean()) if len(lp) else None,
                                      "median_usd": float(lp.median()) if len(lp) else None, "share_positive": float((lp > 0).mean()) if len(lp) else None}
        res["exploratory_roll_spread_median"] = float(m.roll_spread.median()) if m.roll_spread.notna().any() else None
        res["exploratory_social_lead_min_median"] = float(m.lead_min.dropna().median()) if m.lead_min.notna().any() else None
    # sensitivities (spec section 8)
    sens = {}
    pub = published_times(e)
    if len(pub):
        sens["published_time"] = analyse(e, prices, social, trades, prev, a.draws, published=pub, h3_games=h3_games)[1]
    sens["vwap_10min"] = analyse(e, prices, social, trades, prev, a.draws, use_vwap=True, h3_games=h3_games)[1]
    sens["game_cluster"] = analyse(e, prices, social, trades, prev, a.draws, cluster="game_id", h3_games=h3_games)[1]
    # overlapping events (spec §8): several players in one report share one price move
    key = ["game_id", "team", "report_ts_utc"]
    size = e.groupby(key).event_id.transform("size")
    sens["isolated_events_only"] = analyse(e[size == 1], prices, social, trades, prev, a.draws, h3_games=h3_games)[1]
    sens["one_event_per_report_team_direction"] = analyse(e.drop_duplicates(key + ["s"]), prices, social, trades, prev,
                                                          a.draws, h3_games=h3_games)[1]
    sens["h3_incomplete_coverage_as_not_social_first"] = analyse(e, prices, social, trades, prev, a.draws)[1]
    # placebos (spec §8): both should be about 0
    # the previous-report boundary moves with T_off, so the pre window is defined exactly as for real events
    prev_shift = pd.Series({k: str(pd.Timestamp(v) - pd.Timedelta(hours=3)) for k, v in prev.items()}, dtype=object)
    sens["placebo_shift_minus_3h"] = analyse(e, prices, None, trades, prev_shift, a.draws,
                                             off_shift=pd.Timedelta(hours=-3))[1]
    pe = placebo_events(e, events, games)
    if len(pe):
        sens["placebo_no_change_day"] = analyse(pe, prices, None, trades, pd.Series(dtype=object), a.draws)[1]
    if HOLDOUT.exists():
        held = set(pd.read_csv(HOLDOUT, usecols=["slug", "split"]).query("split == 'test'").slug)
        sens["without_earlier_holdout_games"] = analyse(e[~e.game_id.isin(held)], prices, social, trades, prev, a.draws, h3_games=h3_games)[1]
    res["sensitivities"] = {k: {h: {kk: v.get(kk) for kk in ("n", "estimate", "ci95", "p_one_sided")} for h, v in r.items() if h.startswith("H")}
                            for k, r in sens.items()}
    out_dir = DATA / "results" / a.role
    out_dir.mkdir(parents=True, exist_ok=True)
    m.to_csv(out_dir / "event_moves.csv", index=False)
    (out_dir / "summary.json").write_text(json.dumps(res, indent=1, default=float))
    # evidence rows for the app
    tier = "exploratory (development season)" if a.role == "development" else "confirmatory (pre-registered)"
    rows = []
    for key, name in (("H1_post", "Price move in the 30 min after the official report"),
                      ("H2_pre", "Price move in the 2 h before the official report")):
        r = res[key]
        if "estimate" in r:
            verdict = ("moves in the news direction" if r["ci95"][0] > 0 else
                       "no meaningful effect (within ±1 pt)" if r["equivalent_within_1pt"] else "inconclusive")
            rows.append({"name": name, "tier": tier, "estimate": r["estimate"], "lo": r["ci95"][0], "hi": r["ci95"][1],
                         "n": r["n"], "n_eff": r["n_eff"], "mde": r["mde"], "verdict": verdict})
    site = ROOT / "product" / "app" / "site" / "data"
    site.mkdir(parents=True, exist_ok=True)
    (site / "evidence.json").write_text(json.dumps({"rows": rows, "lp_loss": res.get("exploratory_lp_loss"),
                                                    "note": f"Eligibility: {drops}. Moves are signed (positive = the direction the news implies), in win-probability units."}, default=float))
    print(json.dumps({k: res[k] for k in ("eligibility", "H1_post", "H2_pre", "H3_post_diff", "holm")}, indent=1, default=float))


if __name__ == "__main__":
    main()
