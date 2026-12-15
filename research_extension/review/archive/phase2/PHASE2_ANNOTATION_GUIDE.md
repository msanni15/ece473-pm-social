# Phase 2 human validation: annotation guide

All three files use posts and authors from **development and validation games only**.
- **Blind files:** the automated labels are stored separately (`research_extension/review_sealed/phase2/`, not shared). Don't look at them before labelling.
- **Leaving cells blank:** if you can't decide, leave the cell blank and add a note.
- **How long:**
  1. `content_sentiment_labels_<name>.csv`: about 45 minutes, independently by each of you.
  2. `novel_events_verification.csv`: one person, about 60–90 minutes. Highest priority first; partial work is fine, so stop wherever you are.
  3. `author_roles_review.csv`: one person, about 45 minutes. Highest priority first.

## 1. Content and sentiment (`content_sentiment_labels_alicia.csv` / `_misimi.csv`, 200 posts)
Use the post text, opening `post_url` only if needed. `home_team` and `away_team` identify the game.

| Column | Values | Rule |
|---|---|---|
| `content_category` | `availability`, `breaking_report`, `prediction`, `tactical`, `reaction`, `score_update`, `opinion`, `promo`, `irrelevant` | Choose the **main** purpose. *availability:* injury, lineup, starting, out/returns. *breaking_report:* news attributed to sources or reports. *prediction:* an explicit forecast of the result. *tactical:* strategy, matchups, rotations, shooting splits. *reaction:* responding to a play that just happened. *score_update:* restates the score or stats. *opinion:* judgements or fan talk. |
| `sentiment_toward_home` / `sentiment_toward_away` | −2, −1, 0, +1, +2, or blank if that team isn't referred to | How favourable the post is **toward that team's chances or performance**. "The Celtics are cooked" is −2 for Boston. Criticism of the opponent is **not** automatically positive for the other team; score each team separately. |
| `explicit_prediction` | `home`, `away`, `none` | Who the post says will win. |
| `availability_info` | `yes`, `no` | Does it report a player's injury, absence, return or lineup? |
| `availability_team` | `home`, `away`, `both` | Whose player. |
| `availability_direction` | `negative` (player out or hurt), `positive` (player returns or available), `neutral` (lineup listing) | |
| `reaction_to_game_event` | `yes`, `no` | Is it reacting to something that just happened in the game? |

## 2. Candidate novel information (`novel_events_verification.csv`, 150 candidates)
These are in-game availability or report-style posts that the rules flagged as **possibly new**: not a duplicate, not a repeat of an earlier post in the game, and not a reaction right after a score.
- **Use only information published before or at the post's time.**
- **Never use what the price did afterwards.**

For each row:
1. **Was this information new when posted?**
   - Check the evidence columns: earlier related posts in this game, and ESPN plays from 5 minutes before to 2 minutes after.
   - Search briefly (2–3 minutes at most) for an earlier public source: team PR, a beat reporter, the league injury report, the broadcast.
   - Answer `is_new_information`: `yes` = no earlier public source found; `no` = already public; `unclear`.
2. **Fill in the details:** `information_type`, `player_named`, `team_affected`, and, if you found the earliest source, `first_public_source_url` and `first_public_time_utc`.
3. **Initial the row** in `verified_by`.

**Only `yes` rows with a source check count as "independently verified new information".** Everything else stays "potentially novel (unverified)".

## 3. Author roles (`author_roles_review.csv`, 200 accounts)
**Use the profile link, the bio and any linked site.**
- **Bios are present-day.** Note if the role may have been different in Oct–Dec 2026.
- **Don't use follower counts or engagement.** They are not historical and are never model inputs.

| Column | Values |
|---|---|
| `role` | `official` (an NBA or team account), `journalist` (works for a news outlet), `analyst` (stats, analytics or scouting focus), `independent_commentator` (blog, podcast, newsletter, creator), `general_fan`, `automated_feed` (bot or aggregator), `unknown` |
| `nba_specific` | Does the account cover the NBA (`yes`/`no`)? A football journalist is `journalist` but `no`. |
| `affiliation_or_outlet` | E.g. "The Athletic", "Detroit Free Press", or blank |
| `role_verifiable_for_oct-dec_2026` | `yes` if there is dated evidence (bylines, archived bio); `no` or `unclear` otherwise |
| `evidence_url` | One link supporting the role |

## After labelling
Send your files to Alicia. Agreement (kappa), confusion matrices against the automated labels, and precision and recall per category are computed from the sealed files, and reported next to the experimental results. **Until then, every automated label is treated as unverified.**
