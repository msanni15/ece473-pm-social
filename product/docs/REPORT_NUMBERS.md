# Report numbers: every figure the report cites, with its source

For Alicia and Misimi, who write the report. A lookup table, not prose. Copied from `REPORT_STATUS.md` (commit 2949acb) and the results files it names. Confirmatory columns are filled from the single run (finished Dec 18, 09:30 ET; `results/confirmatory/summary.json`, spec SHA-256 ebc64ac0…, cutoff 2026-12-17). If a number here and in a results file disagree, the results file wins: fix this sheet.

**Labels:** **C** = confirmatory (pre-registered, frozen spec, run once); **E** = exploratory (development 2024-25, or §7 analyses in any season); **D** = descriptive or technical (no hypothesis test).

## 1. Primary question: how efficiently Polymarket prices injury news (H1, H2)

| # | Quantity | Development 2024-25 (E) | Confirmatory, main (C) | Confirmatory, without the 202 holdout games (sensitivity) | Source |
|---|---|---|---|---|---|
| 1 | Eligible change events | 1,867 (from 18,414 official-event rows, 174 game days) | 2,070 (from 23,734 official-event rows, 233 game days) | 1,806 with a post-report move (H1 n) | `results/<role>/summary.json` → eligibility |
| 2 | H1: move in 30 min after the report | +0.40 pts [0.28, 0.53], n = 1,836, n_eff = 1,370, Holm p < 0.001 | +0.61 pts [0.50, 0.72], n = 2,064, n_eff = 1,698, Holm p < 0.001 | +0.55 pts [0.43, 0.67], n = 1,806, p < 0.001 (unadjusted) | summary.json |
| 3 | H1 label (spec §5) | significant; inside ±1 pt (small) | significant; inside ±1 pt (small) | significant; inside ±1 pt | spec §5 line 125 |
| 4 | H2: move before the report | +0.62 pts [0.47, 0.80], n = 1,822, n_eff = 1,128, Holm p < 0.001 | +0.46 pts [0.35, 0.60], n = 2,066, n_eff = 1,907, Holm p < 0.001 | +0.48 pts [0.35, 0.63], n = 1,807, p < 0.001 (unadjusted) | summary.json |
| 5 | H2 label | significant; inside ±1 pt | significant; inside ±1 pt | significant; inside ±1 pt | spec §5 |
| 6 | H1/H2 sensitivities (upload time, 10-min VWAP, game clustering, isolated, without earlier holdout) | H1 0.32–0.44; H2 0.54–0.63; every CI excludes 0 | H1 0.53–0.71; H2 0.37–0.46; every CI excludes 0 (upload time, 10-min VWAP, game clustering, isolated, one per report-team-direction) | rows 2 and 4 of this column | summary.json |
| 7 | Placebo: report 3 h earlier | H1 +0.07 [−0.01, 0.17]; H2 −0.02 [−0.08, 0.05] | H1 +0.01 [−0.04, 0.06]; H2 +0.06 [+0.01, +0.13] (one-sided p = 0.022, unadjusted: small but its CI excludes 0; disclose) | – | summary.json |
| 8 | Placebo: same team, no-change day | H1 −0.05 [−0.16, 0.06]; H2 −0.15 [−0.43, 0.05] | H1 +0.00 [−0.05, 0.05]; H2 +0.03 [−0.05, 0.10] | – | summary.json |

Note: checked. H1 and H2 one-sided p = 1/10,001, the floor of the 10,000-draw bootstrap (spec §5), so Holm = 3/10,001 ≈ 0.0003. Written as "p < 0.001", not an exact value. The same holds for every confirmatory p < 0.001 (H1, H2, H3).

## Confirmatory vs development: differences to report as found
- **H3:** no meaningful effect in development (−0.17, p = 0.069); significant in the confirmatory run (−0.65 [−0.86, −0.45], Holm p < 0.001). The confirmatory result is the test; development was exploratory.
- **Before vs after the report:** not distinguishable in the confirmatory seasons: pre − post = −0.15 pts [−0.32, +0.03] (exploratory horizon), so don't say "more after". In development it was +0.22 [0.00, 0.44], a CI that touches 0, so "more before" is weak there too. Report both moves (H1, H2) and this contrast, not a ranking.
- **Taker after the report:** not worth it in development (−0.13 pts after half the spread); in the confirmatory seasons +0.11 pts, before fees and an upper bound (row 10).
- **Social-first share:** 35% in development, 17% confirmatory; more events have a post (75% vs 58%), but most posts come after the report. Social-first leads are the same size (median 29–30 min).
- **Placebo:** the 3 h-earlier placebo for H2 is +0.06 [+0.01, +0.13] (unadjusted p = 0.022): small, but its CI excludes 0. Report it.

