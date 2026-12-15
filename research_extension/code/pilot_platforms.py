"""Exploratory Experiment 2. Explicit training and evaluation allowlists."""

import argparse
import functools
import hashlib
import operator
import re

import numpy as np
import rx_data as data
import rx_framework as fw
from pilot_collect import CACHE, OUT, pd
from pilot_mastodon import HI, LO
from pilot_politics import metrics
from rx_common import TEAMS
from rx_relevance import passes_context
from verify_inference import game_losses, robust_se

KEY = ["slug", "minute"]
SITES = ["Bluesky", "Mastodon"]


def manifest():
    path = data.EXP / "split_manifest.csv"
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "d7bb41991c8a2b4ea112931792b500a7d37ee7b74ee4d2d2001aebfe96972fe1"
    )
    d = pd.read_csv(path).set_index("slug")
    d = d[d.eligible_market & d.eligible_social & d.split.isin(["development", "validation"])]
    assert d.split.value_counts().to_dict() == {"development": 62, "validation": 87}
    return d


def load(expanded, forward=False, rebuilt=False):
    meta = manifest()
    if expanded:
        if forward:
            meta = meta[(meta.split == "development") == (meta.game_date_local < "2026-11-01")].copy()
        folder = CACHE if rebuilt else data.EXP

        def read(name):
            return pd.read_parquet(
                folder / (name + ".parquet"), filters=[("slug", "in", list(meta.index))]
            )

        m = read("market_minute")
        p = read("bluesky_posts_std")
        p = p[p.retained]
        m["bsky_ok"] = True  # eligible expanded games passed the Phase 1 search rule
        meta["fit"] = meta.split.eq("development")
    else:
        meta = meta[meta.split.eq("development")].copy()
        meta["fit"] = meta.game_date_local < "2026-11-01"
        m = data.market_trades_only()
        p = data.original_posts()
        m = m[m.slug.isin(meta.index)].copy()
        p = p[p.slug.isin(meta.index)].copy()
    assert set(m.slug) == set(meta.index) and set(p.slug) <= set(meta.index)
    assert m.minute.min() >= LO and m.minute.max() < HI
    p = p.dropna(subset=["indexed_at", "created_at"]).copy()
    p["ts"] = p[["indexed_at", "created_at"]].max(axis=1)
    assert m.groupby("slug").size().eq(330).all() and not m.duplicated(KEY).any()
    return meta, m, p.rename(columns={"uri": "id", "author_did": "author"})


def relevant(text, team, other):
    full, nick, _ = TEAMS[team]
    if re.search(r"\b" + full.replace(" ", r"\s*") + r"\b", text, re.IGNORECASE):
        return True
    return bool(
        re.search(r"\b" + nick.replace(" ", r"\s*") + r"\b", text, re.IGNORECASE)
        and passes_context(text, team, other)
    )


def align(meta, m, bsky, masto):
    rows = []
    for slug, grid in m.groupby("slug"):
        team = meta.loc[slug]
        for site, src in zip(SITES, [bsky[bsky.slug == slug], masto]):
            window = src[
                src.ts.ge(grid.minute.min()) & src.ts.lt(grid.minute.max() + pd.Timedelta("1min"))
            ]
            for r in window.drop_duplicates("id").itertuples():
                a = relevant(str(r.text), team.home, team.away)
                b = relevant(str(r.text), team.away, team.home)
                if a or b:
                    rows.append([slug, r.ts.floor("min"), site, r.id, r.author, int(a) - int(b)])
    return pd.DataFrame(rows, columns=KEY + ["site", "id", "author", "side"])


def match(p):
    n = p.groupby(KEY + ["site"]).size().unstack(fill_value=0).reindex(columns=SITES, fill_value=0)
    order = p.sort_values(KEY + ["site", "id"]).sample(frac=1, random_state=473)
    order = order.join(n.min(axis=1).rename("cap"), on=KEY)
    return order[order.groupby(KEY + ["site"]).cumcount() < order.cap]


