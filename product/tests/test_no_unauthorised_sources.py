"""Guards the archive exclusion (Amendment 01 §C, kept by Amendment 02 §B.3): no Reddit archive dump
(Arctic Shift, Pushshift, Academic Torrents) may be present in code or reachable by any pipeline.

Amendment 02 (Dec 18, 2026) adds Reddit as a monitored platform through Misimi's own collector, so a Reddit
source is allowed; archive hosts are not.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = re.compile(r"arctic[-_ ]?shift|photon-reddit|academictorrents|pushshift", re.I)
SCANNED = ("product", ".github")
SKIP_DOCS = {".md"}  # documents may name the archive to say it is not used


def _code_files():
    for top in SCANNED:
        for p in (ROOT / top).rglob("*"):
            if p.is_file() and p.suffix in {".py", ".yml", ".yaml", ".sh", ".mjs", ".js", ".toml", ".cfg"} \
                    and "data_private" not in p.parts and "__pycache__" not in p.parts and p.name != Path(__file__).name:
                yield p


def test_archive_collector_removed():
    assert not (ROOT / "product/collectors/social/reddit_archive.py").exists()


def test_no_code_or_workflow_calls_an_archive_host():
    hits = [str(p.relative_to(ROOT)) for p in _code_files() if ARCHIVE.search(p.read_text(errors="ignore"))]
    assert hits == [], hits


def test_reddit_collection_method_is_logged_before_use():
    """Amendment 02 §B.1: if any Reddit collector exists, COLLECTION_LOG must record its method and access basis."""
    collectors = [p for p in (ROOT / "product/collectors/social").glob("reddit*.py") if p.name != "reddit.py"]
    if not collectors:
        return
    log = (ROOT / "product/social/COLLECTION_LOG.md").read_text().lower()
    assert "access basis" in log and "method" in log, "record the Reddit method and access basis in COLLECTION_LOG.md"
