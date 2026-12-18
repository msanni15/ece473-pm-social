"""Guards Amendment 01 §C: no Reddit archive collector may be present or reachable by any pipeline.

Alicia decided on Dec 18, 2026 not to use Arctic Shift / Academic Torrents (Reddit for Researchers is Reddit's
authorised academic route). The collector was removed in a new commit; this test fails if it, or any call to an
archive host, comes back, or if a runner or workflow is wired to collect Reddit.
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


def test_runner_cannot_select_reddit():
    from product.collectors.social import run_shards
    src = Path(run_shards.__file__).read_text()
    choices = re.search(r'"--source", choices=\[([^\]]*)\]', src).group(1)
    assert "reddit" not in choices
    for wf in (ROOT / ".github/workflows").glob("*.yml"):
        live = "\n".join(l for l in wf.read_text().splitlines() if not l.strip().startswith("#"))
        assert not re.search(r"reddit", live, re.I), wf.name
