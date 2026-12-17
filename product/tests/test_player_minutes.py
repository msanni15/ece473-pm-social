"""The rotation flag uses only games before the event's tipoff (no look-ahead)."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ledger"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from player_minutes import rotation_flag  # noqa: E402


def _minutes(mins_by_game):
    rows = []
    for i, m in enumerate(mins_by_game):
        tip = f"2025-01-{i + 1:02d}T00:00:00Z"
        rows.append({"player_id": "espn:other", "team": "det", "game_id": f"g{i}", "tipoff_utc": tip, "minutes": 30})
        if m is not None:
            rows.append({"player_id": "espn:1", "team": "det", "game_id": f"g{i}", "tipoff_utc": tip, "minutes": m})
    return pd.DataFrame(rows)


def test_needs_ten_prior_games():
    assert rotation_flag(_minutes([30] * 9), "espn:1", "det", "2025-01-20T00:00:00Z") is None


def test_missed_games_count_as_zero_and_future_ignored():
    m = _minutes([25] * 8 + [None, None] + [48] * 5)   # games 0-9 before the event, 10-14 after
    event_tip = "2025-01-10T12:00:00Z"                  # after game 9 (Jan 10 00:00), before game 10
    assert rotation_flag(m, "espn:1", "det", event_tip) is True   # 200/10 = 20.0
    m2 = _minutes([24] * 8 + [None, None] + [48] * 5)
    assert rotation_flag(m2, "espn:1", "det", event_tip) is False  # 192/10 < 20; later 48s not used