def design(panel, posts):
    d = panel.copy()
    sets = {}
    for site in SITES:
        g = posts[posts.site == site].groupby(KEY)
        a = g.agg(n=("id", "size"), u=("author", "nunique"), net=("side", "sum"))
        a["net"] = a.net / (1 + a.n)
        a[["n", "u"]] = np.log1p(a[["n", "u"]])
        cols = [site + "_" + k for k in ["n", "u", "net", "lag"]]
        a.columns = cols[:3]
        d = d.join(a, on=KEY)
        d[cols[:3]] = d[cols[:3]].fillna(0.0).where(d.bsky_ok, other=np.nan, axis=0)
        d[cols[3]] = d.groupby("slug")[cols[2]].shift()
        sets[site] = cols
    base = fw.MODELS["M2"]
    return d, {
        "M2": base,
        **{s: base + sets[s] for s in SITES},
        "Both": base + functools.reduce(operator.iadd, sets.values(), []),
    }


def main(expanded=False, forward=False, rebuilt=False):
    meta, m, b = load(expanded, forward, rebuilt)
    masto = pd.read_parquet(CACHE / "mastodon_desc.parquet")
    p = align(meta, m, b, masto)
    matched = match(p)
    panel = fw.build_panel(m, None)
    tag = "forward" if forward else ("expanded" if expanded else "dev")
    audit = meta[["split", "fit", "game_date_local"]].copy()
    results = []
    for mode, posts in [("all", p), ("matched", matched)]:
        inside = posts.merge(panel[panel.in_game][KEY], on=KEY)
        for site in SITES:
            s = inside[inside.site == site]
            audit[mode + "_" + site] = s.groupby("slug").size().reindex(meta.index, fill_value=0)
            audit[mode + "_" + site + "_minutes"] = (
                s.groupby("slug").minute.nunique().reindex(meta.index, fill_value=0)
            )
        frame, models = design(panel, posts)
        for h in fw.HORIZONS:
            target = f"y{h}"
            rows = fw.model_rows(frame, models["Both"], [target])
            train = rows.slug.map(meta.fit)
            fit, val = rows[train], rows[~train]
            assert set(fit.slug).isdisjoint(val.slug) and set(rows.slug) <= set(meta.index)
            if not expanded or forward:
                assert fit.minute.max() + pd.Timedelta(minutes=h) < val.minute.min()
            pred = fw.predict_models(fit, val, models, target)
            pred["logit_p"] = val.logit_p
            pred.to_parquet(CACHE / f"{tag}_{mode}_{h}.parquet", index=False)
            for model, ref in [
                ("Bluesky", "M2"),
                ("Mastodon", "M2"),
                ("Both", "Bluesky"),
                ("Both", "M2"),
                ("Mastodon", "Bluesky"),
            ]:
                comp = fw.compare(pred, model, ref, dates=meta.game_date_local)
                se = robust_se(game_losses(pred, model, ref), meta)["same_date_or_shared_team"]
                results.append(
                    dict(
                        mode=mode,
                        horizon=h,
                        train=len(fit),
                        train_games=fit.slug.nunique(),
                        **metrics(pred, model, ref),
                        improved=comp["games_improved"],
                        game_low=-comp["rmse_ci_high"],
                        game_high=-comp["rmse_ci_low"],
                        date_low=-comp["date_ci_high"],
                        date_high=-comp["date_ci_low"],
                        date_team_se=se,
                        signflip=comp["p_signflip_rmse"],
                    )
                )
    result = pd.DataFrame(results)
    primary = (result["mode"] == "all") & (
        ((result.reference == "M2") & result.model.isin(SITES))
        | ((result.reference == "Bluesky") & (result.model == "Both"))
    )
    result.loc[primary, "holm"] = fw.holm(result.loc[primary, "signflip"])
    result.to_csv(OUT / f"platform_{tag}.csv", index=False)
    audit.to_csv(OUT / f"platform_{tag}_coverage.csv")
    print(audit.groupby("fit").sum(numeric_only=True).to_string())
    print(
        result[primary][
            [
                "horizon",
                "n",
                "model",
                "reference",
                "rmse_base",
                "rmse",
                "rmse_gain",
                "game_low",
                "game_high",
                "holm",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--expanded", action="store_true", help="use private Phase 1 archive")
    source.add_argument("--rebuilt", action="store_true", help="use pilot_rebuild outputs")
    args = parser.parse_args()
    expanded = args.expanded or args.rebuilt
    main(expanded, rebuilt=args.rebuilt)
    if expanded:
        main(True, True, args.rebuilt)
