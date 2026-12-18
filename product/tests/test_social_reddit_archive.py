from datetime import timedelta
from pathlib import Path

import pytest

from product import contract
from product.collectors.social import reddit_archive as ra
from product.collectors.social.common import records, table_path, utc

FIX = Path(__file__).resolve().parents[1] / "fixtures"
GAMES = records(FIX / "games.csv", "games")
PLAYERS = records(FIX / "players.csv", "players")
TIP = utc(GAMES[0]["tipoff_utc"])


def item(i, t, sub="OrlandoMagic", title="Jordan Doe has been ruled out tonight vs Boston", **kw):
    ts = int(t.timestamp())
    return dict(dict(id=f"x{i}", created_utc=ts, retrieved_on=ts + 20, author_fullname=f"t2_a{i}",
                     title=title, selftext="", subreddit=sub, permalink=f"/r/{sub}/comments/x{i}/",
                     removed_by_category=None), **kw)


class FakeArchive:
    def __init__(self, items, fail=False):
        self.items, self.fail, self.calls = items, fail, []

    def __call__(self, subreddit, after, before, limit, sort):
        self.calls.append((subreddit, after, before))
        if self.fail:
            raise ra.ArchiveError("server timeout")
        hits = sorted((p for p in self.items if p["subreddit"] == subreddit and after < p["created_utc"] < before),
                      key=lambda p: p["created_utc"])
        return hits[:limit]


def test_paging_reaches_every_post_without_duplicates():
    # 250 posts, many sharing a second, straddling page boundaries.
    items = [item(i, TIP - timedelta(hours=5, seconds=i // 3)) for i in range(250)]
    start, end = TIP - timedelta(days=1), TIP
    got = ra.fetch_range(FakeArchive(items), "OrlandoMagic", start, end)
    assert sorted(p["id"] for p in got) == sorted(p["id"] for p in items)


def test_failure_is_missing_not_zero():
    data = ra.fetch_window(FakeArchive([], fail=True), "nba", TIP - timedelta(days=2), TIP)
    assert data["window"]["status"] == "failed" and data["window"]["n_items"] == "" and data["posts"] == []


def test_late_archive_keeps_title_only_and_drops_removed():
    late = item(1, TIP, selftext="edited body", retrieved_on=int(TIP.timestamp()) + 7200)
    row = ra.to_row(late, "r", "2025-11-01T00:00:00.000000Z")
    assert "edited body" not in row["_text"] and row["observable_utc"].startswith("2025-11-01T23:00")
    fresh = item(2, TIP, selftext="body")
    assert "body" in ra.to_row(fresh, "r", "2025-11-01T00:00:00.000000Z")["_text"]
    assert ra.to_row(item(3, TIP, removed_by_category="moderator"), "r", "x") is None
    assert ra.to_row(item(4, TIP, author_fullname=None), "r", "x") is None


def test_fetch_and_export_round_trip(tmp_path):
    items = [item(1, TIP - timedelta(hours=2)),                      # team sub, in window
             item(2, TIP - timedelta(hours=3), sub="nba"),           # shared sub, in window
             item(3, TIP + timedelta(hours=1), sub="nba"),           # after tipoff: excluded
             item(4, TIP - timedelta(hours=30), sub="nba"),          # before window: excluded
             item(5, TIP - timedelta(hours=1), sub="lakers")]        # other teams' sub: excluded
    fake = FakeArchive(items)
    games = [GAMES[0]]
    states = ra.fetch(tmp_path, fake, ra.fetch_months(games), workers=1)
    assert set(states) == {"ok"}
    calls = len(fake.calls)
    ra.fetch(tmp_path, fake, ra.fetch_months(games), workers=1)
    assert len(fake.calls) == calls                                   # resumable: no repeat requests
    n, wstates = ra.export_month(tmp_path, games, PLAYERS, "2025-26", "2025-11")
    path = table_path(tmp_path, "social_posts", "reddit", "2025-26", "2025-11")
    posts = contract.read(path, "social_posts")
    assert sorted(posts.post_id) == ["reddit:t3_x1", "reddit:t3_x2"] and n == 2
    assert set(posts.game_id) == {GAMES[0]["game_id"]}
    assert set(posts.availability_claim) == {"out"} and set(posts.claim_player_id) == {"espn:9000001"}
    windows = contract.read(table_path(tmp_path, "collection_windows", "reddit", "2025-26", "2025-11"),
                            "collection_windows")
    assert len(windows) == len(ra.SUBREDDITS) * len(ra.fetch_months(games)) and set(wstates) == {"ok"}
    # The same news an hour apart: not a near-duplicate (30 min rule) but one claim cluster (6 h).
    assert posts.cluster_id.nunique() == 1 and posts.cluster_id.iloc[0]
