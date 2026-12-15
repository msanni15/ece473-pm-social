# Classification status: automated vs human-verified vs unverified

**Rule for every result:** anything labelled **automated** is unverified information. It must not be described as verified until the matching human file below has been labelled and scored.

**Status at the final handover (Dec 15, 2026):**
- **The final holdout evaluation is complete.** It used the frozen rule-based features as they were. No human Phase 2 labels existed, so no feature definition was changed because of human review.
- **Future human labels are an independent reliability assessment.** They will not be used to modify any evaluated model. Any re-analysis with corrected labels is exploratory and would need a new, untouched sample for confirmation.
- **Where things are:**
  - Everything to label: [`human_validation/`](human_validation/README.md), with priorities, workload split and instructions.
  - The original blank files: `archive/`, kept unchanged.

| Priority | Classification | How it was produced | Human verification so far | Status | File to label (`review/human_validation/<name>/`) |
|---|---|---|---|---|---|
| — | Game relevance of the 100 pilot posts (original queries) | Joint human review, Nov 2026 | **Human-verified** (Misimi and Alicia, jointly) | Verified (one shared label per post; no agreement statistic) | Complete (`data/processed/social_validation_review/`) |
| P1a | Content category, team sentiment, predictions, availability, reactions | Automated (VADER, sports lexicon, regular expressions) | None | **Unverified** | `P1a_content_sentiment.csv` (200 posts) |
| P1b | Relevance rule (`std1`) on standardized-query posts | Automated rule | 120-post blind sample, AI-labelled only | **Unverified** | `P1b_relevance.csv` (120 posts) |
| P2a | Credible-source injury events, development/validation (exploratory +0.049 one-minute observation) | Automated (availability rule × automated author role) | None | **Unverified** | `P2a_credible_injury_devval.csv` (76 posts, 50 games) |
| P2b | Credible-source injury events, test (replication +0.049 [−0.004, +0.107], placebo p 0.055, **not confirmed**) | As above | None | **Unverified** | `P2b_credible_injury_test.csv` (103 posts; 100 event-minutes; 64 games) |
| P3a | Potential novelty (new vs repeated vs reaction) | Automated (timing, duplicate detection, name matching) | None | **Unverified**. "Verified new information" is empty. | `P3a_novelty.csv` (150 candidates) |
| P3b | Author source roles (official, journalist, analyst, …) | Automated (handle, name, present-day bio, Bluesky verification) | None | **Unverified**. Bios are present-day. | `P3b_author_roles.csv` (200 accounts) |

**Guide:** [`human_validation/ANNOTATION_GUIDE.md`](human_validation/ANNOTATION_GUIDE.md). It covers all five tasks and supersedes the two archived guides.

**Sealed automated labels:**
- They are in `research_extension/review_sealed/`, on Alicia's machine only and git-ignored. This includes the AI-assisted relevance labels.
- `code/score_human_validation.py` and `code/score_relevance_review.py` compare human labels against them once labelling is complete.
