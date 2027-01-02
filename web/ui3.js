// Interface of the battlefield: the tower dock, wave preview and the
// compendium. The tower panel lives in panel3.js.
import { ROSTER_TOWERS, ROSTER_FOES } from "./roster.js";
import { TOWER_ART, ENEMY_ART, loadAtlas, towerIconUrl } from "./art3.js";
import { thumb } from "./rig3.js";
import { BANNER, BARRACKS, towerName, hitText, traits } from "./stats3.js";
import { buildPanel } from "./panel3.js";

export const DOCK_ORDER = [0, 5, 1, 2, 6, 3, 4];
const pct = (v) => `${Math.round(v * 100)}%`;
const $ = (id) => document.getElementById(id);

let atlas = null;
export const ui3Ready = loadAtlas().then((a) => { atlas = a; }).catch(() => {});
const pic = (key, size) => (atlas ? thumb(atlas, key, size) : "");

export const towers3 = ROSTER_TOWERS.map((t) => ({ name: t.name, stats: t.role, range: t.tiers[0].range }));
export { towerName };
export const towerPic = (kind, level, size = 96) => pic(`${TOWER_ART[kind].key}-${level}`, size) || towerIconUrl(kind);

// Stats of one tower level for menus.
export function towerFacts(kind, level) {
  const d = ROSTER_TOWERS[kind].tiers[level];
  const base = kind === BANNER ? [] : [`${hitText(d)} damage every ${d.cd}s`];
  const range = kind === BARRACKS ? ["3 soldiers"] : [`Range ${d.range}`, ...(d.air ? [] : ["Ground only"])];
  return [...base, ...range, ...traits(kind, d), ...(level ? [] : [`${d.cost} gold`])];
}

// ---------- dock ----------
export function buildDock(bind) {
  for (const [host, attr] of [[$("dock"), "kind"], [$("sim-toggles"), "sim"]]) {
    for (const k of DOCK_ORDER) {
      const t = ROSTER_TOWERS[k], card = document.createElement("button");
      card.type = "button"; card.className = "btn btn-tower tower-card"; card.dataset[attr] = k;
      card.setAttribute("aria-label", t.name); card.setAttribute("aria-description", t.role); card.dataset.hint = `${t.name}: ${t.role}`;
      if (attr === "sim") card.setAttribute("aria-pressed", "false");
      card.innerHTML = `<span class="btn-frame"><img class="btn-icon" src="${towerIconUrl(k)}" alt="" draggable="false"></span><span class="btn-label">${t.name}</span>`
        + (attr === "kind" ? `<span class="btn-cost"><img src="/ui/v3/icon-coin.webp" alt=""><b>${t.tiers[0].cost}</b></span>` : "");
      host.insertBefore(card, host.querySelector("#btn-sim-clear"));
      bind(card, attr);
    }
  }
}

// ---------- inspect ----------
export const buildInspect = (handlers) => buildPanel({ ...handlers, pic: towerPic });

// ---------- wave preview ----------
let shownPreview = "";
export function paintPreview3(el, hud) {
  const r = hud.run;
  const key = hud.waveActive ? "" : `${hud.map}:${hud.wave}:${hud.preview.join(",")}:${!!atlas}:${r ? r.elites + "" + r.caravan : ""}`;
  el.hidden = hud.waveActive || hud.phase !== 0 || !hud.preview.some(Boolean);
  if (key === shownPreview) return;
  shownPreview = key;
  if (!key) return;
  const items = hud.preview.map((n, i) => ({ n, i })).filter((o) => o.n).sort((a, b) => ROSTER_FOES[b.i].hp - ROSTER_FOES[a.i].hp);
  el.innerHTML = items.map(({ n, i }) => `<button type="button" class="foe-chip${ROSTER_FOES[i].boss ? " boss" : ""}" data-tip="${foeTip(i)}" data-hint="${ROSTER_FOES[i].name}: ${ROSTER_FOES[i].counter}" aria-label="${n} ${ROSTER_FOES[i].name}. Counter: ${ROSTER_FOES[i].counter}"><img src="${pic(ENEMY_ART[i].key, 72)}" alt=""><b>${n}</b></button>`).join("")
    + (r?.caravan ? `<span class="foe-chip loot" data-hint="Treasure caravan"><img src="${pic("caravan", 72)}" alt="Treasure caravan"></span>` : "")
    + (r?.elites ? `<span class="foe-chip elite" data-hint="Elite foes"><img src="${pic("p-skull", 48)}" alt="Elites"><b>${r.elites} elite</b></span>` : "");
  el.setAttribute("aria-label", `Next wave: ${items.map(({ n, i }) => `${n} ${ROSTER_FOES[i].name}`).join(", ")}`);
}
export const foeTip = (i) => `${ROSTER_FOES[i].name}: ${ROSTER_FOES[i].threat} Counter: ${ROSTER_FOES[i].counter}`;
export function resetPreview3(el) { shownPreview = ""; el.removeAttribute("aria-label"); }

