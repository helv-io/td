// The host: loads the simulation, runs the frame loop, and ties the
// battlefield, the HUD, the menus and sound together.
import { Board } from "./board.js";
import { Previews } from "./preview3.js";
import { ROSTER_FOES, ROSTER_TOWERS } from "./roster.js";
import { newWorld, readWorld, newHud, readHud, ACT, SFX, FOE, ABILITY, GEN_MAP, QUEST_MAP } from "./wire3.js";
import * as camp from "./camp3.js";
import { VERSION, MAPS, DEEDS, deedDone, quickStars, starsFor, QUALITIES } from "./menu3.js";
import { noteSaved } from "./progress3.js";
import { startSync, setting, setSetting } from "./sync3.js";
import { runFromQuery, newSeed, runUrl, locked, buildRunUi, resetRunUi, hideRunUi, runCue, nextCue, paintRunUi, recordRun } from "./run3.js";
import { ui3Ready, towers3 as TOWERS, DOCK_ORDER, towerName, stats3, buildDock, buildInspect, paintInspect3, paintPreview3, resetPreview3, foeTip, fillBook3 } from "./ui3.js";
import * as audio from "./audio3.js";
import { BattleEar, cueOf, ambienceOf, REGION_CUES } from "./sound3.js";
import { watchSplash, splashHolds, clearSplash } from "./splash3.js";

const $ = (id) => document.getElementById(id);
const query = new URLSearchParams(location.search);
const DEBUG = query.has("debug");
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const coarse = matchMedia("(pointer: coarse)").matches;
const DIFFS = ["Easy", "Normal", "Hard"];
const MODES = ["First", "Last", "Strong", "Close", "Weak"];

// ---------- storage ----------
const stored = (k) => { try { return localStorage.getItem(k); } catch { return null; } };
const store = (k, v) => { try { localStorage.setItem(k, v); } catch { /* storage is full or blocked */ } };
function loadJSON(key, fallback) {
  try { return JSON.parse(stored(key)) ?? fallback; } catch { return fallback; }
}

// ---------- dom helpers ----------
function text(el, v) { v = String(v); if (el.textContent !== v) el.textContent = v; }
function attr(el, k, v) { if (el.getAttribute(k) !== v) el.setAttribute(k, v); }
const label = (btn) => btn.querySelector(".btn-label");
const price = (btn) => btn.querySelector(".btn-cost b");

// ---------- sound ----------
const ear = new BattleEar();
const levels = { music: setting("music"), effects: setting("effects") };
const sfx = (name, o) => audio.sfx(name, o);
function applyVolume() {
  audio.setVolume({ on: setting("sound"), music: levels.music / 100, effects: levels.effects / 100 });
}
function hear(name, x, y, delay = 0) {
  const at = x == null ? null : board.hear(x, y);
  audio.sfx(name, { pan: at?.pan || 0, vol: at?.vol ?? 1, delay });
}

// ---------- simulation ----------
const canvas = $("view");
const board = new Board(canvas);
let wasm, handle = 0n, running = false, last = 0;
let world = null, builtMap = -1, ended = false, battle = null;
const worldScratch = newWorld(), hudScratch = newHud();
let finale = null, lastLives = null, lastGold = null, lastWave = 0;
const seen = loadJSON("td.compendium.v3", { towers: [], enemies: [] });
seen.towers ||= []; seen.enemies ||= [];

let wasmLoaded;
const wasmReady = new Promise((r) => { wasmLoaded = r; });
async function loadWasm() {
  const buf = await (await fetch("/td.wasm")).arrayBuffer();
  const { instance } = await WebAssembly.instantiate(buf, {});
  wasm = instance.exports;
  if (wasm.__wasm_call_ctors) wasm.__wasm_call_ctors();
}

const bufs = { world: { ptr: 0, cap: 0, view: null }, hud: { ptr: 0, cap: 0, view: null }, sfx: { ptr: 0, cap: 0, view: null } };
function copyOut(lenFn, copyFn, kind) {
  const len = lenFn(handle);
  if (!len) return new Uint8Array();
  const b = bufs[kind];
  if (!b.ptr || b.cap < len) {
    if (b.ptr) wasm.blood_free(b.ptr, b.cap);
    b.cap = Math.max(len, 4096);
    b.ptr = wasm.blood_alloc(b.cap, 16) >>> 0;
  }
  const n = copyFn(handle, b.ptr, len);
  if (!b.view || b.view.buffer !== wasm.memory.buffer || b.view.byteOffset !== b.ptr || b.view.byteLength !== n) b.view = new Uint8Array(wasm.memory.buffer, b.ptr, n);
  return b.view;
}

function parseWorld() {
  const w = readWorld(copyOut(wasm.td_world_len, wasm.td_world_copy, "world"), worldScratch);
  if (!w) return null;
  let dirty = false;
  for (const e of w.enemies) {
    const met = camp.inQuest() && camp.meetFoe(e.kind);
    if (met && e.kind !== 0) debuts.push(e.kind);
    if (e.kind < ROSTER_FOES.length && !seen.enemies.includes(e.kind)) {
      seen.enemies.push(e.kind); dirty = true;
      if (e.kind !== 0 && !camp.inQuest()) debuts.push(e.kind);
    }
  }
  for (const t of w.towers) if (!seen.towers.includes(t.kind)) { seen.towers.push(t.kind); dirty = true; }
  if (dirty) {
    store("td.compendium.v3", JSON.stringify(seen));
    noteSaved();
    if (seen.towers.length >= ROSTER_TOWERS.length && seen.enemies.length >= ROSTER_FOES.length) unlockAch("book");
  }
  return w;
}
function parseHud() {
  const bytes = copyOut(wasm.td_hud_len, wasm.td_hud_copy, "hud");
  return bytes.length < 16 ? null : readHud(bytes, hudScratch);
}
const act = (a, v = 0) => { if (handle) wasm.td_action(handle, a, v); };
const point = (x, y, k = 0) => { if (handle) wasm.td_pointer(handle, x, y, k); };
const pointCell = (col, row, k = 0) => point((col + 0.5) * 64, (row + 0.5) * 64, k);
function takeCues() {
  const cues = [...copyOut(wasm.td_sfx_len, wasm.td_sfx_copy, "sfx")].map((id) => SFX[id]);
  if (cues.length) wasm.td_sfx_clear(handle);
  return cues;
}
// Holds or releases the clock.
function hold(on) {
  const hud = parseHud();
  if (!hud || !!hud.paused === on) return false;
  act(7);
  return true;
}

// ---------- hud ----------
function bump(el, cls) { el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls); }

function refreshHud() {
  if (!wasm || !handle) return null;
  const hud = parseHud();
  if (!hud) return null;
  const gold = $("gold"), lives = $("lives");
  text(gold, hud.gold); text(lives, hud.lives);
  if (lastLives != null && hud.lives < lastLives) {
    bump($("hurt"), "on"); bump(lives.parentNode, "hit");
    buzz(30);
  } else if (lastLives != null && hud.lives > lastLives) bump(lives.parentNode, "gain");
  lastLives = hud.lives;
  lives.parentNode.classList.toggle("low", hud.lives > 0 && hud.lives <= Math.max(3, hud.maxLives * 0.25));
  if (lastGold != null && hud.gold - lastGold >= 20) bump(gold.parentNode, "gain");
  lastGold = hud.gold;
  text($("wave"), hud.maxWave ? `${hud.wave}/${hud.maxWave}` : `${hud.wave}`);
  if (hud.wave !== lastWave) { if (hud.wave > lastWave) bump($("wave").parentNode, "gain"); lastWave = hud.wave; }
  watchSplash(hud, sfx);
  if (!hud.maxWave && hud.wave >= 25) unlockAch("endless");

  text(label($("btn-speed")), `${hud.speed || 1}x`);
  attr($("btn-speed"), "aria-label", `Speed ${hud.speed || 1}x`);
  const pauseBtn = $("btn-pause"), paused = !!hud.paused;
  text(label(pauseBtn), paused ? "Play" : "Pause");
  attr(pauseBtn, "aria-label", paused ? "Play" : "Pause");
  attr(pauseBtn.querySelector(".btn-icon"), "src", `/ui/v3/icon-${paused ? "play" : "pause"}.webp`);
  pauseBtn.classList.toggle("active", paused);
  $("paused").hidden = !paused || camp.inDialog() || !$("compendium").hidden;

  board.setShake(shakeAllowed() ? hud.shake : 0);
  board.setHud(hud);
  if (DEBUG) { $("fps").hidden = false; text($("fps"), `${board.fps.toFixed(0)} fps · ${window.__draws || 0} draws`); }

  paintPreview3($("preview"), hud);
  paintWave(hud);
  camp.hideIntro(hud);
  announce();
  paintRunUi(hud, running);
  for (const btn of $("dock").children) {
    const i = +btn.dataset.kind;
    btn.hidden = locked(hud, i);
    btn.classList.toggle("active", hud.selectedKind === i);
    text(price(btn), hud.costs[i]);
    btn.classList.toggle("poor", hud.costs[i] > hud.gold);
  }
  if (hud.quest) camp.paintSpells(hud, world?.ward || 0);
  else {
    $("btn-meteor").classList.toggle("poor", hud.gold < 45);
    $("btn-guard").classList.toggle("poor", hud.gold < 35 || world?.ward > 0);
  }
  paintInspect(hud);
  board.setBuildGrid(hud.selectedKind >= 0 || !!ghost);

  if ((hud.phase === 1 || hud.phase === 2) && !ended) {
    // let the last blow be seen before the tally covers it
    running = false;
    finale ??= performance.now() + (board.finale() || 0) * 1000;
    if (performance.now() >= finale) endBattle(hud);
  }
  if (running && world) {
    const quiet = camp.inDialog() || !$("compendium").hidden || !$("boons").hidden;
    audio.music(cueOf(hud), quiet ? 0.6 : paused ? 0.75 : 1);
    audio.ambience(ambienceOf(hud, world.layout), hud.waveActive ? 0.55 : 1);
  }
  return hud;
}

