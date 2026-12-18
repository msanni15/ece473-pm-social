"""The answer-key verifier reads status words from raw PDF text, independent of our parser."""
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval" / "user_study"))
v = importlib.import_module("verify_answer_key")

TEXT = """01/08/2025 07:30 (ET) LAL@MIA LA Lakers James, LeBron Out Injury/Illness - Left Foot; Soreness
Davis, Anthony Questionable Injury/Illness - Left Plantar Fasciitis
Hachimura, Rui Available
Brown Jr., Bruce Doubtful Rest"""


def test_status_on_line():
    assert v.status_on_line(TEXT, "James", "LeBron") == "out"
    assert v.status_on_line(TEXT, "Davis", "Anthony") == "questionable"
    assert v.status_on_line(TEXT, "Brown", "Bruce") == "doubtful"
    assert v.status_on_line(TEXT, "Reaves", "Austin") is None          # not listed


def test_expected_maps_not_listed_to_absent():
    assert v.expected("not_listed") is None and v.expected("out") == "out"


def test_stem_time_orders_half_hour_names():
    assert v.stem_time("2025-12-02_05_30PM") > v.stem_time("2025-12-02_05PM") > v.stem_time("2025-12-02_11AM")
