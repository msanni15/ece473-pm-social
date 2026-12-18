import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ledger"))
from categories import category_of  # noqa: E402


def test_categories_from_real_reason_strings():
    assert category_of("Injury/Illness - Left Ankle; Sprain") == "availability.injury_illness"
    assert category_of("Injury/Illness-LeftAnkle;Sprain") == "availability.injury_illness"   # spaces lost
    assert category_of("G League - Two-Way") == "roster.assignment"
    assert category_of("G League - On Assignment") == "roster.assignment"
    assert category_of("Rest") == "availability.rest"
    assert category_of("Personal Reasons") == "availability.personal"
    assert category_of("Not With Team") == "availability.personal"
    assert category_of("Health and Safety Protocols") == "availability.protocol"
    assert category_of("Concussion Protocol") == "availability.protocol"
    assert category_of("Return to Competition Reconditioning") == "availability.reconditioning"
    assert category_of("Trade Pending") == "roster.trade_pending"
    assert category_of("League Suspension") == "discipline.suspension"
    assert category_of("Coach's Decision") == "team.coach_decision"
    assert category_of("NOT YET SUBMITTED") == "report.not_submitted"
    assert category_of("-") == "unknown" and category_of(None) == "unknown"


def test_injury_words_do_not_override_assignment():
    assert category_of("G League - Two-Way; Injury/Illness - Knee") == "roster.assignment"
