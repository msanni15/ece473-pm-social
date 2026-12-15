"""Score the consolidated human validation (independent reliability assessment; changes no model).

Reads    review/human_validation/{alicia,misimi}/P1a,P2a,P2b,P3a,P3b_*.csv   (human labels)
         review/human_validation/resolved/<same file name>                  (optional adjudicated rows)
         review_sealed/phase2/*_automated.csv                                (automated labels; Alicia's machine)
Writes   results/human_validation/human_validation_metrics.json and .md

Relevance (P1b) is scored by the existing code/score_relevance_review.py (see review/human_validation/README.md).

Consensus per cell: both annotators agree -> that value; only one labelled -> that value (counted as
single-annotated); they disagree -> the resolved file's value if present, otherwise excluded.
These metrics describe classification reliability only. They must not be used to change any feature or model
that was evaluated on the 202 test games; any re-analysis with corrected labels is exploratory.
"""
import argparse
import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import cohen_kappa_score

import rx_common as rx

WHO = ("alicia", "misimi")
CRED = {"official", "journalist", "analyst"}


def col(d, name):
    m = [c for c in d.columns if c == name or c.startswith(name + " ")]
    return m[0] if m else None


def clean(s):
    s = s.astype(str).str.strip().str.lower()
    return s.where(~s.isin(["", "nan", "none_", "na"]), np.nan)


def load(root, fname, idcol, fields):
    out = {}
    for w in WHO:
        p = root / w / fname
        if p.exists():
            d = pd.read_csv(p, dtype=str, keep_default_na=False).set_index(idcol)
            out[w] = pd.DataFrame({f: clean(d[col(d, f)]) for f in fields if col(d, f)}, index=d.index)
    res = root / "resolved" / fname
    resolved = None
    if res.exists():
        d = pd.read_csv(res, dtype=str, keep_default_na=False).set_index(idcol)
        resolved = pd.DataFrame({f: clean(d[col(d, f)]) for f in fields if col(d, f)}, index=d.index)
    return out, resolved


def agreement(ann, fields):
    if len(ann) < 2:
        return {}
    a, b = ann["alicia"], ann["misimi"]
    rep = {}
    for f in fields:
        if f not in a or f not in b:
            continue
        both = a[f].notna() & b[f].reindex(a.index).notna()
        x, y = a.loc[both, f], b[f].reindex(a.index)[both]
        if len(x) == 0:
            rep[f] = {"n_both": 0}
            continue
        k = cohen_kappa_score(x, y) if (x.nunique() > 1 or y.nunique() > 1) else float("nan")
        rep[f] = {"n_both": int(len(x)), "pct_agree": round(100 * float((x == y).mean()), 1),
                  "cohen_kappa": None if np.isnan(k) else round(float(k), 3)}
    return rep


def consensus(ann, resolved, fields):
    idx = sorted(set().union(*[set(d.index) for d in ann.values()])) if ann else []
    out = pd.DataFrame(index=idx)
    for f in fields:
        a = ann.get("alicia", pd.DataFrame()).get(f, pd.Series(dtype=object)).reindex(idx)
        b = ann.get("misimi", pd.DataFrame()).get(f, pd.Series(dtype=object)).reindex(idx)
        v = pd.Series(np.where(a.notna() & b.notna() & (a == b), a, np.where(a.isna(), b, np.where(b.isna(), a, np.nan))), index=idx)
        if resolved is not None and f in resolved:
            r = resolved[f].reindex(idx)
            v = v.where(~(a.notna() & b.notna() & (a != b)) | r.isna(), r)
        out[f] = v.replace({"nan": np.nan})
    return out


def prf(auto, human, positive):
    ok = auto.notna() & human.notna()
    a, h = auto[ok] == positive, human[ok] == positive
    tp = int((a & h).sum())
    return {"n": int(ok.sum()), "auto_positive": int(a.sum()), "human_positive": int(h.sum()),
            "precision": round(tp / a.sum(), 3) if a.sum() else None, "recall": round(tp / h.sum(), 3) if h.sum() else None}


