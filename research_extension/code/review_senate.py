"""Exploratory stress tests of the already-scored Senate pilot; no new selection."""

import numpy as np
import pandas as pd
import rx_framework as fw
from pilot_collect import CACHE, END, OUT, RACES, ROOT, SPLIT
from pilot_politics import ACT, BASE, EXTRA, bars, metrics, partition, posts

DEST = ROOT / "results/misimi_review"
DEST.mkdir(exist_ok=True, parents=True)
HOUR = pd.Timedelta(hours=1)
SOCIAL = ACT + EXTRA
HISTORY = ["other_one", "other_six", "own_six", "volatility"]
RATES = ["topic_rate", "novel_rate", "source_rate", "tone"]


def add_controls(frame):
    d = frame.sort_values(["slug", "cutoff"]).reset_index(drop=True)
    assert not d.duplicated(["slug", "cutoff"]).any()
    assert d.groupby("slug").cutoff.diff().dropna().eq(HOUR).all()
    d["own_six"] = d.groupby("slug").logit_p.diff(6)
    d["volatility"] = d.groupby("slug").dlogit_lag0.transform(
        lambda s: s.pow(2).rolling(6).sum().pow(0.5)
    )
    for name, src in [("other_one", "dlogit_lag0"), ("other_six", "own_six")]:
        numerator = d.groupby("cutoff")[src].transform(lambda s: s.sum(min_count=3)) - d[src]
        d[name] = numerator / 2
    for col in ["topic", "source", "novel"]:
        d[col + "_rate"] = np.expm1(d[col]) / np.exp(d.log_posts)
    d[["old_" + k for k in SOCIAL]] = d.groupby("slug")[SOCIAL].shift(24)
    for k in (1, 2):
        order = sorted(d.slug.unique())
        mapping = {r: order[(i + k) % len(order)] for i, r in enumerate(order)}
        src = d.set_index(["slug", "cutoff"])[SOCIAL]
        key = pd.MultiIndex.from_arrays([d.slug.map(mapping), d.cutoff])
        d[[f"wrong{k}_" + s for s in SOCIAL]] = src.loc[key].to_numpy()
    return d


def panel(union):
    news = pd.read_csv(OUT / "news_leads.csv", parse_dates=["available_proxy"])
    parts = []
    for state in RACES:
        tr = pd.read_parquet(CACHE / state / "trades.parquet")
        p, _ = posts(state, union)
        original = bars(state, tr, p, news, "1h")
        capped = p.drop_duplicates(["author", "ts"])  # identical timestamp ties keep earliest URI
        capped = capped[~capped.assign(hour=capped.ts.dt.floor("h")).duplicated(["author", "hour"])]
        # Novelty for capped posts may not rely on a post that the cap excluded.
        clean = (
            capped.text.str.lower()
            .str.replace(r"https?://\S+", "", regex=True)
            .str.replace(r"\W+", " ", regex=True)
            .str.strip()
        )
        capped = capped.assign(novel=(~clean.duplicated() & clean.ne("")).astype(int))
        for label, variant in [("delay", p.assign(ts=p.ts + pd.Timedelta("5min"))), ("cap", capped)]:
            other = bars(state, tr, variant, None, "1h")
            assert original.minute.equals(other.minute)
            original[[label + "_" + c for c in SOCIAL]] = other[SOCIAL]
        parts.append(original)
    return add_controls(pd.concat(parts, ignore_index=True))


