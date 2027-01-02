// The achievements screen: an illuminated codex with an overview, a page
// for each category and filters. Opened from mode select.
import { DEEDS, CATEGORIES, RARITIES, TIER_NAMES, BY_ID, completion, entries, progressOf, isGot, num, iconUrl } from "./deeds3.js";
import { ledger, tallyNow, unseen, seenAll, onDeeds, check, deedSfx } from "./deedkeep3.js";
import { seal, sealNow, stateOf } from "./deedseal3.js";

const $ = (id) => document.getElementById(id);
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const img = (src, cls = "") => `<img ${cls ? `class="${cls}" ` : ""}src="${src}" alt="" draggable="false">`;
const CREST = "/ui/v3/boons/chalice.webp";
const PAGES = [{ key: "", name: "Overview", icon: "b/chalice" }, ...CATEGORIES];
const FILTERS = [["all", "All"], ["got", "Unlocked"], ["locked", "Locked"]];
const pct = (k) => (k.of ? Math.floor((k.got / k.of) * 100) : 0);
const plural = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;

const wide = matchMedia("(min-aspect-ratio: 11/10) and (min-width: 1180px) and (min-height: 521px)");
let root = null, page = "", filter = "all", c = null, sum = null, fresh = new Set(), picked = {}, host = null;

// ---------- the way in ----------
export function deedsButton() {
  const k = tallyNow(), news = unseen().length > 0;
  return `<button type="button" class="c-btn c-wood db-open" id="btn-deeds" aria-label="Achievements, ${k.got} of ${k.of}${news ? ", new" : ""}" data-hint="Achievements: ${k.got} of ${k.of}"${news ? ' data-new="1"' : ""}><span>${img(CREST)}<b>Achievements</b><small>${k.got}/${k.of}</small></span></button>`;
}
function repaintButton() {
  const b = $("btn-deeds");
  if (!b) return;
  const held = document.activeElement === b;
  b.outerHTML = deedsButton();
  if (held) $("btn-deeds").focus({ preventScroll: true });
}

