# Courtside pre-registration (DRAFT, not frozen)

**Status:** draft written Dec 17, 2026. No outcome in the confirmatory seasons has been computed. It is frozen only when Alicia approves it; then its SHA-256 goes in `product/spec/FROZEN.txt`, and nothing here changes afterwards (corrections go in a dated addendum).

**What has been looked at so far:**
- pipeline test output for 3 games from 2024-25 (the development season);
- 4 injury-report PDFs, used only to test the parser.

## 1. Question
When a player's availability changes before an NBA game:
- **(a)** does the official NBA injury report still move the Polymarket price when it comes out?
- **(b)** does the price move before the official report?
- **(c)** when social media reported the change first, was the news already priced by the time of the official report?

These are the pre-game, event-level versions of our in-game question. They test the textbook claim that prices absorb information (Ch 1, Ch 5). Separately, they measure the stale-quote risk market makers face (Ch 6–7).

## 2. Data split
| Season | Role | Rules |
|---|---|---|
| 2024-25 | development | Anything may be explored. Rules (relevance, claims, matching), windows and filters are tuned here only. |
| 2025-26 + 2026-27 (to the freeze date) | confirmatory | Computed once, with code frozen at the commit in `FROZEN.txt`. |

- **The two seasons are combined for power** (see §6). Alicia approved this split on Dec 17, 2026, replacing the earlier develop / validate / test proposal. The rest of this spec is still a draft.
- **Disclosure:** the confirmatory set contains the 202 games from our in-game holdout. Those were used for an in-game question, not this pre-game event question. We'll report results with and without them.

## 3. Unit of analysis: a change event
An `official_events` row with all of the following:
- **`is_initial_listing = false`** (a real change, not a team's first report);
- **a matched `player_id`;**
- **a rotation player:** averaged ≥ 20 minutes over his team's previous 10 games, using box scores before the event's game only;
- **a clear direction:** the status scale is `out 0 < doubtful 1 < questionable 2 < probable 3 < available 4 = not_listed 4`, and the direction is s = +1 if the status went up, −1 if down. Changes with no movement on that scale (e.g. available ↔ not_listed) are excluded;
- **report time** at least 30 minutes before tipoff;
- **a Polymarket moneyline market** for the game, with a price at each needed time (below).

Several events can share one game and one time. Each counts separately, but the clustering in §5 takes care of the dependence.

## 4. Prices and windows
- **The price** p(t) is P(the player's team wins), taken from the last Polymarket trade at or before t. If that trade is more than 30 minutes before t, p(t) is missing and the event drops out of that test. Drop-outs are counted and reported.
- **T_off** is the report's own timestamp (`report_ts_utc`).
- **T_prev** is the previous report in which the team submitted.
- **T_soc** is the earliest `observable_utc` among posts that meet all of these:
  - they pass relevance;
  - `claim_player_id` is the player;
  - the claim points the same way as s;
  - they're observable in (T_prev, T_off + 30 min].
- **The moves**, all multiplied by s, so a positive value means the price moved the way the news implies:
  - **pre** = s·[p(T_off − 5 min) − p(T_prev)]
  - **post** = s·[p(T_off + 30 min) − p(T_off − 5 min)]
  - **social-to-official** = s·[p(T_off − 5 min) − p(T_soc − 5 min)], for events with T_soc ≤ T_off − 10 min.

## 5. Confirmatory hypotheses (three; Holm across them, α = 0.05)
| # | Claim | Statistic | Test |
|---|---|---|---|
| H1 | The official report still moves the price | mean **post** > 0 | date-cluster bootstrap (10,000 draws) of the mean; one-sided |
| H2 | The price moves before the official report | mean **pre** > 0 | same |
| H3 | When social media reported first, less is left for the official report | mean **post** among events where social came first < mean **post** among the rest | date-cluster bootstrap of the difference; one-sided |

**Reporting** for each hypothesis:
- the estimate, 95% CI and p;
- the Holm-adjusted p;
- n events, n dates, n_eff (design effect from the date ICC);
- the MDE at 80% power.

**Equivalence:** a non-significant result is called "no meaningful effect" only if the 90% CI lies inside ±1 percentage point (TOST). Otherwise it's "inconclusive".

**Practical significance:** the report gives each estimate in percentage points of win probability, next to the median bid-ask spread. A move smaller than the spread would not be tradeable.

## 6. Power (from the sample-size theory in the plan)
- **Per-event spread:** σ of a 30-minute signed move is to be estimated on 2024-25 only. The pilot guess is 2–3 points.
- **Sample size:** for δ = 0.5 points, σ = 2.5 points, α = 0.05 one-sided and 80% power, n_eff ≈ (1.645 + 0.84)² × 25 / 0.25 ≈ 620. The confirmatory seasons are expected to give more rotation-player change events than that.
- **Final number:** the realised MDE is reported whatever it turns out to be.

## 7. Exploratory analyses (labelled exploratory; BH within each family; never promoted to confirmatory)
- **Lead time** of social media vs the official report, by platform (Bluesky / Reddit / Mastodon) and by source type.
- **Informed-flow measures (Ch 5):** taker buy and sell imbalance by wallet-size bucket in (T_soc, T_off) and (T_prev, T_off); 5-, 30- and 60-minute markouts.
- **Kalshi vs Polymarket:** which venue reflects the news first.
- **Subgroups:** star players (≥ 30 minutes), back-to-back games, national-TV games, playoffs.
- **2020–2024 official-layer base rates:** how often changes happen, how late they come, and how often statuses reverse.

## 8. Ways this could mislead, planned for in advance
- **Report-time precision:** the report stamp is its due time, and the PDF may go public a few minutes later. A sensitivity check uses T_off + 15 min.
- **Trade-derived prices** are noisy in thin markets. A sensitivity check uses 10-minute VWAP instead of the last trade.
- **Lead-time measurements only cover what our searches find.** Claims we missed bias H3 toward the null.
- **Multiple events in one game** (correlated): handled by date clustering, with game clustering as a sensitivity check.
