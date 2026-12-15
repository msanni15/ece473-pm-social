# Annotation guide: all five tasks

**Rules that apply to every task:**
- Use the post text first. Open `post_url` (or `profile_url`) only when the text isn't enough, for example for an image, a thread or a quoted post.
- **Judge what was knowable at the time of the post.** Never use what the market price did afterwards.
- Leave a cell blank if you can't decide, and explain in `notes`. A blank is better than a guess.
- Use the exact values listed, in lower case.

---

## P1a. Content and sentiment (`P1a_content_sentiment.csv`, 200 posts, both annotators)

**About the sample:**
- In-game posts from development and validation games, drawn from 8 strata so that rarer categories are represented.
- Rows are in random order.
- `home_team` and `away_team` identify the game.

| Column | Values | Rule |
|---|---|---|
| `content_category` | `availability`, `breaking_report`, `prediction`, `tactical`, `reaction`, `score_update`, `opinion`, `promo`, `irrelevant` | The post's **main** purpose (definitions below). |
| `sentiment_toward_home` | `-2`, `-1`, `0`, `1`, `2`, or blank | How favourable the post is toward the **home team's** chances or performance. Leave blank if the home team isn't referred to. |
| `sentiment_toward_away` | as above | The same, for the away team. Score each team **separately**. Criticism of one team isn't automatically praise of the other. |
| `explicit_prediction` | `home`, `away`, `none` | Who the post explicitly says will win. |
| `availability_info` | `yes`, `no` | Does it report a player's injury, absence, return or lineup? |
| `availability_team` | `home`, `away`, `both` | Whose player. Fill in only if `availability_info = yes`. |
| `availability_direction` | `negative`, `positive`, `neutral` | `negative` = player out or hurt; `positive` = player returns or is available; `neutral` = a lineup listing with no change. |
| `reaction_to_game_event` | `yes`, `no` | Is it reacting to something that just happened in the game (a basket, a foul, a run)? |

**`content_category` definitions:**
- **availability:** injury, lineup, starting, out or returns.
- **breaking_report:** news attributed to sources or reports.
- **prediction:** an explicit forecast of the result.
- **tactical:** strategy, matchups, rotations, shooting splits.
- **reaction:** responding to a play that just happened.
- **score_update:** restates the score or stats.
- **opinion:** judgements or general fan talk.
- **promo:** betting picks, streams, spam.
- **irrelevant:** not about this game's teams.

**Sentiment examples:**
- "The Celtics are cooked" (Boston at home) → home `-2`.
- "Nice run by Detroit, Boston can't buy a bucket" → both teams referred to; score each one.

---

## P1b. Relevance (`P1b_relevance.csv`, 120 posts, both annotators)

**About the sample:**
- Posts returned by our standardized team searches.
- `team_searched` is the team whose search found the post; `opponent` is the team it was playing.

**The question:** is this post about the NBA team in `team_searched`? That includes its current game, players, coaches, roster, injuries, results, schedule or fans.

| `label` | Use when |
|---|---|
| `relevant` | Clearly about this NBA team. It doesn't need to be informative: fan reactions, jokes, score updates, recap links and opinions all count. |
| `irrelevant` | The matching word means something else (weather "heat", Magic: The Gathering, Kings hockey, Spurs or Wolves football, money "bucks"), or it is another sport or league, or an unrelated topic. |
| `ambiguous` | You genuinely can't tell from the text and the link (a single word, an emoji, an unclear reference). |

**Special cases:**
- **Promotions:** spam, betting picks or streams naming the team and game are `relevant`; write "promo" in `notes`.
- **The opponent:** a post mainly about the opponent is `relevant` only if it also refers to `team_searched`. Otherwise mark it `irrelevant`, with "about opponent" in `notes`.
- **WNBA, college and G League** posts are `irrelevant`, unless mainly about this NBA team.
- **Non-English** posts are labelled the same way.
- **The `reviewer` column** is pre-filled; leave it.

---

## P2a and P2b. Candidate credible-source injury announcements (both annotators for Stage A)

