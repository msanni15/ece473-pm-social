"""Frozen, seeded gold-label sample of 2024-25 social posts for human labelling (Alicia and Misimi).

    python product/eval/sample_gold.py [--n 300]

Sampling protocol (fixed before any labels are seen):
  * population: social_posts in 2024-25 games (development season only);
  * strata: platform x relevance_pass x (availability_claim != 'none'), proportional allocation with a
    floor of 20 per non-empty stratum so rare cells (e.g. Reddit claims) are measurable; seed 473;
  * one row per post_id (posts found by several queries are sampled once).
Writes two private files (post text never goes to git):
  $COURTSIDE_DATA/eval/gold_sample.csv          sampled posts with the pipeline's labels (hidden from labellers)
  $COURTSIDE_DATA/eval/label_sheet_<name>.csv   the same posts, excerpt + link only, blank label columns
Labellers fill: relevant (y/n), player (name or blank), claim (out/doubtful/questionable/probable/available/none).
Score with product/eval/score_gold.py once both sheets are complete.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("COURTSIDE_DATA", ROOT / "product" / "data_private"))
SEED = 473


def allocate(sizes: pd.Series, n: int, floor: int = 20) -> pd.Series:
    base = np.minimum(sizes, floor)
    rest = n - base.sum()
    if rest <= 0:
        return base
    extra = (sizes - base) / max((sizes - base).sum(), 1) * rest
    return np.minimum(sizes, base + np.floor(extra).astype(int))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--labellers", nargs="+", default=["alicia", "misimi"])
    a = ap.parse_args()
    games = pd.read_csv(DATA / "reference" / "games.csv", dtype=str)
    dev = set(games.loc[games.season == "2024-25", "game_id"])
    files = sorted((DATA / "social_posts").rglob("*.csv.gz"))
    if not files:
        raise SystemExit("No social_posts yet (Misimi's collectors).")
    posts = pd.concat([pd.read_csv(f, dtype=str) for f in files], ignore_index=True)
    posts = posts[posts.game_id.isin(dev)].drop_duplicates("post_id")
    posts["stratum"] = posts.platform + "|" + posts.relevance_pass.str.lower() + "|" + (posts.availability_claim != "none").astype(str)
    sizes = posts.stratum.value_counts()
    take = allocate(sizes, a.n)
    rng = np.random.default_rng(SEED)
    picks = [posts[posts.stratum == s].sample(n=int(k), random_state=int(rng.integers(1 << 31))) for s, k in take.items() if k > 0]
    sample = pd.concat(picks).sample(frac=1, random_state=SEED).reset_index(drop=True)
    sample["weight"] = sample.stratum.map(sizes / take)  # inverse inclusion probability for population estimates
    out = DATA / "eval"
    out.mkdir(parents=True, exist_ok=True)
    sample.to_csv(out / "gold_sample.csv", index=False)
    sheet = sample[["post_id", "platform", "url", "observable_utc", "team", "text_excerpt"]].copy()
    for c in ("relevant", "player", "claim", "notes"):
        sheet[c] = ""
    for who in a.labellers:
        sheet.to_csv(out / f"label_sheet_{who}.csv", index=False)
    print(f"{len(sample)} posts from {len(sizes)} strata -> {out}")
    print(take.to_string())


if __name__ == "__main__":
    main()
