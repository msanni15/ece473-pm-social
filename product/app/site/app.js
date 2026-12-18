/* Courtside static app: reads data/*.json produced by product/app/export.py. No tracking, no external calls. */
const S = { games: [], events: [], posts: [], meta: {}, evidence: null, asOf: null, cache: {} };
const $ = (sel) => document.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const ET = new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
const fmtT = (iso) => (iso ? ET.format(new Date(iso)) + " ET" : "–");
const pct = (p) => (p == null ? "–" : Math.round(p * 100) + "%");
const pp = (x) => (x == null ? "–" : (x >= 0 ? "+" : "") + (x * 100).toFixed(1) + " pts");
const TEAM = { atl: "Hawks", bos: "Celtics", bkn: "Nets", cha: "Hornets", chi: "Bulls", cle: "Cavaliers", dal: "Mavericks",
  den: "Nuggets", det: "Pistons", gsw: "Warriors", hou: "Rockets", ind: "Pacers", lac: "Clippers", lal: "Lakers",
  mem: "Grizzlies", mia: "Heat", mil: "Bucks", min: "Timberwolves", nop: "Pelicans", nyk: "Knicks", okc: "Thunder",
  orl: "Magic", phi: "76ers", phx: "Suns", por: "Trail Blazers", sac: "Kings", sas: "Spurs", tor: "Raptors",
  uta: "Jazz", was: "Wizards" };
const T = (k) => TEAM[k] || (k || "").toUpperCase();
const RANK = { out: 0, doubtful: 1, questionable: 2, probable: 3, available: 4, not_listed: 4 };
const label = (s) => (s === "not_listed" ? "off report" : s);

async function getJSON(path) {
  if (S.cache[path]) return S.cache[path];
  const r = await fetch(path);
  if (!r.ok) throw new Error(path + " " + r.status);
  return (S.cache[path] = await r.json());
}

const known = (t) => !S.asOf || (t && new Date(t) <= S.asOf);   // replay filter: knowable at the chosen time
// a price move is knowable only once its whole window has passed (post uses prices up to report + 30 min)
const moveKnown = (e) => !S.asOf || new Date(e.t_off).getTime() + 30 * 60e3 <= S.asOf.getTime();
const shown = (e, v) => (e.locked ? "–" : !moveKnown(e) ? '<span class="muted" title="not yet knowable at the replay time">…</span>' : pp(v));

function statusChip(e) {
  const d = RANK[e.after] - RANK[e.before];
  const cls = d < 0 ? "down" : d > 0 ? "up" : "";
  return `<span class="chip ${cls}">${esc(label(e.before))} → ${esc(label(e.after))}</span>`;
}
function socialChip(e) {
  if (e.lead_min == null) return "";
  if (!known(e.t_soc)) return "";
  return e.lead_min >= 10
    ? `<span class="chip soc">social first by ${Math.round(e.lead_min)} min (${esc(e.soc_platform)})</span>`
    : `<span class="chip soc">social within ${Math.round(Math.abs(e.lead_min))} min</span>`;
}
const lockChip = (e) => (e.locked ? `<span class="chip lock" title="Confirmatory season: outcomes hidden until the pre-registration is frozen">outcome hidden (pre-registered test)</span>` : "");

