# Courtside data contract (v1.1.0)

This is the agreement between the two halves of the build: Alicia (official and market layers, ledger, statistics, app) and Misimi (social layer, Kalshi). The source of truth is [`contract.py`](contract.py). This page explains it. A file enters the ledger only if `contract.validate(df, table)` returns no errors.

## Rules that apply to every table
- **Format:** UTF-8 CSV (`.csv` or `.csv.gz`) with a header row and one table per file. Read files with `contract.read(path, table)`.
- **Times:** every `*_utc` column is ISO-8601 UTC with an explicit offset, e.g. `2025-11-03T23:12:05Z`. Naive times are rejected.
- **`game_id`:** `nba-{away}-{home}-{YYYY-MM-DD}`. Team keys are the lower-case keys in `src/pmsocial/config.py` (`TEAMS`), and the date is the local game date. This is the same form as Polymarket NBA slugs, e.g. `nba-bos-orl-2025-11-01`.
- **`player_id`:** `espn:<ESPN athlete id>`, taken from `players.csv`.
- **Missing is not zero.** A window you failed to collect is recorded as `status=failed` with an empty `n_items`, never as 0 posts. This was the central data lesson of the in-game research.
- **Empty cell** means unknown or not applicable. Multi-valued cells are pipe-separated.
- **No new columns** without updating `contract.py`, the fixtures and this page in one commit, and bumping `CONTRACT_VERSION`.

## Where files go (never in git)
`$COURTSIDE_DATA/{table}/{source}/{season}/{shard}.csv.gz`

- `COURTSIDE_DATA` defaults to `product/data_private/`, which git ignores.
- Example: `social_posts/bluesky/2025-26/2025-11.csv.gz`.
- Raw API responses go in `$COURTSIDE_DATA/raw/...`.
- Exchange files through the shared Google Drive folder.

## Tables
| Table | Owner | One row is | Key |
|---|---|---|---|
| `games` | Alicia | one NBA game, with its Polymarket condition and Kalshi event | `game_id` |
| `players` | Alicia | one roster spell (player × team × date range) | `player_id, team, valid_from` |
| `official_events` | Alicia | one change in a player's status between consecutive official injury reports | `event_id` |
| `social_posts` | Misimi | one post found by one query (the same post may appear under two queries) | `post_id, query` |
| `collection_windows` | both | one query window that was searched, with its outcome | `run_id, platform, query, window_start_utc` |
| `market_prices` | Alicia (Polymarket), Misimi (Kalshi) | one price observation for P(`outcome_team` wins) | `venue, market_id, outcome_team, ts_utc, source` |
| `trades` | Alicia (Polymarket) | one taker trade | `venue, market_id, tx_hash, token_id, side, size, price, ts_utc` |

## Columns that need care
**`social_posts`**
- **`observable_utc`** is the earliest time we can show the post was public. Every lead-time calculation uses it.
  - **Bluesky:** `indexedAt`, not the author-set `createdAt`, which can be backdated.
  - **Reddit:** `created_utc`.
  - **Mastodon:** `created_at`.
- **`text_excerpt`** is at most 280 characters. Full text stays in private raw files; the app shows only a link and an excerpt.
- **`relevance_rule`** names the rule version, e.g. `rx_relevance@2370b48+player_v1`, so every label can be reproduced.
- **`availability_claim`**: what the post says about a player's status. One of `out | doubtful | questionable | probable | available | not_listed | none`, using the same vocabulary as the official report.
- **`near_duplicate` / `duplicate_of`**: an almost identical post (char-3-5-gram TF-IDF cosine ≥ 0.85 within 30 minutes; same rule as `build_social_posts.novelty`).
- **`cluster_id`**: posts carrying the same piece of news (same player and same claim).

**`official_events`**
- **`is_initial_listing`** is `true` when the row comes from the team's first report for that game. That is a listing, not a status change, so the news-event analyses treat it separately. Added in 1.1.0.

**`market_prices`**
- `price` is always P(`outcome_team` wins), in [0, 1].
- Kalshi prices in cents are divided by 100.

**`trades.wallet`**
- The public Polymarket proxy wallet.
- It is kept in private data. Published outputs show only aggregates (e.g. wallet-size buckets).

## Test
```
python -m pytest product/tests
```
The fixtures in `product/fixtures/` are synthetic: made-up players, `example.invalid` URLs. Use them to build before real data exists.
