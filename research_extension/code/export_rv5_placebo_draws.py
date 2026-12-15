"""Export the 200 per-draw placebo values behind the logged rv5 placebo result (results/final/placebo_tests.csv).

The final run (phase3_holdout.py --mode final) saved only summary statistics of each placebo distribution.
This script re-executes the SAME pre-specified rv5 placebo deterministically - same frozen panel, same rows,
same models (A2 vs A2 + ACT + CONTENT), same block-shift routine and the same seed (473) - and keeps the
individual draws. It fits no new model, changes no specification and is not a new test: it refuses to write
anything unless the actual effect, placebo mean, 2.5%/97.5% quantiles and placebo p-value reproduce the
logged row exactly (tolerance 1e-9).

Output: results/final/rv5_placebo_draws.csv
"""
import hashlib

import numpy as np
import pandas as pd

import rx_common as rx
import rx_framework as fw
import phase3_holdout as ph

TOL = 1e-9


def placebo_draws(train, test, base_feats, extra_feats, target, n=200, seed=fw.SEED):
    """Line-for-line copy of rx_framework.placebo_test that also returns the per-draw values."""
    rng = np.random.default_rng(seed)
    base = fw.fit_predict(train, test, base_feats, target, "ridge")
    y = test[target].to_numpy()

    def pct(pred):
        return 100 * (np.sqrt(np.mean((pred - y) ** 2)) / np.sqrt(np.mean((base - y) ** 2)) - 1)

    actual = pct(fw.fit_predict(train, test, base_feats + extra_feats, target, "ridge"))
    dist = []
    for _ in range(n):
        tr = fw.placebo_shift(train, extra_feats, rng)
        te = fw.placebo_shift(test, extra_feats, rng)
        dist.append(pct(fw.fit_predict(tr, te, base_feats + extra_feats, target, "ridge")))
    return actual, np.array(dist)


def main():
    assert hashlib.sha256(ph.SPEC.read_bytes()).hexdigest() == ph.SPEC_SHA, "approved spec changed"
    p = ph.load("final", rx.EXT / "data/processed/social/minute_panel.parquet")
    G, A2 = ph.G, ph.G["TRADE_A2"]
    rows = fw.model_rows(p, list(dict.fromkeys(A2 + G["ALL"])), ["rv5"]).sort_values(["slug", "minute"]).reset_index(drop=True)
    tr, te = rows[rows.role == "train"].reset_index(drop=True), rows[rows.role == "test"].reset_index(drop=True)
    actual, dist = placebo_draws(tr, te, A2, G["ACT"] + G["CONTENT"], "rv5", n=200)

    logged = pd.read_csv(rx.EXT / "results/final/placebo_tests.csv").query("target == 'rv5'").iloc[0]
    check = {"actual_change_pct": actual, "placebo_mean": dist.mean(), "placebo_q025": np.quantile(dist, .025),
             "placebo_q975": np.quantile(dist, .975), "p_placebo_le_actual": (dist <= actual).mean()}
    for k, v in check.items():
        assert abs(v - logged[k]) < TOL, f"{k}: reproduced {v} != logged {logged[k]}"
    pd.DataFrame({"draw": np.arange(1, 201), "placebo_rmse_change_pct": dist,
                  "actual_rmse_change_pct": actual, "placebo_le_actual": dist <= actual}).to_csv(
        rx.EXT / "results/final/rv5_placebo_draws.csv", index=False)
    print(f"reproduced logged rv5 placebo exactly; train rows {len(tr)}, test rows {len(te)}")
    print(f"actual {actual:.4f}; placebo min {dist.min():.4f}, median {np.median(dist):.4f}, max {dist.max():.4f}; "
          f"draws <= actual: {(dist <= actual).sum()} of {len(dist)}")


if __name__ == "__main__":
    main()
