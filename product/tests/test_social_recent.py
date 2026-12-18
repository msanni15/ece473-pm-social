"""Offline tests for the scheduled refresh command and transitions at tipoff."""
from datetime import timedelta
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
import requests

from product.collectors.social import bluesky, run_shards
from product.collectors.market import kalshi
from product.collectors.social.common import checkpoint, iso, records, table_path, utc

PRODUCT = Path(__file__).resolve().parents[1]
FIX = PRODUCT / "fixtures"
GAME = records(FIX / "games.csv", "games")[0]
PLAYERS = records(FIX / "players.csv", "players")
TIP = utc(GAME["tipoff_utc"])
KEY = ("2025-26", "2025-11")


def test_script_invocation_and_defaults(tmp_path):
    reference = tmp_path / "reference"
    reference.mkdir()
    for name in ("games.csv", "players.csv"):
        shutil.copyfile(FIX / name, reference / name)
    # A historical month excluded by --month must not start a backfill.
    result = subprocess.run([sys.executable, str(PRODUCT / "collectors/social/run_shards.py"),
                             "--recent", "--month", "2024-01"], cwd=tmp_path, check=True,
                            capture_output=True, text=True, env=dict(os.environ, COURTSIDE_DATA=str(tmp_path)))
    assert "No games" in result.stdout and not (tmp_path / "raw").exists()


def test_recent_scope_and_offline_check(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("COURTSIDE_DATA", str(tmp_path))
    monkeypatch.setattr(run_shards, "now", lambda: TIP - timedelta(hours=1))
    run_shards.main(["--reference", str(FIX), "--recent", "--check"])
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[0] for line in lines] == ["bluesky", "mastodon", "kalshi"]
    assert all("'games': 1" in line and "'pregame': 1" in line for line in lines)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("market", [False, True])
def test_preview_outage_and_final_replay(tmp_path, market):
    calls = []
    event = kalshi.event_id(GAME)
    game = dict(GAME, kalshi_event_ticker="")
    source = "kalshi" if market else "bluesky"
    table = "market_prices" if market else "social_posts"
    window_path = table_path(tmp_path, "collection_windows", source, *KEY)
    path = table_path(tmp_path, table, source, *KEY)
    times = [TIP - timedelta(hours=3), TIP - timedelta(minutes=30)]

    def get(url, **p):
        if url.endswith("/markets"):
            return dict(markets=[dict(ticker=event+"-"+team, event_ticker=event)
                                 for team in ("BOS", "ORL")])
        calls.append(url)
        if get.outage:
            raise requests.Timeout()
        if market:
            assert p["start_ts"] == int((TIP - timedelta(hours=48)).timestamp())
            return dict(candlesticks=[dict(end_period_ts=int(ts.timestamp()), price={"close": "0.50"})
                                      for ts in times])
        assert utc(p["since"]) == TIP - timedelta(hours=24)
        return dict(posts=[dict(uri=f"at://did:fake/post/{i}", author={"did": "did:fake"},
                                indexedAt=iso(ts), record=dict(createdAt=iso(ts), text="Jordan Doe out"))
                           for i, ts in enumerate(times)] if p["q"] == '"Jordan Doe"' else [])

    def refresh(hours):
        cutoff = TIP - timedelta(hours=hours)
        if market:
            kalshi.collect_prices(tmp_path, {KEY: [game]}, get, as_of=cutoff)
        else:
            run_shards.social_shard(tmp_path, bluesky, get, [game], PLAYERS, *KEY, as_of=cutoff)
        return records(path, table), records(window_path, "collection_windows")

    get.outage = False
    first = refresh(2)
    assert len(first[0]) == (2 if market else 1)
    assert all(utc(w["window_end_utc"]) == TIP - timedelta(hours=2) for w in first[1])
    initial = len(calls)
    assert refresh(2) == first and len(calls) == initial
    get.outage = True
    assert refresh(1) == first
    failures = list((window_path.parent / "failed_refreshes").glob("*.csv.gz"))
    assert failures and all(records(f, "collection_windows")[0]["n_items"] == "" for f in failures)
    get.outage = False
    newer = refresh(0.25)
    assert len(newer[0]) == (4 if market else 2)
    assert len(newer[1]) == len(first[1])
    assert all(utc(w["window_end_utc"]) == TIP - timedelta(minutes=15) for w in newer[1])
    final = refresh(0)
    assert len(final[0]) == (4 if market else 2)
    assert len(final[1]) == len(first[1])
    assert all("preview" not in w["run_id"] and utc(w["window_end_utc"]) == TIP for w in final[1])
    final_calls = len(calls)
    assert refresh(-1) == final and len(calls) == final_calls


def test_space_guard_keeps_checkpoints_readable(tmp_path, monkeypatch):
    path = tmp_path / "row.json.gz"
    monkeypatch.setenv("COURTSIDE_RESERVE_BYTES", "0")
    checkpoint(path, lambda: {"saved": True})
    monkeypatch.setenv("COURTSIDE_RESERVE_BYTES", str(2**62))
    assert checkpoint(path, pytest.fail) == {"saved": True}
    with pytest.raises(SystemExit, match="disk"):
        checkpoint(tmp_path / "second.json.gz", pytest.fail)


def test_failed_window_is_retried_on_next_run(tmp_path):
    def get(url, **p):
        if get.outage:
            raise requests.Timeout()
        return dict(posts=[dict(uri="at://did:fake/post/1", author={"did": "did:fake"},
                                indexedAt=iso(TIP - timedelta(hours=1)),
                                record=dict(createdAt=iso(TIP - timedelta(hours=1)), text="Jordan Doe out"))]
                    if p["q"] == '"Jordan Doe"' else [])

    window_path = table_path(tmp_path, "collection_windows", "bluesky", *KEY)
    get.outage = True
    run_shards.social_shard(tmp_path, bluesky, get, [GAME], PLAYERS, *KEY)
    first = records(window_path, "collection_windows")
    assert first and all(w["status"] == "failed" and w["n_items"] == "" for w in first)
    get.outage = False
    n, states = run_shards.social_shard(tmp_path, bluesky, get, [GAME], PLAYERS, *KEY)
    second = records(window_path, "collection_windows")
    assert len(second) == len(first) and set(states) == {"ok"} and n == 1
    assert run_shards.social_shard(tmp_path, bluesky, pytest.fail, [GAME], PLAYERS, *KEY) == (n, states)


def test_cached_failure_is_refetched_but_success_is_not(tmp_path):
    path = tmp_path / "w.json.gz"
    checkpoint(path, lambda: {"window": {"status": "failed"}, "posts": []})
    ok = {"window": {"status": "ok"}, "posts": []}
    assert checkpoint(path, lambda: ok) == ok
    assert checkpoint(path, pytest.fail) == ok
