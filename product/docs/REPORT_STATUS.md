# What the report can and cannot claim (status Dec 18, 2026, 09:00 ET)

This is for Alicia and Misimi, who write the report. It lists facts and their labels, not report prose.

## Done and reportable

### Exploratory results (development season 2024-25). Label every one "Exploratory (development, 2024-25)".
Final development run of Dec 18, 05:18 ET: Bluesky + Reddit complete for every 2024-25 game, matcher `player_v2`, box scores 2023-24 to 2024-25 (rotation filter). Sources: `results/development/summary.json`, `results/development/spread_economics.json`.

| Quantity | Value | Note |
|---|---|---|
| Eligible change events | 1,867 (from 18,414 official-event rows; 174 game days) | Full drop chain in `summary.json` → `eligibility` |
| **H1: move in the 30 min after the official report** | **+0.40 pts** [0.28, 0.53], n = 1,836, n_eff = 1,370 | Holm p < 0.001 (bootstrap floor: one-sided p = 1/10,001, ×3 for Holm). Inside ±1 pt (TOST): detectable but small |
| **H2: move before the report** | **+0.62 pts** [0.47, 0.80], n = 1,822, n_eff = 1,128 | Holm p < 0.001 (bootstrap floor). Inside ±1 pt |
| **H3: post-report move, social-first minus other** | **−0.17 pts** [−0.38, +0.05], 641 social-first vs 1,195 other | Holm p = 0.069: not significant. The 95% CI lies inside ±1 pt, so the narrower 90% CI does too: **no meaningful effect (±1 pt)** under spec §5. Not "inconclusive" |
| H3 sensitivities | 10-min VWAP −0.26 (p = 0.007); isolated events only −0.30 (p = 0.005); report upload time −0.16 (p = 0.076); game clustering −0.17 (p = 0.064); one event per report-team-direction −0.16 (p = 0.069) | **All p-values unadjusted; exploratory.** Sensitivities, not the test; they don't change the H3 label |
| H3b (secondary, not in Holm family): share of the total move that came before the report, social-first minus other | **+12.6 points** [2.0, 23.1], n = 804 | Exploratory, secondary: social-first events have a larger pre-report share of the move. n = 804 because the spec defines the share only for events whose total move in the news direction is at least one tick (1 pt), §5 |
| H3 sample | 1,867 events, all with complete Bluesky + Reddit coverage (0 excluded); 646 social-first. H3 uses the 1,836 with a post-report move: 641 social-first vs 1,195 other | Social-first share 35%; median social lead 17 min. 646 (A3, Figure 2's pool) vs 641 (H3) is the 5 social-first events with no post-report price |
| Placebo: report shifted 3 h earlier | H1 +0.07 [−0.01, 0.17]; H2 −0.02 [−0.08, 0.05] | About 0, as required |
| Placebo: same team, no-change day | H1 −0.05 [−0.16, 0.06]; H2 −0.15 [−0.43, 0.05] | About 0, as required |
| Sensitivities for H1/H2: upload time, 10-min VWAP, game clustering, isolated events, without earlier holdout games | H1 0.32–0.44; H2 0.54–0.63 pts; every CI excludes 0 | Robust |
| Effective spread (trade-side estimate) | **1.0 pt** median (one tick), 852 games | Roll estimator: 1.71 pts |
| Taker acting on the official report | **−0.13 pts** on average before fees (upper bound) | Not economically significant for a taker. The pre-report move exceeds half the spread (+0.12 pts) |
| Bid-ask bounce check | Bounce-robust post move 0.438 vs 0.403 pts (last trade, same events) | The move is a real change in the price level |
| Liquidity providers' loss to pre-report taker flow (§7, exploratory) | Per event, as §7 defines it, 1,843 events: mean **$78**, median −$7.88, positive in 36% | Skewed: a minority of events carries the loss. **Double-counting check (disclosed extra):** several players in one report share trades; counting each of the 1,499 distinct trade windows once gives $75.9k in total (vs $143.5k summed over events). Per window: mean $50.63, descriptive only, a unit §7 doesn't define |

**Reading:** the price moves in the news direction both before the report (+0.62 pts) and in the 30 min after it (+0.40). The pre − post contrast is +0.22 [0.00, 0.44], a CI that touches 0 (and the windows differ in length), so don't rank them. What remains at the report is smaller than the cost of trading on it. In the development season the pre-registered H3 difference in the post-report move shows no meaningful effect (±1 pt). Social-first events have a larger pre-report share of the move (H3b, exploratory, secondary; Figure 2).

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
- A6 no wallet layer: pre-report taker flow pointed the way of the news in 36% of 1,843 events. This is the same quantity as the LP-loss "positive in 36%" share (`lp_loss_usd > 0`), not a separate result. Report it once.

### Technical evaluation (automated, no hand labels)
`results/TECHNICAL_EVAL.md`
Alicia's rebuild of Dec 18 (12:16 UTC), all three seasons; E5 from Misimi's full import.
- E1: last pre-tip "out" but played: 2 of 1,330 (2024-25), 0 of 1,220 (2025-26), 0 of 146 (2026-27).
- E2: player matching 99.8% (2024-25), 99.4% (2025-26), 100% (2026-27).
- E3: report upload lag, median 0.08 min (5,340 reports).
- E4: market mapping, 2,001 games.
- E5: collection windows. Bluesky 116,196 ok, 4 truncated. Reddit 1,683 ok. Kalshi 3,608 ok. Polymarket 3,667 ok. 0 failed.
- E6: 1.6% of reasons unclassified (almost all "-").
- Official events are built for all three seasons.

### Product
- The four modules, replay without leakage (events and confirmation labels), and the static deployable build.
- Tests: 180 automated, plus a real-browser check (25/25).

### Pre-registration
- `spec/PREREGISTRATION_DRAFT.md`: hypotheses, the claim rule, the coverage rule, strata, placebos, economic significance and the power rules, all fixed before any confirmatory outcome.
- **Frozen** Dec 18, 08:40 ET (`spec/FROZEN.txt`: SHA-256 ebc64ac0…, cutoff 2026-12-17). The cutoff rule and when it was decided are in `docs/PRE_FREEZE_REVIEW.md` §7.
- H3 power recomputed once (`results/h3_power_recompute.json`): confirmatory n = 2,070, MDE 0.33 pts one-sided Holm. It is within 0.5, so the TOST rule applies as written.

## Not done yet. State it plainly; don't imply otherwise.

| Item | Status | Suggested wording (facts) |
|---|---|---|
| **Confirmatory test (2025-26 and 2026-27, to Dec 17, 2026)** | Spec frozen; the single run started 08:40 ET. Main result: the spec's version, with the 202 earlier holdout games; without them is the sensitivity check | Until results are in: all results shown are development-season and exploratory |
| **User study** | Kit built, answer key T1 verified (33/33); two ambiguous T4 items dropped before any session; hand-check of 24 items next; no sessions run | Report as a pilot if n < 8 |
| **Real users or deployment** | No adoption data | Don't claim adoption; the value argument rests on measured trading costs, LP losses and the ablations |

## Competitors
RotoWire, Unabated and PolySays are verified with sources (`docs/COMPETITORS.md`). SmartStake, Lychee and Convicta are **not verified**; drop them or check them yourselves.
