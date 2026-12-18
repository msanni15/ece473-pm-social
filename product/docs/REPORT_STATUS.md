# What the report can and cannot claim (status Dec 18, 2026)

> **STALE NUMBERS. Do not use the development H1/H2, spread or LP values below yet.** They were computed before the Dec 18 fixes: Polymarket minute-bar look-ahead, same-game rule, searched-window lookback, LP double counting. The corrected rerun replaces them.

This is for Alicia and Misimi, who write the report. It lists facts and their labels, not report prose.

## Done and reportable

### Exploratory results (development season 2024-25). Label every one "Exploratory (development, 2024-25)".
Source: `results/development/summary.json`, `results/development/spread_economics.json`.

| Quantity | Value | Note |
|---|---|---|
| Eligible change events | 1,821 (from 18,414 report rows) | Full drop chain in `summary.json` → `eligibility` |
| **H1: move in the 30 min after the official report** | **+0.42 pts** [0.30, 0.55], n = 1,791, n_eff = 1,383 | Holm p = 0.0002. Also inside ±1 pt (TOST): statistically detectable, but small |
| **H2: move in the 2 h before the report** | **+0.62 pts** [0.48, 0.80], n = 1,780, n_eff = 1,123 | Holm p = 0.0002. Also inside ±1 pt |
| Sensitivities: upload time, 10-min VWAP, game clustering, without the earlier holdout games | H1 0.42–0.43; H2 0.56–0.62 pts; every CI excludes 0 | Robust to every planned sensitivity |
| Effective spread (trade-side estimate) | **1.0 pt** median (one tick), 828 games | Roll estimator: 1.71 pts |
| Taker acting on the official report | **−0.11 pts** on average before fees (upper bound) | Not economically significant for a taker |
| Bid-ask bounce check | Bounce-robust post move 0.420 vs 0.425 pts (last trade) | The move is a real change in the price level |
| Liquidity providers' loss to pre-report taker flow (§7) | Total $144k over 1,797 events; mean $80, median −$7.60; positive in 36% of events | Skewed: a minority of events carries the loss. The product's value case is for market makers |

**Reading (for the efficiency framing):** most of the price adjustment happens before the official report. What remains at the report is statistically detectable but smaller than the cost of trading on it.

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
- Tests: 161 automated, plus a real-browser check.

### Pre-registration
- `spec/PREREGISTRATION_DRAFT.md`: hypotheses, the claim rule, the coverage rule, strata, placebos, economic significance and the power rules, all fixed before any confirmatory outcome.
- Gated tools are ready: `stats/recompute_h3_power.py` and `run_analysis.py --role confirmatory`.

## Not done. State it plainly; don't imply otherwise.

| Item | Why | Suggested wording (facts) |
|---|---|---|
| **Confirmatory test (2025-26 and 2026-27)** | The 2025-26 official reports for Dec–Mar are still downloading (about 10,000 files), and Reddit is not yet imported. The spec is not frozen. | The confirmatory analysis is pre-registered and will run once, after the data are complete. All results shown are development-season and exploratory. |
| **H3 (does social-first reporting explain differences?)** | Needs both monitored platforms (Bluesky, Reddit); no H3 statistic has been computed in any season | H3 is untested. No claim either way. |
| **H3 power recompute** | Same dependency | Planned, once, under the spec's rules |
| **Human gold labels (social-layer accuracy)** | No hand labelling in the time available | The relevance and claim rules were not validated against human labels. Automated checks only (player matching, coverage). |
| **User study** | Not run | The protocol, tasks and answer key are prepared. T1 answers are checked automatically against the raw PDF text; T2–T4 were not hand-verified and depend on the pipeline. No usage or user results exist. |
| **Placebo controls (§8)** | Implemented but not run on final data | Don't report placebo results |
| **Ablations** | They depend on the social-first share (after the H3 recompute) | Not reported |
| **Real users or deployment** | No adoption data | Don't claim adoption; the value argument rests on measured trading costs and LP losses |

## Competitors
RotoWire, Unabated and PolySays are verified with sources (`docs/COMPETITORS.md`). SmartStake, Lychee and Convicta are **not verified**; drop them or check them yourselves.
