# Courtside pre-registration (DRAFT, not frozen)

**Status:** draft, revised Dec 17, 2026 after an internal critique (`docs/CRITIQUE.md`), and consolidated Dec 18, 2026 (Alicia and Misimi): the power correction, the 2023-24 exclusion, the labelling rules, the social-first definition and the source list now live in this file. Earlier wording is in the git history. No outcome in the confirmatory seasons has been computed, and no H3 statistic has been computed in any season.
- **Pre-freeze review changes (approved by Alicia, Dec 18, 2026; `docs/PRE_FREEZE_REVIEW.md`):** the framing in §1, the claim rule in §4, the H3 sample, strata and secondary estimand in §5, economic significance in §5, and the placebos in §8. **Disclosure:** these were written after the development H1/H2 estimates and the development spread were seen, and before any confirmatory outcome, any H3 statistic or any social-first share.
- **Freezing:** this spec is frozen only when Alicia approves it. Its SHA-256 and the cutoff date then go in `spec/FROZEN.txt`, and `stats/run_analysis.py` refuses to run the confirmatory analysis otherwise, or a second time. Changes after freezing go in a dated addendum and are reported as deviations.
- **What has been looked at so far:**
  - pipeline test output for 5 games from 2024-25 (development);
  - injury-report text, used only for parser checks and price-free base rates;
  - one live order-book snapshot.

## 1. Question
**Primary: how efficiently does Polymarket incorporate injury information?** When a rotation player's availability changes before an NBA game:
- **(a)** does Polymarket's price still move when the official NBA injury report shows the change (H1)?
- **(b)** does the price move before it (H2)?
- and are those moves large relative to the cost of trading on them (§5, economic significance)?

**Explanatory: does advance social reporting explain differences in price adjustment?**
- **(c)** when the change appeared first on the social platforms we monitor (Bluesky, Reddit), is less left to move at the official report (H3), and did more of the move happen before it (H3b, secondary)?

H3 is registered and reported in full whatever it shows; the framing does not demote it.

These are the pre-game, event-level versions of our in-game question about social media and prices. Course links: prices aggregate information (Ch 1); adverse selection of liquidity providers (Ch 5); stale quotes and LVR (Ch 6–7); the Polymarket CLOB (Ch 9).

## 2. Data split
| Season | Role |
|---|---|
| 2024-25 | development: rules, windows and filters are tuned here only |
| 2025-26 + 2026-27 games dated on or before the cutoff written in `FROZEN.txt` | confirmatory: run once |

- **Split approved by Alicia** on Dec 17, 2026.
- **Disclosure:** the confirmatory set includes the 202 games of our earlier in-game holdout, which were used for a different (in-game) question. Results are reported with and without them.

**2023-24 is excluded** from both the primary analysis and development. The decision used market coverage only, with no price-move outcomes:

| Criterion (outcome-blind) | Threshold | 2023-24 | 2024-25 |
|---|---|---|---|
| Games with a findable game market | most of the regular season | 308 of 1,230 (bundled "dailies" listings only) | 1,271 |
| Games with any trade in the 48 h before tip-off | most games with a market | 77 | 1,265 |
| Median trades in the last 2 h | at least 30 | 3 | 81 |
| Share of games with a fresh price at tip-off (trade ≤ 30 min old) | at least 90% | 15% | 99% |

- **Disclosure:** the thresholds were written after the coverage table above was produced. They were not written in advance.
- **Use of 2023-24:** official-layer base rates only (no prices), labelled exploratory (§7).
- **The confirmatory set is unchanged** by this exclusion. No 2023-24 data enter it.
- **The earlier in-game holdout is unchanged.** Its 202 games were not rerun or modified. The 351 games evaluated in the earlier study are referred to as previously evaluated.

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
  - **its claim goes beyond the player's status before the change**, in direction s: for s < 0, SCALE(claim) < SCALE(before); for s > 0, SCALE(claim) > SCALE(before). For questionable → out, a post saying "doubtful" or "out" counts and one saying "questionable" does not, because that was already public. (`event_moves.claim_beyond`; the app's "confirmed later" label uses the same rule.)
  - it's observable in (max(T_off − 24 h, tip-off − 24 h), T_off + 30 min]. Social search windows start at tip-off − 24 h, so earlier time was never searched and cannot count as "no report" (approved Dec 18);
  - **it is assigned to the same game** as the event (`game_id`); a post about another game never counts (approved Dec 18).

