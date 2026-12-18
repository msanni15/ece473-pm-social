"""Public hashtag timelines limited to one Mastodon instance."""
from html.parser import HTMLParser
from math import ceil
from urllib.parse import quote

from src.pmsocial.config import TEAMS
from .common import PublicClient, post, utc

# Stay below 300 requests per 5 min and honor the instance's actual reset time.
# https://docs.joinmastodon.org/api/rate-limits/
SPACING = 1.25
# Avoid the pilot's ambiguous common-word hashtags.
NICKNAMES = {"celtics", "knicks", "lakers", "76ers", "trailblazers", "timberwolves"}


def client():
    return PublicClient(SPACING, quota_window=300)


def queries(game, players):
    tags = {"nba"}
    for team in (game["away"], game["home"]):
        full, nick, _ = TEAMS[team]
        tags.add(full.lower().replace(" ", ""))
        short = nick.lower().replace(" ", "")
        if short in NICKNAMES:
            tags.add(short)
    return {f"#{tag}": "hashtag" for tag in sorted(tags)}


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("br", "p", "div"):
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def collect(get, query, start, end):
    tag = quote(query.lstrip("#"), safe="")
    url = f"https://mastodon.social/api/v1/timelines/tag/{tag}"
    upper = ceil(end.timestamp() * 1000) << 16
    lower = (int(start.timestamp() * 1000) << 16) - 1
    found = {}
    for _ in range(200):
        rows = get(url, limit=40, max_id=str(upper), since_id=str(lower))
        if not isinstance(rows, list):
            raise ValueError("Invalid Mastodon response")
        if not rows:
            return list(found.values()), "ok"
        next_id = min(int(row["id"]) for row in rows)
        if next_id >= upper:
            raise RuntimeError("Non-advancing Mastodon timeline")
        upper = next_id
        for row in rows:
            # Creation time cannot support a claim introduced by a later edit.
            if row["visibility"] != "public" or row.get("reblog") or row.get("edited_at"):
                continue
            created = utc(row["created_at"])
            if not start <= created < end:
                continue
            body = PlainText()
            body.feed(row["content"])
            body.close()
            key = row["uri"]
            author = row["account"]
            found[key] = post("mastodon", key, row.get("url") or key,
                              author["id"], author.get("acct"), created, created,
                              "".join(body.parts).strip())
        if upper <= lower + 1:
            return list(found.values()), "ok"
    return list(found.values()), "truncated"
