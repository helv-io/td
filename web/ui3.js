// Interface of the battlefield: the tower dock, specialization choices,
// rally orders, wave preview and the compendium.
import { ROSTER_TOWERS, ROSTER_FOES, DAMAGE_NAMES } from "./roster.js";
import { TOWER_ART, ENEMY_ART, loadAtlas, towerIconUrl } from "./art3.js";
import { thumb } from "./rig3.js";
import { UPGRADES } from "./campdefs.js";
import { hasPerk, perkIndex } from "./progress3.js";

export const DOCK_ORDER = [0, 5, 1, 2, 6, 3, 4];
const BANNER = 4, BARRACKS = 5;
const pct = (v) => `${Math.round(v * 100)}%`;
const $ = (id) => document.getElementById(id);

let atlas = null;
export const ui3Ready = loadAtlas().then((a) => { atlas = a; }).catch(() => {});
const pic = (key, size) => (atlas ? thumb(atlas, key, size) : "");

export const towers3 = ROSTER_TOWERS.map((t) => ({ name: t.name, stats: t.role, range: t.tiers[0].range }));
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

// Stats of one tower level for menus.
export function towerFacts(kind, level) {
  const d = ROSTER_TOWERS[kind].tiers[level];
  const base = kind === BANNER ? [] : [`${hitText(d)} damage every ${d.cd}s`];
  const range = kind === BARRACKS ? ["3 soldiers"] : [`Range ${d.range}`, ...(d.air ? [] : ["Ground only"])];
  return [...base, ...range, ...traits(kind, d), ...(level ? [] : [`${d.cost} gold`])];
}

// The same changes quest_def in campaign.blood makes.
function armed3(kind, base, q) {
  if (!q) return base;
  const has = (k) => hasPerk(q, perkIndex[k]), d = { ...base };
  if (kind === 0 && has("twin")) d.volley = (d.volley || 1) + 1;
  if (kind === 1 && has("quake")) { d.shred = 0.3; d.slow = 0.25; }
  if (kind === 2 && has("snare") && !(d.slow >= 0.25)) d.slow = 0.25;
  if (kind === BARRACKS && has("bulwark")) d.hp = Math.round(d.hp * 1.5);
  if (kind === 6 && has("flak")) {
    d.air = true;
    for (const k of ["burn", "venom"]) if (d[k]) d[k] = Math.round(d[k] * 1.4);
  }
  return d;
}

export function stats3(sel, run) {
  const q = run?.quest;
  const d = armed3(sel.kind, ROSTER_TOWERS[sel.kind].tiers[sel.tier], q);
  const lines = [];
  if (sel.kind === BANNER) lines.push(...[traits(sel.kind, d).slice(0, 2).join(", "), traits(sel.kind, d).slice(2).join(", ")].filter(Boolean), `Range ${Math.round(sel.range)}`);
  else if (sel.kind === BARRACKS) lines.push(`${hasPerk(q, perkIndex.recruit) ? 4 : 3} soldiers, ${Math.round(sel.damage)} damage`, traits(sel.kind, d).join(", "));
  else {
    lines.push(`${hitText(d, sel.damage)} damage every ${sel.cooldown.toFixed(1)}s`, `Range ${Math.round(sel.range)}${d.air ? "" : ", ground only"}`);
    lines.push(traits(sel.kind, d).join(", "));
  }
  if (sel.off > 0) lines.push("Out of action");
  else if (sel.buff > 0) lines.push(`Banner +${pct(sel.buff)}`);
  if (q) {
    const perks = UPGRADES.filter((u, i) => u.tower === sel.kind && !u.branch && hasPerk(q, i)).map((u) => u.name);
    if (perks.length) lines.push(perks.join(", "));
    if (sel.tier === 2 && !run.specs) lines.push("Specializations are in the Armory");
    return lines.join("\n");
  }
  if (run && sel.tier === 2 && !run.specs) lines.push("Needs Royal Charter");
  if (run && sel.tier > 2 && sel.kind !== BANNER) lines.push(sel.rank ? `Veteran ${sel.rank}: +${sel.rank * 12}% power` : "Train for +12% power");
  return lines.join("\n");
}

