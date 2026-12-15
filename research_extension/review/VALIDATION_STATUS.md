# Classification status: automated vs human-verified vs unverified

**Rule for every result:** anything labelled **automated** is unverified. It must not be described as verified until the matching human task below has been labelled and scored.

**Status at integration (Dec 15, 2026):**
- **What the final evaluation used:** the frozen rule-based features, unchanged. No human Phase 2 labels existed, so no feature definition was changed because of human review.
- **What human labels are for:** an **independent reliability assessment**. They will never be used to modify an evaluated model. Any re-analysis with corrected labels is exploratory and would need new, untouched games.
- **Where the package is:** [`human_validation/README.md`](human_validation/README.md), about 110 minutes per researcher. Its sampling protocol (`config/human_validation_sampling_protocol.json`) was frozen before any sample was drawn.
- **Where the files are:** annotation files are shared privately, not in git. The earlier, longer package was never labelled and was superseded; it is kept privately.

| Priority | Classification | How it was produced | Human verification so far | Status | Streamlined task |
|---|---|---|---|---|---|
| — | Relevance of the 100 pilot posts (original queries) | Joint human review, Nov 2026 | **Human-verified** (Misimi and Alicia, jointly) | Verified; one shared label per post, no agreement statistic | Complete; public file redacted (`docs/privacy/`) |
| 1 | Content category, team sentiment, predictions, availability, reactions | Automated (VADER, sports lexicon, regular expressions) | None | **Unverified** | T1: 80 posts, stratified, weighted |
| 2 | Relevance rule (`std1`) on standardized-query posts | Automated rule | 120-post blind sample, AI-labelled only | **Unverified** | T2: the existing 120 posts |
| 3 | Credible-source injury events (exploratory +0.049; test replication not confirmed) | Automated (availability rule × automated author role) | None | **Unverified** | T3: 30 posts (20 test event-study, 10 development/validation) |
| 4 | Potential novelty | Automated (timing, duplicate detection, name matching) | None | **Unverified**. "Verified new information" is empty. | T4: 20 posts, simple random sample |
| 5 | Author source roles | Automated (handle, name, present-day bio, Bluesky verification) | None | **Unverified**; bios are present-day | T5: 20 accounts (10 credible, 10 other) |

**Sealed automated labels:** `review_sealed/` (Alicia's machine only; git-ignored). The streamlined package uses `review_sealed/validation_v2/`, and the AI-assisted relevance labels are in `review_sealed/SEALED_ai_labels.csv`.
