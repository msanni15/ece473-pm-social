"""Score completed label sheets: inter-labeller agreement and pipeline accuracy against adjudicated labels.

    python product/eval/score_gold.py

Inputs: $COURTSIDE_DATA/eval/label_sheet_{alicia,misimi}[_<platform>].csv (filled), gold_sample[_<platform>].csv.
Labelling rules: product/eval/LABELLING_RULES.md. Posts labelled by only one person (Reddit: Misimi only) are
scored separately under "single_labeller" with no agreement measure, never mixed with double-labelled results.
Agreement: Cohen's kappa per field (relevant, claim). Adjudication: where labellers disagree the row is
marked 'disputed' and excluded from accuracy (reported count). Accuracy: precision/recall of the relevance
rule and of 'claim != none', plus claim-category accuracy, each with a bootstrap 95% CI (posts resampled,
stratum weights applied). Output: $COURTSIDE_DATA/eval/gold_scores.json (no post text).
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))


def kappa(a: pd.Series, b: pd.Series) -> float:
    cats = sorted(set(a) | set(b))
    n = len(a)
    po = float((a.values == b.values).mean())
    pe = sum((a == c).mean() * (b == c).mean() for c in cats)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def weighted_metrics(df: pd.DataFrame, draws: int = 2000, seed: int = 473) -> dict:
    def m(d):
        w = d.weight
        tp = (w * (d.pred_rel & d.true_rel)).sum(); fp = (w * (d.pred_rel & ~d.true_rel)).sum()
        fn = (w * (~d.pred_rel & d.true_rel)).sum()
        rel = d[d.true_rel]
        claim_acc = (rel.weight * (rel.pred_claim == rel.true_claim)).sum() / rel.weight.sum() if len(rel) else np.nan
        return {"relevance_precision": tp / (tp + fp) if tp + fp else np.nan,
                "relevance_recall": tp / (tp + fn) if tp + fn else np.nan, "claim_accuracy_on_relevant": claim_acc}
    est = m(df)
    rng = np.random.default_rng(seed)
    boots = [m(df.iloc[rng.integers(0, len(df), len(df))]) for _ in range(draws)]
    return {k: {"estimate": v, "ci95": list(np.nanpercentile([b[k] for b in boots], [2.5, 97.5]))} for k, v in est.items()}


def sheets(ev: Path, who: str) -> pd.DataFrame:
    """One labeller's sheets: label_sheet_<who>.csv and/or per-platform label_sheet_<who>_<platform>.csv."""
    files = sorted(ev.glob(f"label_sheet_{who}.csv")) + sorted(ev.glob(f"label_sheet_{who}_*.csv"))
    if not files:
        raise SystemExit(f"No label sheet for {who} in {ev}.")
    return pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True).fillna("").drop_duplicates("post_id")


def _pred(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["pred_rel"] = d.relevance_pass.str.lower() == "true"
    d["pred_claim"] = d.availability_claim
    d["weight"] = d.weight.astype(float)
    return d


def main():
    ev = DATA / "eval"
    a, b = sheets(ev, "alicia"), sheets(ev, "misimi")
    files = sorted(ev.glob("gold_sample.csv")) + sorted(ev.glob("gold_sample_*.csv"))
    if not files:
        raise SystemExit(f"No gold_sample*.csv in {ev}.")
    g = pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True).drop_duplicates("post_id")
    if "weight" not in g:
        # Misimi's per-platform draws (75 claim posts each, seeds 473 then 474) are simple random samples of
        # claim posts: equal weights, and they estimate precision among claim posts only, not recall.
        g["weight"] = "1"
    # Scope follows the labels the sample was drawn with (availability_claim_v1 where a later relabel changed them).
    drawn = g.availability_claim_v1.fillna(g.availability_claim) if "availability_claim_v1" in g else g.availability_claim
    res_scope = ("claim posts only (availability_claim != none when drawn): precision, not recall"
                 if drawn.ne("none").all() else "stratified sample of all posts")
    for d in (a, b):
        if (d.relevant.str.strip() == "").any():
            raise SystemExit("A label sheet is incomplete.")
        d["relevant"] = d.relevant.str.strip().str.lower().str[0] == "y"
        d["claim"] = d.claim.str.strip().str.lower().replace("", "none")
    m = g.merge(a[["post_id", "relevant", "claim"]], on="post_id").merge(
        b[["post_id", "relevant", "claim"]], on="post_id", suffixes=("_a", "_b"))
    res = {"scope": res_scope, "sample_files": [f.name for f in files], "n": len(m),
           "platforms_double_labelled": sorted(m.platform.unique()) if "platform" in m else None,
           "kappa_relevant": kappa(m.relevant_a, m.relevant_b), "kappa_claim": kappa(m.claim_a, m.claim_b)}
    # Raw agreement next to kappa: with nearly every post relevant, kappa_relevant is ~0 even at high agreement.
    res["agreement_relevant"] = float((m.relevant_a == m.relevant_b).mean())
    res["agreement_claim"] = float((m.claim_a == m.claim_b).mean())
    agree = (m.relevant_a == m.relevant_b) & (m.claim_a == m.claim_b)
    res["disputed"] = int((~agree).sum())
    d = m[agree].copy()
    d["true_rel"], d["true_claim"] = d.relevant_a, d.claim_a
    res["pipeline"] = weighted_metrics(_pred(d))
    if "platform" in d:
        res["pipeline_by_platform"] = {p: weighted_metrics(_pred(x)) for p, x in d.groupby("platform")}
    # posts only one person labelled (e.g. Reddit, labelled by Misimi alone): scored against that one labeller,
    # reported separately, with no agreement measure. They are never mixed into the double-labelled results.
    single = {}
    for who, s_ in (("alicia", a), ("misimi", b)):
        only = g.merge(s_[["post_id", "relevant", "claim"]], on="post_id")
        only = only[~only.post_id.isin(m.post_id)].copy()
        if len(only):
            only["true_rel"], only["true_claim"] = only.relevant, only.claim
            for p, x in only.groupby("platform") if "platform" in only else [("all", only)]:
                single[f"{p}:{who}"] = {"n": len(x), "labeller": who, "agreement": "not measured (one labeller)",
                                        "pipeline": weighted_metrics(_pred(x))}
    if single:
        res["single_labeller"] = single
    (ev / "gold_scores.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
