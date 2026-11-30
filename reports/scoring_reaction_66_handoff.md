# Scoring reaction across 66 NBA games

The expanded analysis uses **7,451 eligible scoring plays in all 66 collected games**. At 10 seconds after the ESPN scoring timestamp, the mean last-trade price had moved **1.788 percentage points (pp)** toward the scoring team relative to the price at −60 seconds. The 95% pointwise game-bootstrap interval is **[1.553, 2.029] pp**. Giving each game equal weight yields **1.773 pp [1.538, 2.009]**.

## Eligibility and data audit

| Cohort | Eligible games | Scoring plays | Eligible plays | Window starts before tip | Window ends after final period | No in-game baseline trade |
|---|---:|---:|---:|---:|---:|---:|
| Original pilot | 8 | 911 | 885 | 9 | 17 | 0 |
| Chronological extension | 24 | 2,828 | 2,735 | 28 | 54 | 11 |
| November replication | 34 | 3,953 | 3,831 | 37 | 70 | 15 |
| **Total** | **66** | **7,692** | **7,451** | **74** | **141** | **26** |

The pipeline reads the existing ESPN and Polymarket Parquet files and cohort manifests. The first recorded ESPN row defines tip. The final-period end marker, including overtime where applicable, defines the end. The first and last captured ESPN rows agree with the prior collection audit, and the final-period marker precedes the last feed row by one second in four games. Windows must fit inside those game boundaries, including both endpoints. A baseline trade must exist between tip and the −60-second cutoff.

Across 32,630 ESPN play records and 188,632 trade rows, there were zero missing timestamps, duplicate game or play IDs, duplicate trade keys within a market, wrong-market trades, unidentified tokens, out-of-capture trades, invalid trade prices or sizes, missing trade-key fields, or scoring plays with invalid side or points. After the game boundary filter, 165,493 trades remained available for matching. There were 538 scoring rows sharing a timestamp with another scoring row in the same game. Each distinct play ID remains an observation. The matching code checks every selected trade timestamp against its own cutoff.

## Main estimates

Trade prices are expressed as home-win probabilities using the home token price or one minus the away token price. At every integer second from −60 through +120, the pipeline takes the last in-game trade timestamped at or before the cutoff and subtracts the price selected at −60 seconds. The difference is signed toward the scorer and multiplied by 100. A stable sort preserves input order among same-second trades, following the pilot convention.

Each of 10,000 draws samples whole games with replacement, using seed 473. The event-weighted estimate pools scoring plays across the sampled games. The equal-game estimate averages the sampled game means. The same draw supplies every offset of a curve. The bands use the 2.5th and 97.5th percentiles at each offset.

| Seconds after ESPN timestamp | Expanded event-weighted, pp [95% interval] | Expanded equal-game, pp [95% interval] | Pilot with expanded rules, event-weighted pp | Archived pilot, event-weighted pp |
|---:|---:|---:|---:|---:|
| 0 | 0.290 [0.190, 0.405] | 0.287 [0.191, 0.397] | 0.733 | 0.704 |
| 5 | 1.453 [1.244, 1.668] | 1.441 [1.237, 1.650] | 2.369 | 2.305 |
| 10 | 1.788 [1.553, 2.029] | 1.773 [1.538, 2.009] | 2.725 | 2.652 |
| 30 | 2.069 [1.810, 2.329] | 2.053 [1.801, 2.310] | 3.108 | 3.036 |
| 120 | 2.181 [1.928, 2.442] | 2.166 [1.915, 2.419] | 3.014 | 2.952 |

The comparison uses the archived pilot at its original offsets and shows a second pilot curve with the expanded eligibility rules. The archive’s 911 event rows were reproduced from its input files and checked against the saved CSV. The archived CSV and PNG remain byte-for-byte intact. The pilot is a subset of the expanded sample, so this comparison is descriptive. The archived entries in the new curves CSV carry newly calculated cluster intervals. The original pilot figure retains the intervals used at the time.

## Exploratory analyses

**Game-to-game speed.** For each game, take the first second at which the mean curve reaches half its signed second-0 to +30-second gain. All 66 games had positive +30-second gains, so the metric was defined for each. The median was **5 s**, the middle half spanned **4–5 s**, and the range was **3–17 s**. The signed second-0 to +10-second gain had a median of **1.465 pp** and ranged from **0.060 to 3.124 pp**.

**Trading activity.** The liquidity proxy is observed in-game matched notional in USDC (sum of trade size times token price), divided by elapsed game minutes from ESPN tip to the final-period end. Tertiles use the 66 game-level values. The chart gives each game equal weight and measures the incremental gain relative to second 0.

| Traded-notional group | Games | Plays | Median USDC/min | +10 s gain, pp [95% interval] | +30 s gain, pp [95% interval] | First half-gain |
|---|---:|---:|---:|---:|---:|---:|
| Lower | 22 | 2,483 | 1,658 | 0.921 [0.685, 1.167] | 1.193 [0.901, 1.493] | 5 s |
| Middle | 22 | 2,503 | 2,941 | 1.570 [1.214, 1.935] | 1.834 [1.474, 2.192] | 4 s |
| Higher | 22 | 2,465 | 6,312 | 1.965 [1.728, 2.213] | 2.273 [2.034, 2.523] | 4 s |

