"""The shared-folder importer: checksums, mapping to tables, and refusal of bad files."""
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

P = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P / "tools"))
from import_shared import destination, read_sums  # noqa: E402


def test_paths_map_to_contract_tables(tmp_path, monkeypatch):
    t, d = destination("market/kalshi/market_prices/2025-26/2025-11.csv.gz")
    assert t == "market_prices" and d.parts[-4:] == ("market_prices", "kalshi", "2025-26", "2025-11.csv.gz")
    t, d = destination("social/social_posts/bluesky/2025-26/2025-10.csv.gz")
    assert t == "social_posts" and d.parts[-4:] == ("social_posts", "bluesky", "2025-26", "2025-10.csv.gz")
    t, d = destination("social/collection_windows/bluesky/2025-26/2025-10.csv.gz")
    assert t == "collection_windows" and d.parts[-3] == "bluesky"
    assert destination("notes/readme.csv") == (None, None)


def test_sums_file_with_markdown_escapes(tmp_path):
    (tmp_path / "SHA256SUMS.txt").write_text("ab12 market/kalshi/collection\\_windows/2024-25/2024-10.csv.gz\n")
    assert read_sums(tmp_path) == {"market/kalshi/collection_windows/2024-25/2024-10.csv.gz": "ab12"}


def test_end_to_end_flags_mismatch_and_missing(tmp_path):
    src = tmp_path / "courtside"
    good = src / "market" / "kalshi" / "market_prices" / "2025-26" / "2025-11.csv"
    bad = src / "social" / "social_posts" / "bluesky" / "2025-26" / "2025-10.csv"
    for f in (good, bad):
        f.parent.mkdir(parents=True)
    shutil.copy(P / "fixtures" / "market_prices.csv", good)
    shutil.copy(P / "fixtures" / "social_posts.csv", bad)
    h = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()  # noqa: E731
    (src / "SHA256SUMS.txt").write_text(
        f"{h(good)}  market/kalshi/market_prices/2025-26/2025-11.csv\n"
        f"{'0' * 64}  social/social_posts/bluesky/2025-26/2025-10.csv\n"
        f"{'1' * 64}  social/social_posts/bluesky/2025-26/2026-04.csv\n")
    env = {"COURTSIDE_DATA": str(tmp_path / "data"), "PATH": "/usr/bin:/bin"}
    r = subprocess.run([sys.executable, str(P / "tools" / "import_shared.py"), str(src), "--copy"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 1, r.stdout + r.stderr
    assert "1 checksum mismatch" in r.stdout and "listed in SHA256SUMS but not present: 1" in r.stdout
    assert (tmp_path / "data" / "market_prices" / "kalshi" / "2025-26" / "2025-11.csv").exists()
    assert not (tmp_path / "data" / "social_posts").exists()   # the mismatched file was not copied


def test_subminute_client_clock_skew_is_not_flagged(tmp_path):
    import pandas as pd
    from import_shared import SKEW_TOLERANCE
    assert SKEW_TOLERANCE == pd.Timedelta(seconds=60)
