// Router and replay state. Routes:
//   #/                       Home: mission, value, where to go
//   #/games                  Game Center (?date=YYYY-MM-DD&team=bos)
//   #/game/<game_id>         Game Intelligence
//   #/event/<event_id>       Event detail (provenance, clusters, reaction)
//   #/feed                   Cross-platform information feed (?month=2025-26/2026-04&team=&status=&source=&q=)
//   #/lab                    Research Lab
//   #/player/<player_key>    Player history
// Replay: ?asof=<ISO UTC> on any route hides everything not yet knowable at that moment.
import { load, teams, esc, fullET } from "./util.js";
import { center } from "./views/center.js";
import { home } from "./views/home.js";
import { game, event } from "./views/game.js";
import { feed } from "./views/feed.js";
import { lab } from "./views/lab.js";
import { player } from "./views/player.js";
import { willplay } from "./views/willplay.js";

export const state = { asOf: null, meta: null };

export function parseHash() {
  const h = location.hash.replace(/^#/, "") || "/";
  const [path, q = ""] = h.split("?");
  return { parts: path.split("/").filter(Boolean), params: new URLSearchParams(q) };
}

/** Navigate to the same route with changed query params (keeps asof). */
export function setParams(patch) {
  const { parts, params } = parseHash();
  for (const [k, v] of Object.entries(patch)) (v == null || v === "" ? params.delete(k) : params.set(k, v));
  location.hash = "/" + parts.join("/") + (params.toString() ? "?" + params : "");
}

export function link(path, extra = {}) {
  const p = new URLSearchParams(extra);
  if (state.asOf) p.set("asof", state.asOf.toISOString());
  const q = p.toString();
  return "#" + path + (q ? "?" + q : "");
}

const views = { "": home, games: center, game, event, feed, lab, player, willplay };

export async function route() {
  const { parts, params } = parseHash();
  const a = params.get("asof");
  state.asOf = a && !isNaN(Date.parse(a)) ? new Date(a) : null;
  syncReplay();
  const view = views[parts[0] || ""];
  const tab = { "": "home", games: "center", game: "center", event: "center", player: "center", feed: "feed", lab: "lab", willplay: "willplay" }[parts[0] || ""];
  document.querySelectorAll("[data-tab]").forEach((t) => (t.dataset.tab === tab ? t.setAttribute("aria-current", "page") : t.removeAttribute("aria-current")));
  const root = document.querySelector("#view");
  if (!view) { root.innerHTML = `<div class="empty">Page not found. <a href="#/">Home</a></div>`; return; }
  root.innerHTML = `<p class="muted">Loading…</p>`;
  try {
    const out = await view({ parts, params, state });
    root.innerHTML = out.html;
    out.attach?.(root);
  } catch (e) {
    console.error(e);
    root.innerHTML = `<div class="empty">Could not render this page: ${esc(e.message)}</div>`;
  }
}

function syncReplay() {
  const f = document.querySelector("#replay"), inp = document.querySelector("#asof");
  if (!f) return;
  f.classList.toggle("on", !!state.asOf);
  if (state.asOf) {
    const d = new Date(state.asOf.getTime() - state.asOf.getTimezoneOffset() * 60e3);
    inp.value = d.toISOString().slice(0, 16);
  } else inp.value = "";
}

async function init() {
  await teams();
  state.meta = await load("meta.json");
  const m = document.querySelector("#meta");
  if (state.meta) {
    m.textContent = `Data built ${fullET(state.meta.generated_utc)} · API ${state.meta.api_version || ""}`;
    if (state.meta.fixture) document.querySelector("#fixture").hidden = false;
  } else {
    m.textContent = "No data export found (run product/app/export_v1.py).";
  }
  document.querySelector("#replay").addEventListener("submit", (e) => {
    e.preventDefault();
    const v = document.querySelector("#asof").value;
    setParams({ asof: v ? new Date(v).toISOString() : null });
  });
  document.querySelector("#live").addEventListener("click", () => setParams({ asof: null }));
  window.addEventListener("hashchange", route);
  route();
}

if (typeof document !== "undefined" && document.querySelector("#view")) init();
