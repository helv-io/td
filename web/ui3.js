// Interface pieces that only exist on v3 battlefields: the seven tower dock,
// specialization choices, rally orders, wave preview and the compendium.
import { ROSTER_TOWERS, ROSTER_FOES, DAMAGE_NAMES } from "./roster.js";
import { TOWER_ART, ENEMY_ART, loadAtlas } from "./art3.js";
import { thumb } from "./rig3.js";

export const DOCK_ORDER = [0, 5, 1, 2, 6, 3, 4];
const BANNER = 4, BARRACKS = 5;
const pct = (v) => `${Math.round(v * 100)}%`;
const $ = (id) => document.getElementById(id);

let atlas = null;
export const ui3Ready = loadAtlas().then((a) => { atlas = a; }).catch(() => {});
const pic = (key, size) => (atlas ? thumb(atlas, key, size) : "");

export const towers3 = ROSTER_TOWERS.map((t) => ({ name: t.name, stats: t.role, range: t.tiers[0].range }));
export const foes3 = ROSTER_FOES.map((e) => ({ name: e.name, stats: e.threat }));
export const towerName = (kind, level) => (level > 2 ? ROSTER_TOWERS[kind].specs[level - 3].name : ROSTER_TOWERS[kind].name);

function hitText(d, dmg = d.dmg) {
  const n = Math.round(dmg);
  if (d.volley > 1) return `${d.volley} x ${n}`;
  if (d.burst > 1) return `${d.burst} x ${n}`;
  return `${n}`;
}

function traits(kind, d) {
  const out = [];
  if (kind === BANNER) {
    out.push(`+${pct(d.buff)} damage`, `+${pct(d.haste)} speed`);
    if (d.reach) out.push(`+${pct(d.reach)} range`);
    if (d.income) out.push(`+${d.income} gold per wave`);
    return out;
  }
  if (kind === BARRACKS) {
    out.push(`${d.hp} health`, `${pct(d.armor)} armor`);
    if (d.heal) out.push("Heals allies");
    if (d.cleave) out.push("Cleave");
    return out;
  }
  out.push(DAMAGE_NAMES[d.dtype]);
  if (d.splash) out.push("Splash");
  if (d.pierce) out.push(`Pierces ${pct(d.pierce)}`);
  if (d.slow) out.push(`${pct(d.slow)} slow`);
  if (d.freeze) out.push("Freeze");
  if (d.chain) out.push(`Chains ${d.chain}`);
  if (d.stun) out.push("Stun");
  if (d.slay > 1) out.push(`${d.slay}x vs bosses, flyers`);
  if (d.burn) out.push(`Burn ${d.burn}/s`);
  if (d.venom) out.push(`Poison ${d.venom}/s`);
  if (d.zone) out.push(d.zone === 1 ? "Burning ground" : "Plague cloud");
  if (d.shred) out.push(`-${pct(d.shred)} armor`);
  return out;
}

export function stats3(sel, run) {
  const d = ROSTER_TOWERS[sel.kind].tiers[sel.tier];
  const lines = [];
  if (sel.kind === BANNER) lines.push(...[traits(sel.kind, d).slice(0, 2).join(", "), traits(sel.kind, d).slice(2).join(", ")].filter(Boolean), `Range ${Math.round(sel.range)}`);
  else if (sel.kind === BARRACKS) lines.push(`3 soldiers, ${Math.round(sel.damage)} damage`, traits(sel.kind, d).join(", "));
  else {
    lines.push(`${hitText(d, sel.damage)} damage every ${sel.cooldown.toFixed(1)}s`, `Range ${Math.round(sel.range)}${d.air ? "" : ", ground only"}`);
    lines.push(traits(sel.kind, d).join(", "));
  }
  if (sel.off > 0) lines.push("Out of action");
  else if (sel.buff > 0) lines.push(`Banner +${pct(sel.buff)}`);
  if (run && sel.tier === 2 && !run.specs) lines.push("Needs Royal Charter");
  if (run && sel.tier > 2 && sel.kind !== BANNER) lines.push(sel.rank ? `Veteran ${sel.rank}: +${sel.rank * 12}% power` : "Train for +12% power");
  return lines.join("\n");
}

