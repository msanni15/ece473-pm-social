// Home: what Courtside is for, the value it offers, and where to go for each question.
import { load } from "../util.js";
import { link } from "../main.js";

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
  </section>`;
}


const GUIDE = [
  ["Which games today have injury news, and what are the win probabilities?", "Game Center", "/games", "Every game on a day, with the latest status changes, social reports and the market price."],
  ["What changed for one game, when, and how did the price react?", "A game page", "/game/nba-okc-tor-2024-12-05", "The price chart with each official report and first social post marked, and a ledger of every change. Example: Thunder at Raptors, Dec 5, 2024."],
  ["What news is out across the league, and was it confirmed?", "Information Feed", "/feed", "Official changes and social reports in one list. Each social report is marked confirmed later, repeats official news, contradicted or unconfirmed."],
  ["My player is listed Questionable. How likely is he to play?", "Will he play?", "/willplay", "For every first-listed status, how often players ended up playing or out at tip-off: league-wide, by team and by player."],
  ["Does social media beat the official report? Is the market efficient?", "Research Lab", "/lab", "The pre-registered results with confidence intervals, sample sizes and what each test means."],
  ["What did a trader know at a given moment before tip-off?", "Pre-game replay", "/game/nba-okc-tor-2024-12-05?asof=2024-12-05T23:00:00Z", "Set a time in the sidebar: every page hides anything that wasn't public yet. Example: the Raptors game at 6 p.m. ET."],
];

export async function home() {
  const ev = await load("stats/evidence.json");
  const cards = GUIDE.map(([q, where, path, what]) => {
    const [p, qs] = path.split("?");
    const href = link(p, Object.fromEntries(new URLSearchParams(qs || "")));
    return `<a class="card guide" href="${href}"><p class="q">${q}</p><p class="where">Go to <b>${where}</b> →</p><p class="what">${what}</p></a>`;
  }).join("");
  return {
    html: `${hero(ev)}
    <section class="section"><header><h2>Where to go</h2><span class="muted small">pick the question you have</span></header>
      <div class="grid guides">${cards}</div></section>
    <section class="section"><header><h2>Reading the labels</h2></header>
      <div class="legend-grid">
        <div><span class="chip official">NBA report</span> a change in the official NBA injury report</div>
        <div><span class="chip social">bluesky</span> a post on a social platform we monitor (Bluesky, Reddit)</div>
        <div><span class="chip good">Confirmed later</span> the official report later said the same</div>
        <div><span class="chip warn">Unconfirmed</span> not (yet) in any official report</div>
        <div><span class="chip tier-confirmatory">Confirmatory</span> the single pre-registered test (2025-26, 2026-27)</div>
        <div><span class="chip tier-exploratory">Exploratory</span> development season 2024-25, where rules were tuned</div>
      </div>
      <p class="small muted">Prices are market-implied win probabilities from Polymarket (Kalshi where Polymarket has none). Moves are in percentage points. Not betting or investment advice.</p>
    </section>`,
  };
}
