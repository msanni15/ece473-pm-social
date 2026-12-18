// Game Center: one day's games with tip-off times, market-implied probabilities and the pre-game
// developments knowable at the replay time (or now).
import { load, esc, timeET, dayET, isoDayET, seasonOf, teamName, teamFull, TEAM_NAMES, pct, known,
  clusterChip, statusAt, statusArrow, missingChip, nfmt } from "../util.js";
import { link, setParams } from "../main.js";

/** Last price at or before t from a v1 prices.json series. */
export function priceAt(series, t) {
  if (!series?.points?.length) return null;
  let v = null;
  for (const [u, p] of series.points) { if (Date.parse(u) <= t) v = p; else break; }
  return v;
}

/** Mission and value, first thing on the home page. Numbers come from the single pre-registered run when it exists. */
function hero(ev) {
  const conf = (id) => (ev?.tests || []).find((t) => t.id === id && t.tier === "confirmatory");
  const h1 = conf("H1_post")?.estimate?.value, h3 = conf("H3_post_diff")?.estimate?.value;
  const p = (v) => `${Math.abs(v * 100).toFixed(2)} pts`;
  return `<section class="hero">
    <p class="eyebrow">Pre-game NBA information ledger</p>
    <h1>Know what changed before tip-off, who reported it first, and whether the market had already priced it in.</h1>
    <p class="hero-sub">Injury news reaches prediction markets through scattered sources: the official NBA injury report, reporters on social media,
      and traders acting on both. Courtside puts them on one timeline for every game, so analysts can see exactly when news became public and how prices responded.</p>
    <div class="value-grid">
      <div class="value"><span class="vnum">1</span><h3>See every change</h3><p>Every status change in the official NBA injury report, matched to the Bluesky and Reddit posts about it and to the Polymarket and Kalshi price.</p></div>
      <div class="value"><span class="vnum">2</span><h3>Know who was first</h3><p>When social media had the news before the league did, Courtside shows how much earlier: about half an hour for the median social-first change.</p></div>
      <div class="value"><span class="vnum">3</span><h3>Judge if it is priced</h3><p>${h1 != null && h3 != null
        ? `In our pre-registered test, prices kept moving <b>${p(h1)}</b> in the 30 minutes after the official report, and <b>${p(h3)} less</b> when social media had the news first.`
        : "Our pre-registered test measures how much prices still move after the official report, and whether early social news leaves less to move."}
        <a href="#/lab">See the evidence →</a></p></div>
    </div>
    <p class="hero-how"><b>How to use it:</b> pick a day below, open a game, and read its ledger. Use <b>Pre-game replay</b> in the sidebar to see only what was public at a chosen moment.</p>
  </section>`;
}

export async function center({ params, state }) {
  const ref = state.asOf || new Date();
  const date = params.get("date") || isoDayET(ref);
  const team = params.get("team") || "";
  const season = seasonOf(date);
  const games = (await load(`seasons/${season}/games.json`)) || [];
  const day = games.filter((g) => g.date === date && (!team || g.home === team || g.away === team))
    .sort((a, b) => a.tipoff_utc.localeCompare(b.tipoff_utc));
  const details = await Promise.all(day.map((g) => Promise.all([load(`games/${g.game_id}.json`), load(`games/${g.game_id}/prices.json`)])));
  const shift = (d, n) => { const x = new Date(date + "T12:00:00Z"); x.setUTCDate(x.getUTCDate() + n); return x.toISOString().slice(0, 10); };
  const teamOpts = Object.keys(TEAM_NAMES).sort((a, b) => teamName(a).localeCompare(teamName(b)))
    .map((k) => `<option value="${k}" ${k === team ? "selected" : ""}>${esc(teamFull(k))}</option>`).join("");

  const cards = day.map((g, i) => card(g, details[i][0], details[i][1], state.asOf)).join("");
  const ev = await load("stats/evidence.json");
  const html = `
  ${hero(ev)}
  <h2 class="day-title">${esc(dayET(date + "T17:00:00Z"))}</h2>
  <p class="lede">Every game's win probability and the availability news around it: official NBA injury-report changes,
  and reports first seen on the social platforms we monitor (Bluesky, Reddit). ${state.asOf ? `<b>Replay:</b> showing only what was knowable at ${esc(timeET(state.asOf.toISOString()))}.` : ""}</p>
  <div class="filters" role="group" aria-label="Filters">
    <a class="btn" href="${link("/", { date: shift(date, -1), ...(team ? { team } : {}) })}">← Previous day</a>
    <label for="d">Date</label><input id="d" type="date" value="${date}">
    <a class="btn" href="${link("/", { date: shift(date, 1), ...(team ? { team } : {}) })}">Next day →</a>
    <label for="t">Team</label><select id="t"><option value="">All teams</option>${teamOpts}</select>
  </div>
  ${day.length ? `<div class="grid games">${cards}</div>` : `<div class="empty">No games ${team ? "for this team " : ""}on this date.</div>`}`;
  return {
    html,
    attach(root) {
      root.querySelector("#d").addEventListener("change", (e) => setParams({ date: e.target.value }));
      root.querySelector("#t").addEventListener("change", (e) => setParams({ team: e.target.value }));
    },
  };
}

