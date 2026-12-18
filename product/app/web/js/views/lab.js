// Research Lab: pre-registered tests (exploratory vs confirmatory kept apart), eligibility funnel, category and
// source comparisons, reaction distributions, base rates, coverage, and what the earlier in-game study found.
import { load, esc, pct, pts, nfmt, categoryLabel, estimateHTML, tierChip, missingText, mins } from "../util.js";

const Q = {
  H1_post: "Does the price still move in the news direction in the 30 min after the official report?",
  H2_pre: "Does the price move in the news direction before the official report?",
  H3_post_diff: "When monitored social platforms carried the news first, is less left to move at the report?",
};

function ciBar(e, lo = -0.01, hi = 0.015) {
  if (!e || e.value == null || !e.ci95) return "";
  const X = (v) => (100 * (Math.min(hi, Math.max(lo, v)) - lo)) / (hi - lo);
  return `<div class="ci" aria-hidden="true"><div class="axis"></div><div class="zero" style="left:${X(0)}%"></div>
    <div class="band" style="left:${X(e.ci95[0])}%;width:${X(e.ci95[1]) - X(e.ci95[0])}%"></div>
    <div class="pt" style="left:calc(${X(e.value)}% - 1px)"></div></div>
    <div class="small muted" style="display:flex;justify-content:space-between"><span>${pts(lo)}</span><span>0</span><span>${pts(hi)}</span></div>`;
}

function histogram(h, label) {
  if (!h?.n?.length) return `<div class="empty">No ${esc(label)} data.</div>`;
  const max = Math.max(...h.n, 1);
  return `<div class="bars">${h.n.map((n, i) => `<div class="b"><span class="mono small">${h.edges_pts[i] >= 0 ? "+" : ""}${h.edges_pts[i]} to ${h.edges_pts[i + 1]}</span>
    <div class="track"><span style="width:${(100 * n) / max}%"></span></div><span class="num">${nfmt(n)}</span></div>`).join("")}</div>`;
}

/** One plain-language sentence per result. */
function verdict(t) {
  const e = t.estimate || {}, v = e.value, p = t.p_holm;
  if (v == null || p == null) return "";
  const sig = p < 0.05;
  const say = {
    H1_post: sig ? `Yes: prices kept moving about ${Math.abs(v * 100).toFixed(1)} pts in the news direction after the official report.` : "No clear move after the official report.",
    H2_pre: sig ? `Yes: prices had already moved about ${Math.abs(v * 100).toFixed(1)} pts before the official report.` : "No clear move before the official report.",
    H3_post_diff: sig ? `Yes: when social media had the news first, about ${Math.abs(v * 100).toFixed(1)} pts less was left to move at the report.` : "No meaningful difference between social-first and other news (within ±1 pt).",
  }[t.id];
  return say ? `<p class="verdict ${sig ? "yes" : "no"}">${say}</p>` : "";
}

