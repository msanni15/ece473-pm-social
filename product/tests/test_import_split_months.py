"""A month imported split by rows (2024-11a/b) must replace the whole-month file, and vice versa."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from import_shared import superseded  # noqa: E402


def test_split_replaces_whole(tmp_path):
    for n in ("2024-11.csv.gz", "2024-11a.csv.gz", "2024-12.csv.gz"):
        (tmp_path / n).write_text("x")
    gone = superseded(tmp_path / "2024-11a.csv.gz", {str(tmp_path / "2024-11a.csv.gz")})
    assert [g.name for g in gone] == ["2024-11.csv.gz"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["2024-11a.csv.gz", "2024-12.csv.gz"]


def test_whole_replaces_parts_but_not_incoming(tmp_path):
    for n in ("2024-12.csv.gz", "2024-12a.csv.gz", "2024-12b.csv.gz"):
        (tmp_path / n).write_text("x")
    gone = superseded(tmp_path / "2024-12.csv.gz", {str(tmp_path / "2024-12.csv.gz"), str(tmp_path / "2024-12b.csv.gz")})
    assert [g.name for g in gone] == ["2024-12a.csv.gz"]
