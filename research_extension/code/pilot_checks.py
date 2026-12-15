"""Reconcile public validation forecasts and perform post-specified coverage checks."""

import hashlib
import json
import platform
from importlib.metadata import version

import pandas as pd
import rx_data as data
import rx_framework as fw
from pilot_collect import CACHE, OUT, RACES, ROOT
from pilot_platforms import manifest
from pilot_politics import metrics, posts


def reference_panel(meta):
    """Recover original M3 specification as an additional social data check."""
    folder = CACHE if (CACHE / "market_minute.parquet").exists() else data.EXP
    allow = [("slug", "in", list(meta.index))]
    m = pd.read_parquet(folder / "market_minute.parquet", filters=allow)
    p = pd.read_parquet(folder / "bluesky_posts_std.parquet", filters=allow)
    assert set(m.slug) == set(meta.index) and set(p.slug) <= set(meta.index)
    m["game_start_utc"] = pd.to_datetime(m.slug.map(meta.game_start_utc), utc=True)
    coverage = m[["slug", "minute"]].assign(bsky_ok=True)
    social = data.social_minutes(p[p.retained], m, "observable_at", coverage)
    return fw.build_panel(m, social)


def cross_check():
    meta = manifest()
    valid = set(meta.index[meta.split == "validation"])
    baseline = ROOT / "results/phase1/benchmarks"
    table = pd.read_csv(baseline / "benchmark_comparisons.csv")
    nba = pd.read_csv(OUT / "platform_expanded.csv")
    politics = pd.read_csv(OUT / "politics_results.csv")
    union = pd.read_csv(OUT / "politics_union_results.csv")
    panel = reference_panel(meta)
    checks = []
    for h in [1, 5, 15]:
        a = pd.read_parquet(baseline / f"validation_predictions_h{h}.parquet")
        b = pd.read_parquet(CACHE / f"expanded_all_{h}.parquet")
        assert set(a.slug) == set(b.slug) == valid
        combined = a.merge(b, on=["slug", "minute"], how="outer", indicator=True, validate="1:1")
        same = combined[combined._merge == "both"]
        frozen = table[
            (table.analysis == "dev66->validation")
            & (table.horizon == h)
            & (table.estimator == "ridge")
            & (table.model == "M3")
            & (table.vs == "M2")
        ].iloc[0]
        paired = nba[
            (nba["mode"] == "all")
            & (nba.horizon == h)
            & (nba.model == "Bluesky")
            & (nba.reference == "M2")
        ].iloc[0]
        p = politics[(politics.subset == "all") & (politics.horizon == f"{h}min")].set_index("model")
        extra = union[(union.subset == "all") & (union.horizon == f"{h}min")].set_index("model")
        rows = fw.model_rows(panel, fw.MODELS["M3"], [f"y{h}"])
        train = rows.slug.map(meta.split).eq("development")
        replica = fw.predict_models(rows[train], rows[~train], {"M3": fw.MODELS["M3"]}, f"y{h}")
        paired_social = a.merge(replica, on=["slug", "minute"], validate="1:1")
        checks.append(
            {
                "minutes": h,
                "m3_shared": len(paired_social),
                "max_m3_gap": abs(paired_social.M3_x - paired_social.M3_y).max(),
                "m3_rebuilt_rmse": ((replica.M3 - replica.y) ** 2).mean() ** 0.5,
                "archived": len(a),
                "reconstructed": len(b),
                "shared": len(same),
                "different_targets": int((abs(same.y_x - same.y_y) > 1e-8).sum()),
                "max_target_gap": abs(same.y_x - same.y_y).max(),
                "max_baseline_gap": abs(same.M2_x - same.M2_y).max(),
                "nba_phase1_gain": -frozen.rmse_change_pct,
                "nba_activity_gain": paired.rmse_gain,
                "politics_activity_gain": p.loc["activity", "rmse_gain"],
                "politics_union_activity_gain": extra.loc["activity", "rmse_gain"],
                "politics_union_full_gain": extra.loc["full", "rmse_gain"],
                "politics_full_gain": p.loc["full", "rmse_gain"],
            }
        )
    df = pd.DataFrame(checks)
    df.to_csv(OUT / "common_horizons.csv", index=False)
    print(df.to_string(index=False))


def coverage():
    counts = []
    for state in RACES:
        original, _ = posts(state)
        combined, _ = posts(state, True)
        for term in RACES[state]:
            first = set(pd.read_parquet(CACHE / state / (term + ".parquet")).uri)
            narrow = set(pd.read_parquet(CACHE / state / (term + "_audit.parquet")).uri)
            counts.append(
                {
                    "state": state,
                    "query": term,
                    "initial": len(first),
                    "narrow": len(narrow),
                    "shared": len(first & narrow),
                    "new_uris": len(narrow - first),
                    "initial_only": len(first - narrow),
                }
            )
        assert set(original.uri) <= set(combined.uri)
    pd.DataFrame(counts).to_csv(OUT / "search_check.csv", index=False)


def stale_check():
    # Eligibility depends solely on trading during the current bar.
    # No conditioning on whether a future trade will occur.
    results = []
    for suffix in ["", "_union"]:
        for horizon in ["1min", "5min", "15min", "1h", "6h", "24h"]:
            step = "1min" if horizon.endswith("min") else "1h"
            d = pd.read_parquet(CACHE / f"politics_{horizon}{suffix}.parquet")
            pieces = []
            for state, g in d.groupby("slug"):
                t = pd.read_parquet(CACHE / state / "trades.parquet")
                pieces.append(g[g.minute.isin(t.ts.dt.floor(step))])
            subset = pd.concat(pieces, ignore_index=True)
            for model in ["activity", "full"]:
                results.append(
                    dict(
                        horizon=horizon,
                        search=suffix.lstrip("_") or "initial",
                        all_rows=len(d),
                        **metrics(subset, model),
                    )
                )
    pd.DataFrame(results).to_csv(OUT / "traded_origins.csv", index=False)


def provenance():
    fns = list((ROOT / "register").glob("misimi*")) + [
        ROOT / "data/processed/expanded/split_manifest.csv"
    ]
    files = list((ROOT / "code").glob("pilot_*.py")) + fns + list(OUT.glob("*.csv"))
    sha = {str(f.relative_to(ROOT)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(files)}
    packages = {
        k: version(k)
        for k in [
            "pandas",
            "numpy",
            "scipy",
            "scikit-learn",
            "pyarrow",
            "matplotlib",
            "requests",
            "pytest",
        ]
    }
    log = {"python": platform.python_version(), "packages": packages, "sha256": sha}
    (OUT / "run_manifest.json").write_text(json.dumps(log, indent=2) + "\n")


if __name__ == "__main__":
    cross_check()
    coverage()
    stale_check()
    provenance()
