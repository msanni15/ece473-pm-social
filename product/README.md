# Courtside: when does NBA availability news reach prediction-market prices?

Courtside is a pre-game ledger for NBA prediction markets. For every change in a player's official status (e.g. *Questionable → Out*), it records:
- when the NBA's official injury report showed it;
- when the social platforms we monitor (Bluesky, Mastodon, Reddit) first carried it. "First seen" means first on these platforms, not first on the internet: X/Twitter is not collected (spec Amendment 01 §E, Amendment 02);
- how Polymarket's price and taker flow moved around those times;
- what that cost the liquidity providers whose quotes were still resting.

**Four modules** (static web app in `app/web/`):
- **Game Center:** each day's games, tip-off times and market-implied probabilities (Polymarket; Kalshi as a second venue), plus the pre-game developments known so far.
- **Game Intelligence:** the price chart with official-report and first-social markers, the Information Event Ledger, report clusters with links to their sources, and per-event market reactions.
- **Information Feed:** official changes and social report clusters in one stream, filterable by team, player, source, status and category. Repeats are grouped, and each cluster is labelled confirmed later, repeats official news, contradicted or unconfirmed.
- **Research Lab:** pre-registered tests, eligibility funnel, distributions, category comparisons, base rates, coverage, and the earlier study's findings. Exploratory and confirmatory results are kept apart.

**Replay:** on every page, "Replay as of" hides everything that was not yet public at that moment, so nothing from the future leaks.

It continues our ECE 473 research on Bluesky posts and Polymarket NBA prices. The earlier in-game, aggregate-count signal was too slow and too coarse, so the question moves to individual news events before the game, where the official report gives a precise clock to measure against. See the app's "What we learned" page and `docs/CRITIQUE.md`.

## Layout
| Path | What it is | Owner |
|---|---|---|
| `contract.py`, `CONTRACT.md` | data contract (schemas and rules) shared by both halves | both |
| `collectors/reference/` | ESPN games and roster spells, 2019-20 onwards | Alicia |
| `collectors/official/` | NBA injury-report PDFs: polite downloader, positional parser, upload-time backfill | Alicia |
| `collectors/market/` | Polymarket wallet-level trades, trade-derived prices, live order-book snapshots (Alicia); Kalshi one-minute candles (`kalshi.py`, Misimi) | both |
| `collectors/social/`, `social/` | Bluesky, Mastodon and Reddit collectors; player matching, status claims, repeat grouping | Misimi (`MISIMI_HANDOFF.md`) |
| `ledger/` | official status changes, categories, rotation-player minutes, social join (`social_join.py`: Misimi's clusters → official events) | Alicia |
| `stats/` | pre-registered analysis (frozen-spec lock), base rates | Alicia |
| `spec/` | pre-registration draft, dated amendments (`AMENDMENT_01_…`); freezing writes `FROZEN.txt` | both |
| `eval/` | data report, market quality, gold labels, parser spot-check, ablations, controlled user comparison (`user_study/`) | both |
| `app/` | `export_v1.py` (JSON API, freeze and privacy locks), `web/` (the app), `build_site.py` (privacy-gated deploy build) | Alicia |
| `docs/` | frontend–backend contract, competitors, critique | both |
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
python product/tools/import_shared.py ~/Downloads/courtside --copy          # Misimi's Drive uploads: checksum + contract
python product/eval/data_report.py                                         # coverage by season, source, category
python product/app/export_v1.py && python product/app/build_site.py         # JSON API, then app + data in app/dist/
python -m http.server -d product/app/dist 8000                              # open http://localhost:8000
python -m pytest product/tests && python product/tests/browser_check.py     # unit tests; real-browser check
```

**Deploy (static, any host):** `product/app/dist/` is self-contained. For Vercel, run `npx vercel deploy product/app/dist --prod`. Deploying publishes the exported data, so it needs Alicia's approval. `build_site.py` refuses to build if the data contains wallet addresses, author IDs, full post text, or confirmatory prices before the freeze.

**Running the confirmatory analysis:** `run_analysis.py --role confirmatory` refuses to run until the spec is frozen (`spec/FROZEN.txt` holds the spec's SHA-256 and the cutoff date). It also refuses a second run.

## Data rules
- **Never in git:** raw or collected data, post text, wallet addresses or credentials.
- **Committed instead:** `DATA_MANIFEST.csv`, with a hash for every data file. `python product/tools/data_manifest.py --check` verifies a copy against it.
- **No paid APIs, no X/Twitter, no evading rate limits.** Wallet data is shown only as aggregates.

## Status (Dec 18, 2026)
- **Built:** collectors, ledger, social join, analysis, app (four modules), deploy build and tests.
- **Spec:** draft plus Amendment 01 (approved Dec 18). Freezing and the single confirmatory run need Alicia's go-ahead.
- **Data imported:**
  - **Bluesky 2025-26:** 4 of 9 months (the other 5 files exceed the Drive connector's 10 MB limit and need a manual download).
  - **Kalshi:** 2025-26 and 2026-27.
  - **Bluesky 2024-25** (development) is still being collected by Misimi.
  - **Reddit:** added by Amendment 02; Misimi is collecting it (method and access basis to be logged).
- **Official reports:** 2025-26 is still downloading. The confirmatory run refuses to start while any confirmatory month lacks social posts.
- **Daily workflow:** written but inactive until the branch is merged and approved.
