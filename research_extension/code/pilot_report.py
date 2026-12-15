"""Build a self-contained results viewer from the aggregate tables and figures."""

from base64 import b64encode
from html import escape

import pandas as pd
from pilot_collect import OUT, ROOT

STYLE = """
*{box-sizing:border-box}body{font:16px/1.55 -apple-system,BlinkMacSystemFont,Arial,sans-serif;color:#132b40;margin:0;background:#fbfaf7}
main{max-width:1100px;margin:auto;padding:4% 5% 6%}header{border-top:6px solid #007970;padding-top:18px}
h1,h2,h3{line-height:1.15;letter-spacing:-.025em}h1{font-size:clamp(34px,5vw,54px);max-width:800px;margin:18px 0}h2{margin-top:52px;font-size:30px}
h3{margin:30px 0 14px}small,.label{font-weight:bold;letter-spacing:.09em;color:#007970;font-size:12px;text-transform:uppercase}
p{max-width:83ch}.intro{font-size:20px}.note{border-left:4px solid #d7a055;background:#fff4dc;padding:15px 19px}
img{max-width:100%;height:auto;display:block;margin:25px auto;border:1px solid #dde3e5}
.scroll{overflow:auto;margin:12px 0}table{border-collapse:collapse;width:100%;font-size:14px;font-variant-numeric:tabular-nums;background:white;white-space:nowrap}
td,th{padding:10px 12px;border-bottom:1px solid #dde3e5;text-align:right}th{color:white;background:#17354e}
td:first-child,th:first-child{text-align:left}a{color:#006b64;text-decoration-thickness:1px;text-underline-offset:3px}
nav{display:flex;flex-wrap:wrap;gap:24px;padding:12px 0}summary{cursor:pointer;font-weight:600;color:#006b64}
details{padding:15px 0;border-bottom:1px solid #dde3e5}footer{margin-top:45px;border-top:2px solid #ccc;padding-top:14px;font-size:14px}
@media print{body{background:white}main{padding:0}table{font-size:10px}td,th{padding:5px}img,table{break-inside:avoid}h2,h3{break-after:avoid}nav{display:none}}
"""


def table(headers, rows):
    head = "".join("<th>" + escape(str(x)) + "</th>" for x in headers)
    body = "".join(
        "<tr>" + "".join("<td>" + escape(str(x)) + "</td>" for x in row) + "</tr>" for row in rows
    )
    return (
        f'<div class="scroll"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
    )


def image(name, alt):
    src = b64encode((ROOT / "figures/misimi" / (name + ".png")).read_bytes()).decode()
    return f'<img alt="{escape(alt)}" src="data:image/png;base64,{src}">'


def read(name):
    return pd.read_csv(OUT / (name + ".csv"))


def performance(d, nba=False):
    cols = ["Horizon", "Rows", "Baseline", "With social", "RMSE gain", "MAE", "Prob. RMSE", "Prob. MAE"]
    if nba:
        cols.insert(1, "Added")
        cols.extend(["95% game interval", "Holm p"])
    rows = []
    for r in d.itertuples():
        row = [
            f"{r.horizon} min" if nba else r.horizon,
            f"{r.n:,}",
            f"{r.rmse_base:.6f}",
            f"{r.rmse:.6f}",
            f"{r.rmse_gain:+.3f}%",
            f"{r.mae:.5f}",
            f"{r.prob_rmse:.5f}",
            f"{r.prob_mae:.5f}",
        ]
        if nba:
            row.insert(1, r.model)
            row.extend(
                [
                    f"[{r.game_low:+.3f}, {r.game_high:+.3f}]",
                    f"{r.holm:.3f}" if pd.notna(r.holm) else "—",
                ]
            )
        rows.append(row)
    return table(cols, rows)


def political(name):
    d = read(name)
    return d[(d.subset == "all") & (d.model == "full")]


def nba(tag, mode):
    d = read("platform_" + tag)
    return d[(d["mode"] == mode) & (d.reference == "M2")]