// ---------------------------------------------------------------- views
function viewTonight() {
  const now = S.asOf || new Date();
  const upcoming = S.games.filter((g) => new Date(g.tipoff) > now).sort((a, b) => a.tipoff.localeCompare(b.tipoff));
  const day = upcoming.length ? upcoming[0].date : null;
  const list = day ? upcoming.filter((g) => g.date === day) : S.games.slice(-8);
  const cards = list.map((g) => {
    const ev = S.events.filter((e) => e.game_id === g.game_id && known(e.t_off));
    const changes = ev.filter((e) => !e.initial);
    const unconfirmed = S.posts.filter((p) => p.game_id === g.game_id && known(p.t) && p.claim !== "none" && !p.duplicate
      && !ev.some((e) => e.player_id === p.player_id && new Date(e.t_off) >= new Date(p.t) - 0));
    const p = g.p_home_last;
    return `<a class="card link" href="#/game/${g.game_id}">
      <div class="match"><span>${T(g.away)} @ ${T(g.home)}</span><span class="muted">${fmtT(g.tipoff)}</span></div>
      <div class="bar" title="Polymarket: P(${T(g.home)} win)"><i style="width:${p == null ? 0 : p * 100}%"></i></div>
      <div class="muted prob">${T(g.home)} ${pct(p)} · ${T(g.away)} ${p == null ? "–" : pct(1 - p)} <small>(last trade)</small></div>
      <div class="chips">
        <span class="chip">${changes.length} status change${changes.length === 1 ? "" : "s"}</span>
        ${unconfirmed.length ? `<span class="chip soc">⚑ ${unconfirmed.length} social claim${unconfirmed.length === 1 ? "" : "s"} not yet official</span>` : ""}
      </div></a>`;
  }).join("");
  return `<h1>${day ? "Games on " + esc(day) : "Recent games"}</h1>
    <p class="lede">Each card shows the market's win probability, how many official status changes there have been, and social claims the official report has not confirmed yet: the window in which stale quotes get picked off.</p>
    <div class="grid">${cards || '<p class="muted">No games in the data yet.</p>'}</div>`;
}

function ledgerRows(events) {
  return events.map((e) => `<tr onclick="location.hash='#/event/${e.event_id}'">
      <td>${fmtT(e.t_off)}</td>
      <td><a href="#/player/${esc(e.player_id || "")}" onclick="event.stopPropagation()">${esc(e.player)}</a> <span class="muted">${T(e.team)}</span></td>
      <td>${statusChip(e)}</td>
      <td>${socialChip(e)}${lockChip(e)}</td>
      <td class="num">${shown(e, e.pre)}</td>
      <td class="num">${shown(e, e.post)}</td></tr>`).join("");
}

function viewLedger(q = "") {
  let ev = S.events.filter((e) => !e.initial && known(e.t_off));
  const ql = q.toLowerCase();
  if (ql) ev = ev.filter((e) => (e.player || "").toLowerCase().includes(ql) || T(e.team).toLowerCase().includes(ql) || e.game_id.includes(ql));
  ev = ev.sort((a, b) => b.t_off.localeCompare(a.t_off)).slice(0, 400);
  return `<h1>Event ledger</h1>
    <p class="lede">One row per official status change. <b>Before report</b> is the move in the player's team's win probability over the 2 hours before the report (or since the previous report, if later); <b>after report</b> is the 30 minutes after it. Both are signed so that positive means the price moved the way the news implies.</p>
    <div class="filters"><input id="q" placeholder="Filter by player, team or game" value="${esc(q)}"><span class="muted">${ev.length} shown</span></div>
    <table><thead><tr><th>Official report</th><th>Player</th><th>Change</th><th>Social</th><th class="num">Before report</th><th class="num">After report</th></tr></thead>
    <tbody>${ledgerRows(ev) || '<tr><td colspan="6" class="muted">No events yet.</td></tr>'}</tbody></table>`;
}

