"""The app export must never leak confirmatory outcomes before the freeze, wallet addresses, author IDs or
full post text. Runs export.py on a synthetic COURTSIDE_DATA (no network, no real data)."""
import importlib
import json
import sys
from pathlib import Path

import pandas as pd

P = Path(__file__).resolve().parents[1]
for sub in ("app", "", "stats", "ledger", "collectors/official", "collectors/reference"):
    sys.path.insert(0, str(P / sub))
sys.path.insert(0, str(P.parent / "src"))


def _setup(tmp: Path, season: str):
    gid = "nba-uta-det-2025-01-10" if season == "2024-25" else "nba-uta-det-2026-01-10"
    day = gid[-10:]
    (tmp / "reference").mkdir(parents=True)
    pd.DataFrame([{"game_id": gid, "season": season, "game_date_local": day, "away": "uta", "home": "det",
                   "tipoff_utc": f"{day}T23:59:00Z", "phase": "regular", "espn_event_id": "1",
                   "polymarket_condition_id": "0xc", "kalshi_event_ticker": None}]).to_csv(tmp / "reference/games.csv", index=False)
    pd.DataFrame([{"player_id": "espn:1", "name": "Killian Hayes", "name_normalized": "killian hayes", "aliases": None,
                   "team": "det", "valid_from": "2024-10-01", "valid_to": None}]).to_csv(tmp / "reference/players.csv", index=False)
    (tmp / "official_events").mkdir()
    pd.DataFrame([{"event_id": "e0", "game_id": gid, "player_id": "espn:1", "player_name_raw": "Hayes, Killian", "team": "det",
                   "status_before": "not_listed", "status_after": "questionable", "reason_raw": "x",
                   "report_ts_utc": f"{day}T17:30:00Z", "source_url": "u", "is_initial_listing": True},
                  {"event_id": "e1", "game_id": gid, "player_id": "espn:1", "player_name_raw": "Hayes, Killian", "team": "det",
                   "status_before": "questionable", "status_after": "out", "reason_raw": "x",
                   "report_ts_utc": f"{day}T18:30:00Z", "source_url": "u", "is_initial_listing": False}]
                 ).to_csv(tmp / "official_events/official_events.csv.gz", index=False, compression="gzip")
    (tmp / "market_prices/polymarket").mkdir(parents=True)
    pd.DataFrame({"venue": "polymarket", "game_id": gid, "market_id": "0xc", "outcome_team": "det",
                  "ts_utc": [f"{day}T17:20:00Z", f"{day}T18:20:00Z", f"{day}T18:55:00Z"], "price": [0.6, 0.55, 0.5],
                  "bid": None, "ask": None, "volume": 1, "source": "trade"}).to_csv(tmp / "market_prices/polymarket/x.csv.gz", index=False, compression="gzip")
    (tmp / "trades/polymarket").mkdir(parents=True)
    pd.DataFrame({"venue": "polymarket", "game_id": gid, "market_id": "0xc", "token_id": "t", "outcome_team": "det",
                  "ts_utc": [f"{day}T18:00:00Z"], "side": "SELL", "price": 0.56, "size": 5000,
                  "wallet": "0xSECRETWALLET", "tx_hash": "0xtx"}).to_csv(tmp / "trades/polymarket/x.csv.gz", index=False, compression="gzip")
    (tmp / "social_posts").mkdir()
    pd.DataFrame([{"post_id": "bluesky:1", "platform": "bluesky", "url": "https://bsky.app/x", "author_id": "did:plc:SECRETAUTHOR",
                   "author_handle": "h", "created_utc": f"{day}T18:00:00Z", "observable_utc": f"{day}T18:01:00Z",
                   "retrieved_utc": f"{day}T23:00:00Z", "text_excerpt": "Hayes out tonight", "text_sha256": "a", "query": "q",
                   "query_type": "player", "game_id": gid, "team": "det", "player_ids": "espn:1", "relevance_pass": True,
                   "relevance_rule": "r", "availability_claim": "out", "claim_player_id": "espn:1", "near_duplicate": False,
                   "duplicate_of": None, "cluster_id": "c", "run_id": "r"}]).to_csv(tmp / "social_posts/x.csv.gz", index=False, compression="gzip")
    return gid


def _export(tmp, monkeypatch, frozen: bool):
    monkeypatch.setenv("COURTSIDE_DATA", str(tmp / "data"))
    import export
    importlib.reload(export)
    monkeypatch.setattr(export, "SITE", tmp / "site")
    monkeypatch.setattr(export, "FROZEN", frozen)
    export.main()
    site = tmp / "site" / "data"
    return {n: json.loads((site / f"{n}.json").read_text()) for n in ("events", "games", "posts")}, site


def _all_text(site: Path) -> str:
    return " ".join(f.read_text() for f in site.rglob("*.json"))


def test_confirmatory_outcomes_hidden_before_freeze(tmp_path, monkeypatch):
    gid = _setup(tmp_path / "data", "2025-26")
    out, site = _export(tmp_path, monkeypatch, frozen=False)
    ch = [e for e in out["events"] if not e["initial"]][0]
    assert ch["locked"] and "post" not in ch and "pre" not in ch and "flow_before_report" not in ch
    assert not (site / "games" / f"{gid}.json").exists()          # no price path either
    assert out["games"][0].get("p_home_last") is not None          # the live board still gets the latest price


def test_confirmatory_outcomes_shown_after_freeze(tmp_path, monkeypatch):
    _setup(tmp_path / "data", "2025-26")
    out, _ = _export(tmp_path, monkeypatch, frozen=True)
    ch = [e for e in out["events"] if not e["initial"]][0]
    assert not ch["locked"] and abs(ch["post"] - 0.05) < 1e-9


def test_development_season_always_open(tmp_path, monkeypatch):
    _setup(tmp_path / "data", "2024-25")
    out, _ = _export(tmp_path, monkeypatch, frozen=False)
    ch = [e for e in out["events"] if not e["initial"]][0]
    assert not ch["locked"] and "post" in ch


def test_no_private_identifiers_or_full_text(tmp_path, monkeypatch):
    _setup(tmp_path / "data", "2024-25")
    _, site = _export(tmp_path, monkeypatch, frozen=True)
    text = _all_text(site)
    assert "0xSECRETWALLET" not in text and "SECRETAUTHOR" not in text and "0xtx" not in text
