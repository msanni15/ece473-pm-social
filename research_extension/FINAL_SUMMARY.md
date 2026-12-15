# Final summary: Polymarket NBA prices × Bluesky (research extension)

**Design:**
- **Training:** fit once on 149 development and validation games (Oct 20 – Nov 10, 2026).
- **Test:** evaluated once on 202 later, untouched games (Nov 11 – Dec 13, 2026).
- **Specification:** frozen before the test (`config/final_holdout_spec_APPROVED.json`).

**Other documents:**
- **Full results, tables, figures and limitations:** [`docs/15_final_holdout_results.md`](docs/15_final_holdout_results.md).
- **Every file and the open human tasks:** [`FINAL_HANDOVER.md`](FINAL_HANDOVER.md).

## Question
During live NBA games, do public Bluesky posts help forecast the next 1, 5 or 15 minutes of Polymarket prices, or of trading activity, beyond what the market and the game state already show?

## Answer

**Prices: no.**

| | 1 min | 5 min | 15 min |
|---|---|---|---|
| Market + game state vs "no change" (baseline works) | **−1.34%** | **−1.62%** | **−2.51%** |
| + original Bluesky activity | ≈ 0 | ≈ 0 | +0.09% (worse) |
| + content (sentiment, predictions, injuries, …) | +0.05% (worse) | ≈ 0 | +0.34% (worse) |
| + novelty (automated) | ≈ 0 | ≈ 0 | ≈ 0 |
| + source credibility (automated) | ≈ 0 | ≈ 0 | +0.17% (worse) |
| + timing / decay | +0.03% (worse) | ≈ 0 | ≈ 0 |
| + all 45 social features | +0.10% (worse) | ≈ 0 | +0.65% (worse) |

**How to read the table:**
- Each cell is the change in forecast error (RMSE of the log-odds change); negative = better.
- "≈ 0" means the 95% interval lies entirely within ±0.5%, so any effect is negligible.
- "worse" means Holm p < 0.05 and the interval is above 0.

**What holds and what doesn't:**
- No Bluesky feature set improves price forecasts in any primary or secondary test comparison, or in any sensitivity:
  - the pre-registered core-110 games;
  - excluding ESPN-flagged games;
  - OLS;
  - all retrieved posts.
- Validation and test agree in direction for 16 of 19 primary comparisons.

**Trading: one small, fragile volatility result.**
- **The result:** adding Bluesky activity and content improves forecasts of 5-minute price volatility by 0.43% [0.16, 0.70], Holm p = 0.014.
- **Evidence for it:**
  - correctly timed features beat all 200 time-shifted placebos;
  - the result holds in every sensitivity.
- **Evidence against it:**
  - it was not seen in validation (+0.02%);
  - its point estimate is below the 0.5% practical threshold;
  - it loses significance once games sharing a team are allowed to be correlated (Holm p 0.12–0.18).
- **Treat it as a lead to replicate**, not as an established effect.
- **Other trading targets:** no effect on volume, trade count or buying pressure.

**Exploratory credible-source injury signal: not confirmed.** The 1-minute move after automated "credible availability" posts was +0.049 log-odds [−0.004, +0.106], placebo p = 0.055. That is the same point estimate as in development, but it fails the pre-specified test.

## What this means
- At minute resolution, Polymarket's NBA game markets already reflect what public Bluesky posts contain.
- Scoring plays move the price within seconds (Phase 1). Bluesky posts follow the game rather than leading the price.

## Main limitations
- Last-trade minute prices; no order books.
- One-minute resolution.
- One sparse platform.
- Content, novelty, credibility and author-role features are **automated and not human-verified**. The streamlined validation package is `review/human_validation/`; annotation files are shared privately.
- One part of one season.
- Linear models only.
- Holm correction only within each hypothesis.

Full list: section 8 of `docs/15`.

## Not covered here
- **Experiments 2 and 6 (Misimi):** covered in [`MASTER_RESEARCH_SUMMARY.md`](MASTER_RESEARCH_SUMMARY.md), which summarizes all six experiments.
  - Experiment 2 is a cross-platform comparison: Bluesky vs Mastodon, validation only. Reddit was unavailable.
  - Experiment 6 is a descriptive political-markets pilot.
- Human verification of the automated labels is outstanding (`review/VALIDATION_STATUS.md`).