// ---------- dock ----------
export function buildDock(bind) {
  for (const [host, attr] of [[$("dock"), "kind"], [$("sim-toggles"), "sim"]]) {
    const proto = host.querySelector(".tower-card");
    for (let k = 5; k < ROSTER_TOWERS.length; k++) {
      const card = proto.cloneNode(true);
      card.dataset[attr] = k;
      card.classList.add("v3-only");
      card.querySelectorAll("img").forEach((i) => { i.draggable = false; });
      host.insertBefore(card, host.querySelector("#btn-sim-clear"));
      bind(card, attr);
    }
    host.querySelectorAll(".tower-card").forEach((c) => { c.style.setProperty("--order", DOCK_ORDER.indexOf(+c.dataset[attr])); });
  }
}

// ---------- inspect ----------
let onSpec = null, shownFork = "";
export function buildInspect(handlers) {
  onSpec = handlers.spec;
  const fork = document.createElement("div");
  fork.id = "fork";
  fork.hidden = true;
  fork.innerHTML = [1, 2].map((b) => `<button class="fork-pick" type="button" data-branch="${b}"><img class="fork-art" alt=""><span class="fork-copy"><strong></strong><span class="fork-blurb"></span></span><span class="btn-cost"><img src="/ui/v3/icon-coin.webp" alt=""><b></b></span></button>`).join("");
  $("inspect").append(fork);
  fork.querySelectorAll(".fork-pick").forEach((btn) => { btn.onclick = () => onSpec(+btn.dataset.branch); });
  const rally = $("btn-aim").cloneNode(true);
  rally.id = "btn-rally";
  rally.hidden = true;
  rally.setAttribute("aria-label", "Move rally point");
  rally.querySelector(".btn-icon").src = "/ui/v3/icon-rally.webp";
  rally.querySelector(".btn-icon").removeAttribute("data-icon");
  rally.querySelector(".btn-label").textContent = "Rally";
  $("btn-aim").after(rally);
  rally.onclick = handlers.rally;
}

export function paintInspect3(hud, armed, rallying) {
  const sel = hud.sel, fork = $("fork"), rally = $("btn-rally");
  const on = !!hud.v3;
  $("btn-aim").hidden = on && (sel.kind === BANNER || sel.kind === BARRACKS);
  rally.hidden = !(on && sel.kind === BARRACKS);
  rally.classList.toggle("active", !!rallying);
  $("inspect").classList.toggle("rallying", on && !!rallying);
  const open = on && sel.tier === 2 && sel.specA > 0;
  $("btn-upgrade").hidden = open;
  fork.hidden = !open;
  $("inspect").classList.toggle("forking", open);
  if (!open) { shownFork = ""; return; }
  const t = ROSTER_TOWERS[sel.kind];
  fork.querySelectorAll(".fork-pick").forEach((btn, i) => {
    const cost = i ? sel.specB : sel.specA, isArmed = armed === `spec${i + 1}`;
    if (shownFork !== `${t.key}${sel.specA}` || !btn.querySelector(".fork-art").getAttribute("src")) {
      btn.querySelector(".fork-art").src = pic(`${t.key}-${3 + i}`, 128);
      btn.querySelector("strong").textContent = t.specs[i].name;
      btn.querySelector(".btn-cost b").textContent = cost;
      btn.setAttribute("aria-label", `${t.specs[i].name}, ${cost} gold. ${t.specs[i].blurb}`);
    }
    const blurb = isArmed ? "Tap again to confirm" : t.specs[i].blurb;
    const el = btn.querySelector(".fork-blurb");
    if (el.textContent !== blurb) el.textContent = blurb;
    btn.classList.toggle("armed", isArmed);
    btn.classList.toggle("poor", cost > hud.gold);
  });
  if (atlas) shownFork = `${t.key}${sel.specA}`;
}

