# What the report can and cannot claim (status Dec 18, 2026, 05:30 ET)

This is for Alicia and Misimi, who write the report. It lists facts and their labels, not report prose.

## Done and reportable

### Exploratory results (development season 2024-25). Label every one "Exploratory (development, 2024-25)".
Final development run of Dec 18, 05:18 ET: Bluesky + Reddit complete for every 2024-25 game, matcher `player_v2`, box scores 2023-24 to 2024-25 (rotation filter). Sources: `results/development/summary.json`, `results/development/spread_economics.json`.

| Quantity | Value | Note |
|---|---|---|
| Eligible change events | 1,867 (from 18,414 report rows; 174 game days) | Full drop chain in `summary.json` → `eligibility` |
| **H1: move in the 30 min after the official report** | **+0.40 pts** [0.28, 0.53], n = 1,836, n_eff = 1,370 | Holm p = 0.0003. Inside ±1 pt (TOST): detectable but small |
| **H2: move before the report** | **+0.62 pts** [0.47, 0.80], n = 1,822, n_eff = 1,128 | Holm p = 0.0003. Inside ±1 pt |
| **H3: post-report move, social-first minus other** | **−0.17 pts** [−0.38, +0.05], 641 social-first vs 1,195 other | Holm p = 0.069: **not significant** at the pre-registered level. Direction as hypothesised |
| H3 sensitivities | 10-min VWAP −0.26 (p = 0.007); isolated events only −0.30 (p = 0.005); report upload time −0.16 (p = 0.076); game clustering −0.17 (p = 0.064); one event per report-team-direction −0.16 (p = 0.069) | Sensitivities, not the test. Report the primary result as inconclusive |
| H3b (secondary, not in Holm family): share of the total move that came before the report, social-first minus other | **+12.6 points** [2.0, 23.1], n = 804 | Social-first news is priced earlier. Figure 2 shows it |
| H3 sample | 1,867 events, all with complete Bluesky + Reddit coverage (0 excluded) | Social-first share 35%; median social lead 17 min |
| Placebo: report shifted 3 h earlier | H1 +0.07 [−0.01, 0.17]; H2 −0.02 [−0.08, 0.05] | About 0, as required |
| Placebo: same team, no-change day | H1 −0.05 [−0.16, 0.06]; H2 −0.15 [−0.43, 0.05] | About 0, as required |
| Sensitivities for H1/H2: upload time, 10-min VWAP, game clustering, isolated events, without earlier holdout games | H1 0.32–0.44; H2 0.54–0.63 pts; every CI excludes 0 | Robust |
| Effective spread (trade-side estimate) | **1.0 pt** median (one tick), 852 games | Roll estimator: 1.71 pts |
| Taker acting on the official report | **−0.13 pts** on average before fees (upper bound) | Not economically significant for a taker. The pre-report move exceeds half the spread (+0.12 pts) |
| Bid-ask bounce check | Bounce-robust post move 0.438 vs 0.403 pts (last trade, same events) | The move is a real change in the price level |
| Liquidity providers' loss to pre-report taker flow (§7) | $75.9k counting each trade window once ($143.5k naive) over 1,843 events; mean $78, median −$7.88; positive in 36% | Skewed: a minority of events carries the loss |

**Reading:** most of the price adjustment happens before the official report, and what remains at the report is smaller than the cost of trading on it. Social-first events start moving earlier (H3b, Figure 2), but the pre-registered H3 difference in the post-report move is not significant in the development season.

### Figures (`results/figures/`, exploratory)
- `fig2_event_path.png`: mean signed price path from 60 min before to 60 min after the report, social-first (n = 539 with a full path) vs not (n = 1,032), 95% date-resampled bands.
- `fig_poeltl_case.png`: Jakob Poeltl, Dec 5 2024, hand-verified against the PDFs, the Bluesky posts and Polymarket's trade log. Bluesky "out" 41 min before the official report; price flat at 19–20%, 18% after the report.

### Gold labels (social-layer accuracy)
150 claim posts (75 Bluesky + 75 Reddit, 2024-25, drawn with `availability_claim != none`). Both authors labelled every post independently. `eval/gold_scores.json`.
- Agreement: relevant 98.0% (κ 0.81), claim 88.0% (κ 0.83). 19 posts disputed and excluded from accuracy.
- Pipeline claim accuracy on relevant agreed posts: **91.8%** [85.3, 97.2]. Bluesky 91.8%, Reddit 92.1%.
- Relevance precision: Bluesky 100%, Reddit 90% [81, 96].
- Scope: **precision among claim posts only, not recall.** Do not report the recall line.

### Ablations (`eval/ablations.json`, development)
- A1 no repeat grouping: 9,162 claim posts → 4,572 distinct news items (2.0 alerts per item).
- A2 no player queries: team queries alone find 40% of claimed player-games.
- A3 no social layer: 646 social-first events lose a median 30 min of warning (704 h in total).
- A4 no relevance filter: 532,541 collected → 281,766 relevant (53%).
- A5 no market layer: 1.7% of events have no usable price move.
- A6 no wallet layer: pre-report taker flow pointed the way of the news in 36% of 1,843 events.

### Technical evaluation (automated, no hand labels)
`results/TECHNICAL_EVAL.md`
- E1: statuses vs box scores ("out" but played: 2 of 1,330).
- E2: player matching 99.8% (2024-25).
- E3: report upload lag, median 0.07 min.
- E4: market mapping, 1,952 games.
- E5: collection windows. Bluesky (2024-25 and 2025-26, complete seasons): 101,555 ok, 4 truncated, 0 failed. Kalshi: 3,608 ok.
- Official events are built for 2024-25 and 2026-27; 2025-26 waits for its report downloads.
- E6: 1.5% of reasons unclassified.

### Product
- The four modules, replay without leakage (events and confirmation labels), and the static deployable build.
- Tests: 179 automated, plus a real-browser check.

### Pre-registration
- `spec/PREREGISTRATION_DRAFT.md`: hypotheses, the claim rule, the coverage rule, strata, placebos, economic significance and the power rules, all fixed before any confirmatory outcome.
- Gated tools are ready: `stats/recompute_h3_power.py` and `run_analysis.py --role confirmatory`.

## Not done yet. State it plainly; don't imply otherwise.

| Item | Status | Suggested wording (facts) |
|---|---|---|
| **Confirmatory test (2025-26 and 2026-27)** | Social data complete (Bluesky + Reddit, all 1,721 completed games covered). Waiting for the 2025-26 official events (injury PDFs, ~7:45 ET). Spec not frozen yet | Until it runs: the confirmatory analysis is pre-registered and runs once; all results shown are development-season and exploratory |
| **H3 power recompute** | Gated: refuses until the 2025-26 official events are in | Run once under the spec's rules |
| **User study** | Kit being built | Report as a pilot if n < 8 |
| **Real users or deployment** | No adoption data | Don't claim adoption; the value argument rests on measured trading costs, LP losses and the ablations |

## Competitors
RotoWire, Unabated and PolySays are verified with sources (`docs/COMPETITORS.md`). SmartStake, Lychee and Convicta are **not verified**; drop them or check them yourselves.
