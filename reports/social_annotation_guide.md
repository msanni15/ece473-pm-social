# Social-information validation protocol

Misimi Sanni and Alicia Cheng jointly reviewed the 100-post sample. Each row has a
single shared classification. The sample was drawn approximately evenly from the
eight pilot games, with 5–14 posts per game depending on availability. It describes
the collected sample of distinct game/post pairs. The [validation handoff](social_validation_handoff.md)
provides counts, audit results, and reproducible figures.

## Classification criteria

The reviewers judged whether a post could inform a forecast about the ongoing
basketball game. Relevant posts included gameplay reactions, observations and
opinions about current player or team performance, injury or availability updates,
and other potentially informative in-game developments. Irrelevant posts included
routine start announcements, final scores or results, unrelated basketball
discussions, and generic promotions without meaningful game information. Posts
with insufficient context could be classified as unclear. Play reactions and
opinions can convey current game information.

Potential informational relevance reflects the reviewers’ judgement. Existing
forecasting experiments primarily use posting activity and attention measures.
Individual post content and its incremental predictive value were outside the
human review’s empirical scope.

## Fields

- `game_relevant` records `yes`, `no`, or `unclear`.
- `information_type` records `play_reaction`, `availability_report`, `opinion`,
  `promotion`, `other`, or `unclear`. Content type and game relevance are separate
  judgements.
- `injured_team` records `home`, `away`, `neither`, or `unknown`. Team attribution
  refers to the affected player’s team.
- `new_information` records `candidate_new`, `already_reported`, or `unknown`.
  First-publication timing requires separate evidence.
- `source_reference`, `reviewer`, and `notes` retain entries from the submitted
  sheet. The integration credits both reviewers in a separate joint-review field.

Blank values remain unlabelled. The original preparation script and unlabelled
sample are retained as provenance.

## Timestamp check

The agreed pilot bins on `min(created_at,indexed_at)`. The preparation script also
records timestamp discrepancies. A post created earlier than its indexing time
may enter an earlier pilot bin even if its availability to search by that minute
is not established. An indexed-time or index-confirmed-subset sensitivity check
would be conservative; neither timestamp alone proves when readers first learned
the information. Retain and disclose negative timestamp differences rather than
silently replacing them.

Rebinning indexed times is not automatically a complete indexed-time collection:
posts outside the original search windows may move into them and vice versa.
Design coverage accordingly before treating rebinned empty minutes as true zeros.