def build():
    p = political("politics_results")
    u = political("politics_union_results")
    cov = read("politics_coverage")
    ucov = read("politics_union_coverage").set_index("state")
    summary = table(
        ["Race", "Trades", "Hours traded", "Initial posts", "Combined posts", "News URLs"],
        [
            [
                r.state,
                f"{r.trades:,}",
                f"{r.hours}/360",
                f"{r.posts:,}",
                f"{ucov.loc[r.state, 'posts']:,}",
                r.news,
            ]
            for r in cov.itertuples()
        ],
    )
    initial = p[p.horizon == "1h"].iloc[0]
    union = u[u.horizon == "1h"].iloc[0]
    checks = read("common_horizons")
    e = read("platform_expanded_coverage")
    by_split = table(
        ["Split", "Games", "Bluesky posts", "Mastodon posts", "Shared minutes"],
        [
            [
                s,
                len(g),
                f"{g.all_Bluesky.sum():,}",
                g.all_Mastodon.sum(),
                g.matched_Bluesky_minutes.sum(),
            ]
            for s, g in e.groupby("split")
        ],
    )
    fwd = nba("forward", "all").iloc[0]
    tests = read("platform_expanded").holm.dropna()
    review = OUT.parent / "misimi_review"
    horizons = pd.read_csv(review / "senate_horizons.csv")
    carry = horizons[
        (horizons.search == "union")
        & (horizons.scheme == "original")
        & (horizons.model == "full")
        & (horizons.reference == "no_change")
    ]
    bench = table(
        ["Horizon", "Hold price fixed", "Market + news", "With social", "Gain vs fixed price"],
        [
            [
                f"{r.hours} h",
                f"{r.rmse_base:.6f}",
                f"{u.loc[u.horizon == str(r.hours) + 'h', 'rmse_base'].iloc[0]:.6f}",
                f"{r.rmse:.6f}",
                f"{r.rmse_gain:+.2f}%",
            ]
            for r in carry.itertuples()
        ],
    )
    content = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Forecasting with social media | ECE 473</title><style>{STYLE}</style><main>