## 2. Economic significance (statistical ≠ economic)

| # | Quantity | Development (E) | Confirmatory (E, §7) | Source |
|---|---|---|---|---|
| 9 | Effective spread, median | 1.0 pt (one tick), 852 games; Roll 1.71 pts | 1.0 pt spread (half spread 0.50 pt, median, 978 games); Roll 0.99 pts. From `confirmatory/summary.json` → economic: `spread.py` is development-only by design | `results/<role>/spread_economics.json` |
| 10 | Taker acting on the official report | −0.13 pts average before fees (upper bound) | +0.11 pts average after half the spread, before fees: economically significant for a taker (upper bound, no fees) | spread_economics.json |
| 11 | Pre-report move minus half the spread | +0.12 pts (0.62 − 0.50) | −0.04 pts (0.46 − 0.50): not significant for a taker | derived from rows 4 and 9 |
| 12 | Bid-ask bounce check | bounce-robust post move 0.438 vs 0.403 pts | not run: `spread.py` refuses confirmatory seasons by design | summary.json |
| 13 | LP loss per event (§7 definition) | mean $78, median −$7.88, positive in 36%, 1,843 events | mean $173, median −$24.34, positive in 34%, 2,066 events | summary.json |
| 14 | LP loss, de-duplicated total (disclosed extra) | $75.9k over 1,499 distinct trade windows (vs $143.5k summed over events) | $260.5k over 1,803 distinct trade windows (vs $357.3k summed over events) | summary.json |

The 36% in row 13 is the same quantity as ablation A6 (row 31). Cite it once.

## 3. Explanatory question: advance social reporting (H3, H3b)

