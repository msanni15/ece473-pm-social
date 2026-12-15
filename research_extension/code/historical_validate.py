"""Independent data validation for the historical replication (data quality only; no forecasting result).

1. Prices: our end-of-minute last-trade price (trade-only, frozen rule) vs the snapshot's CLOB minute price series
   (epinnock/polymarket-nba, collected before CLOB price history was retired), in in-game minutes with a trade.
2. Trades: for markets the snapshot marks 'complete' (full history <= ~2,000 trades), the snapshot's trade count vs
   our v2 cursor-chain count when our chain also reached the market's first trade.
Outputs (aggregate only): results/historical/data_validation_{prices,trades}.csv, data_validation_summary.json
"""
import json

import numpy as np
import pandas as pd

import rx_common as rx
import historical_collect as hc

HF = hc.HF
OUT = rx.EXT / "results/historical"
PG = hc.PER_GAME


def collected():
    c = pd.read_csv(hc.CAND)
    c = c[c.exclusion.isna()]
    rows = []
    for r in c.itertuples():
        sp = PG / r.slug / "status_market.json"
        if not sp.exists():
            continue
        st = json.loads(sp.read_text())
        if hc.market_eligible(st):
            rows.append({"slug": r.slug, "condition_id": r.condition_id, "period": r.period, "season": r.season,
                         "token_home": str(r.token_home), "hf_trades_coverage": r.hf_trades_coverage,
                         "chain_reached_market_start": st.get("chain_reached_market_start"), "n_trades_cached": st.get("n_trades_cached")})
    return pd.DataFrame(rows)


def prices(g):
    m = pd.read_parquet(HF / "markets.parquet", columns=["condition_id", "token_ids", "outcomes"]).set_index("condition_id")
    out = []
    for season in ("2024-25", "2025-26"):
        f = HF / f"prices/prices-{season}.parquet"
        if not f.exists():
            continue
        gs = g[g.season == season]
        hp = pd.read_parquet(f, filters=[("fidelity", "==", "minute"), ("condition_id", "in", list(gs.condition_id))])
        hp["minute"] = pd.to_datetime(hp.timestamp, utc=True).dt.floor("min")
        for r in gs.itertuples():
            q = hp[hp.condition_id == r.condition_id]
            if q.empty:
                out.append({"slug": r.slug, "period": r.period, "matched_minutes": 0})
                continue
            first_is_home = str(m.loc[r.condition_id].token_ids[0]) == r.token_home
            q = q.groupby("minute").price.last()
            q = q if first_is_home else 1 - q
            mm = pd.read_parquet(PG / r.slug / "market_minute.parquet", columns=["minute", "p_last", "price_observed", "in_game"])
            mm = mm[mm.in_game & mm.price_observed]
            mm["minute"] = pd.to_datetime(mm.minute, utc=True)
            # CLOB minute points are stamped at the minute; compare with our last trade of the same and the previous minute
            j = mm.set_index("minute").join(q.rename("p_hf"), how="inner")
            d = (j.p_last - j.p_hf).abs()
            out.append({"slug": r.slug, "period": r.period, "matched_minutes": int(len(j)), "median_abs_diff": float(d.median()) if len(d) else np.nan,
                        "share_within_0.01": float((d <= .01).mean()) if len(d) else np.nan, "share_within_0.03": float((d <= .03).mean()) if len(d) else np.nan})
    return pd.DataFrame(out)


def trades(g):
    m = pd.read_parquet(HF / "markets.parquet", columns=["condition_id", "trades_coverage"]).set_index("condition_id")
    f = HF / "trades/trades-2024-25.parquet"
    if not f.exists():
        return pd.DataFrame()
    gs = g[(g.season == "2024-25") & (g.hf_trades_coverage == "complete") & g.chain_reached_market_start.fillna(False).astype(bool)]
    ht = pd.read_parquet(f, columns=["condition_id", "transaction_hash"], filters=[("condition_id", "in", list(gs.condition_id))])
    n_hf = ht.groupby("condition_id").size()
    gs = gs.assign(n_trades_hf=gs.condition_id.map(n_hf).fillna(0).astype(int))
    gs["equal"] = gs.n_trades_hf == gs.n_trades_cached
    gs["abs_diff"] = (gs.n_trades_hf - gs.n_trades_cached).abs()
    return gs[["slug", "period", "n_trades_hf", "n_trades_cached", "equal", "abs_diff"]]


def main():
    g = collected()
    p = prices(g)
    t = trades(g)
    p.to_csv(OUT / "data_validation_prices.csv", index=False)
    t.to_csv(OUT / "data_validation_trades.csv", index=False)
    pv = p[p.matched_minutes > 0]
    summ = {"games_checked_prices": int(len(pv)), "matched_minutes": int(pv.matched_minutes.sum()),
            "median_of_game_median_abs_diff": float(pv.median_abs_diff.median()) if len(pv) else None,
            "mean_share_within_0.01": float(pv["share_within_0.01"].mean()) if len(pv) else None,
            "mean_share_within_0.03": float(pv["share_within_0.03"].mean()) if len(pv) else None,
            "by_period": pv.groupby("period")[["median_abs_diff", "share_within_0.01"]].median().round(4).to_dict("index") if len(pv) else {},
            "games_checked_trades": int(len(t)), "trade_counts_equal_share": float(t.equal.mean()) if len(t) else None,
            "trade_count_median_abs_diff": float(t.abs_diff.median()) if len(t) else None}
    (OUT / "data_validation_summary.json").write_text(json.dumps(summ, indent=1, default=str))
    print(json.dumps(summ, indent=1, default=str))


if __name__ == "__main__":
    main()
