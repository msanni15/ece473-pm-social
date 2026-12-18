"""score_study: primary rules unchanged, secondary metrics separate, Wilcoxon + Holm only with n >= 8 (synthetic data)."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SRC = Path(__file__).resolve().parents[1] / "eval" / "user_study" / "score_study.py"

KEY = [{"game_id": "g1", "tipoff_utc": "2025-01-10T00:30:00Z",
        "T1_retrieval": [{"player": "John Doe", "before": "questionable", "after": "out"},
                         {"player": "Rick Roe", "before": "probable", "after": "available"}],
        "T2_timeline": {"player": "John Doe", "first_public_utc": "2025-01-09T22:00:00Z", "first_source": "bluesky",
                        "official_report_utc": "2025-01-09T22:30:00Z"},
        "T3_repeats": {"player": "John Doe", "distinct_news_items": 2},
        "T4_market_timing": {"answer": "mostly before the report", "share_before": 0.8}}]


@pytest.fixture
def mod(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("score_study", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, "DIR", tmp_path)
    (tmp_path / "answer_key_2025-01-09.json").write_text(json.dumps(KEY))
    return m


def rows(p, cond, t1, t2, t3, t4, start="19:00", mins=(4, 2, 1, 1)):
    out, clock = [], pd.Timestamp(f"2000-01-01 {start}")
    for task, ans, m in zip(("T1", "T2", "T3", "T4"), (t1, t2, t3, t4), mins):
        end = clock + pd.Timedelta(minutes=m)
        out.append({"participant": p, "condition": cond, "day": "2025-01-09", "game_id": "g1", "task": task,
                    "started_clock": clock.strftime("%H:%M"), "finished_clock": end.strftime("%H:%M"),
                    "answer": ans, "confidence": 3, "notes": ""})
        clock = end
    return out


def score(mod, data):
    df = pd.DataFrame(data).astype(str)
    sc = pd.DataFrame([{**r._asdict(), **mod.score_row(r, mod.key_index()),
                        "minutes": mod.minutes(r.started_clock, r.finished_clock)} for r in df.itertuples(index=False)])
    return sc, mod.analyse(sc)


def test_primary_rules_unchanged_and_secondary_separate(mod):
    k = mod.key_index()
    r = pd.Series({"game_id": "g1", "task": "T1", "answer": "Doe:probable>out; Roe:probable>available"})
    s = mod.score_row(r, k)
    assert s["score"] == 1.0            # primary: player + new status only (old status wrong for Doe still counts)
    assert s["t1_full"] == pytest.approx(0.5)  # secondary: old status must also match
    r2 = pd.Series({"game_id": "g1", "task": "T2", "answer": "22:10 UTC|Bluesky|22:30 UTC"})
    s2 = mod.score_row(r2, k)
    assert s2["score"] == 10 and s2["source_correct"] == 1 and s2["t2_official_err"] == 0
    old_format = mod.score_row(pd.Series({"game_id": "g1", "task": "T2", "answer": "22:10 UTC|bluesky"}), k)
    assert old_format["score"] == 10 and np.isnan(old_format["t2_official_err"])  # two-field answers still score


def test_pilot_has_no_test_but_lists_every_value(mod):
    data = []
    for i in range(3):
        data += rows(f"P{i+1}", "courtside", "Doe:questionable>out; Roe:probable>available", "22:00 UTC|bluesky|22:30 UTC", "2", "before")
        data += rows(f"P{i+1}", "manual", "Doe:questionable>out", "22:20 UTC|official report", "4", "after", mins=(8, 4, 2, 1))
    _, out = score(mod, data)
    for m in out["primary"]:
        assert m["n"] == 3 and m["test"].startswith("none (pilot") and "p_wilcoxon" not in m
        assert len(m["individual"]) == 3
    src = next(m for m in out["primary"] if m["measure"] == "T2 source correct")
    assert src["median_courtside"] == 1 and src["median_manual"] == 0
    t2o = next(m for m in out["secondary"]["measures"] if m["measure"].startswith("T2 official"))
    assert t2o["n"] == 0  # manual answers had no official time: no paired secondary value, nothing invented


def test_wilcoxon_and_holm_from_eight(mod):
    data, rng = [], np.random.default_rng(473)
    for i in range(10):
        data += rows(f"P{i+1}", "courtside", "Doe:questionable>out; Roe:probable>available", "22:00 UTC|bluesky|22:30 UTC",
                     "2", "before", mins=(3, 2, 1, 1))
        data += rows(f"P{i+1}", "manual", "Doe:questionable>out" if i % 3 else "Doe:questionable>out; Roe:probable>available",
                     f"22:{10 + i:02d} UTC|official report|22:{30 + i:02d} UTC", str(3 + i % 2), "after",
                     mins=(int(rng.integers(5, 9)), 3, 2, 1))
    _, out = score(mod, data)
    prim = {m["measure"]: m for m in out["primary"]}
    assert all(m["test"].startswith("Wilcoxon") for m in prim.values())
    family = [m for m in prim.values() if m["measure"] in mod.PRIMARY_HOLM]
    assert len(family) == 5 and all("p_holm" in m for m in family)
    assert all(m["p_holm"] >= m["p_wilcoxon"] for m in family)
    assert "p_holm" not in prim["T2 source correct"]  # reported with T2, outside the family of four tasks plus time
    sec = out["secondary"]["measures"]
    assert all("p_holm" in m for m in sec)  # own family
    assert prim["time (min, all tasks)"]["median_diff"] < 0
