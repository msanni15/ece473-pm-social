"""v1 API: freeze lock, privacy and missing-data conventions."""
import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

P = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P / "app"))
import export_v1  # noqa: E402

V1 = P / "app" / "site" / "data" / "v1"


def ev(season, initial="False", before="questionable", after="out"):
    return SimpleNamespace(event_id="e1", game_id="nba-a-b-2026-11-01", season=season, team="bos",
                           is_initial_listing=initial, status_before=before, status_after=after)


def test_confirmatory_reaction_locked_before_freeze(monkeypatch):
    monkeypatch.setattr(export_v1.v0, "FROZEN", False)
    r = export_v1.reaction(ev("2026-27"), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), None)
    assert r == {"missing": {"code": "locked_until_freeze"}}


def test_missing_reasons_not_zero(monkeypatch):
    monkeypatch.setattr(export_v1.v0, "FROZEN", False)
    assert export_v1.reaction(ev("2024-25", initial="True"), pd.DataFrame(), None, None, None)["missing"]["code"] == "not_applicable"
    mv = pd.DataFrame(index=pd.Index([], name="event_id"))
    assert export_v1.reaction(ev("2024-25"), mv, None, None, None)["missing"]["code"] == "no_market"


def test_wilson_matches_reference():
    from scipy.stats import binomtest
    for k, n in ((10, 40), (0, 12), (12, 12)):
        ref = binomtest(k, n).proportion_ci(method="wilson")
        lo, hi = export_v1.wilson(k, n)
        assert lo == pytest.approx(ref.low, abs=1e-6) and hi == pytest.approx(ref.high, abs=1e-6)


def test_clean_removes_nan():
    assert export_v1.clean({"a": float("nan"), "b": [1.0, math.nan]}) == {"a": None, "b": [1.0, None]}


@pytest.mark.skipif(not (V1 / "meta.json").exists(), reason="run product/app/export_v1.py first")
def test_exported_files_respect_locks():
    meta = json.loads((V1 / "meta.json").read_text())
    if meta["frozen"]:
        pytest.skip("spec frozen: confirmatory outcomes are allowed")
    for f in V1.glob("seasons/*/events/2*.json"):
        for r in json.loads(f.read_text()):
            if r["season"] in meta["confirmatory_seasons"]:
                assert r["reaction"] == {"missing": {"code": "locked_until_freeze"}}, r["event_id"]
    for f in V1.glob("games/*/prices.json"):
        d = json.loads(f.read_text())
        season = json.loads((V1 / "games" / f"{d['game_id']}.json").read_text())["game"]["season"]
        if season in meta["confirmatory_seasons"]:
            assert "series" not in d
    blob = "".join(p.read_text() for p in list(V1.glob("seasons/*/events/*.json"))[:20])
    assert "proxy_wallet" not in blob and "author_id" not in blob
