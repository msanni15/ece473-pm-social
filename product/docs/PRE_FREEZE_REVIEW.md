# Pre-freeze review (Dec 18, 2026)

**Scope:** Misimi's external-review points (control groups, economic significance, replay, answer key, study parity, framing), plus Alicia's request for a readiness and rubric review.
**Status:** the spec is **not frozen**, and nothing below has touched a confirmatory season. Every number here is development data (2024-25), labelled exploratory. No H3 statistic and no social-first share has been computed. The H3 power recompute waits until Reddit and Mastodon 2024-25 are imported.

## 1. Verified issues and what was done

| # | Issue | Verified? | Status |
|---|---|---|---|
| 1 | **Replay showed later confirmations early.** Cluster labels ("confirmed later", "contradicted", "never confirmed") were computed with hindsight, so a replay at 5 pm could show a 6 pm confirmation. | Yes (`social_join.game_clusters`, all four views) | **Fixed.** The export adds `resolved_utc` (when the deciding report was public). The app's `statusAt(c, asOf)` shows "Not yet official" until then; during replay "never confirmed" becomes "not yet official". The browser check still needs to run against the new export. |
| 2 | **A repeated "questionable" post counts as breaking "out".** The T_soc direction rule (spec §4) accepts any claim on the same side of the 2\|3 split, so for questionable→out a post saying "questionable" (already public) counts as social-first. The cluster labels in `social_join._side` have the same flaw. | Yes (`event_moves.first_social`, `social_join._side`) | **Fixed** (spec §4): `event_moves.claim_beyond` is used by T_soc, the app's event panel and the cluster labels; regression tests added. |
| 3 | **Missing coverage read as "no report".** H3 puts events from games with failed or uncollected windows into the comparison group. | Yes (`first_social` ignores coverage) | Month-level gate **fixed:** the confirmatory run now refuses unless every monitored platform (not just Bluesky) has posts for every month. Game-level exclusion **fixed** (spec §5 H3 sample; sensitivity §8.5). |
| 4 | **Study answer key is circular.** It is built from the same export Courtside displays, so pipeline errors become "correct" answers (T2 inherits issue 2; T3 uses our dedup as truth; T4 has a hard 50% cut). | Yes | **Fixed in part:** `eval/user_study/verify_answer_key.py` re-derives T1 from raw PDF text without our parser, and writes a two-person hand-check sheet for T2–T4. T4 items with a share of 0.4–0.6 are flagged AMBIGUOUS, to be dropped or to accept either answer, decided before any session. |
| 5 | **Study conditions differed on Reddit.** The guide said neither condition includes Reddit. | Yes | **Fixed:** both conditions include Bluesky, Mastodon and Reddit. The kit must be built after Reddit 2024-25 is imported. |
| 6 | **Bid-ask bounce could create H1.** Prices are last trades in 1-cent ticks, so one-sided selling after bad news moves the last trade to the bid with no move in the price level. | Checked: **not the driver** | `stats/spread.py`: on 1,682 events, the bounce-robust price (midpoint of the last buy and last sell) moves +0.420 pts against +0.425 for the last trade. |
| 7 | **Claims about a different game.** Late fantasy reposts on back-to-backs ("X ruled out Thursday vs Pistons") were attached to the wrong game. | Yes (Misimi's audit of 2024-25 Bluesky claim posts: 0 after tip-off, 0 more than 24 h before; 326 (4%) name another game day or opponent, about 90% genuinely the wrong game) | **Fixed** in `social/match.py` (rule `player_v2`: such claims become `none`); all Bluesky seasons relabelled. The fix came from a development-season audit before any H3 or confirmatory result. Re-import and rerun development pending. |
| 8 | **The gold sample differs from `sample_gold.py`.** Misimi drew 75 Bluesky claim posts (`availability_claim != none`; pandas sample, 25 with seed 473, then 50 with seed 474); the Reddit half follows the same way. | Yes | The sample estimates **precision among claim posts only, not recall**. `score_gold.py` reports this scope. Labelling rules are fixed in `eval/LABELLING_RULES.md`, agreed before labelling. |
| 9 | **About half of OKC's 2024-25 games had no market.** Polymarket tagged their game-winner markets (e.g. "Thunder vs. Raptors") as `totals`, so the moneyline selector excluded them. This was found when Misimi's hand-checked worked example (Poeltl, Dec 5, 2024) had trades on Polymarket but showed "no market" in the app. | Yes (50 games, all Thunder, all 2024-25; none in 2025-26 or 2026-27) | **Fixed** in `polymarket_collect.mislabelled_moneyline`: exactly one plain "<Team> vs. <Team>" market whose outcomes are the two teams, with tokens matched by label. 49 games recovered; 7 remain excluded with recorded reasons. Only the missing games were collected, so existing rows are unchanged. Development (exploratory) only; Misimi's hand-checked prices match the collected minute prices. |
| 10 | **Reddit coverage could never count.** The H3 coverage rule expected one collection run per game (`<platform>-<game_id>`). Reddit's archive runs are one window per subreddit per month (`reddit-archive-YYYY-MM`), so no game would ever have counted as Reddit-complete, and the H3 sample would have stayed empty. | Yes (found when importing Reddit 2024-25, before any H3 result) | **Fixed** in `social_join.coverage`, implementing spec §5 as written (every window ok on every monitored platform). For month-long windows, a game is Reddit-complete only if, for every subreddit searched, ok windows cover its whole social window (tip-off − 24 h to tip-off + 30 min) with no gap. A failed window or a gap makes it partial. Tests added. |

## 2. Spec changes (approved by Alicia Dec 18 and written into the draft)
These were written after seeing development H1/H2 values and before any confirmatory outcome or any H3 statistic. The spec text should say so.

- **A. T_soc claim rule (fixes issue 2).** A post counts toward T_soc only if its claim goes *beyond the status before the change* in direction s: s < 0 needs SCALE(claim) < SCALE(before); s > 0 needs SCALE(claim) > SCALE(before). For questionable→out, "doubtful" or "out" counts and "questionable" does not. Use the same rule for the app's "confirmed later" label.
- **B. Coverage (fixes issue 3).** H3 uses only events whose game has `ok` windows on every monitored platform for the T_soc window. Other events are excluded from H3 (not from H1/H2), and the counts are reported. A sensitivity analysis keeps them as "not social-first".
- **C. H3 comparison group.** "Other" currently pools social-after-official, no post found, and (until B) not collected.
  - **Confounding:** social-first news is likely bigger news (stars, larger status jumps, earlier in the day), and bigger news moves prices more. Today's strata (minutes tier × time to tip) miss the size of the status jump.
  - **Proposal:** add jump size (|after − before| = 1 vs ≥ 2) to the H3 strata.
  - **Proposal:** add a secondary estimand, the difference in the share of the total move that came before the report, pre / (pre + post), between groups. It is less sensitive to social-first news simply being bigger.
- **D. Placebo controls for H1/H2 (§8).**
  - (i) Pseudo-events: the same team and clock time on a day with no status change for that team, signed like real events.
  - (ii) Shift T_off back by 3 h.
  - Both should give about 0. They check that the windows and the 30-minute staleness rule do not produce positive signed moves on their own.
- **E. Economic significance (§5/§7).** Report every H1/H2 estimate next to the half effective spread (trade-side estimate, `stats/spread.py`). Call an effect "economically significant for a taker" only if the mean move exceeds half the spread.
- **F. Framing (§1, Misimi's suggestion; recommended).**
  - **Primary question:** how efficiently does Polymarket absorb injury information? (H1: still moving at the report; H2: moving before it; plus the cost comparison in E.)
  - **Explanatory question:** does advance reporting on monitored social platforms explain the differences? (H3 and the secondary estimand in C.)
  - **H3 stays registered and reported** whatever it shows. The framing must not demote H3 after its result is known, which is why it has to be fixed before freezing.

## 3. Development findings relevant to the framing (exploratory, 2024-25)
- **H1:** post-report move +0.42 pts [0.30, 0.55]. **H2:** pre-report move +0.62 pts [0.48, 0.80].
- **Effective spread** (trade-side estimate, 828 games with both sides trading): median **1.0 pt** (IQR 1.0–1.0), i.e. one tick. Roll gives 1.71 pts.
- **A taker who acts at the report** keeps −0.11 pts on average before fees (post move minus half spread; an upper bound).
- **Reading:** the report still moves the price in a statistically detectable way, but by less than the cost of trading on it. Most of the news is in the price before the report, which is evidence of efficient incorporation.
- **Liquidity providers are the people this costs:** the exploratory LP-loss measure (§7) is the economic case for the product.

## 4. Outstanding engineering issues
1. **Rerun the browser check** against the new export (replay statuses, mobile layout). Playwright must be reinstalled in `~/.venvs/courtside`.
2. **Rerun the technical evaluation (E1–E6)** with 2024-25 and full 2025-26 social data.
3. **Make the app reuse the stats rule:** once A is approved, `social_join._side` must use the same rule as `first_social`.
4. **Daily workflow** is written but inactive (needs the merge and approval).
5. **Deployment** is not done (needs approval, because it publishes data).
6. **Official reports 2019–24** are still downloading (official-layer base rates only).

## 5. Missing evaluation metrics
| Metric | Why it matters | Status |
|---|---|---|
| Gold-label κ and the relevance and claim precision and recall | The only direct accuracy check of the social layer | Waits for Reddit 2024-25, then both label all 300 |
| Social claim confirmation rate by platform (confirmed later / contradicted / unconfirmed) | Source reliability | Computed in `lab.json`; must be recomputed after fix A |
| Lead-time distribution by platform | Value of monitoring | Computed; recompute after A |
| Coverage completeness per platform, season and month | Denominators | `data_report.py` §5 |
| Placebo moves (D) | Control for H1/H2 | Proposed |
| Effective spread vs moves (E) | Economic significance | Development done |
| User study: time to first correct answer, accuracy, completeness | Real-world value | Kit ready; needs participants after Reddit 2024-25 |
| Ablations (no social / no dedup / no market) | Which component adds value | `eval/ablations.py` exists; rerun after A and B |

## 6. Review against the grading criteria
No rubric file is in the repo. This uses the course guide ("what is new, the exact value it offers, and full tests"; 4 pages, results first) and the presentation feedback (60/100: unclear goal; slow aggregate counts; baseline not tied to market behaviour; null not analysed rigorously; not ambitious enough).

| Criterion | Where we stand | What would still weaken the case |
|---|---|---|
| **Clear, relevant goal** | Strong if framing F is adopted: market efficiency around injury news, with social reporting as the explanation | Leading with "social media predicts prices" again |
| **Baseline tied to market behaviour** | The baseline is the price itself (pre vs post report) and the trading cost (spread). No longer post counts. | Placebos (D) not yet run |
| **Rigor of nulls** | Pre-registration, one-sided tests with Holm, TOST, the H3 power rule, labels | Freezing before A–C, which bake in known flaws |
| **Real-world value** | LP loss, spread comparison, replayable ledger, the controlled user comparison | No real users yet. Value is argued from measured costs plus a stand-in user comparison; say so and don't claim adoption. |
| **Ambition and novelty** | Cross-source event ledger with no-leakage replay; competitors (RotoWire, Unabated, PolySays) don't join official changes, social timing and prediction-market reaction | SmartStake, Lychee and Convicta are unverified; the student must check them or drop them from the report |
| **Full tests** | 156 automated tests, technical evaluation E1–E6, contract checks, freeze lock | Gold labels and the user study not done yet |

## 7. Freeze record (Dec 18, 2026)
- **Approved by Alicia** after the confirmatory input gate passed and the one-time H3 power recompute ran: confirmatory MDE 0.33 pts (one-sided, Holm-strictest), within 0.5, so the TOST rule in §5 applies as written.
- **Frozen at 08:40 ET** (commit 50e1a80). `spec/FROZEN.txt` holds the spec SHA-256 `ebc64ac03c8ec9e2017163fe09380ba7737b662fefa5bf7e03c34e87bdd8b363` and the cutoff `2026-12-17`. No addendum exists.
- **Cutoff rule.** The spec does not name a date, so the cutoff was set to the last game date on which every played confirmatory game had complete monitored-social coverage (Bluesky and Reddit collection windows) and official events. That was Dec 17, 2026; Dec 18 games had not been played.
  - **Decided from coverage counts only**, at about 08:35 ET on Dec 18, before the confirmatory run started (08:40) and before any confirmatory outcome, price move or H3 statistic existed. Alicia agreed to the date after the freeze and before any result.
- **Results:** the version the spec names, with the 202 earlier holdout games included, is the main result. The version without them is the sensitivity check (spec §2), whichever way the numbers come out.
