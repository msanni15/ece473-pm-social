# Annotation guide (streamlined package)

**Rules for every file:**
- **What to edit:** fill in only the empty label columns and `notes`. Don't edit IDs, text or evidence columns.
- **Values:** use the exact values listed, in lower case.
- **Blanks:** leave a cell blank if you genuinely can't decide, and say why in `notes`. A blank is better than a guess.
- **Information:** judge only what was knowable when the post appeared. Never use later events or market prices.
- **Links:** open `post_url` or `profile_url` only when the text isn't enough (an image, a thread, a quote).

All examples below are invented for illustration. They are not real posts or accounts.

---

## T1. Content and sentiment (80 posts, about 30 seconds each)

| Column | Values | Rule |
|---|---|---|
| `content_category` | `availability`, `breaking_report`, `prediction`, `tactical`, `reaction`, `score_update`, `opinion`, `promo`, `irrelevant` | The post's **main** purpose (definitions below). |
| `sentiment_toward_home` | `-2`, `-1`, `0`, `1`, `2`, or blank | How favourable the post is to the home team's chances or performance. Leave blank if that team isn't referred to. |
| `sentiment_toward_away` | same | The same for the away team. Score each team **separately**. |
| `explicit_prediction` | `home`, `away`, `none` | Who the post explicitly says will win. |
| `availability_info` | `yes`, `no` | Does it report an injury, absence, return or lineup change? |
| `reaction_to_game_event` | `yes`, `no` | Is it reacting to something that just happened in the game? |

**Categories:**
- **availability:** injury, lineup, out or returns.
- **breaking_report:** news attributed to sources or reports.
- **prediction:** an explicit forecast of the result.
- **tactical:** strategy, matchups, rotations.
- **reaction:** responding to a play that just happened.
- **score_update:** restates the score or stats.
- **opinion:** a judgement or fan talk.
- **promo:** betting picks, streams, spam.
- **irrelevant:** not about this game's teams.

| Example (invented; home = Celtics, away = Knicks) | category | home | away | prediction | availability | reaction |
|---|---|---|---|---|---|---|
| "Tatum is OUT tonight with a sprained ankle, per the team" | availability | -1 | | none | yes | no |
| "What a block!! Celtics defense is elite" | reaction | 2 | | none | no | yes |
| "Knicks by 10, they're cooked if this keeps up" | opinion | 0 | -1 | none | no | no |
| "Celtics win this by double digits, lock it in" | prediction | 1 | | home | no | no |

Score each team separately: criticism of one team isn't automatically praise for the other.

---

## T2. Relevance (120 posts, about 10 seconds each)

**The question:** is this post about the NBA team in `team_searched`? That includes its current game, players, coaches, roster, injuries, results or fans.

| `label` | Use when |
|---|---|
| `relevant` | Clearly about this NBA team. It doesn't need to be informative; fan reactions, jokes and score updates all count. |
| `irrelevant` | The word means something else (weather "heat", Magic: The Gathering, Kings hockey, Spurs football, money "bucks"), or it's another sport or league, or an unrelated topic. |
| `ambiguous` | You genuinely can't tell (a single word, an emoji, an unclear reference). |

**Special cases:**
- **Promotions** naming the team and game count as `relevant`; write "promo" in `notes`.
- **The opponent:** a post mainly about the opponent is `irrelevant` unless it also refers to `team_searched`.
- **WNBA, college and G League** posts are `irrelevant`.

**Examples (invented):**
- "Heat up 8 after one, Bam cooking" → `relevant`.
- "Record heat in Phoenix today" → `irrelevant`.
- "let's gooo" → `ambiguous`.

---

## T3. Candidate credible-source injury announcements (30 posts, about 40 seconds each)

**About the rows:**
- Each row was flagged automatically as injury or availability news from a credible source (official, journalist or analyst), affecting one team.
- `espn_plays_5min_before_to_2min_after` lists nearby substitutions, timeouts and injury mentions.

| Column | Values | Rule |
|---|---|---|
| `is_injury_or_availability_news` | `yes`, `no` | Does it report an injury, absence, return, minutes limit or lineup change? Game action ("7-0 run") is `no`. |
| `team_affected` | `home`, `away`, `both`, `none` | Whose player (`none` if the answer above is `no`). |
| `implied_effect_on_team` | `negative`, `positive`, `none` | `negative` = the team loses a player or he is limited; `positive` = a player returns or is cleared. |
| `author_is_credible_nba_source` | `yes`, `no`, `unclear` | From the handle, profile and bio: is it an NBA or team account, or a journalist or analyst covering the NBA? Fans, parody accounts and aggregators are `no`. |

**Examples (invented):**
- "[beat reporter] Mitchell (hamstring) won't return tonight" → `yes`, the affected team, `negative`, `yes`.
- "[fan account] Mitchell looks hurt??" → `yes`, the affected team, `negative`, `no`.

**Optional file only:** for rows you marked as genuine news from a credible author, search briefly (2–3 minutes) for an earlier public source. Fill in `is_new_information` (`yes`, `no` or `unclear`), the source URL and its time.

---

## T4. Potentially novel information (20 posts, about 45–60 seconds each)

**About the rows:** the rules flagged these posts as possibly new. That means they are not duplicates, not repeats of an earlier report in the game, and not reactions right after a score.

**Use only the evidence columns:**
- up to 3 earlier availability or report posts from the same game;
- nearby ESPN plays.

| Column | Values | Rule |
|---|---|---|
| `contains_game_information_beyond_score` | `yes`, `no` | Does the post carry information that isn't in the score or play-by-play (injury, lineup, report, a specific claim)? Pure opinion or reaction is `no`. |
| `new_relative_to_shown_evidence` | `yes`, `no`, `unclear` | `yes` if that information is **not** already in the earlier posts or ESPN plays shown; `no` if it is. |
| `information_type` | `injury`, `lineup`, `return`, `stat`, `opinion`, `other` | |

**Examples (invented):**
- "Source: Brunson questionable to return (knee)", with no earlier related posts shown → `yes`, `yes`, `injury`.
- The same claim when an earlier post shown already said it → `yes`, `no`, `injury`.
- "This team has no heart" → `no`, `no`, `opinion`.

The optional file adds a short web search for an earlier public source.

---

## T5. Author roles (20 accounts, about 35–40 seconds each)

**What to use:**
- Use the profile, bio and any linked site.
- **Bios are present-day.** Note in `notes` if the role may have been different in Oct–Dec 2026.
- Don't use follower counts.

| Column | Values |
|---|---|
| `role` | `official` (an NBA or team account), `journalist` (works for a news outlet), `analyst` (stats, scouting), `independent_commentator` (blog, podcast, creator), `general_fan`, `automated_feed` (bot or aggregator), `unknown` |
| `nba_specific` | `yes` or `no`: does the account mainly cover the NBA? |

**Examples (invented):**
- "Celtics beat writer @ [newspaper]" → `journalist`, `yes`.
- "Lifelong Knicks fan. Opinions my own" → `general_fan`, `yes`.
- "Automated scores for every league" → `automated_feed`, `no`.
