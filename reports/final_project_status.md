# Final-project technical status — November 30, 2026

## Scope now implemented

This project now studies both predictive directions: whether Bluesky attention
adds information about market prices/trading, and whether market activity adds
information about subsequent Bluesky attention. It includes **66 NBA games**,
with an initial eight-game pilot, 24-game chronological extension, and 34-game
November replication. The full fixed windows contain 21,780 game-minute rows,
9,477 inclusively flagged game-time minutes, 9,971 post-side rows (8,491 distinct
game/post pairs), and 7,692 ESPN scoring plays. Model eligibility is stricter than
these inventory counts because of exact final-play boundaries, lags, and targets.

Technical development is complete, subject to final team review. The original
pilot and the historical forecasting outputs are retained.

## Completed technical work

- Public-source collection, caching, and identity checks for all 66 games.
- A design committed before scoring each later test stage.
- Initial forward tests trained on eight games and evaluated on 24 later games.
- A broader replication trained on 32 earlier games and evaluated on 34 later
  games selected as up to four per available day, November 1–10. This spans nine
  dates; the available candidate metadata had no November 3 games and only two
  on November 5. Selection did not depend on forecasting performance or posting.
- Price, trading-volume, and reverse-attention experiments, with persistence and
  feature-appropriate baselines; training-only scaling and fixed ridge/OLS models.
- All predictions, per-game errors, pooled and equal-game metrics, and game/date
  bootstrap sensitivity intervals saved for review.
- Timestamp-confirmed forward sensitivity, explicit exact-final-play filtering,
  and preserved pre-correction results from the first extension.
- Reverse-direction social-history/game-state baseline and separate price-only
  and broader trading-feature increments.
- Injury-source/context checks and figures for two preidentified candidate posts.
- A 66-game scoring reaction analysis with 7,451 eligible plays and pointwise
  whole-game bootstrap intervals.
- Joint review of 100 pilot-game posts by Misimi Sanni and Alicia Cheng. The reviewers
  classified 73 as relevant, 26 as irrelevant, and one as unclear.
- Forty-seven tests pass in Python 3.14.4.

## Evidence artifacts for the authors

| Question | Dataset/model output | Figure |
|---|---|---|
| Do social features improve prices or volume? | `data/processed/final_replication/heldout_comparisons.csv` | `figures/fig_final_social_replication.png` |
| Do market features improve posting forecasts? | `data/processed/final_replication/reverse_attention_comparisons.csv` | `figures/fig_final_reverse_replication.png` |
| What happened in the earlier extension? | `data/processed/final_social/heldout_comparisons.csv` and `reverse_attention_comparisons.csv` | `fig_final_social_holdout.png`, `fig_final_reverse_attention.png` |
| Are injury matches genuine new information? | `data/processed/final_social/injury_source_checks.csv` and `injury_case_contexts.csv` | `fig_final_injury_case_contexts.png` |
| How often did pilot-sample posts contain potentially relevant information? | [Joint review results](social_validation_handoff.md) | `figures/fig_social_review_relevance.png`, `figures/fig_social_review_information_types.png` |
| How do trade prices move around recorded scoring timestamps? | [66-game scoring handoff](scoring_reaction_66_handoff.md) | `figures/fig_scoring_66_reaction.png` |

### Numerical checks: November replication, ridge

These are evidence tables, not final-paper findings prose. Negative RMSE changes
mean improvement. The interval column resamples whole games; date-cluster results
are saved separately and should also be inspected. Repeated-team dependence and
multiple endpoints remain limitations.

| Target | Comparison | Pooled RMSE change (%) | Game-bootstrap interval (%) | Games improved |
|---|---|---:|---|---:|
| Next-minute signed price | Market/game state vs no change | −2.584 | [−4.086, −0.962] | 25/34 |
| Next-minute signed price | Add all original social features | −0.073 | [−0.349, +0.189] | 19/34 |
| Next-minute signed price | Add counts only | −0.101 | [−0.232, +0.022] | 21/34 |
| Next-five-minute log volume | Market/game state vs persistence | −14.828 | [−17.247, −12.437] | 34/34 |
| Next-five-minute log volume | Add all original social features | +0.348 | [−0.326, +0.977] | 21/34 |
| Next-five-minute log volume | Add counts only | +0.005 | [−0.215, +0.196] | 15/34 |
| Next-five-minute log posting | Posting history/game state vs persistence | −16.566 | [−18.935, −13.762] | 33/34 |
| Next-five-minute log posting | Add price movements | −0.188 | [−0.572, +0.215] | 20/34 |
| Next-five-minute log posting | Add price and trading features | −0.405 | [−1.176, +0.495] | 21/34 |

The eight-game pilot's baseline comparison should not be generalized as "nothing
beats no change" across the final dataset. Nor does a price-error improvement
establish executable trading profit: last-trade prices contain spread effects,
and no historical order-book/cost backtest has been implemented. Authors should
write their own interpretation of the full evidence rather than reuse the
pilot's conclusions unchanged.

## Final team review

The validation sample describes joint human judgement on posts from the eight
pilot games. The review provides no independent reviewer-agreement estimate or
test of whether individual posts improve forecasts. The older injury case checks
provide context, with uncertain first-publication timing and one uncorroborated
symptom report. The scoring event study is descriptive and is aligned to ESPN
feed timestamps. The final paper, slides, and submission remain the authors’
work.
