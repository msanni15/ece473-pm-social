from datetime import timedelta

import pytest
import requests
from unittest.mock import Mock

from product import contract
from product.collectors.social import common, mastodon
from product.collectors.market import kalshi
from product.collectors.social.common import iso, table_path, utc
from product.collectors.social.run_shards import check_month

GAME = dict(game_id="nba-lac-den-2025-04-21", game_date_local="2025-04-21",
            away="lac", home="den", tipoff_utc="2025-04-22T02:00:00Z")
END = utc(GAME["tipoff_utc"])
START = END - timedelta(hours=48)
EVENT = "KXNBAGAME-25APR21LACDEN"


@pytest.mark.parametrize("reset,delay", [
    ("2025-04-22T02:00:20Z", 21), ("invalid", 300), (None, 300)
])
def test_mastodon_respects_quota_reset(monkeypatch, reset, delay):
    client = mastodon.client()
    sleeps = []
    monkeypatch.setattr(common.time, "monotonic", lambda: 1000)
    monkeypatch.setattr(common.time, "sleep", sleeps.append)
    monkeypatch.setattr(common, "now", lambda: END)
    headers = {"X-RateLimit-Remaining": "2"}
    if reset:
        headers["X-RateLimit-Reset"] = reset
    client.session.get = Mock(side_effect=[Mock(status_code=200, headers=headers),
                                           Mock(status_code=200, headers={})])
    client("https://example.invalid")
    client("https://example.invalid")
    assert sleeps == [0, delay]
    assert client.spacing > 1
    assert 429 not in client.session.get_adapter("https://example.invalid").max_retries.status_forcelist


def test_mastodon_stops_on_rejected_requests():
    client = mastodon.client()
    response = Mock(status_code=429)
    response.raise_for_status.side_effect = requests.HTTPError()
    client.session.get = Mock(return_value=response)
    with pytest.raises(requests.HTTPError):
        client("https://example.invalid")
    with pytest.raises(SystemExit):
        client("https://example.invalid")
    assert client.session.get.call_count == 1


def test_inventory_both_apis_pagination_and_game_date(caplog):
    def get(url, **params):
        if "historical" in url:
            return dict(markets=[dict(event_ticker=EVENT, ticker=EVENT + "-LAC")])
        if "cursor" in params:
            return dict(markets=[dict(event_ticker=EVENT, ticker=EVENT + "-XYZ")])
        return dict(markets=[dict(event_ticker=EVENT, ticker=EVENT + "-DEN")], cursor="next")

    mapped = kalshi.map_markets([GAME], kalshi.inventory(get))
    assert set(mapped[GAME["game_id"]]) == {
        (EVENT + "-DEN", "den", False), (EVENT + "-LAC", "lac", True)}
    assert EVENT + "-XYZ" in caplog.text


def test_candle_prices_and_restart(tmp_path):
    calls = []

    def get(url, **params):
        if url.endswith("/markets"):
            return dict(markets=[dict(event_ticker=EVENT, ticker=EVENT + "-DEN")])
        calls.append(url)
        assert "historical" in url and params["period_interval"] == 1
        assert params["start_ts"] == int(START.timestamp())
        bar = dict(end_period_ts=int(END.timestamp()), price={"close": "0.56"},
                   yes_bid={"close": "0.55"}, yes_ask={"close": "0.57"}, volume="1.25")
        return dict(candlesticks=[bar, dict(bar, end_period_ts=bar["end_period_ts"]+60),
                                  dict(bar, price={"close": None})])

    key = ("2024-25", "2025-04")
    for _ in range(2):
        kalshi.collect_prices(tmp_path, {key: [GAME]}, get)
    assert len(calls) == 1
    rows = contract.read(table_path(tmp_path, "market_prices", "kalshi", *key), "market_prices")
    assert len(rows) == 1
    row = rows.iloc[0]
    assert (row.price, row.bid, row.ask, row.volume) == ("0.56", "0.55", "0.57", "1.25")
    assert row.outcome_team == "den" and row.ts_utc == iso(END)
    assert kalshi.close({"close": 1}) == .01
    assert kalshi.close({"close_dollars": "1.0000"}) == 1
    assert kalshi.close({}) == ""