// Between waves the horn shows the gold an early call pays and the time left.
function paintWave(hud) {
  const btn = $("btn-wave"), ready = !hud.waveActive && hud.phase === 0;
  const bonus = ready && hud.wave > 0 && hud.countdown > 0.5 ? Math.floor(hud.countdown * 2) : 0;
  btn.classList.toggle("ready", ready);
  btn.classList.toggle("timing", bonus > 0);
  const cost = btn.querySelector(".btn-cost");
  cost.hidden = !bonus;
  if (bonus) {
    text(price(btn), `+${bonus}`);
    btn.style.setProperty("--cd", (hud.countdown / 14).toFixed(3));
  }
  attr(btn, "aria-label", !ready ? "Wave underway" : bonus ? `Call the next wave early for ${bonus} gold` : "Call the next wave");
}

let lastSelected = -1, lastInspectHud = null, shownTier = "";
function paintInspect(hud) {
  const sheet = $("inspect");
  if (!hud.hasSel || hud.phase !== 0) {
    sheet.hidden = true;
    lastInspectHud = null; lastSelected = -1; armed = null;
    endRally();
    if (!ghost && !pendingPlot) board.clearMarks();
    return;
  }
  sheet.hidden = false;
  const sel = hud.sel, tower = world?.towers.find((t) => t.id === hud.selectedTower);
  if (tower) {
    const rangeKey = `${tower.col},${tower.row},${sel.range}`;
    if (!ghost && board.rangeKey !== rangeKey) { board.showRange(tower.col, tower.row, sel.range); board.rangeKey = rangeKey; }
  }
  if (hud.selectedTower !== lastSelected) { lastSelected = hud.selectedTower; armed = null; endRally(); }
  text($("inspect-name"), towerName(sel.kind, sel.tier));
  if (shownTier !== `${sel.tier}`) {
    shownTier = `${sel.tier}`;
    $("inspect-tier").setAttribute("aria-label", `Tier ${Math.min(4, sel.tier + 1)}`);
    $("inspect-tier").innerHTML = [0, 1, 2, 3].map((i) => `<i class="${i <= sel.tier ? "on" : ""}${i === 3 ? " spec" : ""}"></i>`).join("");
  }
  paintInspect3(hud, armed, rallying);
  text($("inspect-stats"), stats3(sel, hud.run));
  const aim = $("btn-aim"), mode = MODES[sel.mode] || "First";
  text(label(aim), mode);
  attr(aim, "aria-label", `Target: ${mode}`); attr(aim, "title", `Target: ${mode}`);

  const up = $("btn-upgrade"), sell = $("btn-sell");
  const maxed = !sel.upgrade;
  if (maxed && armed === "upgrade") armed = null;
  if (sel.tier !== 2 && armed?.startsWith("spec")) armed = null;
  up.classList.toggle("locked", maxed);
  up.classList.toggle("poor", sel.upgrade > hud.gold && !maxed);
  up.classList.toggle("active", armed === "upgrade");
  sell.classList.toggle("active", armed === "sell");
  up.querySelector(".btn-cost").hidden = maxed;
  text(price(up), maxed ? "" : sel.upgrade);
  text(price(sell), sel.sell);
  const upText = maxed ? (hud.run && sel.tier === 2 ? "Locked" : "Max") : armed === "upgrade" ? "Confirm" : hud.run && sel.tier > 2 ? "Train" : "Upgrade";
  text(label(up), upText); attr(up, "aria-label", maxed ? upText : `${upText} for ${sel.upgrade} gold`);
  const sellText = armed === "sell" ? "Confirm" : "Sell";
  text(label(sell), sellText); attr(sell, "aria-label", `${sellText} for ${sel.sell} gold`);
  lastInspectHud = hud;
  placeInspect(hud);
}

const debuts = [];
let bossCue = "";
function announce() {
  if (!running) return;
  const boss = world?.enemies.find((e) => ROSTER_FOES[e.kind]?.boss && e.state === FOE.WINDUP);
  const cue = boss ? `${boss.uid}:${boss.ability}` : "";
  if (cue && cue !== bossCue) {
    showToast({ [ABILITY.ROAR]: "The dragon draws breath to roar. Strike it with Meteor!", [ABILITY.BREATH]: "The dragon eyes a tower. Meteor or Guard!", [ABILITY.RAGE]: "The dragon is enraged!" }[boss.ability] || "", 2600, "warn");
  }
  bossCue = cue;
  if (!$("boons").hidden || !$("toast").hidden || !$("quest-intro").hidden || splashHolds()) return;
  const next = nextCue();
  if (next) showToast(next, 4200);
  else if (debuts.length) showToast(foeTip(debuts.shift()), 4200);
}

// ---------- frame loop ----------
const SIM_STEP = 1 / 60;
let simAccum = 0;
const prevEnemy = [];
function snapshotEnemies(w) {
  if (!w) return;
  prevEnemy.length = w.enemies.length;
  for (let i = 0; i < w.enemies.length; i++) {
    const e = w.enemies[i];
    Object.assign((prevEnemy[i] ||= {}), { id: e.id, x: e.x, y: e.y });
  }
}
function lerpWorld(w, t) {
  for (let i = 0; i < w.enemies.length; i++) {
    const dst = w.enemies[i], src = prevEnemy[i];
    if (!src || src.id !== dst.id) { dst.rx = dst.x; dst.ry = dst.y; continue; }
    dst.rx = src.x + (dst.x - src.x) * t;
    dst.ry = src.y + (dst.y - src.y) * t;
  }
  return w;
}
const nextPaint = () => new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)));

async function buildField(w) {
  builtMap = w.map;
  const layout = w.layout, veil = $("loading");
  // the veil shows only when building takes a moment
  canvas.style.visibility = "hidden";
  const timer = setTimeout(() => { veil.hidden = false; }, 250);
  if (layout.gen) { veil.hidden = false; await nextPaint(); }
  try { await board.buildMap(w.map, layout); } catch (err) { fatal(err); throw err; } finally { clearTimeout(timer); veil.hidden = true; canvas.style.visibility = ""; }
  last = performance.now();
  const hud = parseHud();
  if (camp.inQuest()) {
    camp.questBegins(hud);
    board.setHud(hud);
    board.snapDusk();
  } else if (battle.run) camp.showIntro(`Endless run, ${DIFFS[hud.diff]}`, `Seed ${layout.seed}`, "Hold as long as you can.");
  else camp.showIntro(`Quick Play, ${DIFFS[hud.diff]}`, MAPS[hud.map], hud.maxWave ? `${hud.maxWave} waves. ${hud.lives} lives.` : `Endless waves. ${hud.lives} lives.`);
}

// A falling meteor. The simulation has already struck; its outcome is kept
// from the screen, the HUD and the speakers until the rock lands.
let omen = null;
function castMeteor(x, z) {
  if (omen) landMeteor();
  const before = world?.events.length ? world.events[world.events.length - 1].seq : 0;
  point(x * 64, z * 64);
  act(12);
  omen = { seq: before, events: [], cues: takeCues() };
  keepEvents(parseWorld());
  board.meteor(x, z);
  sfx("meteor_call");
  if (!calm.matches) sfx("meteor_fall");
}
function keepEvents(w) {
  for (const e of w?.events || []) if (e.seq > omen.seq) { omen.events.push({ ...e }); omen.seq = e.seq; }
}
function landMeteor() {
  if (!omen) return;
  const w = parseWorld();
  keepEvents(w);
  const { events, cues } = omen;
  omen = null;
  board.impactMeteor();
  buzz(40);
  if (!w) return;
  world = w;
  const live = w.events;
  w.events = events.length ? events : live;
  board.sync(lerpWorld(w, 1), 0);
  const hud = refreshHud();
  if (hud) ear.listen(w, hud, [...cues, ...takeCues()], hear);
  w.events = live;
}

