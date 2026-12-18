"""Score completed label sheets: inter-labeller agreement and pipeline accuracy against adjudicated labels.

    python product/eval/score_gold.py

Inputs: $COURTSIDE_DATA/eval/label_sheet_alicia.csv, label_sheet_misimi.csv (filled), gold_sample.csv.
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


def main():
    ev = DATA / "eval"
    a = pd.read_csv(ev / "label_sheet_alicia.csv", dtype=str).fillna("")
    b = pd.read_csv(ev / "label_sheet_misimi.csv", dtype=str).fillna("")
    g = pd.read_csv(ev / "gold_sample.csv", dtype=str)
    for d in (a, b):
        if (d.relevant.str.strip() == "").any():
            raise SystemExit("A label sheet is incomplete.")
        d["relevant"] = d.relevant.str.strip().str.lower().str[0] == "y"
        d["claim"] = d.claim.str.strip().str.lower().replace("", "none")
    m = g.merge(a[["post_id", "relevant", "claim"]], on="post_id").merge(
        b[["post_id", "relevant", "claim"]], on="post_id", suffixes=("_a", "_b"))
    res = {"n": len(m), "kappa_relevant": kappa(m.relevant_a, m.relevant_b), "kappa_claim": kappa(m.claim_a, m.claim_b)}
    agree = (m.relevant_a == m.relevant_b) & (m.claim_a == m.claim_b)
    res["disputed"] = int((~agree).sum())
    d = m[agree].copy()
    d["true_rel"], d["true_claim"] = d.relevant_a, d.claim_a
    d["pred_rel"] = d.relevance_pass.str.lower() == "true"
    d["pred_claim"] = d.availability_claim
    d["weight"] = d.weight.astype(float)
    res["pipeline"] = weighted_metrics(d)
    (ev / "gold_scores.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
