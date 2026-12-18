# Courtside pre-registration (DRAFT, not frozen)

**Status:** draft, revised Dec 17, 2026 after an internal critique (`docs/CRITIQUE.md`). No outcome in the confirmatory seasons has been computed.
- **Freezing:** this spec is frozen only when Alicia approves it. Its SHA-256 and the cutoff date then go in `spec/FROZEN.txt`, and `stats/run_analysis.py` refuses to run the confirmatory analysis otherwise, or a second time. Changes after freezing go in a dated addendum and are reported as deviations.
- **What has been looked at so far:**
  - pipeline test output for 5 games from 2024-25 (development);
  - injury-report text, used only for parser checks and price-free base rates;
  - one live order-book snapshot.

## 1. Question
When a rotation player's availability changes before an NBA game:
- **(a)** does Polymarket's price still move when the official NBA injury report shows the change?
- **(b)** does the price move before it?
- **(c)** when the change appeared first on free social platforms (Bluesky, Reddit, Mastodon), is less left to move at the official report?

These are the pre-game, event-level versions of our in-game question about social media and prices. Course links: prices aggregate information (Ch 1); adverse selection of liquidity providers (Ch 5); stale quotes and LVR (Ch 6–7); the Polymarket CLOB (Ch 9).

## 2. Data split
| Season | Role |
|---|---|
| 2024-25 | development: rules, windows and filters are tuned here only |
| 2025-26 + 2026-27 games dated on or before the cutoff written in `FROZEN.txt` | confirmatory: run once |

- **Split approved by Alicia** on Dec 17, 2026.
- **Disclosure:** the confirmatory set includes the 202 games of our earlier in-game holdout, which were used for a different (in-game) question. Results are reported with and without them.

## 3. Unit: a change event
An `official_events` row that passes every filter below. The number dropped at each step is reported.
1. `is_initial_listing = false`.
2. Matched `player_id`.
3. **Not an assignment.** The reason does not mention "G League", "Two-Way" or "On Assignment".
4. **Rotation player:** at least 20 minutes on average over his team's previous 10 games before this game, with missed games counted as 0.
5. **Clear direction.** On the scale out 0 < doubtful 1 < questionable 2 < probable 3 < available 4 = not_listed 4, s = sign(after − before), and s ≠ 0.
6. Report stamp at least 30 minutes before tipoff.
7. The game has a Polymarket moneyline market.

## 4. Times, prices, moves
**Prices**
- p(t) = P(the player's team wins), from the last Polymarket trade at or before t.
- Missing if that trade is more than 30 minutes old. Events missing a needed price drop out of that hypothesis only.

**Times**
- **T_off:** the report's stamped time.
- **T_start:** max(the team's previous submitted report for the game, T_off − 2 h). The cap stops all-day drift from mixing in with the news.
- **T_soc:** the earliest `observable_utc` of a post that meets all of these:
  - it passes the relevance rule;
  - `claim_player_id` = the player;
  - its claim matches the direction (s < 0: out, doubtful or questionable; s > 0: probable or available);
  - it's observable in (T_off − 24 h, T_off + 30 min].

**Moves** (all multiplied by s, so positive = the direction the news implies)
- **pre** = s·[p(T_off − 5 min) − p(T_start)]
- **post** = s·[p(T_off + 30 min) − p(T_off − 5 min)]
- **social_first** = T_soc ≤ T_off − 10 min

## 5. Confirmatory hypotheses (Holm across three, one-sided α = 0.05)
| # | Claim | Statistic |
|---|---|---|
| H1 | The official report still moves the price | mean post > 0 |
| H2 | The price moves before the report | mean pre > 0 |
| H3 | Social-first events have smaller post moves | stratified difference: mean post (social first) − mean post (others) < 0 |

**H3 strata:** minutes tier (20–30, ≥ 30) × time from report to tipoff (≤ 3 h, > 3 h).
- The stratum differences are combined, weighted by the number of social-first events in each stratum.
- Strata without both groups are dropped, and the drops are reported.
- The unadjusted difference is reported as secondary.

**Inference:** date-cluster bootstrap of the statistic (10,000 draws, seed 473); the one-sided p is shifted-null and floored at 1/(B+1).

**Reported for each hypothesis:**
- the estimate, 95% CI and Holm-adjusted p;
- n events, n dates, the date ICC and n_eff;
- MDE at 80% power.

**Equivalence:** a non-significant result is called "no meaningful effect" only if the 90% CI lies within ±1 percentage point. Otherwise it is "inconclusive".

## 6. Power
For σ = 2.5 points per event and δ = 0.5 points (one-sided α = 0.05, 80% power), n_eff ≈ 620. The real σ comes from 2024-25 (`results/development/summary.json`) and replaces the guess before freezing.

## 7. Exploratory (labelled as such; BH within each family; never promoted)
- **Liquidity providers' loss (Ch 5–7).** For taker trades in (T_start, T_off) on the event's market:
  - loss = Σ size × (p(T_off + 30 min) − trade price) for trades that bought the side the news favours;
  - minus the same sum for trades that sold it;
  - converted to the team's probability scale.
  - This is the dollar value the trades executed before the report gained once the report confirmed the news. That is what resting quotes gave up.
- **Effective spread** (Roll estimator from consecutive trade prices), to judge whether moves exceed trading costs. The live order book gives true spreads from Dec 17, 2026 onwards.
- **Social lead time** by platform; taker imbalance by trade-size bucket; 5-, 30- and 60-minute markouts; Kalshi vs Polymarket lead and lag.
- **Subgroups:** stars (≥ 30 minutes), back-to-backs, playoffs.
- **Official-layer base rates, 2020 onwards** (no prices).

## 8. Sensitivity analyses
1. **T_off = the server's upload time** (`Last-Modified`), when it falls within 0–60 minutes after the stamp.
2. **10-minute VWAP** instead of the last trade.
3. **Game-clustered** instead of date-clustered bootstrap.
4. **Without the 202 earlier holdout games.**

## 9. Known limitations (stated in every write-up)
- **X/Twitter is not collected,** because there is no free or permitted access. Most NBA news breaks there. "Social first" therefore means *first on the free platforms we collect*, not first anywhere, and H3 is biased toward the null.
- **Reddit history** is only collected from Dec 2026 onwards, unless archive use is approved. H3 in 2025-26 rests mainly on Bluesky.
- **The report stamp may come before public availability.** Covered by sensitivity 1.
- **Trade-based prices are noisy in thin markets.** Only games with Polymarket markets are studied, and these skew toward high-profile games.
- **No real users were studied.** Usefulness is argued from measured adverse-selection costs and a stand-in-user workflow comparison, not from observed adoption.