function timelineSVG(series, marks, lo, hi) {
  const W = 760, H = 220, P = 34;
  const pts = series.filter(([t]) => { const d = new Date(t); return d >= lo && d <= hi; });
  if (pts.length < 2) return '<p class="muted">Not enough trades in this window to draw prices.</p>';
  const x = (t) => P + ((new Date(t) - lo) / (hi - lo)) * (W - 2 * P);
  const ys = pts.map((p) => p[1]); const mn = Math.max(0, Math.min(...ys) - 0.03), mx = Math.min(1, Math.max(...ys) + 0.03);
  const y = (v) => H - P - ((v - mn) / (mx - mn || 1)) * (H - 2 * P);
  const path = pts.map((p, i) => (i ? "L" : "M") + x(p[0]).toFixed(1) + " " + y(p[1]).toFixed(1)).join(" ");
  const m = marks.filter((k) => k.t).map((k) => `<line x1="${x(k.t)}" x2="${x(k.t)}" y1="${P - 8}" y2="${H - P}" stroke="${k.c}" stroke-dasharray="4 3"/>
      <text x="${x(k.t) + 4}" y="${P - 10}" font-size="11" fill="${k.c}">${esc(k.l)}</text>`).join("");
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Win probability around the event">
    <text x="${P}" y="${H - 8}" font-size="11" fill="currentColor" opacity=".6">${fmtT(lo.toISOString())}</text>
    <text x="${W - P}" y="${H - 8}" font-size="11" text-anchor="end" fill="currentColor" opacity=".6">${fmtT(hi.toISOString())}</text>
    <text x="4" y="${y(mx) + 4}" font-size="11" fill="currentColor" opacity=".6">${pct(mx)}</text>
    <text x="4" y="${y(mn) + 4}" font-size="11" fill="currentColor" opacity=".6">${pct(mn)}</text>
    <path d="${path}" fill="none" stroke="currentColor" stroke-width="1.8"/>${m}</svg>`;
}

async function viewEvent(id) {
  const e = S.events.find((x) => x.event_id === id);
  if (!e) return "<p>Event not found.</p>";
  const g = S.games.find((x) => x.game_id === e.game_id) || {};
  let chart = '<p class="muted">No Polymarket prices for this game.</p>';
  if (e.locked) chart = `<div class="note">This event is in a confirmatory season (${esc(e.season)}). Its price path is hidden until the pre-registered test is frozen and run once, so the app cannot be used to look at the test early.</div>`;
  else {
    try {
      const ser = await getJSON(`data/games/${e.game_id}.json`);
      const flip = ser.home !== e.team;
      const series = ser.series.map(([t, v]) => [t, flip ? 1 - v : v]);
      const toff = new Date(e.t_off);
      chart = timelineSVG(series, [{ t: e.t_off, c: "var(--accent)", l: "official report" }, { t: e.t_soc, c: "var(--soc)", l: "first social" }],
        new Date(toff - 6 * 3600e3), new Date(Math.min(toff.getTime() + 2 * 3600e3, new Date(g.tipoff || toff).getTime(),
          S.asOf ? S.asOf.getTime() : Infinity)));
    } catch { /* no series */ }
  }
  const flow = e.flow_before_report && Object.keys(e.flow_before_report).length
    ? `<table><thead><tr><th>Trade size</th><th class="num">Net $ on ${T(e.team)}</th></tr></thead><tbody>${Object.entries(e.flow_before_report)
        .map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num">${v >= 0 ? "+" : ""}${Math.round(v).toLocaleString()}</td></tr>`).join("")}</tbody></table>
       <p class="muted">Net taker dollars betting on ${T(e.team)} between the previous report and this one. Negative before a downgrade is what informed selling would look like (Glosten–Milgrom, course ch. 5). Aggregated by size; no wallet addresses are shown.</p>`
    : '<p class="muted">No wallet-flow summary for this event.</p>';
  return `<p><a href="#/ledger">← Ledger</a></p>
    <h1>${esc(e.player)} <span class="muted">${T(e.team)}</span></h1>
    <div class="chips">${statusChip(e)}${socialChip(e)}${lockChip(e)}<span class="chip">${esc(e.reason || "no reason given")}</span></div>
    <div class="kpis">
      <div class="kpi"><b>${fmtT(e.t_off)}</b><span><a href="${esc(e.source_url)}" target="_blank" rel="noopener">official report</a></span></div>
      <div class="kpi"><b>${e.t_soc ? fmtT(e.t_soc) : "–"}</b><span>${e.soc_url ? `<a href="${esc(e.soc_url)}" target="_blank" rel="noopener">first matching post</a>` : "no matching post found"}</span></div>
      <div class="kpi"><b>${e.locked ? "hidden" : shown(e, e.pre)}</b><span>move in 2 h before report</span></div>
      <div class="kpi"><b>${e.locked ? "hidden" : shown(e, e.post)}</b><span>move in 30 min after</span></div>
    </div>
    <h2>${T(e.team)} win probability around the report</h2><div class="timeline card">${chart}</div>
    <div class="two"><div><h2>Order flow before the report</h2>${e.locked ? '<p class="muted">Hidden until the test is frozen.</p>' : flow}</div>
    <div><h2>Game</h2><div class="card"><b>${T(g.away)} @ ${T(g.home)}</b><br><span class="muted">tip-off ${fmtT(g.tipoff)}</span><br><a href="#/game/${esc(e.game_id)}">all events in this game →</a></div></div></div>`;
}

function viewGame(id) {
  const g = S.games.find((x) => x.game_id === id);
  if (!g) return "<p>Game not found.</p>";
  const ev = S.events.filter((e) => e.game_id === id && known(e.t_off)).sort((a, b) => a.t_off.localeCompare(b.t_off));
  const posts = S.posts.filter((p) => p.game_id === id && known(p.t) && !p.duplicate).sort((a, b) => b.t.localeCompare(a.t)).slice(0, 40);
  return `<p><a href="#/">← Tonight</a></p><h1>${T(g.away)} @ ${T(g.home)}</h1><p class="lede">Tip-off ${fmtT(g.tipoff)} · ${esc(g.phase)}</p>
    <div class="two"><div><h2>Official status (changes and first listings)</h2>
    <table><thead><tr><th>Report</th><th>Player</th><th>Status</th><th>Social</th><th class="num">Before</th><th class="num">After</th></tr></thead>
    <tbody>${ledgerRows(ev) || '<tr><td colspan="6" class="muted">No reports yet.</td></tr>'}</tbody></table></div>
    <div><h2>Recent relevant posts</h2><div class="card">${posts.map((p) => `<div class="post"><div class="when">${fmtT(p.t)} · ${esc(p.platform)} · claim: ${esc(p.claim)}</div>
      <div>${esc(p.excerpt)}</div><a class="muted" href="${esc(p.url)}" target="_blank" rel="noopener">open post</a></div>`).join("") || '<p class="muted">No relevant posts collected for this game.</p>'}</div></div></div>`;
}

function median(a) { const s = [...a].sort((x, y) => x - y); return s.length ? (s.length % 2 ? s[(s.length - 1) / 2] : (s[s.length / 2 - 1] + s[s.length / 2]) / 2) : null; }

function viewPlayer(id) {
  const ev = S.events.filter((e) => e.player_id === id && !e.initial && known(e.t_off)).sort((a, b) => b.t_off.localeCompare(a.t_off));
  if (!ev.length) return "<p>No status changes for this player.</p>";
  const withSoc = ev.filter((e) => e.lead_min != null);
  const first = withSoc.filter((e) => e.lead_min >= 10);
  const open = ev.filter((e) => !e.locked && e.post != null);
  const small = (n) => (n < 10 ? ' <span class="chip lock">too few events to generalise</span>' : "");
  return `<p><a href="#/ledger">← Ledger</a></p><h1>${esc(ev[0].player)} <span class="muted">${T(ev[0].team)}</span></h1>
    <p class="lede">Every official status change for this player, and what happened around it. These are descriptive history, not a forecast.</p>
    <div class="kpis">
      <div class="kpi"><b>${ev.length}</b><span>status changes</span></div>
      <div class="kpi"><b>${first.length} / ${ev.length}</b><span>reported on social media ≥10 min before the official report${small(ev.length)}</span></div>
      <div class="kpi"><b>${first.length ? Math.round(median(first.map((e) => e.lead_min))) + " min" : "–"}</b><span>median social lead</span></div>
      <div class="kpi"><b>${open.length ? pp(median(open.map((e) => e.post))) : "–"}</b><span>median move after report (n=${open.length})${small(open.length)}</span></div>
    </div>
    <table><thead><tr><th>Official report</th><th>Player</th><th>Change</th><th>Social</th><th class="num">Before</th><th class="num">After</th></tr></thead><tbody>${ledgerRows(ev)}</tbody></table>`;
}

function baseRatesTable() {
  if (!S.base) return "";
  const ci = (t) => (t && t[0] != null ? `${Math.round(t[0] * 100)}% <span class="muted">(${Math.round(t[1] * 100)}–${Math.round(t[2] * 100)})</span>` : "–");
  const rows = Object.entries(S.base.by_season).sort().map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num">${v.games.toLocaleString()}</td>
    <td class="num">${ci(v.questionable_to_out)}</td><td class="num">${ci(v.questionable_to_playing_status)}</td><td class="num">${ci(v.share_with_a_change)}</td>
    <td class="num">${ci(v.reversal_rate_among_changed)}</td><td class="num">${v.median_min_before_tip_of_last_change == null ? "–" : Math.round(v.median_min_before_tip_of_last_change) + " min"}</td>
    <td class="num">${ci(v.share_last_change_within_90min)}</td></tr>`).join("");
  return `<h2>Official injury reports: base rates by season</h2>
    <p class="lede">From the NBA's own reports (no prices involved). How often a Questionable player ends up out, and how late the final change comes: the window in which market makers carry stale quotes.</p>
    <table><thead><tr><th>Season</th><th class="num">Games</th><th class="num">Questionable → Out</th><th class="num">Questionable → plays*</th><th class="num">Listings that change</th><th class="num">Reversals (of changed)</th><th class="num">Last change before tip (median)</th><th class="num">Last change ≤90 min before tip</th></tr></thead><tbody>${rows}</tbody></table>
    <p class="muted">*Available, probable or dropped from the report. 95% Wilson intervals in brackets; they treat listings as independent and so understate uncertainty. ${esc(S.base.note || "")}</p>`;
}