async function frame(ts) {
  const dt = last ? Math.min(0.05, Math.max(0, (ts - last) / 1000)) : 0.016;
  last = ts;
  const cpu0 = performance.now();
  if (handle && running && builtMap >= 0) {
    // slow motion only spaces the fixed steps further apart
    simAccum += dt * board.pace;
    let steps = 0;
    while (simAccum >= SIM_STEP && steps < 4) {
      snapshotEnemies(world);
      wasm.td_tick(handle, SIM_STEP * 1000);
      simAccum -= SIM_STEP;
      steps++;
      if (omen) keepEvents(parseWorld());
    }
    if (steps === 4) simAccum = Math.min(simAccum, SIM_STEP);
  }
  if (!$("map-max").hidden) drawScout(dt);
  if (!battle || camp.inCampMenu() || (!$("compendium").hidden && builtMap >= 0)) {
    // the menus cover the battlefield
    requestAnimationFrame(frame);
    return;
  }
  world = parseWorld();
  if (world && world.map !== builtMap) {
    try { await buildField(world); } catch { return; }
    world = parseWorld();
  }
  const landed = board.tickMeteor(dt);
  if (world && omen) {
    keepEvents(world);
    board.holdSync(world, dt * board.pace);
    if (landed || !board.falling()) landMeteor();
  } else if (world) {
    board.sync(lerpWorld(world, Math.max(0, Math.min(1, simAccum / SIM_STEP))), dt * board.pace);
    const hud = refreshHud();
    const cues = takeCues();
    if (hud) ear.listen(world, hud, cues, hear);
  }
  board.render(dt);
  if (ghost) placeConfirmAt(ghost.col, ghost.row);
  else $("place-confirm").hidden = true;
  window.__frameMs = performance.now() - cpu0;
  requestAnimationFrame(frame);
}

// ---------- starting and ending ----------
async function startGame(map, diff, seed, setup = []) {
  audio.unlockAudio();
  if (!wasm) await wasmReady;
  omen = null; finale = null;
  if (handle) wasm.td_destroy(handle);
  const quest = map >= QUEST_MAP;
  const endless = !quest && setting("endless") ? 4 : 0;
  const sandbox = query.has("test") && query.has("sandbox") ? 8 : 0;
  handle = wasm.td_create(map, diff | endless | sandbox, seed ?? (Date.now() & 0xffffffff) >>> 0);
  for (const [a, v] of setup) act(a, v);
  resetRunUi();
  camp.hideCamp();
  camp.resetQuest(quest);
  resetPreview3($("preview"));
  battle = { map, diff, seed, run: map >= GEN_MAP && !quest };
  ended = false;
  const url = new URL(location.href);
  if (url.searchParams.has("seed")) {
    if (battle.run) url.searchParams.set("seed", seed);
    else for (const k of ["seed", "depth", "diff"]) url.searchParams.delete(k);
    history.replaceState(null, "", url);
  }
  if (query.has("test")) window.__td = { act, point, tick: (ms) => wasm.td_tick(handle, ms), world: () => world, hud: () => hudScratch, read: parseWorld, readHud: parseHud };
  lastLives = lastGold = null; lastWave = 0;
  clearSplash();
  wasm.td_tick(handle, 0);
  builtMap = -1; simAccum = 0; prevEnemy.length = 0;
  running = true;
  ear.reset();
  takeCues();
  const hud = parseHud();
  audio.endSting(0.8);
  audio.music(cueOf(hud), 1);
  audio.prepareMusic("victory", "defeat", ...(hud.quest ? ["unlock"] : []), ...(cueOf(hud) === "legendary" ? [] : ["boss"]));
  $("title").hidden = true;
  $("map-max").hidden = true;
  $("toast").hidden = true;
  clearGhost(); endRally(); stopAiming();
  debuts.length = 0;
  $("hud").hidden = false;
  $("inspect").hidden = true;
  $("btn-hint-skip").hidden = false;
  $("hint").hidden = true;
  startTutorial(quest);
}
const restart = () => startGame(battle.map, battle.diff, battle.run ? newSeed() : undefined);

function dropTools() {
  clearGhost(); endRally(); stopAiming();
  $("hint").hidden = true;
  $("toast").hidden = true;
  clearSplash();
}

function endBattle(hud) {
  ended = true; running = false;
  const won = hud.phase === 1;
  dropTools();
  audio.ambience("");
  // the land's own theme waits softly behind the spoils
  audio.music(cueOf({ ...hud, waveActive: 0 }), 0.5);
  if (hud.quest) {
    audio.stinger(won ? "victory" : "defeat");
    const r = camp.questEnds(hud);
    if (r?.won) { unlockAch("hold", true); if (r.stars >= 3) unlockAch("stars", true); }
    return;
  }
  const b = battle;
  const again = () => restart();
  if (b.run) {
    const r = recordRun(hud);
    audio.stinger(r.record ? "victory" : "defeat");
    camp.runEnds(hud, { best: r.wave, top: r.score, record: r.record, seed: b.seed, home: () => { leaveBattle(); camp.openModes(); }, again });
    return;
  }
  audio.stinger(won ? "victory" : "defeat");
  let stars = 0, best = false;
  if (won) {
    stars = starsFor(hud.lives);
    const prev = quickStars(hud.map, hud.diff);
    if (stars > prev) { store(`td.stars.${hud.map}.${hud.diff}`, String(stars)); best = prev > 0; }
    store("td.wins", String(Number(stored("td.wins") || 0) + 1));
    noteSaved();
    unlockAch("hold", true);
    if (stars >= 3) unlockAch("stars", true);
  }
  camp.quickEnds(hud, { won, stars, best, home: () => { leaveBattle(); camp.openQuick(b.map); }, again });
}

function leaveBattle() {
  omen = null;
  running = false;
  hideRunUi();
  dropTools();
  $("hud").hidden = true;
  canvas.hidden = true;
  battle = null;
  audio.ambience("");
  audio.music("menu", 1);
}

function openBattleMenu() {
  landMeteor();
  if (!running || builtMap < 0 || camp.inDialog()) return;
  const hud = parseHud();
  if (!hud || hud.phase !== 0) return;
  clearGhost(); endRally(); stopAiming();
  sfx("page");
  const b = battle, live = hud.wave > 0;
  let held = false;
  camp.battleMenu(hud, {
    title: b.run ? `Run on seed ${b.seed}` : `${MAPS[b.map]}, ${DIFFS[b.diff]}`,
    leave: b.run ? "Abandon run" : "Leave", restart: b.run ? "New run" : "Restart",
    leaveNote: live ? (b.run ? "This run will not be recorded." : "This battle will be lost.") : "",
    restartNote: live ? (b.run ? "This run will not be recorded." : "Start this battle over from the first wave.") : "",
    hold: () => { held = hold(true); },
    release: () => { if (held) hold(false); },
    quit: () => { leaveBattle(); if (b.run) camp.openModes(); else camp.openQuick(b.map); },
    again: restart,
  });
}

// ---------- compendium ----------
let bookHeld = false, bookFrom = null, book = null, stepBook = null;
const loadBook = () => import("./book3.js").then((m) => {
  if (!book) { book = m; m.buildStage({ sfx, step: (d) => stepBook?.(d), quality: () => board.quality, shake: shakeAllowed }); }
  return m;
});
function openBook() {
  landMeteor();
  // hold the battle while the player reads up on counters
  bookHeld = running && hold(true);
  bookFrom = document.activeElement;
  endRally();
  sfx("book");
  $("compendium").hidden = false;
  Promise.all([ui3Ready, loadBook()]).then(([, m]) => {
    if ($("compendium").hidden) return;
    m.openStage();
    stepBook = fillBook3($("compendium-body"), m.showEntry, camp.bookMarks(), () => sfx("page"), (k) => m.loreOf(k).lore);
  }).catch((err) => console.warn("compendium", err));
  $("hud").hidden = true;
  $("btn-close-book").focus({ preventScroll: true });
}
function closeBook() {
  if ($("compendium").hidden) return;
  sfx("back");
  $("compendium").hidden = true;
  $("hud").hidden = !battle;
  camp.bookClosed();
  if (bookHeld) { bookHeld = false; hold(false); }
  book?.closeStage();
  if (bookFrom?.isConnected) bookFrom.focus({ preventScroll: true });
}

