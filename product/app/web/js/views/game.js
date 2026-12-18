// Game Intelligence (one game) and Event detail.
// Replay: every item carries knowable_utc; items after state.asOf are removed, price lines stop at asOf,
// and reaction numbers appear only once their 30-minute window has closed.
import { load, esc, timeET, fullET, dayET, teamName, teamFull, pct, pts, mins, known, statusArrow, categoryLabel,
  clusterChip, statusAt, missingChip, missingText, timeTag, nfmt } from "../util.js";
import { priceChart } from "../chart.js";
import { priceAt } from "./center.js";
import { link } from "../main.js";

function reactionCells(r, asOf) {
  if (!r || r.missing) return `<td colspan="2">${missingChip(r?.missing) || `<span class="muted">–</span>`}</td>`;
  if (!known(r.knowable_utc, asOf)) return `<td colspan="2"><span class="chip locked" title="Window still open at the replay time">window open</span></td>`;
  const stale = r.quality?.stale ? ` <span class="chip warn" title="Last trade more than 30 min before the report">stale</span>` : "";
  return `<td class="num">${pts(r.pre?.value)}</td><td class="num">${pts(r.post?.value)}${stale}</td>`;
}

/** Score-style header: both teams, market-implied win probabilities at the replay clock (or tip-off), and time to tip. */
function matchupHeader(g, prices, asOf) {
  const tip = Date.parse(g.tipoff_utc), now = asOf ? asOf.getTime() : Date.now(), t = Math.min(now, tip);
  const series = prices?.series || {};
  let venue = "Polymarket", p = priceAt(series.polymarket, t);
  if (p == null) { venue = "Kalshi"; p = priceAt(series.kalshi, t); }
  if (p == null && !asOf && g.market?.p_home_last != null) { venue = g.market.venue === "kalshi" ? "Kalshi" : "Polymarket"; p = g.market.p_home_last; }
  const p6 = p == null ? null : priceAt(venue === "Kalshi" ? series.kalshi : series.polymarket, t - 6 * 3600e3);
  const delta = p != null && p6 != null ? p - p6 : null;
  const left = now < tip ? tip - now : 0;
  const clock = left > 0 ? `Tip-off in ${Math.floor(left / 3600e3)}h ${Math.floor((left % 3600e3) / 60e3)}m` : "At tip-off";
  const side = (k, prob, cls) => `<div class="mh-team ${cls}"><span class="mh-badge">${esc(String(k).toUpperCase())}</span>
      <div><div class="mh-name">${esc(teamName(k))}</div><div class="mh-city muted">${esc(teamFull(k).replace(" " + teamName(k), ""))}</div></div></div>
    <div class="mh-p ${cls}${prob != null && prob >= 0.5 ? " fav" : ""}">${prob == null ? "–" : pct(prob)}</div>`;
  return `<section class="card mh">
    <div class="mh-row">
      ${side(g.away, p == null ? null : 1 - p, "away")}
      <div class="mh-mid"><span class="mh-clock">${esc(clock)}</span><span class="mono muted">${esc(timeET(g.tipoff_utc))}</span></div>
      ${side(g.home, p, "home")}
    </div>
    <div class="mh-foot"><span>${p == null ? esc(missingText(prices?.missing) || "No market for this game") : `Market-implied win probability · ${esc(venue)}${asOf ? " at the replay time" : left > 0 ? " now" : " at tip-off"}`}</span>
      ${delta != null ? `<span class="chip ${delta >= 0 ? "good" : "bad"}">${esc(teamName(g.home))} ${delta >= 0 ? "+" : "−"}${Math.abs(delta * 100).toFixed(1)} pts · 6h</span>` : ""}</div>
  </section>`;
}

