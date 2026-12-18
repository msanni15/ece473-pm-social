"""The deploy build refuses to publish private or locked data."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import build_site  # noqa: E402


def _site(tmp, **extra):
    (tmp / "seasons" / "2025-26").mkdir(parents=True)
    (tmp / "games" / "g1").mkdir(parents=True)
    (tmp / "meta.json").write_text(json.dumps({"confirmatory_seasons": ["2025-26"], "frozen": False}))
    (tmp / "seasons" / "2025-26" / "games.json").write_text(json.dumps([{"game_id": "g1"}]))
    for k, v in extra.items():
        (tmp / k).parent.mkdir(parents=True, exist_ok=True)
        (tmp / k).write_text(json.dumps(v))
    return tmp


def test_clean_site_passes(tmp_path):
    assert build_site.check(_site(tmp_path, **{"feed/x.json": [{"excerpt": "short", "first_url": "https://bsky.app/x"}]})) == []


def test_wallet_author_text_and_long_excerpt_fail(tmp_path):
    errs = build_site.check(_site(tmp_path, **{"a.json": {"w": "0x" + "a" * 40, "author_id": "did:x", "excerpt": "x" * 281}}))
    assert len(errs) == 3


def test_locked_prices_and_reactions_fail(tmp_path):
    errs = build_site.check(_site(tmp_path, **{
        "games/g1/prices.json": {"game_id": "g1", "series": {"polymarket": {"points": [["t", 0.5]]}}},
        "e.json": {"season": "2025-26", "reaction": {"pre": {"value": 0.01}}}}))
    assert any("price series" in e for e in errs) and any("reaction" in e for e in errs)
