"""Post-score support and thinning diagnostics for Experiment 2."""

import numpy as np
import pandas as pd
import rx_framework as fw
from pilot_collect import CACHE, ROOT
from pilot_platforms import KEY, SITES, align, design, load
from pilot_politics import metrics

OUT = ROOT / "results/misimi_review"
OUT.mkdir(exist_ok=True, parents=True)
SEEDS = range(473, 573)


def matched(p, seed):
    counts = p.groupby(KEY + ["site"]).size().unstack(fill_value=0).reindex(columns=SITES, fill_value=0)
    order = p.sort_values(KEY + ["site", "id"]).sample(frac=1, random_state=seed)
    order = order.join(counts.min(axis=1).rename("cap"), on=KEY)
    return order[order.groupby(KEY + ["site"]).cumcount() < order.cap]


def rate_and_sample(p, meta, panel):
    posts = p.merge(panel[panel.in_game][KEY], on=KEY, validate="many_to_one")
    train = posts[posts.slug.map(meta.fit)]
    counts = train.site.value_counts()
    rate = counts.get("Mastodon", 0) / counts["Bluesky"]
    if not 0 < rate <= 1:
        raise ValueError("Invalid development thinning rate")
    return rate, p[p.site == "Bluesky"].sort_values(KEY + ["id"]).reset_index(drop=True)


def support(rows, posts, h, split):
    eligible = posts.merge(rows[KEY], on=KEY, validate="many_to_one")
    counts = (
        eligible.groupby(KEY + ["site"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=SITES, fill_value=0)
    )
    both = counts[counts.min(axis=1) > 0].reset_index()
    shared = eligible.merge(both[KEY], on=KEY, validate="many_to_one")
    result = {
        "split": split,
        "minutes": h,
        "rows": len(rows),
        "games": rows.slug.nunique(),
        "shared_minutes": len(both),
        "shared_games": both.slug.nunique(),
        "shared_pct": 100 * len(both) / len(rows),
        "pairs": int(both[SITES].min(axis=1).sum()),
    }
    for site in SITES:
        s = eligible[eligible.site == site]
        result.update(
            {
                site + "_posts": len(s),
                site + "_author_count": s.author.nunique(),
                site + "_active_minutes": len(s[KEY].drop_duplicates()),
                site + "_games": s.slug.nunique(),
                site + "_shared_authors": shared[shared.site == site].author.nunique(),
            }
        )
    return result


def main():
    meta, m, b = load(True, rebuilt=True)
    panel = fw.build_panel(m, None)
    p = align(meta, m, b, pd.read_parquet(CACHE / "mastodon_desc.parquet"))
    rate, blue = rate_and_sample(p, meta, panel)
    full, models = design(panel, p)
    positions = {}
    audit = []
    scores = []
    for h in fw.HORIZONS:
        target = f"y{h}"
        marked = full.assign(pos=np.arange(len(full)))
        rows = fw.model_rows(marked, models["Both"], [target])
        train = rows.slug.map(meta.fit)
        fit, val = rows[train], rows[~train]
        assert set(fit.slug) == set(meta.index[meta.fit]) and set(val.slug) == set(meta.index[~meta.fit])
        for split, d in [("development", fit), ("validation", val)]:
            audit.append(support(d, p, h, split))
        pred = fw.predict_models(fit, val, models, target)
        pred["logit_p"] = val.logit_p
        pred["no_change"] = 0.0
        for name, ref in [("M2", "no_change"), ("Bluesky", "M2"), ("Mastodon", "M2"), ("Both", "M2")]:
            scores.append({"mode": "observed", "seed": 0, "minutes": h, **metrics(pred, name, ref)})
        positions[h] = (
            fit.pos.to_numpy(),
            val.pos.to_numpy(),
            pred[["slug", "y", "logit_p", "M2"]].copy(),
        )
    pd.DataFrame(audit).to_csv(OUT / "nba_support.csv", index=False)
    print("thinning probability", rate, flush=True)
    for seed in SEEDS:
        thin = blue[np.random.default_rng(seed).random(len(blue)) < rate]
        for mode, subset, sites in [
            ("matched", matched(p, seed), SITES),
            ("thinned", thin, ["Bluesky"]),
        ]:
            d, sets = design(panel, subset)
            for h, (i, j, ref) in positions.items():
                fit, val = d.iloc[i], d.iloc[j]
                pred = ref.copy()
                for site in sites:
                    pred[site] = fw.fit_predict(fit, val, sets[site], f"y{h}")
                    scores.append(
                        {"mode": mode, "seed": seed, "minutes": h, **metrics(pred, site, "M2")}
                    )
        if seed % 20 == 12:
            print("completed seed", seed, flush=True)
    d = pd.DataFrame(scores)
    d["dev_thin_rate"] = rate
    d.to_csv(OUT / "nba_draws.csv", index=False)
    summary = (
        d.groupby(["minutes", "mode", "model", "reference"])
        .rmse_gain.agg(
            draws="size", minimum="min", median="median", maximum="max", positive=lambda x: sum(x > 0)
        )
        .reset_index()
    )
    summary.to_csv(OUT / "nba_sensitivity.csv", index=False)
    print(summary.round(5).to_string(index=False))


if __name__ == "__main__":
    main()