// ---------- camera and taps ----------
function capturePointer(el, id) {
  try { el.setPointerCapture(id); } catch { /* synthetic events have no active pointer */ }
}

function bindCamera() {
  const pointers = new Map();
  let grab = null, pinch = null, moved = false, multi = false, downAt = null, lastTap = 0, rightDrag = null;
  let fling = { x: 0, z: 0, t: 0 };
  const on = (type, fn, opts) => canvas.addEventListener(type, fn, opts);
  const holdGround = (clientX, clientY) => {
    const now = board.groundWorld(clientX, clientY);
    if (!grab || !now) return;
    const dx = grab.x - now.x, dz = grab.z - now.z;
    const t = performance.now(), dt = Math.max(0.008, (t - (fling.t || t)) / 1000);
    board.panWorld(dx, dz);
    fling = { x: dx / dt, z: dz / dt, t };
  };

  on("pointerdown", (ev) => {
    capturePointer(ev.currentTarget, ev.pointerId);
    pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    if (pointers.size === 1) { moved = false; multi = false; downAt = { x: ev.clientX, y: ev.clientY }; }
    else { multi = true; moved = true; }
    board.dragging = true;
    board.vel.tx = 0; board.vel.tz = 0;
    board.snapCamera();
    grab = board.groundWorld(ev.clientX, ev.clientY);
    fling = { x: 0, z: 0, t: performance.now() };
    if (ev.button === 2) rightDrag = { x: ev.clientX, y: ev.clientY };
  });
  on("pointermove", (ev) => {
    if (rightDrag && (ev.buttons & 2)) {
      board.goal.pitch += (ev.clientY - rightDrag.y) * 0.006;
      board.clampTarget();
      board.snapCamera();
      rightDrag = { x: ev.clientX, y: ev.clientY };
      moved = true;
      return;
    }
    if (!pointers.has(ev.pointerId)) { board.hoverAt(board.groundHit(ev.clientX, ev.clientY)); return; }
    pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    const pts = [...pointers.values()];
    if (pts.length === 1) {
      const start = grab;
      holdGround(ev.clientX, ev.clientY);
      if (start && downAt && Math.hypot(ev.clientX - downAt.x, ev.clientY - downAt.y) > 8) moved = true;
    } else if (pts.length === 2) {
      moved = true; multi = true; grab = null;
      const d = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      const midX = (pts[0].x + pts[1].x) / 2, midY = (pts[0].y + pts[1].y) / 2;
      if (pinch) {
        const anchor = pinch.anchor;
        board.userZoomed = true;
        board.goal.dist *= pinch.d / Math.max(24, d);
        board.goal.pitch += (midY - pinch.midY) * 0.004;
        board.clampTarget();
        board.snapCamera();
        const after = board.groundWorld(midX, midY);
        if (anchor && after) board.panWorld(anchor.x - after.x, anchor.z - after.z);
      }
      pinch = { d, midY, anchor: board.groundWorld(midX, midY) };
    }
  });
  const end = (ev) => {
    rightDrag = null;
    const was = pointers.size;
    pointers.delete(ev.pointerId);
    if (pointers.size < 2) pinch = null;
    if (pointers.size === 1) {
      const left = [...pointers.values()][0];
      board.snapCamera();
      grab = board.groundWorld(left.x, left.y);
    }
    if (pointers.size === 0) {
      board.dragging = false;
      if (moved && performance.now() - fling.t < 90) board.fling(fling.x, fling.z);
      grab = null;
    }
    if (moved || multi || was !== 1 || !handle || ev.type === "pointercancel") return;
    const now = performance.now(), hit = board.groundHit(ev.clientX, ev.clientY);
    if (!hit) return;
    if (now - lastTap < 280 && !(hit.plot || hit.chest || aimingMeteor || rallying)) {
      board.userZoomed = true;
      board.goal.tx = hit.x * 1.02;
      board.goal.tz = hit.z * 1.02;
      board.goal.dist = Math.max(9, board.goal.dist * 0.72);
      board.clampTarget();
    } else if (running) onTap(hit);
    lastTap = now;
  };
  on("pointerup", end);
  on("pointercancel", end);
  on("wheel", (ev) => {
    ev.preventDefault();
    board.userZoomed = true;
    board.goal.dist *= ev.deltaY > 0 ? 1.08 : 0.92;
    board.clampTarget();
  }, { passive: false });
  on("contextmenu", (ev) => ev.preventDefault());
  window.addEventListener("keydown", onKey);
}

function onTap(hit) {
  if (aimingMeteor) {
    const hud = parseHud();
    const ready = hud.quest ? hud.quest.charges > 0 : hud.gold >= 45;
    stopAiming();
    endPrompt();
    board.clearMarks();
    if (!ready) { refuse("Meteor costs 45 gold."); return; }
    castMeteor(hit.x, hit.z);
    noteTutorial("meteor");
    unlockAch("meteor");
    buzz(12);
  } else if (rallying) {
    point(hit.x * 64, hit.z * 64);
    const find = () => parseWorld().towers.find((t) => t.id === hudScratch.selectedTower);
    const before = find(), rx = before?.rx, ry = before?.ry;
    act(ACT.RALLY);
    const after = find();
    endRally();
    if (after && (after.rx !== rx || after.ry !== ry)) buzz(12);
    else showToast("Rally cancelled. Pick a marked stretch of road.");
  } else if (hit.chest) {
    act(ACT.CHEST);
    buzz(16);
  } else onBoardTap(hit);
}

function onKey(ev) {
  if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
  const key = ev.key.length === 1 ? ev.key.toLowerCase() : ev.key;
  if (!$("compendium").hidden) {
    if (book?.stageKey(ev)) ev.preventDefault();
    else if (key === "Escape") closeBook();
    return;
  }
  if (!$("map-max").hidden) { if (key === "Escape") closeScout(); return; }
  if (!handle || !running || builtMap < 0 || camp.inDialog() || !$("boons").hidden) return;
  // a focused button answers Space and Enter itself
  const onButton = ev.target.closest?.("button") && ev.target.matches(":focus-visible");
  const zoom = (k) => { board.userZoomed = true; board.goal.dist *= k; };
  switch (key) {
    case "w": case "ArrowUp": board.nudgePan(0, -0.45); break;
    case "s": case "ArrowDown": board.nudgePan(0, 0.45); break;
    case "a": case "ArrowLeft": board.nudgePan(-0.45, 0); break;
    case "d": case "ArrowRight": board.nudgePan(0.45, 0); break;
    case "+": case "=": zoom(0.9); break;
    case "-": zoom(1.1); break;
    case " ": case "p":
      if (key === " " && onButton) return;
      ev.preventDefault(); $("btn-pause").click(); break;
    case "Enter":
      if (onButton) return;
      ev.preventDefault();
      if (ghost) commitPlace(); else $("btn-wave").click();
      break;
    case "Escape": {
      const busy = ghost || pendingPlot || rallying || aimingMeteor || hudScratch.hasSel || hudScratch.selectedKind >= 0;
      if (!busy) { openBattleMenu(); break; }
      clearGhost(); endRally();
      if (aimingMeteor) { stopAiming(); endPrompt(); }
      act(10); sfx("back");
      break;
    }
    case "u": act(3); break;
    case "f": $("btn-speed").click(); break;
    case "m": $("btn-meteor").click(); break;
    case "g": $("btn-guard").click(); break;
    case "c": openBook(); break;
    default: {
      const card = /^[1-7]$/.test(key) ? $("dock").children[+key - 1] : null;
      if (!card || card.hidden) return;
      card.click();
    }
  }
  board.clampTarget();
}

// ---------- building ----------
let ghost = null, pendingPlot = null, armed = null, aimingMeteor = false, rallying = false, tipText = "";

function refuse(msg) { sfx("invalid"); showToast(msg); }

function prompt(msg) {
  $("btn-hint").hidden = true;
  $("btn-hint-skip").hidden = true;
  $("hint").hidden = false;
  $("hint-text").textContent = msg;
  placeHint();
}
function endPrompt() {
  $("btn-hint-skip").hidden = false;
  if (stored("td.hint.v1")) $("hint").hidden = true;
  else paintTutorial();
}
function stopAiming() { aimingMeteor = false; $("btn-meteor").classList.remove("active"); document.body.classList.remove("aiming"); }

function toggleRally() {
  if (rallying) return endRally();
  if (aimingMeteor) stopAiming();
  sfx("select");
  rallying = true; board.rallying = true; armed = null;
  prompt("Tap the marked road to move your soldiers.");
  $("inspect").classList.add("rallying");
}
function endRally() {
  if (!rallying) return;
  rallying = false; board.rallying = false;
  $("inspect").classList.remove("rallying");
  endPrompt();
}
function pickSpec(branch) {
  const cost = branch === 1 ? hudScratch.sel.specA : hudScratch.sel.specB;
  if (!cost) { refuse("Unlock this specialization in the Armory."); return; }
  if (cost > hudScratch.gold) { act(ACT.SPEC, branch); return; }
  if (armed !== `spec${branch}`) { armed = `spec${branch}`; sfx("click"); return; }
  armed = null;
  act(ACT.SPEC, branch);
  buzz(16);
}

