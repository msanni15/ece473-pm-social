// Will he play? How often a first-listed status (Questionable, Doubtful, ...) ends as Out or playing by tip-off.
import { load, esc, nfmt, teamFull, teamName, STATUS_LABEL } from "../util.js";
import { link, setParams } from "../main.js";

const FIRST = ["questionable", "doubtful", "probable", "out"];

/** Wilson 95% interval for k of n. */
function wilson(k, n) {
  if (!n) return [null, null];
  const z = 1.959964, p = k / n, den = 1 + z * z / n, c = (p + z * z / (2 * n)) / den;
  const h = (z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / den;
  return [c - h, c + h];
}
const pc = (v) => (v == null ? "–" : `${Math.round(v * 100)}%`);

/** Stacked bar: played / undecided / out, with the playing share and its interval in words. */
function outcomeBar(c) {
  if (!c?.n) return `<span class="muted">no listings</span>`;
  const play = c.play / c.n, und = c.undecided / c.n, out = c.out / c.n, [lo, hi] = wilson(c.play, c.n);
  return `<div class="wp-bar" role="img" aria-label="${pc(play)} playing, ${pc(out)} out">
      <span class="wp-play" style="width:${play * 100}%"></span><span class="wp-und" style="width:${und * 100}%"></span><span class="wp-out" style="width:${out * 100}%"></span>
    </div>
    <p class="wp-line"><b class="wp-play-t">${pc(play)} played</b> · <b class="wp-out-t">${pc(out)} out</b>${c.undecided ? ` · ${pc(und)} still undecided at tip` : ""}
      <span class="muted small">(${nfmt(c.n)} listings${c.n >= 10 ? `, playing 95% CI ${pc(lo)}–${pc(hi)}` : ", small sample"})</span></p>`;
}

export async function willplay({ params }) {
  const d = await load("stats/will_play.json");
  if (!d) return { html: `<div class="empty">No "Will he play?" data exported yet.</div>` };
  const season = d.seasons.includes(params.get("season")) ? params.get("season") : "all";
  const status = FIRST.includes(params.get("status")) ? params.get("status") : "questionable";
  const team = params.get("team") || "";
  const q = (params.get("q") || "").trim().toLowerCase();
  const league = d.by_season[season] || {};
  const teams = d.by_team[season] || {};
  const opt = (v, cur, label) => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(label)}</option>`;
  const seasonLabel = season === "all" ? "all seasons" : season;

  const leagueCards = FIRST.map((s) => `<div class="card wp-card${s === status ? " on" : ""}">
      <h3>First listed <span class="status-word">${STATUS_LABEL[s]}</span></h3>${outcomeBar(league[s])}</div>`).join("");

  const teamRows = Object.entries(teams).filter(([, f]) => f[status]?.n)
    .sort((a, b) => b[1][status].play / b[1][status].n - a[1][status].play / a[1][status].n)
    .map(([t, f]) => `<tr${t === team ? ' class="hl"' : ""}><td><a href="${link("/willplay", { season, status, team: t })}">${esc(teamFull(t))}</a></td><td>${outcomeBar(f[status])}</td></tr>`).join("");

  let players = d.players.filter((p) => p.by_first[status]);
  if (team) players = players.filter((p) => p.team === team);
  if (q) players = players.filter((p) => p.name.toLowerCase().includes(q));
  players.sort((a, b) => b.by_first[status].n - a.by_first[status].n);
  const shown = players.slice(0, 30);
  const playerRows = shown.map((p) => `<tr><td>${p.player_id ? `<a href="${link("/player/" + p.player_id.replace(":", "-"))}">${esc(p.name)}</a>` : esc(p.name)}
      <div class="muted small">${esc(teamName(p.team))}</div></td><td>${outcomeBar(p.by_first[status])}</td></tr>`).join("");

  return {
    html: `
    <p class="eyebrow">Will he play?</p>
    <h1>When a player is listed ${esc(STATUS_LABEL[status])}, how often does he end up playing?</h1>
    <p class="lede">Counted from every official NBA injury report we collected (${esc(seasonLabel)}). For each player and game we take the
      <b>first</b> status he was listed with, then his status in the <b>last report before tip-off</b>.
      "Played" means listed Available or Probable, or dropped from the report, at tip-off. It is the listed status, not minutes played.</p>
    <form class="filters" id="wpf" onsubmit="return false">
      <label for="wps">Season</label><select id="wps">${d.seasons.map((s) => opt(s, season, s === "all" ? "All seasons" : s)).join("")}</select>
      <label for="wpst">First listed</label><select id="wpst">${FIRST.map((s) => opt(s, status, STATUS_LABEL[s])).join("")}</select>
      <label for="wpt">Team</label><select id="wpt"><option value="">All</option>${Object.keys(teams).sort((a, b) => teamFull(a).localeCompare(teamFull(b))).map((t) => opt(t, team, teamFull(t))).join("")}</select>
      <label for="wpq">Player</label><input id="wpq" placeholder="name" value="${esc(q)}">
    </form>
    <section class="section"><header><h2>League-wide</h2><span class="chip descriptive">Descriptive</span></header>
      <div class="wp-grid">${leagueCards}</div>
      <p class="small muted wp-key"><span class="wp-sw wp-play"></span>played <span class="wp-sw wp-und"></span>still undecided at tip <span class="wp-sw wp-out"></span>out</p>
    </section>
    <section class="section"><header><h2>Players first listed ${esc(STATUS_LABEL[status])}</h2><span class="muted small">${players.length > 30 ? `top 30 of ${nfmt(players.length)} by listings` : `${nfmt(players.length)} players`} · at least 5 listings each</span></header>
      ${playerRows ? `<div class="scroll"><table class="wp-table"><thead><tr><th>Player</th><th>Outcome at tip-off</th></tr></thead><tbody>${playerRows}</tbody></table></div>` : `<div class="empty">No players match.</div>`}
    </section>
    <section class="section"><header><h2>By team</h2><span class="muted small">most likely to play first</span></header>
      <div class="scroll"><table class="wp-table"><thead><tr><th>Team</th><th>Outcome at tip-off</th></tr></thead><tbody>${teamRows}</tbody></table></div>
    </section>
    <p class="small muted">${esc(d.note)} Intervals treat listings as independent, so they are too narrow. This page shows whole seasons and ignores the pre-game replay time.</p>`,
    attach(root) {
      root.querySelector("#wps").onchange = (e) => setParams({ season: e.target.value === "all" ? "" : e.target.value });
      root.querySelector("#wpst").onchange = (e) => setParams({ status: e.target.value === "questionable" ? "" : e.target.value });
      root.querySelector("#wpt").onchange = (e) => setParams({ team: e.target.value });
      root.querySelector("#wpq").onchange = (e) => setParams({ q: e.target.value });
    },
  };
}