function viewEvidence() {
  const ev = S.evidence;
  const head = `<h1>Evidence</h1><p class="lede">What the data can and cannot support. Every estimate is shown with its sample size, effective sample size (after correlation between events on the same date), 95% interval and the smallest effect it could have detected.</p>`;
  const lock = !S.meta.frozen ? `<div class="note"><b>Pre-registered test not run yet.</b> Confirmatory seasons (${(S.meta.confirmatory_seasons || []).join(", ")}) stay hidden until the analysis plan is frozen; it is then run once. Development-season (2024-25) numbers below are exploratory.</div>` : "";
  if (!ev) return head + lock + '<p class="muted">No price-based evidence yet (run product/stats/run_analysis.py).</p>' + baseRatesTable();
  const rows = ev.rows.map((r) => `<tr><td>${esc(r.name)}</td><td>${esc(r.tier)}</td><td class="num">${pp(r.estimate)}</td><td class="num">${pp(r.lo)} to ${pp(r.hi)}</td>
    <td class="num">${r.n} / ${r.n_eff == null ? "–" : Math.round(r.n_eff)}</td><td class="num">${pp(r.mde)}</td><td>${esc(r.verdict)}</td></tr>`).join("");
  return head + lock + `<table><thead><tr><th>Quantity</th><th>Tier</th><th class="num">Estimate</th><th class="num">95% CI</th><th class="num">n / n_eff</th><th class="num">MDE</th><th>Reading</th></tr></thead><tbody>${rows}</tbody></table>
    <p class="muted">${esc(ev.note || "")}</p>` + baseRatesTable();
}

