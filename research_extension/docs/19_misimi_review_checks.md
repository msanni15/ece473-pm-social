# Experiment review · What could explain the results?

> **Integration note (Dec 15, 2026, Alicia Cheng, branch `final-research-integration`):**
> - Percentages in this document were converted to the project convention: **percentage change in forecasting error, negative = improvement**. That is minus the "gain" Misimi originally reported, with gain intervals [low, high] becoming [−high, −low].
> - Statements about the 202 NBA test games were updated.
> - Document links were renumbered: 14→16, 15→17, 16→18, 17→19.
> - Everything else is Misimi's original wording. The original is in commit `dce9bf4`; her result CSVs are unchanged in `results/misimi*/`, with standardized copies in `results/misimi_standardized/`.

[One-page design note](18_misimi_design_review.md) · [Editable copy](ECE473_design_review.docx) (original wording) · [Original results and updated interpretation](17_misimi_results.md)

## Does the forecast beat the current price?

At the primary one-hour horizon, neither Senate model beat the current price. At 24 hours the fitted models performed much worse than the unchanged-price forecast. The 3.27% relative reduction reported for the broader search only recovers part of that gap. It cannot support a claim that a 24-hour social forecast is useful.

| Hours | Evaluation rows | Unchanged price RMSE | Market + news RMSE | With Bluesky RMSE | Change in error vs fitted baseline | Change in error vs unchanged price |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 360 | 0.068651 | 0.071456 | 0.071957 | +0.70% | +4.82% |
| 6 | 345 | 0.117683 | 0.115660 | 0.114349 | −1.13% | −2.83% |
| 24 | 291 | 0.144786 | 0.206935 | 0.200168 | −3.27% | +38.25% |

All entries above use the broader search and the original forecasts. RMSE is on log-odds changes. Negative changes mean lower error on the same rows. Six hours is the only horizon in this table where the social model beats both benchmarks. Its MAE still exceeds the no-change forecast by 0.73%. The initial search increased six-hour RMSE by 1.41% versus the fitted baseline. Treat the six-hour finding as a question for replication.

## Could shared political news or trading patterns explain the lift?

The extended controls include recent repricing in the other two races, the focal race's six-hour return and recent volatility. Same-hour means all trades strictly before the cutoff. We compare the full social model with this extended baseline. These variables proxy common shocks. They could also absorb information reaching several markets at once.

| Social feature assignment | 1 h | 6 h | 24 h |
|---|---:|---:|---:|
| Correct race, initial search | +0.35% | +1.34% | +1.53% |
| Correct race, broader search | +0.71% | −0.98% | −3.16% |
| Broader, five-minute delay | +0.65% | −1.03% | −3.09% |
| Broader, one post per author per hour | +0.81% | −1.08% | −3.67% |
| Broader, wrong race A | −0.15% | +0.11% | +1.35% |
| Broader, wrong race B | −0.20% | −1.37% | +0.72% |

Each permutation moves all social features together, preserves UTC time and uses the same assignment for training and evaluation. Wrong race A assigns Michigan posts to Alaska, Texas to Michigan and Alaska to Texas. B reverses that cycle. At six hours, one wrong pairing beats the true pairing. A shared news cycle, time trends or noise could account for the finding. A separate stale-post control uses prior-day features. On reduced but identical training rows, current posts beat stale ones by 1.13% at six hours and 5.01% at 24 hours in the broader search. These are diagnostics, not randomization p-values.

## Is there information beyond posting volume?

The reduced model uses extended controls, log posts, log distinct authors, directional imbalance and its lag, plus log posts in the preceding four hours. We add each content proxy alone and all four jointly. Topic, first-seen text and linked-source counts are divided by 1 + current posts. Tone is already normalized. This changes the original count specification to reduce mechanical correlation with volume.

| Change in error over activity and timing, broader search | 1 h | 6 h | 24 h |
|---|---:|---:|---:|
| Election-topic share | −0.053% | −0.468% | −0.227% |
| First-seen text share | −0.040% | +0.051% | +0.033% |
| Linked-source share | −0.011% | +0.007% | +0.047% |
| Candidate-directed tone proxy | −0.003% | +0.023% | +0.284% |
| All four | −0.104% | −0.460% | −0.094% |

