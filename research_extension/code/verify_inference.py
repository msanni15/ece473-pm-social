"""Verification 2, 5, 6: power/MDE, RMSE-vs-MAE diagnosis, dependence-robust inference.

Uses DEVELOPMENT and VALIDATION data only:
  (a) the corrected November evaluation inside the original 66 games (development data), and
  (b) the existing development->validation predictions (validation_predictions_h*.parquet).
No test game is read.
"""
import json

import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import norm

import rx_common as rx
import rx_data as dd
import rx_framework as fw
from phase1_corrections import FEATS, split, variant_panels

OUT = rx.EXT / "results/phase1/verification"
OUT.mkdir(parents=True, exist_ok=True)
BEN = rx.EXT / "results/phase1/benchmarks"
Z80, Z90 = norm.ppf(.975) + norm.ppf(.80), norm.ppf(.975) + norm.ppf(.90)
Z80_HOLM3 = norm.ppf(1 - .05 / 6) + norm.ppf(.80)     # most stringent Holm step, 3 tests
GRID = [34, 62, 66, 87, 110, 149, 202, 250, 351]
man = pd.read_csv(dd.EXP / "split_manifest.csv").set_index("slug")
assert True


def game_losses(pr, a, b, power=2):
    d = pd.DataFrame({"a": np.abs(pr[a] - pr.y) ** power, "b": np.abs(pr[b] - pr.y) ** power, "slug": pr.slug})
    return d.groupby("slug")[["a", "b"]].sum()


def pct(A, B, power=2):
    r = A / B
    return 100 * ((np.sqrt(r) if power == 2 else r) - 1)


def influence(g, power=2):
    """Per-game linearized contribution to the % change statistic (sums to 0)."""
    A, B = g.a.sum(), g.b.sum()
    lead = 50 * np.sqrt(A / B) if power == 2 else 100 * (A / B)
    return lead * (g.a / A - g.b / B)


def robust_se(g, games_meta, power=2):
    """SE of the % change under several dependence structures (indicator-kernel sandwich)."""
    u = influence(g, power).to_numpy()
    meta = games_meta.loc[g.index]
    n = len(u)
    same_date = meta.game_date_local.to_numpy()[:, None] == meta.game_date_local.to_numpy()[None, :]
    h, a = meta.home.to_numpy(), meta.away.to_numpy()
    share_team = ((h[:, None] == h[None, :]) | (h[:, None] == a[None, :]) | (a[:, None] == h[None, :]) | (a[:, None] == a[None, :]))
    eye = np.eye(n, dtype=bool)
    out = {}
    for name, K in {"game_independent": eye, "same_date_dependent": eye | same_date,
                    "shared_team_dependent": eye | share_team, "same_date_or_shared_team": eye | same_date | share_team}.items():
        v = float(u @ K.astype(float) @ u) * n / (n - 1)
        out[name] = np.sqrt(max(v, 0))
    return out


def resample_se(g, G, power=2, draws=4000, seed=fw.SEED):
    rng = np.random.default_rng(seed)
    A, B = g.a.to_numpy(), g.b.to_numpy()
    idx = rng.integers(0, len(A), size=(draws, G))
    return float(pct(A[idx].sum(1), B[idx].sum(1), power).std(ddof=1))


# ------------------------------------------------------------------ sources of per-game losses
def dev_november_preds():
    variants, _ = variant_panels(True)
    m, s = variants["V4_all_corrections"]
    panel = split(fw.build_panel(m, s))
    preds = {}
    for h in fw.HORIZONS:
        r = fw.model_rows(panel, FEATS, [f"y{h}"])
        tr, te = r[r.cohort.isin(["pilot", "oct24"])], r[r.cohort == "nov34"]
        preds[h] = fw.predict_models(tr, te, fw.MODELS, f"y{h}")
    return preds


def val_preds():
    return {h: pd.read_parquet(BEN / f"validation_predictions_h{h}.parquet") for h in fw.HORIZONS}


