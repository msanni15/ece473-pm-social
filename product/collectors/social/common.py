"""Shared private checkpoints, contract serialization and rate-limited public GETs."""
import gzip
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import shutil
import time

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from product import contract


def utc(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp needs an explicit offset")
    return value.astimezone(timezone.utc)


def iso(value):
    return utc(value).isoformat(timespec="microseconds").replace("+00:00", "Z")


def now():
    return datetime.now(timezone.utc)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def roster(game, players):
    day = game["game_date_local"]
    return [p for p in players if p["team"] in (game["home"], game["away"])
            and p["valid_from"] <= day <= (p["valid_to"] or "9999-12-31")]


class PublicClient:
    def __init__(self, spacing, *, quota_window=None):
        self.spacing = spacing
        self.quota_window = quota_window
        self.resume_at = 0
        self.last = 0
        self.blocked = False
        self.session = requests.Session()
        # Without an explicit Retry-After do not immediately retry a Mastodon 429.
        transient = (500, 502, 503, 504)
        policy = Retry(total=3, backoff_factor=1,
                       status_forcelist=transient if quota_window else (429, *transient),
                       allowed_methods={"GET"}, respect_retry_after_header=True)
        self.session.mount("https://", HTTPAdapter(max_retries=policy))

    def __call__(self, url, **params):
        if self.blocked:
            raise SystemExit("Service denied access or rate-limited this run. Checkpoints preserved.")
        time.sleep(max(0, max(self.last + self.spacing, self.resume_at) - time.monotonic()))
        self.last = time.monotonic()
        try:
            response = self.session.get(url, params=params, timeout=(5, 30))
        except requests.exceptions.RetryError:
            self.blocked = True
            raise
        self.blocked = response.status_code in (401, 403, 429)
        response.raise_for_status()
        if self.quota_window:
            remaining = response.headers.get("X-RateLimit-Remaining", "")
            if remaining.isdigit() and int(remaining) <= 2:
                try:
                    reset = utc(response.headers["X-RateLimit-Reset"])
                    delay = (reset - now()).total_seconds() + 1
                except (ValueError, KeyError):
                    delay = self.quota_window
                if delay <= 0:
                    delay = self.quota_window
                self.resume_at = time.monotonic() + delay
        return response.json()


def window(run, platform, query, start, end, status, count):
    return dict(run_id=run, platform=platform, query=query, window_start_utc=iso(start),
                window_end_utc=iso(end), status=status, n_items="" if status == "failed" else count)


def post(platform, native_id, url, author, handle, created, observable, text):
    if not all((native_id, url, author)):
        raise ValueError("Incomplete post identity")
    return dict(post_id=f"{platform}:{native_id}", platform=platform, url=url,
                author_id=author, author_handle=handle or "", created_utc=iso(created),
                observable_utc=iso(observable), text_excerpt=text[:280],
                text_sha256=digest(text), _text=text)


def checkpoint(path, fetch):
    """One compressed private record per query. Interrupted writes never count as done.
    A cached failure is retried: a transient outage should not become a permanent gap."""
    if path.exists():
        with gzip.open(path, "rt", encoding="utf8") as f:
            data = json.load(f)
        if data.get("window", {}).get("status") != "failed":
            return data
    path.parent.mkdir(parents=True, exist_ok=True)
    reserve = int(os.environ.get("COURTSIDE_RESERVE_BYTES", "0"))
    if reserve and shutil.disk_usage(path.parent).free < reserve:
        raise SystemExit("Low disk space. Existing collection checkpoints are safe.")
    data = fetch()
    temp = path.with_suffix(".tmp")
    with gzip.open(temp, "wt", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False)
    temp.replace(path)
    return data


def table_path(root, table, platform, season, month):
    return Path(root) / table / platform / season / f"{month}.csv.gz"


def records(path, table):
    return contract.read(path, table).fillna("").to_dict("records")


def load_pair(path, table, window_path, platform):
    """A restored export and its window log must travel together."""
    if path.exists() != window_path.exists():
        raise ValueError(f"Restore both {path} and {window_path} before resuming")
    if not path.exists():
        return [], []
    windows = records(window_path, "collection_windows")
    rows = records(path, table)
    source = "venue" if table == "market_prices" else "platform"
    if any(r[source] != platform for r in rows) or any(w["platform"] != platform for w in windows):
        raise ValueError(f"Wrong source in {platform} shard")
    return rows, windows


def save(path, table, rows):
    """Validate the on-disk representation before replacing a shard."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp.gz")
    frame = pd.DataFrame(rows, columns=list(contract.SCHEMAS[table]))
    frame.to_csv(temp, index=False)
    contract.read(temp, table)
    temp.replace(path)


def log_failed_refresh(root, season, month, row):
    """Keep a failed attempt separate from the last usable pregame snapshot."""
    key = digest("|".join(row[k] for k in ("run_id", "query", "window_start_utc", "window_end_utc")))
    path = root / "collection_windows" / row["platform"] / season / "failed_refreshes"
    save(path / f"{month}-{key}.csv.gz", "collection_windows", [row])


def data_root():
    return Path(os.environ.get("COURTSIDE_DATA", Path(__file__).resolve().parents[2] / "data_private"))
