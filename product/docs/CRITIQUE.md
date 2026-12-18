# Courtside: critique from the course staff's perspective

Written Dec 17, 2026 as an adversarial review: what Prof. Viswanath, Niusha or Kaya would most likely challenge. Each item says how serious it is and what was done about it. Items marked **open** stay open until they are fixed or explicitly accepted as limitations in the report.

| Severity | Meaning |
|---|---|
| **A** | Could invalidate a headline result |
| **B** | Weakens the result or how it should be read |
| **C** | Presentation or engineering |

## 1. Identification and measurement
| # | Issue | Sev. | Status |
|---|---|---|---|
| 1 | **Report cadence mismatch.** From about Dec 2025 the NBA publishes every 15 minutes, but the first downloads were on the hour only. Changes would have been dated up to 45 minutes late, which inflates "the price moved before the report" (H2) in exactly the confirmatory seasons. | A | **Fixed.** The downloader picks 15-minute times automatically in that era and is backfilling them. |
| 2 | **The report stamp might not be when the report became public.** If the PDF appeared minutes after its stamp, part of the "pre" move could really be after publication. | B (was A) | **Mitigated, and mostly ruled out.** Checks on Dec 17, 2026 show the server's upload time is 3–4 seconds after the stamp, for both a 2021 report and a 2026 one. Upload times are now saved for every download (and backfilled for earlier downloads by `backfill_published.py`). A pre-registered sensitivity analysis uses them. |
| 3 | **The "pre" window had no fixed length.** It ran from the previous report, sometimes a day earlier, so it mixed news effects with ordinary drift. | A | **Fixed.** Capped at 2 hours (spec §4); tested. |
| 4 | **H3 confounded by player importance.** Stars get more social coverage and bigger moves. | A | **Fixed.** H3 is now stratified by minutes tier × time to tipoff, with the raw difference as secondary; a test shows the raw version gets confounding wrong. |
| 5 | **The confirmatory set kept growing** (2026-27 "to date"). | A | **Fixed.** A cutoff date is recorded in `FROZEN.txt`, and the runner filters on it. |
| 6 | **Assignment moves aren't news.** G-League, two-way and on-assignment entries add noise. | B | **Fixed.** Excluded before testing (spec §3). |
| 7 | **News breaks on X, which isn't collected.** "Social first" can only mean first on Bluesky, Reddit or Mastodon. | A (for H3) | **Limitation**, stated in the spec (§9) and on the app. H3 is biased toward the null, so a null H3 means nothing about X. |
| 8 | **Reddit history is unavailable through the API.** H3 in 2025-26 rests mainly on Bluesky. | B | **Limitation.** Archive dumps are pending Alicia's decision on the terms. |
| 9 | **Prices from last trades are noisy in thin markets.** | B | **Mitigated.** A 30-minute staleness rule, a 10-minute VWAP sensitivity check, and drop counts are reported. |
| 10 | **Selection on Polymarket listings:** markets exist mostly for high-profile games. | B | **Limitation.** Report which games have a market vs all games (from the base rates). |
| 11 | **Several events per game and date are correlated.** | B | Date-cluster bootstrap, n_eff from the ICC, and a game-cluster sensitivity check. |
| 12 | **The 202 earlier holdout games are in the confirmatory set.** | B | Disclosed, with a sensitivity analysis that excludes all 208 test-split games. The earlier frozen holdout files are read only, never modified. |
| 13 | **Roster spells use later box scores** (each spell's end date). | C | Affects name matching only, never prices or outcomes. Documented. |

## 2. Statistics
| # | Issue | Sev. | Status |
|---|---|---|---|
| 14 | **One-sided tests could look convenient.** | C | The direction is fixed in the spec before any confirmatory data is seen. Two-sided CIs are also shown. |
| 15 | **Power was a guess** (σ = 2.5 points). | B | **Open.** It will be replaced by the 2024-25 estimate before freezing. |
| 16 | **A null could be over-read again.** | B | ±1-point TOST: a null is "no meaningful effect" only when equivalence holds, otherwise "inconclusive". |
| 17 | **Statistical vs economic size.** | B | **Mitigated.** Roll spread estimate (history) plus live order-book spreads from Dec 17, 2026; moves are compared with spreads. |
| 18 | **Forking paths in the development season.** | B | Only 2024-25 is explored. Confirmatory code is frozen by hash and can run once; enforced in code and tested. |

## 3. Product and course fit
| # | Issue | Sev. | Status |
|---|---|---|---|
| 19 | **"Who uses this?"** No real users. | A (for the product claim) | **Partly mitigated.** A stand-in-user workflow protocol (`eval/USER_STUDY_PROTOCOL.md`), and value measured directly as liquidity providers' losses before official reports (spec §7, course Ch 5–7). The report must not claim adoption. |
| 20 | **"Live" means a refresh every 2 hours,** useless for real trading. | B | **Limitation.** Presented as a research demo. A real product would need streaming: the order-book websocket plus the PDF poller every minute. |
| 21 | **Can a student project's spreadsheet replace it?** | B | The hard-to-copy parts: matching 2020-onwards official reports, social posts and wallet-level trades at the event level; positional PDF parsing; leakage-safe replay; frozen evaluation. |
| 22 | **Course tie-in shouldn't be decoration.** | B | **Addressed.** Adverse-selection cost (Ch 5) and the stale-quote loss (Ch 6–7) are *measured*, not just cited; the order book and complete-set pricing come from Ch 9. |
| 23 | **The earlier project's problems repeating:** vague goal, slow signal, no baseline. | A | The goal is one sentence: *when does availability news reach NBA prediction-market prices, and what does that cost liquidity providers?* The signal is event-level. The baseline is the official report itself. |

## 4. Data ethics and access
| # | Issue | Sev. | Status |
|---|---|---|---|
| 24 | **Rate-limit incident with the NBA CDN.** | B | **Fixed and disclosed** (DEVLOG): polite single-threaded rate, canary checks, stop on refusal, no evasion. |
| 25 | **Wallet-level data is pseudonymous personal data.** | B | Kept private; profile fields are dropped at collection; the app shows only size-bucket aggregates; tested. |
| 26 | **Post text and author IDs.** | B | Private; excerpts are ≤ 280 characters plus a link; tested. |
| 27 | **Reddit and Polymarket terms.** | C | Free, non-commercial API use; Reddit archives are not used without approval. |

## 5. Engineering
| # | Issue | Sev. | Status |
|---|---|---|---|
| 28 | **No CI.** | C | **Open.** Add `pytest` to the workflow once Alicia approves enabling Actions. |
| 29 | **Raw data isn't in git.** | C | `DATA_MANIFEST.csv` (hashes and row counts) plus a `--check` mode. |
| 30 | **The PDF parser was checked by eye on 4 files only.** | B | **Open.** An automatic cross-check against pdfplumber table extraction on the older (spaced) layout, plus a human spot-check of 20 modern reports. |
