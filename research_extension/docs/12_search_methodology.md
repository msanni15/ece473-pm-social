# Standardised Bluesky search: method, coverage and validation status

> **Status update (Dec 15, 2026):**
> - The 202 NBA test games have since been evaluated **once**, for the pre-specified hypotheses, under `config/final_holdout_spec_APPROVED.json` (`docs/15_final_holdout_results.md`).
> - Statements below about the test games, and paths to review files, describe the state when this document was written. The current human-validation package is `review/human_validation/`.
> - The master summary is `MASTER_RESEARCH_SUMMARY.md`.

## Method (frozen in `config/phase1_config.json`, version `std1`)
1. **Same query types for every team:**
   - the quoted full name, e.g. `"Miami Heat"`;
   - the bare nickname, e.g. `Heat` (`Blazers` for Portland);
   - one common short name where one exists: Sixers, Cavs, Mavs, Wolves, OKC, Dubs, Pels and Grizz.
2. **Search windows:** each query runs in one-hour windows over 2 hours before to 3.5 hours after the scheduled tip. A window that returns a full page (100 posts, the API's unauthenticated limit) is split into 15-, 5- and 1-minute windows. A failed request marks the window missing, never zero.
3. **Deduplication:** one record per (game, team side, post), listing every query that found it.
4. **One relevance rule for every team:**
   - posts found by the full-name query are kept;
   - posts found only by the nickname or short name are kept if they mention basketball or game terms, the opponent, the team's city or a score, and don't mention another sport.
   - Every retrieved post is stored either way, so other rules can be applied later.
5. **Timing:** each post is assigned to a minute by the time it became observable, max(created, indexed).

## Effect on coverage across teams
`results/phase1/verification/team_coverage.csv`

| | Original queries (66 games) | Standardised (66 games) | Standardised (351 eligible games) |
|---|---:|---:|---:|
| In-game posts per minute: highest-coverage team ÷ lowest | **53×** | 6.7× | 4.2× |
| Average, teams originally searched by nickname | 0.53 | 0.62 | — |
| Average, teams originally searched by full name | 0.041 | 0.38 | — |
| Team-games with zero in-game posts | 1.5% | 0% | 0% |

- **What was fixed:** most of the remaining differences between teams now plausibly reflect real differences in attention. Philadelphia, Golden State, Minnesota, Boston and New York are highest, at 0.7–0.9 per minute. Charlotte, Memphis, Phoenix, Washington and Brooklyn are lowest, at 0.2 per minute. That is genuine attention, not a choice of search term.
- **What it cost:** a few teams that were already searched by nickname now have *fewer* retained posts. Boston went from 1.09 to 0.79 per minute, Denver from 0.97 to 0.60 and New York from 0.95 to 0.65. This is the rule's recall cost (below).

## Validation: two different questions
| Question | What answers it | Status |
|---|---|---|
| **Relevance of retrieved posts** (precision, and how many relevant nickname-only posts the rule drops) | Labelling a stratified sample of retrieved posts | **Preliminary:** AI-assisted labels on 120 posts give precision of about 84% with the rule (about 67% without it), and estimated recall of about 66% among nickname-only posts. **Human labels are pending** (`review/ANNOTATION_GUIDE.md`). The existing 100-post human review (the original queries) gave 73% relevant. |
| **Historical search coverage** (the share of all relevant Bluesky posts that search returned) | A complete reference stream, such as the Bluesky firehose, recorded live | **Can't be measured historically.** Search returns indexed posts only, and the firehose can't be replayed for past dates. What we *can* show: no failed or still-full windows, and 98% of posts recovered when the same query was re-run weeks later. These show the *collection* was complete for what search exposes, not that search exposes everything. A future live recording would measure it. |