function card(g, detail, prices, asOf) {
  const tip = Date.parse(g.tipoff_utc);
  const t = Math.min(asOf ? asOf.getTime() : Date.now(), tip);
  let prob = null, venue = null, probNote = "";
  if (prices?.series) {
    prob = priceAt(prices.series.polymarket, t); venue = "Polymarket";
    if (prob == null) { prob = priceAt(prices.series.kalshi, t); venue = "Kalshi"; }
  } else if (prices?.missing) probNote = missingChip(prices.missing);
  else probNote = `<span class="chip warn">No market</span>`;
  const ledger = (detail?.ledger || []).filter((r) => !r.initial_listing && known(r.knowable_utc, asOf));
  const feed = (detail?.feed || []).filter((c) => known(c.knowable_utc, asOf));
  const unconfirmed = feed.filter((c) => ["unconfirmed", "pending"].includes(statusAt(c, asOf)));
  const latest = [...ledger.map((r) => ({ t: r.knowable_utc, h: `${esc(r.player)} ${statusArrow(r.before, r.after)}`, k: "official" })),
    ...feed.map((c) => ({ t: c.first_observable_utc, h: `${esc(c.player || "Player")}: ${esc(c.claim)} ${clusterChip(c, asOf)}`, k: "social" }))]
    .sort((a, b) => b.t.localeCompare(a.t)).slice(0, 3);
  const started = (asOf ? asOf.getTime() : Date.now()) >= tip;
  return `
  <a class="card game" href="${link(`/game/${g.game_id}`)}">
    <div class="matchup"><span class="teams">${esc(teamName(g.away))} @ ${esc(teamName(g.home))}</span>
      <span class="mono">${esc(timeET(g.tipoff_utc))}</span></div>
    ${prob != null ? `<div class="prob"><div class="bar"><span style="width:${(prob * 100).toFixed(1)}%"></span></div>
      <div class="lbl"><span>${esc(teamName(g.home))} ${pct(prob)}</span><span>${esc(venue)}${started ? " · at tip" : ""}</span></div></div>`
      : `<div class="prob">${probNote || `<span class="chip warn">No price yet</span>`}</div>`}
    <div class="flags">
      <span class="chip official">${nfmt(ledger.length)} status change${ledger.length === 1 ? "" : "s"}</span>
      ${detail?.social_coverage ? `<span class="chip social">${nfmt(feed.length)} social report${feed.length === 1 ? "" : "s"}</span>` : `<span class="chip locked" title="Social platforms not collected for this game">social not collected</span>`}
      ${unconfirmed.length ? `<span class="chip warn">⚑ ${unconfirmed.length} not yet official</span>` : ""}
      ${g.phase && g.phase !== "regular" ? `<span class="chip">${esc(g.phase.replace("_", " "))}</span>` : ""}
    </div>
    ${latest.length ? `<ul class="small" style="margin:.6rem 0 0;padding-left:1rem">${latest.map((x) => `<li>${x.h}</li>`).join("")}</ul>` : ""}
  </a>`;
}