<header><div class="label">ECE 473 &nbsp; / &nbsp; December 14, 2026 &nbsp; / &nbsp; Exploratory results</div>
<h1>Does social activity help predict market moves?</h1>
<p class="intro">At one hour, adding Bluesky increased Senate forecast RMSE by {-initial.rmse_gain:.2f}% in the initial search and {-union.rmse_gain:.2f}% with combined searches. At 24 hours, the broader social model had <b>38.25% higher RMSE than holding price fixed</b>. The NBA comparison found just {e.loc[~e.fit, "matched_Bluesky_minutes"].sum()} validation game-minutes with both platforms active.</p>
<nav><a href="#politics">Senate pilot</a><a href="#platforms">NBA platforms</a><a href="#common">Shared horizons</a><a href="#method">Methods</a></nav></header>
<p class="note"><b>Reading the tables</b> &nbsp; Positive gain means lower error. Baseline and With social show log-odds RMSE. The last three error columns describe the augmented model. Each pair uses identical observations. No final NBA test games were scored.</p>
<h2 id="politics">06 &nbsp; Senate markets</h2>
<p>One contract per state from the three highest-volume eligible state Senate events. Training ends October 30 at 00:00 UTC. Evaluation runs through November 4 at 00:00 UTC. The sample ends before most election returns. Three races share one national election, so their results do not support a population confidence interval.</p>
{summary}
<h3>Does the model beat the current price?</h3>
<p>Post-score check using the broader search. At 24 hours the model recovered part of a weak baseline’s error. Only the six-hour social forecast beat both benchmarks.</p>
{bench}
<p>At six hours, with extra controls for volatility and movements in the other races, correctly paired posts improved RMSE by 0.98%. One wrong-state pairing improved it by 1.37%. The data cannot establish a race-specific signal.</p>
<p>After controlling for activity and timing, adding topic, first-seen text, linked-source and tone proxies together improved 24-hour RMSE by 0.09% with broader retrieval but worsened it by 1.28% in the initial search. These checks reuse the evaluation data.</p>
{image("politics", "Full social model gain at three hourly horizons and by state")}
<h3>Initial search · full social features</h3>{performance(p)}
<p>The baseline uses trading history, market timing, state and lagged news mentions. The added variables capture activity, candidate imbalance, topic keywords, directional tone, first-seen text, linked domains and recent activity.</p>
<details open><summary>Combined search coverage check</summary><p>Numerous searches ended near the API cap. Shorter windows recovered additional posts. The combined analysis retained 44,259 race-post assignments, up from 12,505. At 24 hours a 0.08% increase in error became a 3.27% reduction. This longer-horizon result depends on search coverage and needs independent replication.</p>{performance(u)}</details>
<details><summary>Without the news proxy</summary><p>One of five publisher checks was later than the assumed news availability time. This sensitivity drops news from both sides.</p>{performance(political("politics_no_news"))}<h3>Combined searches without news</h3>{performance(political("politics_union_no_news"))}</details>
<h2 id="platforms">02 &nbsp; NBA social platforms</h2>
<p><a href="https://support.reddithelp.com/hc/en-us/articles/49381918834964-Reddit-for-Researchers-Program">Reddit for Researchers</a> delays access by six months. These games were too recent. All validation targets matched the original study. Recollected Bluesky posts yielded slightly different individual forecasts. The alternative compares Bluesky with public hashtag timelines on mastodon.social. Mastodon coverage is sparse and represents one instance.</p>
{by_split}
<p>After filtering for valid one-minute targets, 55 of 12,529 validation rows had posts from both sites (0.44%). Across 100 equal-volume draws, neither platform beat the baseline at one minute. Randomly reducing Bluesky to development-set Mastodon posting rates also produced tiny median changes. The data are too sparse to rank platforms.</p>
{image("platforms_expanded", "Model gains and paired bootstrap intervals with raw and matched post counts")}
<h3>All qualifying posts · 87 validation games</h3>{performance(nba("expanded", "all"), True)}
<p>Intervals are pointwise percentages. {int((tests < 0.05).sum())} of {len(tests)} planned contrasts passed the Holm-adjusted 5% threshold. The planned joint contrast adds Mastodon to Bluesky. Both versus baseline is descriptive.</p>
<details><summary>Equal-volume sensitivity</summary>{performance(nba("expanded", "matched"), True)}
<p>Each platform contributes the smaller count in each game-minute. Minutes without overlap contribute zero posts to both. Sparse overlap limits conclusions about content quality.</p></details>
<details><summary>Forward-only sensitivity</summary><p>The frozen development and validation dates overlap. This check uses {fwd.train_games} October development games to predict {fwd.units} November validation games.</p>{performance(nba("forward", "all"), True)}</details>
<h2 id="common">Shared horizons</h2>
{image("common", "Political and NBA activity-only forecast gains at comparable horizons")}
{table(["Horizon", "NBA Phase 1 M3", "NBA activity", "Senate activity · initial", "Senate activity · combined"], [[f"{r.minutes} min", *[f"{v:+.4f}%" for v in [r.nba_phase1_gain, r.nba_activity_gain, r.politics_activity_gain, r.politics_union_activity_gain]]] for r in checks.itertuples()])}
<p>The activity columns use log post count, log author count, directional imbalance and its lag. The original NBA M3 uses eight activity features. Liquidity, timing, social coverage and baseline controls differ across categories. These descriptive estimates cannot establish that one category benefits more.</p>
<h2 id="method">Forecast design</h2>
<p>At each interval end, carry forward the latest observed trade, clip probabilities to 1–99% for the logit, and predict the change over the next horizon. Models use ridge regression with α = 1 and training-only scaling. Bluesky eligibility uses the later of creation and indexing. Probability errors compare inverse-logit forecasts with clipped future prices.</p>
<p>RMSE gain is 100 × (1 − augmented RMSE / baseline RMSE). NBA inference uses 10,000 paired whole-game draws with seed 473. The accompanying CSVs include date and team sensitivities, all absolute errors, matched comparisons and per-race estimates.</p>
<footer>Exploratory analysis · No individual post text or author identifiers included · 202 NBA test games reserved</footer>
</main></html>"""
    (ROOT / "docs/misimi_results.html").write_text(content)


if __name__ == "__main__":
    build()
