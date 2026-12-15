"""Independent verification of the reconstructed minute prices and investigation of > 3-cent discrepancies with the
snapshot's CLOB minute points (data quality only; no forecasting result).

A. Independent recomputation: from each eligible game's stored raw trades, recompute the end-of-minute last-trade
   home price with separate code (no shared helper) and compare it with market_minute.p_last in every minute with a trade.
B. Discrepancy anatomy: for every in-game snapshot point (stamped a few seconds into a minute) compare the snapshot price
   with (i) our end-of-minute price of the same minute, (ii) our end-of-minute price of the previous minute and
   (iii) our last trade at or before the snapshot's exact timestamp (reconstructed from our trades). Discrepancies > 3 cents
   are characterised by intra-minute price range, trades in the minute and seconds since the last trade, and games are
   screened for token inversion (|ours - (1 - snapshot)| << |ours - snapshot|).
Outputs (aggregate only): results/historical/price_check_{recompute,anatomy,games}.csv, price_check_summary.json
"""
import json

import numpy as np
import pandas as pd

import rx_common as rx
import historical_collect as hc
import historical_validate as hv

OUT = rx.EXT / "results/historical"


def main():
    g = hv.collected()
    m = pd.read_parquet(hc.HF / "markets.parquet", columns=["condition_id", "token_ids"]).set_index("condition_id")
    hp = {s: pd.read_parquet(hc.HF / f"prices/prices-{s}.parquet", filters=[("fidelity", "==", "minute"),
                                                                            ("condition_id", "in", list(g[g.season == s].condition_id))])
          for s in ("2024-25", "2025-26")}
    rec, anat, games = [], [], []
    for r in g.itertuples():
        d = hc.PER_GAME / r.slug
        tr = pd.read_parquet(d / "trades.parquet")
        mm = pd.read_parquet(d / "market_minute.parquet")
        mm["minute"] = pd.to_datetime(mm.minute, utc=True)
        # A. independent recomputation (own code): order by timestamp, ties kept in stored order
        t = tr[["ts", "price_home"]].copy()
        t["ts"] = pd.to_datetime(t.ts, utc=True)
        t = t.reset_index().sort_values(["ts", "index"])
        last = t.assign(minute=t.ts.dt.floor("min")).groupby("minute").price_home.last()
        j = mm[mm.price_observed].set_index("minute").p_last.to_frame().join(last.rename("indep"), how="left")
        diff = (j.p_last - j.indep).abs()
        ties = t.assign(sec=t.ts.dt.floor("s")).groupby("sec").price_home.nunique()
        rec.append({"slug": r.slug, "period": r.period, "minutes_with_trade": int(len(j)), "exact_match": int((diff < 1e-12).sum()),
                    "max_abs_diff": float(diff.max()) if len(diff) else np.nan,
                    "seconds_with_conflicting_same_second_prices": int((ties > 1).sum())})
        # B. anatomy versus snapshot points
        if r.season not in hp:
            continue
        q = hp[r.season][hp[r.season].condition_id == r.condition_id].copy()
        if q.empty:
            continue
        q["ts"] = pd.to_datetime(q.timestamp, utc=True)
        first_home = str(m.loc[r.condition_id].token_ids[0]) == r.token_home
        q["hf"] = q.price if first_home else 1 - q.price
        q["minute"] = q.ts.dt.floor("min")
        ing = mm.set_index("minute")
        q = q[q.minute.isin(ing.index[ing.in_game])]
        if q.empty:
            continue
        q["ours_end"] = q.minute.map(ing.p_home)
        q["ours_prev_end"] = (q.minute - pd.Timedelta(minutes=1)).map(ing.p_home)
        tt = t.sort_values("ts")
        idx = np.searchsorted(tt.ts.to_numpy(), q.ts.to_numpy(), side="right") - 1
        q["ours_at_ts"] = np.where(idx >= 0, tt.price_home.to_numpy()[np.clip(idx, 0, None)], np.nan)
        q["secs_since_trade"] = np.where(idx >= 0, (q.ts.to_numpy() - tt.ts.to_numpy()[np.clip(idx, 0, None)]) / np.timedelta64(1, "s"), np.nan)
        rng_ = t.assign(minute=t.ts.dt.floor("min")).groupby("minute").price_home.agg(lambda s: s.max() - s.min())
        q["intra_minute_range"] = q.minute.map(rng_).fillna(0)
        q["trades_in_minute"] = q.minute.map(ing.n_trades)
        q["slug"], q["period"] = r.slug, r.period
        anat.append(q[["slug", "period", "hf", "ours_end", "ours_prev_end", "ours_at_ts", "secs_since_trade", "intra_minute_range", "trades_in_minute"]])
        e, inv = (q.ours_end - q.hf).abs(), (q.ours_end - (1 - q.hf)).abs()
        games.append({"slug": r.slug, "period": r.period, "points": int(len(q)), "share_gt_3c": float((e > .03).mean()),
                      "median_abs_diff": float(e.median()), "median_abs_diff_if_inverted": float(inv.median()),
                      "possible_inversion": bool(inv.median() < .02 and e.median() > .1)})
    rc, an, gm = pd.DataFrame(rec), pd.concat(anat, ignore_index=True), pd.DataFrame(games)
    an["d_end"] = (an.ours_end - an.hf).abs()
    an["d_prev"] = (an.ours_prev_end - an.hf).abs()
    an["d_at_ts"] = (an.ours_at_ts - an.hf).abs()
    big = an[an.d_end > .03]
    q = lambda s: {"median": round(float(s.median()), 4), "share_le_0.01": round(float((s <= .01).mean()), 3), "share_le_0.03": round(float((s <= .03).mean()), 3)}
    summ = {
        "A_independent_recomputation": {"games": int(len(rc)), "minutes_with_trade": int(rc.minutes_with_trade.sum()),
                                        "exact_matches": int(rc.exact_match.sum()), "share_exact": float(rc.exact_match.sum() / rc.minutes_with_trade.sum()),
                                        "games_all_exact": int((rc.exact_match == rc.minutes_with_trade).sum()),
                                        "max_abs_diff": float(rc.max_abs_diff.max())},
        "B_points_compared": int(len(an)), "B_games": int(len(gm)),
        "B_all_points": {"vs_our_end_of_minute": q(an.d_end), "vs_our_previous_minute": q(an.d_prev), "vs_our_last_trade_at_snapshot_time": q(an.d_at_ts)},
        "B_points_gt_3c_vs_end_of_minute": {"n": int(len(big)), "share": round(float(len(big) / len(an)), 4),
                                            "same_points_vs_last_trade_at_snapshot_time": q(big.d_at_ts),
                                            "median_intra_minute_range": round(float(big.intra_minute_range.median()), 4),
                                            "median_intra_minute_range_other_points": round(float(an[an.d_end <= .03].intra_minute_range.median()), 4),
                                            "median_trades_in_minute": float(big.trades_in_minute.median()),
                                            "median_secs_since_trade_at_snapshot": round(float(big.secs_since_trade.median()), 1)},
        "B_games_possible_token_inversion": int(gm.possible_inversion.sum()),
        "B_games_with_majority_points_gt_3c": int((gm.share_gt_3c > .5).sum())}
    rc.to_csv(OUT / "price_check_recompute.csv", index=False)
    gm.to_csv(OUT / "price_check_games.csv", index=False)
    an.groupby("period")[["d_end", "d_prev", "d_at_ts"]].agg(["median", lambda s: (s <= .03).mean()]).to_csv(OUT / "price_check_anatomy.csv")
    (OUT / "price_check_summary.json").write_text(json.dumps(summ, indent=1, default=str))
    print(json.dumps(summ, indent=1, default=str))


if __name__ == "__main__":
    main()
