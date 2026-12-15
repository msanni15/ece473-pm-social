"""Phase 2: minute-level feature panel (config/phase2_feature_spec.json, frozen sha cd3b0a09...).

Builds, for every eligible game, the market/game-state baseline features (Phase 1), the original
activity features (ACT, corrected data), every Phase 2 social feature group, the price targets
(1/5/15 min) and the trading targets. Data preparation only: modelling scripts restrict to the
development and validation splits.

Output: research_extension/data/processed/social/minute_panel.parquet
"""
import json

import numpy as np
import pandas as pd

import rx_common as rx
import rx_data as dd
import rx_framework as fw

OUT = rx.EXT / "data/processed/social"
SPEC = json.loads((rx.EXT / "config/phase2_feature_spec.json").read_text())
GROUPS = {
    "SENT": ["sent_net5", "sent_intensity5", "sent_disagree5"],
    "PRED": ["pred_net15", "pred_count15"],
    "AVAIL": ["avail_net15", "avail_count15"],
    "TACT": ["tact_count5", "tact_net5"],
    "BREAK": ["break_count15", "break_net15"],
    "OPIN": ["opin_count5", "opin_net5"],
    "REACT": ["react_count5", "react_net5"],
    "NOVEL": ["novel_count15", "novel_net15"],
    "REPEAT": ["repeat_count5", "repeat_share5"],
    "PUBLIC": ["public_count5", "public_net5"],
    "CRED": ["cred_count5", "cred_net15", "cred_avail15"],
    "FAN": ["fan_count5", "fan_net5"],
    "AUTO": ["auto_count5"],
    "RECENCY": ["n_t0", "n_t1_4", "n_t5_14", "net_t0"],
    "NONSCORE": ["nonreact_count5", "nonreact_net5"],
    "DECAY": ["decay_attn", "decay_net"],
}
GROUPS["CONTENT"] = sum((GROUPS[g] for g in ["SENT", "PRED", "AVAIL", "TACT", "BREAK", "OPIN", "REACT"]), [])
GROUPS["TIMING"] = GROUPS["RECENCY"] + GROUPS["NONSCORE"] + GROUPS["DECAY"]
GROUPS["ACT"] = list(fw.BSKY_ORIG)
GROUPS["ALL"] = list(dict.fromkeys(GROUPS["ACT"] + GROUPS["CONTENT"] + GROUPS["NOVEL"] + GROUPS["REPEAT"] + GROUPS["PUBLIC"]
                                   + GROUPS["CRED"] + GROUPS["FAN"] + GROUPS["AUTO"] + GROUPS["TIMING"]))
TRADE_A1 = ["lv1", "lv5", "lv15", "lt1", "lt5", "rv_past5", "rv_past15", "abs_logit", "p_var", "flow_ratio_past5"]
TRADE_A2 = TRADE_A1 + ["time_left", "abs_score_diff", "abs_score_diff_scaled", "pts_last1", "pts_last5", "abs_espn_gap"]


def per_post_values(p):
    p = p.copy()
    sign = np.select([p.sentiment_target.eq("home"), p.sentiment_target.eq("away")], [1.0, -1.0], 0.0)
    sh, sa = p.sent_toward_home.fillna(0.0), p.sent_toward_away.fillna(0.0)
    p["v_n"] = 1.0
    p["v_targeted"] = (p.sent_toward_home.notna() | p.sent_toward_away.notna()).astype(float)
    p["v_net"] = sh - sa
    p["v_abs"] = p.abs_compound
    p["v_c"] = p.compound
    p["v_c2"] = p.compound ** 2
    p["v_pred"] = p.prediction.astype(float)
    p["v_pred_signed"] = p.prediction_direction * sign * p.prediction
    p["v_avail"] = p.availability.astype(float)
    p["v_avail_signed"] = p.avail_direction * sign * p.availability
    info_dir = np.where(p.availability, p.avail_direction, np.sign(p.compound)) * sign
    for flag, col in [("tact", p.content_category.eq("tactical")), ("opin", p.content_category.eq("opinion")),
                      ("react", p.content_category.eq("reaction")), ("break", p.content_category.eq("breaking_report") | p.breaking),
                      ("novel", p.novelty_class.eq("potentially_novel")),
                      ("repeat", p.novelty_class.eq("repeated_information")),
                      ("public", p.novelty_class.eq("reaction_to_public_event")),
                      ("cred", p.credible_source.fillna(False).astype(bool)),
                      ("fan", p.source_category.eq("general_fan")), ("auto", p.source_category.eq("automated_feed")),
                      ("nonreact", ~p.after_scoring_120s.fillna(False).astype(bool))]:
        m = col.astype(float)
        p[f"v_{flag}"] = m
        p[f"v_{flag}_net"] = m * p.v_net
        p[f"v_{flag}_info"] = m * info_dir
    p["v_cred_avail"] = p.v_cred * p.v_avail_signed
    return p


