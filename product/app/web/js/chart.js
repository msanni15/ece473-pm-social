// Price chart: P(home wins) on Polymarket (solid) and Kalshi (dashed), with official-report and
// first-social-report markers, the tip-off line and, in replay, everything after "as of" removed.
import { esc, timeET, pct } from "./util.js";

const W = 900, H = 300, M = { l: 44, r: 14, t: 14, b: 26 };

export function priceChart({ series, markers = [], tip, asOf, homeLabel = "home" }) {
  const lines = Object.entries(series).filter(([, s]) => s && s.points && s.points.length);
  if (!lines.length) return null;
  const cut = asOf ? asOf.getTime() : Infinity;
  const data = lines.map(([k, s]) => [k, s.points.map(([t, v]) => [Date.parse(t), v]).filter(([t]) => t <= cut)]);
  const all = data.flatMap(([, p]) => p);
  if (!all.length) return { html: `<div class="empty">No trades before ${esc(timeET(asOf.toISOString()))}.</div>`, attach() {} };
  const tipT = tip ? Date.parse(tip) : null;
  let x0 = Math.min(...all.map((p) => p[0]));
  let x1 = Math.max(...all.map((p) => p[0]), tipT && tipT <= cut ? tipT : -Infinity);
  if (asOf && cut > x1) x1 = Math.min(cut, tipT ?? cut);
  if (x1 - x0 < 3600e3) x0 = x1 - 3600e3;
  let y0 = Math.min(...all.map((p) => p[1])), y1 = Math.max(...all.map((p) => p[1]));
  const pad = Math.max(0.03, (y1 - y0) * 0.15);
  y0 = Math.max(0, y0 - pad); y1 = Math.min(1, y1 + pad);
  const X = (t) => M.l + ((t - x0) / (x1 - x0)) * (W - M.l - M.r);
  const Y = (v) => M.t + (1 - (v - y0) / (y1 - y0)) * (H - M.t - M.b);
  const path = (pts) => pts.map(([t, v], i) => `${i ? "L" : "M"}${X(t).toFixed(1)},${Y(v).toFixed(1)}`).join("");

  const yt = niceTicks(y0, y1, 5).map((v) => `<g class="grid"><line x1="${M.l}" x2="${W - M.r}" y1="${Y(v)}" y2="${Y(v)}"/></g><text x="${M.l - 6}" y="${Y(v) + 4}" text-anchor="end">${pct(v)}</text>`).join("");
  const xt = timeTicks(x0, x1, 6).map((t) => `<text x="${X(t)}" y="${H - 8}" text-anchor="middle">${esc(timeET(new Date(t).toISOString()).replace(" ET", ""))}</text>`).join("");
  const mk = markers.filter((m) => Date.parse(m.t) >= x0 && Date.parse(m.t) <= Math.min(x1, cut)).map((m) => {
    const x = X(Date.parse(m.t));
    return `<line class="mk-${m.kind}" x1="${x}" x2="${x}" y1="${M.t}" y2="${H - M.b}"><title>${esc(m.label)}</title></line>`;
  }).join("");
  const tipLine = tipT && tipT >= x0 && tipT <= x1 ? `<line class="mk-tip" x1="${X(tipT)}" x2="${X(tipT)}" y1="${M.t}" y2="${H - M.b}"/><text x="${X(tipT) - 4}" y="${M.t + 10}" text-anchor="end">tip-off</text>` : "";
  const cls = { polymarket: "pm", kalshi: "ks" };
  const paths = data.map(([k, p]) => `<path class="${cls[k] || "pm"}" d="${path(p)}"/>`).join("");
  const id = "c" + Math.random().toString(36).slice(2, 8);
  const html = `
  <svg class="chart" id="${id}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Win probability for ${esc(homeLabel)} over time">
    ${yt}${xt}${tipLine}${mk}${paths}
    <g class="hover" style="display:none"><line y1="${M.t}" y2="${H - M.b}"/><text class="hv" x="0" y="${M.t + 10}"></text></g>
    <rect x="${M.l}" y="${M.t}" width="${W - M.l - M.r}" height="${H - M.t - M.b}" fill="transparent"/>
  </svg>
  <div class="legend">
    ${data.map(([k]) => `<span><i style="border-color:var(--color-${k === "kalshi" ? "market-2" : "market"});${k === "kalshi" ? "border-top-style:dashed" : ""}"></i>${k === "kalshi" ? "Kalshi" : "Polymarket"}: P(${esc(homeLabel)} win)</span>`).join("")}
    <span><i style="border-color:var(--color-official)"></i>Official report</span>
    <span><i style="border-color:var(--color-social);border-top-style:dashed"></i>First seen on monitored social</span>
  </div>`;
  function attach(root) {
    const svg = root.querySelector("#" + id);
    if (!svg) return;
    const hv = svg.querySelector(".hover"), ln = hv.querySelector("line"), tx = hv.querySelector("text");
    svg.addEventListener("pointermove", (ev) => {
      const r = svg.getBoundingClientRect();
      const px = ((ev.clientX - r.left) / r.width) * W;
      const t = x0 + ((px - M.l) / (W - M.l - M.r)) * (x1 - x0);
      if (px < M.l || px > W - M.r) { hv.style.display = "none"; return; }
      const vals = data.map(([k, p]) => { let v = null; for (const q of p) { if (q[0] <= t) v = q[1]; else break; } return [k, v]; });
      ln.setAttribute("x1", px); ln.setAttribute("x2", px);
      tx.setAttribute("x", Math.min(px + 6, W - 200));
      tx.textContent = `${timeET(new Date(t).toISOString())}  ` + vals.map(([k, v]) => `${k === "kalshi" ? "K" : "PM"} ${v == null ? "–" : pct(v, 1)}`).join("  ");
      hv.style.display = "";
    });
    svg.addEventListener("pointerleave", () => { hv.style.display = "none"; });
  }
  return { html, attach };
}

function niceTicks(a, b, n) {
  const step = [0.01, 0.02, 0.05, 0.1, 0.2].find((s) => (b - a) / s <= n) || 0.25;
  const out = [];
  for (let v = Math.ceil(a / step) * step; v <= b + 1e-9; v += step) out.push(+v.toFixed(4));
  return out;
}
function timeTicks(a, b, n) {
  const H = 3600e3;
  const step = [0.25 * H, 0.5 * H, H, 2 * H, 3 * H, 6 * H, 12 * H, 24 * H].find((s) => (b - a) / s <= n) || 48 * H;
  const out = [];
  for (let t = Math.ceil(a / step) * step; t <= b; t += step) out.push(t);
  return out;
}