function buildable(col, row) {
  if (!world || col < 0 || row < 0) return false;
  return world.layout.plots.some((p) => p.col === col && p.row === row) && !world.towers.some((t) => t.col === col && t.row === row);
}

function placeConfirmAt(col, row) {
  const box = $("place-confirm");
  const at = board.screenOf(col, row);
  box.hidden = false;
  const topbar = document.querySelector(".topbar").getBoundingClientRect();
  const rail = $("actions").getBoundingClientRect();
  let floor = $("dock").getBoundingClientRect();
  if (rail.top < floor.top) floor = rail;
  const w = box.offsetWidth || 168, h = box.offsetHeight || 84;
  const sysTop = innerHeight > 500 && innerWidth <= 820 ? $("sysbar").getBoundingClientRect().bottom + 8 : 0;
  const minTop = Math.max(8, topbar.bottom + 8, sysTop);
  const maxTop = Math.max(minTop, floor.top - h - 8);
  // sit clear of the tower body, flipping sides at the screen edge
  const gap = Math.max(34, board.screenOf(col + 0.6, row).x - at.x);
  const left = at.x + gap + w <= innerWidth - 8 ? at.x + gap : Math.max(8, at.x - gap - w);
  const top = Math.max(minTop, Math.min(at.y - h * 0.75, maxTop));
  box.style.left = `${Math.round(left)}px`;
  box.style.top = `${Math.round(top)}px`;
}

function showGhost(kind, col, row) {
  if (!buildable(col, row)) {
    if (ghost) return;
    act(10);
    if (col >= 0) { pointCell(col, row, 1); sfx("select"); }
    return;
  }
  ghost = { kind, col, row };
  sfx("click");
  board.setBuildGrid(true);
  board.setGhost(kind, col, row, true, TOWERS[kind].range);
  placeConfirmAt(col, row);
}

function clearGhost() {
  const toast = $("toast");
  if (tipText && toast.textContent === tipText) { toast.hidden = true; tipText = ""; }
  ghost = null;
  pendingPlot = null;
  board.clearMarks();
  board.setBuildGrid(false);
  $("place-confirm").hidden = true;
}

function commitPlace() {
  if (!ghost || !handle) return;
  const kind = ghost.kind;
  pointCell(ghost.col, ghost.row);
  act(2);
  // one tower per pick: leave build mode and keep the new tower selected
  const hud = parseHud(), built = hud.selectedTower;
  clearGhost();
  if (built < 0) {
    act(10);
    showToast(`${TOWERS[kind].name} costs ${hud.costs[kind]} gold.`);
    return;
  }
  act(9, built);
  buzz(12);
  noteTutorial("place");
  unlockAch("tower");
}

function onBoardTap(hit) {
  const { col, row } = hit;
  const hud = refreshHud();
  if (!hud) return;
  if (hud.selectedKind >= 0) { showGhost(hud.selectedKind, col, row); return; }
  if (col < 0) { pendingPlot = null; if (hud.hasSel) { act(10); sfx("back"); } }
  else if (buildable(col, row)) {
    if (hud.hasSel) act(10);
    pendingPlot = { col, row };
    board.markPlot(col, row);
    sfx("click");
    bump($("dock"), "nudge");
  } else { pendingPlot = null; pointCell(col, row, 1); sfx("select"); }
}

function bindCard(btn) {
  const kind = +btn.dataset.kind;
  btn.onclick = () => {
    endRally();
    if (aimingMeteor) { stopAiming(); endPrompt(); }
    if (hudScratch.selectedKind === kind && !ghost && !pendingPlot) { act(10); sfx("back"); clearGhost(); return; }
    act(1, kind);
    noteTutorial("tower");
    if (!seen.towers.includes(kind) && stored("td.hint.v1")) showToast(tipText = `${TOWERS[kind].name}: ${TOWERS[kind].stats}`, 3000);
    if (ghost) showGhost(kind, ghost.col, ghost.row);
    else if (pendingPlot) { const p = pendingPlot; pendingPlot = null; showGhost(kind, p.col, p.row); }
  };
  btn.addEventListener("pointerdown", (ev) => { capturePointer(btn, ev.pointerId); btn.dataset.drag = "1"; });
  btn.addEventListener("pointerup", (ev) => {
    if (btn.dataset.drag !== "1" || !handle || !world) return;
    btn.dataset.drag = "0";
    const r = btn.getBoundingClientRect();
    if (ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom) return;
    const hit = board.groundHit(ev.clientX, ev.clientY);
    if (!hit || !buildable(hit.col, hit.row)) return;
    act(1, kind);
    showGhost(kind, hit.col, hit.row);
  });
}

function castGuard() {
  const before = parseHud();
  const gold = before.gold, lives = before.lives, q = before.quest;
  if (q && !q.guardCost) {
    if (parseWorld().ward > 0) { refuse("Guard is already holding."); return; }
    if (q.guardWait > 0) { refuse(`Guard is ready in ${Math.ceil(q.guardWait * 30)} seconds.`); return; }
    act(13);
    showToast(parseHud().lives > lives ? "Aegis restored lives and shields your towers" : "Aegis shields your towers for 15 seconds");
  } else {
    act(13);
    const after = parseHud();
    if (after.gold >= gold) { showToast(world?.ward > 0 ? "Guard is already holding." : "Guard costs 35 gold."); return; }
    showToast(after.lives > lives ? "Guard restored lives and shields your towers" : after.lives < after.maxLives ? "Guard shields your towers. Lives mend once every five waves." : "Guard shields your towers for 10 seconds");
  }
  buzz(16);
  unlockAch("guard");
}

function aimMeteor() {
  endRally();
  if (aimingMeteor) { stopAiming(); endPrompt(); sfx("back"); return; }
  const hud = parseHud();
  if (hud.quest && !hud.quest.charges) { refuse(`Meteor is ready in ${camp.meteorWait(hud.quest)} seconds.`); return; }
  if (!hud.quest && hud.gold < 45) { refuse("Meteor costs 45 gold."); return; }
  clearGhost();
  if (hud.selectedKind >= 0) act(10);
  aimingMeteor = true;
  $("btn-meteor").classList.add("active");
  document.body.classList.add("aiming");
  sfx("aim");
  prompt("Tap the road to drop the meteor.");
}

// ---------- quick play previews ----------
const preview = new Previews();
let scoutMap = 0;
window.__tdPreview = preview;

