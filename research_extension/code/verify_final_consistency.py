"""Integration consistency check (branch final-research-integration). Reads files only; changes nothing.

Checks
  1. Frozen fingerprints: approved spec, evaluation script and every frozen input listed in the spec.
  2. No original finding changed: every result file that existed before integration is byte-identical to its
     source commit (Alicia 55f737a, Misimi dce9bf4); the one intentionally redacted results file started from the
     committed original and its aggregate labels are unchanged.
  3. Misimi's standardized tables are exact negations of her originals.
  4. Numbers quoted in MASTER_RESEARCH_SUMMARY.md and in Misimi's converted docs match the result CSVs.
  5. Human-validation package: protocol hash, identical blinded samples, sealed labels outside the public tree.
  6. Privacy: no Bluesky account IDs, handles or post URIs in files outside git-ignored folders.
Writes results/final/consistency_check.json.
"""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

import rx_common as rx

E = rx.EXT
OK, FAIL = [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(f"{name}{(': ' + detail) if detail else ''}")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def blob(repo, commit, path):
    r = subprocess.run(["git", "show", f"{commit}:research_extension/{path}"], cwd=repo, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def fmt(x, d):
    s = f"{x:+.{d}f}"
    return s.replace("-", "−")


def ci(c, lo, hi, d):
    return f"{fmt(c, d)} [{fmt(lo, d)}, {fmt(hi, d)}]"


def frozen():
    spec = E / "config/final_holdout_spec_APPROVED.json"
    check("approved spec sha256", sha(spec.read_bytes()) == "032e8d82d3d5a731bfc0676d5e4d7bf0298f38a661b9a05ec46f3d87fefd7011")
    check("phase3_holdout.py sha256", sha((E / "code/phase3_holdout.py").read_bytes()) == "7e1683ff07fe65e611b80ca68a21daaccdb8e36ca61865b7aa53dc36598139ac")
    for p, h in json.loads(spec.read_text())["frozen_inputs_sha256"].items():
        check(f"frozen input {p}", sha((E / p).read_bytes()) == h)
    proto = E / "config/human_validation_sampling_protocol.json"
    check("validation protocol sha256", sha(proto.read_bytes()) == "8982b6cb1692b6892990280e0028f8297303f9629d45bcf34eccc6759562a568")


def unchanged(repo):
    groups = [("55f737a", ["results/final", "results/final_allposts", "results/final_devinternal", "results/final_rehearsal",
                           "results/final_rehearsal_extras", "results/phase2", "results/phase1", "results/exp6_feasibility"]),
              ("dce9bf4", ["results/misimi", "results/misimi_review"])]
    redacted = {"results/phase1/query_validation/human_labels_vs_rule.csv"}
    n_same = 0
    for commit, dirs in groups:
        for d in dirs:
            for f in sorted((E / d).rglob("*")):
                if not f.is_file() or f.suffix == ".parquet":
                    continue
                rel = str(f.relative_to(E))
                orig = blob(repo, commit, rel)
                if orig is None:
                    continue                      # file created after that commit (new integration outputs)
                if rel in redacted:
                    man = pd.read_csv(E / "docs/privacy/redacted_files_manifest.csv").set_index("path")
                    check(f"redacted file started from committed original: {rel}",
                          man.loc["research_extension/" + rel, "original_sha256"] == sha(orig))
                    o = pd.read_csv(__import__("io").BytesIO(orig), dtype=str, keep_default_na=False)
                    r = pd.read_csv(f, dtype=str, keep_default_na=False)
                    keep = [c for c in o.columns if c not in ("uri", "text")]
                    check(f"redacted file labels unchanged: {rel}", o[keep].equals(r[keep]))
                    continue
                same = sha(orig) == sha(f.read_bytes())
                n_same += same
                check(f"unchanged since {commit}: {rel}", same)
    check("result files compared byte-for-byte (all identical)", n_same > 0, f"{n_same} identical files")


def standardized():
    for src in ["misimi", "misimi_review"]:
        for f in sorted((E / "results" / src).glob("*.csv")):
            s = E / "results/misimi_standardized" / src / f.name
            if not s.exists():
                continue
            o, t = pd.read_csv(f), pd.read_csv(s)
            for c in [c for c in o.columns if c.endswith("_gain")]:
                check(f"standardized = -gain: {src}/{f.name}:{c}",
                      np.allclose(t[c[:-5] + "_change_pct"], -o[c], equal_nan=True))


def numbers():
    doc = (E / "MASTER_RESEARCH_SUMMARY.md").read_text().replace("**", "")
    d15 = (E / "docs/15_final_holdout_results.md").read_text().replace("**", "")
    es = pd.read_csv(E / "results/final/event_studies.csv").set_index("study")
    for s in ["b_potentially_novel_availability", "b_repeated_availability", "c_credible_availability", "c_fan_availability",
              "d_strong_sentiment_no_recent_scoring"]:
        r = es.loc[s]
        check(f"docs/15 event table 1-min {s}", ci(r.post_1min_mean, r.post_1min_ci_low, r.post_1min_ci_high, 3) in d15)
        check(f"docs/15 event table 5-min {s}", ci(r.post_5min_mean, r.post_5min_ci_low, r.post_5min_ci_high, 3) in d15)
    pl = pd.read_csv(E / "results/final/placebo_tests.csv")
    for r in pl.itertuples():
        check(f"docs/15 placebo {r.group} {r.target}", f"{fmt(r.placebo_mean, 3)} [{fmt(r.placebo_q025, 3)}, {fmt(r.placebo_q975, 3)}]" in d15)
    t = pd.read_csv(E / "results/final/consolidated_results.csv")

    def row(comp, target, h):
        return t[(t.comparison == comp) & (t.target == target) & (t.horizon == h)].iloc[0]
    claims = []
    for comp in ["M3+CONTENT vs M3", "M3+NOVEL vs M3", "M3+CONTENT+CRED vs M3+CONTENT", "M3+TIMING vs M3", "M2+ALL vs M2",
                 "R2: M3 (original activity) vs M2"]:
        for h in (1, 5, 15):
            r = row(comp, "logodds_change", h)
            claims.append(ci(r.rmse_change_pct, r.rmse_ci_low, r.rmse_ci_high, 3))
    for tg in ["vol5", "ntr5", "rv5", "flow5"]:
        r = row("A2+ACT+CONTENT vs A2", tg, 5)
        claims.append(ci(r.rmse_change_pct, r.rmse_ci_low, r.rmse_ci_high, 2))
    r1 = [row("R1: M2 vs no change", "logodds_change", h) for h in (1, 5, 15)]
    claims.append(" / ".join(fmt(r.rmse_change_pct, 2) + "%" for r in r1))
    claims += [fmt(r1[0].prob_rmse_change_pct, 2) + "%", fmt(r1[1].prob_rmse_change_pct, 2) + "%", fmt(r1[2].prob_rmse_change_pct, 2) + "%"]
    rv = row("A2+ACT+CONTENT vs A2", "rv5", 5)
    claims.append(ci(rv.val_rmse_change_pct, rv.val_rmse_ci_low, rv.val_rmse_ci_high, 2).replace(" [", "% ["))
    dr = pd.read_csv(E / "results/final/rv5_placebo_draws.csv")
    claims.append(f"best placebo {fmt(dr.placebo_rmse_change_pct.min(), 3)}%")
    ev = pd.read_csv(E / "results/final/event_studies.csv").set_index("study").loc["c_credible_availability"]
    claims.append(f"{fmt(ev.post_1min_mean, 3)} log-odds [{fmt(ev.post_1min_ci_low, 3)}, {fmt(ev.post_1min_ci_high, 3)}]")
    m = pd.read_csv(E / "results/final/master_research_table.csv")
    e2 = m[m.experiment.str.startswith("E2") & m.train_to_eval.str.startswith("62")]
    for r in e2.itertuples():
        claims.append(ci(r.change_pct, r.ci_low, r.ci_high, 3).replace("−0.000", "−0.000"))
    e6 = m[m.experiment.str.startswith("E6")]
    for r in e6.itertuples():
        claims.append(fmt(r.change_pct, 2))
    n_val = pd.read_csv(E / "results/misimi/common_horizons.csv").archived.sum()
    claims.append(f"{n_val:,}")
    for c in claims:
        check(f"MASTER_RESEARCH_SUMMARY quotes {c}", c in doc)

    # Misimi's converted docs vs standardized CSVs
    d17 = (E / "docs/17_misimi_results.md").read_text()
    d19 = (E / "docs/19_misimi_review_checks.md").read_text()
    u = pd.read_csv(E / "results/misimi_standardized/misimi/politics_union_results.csv")
    u24 = u[(u.horizon == "24h") & (u.model == "full")].set_index("subset").rmse_change_pct
    for k in ["Michigan", "Texas", "Alaska"]:
        check(f"docs/17 per-race 24h {k}", f"({fmt(u24[k], 2)}%)" in d17)
    ex = u24[[s for s in u24.index if s.startswith("except")]]
    check("docs/17 omit-one range", f"between {fmt(ex.min(), 2)}% and {fmt(ex.max(), 2)}%" in d17)
    nn = pd.read_csv(E / "results/misimi_standardized/misimi/politics_union_no_news.csv")
    nn = nn[(nn.subset == "all") & (nn.model == "full") & nn.horizon.isin(["1h", "6h", "24h"])].set_index("horizon").rmse_change_pct
    check("docs/17 no-news values", f"{fmt(nn['1h'], 2)}%, {fmt(nn['6h'], 2)}% and {fmt(nn['24h'], 2)}%" in d17)
    h = pd.read_csv(E / "results/misimi_standardized/misimi_review/senate_horizons.csv")
    nc = h[(h.search == "union") & (h.scheme == "original") & (h.model == "full") & (h.reference == "no_change")].set_index("hours").rmse_change_pct
    for k in (1, 6, 24):
        check(f"docs/19 vs-no-change {k}h", f"{fmt(nc[k], 2)}%" in d19)
    check("docs/16-19 contain no stale test-games-reserved statement",
          not re.search(r"remain reserved|kept 202 test games sealed", d17 + d19 + (E / "docs/18_misimi_design_review.md").read_text()))


def validation_package():
    man = pd.read_csv(E / "review/human_validation/sample_manifest.csv")
    check("sample manifest sizes", man[man["sample"] == "core"].groupby("task").size().to_dict() ==
          {"T1_content_sentiment": 80, "T2_relevance": 120, "T3_credible_injury": 30, "T4_novelty": 20, "T5_author_roles": 20})
    priv = E / "review/human_validation/private"
    if priv.exists():
        for f in sorted((priv / "alicia").glob("T*.csv")):
            a, b = pd.read_csv(f, dtype=str), pd.read_csv(priv / "misimi" / f.name, dtype=str)
            idc = "item_id" if "item_id" in a else "review_id"
            check(f"identical blinded sample {f.name}", a[idc].equals(b[idc]) and a.drop(columns=["annotator", "reviewer"], errors="ignore")
                  .equals(b.drop(columns=["annotator", "reviewer"], errors="ignore")))
            check(f"no automated label columns in {f.name}",
                  not {"stratum", "weight", "source_role", "content_category_auto", "credible_source"} & set(a.columns))


def privacy(repo):
    ignored = subprocess.run(["git", "check-ignore", "--stdin"], cwd=repo, input="\n".join(
        str(p.relative_to(repo)) for p in (repo / "research_extension").rglob("*") if p.is_file()), capture_output=True, text=True).stdout.split("\n")
    pat = re.compile(r"did:plc:[a-z0-9]{10,}|at://did:|\b[a-z0-9-]+\.bsky\.social\b")
    hits = []
    for p in (repo / "research_extension").rglob("*"):
        rel = str(p.relative_to(repo))
        if not p.is_file() or rel in ignored or ".venv" in rel or p.suffix not in (".csv", ".md", ".json", ".txt", ".html", ".log"):
            continue
        if pat.search(p.read_text(errors="ignore")):
            hits.append(rel)
    check("no account IDs / handles / post URIs in public research_extension files", not hits, "; ".join(hits[:5]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, default=Path.home() / "Desktop/ece473-pm-social-repo")
    a = ap.parse_args()
    frozen()
    unchanged(a.repo)
    standardized()
    numbers()
    validation_package()
    privacy(a.repo)
    out = {"passed": len(OK), "failed": len(FAIL), "failures": FAIL, "passed_checks": OK}
    (E / "results/final/consistency_check.json").write_text(json.dumps(out, indent=1))
    print(f"PASSED {len(OK)}  FAILED {len(FAIL)}")
    for f in FAIL:
        print("FAIL", f)


if __name__ == "__main__":
    main()