function viewSources() {
  const posts = S.posts.filter((p) => known(p.t));
  const by = {};
  for (const e of S.events) if (e.lead_min != null && !e.initial) (by[e.soc_platform] ||= []).push(e.lead_min);
  const rows = Object.entries(by).map(([k, v]) => `<tr><td>${esc(k)}</td><td class="num">${v.length}</td><td class="num">${v.filter((x) => x >= 10).length}</td><td class="num">${Math.round(median(v))} min</td></tr>`).join("");
  return `<h1>Sources</h1><p class="lede">Which platforms report availability news first, and how often. Descriptive only; source skill is never estimated on the seasons used to test it.</p>
    <table><thead><tr><th>Platform</th><th class="num">Events matched</th><th class="num">≥10 min before official</th><th class="num">Median lead</th></tr></thead>
    <tbody>${rows || '<tr><td colspan="4" class="muted">No social data joined yet.</td></tr>'}</tbody></table>
    <p class="muted">${posts.length.toLocaleString()} relevant posts collected.</p>`;
}

function viewLearned() {
  const rows = [
    ["In-game Bluesky post counts did not improve price forecasts on the frozen 202-game holdout.", "Counts are too slow and too aggregate for minute-level prices.", "Pre-game, event-level timing: one row per player status change."],
    ["The rv5 volatility result (−0.43%) did not replicate on 1,972 historical games (+0.03%, 95% CI −0.02 to +0.09).", "Single results need replication and multiplicity control.", "One frozen pre-registration, three hypotheses, Holm correction, run once."],
    ["Missing Bluesky windows had been at risk of being read as zero posts.", "Missing is not zero.", "Every query window is logged as ok, truncated or failed."],
    ["Repeated posts inflated activity counts.", "Novelty matters more than volume.", "Near-duplicate and same-news clustering on every post."],
    ["Nulls were reported without saying what effect could have been detected.", "A null needs its power.", "n, n_eff, MDE and equivalence bounds on every evidence card."],
    ["Feedback: baselines were not tied to market behaviour.", "Measure what a market maker loses.", "Price moves and taker flow around the official report (adverse selection, course ch. 5–7)."],
  ];
  return `<h1>What we learned</h1><p class="lede">Courtside continues our earlier research on Bluesky posts and Polymarket NBA prices. Each feature here answers a specific lesson from it.</p>
    <table><thead><tr><th>Earlier finding</th><th>Lesson</th><th>What Courtside does</th></tr></thead><tbody>${rows.map((r) => `<tr><td>${esc(r[0])}</td><td>${esc(r[1])}</td><td>${esc(r[2])}</td></tr>`).join("")}</tbody></table>`;
}

