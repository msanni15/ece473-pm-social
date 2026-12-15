"""Experiment 6. UTC left-labelled intervals, forecasts made at the right edge."""

import hashlib
import sys
from urllib.parse import urlparse

import numpy as np
import rx_framework as fw
from pilot_collect import CACHE, END, OUT, RACES, ROOT, SPLIT, START, market, pd
from scipy.special import expit

ACT = ["log_posts", "log_authors", "net", "net_lag"]
EXTRA = ["topic", "tone", "novel", "source", "previous"]
BASE = fw.MARKET + ["level", "stale", "age", "remaining", "sin", "cos", "election"] + list(RACES)[1:]
DOMAINS = [
    "apnews.com",
    "reuters.com",
    "nytimes.com",
    "washingtonpost.com",
    "npr.org",
    "cnn.com",
    "foxnews.com",
    "gov",
]


def source(links):
    for link in links:
        h = (urlparse(link).hostname or "").lower()
        if any(h == d or h.endswith("." + d) for d in DOMAINS):
            return 1
    return 0


def posts(state, union=False):
    terms = RACES[state]
    parts = [pd.read_parquet(CACHE / state / (q + ".parquet")) for q in terms]
    if union:
        parts.extend(pd.read_parquet(CACHE / state / (q + "_audit.parquet")) for q in terms)
    p = pd.concat(parts, ignore_index=True)
    stats = {"query_records": len(p)}
    for k in ["created", "indexed"]:
        p[k] = pd.to_datetime(p[k], utc=True, format="mixed", errors="coerce")
    p = p.dropna(subset=["created", "indexed"])
    p["ts"] = p[["created", "indexed"]].max(axis=1)
    p = p.sort_values(["ts", "uri"]).drop_duplicates("uri")
    stats["unique_dated"] = len(p)
    p = p[(p.ts >= START) & (p.ts < END)].copy()
    stats["in_window"] = len(p)
    a, b, c = [p.text.str.contains(q, case=False, regex=False, na=False) for q in terms]
    p["side"] = a.astype(int) - b.astype(int)
    p = p[a | b | c].copy()
    s = p.text.str.lower()
    p["topic"] = s.str.contains(
        r"\b(?:polls?|polling|survey|endors\w*|results?|ballots?|returns)\b"
    ).astype(int)
    pos = s.str.count(r"\b(?:win|wins|winning|lead|leads|ahead|gain|gains|support|surge)\b")
    neg = s.str.count(r"\b(?:lose|loses|losing|trail|trails|behind|loss|drop|scandal|defeat)\b")
    p["tone"] = np.sign(pos - neg) * p.side
    clean = (
        s.str.replace(r"https?://\S+", "", regex=True).str.replace(r"\W+", " ", regex=True).str.strip()
    )
    p["novel"] = (~clean.duplicated() & clean.ne("")).astype(int)
    p["source"] = p.links.map(source)
    stats.update(
        posts=len(p),
        authors=p.author.nunique(),
        topic=int(p.topic.sum()),
        source=int(p.source.sum()),
        novel=int(p.novel.sum()),
        directional_tone=int(p.tone.ne(0).sum()),
    )
    return p, stats


def bars(state, tr, p, news, freq):
    step = pd.Timedelta(freq)
    idx = pd.date_range(START, END, freq=freq, inclusive="left", name="minute")
    t = tr.sort_values("ts", kind="stable").copy()
    assert t.side.isin(["BUY", "SELL"]).all() and t.outcome.isin(["Yes", "No"]).all()
    assert t.price.between(0, 1).all() and t["size"].gt(0).all()
    yes = t.outcome.eq("Yes")
    t["prob"] = np.where(yes, t.price, 1 - t.price)
    t["usd"] = t.price * t["size"]
    t["signed"] = np.where(yes == t.side.eq("BUY"), t.usd, -t.usd)
    g = t.groupby(t.ts.dt.floor(freq))
    d = pd.DataFrame(index=idx)
    d["level"] = g.prob.last().reindex(idx).ffill()
    d["logit_p"] = fw.logit(d.level)
    for k in range(5):
        d[f"dlogit_lag{k}"] = d.logit_p.diff().shift(k)
    d["log_trades"] = np.log1p(g.size().reindex(idx, fill_value=0))
    usd = g.usd.sum().reindex(idx, fill_value=0)
    d["log_volume"] = np.log1p(usd)
    d["flow"] = g.signed.sum().reindex(idx, fill_value=0) / (1 + usd)
    d["flow_lag1"] = d.flow.shift()
    cutoff = idx + step
    d["stale"] = np.log1p((cutoff - g.ts.last().reindex(idx).ffill()).dt.total_seconds() / 60)
    d["age"] = (cutoff - pd.Timestamp(market(state).start_date, tz="UTC")) / pd.Timedelta("1D")
    d["remaining"] = (END - cutoff) / pd.Timedelta("1h")
    phase = 2 * np.pi * (cutoff.hour + cutoff.minute / 60) / 24
    d["sin"], d["cos"] = np.sin(phase), np.cos(phase)
    d["election"] = (idx >= END - pd.Timedelta("1D")).astype(int)
    for s in list(RACES)[1:]:
        d[s] = int(state == s)
    if news is not None:
        times = news.loc[news.state.eq(state), "available_proxy"]
        d["news"] = np.log1p(times.dt.floor(freq).value_counts().reindex(idx, fill_value=0))
    a = p.groupby(p.ts.dt.floor(freq))
    n = a.size().reindex(idx, fill_value=0)
    d["log_posts"] = np.log1p(n)
    d["log_authors"] = np.log1p(a.author.nunique().reindex(idx, fill_value=0))
    d["net"] = a.side.sum().reindex(idx, fill_value=0) / (1 + n)
    d["net_lag"] = d.net.shift()
    for col in ["topic", "novel", "source"]:
        d[col] = np.log1p(a[col].sum().reindex(idx, fill_value=0))
    d["tone"] = a.tone.sum().reindex(idx, fill_value=0) / (1 + n)
    d["previous"] = np.log1p(n.shift().rolling(4).sum())
    d["slug"] = state
    d["cutoff"] = cutoff
    return d.reset_index()


