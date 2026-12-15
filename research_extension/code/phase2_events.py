"""Phase 2 event studies and matched controls (Experiments 3, 4, 5): DEVELOPMENT + VALIDATION games only.

Price paths are measured from end-of-minute last-trade log-odds. Events are defined from information
observable at the event minute only; novelty is never defined from later price moves. Temporal
precedence is not evidence of causation.

(a) attention bursts without recent scoring vs coarsened-exact matched control minutes
(b) potentially novel availability posts: price move in the direction the information implies
(c) the same split by credible (official/journalist/analyst) vs general-fan sources
(d) strong net-sentiment shifts without recent scoring
Placebo for (b)-(d): each event's time replaced by a random in-game minute of the same game at least
30 minutes away (200 draws), keeping the event's direction.
Outputs: research_extension/results/phase2/event_studies.csv, event_paths.csv
"""
import numpy as np
import pandas as pd

import rx_common as rx
import rx_framework as fw

OUT = rx.EXT / "results/phase2"
K = np.arange(-10, 16)
RNG = np.random.default_rng(rx.SEED)


def load():
    p = pd.read_parquet(rx.EXT / "data/processed/social/minute_panel.parquet")
    p = p[p.split.isin(["development", "validation"])].sort_values(["slug", "minute"]).reset_index(drop=True)
    assert not (p.split == "test").any()
    return p


def paths(p, ev):
    """ev: DataFrame(slug, minute, direction). Returns array events x len(K) of direction*(logit(t+k)-logit(t))."""
    idx = {s: g.index.to_numpy() for s, g in p.groupby("slug")}
    pos = {s: {m: i for i, m in enumerate(p.loc[ix, "minute"])} for s, ix in idx.items()}
    lg = p.logit_p.to_numpy()
    ing = p.in_game.to_numpy()
    out = np.full((len(ev), len(K)), np.nan)
    for j, r in enumerate(ev.itertuples()):
        ix = idx[r.slug]
        i = pos[r.slug].get(r.minute)
        if i is None:
            continue
        for c, k in enumerate(K):
            if 0 <= i + k < len(ix) and ing[ix[i + k]]:
                out[j, c] = r.direction * (lg[ix[i + k]] - lg[ix[i]])
    return out


def cluster_mean_ci(vals, slugs, draws=2000):
    d = pd.DataFrame({"v": vals, "g": slugs}).dropna()
    if d.g.nunique() < 3:
        return np.nan, np.nan, np.nan, 0, 0
    s = d.groupby("g").v.agg(["sum", "count"])
    idx = RNG.integers(0, len(s), size=(draws, len(s)))
    m = s["sum"].to_numpy()[idx].sum(1) / s["count"].to_numpy()[idx].sum(1)
    return float(d.v.mean()), float(np.quantile(m, .025)), float(np.quantile(m, .975)), len(d), d.g.nunique()


def placebo_events(p, ev, n=200):
    ing = p[p.in_game]
    mins = {s: g.minute.to_numpy() for s, g in ing.groupby("slug")}
    out = []
    for d in range(n):
        rows = []
        for r in ev.itertuples():
            m = mins[r.slug]
            far = m[np.abs((m - np.datetime64(r.minute.tz_convert(None))).astype("timedelta64[m]").astype(int)) >= 30] if False else None
            cand = m[np.abs((pd.DatetimeIndex(m) - r.minute).total_seconds()) >= 1800]
            if len(cand):
                rows.append((r.slug, cand[RNG.integers(0, len(cand))], r.direction))
        out.append(pd.DataFrame(rows, columns=["slug", "minute", "direction"]))
    return out


def summarize(name, p, ev, desc, placebo=True):
    rows = []
    P = paths(p, ev)
    post5, pre5 = P[:, K == 5][:, 0], -P[:, K == -5][:, 0]     # pre: direction*(logit t - logit t-5)
    post1 = P[:, K == 1][:, 0]
    res = {"study": name, "description": desc, "events": len(ev), "games": ev.slug.nunique()}
    for lab, v in [("pre_5min", pre5), ("post_1min", post1), ("post_5min", post5)]:
        m, lo, hi, n, g = cluster_mean_ci(v, ev.slug.to_numpy())
        res.update({f"{lab}_mean": m, f"{lab}_ci_low": lo, f"{lab}_ci_high": hi})
    if placebo and len(ev):
        pl = [np.nanmean(paths(p, e)[:, K == 5]) for e in placebo_events(p, ev, 200)]
        res["placebo_post_5min_mean"] = float(np.nanmean(pl))
        res["placebo_post_5min_q025"], res["placebo_post_5min_q975"] = map(float, np.nanquantile(pl, [.025, .975]))
        res["p_placebo_ge_actual"] = float(np.mean(np.array(pl) >= res["post_5min_mean"]))
    path = pd.DataFrame({"study": name, "k": K, "mean": np.nanmean(P, axis=0),
                         "n": np.sum(~np.isnan(P), axis=0)})
    return res, path


