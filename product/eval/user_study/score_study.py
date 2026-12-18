"""Score the controlled comparison against the answer key. Never invents data: it only reads what was entered.

    python product/eval/user_study/score_study.py   # reads $COURTSIDE_DATA/eval/user_study/results.csv

results.csv (one row per participant x game x task; template: results_template.csv):
  participant, condition (courtside|manual), day, game_id, task (T1..T4), started_clock, finished_clock (HH:MM),
  answer (T1: "player:before>after; ..."; T2: "HH:MM UTC|source"; T3: integer; T4: before|after),
  confidence (1-5), notes
Scores:
  T1 retrieval F1 (a player counts if named with the right new status);
  T2 timeline: absolute error in minutes of the first-public time, and whether the source is right;
  T3 repeats: absolute error in distinct news items;
  T4 market timing: correct (1/0). Items whose key share_before lies in AMBIGUOUS are dropped (no score), as
  decided by both authors on Dec 18, 2026, before any session (verify_answer_key.py flags the same items).
Time = finished - started, minutes. Output: per-participant table + paired Courtside - manual differences.
With fewer than 8 participants no test is run (pilot); every individual value is listed.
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


def key_index():
    k = {}
    for f in DIR.glob("answer_key_*.json"):
        for g in json.loads(f.read_text()):
            k[g["game_id"]] = g
    return k


def score_row(r, k):
    g = k[r.game_id]
    a = "" if pd.isna(r.answer) else str(r.answer)
    if r.task == "T1":
        truth = {(NORM(x["player"].split()[-1]), x["after"]) for x in g["T1_retrieval"]}
        got = set()
        for part in a.split(";"):
            if ":" in part and ">" in part:
                name, st = part.split(":", 1)
                got.add((NORM(name.split()[-1]), st.split(">")[-1].strip().lower()))
        tp = len(truth & got)
        p = tp / len(got) if got else 0.0
        rec = tp / len(truth) if truth else 1.0
        return {"score": 2 * p * rec / (p + rec) if p + rec else 0.0, "metric": "F1"}
    if r.task == "T2":
        t, _, src = a.partition("|")
        truth = pd.Timestamp(g["T2_timeline"]["first_public_utc"])
        try:
            hh, mm = t.strip().split()[0].split(":")
            guess = truth.normalize() + pd.Timedelta(hours=int(hh), minutes=int(mm))
            err = abs((guess - truth).total_seconds()) / 60
            err = min(err, abs(err - 1440))  # day wrap
        except Exception:  # noqa: BLE001
            err = np.nan
        ok_src = NORM(g["T2_timeline"]["first_source"]) in NORM(src) if src else False
        return {"score": err, "metric": "abs error, min", "source_correct": int(ok_src)}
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


def main():
    f = DIR / "results.csv"
    if not f.exists():
        raise SystemExit(f"No results yet ({f}). Nothing is reported until sessions are run.")
    df = pd.read_csv(f, dtype=str)
    df = df[df.participant.str.upper() != "EXAMPLE"]  # template rows are format examples, never data
    k = key_index()
    sc = pd.DataFrame([{**r._asdict(), **score_row(r, k), "minutes": minutes(r.started_clock, r.finished_clock)}
                       for r in df.itertuples(index=False)])
    per = sc.groupby(["participant", "condition", "task"]).agg(score=("score", "mean"), minutes=("minutes", "sum")).reset_index()
    wide = per.pivot_table(index=["participant", "task"], columns="condition", values=["score", "minutes"])
    out = {"n_participants": int(sc.participant.nunique()), "per_participant": per.to_dict("records"), "paired": []}
    for task in sorted(sc.task.unique()):
        w = wide.xs(task, level="task") if task in wide.index.get_level_values("task") else None
        if w is None or ("score", "courtside") not in w or ("score", "manual") not in w:
            continue
        d_score = (w[("score", "courtside")] - w[("score", "manual")]).dropna()
        d_min = (w[("minutes", "courtside")] - w[("minutes", "manual")]).dropna()
        out["paired"].append({"task": task, "n": int(len(d_score)), "median_diff_score": float(d_score.median()) if len(d_score) else None,
                              "median_diff_minutes": float(d_min.median()) if len(d_min) else None,
                              "individual_diff_score": d_score.round(3).tolist(), "individual_diff_minutes": d_min.round(1).tolist(),
                              "test": "none (pilot, n < 8)" if len(d_score) < 8 else "Wilcoxon signed-rank (to be run)"})
    (DIR / "scores.json").write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(out["paired"], indent=1, default=float))


if __name__ == "__main__":
    main()
