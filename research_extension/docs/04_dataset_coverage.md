# Expanded dataset and game-level coverage

**Season:** NBA 2026-27, local dates **Oct 20 – Dec 13, 2026**.

**Universe:** every closed NBA single-game event on Polymarket (Gamma `tag=nba`) in that range. That is **368 candidates over 52 dates**, and every candidate passed the market rule (E1).

**Eligibility:** the rules in `config/phase1_config.json` were frozen before collection.

**Files:**
- per-game details: `data/processed/expanded/games_eligibility.csv`;
- summary: `results/phase1/dataset/coverage_by_split.csv`.

## Eligibility funnel
| | Development | Validation | Test | Total |
|---|---:|---:|---:|---:|
| Candidates | 66 | 94 | 208 | **368** |
| Collected | 66 | 94 | 207 | 367 |
| E2 ESPN play-by-play | 66 | 94 | 207 | 367 |
| E3 trades (≥ 80% of in-game minutes with a trade) | 62 | 87 | 202 | 351 |
| E4 Bluesky (no failed query window) | 66 | 94 | 207 | 367 |
| **Eligible (market and social)** | **62** | **87** | **202** | **351** |
| Pre-registered core-110 test games eligible | — | — | 107 of 110 | |
| Date range | Oct 21 – Nov 10 | Oct 20 – Nov 10 | Nov 11 – Dec 13 | |

**Why 17 games are ineligible:**
- **16 fail E3 (thin trading).** Only 52–80% of their in-game minutes contain a trade. Four of them are **original development games**: `nba-chi-bos-2026-10-30`, `nba-chi-nyk-2026-11-04`, `nba-bos-cha-2026-11-06` and `nba-bkn-dal-2026-11-08`. In the original study, their gaps were filled by the now-retired CLOB price series.
  - **The rule wasn't changed after seeing this.** The benchmarks report a sensitivity check that includes these games.
- **1 fails E2:** `nba-tor-sas-2026-12-03` is a duplicate Polymarket listing ($49 volume) of the game played on Dec 2, which is collected and eligible.
- **None is excluded for low posting activity, outcome or forecasting performance.**

## Coverage of eligible games
| | Development | Validation | Test | Total |
|---|---:|---:|---:|---:|
| In-game minutes | 8,849 | 12,616 | 28,094 | 49,559 |
| In-game trades | 163,524 | 240,255 | 491,559 | 895,338 |
| Median share of in-game minutes with a trade | 98.6% | 97.8% | 98.6% | |
| Median in-game volume (USDC per minute) | 3,005 | 3,286 | 3,132 | |
| ESPN scoring plays | 7,208 | 10,587 | 23,538 | 41,333 |
| Bluesky posts retrieved (all queries) | 28,608 | 45,119 | 89,778 | 163,505 |
| Posts retained by the relevance rule | 17,161 | 25,343 | 54,620 | 97,124 |
| Retained posts observable in-game | 8,703 | 13,037 | 24,959 | 46,699 |
| Median in-game retained posts per minute (both teams) | 0.86 | 0.88 | 0.81 | |
| Bluesky query windows | 1,698 | 2,382 | 5,496 | 9,576 |
| Failed windows / windows still full at 1 minute | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Final price on the side of ESPN's official winner | 100% | 100% | 100% | 100% |
| ESPN play-by-play flags (see below) | 1 | 6 | 7 | 14 |

**Teams:** all 30 teams appear, with 18–26 eligible games each.

## Genuinely low activity vs incomplete collection
- **Collection is complete:** no query window failed, and no window was still full at one-minute resolution. Every window's status and post count are recorded (`bluesky_windows_std.parquet`).
- **Re-collection is stable:** for the original 66 games, re-running the identical query weeks later recovered 98% of the originally collected posts (`results/phase1/query_validation/query_validation_summary.json`).
- **So low counts are real.** Low in-game post counts under the standardised queries reflect genuinely low activity, as far as Bluesky search exposes it. They are not caused by failed requests.
- **Caveat:** Bluesky search may not index every post, so a zero means "none found by search".

## ESPN data-quality flags (all games, no forecasting)
`code/espn_consistency_audit.py` → `results/phase1/dataset/espn_consistency_audit.csv`
- **Winners:** ESPN's official winner matches Polymarket's resolution in **all 367 collected games**.
- **Final scores:** in 15 games, the play-by-play's final score differs from ESPN's official final, usually by 1–3 points (scoring corrections not carried into the play feed).
- **Timing:** in `nba-mem-gsw-2026-10-23`, a first-quarter replay-review entry is timestamped at the end of the game. That extends the game's window by about 12 minutes and puts a stale 34–33 score into the final minute.
- **Out-of-order plays:** 295 games contain at least one play logged more than 60 seconds out of sequence, mostly replay reviews. A late-logged play is used only from its logged time, which is conservative and creates no look-ahead.
- **Handling:** the frozen manifest is unchanged. Benchmarks report a sensitivity check excluding the 14 flagged eligible games. **Recommended Phase 2 fix:** define the game end from ESPN's "End of Game" play in sequence order, and take the final score from the ESPN header.

## What is collected per game (for Phase 2)
- **Polymarket:**
  - every trade, timestamped to the second, with side, size, price, token and transaction hash;
  - minute prices (last trade, VWAP, median of the last 5);
  - volume, trade count, net signed flow, and buy-home / sell-home pressure;
  - market and token ids;
  - v2 5-minute reference prices.
- **ESPN:** every play with wall-clock time, period, clock, text, scoring flag, points, scoring side, score and ESPN win probability.
- **Bluesky:**
  - full post text, created and indexed times, and the observable time;
  - post and author identifiers, handle and display name (as of retrieval), and author account creation time;
  - reply parent and root, quoted post, embed type, link domain, media, languages, hashtags and mentions;
  - which queries found the post, both-team flags, and the relevance flag;
  - retrospective engagement counts, flagged as never usable as predictors.
  - **Repost timing cannot be observed through search.**
