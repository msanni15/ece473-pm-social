"""Recollect just the development/validation allowlist if private archive A is absent."""

import json
from concurrent.futures import ThreadPoolExecutor, as_completed

import collect_expanded as c
import rx_data as data
from pilot_collect import CACHE, OUT, pd
from pilot_platforms import manifest


def main():
    meta = manifest()
    cfg = json.loads(c.CONFIG.read_text())
    c.RAW = CACHE / "nba_raw"
    c.PER_GAME = CACHE / "nba_games"
    data.RAW_STD = c.RAW / "bluesky"
    c.apilog.LOGS = c.RAW / "request_logs"
    c.polymarket.RAW, c.espn.RAW = c.RAW / "polymarket", c.RAW / "espn"
    c.seed_caches()
    games = c.polymarket.candidate_table(c.discover("2026-10-20", "2026-11-10"))
    games = games[games.slug.isin(meta.index)].drop_duplicates("slug").sort_values("slug")
    assert set(games.slug) == set(meta.index) and games.exclusion.isna().all()
    print("allowlist", len(games), flush=True)
    # collect_one otherwise treats a failed search window as a completed game.
    for slug in games.slug:
        path = c.PER_GAME / slug / "status.json"
        if path.exists() and json.loads(path.read_text()).get("bsky_failed_windows"):
            path.replace(path.with_suffix(".failed"))
    with ThreadPoolExecutor(6) as pool:
        tasks = [pool.submit(c.collect_one, g, cfg) for _, g in games.iterrows()]
        for i, f in enumerate(as_completed(tasks)):
            x = f.result()
            print(
                i + 1,
                x["slug"],
                x["complete"],
                x.get("bsky_failed_windows"),
                x.get("reason", ""),
                flush=True,
            )
    prices = []
    posts = []
    logs = []
    for g in games.itertuples():
        folder = c.PER_GAME / g.slug
        info = json.loads((folder / "status.json").read_text())
        assert (
            info["complete"]
            and info["espn_inside_window"]
            and info["in_game_price_observed_share"] >= 0.8
        )
        assert (
            info["trades_wrong_market"]
            == info["trades_unknown_asset"]
            == info["bsky_failed_windows"]
            == 0
        )
        prices.append(pd.read_parquet(folder / "market_minute.parquet"))
        p, w = data.std_posts_game(g.slug, g.home, g.away)
        assert len(w) == info["bsky_windows"] and not w.status.eq("failed").any()
        posts.append(p)
        logs.append([g.slug, len(w), info["bsky_truncated_windows"], len(p), info["n_trades_in_game"]])
    pd.concat(prices, ignore_index=True).to_parquet(CACHE / "market_minute.parquet", index=False)
    pd.concat(posts, ignore_index=True).to_parquet(CACHE / "bluesky_posts_std.parquet", index=False)
    pd.DataFrame(logs, columns=["slug", "windows", "truncated", "posts", "trades"]).to_csv(
        OUT / "nba_rebuild.csv", index=False
    )


if __name__ == "__main__":
    main()
