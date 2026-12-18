# Courtside: when does NBA availability news reach prediction-market prices?

Courtside is a pre-game ledger for NBA prediction markets. For every change in a player's official status (e.g. *Questionable → Out*), it records:
- when the NBA's official injury report showed it;
- when free social platforms (Bluesky, Reddit, Mastodon) first reported it;
- how Polymarket's price and taker flow moved around those times;
- what that cost the liquidity providers whose quotes were still resting.

It continues our ECE 473 research on Bluesky posts and Polymarket NBA prices. The earlier in-game, aggregate-count signal was too slow and too coarse, so the question moves to individual news events before the game, where the official report gives a precise clock to measure against. See the app's "What we learned" page and `docs/CRITIQUE.md`.

## Layout
| Path | What it is | Owner |
|---|---|---|
| `contract.py`, `CONTRACT.md` | data contract (schemas and rules) shared by both halves | both |
| `collectors/reference/` | ESPN games and roster spells, 2019-20 onwards | Alicia |
| `collectors/official/` | NBA injury-report PDFs: polite downloader, positional parser, upload-time backfill | Alicia |
| `collectors/market/` | Polymarket wallet-level trades, trade-derived prices, live order-book snapshots | Alicia |
| `collectors/social/`, `social/` | Bluesky, Reddit, Mastodon, Kalshi; matching, claims, de-duplication | Misimi (`MISIMI_HANDOFF.md`) |
| `ledger/` | official status changes, rotation-player minutes | Alicia |
| `stats/` | pre-registered analysis (frozen-spec lock), base rates | Alicia |
| `spec/` | pre-registration draft (freeze writes `FROZEN.txt`) | both |
| `eval/` | gold labels, parser spot-check, ablations, stand-in-user protocol | both |
| `app/` | static site plus export (freeze lock and privacy lock) | Alicia |
| `tools/` | data manifest, parser cross-check | Alicia |
| `DEVLOG.md` | what was done, found and changed, including mistakes | both |

## Running it
**Setup:** Python 3.11+, then `pip install -r requirements.txt -r product/requirements.txt`. Data goes in `product/data_private/` (git-ignored), or `$COURTSIDE_DATA`.

```
python product/collectors/reference/espn_reference.py --seasons 2024-25 2025-26 2026-27
python product/collectors/official/injury_download.py --seasons 2024-25      # polite: ~1 request / 3 s
python product/collectors/market/polymarket_collect.py --seasons 2024-25
python product/ledger/official_events.py
python product/stats/run_analysis.py --role development                     # exploratory, 2024-25
python product/stats/base_rates.py
python product/app/export.py && python -m http.server -d product/app/site 8000
python -m pytest product/tests
```

**Running the confirmatory analysis:** `run_analysis.py --role confirmatory` refuses to run until the spec is frozen (`spec/FROZEN.txt` holds the spec's SHA-256 and the cutoff date). It also refuses a second run.

## Data rules
- **Never in git:** raw or collected data, post text, wallet addresses or credentials.
- **Committed instead:** `DATA_MANIFEST.csv`, with a hash for every data file. `python product/tools/data_manifest.py --check` verifies a copy against it.
- **No paid APIs, no X/Twitter, no evading rate limits.** Wallet data is shown only as aggregates.

## Status (Dec 17, 2026)
- **Collectors, ledger, analysis, app and tests:** built (37 tests passing, plus a headless app smoke test with a replay-leak check).
- **Collection:** running.
- **Spec:** draft; freezing needs Alicia's approval.
- **Social layer:** in progress (Misimi).
- **Daily workflow:** written but inactive until the branch is merged and approved.
