"""Search page one only. Split full windows rather than requesting a blocked cursor."""
import json
from datetime import timedelta

from research_extension.code.collect_expanded import CONFIG, team_queries
from src.pmsocial.bluesky import PAGE, SPLITS, _slim
from src.pmsocial.config import BSKY_SEARCH
from .common import iso, post, utc

SPACING = 0.12
CONFIG_DATA = json.loads(CONFIG.read_text())
# Probe the 24h interval once for sparse names. Full pages use the research
# collector's hourly windows, then its 15, 5 and 1 minute subdivisions.
STEPS = [timedelta(hours=1), *(step.to_pytimedelta() for step in SPLITS)]


def queries(game, players):
    result = {}
    for p in players:
        for name in [p["name"], *p["aliases"].split("|")]:
            phrase = " ".join(name.replace('"', " ").split())
            if phrase:
                result[f'"{phrase}"'] = "player"
    for team in (game["away"], game["home"]):
        for query in team_queries(team, CONFIG_DATA).values():
            result.setdefault(query, "team")
    return result


def _collect_window(get, query, start, end, level=0):
    page = get(BSKY_SEARCH, q=query, sort="latest", limit=PAGE,
               since=iso(start), until=iso(end))["posts"]
    if not isinstance(page, list):
        raise ValueError("Invalid search response")
    if len(page) < PAGE:
        return page, "ok"
    while level < len(STEPS) and STEPS[level] >= end - start:
        level += 1
    if level == len(STEPS):
        return page, "truncated"
    items, status = [], "ok"
    while start < end:
        stop = min(start + STEPS[level], end)
        sub, state = _collect_window(get, query, start, stop, level + 1)
        items.extend(sub)
        if state == "truncated":
            status = state
        start = stop
    return items, status


def collect(get, query, start, end):
    items, state = _collect_window(get, query, start, end)
    posts = {}
    for item in items:
        row = _slim(item)
        # createdAt is author-controlled. Only indexedAt sets eligibility.
        if not start <= utc(row["indexed_at"]) < end:
            continue
        uri, did = row["uri"], row["author_did"]
        url = f"https://bsky.app/profile/{did}/post/{uri.rsplit('/', 1)[-1]}"
        posts[uri] = post("bluesky", uri, url, did, row["handle"], row["created_at"],
                          row["indexed_at"], row["text"])
    return list(posts.values()), state