def comparisons(frame, h, news_control=True):
    base = BASE + HISTORY + (["news"] if news_control else [])
    model_sets = {
        "control": base,
        "volume": base + ACT[:2],
        "activity": base + ACT,
        "full": base + SOCIAL,
        "timing": base + ACT + ["previous"],
        "rates": base + ACT + ["previous"] + RATES,
    }
    for col in RATES:
        model_sets[col] = model_sets["timing"] + [col]
    for label in ("wrong1", "wrong2", "delay", "cap"):
        model_sets[label] = base + [label + "_" + c for c in SOCIAL]
    fit, val = partition(
        frame, HOUR, h, list(dict.fromkeys(c for names in model_sets.values() for c in names))
    )
    pred = val[["slug", "cutoff", "logit_p", "y"]].copy()
    pred["no_change"] = 0.0
    for name, features in model_sets.items():
        pred[name] = fw.fit_predict(fit, val, features, "y")
    pairs = [(n, "control") for n in model_sets if n != "control"]
    pairs.extend(
        [
            ("control", "no_change"),
            ("full", "no_change"),
            ("activity", "volume"),
            ("full", "activity"),
            ("rates", "timing"),
            ("full", "wrong1"),
            ("full", "wrong2"),
        ]
    )
    pairs.extend((k, "timing") for k in RATES)
    rows = [{"scheme": "fixed", "training_rows": len(fit), **metrics(pred, m, b)} for m, b in pairs]
    # A stale feature needs extra warmup. Refit the correctly timed version on the same reduced rows.
    old = base + ["old_" + k for k in SOCIAL]
    f2, v2 = partition(frame, HOUR, h, old + SOCIAL)
    assert v2.index.equals(val.index)
    for name, features in [("old", old), ("aligned", base + SOCIAL), ("control", base)]:
        pred[name] = fw.fit_predict(f2, v2, features, "y")
    for m, b in [("aligned", "old"), ("aligned", "control"), ("old", "control")]:
        rows.append({"scheme": "stale_comparison", "training_rows": len(f2), **metrics(pred, m, b)})
    return rows


def walk(frame, h):
    # Keep the preselected model; update coefficients using only completed targets.
    d = frame.copy()
    d["y"] = d.groupby("slug").logit_p.shift(-h) - d.logit_p
    base = BASE + ["news"]
    d = d.dropna(subset=base + SOCIAL + ["y"])
    out = []
    for day in pd.date_range(SPLIT, END, freq="D", inclusive="left"):
        fit = d[d.cutoff + h * HOUR <= day]
        val = d[d.cutoff.ge(day) & d.cutoff.lt(day + 24 * HOUR)]
        assert fit.cutoff.max() + h * HOUR <= val.cutoff.min()
        p = val[["slug", "cutoff", "logit_p", "y"]].copy()
        p["base"] = fw.fit_predict(fit, val, base, "y")
        p["full"] = fw.fit_predict(fit, val, base + SOCIAL, "y")
        out.append(p)
    return pd.concat(out).sort_values(["slug", "cutoff"])


def main():
    checks = []
    controls = []
    offsets = []
    for name in ["initial", "union"]:
        suffix = "" if name == "initial" else "_union"
        frame = panel(name == "union")
        for h in (1, 6, 24):
            p = pd.read_parquet(CACHE / f"politics_{h}h{suffix}.parquet")
            p["cutoff"] = p.minute + HOUR
            p = p.sort_values(["slug", "cutoff"])
            p["no_change"] = 0.0
            key = {"search": name, "hours": h}
            for m, b in [
                ("full", "no_change"),
                ("market", "no_change"),
                ("full", "market"),
                ("full", "activity"),
            ]:
                checks.append({**key, "scheme": "original", **metrics(p, m, b)})
            earlier = p[p.cutoff + h * HOUR <= END - 24 * HOUR]
            checks.append({**key, "scheme": "before_nov3", **metrics(earlier, "full")})
            groups = ((p.cutoff - SPLIT) // HOUR) % h
            for offset, sub in p.groupby(groups):
                assert sub.groupby("slug").cutoff.diff().dropna().ge(h * HOUR).all()
                offsets.append({**key, "offset": offset, **metrics(sub, "full")})
            rolling = walk(frame, h)
            assert (
                rolling[["slug", "cutoff"]]
                .reset_index(drop=True)
                .equals(p[["slug", "cutoff"]].reset_index(drop=True))
            )
            np.testing.assert_allclose(rolling.y, p.y)
            # First day exactly reproduces the earlier fit.
            select = rolling.cutoff < SPLIT + 24 * HOUR
            np.testing.assert_allclose(
                rolling.loc[select, "full"], p.loc[p.cutoff < SPLIT + 24 * HOUR, "full"], atol=1e-10
            )
            checks.append({**key, "scheme": "daily_refit", **metrics(rolling, "full", "base")})
            for news in [True, False]:
                for row in comparisons(frame, h, news):
                    controls.append({**key, "news": news, **row})
    pd.DataFrame(checks).to_csv(DEST / "senate_horizons.csv", index=False)
    pd.DataFrame(controls).to_csv(DEST / "senate_controls.csv", index=False)
    pd.DataFrame(offsets).to_csv(DEST / "senate_offsets.csv", index=False)


if __name__ == "__main__":
    main()
