# Human validation (streamlined): start here

**Who this is for:** Alicia and Misimi, as annotators.

**Time:** about **110 minutes each** for the core tasks.

**What it is:** an independent check of how reliable the automated social-media classifications are.

## Ground rules
1. **Reliability only.** Your labels will **not** be used to change, refit or re-evaluate any forecasting model. Any re-analysis with corrected labels is exploratory and would need new, untouched games for confirmation.
2. **Same rows for both of you.** Each annotator gets identical rows in the same order. Label **independently**, and don't discuss items until you've both finished a task.
3. **Blind.** Automated labels, sampling strata and weights are sealed in `review_sealed/validation_v2/`. That folder is on Alicia's machine only and is never committed.
4. **Private.** The annotation files contain public Bluesky post text, handles and bios, so they are **not in GitHub**.
   - They are shared privately as `ece473_human_validation_private.tar.gz`; checksums are in `SHA256SUMS_private.txt`.
   - Extract the archive into `research_extension/review/human_validation/private/`. That folder is git-ignored.
   - Return your completed folder privately (Drive or email), never by commit.
5. **The sampling procedure was frozen before any sample was drawn:** `config/human_validation_sampling_protocol.json`. Its SHA-256 is in `logs/experiment_log.md`.
6. **Identical samples are verifiable.** `sample_manifest.csv` lists each item's ID and a hashed key, so you can check you both received the same rows.

## Core tasks, in priority order (`private/<your name>/`)

| # | File | Items | Time | Sample | Why it matters |
|---|---|---|---|---|---|
| **T1** | `T1_content_sentiment.csv` | 80 posts | ~40 min | Stratified random sample of all 37,286 in-game posts in the 351 games. Each of the 8 automated content categories has at least 6 posts; the rest are allocated proportionally. Weighted back to the population. | CONTENT features drive most of the fragile 5-minute volatility result. They are also in H1 and H8. |
| **T2** | `T2_relevance.csv` | 120 posts | ~20 min | The existing stratified relevance sample, unchanged | The relevance rule decides which posts enter **every** social feature. So far it has only AI labels. |
| **T3** | `T3_credible_injury.csv` | 30 posts | ~20 min | Random: 20 of the 101 test posts behind the event-study replication, plus 10 of the 76 development/validation candidates | Tells us whether the "credible-source injury" events were real (the replication was not confirmed). |
| **T4** | `T4_novelty.csv` | 20 posts | ~15–20 min | Simple random sample of all 698 "potentially novel" in-game posts | Tells us how to read the null novelty result (H3). |
| **T5** | `T5_author_roles.csv` | 20 accounts | ~12 min | Random: 10 of 397 automated-"credible" authors, plus 10 of 7,159 others | Tells us how to read the null credibility result (H4), and checks the rule used in T3. |

**If you have less time:** do T1 and T2 first. They cover the classifications behind the one supported result.

## Optional tasks (`private/optional/<your name>/`; only if time allows)
- **What they are:** ambiguous or consequential cases, chosen deliberately.
- **How they are analysed:** separately from the core samples, because they are **not representative**.

| File | Items | Content |
|---|---|---|
| `T1_content_sentiment_optional.csv` | 30 | Test-game posts with low category confidence (15), and posts with strong sentiment about both teams (15) |
| `T3_credible_injury_optional.csv` | 79 | The remaining test event-study candidates, plus an optional source check |
| `T4_novelty_optional.csv` | 20 | Highest-priority novelty candidates, with a 2–3 minute web search for an earlier source |
| `T5_author_roles_optional.csv` | 20 | The 20 most active automated-"credible" accounts |

**Why T3 optional has 79 rows, not 81:** three test posts were each linked to two games by the frozen event-study rule. The optional file leaves out both copies of any post already in the core sample, so no post is labelled twice.

**Instructions for every column:** [`ANNOTATION_GUIDE.md`](ANNOTATION_GUIDE.md).

## After labelling (Alicia's machine, because it needs the sealed automated labels)

Run from `research_extension/code`:
```bash
../.venv/bin/python score_human_validation.py          # T1, T3, T4, T5 (+ optional files)
../.venv/bin/python score_relevance_review.py ../review/human_validation/private/alicia/T2_relevance.csv \
    ../review/human_validation/private/misimi/T2_relevance.csv
```

**Settling disagreements (optional).** After you've both finished, you may settle disagreements together. Save only the settled rows, with the same columns, as `private/resolved/<task>.csv`. Unsettled disagreements are left out; nothing is guessed.

**Outputs:**
- `results/human_validation/reliability_metrics.json`, `reliability_summary.md` and `confusion_*.csv`. These hold aggregate metrics only and can be committed.
- Relevance: `results/phase1/query_validation/human_review_metrics.json`.

**Metrics:**
- **Between the two of you:** % agreement, Cohen's κ and Gwet's AC1, plus quadratic-weighted κ for the sentiment scales, all with 95% bootstrap intervals.
- **Automated labels vs your consensus:** design-weighted accuracy with 95% intervals; per-class precision, recall and F1; confusion matrices.

## Limitations of the reduced samples (pre-stated in the protocol)

**How precise the estimates can be:**

| Task | n | Precision |
|---|---|---|
| T1 | 80 | Overall accuracy near 0.8 has a 95% interval of about ±0.09 to ±0.12 (wider after weighting) |
| T1, per category | 6–20 posts each | Reveals only gross failures |
| T3–T5 | 20–30 | Proportions with intervals of about ±0.15 to ±0.22 |
| κ | 80 items | Standard error of about 0.06–0.08 |

**What the samples can and can't show:**
- They can show whether a classification is broadly reliable or clearly unreliable.
- They can't rank categories, or validate small differences between them.
- T4 judges novelty only against the evidence shown, not against all public sources (those are in the optional web-search sample). So T4 measures "new relative to this game's earlier posts and plays", not first publication.
- T5 uses present-day profiles, not profiles as they were in Oct–Dec 2026.
