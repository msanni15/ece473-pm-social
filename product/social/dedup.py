"""Apply the research novelty rule once per physical post, then propagate to query rows."""
from collections import defaultdict
from datetime import timedelta
import hashlib
import re

from sklearn.feature_extraction.text import TfidfVectorizer

from product.collectors.social.common import utc

URL = re.compile(r"https?://\S+|www\.\S+|\b\S+\.(com|org|net|io|app|blog|co)/\S*", re.I)


def norm_text(row):
    text = row.get("_text", row["text_excerpt"])
    return " ".join(URL.sub(" ", text.lower()).split())


def annotate(rows):
    by_game = defaultdict(dict)
    for row in rows:
        row.update(near_duplicate=False, duplicate_of="", cluster_id="")
        if row["game_id"]:
            by_game[row["game_id"]].setdefault(row["post_id"], row)
    for game_id, posts in by_game.items():
        ordered = sorted(posts.values(), key=lambda r: (utc(r["observable_utc"]), r["post_id"]))
        times = [utc(r["observable_utc"]) for r in ordered]
        texts = [norm_text(r) for r in ordered]
        if len(texts) > 1 and any(texts):
            x = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit_transform(texts)
            # Bound the similarity matrix by time instead of allocating n x n.
            left = 0
            for i, row in enumerate(ordered):
                while times[i] - times[left] > timedelta(minutes=30):
                    left += 1
                if i == left:
                    continue
                sim = (x[i] @ x[left:i].T).tocsr()
                matches = [left + j for j, value in zip(sim.indices, sim.data) if value >= .85]
                if matches:
                    row.update(near_duplicate=True, duplicate_of=ordered[min(matches)]["post_id"])
        clusters = {}
        for row, ts in zip(ordered, times):
            key = row["claim_player_id"], row["availability_claim"]
            if not key[0] or key[1] == "none":
                continue
            if key not in clusters or ts - clusters[key][0] > timedelta(hours=6):
                seed = "|".join((game_id, *key, row["post_id"]))
                clusters[key] = ts, hashlib.sha256(seed.encode()).hexdigest()[:24]
            row["cluster_id"] = clusters[key][1]
    for row in rows:
        if row["game_id"]:
            original = by_game[row["game_id"]][row["post_id"]]
            for key in ("near_duplicate", "duplicate_of", "cluster_id"):
                row[key] = original[key]
