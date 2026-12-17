"""Map public Kalshi NBA team markets and export one-minute pregame closes."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import logging
from math import isfinite

import requests

from .common import PublicClient, checkpoint, iso, now, save, table_path, utc, window

BASE = "https://external-api.kalshi.com/trade-api/v2"
MONTHS = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
LOG = logging.getLogger(__name__)


def event_id(game):
    day = datetime.fromisoformat(game["game_date_local"])
    date = f"{day:%y}{MONTHS[day.month - 1]}{day:%d}"
    return f"KXNBAGAME-{date}{game['away'].upper()}{game['home'].upper()}"


def inventory(get):
    markets = {}
    for historical, path in [(False, "/markets"), (True, "/historical/markets")]:
        params = dict(series_ticker="KXNBAGAME", limit=1000)
        seen = set()
        while True:
            page = get(BASE + path, **params)
            for m in page["markets"]:
                markets[m["ticker"]] = (m["event_ticker"], historical)
            cursor = page.get("cursor")
            if not cursor:
                break
            if cursor in seen:
                raise RuntimeError("Incomplete Kalshi inventory: repeated cursor")
            seen.add(cursor)
            params["cursor"] = cursor
    return markets


def map_markets(games, markets):
    lookup = {}
    for game in games:
        event = event_id(game)
        if game.get("kalshi_event_ticker") and game["kalshi_event_ticker"] != event:
            LOG.warning("Conflicting reference ticker %s for %s", game["kalshi_event_ticker"],
                        game["game_id"])
            continue
        if event in lookup:
            raise ValueError(f"Ambiguous reference for {event}")
        lookup[event] = game
    result = defaultdict(list)
    for ticker, (event, historical) in markets.items():
        team = ticker.split("-")[-1].lower()
        game = lookup.get(event)
        if (not game or team not in (game["home"], game["away"])
                or ticker != f"{event}-{team.upper()}"):
            LOG.warning("Unmapped Kalshi ticker %s", ticker)
            continue
        result[game["game_id"]].append((ticker, team, historical))
    return result


def close(field):
    # Live fixed-point close_dollars and archived decimal-string close are
    # dollars. Legacy numeric integer close fields are cents.
    field = field or {}
    value = field.get("close_dollars", field.get("close"))
    if value is None:
        return ""
    price = float(value)
    if "close_dollars" not in field and isinstance(value, int):
        price /= 100
    if not 0 <= price <= 1:
        raise ValueError("Invalid candle probability")
    return price


def candles(get, game, ticker, team, historical, start, end):
    path = "historical" if historical else "series/KXNBAGAME"
    payload = get(f"{BASE}/{path}/markets/{ticker}/candlesticks",
                  start_ts=int(start.timestamp()), end_ts=int(end.timestamp()), period_interval=1)
    if payload.get("ticker", ticker) != ticker:
        raise ValueError("Unexpected candle ticker")
    rows = {}
    for item in payload["candlesticks"]:
        ts = datetime.fromtimestamp(item["end_period_ts"], timezone.utc)
        if not start <= ts <= end:
            continue
        price = close(item.get("price"))
        if price == "":
            continue
        bid, ask = close(item.get("yes_bid")), close(item.get("yes_ask"))
        if bid != "" and ask != "" and bid > ask:
            raise ValueError("Crossed candle quotes")
        volume = item.get("volume_fp", item.get("volume"))
        if volume is not None and (not isfinite(float(volume)) or float(volume) < 0):
            raise ValueError("Invalid candle volume")
        row = dict(venue="kalshi", game_id=game["game_id"], market_id=ticker, outcome_team=team,
                   ts_utc=iso(ts), price=price, bid=bid, ask=ask, volume=volume, source="candle_close")
        if ts in rows and rows[ts] != row:
            raise ValueError("Conflicting candles")
        rows[ts] = row
    return [rows[ts] for ts in sorted(rows)]


def fetch_market(get, game, ticker, team, historical, start, end):
    try:
        rows = candles(get, game, ticker, team, historical, start, end)
        status = "ok"
    except (requests.RequestException, KeyError, ValueError, OverflowError, TypeError) as exc:
        LOG.warning("Failed candles for %s (%s)", ticker, type(exc).__name__)
        rows, status = [], "failed"
    return dict(rows=rows, window=window(f"kalshi-{game['game_id']}", "kalshi", ticker,
                                        start, end, status, len(rows)))


def collect_prices(root, grouped, get=None):
    get = get or PublicClient(.12)
    markets = inventory(get)
    mapped = map_markets((g for group in grouped.values() for g in group), markets)
    for (season, month), games in grouped.items():
        prices, windows = [], []
        for game in games:
            end = utc(game["tipoff_utc"])
            if end > now():
                continue
            start = end - timedelta(hours=48)
            sides = mapped.get(game["game_id"], [])
            if len(sides) != 2:
                LOG.warning("Incomplete market coverage %s (%d sides)", game["game_id"], len(sides))
            for ticker, team, historical in sides:
                token = f"{ticker}-{int(end.timestamp())}.json.gz"
                cache = root / "raw" / "kalshi" / season / month / token
                result = checkpoint(cache, lambda: fetch_market(
                    get, game, ticker, team, historical, start, end))
                prices.extend(result["rows"])
                windows.append(result["window"])
        save(table_path(root, "market_prices", "kalshi", season, month), "market_prices", prices)
        save(table_path(root, "collection_windows", "kalshi", season, month),
             "collection_windows", windows)
        print("kalshi", season, month, "closes", len(prices), dict(Counter(w["status"] for w in windows)))
