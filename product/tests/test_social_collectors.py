import gzip
from datetime import timedelta
from pathlib import Path

import pytest
import requests

from product import contract
from product.collectors.social import bluesky, mastodon
from product.collectors.social.common import iso, roster, table_path, utc
from product.collectors.social.run_shards import (check_month, collect_query, prefetch_mastodon,
                                                  records, saved_searches, social_shard)

FIX = Path(__file__).resolve().parents[1] / "fixtures"
END = utc("2025-04-22T01:00:00Z")
START = END - timedelta(hours=24)


def result(key, ts):
    return {"uri": "at://did:plc:example/app.bsky.feed.post/" + key,
            "author": {"did": "did:plc:example"}, "indexedAt": iso(ts),
            "record": {"createdAt": iso(ts - timedelta(days=2)), "text": "Sample Player out"}}


def test_roster_and_queries():
    g = records(FIX / "games.csv", "games")[0]
    players = records(FIX / "players.csv", "players")
    players.append(dict(players[0], name="Old Player", valid_to="2025-10-31"))
    players.append(dict(players[0], name="New Player", valid_from="2025-11-02"))
    queries = bluesky.queries(g, roster(g, players))
    assert queries['"Jordan Doe"'] == queries['"jdoe"'] == "player"
    assert queries['"Boston Celtics"'] == queries["Magic"] == "team"
    assert not any("Player" in q or "Poe" in q for q in queries)


def test_split_without_cursor_and_truncation():
    calls = []

    def get(url, **params):
        assert "cursor" not in params
        start, end = utc(params["since"]), utc(params["until"])
        calls.append((end - start).total_seconds() / 60)
        return {"posts": [result(str(i), start) for i in range(100)] if start == START else []}

    rows, status = bluesky.collect(get, "test", START, END)
    assert calls[:5] == [1440, 60, 15, 5, 1]
    assert status == "truncated" and len(rows) == 100


def test_failure_during_subdivision_is_missing():
    def get(url, **params):
        if utc(params["until"]) == END:
            return {"posts": [result("1", START)] * 100}
        raise requests.Timeout()

    data = collect_query(bluesky, get, "test", "bluesky", "test", "player", START, END)
    assert data["window"]["status"] == "failed"
    assert data["window"]["n_items"] == ""
    assert not data["posts"]


def test_observable_time_is_indexed_not_author_time():
    def get(url, **params):
        return {"posts": [result("1", START), result("2", END), result("1", START)]}

    rows, status = bluesky.collect(get, "test", START, END)
    assert len(rows) == 1 and rows[0]["observable_utc"] == iso(START)
    assert rows[0]["created_utc"] < iso(START)


def test_month_round_trip_and_restart(tmp_path):
    games = records(FIX / "games.csv", "games")
    players = records(FIX / "players.csv", "players")
    args = (games, players, "2025-26", "2025-11")

    def get(url, **p):
        if p["q"] == "Magic":
            raise requests.Timeout()
        if p["q"] not in ('"Jordan Doe"', '"jdoe"'):
            return {"posts": []}
        item = result("1", utc(p["since"]))
        item["record"]["text"] = "Jordan Doe (ankle) will not play tonight vs Boston"
        return {"posts": [item]}

    count, states = social_shard(tmp_path, bluesky, get, *args)
    assert count == 2 and states == {"ok": 12, "failed": 1}
    path = table_path(tmp_path, "social_posts", "bluesky", *args[-2:])
    posts = contract.read(path, "social_posts")
    assert set(posts.availability_claim) == {"out"}
    assert set(posts.near_duplicate.str.lower()) == {"false"}
    before = path.read_bytes()

    def retry_only_failed(url, **p):
        # A restart retries the failed window and nothing else.
        assert p["q"] == "Magic"
        raise requests.Timeout()

    assert social_shard(tmp_path, bluesky, retry_only_failed, *args) == (count, states)
    # The retry rewrites the shard; gzip headers carry a timestamp, so compare contents.
    assert gzip.decompress(path.read_bytes()) == gzip.decompress(before)
    summary = check_month(tmp_path, bluesky, *args)
    assert summary == dict(exported_rows=2, games=2, sides_without_rosters=1, ok=12,
                           failed=1, outside_plan=0)
    games[0]["tipoff_utc"] = "2025-11-01T23:30:00Z"
    with pytest.raises(ValueError, match="Tipoff changed"):
        social_shard(tmp_path, bluesky, lambda *a, **kw: pytest.fail(), *args)
    assert path.read_bytes() == before


def test_offline_plan_is_read_only_and_flags_incomplete_restore(tmp_path):
    games = records(FIX / "games.csv", "games")
    players = records(FIX / "players.csv", "players")
    args = (games, players, "2025-26", "2025-11")
    summary = check_month(tmp_path, bluesky, *args)
    assert summary["pending"] == 13
    assert not list(tmp_path.iterdir())
    path = table_path(tmp_path, "social_posts", "bluesky", *args[-2:])
    path.parent.mkdir(parents=True)
    path.touch()
    with pytest.raises(ValueError, match="Restore both"):
        social_shard(tmp_path, bluesky, lambda *a, **kw: pytest.fail(), *args)


def test_restored_search_counts_allow_overlapping_games_but_reject_data_loss():
    window = dict(query="#nba", run_id="game1", window_start_utc=iso(START),
                  window_end_utc=iso(END), status="ok", n_items="1")
    row = dict(query="#nba", run_id="game1", observable_utc=iso(START))
    windows = [window, dict(window, run_id="game2")]
    saved_searches([row], windows)
    with pytest.raises(ValueError, match="count"):
        saved_searches([], windows)
    with pytest.raises(ValueError, match="outside"):
        saved_searches([dict(row, observable_utc=iso(END))], windows)
    with pytest.raises(ValueError, match="outside"):
        saved_searches([row], [dict(window, status="failed", n_items="")])
    with pytest.raises(ValueError, match="no matching"):
        saved_searches([dict(row, run_id="game3")], windows)


