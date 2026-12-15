# Human validation: start here

**Who this is for:** Alicia and Misimi, as annotators.

**Why it exists:**
- Every content, sentiment, novelty, credibility and author-role feature in the experiments was produced by automated rules.
- None of them has been checked by a person.
- This package measures how reliable those automated classifications are.

## Ground rules
1. **Independent assessment only.**
   - The forecasting models have already been evaluated once on the 202 test games.
   - Your labels **will not be used to change any feature, model or result** of that evaluation.
2. **Any re-analysis that uses corrected labels is exploratory.**
   - It must be labelled as exploratory.
   - It would need a new, untouched sample of games for any confirmatory claim.
3. **Label blind and independently.**
   - The automated labels are stored separately in `research_extension/review_sealed/`. That folder is on Alicia's machine only and is never committed to git.
   - Don't open them. Don't discuss items with each other until you have both finished a file.
4. **Only edit your own folder:** `alicia/` or `misimi/`.
   - Fill in only the empty label columns plus `notes`. Don't edit IDs, text or evidence columns.
   - Leave a cell blank if you can't decide, and say why in `notes`.

## What to label, in priority order

| Priority | File (in your folder) | Items | Who labels | Time each | Why it matters |
|---|---|---|---|---|---|
| **P1a** | `P1a_content_sentiment.csv` | 200 posts | **Both**, all rows | ~45 min | CONTENT features are part of the only supported test result (5-minute volatility, `A2 + ACT + CONTENT`). Most of that gain appears when CONTENT is added to ACT (−0.38%, versus −0.05% for ACT alone). CONTENT is also in H1 and H8. |
| **P1b** | `P1b_relevance.csv` | 120 posts | **Both**, all rows | ~20 min | The relevance rule decides which posts enter **every** social feature. Without it, the original activity features become significantly worse. The 120-post check has only AI labels so far. |
| **P2a** | `P2a_credible_injury_devval.csv` | 76 posts | Stage A: **both**, all rows. Stage B: **Alicia** | ~25 min + B | These are the development/validation events behind the exploratory +0.049 one-minute signal. |
| **P2b** | `P2b_credible_injury_test.csv` | 103 posts | Stage A: **both**, all rows. Stage B: **Misimi** | ~30 min + B | These are the test events behind the replication, which was not confirmed (+0.049 [−0.004, +0.107], placebo p = 0.055). The labels tell us whether those events were real credible injury news. |
| **P3a** | `P3a_novelty.csv` | 150 candidates, in priority order | **Alicia** all rows; **Misimi** rows 1–40 (for agreement) | 60–90 min / ~20 min | This tells us how to read the null novelty result (H3). |
| **P3b** | `P3b_author_roles.csv` | 200 accounts, in priority order | **Misimi** all rows; **Alicia** rows 1–40 (for agreement) | ~45 min / ~10 min | This tells us how to read the null credibility result (H4) and checks the "credible source" rule used in P2. |

**If time is short:**
- Finish P1a and P1b, then Stage A of P2b, then Stage A of P2a.
- P3 files are in priority order, so a partial file is still useful.

**Stage A and Stage B (P2 files):**
- **Stage A** has the four columns starting `A_`. They are quick and need only the post and its link.
- **Stage B** has the columns starting `B_`. It is the source search. Do it only for rows where *you* answered `A_is_injury_or_availability_news = yes` **and** `A_author_is_credible_nba_source = yes`.

**Instructions for every column:** [`ANNOTATION_GUIDE.md`](ANNOTATION_GUIDE.md).

## When you've finished
1. **Commit or send your folder to Alicia.** Your labels go in `alicia/` or `misimi/` only. They are kept separate from the automated labels.
2. **Disagreements (optional).** After you have both finished a file, you may settle disagreements together.
   - Put only the settled rows, with the same columns, in `resolved/<same file name>`.
   - Unsettled disagreements are left out of the consensus. They are not guessed.
3. **Scoring** (Alicia's machine, because it needs the sealed automated labels), run from `research_extension/code`:
   ```bash
   ../.venv/bin/python score_human_validation.py      # P1a, P2a, P2b, P3a, P3b
   ../.venv/bin/python score_relevance_review.py ../review/human_validation/alicia/P1b_relevance.csv \
       ../review/human_validation/misimi/P1b_relevance.csv   # add --resolved ../review/human_validation/resolved/P1b_relevance.csv if used
   ```
4. **Outputs:**
   - `results/human_validation/human_validation_metrics.{json,md}`: agreement and Cohen's kappa between you, plus accuracy, precision and recall of each automated classification against your consensus.
   - `results/phase1/query_validation/human_review_metrics.json`: relevance.
   - These are reported *next to* the forecasting results as reliability evidence. They don't replace any forecasting result.

## Folder layout
```
human_validation/
  README.md             this file
  ANNOTATION_GUIDE.md   column-by-column instructions for all five tasks
  alicia/               Alicia's label files (P1a, P1b, P2a, P2b, P3a, P3b)
  misimi/               Misimi's label files (same rows and IDs)
  resolved/             optional: rows you settled together after labelling
../archive/             the original blank files from Phases 1 and 2, kept unchanged (same rows and IDs)
../../review_sealed/    automated labels and sampling strata (Alicia's machine only; not in git)
```

**How the files were built:** `code/prepare_final_human_validation.py`.
- Every existing sample keeps its rows, IDs and order. Labels already typed into an old copy in `../archive/` can be pasted across row for row.
- **P2b is new.** It contains the 103 test-game posts, making up 100 event-minutes in 64 games, that make up the pre-specified credible-source replication. They were selected with exactly the event-study rule.

**Privacy:** these files contain public Bluesky post text, handles and account bios. Don't post them outside the project, and don't add follower counts or other personal details.