// ---------------------------------------------------------------- router
async function route() {
  const h = location.hash.replace(/^#/, "") || "/";
  const [, page, arg] = h.split("/");
  document.querySelectorAll("#nav a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#/" + (page || "")));
  let html;
  if (!page) html = viewTonight();
  else if (page === "ledger") html = viewLedger(decodeURIComponent(arg || ""));
  else if (page === "event") html = await viewEvent(arg);
  else if (page === "game") html = viewGame(arg);
  else if (page === "player") html = viewPlayer(decodeURIComponent(arg || ""));
  else if (page === "evidence") html = viewEvidence();
  else if (page === "sources") html = viewSources();
  else if (page === "learned") html = viewLearned();
  else html = "<p>Not found.</p>";
  $("#view").innerHTML = html;
  const q = $("#q");
  if (q) { q.focus(); q.setSelectionRange(q.value.length, q.value.length);
    q.oninput = () => { history.replaceState(null, "", "#/ledger/" + encodeURIComponent(q.value)); route(); }; }
}

async function init() {
  try {
    [S.meta, S.games, S.events, S.posts] = await Promise.all(["meta", "games", "events", "posts"].map((n) => getJSON(`data/${n}.json`)));
    try { S.evidence = await getJSON("data/evidence.json"); } catch { S.evidence = null; }
    try { S.base = await getJSON("data/base_rates.json"); } catch { S.base = null; }
  } catch (err) {
    $("#view").innerHTML = `<p>Could not load data (${esc(err.message)}). Run <code>python product/app/export.py</code> first.</p>`;
    return;
  }
  $("#meta").textContent = `Data built ${fmtT(S.meta.generated_utc)} · ${S.meta.counts.games} games · ${S.meta.counts.changes} status changes · ${S.meta.counts.posts} posts${S.meta.frozen ? "" : " · confirmatory outcomes hidden until the test is frozen"}`;
  $("#asof").onchange = (ev) => { S.asOf = ev.target.value ? new Date(ev.target.value) : null; route(); };
  $("#now").onclick = () => { S.asOf = null; $("#asof").value = ""; route(); };
  window.addEventListener("hashchange", route);
  route();
}
init();
