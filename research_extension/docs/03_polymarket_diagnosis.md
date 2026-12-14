# Polymarket price-collection failure: diagnosis and resolution

**Status: resolved.** Minute prices are now built from timestamped trades for every game, old and new. Polymarket's own 5-minute price series is kept as an independent reference check.

## What failed
- **The run:** the first fresh-holdout collection ran on Dec 14, 2026 (`code/collect_fresh_holdout.py`, log in `logs/collect_fresh_holdout.log`).
- **The symptom:** every one of the 110 selected games failed at the same step, with "price history failed for token …". The process then stopped with "No complete games collected". (The earlier note said "8 of 9" because only the first nine games had been checked at that point.)
- **What the request log shows** (`data/raw/fresh_holdout/request_logs/api_requests.jsonl`):

| Item | Value |
|---|---|
| Endpoint | `https://clob.polymarket.com/prices-history` |
| Parameters | `market=<outcome token id>`, `startTs`, `endTs` (6-hour chunks), `fidelity=1` |
| Requests | 436 (109 games × 4 retry attempts) |
| Response | HTTP **410 Gone** on every attempt |
| Body | `{"error":"CLOB price history has been retired","migration":"https://data-api.polymarket.com/v2/prices-history"}` |

## Diagnosis
I tested each possible cause directly on Dec 14, 2026.

| Possible cause | Test | Result |
|---|---|---|
| Wrong token or market id | Same request with a token from a November game that collected successfully in November | Same 410 response. The ids are not the problem. |
| Parameters, chunk size or time range | `fidelity` 1 and 60; `interval=max`; `interval=1d` | 410 every time |
| Rate limiting | The response is 410, not 429, and identical for single requests | Not a rate limit |
| **Endpoint retired** | Error message and `migration` link | **Confirmed.** Polymarket retired the endpoint for all markets. This mirrors the November retirement of the v1 trades API. |

### The replacement endpoint
`data-api.polymarket.com/v2/prices-history` takes `token_id`, plus either `start`/`end` (Unix seconds), `interval` or `as_of`, plus `bucket_seconds`, `limit` and `cursor`.
- `bucket_seconds` must be **between 60 and 86,400**.
- For **closed NBA markets**, 60-second buckets return **zero points**, for both old (Nov 1) and new (Nov 11) games. 300-second buckets return data, as do 3,600-second buckets.
- `interval=1d/6h/1h` returns nothing for closed markets.

**Conclusion:** Polymarket's own 1-minute price history for closed games can no longer be retrieved. The finest available is 5 minutes.

## Resolution
1. **Why trade-based prices are enough.** The study's primary price was always the **last trade of each minute**, taken from the trades API, which still works. The CLOB series was only a fallback for minutes with no trade, about 1% of in-game minutes in the original 66 games.
2. **The same rule for every game.** `code/collect_expanded.py` builds each minute's price from trades only. A minute without a trade carries the previous trade price forward and is flagged `price_observed = false`. Old games are rebuilt with the same rule, so the original and new games are measured identically.
3. **Reference check.** The v2 300-second series is downloaded for every game (`ref_prices_v2.parquet`). It is used only to validate the trade-based prices, never as a feature or target.
4. **No fabricated prices.** There is no interpolation and no CLOB substitute. Minutes before a game's first trade remain missing.
5. **Incremental collection.** Trade and ESPN downloads from the failed run (109 games) and from the original study were copied, not moved, into the new cache and reused. The per-game outputs and Bluesky windows are cached, so a rerun only fetches what's missing. Every request is logged.

## Verification
| Check | Result |
|---|---|
| Original game `nba-bos-orl-2026-11-01`: trade-only price vs the original study's minute price | Identical in all 261 minutes with a trade. In the 69 minutes without one (mostly pregame), they differ by at most 0.005. Volume and score are identical. |
| All 66 original games, forecasting results | Using trade-only prices changes the market + game model's gain from −2.219% to −2.208%, and the Bluesky effect from −0.054% to −0.055% (`results/phase1/corrections/variant_comparisons.csv`). |
| v2 300-second reference vs trade prices (4 test games, 26–29 in-game buckets each) | The bucket price matches the last trade at or before the bucket's start: median absolute difference 0.005, with 76–96% of buckets within 1 cent. |
| Final prices vs actual winners | Checked for every collected game (`final_price_agrees_with_winner` in `games_eligibility.csv`). |

## Remaining limitations
- **No order books.** Historical order books and bid/ask quotes are unavailable, so no midpoint or spread can be built. Last-trade prices include bid-ask bounce. Phase 1 checked how much this matters (`02_original_vs_corrected_results.md`).
- **Coarse reference series.** The v2 reference is at 5-minute resolution, so it cannot check prices within a single minute.
- **Retired endpoint.** The original pipeline's `fetch_price_history` (`src/pmsocial/polymarket.py`) now fails for any game not already cached. The original repository should not be rerun from scratch without this change.
