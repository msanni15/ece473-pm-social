"""Public hashtag timeline on one instance. A missing page is never a zero."""

import hashlib
import html
import re
import time

from pilot_collect import CACHE, OUT, cached, pd, request
from rx_common import TEAMS

LO = pd.Timestamp("2026-10-20T00:00Z")
HI = pd.Timestamp("2026-11-11T08:00Z")
# High-volume non-sports tags use the full team tag to avoid harvesting unrelated posts.
COMMON = {
    "heat",
    "magic",
    "jazz",
    "thunder",
    "suns",
    "kings",
    "warriors",
    "bulls",
    "hawks",
    "rockets",
    "wizards",
    "spurs",
    "nets",
    "hornets",
    "nuggets",
    "wolves",
    "bucks",
    "raptors",
    "pelicans",
    "grizzlies",
    "clippers",
    "cavaliers",
    "pistons",
    "mavericks",
}
TAGS = sorted(
    {"nba"}
    | {full.lower().replace(" ", "") for full, nick, _ in TEAMS.values()}
    | {nick.lower().replace(" ", "") for full, nick, _ in TEAMS.values() if nick.lower() not in COMMON}
)


def timeline(tag):
    upper = int(HI.timestamp() * 1000) << 16
    lower = int(LO.timestamp() * 1000) << 16
    rows = []
    for i in range(200):

        def fetch(upper=upper):
            time.sleep(0.65)
            js = request(
                "https://mastodon.social/api/v1/timelines/tag/" + tag,
                {"limit": 40, "max_id": upper, "since_id": lower},
            )
            return [
                {
                    "id": x["id"],
                    "created": x["created_at"],
                    "edit": x.get("edited_at") is not None,
                    "boost": x.get("reblog") is not None,
                    "author": hashlib.sha256(x["account"]["id"].encode()).hexdigest(),
                    "text": html.unescape(re.sub("<[^>]*>", "", x["content"])),
                }
                for x in js
            ]

        page = cached(CACHE / "mastodon_desc" / tag / f"{upper}.json.gz", fetch)
        if not page:
            return rows
        ids = [int(x["id"]) for x in page]
        assert max(ids) < upper
        rows.extend(x for x in page if int(x["id"]) > lower)
        upper = min(ids)
        if upper <= lower:
            return rows
    raise RuntimeError("incomplete " + tag)


if __name__ == "__main__":
    rows = []
    audit = []
    for tag in TAGS:
        page = timeline(tag)
        print(tag, len(page), flush=True)
        rows.extend(page)
        audit.append((tag, len(page)))
    d = pd.DataFrame(rows).drop_duplicates("id")
    d["ts"] = pd.concat(
        [
            pd.to_datetime(d.created, utc=True, format="mixed"),
            pd.to_datetime(d.id.map(lambda v: int(v) >> 16), unit="ms", utc=True),
        ],
        axis=1,
    ).max(axis=1)
    d = d[~d.edit & ~d.boost & d.ts.ge(LO) & d.ts.lt(HI)]
    d.to_parquet(CACHE / "mastodon_desc.parquet", index=False)
    pd.DataFrame(audit, columns=["hashtag", "retrieved"]).to_csv(
        OUT / "mastodon_desc_tags.csv", index=False
    )
