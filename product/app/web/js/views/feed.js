// Cross-platform information feed: official status changes and monitored-social report clusters for one month,
// newest first, filterable by team, player, source, confirmation status and category. Replay hides later items.
import { load, esc, fullET, timeET, teamName, teamFull, TEAM_NAMES, known, statusArrow, categoryLabel, CATEGORY_LABEL,
  clusterChip, CLUSTER_STATUS, statusAt, nfmt, mins } from "../util.js";
import { link, setParams } from "../main.js";

const PAGE = 60;

export async function feed({ params, state }) {
  const idx = (await load("feed/index.json")) || { months: [] };
  const socialMonths = new Set(idx.months);
  // months that have official events (any season with an events index)
  const seasons = ((await load("seasons.json")) || []).map((s) => s.season);
  const evIdx = await Promise.all(seasons.map((s) => load(`seasons/${s}/events/index.json`)));
  const all = new Set(socialMonths);
  evIdx.forEach((x) => x && Object.keys(x.months).forEach((m) => all.add(`${x.season}/${m}`)));
  const months = [...all].sort().reverse();
  let month = params.get("month");
  if (!month || !all.has(month)) {
    const ref = (state.asOf || new Date()).toISOString().slice(0, 7);
    month = months.find((m) => m.endsWith(ref)) || [...socialMonths].sort().pop() || months[0];
  }
  if (!month) return { html: `<div class="empty">No information events exported yet.</div>` };
  const [season, ym] = month.split("/");
  const [clusters, events] = await Promise.all([load(`feed/${season}/${ym}.json`), load(`seasons/${season}/events/${ym}.json`)]);
  const f = { team: params.get("team") || "", source: params.get("source") || "", status: params.get("status") || "",
    cat: params.get("cat") || "", q: (params.get("q") || "").toLowerCase(), page: +(params.get("page") || 0) };

  let items = [
    ...(events || []).filter((r) => !r.initial_listing).map((r) => ({
      t: r.knowable_utc, source: "official", team: r.team, player: r.player || "", cat: r.category, status: "official", r })),
    ...(clusters || []).map((c) => ({ t: c.first_observable_utc, source: c.first_platform, team: c.team, player: c.player || "",
      cat: null, status: statusAt(c, state.asOf), c })),
  ].filter((x) => known(x.t, state.asOf));
  const total = items.length;
  items = items.filter((x) => (!f.team || x.team === f.team) && (!f.source || x.source === f.source)
    && (!f.status || x.status === f.status) && (!f.cat || x.cat === f.cat) && (!f.q || x.player.toLowerCase().includes(f.q)));
  items.sort((a, b) => b.t.localeCompare(a.t));
  const pageItems = items.slice(f.page * PAGE, (f.page + 1) * PAGE);

  const opt = (v, cur, label) => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(label)}</option>`;
  const teamOpts = Object.keys(TEAM_NAMES).sort((a, b) => teamName(a).localeCompare(teamName(b))).map((k) => opt(k, f.team, teamFull(k))).join("");
  const rows = pageItems.map((x) => x.r ? officialItem(x.r) : socialItem(x.c)).join("");
  const nSocial = (clusters || []).length;
  return {
    html: `
    <h1>Information Feed</h1>
    <p class="lede">Official NBA injury-report changes and player-status reports seen on the social platforms we monitor
      (${esc((idx.basis || "Bluesky, Mastodon, Reddit").split(";")[0])}). Repeats of one news item are grouped and counted once. Each social report is
      matched to the official record: <b>confirmed later</b>, <b>repeats official news</b>, <b>contradicted</b> or <b>unconfirmed</b>.</p>
    <div class="filters" role="group" aria-label="Feed filters">
      <label for="m">Month</label><select id="m">${months.map((m) => opt(m, month, m.replace("/", " · ") + (socialMonths.has(m) ? "" : " (official only)"))).join("")}</select>
      <label for="ft">Team</label><select id="ft"><option value="">All</option>${teamOpts}</select>
      <label for="fs">Source</label><select id="fs"><option value="">All</option>${opt("official", f.source, "Official report")}${opt("bluesky", f.source, "Bluesky")}${opt("mastodon", f.source, "Mastodon")}${opt("reddit", f.source, "Reddit")}</select>
      <label for="fst">Status</label><select id="fst"><option value="">All</option>${Object.entries(CLUSTER_STATUS).map(([k, [t]]) => opt(k, f.status, t)).join("")}</select>
      <label for="fc">Category</label><select id="fc"><option value="">All</option>${Object.entries(CATEGORY_LABEL).map(([k, t]) => opt(k, f.cat, t)).join("")}</select>
      <label for="fq">Player</label><input id="fq" type="search" value="${esc(params.get("q") || "")}" placeholder="name">
    </div>
    <p class="small muted">${nfmt(items.length)} of ${nfmt(total)} items this month${state.asOf ? " knowable at the replay time" : ""} · ${socialMonths.has(month) ? `${nfmt(nSocial)} social report clusters` : "social platforms not collected or not imported for this month"}</p>
    ${rows ? `<div class="scroll"><table><thead><tr><th>Time</th><th>Source</th><th>Player</th><th>Information</th><th class="hide-sm">Game</th></tr></thead><tbody>${rows}</tbody></table></div>` : `<div class="empty">Nothing matches these filters.</div>`}
    <div class="pager">${f.page > 0 ? `<button class="btn" data-page="${f.page - 1}">← Newer</button>` : ""}${(f.page + 1) * PAGE < items.length ? `<button class="btn" data-page="${f.page + 1}">Older →</button>` : ""}</div>`,
    attach(root) {
      const on = (sel, key) => root.querySelector(sel).addEventListener("change", (e) => setParams({ [key]: e.target.value, page: null }));
      on("#m", "month"); on("#ft", "team"); on("#fs", "source"); on("#fst", "status"); on("#fc", "cat");
      root.querySelector("#fq").addEventListener("change", (e) => setParams({ q: e.target.value, page: null }));
      root.querySelectorAll("[data-page]").forEach((b) => b.addEventListener("click", () => setParams({ page: b.dataset.page })));
    },
  };
}

function officialItem(r) {
  return `<tr><td class="mono">${esc(fullET(r.knowable_utc))}</td><td><span class="chip official">NBA report</span></td>
    <td><a href="${link(`/event/${r.event_id}`)}">${esc(r.player)}</a><div class="muted small">${esc(teamName(r.team))}</div></td>
    <td>${statusArrow(r.before, r.after)} <span class="muted small">${esc(categoryLabel(r.category))}</span>
      ${r.social?.social_first ? `<div class="small"><span class="chip social">seen on ${esc(r.social.first_platform)} ${esc(mins(r.social.lead_minutes))} earlier</span></div>` : ""}</td>
    <td class="hide-sm"><a href="${link(`/game/${r.game_id}`)}">${esc(r.game_id.split("-").slice(1, 3).map(teamName).join(" @ "))}</a></td></tr>`;
}

function socialItem(c) {
  return `<tr><td class="mono">${esc(fullET(c.first_observable_utc))}</td>
    <td><span class="chip social">${esc(c.platforms.join(" + "))}</span></td>
    <td>${esc(c.player || "Unmatched")}<div class="muted small">${esc(teamName(c.team))}</div></td>
    <td>Claim: <b>${esc(c.claim)}</b> ${clusterChip(c, state.asOf)} <span class="muted small">${nfmt(c.n_posts)} post${c.n_posts === 1 ? "" : "s"}${c.n_repeats ? ` · ${nfmt(c.n_repeats)} repeats` : ""}</span>
      ${c.excerpt ? `<blockquote class="excerpt">${esc(c.excerpt.slice(0, 220))}${c.excerpt.length > 220 ? "…" : ""} <a href="${esc(c.first_url)}" target="_blank" rel="noopener">source</a></blockquote>` : ""}</td>
    <td class="hide-sm"><a href="${link(`/game/${c.game_id}`)}">${esc(c.game_id.split("-").slice(1, 3).map(teamName).join(" @ "))}</a></td></tr>`;
}
