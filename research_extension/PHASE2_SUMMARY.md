# Phase 2 summary: NBA experiments (development → validation)

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

**Full results:**
- `docs/14_phase2_results.md`
- `results/phase2/master_results.csv` (the master table, about 200 comparisons)
- `figures/phase2/`

**Proposed frozen holdout specification:** `config/final_holdout_spec_PROPOSED.json`. It is **not approved**, and no test game has been evaluated.

## Status of each analysis
| Analysis | Status | Main result (validation, 87 games) |
|---|---|---|
| Common post-level dataset (Task 2) | **Completed** | 97,124 relevance-retained posts × 86 fields; free rule-based classifiers (VADER + sports lexicon + regular expressions), fixed before modelling |
| Human-validation files (Task 1) | **Completed; labels pending** | `review/` (120 relevance posts) and `review/phase2/` (200 content/sentiment, 150 novel-event candidates, 200 authors); automated labels sealed separately |
| E1 Content | Completed, **exploratory: not supported** | M3 + CONTENT vs M3: +0.08%, +0.05%, +0.52% (1/5/15 min); no group improves |
| E3 Novelty | Unverified novelty completed, **not supported**; verified novelty **blocked** (human verification pending) | M3 + NOVEL vs M3: +0.00%, +0.00%, +0.13% |
| E4 Credibility | Completed, **not supported** (significantly worse at 1 min) | +0.08% [+0.02, +0.14], Holm p 0.024; 15-min probability-scale −0.17% is exploratory only |
| E5 Timing | Completed, **not supported** (significantly worse at 5 and 15 min) | +0.08%, +0.34%, +0.53%; correctly timed features ≈ time-shifted placebos |
| Trading extension | Completed, **not supported** | Volume +1.07%, trades +0.80%, volatility +0.02% (all n.s.); buying pressure +1.06% (significantly worse) |
| Combined and ablation | Completed | M2 + ALL vs M2: +0.31%, +0.99%, +2.09% (all significant); no group improves when added or dropped; CRED and AVAIL hurt the combined model |
| Event studies | Completed (unverified events) | No post-event price move beyond placebos; prices and sentiment move *before* posts |
| Experiments 2 and 6 | Assigned to Misimi | — |

## Bottom line
**Social features add nothing to these forecasts.** Across content, novelty, source credibility and timing, Bluesky features give no improvement in forecasting NBA prices or trading activity beyond market and game-state information. Adding them mostly adds noise:
- the damage grows with the number of features and the horizon;
- it shrinks with more training data.

**Social media follows the market.** Posting, sentiment and availability chatter tend to come *after* market moves. This matches the Phase 1 finding that the market prices game events within seconds.

## What Misimi can reuse for Experiments 2 and 6
**Frozen definitions:**
- `config/phase2_feature_spec.json` and `data/processed/social/feature_groups.json`: the group names, windows and signing.
- `code/build_social_posts.py`: the post classifier. It works on any post table with text and timestamps, after mapping columns (slug, side, uri, text, created_at, indexed_at, observable_at, author_did).

**Pipeline:**
- `code/phase2_features.py`: builds minute features from a post table.
- `code/phase2_experiments.py`: comparison definitions, Holm/BH families, placebo tests.
- `code/phase2_events.py`: event studies.

**For Reddit (Experiment 2):** use the same groups computed from Reddit comments, then compare M2 + Bluesky groups, M2 + Reddit groups, and M2 + both on identical rows. Not pushed yet; this Phase 2 code is local until you approve a push.
