"""Reliability metrics for the streamlined human validation (config/human_validation_sampling_protocol.json).

Independent assessment of classification reliability only: nothing here modifies, refits or re-evaluates any
forecasting model. Any re-analysis with corrected labels is exploratory.

Reads   review/human_validation/private/{alicia,misimi}/T1,T3,T4,T5_*.csv      human labels (private, git-ignored)
        review/human_validation/private/resolved/<task>.csv                    optional jointly settled rows
        review_sealed/validation_v2/<task>_automated.csv                       automated labels, strata, weights
Writes  results/human_validation/reliability_metrics.json, reliability_summary.md, confusion_<task>_<field>.csv
T2 (relevance) is scored by code/score_relevance_review.py (see review/human_validation/README.md).

Human-human: % agreement, Cohen's kappa, Gwet's AC1 (nominal), quadratic-weighted kappa (sentiment, -2..+2);
95% item-bootstrap intervals (2,000 draws, seed 473).
Automated vs human consensus: accuracy (design-weighted where stratified; stratified bootstrap interval),
per-class precision / recall / F1 (sample-level), confusion matrices (automated rows x human columns).
Consensus: both agree -> label; only one labelled -> that label (counted as single); disagree -> resolved label or excluded.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import cohen_kappa_score

import rx_common as rx

WHO = ("alicia", "misimi")
B, SEED = 2000, 473
CRED = {"official", "journalist", "analyst"}


def clean(s):
    s = s.astype(str).str.strip().str.lower()
    return s.where(~s.isin(["", "nan", "na", "none_"]), np.nan)


def load(root, task, fields, sub=""):
    ann = {}
    for w in WHO:
        p = root / sub / w / f"{task}.csv"
        if p.exists():
            d = pd.read_csv(p, dtype=str, keep_default_na=False).set_index("item_id")
            ann[w] = pd.DataFrame({f: clean(d[f]) for f in fields if f in d}, index=d.index)
    res = None
    p = root / "resolved" / f"{task}.csv"
    if p.exists():
        d = pd.read_csv(p, dtype=str, keep_default_na=False).set_index("item_id")
        res = pd.DataFrame({f: clean(d[f]) for f in fields if f in d}, index=d.index)
    return ann, res


def ac1(x, y):
    cats = sorted(set(x) | set(y))
    if len(cats) < 2:
        return float("nan")
    pa = float((x == y).mean())
    pi = np.array([((x == c).mean() + (y == c).mean()) / 2 for c in cats])
    pe = float((pi * (1 - pi)).sum() / (len(cats) - 1))
    return (pa - pe) / (1 - pe) if pe < 1 else float("nan")


def boot_ci(fn, x, y, g):
    vals = []
    n = len(x)
    for _ in range(B):
        i = g.integers(0, n, n)
        try:
            v = fn(x.iloc[i].reset_index(drop=True), y.iloc[i].reset_index(drop=True))
        except Exception:
            v = np.nan
        vals.append(v)
    vals = np.array(vals, dtype=float)
    vals = vals[~np.isnan(vals)]
    return [round(float(np.quantile(vals, .025)), 3), round(float(np.quantile(vals, .975)), 3)] if len(vals) > 50 else None


def human_human(ann, fields, ordinal=()):
    if len(ann) < 2:
        return {"status": "needs both annotators"}
    a, b = ann["alicia"], ann["misimi"].reindex(ann["alicia"].index)
    out = {}
    for f in fields:
        if f not in a or f not in b:
            continue
        ok = a[f].notna() & b[f].notna()
        x, y = a.loc[ok, f].reset_index(drop=True), b.loc[ok, f].reset_index(drop=True)
        if len(x) < 2:
            out[f] = {"n_both": int(len(x))}
            continue
        g = np.random.default_rng(SEED)
        kap = lambda p, q: cohen_kappa_score(p, q) if (p.nunique() > 1 or q.nunique() > 1) else np.nan
        r = {"n_both": int(len(x)), "pct_agree": round(100 * float((x == y).mean()), 1),
             "cohen_kappa": None if np.isnan(kap(x, y)) else round(float(kap(x, y)), 3), "kappa_ci95": boot_ci(kap, x, y, g),
             "gwet_ac1": None if np.isnan(ac1(x, y)) else round(float(ac1(x, y)), 3), "ac1_ci95": boot_ci(ac1, x, y, g)}
        if f in ordinal:
            xi, yi = pd.to_numeric(x, errors="coerce"), pd.to_numeric(y, errors="coerce")
            okn = xi.notna() & yi.notna()
            if okn.sum() >= 5:
                wk = lambda p, q: cohen_kappa_score(p.astype(int), q.astype(int), weights="quadratic")
                r["quadratic_weighted_kappa"] = round(float(wk(xi[okn], yi[okn])), 3)
                r["qwk_ci95"] = boot_ci(wk, xi[okn].reset_index(drop=True), yi[okn].reset_index(drop=True), g)
        out[f] = r
    return out


def consensus(ann, res, fields):
    idx = list(dict.fromkeys(i for d in ann.values() for i in d.index))
    out, single = pd.DataFrame(index=idx), {}
    for f in fields:
        a = ann.get("alicia", pd.DataFrame()).get(f, pd.Series(dtype=object)).reindex(idx)
        b = ann.get("misimi", pd.DataFrame()).get(f, pd.Series(dtype=object)).reindex(idx)
        v = a.where(a.notna() & b.notna() & (a == b))
        v = v.fillna(a.where(b.isna())).fillna(b.where(a.isna()))
        if res is not None and f in res:
            r = res[f].reindex(idx)
            v = v.where(~(a.notna() & b.notna() & (a != b)), r)
        out[f] = v
        single[f] = int((a.notna() ^ b.notna()).sum())
    return out, single


def weighted_acc(match, w, strata, g):
    ok = match.notna()
    m, w, s = match[ok].astype(float), w[ok], strata[ok]
    if len(m) == 0:
        return None
    est = float((m * w).sum() / w.sum())
    vals = []
    for _ in range(B):
        idx = np.concatenate([g.choice(np.where(s.to_numpy() == k)[0], (s == k).sum()) for k in s.unique()])
        vals.append(float((m.iloc[idx] * w.iloc[idx]).sum() / w.iloc[idx].sum()))
    return {"n": int(len(m)), "estimate": round(est, 3), "ci95": [round(float(np.quantile(vals, .025)), 3), round(float(np.quantile(vals, .975)), 3)]}


def per_class(auto, human):
    ok = auto.notna() & human.notna()
    a, h = auto[ok], human[ok]
    rep = {}
    for k in sorted(set(a) | set(h)):
        tp, ap, hp = int(((a == k) & (h == k)).sum()), int((a == k).sum()), int((h == k).sum())
        p = tp / ap if ap else None
        r = tp / hp if hp else None
        rep[k] = {"auto_n": ap, "human_n": hp, "precision": None if p is None else round(p, 3), "recall": None if r is None else round(r, 3),
                  "f1": None if not (p and r) else round(2 * p * r / (p + r), 3)}
    return rep


def confusion(out, task, field, auto, human):
    ok = auto.notna() & human.notna()
    if ok.any():
        pd.crosstab(auto[ok].rename("automated"), human[ok].rename("human")).to_csv(out / f"confusion_{task}_{field}.csv")


def score_t1(root, sealed, out, sub=""):
    task = "T1_content_sentiment" + ("_optional" if sub else "")
    f = ["content_category", "sentiment_toward_home", "sentiment_toward_away", "explicit_prediction", "availability_info", "reaction_to_game_event"]
    ann, res = load(root, task, f, sub)
    if not ann:
        return {"status": "no labels"}
    c, single = consensus(ann, res, f)
    A = pd.read_csv(sealed / f"{task}_automated.csv").set_index("item_id").reindex(c.index)
    w = A.get("weight", pd.Series(1.0, index=A.index)).fillna(1.0)
    g = np.random.default_rng(SEED)
    cat_a = A.content_category.str.lower()
    rep = {"human_human": human_human(ann, f, ordinal=("sentiment_toward_home", "sentiment_toward_away")), "single_annotated_cells": single,
           "category_accuracy" + ("_weighted" if not sub else ""): weighted_acc((cat_a == c.content_category).where(c.content_category.notna()), w, A.stratum, g),
           "category_per_class": per_class(cat_a, c.content_category)}
    confusion(out, task, "content_category", cat_a, c.content_category)
    for name, auto in [("availability_info", A.availability.astype(str).str.lower().map({"true": "yes", "false": "no"})),
                       ("explicit_prediction", A.prediction_direction.map({1: "home", -1: "away", 0: "none"})),
                       ("reaction_to_game_event", A.reaction.astype(str).str.lower().map({"true": "yes", "false": "no"}))]:
        if name in c:
            rep[f"{name}_accuracy"] = weighted_acc((auto == c[name]).where(c[name].notna() & auto.notna()), w, A.stratum, g)
            rep[f"{name}_per_class"] = per_class(auto, c[name])
            confusion(out, task, name, auto, c[name])
    sent = {}
    for side in ("home", "away"):
        hs = pd.to_numeric(c[f"sentiment_toward_{side}"], errors="coerce")
        au = pd.to_numeric(A[f"sent_toward_{side}"], errors="coerce")
        ok = hs.notna() & au.notna()
        if ok.sum() >= 5:
            sa = np.sign(au[ok].where(au[ok].abs() >= 0.05, 0))
            sent[side] = {"n": int(ok.sum()), "sign_agreement": round(float((sa == np.sign(hs[ok])).mean()), 3),
                          "spearman_vs_vader": round(float(spearmanr(au[ok], hs[ok]).statistic), 3)}
    rep["sentiment_vs_vader"] = sent
    return rep


def human_dir(team, eff):
    m = {("home", "negative"): -1, ("home", "positive"): 1, ("away", "negative"): 1, ("away", "positive"): -1}
    return pd.Series([m.get((t, e), 0) if isinstance(t, str) and isinstance(e, str) else np.nan for t, e in zip(team, eff)], index=team.index)


def score_t3(root, sealed, out, sub=""):
    task = "T3_credible_injury" + ("_optional" if sub else "")
    f = ["is_injury_or_availability_news", "team_affected", "implied_effect_on_team", "author_is_credible_nba_source", "is_new_information"]
    ann, res = load(root, task, f, sub)
    if not ann:
        return {"status": "no labels"}
    c, single = consensus(ann, res, f)
    A = pd.read_csv(sealed / f"{task}_automated.csv").set_index("item_id").reindex(c.index)
    w = A.get("weight", pd.Series(1.0, index=A.index)).fillna(1.0)
    g = np.random.default_rng(SEED)
    inj = c.is_injury_or_availability_news.eq("yes").where(c.is_injury_or_availability_news.notna())
    cred = c.author_is_credible_nba_source.eq("yes").where(c.author_is_credible_nba_source.notna())
    hd = human_dir(c.team_affected, c.implied_effect_on_team)
    valid = (inj.fillna(False) & cred.fillna(False) & (hd == A.direction)).where(c.is_injury_or_availability_news.notna())
    rep = {"human_human": human_human(ann, f), "single_annotated_cells": single,
           "share_genuine_injury_or_availability_news": weighted_acc(inj, w, A.stratum, g),
           "share_author_credible": weighted_acc(cred, w, A.stratum, g),
           "share_fully_valid_events (genuine, credible author, same direction)": weighted_acc(valid, w, A.stratum, g),
           "by_stratum_fully_valid": valid.groupby(A.stratum).mean().round(3).to_dict(),
           "direction_agreement_among_genuine": round(float((hd[inj.fillna(False)] == A.direction[inj.fillna(False)]).mean()), 3) if inj.fillna(False).any() else None}
    if "is_new_information" in c:
        rep["new_information (stage B)"] = c.is_new_information.value_counts().to_dict()
    confusion(out, task, "author_credible_vs_auto_role", A.source_role.str.replace("_unverified", "", regex=False), c.author_is_credible_nba_source)
    return rep


def score_t4(root, sealed, out, sub=""):
    task = "T4_novelty" + ("_optional" if sub else "")
    f = ["contains_game_information_beyond_score", "new_relative_to_shown_evidence", "information_type"]
    ann, res = load(root, task, f, sub)
    if not ann:
        return {"status": "no labels"}
    c, single = consensus(ann, res, f)
    A = pd.read_csv(sealed / f"{task}_automated.csv").set_index("item_id").reindex(c.index)
    w = A.get("weight", pd.Series(1.0, index=A.index)).fillna(1.0)
    g = np.random.default_rng(SEED)
    beyond = c.contains_game_information_beyond_score.eq("yes").where(c.contains_game_information_beyond_score.notna())
    new = c.new_relative_to_shown_evidence.eq("yes").where(c.new_relative_to_shown_evidence.notna())
    both = (beyond.fillna(False) & new.fillna(False)).where(beyond.notna() & new.notna())
    return {"human_human": human_human(ann, f), "single_annotated_cells": single,
            "share_with_information_beyond_score": weighted_acc(beyond, w, A.stratum, g),
            "share_new_relative_to_evidence": weighted_acc(new, w, A.stratum, g),
            "precision_of_potentially_novel (beyond score AND new)": weighted_acc(both, w, A.stratum, g),
            "information_type": c.information_type.value_counts().to_dict()}


def score_t5(root, sealed, out, sub=""):
    task = "T5_author_roles" + ("_optional" if sub else "")
    f = ["role", "nba_specific"]
    ann, res = load(root, task, f, sub)
    if not ann:
        return {"status": "no labels"}
    c, single = consensus(ann, res, f)
    A = pd.read_csv(sealed / f"{task}_automated.csv").set_index("item_id").reindex(c.index)
    w = A.get("weight", pd.Series(1.0, index=A.index)).fillna(1.0)
    g = np.random.default_rng(SEED)
    role_a = A.source_role.str.replace("_unverified", "", regex=False).str.lower()
    ca, ch = role_a.isin(CRED).map({True: "credible", False: "other"}), c.role.map(lambda r: np.nan if pd.isna(r) else ("credible" if r in CRED else "other"))
    confusion(out, task, "role", role_a, c.role)
    return {"human_human": human_human(ann, f), "single_annotated_cells": single,
            "role_accuracy": weighted_acc((role_a == c.role).where(c.role.notna()), w, A.stratum, g),
            "credible_set_accuracy": weighted_acc((ca == ch).where(ch.notna()), w, A.stratum, g),
            "credible_set_per_class": per_class(ca, ch), "role_per_class": per_class(role_a, c.role)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels-root", default=str(rx.EXT / "review/human_validation/private"))
    ap.add_argument("--sealed", default=str(rx.EXT / "review_sealed/validation_v2"))
    ap.add_argument("--out", default=str(rx.EXT / "results/human_validation"))
    a = ap.parse_args()
    root, sealed, out = Path(a.labels_root), Path(a.sealed), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rep = {"note": "Classification reliability only; not used to modify any evaluated forecasting model. Core samples follow "
                   "config/human_validation_sampling_protocol.json; optional samples are not representative and are reported separately.",
           "T1_content_sentiment": score_t1(root, sealed, out), "T3_credible_injury": score_t3(root, sealed, out),
           "T4_novelty": score_t4(root, sealed, out), "T5_author_roles": score_t5(root, sealed, out),
           "T2_relevance": "scored by code/score_relevance_review.py",
           "optional": {"T1": score_t1(root, sealed, out, "optional"), "T3": score_t3(root, sealed, out, "optional"),
                        "T4": score_t4(root, sealed, out, "optional"), "T5": score_t5(root, sealed, out, "optional")}}
    (out / "reliability_metrics.json").write_text(json.dumps(rep, indent=2, default=str))
    lines = ["# Classification reliability (generated)", "", rep["note"], ""]
    for k, v in rep.items():
        if k != "note":
            lines += [f"## {k}", "", "```json", json.dumps(v, indent=2, default=str), "```", ""]
    (out / "reliability_summary.md").write_text("\n".join(lines))
    print(json.dumps(rep, default=str)[:2500])


if __name__ == "__main__":
    main()