async function loadPreview(map) {
  if (preview.maps[map]) return preview.maps[map];
  await wasmReady;
  const h = wasm.td_create(map, 1, 1);
  wasm.td_tick(h, 0);
  const len = wasm.td_world_len(h), ptr = wasm.blood_alloc(len, 16) >>> 0;
  const n = wasm.td_world_copy(h, ptr, len);
  const bytes = new Uint8Array(wasm.memory.buffer, ptr, n).slice();
  wasm.blood_free(ptr, len);
  wasm.td_destroy(h);
  try { return await preview.load(map, readWorld(bytes, newWorld()).layout); } catch (err) { console.warn("preview", map, err); return null; }
}
function drawPreview(view, c) {
  const dpr = Math.min(devicePixelRatio || 1, 2);
  const w = Math.max(160, Math.round(c.clientWidth * dpr)), h = Math.max(90, Math.round(c.clientHeight * dpr));
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  preview.draw(view, c);
}
function drawPreviews(dt, canvases) {
  if (!$("map-max").hidden) return;
  preview.tick(dt);
  for (const c of canvases) { const v = preview.maps[+c.dataset.map]; if (v && c.clientWidth) drawPreview(v, c); }
}
function drawScout(dt) {
  const v = preview.maps[scoutMap];
  if (!v) return;
  preview.tick(dt);
  drawPreview(v, $("map-max-canvas"));
}
function paintSimToggles() {
  document.querySelectorAll("#sim-toggles [data-sim]").forEach((btn) => {
    const on = +btn.dataset.sim === preview.simKind;
    btn.classList.toggle("active", on);
    btn.setAttribute("aria-pressed", on);
  });
  $("btn-sim-clear").hidden = preview.simKind < 0;
}
async function openScout(map) {
  const view = await loadPreview(map);
  if (!view) return;
  scoutMap = map;
  preview.clearSims(view);
  paintSimToggles();
  $("map-max").hidden = false;
  $("range-hint").hidden = stored("td.rangehint.v1") === "1";
  audio.music(REGION_CUES[map], 0.5);
  $("btn-max-close").focus({ preventScroll: true });
}
function closeScout() {
  sfx("back");
  $("map-max").hidden = true;
  preview.clearSims(preview.maps[scoutMap]);
  paintSimToggles();
  audio.music("menu", 1);
}
function armSim(kind) {
  const view = preview.maps[scoutMap];
  if (!view) return;
  if (view.draft) preview.commitDraft(view);
  const hit = preview.centerTile(view, $("map-max-canvas"));
  preview.setDraft(view, kind, hit.col, hit.row, TOWERS[kind].range);
  paintSimToggles();
  $("range-hint").hidden = true;
  if (stored("td.rangehint.v1") !== "1") { store("td.rangehint.v1", "1"); noteSaved(); }
}
function bindScout() {
  const c = $("map-max-canvas");
  let from = null, pinch = 0, dragged = false;
  const view = () => preview.maps[scoutMap];
  const zoom = (k) => { const v = view(); if (v) v.dist = Math.max(10, Math.min(28, v.dist * k)); };
  c.addEventListener("pointerdown", (ev) => { capturePointer(c, ev.pointerId); from = { x: ev.clientX, y: ev.clientY }; dragged = false; });
  c.addEventListener("pointermove", (ev) => {
    const v = view();
    if (!v || !from) return;
    if (Math.hypot(ev.clientX - from.x, ev.clientY - from.y) > 6) dragged = true;
    if (preview.simKind >= 0 && v.draft) {
      const hit = preview.hitTile(v, c, ev.clientX, ev.clientY);
      if (hit) preview.moveDraft(v, hit.col, hit.row, TOWERS[preview.simKind].range);
      return;
    }
    v.yaw -= (ev.clientX - from.x) * 0.008;
    v.pitch = Math.max(0.45, Math.min(1.2, v.pitch + (ev.clientY - from.y) * 0.006));
    from = { x: ev.clientX, y: ev.clientY };
  });
  c.addEventListener("pointerup", (ev) => {
    const v = view();
    if (preview.simKind >= 0 && v && from && !dragged) {
      const hit = preview.hitTile(v, c, ev.clientX, ev.clientY);
      if (hit) { preview.setDraft(v, preview.simKind, hit.col, hit.row, TOWERS[preview.simKind].range); sfx("click"); }
    }
    from = null; dragged = false;
  });
  c.addEventListener("pointercancel", () => { from = null; });
  c.addEventListener("wheel", (ev) => { ev.preventDefault(); zoom(ev.deltaY > 0 ? 1.08 : 0.92); }, { passive: false });
  c.addEventListener("touchmove", (ev) => {
    if (ev.touches.length !== 2) return;
    const d = Math.hypot(ev.touches[0].clientX - ev.touches[1].clientX, ev.touches[0].clientY - ev.touches[1].clientY);
    if (pinch) zoom(pinch / Math.max(24, d));
    pinch = d;
  }, { passive: true });
  c.addEventListener("touchend", () => { pinch = 0; });
  $("btn-sim-clear").onclick = () => { sfx("back"); preview.clearSims(view()); paintSimToggles(); };
  $("btn-max-close").onclick = closeScout;
}

// ---------- settings ----------
const shakeAllowed = () => !calm.matches && setting("shake");

function paintSettings() {
  levels.music = setting("music"); levels.effects = setting("effects");
  applyVolume();
  const on = setting("sound");
  for (const id of ["btn-mute", "btn-title-sound"]) {
    const b = $(id);
    b.classList.toggle("muted", !on);
    attr(b, "aria-label", on ? "Mute sound" : "Turn sound on");
    attr(b, "title", on ? "Mute sound" : "Turn sound on");
  }
  text(label($("btn-mute")), on ? "Sound" : "Muted");
  board.shakeEnabled = shakeAllowed();
  if (!board.shakeEnabled) board.setShake(0);
}
function flipSound() {
  audio.unlockAudio();
  setSetting("sound", !setting("sound"));
  paintSettings();
  sfx("toggle");
}
let installPrompt = null;
window.addEventListener("beforeinstallprompt", (ev) => { ev.preventDefault(); installPrompt = ev; });
window.addEventListener("appinstalled", () => { installPrompt = null; });

// ---------- wiring ----------
function bindUi() {
  const press = (id, fn, sound = "click") => { $(id).onclick = (ev) => { if (sound) sfx(sound); fn(ev); }; };
  $("title-version").textContent = `v${VERSION}`;
  press("btn-play", () => { audio.unlockAudio(); $("title").hidden = true; camp.openModes(); }, "march");
  press("btn-title-book", openBook, "");
  press("btn-title-settings", () => camp.openSettings(), "page");
  press("btn-title-sound", flipSound, "");
  press("btn-share-title", shareGame);
  press("btn-mute", flipSound, "");
  press("btn-fatal", () => location.reload(), "");

  const q = stored("td.quality");
  if (QUALITIES.some(([k]) => k === q)) board.setQuality(q);
  paintSettings();
  calm.addEventListener?.("change", paintSettings);

  buildDock((card, kind) => (kind === "kind" ? bindCard(card) : (card.onclick = () => armSim(+card.dataset.sim))));
  buildInspect({ spec: pickSpec, rally: toggleRally });
  bindScout();
  board.onBoss = () => showToast("Interrupted!");
  board.onCue = runCue;
  buildRunUi({
    choose: (i) => { act(ACT.CHOOSE, i); buzz(16); refreshHud(); },
    picked: () => sfx("boon_pick"),
    toast: showToast, sfx,
    opened: () => { sfx("boon_open"); clearGhost(); endRally(); if (aimingMeteor) { stopAiming(); endPrompt(); } $("toast").hidden = true; },
  });

  press("btn-pause", () => act(7), "toggle");
  press("btn-speed", () => { const hud = parseHud(); act(6, hud ? (hud.speed % 3) + 1 : 1); }, "toggle");
  press("btn-book", openBook, "");
  press("btn-close-book", closeBook, "");
  press("btn-menu", openBattleMenu, "");
  press("btn-wave", () => { act(5); noteTutorial("wave"); }, "");
  press("btn-meteor", aimMeteor, "");
  press("btn-guard", castGuard, "");
  press("btn-aim", () => act(11), "toggle");
  press("btn-place-ok", commitPlace, "");
  press("btn-place-no", () => { clearGhost(); act(10); }, "back");
  $("preview").onclick = (ev) => { const chip = ev.target.closest("[data-tip]"); if (chip) { sfx("click"); showToast(chip.dataset.tip, 3600); } };

  press("btn-upgrade", () => {
    const now = label($("btn-upgrade")).textContent;
    if (now === "Locked") { refuse(hudScratch.quest ? "Unlock this tower's specializations in the Armory." : "Find a Royal Charter among your boons to specialize."); return; }
    if (now === "Max") return;
    if (hudScratch.sel.upgrade > hudScratch.gold) { act(3); return; }
    if (armed !== "upgrade") { armed = "upgrade"; sfx("click"); refreshHud(); return; }
    armed = null;
    act(3);
  }, "");
  press("btn-sell", () => {
    if (armed !== "sell") { armed = "sell"; sfx("click"); refreshHud(); return; }
    armed = null;
    act(4);
  }, "");
  press("btn-hint", () => { if (hintSteps[hintStep]?.wait === "next") advanceTutorial(); });
  press("btn-hint-skip", finishTutorial, "back");

  camp.buildCamp({
    start: startGame,
    leave: () => { leaveBattle(); camp.resetQuest(false); },
    title: () => { $("title").hidden = false; audio.music("menu", 1); startTitle(); },
    book: openBook,
    sfx, buzz,
    music: (cue, ...next) => { audio.music(cue, 1); audio.prepareMusic(...next); },
    stinger: (cue) => audio.stinger(cue),
    endStinger: () => audio.endSting(1.8),
    reload: reloadGame,
    share: shareGame,
    level: (name, v) => { levels[name] = v; audio.unlockAudio(); applyVolume(); },
    settingsChanged: paintSettings,
    quality: () => board.quality,
    setQuality: (k) => { board.setQuality(k); store("td.quality", k); },
    canInstall: () => !!installPrompt,
    install: () => { installPrompt?.prompt(); installPrompt = null; },
    preview: loadPreview, drawPreviews, scout: openScout,
  });
  startSync({
    changed: () => camp.accountChanged(),
    applied: () => {
      const book = loadJSON("td.compendium.v3", { towers: [], enemies: [] });
      seen.towers = book.towers || []; seen.enemies = book.enemies || [];
      paintSettings();
      if (stored("td.hint.v1") && !aimingMeteor && !rallying) $("hint").hidden = true;
      camp.reloadProgress();
    },
  });
  camp.accountChanged();
  if (query.has("test")) { window.__camp = camp.campDebug; window.__audio = audio; }
  window.addEventListener("resize", () => { board.resize(); placeToast(); placeHint(); });
}

