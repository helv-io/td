// Interface of the endless run: boon picks, weather, relics held and the
// closing tally. The rules live in director.blood.
import { ROSTER_TOWERS, ROSTER_FOES, BOONS, WEATHER, AFFIXES } from "./roster.js";
import { towerIconUrl } from "./art3.js";
import { OFFER_TOWER, GEN_MAP } from "./wire3.js";
import { noteSaved } from "./progress3.js";

const $ = (id) => document.getElementById(id);
const boonIcon = (b) => `/ui/v3/boons/${BOONS[b].icon}.webp`;
const ROMAN = ["", "I", "II", "III", "IV", "V", "VI"];

// `?seed=123&depth=2&diff=1`. Words work as seeds too.
export function runFromQuery(q) {
  if (!q.has("seed")) return null;
  const raw = (q.get("seed") || "").trim();
  let seed;
  if (/^\d{1,10}$/.test(raw)) seed = Number(raw) >>> 0;
  else if (raw) { seed = 2166136261; for (const ch of raw) seed = Math.imul(seed ^ ch.codePointAt(0), 16777619) >>> 0; }
  else seed = newSeed();
  const num = (k, d, max) => { const v = parseInt(q.get(k), 10); return Number.isFinite(v) ? Math.max(0, Math.min(max, v)) : d; };
  return { seed, map: GEN_MAP + num("depth", 0, 20), diff: num("diff", 1, 2) };
}
export const newSeed = () => 1 + Math.floor(Math.random() * 999999);
export const runUrl = (seed, map, diff) => `${location.origin}/?seed=${seed}${map > GEN_MAP ? `&depth=${map - GEN_MAP}` : ""}${diff !== 1 ? `&diff=${diff}` : ""}`;
export const locked = (hud, kind) => !!hud?.run && !(hud.run.unlocked & (1 << kind));

export function offerInfo(id, run) {
  if (id >= OFFER_TOWER) {
    const k = id - OFFER_TOWER, t = ROSTER_TOWERS[k];
    return { tag: "New tower", name: t.name, text: t.role, icon: towerIconUrl(k), kind: "tower", foot: `${t.tiers[0].cost} gold to build` };
  }
  const b = BOONS[id], n = run.taken[id] || 0;
  return {
    tag: b.key === "charter" ? "Charter" : b.key === "purse" ? "Fortune" : "Relic",
    name: b.name + (n && b.key !== "purse" ? ` ${ROMAN[n + 1] || n + 1}` : ""),
    text: b.key === "purse" ? `Gain ${run.purse} gold at once.` : b.text,
    icon: boonIcon(id), kind: b.key === "charter" ? "charter" : "relic", foot: "",
  };
}

let H = null, shown = "", shownBar = "", lastWeather = -1, gen = 0, cues = [], told = new Set(), openedAt = 0;

export function buildRunUi(handlers) {
  H = handlers;
  const bar = document.createElement("div");
  bar.id = "runbar"; bar.hidden = true;
  bar.innerHTML = `<button id="run-weather" class="chip" type="button" hidden><img alt=""><span></span></button><div id="run-relics"></div>`;
  $("hud").append(bar);
  bar.onclick = (ev) => {
    const el = ev.target.closest("[data-tip]");
    if (el) H.toast(el.dataset.tip, 3600);
  };
  const pick = document.createElement("div");
  pick.id = "boons"; pick.className = "overlay"; pick.hidden = true;
  pick.setAttribute("role", "dialog"); pick.setAttribute("aria-modal", "true"); pick.setAttribute("aria-labelledby", "boons-title");
  pick.innerHTML = `<div class="boons-inner"><h2 id="boons-title"><span>Choose a boon</span></h2><div class="boon-row"></div></div>`;
  $("compendium").before(pick);
  pick.onclick = (ev) => {
    const card = ev.target.closest(".boon");
    // a tap meant for the battlefield must not choose for the player
    if (!card || performance.now() - openedAt < 450 || pick.classList.contains("chosen")) return;
    choose(+card.dataset.i);
  };
  window.addEventListener("keydown", (ev) => {
    if (pick.hidden || pick.classList.contains("chosen")) return;
    const i = "123".indexOf(ev.key);
    if (i >= 0 && ev.key.length === 1) choose(i);
  });
  const tally = document.createElement("p");
  tally.id = "banner-tally"; tally.hidden = true;
  $("banner-title").after(tally);
  const again = document.createElement("button");
  again.id = "btn-again"; again.type = "button"; again.className = "btn btn-pill play"; again.hidden = true;
  again.textContent = "New run";
  again.onclick = () => H.again();
  $("btn-share").before(again);
}

function choose(i) {
  const pick = $("boons"), card = pick.querySelector(`.boon[data-i="${i}"]`);
  if (!card) return;
  pick.classList.add("chosen");
  card.classList.add("picked");
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const g = gen, done = () => { if (g !== gen) return; pick.classList.remove("chosen"); H.choose(i); };
  if (still) done(); else setTimeout(done, 380);
}

