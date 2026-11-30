# Joint human validation and final technical handoff

Misimi Sanni and Alicia Cheng jointly reviewed the 100-post pilot validation sample. They classified **73 posts as relevant (73%)**, **26 as irrelevant (26%)**, and **one as unclear (1%)**. Every post received a relevance label. The joint process produced one shared assessment per post and provides no independent inter-reviewer agreement statistic.

The reviewers judged potential informational relevance to forecasting the ongoing game. The [classification guide](social_annotation_guide.md) records the criteria. Gameplay reactions and opinions about current performance can convey game information. The existing forecast experiments primarily use posting activity and attention measures. The joint classifications describe post content and provide no estimate of the predictive contribution of individual posts.

## Relevance by game

Rates use all reviewed posts in each game, including the one unclear post.

| Game (away–home and local date) | Reviewed | Relevant | Irrelevant | Unclear | Relevant share |
|---|---:|---:|---:|---:|---:|
| CHA–BKN, Oct 21 | 5 | 2 | 3 | 0 | 40.0% |
| CHI–MIL, Oct 23 | 14 | 6 | 8 | 0 | 42.9% |
| CLE–PHI, Oct 22 | 14 | 11 | 3 | 0 | 78.6% |
| DEN–OKC, Oct 22 | 14 | 12 | 1 | 1 | 85.7% |
| HOU–SAS, Oct 23 | 13 | 9 | 4 | 0 | 69.2% |
| MEM–UTA, Oct 26 | 14 | 9 | 5 | 0 | 64.3% |
| NYK–BOS, Oct 23 | 13 | 12 | 1 | 0 | 92.3% |
| TOR–MIN, Oct 25 | 13 | 12 | 1 | 0 | 92.3% |
| **Total** | **100** | **73** | **26** | **1** | **73.0%** |

## Information types

Percentages include unlabelled types in the denominator. The information-type field and game relevance record different aspects of the review.

| Type | All 100 posts | 73 relevant posts |
|---|---:|---:|
| Play reaction | 38 (38.0%) | 36 (49.3%) |
| Opinion | 26 (26.0%) | 22 (30.1%) |
| Availability report | 11 (11.0%) | 11 (15.1%) |
| Promotion | 7 (7.0%) | 3 (4.1%) |
| Other | 5 (5.0%) | 0 (0.0%) |
| Unclear type | 0 (0.0%) | 0 (0.0%) |
| Type unlabelled | 13 (13.0%) | 1 (1.4%) |

## Reconciliation and missing fields

- All 100 rows matched the archived sample and the collected pilot dataset by game slug and post URI. The source has 112 matching post-side rows representing those 100 pairs. There were zero duplicate submitted keys, unmatched posts, invalid category values, substantive text differences, or timestamp and matched-side discrepancies. Two text cells had spreadsheet line-ending changes. The integrated table uses the original text.
- No relevance labels were missing. Information type was blank on 13 rows, including one relevant row. Injured-team and novelty fields were each blank on 97 rows. The submitted per-row reviewer, notes, and source-reference fields were blank on all 100 rows. Joint review credit is recorded separately. The spreadsheet’s display-only `Post Link` column stays in the archived input.
- Three rows marked relevant also carried the promotion type. The audit flags these combinations for visibility and retains the reviewers’ classifications. The classification rule concerns generic promotions without meaningful game information.
- The sheet records **two candidate-new labels** (one availability report and one play reaction) and **one previously reported label** (one play reaction). All three are relevant and lack source references in the sheet. The two novelty entries on play reactions are flagged so they cannot be mistaken for injury findings. The candidate availability report remains unverified as to its novelty or first publication. These counts describe only the submitted labels.

## Figures and files

- [Relevance figure](../figures/fig_social_review_relevance.png) and [information-type figure](../figures/fig_social_review_information_types.png) are ready for projection. Labels show counts and percentages using denominators of 100 and 73, respectively.
- [joint_review.csv](../data/raw/social_validation/joint_review.csv) is the byte-for-byte submitted workbook export.
- [annotations.csv](../data/processed/social_validation_review/annotations.csv) joins the submitted labels to canonical post metadata and adds joint attribution. [audit.csv](../data/processed/social_validation_review/audit.csv) records row-level discrepancies and review flags.
- [relevance.csv](../data/processed/social_validation_review/relevance.csv), [relevance_by_game.csv](../data/processed/social_validation_review/relevance_by_game.csv), and [information_types.csv](../data/processed/social_validation_review/information_types.csv) contain the counts, denominators, and percentages.
- [completeness.csv](../data/processed/social_validation_review/completeness.csv) gives missing-field counts for all posts and relevant posts. [novelty.csv](../data/processed/social_validation_review/novelty.csv) gives novelty counts overall and by information type.
- [run_social_validation.py](../scripts/run_social_validation.py) and [test_social_validation_review.py](../tests/test_social_validation_review.py) are the integration entry point and synthetic tests.
- Updated documentation includes [README.md](../README.md), [final_project_status.md](final_project_status.md), [social_annotation_guide.md](social_annotation_guide.md), [final_replication_methods.md](final_replication_methods.md), and [final_social_methods.md](final_social_methods.md). This handoff is new.
- The preceding scoring-analysis commit adds the [66-game scoring handoff](scoring_reaction_66_handoff.md), source, tests, figures, and CSVs listed there. Its primary curve uses 7,451 eligible plays across 66 games. At +10 s the event-weighted estimate is +1.788 pp [1.553, 2.029], with a 95% whole-game bootstrap interval. The equal-game estimate is +1.773 pp [1.538, 2.009].

## Verification and reproduction

The original unlabelled sample, collected source data, existing forecasting results, and original research artifacts were preserved. The final analysis scripts use checked-in files and run offline after dependency installation. The suite passed **47 tests** in Python 3.14.4, including six new reconciliation cases and four scoring-analysis tests. The bar values, label text, and denominators were checked against the exported CSVs.

From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/run_scoring_reaction.py
.venv/bin/python scripts/run_social_validation.py
.venv/bin/python -m pytest -q
```

## Limitations and status

The sample was drawn approximately evenly from the eight pilot games, with five posts in the sparsest game and 13–14 in the others. It is a descriptive audit of collected posts and is neither a random sample of the full 66-game study nor representative of all Bluesky posts or other platforms. The labels reflect joint human judgement of potential informational relevance. Prediction from individual post content, exact timing of first publication, and independent reviewer agreement were outside this review’s scope. The scoring analysis has separate feed-timing and sample-selection limitations documented in its handoff.

Technical development is complete, subject to final team review.
