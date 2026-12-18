"""Offline normalization for authorized records only. No live listing or polling."""
from datetime import datetime, timezone

from .common import post

SUBREDDITS = (
    "nba fantasybball sportsbook AtlantaHawks bostonceltics GoNets CharlotteHornets "
    "chicagobulls clevelandcavs Mavericks denvernuggets DetroitPistons warriors rockets "
    "pacers LAClippers lakers memphisgrizzlies heat MkeBucks timberwolves NOLAPelicans "
    "NYKnicks Thunder OrlandoMagic sixers suns ripcity kings NBASpurs torontoraptors "
    "UtahJazz washingtonwizards"
).split()


def normalize_record(record):
    """Map a submitted record to the common format, never backdate later edits."""
    if record.get("edited") or record.get("removed_by_category"):
        return None
    kind, _, native_id = record["name"].partition("_")
    if kind not in ("t1", "t3") or not native_id:
        raise ValueError("Expected a submission or comment fullname")
    sub = record["subreddit"]
    if sub.casefold() not in {s.casefold() for s in SUBREDDITS}:
        raise ValueError("Unexpected subreddit")
    if kind == "t1":
        body = record["body"]
        query = f"{sub}/comments/{record['link_id'].removeprefix('t3_')}"
        query_type = "game_thread"
    else:
        body = (record["title"] + "\n" + record.get("selftext", "")).strip()
        query, query_type = f"{sub}/new", "subreddit_listing"
    if body in ("[removed]", "[deleted]") or not record.get("author_id"):
        return None
    created = datetime.fromtimestamp(record["created_utc"], timezone.utc)
    row = post("reddit", record["name"], record["url"], record["author_id"], "",
               created, created, body)
    row.update(query=query, query_type=query_type)
    return row