def score_content(root, sealed):
    f = ["content_category", "sentiment_toward_home", "sentiment_toward_away", "explicit_prediction", "availability_info",
         "availability_team", "availability_direction", "reaction_to_game_event"]
    ann, res = load(root, "P1a_content_sentiment.csv", "review_id", f)
    if not ann:
        return {"status": "no labels"}
    c = consensus(ann, res, f)
    auto = pd.read_csv(sealed / "content_sentiment_automated.csv").astype({"review_id": str}).set_index("review_id").reindex(c.index)
    out = {"agreement": agreement(ann, f), "n_items_with_consensus_category": int(c.content_category.notna().sum())}
    ok = c.content_category.notna()
    out["category_accuracy"] = round(float((auto.content_category[ok].str.lower() == c.content_category[ok]).mean()), 3) if ok.any() else None
    out["category_by_auto_label"] = {k: prf(auto.content_category.str.lower(), c.content_category, k)
                                     for k in sorted(auto.content_category.dropna().str.lower().unique())}
    out["category_by_stratum_precision"] = {
        s: round(float((auto.content_category[ok & (auto.stratum == s)].str.lower() == c.content_category[ok & (auto.stratum == s)]).mean()), 3)
        for s in auto.stratum.unique() if (ok & (auto.stratum == s)).any()}
    av_auto = auto.availability.astype(str).str.lower().map({"true": "yes", "false": "no"})
    out["availability"] = prf(av_auto, c.availability_info, "yes")
    pred_auto = auto.prediction_direction.map({1: "home", -1: "away", 0: "none"})
    okp = c.explicit_prediction.notna()
    out["prediction_direction_accuracy"] = round(float((pred_auto[okp] == c.explicit_prediction[okp]).mean()), 3) if okp.any() else None
    out["reaction"] = prf(auto.reaction.astype(str).str.lower().map({"true": "yes", "false": "no"}), c.reaction_to_game_event, "yes")
    sent = {}
    for side, hcol, acol in [("home", "sentiment_toward_home", "sent_toward_home"), ("away", "sentiment_toward_away", "sent_toward_away")]:
        h = pd.to_numeric(c[hcol], errors="coerce")
        a = pd.to_numeric(auto[acol], errors="coerce")
        ok2 = h.notna() & a.notna()
        if ok2.sum() >= 3:
            sa = np.sign(a[ok2].where(a[ok2].abs() >= 0.05, 0))
            sent[side] = {"n": int(ok2.sum()), "sign_agreement": round(float((sa == np.sign(h[ok2])).mean()), 3),
                          "spearman": round(float(spearmanr(a[ok2], h[ok2]).statistic), 3)}
    out["sentiment_vs_vader"] = sent
    return out


def human_direction(team, effect):
    m = {("home", "negative"): -1, ("home", "positive"): 1, ("away", "negative"): 1, ("away", "positive"): -1}
    return pd.Series([m.get((t, e), 0) if isinstance(t, str) and isinstance(e, str) else np.nan for t, e in zip(team, effect)],
                     index=team.index)


def score_credible(root, sealed, fname, autofile):
    f = ["A_is_injury_or_availability_news", "A_team_affected", "A_implied_effect_on_team", "A_author_is_credible_nba_source",
         "B_is_new_information"]
    ann, res = load(root, fname, "event_post_id", f)
    if not ann:
        return {"status": "no labels"}
    c = consensus(ann, res, f)
    auto = pd.read_csv(sealed / autofile)
    auto["event_post_id"] = auto.event_post_id.astype(str)
    if not auto.event_post_id.str.startswith(("D", "T")).all():
        auto["event_post_id"] = "D" + auto.event_post_id
    auto = auto.set_index("event_post_id").reindex(c.index)
    labelled = c.A_is_injury_or_availability_news.notna()
    inj = c.A_is_injury_or_availability_news.eq("yes")
    hdir = human_direction(c.A_team_affected, c.A_implied_effect_on_team)
    okd = inj & hdir.notna()
    valid = inj & c.A_author_is_credible_nba_source.eq("yes") & (hdir == auto.direction)
    out = {"agreement": agreement(ann, f), "n_labelled": int(labelled.sum()),
           "share_actually_injury_or_availability_news": round(float(inj[labelled].mean()), 3) if labelled.any() else None,
           "share_author_credible": round(float(c.A_author_is_credible_nba_source.eq("yes")[c.A_author_is_credible_nba_source.notna()].mean()), 3)
           if c.A_author_is_credible_nba_source.notna().any() else None,
           "direction_matches_automated_among_injury_news": round(float((hdir[okd] == auto.direction[okd]).mean()), 3) if okd.any() else None,
           "share_fully_valid_events (injury news, credible author, same direction)": round(float(valid[labelled].mean()), 3) if labelled.any() else None,
           "new_information_among_checked": c.B_is_new_information.value_counts().to_dict()}
    if "in_event_study" in auto:
        es = auto.in_event_study.astype(str).str.lower().eq("true") & labelled
        out["share_fully_valid_events_in_event_study_rows"] = round(float(valid[es].mean()), 3) if es.any() else None
    return out


