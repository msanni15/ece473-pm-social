# Relevance annotation guide: 120-post Bluesky sample

## What you are labelling
Each row is a Bluesky post returned when we searched for an NBA team during a game window. The `team_searched` column says which team's search found it, and `opponent` is the team it was playing.

**The question:** *is this post about the NBA team in `team_searched`?* That includes its current game, players, coaches, roster, injuries, results, schedule or fans.

Use the post text. Open `post_url` only if the text alone isn't enough, for example to see an image or the thread a reply belongs to.

## Labels (write exactly one in the `label` column)
| Label | Use when | Examples (not from the sample) |
|---|---|---|
| `relevant` | The post is clearly about this NBA team. It doesn't need to be informative: fan reactions, jokes, score updates, links to game recaps and opinions all count. | "Heat up 8 after the first", "Bam is cooking tonight", "Can't believe we traded for him #Heat", an automated score post naming the team |
| `irrelevant` | The matching word means something else (weather heat, Magic: The Gathering, Kings hockey, Tottenham Spurs, Wolverhampton Wolves, money "bucks"), or the post is about another sport, league or unrelated topic. | "Record heat across Texas", "Kings win 3–2 in OT, great save" (hockey) |
| `ambiguous` | You genuinely can't tell from the text and the link, for example a single word, an emoji, or an unclear reference. | "GREY", "let's goooo", "that was insane" with no team context |

**Rules:**
- **Promotions:** spam, betting picks or streams that name the team and game count as `relevant`, because they are about this team. Write "promo" in `notes`, as the original 100-post review did.
- **The opponent:** a post mainly about the opponent is `relevant` only if it also refers to `team_searched`. Otherwise mark it `irrelevant` and write "about opponent" in `notes`.
- **WNBA, college and G League** posts are `irrelevant`, unless they are mainly about this NBA team.
- **Language:** non-English posts are labelled the same way.
- **Don't look things up beyond the post and its link.** We are judging what the post itself shows.

## Procedure
1. **Use your own file.**
   - Alicia labels `labels_alicia.csv`; Misimi labels `labels_misimi.csv`. The two are identical apart from the pre-filled `reviewer` column. `relevance_review_TEMPLATE.csv` is a blank spare.
   - Label **independently**, and don't discuss posts until both of you have finished.
2. **Columns:**
   - Fill in `label` and, optionally, `notes`.
   - Don't edit the other columns: `review_id`, `post_uri`, `post_url`, `game_slug`, `game_date`, `team_searched`, `opponent`, `created_at_utc`, `indexed_at_utc` and `text`.
3. **Sealed files:**
   - The AI labels and the sample design (which stratum each post came from, and whether the relevance rule kept it) are **not in this folder or in the GitHub repo**. They are in `research_extension/review_sealed/` on Alicia's machine only.
   - Don't ask for them until both of you have finished; seeing them would bias your labels.
4. **Score the review** from `research_extension/code`:
   ```bash
   ../.venv/bin/python score_relevance_review.py ../review/labels_alicia.csv ../review/labels_misimi.csv
   ```
   - Disagreements become `ambiguous` unless you settle them together. To record settled labels, save a third file with the same columns containing only the disagreed rows, and pass it with `--resolved ../review/labels_resolved.csv`.
5. **Outputs:** `results/phase1/query_validation/human_review_metrics.json`. This reports inter-rater agreement and kappa, agreement with the AI labels, and the rule's precision and recall weighted to the population of retrieved posts, with 95% intervals.

**Time:** about 15–20 minutes per reviewer.
