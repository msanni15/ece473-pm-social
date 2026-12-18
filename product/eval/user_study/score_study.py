"""Score the controlled comparison against the answer key. Never invents data: it only reads what was entered.

    python product/eval/user_study/score_study.py   # reads $COURTSIDE_DATA/eval/user_study/results.csv

results.csv (one row per participant x game x task; template: results_template.csv):
  participant, condition (courtside|manual), day, game_id, task (T1..T4), started_clock, finished_clock (HH:MM),
  answer (T1: "player:before>after; ..."; T2: "HH:MM UTC|source|HH:MM UTC", the last field being the official
  report time, optional; T3: integer; T4: before|after), confidence (1-5), notes

PRIMARY scores (the rules written before any session; unchanged):
  T1 retrieval F1 (a player counts if named with the right new status);
  T2 timeline: absolute error in minutes of the first-public time, and whether the source is right;
  T3 repeats: absolute error in distinct news items;
  T4 market timing: correct (1/0). Items whose key share_before lies in AMBIGUOUS are dropped (no score), as
  decided by both authors on Dec 18, 2026, before any session (verify_answer_key.py flags the same items).
  Time = finished - started, minutes (summed over a participant's tasks in a condition).
  Analysis (STUDY_GUIDE §7): paired Courtside - manual differences per participant; with n >= 8, a Wilcoxon
  signed-rank test for each measure, Holm-adjusted across the four tasks plus time. With n < 8: pilot, no test.
  T2 source accuracy (a measure listed in STUDY_GUIDE §5) is reported with T2.

SECONDARY scores (added Dec 18, 2026 after the primary rules were written; reported separately, never in the
primary Holm family, and labelled secondary in any write-up):
  T1_full: F1 where a player counts only if both the old and the new status are right;
  T2_official: absolute error in minutes of the official-report time (third answer field; blank if not entered).
  With n >= 8 they get their own Wilcoxon tests, Holm-adjusted within the secondary family.

Lower is better for T2, T2_official, T3 and time; higher is better for T1, T1_full, T2 source and T4.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DIR = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private")) / "eval" / "user_study"
AMBIGUOUS = (0.4, 0.6)  # same band as verify_answer_key.py
NORM = lambda s: "".join(ch for ch in str(s).lower() if ch.isalnum())  # noqa: E731
MIN_FOR_TEST = 8
PRIMARY = [("T1", "score", "T1 retrieval F1", "higher"), ("T2", "score", "T2 first-public error (min)", "lower"),
           ("T2", "source_correct", "T2 source correct", "higher"), ("T3", "score", "T3 distinct-items error", "lower"),
           ("T4", "score", "T4 market timing correct", "higher"), ("ALL", "minutes", "time (min, all tasks)", "lower")]
PRIMARY_HOLM = {"T1 retrieval F1", "T2 first-public error (min)", "T3 distinct-items error", "T4 market timing correct",
                "time (min, all tasks)"}  # STUDY_GUIDE §7: the four tasks plus time
SECONDARY = [("T1", "t1_full", "T1 F1 with old and new status (secondary)", "higher"),
             ("T2", "t2_official_err", "T2 official-report time error, min (secondary)", "lower")]


def key_index():
    k = {}
    for f in DIR.glob("answer_key_*.json"):
        for g in json.loads(f.read_text()):
            k[g["game_id"]] = g
    return k


def _f1(truth: set, got: set) -> float:
    tp = len(truth & got)
    p = tp / len(got) if got else 0.0
    rec = tp / len(truth) if truth else 1.0
    return 2 * p * rec / (p + rec) if p + rec else 0.0


def _clock_error(text: str, truth_utc: str) -> float:
    """Minutes between an 'HH:MM [UTC]' answer and the true UTC time, allowing for the day wrap."""
    truth = pd.Timestamp(truth_utc)
    try:
        hh, mm = text.strip().split()[0].split(":")
        guess = truth.normalize() + pd.Timedelta(hours=int(hh), minutes=int(mm))
        err = abs((guess - truth).total_seconds()) / 60
        return min(err, abs(err - 1440))  # day wrap
    except Exception:  # noqa: BLE001
        return np.nan


def score_row(r, k):
    g = k[r.game_id]
    a = "" if pd.isna(r.answer) else str(r.answer)
    if r.task == "T1":
        truth = {(NORM(x["player"].split()[-1]), x["after"]) for x in g["T1_retrieval"]}
        truth_full = {(NORM(x["player"].split()[-1]), str(x["before"]).lower(), x["after"]) for x in g["T1_retrieval"]}
        got, got_full = set(), set()
        for part in a.split(";"):
            if ":" in part and ">" in part:
                name, st = part.split(":", 1)
                got.add((NORM(name.split()[-1]), st.split(">")[-1].strip().lower()))  # primary rule, unchanged
                before, _, after = st.partition(">")
                got_full.add((NORM(name.split()[-1]), before.strip().lower(), after.strip().lower()))
        return {"score": _f1(truth, got), "metric": "F1", "t1_full": _f1(truth_full, got_full)}
    if r.task == "T2":
        parts = a.split("|")
        t, src = parts[0], parts[1] if len(parts) > 1 else ""
        off = parts[2] if len(parts) > 2 else ""
        tl = g["T2_timeline"]
        ok_src = NORM(tl["first_source"]) in NORM(src) if src else False
        off_err = _clock_error(off, tl["official_report_utc"]) if off.strip() and tl.get("official_report_utc") else np.nan
        return {"score": _clock_error(t, tl["first_public_utc"]), "metric": "abs error, min",
                "source_correct": int(ok_src), "t2_official_err": off_err}
    if r.task == "T3":
        if not g["T3_repeats"]:
            return {"score": np.nan, "metric": "n/a"}
        try:
            return {"score": abs(int(a) - g["T3_repeats"]["distinct_news_items"]), "metric": "abs error, items"}
        except ValueError:
            return {"score": np.nan, "metric": "abs error, items"}
    if r.task == "T4":
        sh = g["T4_market_timing"].get("share_before")
        if sh is not None and AMBIGUOUS[0] <= sh <= AMBIGUOUS[1]:
            return {"score": np.nan, "metric": "dropped: ambiguous key"}
        ans = g["T4_market_timing"]["answer"]
        return {"score": float(ans is not None and a.strip().lower() in ans), "metric": "correct"}
    return {"score": np.nan, "metric": "?"}


def minutes(a, b):
    try:
        return (pd.Timestamp(f"2000-01-01 {b}") - pd.Timestamp(f"2000-01-01 {a}")).total_seconds() / 60
    except Exception:  # noqa: BLE001
        return np.nan


def holm(ps: dict[str, float]) -> dict[str, float]:
    out, run, m = {}, 0.0, len(ps)
    for i, (k, p) in enumerate(sorted(ps.items(), key=lambda kv: kv[1])):
        run = max(run, min(1.0, (m - i) * p))
        out[k] = run
    return out


def wilcoxon_p(d: pd.Series) -> float | None:
    """Two-sided Wilcoxon signed-rank p for paired differences; zero differences are dropped (Wilcoxon's rule)."""
    from scipy.stats import wilcoxon
    nz = d[d != 0]
    if len(nz) == 0:
        return 1.0
    return float(wilcoxon(nz, zero_method="wilcox", alternative="two-sided").pvalue)


def per_participant(sc: pd.DataFrame, task: str, col: str) -> pd.DataFrame:
    """One value per participant and condition: mean over that participant's games (sum for time)."""
    if task == "ALL":
        return sc.groupby(["participant", "condition"])["minutes"].sum(min_count=1).unstack("condition")
    s = sc[sc.task == task]
    if col not in s or s[col].isna().all():
        return pd.DataFrame()
    return s.groupby(["participant", "condition"])[col].mean().unstack("condition")


def measure(sc: pd.DataFrame, task: str, col: str, name: str, better: str) -> dict:
    w = per_participant(sc, task, col)
    row = {"measure": name, "better": better, "n": 0, "test": "no paired data"}
    if w.empty or "courtside" not in w or "manual" not in w:
        return row
    w = w[["courtside", "manual"]].dropna()
    d = w["courtside"] - w["manual"]
    row.update({"n": int(len(d)),
                "median_courtside": float(w["courtside"].median()), "median_manual": float(w["manual"].median()),
                "median_diff": float(d.median()),
                "individual": [{"participant": p, "courtside": round(float(c), 3), "manual": round(float(m), 3),
                                "diff": round(float(c - m), 3)} for p, c, m in zip(w.index, w["courtside"], w["manual"])]})
    if len(d) < MIN_FOR_TEST:
        row["test"] = f"none (pilot, n < {MIN_FOR_TEST})"
    else:
        row["test"], row["p_wilcoxon"] = "Wilcoxon signed-rank, two-sided", wilcoxon_p(d)
    return row


def analyse(sc: pd.DataFrame) -> dict:
    primary = [measure(sc, *m) for m in PRIMARY]
    secondary = [measure(sc, *m) for m in SECONDARY]
    for rows, family in ((primary, PRIMARY_HOLM), (secondary, {m[2] for m in SECONDARY})):
        ps = {r["measure"]: r["p_wilcoxon"] for r in rows if "p_wilcoxon" in r and r["measure"] in family}
        for name, p in holm(ps).items():
            next(r for r in rows if r["measure"] == name)["p_holm"] = p
    for r in primary:
        if r["measure"] == "T2 source correct" and "p_wilcoxon" in r:
            r["note"] = "reported with T2; outside the Holm family of four tasks plus time (STUDY_GUIDE §7)"
    return {"n_participants": int(sc.participant.nunique()), "primary": primary,
            "secondary": {"label": "secondary: added Dec 18, 2026 after the primary scoring rules; reported separately",
                          "measures": secondary}}


def main():
    f = DIR / "results.csv"
    if not f.exists():
        raise SystemExit(f"No results yet ({f}). Nothing is reported until sessions are run.")
    df = pd.read_csv(f, dtype=str)
    df = df[df.participant.str.upper() != "EXAMPLE"]  # template rows are format examples, never data
    if df.empty:
        raise SystemExit("results.csv has no participant rows yet. Nothing is reported.")
    k = key_index()
    sc = pd.DataFrame([{**r._asdict(), **score_row(r, k), "minutes": minutes(r.started_clock, r.finished_clock)}
                       for r in df.itertuples(index=False)])
    out = analyse(sc)
    out["per_row"] = sc.drop(columns=["answer", "notes"], errors="ignore").to_dict("records")
    (DIR / "scores.json").write_text(json.dumps(out, indent=1, default=float))
    for block, rows in (("PRIMARY", out["primary"]), ("SECONDARY (separate; label as secondary)", out["secondary"]["measures"])):
        print(f"\n## {block}  (n participants = {out['n_participants']})")
        for r in rows:
            if not r["n"]:
                print(f"- {r['measure']}: {r['test']}")
                continue
            p = f", Wilcoxon p = {r['p_wilcoxon']:.3f}, Holm p = {r.get('p_holm', float('nan')):.3f}" if "p_wilcoxon" in r else ""
            print(f"- {r['measure']} ({r['better']} is better): median Courtside {r['median_courtside']:.2f} vs manual "
                  f"{r['median_manual']:.2f}; median paired diff {r['median_diff']:+.2f}, n = {r['n']}{p}; {r['test']}")
            print("    " + "; ".join(f"{i['participant']} {i['diff']:+.2f}" for i in r["individual"]))
    print(f"\nWritten: {DIR / 'scores.json'}")


if __name__ == "__main__":
    main()
