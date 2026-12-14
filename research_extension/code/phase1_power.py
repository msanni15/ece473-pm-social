"""Task 6: statistical power / minimum detectable effects (MDE).

(1) Game-level MDE for paired forecast comparisons: resample whole test games from the
    empirical per-game squared-error pairs of the corrected November evaluation, for a
    range of test-set sizes G; MDE(G) = (z_.975 + z_.80) * SE(G).
(2) Information-event coverage: per-game rates of candidate information events in the
    original 66 games (and expanded games when available), the expected number of events
    at different sample sizes, and the MDE for an event-study mean difference against
    one matched control minute per event.
Increasing the sample size narrows uncertainty; it does not guarantee significance.
"""
import json

import numpy as np
import pandas as pd
from scipy.stats import norm

import rx_common as rx
import rx_data as dd
import rx_framework as fw
from phase1_corrections import FEATS, SOCIAL_COLS, split, variant_panels

OUT = rx.EXT / "results/phase1/power"
OUT.mkdir(parents=True, exist_ok=True)
Z = norm.ppf(.975) + norm.ppf(.80)
GRID = [34, 66, 84, 110, 150, 200, 250, 300, 368]


def game_mde(include_std):
    variants, _ = variant_panels(include_std)
    key = "V4_all_corrections" if include_std else "V4_all_corrections_except_queries"
    m, s = variants[key]
    panel = split(fw.build_panel(m, s))
    rows = []
    rng = np.random.default_rng(fw.SEED)
    for h in fw.HORIZONS:
        r = fw.model_rows(panel, FEATS, [f"y{h}"])
        tr, te = r[r.cohort.isin(["pilot", "oct24"])], r[r.cohort == "nov34"]
        pr = fw.predict_models(tr, te, fw.MODELS, f"y{h}")
        for a, b in [("M3", "M2"), ("M2", "M0"), ("M2", "M1")]:
            g = pd.DataFrame({"a": (pr[a] - pr.y) ** 2, "b": (pr[b] - pr.y) ** 2, "slug": pr.slug}).groupby("slug").sum()
            A, B = g.a.to_numpy(), g.b.to_numpy()
            for G in GRID:
                idx = rng.integers(0, len(A), size=(4000, G))
                ch = 100 * (np.sqrt(A[idx].sum(1) / B[idx].sum(1)) - 1)
                se = ch.std(ddof=1)
                rows.append({"variant": key, "horizon": h, "model": a, "vs": b, "test_games": G,
                             "observed_change_pct_34": 100 * (np.sqrt(A.sum() / B.sum()) - 1),
                             "se_pct": se, "mde_pct_80power": Z * se, "mde_pct_90power": (norm.ppf(.975) + norm.ppf(.9)) * se})
    return pd.DataFrame(rows)


def event_coverage(include_std):
    """Candidate information events per game and event-study MDE."""
    import re
    avail = re.compile(r"\b(ruled out|questionable|probable|doubtful|out for|won'?t return|will not return|"
                       r"(is|are) out|injur(y|ed)|ankle|knee|hamstring|concussion|locker room|starting lineup|"
                       r"starters?|lineup|will start|available|return(s|ing)? (tonight|to the game))\b", re.I)
    breaking = re.compile(r"\b(breaking|sources?:|per sources|report(s|ed|edly)?:?|according to)\b", re.I)
    games = dd.original_games()
    if include_std:
        posts, _ = dd.std_posts_for(tuple(sorted(games.slug)))
        posts = posts[posts.retained]
        source = "standardized_queries_retained"
    else:
        posts = dd.original_posts()
        source = "original_queries"
    tip = posts.slug.map(games.set_index("slug").tip_utc)
    fin = posts.slug.map(games.set_index("slug").final_play_utc)
    ing = posts[(posts.observable_at >= tip) & (posts.observable_at <= fin)].copy()
    ing["avail"] = ing.text.fillna("").str.contains(avail)
    ing["breaking"] = ing.text.fillna("").str.contains(breaking)
    n_games = games.slug.nunique()
    ev = pd.concat([rx.events(c) for c in dd.ORIGINAL])
    ev = ev[ev.slug.isin(games.slug)]
    types = {"in_game_posts": len(ing), "availability_or_lineup_keyword_posts": int(ing.avail.sum()),
             "breaking_or_report_style_posts": int(ing.breaking.sum()),
             "injury_keyword_posts_original_regex": int(ing.kw_injury.sum()),
             "games_with_any_availability_post": int(ing[ing.avail].slug.nunique()),
             "scoring_plays": int(ev.scoring_play.sum())}
    rates = {k: v / n_games for k, v in types.items() if k != "games_with_any_availability_post"}
    # outcome noise: absolute 5-minute log-odds change at random in-game minutes (corrected price)
    m = dd.market_trades_only()
    panel = fw.build_panel(m.drop(columns=SOCIAL_COLS), None)
    sd_abs5 = float(panel.loc[panel.in_game, "y5"].abs().std())
    sd_sgn5 = float(panel.loc[panel.in_game, "y5"].std())
    rows = []
    for G in GRID:
        for k, rate in rates.items():
            n = rate * G
            rows.append({"source": source, "event_type": k, "games": G, "expected_events": n,
                         "mde_abs_move_5min_logodds": Z * np.sqrt(2) * sd_abs5 / np.sqrt(n) if n > 0 else np.nan,
                         "mde_signed_move_5min_logodds": Z * np.sqrt(2) * sd_sgn5 / np.sqrt(n) if n > 0 else np.nan})
    return types, pd.DataFrame(rows), {"sd_abs_5min_change": sd_abs5, "sd_signed_5min_change": sd_sgn5}


def main(include_std=False):
    gm = game_mde(include_std)
    gm.to_csv(OUT / "game_level_mde.csv", index=False)
    types, ev, sds = event_coverage(include_std)
    ev.to_csv(OUT / "event_coverage_mde.csv", index=False)
    (OUT / "event_counts_original_66.json").write_text(json.dumps({"counts": types, **sds}, indent=2))
    print(gm[(gm.horizon == 1)].pivot_table(index="test_games", columns=["model", "vs"], values="mde_pct_80power").round(3))
    print(json.dumps(types, indent=1), sds)
    print(ev[ev.games.isin([66, 250, 368])].round(3).to_string(index=False))


if __name__ == "__main__":
    import sys
    main("--std" in sys.argv)
