"""Score the human relevance review (run AFTER human labelling is complete).

Usage (from research_extension/code):
    ../.venv/bin/python score_relevance_review.py ../review/human_validation/private/alicia/T2_relevance.csv \
        [../review/human_validation/private/misimi/T2_relevance.csv] [--resolved ../review/human_validation/private/resolved/T2_relevance.csv]
    (label files are private and git-ignored; see review/human_validation/README.md)

Each label file is a filled copy of review/relevance_review_TEMPLATE.csv with `label` in
{relevant, irrelevant, ambiguous}. With two files: inter-rater agreement is reported and the
consensus label is used (disagreements -> 'ambiguous' unless resolved in a third file passed
with --resolved). Outputs: results/phase1/query_validation/human_review_metrics.json and
human_review_merged.csv.

Metrics
  * inter-rater: % agreement, Cohen's kappa (3 categories and relevant-vs-not)
  * human vs AI (Claude) labels: % agreement, Cohen's kappa, confusion matrix
  * relevance rule vs human labels (relevant vs not), three treatments of 'ambiguous'
    (counted as relevant / irrelevant / excluded):
      - share relevant within each stratum (Q_full, nickname/alias kept, nickname/alias rejected)
      - precision of the RETAINED set and recall of relevant nickname/alias-only posts,
        weighted by stratum population sizes (the sample is stratified, not proportional)
      - stratified bootstrap 95% intervals (10,000 draws, seed 473)
These measure the relevance of RETRIEVED posts only. They say nothing about posts that Bluesky
search never returned (historical search coverage), which this sample cannot measure.
"""
import argparse
import json

import numpy as np
import pandas as pd

import rx_common as rx

R = rx.EXT / "review_sealed"   # AI labels + sample design, kept out of git and out of the reviewers' folder
QV = rx.EXT / "results/phase1/query_validation"
CATS = ["relevant", "irrelevant", "ambiguous"]


def kappa(a, b, cats):
    a, b = pd.Categorical(a, cats), pd.Categorical(b, cats)
    cm = pd.crosstab(a, b, dropna=False).reindex(index=cats, columns=cats, fill_value=0).to_numpy(float)
    n = cm.sum()
    po = np.trace(cm) / n
    pe = (cm.sum(0) * cm.sum(1)).sum() / n ** 2
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan"), float(po)


def load(path):
    d = pd.read_csv(path)
    d["label"] = d.label.astype(str).str.strip().str.lower()
    bad = ~d.label.isin(CATS)
    if bad.any():
        raise ValueError(f"{path}: {bad.sum()} rows without a valid label (relevant/irrelevant/ambiguous)")
    return d[["review_id", "label"]]


def rule_metrics(df, treat):
    y = df.label.map({"relevant": 1, "irrelevant": 0, "ambiguous": {"relevant": 1, "irrelevant": 0, "excluded": np.nan}[treat]})
    d = df.assign(y=y).dropna(subset=["y"])
    share = d.groupby("stratum").y.mean()
    pop = d.groupby("stratum").stratum_population_posts.first()
    rel = share * pop
    kept = ["Q_full", "nick_alias_only_kept"]
    prec = rel[kept].sum() / pop[kept].sum()
    recall = rel["nick_alias_only_kept"] / (rel["nick_alias_only_kept"] + rel["nick_alias_only_rejected"])
    no_rule = rel.sum() / pop.sum()
    return {"share_relevant_by_stratum": share.round(4).to_dict(), "precision_retained": float(prec),
            "precision_without_rule": float(no_rule), "recall_nick_alias_only": float(recall)}


def bootstrap(df, treat, draws=10000, seed=473):
    rng = np.random.default_rng(seed)
    groups = {k: v.reset_index(drop=True) for k, v in df.groupby("stratum")}
    out = []
    for _ in range(draws):
        b = pd.concat([g.iloc[rng.integers(0, len(g), len(g))] for g in groups.values()])
        m = rule_metrics(b, treat)
        out.append([m["precision_retained"], m["precision_without_rule"], m["recall_nick_alias_only"]])
    q = np.nanquantile(np.array(out), [.025, .975], axis=0)
    return {"precision_retained_ci": q[:, 0].tolist(), "precision_without_rule_ci": q[:, 1].tolist(),
            "recall_nick_alias_only_ci": q[:, 2].tolist()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--resolved", default=None)
    ap.add_argument("--draws", type=int, default=10000)
    a = ap.parse_args()
    res = {}
    labs = [load(f) for f in a.files]
    if len(labs) == 2:
        j = labs[0].merge(labs[1], on="review_id", suffixes=("_1", "_2"))
        k3, po3 = kappa(j.label_1, j.label_2, CATS)
        k2, po2 = kappa(j.label_1.eq("relevant"), j.label_2.eq("relevant"), [True, False])
        res["inter_rater"] = {"n": len(j), "agreement_3cat": po3, "kappa_3cat": k3,
                             "agreement_relevant_vs_not": po2, "kappa_relevant_vs_not": k2,
                             "disagreements": j[j.label_1 != j.label_2].review_id.tolist()}
        j["label"] = np.where(j.label_1 == j.label_2, j.label_1, "ambiguous")
        if a.resolved:
            r = load(a.resolved).set_index("review_id").label
            j.loc[j.review_id.isin(r.index), "label"] = j.review_id.map(r)
        human = j[["review_id", "label"]]
    else:
        human = labs[0]
    design = pd.read_csv(R / "SEALED_sample_design.csv")
    ai = pd.read_csv(R / "SEALED_ai_labels.csv")
    df = human.merge(design, on="review_id").merge(ai[["review_id", "ai_label"]], on="review_id")
    if len(df) != 120:
        print(f"WARNING: {len(df)} labelled posts (expected 120)")
    hum_bin = df.label.eq("relevant")
    ai_bin = df.ai_label.eq("yes")
    kb, pob = kappa(hum_bin, ai_bin, [True, False])
    res["human_vs_ai"] = {"agreement_relevant_vs_not": pob, "kappa": kb,
                          "confusion_human_rows_ai_cols": pd.crosstab(df.label, df.ai_label).to_dict()}
    res["label_counts"] = df.label.value_counts().to_dict()
    for treat in ("excluded", "relevant", "irrelevant"):
        res[f"rule_ambiguous_as_{treat}"] = {**rule_metrics(df, treat), **bootstrap(df, treat, a.draws)}
    res["note"] = ("Metrics describe the relevance of RETRIEVED posts. Historical search coverage (posts never "
                   "returned by Bluesky search) is not measurable from this sample.")
    df.to_csv(QV / "human_review_merged.csv", index=False)
    (QV / "human_review_metrics.json").write_text(json.dumps(res, indent=2, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
