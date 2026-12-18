"""Regression: a reason wrapping across a page break was attached to the next page's first player
(found Dec 17, 2026: e.g. 'Repair / Surgery Injury/Illness - Illness' for Jalen Green, 2026-12-02 4 PM)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "collectors" / "official"))
from injury_pdf import COLS, PARSER_VERSION, split_page_spill  # noqa: E402


def cell(top, **kw):
    return {"top": top, **{k: "" for k in COLS}, **kw}


def test_overflow_above_first_row_is_split_off():
    cells = [cell(80.6, reason="Repair / Surgery"),
             cell(103.6, team="Phoenix Suns", player="Green, Jalen", status="Questionable", reason="Injury/Illness - Illness"),
             cell(125.7, player="Williams, Mark", status="Out", reason="Injury/Illness - Left Shoulder Surgery")]
    spill, rest = split_page_spill(cells, [i for i, c in enumerate(cells) if c['status']])
    assert spill == ["Repair / Surgery"]
    assert [c["player"] for c in rest] == ["Green, Jalen", "Williams, Mark"]
    assert rest[0]["reason"] == "Injury/Illness - Illness"


def test_team_or_matchup_lines_above_first_row_are_not_spill():
    cells = [cell(80, matchup="PHX@SAC", team="Phoenix Suns"),
             cell(100, player="Green, Jalen", status="Out", reason="Injury/Illness - Illness")]
    spill, rest = split_page_spill(cells, [i for i, c in enumerate(cells) if c['status']])
    assert spill == [] and len(rest) == 2


def test_parser_version_bumped_so_old_cache_is_not_reused():
    assert PARSER_VERSION >= 3


def test_centred_multiline_cell_is_not_overflow():
    # regression in parser v2: 2024-11-30 1 PM, page 2 first row. The cell is centred on the player line,
    # so its first reason line sits above it. v2 moved that line to the previous page's last player.
    cells = [cell(82.6, reason="Injury/Illness - Left Foot; Tendon"),
             cell(89.6, player="Williams, Mark", status="Out"),
             cell(96.6, reason="Strain"),
             cell(311.0, player="Swider, Cole", status="Out", reason="G League - Two-Way")]
    spill, rest = split_page_spill(cells, [1, 3])
    assert spill == [] and len(rest) == 4


def test_overflow_plus_centred_cell():
    cells = [cell(60, reason="Surgery"),                        # overflow from previous page
             cell(82.6, reason="Injury/Illness - Left Foot; Tendon"),
             cell(89.6, player="Williams, Mark", status="Out"),
             cell(96.6, reason="Strain"),
             cell(311.0, player="Swider, Cole", status="Out", reason="G League - Two-Way")]
    spill, rest = split_page_spill(cells, [2, 4])
    assert spill == ["Surgery"] and len(rest) == 4
