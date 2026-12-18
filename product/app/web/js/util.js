// Shared helpers: data access, formatting, missing-data display, replay filtering.
// Data contract: product/docs/FRONTEND_INTEGRATION.md (static JSON under data/v1, no server).

export const BASE = "data/v1/";
const cache = new Map();

/** Fetch a v1 JSON file once; resolves to null on 404 so views can show "not available" instead of failing. */
export function load(path) {
  if (!cache.has(path)) {
    cache.set(path, fetch(BASE + path).then((r) => (r.ok ? r.json() : null)).catch(() => null));
  }
  return cache.get(path);
}

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const ET = "America/New_York";
const fmt = (o) => new Intl.DateTimeFormat("en-US", { timeZone: ET, ...o });
const fTime = fmt({ hour: "numeric", minute: "2-digit" });
const fDay = fmt({ weekday: "short", month: "short", day: "numeric" });
const fFull = fmt({ month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
const fIso = fmt({ year: "numeric", month: "2-digit", day: "2-digit" });

export const toDate = (u) => (u ? new Date(u) : null);
export const timeET = (u) => (u ? fTime.format(new Date(u)) + " ET" : "–");
export const dayET = (u) => (u ? fDay.format(new Date(u)) : "–");
export const fullET = (u) => (u ? fFull.format(new Date(u)) + " ET" : "–");
/** "YYYY-MM-DD" of a moment in Eastern time (game dates are local). */
export const isoDayET = (d) => { const [m, day, y] = fIso.format(d).split("/"); return `${y}-${m}-${day}`; };
export const timeTag = (u, f = fullET) => (u ? `<time datetime="${esc(u)}">${esc(f(u))}</time>` : "–");

export const pct = (p, d = 0) => (p == null ? "–" : (p * 100).toFixed(d) + "%");
/** Probability move to signed points ("+1.2 pts"). */
export const pts = (v, d = 1) => (v == null ? "–" : (v >= 0 ? "+" : "−") + Math.abs(v * 100).toFixed(d) + " pts");
export const mins = (m) => {
  if (m == null) return "–";
  const a = Math.abs(m);
  const s = a >= 120 ? `${(a / 60).toFixed(1)} h` : `${Math.round(a)} min`;
  return s;
};
export const nfmt = (n) => (n == null ? "–" : Number(n).toLocaleString("en-US"));

// Season of a local game date: Oct-Sep.
export function seasonOf(iso) {
  const y = +iso.slice(0, 4), m = +iso.slice(5, 7);
  const start = m >= 8 ? y : y - 1;
  return `${start}-${String((start + 1) % 100).padStart(2, "0")}`;
}

export const TEAM_NAMES = {};
export async function teams() {
  const t = await load("teams.json");
  if (t) Object.assign(TEAM_NAMES, t);
  return TEAM_NAMES;
}
export const teamName = (k) => (TEAM_NAMES[k]?.nickname || String(k || "").toUpperCase());
export const teamFull = (k) => TEAM_NAMES[k]?.name || teamName(k);

const MISSING_TEXT = {
  locked_until_freeze: "Hidden until the pre-registered test is run",
  no_market: "No market",
  no_trades_in_window: "No trades in window",
  stale_price: "Stale price",
  not_collected: "Not collected",
  collection_failed: "Collection failed",
  not_applicable: "",
  insufficient_data: "Too few events",
  private: "",
  source_unavailable: "Source has no history",
};
export function missingText(m) {
  if (!m) return "";
  const t = MISSING_TEXT[m.code] ?? m.code;
  return t + (m.detail ? ` (${m.detail})` : "");
}
export function missingChip(m) {
  if (!m || !MISSING_TEXT[m.code]) return "";
  const cls = m.code === "locked_until_freeze" ? "locked" : "warn";
  return `<span class="chip ${cls}" title="${esc(missingText(m))}">${m.code === "locked_until_freeze" ? "🔒 " : ""}${esc(MISSING_TEXT[m.code])}</span>`;
}

export const STATUS_LABEL = { out: "Out", doubtful: "Doubtful", questionable: "Questionable", probable: "Probable", available: "Available", not_listed: "Not listed" };
export const statusArrow = (a, b) => `<span class="status-arrow">${esc(STATUS_LABEL[a] || a || "new")} → ${esc(STATUS_LABEL[b] || b)}</span>`;
export const CATEGORY_LABEL = {
  injury_illness: "Injury / illness", rest: "Rest", personal: "Personal", suspension: "Suspension",
  protocol: "Health protocol", reconditioning: "Reconditioning", coach_decision: "Coach's decision",
  "roster.assignment": "G League / two-way", trade_pending: "Trade pending", not_submitted: "Report not submitted",
  unknown: "Unspecified", lineup: "Lineup", officials: "Officials", schedule: "Schedule",
  sportsbook_line: "Sportsbook line", claim: "Social claim",
};
// Categories arrive namespaced (e.g. "availability.rest"); fall back to the part after the last dot.
export const categoryLabel = (c) => CATEGORY_LABEL[c] || CATEGORY_LABEL[String(c || "").split(".").pop()] || c || "Unspecified";

export const CLUSTER_STATUS = {
  confirmed_later: ["Confirmed later", "good"],
  already_official: ["Repeats official news", "official"],
  contradicted: ["Contradicted", "bad"],
  unconfirmed: ["Unconfirmed", "warn"],
  pending: ["Not yet official", "warn"],
};
// A cluster's label as it was knowable at the replay time: a later confirmation or contradiction is hidden
// until the official report that decided it was public (resolved_utc), and "never confirmed" cannot be known
// during replay either.
export function statusAt(c, asOf) {
  if (!asOf) return c.status;
  if (c.status === "unconfirmed") return "pending";
  if (c.resolved_utc && asOf.getTime() < Date.parse(c.resolved_utc)) return "pending";
  return c.status;
}
export function clusterChip(c, asOf) {
  const st = statusAt(c, asOf);
  const [t, cls] = CLUSTER_STATUS[st] || [st, ""];
  const lead = st === "confirmed_later" && c.lead_minutes != null ? ` · ${mins(c.lead_minutes)} early` : "";
  return `<span class="chip ${cls}">${esc(t)}${esc(lead)}</span>`;
}
export const tierChip = (t) => (t ? `<span class="chip tier-${esc(t)}">${esc(t[0].toUpperCase() + t.slice(1))}</span>` : "");

/** Estimate display: value, CI, n (and n_eff), tier. Never shows null as 0. */
export function estimateHTML(e, fmtv = (v) => pct(v, 1)) {
  if (!e) return `<span class="muted">–</span>`;
  if (e.value == null) {
    return `<span class="muted">${esc(missingText(e.missing) || "Not available")}${e.n ? ` (n = ${nfmt(e.n)})` : ""}</span>`;
  }
  const ci = e.ci95 ? ` <span class="muted">[${fmtv(e.ci95[0])}, ${fmtv(e.ci95[1])}]</span>` : "";
  const n = ` <span class="muted small">n = ${nfmt(e.n)}${e.n_eff ? `, n<sub>eff</sub> ≈ ${nfmt(Math.round(e.n_eff))}` : ""}</span>`;
  return `<b>${fmtv(e.value)}</b>${ci}${n}${e.caveat ? ` <span class="muted small" title="${esc(e.caveat)}">ⓘ</span>` : ""}`;
}

/** Replay: is an item with this knowable time visible at asOf? (asOf null = live) */
export const known = (u, asOf) => !asOf || (u && new Date(u) <= asOf);

export function el(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstElementChild;
}
