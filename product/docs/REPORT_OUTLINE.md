# Report outline (4 pages, results first)

Headings and what each section uses. No prose: the report is written by Alicia and Misimi. "Row n" means row n of `REPORT_NUMBERS.md`.

## Title and abstract (~0.25 page)
- Product name; the question; headline confirmatory results (rows 2, 4, 16, 17); economic significance (rows 9–11); one line on what the product is.

## 1. Results (~1.5 pages)
### 1.1 How efficiently Polymarket prices injury news (H1, H2: confirmatory)
- Table 1: H1, H2 with CI, n, n_eff, Holm p, label; main and without the 202 holdout games (rows 2–5).
- Sensitivities (row 6); placebos, including the H2 3 h placebo that is not zero (rows 7–8).
- Exploratory timing: most of the post-report move comes in the first 5 minutes (`exploratory_horizons.post_0_5`: +0.54 of +0.61 pts).
### 1.2 Economic significance
- Spread, taker after the report before fees, pre-report move minus half the spread (rows 9–11).
- Liquidity providers' loss per event, plus the de-duplicated total (rows 13–14; §7, exploratory).
- Statistical ≠ economic: every H1–H3 effect is under one tick.
### 1.3 Does advance social reporting explain the differences? (H3: confirmatory; H3b: secondary)
- H3 result and label; without-holdout; sensitivities (rows 15–19).
- H3b (row 20), labelled secondary.
- Social-first share and lead time (row 21).
- Figure 2: event path, development (row 22; label it exploratory).
### 1.4 Development vs confirmatory
- The "differences" list in REPORT_NUMBERS, reported as found. Development is exploratory; the confirmatory run is the test.

## 2. The product (~0.75 page)
- What it is: event ledger, game view, feed, replay without leakage, Lab.
- Figure: Poeltl case (row 23), or a screenshot of the event page.
- Course links: Ch 1 (prices aggregate information), Ch 5 (adverse selection), Ch 6–7 (stale quotes, LVR), Ch 9 (CLOB).

## 3. Evaluation (~0.75 page)
- Social-layer accuracy: gold labels, precision only (rows 24–28).
- Ablations: what each layer adds (rows 29–34).
- Technical evaluation and data checks (rows 35–45).
- User study: sessions run, pilot wording if n < 8, every individual value (row 49); answer-key check (row 50).

## 4. Method and pre-registration (~0.5 page)
- Data sources and seasons (row 47); the freeze, hash, cutoff and when it was decided (row 46).
- Hypotheses, Holm family of 3, ±1 pt equivalence rule, power recompute (row 18).
- Earlier in-game work: 351 previously evaluated games; the 202-game holdout not rerun (row 48).

## 5. Limits (~0.25 page)
- Stand-in participants; historical replays; manual packet pre-filtered.
- No adoption data.
- Social-first share differs between seasons (35% vs 17%).
- Taker result is before fees and an upper bound; the H2 placebo is not exactly zero.
- Social coverage: Bluesky and Reddit only (no X/Twitter).
