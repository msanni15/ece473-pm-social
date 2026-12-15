# Common experimental framework (frozen for Phase 2)

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

**Source of truth:** the machine-readable configuration is `config/phase1_config.json`. Its SHA-256 hash is recorded in `logs/experiment_log.md`.
- It was written **before** the expanded data was collected and before any evaluation outside the original 66 games.
- This page summarises it, and records the one place where the data forced a deviation from the proposed design: the size of the test sample.

## Fixed choices
| Element | Choice |
|---|---|
| Unit | Game-minute during play. The end of minute t must be after ESPN's first play and no later than its final play. |
| Price | End-of-minute last trade, as the home-win probability. Minutes without a trade carry the previous price, flagged. Logit clipped to [0.01, 0.99]. |
| Primary target | Next-minute change in home-win log-odds |
| Horizons | 1, 5 and 15 minutes. Targets never cross the final play. |
| Benchmarks | **M0** no change. **M1** market (5 lagged log-odds changes, log trades, log volume, signed flow and its lag). **M2** = M1 + game state (score margin, time-scaled margin, points just scored and lag, time left, ESPN win probability minus market). **M3** = M2 + original Bluesky activity (log counts, abnormal attention, imbalance and lag, injury-keyword counts). |
| Phase 2 rule | Each experiment adds **one feature group** to M2 (and, where relevant, M3). The model, rows, split, metric and inference stay unchanged. The primary comparison is always "M2 + group" vs M2 on identical rows. |
| Estimator | Ridge, α = 1 (the original setting, untuned), with scaling fitted on training data only. OLS as a sensitivity. If a Phase 2 experiment needs tuning, it is done on the validation split only. |
| Post timing | `observable_at` = max(created, indexed). A post counts in minute t only if it was observable by the end of t. |
| Bluesky data | Standardised queries (std1). The uniform relevance rule gives the primary features; "all retrieved posts" is a sensitivity. Engagement counts are retrospective and never used as predictors. |
| Primary metric | Out-of-sample pooled RMSE. **MAE** is always reported alongside. |
| Inference | Paired whole-game bootstrap of the % change, 10,000 draws, seed 473. Date-cluster bootstrap as a sensitivity. Game-level sign-flip randomisation p-values. |
| Multiple testing | Holm correction within each experiment's declared family. Benjamini–Hochberg for exploratory screens of many feature variants, labelled as such. |
| Robustness (pre-specified) | MAE; excluding prices outside 5–95%; excluding minutes at the clip; winsorised target (training 0.5/99.5% quantiles); probability scale; game stage; liquidity tertile; OLS. |

## Reusable functions (`code/rx_framework.py`)
| Function | Purpose |
|---|---|
| `build_panel`, `model_rows` | Features and targets on the minute grid; identical rows for every model being compared |
| `fit_predict`, `predict_models` | Training-only scaling, ridge or OLS |
| `compare` | Paired comparison: RMSE/MAE levels and % changes, game and date bootstrap intervals, sign-flip p-values, games improved |
| `bootstrap_change`, `signflip_p` | Cluster bootstrap and randomisation inference |
| `holm`, `benjamini_hochberg` | Multiple-testing corrections |
| `mde` | Minimum detectable effect from a bootstrap standard error |
| `placebo_shift`, `placebo_test` | Within-game circular block shifts (≥ 30 minutes) of social features, applied to training and test data; correctly timed vs placebo distribution |
| `matched_controls` | Coarsened exact matching of event minutes to control minutes (for example by score margin, time left, recent scoring, volatility, volume and probability bins) |
| `ablation` | Add-one / drop-one feature-group ablation |

## Split: proposed vs feasible
| Split | Proposed | Rule (frozen) | Available |
|---|---:|---|---|
| Development | 66 | The original 66 games | **62** eligible (4 fail the frozen trade-coverage rule) |
| Validation | 84 | Every other eligible game dated on or before Nov 10 | **87** eligible (of 94) |
| Test | 250 | Every eligible game dated on or after Nov 11; the 110 frozen first-four-per-date games flagged as the pre-registered core | **202** eligible (of 208); 107 of the core 110 |

**The 250-game test sample isn't feasible yet.**
- **Why:** Polymarket listed 368 NBA game markets from Oct 20 to Dec 13, and only 208 of them fall after Nov 10.
- **Recommended allocation:** keep the frozen date rule, **62 / 87 / 202**, frozen in `split_manifest.csv` (SHA-256 `d7bb4199…`). This keeps the validation and test splits in strict chronological order, and keeps the never-evaluated 110 inside the test split.
- **To approach 250 test games:** extend the test period with games after Dec 13, applying the same rules as the season continues. That is impossible before the Dec 15 deadline.
- **Power:** with 202 test games, the minimum detectable Bluesky improvement is about 0.08% at 1 minute, against 0.07% at 250 (`10_power_assessment.md`).
- **Validation timing:** validation games share dates with development games (Oct 20–Nov 10). That is acceptable for model selection, but means validation and development are not separated in time.

## Status of each split in Phase 1
| Split | Phase 1 use |
|---|---|
| Development (66) | Fitting; already examined repeatedly. Exploratory. |
| Validation | Benchmarks M0–M3 evaluated **once**, with the frozen specification (`09_benchmarks.md`). Future tuning may use it. |
| Test | Collected and quality-checked only. **No model has been fitted on or scored against test outcomes.** |
