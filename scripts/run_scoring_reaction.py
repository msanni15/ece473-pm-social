"""Rebuild the 66-game scoring reaction from existing local artifacts."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from pmsocial import ingame, scoring_reaction as sr  # noqa: E402
from pmsocial.config import DATA_PROCESSED as P, FIGURES  # noqa: E402

OUTPUT = P / "scoring_reaction_66"
COHORTS = {"pilot": 8, "final_social": 24, "final_replication": 34}
TRADE_KEY = ["transactionHash", "asset", "size", "price", "ts", "side"]
ARCHIVE_INDEX = ["slug", "play_id", "points"]
LIQUIDITY_LABELS = {"low": "Lower", "middle": "Middle", "high": "Higher"}


def load_cohort(name, count):
    pilot = name == "pilot"
    folder = P if pilot else P / name
    prefix = "ingame_" if pilot else ""
    games = pd.read_csv(folder / ("markets.csv" if pilot else "selected_games.csv"),
                        dtype={"token_home": str, "token_away": str})
    checks = pd.read_csv(folder / ("ingame_market_checks.csv" if pilot else "collection_checks.csv"))
    if "status" in checks:
        checks = checks.loc[checks.status.eq("collected")]
    manifest = games.loc[games.selected].merge(checks, on="slug", validate="one_to_one", how="outer")
    events = pd.read_parquet(folder / f"{prefix}events.parquet")
    trades = pd.read_parquet(folder / f"{prefix}trades.parquet")
    if (len(manifest) != count or manifest.selected.isna().any()
            or set(manifest.slug) != set(events.slug) or set(manifest.slug) != set(trades.slug)):
        raise ValueError(f"Inconsistent game inventory for {name}")
    for frame in (events, trades):
        if str(frame.ts.dt.tz) != "UTC":
            raise ValueError(f"Expected UTC timestamps for {name}")
    for column in ("tip_utc", "final_play_utc", "game_start_utc"):
        manifest[column] = pd.to_datetime(manifest[column], utc=True)
    return manifest, events.groupby("slug"), trades.groupby("slug")


def analyze_game(game, events, trades):
    start, end = ingame.window(game)
    captured = events.loc[events.ts.ge(start) & events.ts.lt(end), "ts"]
    if (captured.min() != game.tip_utc or captured.max() != game.final_play_utc
            or not start <= game.tip_utc < game.final_play_utc < end
            or events.espn_event_id.isna().any() or events.espn_event_id.nunique() != 1):
        raise ValueError(f"Unverified game boundaries or ESPN identity for {game.slug}")

    # Use the final period end marker, which can precede the last feed row.
    final_markers = events.loc[events.period.eq(events.period.max())
                               & events.text.str.fullmatch(r"End of the .* (?:Quarter|Overtime)"), "ts"]
    if len(final_markers) != 1 or not game.tip_utc < final_markers.iloc[0] <= game.final_play_utc:
        raise ValueError(f"Missing or inconsistent final-period end for {game.slug}")
    final = final_markers.iloc[0]

    duplicate = trades.duplicated(TRADE_KEY)
    right_market = trades.conditionId.eq(game.condition_id)
    home = trades.asset.eq(game.token_home)
    known_asset = home | trades.asset.eq(game.token_away)
    in_capture = trades.ts.ge(start) & trades.ts.lt(end)
    valid_price = trades.price.between(0, 1) & trades.price_home.between(0, 1)
    valid_size = trades["size"].gt(0) & np.isfinite(trades["size"])
    complete_key = trades[TRADE_KEY].notna().all(axis=1)
    valid = right_market & known_asset & in_capture & valid_price & valid_size & complete_key
    if not np.allclose(trades.loc[valid, "price_home"],
                       trades.price.where(home, 1 - trades.price).loc[valid], rtol=0, atol=1e-9):
        raise ValueError(f"Home-price orientation mismatch for {game.slug}")
    audit, paths = sr.match_game(events, trades.loc[valid & ~duplicate], game.tip_utc, final)
    live = trades.loc[valid & ~duplicate & trades.ts.between(game.tip_utc, final)]
    duration = (final - game.tip_utc).total_seconds() / 60
    summary = {
        "slug": game.slug, "espn_event_id": events.espn_event_id.iloc[0],
        "tip_utc": game.tip_utc, "final_period_end_utc": final, "last_espn_row_utc": game.final_play_utc,
        "game_minutes": duration, "input_trades": len(trades), "duplicate_trades": int(duplicate.sum()),
        "wrong_market_trades": int((~right_market).sum()), "unknown_asset_trades": int((~known_asset).sum()),
        "out_of_capture_trades": int((~in_capture).sum()), "missing_trade_ts": int(trades.ts.isna().sum()),
        "invalid_price_or_size_trades": int((~(valid_price & valid_size)).sum()),
        "missing_trade_key_rows": int((~complete_key).sum()),
        "live_trades": len(live), "live_trade_seconds": live.ts.nunique(),
        "live_usdc_per_minute": (live["size"] * live.price).sum() / duration,
        "input_plays": len(events), "missing_play_ts": int(events.ts.isna().sum()),
        "timestamp_tied_scoring_plays": int(audit.loc[audit.ts.notna(), "ts"].duplicated(keep=False).sum()),
        "scoring_plays": len(audit), "eligible_plays": len(paths),
        "game_status": "eligible" if len(paths) else "no_eligible_scoring_plays",
    }
    return summary, audit, paths


def archive_curve():
    archive = pd.read_csv(P / "ingame_scoring_reaction.csv", dtype={"play_id": str})
    trades = pd.read_parquet(P / "ingame_trades.parquet")
    events = pd.read_parquet(P / "ingame_events.parquet")
    original = ingame.scoring_reaction(trades, events).rename(columns=str)
    original.play_id = original.play_id.astype(str)
    pd.testing.assert_frame_equal(original, archive, check_dtype=False, atol=1e-12, rtol=0)
    paths = archive.set_index(ARCHIVE_INDEX) * 100
    paths.columns = paths.columns.astype(int)
    return sr.cluster_curve(paths)


def descriptive_results(paths, audit, games):
    groups = games.loc[games.eligible_plays.gt(0)].copy()
    groups["liquidity_group"] = pd.qcut(groups.live_usdc_per_minute, 3, labels=list(LIQUIDITY_LABELS))
    groups = groups.set_index("slug")
    by_game = paths.groupby(level="slug").mean()
    metrics = pd.DataFrame([sr.speed_metrics(row) for _, row in by_game.iterrows()], index=by_game.index)
    game_speed = groups[["cohort", "eligible_plays", "live_usdc_per_minute", "liquidity_group"]].join(metrics)

    aligned = audit.set_index(["slug", "play_id"]).loc[paths.index]
    pilot_slugs = groups.index[groups.cohort.eq("pilot")]
    short = paths.loc[:, -10:30].sub(paths[-10], axis=0)
    samples = {
        "expanded": paths,
        "pilot_same_rules": paths.loc[paths.index.get_level_values("slug").isin(pilot_slugs)],
        "fresh_30s": paths.loc[aligned.max_trade_age_s.le(30)],
        "fresh_10s": paths.loc[aligned.max_trade_age_s.le(10)],
        "nonoverlap": paths.loc[aligned.nearest_score_gap_s.gt(180)],
        "short_all": short,
        "short_nonoverlap": short.loc[aligned.nearest_score_gap_s.gt(40)],
    }
    curves = [sr.cluster_curve(sample).assign(sample=name) for name, sample in samples.items() if len(sample)]
    curves.append(archive_curve().assign(sample="pilot_archived"))

    liquidity_curves = []
    liquidity_speed = []
    for group, sub in groups.groupby("liquidity_group", observed=True):
        group_paths = paths.loc[paths.index.get_level_values("slug").isin(sub.index)]
        incremental = group_paths.loc[:, 0:30].sub(group_paths[0], axis=0)
        liquidity_curves.append(sr.cluster_curve(incremental).assign(liquidity_group=group))
        liquidity_speed.append({
            "liquidity_group": group, "games": len(sub), "plays": len(group_paths),
            "min_usdc_per_minute": sub.live_usdc_per_minute.min(),
            "median_usdc_per_minute": sub.live_usdc_per_minute.median(),
            "max_usdc_per_minute": sub.live_usdc_per_minute.max(),
            **sr.speed_metrics(incremental.groupby(level="slug").mean().mean()),
        })
    return (pd.concat(curves, ignore_index=True), game_speed.reset_index(),
            pd.concat(liquidity_curves, ignore_index=True), pd.DataFrame(liquidity_speed))


def plot_results(curves, liquidity, liquidity_speed):
    plt.rcParams.update({"font.size": 16, "axes.titlesize": 22, "axes.labelsize": 17,
                         "axes.spines.top": False, "axes.spines.right": False})

    def plot_line(ax, frame, label, color, *, band=False, style="-"):
        ax.plot(frame.second, frame.estimate_pp, style, lw=3, color=color, label=label)
        if band:
            ax.fill_between(frame.second, frame.lo95_pp, frame.hi95_pp, color=color, alpha=.17, linewidth=0)

    def save(fig, ax, name, title, ylabel, xlim):
        ax.set(title=title, xlabel="Seconds from ESPN scoring timestamp", ylabel=ylabel, xlim=xlim)
        ax.axhline(0, color=".45", lw=1, zorder=0)
        ax.axvline(0, color=".45", lw=1, ls=":", zorder=0)
        ax.grid(axis="y", alpha=.2)
        ax.legend(frameon=False, fontsize=14, loc="upper left")
        fig.savefig(FIGURES / name, dpi=180)
        plt.close(fig)

    ylabel = "Change toward scorer vs. −60 s (pp)"
    expanded = curves.loc[curves["sample"].eq("expanded")]
    event = expanded.loc[expanded.weighting.eq("event")]
    fig, ax = plt.subplots(figsize=(11, 6.4), layout="constrained")
    plot_line(ax, event, "Event-weighted · 95% game-bootstrap interval", "#14678c", band=True)
    plot_line(ax, expanded.loc[expanded.weighting.eq("equal_game")],
              "Equal-game-weighted · 95% interval", "#a64100", band=True, style="--")
    save(fig, ax, "fig_scoring_66_reaction.png", f"Scoring reaction across {event.games.iloc[0]} NBA games",
         ylabel, (-60, 120))

    fig, ax = plt.subplots(figsize=(11, 6.4), layout="constrained")
    pilot = curves.loc[curves["sample"].eq("pilot_same_rules") & curves.weighting.eq("event")]
    archived = curves.loc[curves["sample"].eq("pilot_archived") & curves.weighting.eq("event")]
    plot_line(ax, event, f"Expanded · {event.games.iloc[0]} games · 95% interval", "#14678c", band=True)
    plot_line(ax, pilot, f"Pilot with expanded rules · {pilot.games.iloc[0]} games", "#a64100", style="--")
    ax.scatter(archived.second, archived.estimate_pp, marker="D", s=33, color="#604594",
               label="Archived pilot · original offsets", zorder=3)
    save(fig, ax, "fig_scoring_66_vs_pilot.png", "Scoring reaction in the pilot and expanded samples",
         ylabel, (-60, 120))

    fig, ax = plt.subplots(figsize=(11, 6.4), layout="constrained")
    half_gain = liquidity_speed.set_index("liquidity_group").first_half_gain_s
    for (name, group), color in zip(liquidity.query("weighting == 'equal_game'").groupby(
            "liquidity_group", sort=False, observed=True), ("#a64100", "#604594", "#14678c"), strict=True):
        label = f"{LIQUIDITY_LABELS[name]} notional · {group.games.iloc[0]} games · halfway at {half_gain[name]:g} s"
        plot_line(ax, group, label, color, band=True)
        halfway = group.loc[group.second.eq(half_gain[name])]
        ax.scatter(halfway.second, halfway.estimate_pp, s=45, color=color, zorder=3)
    fig.supxlabel("Equal-game-weighted curves and 95% game-bootstrap intervals", fontsize=14)
    save(fig, ax, "fig_scoring_66_liquidity.png", "Exploratory scoring reaction by traded notional",
         "Change toward scorer since second 0 (pp)", (0, 30))


def main():
    summaries, audits, paths = [], [], []
    for cohort, count in COHORTS.items():
        manifest, events, trades = load_cohort(cohort, count)
        for _, game in manifest.iterrows():
            summary, audit, path = analyze_game(game, events.get_group(game.slug), trades.get_group(game.slug))
            summaries.append(dict(summary, cohort=cohort))
            audits.append(audit.assign(cohort=cohort))
            paths.append(pd.concat({game.slug: path}, names=["slug"]))
    games = pd.DataFrame(summaries)
    audit = pd.concat(audits, ignore_index=True)
    paths = pd.concat(paths, verify_integrity=True)
    if games.slug.duplicated().any() or games.espn_event_id.duplicated().any():
        raise ValueError("Repeated game in cohort inputs")
    if len(paths) != audit.status.eq("eligible").sum():
        raise ValueError("Eligible scoring counts disagree")
    curves, pace, liquidity, liquidity_speed = descriptive_results(paths, audit, games)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, frame in {
        "curves": curves, "game_audit": games, "scoring_play_audit": audit,
        "game_speed": pace, "liquidity_curves": liquidity, "liquidity_speed": liquidity_speed,
    }.items():
        frame.to_csv(OUTPUT / f"{name}.csv", index=False, float_format="%.10g")
    plot_results(curves, liquidity, liquidity_speed)
    print(audit.groupby(["cohort", "status"]).size().to_string())


if __name__ == "__main__":
    main()