export function resetRunUi() {
  shown = shownBar = ""; lastWeather = -1; gen++; cues = []; told = new Set();
  $("boons").hidden = true; $("boons").classList.remove("chosen");
  $("runbar").hidden = true; $("banner-tally").hidden = true; $("btn-again").hidden = true; $("btn-banner-maps").textContent = "Maps";
  document.body.classList.remove("in-run");
}
export function hideRunUi() { $("boons").hidden = true; shown = ""; }

export function runCue(kind, v) {
  if (kind === "elite") {
    if (told.has(v) || !AFFIXES[v]) return;
    told.add(v);
    const a = AFFIXES[v];
    cues.push(`${a.name} elite: ${a.text} Counter: ${a.counter}`);
  } else if (kind === "chest") cues.push("A treasure chest appeared. Tap it to claim the gold.");
  else if (kind === "caravan") cues.push("A treasure caravan is passing. Break it open for gold.");
  else if (kind === "loot") cues.unshift(`Caravan plundered: ${Math.round(v)} gold!`);
  else if (kind === "gate") cues.push("Another entrance has opened.");
  else if (kind === "champ") cues.unshift(`A champion ${ROSTER_FOES[v].name} leads the last wave. Counter: ${ROSTER_FOES[v].counter}`);
}
export const nextCue = () => cues.shift();

export function paintRunUi(hud, live) {
  const r = hud.run;
  document.body.classList.toggle("in-run", !!r);
  $("runbar").hidden = !r;
  if (!r) { hideRunUi(); return; }

  const w = WEATHER[r.weather] || WEATHER[0];
  if (live && r.weather !== lastWeather) {
    if (r.weather) cues.unshift(`${w.name}: ${w.text} ${w.counter}`);
    else if (lastWeather > 0) cues.unshift("The skies clear.");
    lastWeather = r.weather;
  }
  const key = `${r.weather}:${r.taken.join(",")}`;
  if (key !== shownBar) {
    shownBar = key;
    const wb = $("run-weather");
    wb.hidden = !r.weather;
    if (r.weather) {
      wb.querySelector("img").src = `/ui/v3/weather-${w.key}.webp`;
      wb.querySelector("span").textContent = w.name;
      wb.dataset.tip = wb.title = `${w.name}: ${w.text} ${w.counter}`;
      wb.dataset.weather = w.key;
    }
    $("run-relics").innerHTML = r.taken.map((n, i) => (n && BOONS[i].key !== "purse"
      ? `<button type="button" class="relic" data-tip="${BOONS[i].name}: ${BOONS[i].text}" title="${BOONS[i].name}: ${BOONS[i].text}" aria-label="${BOONS[i].name}"><img src="${boonIcon(i)}" alt="">${n > 1 ? `<b>${n}</b>` : ""}</button>` : "")).join("");
  }

  const pick = $("boons");
  const open = live && hud.phase === 0 && r.offer.length > 0;
  const okey = open ? `${hud.wave}:${r.offer.join(",")}` : "";
  if (okey === shown) return;
  shown = okey;
  pick.hidden = !open;
  pick.classList.remove("chosen");
  if (!open) return;
  H.opened?.();
  openedAt = performance.now();
  pick.querySelector(".boon-row").innerHTML = r.offer.map((id, i) => {
    const o = offerInfo(id, r);
    return `<button type="button" class="boon boon-${o.kind}" data-i="${i}" style="--i:${i}" aria-label="${o.tag}: ${o.name}. ${o.text}">
      <span class="boon-art"><img src="${o.icon}" alt="" draggable="false"></span>
      <span class="boon-copy"><em>${o.tag}</em><strong>${o.name}</strong><span>${o.text}</span>${o.foot ? `<small>${o.foot}</small>` : ""}</span></button>`;
  }).join("");
}

// Only the tally outlives a run.
export function runRecord() {
  const best = { wave: 0, score: 0, runs: 0 };
  try { return { ...best, ...JSON.parse(localStorage.getItem("td.run.v1") || "{}") }; } catch { return best; }
}
export function recordRun(hud) {
  let best = runRecord();
  const record = hud.wave > best.wave;
  best = { wave: Math.max(best.wave, hud.wave), score: Math.max(best.score, hud.run.score), runs: best.runs + 1 };
  localStorage.setItem("td.run.v1", JSON.stringify(best));
  noteSaved();
  $("banner-title").textContent = `Fell on wave ${hud.wave}`;
  $("banner-tally").textContent = `Score ${hud.run.score}. ${record && best.runs > 1 ? "A new best!" : `Best: wave ${best.wave}.`}`;
  $("banner-tally").hidden = false;
  $("btn-again").hidden = false;
  $("btn-banner-maps").textContent = "Menu";
}
