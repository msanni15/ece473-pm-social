# Phase 1 verification and Experiment 6 feasibility: summary

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

**Full details:**
- `docs/11_phase1_verification_report.md`
- `docs/12_search_methodology.md`
- `docs/13_experiment6_feasibility.md`

**Test sample:** no test game was evaluated. None of the six experiments has been started.

## 1. Is Phase 1 methodologically ready?
**Yes, with documented qualifications.**
- **Verified:**
  - the price reconstruction has no look-ahead (0 mismatches against an independent recomputation, across 121,110 game-minutes);
  - token mapping is correct;
  - every comparison uses identical rows;
  - inference is clustered by game;
  - the manifest is unchanged, and the test split is strictly later and untouched;
  - the power estimate (0.081% at 202 test games, from development data).
- **Qualifications:**
  - development and validation share dates;
  - the power estimate ranges from 0.05% to 0.10% depending on whether development or validation data are used to estimate variability;
  - the market + game model wins on RMSE but not on MAE (explained: mean vs median);
  - the relevance rule's quality rests on AI labels until humans label the 120-post sample.

## 2. Accept the 351-game sample and the 62 / 87 / 202 split?
**Yes, recommended.**
- **The split is clean.** The test games are strictly later, contain all of the frozen core 110 (107 eligible), and haven't been used.
- **"208 after Nov 10" counts Polymarket closed listings.** It is 207 games plus 1 duplicate, out of 210 NBA games played. The 3 missing games are still `closed=false` on Polymarket.
- **Optional, as a documented amendment:** add those 3 games once they close, or extend the test period past Dec 13 under the same rules.

## 3. Experiments that are feasible now (Bluesky + Polymarket + ESPN; 351 games)
| Experiment | Feasible now? | Notes |
|---|---|---|
| 1. Content analysis | **Yes** | Full post text is collected for all games. A rule- or lexicon-based classifier is free; an LLM classifier would incur API costs and needs your approval. Validate against human labels. |
| 5. Information timing | **Yes** | Second-level timestamps for trades and ESPN plays; created and indexed times for posts. ESPN appears to lag events by a few seconds (documented). |
| 4. Source credibility | **Partly** | Observable now: author ids, account age, custom-domain handles, and authors' history in earlier games. **Not available historically:** follower counts, and handles or display names as of game time. A curated list of journalists and official accounts must be built and fixed in advance. |
| 3. Information novelty | **Partly** | "Reaction vs not a reaction" can be measured from timing (posts after ESPN plays). **Verified** novel announcements (injuries, lineups) need a human-checked event list with external timestamps. Candidate keyword events are numerous, but verified ones are likely few, so power is limited. |

## 4. Experiments that need more data
| Experiment | Missing | Cost and blocker |
|---|---|---|
| 2. Cross-platform | A second platform | Reddit: free OAuth app credentials, which one of you must register. X: historical search is paid. Mastodon is too sparse. |
| 6. Cross-market | Political market data, Bluesky race queries, GDELT news, an event calendar | About 1–1.5 days of collection and engineering, plus pre-registration and a human relevance check. |

## 5. Markets suitable for Experiment 6
- **Political, specifically the 2026 US midterm state races:**
  - 14 eligible Senate races, for example Texas (Talarico vs Paxton, $21.8M), Michigan (El-Sayed vs Rogers, $13.7M), Alaska (Peltola vs Sullivan, $10.1M), Maine, Ohio and Iowa;
  - about 11 eligible governor races;
  - all binary, with candidate-name queries, the same resolution night, active Bluesky discussion and a GDELT news control.
- **Second option:** international elections (Brazil, Israel and others), which bring language and time-zone complications.
- **Cultural markets are not suitable:** only 4 genuinely cultural markets have ≥ $500k volume; they trade 0.1–8 times per hour; and Bluesky has almost no posts about them.
- **Caveat:** about 25 correlated races resolving on one night give low power, so Experiment 6 would be a descriptive comparison, not a powered test.

## 6. Decisions needed from you
1. **Accept** the 351-game sample and the frozen 62 / 87 / 202 split, and decide whether to add the 3 unclosed games later or extend the test period.
2. **Human relevance labels:** both of you label `review/relevance_review_TEMPLATE.csv`, following `review/ANNOTATION_GUIDE.md`, about 20 minutes each.
3. **Second platform:** register a Reddit API app, or approve paid X access, or drop Experiment 2.
4. **Classifier for content and novelty:** free rule- or lexicon-based, or approve LLM API costs.
5. **Experiment 6 scope:** US midterm races (recommended) or international elections, and acceptance that it's descriptive and runs after Dec 15.
6. **ESPN correction:** approve taking the game end and final score from ESPN's sequence order and header for Phase 2. It affects the 14 flagged games and doesn't change the split.
7. **The Dec 15 paper:** decide which Phase 1 findings to include. Recommended: the null result is robust to every correction and to 87 new games; the market model's gain is an RMSE-only effect driven by large moves; and the power limits.
