# Social media and prediction markets · Experiment results

> **Integration note (Dec 15, 2026, Alicia Cheng, branch `final-research-integration`):**
> - Percentages in this document were converted to the project convention: **percentage change in forecasting error, negative = improvement**. That is minus the "gain" Misimi originally reported, with gain intervals [low, high] becoming [−high, −low].
> - Statements about the 202 NBA test games were updated.
> - One rounding correction: the omit-one-race range was stated as 2.11%–3.73%. The CSV (`politics_union_results.csv`, "except Texas" = 3.7247) gives 3.72.
> - Document links were renumbered: 14→16, 15→17, 16→18, 17→19.
> - Everything else is Misimi's original wording. The original is in commit `dce9bf4`; her result CSVs are unchanged in `results/misimi*/`, with standardized copies in `results/misimi_standardized/`.

**The evidence does not establish a forecasting advantage for political markets or for either social platform.** In the three-race Senate pilot, Bluesky increased one-hour forecast error in both searches. At 24 hours, broader coverage reduced RMSE 3.27% versus a weak fitted baseline, while error remained 38.25% above a no-change forecast. At six hours the model beat both benchmarks but failed a race-specificity check. On the NBA validation set, neither platform reliably improved on the market and game-state baseline. These experiments did not use the 202 NBA test games. **Update, Dec 15, 2026:** the 202 NBA test games have since been evaluated once, under the specification approved by Alicia, for the pre-specified Bluesky hypotheses (Experiments 1, 3, 4 and 5, trading and the combined model; `docs/15_final_holdout_results.md`). Experiments 2 and 6 were not evaluated on them.

[Professor review note](18_misimi_design_review.md) · [Additional benchmarks and controls](19_misimi_review_checks.md) · [Offline report](misimi_results.html) (original gain convention) · [Methods, controls and reproduction](16_misimi_methods.md) · [Decision log](../logs/experiment_log.md)

**Reading the tables.** Negative changes mean lower pooled log-odds RMSE (improvement). Each comparison uses identical rows. The performance tables include both models’ MAE and probability-scale errors. The analysis is exploratory.

## Experiment 6 · Senate markets

The full model adds activity, topic, tone, repetition, linked-source and timing proxies to a market and news baseline. The preselected 15-day pilot had **18,686 trades**. Training ended October 30 at 00:00 UTC. Evaluation ended November 4 at 00:00 UTC. October 20–November 3 covers the campaign and part of election day, excluding most US election returns.

| Contract | Trades | Hours traded / 360 | Initial posts | Combined posts | Lagged URL mentions |
|---|---:|---:|---:|---:|---:|
| Texas Democratic Yes | 8,991 | 359 | 4,642 | 10,987 | 380 |
| Michigan Democratic Yes | 7,008 | 341 | 4,106 | 22,418 | 994 |
| Alaska Peltola Yes | 2,687 | 284 | 3,757 | 10,854 | 490 |

The initial 12-hour search missed many records even below the API cap. Repeating the nine queries in shorter intervals recovered every initially retrieved URI and many additional ones. After timing, relevance and within-race deduplication, coverage rose from **12,505 to 44,259 race-post assignments**. A post can match several races. The broader search is a post-score sensitivity. Neither search is guaranteed exhaustive.

| Horizon | Train / evaluation rows | Baseline RMSE | Initial RMSE | Initial change in error | Combined RMSE | Combined change in error |
|---|---:|---:|---:|---:|---:|---:|
| **1 hour** | 702 / 360 | 0.071456 | 0.071772 | +0.442% | 0.071957 | +0.701% |
| 6 hours | 687 / 345 | 0.115660 | 0.117285 | +1.405% | 0.114349 | −1.134% |
| 24 hours | 633 / 291 | 0.206935 | 0.207099 | +0.079% | 0.200168 | −3.270% |

- **One hour.** All three races worsened with the broader search. The pooled MAE rose from 0.042485 to 0.043109. Probability RMSE rose from 0.012507 to 0.012607.
- **Six hours.** The broader-search change in error (−1.134%) becomes +0.216% (worse) when Michigan is omitted from evaluation.
- **24 hours.** Holding the price fixed yielded RMSE 0.144786, well below 0.200168 with social features. Against the fitted baseline, broader-search RMSE improved in Michigan (−4.06%) and Texas (−2.46%), while Alaska worsened (+0.77%). Omitting each race in turn left changes in error between −3.72% and −2.11%. Probability RMSE fell from 0.038341 to 0.037042. The reversal relative to the initial search matters more than the precision of these estimates.
- **Timing.** All 1,440 GDELT files were retrieved. Five publisher timestamps covered a poll story, an endorsement, debate coverage and two reports of one legal action. One timestamp was later than the model's lagged proxy. The underlying first release times remain unverified. Removing the news control from both models yielded broader-search changes in error of +0.96%, −0.83% and −3.47% at 1, 6 and 24 hours.
- **Inference.** There is one shared election, only three contracts and overlapping targets. No election-level confidence interval or category-level significance claim is warranted. These models forecast market prices.