export async function lab() {
  const [ev, lab, br, src] = await Promise.all([load("stats/evidence.json"), load("stats/lab.json"), load("stats/base_rates.json"), load("sources.json")]);
  const tests = (ev?.tests || []).map((t) => {
    const e = t.estimate || {};
    const sig = t.p_holm == null ? "–" : t.p_holm < 0.001 ? "< 0.001" : t.p_holm.toFixed(3);
    return `<section class="card">
      <div style="display:flex;justify-content:space-between;gap:.5rem;align-items:baseline"><h3>${esc(t.id.split("_")[0])}</h3>${tierChip(t.tier)}</div>
      <p>${esc(Q[t.id] || t.question || "")}</p>
      <p>${estimateHTML(e, (v) => pts(v, 2))}</p>
      ${verdict(t)}
      ${t.n_social_first != null ? `<p class="small muted">${nfmt(t.n_social_first)} social-first vs ${nfmt(t.n_other)} other events</p>` : ""}
      <p class="small muted">${esc(t.label || "")}</p>
      ${ciBar(e)}
      <table class="small"><tbody>
        <tr><td>Statistical: Holm-adjusted one-sided p</td><td class="num">${esc(sig)}</td></tr>
        <tr><td>Minimum detectable effect (80% power)</td><td class="num">${t.mde == null ? "–" : pts(t.mde, 2).replace("+", "")}</td></tr>
        <tr><td>Economic: typical spread (Roll estimate)</td><td class="num">${t.roll_spread_pts != null ? t.roll_spread_pts.toFixed(2) + " pts" : "–"}</td></tr>
      </tbody></table>
      ${e.value == null ? `<p class="note">${esc(missingText(e.missing) || "Not computed")}</p>` : ""}
    </section>`;
  }).join("");
  const funnel = (ev?.eligibility_funnel || []);
  const fmax = Math.max(...funnel.map((f) => f.n), 1);
  const cats = (lab?.by_season_category || []).filter((r) => r.changes >= 20).sort((a, b) => a.season.localeCompare(b.season) || b.changes - a.changes);
  const rbc = lab?.reaction_by_category || [];
  const catRows = [...new Set(rbc.map((r) => r.category))].map((c) => {
    const pre = rbc.find((r) => r.category === c && r.move === "pre")?.estimate, post = rbc.find((r) => r.category === c && r.move === "post")?.estimate;
    return `<tr><td>${esc(categoryLabel(c))}</td><td>${estimateHTML(pre, (v) => pts(v, 2))}</td><td>${estimateHTML(post, (v) => pts(v, 2))}</td></tr>`;
  }).join("");
  const brRows = Object.entries(br?.by_season || {}).sort().map(([s, d]) => `<tr><td>${esc(s)}</td><td class="num">${nfmt(d.games)}</td>
    <td>${estimateHTML(d.questionable_to_out)}</td><td>${estimateHTML(d.questionable_to_available || d.questionable_to_playing)}</td></tr>`).join("");
  const lead = lab?.lead_minutes_hist || [];
  const lmax = Math.max(...lead.map((x) => x.n), 1);
  const cs = lab?.cluster_status || {};
  const csTot = Object.values(cs).reduce((a, b) => a + b, 0);

  return {
    html: `
    <h1>Research Lab</h1>
    <p class="lede">The evidence behind the product, with sample sizes and 95% confidence intervals on every number.
      <b>Exploratory</b> results come from the 2024-25 development season, where rules were tuned. <b>Confirmatory</b>
      results come from one pre-registered run on 2025-26 and 2026-27 and are shown only after the specification is frozen.
      The two are never pooled.</p>
    ${ev?.spec?.frozen ? ((ev.tests || []).some((t) => t.tier === "confirmatory") ? "" : `<p class="note">Specification frozen; the single confirmatory run has not finished. Showing exploratory development results only.</p>`) : `<p class="note locked">Specification not frozen yet: confirmatory results are hidden. Showing exploratory development results only.</p>`}
    <section class="section"><header><h2>Pre-registered questions</h2><span class="muted small">moves in probability points, signed so + = the direction the news implies</span></header>
      <div class="grid games">${tests || `<div class="empty">Development analysis not run yet.</div>`}</div>
      <p class="small muted">Statistical significance and economic size are separate: a move can be reliably above zero and still smaller than the cost of trading on it.</p>
    </section>
    <details class="more"><summary>Show the detailed tables: which events are tested, reaction distributions, categories, base rates, earlier study, data coverage</summary>
    <section class="section"><header><h2>Which events are tested</h2><span class="muted small">development season</span></header>
      <div class="bars">${funnel.map((f) => `<div class="b"><span class="small">${esc(f.step.replace(/_/g, " "))}</span><div class="track"><span style="width:${(100 * f.n) / fmax}%"></span></div><span class="num">${nfmt(f.n)}</span></div>`).join("")}</div>
    </section>
    <div class="grid two section">
      <section><header><h2>Market reaction distribution</h2></header>${tierChip("exploratory")}
        <h3 style="margin-top:.8rem">Before the report</h3>${histogram(lab?.reaction_hist?.pre, "pre-report")}
        <h3 style="margin-top:.8rem">30 min after the report</h3>${histogram(lab?.reaction_hist?.post, "post-report")}
        <p class="small muted">Bins in points (moves beyond ±10 pts are shown in the end bins). Seasons: ${esc((lab?.reaction_hist?.pre?.seasons || []).join(", ") || "–")}.</p></section>
      <section><header><h2>How early is social?</h2></header>
        <p class="small">${esc(lab?.basis_social || "")}</p>
        <div class="bars">${lead.map((x) => `<div class="b"><span class="small">${esc(mins(x.from))}–${esc(mins(x.to))}</span><div class="track"><span style="width:${(100 * x.n) / lmax}%;background:var(--color-social)"></span></div><span class="num">${nfmt(x.n)}</span></div>`).join("") || `<div class="empty">No social-first events yet.</div>`}</div>
        <h3 style="margin-top:1rem">What happened to social reports</h3>
        <div class="bars">${Object.entries(cs).map(([k, n]) => `<div class="b"><span class="small">${esc(k.replace("_", " "))}</span><div class="track"><span style="width:${(100 * n) / Math.max(csTot, 1)}%;background:var(--color-social)"></span></div><span class="num">${nfmt(n)}</span></div>`).join("") || `<div class="empty">No social reports imported.</div>`}</div>
      </section>
    </div>
    <section class="section"><header><h2>By information category</h2></header>
      <div class="scroll"><table><thead><tr><th>Season</th><th>Category</th><th>Changes</th><th>With social coverage</th><th>First seen on monitored social</th></tr></thead><tbody>
      ${cats.map((r) => `<tr><td>${esc(r.season)}</td><td>${esc(categoryLabel(r.category))}</td><td class="num">${nfmt(r.changes)}</td><td class="num">${nfmt(r.with_social_coverage)}</td><td>${estimateHTML(r.social_first_share)}</td></tr>`).join("")}
      </tbody></table></div>
      ${catRows ? `<h3 style="margin-top:1rem">Average move by category ${tierChip("exploratory")}</h3><div class="scroll"><table><thead><tr><th>Category</th><th>Before report</th><th>After report</th></tr></thead><tbody>${catRows}</tbody></table></div>
      <p class="small muted">Category means treat events as independent, so these intervals are too narrow; the pre-registered tests above use date-clustered intervals.</p>` : ""}
    </section>
    <section class="section"><header><h2>Base rates of the official report</h2>${tierChip("descriptive")}</header>
      <div class="scroll"><table><thead><tr><th>Season</th><th>Games</th><th>Questionable → out</th><th>Questionable → available</th></tr></thead><tbody>${brRows}</tbody></table></div>
    </section>
    <section class="section"><header><h2>What our earlier study found</h2><span class="muted small">previously evaluated games, in-game question</span></header>
      <ul>
        <li>On a frozen 202-game holdout, adding Bluesky activity and content to a market-plus-game-state model did not improve in-game price forecasts. Several combinations were slightly <i>worse</i> (up to +0.65% RMSE at 15 minutes). <span class="muted small">research_extension/docs/15_final_holdout_results.md</span></li>
        <li>One result, 5-minute volatility (−0.43% RMSE [−0.70, −0.16], Holm p = 0.014), did not appear in validation, was below the pre-set 0.5% practical threshold, and did not replicate on 1,972 historical games (+0.03% [−0.02, +0.09], p = 0.53). <span class="muted small">research_extension/docs/historical/HISTORICAL_REPLICATION_RESULTS.md</span></li>
        <li>Lesson used here: aggregate in-game post counts arrive too late to matter. Courtside instead measures <i>pre-game, event-level</i> timing: when a specific availability change reached each source and the price.</li>
      </ul>
    </section>
    <section class="section"><header><h2>Data coverage</h2></header>
      ${src ? coverage(src) : `<div class="empty">Coverage report not built.</div>`}
    </section>
    </details>`,
  };
}