def test_same_news_across_sources(tmp_path):
    games = records(FIX / "games.csv", "games")[:1]
    players = records(FIX / "players.csv", "players")
    key = "2025-26", "2025-11"
    ts = utc(games[0]["tipoff_utc"]) - timedelta(hours=1)
    text = "Jordan Doe out tonight " + "example " * 40

    def get(url, **p):
        if "bsky.app" in url:
            item = result("news", ts)
            item["record"]["text"] = text
            return {"posts": [item] if p["q"] == '"Jordan Doe"' else []}
        earlier = ts - timedelta(minutes=5)
        sid = int(earlier.timestamp() * 1000) << 16
        if not url.endswith("/nba") or int(p["max_id"]) <= sid:
            return []
        return [dict(id=str(sid), uri="https://example.invalid/m", account={"id": "1"},
                     visibility="public", created_at=iso(earlier), content=text)]

    for service in (bluesky, mastodon):
        social_shard(tmp_path, service, get, games, players, *key)
    b, m = [records(table_path(tmp_path, "social_posts", service, *key), "social_posts")[0]
            for service in ("bluesky", "mastodon")]
    assert len(b["text_excerpt"]) == 280
    # Spec §4a: Mastodon is outside repeat grouping, so the same news is not linked across them.
    assert b["duplicate_of"] != m["post_id"]
    assert b["cluster_id"] != m["cluster_id"]


def test_restriction_stops_and_records_missing(tmp_path):
    games = records(FIX / "games.csv", "games")
    players = records(FIX / "players.csv", "players")
    key = "2025-26", "2025-11"

    def get(url, **params):
        assert not get.blocked
        get.blocked = True
        raise requests.HTTPError()

    get.blocked = False
    with pytest.raises(SystemExit):
        social_shard(tmp_path, bluesky, get, games, players, *key)
    row, = records(table_path(tmp_path, "collection_windows", "bluesky", *key),
                   "collection_windows")
    assert row["status"] == "failed" and row["n_items"] == ""


def test_full_synthetic_month_restarts_without_requests(tmp_path):
    base = records(FIX / "games.csv", "games")[0]
    players = records(FIX / "players.csv", "players")
    games = []
    for day in range(1, 31):
        date = f"2025-11-{day:02d}"
        games.append(dict(base, game_id=f"nba-bos-orl-{date}", game_date_local=date,
                          tipoff_utc=f"{date}T23:00:00Z"))

    def get(url, **params):
        if params["q"] != '"Jordan Doe"':
            return {"posts": []}
        item = result(params["since"][:10], utc(params["since"]))
        item["record"]["text"] = "Jordan Doe out"
        return {"posts": [item]}

    args = games, players, "2025-26", "2025-11"
    expected = (30, {"ok": 210})
    assert social_shard(tmp_path, bluesky, get, *args) == expected
    assert social_shard(tmp_path, bluesky, lambda *a, **kw: pytest.fail(), *args) == expected


def test_prefetch_separate_caches_same_tip_and_offline_export(tmp_path):
    games = records(FIX / "games.csv", "games")
    games[1]["tipoff_utc"] = games[0]["tipoff_utc"]
    players = records(FIX / "players.csv", "players")
    key = "2025-26", "2025-11"
    calls = []
    ts = utc(games[0]["tipoff_utc"]) - timedelta(hours=1)
    sid = int(ts.timestamp() * 1000) << 16

    def get(url, **params):
        if not url.endswith("/nba") or int(params["max_id"]) <= sid:
            return []
        calls.append(url)
        return [dict(id=str(sid), uri="https://example.invalid/1", visibility="public",
                     created_at=iso(ts), content="Jordan Doe out", account={"id": "fake"})]

    def offline(*args, **kwargs):
        pytest.fail("Repeated a cached request")

    first = prefetch_mastodon(tmp_path, get, games, *key)
    assert first == {"ok": 8} and len(calls) == 1
    assert not (tmp_path / "social_posts").exists()
    assert not (tmp_path / "collection_windows").exists()
    before = check_month(tmp_path, mastodon, games, players, *key)
    assert before["unexported_ok"] == 8 and before["exported_rows"] == 0
    assert prefetch_mastodon(tmp_path, offline, games, *key) == first
    assert social_shard(tmp_path, mastodon, offline, games, players, *key) == (1, first)
    assert not prefetch_mastodon(tmp_path, offline, games, *key)
    path = table_path(tmp_path, "social_posts", "mastodon", *key)
    row, = records(path, "social_posts")
    assert row["game_id"] == games[0]["game_id"]
    assert row["availability_claim"] == "out"
    after = check_month(tmp_path, mastodon, games, players, *key)
    assert after["ok"] == 8 and "unexported_ok" not in after


def test_check_detects_partial_cache_and_missing_counts(tmp_path):
    games = records(FIX / "games.csv", "games")[:1]
    key = ("2025-26", "2025-11")

    def timeout(*args, **kwargs):
        raise requests.Timeout()

    prefetch_mastodon(tmp_path, timeout, games, *key)
    path = next((tmp_path / "raw").rglob("*.json.gz"))
    path.write_bytes(b"interrupted")
    before = path.read_bytes()
    check = check_month(tmp_path, mastodon, games, [], *key)
    assert check["unexported_invalid"] == 1 and check["unexported_failed"] == 3
    assert path.read_bytes() == before
