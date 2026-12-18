"""Partial rebuilds must not lose other seasons' rows (the daily job rebuilds one season)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "collectors" / "reference"))
from espn_reference import replace_seasons, spells  # noqa: E402


def test_replace_seasons_keeps_other_seasons(tmp_path):
    f = tmp_path / "app.csv"
    pd.DataFrame({"player_id": ["a", "a"], "season": ["2023-24", "2024-25"], "date": ["2023-11-01", "2024-11-01"]}).to_csv(f, index=False)
    fresh = pd.DataFrame({"player_id": ["a"], "season": ["2024-25"], "date": ["2024-11-02"]})
    out = replace_seasons(f, fresh, ["2024-25"])
    assert sorted(out.date) == ["2023-11-01", "2024-11-02"]


def test_spells_span_seasons_from_appearances():
    app = pd.DataFrame({"player_id": ["p"] * 4, "name": ["P"] * 4, "team": ["lal", "lal", "lal", "phi"],
                        "date": ["2023-11-01", "2024-11-01", "2025-11-01", "2026-11-01"],
                        "season": ["2023-24", "2024-25", "2025-26", "2026-27"]})
    games = pd.DataFrame({"season": ["2026-27"], "game_date_local": ["2026-11-01"]})
    sp = spells(app, pd.DataFrame(), games, pd.Timestamp("2026-11-02")).set_index("team")
    assert sp.loc["lal", "valid_from"] == "2023-11-01" and sp.loc["lal", "valid_to"] == "2025-11-01"
    assert pd.isna(sp.loc["phi", "valid_to"])