def bursts(p):
    """(a) |5-min move| after attention bursts without recent scoring vs matched control minutes."""
    q = p[p.in_game].copy()
    q["pts3"] = q.groupby("slug").pts_tot.transform(lambda s: s.rolling(3, min_periods=1).sum())
    thr = q[q.split == "development"].n_t0.quantile(.95)
    q["event"] = (q.n_t0 >= thr) & (q.pts3 == 0) & (q.n_t0 > 0)
    q = q.dropna(subset=["y5", "rv_past5", "lv5"])
    q["stage"] = pd.cut(q.sec_remaining, [-1, 360, 720, 1440, 2160, 2880, 1e6]).astype(str)
    q["margin"] = pd.cut(q.score_diff.abs(), [-1, 3, 8, 15, 100]).astype(str)
    q["prob"] = pd.cut(q.p_home, [0, .2, .4, .6, .8, 1], include_lowest=True).astype(str)
    q["vol_t"] = pd.qcut(q.rv_past5.rank(method="first"), 3, labels=False).astype(str)
    q["liq_t"] = pd.qcut(q.lv5.rank(method="first"), 3, labels=False).astype(str)
    cand = q[(q.pts3 == 0)].copy()
    t_idx, c_idx = fw.matched_controls(cand.reset_index(drop=True),
                                       cand.reset_index(drop=True).event,
                                       {"stage": None, "margin": None, "prob": None, "vol_t": None, "liq_t": None})
    cr = cand.reset_index(drop=True)
    diff = cr.loc[t_idx, "y5"].abs().to_numpy() - cr.loc[c_idx, "y5"].abs().to_numpy()
    m, lo, hi, n, g = cluster_mean_ci(diff, cr.loc[t_idx, "slug"].to_numpy())
    pre = (cr.loc[t_idx, "dlogit"].abs().to_numpy() - cr.loc[c_idx, "dlogit"].abs().to_numpy())
    mp, lop, hip, _, _ = cluster_mean_ci(pre, cr.loc[t_idx, "slug"].to_numpy())
    return {"study": "a_attention_bursts_no_recent_scoring", "description":
            f"minutes with posts >= dev 95th pct ({thr:.2f} log1p) and no points in t-2..t, matched on stage, margin, price, past volatility and volume tercile",
            "events": int(cand.event.sum()), "matched_events": int(len(t_idx)), "games": int(cr.loc[t_idx, "slug"].nunique()),
            "post_5min_mean": m, "post_5min_ci_low": lo, "post_5min_ci_high": hi,
            "metric": "difference in |5-min log-odds change| (event - matched control)",
            "same_minute_abs_change_diff_mean": mp, "same_minute_ci_low": lop, "same_minute_ci_high": hip}


def main():
    p = load()
    posts = pd.read_parquet(rx.EXT / "data/processed/social/posts_features.parquet")
    posts = posts[posts.split.isin(["development", "validation"])]
    posts = posts[(posts.observable_at >= posts.tip_utc) & (posts.observable_at <= posts.final_play_utc)].drop_duplicates(["slug", "uri"])
    sign = np.select([posts.sentiment_target.eq("home"), posts.sentiment_target.eq("away")], [1, -1], 0)
    posts = posts.assign(direction=posts.avail_direction * sign, minute=posts.observable_at.dt.floor("min"))
    results, paths_all = [bursts(p)], []

    def ev_from(df):
        e = df[df.direction != 0].groupby(["slug", "minute"]).direction.sum().reset_index()
        e["direction"] = np.sign(e.direction)
        return e[e.direction != 0]

    novel = posts[posts.novelty_class.eq("potentially_novel") & posts.availability]
    for name, df, desc in [
        ("b_potentially_novel_availability", novel, "in-game potentially novel availability posts (unverified), direction = availability sign toward home"),
        ("c_credible_availability", posts[posts.availability & posts.credible_source.fillna(False).astype(bool)], "availability posts by official/journalist/analyst accounts"),
        ("c_fan_availability", posts[posts.availability & posts.source_category.eq("general_fan")], "availability posts by general-fan accounts"),
        ("b_repeated_availability", posts[posts.novelty_class.eq("repeated_information") & posts.availability], "repeated availability information (contrast)")]:
        r, pth = summarize(name, p, ev_from(df), desc)
        results.append(r); paths_all.append(pth)
    # (d) strong net-sentiment shifts without recent scoring
    q = p[p.in_game].copy()
    q["pts3"] = q.groupby("slug").pts_tot.transform(lambda s: s.rolling(3, min_periods=1).sum())
    thr = q[q.split == "development"].sent_net5.abs().quantile(.95)
    d = q[(q.sent_net5.abs() >= thr) & (q.pts3 == 0)][["slug", "minute", "sent_net5"]]
    d = d.assign(direction=np.sign(d.sent_net5))[["slug", "minute", "direction"]]
    r, pth = summarize("d_strong_sentiment_no_recent_scoring", p, d, f"|sent_net5| >= dev 95th pct ({thr:.3f}), no points in t-2..t; direction = sign toward home")
    results.append(r); paths_all.append(pth)
    res = pd.DataFrame(results)
    res.to_csv(OUT / "event_studies.csv", index=False)
    pd.concat(paths_all).to_csv(OUT / "event_paths.csv", index=False)
    print(res.round(4).T.to_string())


if __name__ == "__main__":
    main()
