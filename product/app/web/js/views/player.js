// Player history: team spells and past status changes (descriptive; never a forecast).
import { load, esc, teamName, fullET, statusArrow, categoryLabel, estimateHTML, known } from "../util.js";
import { link } from "../main.js";

export async function player({ parts, state }) {
  const p = await load(`players/${parts[1]}.json`);
  if (!p) return { html: `<div class="empty">Unknown player.</div>` };
  const evs = await Promise.all((p.events || []).slice(-60).map((id) => load(`events/${id}.json`)));
  const rows = evs.filter((d) => d && known(d.event.knowable_utc, state.asOf)).reverse().map(({ event: r }) => `
    <tr><td class="mono">${esc(fullET(r.knowable_utc))}</td><td>${esc(teamName(r.team))}</td>
    <td><a href="${link(`/event/${r.event_id}`)}">${statusArrow(r.before, r.after)}</a> <span class="muted small">${esc(categoryLabel(r.category))}</span></td>
    <td><a href="${link(`/game/${r.game_id}`)}">game</a></td></tr>`).join("");
  return {
    html: `<h1>${esc(p.name)}</h1>
    <p class="lede">${(p.spells || []).map((s) => `${esc(teamName(s.team))} ${esc(s.valid_from)} – ${esc(s.valid_to || "now")}`).join(" · ")}</p>
    <p>Share of changes first seen on monitored social: ${estimateHTML(p.summary?.social_first_share)}</p>
    ${rows ? `<div class="scroll"><table><thead><tr><th>Report</th><th>Team</th><th>Change</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>` : `<div class="empty">No status changes.</div>`}`,
  };
}
