"""Guards the Reddit source rule (spec §4a): Reddit history comes from the Arctic Shift *search API*
(collectors/social/reddit_archive.py is allowed); bulk dumps (Pushshift, Academic Torrents) may not appear in
code or be reachable by any pipeline.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BULK_DUMP = re.compile(r"pushshift|academictorrents|academic[-_ ]torrents", re.I)
SCANNED = ("product", ".github")


def _code_files():
    for top in SCANNED:
        for p in (ROOT / top).rglob("*"):
            if p.is_file() and p.suffix in {".py", ".yml", ".yaml", ".sh", ".mjs", ".js", ".toml", ".cfg"} \
                    and "data_private" not in p.parts and "__pycache__" not in p.parts and p.name != Path(__file__).name:
                yield p


def test_no_code_or_workflow_uses_a_bulk_dump():
    hits = [str(p.relative_to(ROOT)) for p in _code_files() if BULK_DUMP.search(p.read_text(errors="ignore"))]
    assert hits == [], hits


def test_arctic_shift_search_api_is_allowed():
    sample = "https://arctic-shift.photon-reddit.com/api/posts/search?subreddit=nba"
    assert not BULK_DUMP.search(sample)
    assert not BULK_DUMP.search("product/collectors/social/reddit_archive.py")