def metrics(d, model, ref="market"):
    result = {"n": len(d), "units": d.slug.nunique(), "model": model, "reference": ref}
    for prob in [False, True]:

        def transform(x, prob=prob):
            return expit(d.logit_p + x) if prob else x

        y = transform(d.y)
        for metric, power in [("rmse", 2), ("mae", 1)]:
            name = ("prob_" if prob else "") + metric

            def score(m, power=power, y=y):
                return np.mean(np.abs(transform(d[m]) - y) ** power) ** (1 / power)

            b, a = score(ref), score(model)
            result.update(
                {name + "_base": b, name: a, name + "_gain": 100 * (1 - a / b) if b else np.nan}
            )
    return result


def partition(frame, step, h, features):
    d = frame.copy()
    d["y"] = d.groupby("slug").logit_p.shift(-h) - d.logit_p
    d = d.dropna(subset=features + ["y"])
    fit = d[d.cutoff + h * step <= SPLIT]
    val = d[d.cutoff >= SPLIT]
    assert fit.cutoff.max() + h * step <= val.cutoff.min() and val.cutoff.max() + h * step <= END
    return fit, val


def main(no_news=False, union=False):
    suffix = ("_union" if union else "") + ("_nonews" if no_news else "")
    assert (
        hashlib.sha256((ROOT / "register/misimi_pilot.json").read_bytes()).hexdigest()
        == "a50dbe11095cbe1f75a3c8b0c7da09f057ccc127b5552a0e3b788feaa1261ee4"
    )
    audit = pd.read_csv(OUT / "news_files.csv", parse_dates=["file_utc"])
    grid = pd.date_range(
        START - pd.Timedelta("1h"), END - pd.Timedelta("1h"), freq="15min", inclusive="left"
    )
    complete = not no_news and pd.DatetimeIndex(audit.file_utc).equals(grid) and audit.urls.gt(0).all()
    news = pd.read_csv(OUT / "news_leads.csv", parse_dates=["available_proxy"]) if complete else None
    base = BASE + (["news"] if complete else [])
    models = {"market": base, "activity": base + ACT, "full": base + ACT + EXTRA}
    coverage = []
    panels = {"1h": [], "1min": []}
    for state in RACES:
        tr = pd.read_parquet(CACHE / state / "trades.parquet")
        p, stats = posts(state, union)
        hours = tr.ts.dt.floor("h").nunique()
        dates = tr.ts.dt.date.nunique()
        ok = hours >= 180 and dates >= 12 and len(p) > 0
        m = market(state)
        coverage.append(
            dict(
                state=state,
                market_id=m.market_id,
                question=m.question,
                volume=m.volume,
                trades=len(tr),
                days=dates,
                hours=hours,
                minutes=tr.ts.dt.floor("min").nunique(),
                news=news.state.eq(state).sum() if complete else None,
                eligible=ok,
                **stats,
            )
        )
        if ok:
            for freq, frames in panels.items():
                frames.append(bars(state, tr, p, news, freq))
    if not no_news:
        pd.DataFrame(coverage).to_csv(OUT / f"politics{suffix}_coverage.csv", index=False)
    results = []
    for freq, frames in panels.items():
        frame = pd.concat(frames, ignore_index=True)
        for h in [1, 6, 24] if freq == "1h" else [1, 5, 15]:
            fit, val = partition(frame, pd.Timedelta(freq), h, models["full"])
            pred = val[["slug", "minute", "logit_p", "y"]].copy()
            for model, cols in models.items():
                pred[model] = fw.fit_predict(fit, val, cols, "y")
            horizon = str(h) + ("h" if freq == "1h" else "min")
            pred.to_parquet(CACHE / f"politics_{horizon}{suffix}.parquet", index=False)
            subsets = {"all": pred}
            for state in pred.slug.unique():
                subsets[state] = pred[pred.slug == state]
                if pred.slug.nunique() > 1:
                    subsets["except " + state] = pred[pred.slug != state]
            for group, d in subsets.items():
                for model in ["activity", "full"]:
                    results.append(
                        dict(
                            horizon=horizon,
                            subset=group,
                            train=len(fit),
                            news_control=complete,
                            improved=sum(
                                metrics(g, model)["rmse_gain"] > 0 for _, g in d.groupby("slug")
                            ),
                            **metrics(d, model),
                        )
                    )
    result = pd.DataFrame(results)
    result.to_csv(
        OUT
        / (
            ("politics_union" if union else "politics") + ("_no_news.csv" if no_news else "_results.csv")
        ),
        index=False,
    )
    print(
        result[result.subset == "all"][
            [
                "horizon",
                "model",
                "train",
                "n",
                "news_control",
                "rmse_base",
                "rmse",
                "rmse_gain",
                "mae_gain",
                "prob_rmse_gain",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()
    main(no_news=True)
    if "--audit" in sys.argv:
        main(union=True)
        main(no_news=True, union=True)