// ---------- wave preview ----------
let shownPreview = "";
export function paintPreview3(el, hud) {
  const r = hud.run;
  const key = hud.waveActive ? "" : `${hud.map}:${hud.wave}:${hud.preview.join(",")}:${!!atlas}:${r ? r.elites + "" + r.caravan : ""}`;
  el.hidden = hud.waveActive || !hud.preview.some(Boolean);
  if (key === shownPreview) return;
  shownPreview = key;
  if (!key) return;
  const items = hud.preview.map((n, i) => ({ n, i })).filter((o) => o.n).sort((a, b) => ROSTER_FOES[b.i].hp - ROSTER_FOES[a.i].hp);
  el.innerHTML = items.map(({ n, i }) => `<span class="foe-chip${ROSTER_FOES[i].boss ? " boss" : ""}" title="${ROSTER_FOES[i].name}: ${ROSTER_FOES[i].counter}"><img src="${pic(ENEMY_ART[i].key, 72)}" alt="${ROSTER_FOES[i].name}"><b>${n}</b></span>`).join("")
    + (r?.caravan ? `<span class="foe-chip loot" title="Treasure caravan"><img src="${pic("caravan", 72)}" alt="Treasure caravan"></span>` : "")
    + (r?.elites ? `<span class="foe-chip elite" title="Elite foes"><img src="${pic("p-skull", 48)}" alt="Elites"><b>${r.elites} elite</b></span>` : "");
  el.setAttribute("aria-label", `Next wave: ${items.map(({ n, i }) => `${n} ${ROSTER_FOES[i].name}`).join(", ")}`);
}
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
  return out;
}

export function fillBook3(root, show) {
  const panel = $("compendium").querySelector(".panel");
  let info = $("book-info");
  if (!info) { info = document.createElement("div"); info.id = "book-info"; $("portrait").after(info); }
  info.hidden = false;
  panel.classList.add("book3");
  const entry = (enemy, i, name, key) => `<button class="entry" type="button" data-kind="${i}" data-enemy="${enemy ? 1 : 0}" aria-label="${name}" title="${name}"><img src="${pic(key, 112)}" alt=""><strong>${name}</strong></button>`;
  root.innerHTML = `<h2>Towers</h2>${DOCK_ORDER.map((i) => entry(false, i, ROSTER_TOWERS[i].name, `${TOWER_ART[i].key}-2`)).join("")}
    <h2>Monsters</h2>${[0, 6, 1, 2, 3, 7, 4, 11, 10, 8, 12, 9, 5].map((i) => entry(true, i, ROSTER_FOES[i].name, ENEMY_ART[i].key)).join("")}`;
  const facts = (list) => `<ul>${list.map((f) => `<li>${f}</li>`).join("")}</ul>`;
  const towerPage = (i, level) => {
    const t = ROSTER_TOWERS[i], d = t.tiers[level];
    const base = i === BANNER ? [] : [`${hitText(d)} damage every ${d.cd}s`];
    const range = i === BARRACKS ? ["3 soldiers"] : [`Range ${d.range}`, ...(d.air ? [] : ["Ground only"])];
    info.innerHTML = `<h3>${towerName(i, level)}</h3><p>${level > 2 ? t.specs[level - 3].blurb : `Tier ${level + 1}. ${t.role}`}</p>${facts([...base, ...range, ...traits(i, d), level ? `Upgrade ${d.cost} gold` : `${d.cost} gold`])}
      <div class="book-levels">${[0, 1, 2, 3, 4].map((l) => `<button type="button" data-level="${l}" class="${l === level ? "on" : ""}${l > 2 ? " spec" : ""}" aria-label="${l > 2 ? t.specs[l - 3].name : `Tier ${l + 1}`}" title="${l > 2 ? t.specs[l - 3].name : `Tier ${l + 1}`}"><img src="${pic(`${t.key}-${l}`, 96)}" alt=""></button>`).join("")}</div>`;
    info.querySelectorAll("[data-level]").forEach((b) => { b.onclick = () => towerPage(i, +b.dataset.level); });
    show(i, false, level);
  };
  const foePage = (i) => {
    const e = ROSTER_FOES[i];
    info.innerHTML = `<h3>${e.name}</h3><p>${e.threat}</p>${facts(foeFacts(e))}<p class="counter"><b>Counter</b> ${e.counter}</p>`;
    show(i, true, 0);
  };
  root.querySelectorAll(".entry").forEach((btn) => {
    btn.onclick = () => {
      root.querySelectorAll(".entry.on").forEach((b) => b.classList.remove("on"));
      btn.classList.add("on");
      if (btn.dataset.enemy === "1") foePage(+btn.dataset.kind); else towerPage(+btn.dataset.kind, 0);
    };
  });
  root.querySelector(".entry").click();
}

export function clearBook3() {
  const info = $("book-info");
  if (info) info.hidden = true;
  $("compendium").querySelector(".panel").classList.remove("book3");
}