def minute_features(posts, grid):
    p = per_post_values(posts.drop_duplicates(["slug", "uri"]))
    p["minute"] = p.observable_at.dt.floor("min")
    vals = [c for c in p.columns if c.startswith("v_")]
    agg = p.groupby(["slug", "minute"])[vals].sum().reset_index()
    g = grid[["slug", "minute"]].merge(agg, on=["slug", "minute"], how="left").fillna(0.0)
    g = g.sort_values(["slug", "minute"]).reset_index(drop=True)
    gb = g.groupby("slug")
    roll = lambda col, w: gb[col].transform(lambda s: s.rolling(w, min_periods=1).sum())
    f = pd.DataFrame({"slug": g.slug, "minute": g.minute})
    n5, n15 = roll("v_n", 5), roll("v_n", 15)
    f["sent_net5"] = roll("v_net", 5) / (roll("v_targeted", 5) + 1)
    f["sent_intensity5"] = roll("v_abs", 5) / n5.clip(lower=1)
    mean5 = roll("v_c", 5) / n5.clip(lower=1)
    f["sent_disagree5"] = np.where(n5 >= 2, np.sqrt(np.clip(roll("v_c2", 5) / n5.clip(lower=1) - mean5 ** 2, 0, None)), 0.0)
    f["pred_net15"] = roll("v_pred_signed", 15)
    f["pred_count15"] = np.log1p(roll("v_pred", 15))
    f["avail_net15"] = roll("v_avail_signed", 15)
    f["avail_count15"] = np.log1p(roll("v_avail", 15))
    for k, w in [("tact", 5), ("opin", 5), ("react", 5), ("public", 5), ("fan", 5), ("nonreact", 5)]:
        f[f"{k}_count{w}"] = np.log1p(roll(f"v_{k}", w))
        f[f"{k}_net{w}"] = roll(f"v_{k}_net", w) / (roll(f"v_{k}", w) + 1)
    f["break_count15"] = np.log1p(roll("v_break", 15))
    f["break_net15"] = roll("v_break_info", 15) / (roll("v_break", 15) + 1)
    f["novel_count15"] = np.log1p(roll("v_novel", 15))
    f["novel_net15"] = roll("v_novel_info", 15)
    f["repeat_count5"] = np.log1p(roll("v_repeat", 5))
    f["repeat_share5"] = roll("v_repeat", 5) / (n5 + 1)
    f["cred_count5"] = np.log1p(roll("v_cred", 5))
    f["cred_net15"] = roll("v_cred_info", 15) / (roll("v_cred", 15) + 1)
    f["cred_avail15"] = roll("v_cred_avail", 15)
    f["auto_count5"] = np.log1p(roll("v_auto", 5))
    f["n_t0"] = np.log1p(g.v_n)
    f["n_t1_4"] = np.log1p(n5 - g.v_n)
    f["n_t5_14"] = np.log1p(n15 - n5)
    f["net_t0"] = g.v_net / (g.v_targeted + 1)
    w = np.exp(-np.arange(15) / 2.0)
    dec = lambda col: gb[col].transform(lambda s: s.rolling(15, min_periods=1).apply(lambda x: float(np.dot(x[::-1], w[:len(x)])), raw=True))
    f["decay_attn"] = dec("v_n")
    f["decay_net"] = dec("v_net") / (dec("v_targeted") + 1)
    return f


def future_window(g, col, h, how):
    """Sum (or root-sum-of-squares) of col over t+1..t+h within a game; NaN unless all in-game."""
    out = pd.Series(0.0, index=g.index)
    ok = pd.Series(True, index=g.index)
    gb = g.groupby("slug")
    for k in range(1, h + 1):
        v = gb[col].shift(-k)
        ok &= gb.in_game.shift(-k).fillna(False).astype(bool)
        out = out + (v ** 2 if how == "ss" else v)
    out = np.sqrt(out) if how == "ss" else out
    return out.where(ok)