def main():
    meta = pd.read_csv(dd.EXP / "games_eligibility.csv").set_index("slug")[["game_date_local", "home", "away"]]
    sources = {"development_nov34_corrected": dev_november_preds(), "validation_87": val_preds()}
    power_rows, dep_rows = [], []
    for src, preds in sources.items():
        for h, pr in preds.items():
            for a, b in [("M3", "M2"), ("M2", "M0")]:
                g = game_losses(pr, a, b)
                se_obs = resample_se(g, len(g))
                rob = robust_se(g, meta)
                dep_rows.append({"source": src, "horizon": h, "model": a, "vs": b, "games": len(g),
                                 "observed_change_pct": pct(g.a.sum(), g.b.sum()), "se_bootstrap": se_obs,
                                 **{f"se_{k}": v for k, v in rob.items()},
                                 "inflation_same_date": rob["same_date_dependent"] / rob["game_independent"],
                                 "inflation_shared_team": rob["shared_team_dependent"] / rob["game_independent"],
                                 "inflation_date_or_team": rob["same_date_or_shared_team"] / rob["game_independent"]})
                for G in GRID:
                    se = resample_se(g, G)
                    power_rows.append({"source": src, "horizon": h, "model": a, "vs": b, "test_games": G,
                                       "se_pct": se, "mde80_pct": Z80 * se, "mde90_pct": Z90 * se,
                                       "mde80_holm3_pct": Z80_HOLM3 * se,
                                       "mde80_pct_date_or_team_dependence": Z80 * se * dep_rows[-1]["inflation_date_or_team"],
                                       "mde80_analytic_sqrt_scaling": Z80 * se_obs * np.sqrt(len(g) / G)})
    pw, dep = pd.DataFrame(power_rows), pd.DataFrame(dep_rows)
    # simple extrapolation of the ORIGINAL audit figure (original features/data, 34 games: 0.385%)
    orig = pd.read_csv(rx.EXT / "audit/power_mde_original.csv")
    o = orig[(orig.task == "signed_price") & (orig.h == 1) & (orig.model == "market_social")].iloc[0]
    pw_naive = pd.DataFrame({"test_games": GRID, "mde80_naive_extrapolation_of_original_0.385": [o.mde_80pct_power_pct * np.sqrt(34 / G) for G in GRID]})
    pw.to_csv(OUT / "power_verification.csv", index=False)
    pw_naive.to_csv(OUT / "power_naive_extrapolation.csv", index=False)
    dep.to_csv(OUT / "dependence_robust_se.csv", index=False)

    # ---------------------------------------------- RMSE vs MAE diagnosis (validation predictions, 1 and 5 min)
    diag, cond, contrib = [], [], []
    m = pd.read_parquet(dd.EXP / "market_minute.parquet", columns=["slug", "minute", "logit_p"])
    m["minute"] = rx.utc(m.minute)
    for h, pr in val_preds().items():
        pr = pr.copy()
        pr["minute"] = rx.utc(pr.minute)
        pr = pr.merge(m, on=["slug", "minute"], how="left", validate="one_to_one")
        y = pr.y
        diag.append({"horizon": h, "rows": len(pr), "share_target_exactly_zero": float((y == 0).mean()),
                     "median_target": float(y.median()), "mean_target": float(y.mean()),
                     "share_abs_target_below_0.05": float((y.abs() < .05).mean()),
                     "kurtosis_target": float(y.kurt()),
                     "share_rows_where_M2_has_lower_abs_error_than_M0": float(((pr.M2 - y).abs() < (pr.M0 - y).abs()).mean()),
                     "share_rows_where_M2_has_higher_abs_error_than_M0": float(((pr.M2 - y).abs() > (pr.M0 - y).abs()).mean()),
                     "median_abs_M2_prediction": float(pr.M2.abs().median())})
        q = pd.qcut(y.abs().rank(method="first"), 10, labels=False)
        tot_se = ((pr.M2 - y) ** 2 - (pr.M0 - y) ** 2).sum()
        tot_ae = ((pr.M2 - y).abs() - (pr.M0 - y).abs()).sum()
        for k in range(10):
            s = pr[q == k]
            contrib.append({"horizon": h, "abs_target_decile": k + 1, "abs_target_range": f"{s.y.abs().min():.3f}-{s.y.abs().max():.3f}",
                            "share_of_total_squared_error_change": float(((s.M2 - s.y) ** 2 - (s.M0 - s.y) ** 2).sum() / tot_se),
                            "share_of_total_absolute_error_change": float(((s.M2 - s.y).abs() - (s.M0 - s.y).abs()).sum() / tot_ae),
                            "mean_sq_error_change": float(((s.M2 - s.y) ** 2 - (s.M0 - s.y) ** 2).mean()),
                            "mean_abs_error_change": float(((s.M2 - s.y).abs() - (s.M0 - s.y).abs()).mean())})
        pb = pd.qcut(pr.M2.rank(method="first"), 10, labels=False)
        for k in range(10):
            s = pr[pb == k]
            cond.append({"horizon": h, "M2_prediction_decile": k + 1, "mean_prediction": float(s.M2.mean()),
                         "mean_target": float(s.y.mean()), "median_target": float(s.y.median()),
                         "share_target_zero": float((s.y == 0).mean())})
        # probability-scale metric on identical rows
        pp = pr.copy()
        for mdl in ("M0", "M1", "M2", "M3"):
            pp[mdl] = expit(pp.logit_p + pp[mdl])
        pp["y"] = expit(pp.logit_p + pp.y)
        dates = man.game_date_local
        for a, b in [("M2", "M0"), ("M3", "M2")]:
            r = fw.compare(pp, a, b, dates, {"horizon": h, "metric_scale": "probability"})
            diag[-1][f"prob_scale_{a}_vs_{b}_rmse_pct"] = r["rmse_change_pct"]
            diag[-1][f"prob_scale_{a}_vs_{b}_ci"] = f"[{r['rmse_ci_low']:.2f}, {r['rmse_ci_high']:.2f}]"
            diag[-1][f"prob_scale_{a}_vs_{b}_mae_pct"] = r["mae_change_pct"]
    pd.DataFrame(diag).to_csv(OUT / "rmse_vs_mae_diagnosis.csv", index=False)
    pd.DataFrame(contrib).to_csv(OUT / "rmse_vs_mae_by_abs_target_decile.csv", index=False)
    pd.DataFrame(cond).to_csv(OUT / "conditional_mean_vs_median_by_prediction_decile.csv", index=False)

    show = pw[(pw.model == "M3") & (pw.horizon == 1)].pivot_table(index="test_games", columns="source", values="mde80_pct")
    print(show.round(3).join(pw_naive.set_index("test_games").round(3)))
    print(pw[(pw.model == "M3") & (pw.test_games == 202)][["source", "horizon", "se_pct", "mde80_pct", "mde90_pct", "mde80_holm3_pct", "mde80_pct_date_or_team_dependence"]].round(3).to_string(index=False))
    print(dep.round(3).to_string(index=False))
    print(pd.DataFrame(diag).round(3).T.to_string())
    print(pd.DataFrame(contrib)[lambda d: d.horizon == 1].round(3).to_string(index=False))
    print(pd.DataFrame(cond)[lambda d: d.horizon == 1].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
