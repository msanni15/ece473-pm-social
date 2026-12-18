"""Regression tests for reference-data bugs found Dec 17, 2026 (see DEVLOG)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "collectors" / "reference"))
from espn_reference import SKIP_STATUS, phase_of, scoreboard_stale  # noqa: E402


def ev(season_type=2, notes=(), status="STATUS_FINAL", state="post"):
    return {"season": {"type": season_type}, "competitions": [{"notes": [{"headline": n} for n in notes]}],
            "status": {"type": {"name": status, "state": state}}}


def test_2023_24_in_season_tournament_final_is_not_regular():
    # bug: only "Cup" was recognised, so the 2023-24 final counted as an 83rd regular-season game
    assert phase_of(ev(notes=["NBA In-Season Tournament Championship"])) == "cup_final"
    assert phase_of(ev(notes=["Emirates NBA Cup Final"])) == "cup_final"
    assert phase_of(ev(notes=["NBA In-Season Tournament - Group Play"])) == "regular"
    assert phase_of(ev(season_type=1)) is None   # preseason
    assert phase_of(ev(season_type=5)) == "playin"


def test_postponed_and_cancelled_games_are_skipped_statuses():
    # bug: postponed games were kept on their original date as well as the make-up date
    assert {"STATUS_POSTPONED", "STATUS_CANCELED"} <= SKIP_STATUS


def test_scoreboard_cached_before_games_finished_is_stale():
    # bug: a day cached while its games were scheduled was never refetched
    assert scoreboard_stale({"events": [ev(), ev(status="STATUS_SCHEDULED", state="pre")]})
    assert scoreboard_stale({"events": [ev(status="STATUS_IN_PROGRESS", state="in")]})
    assert not scoreboard_stale({"events": [ev(), ev(status="STATUS_POSTPONED", state="post")]})
    assert not scoreboard_stale({"events": [ev(status="STATUS_POSTPONED", state="pre")]})
    assert not scoreboard_stale({"events": []})


def test_schedule_looks_ahead_for_tomorrows_games():
    # bug: the schedule stopped at today, so tomorrow's games (already on next-day reports) were missing
    import pandas as pd
    from espn_reference import LOOKAHEAD
    assert LOOKAHEAD >= pd.Timedelta(days=1, hours=12)   # covers the 36 h board horizon