function socialCell(s) {
  if (!s || s.missing === "not_collected") return `<span class="muted small">not collected</span>`;
  if (s.missing) return `<span class="muted small">–</span>`;
  if (!s.first_observable_utc) return `<span class="muted small">none seen</span>`;
  const lead = s.lead_minutes;
  const what = lead >= 10 ? `<b class="chip social">first by ${esc(mins(lead))}</b>` : lead >= 0 ? `<span class="chip social">within ${esc(mins(lead))}</span>` : `<span class="muted small">${esc(mins(-lead))} after</span>`;
  return `${what} <a class="small" href="${esc(s.first_url)}" target="_blank" rel="noopener">${esc(s.first_platform)}</a>`;
}

export async function game({ parts, state }) {
  const id = parts[1];
  const [d, prices] = await Promise.all([load(`games/${id}.json`), load(`games/${id}/prices.json`)]);
  if (!d) return { html: `<div class="empty">Unknown game ${esc(id)}.</div>` };
  const g = d.game, asOf = state.asOf;
  const ledger = (d.ledger || []).filter((r) => known(r.knowable_utc, asOf));
  const changes = ledger.filter((r) => !r.initial_listing);
  const feed = (d.feed || []).filter((c) => known(c.knowable_utc, asOf));
  const hiddenN = (d.ledger || []).length - ledger.length + (d.feed || []).length - feed.length;
  const markers = [
    ...changes.map((r) => ({ t: r.knowable_utc, kind: "official", label: `${r.player}: ${r.before} → ${r.after} (official, ${timeET(r.knowable_utc)})` })),
    ...feed.filter((c) => statusAt(c, asOf) !== "already_official").map((c) => ({ t: c.first_observable_utc, kind: "social", label: `${c.player || "?"}: ${c.claim} (first seen ${c.first_platform}, ${timeET(c.first_observable_utc)})` })),
  ];
  const chart = prices?.series ? priceChart({ series: prices.series, markers, tip: g.tipoff_utc, asOf, homeLabel: teamName(g.home) }) : null;
  const chartHTML = chart ? chart.html : `<div class="empty">${esc(missingText(prices?.missing) || "No market for this game")}${prices?.missing?.code === "locked_until_freeze" ? ". Confirmatory-season prices stay hidden until the pre-registered test has been run once." : ""}</div>`;

  const rows = changes.map((r) => `
    <tr class="row-link" onclick="location.hash='${link(`/event/${r.event_id}`).slice(1)}'">
      <td>${timeTag(r.knowable_utc, timeET)}<div class="muted small">${r.minutes_before_tip != null ? esc(mins(r.minutes_before_tip)) + " before tip" : ""}</div></td>
      <td><a href="${link(`/event/${r.event_id}`)}">${esc(r.player)}</a><div class="muted small">${esc(teamName(r.team))}</div></td>
      <td>${statusArrow(r.before, r.after)}<div class="muted small">${esc(categoryLabel(r.category))}</div></td>
      <td>${socialCell(r.social)}</td>
      ${reactionCells(r.reaction, asOf)}
    </tr>`).join("");
  const listings = ledger.filter((r) => r.initial_listing);
  const clusters = feed.map((c) => `
    <li class="social">
      <div class="when">${timeTag(c.first_observable_utc, timeET)} · ${esc(c.platforms.join(", "))}</div>
      <div><b>${esc(c.player || "Unmatched player")}</b>: ${esc(c.claim)} ${clusterChip(c, asOf)}
        <span class="muted small">${nfmt(c.n_posts)} post${c.n_posts === 1 ? "" : "s"}${c.n_repeats ? `, ${nfmt(c.n_repeats)} near-verbatim repeat${c.n_repeats === 1 ? "" : "s"}` : ""}</span></div>
      ${c.excerpt ? `<blockquote class="excerpt">${esc(c.excerpt)} <a href="${esc(c.first_url)}" target="_blank" rel="noopener">source</a></blockquote>` : ""}
    </li>`).join("");

  return {
    html: `
    <p class="small"><a href="${link("/games", { date: g.date })}">← ${esc(dayET(g.tipoff_utc))}</a></p>
    <h1>${esc(teamFull(g.away))} at ${esc(teamFull(g.home))}</h1>
    <p class="lede">Market movement and the information behind it. Tip-off ${esc(fullET(g.tipoff_utc))}. ${asOf ? `<b>Replay at ${esc(fullET(asOf.toISOString()))}:</b> ${hiddenN} later item${hiddenN === 1 ? " is" : "s are"} hidden.` : ""}</p>
    ${matchupHeader(g, prices, asOf)}
    <div class="grid two">
      <section class="card"><h3>Market-implied probability</h3>${chartHTML}</section>
      <section class="card"><h3>At a glance</h3>
        <div class="grid kpis">
          <div class="kpi"><b>${changes.length}</b><span>official status changes</span></div>
          <div class="kpi"><b>${changes.filter((r) => r.social?.social_first).length}</b><span>first seen on monitored social ≥ 10 min before the report</span></div>
          <div class="kpi"><b>${feed.filter((c) => ["unconfirmed", "pending"].includes(statusAt(c, asOf))).length}</b><span>${asOf ? "social reports not yet official" : "social reports never confirmed"}</span></div>
        </div>
        ${d.social_coverage ? `<p class="small muted">Social coverage: ${Object.entries(d.social_coverage).map(([p, s]) => `${esc(p)} ${esc(s)}`).join(", ")}. "First seen" means on these platforms only, not first on the internet.</p>` : `<p class="note">Social platforms were not collected for this game, so "first seen" cannot be computed.</p>`}
        ${d.officials?.names ? `<p class="small">Officials: ${esc(d.officials.names.join(", "))} <span class="muted">(posted 9 a.m. ET by league practice)</span></p>` : ""}
      </section>
    </div>
    <section class="section"><header><h2>Information Event Ledger</h2><span class="muted small">official status changes · click a row for sources and the market reaction</span></header>
      ${changes.length ? `<div class="scroll"><table><thead><tr><th>Report</th><th>Player</th><th>Change</th><th>Monitored social</th><th>Before report</th><th>After (30 min)</th></tr></thead><tbody>${rows}</tbody></table></div>`
        : `<div class="empty">No status changes ${asOf ? "known at this time" : "for this game"}.</div>`}
      ${listings.length ? `<p class="small muted">${listings.length} initial listing${listings.length === 1 ? "" : "s"} (a team's first report for the game) are not changes and are not shown above.</p>` : ""}
      <p class="small muted">Moves are in probability points for the player's team, signed so + means the direction the news implies. Windows: from the later of the previous report and 2 h before, to 5 min before the report; then 30 min after (pre-registered definitions).</p>
    </section>
    <section class="section"><header><h2>Reports on monitored social platforms</h2><span class="muted small">grouped: repeats of one news item count once</span></header>
      ${feed.length ? `<ul class="timeline">${clusters}</ul>` : `<div class="empty">${d.social_coverage ? "No player-status reports found on monitored platforms" : "Social platforms not collected for this game"}${asOf ? " before the replay time" : ""}.</div>`}
    </section>`,
    attach: chart ? chart.attach : undefined,
  };
}

export async function event({ parts, state }) {
  const id = parts[1];
  const d = await load(`events/${id}.json`);
  if (!d) return { html: `<div class="empty">Unknown event ${esc(id)}.</div>` };
  const r = d.event, asOf = state.asOf;
  if (!known(r.knowable_utc, asOf)) {
    return { html: `<div class="empty">This report was not public yet at ${esc(fullET(asOf.toISOString()))}. <a href="${link(`/game/${r.game_id}`)}">Back to the game</a></div>` };
  }
  const rx = d.reaction || {};
  const rxOpen = rx.knowable_utc && !known(rx.knowable_utc, asOf);
  const prov = (d.provenance || []).map((p) => `<li><div class="when">${timeTag(p.report_stamp_utc)}${p.published_utc ? ` · uploaded ${timeTag(p.published_utc, timeET)}` : ""}</div>
    <a href="${esc(p.url)}" target="_blank" rel="noopener">Official NBA injury report (PDF)</a> <span class="muted small">parser v${esc(p.parser_version)}</span></li>`).join("");
  const cl = (d.clusters || []).filter((c) => known(c.knowable_utc, asOf)).map((c) => `
    <li class="social"><div class="when">${timeTag(c.first_observable_utc)}</div>
      ${esc(c.claim)} ${clusterChip(c, asOf)} <span class="muted small">${nfmt(c.n_posts)} posts on ${esc(c.platforms.join(", "))}</span>
      ${c.excerpt ? `<blockquote class="excerpt">${esc(c.excerpt)}</blockquote>` : ""}
      <div class="small">${(c.posts || []).filter((p) => known(p.observable_utc, asOf)).slice(0, 8).map((p) => `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.platform)} ${esc(timeET(p.observable_utc))}</a>${p.repeat_of ? " (repeat)" : ""}`).join(" · ")}</div>
    </li>`).join("");
  const flow = rx.flow_before_report_usd ? Object.entries(rx.flow_before_report_usd).map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num">${v == null ? "–" : (v >= 0 ? "+" : "−") + "$" + nfmt(Math.round(Math.abs(v)))}</td></tr>`).join("") : "";
  return {
    html: `
    <p class="small"><a href="${link(`/game/${r.game_id}`)}">← Game</a></p>
    <h1>${esc(r.player)} · ${statusArrow(r.before, r.after)}</h1>
    <p class="lede">${esc(teamFull(r.team))} · ${esc(categoryLabel(r.category))}${r.reason ? ` · “${esc(r.reason)}”` : ""} · ${r.minutes_before_tip != null ? esc(mins(r.minutes_before_tip)) + " before tip-off" : ""}</p>
    <div class="grid two">
      <section class="card"><h3>Timeline and sources</h3><ul class="timeline">${cl}${prov}</ul>
        ${!(d.clusters || []).length ? `<p class="small muted">${r.social?.missing === "not_collected" ? "Social platforms not collected for this game." : "No matching report on monitored social platforms."}</p>` : ""}</section>
      <section class="card"><h3>Market reaction (Polymarket)</h3>
        ${rx.missing ? `<p>${missingChip(rx.missing)} ${esc(missingText(rx.missing))}</p>` : rxOpen ? `<p><span class="chip locked">window still open at the replay time</span></p>` : `
        <table><tbody>
          <tr><td>P(team) at window start</td><td class="num">${pct(rx.p_team?.start, 1)}</td></tr>
          <tr><td>P(team) 5 min before report</td><td class="num">${pct(rx.p_team?.report, 1)}</td></tr>
          <tr><td>P(team) 30 min after</td><td class="num">${pct(rx.p_team?.end, 1)}</td></tr>
          <tr><td><b>Move before the report</b></td><td class="num"><b>${pts(rx.pre?.value)}</b></td></tr>
          <tr><td><b>Move after the report</b></td><td class="num"><b>${pts(rx.post?.value)}</b></td></tr>
          <tr><td title="|pre| / (|pre| + |post|): absolute movement, either direction. Not the signed H3b share (spec §5).">Share of absolute price movement before the report</td><td class="num">${rx.share_before_report == null ? "–" : pct(rx.share_before_report)}</td></tr>
          <tr><td>Minutes with trades (pre / post)</td><td class="num">${nfmt(rx.quality?.minutes_with_trades_pre)} / ${nfmt(rx.quality?.minutes_with_trades_post)}${rx.quality?.stale ? ' <span class="chip warn">stale</span>' : ""}</td></tr>
        </tbody></table>
        ${flow ? `<h3 style="margin-top:1rem">Net taker buying of this team, 2 h before the report</h3><table><tbody>${flow}</tbody></table><p class="small muted">Aggregated by trade size; wallet addresses are never shown.</p>` : ""}
        ${rx.lp_loss_usd?.value != null ? `<p class="note">Exploratory: liquidity providers' mark-to-market loss on pre-report trades ≈ $${nfmt(Math.round(rx.lp_loss_usd.value))}. Not a pre-registered test.</p>` : ""}`}
      </section>
    </div>`,
  };
}