| # | Quantity | Development (E) | Confirmatory, main (C) | Without the 202 holdout games | Source |
|---|---|---|---|---|---|
| 15 | H3 sample | 1,867 events, all complete Bluesky + Reddit coverage; 646 social-first | 2,070 events, all complete Bluesky + Reddit coverage (0 excluded); 345 social-first (344 with a post-report move) | not in the output | summary.json |
| 16 | H3: post-report move, social-first − other | −0.17 pts [−0.38, +0.05]; 641 vs 1,195; Holm p = 0.069 | −0.65 pts [−0.86, −0.45]; 344 vs 1,720; Holm p < 0.001 | −0.61 pts [−0.81, −0.41], p < 0.001 (unadjusted) | summary.json |
| 17 | H3 label (spec §5: not significant and 90% CI inside ±1 pt → "no meaningful effect"; otherwise "inconclusive") | no meaningful effect (±1 pt) | significant (Holm p < 0.001): social-first events have less left to move at the report. CI also inside ±1 pt | same direction, significant | spec §5 line 125, §6 rule 4 |
| 18 | H3 power (recomputed once, before the run) | n = 1,836 → MDE 0.35 pts | n = 2,070 → MDE 0.33 pts (D) | | `results/h3_power_recompute.json` |
| 19 | H3 sensitivities (unadjusted, E) | 10-min VWAP −0.26 (p = 0.007); isolated −0.30 (p = 0.005); upload time −0.16 (p = 0.076); game clustering −0.17 (p = 0.064); one per report-team-direction −0.16 (p = 0.069) | 10-min VWAP −0.60; isolated −0.71; upload time −0.65; game clustering −0.65; one per report-team-direction −0.62; incomplete coverage as not social-first −0.65. All p < 0.001 (unadjusted) | – | summary.json |
| 20 | H3b: pre-report share, social-first − other (secondary, outside Holm) | +12.6 points [2.0, 23.1], n = 804 (events with a total move ≥ 1 tick) | +40.4 points [28.9, 51.8], n = 864 | +41.3 points [29.0, 54.0], n = 736 | summary.json |
| 21 | Social-first share; median social lead | 35%; 17 min | 16.7% (345 of 2,070). Median lead over events with any post −1.3 min (75% of events have a post, most after the report); among social-first events 29.3 min (development: 29.8) | – | summary.json |
| 22 | Figure 2 (event path) | social-first n = 539, other n = 1,032 with a full path | not made: the figure script is development-only | – | `results/figures/fig2_event_path.csv` (use Misimi's final rerun) |
| 23 | Figure: Poeltl case | Bluesky "out" 41 min before the report; price 19–20% before, 18% after | | | `fig_poeltl_case.csv`, hand-verified |

## 4. Social-layer accuracy (D)

| # | Quantity | Value | Source |
|---|---|---|---|
| 24 | Gold sample | 150 claim posts (75 Bluesky + 75 Reddit, 2024-25), both authors labelled independently | `eval/gold_scores.json` |
| 25 | Agreement | relevant 98.0% (κ 0.81); claim 88.0% (κ 0.83); 19 disputed, excluded | gold_scores.json |
| 26 | Pipeline claim accuracy | 91.8% [85.3, 97.2]; Bluesky 91.8%, Reddit 92.1% | gold_scores.json |
| 27 | Relevance precision | Bluesky 100%; Reddit 90% [81, 96] | gold_scores.json |
| 28 | Scope | precision among claim posts only, not recall | `eval/LABELLING_RULES.md` |

## 5. Ablations (development, D)

| # | Ablation | Value | Source |
|---|---|---|---|
| 29 | A1 no repeat grouping | 9,162 claim posts → 4,572 distinct items (2.0 alerts per item) | `eval/ablations.json` |
| 30 | A2 no player queries | team queries find 40% of claimed player-games | ablations.json |
| 31 | A3 no social layer | 646 social-first events lose a median 30 min of warning (704 h total) | ablations.json |
| 32 | A4 no relevance filter | 532,541 collected → 281,766 relevant (53%) | ablations.json |
| 33 | A5 no market layer | 1.7% of events have no usable price move | ablations.json |
| 34 | A6 no wallet layer | = row 13's 36%; cite once | ablations.json |

## 6. Technical evaluation and data (D)

| # | Quantity | Value | Source |
|---|---|---|---|
| 35 | E1 "out" before tip but played | 2 of 1,330 (2024-25); 0 of 1,220 (2025-26); 0 of 146 (2026-27) | `results/TECHNICAL_EVAL.md` |
| 36 | E1 "available" and played | 87.1% (2024-25); 88.6% (2025-26); 84.3% (2026-27) | TECHNICAL_EVAL.md |
| 37 | E2 player matching | 99.8% / 99.4% / 100% | TECHNICAL_EVAL.md |
| 38 | E3 report upload lag, median | 0.08 min (5,340 reports) | TECHNICAL_EVAL.md |
| 39 | E4 market mapping | 2,001 games | TECHNICAL_EVAL.md |
| 40 | E5 collection windows | Bluesky 116,196 ok (4 truncated); Reddit 1,683; Kalshi 3,608; Polymarket 3,667; 0 failed | TECHNICAL_EVAL.md |
| 41 | E6 unclassified reasons | 1.6% | TECHNICAL_EVAL.md |
| 42 | Hand spot check, 2025-26 changes vs raw PDFs | 10 of 10 correct (random, seed 473) | this session; no file |
| 43 | Status changes in played games | 4,706 (2024-25); 5,252 (2025-26); 1,360 (2026-27) | `results/market_quality.csv` |
| 44 | Polymarket trades per game, median (48 h) | 685.5 (2024-25); 2,761 (2025-26); 686 (2026-27) | market_quality.csv |
| 45 | Tests | 180 automated, plus a real-browser check (25/25) | `pytest product/tests` |

## 7. Study design and process (D)

| # | Quantity | Value | Source |
|---|---|---|---|
| 46 | Spec frozen | Dec 18, 08:40 ET; SHA-256 ebc64ac0…; confirmatory cutoff Dec 17, 2026 | `spec/FROZEN.txt`, `docs/PRE_FREEZE_REVIEW.md` §7 |
| 47 | Seasons | development 2024-25; confirmatory 2025-26 and 2026-27 (to Dec 17) | spec |
| 48 | Earlier in-game work | 351 **previously evaluated** games; 202-game holdout not rerun | spec; never say "unseen" |
| 49 | User study | sessions run: ___ (pilot if n < 8; every individual value) | `$COURTSIDE_DATA/eval/user_study/results.csv` |
| 50 | Answer-key hand check | ___ of 24 rows confirmed by each author | `key_hand_check.csv` |

**Limit for row 50:** the T2 and T3 checks use independent sources (the official PDFs and the original posts). The T4 check ("mostly before or after the report") uses the same Polymarket price data the key was built from, so it confirms the key reads that data correctly, not that the data are right. Say so when reporting the hand-check.

## Wording to check in REPORT_STATUS before copying
- Done: the "Reading" line in REPORT_STATUS reports both moves and the pre − post contrast with its CI (development +0.22 [0.00, 0.44]), not "most" or "more".