// ---------- dock ----------
export function buildDock(bind) {
  for (const [host, attr] of [[$("dock"), "kind"], [$("sim-toggles"), "sim"]]) {
    for (const k of DOCK_ORDER) {
      const t = ROSTER_TOWERS[k], card = document.createElement("button");
      card.type = "button"; card.className = "btn btn-tower tower-card"; card.dataset[attr] = k;
      card.setAttribute("aria-label", t.name); card.title = `${t.name}: ${t.role}`;
      if (attr === "sim") card.setAttribute("aria-pressed", "false");
      card.innerHTML = `<span class="btn-frame"><img class="btn-icon" src="${towerIconUrl(k)}" alt="" draggable="false"></span><span class="btn-label">${t.name}</span>`
        + (attr === "kind" ? `<span class="btn-cost"><img src="/ui/v3/icon-coin.webp" alt=""><b>${t.tiers[0].cost}</b></span>` : "");
      host.insertBefore(card, host.querySelector("#btn-sim-clear"));
      bind(card, attr);
    }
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
  rally.title = "Move rally point";
  rally.querySelector(".btn-icon").src = "/ui/v3/icon-rally.webp";
  rally.querySelector(".btn-label").textContent = "Rally";
  $("btn-aim").after(rally);
  rally.onclick = handlers.rally;
}

export function paintInspect3(hud, armed, rallying) {
  const sel = hud.sel, fork = $("fork"), rally = $("btn-rally");
  $("btn-aim").hidden = sel.kind === BANNER || sel.kind === BARRACKS;
  rally.hidden = sel.kind !== BARRACKS;
  rally.classList.toggle("active", !!rallying);
  $("inspect").classList.toggle("rallying", !!rallying);
  const open = sel.tier === 2 && (sel.specA > 0 || sel.specB > 0);
  $("btn-upgrade").hidden = open;
  fork.hidden = !open;
  $("inspect").classList.toggle("forking", open);
  if (!open) { shownFork = ""; return; }
  const t = ROSTER_TOWERS[sel.kind], key = `${t.key}${sel.specA}:${sel.specB}`;
  fork.querySelectorAll(".fork-pick").forEach((btn, i) => {
    const cost = i ? sel.specB : sel.specA, isArmed = armed === `spec${i + 1}`;
    if (shownFork !== key || !btn.querySelector(".fork-art").getAttribute("src")) {
      btn.querySelector(".fork-art").src = pic(`${t.key}-${3 + i}`, 128);
      btn.querySelector("strong").textContent = t.specs[i].name;
      btn.querySelector(".btn-cost b").textContent = cost || "Locked";
      btn.querySelector(".btn-cost img").src = cost ? "/ui/v3/icon-coin.webp" : "/ui/v3/camp/lock.webp";
      btn.classList.toggle("shut", !cost);
      btn.setAttribute("aria-label", cost ? `${t.specs[i].name}, ${cost} gold. ${t.specs[i].blurb}` : `${t.specs[i].name}, locked. Unlock it in the Armory.`);
    }
    const blurb = !cost ? "Unlock in the Armory" : isArmed ? "Tap again to confirm" : t.specs[i].blurb;
    const el = btn.querySelector(".fork-blurb");
    if (el.textContent !== blurb) el.textContent = blurb;
    btn.classList.toggle("armed", isArmed);
    btn.classList.toggle("poor", cost > hud.gold);
  });
  if (atlas) shownFork = key;
}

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
  el.innerHTML = items.map(({ n, i }) => `<button type="button" class="foe-chip${ROSTER_FOES[i].boss ? " boss" : ""}" data-tip="${foeTip(i)}" title="${ROSTER_FOES[i].name}: ${ROSTER_FOES[i].counter}" aria-label="${n} ${ROSTER_FOES[i].name}. Counter: ${ROSTER_FOES[i].counter}"><img src="${pic(ENEMY_ART[i].key, 72)}" alt=""><b>${n}</b></button>`).join("")
    + (r?.caravan ? `<span class="foe-chip loot" title="Treasure caravan"><img src="${pic("caravan", 72)}" alt="Treasure caravan"></span>` : "")
    + (r?.elites ? `<span class="foe-chip elite" title="Elite foes"><img src="${pic("p-skull", 48)}" alt="Elites"><b>${r.elites} elite</b></span>` : "");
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
    b.setAttribute("aria-label", b.title);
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
