# Data dictionary: expanded Phase 1 dataset

All files are in `research_extension/data/processed/expanded/`, unless noted. Times are UTC. Every analysis key is `slug` (`nba-<away>-<home>-<YYYY-MM-DD>`), plus `minute` where the data is per minute.

**Scripts that produce these files** (run from the repository root):
- `research_extension/code/collect_expanded.py`: downloads data and caches per game; incremental.
- `research_extension/code/build_dataset.py`: combines the games, applies eligibility and writes the split manifest.

**Environment:** Python 3.11 with `research_extension/requirements.txt` (pinned versions). The fixed random seed is 473.

## `games_eligibility.csv`: one row per candidate game
| Column | Meaning |
|---|---|
| `slug`, `game_date_local`, `home`, `away`, `game_start_utc` | Identifiers from Polymarket Gamma; the scheduled tip comes from the moneyline market's `gameStartTime` |
| `listed_volume_usd` | Polymarket's listed lifetime market volume, as of discovery (retrospective) |
| `market_exclusion` | Reason the market failed rule E1 (empty means it passed) |
| `collected`, `failure_stage`, `failure_reason` | Collection status; failures are recorded, never dropped |
| `tip_utc`, `final_play_utc` | First and last ESPN play with a timestamp; these define the exact in-game boundaries |
| `final_score`, `home_win` | From ESPN |
| `share_plays_with_wallclock`, `espn_inside_window` | ESPN checks (rule E2) |
| `in_game_minutes`, `in_game_price_observed_share`, `n_trades_in_game`, `volume_usd_in_game` | Market coverage (rule E3) |
| `trades_wrong_market`, `trades_unknown_asset` | Trade identity checks; must be 0 |
| `final_price_home`, `final_price_agrees_with_winner` | Last in-game trade price, checked against the actual result |
| `bsky_windows`, `bsky_failed_windows`, `bsky_truncated_windows` | Bluesky query-window status counts (rule E4) |
| `posts_all`, `posts_retained`, `ingame_posts_retained_home/away`, `ingame_unique_authors_retained` | Bluesky coverage |
| `E1_market` … `E4_bluesky`, `eligible_market`, `eligible_social` | Frozen eligibility flags (`config/phase1_config.json`) |
| `split`, `core110_preregistered_test` | Frozen split assignment |

## `split_manifest.csv` / `split_manifest.json`
- **Contents:** game, date, split (`development` / `validation` / `test`), the core-110 flag, and eligibility.
- **Frozen:** the JSON records the CSV's SHA-256 hash and the split rule.

## `market_minute.parquet`: one row per game-minute on a 330-minute grid
The grid runs from 2 hours before the scheduled tip to 3.5 hours after it. Row `minute` covers the interval [minute, minute + 1).

| Column | Meaning |
|---|---|
| `p_last` | Last trade price in the minute, as the home-win probability (NaN if no trade) |
| `p_home` | **Primary price:** `p_last`, with the previous trade carried forward |
| `price_observed`, `price_source` | Whether the minute had a trade (`trades`) or a carried-forward price (`ffill`) |
| `logit_p` | log(p/(1−p)) with p clipped to [0.01, 0.99] |
| `p_vwap` | Volume-weighted average trade price in the minute. For sensitivity only: as a target it lags scoring plays and creates spurious predictability. |
| `p_med5` | Median of the minute's last 5 trades: a bounce-resistant alternative |
| `n_trades`, `volume_usd` | Number of taker trades; USDC notional (size × price) |
| `flow_home` | Net signed USDC: buying home or selling away is positive |
| `buy_home_usd`, `sell_home_usd` | The two sides of `flow_home` (buying / selling pressure) |
| `score_home`, `score_away`, `score_diff`, `sec_remaining`, `espn_wp_home` | ESPN game state after the minute's last play (0–0, full game left, and missing WP before the first play) |
| `pts_home`, `pts_away` | Points scored within the minute |
| `in_game` | The end of the minute is after the first play and no later than the final play |

## `events.parquet`: ESPN play-by-play
`slug`, `espn_event_id`, `play_id`, `ts` (wall-clock, to the second), `period`, `clock`, `text`, `scoring_play`, `points`, `scoring_side`, `score_home`, `score_away`, `espn_wp_home`, `sec_remaining`.

## `trades.parquet`: Polymarket v2 trades
`slug`, `ts` (to the second), `token_side` (home/away), `side` (taker BUY/SELL), `size`, `price` (token price), `price_home`, `usd`, `flow_home`, `conditionId`, `asset` (token id), `transactionHash`.

## `bluesky_posts_std.parquet`: post level, standardized queries
**One row per (slug, side, uri).** A post returned for both teams appears once per side, flagged `both_teams`.

| Column | Meaning |
|---|---|
| `side`, `team`, `opponent` | Which team's queries returned the post |
| `qtypes`, `queries` | Every query type and string that returned it (`Q_full`, `Q_nick`, `Q_alias`) |
| `uri`, `cid` | Post identifiers |
| `text` | Full post text |
| `created_at` | Client-reported creation time; can be wrong or ahead of indexing |
| `indexed_at` | When Bluesky indexed the post |
| `observable_at` | **max(`created_at`, `indexed_at`):** the primary, conservative availability time |
| `sort_at` | min(`created_at`, `indexed_at`): the original study's rule, kept for comparison |
| `author_did`, `handle`, `display_name` | Author identifiers. The handle and display name are **as of retrieval** and could differ from game time. |
| `author_created_at` | Account creation time; observable before the post |
| `is_reply`, `reply_parent_uri`, `reply_root_uri` | Reply structure |
| `is_quote`, `quoted_uri`, `embed_type` | Quote posts and embed type |
| `has_link`, `link_domain`, `has_media` | Links (external embed or link facet) and media |
| `langs`, `hashtags`, `mention_dids` | Declared languages, hashtag facets and mention facets |
| `retro_like_count`, `retro_repost_count`, `retro_reply_count`, `retro_quote_count` | Engagement **at retrieval, days or weeks later**. Retrospective only: never a predictor. |
| `retrieved_at` | When the window was downloaded |
| `retained` | Passes the uniform relevance rule (`code/rx_relevance.py`) |
| `kw_injury` | Matches the original injury-keyword pattern |
| `tip_utc`, `final_play_utc` | Game boundaries, for convenience |

**Repost information.** Search returns posts, not reposts, so the timing of individual reposts cannot be observed historically. Only the retrospective repost count is available.

## `bluesky_windows_std.parquet`: query-window status
`slug`, `side`, `team`, `qtype`, `query`, `since`, `until`, `status` (`ok`, or the lower-bound status for a window still full at one minute, or `failed`), `n` (posts returned).
- **Failed windows** mean the minutes they cover are missing, never zero.
- **Raw payloads** are in `research_extension/data/raw/expanded/bluesky/` (one JSON per window).

## `ref_prices_v2.parquet`: reference only
`slug`, `ts`, `p_ref_home`, `resolution_s` (300). These come from Polymarket data-api v2 prices-history and are used only to validate the trade prices.

## Raw caches (`research_extension/data/raw/expanded/`)
- `gamma_events.json.gz`: the discovery response.
- `polymarket/trades_v2_*.json`: full trade histories.
- `espn/`: scoreboard and summary JSON.
- `polymarket_v2_prices/`: reference prices.
- `bluesky/`: raw search payloads.
- `request_logs/api_requests.jsonl`: every HTTP request, with status and item count.

Original project caches were copied in, not moved. The original folders are unchanged.