// ---------- placing the tower panel ----------
function rectsOverlap(a, b, gap = 8) {
  return !(a.right + gap <= b.left || a.left >= b.right + gap || a.bottom + gap <= b.top || a.top >= b.bottom + gap);
}

function towerScreenBox(tower) {
  const at = board.screenOf(tower.col, tower.row);
  const edge = board.screenOf(tower.col + 0.42, tower.row);
  const radius = Math.max(26, Math.hypot(edge.x - at.x, edge.y - at.y) * 1.55);
  return {
    left: at.x - radius,
    right: at.x + radius,
    top: at.y - radius * 1.35,
    bottom: at.y + radius * 0.75,
  };
}

function placeInspect(hud) {
  const sheet = document.getElementById("inspect");
  if (!sheet || sheet.hidden || !world || !hud?.hasSel) return;
  const tower = world.towers.find((t) => t.id === hud.selectedTower);
  if (!tower) return;
  const safe = {
    top: 8 + (parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--safe-top")) || 0),
    right: 8,
    bottom: 8,
    left: 8,
  };
  const topbar = document.querySelector(".topbar")?.getBoundingClientRect();
  const dock = document.getElementById("dock");
  const dockBox = dock && getComputedStyle(dock).display !== "none" ? dock.getBoundingClientRect() : null;
  const rail = document.getElementById("actions")?.getBoundingClientRect();
  const buildBox = rail;
  const confirm = document.getElementById("place-confirm");
  const confirmBox = confirm && !confirm.hidden ? confirm.getBoundingClientRect() : null;
  const toast = document.getElementById("toast");
  const toastBox = toast && !toast.hidden ? toast.getBoundingClientRect() : null;
  sheet.style.visibility = "hidden";
  sheet.hidden = false;
  const viewW = window.innerWidth;
  const portraitSheet = viewW <= 820 && window.innerHeight >= viewW;
  sheet.style.maxWidth = portraitSheet ? `${Math.max(200, viewW - 20)}px` : "";
  sheet.style.minWidth = portraitSheet ? "0" : "";
  const box = sheet.getBoundingClientRect();
  const w = box.width;
  const h = box.height;
  const viewH = window.innerHeight;
  const sysTop = viewH > 500 && viewW <= 820 ? document.getElementById("sysbar").getBoundingClientRect().bottom + 8 : 0;
  const minTop = Math.max(safe.top, topbar ? topbar.bottom + 8 : safe.top, sysTop);
  const floor = Math.min(
    dockBox ? dockBox.top - 10 : viewH - safe.bottom,
    buildBox ? buildBox.top - 10 : viewH - safe.bottom,
    confirmBox ? confirmBox.top - 10 : viewH - safe.bottom,
    viewH - safe.bottom
  );
  const portrait = viewW <= 820 && viewH >= viewW;
  const towerBoxes = world.towers.map((t) => towerScreenBox(t));
  const selectedBox = towerScreenBox(tower);
  const sys = document.getElementById("sysbar");
  const sysBox = sys && !sys.hidden ? sys.getBoundingClientRect() : null;
  const blockers = [topbar, dockBox, buildBox, sysBox, confirmBox, toastBox, ...towerBoxes].filter(Boolean);
  const at = board.screenOf(tower.col, tower.row);
  const rightRoom = viewW - safe.right - selectedBox.right;
  const leftRoom = selectedBox.left - safe.left;
  const sideFirst = rightRoom >= leftRoom
    ? [
        { left: selectedBox.right + 12, top: at.y - h / 2 },
        { left: selectedBox.left - w - 12, top: at.y - h / 2 },
      ]
    : [
        { left: selectedBox.left - w - 12, top: at.y - h / 2 },
        { left: selectedBox.right + 12, top: at.y - h / 2 },
      ];
  const candidates = portrait
    ? [
        { left: Math.max(safe.left, (viewW - w) / 2), top: selectedBox.top - h - 10 },
        { left: Math.max(safe.left, (viewW - w) / 2), top: selectedBox.bottom + 10 },
        ...sideFirst,
        { left: Math.max(safe.left, (viewW - w) / 2), top: (dockBox ? dockBox.top - 10 : floor) - h },
      ]
    : [
        ...sideFirst,
        { left: selectedBox.right + 12, top: selectedBox.top - h - 8 },
        { left: selectedBox.left - w - 12, top: selectedBox.top - h - 8 },
        { left: selectedBox.right + 12, top: selectedBox.bottom + 8 },
        { left: selectedBox.left - w - 12, top: selectedBox.bottom + 8 },
      ];
  const fits = (cand) => {
    const r = { left: cand.left, top: cand.top, right: cand.left + w, bottom: cand.top + h };
    if (r.left < safe.left || r.top < minTop || r.right > viewW - safe.right || r.bottom > floor) return false;
    return blockers.every((b) => !rectsOverlap(r, b, 6));
  };
  if (toastBox) {
    candidates.unshift({ left: selectedBox.right + 12, top: toastBox.bottom + 8 });
    candidates.unshift({ left: selectedBox.left - w - 12, top: toastBox.bottom + 8 });
  }
  const pick = candidates.find(fits) || sideFirst.find((cand) => {
    const r = { left: cand.left, top: cand.top, right: cand.left + w, bottom: cand.top + h };
    return !rectsOverlap(r, selectedBox, 4);
  }) || { left: Math.max(safe.left, (viewW - w) / 2), top: Math.max(minTop, floor - h) };
  let left = Math.max(safe.left, Math.min(viewW - safe.right - w, pick.left));
  let top = Math.max(minTop, Math.min(floor - h, pick.top));
  if (toastBox && rectsOverlap({ left, top, right: left + w, bottom: top + h }, toastBox, 4)) {
    top = Math.min(floor - h, toastBox.bottom + 8);
  }
  const placed = { left, top, right: left + w, bottom: top + h };
  if (rectsOverlap(placed, selectedBox, 4)) {
    left = rightRoom >= leftRoom
      ? Math.min(viewW - safe.right - w, selectedBox.right + 12)
      : Math.max(safe.left, selectedBox.left - w - 12);
    top = Math.max(minTop, Math.min(floor - h, at.y - h / 2));
  }
  const placedFinal = { left, top, right: left + w, bottom: top + h };
  const rangeBox = {
    left: selectedBox.left - 36,
    right: selectedBox.right + 36,
    top: selectedBox.top - 24,
    bottom: selectedBox.bottom + 24,
  };
  if (rectsOverlap(placedFinal, rangeBox, 4) || (dockBox && rectsOverlap(placedFinal, dockBox, 4))) {
    const rightSlot = rangeBox.right + 12;
    const railLeft = viewW - safe.right;
    if (rightSlot + w <= railLeft) {
      left = rightSlot;
      top = Math.max(minTop, Math.min(floor - h, at.y - h / 2));
    } else if (selectedBox.left - w - 12 >= safe.left) {
      left = selectedBox.left - w - 12;
      top = Math.max(minTop, Math.min(floor - h, at.y - h / 2));
    } else {
      top = Math.max(minTop, floor - h);
      left = portrait ? Math.max(safe.left, (viewW - w) / 2) : Math.max(safe.left, Math.min(railLeft - w, safe.left));
    }
  }
  sheet.style.left = `${Math.round(left)}px`;
  sheet.style.top = `${Math.round(top)}px`;
  sheet.style.visibility = "visible";
}

// ---------- updates ----------
// Takes up a waiting update, if there is one, and reloads.
async function reloadGame() {
  try {
    const reg = await navigator.serviceWorker?.getRegistration();
    if (reg && !reg.waiting) await Promise.race([reg.update(), new Promise((r) => setTimeout(r, 4000))]).catch(() => {});
    const next = reg?.waiting || reg?.installing;
    if (next) {
      navigator.serviceWorker.addEventListener("controllerchange", () => location.reload(), { once: true });
      const skip = () => { if (next.state === "installed") next.postMessage("skipWaiting"); };
      next.addEventListener("statechange", skip); skip();
      setTimeout(() => location.reload(), 8000);
      return;
    }
  } catch { /* reload anyway */ }
  location.reload();
}

async function registerSW() {
  if (!("serviceWorker" in navigator)) return;
  try {
    const reg = await navigator.serviceWorker.register("/sw.js");
    if (!reg) return;
    const offer = () => { if (navigator.serviceWorker.controller) $("update").hidden = false; };
    if (reg.waiting) offer();
    reg.addEventListener("updatefound", () => {
      const sw = reg.installing;
      sw?.addEventListener("statechange", () => { if (sw.state === "installed") offer(); });
    });
    $("btn-update").onclick = reloadGame;
    // keep the music for offline play, in the one format this browser uses
    const ready = await navigator.serviceWorker.ready, net = navigator.connection;
    const spare = !!net?.saveData || net?.type === "cellular";
    setTimeout(() => audio.audioFiles().then((keep) => ready.active?.postMessage({ keep, spare })).catch(() => {}), 6000);
  } catch { /* the game runs without it */ }
}

// ---------- feedback ----------
function buzz(ms) { if (navigator.vibrate && navigator.userActivation?.hasBeenActive !== false) navigator.vibrate(ms); }

async function shareGame() {
  const hud = hudScratch, data = { title: "TD", text: "Hold the realm in TD, a medieval tower defense.", url: location.origin + "/" };
  if (battle?.run) {
    data.text = `I reached wave ${hud.wave} on seed ${battle.seed}. Can you hold longer?`;
    data.url = runUrl(battle.seed, battle.map, battle.diff);
  } else if (battle) {
    data.text = hud.phase === 1 ? `I held ${MAPS[battle.map]} on ${DIFFS[battle.diff]} with ${hud.lives} lives to spare.` : `I held ${MAPS[battle.map]} through ${Math.max(0, hud.wave - 1)} waves. Can you do better?`;
  }
  try {
    if (navigator.share) { await navigator.share(data); return; }
    await navigator.clipboard.writeText(`${data.text} ${data.url}`);
    showToast("Link copied");
  } catch (err) { if (err?.name !== "AbortError") showToast("Could not share from this browser"); }
}

function unlockAch(id, quiet = false) {
  if (deedDone(id)) return;
  store(`td.ach.${id}`, "1");
  noteSaved();
  const d = DEEDS.find((x) => x.id === id);
  if (d && !quiet) { deeds.push(d); if (deeds.length === 1) showDeed(); }
}
const deeds = [];
function showDeed() {
  const d = deeds[0], el = $("deed");
  if (!d) return;
  el.querySelector("img").src = d.icon;
  el.querySelector("b").textContent = d.label;
  el.hidden = false;
  bump(el, "in");
  sfx("achieve", { delay: 0.3 });
  setTimeout(() => { el.hidden = true; deeds.shift(); showDeed(); }, 3200);
}

// The lowest edge of the controls along the top of the screen.
function hudTop() {
  const topbar = document.querySelector(".topbar").getBoundingClientRect();
  const sys = innerHeight <= 500 || innerWidth <= 820 ? $("sysbar").getBoundingClientRect().bottom : 0;
  const bar = $("runbar");
  const run = bar && !bar.hidden && innerWidth <= 820 && innerHeight > 500 ? bar.getBoundingClientRect().bottom : 0;
  return Math.max(topbar.bottom, sys, run);
}
function placeToast() {
  const toast = $("toast");
  if (toast.hidden) return;
  const over = $("hud").hidden || camp.inDialog();
  const hint = $("hint"), hb = !over && !hint.hidden ? hint.getBoundingClientRect() : null;
  const below = hb && (innerWidth <= 820 || innerHeight <= 500 || hb.right + 8 > innerWidth - 12 - toast.offsetWidth) ? hb.bottom : 0;
  toast.style.top = over ? "" : `${Math.round(Math.max(hudTop(), below) + 8)}px`;
  toast.classList.toggle("over", over);
  if (lastInspectHud && !over) placeInspect(lastInspectHud);
}
function placeHint() {
  const hint = $("hint");
  if (hint.hidden) return;
  hint.style.top = innerWidth <= 820 && innerHeight > 500 ? `${Math.round(hudTop() + 10)}px` : "";
}
function showToast(msg, ms = 2200, tone = "") {
  const toast = $("toast");
  if (!msg) return;
  toast.hidden = false;
  toast.textContent = msg;
  toast.className = `toast ${tone}`;
  bump(toast, "in");
  placeToast();
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => { toast.hidden = true; }, ms);
}

