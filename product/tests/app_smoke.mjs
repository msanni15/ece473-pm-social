// Renders every app view headlessly against an exported site (run app/export.py first).
//   node product/tests/app_smoke.mjs product/app/site
// Exits 1 if any view throws, renders empty, or shows "undefined".
import fs from "fs"; import vm from "vm"; import path from "path";
const site = process.argv[2] || "product/app/site";
const els = {}; const el = (id) => (els[id] ||= { innerHTML: "", textContent: "", value: "", classList: { toggle() {} }, focus() {}, setSelectionRange() {}, getAttribute: () => "" });
const ctx = { console, Intl, Date, Math, JSON, Promise, Object, String, Number, Array, Error, encodeURIComponent, decodeURIComponent,
  location: { hash: "" }, history: { replaceState() {} }, window: { addEventListener() {} },
  document: { querySelector: (s) => el(s), querySelectorAll: () => [] },
  fetch: async (p) => { const f = path.join(site, p); return fs.existsSync(f) ? { ok: true, json: async () => JSON.parse(fs.readFileSync(f, "utf8")) } : { ok: false, status: 404 }; } };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(site, "app.js"), "utf8") + "\n;globalThis.__S=S; globalThis.__route=route;", ctx);
await new Promise((r) => setTimeout(r, 300));
const S = ctx.__S; const ev = (S.events || []).find((e) => !e.initial) || (S.events || [])[0];
const pages = ["", "#/ledger", "#/evidence", "#/sources", "#/learned", "#/nope"];
if (ev) pages.push(`#/event/${ev.event_id}`, `#/game/${ev.game_id}`, `#/player/${ev.player_id}`);
let bad = 0;
for (const h of pages) {
  ctx.location.hash = h;
  try { await ctx.__route(); } catch (e) { console.log((h || "#/").padEnd(48), "THREW", e.message); bad++; continue; }
  const html = el("#view").innerHTML; const ok = html.length > 0 && !html.includes("undefined");
  if (!ok) bad++;
  console.log((h || "#/").padEnd(48), html.length, ok ? "ok" : "FAIL");
}
// Replay leakage: one minute before an event's report time, its game page must not show it.
if (ev) {
  ctx.__S.asOf = new Date(new Date(ev.t_off).getTime() - 60e3);
  ctx.location.hash = `#/game/${ev.game_id}`; await ctx.__route();
  const leaked = el("#view").innerHTML.includes(`#/event/${ev.event_id}'`);
  console.log("replay leak check".padEnd(48), leaked ? "FAIL: future event visible" : "ok");
  if (leaked) bad++;
  ctx.__S.asOf = new Date(new Date(ev.t_off).getTime() + 60e3);
  await ctx.__route();
  const visible = el("#view").innerHTML.includes(`#/event/${ev.event_id}'`);
  console.log("replay shows event once known".padEnd(48), visible ? "ok" : "FAIL: event missing after its time");
  if (!visible) bad++;
  ctx.__S.asOf = null;
}
process.exit(bad ? 1 : 0);