// ---------- pieces ----------
const dateFmt = (() => { try { return new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", year: "numeric" }); } catch { return null; } })();
function when(at) {
  if (!at) return `<span class="db-date">Date unknown</span>`;
  const d = new Date(at);
  return `<time class="db-date" datetime="${d.toISOString().slice(0, 10)}">${dateFmt ? dateFmt.format(d) : d.toDateString()}</time>`;
}
const rarity = (d) => `<span class="db-rar r${d.rarity}">${RARITIES[d.rarity]}</span>`;
function medal(d, state, cls = "") {
  const url = sealNow(d, state);
  return `<img class="db-medal ${cls}" ${url ? `src="${url}"` : `data-seal="${d.id}" data-state="${state}"`} alt="" draggable="false" width="160" height="160">`;
}
function fillMedals() {
  for (const el of root.querySelectorAll("img[data-seal]")) {
    const d = BY_ID[el.dataset.seal], st = el.dataset.state;
    el.removeAttribute("data-seal");
    seal(d, st).then((url) => { if (url) el.src = url; }).catch(() => {});
  }
}
const bar = (f, cls = "") => `<i class="db-bar ${cls}" style="--f:${Math.max(0, Math.min(1, f)).toFixed(3)}"></i>`;
const meter = (n, of, label) => `role="progressbar" aria-label="${label}" aria-valuemin="0" aria-valuemax="${of}" aria-valuenow="${n}"`;
const tierName = (d) => TIER_NAMES[d.tiers][d.tier];
const tierCls = (d) => `m-${tierName(d).toLowerCase()}`;

function entry(e, i) {
  const at = e.chain ? picked[e.key] ?? e.at : 0, d = e.deeds[at], got = isGot(c.got, d.id);
  const news = e.deeds.some((x) => fresh.has(x.id));
  const style = `style="--i:${Math.min(i, 10)}"`;
  if (d.hidden && !got) {
    return `<li class="db-item off veiled" ${style}>${medal(d, "hidden")}<div class="db-copy"><h3>Hidden</h3><p>Keep playing to uncover this secret.</p></div></li>`;
  }
  const head = `<div class="db-name"><h3>${d.name}</h3>${news ? `<em class="db-new">New</em>` : ""}</div><p>${d.text}</p>`;
  const foot = `<div class="db-foot">${rarity(d)}${e.chain ? `<span class="db-tier ${tierCls(d)}">${tierName(d)}</span>` : ""}${got ? when(c.got[d.id]) : ""}</div>`;
  let prog = "";
  if (e.chain) {
    const top = e.deeds[e.deeds.length - 1], n = Math.max(0, top.count(c) || 0);
    // progress runs toward the tier in front, or the one after it
    const goal = (got ? e.deeds.find((x) => !isGot(c.got, x.id)) : d) || top;
    const segs = e.deeds.map((x, k) => {
      const from = k ? e.deeds[k - 1].goal : 0, on = isGot(c.got, x.id);
      const f = on ? 1 : Math.max(0, Math.min(1, (n - from) / (x.goal - from)));
      return `<span class="db-seg ${tierCls(x)}${on ? " on" : ""}">${bar(f)}<button type="button" class="db-pip${k === at ? " sel" : ""}" data-chain="${e.key}" data-k="${k}" aria-pressed="${k === at}" aria-label="${tierName(x)}: ${x.name}. ${x.text}. ${on ? "Unlocked" : "Locked"}" data-hint="${x.name}: ${num(x.goal)}"><i></i></button></span>`;
    }).join("");
    prog = `<div class="db-prog"><div class="db-tiers" role="group" aria-label="Tiers, ${e.done} of ${e.deeds.length} earned">${segs}</div><span class="db-num" data-hint="${isGot(c.got, goal.id) ? "Every tier earned" : `Next: ${goal.text}`}">${num(Math.min(n, goal.goal))}<small>/${num(goal.goal)}</small></span></div>`;
  } else if (!got && d.count && d.goal > 1) {
    const n = progressOf(d, c);
    prog = `<div class="db-prog"><span class="db-track" ${meter(n, d.goal, d.name)}>${bar(n / d.goal)}</span><span class="db-num">${num(n)}<small>/${num(d.goal)}</small></span></div>`;
  }
  return `<li class="db-item ${got ? "on" : "off"} r${d.rarity}${e.chain ? " chain" : ""}" data-key="${e.key}" ${style}>${medal(d, stateOf(d, got))}<div class="db-copy">${head}${prog}${foot}</div>${got ? "" : `<span class="unseen">Locked</span>`}</li>`;
}
const list = (es) => `<ul class="db-list">${es.map(entry).join("")}</ul>`;

function empty() {
  const where = page ? " here" : "";
  return filter === "got"
    ? `<div class="db-empty">${img("/ui/v3/camp/lock.webp")}<h3>Nothing unlocked${where} yet</h3><p>Win battles and your deeds will be written here.</p></div>`
    : `<div class="db-empty">${img("/ui/v3/camp/laurel.webp")}<h3>All done${where}</h3><p>Every achievement${page ? " on this page" : ""} is yours.</p></div>`;
}

function crest(big) {
  const f = sum.of ? sum.got / sum.of : 0;
  return `<div class="db-crest${big ? " big" : ""}" style="--f:${f.toFixed(3)}" ${meter(sum.got, sum.of, "Achievements unlocked")}><span><b>${pct(sum)}%</b>${big ? `<small>${sum.got} of ${sum.of}</small>` : ""}</span></div>`;
}

function overview() {
  const byRar = RARITIES.map((name, r) => {
    const all = DEEDS.filter((d) => d.rarity === r), got = all.filter((d) => isGot(c.got, d.id)).length;
    return `<li class="r${r}"><i></i><span>${name}</span><b>${got}<small>/${all.length}</small></b></li>`;
  }).join("");
  const tiles = CATEGORIES.map((k, i) => {
    const s = sum.cats[k.key], news = DEEDS.some((d) => d.cat === k.key && fresh.has(d.id));
    return `<li style="--i:${i}"><button type="button" class="db-tile${s.got === s.of ? " full" : ""}" data-go="${k.key}" aria-label="${k.name}: ${s.got} of ${s.of}">
      <span class="db-init c-${k.key}">${img(iconUrl(k.icon))}</span><span class="db-tile-copy"><b>${k.name}</b><span><small>${s.got}/${s.of}</small>${bar(s.got / s.of)}</span></span>${news ? `<i class="db-dot"></i>` : ""}</button></li>`;
  }).join("");
  const recent = DEEDS.filter((d) => c.got[d.id] > 0).sort((a, b) => c.got[b.id] - c.got[a.id] || b.rarity - a.rarity).slice(0, 4);
  // the nearest goals still ahead
  const near = entries(c.got, "", "locked").map((e) => ({ e, d: e.deeds[e.at] })).filter(({ d }) => d.count && d.goal > 1 && !d.hidden)
    .map((x) => ({ ...x, f: progressOf(x.d, c) / x.d.goal })).filter((x) => x.f > 0).sort((a, b) => b.f - a.f).slice(0, 4);
  const one = (d) => ({ key: d.id, deeds: [d], at: 0, done: 1 });
  return `<div class="db-hero">${crest(true)}<div class="db-hero-copy"><h3 class="db-hero-title" aria-label="Chronicle of Deeds"><span class="db-cap">C</span><span>hronicle of Deeds</span></h3>
      <p>${sum.got === sum.of ? "Every deed in the realm is yours." : sum.got ? `${plural(sum.of - sum.got, "achievement")} still to earn.` : "Your deeds will be written on these pages."}</p>
      <ul class="db-rars">${byRar}</ul></div></div>
    <ul class="db-tiles">${tiles}</ul>
    ${recent.length ? `<h3 class="db-rule"><span>Recently unlocked</span></h3>${list(recent.map(one))}` : ""}
    ${near.length ? `<h3 class="db-rule"><span>Within reach</span></h3>${list(near.map((x) => x.e))}` : ""}`;
}

function body() {
  if (!page) {
    if (filter === "all") return overview();
    const groups = CATEGORIES.map((k) => [k, entries(c.got, k.key, filter)]).filter(([, es]) => es.length);
    return groups.length ? groups.map(([k, es]) => `<h3 class="db-rule"><span>${k.name}</span></h3>${list(es)}`).join("") : empty();
  }
  const k = CATEGORIES.find((x) => x.key === page), es = entries(c.got, page, filter);
  if (k.hidden) es.sort((a, b) => b.done - a.done);
  const note = k.note && es.some((e) => e.deeds.some((d) => d.refs?.stage && (!d.hidden || isGot(c.got, d.id)))) ? `<p class="db-note">${k.note}</p>` : "";
  return es.length ? note + list(es) : empty();
}

// ---------- painting ----------
const q = (s) => root.querySelector(s);
function paintRail() {
  q(".db-total").innerHTML = `${crest(false)}<span><strong>Achievements</strong><b>${sum.got}<small>/${sum.of}</small></b></span>`;
  q(".db-rail").innerHTML = PAGES.map((k) => {
    const s = k.key ? sum.cats[k.key] : sum, on = k.key === page, news = k.key && DEEDS.some((d) => d.cat === k.key && fresh.has(d.id));
    return `<button type="button" class="db-tab${on ? " on" : ""}${s.got === s.of ? " full" : ""}" role="tab" id="db-tab-${k.key || "all"}" data-go="${k.key}" aria-selected="${on}" aria-controls="db-page" tabindex="${on ? 0 : -1}" aria-label="${k.name}, ${s.got} of ${s.of}">
      ${img(iconUrl(k.icon))}<span class="db-tab-copy"><b>${k.name}</b>${k.key ? bar(s.got / s.of) : ""}</span><small>${s.got}/${s.of}</small>${news ? `<i class="db-dot"></i>` : ""}</button>`;
  }).join("");
}
function paintHead() {
  const k = PAGES.find((x) => x.key === page), s = page ? sum.cats[page] : sum;
  q(".db-title").innerHTML = `<h2 class="c-ribbon${page === "legend" ? " red" : ""}"><span>${page ? k.name : "Achievements"}</span></h2>`;
  root.classList.toggle("db-home", !page && filter === "all");
  q(".db-sub").innerHTML = `<span class="db-count"><b>${s.got}</b>/${s.of}</span>${bar(s.got / s.of)}<span class="db-pct">${pct(s)}%</span>`;
  const n = { all: s.of, got: s.got, locked: s.of - s.got };
  q(".db-filter").innerHTML = FILTERS.map(([v, name]) => `<button type="button" data-filter="${v}" class="${v === filter ? "on" : ""}" aria-pressed="${v === filter}">${name}<small>${n[v]}</small></button>`).join("");
}
function paintBody(turn = 0) {
  const el = q("#db-page"), seg = q(".db-filter");
  q(".db-head").append(seg);
  el.setAttribute("aria-labelledby", `db-tab-${page || "all"}`);
  el.innerHTML = `<div class="db-leaf${turn ? (turn > 0 ? " next" : " prev") : ""}">${body()}</div>`;
  // wide screens set the filters beside the crest of the overview
  if (wide.matches) q(".db-hero")?.append(seg);
  fillMedals();
}
function paint(turn = 0) {
  c = ledger(); sum = completion(c.got);
  const held = document.activeElement && root.contains(document.activeElement) ? document.activeElement : null;
  const key = held && (held.id ? `#${held.id}` : held.dataset.filter ? `[data-filter="${held.dataset.filter}"]` : held.dataset.chain ? `[data-chain="${held.dataset.chain}"][data-k="${held.dataset.k}"]` : "");
  const rail = q(".db-rail"), [x, y] = [rail.scrollLeft, rail.scrollTop];
  paintRail(); paintHead(); paintBody(turn);
  rail.scrollLeft = x; rail.scrollTop = y;
  if (key) (q(key) || q('.db-tab.on'))?.focus({ preventScroll: true });
}

function go(key, focus = false) {
  if (key === page) return;
  const dir = PAGES.findIndex((k) => k.key === key) > PAGES.findIndex((k) => k.key === page) ? 1 : -1;
  page = key; picked = {};
  deedSfx("page");
  paint(dir);
  q("#db-page").scrollTop = 0;
  const tab = q(".db-tab.on");
  reveal(tab);
  if (focus) tab.focus({ preventScroll: true });
}
// Brings a tab into view inside its rail, leaving the screen itself still.
function reveal(tab) {
  const rail = q(".db-rail"), r = rail.getBoundingClientRect(), t = tab.getBoundingClientRect();
  const behavior = still() ? "auto" : "smooth";
  if (rail.scrollWidth > rail.clientWidth + 1) rail.scrollTo({ left: rail.scrollLeft + (t.left + t.width / 2) - (r.left + r.width / 2), behavior });
  else if (t.top < r.top || t.bottom > r.bottom) rail.scrollTo({ top: rail.scrollTop + (t.top + t.height / 2) - (r.top + r.height / 2), behavior });
}
const step = (d, focus) => { const i = PAGES.findIndex((k) => k.key === page) + d; if (PAGES[i]) go(PAGES[i].key, focus); };

// ---------- input ----------
function onClick(ev) {
  const b = ev.target.closest("button");
  if (!b) return;
  if (b.dataset.close !== undefined) { closeDeeds(false); return; }
  if (b.dataset.go !== undefined) { const tile = b.classList.contains("db-tile"); go(b.dataset.go, tile && ev.detail === 0); return; }
  if (b.dataset.filter) {
    if (b.dataset.filter === filter) return;
    filter = b.dataset.filter; picked = {};
    deedSfx("toggle"); paint(1); q("#db-page").scrollTop = 0;
    return;
  }
  if (b.dataset.chain) {
    const key = b.dataset.chain, li = b.closest(".db-item");
    picked[key] = +b.dataset.k;
    deedSfx("select");
    const e = entries(c.got, "", "all").find((x) => x.key === key);
    const held = document.activeElement === b;
    const t = document.createElement("template");
    t.innerHTML = entry(e, 0);
    const next = t.content.firstElementChild;
    next.classList.add("kept");
    li.replaceWith(next);
    fillMedals();
    if (held) next.querySelector(".db-pip.sel").focus({ preventScroll: true });
  }
}
function onKey(ev) {
  if (!root || root.hidden || ev.key === "Escape" || !root.contains(ev.target)) return;
  const t = ev.target;
  const arrows = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 };
  if (t.closest?.(".db-rail")) {
    if (arrows[ev.key]) { ev.preventDefault(); step(arrows[ev.key], true); }
    else if (ev.key === "Home") { ev.preventDefault(); go("", true); }
    else if (ev.key === "End") { ev.preventDefault(); go(PAGES[PAGES.length - 1].key, true); }
  } else if (t.closest?.(".db-filter, .db-tiers") && (ev.key === "ArrowLeft" || ev.key === "ArrowRight")) {
    const all = [...t.closest(".db-filter, .db-tiers").querySelectorAll("button")], n = all[all.indexOf(t) + arrows[ev.key]];
    if (n) { ev.preventDefault(); n.focus(); n.click(); }
  } else if ((ev.key === "ArrowLeft" || ev.key === "ArrowRight") && !ev.altKey && !ev.ctrlKey && !ev.metaKey) {
    ev.preventDefault(); step(arrows[ev.key], false);
  }
}
// A sideways swipe turns the page.
function bindSwipe(el) {
  let from = null;
  el.addEventListener("touchstart", (ev) => { const p = ev.touches[0]; from = ev.touches.length === 1 ? { x: p.clientX, y: p.clientY, t: performance.now() } : null; }, { passive: true });
  el.addEventListener("touchend", (ev) => {
    if (!from) return;
    const p = ev.changedTouches[0], dx = p.clientX - from.x, dy = p.clientY - from.y, quick = performance.now() - from.t < 700;
    from = null;
    if (quick && Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 2) step(dx < 0 ? 1 : -1, false);
  }, { passive: true });
  el.addEventListener("touchcancel", () => { from = null; }, { passive: true });
}

// ---------- open and close ----------
// Joins the screens of camp3.js, which shows one at a time and sends
// Escape to `onAct.back`.
export function hostDeeds({ screens, onAct, show, openModes, list, music }) {
  root = document.createElement("div");
  root.id = "deeds"; root.className = "camp c-screen"; root.hidden = true;
  root.setAttribute("role", "region"); root.setAttribute("aria-label", "Achievements");
  $("spoils").before(root);
  screens.deeds = root; list.push("deeds"); music.deeds = ["menu"];
  const leave = onAct.back;
  onAct.back = (...a) => (root.hidden ? leave(...a) : closeDeeds());
  host = { show, openModes };
  root.addEventListener("click", onClick);
  wide.addEventListener?.("change", () => { if (!root.hidden) paint(); });
}

function fill() {
  if (root.firstChild) return;
  root.innerHTML = `<div class="db-sky"></div>
    <div class="db-book">
      <aside class="db-side">
        <header class="db-top"><button type="button" class="c-round" data-close aria-label="Back" data-hint="Back"><span class="c-round-frame">${img("/ui/v3/camp/back.webp")}</span></button><div class="db-total"></div></header>
        <nav class="db-rail" role="tablist" aria-label="Categories"></nav>
      </aside>
      <section class="db-main">
        <div class="db-title"></div>
        <div class="db-head"><div class="db-sub"></div><div class="c-seg db-filter" role="group" aria-label="Show"></div></div>
        <div id="db-page" class="db-page" role="tabpanel" tabindex="0"></div>
      </section>
    </div>`;
  bindSwipe(q("#db-page"));
}

export function openDeeds(key = "") {
  if (!root) return;
  fill();
  check("past");
  page = CATEGORIES.some((k) => k.key === key) ? key : ""; filter = "all"; picked = {};
  fresh = new Set(unseen());
  seenAll();
  deedSfx("book");
  host.show("deeds");
  paint(1);
  q("#db-page").scrollTop = 0;
  q(".db-tab.on").focus({ preventScroll: true });
}
// camp3.js plays the sound when Escape leads here.
export function closeDeeds(quiet = true) {
  if (!root || root.hidden) return;
  if (!quiet) deedSfx("back");
  q("#db-page").innerHTML = "";
  host.openModes();
  $("btn-deeds")?.focus({ preventScroll: true });
}

// camp3.js stops keys at the window, so they are read there too.
addEventListener("keydown", onKey, true);
document.addEventListener("click", (ev) => { if (ev.target.closest?.("#btn-deeds")) openDeeds(); });
onDeeds(() => {
  if (root && !root.hidden) { for (const id of unseen()) fresh.add(id); seenAll(); const y = q("#db-page").scrollTop; paint(); q("#db-page").scrollTop = y; }
  else repaintButton();
});
