# Phase 1 completion report

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

**Date:** December 14, 2026. **Scope:** corrections, data expansion and a frozen framework. **None of the five Phase 2 experiments has been started**, and no forecasting result has been computed on any test game.

## 1. What Phase 1 established
1. **The original results reproduce exactly.** All published forecasting numbers, the 66-game scoring analysis and the human review reproduce, and 47 of 47 tests pass.
2. **The Bluesky null result is robust to every correction.** Corrected search queries (about 9× more posts for half the teams), observable-time post timestamps and trade-only prices move the Bluesky increment from −0.07% to **+0.10% [−0.03%, +0.26%]** on the original 34 test games (exploratory). Better data did not reveal a signal.
3. **The "market + game beats no change" result needs a qualifier.**
   - It holds for RMSE (−2.2%) but is **reversed for MAE (+8.4% worse)**, and it is not significant on the probability scale.
   - It comes mainly from the market moving toward **ESPN's win probability**, not from price momentum or bid-ask bounce.
   - It is weaker in thinly traded games.
4. **The Polymarket blocker is resolved.** Polymarket retired its CLOB price-history endpoint (HTTP 410). Minute prices are now built from trades for every game, and checked against the original prices and Polymarket's own 5-minute series.
5. **The expanded dataset is collected.** It covers the 2026-27 season to Dec 13, every Polymarket NBA game market, with full post-level Bluesky data: 351 eligible games. The split manifest is frozen (see §3).
6. **New-game benchmarks agree.** On the 87 validation games:
   - market + game state beats no change by 2.2% (RMSE, 1 minute);
   - the original Bluesky activity features never help, and with the primary post definition they slightly hurt (see §4).
7. **Power:** at 202 test games, the smallest detectable Bluesky improvement is about 0.08% at 1 minute (0.07% at 250). the smallest detectable Bluesky improvement is about 0.07% at 1 minute. A larger sample narrows intervals but does not make tiny effects practically meaningful. Experiments on rare events (injuries, novel announcements) depend on the number of **verified** events, not games.

## 2. Deliverables
See [`README.md`](README.md). All 11 deliverables are in `docs/`, `config/`, `results/phase1/`, `figures/phase1/` and `data/processed/expanded/`.

## 3. Dataset and split
**Sample:** **368 candidate games** (every Polymarket NBA game market from Oct 20 to Dec 13, 2026) → **367 collected** → **351 eligible** under the rules frozen before collection.

| Split (frozen, `split_manifest.csv` SHA-256 `d7bb4199…`) | Eligible / candidates | Dates | Use so far |
|---|---|---|---|
| Development: the original 66 | 62 / 66 | Oct 21 – Nov 10 | Fitting; exploratory |
| Validation: other games through Nov 10 | 87 / 94 | Oct 20 – Nov 10 | Benchmarks evaluated once |
| Test: all games from Nov 11 | 202 / 208 (107 of the pre-registered core 110) | Nov 11 – Dec 13 | **Untouched** (quality checks only) |

- **Ineligible games:**
  - 16 fail the frozen trade-coverage rule (fewer than 80% of in-game minutes with a trade), including 4 original games;
  - 1 is a duplicate Polymarket listing.
- **Coverage of the eligible games:**
  - 49,559 in-game minutes, 895,338 trades and 41,333 scoring plays;
  - 163,505 Bluesky posts with full post-level metadata (97,124 relevance-retained; 46,699 observable during play);
  - zero failed query windows;
  - the final price is on the side of ESPN's official winner in every eligible game.
- **The proposed 66 / 84 / 250 split isn't feasible**, because only 208 games exist after Nov 10. The recommended allocation is the frozen **62 / 87 / 202**. Reaching 250 test games would mean extending the test period past Dec 13 with the same rules.
- **ESPN data quality:** 14 eligible games have play-by-play inconsistencies, flagged and handled as a sensitivity check.

Details: `docs/04_dataset_coverage.md`.

## 4. Benchmarks (development → validation)
**Design:** trained on the 62 development games and evaluated once on the 87 validation games, using the corrected data, ridge regression and whole-game bootstrap intervals.

| RMSE % change [95% CI] | 1 min | 5 min | 15 min |
|---|---|---|---|
| M2 market + game vs M0 no change | **−2.17 [−2.95, −1.29]** (MAE +4.5%) | −1.97 [−2.99, −0.98] | −0.72 [−3.12, +1.40] |
| M3 vs M2: original Bluesky features added | **+0.05 [+0.01, +0.11]** | **+0.32 [+0.09, +0.56]** | **+1.23 [+0.43, +2.11]** |
| M3 vs M2 with all retrieved posts (sensitivity) | +0.06 [−0.06, +0.19] | −0.02 [−0.14, +0.09] | +0.04 [−0.11, +0.20] |

- **Market + game model:** it replicates on new games for RMSE at 1 and 5 minutes, and loses on MAE.
- **Original Bluesky features:** they never improve forecasts. With the primary, relevance-filtered features they are slightly but significantly **worse** (Holm p 0.040 / 0.017 / 0.017). With unfiltered posts they are neutral.
- **Interpretation:** this points to estimation noise, not information. The noise shrinks as training data grows: +0.24% → +0.14% → +0.05% at 1 minute with 8 / 31 / 62 training games.
- **For Phase 2:** feature groups must be added parsimoniously.

Details: `docs/09_benchmarks.md`.

## 5. Remaining limitations
1. **Social data quality.**
   - The relevance rule has about 84% precision but discards roughly a third of relevant nickname-only posts. These estimates come from 120 posts labelled by Claude (AI-assisted), and **a team member should verify those labels.**
   - Author handles and display names are as of retrieval, not game time.
   - Repost timing can't be observed historically.
2. **No order books.** Prices are last trades; no bid/ask spread or midpoint is available.
3. **Selection.** The frozen rule requiring 80% of minutes to have a trade excludes thinly traded games, including 4 of the original 66. A sensitivity check including them is reported. Conclusions apply mainly to liquid markets.
4. **Dependence.** There are 30 teams, so each team appears in many games. Dates are shared. The whole-game bootstrap does not model team-level dependence.
5. **Timestamps.** ESPN times appear to lag events by a few seconds. Bluesky post times are user-supplied and indexing times can lag. Everything is minute-resolution.
6. **Exploratory labels.** Everything on the original 66 games is exploratory. The validation split has now been used once for the benchmarks.
7. **The test split is smaller than planned:** 202 eligible games, not 250, because only 208 markets exist after Nov 10.
8. **ESPN play-by-play errors.** In 4% of games the play-by-play final score differs from ESPN's official final, and one game has a mis-timestamped end. These are flagged, not corrected. Phase 2 should take the game end and final score from ESPN's sequence order and header.
9. **Prediction, not causation.** Nothing here identifies causal effects or trading profits.

## 6. Blockers and decisions needed from the team
| Item | Status | Needed |
|---|---|---|
| Second platform (Experiment 2) | Blocked | Reddit API credentials, which are free but need a registered app, **or** approval of paid X API costs |
| Relevance-rule labels | 120 AI-labelled posts | Alicia or Misimi to verify `results/phase1/query_validation/review_sample_labels.csv` |
| Verified information events (Experiments 3–5) | Not started | An agreed event definition and a human-verified event list (injury, lineup, novel news) |
| Test-split size | 202 eligible vs 250 proposed | Accept the frozen 62 / 87 / 202 allocation, or extend the test period as the season continues |
| Final paper (due Dec 15) | — | Decide which Phase 1 corrections go into the paper. Recommended: the robustness of the null, and the RMSE vs MAE qualifier. |