function coverage(src) {
  const tbl = (rows, cols) => rows?.length ? `<div class="scroll"><table><thead><tr>${cols.map(([, h]) => `<th>${esc(h)}</th>`).join("")}</tr></thead><tbody>${rows.map((r) => `<tr>${cols.map(([k]) => `<td class="${typeof r[k] === "number" ? "num" : ""}">${r[k] == null ? "–" : typeof r[k] === "number" ? (r[k] < 1 && r[k] > 0 ? pct(r[k]) : nfmt(r[k])) : esc(r[k])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>` : "";
  return `
    <h3>Schedule and official reports</h3>${tbl(src.schedule, [["season", "Season"], ["games", "Reference games"], ["played", "Played"], ["status", "Check"]])}
    ${tbl(src.official_reports, [["season", "Season"], ["reports", "Reports parsed"], ["games_with_report", "Games with a report"], ["share", "Share"]])}
    <h3>Markets</h3>${tbl(src.markets, [["season", "Season"], ["games_with_market", "Games with a market"], ["games_with_pregame_trade", "With pre-game trades"], ["fresh_price_at_tip", "Fresh price at tip"], ["usable_status_changes", "Usable changes"]])}
    ${src.social_coverage ? `<h3>Monitored social platforms</h3>${tbl(src.social_coverage, [["season", "Season"], ["platform", "Platform"], ["months", "Months imported"], ["games_covered", "Games covered"], ["posts", "Distinct posts"], ["claim_posts", "Status claims"], ["failed_windows", "Failed windows"]])}` : ""}
    <p class="small muted">Reference games ≠ usable games: the tables separate games in the schedule from games with parsed reports, markets with pre-game trading, and social coverage.</p>`;
}