[Initial estimates](../results/misimi/politics_results.csv) · [Combined estimates](../results/misimi/politics_union_results.csv) · [No-news check](../results/misimi/politics_union_no_news.csv) · [Search check](../results/misimi/search_check.csv) · [News checks](../results/misimi/event_checks.csv) · [Senate figure](../figures/misimi/politics.png)

### Comparing the same activity features

| Horizon | NBA validation | Senate initial | Senate combined |
|---|---:|---:|---:|
| 1 minute | +0.0316% | +0.0020% | +0.0085% |
| 5 minutes | +0.0404% | +0.0060% | +0.0782% |
| 15 minutes | +0.1598% | +0.0118% | +0.2072% |

The four shared activity features increased RMSE at all common horizons in both markets. Only 4,900 of 21,600 one-minute political evaluation rows had a current-minute trade. Restricting to those rows still yielded a 0.020% RMSE loss (+0.020% change in error) for the broader full model. Different liquidity, timing, baseline information and platform coverage limit comparisons. No comparable NBA 24-hour in-game target exists.

[Shared-horizon table and reconciliation](../results/misimi/common_horizons.csv) · [Traded origins](../results/misimi/traded_origins.csv) · [Comparison figure](../figures/misimi/common.png)

## Experiment 2 · Bluesky and Mastodon

**No reliable platform advantage emerged.** Reddit's [official research feed](https://support.reddithelp.com/hc/en-us/articles/49381918834964-Reddit-for-Researchers-Program) has a six-month delay. That excludes this NBA season at the time of analysis. The free fallback was one public Mastodon instance, with 1,844 deduplicated, unedited, non-boost posts across 38 hashtag timelines before game assignment. The results apply only to the platforms sampled.

**Reconstruction.** The standalone rebuild covered 149 eligible non-test games, 4,080 complete Bluesky query windows and 403,779 in-game trades. All 36,021 validation targets across three horizons exactly matched the archived Phase 1 forecasts. M2 predictions differed by at most 1.11 × 10⁻¹⁶. Rerunning the original M3 on re-collected posts produced slightly different predictions, with the largest absolute gaps of 0.0066, 0.0108 and 0.0502 log-odds. The reconstruction therefore preserves the market comparison while social coverage can differ.

| Split | Games | Qualifying Bluesky posts | Qualifying Mastodon posts | Minutes with both | Matched posts per platform |
|---|---:|---:|---:|---:|---:|
| Development | 62 | 5,158 | 41 | 27 | 27 |
| Validation | 87 | 8,648 | 83 | 56 | 58 |

Counts are in-game assignments before filtering future endpoints. Retain quiet games. Each platform uses the same post count, distinct author count, signed team imbalance and lag. The M2 baseline uses market history and observable game state. Estimates below are **percentage changes in RMSE (negative = improvement)** with pointwise paired game-bootstrap intervals. The last column is incremental to Bluesky.

| Minutes | Rows | M2 RMSE | Bluesky vs M2 | Mastodon vs M2 | Both vs Bluesky |
|---|---:|---:|---:|---:|---:|
| 1 | 12,529 | 0.258677 | +0.032 [−0.006, +0.071] | +0.022 [−0.007, +0.060] | +0.025 [−0.005, +0.065] |
| 5 | 12,181 | 0.575308 | +0.040 [−0.009, +0.091] | −0.001 [−0.016, +0.015] | −0.0002 [−0.017, +0.018] |
| 15 | 11,311 | 1.019430 | +0.160 [+0.046, +0.276] | −0.008 [−0.019, +0.003] | −0.008 [−0.019, +0.001] |

None of the nine planned contrasts passed Holm adjustment (minimum adjusted p = 0.0819). The pointwise 15-minute Bluesky interval suggests higher error, but it is unadjusted for the family. The three joint changes against M2 were +0.057%, +0.040% and +0.151%.

**Equal volume.** At one minute, the matched changes vs M2 were +0.017% for Bluesky, +0.027% for Mastodon and +0.020% for both. Quiet minutes dominate. The experiment cannot distinguish information quality from unequal coverage.

**Calendar check.** Development and validation dates overlap. Keeping only 31 October development games and 36 November validation games leaves 5,123 one-minute rows. One-minute changes were +0.012% for Bluesky and +0.003% for Mastodon. Adding Mastodon to Bluesky gave +0.003%. None passed Holm adjustment. The separate early 31/31 pilot used development games and older queries only. Its apparent one-minute Bluesky improvement (−0.071% change in error) did not persist in the larger reconstruction.

[Expanded results](../results/misimi/platform_expanded.csv) · [Calendar check](../results/misimi/platform_forward.csv) · [Initial pilot](../results/misimi/platform_dev.csv) · [Game coverage](../results/misimi/platform_expanded_coverage.csv) · [Platform figure](../figures/misimi/platforms_expanded.png)
