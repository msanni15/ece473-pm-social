# Gold-sample labelling rules

Agreed by Alicia and Misimi on 2026-12-18, before any labels were filled in.

Sheets live in `$COURTSIDE_DATA/eval/label_sheet_<labeller>_<platform>.csv`. They are private and never committed.

| Column | Rule |
|---|---|
| `relevant` | `y` if the post says something about a specific player's availability for this game or an upcoming game, otherwise `n`. |
| `player` | The player's name if `relevant` is `y`, otherwise blank. |
| `claim` | One of `out`, `doubtful`, `questionable`, `probable`, `available`, `none`, in lowercase. |
| `notes` | Free text. Required when `claim` is `none` because of one of the cases below. |

How phrases map to claims:

| The post says | Claim |
|---|---|
| Game-time decision | `questionable` |
| Expected to play, likely to play | `probable` |
| Will play, cleared, starting | `available` |
| A status for more than one player | `none`, plus a note |
| Several players named, but a status for only one | That player's claim (not `none`) |
| A joke or a question | `none`, plus a note |

Label each post from its text and link only. Do not look at the pipeline's labels (`gold_sample.csv`), the official report or the price before labelling.