The higher group shows a larger price move over the first 30 seconds. The timing difference in the half-gain metric is one second, the resolution of the feeds, and subgroup bands describe uncertainty in the curves. The pilot contributes five games to the higher group, three to the middle group, and zero to the lower group. Notional is a proxy for trading activity and can vary with game circumstances and collection cohort. Historical order-book depth and spreads are unavailable.

**Staleness and overlapping windows.** Freshness filters require every cutoff, including the baseline, to use a trade at most the specified age. In the primary sample the median baseline age was 4 s, the median of each play’s maximum age was 26 s, and the largest age was 758 s. The nonoverlap checks exclude every window that touches or intersects another timestamped scoring-play window in the same game. The shorter-window comparison keeps the primary eligibility rules and reanchors at −10 s to retain a comparable sample.

| Event-weighted sample | Plays | Games | +10 s, pp [95% interval] | +30 s, pp [95% interval] |
|---|---:|---:|---:|---:|
| Primary, −60 to +120 s | 7,451 | 66 | 1.788 [1.553, 2.029] | 2.069 [1.810, 2.329] |
| Maximum age 30 s | 4,503 | 66 | 2.411 [2.176, 2.639] | 2.727 [2.484, 2.970] |
| Maximum age 10 s | 602 | 43 | 4.272 [3.614, 5.068] | 4.516 [3.771, 5.431] |
| Nonoverlapping −60 to +120 s | 25 | 20 | 1.810 [0.979, 2.748] | 2.673 [1.239, 4.303] |
| All eligible, reanchored at −10 s | 7,451 | 66 | 1.708 [1.482, 1.934] | 1.988 [1.749, 2.224] |
| Nonoverlapping −10 to +30 s | 1,425 | 66 | 2.069 [1.796, 2.343] | 2.750 [2.397, 3.106] |

The positive signed move persists in these subsets. The freshness filter selects actively traded windows using trade availability throughout the window. Full-window isolation retains only 25 plays. The differences mix sample selection with the effects of stale prices or overlapping play windows.

## Interpretation limits

ESPN wall-clock times and trades have second-level resolution. Within-second order and the lag between the on-court action and its feed timestamp are unknown. The expanded mean is already +0.234 pp at −1 s, so the curve describes alignment to the recorded timestamp. Other plays, game news, and simultaneous markets can move prices in the same window. The cluster bootstrap accounts for dependence within games and treats games as independent clusters. Shared teams and dates can create dependence across games. The bands cover individual offsets and provide no simultaneous coverage guarantee. The analysis uses last trades as price observations and makes no causal or profitability claims.

## Files and reproduction

Modified source

- [src/pmsocial/ingame.py](../src/pmsocial/ingame.py) shares the as-of lookup with the original scoring function.

Added source, tests, and handoff

- [src/pmsocial/scoring_reaction.py](../src/pmsocial/scoring_reaction.py) implements event eligibility, matching, game-cluster curves, and speed metrics.
- [scripts/run_scoring_reaction.py](../scripts/run_scoring_reaction.py) reads the cached files and writes the figures and CSVs.
- [tests/test_scoring_reaction.py](../tests/test_scoring_reaction.py) tests both estimators against explicit resampling, timestamp cutoff and boundary handling, overlap, duplicate and mixed-game guards, and the speed measure.
- [reports/scoring_reaction_66_handoff.md](scoring_reaction_66_handoff.md) records methods, results, and caveats.

Added figures

- [Expanded curve](../figures/fig_scoring_66_reaction.png)
- [Pilot comparison](../figures/fig_scoring_66_vs_pilot.png)
- [Exploratory trading-activity curves](../figures/fig_scoring_66_liquidity.png)

Added CSVs under `data/processed/scoring_reaction_66/`

- [curves.csv](../data/processed/scoring_reaction_66/curves.csv) contains both weightings and pointwise intervals for each sample.
- [game_audit.csv](../data/processed/scoring_reaction_66/game_audit.csv) contains boundaries, counts and input diagnostics.
- [scoring_play_audit.csv](../data/processed/scoring_reaction_66/scoring_play_audit.csv) contains play-level eligibility, trade ages and nearest-score gaps.
- [game_speed.csv](../data/processed/scoring_reaction_66/game_speed.csv) contains each game’s speed metrics and group.
- [liquidity_curves.csv](../data/processed/scoring_reaction_66/liquidity_curves.csv) contains group curves and interval bounds.
- [liquidity_speed.csv](../data/processed/scoring_reaction_66/liquidity_speed.csv) contains group ranges and speed summaries.

Run from the repository root. Only dependency installation needs network access.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/run_scoring_reaction.py
.venv/bin/python -m pytest -q
```

Verified with Python 3.14.4, NumPy 2.5.5, pandas 3.1.1, PyArrow 26.0.1, Matplotlib 3.11.2, scikit-learn 1.9.1, and pytest 9.2.0. All **41 tests passed**, including 37 pre-existing tests. The figure labels, offsets, sample counts and units were checked against the CSVs. The chronological holdout files were left intact and no models were tuned.
