# Classification status: automated vs human-verified vs unverified

**Rule for every result:** anything labelled **automated** is unverified information. It must not be described as verified until the matching human file below has been labelled and scored.

**Status as of the holdout evaluation (Dec 14, 2026):**
- No Phase 2 human labels were available.
- So **no feature definition was changed** because of human review.
- The frozen rule-based features were evaluated as they are.

| Classification | How it was produced | Human verification | Status | File(s) to label |
|---|---|---|---|---|
| Game relevance of the 100 pilot posts (original queries) | Joint human review, Nov 2026 | **Human-verified** (Misimi and Alicia, jointly) | Verified (one shared label per post; no agreement statistic) | Already complete (`data/processed/social_validation_review/`) |
| Relevance rule (`std1`) on standardised-query posts | Automated rule | 120-post blind sample, AI-labelled only | **Unverified** | `review/labels_alicia.csv`, `review/labels_misimi.csv` (guide: `review/ANNOTATION_GUIDE.md`) |
| Content category, team sentiment, predictions, availability, reactions | Automated (VADER, sports lexicon, regular expressions) | None yet | **Unverified** | `review/phase2/content_sentiment_labels_alicia.csv` / `_misimi.csv` |
| Potential novelty (new vs repeated vs reaction) | Automated (timing, duplicate detection, name matching) | None yet | **Unverified**. "Verified new information" is empty. | `review/phase2/novel_events_verification.csv` (150 candidates) |
| Credible-source injury events (preliminary +0.049 1-minute observation) | Automated (availability rule × automated author role) | None yet | **Unverified** | `review/phase2/credible_injury_events_verification.csv` (76 posts, 50 games) |
| Author source roles (official, journalist, analyst, …) | Automated (handle, name, present-day bio, Bluesky verification) | None yet | **Unverified**. Bios are present-day. | `review/phase2/author_roles_review.csv` (200 accounts) |

**Annotation guides:**
- `review/ANNOTATION_GUIDE.md` (relevance)
- `review/phase2/PHASE2_ANNOTATION_GUIDE.md` (content, novelty, authors)
- The credible-source injury file follows section 2 of the Phase 2 guide (novelty), plus one column confirming that the author is a credible NBA source.

**Sealed automated labels:** `research_extension/review_sealed/` (Alicia's machine only, git-ignored). Scoring scripts compare human labels against them once labelling is complete.