def test_failed_candles_are_missing():
    def timeout(*args, **kwargs):
        raise requests.Timeout()

    result = kalshi.fetch_market(timeout, GAME, EVENT + "-DEN", "den", True, START, END)
    assert result["window"]["status"] == "failed"
    assert result["window"]["n_items"] == ""


def test_restore_and_partial_inventory_preserve_previous_market(tmp_path):
    key = "2024-25", "2025-04"
    sides = ["DEN"]
    calls = []

    def get(url, **params):
        if url.endswith("/markets"):
            return dict(markets=[dict(event_ticker=EVENT, ticker=f"{EVENT}-{side}") for side in sides])
        calls.append(url)
        return dict(candlesticks=[dict(end_period_ts=int(END.timestamp()), price={"close": "0.50"})])

    kalshi.collect_prices(tmp_path, {key: [GAME]}, get)
    # A Drive restore has the two exports but no local request checkpoints.
    (tmp_path / "raw").rename(tmp_path / "private_backup")
    path = table_path(tmp_path, "market_prices", "kalshi", *key)
    original = path.read_bytes()
    sides.clear()
    kalshi.collect_prices(tmp_path, {key: [GAME]}, get)
    assert path.read_bytes() == original
    assert check_month(tmp_path, kalshi, [GAME], [], *key)["unverified_sides"] == 1
    sides.extend(["DEN", "LAC"])
    kalshi.collect_prices(tmp_path, {key: [GAME]}, get)
    assert len(calls) == 2 and "LAC/candlesticks" in calls[-1]
    assert set(contract.read(path, "market_prices").outcome_team) == {"den", "lac"}
    assert check_month(tmp_path, kalshi, [GAME], [], *key)["ok"] == 2
    with pytest.raises(ValueError, match="Reference changed"):
        kalshi.collect_prices(tmp_path, {key: [dict(GAME, tipoff_utc=iso(END + timedelta(hours=1)))]}, get)
    assert len(calls) == 2


def test_price_without_matching_log_is_rejected():
    with pytest.raises(ValueError, match="outside"):
        kalshi.saved_markets([{"market_id": "missing"}], [])
    with pytest.raises(ValueError, match="count"):
        kalshi.saved_markets([], [dict(query="missing", status="ok", n_items="1")])


def test_kalshi_denial_saves_one_failed_window_and_stops(tmp_path):
    key = "2024-25", "2025-04"

    def get(url, **params):
        if url.endswith("/markets"):
            return dict(markets=[dict(event_ticker=EVENT, ticker=f"{EVENT}-{side}")
                                 for side in ("LAC", "DEN")])
        assert not get.blocked
        get.blocked = True
        raise requests.HTTPError()

    get.blocked = False
    with pytest.raises(SystemExit):
        kalshi.collect_prices(tmp_path, {key: [GAME]}, get)
    summary = check_month(tmp_path, kalshi, [GAME], [], *key)
    assert summary["failed"] == summary["unverified_sides"] == 1
    assert summary["exported_rows"] == 0

    def recovered(url, **params):
        if url.endswith("/markets"):
            return get(url)
        return dict(candlesticks=[dict(end_period_ts=int((END - timedelta(hours=1)).timestamp()),
                                       price={"close": "0.40"})])

    kalshi.collect_prices(tmp_path, {key: [GAME]}, recovered)
    summary = check_month(tmp_path, kalshi, [GAME], [], *key)
    assert summary.get("failed", 0) == 0 and summary["ok"] == 2 and summary["exported_rows"] == 2


def test_mastodon_timestamp_visibility_and_paging():
    mid = END - timedelta(hours=1)
    sid = int(mid.timestamp() * 1000) << 16
    row = dict(id=str(sid), uri="https://example.invalid/1", visibility="public",
               created_at=iso(mid), content="<p>A &amp; B<br>status</p>", account={"id": "123"})
    calls = []

    def get(url, **params):
        calls.append(params)
        if len(calls) > 1:
            return []
        return [row, row, dict(row, uri="2", edited_at=iso(END)),
                dict(row, uri="3", visibility="private"), dict(row, uri="4", created_at=iso(END)),
                dict(row, uri="5", reblog={"id": "another"})]

    rows, status = mastodon.collect(get, "#nba", START, END)
    assert len(rows) == 1 and rows[0]["text_excerpt"] == "A & B\nstatus"
    assert rows[0]["observable_utc"] == iso(mid)
    assert status == "ok" and calls[1]["max_id"] == str(sid)