def trading_features(panel):
    g = panel
    gb = g.groupby("slug")
    rs = lambda col, w: gb[col].transform(lambda s: s.rolling(w, min_periods=w).sum())
    g["lv1"], g["lv5"], g["lv15"] = np.log1p(g.volume_usd), np.log1p(rs("volume_usd", 5)), np.log1p(rs("volume_usd", 15))
    g["lt1"], g["lt5"] = np.log1p(g.n_trades), np.log1p(rs("n_trades", 5))
    g["dl2"] = g.dlogit ** 2
    g["rv_past5"], g["rv_past15"] = np.sqrt(rs("dl2", 5)), np.sqrt(rs("dl2", 15))
    g["abs_logit"] = g.logit_p.abs()
    g["p_var"] = g.p_home * (1 - g.p_home)
    b5, s5 = rs("buy_home_usd", 5), rs("sell_home_usd", 5)
    g["flow_ratio_past5"] = np.where((b5 + s5) > 0, (b5 - s5) / (b5 + s5), 0.0)
    g["abs_score_diff"] = g.score_diff.abs()
    g["abs_score_diff_scaled"] = g.score_diff_scaled.abs()
    g["pts_tot"] = g.pts_home + g.pts_away
    g["pts_last1"], g["pts_last5"] = g.pts_tot, rs("pts_tot", 5)
    g["abs_espn_gap"] = g.espn_gap.abs()
    for h in (5, 15):
        g[f"vol{h}"] = np.log1p(future_window(g, "volume_usd", h, "sum"))
        g[f"ntr{h}"] = np.log1p(future_window(g, "n_trades", h, "sum"))
        g[f"rv{h}"] = future_window(g, "dlogit", h, "ss")
    fb, fs = future_window(g, "buy_home_usd", 5, "sum"), future_window(g, "sell_home_usd", 5, "sum")
    g["flow5"] = np.where((fb + fs) > 0, (fb - fs) / (fb + fs), 0.0)
    g.loc[fb.isna(), "flow5"] = np.nan
    return g


def main():
    man = pd.read_csv(dd.EXP / "split_manifest.csv")
    keep = man[man.eligible_social]
    slugs = set(keep.slug)
    m = pd.read_parquet(dd.EXP / "market_minute.parquet")
    m = m[m.slug.isin(slugs)].copy()
    m["minute"] = rx.utc(m.minute)
    m["game_start_utc"] = m.slug.map(dd.candidates().set_index("slug").game_start_utc)
    std = pd.read_parquet(dd.EXP / "bluesky_posts_std.parquet")
    std = std[std.slug.isin(slugs) & std.retained]
    wins = pd.read_parquet(dd.EXP / "bluesky_windows_std.parquet")
    wins = wins[wins.slug.isin(slugs)]
    cov = dd.std_coverage(wins, m[["slug", "minute"]])
    act = dd.social_minutes(std, m, "observable_at", cov)
    panel = fw.build_panel(m, act)
    posts = pd.read_parquet(OUT / "posts_features.parquet")
    posts = posts[posts.slug.isin(slugs)]
    feats = minute_features(posts, panel[["slug", "minute"]])
    panel = panel.merge(feats, on=["slug", "minute"], how="left", validate="one_to_one")
    panel = trading_features(panel)
    info = keep.set_index("slug")
    panel["split"] = panel.slug.map(info.split)
    panel["game_date"] = panel.slug.map(info.game_date_local)
    panel["home"], panel["away"] = panel.slug.map(info.home), panel.slug.map(info.away)
    panel["cohort"] = panel.slug.map(dd.original_games().set_index("slug").cohort).fillna(panel.split)
    panel.to_parquet(OUT / "minute_panel.parquet", index=False)
    (OUT / "feature_groups.json").write_text(json.dumps({**GROUPS, "TRADE_A1": TRADE_A1, "TRADE_A2": TRADE_A2}, indent=1))
    ing = panel[panel.in_game]
    print("rows", len(panel), "in-game", len(ing), "games", panel.slug.nunique())
    desc = ing.groupby("split")[GROUPS["CONTENT"] + GROUPS["NOVEL"] + GROUPS["CRED"]].apply(lambda d: (d != 0).mean()).T.round(3)
    print("share of in-game minutes with nonzero feature:\n", desc.to_string())


if __name__ == "__main__":
    main()