The joint changes in the initial search were +0.085%, +0.207% and +1.280%. The change in sign makes a claim about message content premature. A first-seen string may repeat known information. A source link may criticize that source. The dictionaries do not reliably resolve sarcasm, targets or claim quality. A future analysis should blind-label a separate political sample, stratified by race and feature, and report agreement and error before treating these as validated constructs. The existing NBA relevance review answers a different question.

## Are 291 day-ahead forecasts 291 independent experiments?

No. The 24-hour targets at neighboring hours overlap for 23 hours. There are only three races on one election calendar. For each horizon h, split forecasts into h sets by their UTC start time modulo h so successive targets within a set do not overlap. Each 24-hour set contains only 12 or 15 race observations. Different sets still share outcomes. These checks are descriptive.

- Across 24 start offsets, the broader search beat the original fitted baseline in 22, with changes in error ranging from −5.29% to +0.48%. The initial search beat it in seven. These are not 24 independent votes.
- Across six offsets at six hours, the broader search beat the baseline in all six and the initial search in none.
- With daily refitting using only labels already observable at midnight UTC, the broader-search changes became +0.26%, −0.84% and −1.68%. Excluding targets ending after November 3 00:00 UTC gave +0.51%, −1.25% and −1.99%.

## Is Mastodon a useful comparison group?

Public hashtag coverage is too thin to rank platforms. At the one-minute horizon only 55 of 12,529 eligible validation rows (0.44%) had both sites active. They span 24 of 87 games and 18 distinct Mastodon authors. The earlier count of 56 includes a minute removed by endpoint filtering. After matching there are 57 paired post slots in these 55 rows. In training there are just 27 simultaneous minutes in 13 games.

Across 100 draws retaining equal counts within game-minute, neither site beat M2 at one minute. Median changes were +0.027% for Bluesky and +0.030% for Mastodon. In a separate check, we independently retained each Bluesky post with probability 41/5,158 (0.795%), learned from development only, then refit on each draw. One-minute changes ranged from −0.021% to +0.182%, with a median of +0.016%. The observed Mastodon estimate (+0.022%) fits inside this range. Sparsity is a plausible explanation. These ranges measure sensitivity to sampling, not uncertainty about a population effect.

## What evidence would change the conclusion?

Use future elections on multiple independent dates, a fixed retrieval rule with a prospective coverage audit, validated content labels, and a locked primary horizon. Require improvement over both no change and strong market-specific controls. Compare real and wrong-race features and keep all secondary analyses distinct. A market-category difference needs a predeclared comparison at common horizons with uncertainty clustered by independent events. For NBA, use the sealed sample only after both partners freeze specifications. **Update, Dec 15, 2026:** the 202 NBA test games have since been evaluated once, under the specification approved by Alicia, for the pre-specified Bluesky hypotheses (Experiments 1, 3, 4 and 5, trading and the combined model; `docs/15_final_holdout_results.md`). Experiments 2 and 6 were not evaluated on them. A confirmatory platform comparison would need a newly frozen plan, ideally on new games. A nonsignificant comparison does not establish equivalence. No result here identifies causal price impact or trading profit.

## Reproduction

These are post-score checks on existing samples. The [analysis plan](../register/misimi_review_checks.md) documents decisions made after the original results and before the extra fits. Run the original [reproduction steps](14_misimi_methods.md) through pilot_checks.py using the reconstruction. Then run the following from research_extension before regenerating the HTML report.

```sh
../.venv/bin/python code/review_senate.py
../.venv/bin/python code/review_platforms.py
../.venv/bin/python -m pytest -q code/test_review.py code/test_misimi.py code/test_rx_framework.py
../.venv/bin/python code/pilot_report.py
```

[Benchmarks and daily fits](../results/misimi_review/senate_horizons.csv) · [Controls and content](../results/misimi_review/senate_controls.csv) · [Start offsets](../results/misimi_review/senate_offsets.csv) · [Platform coverage](../results/misimi_review/nba_support.csv) · [Sampling results](../results/misimi_review/nba_sensitivity.csv) · [All draws](../results/misimi_review/nba_draws.csv)

Search labels initial and union denote original and combined retrieval. In senate_controls, fixed comparisons use identical fit rows within a horizon and news configuration. The stale comparison removes an additional day of history for both models. Extended controls require six completed moves, so the earliest training row differs from the original baseline. Quantities labeled gain in the CSVs compare each model with the reference shown on that row (positive = better); this document and `results/misimi_standardized/` report the negated change in error. The original news availability concern remains. Both news settings are in the controls table.