// ---------- compendium ----------
function foeFacts(e) {
  const out = [`${e.hp} health`, e.speed >= 80 ? "Very fast" : e.speed >= 48 ? "Fast" : e.speed >= 32 ? "Steady" : "Slow"];
  if (e.fly) out.push("Flying");
  if (e.armor) out.push(`${pct(e.armor)} armor`);
  if (e.resist) out.push(`${pct(e.resist)} magic resist`);
  if (e.fire > 1) out.push("Weak to fire");
  if (e.fire < 1) out.push("Resists fire");
  if (e.venom === 0) out.push("Immune to poison");
  if (e.atk) out.push(`${e.atk} attack`);
  out.push(`${e.gold} gold bounty`, `Costs ${e.leak} ${e.leak === 1 ? "life" : "lives"}`);
  return out;
}

// `marks`, when given, says which entries the campaign holds locked or new.
// Returns a function that steps through the entries.
let lastEntry = "";
export function fillBook3(root, show, marks = null, turn = () => {}, lore = () => "") {
  const panel = $("compendium"), info = $("book-info"), levels = $("stage-levels");
  const lock = '<img class="book-lock" src="/ui/v3/camp/lock.webp" alt="">';
  const markOf = (enemy, i) => (marks ? (enemy ? marks.foe(i) : marks.tower(i)) : {});
  const entry = (enemy, i, name, key) => {
    const m = markOf(enemy, i);
    return `<button class="entry${m.locked ? " shut" : ""}" type="button" data-kind="${i}" data-enemy="${enemy ? 1 : 0}" aria-label="${name}${m.locked ? ", locked" : ""}${m.fresh ? ", new" : ""}" title="${name}"><img src="${pic(key, 112)}" alt=""><strong>${name}</strong>${m.locked ? lock : ""}${m.fresh ? '<em class="book-new">New</em>' : ""}</button>`;
  };
  root.innerHTML = `<h2>Towers</h2>${DOCK_ORDER.map((i) => entry(false, i, ROSTER_TOWERS[i].name, `${TOWER_ART[i].key}-2`)).join("")}
    <h2>Monsters</h2>${[0, 6, 1, 2, 3, 7, 4, 11, 10, 8, 12, 9, 5].map((i) => entry(true, i, ROSTER_FOES[i].name, ENEMY_ART[i].key)).join("")}`;
  const facts = (list) => `<ul>${list.map((f) => `<li>${f}</li>`).join("")}</ul>`;
  const refresh = (enemy, i) => {
    if (markOf(enemy, i).fresh) return;
    const b = root.querySelector(`.entry[data-kind="${i}"][data-enemy="${enemy ? 1 : 0}"]`);
    b.querySelector(".book-new")?.remove();
    b.setAttribute("aria-label", b.dataset.hint || b.title);
  };
  const towerPage = (i, level) => {
    const t = ROSTER_TOWERS[i], d = t.tiers[level];
    const base = i === BANNER ? [] : [`${hitText(d)} damage every ${d.cd}s`];
    const range = i === BARRACKS ? ["3 soldiers"] : [`Range ${d.range}`, ...(d.air ? [] : ["Ground only"])];
    let held = "", perks = "";
    const specMark = (l) => (marks && l > 2 ? marks.spec(i, l - 2) : {});
    if (marks) {
      marks.seen("tower", i, level > 2 ? level - 2 : 0);
      marks.seen("tower", i, 0);
      refresh(false, i);
      const why = marks.tower(i).locked || specMark(level).locked;
      if (why) held = `<p class="book-held">${lock}${why}</p>`;
      const own = marks.perks(i);
      if (own.length) perks = `<p class="book-perks"><b>Perks</b> ${own.join(", ")}</p>`;
    }
    panel.classList.toggle("shut", !!held);
    info.innerHTML = `<h3>${towerName(i, level)}</h3>${held}<p>${level > 2 ? t.specs[level - 3].blurb : `Tier ${level + 1}. ${t.role}`}</p>${facts([...base, ...range, ...traits(i, d), level ? `Upgrade ${d.cost} gold` : `${d.cost} gold`])}${perks}`;
    const focused = levels.contains(document.activeElement);
    levels.innerHTML = `${[0, 1, 2, 3, 4].map((l) => `<button type="button" data-level="${l}" class="${l === level ? "on" : ""}${l > 2 ? " spec" : ""}${specMark(l).locked ? " shut" : ""}${specMark(l).fresh ? " fresh" : ""}" aria-label="${l > 2 ? t.specs[l - 3].name : `Tier ${l + 1}`}${specMark(l).locked ? ", locked" : ""}" title="${l > 2 ? t.specs[l - 3].name : `Tier ${l + 1}`}"><img src="${pic(`${t.key}-${l}`, 96)}" alt="">${specMark(l).locked ? lock : ""}</button>`).join("")}`;
    levels.querySelectorAll("[data-level]").forEach((b) => { b.onclick = () => { turn(); towerPage(i, +b.dataset.level); }; });
    if (focused) levels.querySelector(".on")?.focus({ preventScroll: true });
    show(i, false, level, towerName(i, level));
  };
  const foePage = (i) => {
    const e = ROSTER_FOES[i];
    if (marks) { marks.seen("foe", i); refresh(true, i); }
    panel.classList.remove("shut");
    const tale = lore(i);
    info.innerHTML = `<h3>${e.name}</h3><p>${e.threat}</p>${facts(foeFacts(e))}<p class="counter"><b>Counter</b> ${e.counter}</p>${tale ? `<p class="book-lore">${tale}</p>` : ""}`;
    show(i, true, 0, e.name);
  };
  const all = [...root.querySelectorAll(".entry")], idOf = (b) => `${b.dataset.enemy}:${b.dataset.kind}`;
  all.forEach((btn) => {
    btn.onclick = (ev) => {
      if (ev.isTrusted) turn();
      root.querySelectorAll(".entry.on").forEach((b) => { b.classList.remove("on"); b.removeAttribute("aria-current"); });
      btn.classList.add("on"); btn.setAttribute("aria-current", "true");
      lastEntry = idOf(btn);
      // keep the chosen entry in sight within its own strip
      const r = btn.getBoundingClientRect(), o = root.getBoundingClientRect();
      if (r.left < o.left || r.right > o.right) root.scrollLeft += r.left - o.left - (o.width - r.width) / 2;
      if (r.top < o.top || r.bottom > o.bottom) root.scrollTop += r.top - o.top - (o.height - r.height) / 2;
      if (btn.dataset.enemy === "1") foePage(+btn.dataset.kind); else towerPage(+btn.dataset.kind, 0);
    };
  });
  (root.querySelector(".entry:has(.book-new)") || all.find((b) => idOf(b) === lastEntry) || all[0]).click();
  return (d) => {
    const i = all.findIndex((b) => b.classList.contains("on"));
    turn();
    all[(i + d + all.length) % all.length].click();
  };
}