// ---------- tutorial ----------
let hintStep = 0;
const hintSteps = [
  { text: coarse ? "Drag the ground to look around. Pinch to zoom." : "Drag the ground to look around. Scroll to zoom.", wait: "next" },
  { text: `Pick ${TOWERS[DOCK_ORDER[0]].name} from the build bar.`, wait: "tower" },
  { text: "Tap a build plot beside the road, then confirm.", wait: "place" },
  { text: "Sound the horn when you are ready for the first wave.", wait: "wave" },
  { text: "", wait: "meteor" },
];
function startTutorial(quest) {
  hintSteps[4].text = quest ? "Meteor is free and recharges. Tap Meteor, then tap the road." : "Meteor costs 45 gold. Tap Meteor, then tap the road.";
  if (stored("td.hint.v1")) return;
  hintStep = 0;
  $("hint").hidden = false;
  paintTutorial();
}
function paintTutorial() {
  const step = hintSteps[hintStep];
  if (!step) return finishTutorial();
  $("hint-text").textContent = step.text;
  $("btn-hint").hidden = step.wait !== "next";
  placeHint();
  requestAnimationFrame(placeHint);
}
function noteTutorial(event) {
  if (!stored("td.hint.v1") && hintSteps[hintStep]?.wait === event) advanceTutorial();
}
function advanceTutorial() {
  hintStep += 1;
  if (hintStep >= hintSteps.length) finishTutorial();
  else paintTutorial();
}
function finishTutorial() {
  store("td.hint.v1", "1");
  noteSaved();
  $("hint").hidden = true;
}

// ---------- title ----------
// Motes of light drift up through the title painting.
let titleRaf = 0;
function startTitle() {
  cancelAnimationFrame(titleRaf);
  const c = document.querySelector(".title-fx"), g = c.getContext("2d");
  g.clearRect(0, 0, c.width, c.height);
  if (calm.matches) return;
  const motes = Array.from({ length: 46 }, () => ({ x: Math.random(), y: Math.random(), s: 0.4 + Math.random(), p: Math.random() * 6.28 }));
  let prev = performance.now();
  const tick = (now) => {
    if ($("title").hidden) return;
    const dt = Math.min(0.05, (now - prev) / 1000); prev = now;
    if (c.width !== innerWidth || c.height !== innerHeight) { c.width = innerWidth; c.height = innerHeight; }
    g.clearRect(0, 0, c.width, c.height);
    g.globalCompositeOperation = "lighter";
    for (const m of motes) {
      m.y -= dt * 0.018 * m.s; m.p += dt * 1.3;
      if (m.y < -0.05) { m.y = 1.05; m.x = Math.random(); }
      const x = (m.x + Math.sin(m.p * 0.5) * 0.015) * c.width, y = m.y * c.height, r = 3 + m.s * 6;
      const a = (0.25 + 0.3 * Math.sin(m.p * 1.7)) * Math.min(1, m.y * 2.5);
      if (a <= 0) continue;
      const gr = g.createRadialGradient(x, y, 0, x, y, r);
      gr.addColorStop(0, `rgba(255,226,150,${a})`); gr.addColorStop(1, "rgba(255,190,90,0)");
      g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2);
    }
    titleRaf = requestAnimationFrame(tick);
  };
  titleRaf = requestAnimationFrame(tick);
}

// ---------- boot ----------
function fatal(err) {
  console.error(err);
  if (/WebGL2/.test(String(err?.message))) $("fatal-text").textContent = "This browser cannot draw the battlefield. TD needs WebGL 2.";
  $("loading").hidden = true;
  $("fatal").hidden = false;
}

async function boot() {
  const run = runFromQuery(query), mapParam = query.get("map");
  const direct = run || (["0", "1", "2"].includes(mapParam) ? { map: +mapParam, diff: 1 } : null);
  if (direct) { $("title").hidden = true; $("loading").hidden = false; }
  bindUi();
  bindCamera();
  // sound may only start from a gesture
  for (const type of ["pointerdown", "pointerup", "touchend", "keydown", "click"]) {
    window.addEventListener(type, () => { if (!audio.audioRunning() && setting("sound")) audio.unlockAudio(); }, true);
  }
  audio.music("menu", 1);
  const block = (ev) => { if (!ev.target.closest?.("input")) ev.preventDefault(); };
  document.addEventListener("contextmenu", block);
  document.addEventListener("selectstart", block);
  document.addEventListener("dragstart", block);
  if (!direct) startTitle();
  window.__tdBoard = board;
  await Promise.all([board.ready, loadWasm()]);
  wasmLoaded();
  $("title").classList.add("ready");
  if (direct) await startGame(direct.map, direct.diff, direct.seed);
  else {
    setTimeout(() => audio.warmAudio(), 800);
    if (!navigator.connection?.saveData) setTimeout(() => board.warm(), 2500);
  }
  registerSW();
  requestAnimationFrame(frame);
}
boot().catch(fatal);
