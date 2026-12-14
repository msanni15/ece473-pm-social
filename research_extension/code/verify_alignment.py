"""Verification 4: price reconstruction and timestamp alignment (data integrity only, no forecasting).

All collected games are checked; these are data checks, not model evaluations.
"""
import json

import numpy as np
import pandas as pd

import rx_common as rx
import rx_data as dd
import rx_framework as fw

EXP = dd.EXP
OUT = rx.EXT / "results/phase1/verification"
man = pd.read_csv(EXP / "split_manifest.csv").set_index("slug")
res = {}

m = pd.read_parquet(EXP / "market_minute.parquet")
m["minute"] = rx.utc(m.minute)
tr = pd.read_parquet(EXP / "trades.parquet")
tr["ts"] = rx.utc(tr.ts)
cand = dd.candidates().set_index("slug")

# 1. Independent recomputation: price at the END of minute t = last trade with ts < minute+1 (strict)
tr = tr.sort_values(["slug", "ts"], kind="stable").reset_index(drop=True)
chk = []
for slug, g in m.groupby("slug"):
    t = tr[tr.slug == slug]
    tsn = t.ts.dt.tz_convert(None).to_numpy()
    ends = (g.minute + pd.Timedelta(minutes=1)).dt.tz_convert(None).to_numpy()
    idx = np.searchsorted(tsn, ends, side="left") - 1        # trades strictly before minute end
    inwin = tsn >= g.minute.min().tz_convert(None).to_datetime64()
    first_in_window = np.argmax(inwin) if inwin.any() else len(t)
    p = np.where(idx >= first_in_window, t.price_home.to_numpy()[np.clip(idx, 0, None)], np.nan)
    chk.append(pd.DataFrame({"slug": slug, "minute": g.minute.to_numpy(), "p_recomputed": p, "p_home": g.p_home.to_numpy(),
                             "in_game": g.in_game.to_numpy(), "price_observed": g.price_observed.to_numpy()}))
chk = pd.concat(chk, ignore_index=True)
both = chk.dropna(subset=["p_recomputed", "p_home"])
res["minutes_checked"] = int(len(chk))
res["minutes_price_mismatch_vs_independent_recompute"] = int((~np.isclose(both.p_recomputed, both.p_home)).sum())
res["minutes_missing_in_one_only"] = int((chk.p_recomputed.isna() != chk.p_home.isna()).sum())
res["max_abs_diff"] = float((both.p_recomputed - both.p_home).abs().max())
# stale (carried-forward) minutes
ing = chk[chk.in_game]
res["in_game_minutes"] = int(len(ing))
res["in_game_minutes_without_trade_share"] = float((~ing.price_observed).mean())
gaps = []
for slug, g in m[m.in_game].groupby("slug"):
    run = (~g.price_observed).astype(int)
    grp = (run.diff() != 0).cumsum()
    gaps.append(run.groupby(grp).sum().max())
res["longest_in_game_run_without_trade_minutes_median_max"] = [int(np.median(gaps)), int(np.max(gaps))]
res["in_game_minutes_before_first_trade"] = int(ing.p_home.isna().sum())

# 2. Timestamp precision of trades
sub = tr.ts.dt.microsecond + tr.ts.dt.nanosecond
res["trade_timestamps_whole_seconds_share"] = float((sub == 0).mean())

# 3. Outcome-token consistency
res["trades_on_unknown_token"] = int(tr.token_side.isna().sum())
res["trades_price_home_consistent_with_token_rule"] = bool(np.allclose(
    tr.price_home, np.where(tr.token_side == "home", tr.price.astype(float), 1 - tr.price.astype(float))))
tok = tr.assign(minute=tr.ts.dt.floor("min")).groupby(["slug", "minute", "token_side"]).price_home.median().unstack()
tok = tok.dropna()
d = (tok["home"] - tok["away"]).abs()
res["minutes_with_both_tokens_traded"] = int(len(d))
res["home_vs_away_token_implied_price_abs_diff_median_p95_max"] = [float(d.median()), float(d.quantile(.95)), float(d.max())]
res["share_minutes_token_prices_within_2c"] = float((d <= .02).mean())
mid = tok.mean(axis=1)
res["share_token_disagreement_gt_10c_when_price_between_10_90"] = float(((d > .10) & mid.between(.1, .9)).mean())
# token ids vs Gamma outcome labels (the candidate table matches tokens to team nicknames by label)
lab_ok = []
for slug, r in cand.iterrows():
    if isinstance(r.get("outcome_home"), str):
        lab_ok.append(r.outcome_home == rx.TEAMS[r.home][1] and r.outcome_away == rx.TEAMS[r.away][1])
res["token_labels_match_team_nicknames_share"] = float(np.mean(lab_ok))

# 4. Social timestamps
p = pd.read_parquet(EXP / "bluesky_posts_std.parquet", columns=["slug", "uri", "created_at", "indexed_at", "observable_at", "sort_at", "retained"])
lag = (p.indexed_at - p.created_at).dt.total_seconds()
res["posts"] = int(len(p))
res["indexed_minus_created_seconds_q01_q50_q99"] = [float(lag.quantile(q)) for q in (.01, .5, .99)]
res["share_created_after_indexed_by_gt_60s"] = float((lag < -60).mean())
res["share_indexed_after_created_by_gt_60s"] = float((lag > 60).mean())
res["share_posts_whose_minute_changes_under_observable_at"] = float((p.observable_at.dt.floor("min") != p.sort_at.dt.floor("min")).mean())
res["observable_at_never_earlier_than_either_timestamp"] = bool(((p.observable_at >= p.created_at) & (p.observable_at >= p.indexed_at)).all())

# 5. ESPN early/late stamped plays (sequence order vs wall clock)
ev = pd.read_parquet(EXP / "events.parquet")
ev["ts"] = rx.utc(ev.ts)
rows = []
for slug, g in ev.groupby("slug", sort=False):
    g = g.reset_index(drop=True)
    prev_max = g.ts.cummax().shift(1)
    nxt_min = g.ts[::-1].cummin()[::-1].shift(-1)
    early = (prev_max - g.ts).dt.total_seconds() > 60          # stamped >60 s before an EARLIER play in sequence
    late = (g.ts - nxt_min).dt.total_seconds() > 60            # stamped >60 s after a LATER play in sequence
    rows.append({"slug": slug, "split": man.split.get(slug), "plays": len(g),
                 "early_stamped": int(early.sum()), "early_stamped_scoring": int((early & g.scoring_play).sum()),
                 "late_stamped": int(late.sum()), "late_stamped_scoring": int((late & g.scoring_play).sum())})
espn = pd.DataFrame(rows)
espn.to_csv(OUT / "espn_stamp_order_by_game.csv", index=False)
res["espn_by_split"] = espn.groupby("split")[["plays", "early_stamped", "early_stamped_scoring", "late_stamped", "late_stamped_scoring"]].sum().to_dict("index")

# 6. Identical observations across compared models (validation predictions)
for h in fw.HORIZONS:
    pr = pd.read_parquet(rx.EXT / f"results/phase1/benchmarks/validation_predictions_h{h}.parquet")
    res[f"validation_h{h}_rows_all_models_nonmissing_and_identical"] = bool(pr[["M0", "M1", "M2", "M3", "y"]].notna().all().all()
                                                                       and not pr.duplicated(["slug", "minute"]).any())
(OUT / "alignment_verification.json").write_text(json.dumps(res, indent=2, default=str))
print(json.dumps(res, indent=1, default=str))