**About the rows:**
- Each row is a post that the automated rules marked as **injury or availability news from a credible source** (official, journalist or analyst account), with a direction for one team.
- **P2a** has the 76 development and validation posts behind the exploratory +0.049 signal.
- **P2b** has the 103 test-game posts behind the pre-specified replication, which was not confirmed.
- `espn_plays_5min_before_to_2min_after` lists nearby ESPN play-by-play lines (substitutions, timeouts, injury mentions) as evidence.

### Stage A: quick (all rows, both annotators)

| Column | Values | Rule |
|---|---|---|
| `A_is_injury_or_availability_news` | `yes`, `no` | Does the post report a player injury, absence, return, minutes restriction or lineup change? Game action ("7-0 run", "he's cooking") is `no`. |
| `A_team_affected` | `home`, `away`, `both`, `none` | Whose player. Use `none` if A = `no`. |
| `A_implied_effect_on_team` | `negative`, `positive`, `none` | `negative` = the team loses a player (or he's limited); `positive` = a player returns or is cleared. |
| `A_author_is_credible_nba_source` | `yes`, `no`, `unclear` | From the handle, profile and bio: is this an official NBA or team account, or a journalist or analyst covering the NBA? Fans, parody accounts and aggregators are `no`. |

### Stage B: source check

**Do Stage B only on rows where *you* answered `A_is_injury_or_availability_news = yes` and `A_author_is_credible_nba_source = yes`.**
- **Alicia** does Stage B for P2a; **Misimi** does Stage B for P2b.
- Spend about 2–3 minutes per row.

| Column | Values | Rule |
|---|---|---|
| `B_is_new_information` | `yes`, `no`, `unclear` | Search briefly for an **earlier** public source: team PR, a beat reporter, the league injury report, the broadcast. `yes` = no earlier public source found; `no` = already public; `unclear` otherwise. |
| `B_player_named` | text | The player concerned. |
| `B_first_public_source_url` | URL | The earliest source you found (or the post itself if it is earliest). |
| `B_first_public_time_utc` | `YYYY-MM-DD HH:MM` UTC | The time of that source, if shown. |

---

## P3a. Candidate novel information (`P3a_novelty.csv`, 150 candidates, in priority order)

**Who labels:** Alicia labels all rows; Misimi labels rows 1–40 for agreement.

**About the candidates:** in-game availability or report-style posts that the rules flagged as **possibly new**. That means they are not duplicates, not repeats of an earlier post in the game, and not reactions right after a score. Evidence columns show earlier related posts in the game and nearby ESPN plays.

| Column | Values | Rule |
|---|---|---|
| `is_new_information` | `yes`, `no`, `unclear` | Was this information new when posted? Same search rule as Stage B above, at most 2–3 minutes. |
| `information_type` | `injury`, `lineup`, `return`, `other` | |
| `player_named`, `team_affected` | text; `home` or `away` | |
| `first_public_source_url`, `first_public_time_utc` | URL; `YYYY-MM-DD HH:MM` UTC | If you found the earliest source. |
| `verified_by` | your initials | |

**Only `yes` rows backed by a source check count as "independently verified new information".** Everything else stays "potentially novel (unverified)".

---

## P3b. Author roles (`P3b_author_roles.csv`, 200 accounts, in priority order)

**Who labels:** Misimi labels all rows; Alicia labels rows 1–40 for agreement.

**What to use:**
- Use the profile link, the bio and any linked site.
- **Bios are present-day.** Note in `notes` if the role may have been different in Oct–Dec 2026.
- **Don't use follower counts or engagement.**

| Column | Values |
|---|---|
| `role` | `official` (an NBA or team account), `journalist` (works for a news outlet), `analyst` (stats, analytics or scouting), `independent_commentator` (blog, podcast, newsletter, creator), `general_fan`, `automated_feed` (bot or aggregator), `unknown` |
| `nba_specific` | `yes` or `no`: does the account cover the NBA? (A football journalist is `journalist` but `no`.) |
| `affiliation_or_outlet` | e.g. "The Athletic", or blank |
| `role_verifiable_for_oct-dec_2026` | `yes` if there is dated evidence (bylines, an archived bio); otherwise `no` or `unclear` |
| `evidence_url` | One link supporting the role |