**Moves** (all multiplied by s, so positive = the direction the news implies)
- **pre** = s·[p(T_off − 5 min) − p(T_start)]
- **post** = s·[p(T_off + 30 min) − p(T_off − 5 min)]
- **social_first** = T_soc ≤ T_off − 10 min

**Social-first means first on the platforms we monitor.**
- An event is social-first when the earliest observed report on a **monitored** social platform (Bluesky, Reddit; sources in §4a) comes at least 10 minutes before the official stamp.
- "Observed" means the post's `observable_utc` falls inside a window recorded in `collection_windows` with status `ok`. Months without collected posts for a platform are "not collected", never "no report".
- It does not mean "first on the internet". X/Twitter, team and reporter websites, television and private channels are not monitored, and a report there may come earlier. The social-first share is therefore a lower bound.
- Wording in every table, figure and app screen: "first seen on monitored social platforms". Never "first reported".

## 4a. Sources
**Social (monitored platforms)**
- **Bluesky:** public search API (Misimi's collectors).
- **Reddit:** r/nba, the 30 team subreddits, r/fantasybball and r/sportsbook.
  - Historical posts for 2024-25 through 2026-27 come from the **Arctic Shift search API** (per-subreddit, per-window queries). Bulk dumps (Pushshift, Academic Torrents) are not used.
  - The method is disclosed in the write-up.
- **Mastodon is not a monitored platform** (decided by Alicia, Dec 18, 2026, before freezing and before any H3 statistic or social-first share existed). Reasons, from the collection logs only: mastodon.social allows about 14 searches per minute, so the three seasons could not be completed in time (2026-27 not before Dec 18 midday); and volume is negligible (Oct 2025: 2 status claims vs 207 on Bluesky, 1 not on Bluesky; these are coverage counts, not outcomes). Mastodon months that are collected may be kept as supplementary data, outside coverage, T_soc, H3 and repeat grouping.
- **Same rules as Bluesky** for every platform:
  - Misimi's matching, claims and repeat grouping (`social/match.py`, `social/claims.py`, `social/dedup.py`), with no platform-specific treatment in H3;
  - removed or deleted posts are dropped;
  - if the archive captured a Reddit post more than 1 hour after it was created, only its title is used;
  - every search or listing window is logged in `collection_windows` (`ok`, `truncated` or `failed`);
  - author names and IDs are never exported; the app shows a link, a time, the claim and an excerpt of at most 280 characters.

**Markets**
- **Polymarket** trades are the price source for H1–H3.
- **Kalshi is market data, not social.** It goes only to `market_prices` (venue `kalshi`) and its collection windows. It never enters `social_posts`, T_soc or the social-first flag, and it is used only in the exploratory cross-venue lead/lag analysis (§7). The collector lives under `collectors/market/`.

## 5. Confirmatory hypotheses (Holm across three, one-sided α = 0.05)
| # | Claim | Statistic |
|---|---|---|
| H1 | The official report still moves the price | mean post > 0 |
| H2 | The price moves before the report | mean pre > 0 |
| H3 | Social-first events have smaller post moves | stratified difference: mean post (social first) − mean post (others) < 0 |

**H3 sample:** only events in games whose T_soc search windows are `ok` on every monitored platform, with the posts imported. Other events stay in H1 and H2 but are excluded from H3, and the number excluded is reported (sensitivity in §8). A missing window is "not collected", never "no report".

**H3 strata:** minutes tier (20–30, ≥ 30) × time from report to tipoff (≤ 3 h, > 3 h) × size of the status jump (one step on the §3 scale vs two or more). Bigger news is likelier to break on social media first and to move prices more, so the jump size is controlled.
- The stratum differences are combined, weighted by the number of social-first events in each stratum.
- Strata without both groups are dropped, and the drops are reported.
- The unadjusted difference is reported as secondary.
- **H3b (secondary, not in the Holm family):** the same stratified difference in the share of the total move that came before the report, pre / (pre + post), for events whose total move in the news direction is at least one tick (1 pt). Reported with a 95% CI. It is less sensitive to social-first news simply being bigger news.

**Economic significance:** every H1/H2 estimate is reported next to half the effective spread, measured per game as the median over 5-minute buckets in the 2 h before tip-off of VWAP(taker buys) − VWAP(taker sells) on the team-probability scale (`stats/spread.py`). An effect is called **economically significant for a taker** only if the mean move exceeds the median half spread. Statistical and economic significance are reported separately.

**Inference:** date-cluster bootstrap of the statistic (10,000 draws, seed 473); the one-sided p is shifted-null and floored at 1/(B+1).

**Reported for each hypothesis:**
- the estimate, 95% CI and Holm-adjusted p;
- n events, n dates, the date ICC and n_eff;
- MDE at 80% power.

**Equivalence:** a non-significant result is called "no meaningful effect" only if the 90% CI lies within ±1 percentage point. Otherwise it is "inconclusive".

## 6. Power
Reproducible: `python product/stats/power.py results/development/summary.json`. No confirmatory data enter these inputs.

- An earlier version of this section gave n_eff ≈ 620 for σ = 2.5 and δ = 0.5 points. That was an arithmetic error: those inputs give 155, and 620 corresponds to σ = 5. Misimi Sanni found it independently.

**Assumptions**
- **Test:** one-sided, normal approximation, because H1–H3 are directional (§5): z_α = z(1 − α). Two-sided numbers are shown for reference only. The 95% CIs in §5 are two-sided percentile intervals, and the equivalence rule uses a two-sided 90% CI (= two one-sided tests at 5%).
- **Significance:** α = 0.05. The strictest Holm step tests at α/3 ≈ 0.0167, so both levels are given.
- **Power:** 80%. **Effect size:** δ = 0.5 percentage points of win probability per event.
- **Variance** (per-event SD, 2024-25 development): post-report move σ = 2.05 pts; pre-report move σ = 2.60 pts. The planning value 2.5 and a conservative 4 are shown too.
- **Dependence:** events cluster by date; deff = 1 + (m − 1)·ICC. Development: deff = 1.30 for the post move (ICC 0.031) and 1.58 for the pre move (ICC 0.063). Raw events = n_eff × deff.

**H1 and H2 (one-sample means), one-sided**

| σ (pts) | n_eff at α = 0.05 | n_eff at α/3 | Raw events at α/3, post-move deff 1.30 | Raw events at α/3, pre-move deff 1.58 |
|---|---|---|---|---|
| 2.05 (post, development) | 104 | 148 | 192 | — |
| 2.50 (planning value) | 155 | 220 | 286 | 349 |
| 2.60 (pre, development) | 167 | 238 | — | 378 |
| 4.00 (conservative) | 396 | 564 | 731 | 894 |

Reference, two-sided n_eff (not pre-registered): σ 2.05 → 132 / 176; 2.50 → 196 / 262; 2.60 → 212 / 283; 4.00 → 502 / 670 (α = 0.05 / α/3).

**H3 (difference, social-first vs other events)**
MDE = (z₁₋α/₃ + z₀.₈₀) · σ · √deff · √(1/(nq) + 1/(n(1 − q))), with q the social-first share. This ignores the stratum weights, so it is a slightly optimistic floor. Development inputs: σ = 2.05, n = 1,791, deff 1.30.

| Social-first share q | 5% | 10% | 20% | 30% |
|---|---|---|---|---|
| MDE (pts), one-sided (pre-registered) | 0.75 | 0.55 | 0.41 | 0.36 |
| MDE (pts), two-sided (reference) | 0.82 | 0.60 | 0.45 | 0.39 |

- **H1 and H2** are adequately powered if the confirmatory sets contain roughly 200–400 eligible events with prices.
- **H3 depends on q.** The development mean post move is 0.42 pts, so a realistic H3 difference is at most of that order, detectable only if q is about 20% or more.

**Rules for recomputing H3 power (binding)**
1. **Recompute once,** when the 2024-25 social layer (all monitored platforms) is complete, using the 2024-25 social-first share q.
2. **No confirmatory data in the power inputs.** The only confirmatory-season quantity allowed is a count of eligible events, from timestamps only, never prices.
3. **H3 is fixed.** Hypothesis, statistic, strata, eligibility, windows and its place in the Holm family do not change, whatever the recomputed power.
4. **Underpowered H3 is still reported.** If the recomputed MDE exceeds 0.5 pts, H3 is still run once and reported in full; a non-significant result is "inconclusive (underpowered)", not "no effect". The TOST rule in §5 still applies.
5. **No sample selection.** The sample is never restricted (by platform, period, team or source) to raise power or significance.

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
- **Publication window vs strictly after it** (approved Dec 18): s·[p(T_off + 5) − p(T_off − 5)] and s·[p(T_off + 30) − p(T_off + 5)]; alternative post horizons +15 and +60 min; paired pre − post on the same events.

**Exploratory vs confirmatory labels**
- Every 2024-25 statistic is exploratory, including the development results (H1 +0.42 pts [0.30, 0.55]; H2 +0.62 pts [0.48, 0.80]; liquidity-provider loss; spread). Tables and figures carry "Exploratory (development, 2024-25)".
- Confirmatory results come only from the single run on 2025-26 and 2026-27 after freezing, labelled "Confirmatory (independent evaluation)".
- The two are never pooled, and never presented as if one replicated the other unless both labels are shown.

## 8. Sensitivity analyses
1. **T_off = the server's upload time** (`Last-Modified`), when it falls within 0–60 minutes after the stamp.
2. **10-minute VWAP** instead of the last trade.
3. **Game-clustered** instead of date-clustered bootstrap.
4. **Without the 202 earlier holdout games.**
5. **H3 with incomplete-coverage events kept** and counted as not social-first.
8. **Overlapping events** (approved Dec 18): several players in one report share one price move. (a) Only events that are alone in their (game, team, report); (b) one event per (game, team, report, direction).
6. **Placebo, shifted report:** T_off moved 3 h earlier, everything else unchanged. Expected ≈ 0.
7. **Placebo, no-change day:** for each event, the same team's nearest other game in the season with no status change for that team, with the report at the same time before tip-off and the same sign s. Expected ≈ 0. A clearly positive placebo means the windows themselves create signed moves, and H1/H2 are read with that caveat.

## 9. Known limitations (stated in every write-up)
- **X/Twitter is not collected,** because there is no free or permitted access. Most NBA news breaks there. "Social first" therefore means *first on the platforms we monitor*, not first anywhere, and H3 is biased toward the null.
- **Reddit comes from a third-party archive's search API** (Arctic Shift). Removed posts are dropped and late-captured posts keep only their title, so the earliest Reddit report is occasionally missed. Coverage is reported per season and platform (`results/DATA_QUALITY_REPORT.md` §5).
- **The report stamp may come before public availability.** Covered by sensitivity 1.
- **Trade-based prices are noisy in thin markets.** Only games with Polymarket markets are studied, and these skew toward high-profile games.
- **No real users were studied.** Usefulness is argued from measured adverse-selection costs and a stand-in-user workflow comparison, not from observed adoption.