def score_novelty(root, sealed):
    f = ["is_new_information", "information_type", "team_affected"]
    ann, res = load(root, "P3a_novelty.csv", "event_id", f)
    if not ann:
        return {"status": "no labels"}
    c = consensus(ann, res, f)
    auto = pd.read_csv(sealed / "novel_events_automated.csv").astype({"event_id": str}).set_index("event_id").reindex(c.index)
    ok = c.is_new_information.notna()
    return {"agreement": agreement(ann, f), "n_labelled": int(ok.sum()),
            "is_new_information": c.is_new_information[ok].value_counts().to_dict(),
            "precision_of_potentially_novel (share yes)": round(float(c.is_new_information[ok].eq("yes").mean()), 3) if ok.any() else None,
            "share_yes_by_automated_source_role": c.is_new_information[ok].eq("yes").groupby(auto.source_role[ok]).mean().round(3).to_dict(),
            "information_type": c.information_type.value_counts().to_dict()}


def score_authors(root, sealed):
    f = ["role", "nba_specific", "role_verifiable_for_oct-dec_2026"]
    ann, res = load(root, "P3b_author_roles.csv", "author_id", f)
    if not ann:
        return {"status": "no labels"}
    c = consensus(ann, res, f)
    auto = pd.read_csv(sealed / "author_roles_automated.csv").astype({"author_id": str}).set_index("author_id").reindex(c.index)
    a = auto.source_role.str.replace("_unverified", "", regex=False).str.lower()
    ok = c.role.notna()
    acred, hcred = a.isin(CRED), c.role.isin(CRED)
    tp = int((acred & hcred & ok).sum())
    return {"agreement": agreement(ann, f), "n_labelled": int(ok.sum()),
            "role_accuracy": round(float((a[ok] == c.role[ok]).mean()), 3) if ok.any() else None,
            "credible_set (official/journalist/analyst)": {
                "precision": round(tp / (acred & ok).sum(), 3) if (acred & ok).sum() else None,
                "recall": round(tp / (hcred & ok).sum(), 3) if (hcred & ok).sum() else None},
            "confusion (automated -> human)": pd.crosstab(a[ok], c.role[ok]).to_dict(orient="index") if ok.any() else {}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels-root", default=str(rx.EXT / "review/human_validation"))
    ap.add_argument("--sealed", default=str(rx.EXT / "review_sealed/phase2"))
    ap.add_argument("--out", default=str(rx.EXT / "results/human_validation"))
    a = ap.parse_args()
    from pathlib import Path
    root, sealed, out = Path(a.labels_root), Path(a.sealed), Path(a.out)
    rep = {"note": "Independent reliability assessment of automated classifications. Not used to modify any evaluated "
                   "forecasting model; any re-analysis with these labels is exploratory and needs a new untouched sample "
                   "for confirmation. Content, novelty and author samples are stratified/prioritised, so metrics are "
                   "sample-level, not population-weighted.",
           "P1a_content_sentiment": score_content(root, sealed),
           "P2a_credible_injury_devval": score_credible(root, sealed, "P2a_credible_injury_devval.csv", "credible_injury_events_automated.csv"),
           "P2b_credible_injury_test": score_credible(root, sealed, "P2b_credible_injury_test.csv", "credible_injury_events_test_automated.csv"),
           "P3a_novelty": score_novelty(root, sealed),
           "P3b_author_roles": score_authors(root, sealed),
           "P1b_relevance": "scored separately by code/score_relevance_review.py"}
    out.mkdir(parents=True, exist_ok=True)
    (out / "human_validation_metrics.json").write_text(json.dumps(rep, indent=2, default=str))
    lines = ["# Human validation metrics (generated)", "", rep["note"], ""]
    for k, v in rep.items():
        if k != "note":
            lines += [f"## {k}", "", "```", json.dumps(v, indent=2, default=str), "```", ""]
    (out / "human_validation_metrics.md").write_text("\n".join(lines))
    print(json.dumps(rep, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
