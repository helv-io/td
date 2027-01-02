// The host: loads the simulation, runs the frame loop, and ties the
// battlefield, the HUD, the menus and sound together.
import { Board } from "./board.js";
import { bindView, viewKey, buildViewbar, onField, bindTool, teachDrag, stopLesson, teaching, aimTag } from "./hands3.js";
import { Previews } from "./preview3.js";
import { ROSTER_FOES, ROSTER_TOWERS } from "./roster.js";
import { newWorld, readWorld, newHud, readHud, ACT, SFX, FOE, ABILITY, GEN_MAP, QUEST_MAP } from "./wire3.js";
import * as camp from "./camp3.js";
import { VERSION, MAPS, quickStars, starsFor, QUALITIES } from "./menu3.js";
import * as deeds from "./deedkeep3.js";
import { noteSaved } from "./progress3.js";
import { startSync, setting, setSetting } from "./sync3.js";
import { runFromQuery, runShortcut, newSeed, locked, buildRunUi, resetRunUi, hideRunUi, runCue, nextCue, paintRunUi, recordRun } from "./run3.js";
import { ui3Ready, towers3 as TOWERS, DOCK_ORDER, buildDock, buildInspect, paintPreview3, resetPreview3, foeTip, fillBook3 } from "./ui3.js";
import { paintPanel, closePanel, panelMin, previewRange } from "./panel3.js";
import { bindFloats, refloat, follow, anchorAt, expire, unexpire } from "./float3.js";
import * as audio from "./audio3.js";
import { BattleEar, animSound, cueOf, ambienceOf, REGION_CUES } from "./sound3.js";
import { watchSplash, splashHolds, clearSplash, splashPiece } from "./splash3.js";

const $ = (id) => document.getElementById(id);
const query = new URLSearchParams(location.search);
const DEBUG = query.has("debug");
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const coarse = matchMedia("(pointer: coarse)").matches;
const DIFFS = ["Easy", "Normal", "Hard"];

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
  }
  return w;
}
function parseHud() {
  const bytes = copyOut(wasm.td_hud_len, wasm.td_hud_copy, "hud");
  return bytes.length < 16 ? null : readHud(bytes, hudScratch);
}
const act = (a, v = 0) => { if (handle) deeds.act(a, () => wasm.td_action(handle, a, v)); };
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

  text(label($("btn-speed")), `${hud.speed || 1}x`);
  attr($("btn-speed"), "aria-label", `Speed ${hud.speed || 1}x`);
  const pauseBtn = $("btn-pause"), paused = !!hud.paused;
  text(label(pauseBtn), paused ? "Play" : "Pause");
  attr(pauseBtn, "aria-label", paused ? "Play" : "Pause");
  attr(pauseBtn, "data-hint", paused ? "Resume (Space)" : "Pause (Space)");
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
  board.setBuildGrid(hud.selectedKind >= 0 || !!ghost || (teaching() && lessonOf === "tower"));

  if ((hud.phase === 1 || hud.phase === 2) && !ended) {
    // let the last blow be seen before the tally covers it
    running = false;
    cancelTool(true); stopLesson();
    finale ??= performance.now() + (board.finale() || 0) * 1000;
    if (performance.now() >= finale) { endBattle(hud); deeds.end(); }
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
  attr(btn, "data-hint", !ready ? "Wave underway" : `${btn.getAttribute("aria-label")} (Enter)`);
}

let lastSelected = -1;
const otherCells = () => (world ? world.towers.filter((t) => t.id !== lastSelected) : []);
function paintInspect(hud) {
  const sheet = $("inspect");
  if (!hud.hasSel || hud.phase !== 0) {
    if (!sheet.hidden) sheet.hidden = true;
    lastSelected = -1;
    closePanel(); anchorAt("inspect", null);
    endRally();
    if (!ghost && !pendingPlot) board.clearMarks();
    return;
  }
  if (sheet.hidden) sheet.hidden = false;
  const sel = hud.sel, tower = world?.towers.find((t) => t.id === hud.selectedTower);
  if (hud.selectedTower !== lastSelected) { lastSelected = hud.selectedTower; endRally(); stopLesson(); }
  paintPanel(hud, rallying);
  if (tower) {
    anchorAt("inspect", tower.col, tower.row, otherCells);
    const range = previewRange() || sel.range, rangeKey = `${tower.col},${tower.row},${range}`;
    if (!ghost && board.rangeKey !== rangeKey) { board.showRange(tower.col, tower.row, range); board.rangeKey = rangeKey; }
  }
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
  canvas.style.visibility = "hidden";
  veil.hidden = false; await nextPaint();
  try { await board.buildMap(w.map, layout); } catch (err) { fatal(err); throw err; } finally { veil.hidden = true; canvas.style.visibility = ""; }
  last = performance.now();
  const hud = parseHud();
  if (camp.inQuest()) {
    camp.questBegins(hud);
    board.setHud(hud);
    board.snapDusk();
  } else if (battle.run) camp.showIntro(DIFFS[hud.diff], "Endless run", "Hold as long as you can.");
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
  sfx("meteor_boom");
  sfx("meteor_debris", { delay: 0.3 });
  buzz(calm.matches ? 30 : [70, 40, 45, 50, 30, 70, 20]);
  if (!w) return;
  world = w;
  const live = w.events;
  w.events = events.length ? events : live;
  board.sync(lerpWorld(w, 1), 0);
  const hud = refreshHud();
  if (hud) { const all = [...cues, ...takeCues()]; ear.listen(w, hud, all, hear); deeds.see(w, hud, all); }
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
    if (hud) { ear.listen(world, hud, cues, hear); deeds.see(world, hud, cues); }
  }
  board.render(dt);
  followTool(dt);
  paintView();
  follow();
  window.__frameMs = performance.now() - cpu0;
  requestAnimationFrame(frame);
}

// ---------- starting and ending ----------
async function startGame(map, diff, seed, setup = []) {
  audio.unlockAudio();
  preview.release();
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
  battle = { map, diff, run: map >= GEN_MAP && !quest };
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
  deeds.begin({ bytes: (k) => copyOut(wasm[`td_${k}_len`], wasm[`td_${k}_copy`], k) }, !!sandbox);
  const hud = parseHud();
  audio.endSting(0.8);
  audio.music(cueOf(hud), 1);
  audio.prepareMusic("victory", "defeat", ...(hud.quest ? ["unlock"] : []), ...(cueOf(hud) === "legendary" ? [] : ["boss"]));
  $("title").hidden = true;
  $("map-max").hidden = true;
  $("toast").hidden = true; unexpire("toast");
  dropAll();
  debuts.length = 0;
  $("hud").hidden = false;
  $("inspect").hidden = true;
  $("btn-hint-skip").hidden = false;
  $("hint").hidden = true;
  startTutorial(quest);
}
const restart = () => startGame(battle.map, battle.diff, battle.run ? newSeed() : undefined);

function dropTools() {
  dropAll();
  $("hint").hidden = true;
  $("toast").hidden = true; unexpire("toast");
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
    camp.questEnds(hud);
    return;
  }
  const b = battle;
  const again = () => restart();
  if (b.run) {
    const r = recordRun(hud);
    audio.stinger(r.record ? "victory" : "defeat");
    camp.runEnds(hud, { best: r.wave, top: r.score, record: r.record, home: () => { leaveBattle(); camp.openModes(); }, again });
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
  }
  camp.quickEnds(hud, { won, stars, best, home: () => { leaveBattle(); camp.openQuick(b.map); }, again });
}

function leaveBattle() {
  omen = null;
  deeds.leave();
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
  dropAll();
  sfx("page");
  const b = battle, live = hud.wave > 0;
  let held = false;
  camp.battleMenu(hud, {
    title: b.run ? `Endless run, ${DIFFS[b.diff]}` : `${MAPS[b.map]}, ${DIFFS[b.diff]}`,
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
  dropAll();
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
let paintView = () => {};
function bindCamera() {
  bindView(canvas, {
    board,
    hover: (x, y) => {
      if (!tool) { board.hoverAt(x == null ? null : board.groundHit(x, y)); return; }
      if (tool.how === "drag") return;
      if (x == null) { if (tool.how === "pick") aimTool(null); return; }
      tool.how = "pick";
      aimTool(x, y);
    },
    cancel: () => { if (!cancelTool() && (hudScratch.hasSel || pendingPlot)) { clearGhost(); act(10); sfx("back"); } },
    busy: () => !!tool,
    empty: (x, y) => { const hit = board.groundHit(x, y); return !!hit && !hit.plot && !hit.chest; },
    tap: (x, y) => {
      if (!handle || !running) return;
      stopLesson();
      if (tool) { if (tool.how !== "drag") dropTool(x, y); return; }
      const hit = board.groundHit(x, y);
      if (hit) onTap(hit);
    },
  });
  paintView = buildViewbar(board, sfx);
  window.addEventListener("keydown", onKey);
  window.addEventListener("pointermove", (ev) => { if (ev.pointerType === "mouse") mouseAt = [ev.clientX, ev.clientY]; }, true);
  // a right click off the field puts down what is held too
  window.addEventListener("pointerdown", (ev) => { if (ev.button === 2 && ev.target !== canvas && tool) { droppedAt = performance.now(); cancelTool(); } }, true);
}

function onTap(hit) {
  if (hit.chest) {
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
  if (tool && tool.how !== "drag" && !ev.shiftKey && !(onButton && (key === "Enter" || key === " ")) && steerTool(key, ev.repeat)) { ev.preventDefault(); return; }
  if (viewKey(board, key, ev.shiftKey)) { if (key.startsWith("Arrow")) ev.preventDefault(); return; }
  switch (key) {
    case " ": case "p":
      if (key === " " && onButton) return;
      ev.preventDefault(); $("btn-pause").click(); break;
    case "Enter":
      if (onButton) return;
      ev.preventDefault();
      $("btn-wave").click();
      break;
    case "Escape": {
      if (cancelTool()) break;
      if (teaching()) { stopLesson(); break; }
      if (!pendingPlot && !hudScratch.hasSel && hudScratch.selectedKind < 0) { openBattleMenu(); break; }
      clearGhost();
      act(10); sfx("back");
      break;
    }
    case "u": act(3); break;
    case "f": $("btn-speed").click(); break;
    case "m": if (aimingMeteor) cancelTool(); else meteorHandle.begin("keys"); break;
    case "g": $("btn-guard").click(); break;
    case "c": openBook(); break;
    default: {
      const card = /^[1-7]$/.test(key) ? $("dock").children[+key - 1] : null;
      if (!card || card.hidden) return;
      if (tool?.kind === +card.dataset.kind) cancelTool(); else card.tool.begin("keys");
    }
  }
}

// ---------- tools: building, Meteor and Rally ----------
// `tool` is what the hand holds: { def, type, kind, how, at, world }.
let lessonOf = "", ghost = null, pendingPlot = null, aimingMeteor = false, rallying = false, tipText = "", tool = null, mouseAt = null, toldPlot = false, droppedAt = -1e9;
const COIN = '<img src="/ui/v3/icon-coin.webp" alt="">';

function refuse(msg) { sfx("invalid"); showToast(msg); }

function prompt(msg) {
  $("btn-hint").hidden = true;
  $("btn-hint-skip").hidden = true;
  $("hint").hidden = false;
  $("hint-text").textContent = msg;
  refloat("hint");
}
function endPrompt() {
  $("btn-hint-skip").hidden = false;
  if (stored("td.hint.v1")) $("hint").hidden = true;
  else paintTutorial();
}

// Takes a tool in hand. `how`: drag, pick or keys.
function takeUp(def, how) {
  stopLesson();
  cancelTool(true);
  tool = { def, type: def.type, kind: def.kind, how, at: null, world: null };
  document.body.classList.toggle("dragging", how === "drag");
  board.hoverAt(null);
  def.start();
  if (how === "keys") {
    prompt(def.keys);
    document.activeElement?.blur?.();
    // start under the mouse if it rests on the field, else somewhere sensible
    const s = mouseAt && def.type === "meteor" && onField(...mouseAt) ? board.groundWorld(...mouseAt) : board.suggest(def.spot || def.type);
    if (s) aimWorld(s);
  } else if (how === "pick") prompt(def.pick);
  return true;
}
function release() {
  if (!tool) return;
  const t = tool;
  tool = null; aimTag(null);
  document.body.classList.remove("dragging");
  if ($("btn-hint-skip").hidden) endPrompt();
  t.def.stop();
}
function cancelTool(quiet = false) {
  if (!tool) return false;
  const t = tool;
  release();
  t.def.drop?.();
  if (!quiet) sfx(t.type === "meteor" ? "meteor_cancel" : "back");
  return true;
}
const dropAll = () => { cancelTool(true); clearGhost(); };
function aimTool(x, y) {
  if (!tool) return;
  tool.at = x == null ? null : [x, y];
  tool.world = null;
  if (x == null) { tool.def.show(null); aimTag(null); return; }
  tool.def.show(x, y);
}
function aimWorld(w) {
  tool.world = w; tool.at = null;
  const p = board.screenAt(w.x, w.z);
  tool.def.show(p.x, p.y, w);
}
function dropTool(x, y, w) {
  if (!tool) return;
  const t = tool;
  if (!t.def.commit(x, y, w) && t.how === "drag" && tool === t) cancelTool();
}
// Arrow keys steer a tool in hand.
function steerTool(key, again) {
  const d = { ArrowLeft: [-1, 0], a: [-1, 0], ArrowRight: [1, 0], d: [1, 0], ArrowUp: [0, -1], w: [0, -1], ArrowDown: [0, 1], s: [0, 1] }[key];
  if (key === "Enter" || key === " ") {
    if (tool.how !== "keys" && !tool.at) return key === "Enter";
    if (again) return true;
    if (tool.world) { const p = board.screenAt(tool.world.x, tool.world.z); dropTool(p.x, p.y, tool.world); }
    else if (tool.at) dropTool(...tool.at);
    return true;
  }
  if (!d) return false;
  const from = tool.world || (tool.at ? board.groundWorld(...tool.at) : null), spot = tool.def.spot || tool.type;
  if (tool.how !== "keys") { tool.how = "keys"; prompt(tool.def.keys); }
  if (!from) { const s = board.suggest(spot); if (s) aimWorld(s); return true; }
  let s;
  if (tool.type === "meteor") {
    const p = board.screenAt(from.x, from.z);
    s = board.groundWorld(p.x + d[0] * 28, p.y + d[1] * 28);
    s = { x: Math.max(0.2, Math.min(15.8, s.x)), z: Math.max(0.2, Math.min(8.8, s.z)) };
  } else s = board.suggest(spot, from, d);
  if (!s) return true;
  // keep the choice in view
  const p = board.screenAt(s.x, s.z), c = board.cam;
  if (p.x < innerWidth * 0.1 || p.x > innerWidth * 0.9 || p.y < innerHeight * 0.2 || p.y > innerHeight * 0.78) c.pan(s.x * 80 - c.goal.x, s.z * 80 - c.goal.z);
  aimWorld(s);
  return true;
}
// Keeps the preview true as the camera and the crowd move.
function followTool(dt) {
  if (!tool) return;
  if (tool.world) aimWorld(tool.world);
  else if (tool.at) {
    // a drag held at the edge of the screen pulls the view along
    if (tool.how === "drag" && board.cam) {
      const [x, y] = tool.at, v = 320 * dt * board.cam.goal.zoom;
      const dx = x < 28 ? -1 : x > innerWidth - 28 ? 1 : 0, dy = y < 60 ? -1 : 0;
      if (dx || dy) board.cam.slide(dx * v, dy * v);
    }
    tool.def.show(...tool.at);
  }
}
const handleOf = (def) => {
  const mine = () => tool?.def === def;
  const live = () => handle && running && builtMap >= 0;
  return {
    begin: (how) => !!(live() && def.ready(how) && takeUp(def, how)),
    move: (x, y) => { if (mine()) aimTool(x, y); },
    drop: (x, y) => { if (mine()) dropTool(x, y); },
    cancel: () => { if (mine()) cancelTool(); },
    active: mine,
    teach: () => {
      if (!live() || !def.ready("tap")) return;
      cancelTool(true);
      stopLesson();
      const s = board.suggest(def.spot || def.type);
      if (!s) return;
      sfx("click");
      showToast(tipText = def.lesson(), 3000);
      lessonOf = def.type;
      teachDrag(def.btn(), board.screenAt(s.x, s.z), (x, y) => { if (tool) return; if (x == null) def.unshow(); else def.show(x, y, null, true); }, def.icon());
      def.taught?.();
    },
  };
};
const around = (x, y, r, up = r) => ({ left: x - r, right: x + r, top: y - up, bottom: y + r });

function pickSpec(branch) {
  act(ACT.SPEC, branch);
  if (parseHud().sel.tier > 2) buzz(16);
  refreshHud();
}

function buildable(col, row) {
  if (!world || col < 0 || row < 0) return false;
  return world.layout.plots.some((p) => p.col === col && p.row === row) && !world.towers.some((t) => t.col === col && t.row === row);
}

function showGhost(kind, col, row, quiet = false) {
  const cost = hudScratch.costs[kind], ok = cost <= hudScratch.gold;
  if (!ghost || ghost.kind !== kind || ghost.col !== col || ghost.row !== row || ghost.ok !== ok) {
    ghost = { kind, col, row, ok };
    board.setGhost(kind, col, row, ok, TOWERS[kind].range);
  }
  if (!quiet) aimTag(`${COIN}${cost}`, board.boxOf(col, row), ok ? "" : "bad");
}
function hideGhost() { if (ghost) { ghost = null; board.clearMarks(); } aimTag(null); }

function clearGhost() {
  const toast = $("toast");
  if (tipText && toast.textContent === tipText) { toast.hidden = true; tipText = ""; }
  stopLesson();
  if (tool?.type === "tower") cancelTool(true);
  ghost = null;
  pendingPlot = null;
  aimTag(null);
  board.clearMarks();
}

function commitPlace(kind, col, row) {
  if (!handle || !buildable(col, row)) return false;
  const cost = parseHud().costs[kind];
  if (cost > hudScratch.gold) { refuse(`${TOWERS[kind].name} costs ${cost} gold.`); return false; }
  release();
  if (hudScratch.selectedKind !== kind) act(1, kind);
  pointCell(col, row);
  act(2);
  // one tower per pick: leave build mode and keep the new tower selected
  const built = parseHud().selectedTower;
  clearGhost();
  if (built < 0) {
    act(10);
    showToast(`${TOWERS[kind].name} costs ${cost} gold.`);
    return true;
  }
  act(9, built);
  buzz(12);
  noteTutorial("place");
  return true;
}

function onBoardTap(hit) {
  const { col, row } = hit;
  const hud = refreshHud();
  if (!hud) return;
  if (col < 0) { if (pendingPlot) clearGhost(); if (hud.hasSel) { act(10); sfx("back"); } }
  else if (buildable(col, row)) {
    if (hud.hasSel) act(10);
    ghost = null; aimTag(null);
    pendingPlot = { col, row };
    board.markPlot(col, row);
    sfx("click");
    bump($("dock"), "nudge");
    if (coarse && !toldPlot && stored("td.hint.v1")) { toldPlot = true; showToast(tipText = "Tap a tower to build it here.", 2400); }
  } else { if (pendingPlot) clearGhost(); pointCell(col, row, 1); sfx("select"); }
}

function bindCard(btn) {
  const kind = +btn.dataset.kind, T = TOWERS[kind];
  const cell = (x, y, w) => w || board.groundHit(x, y, true);
  const def = {
    type: "tower", spot: "plot", kind, btn: () => btn, icon: () => btn.querySelector("img").src,
    pick: `Click a plot to build ${T.name}. Right click cancels.`, keys: `Arrows choose a plot, Enter builds ${T.name}.`,
    lesson: () => `Drag ${T.name} onto a plot. ${T.stats}`,
    ready(how) {
      const cost = parseHud().costs[kind];
      if (cost > hudScratch.gold) { refuse(`${T.name} costs ${cost} gold.`); return false; }
      // a plot chosen first takes the tower at once
      if (pendingPlot && how !== "drag" && buildable(pendingPlot.col, pendingPlot.row)) { commitPlace(kind, pendingPlot.col, pendingPlot.row); return false; }
      return true;
    },
    start() {
      pendingPlot = null; ghost = null; board.clearMarks();
      act(1, kind);
      if (!seen.towers.includes(kind) && stored("td.hint.v1")) showToast(tipText = `${T.name}: ${T.stats}`, 3000);
    },
    stop: hideGhost,
    drop() { act(10); },
    unshow: hideGhost,
    show(x, y, w, lesson) {
      const c = x == null ? null : cell(x, y, w);
      if (c && buildable(c.col, c.row)) showGhost(kind, c.col, c.row, lesson); else hideGhost();
    },
    commit(x, y, w) {
      const c = cell(x, y, w);
      if (c && buildable(c.col, c.row)) return commitPlace(kind, c.col, c.row);
      // a click on a standing tower selects it
      const hit = !w && tool.how === "pick" ? board.groundHit(x, y) : null;
      if (hit?.plot) { cancelTool(true); onBoardTap(hit); return true; }
      return false;
    },
  };
  btn.tool = handleOf(def);
  bindTool(btn, btn.tool);
  // pointing at a card previews it on a chosen plot
  const peek = () => { if (pendingPlot && !tool) showGhost(kind, pendingPlot.col, pendingPlot.row); };
  const unpeek = () => { if (pendingPlot && !tool && ghost?.kind === kind) { hideGhost(); board.markPlot(pendingPlot.col, pendingPlot.row); } };
  btn.addEventListener("pointerenter", (ev) => { if (ev.pointerType === "mouse") peek(); });
  btn.addEventListener("pointerleave", unpeek);
  btn.addEventListener("focus", () => { if (btn.matches(":focus-visible")) peek(); });
  btn.addEventListener("blur", unpeek);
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
}

const meteorReady = (hud) => (hud.quest ? hud.quest.charges > 0 : hud.gold >= 45);
const endRally = () => { if (tool?.type === "rally") release(); };
const meteorHandle = handleOf({
  type: "meteor", btn: () => $("btn-meteor"), icon: () => "/ui/v3/icon-meteor.webp",
  pick: "Click to drop Meteor. Right click cancels.", keys: "Arrows aim, Enter drops Meteor.",
  lesson: () => "Drag Meteor onto the road to strike.",
  ready() {
    const hud = parseHud();
    if (hud.quest && !hud.quest.charges) { refuse(`Meteor is ready in ${camp.meteorWait(hud.quest)} seconds.`); return false; }
    if (!hud.quest && hud.gold < 45) { refuse("Meteor costs 45 gold."); return false; }
    return true;
  },
  start() {
    clearGhost();
    if (hudScratch.selectedKind >= 0) act(10);
    aimingMeteor = true; board.slowAim = true;
    $("btn-meteor").classList.add("active");
    document.body.classList.add("aiming");
    sfx("meteor_aim");
  },
  stop() { aimingMeteor = false; board.slowAim = false; board.aim(null); $("btn-meteor").classList.remove("active"); document.body.classList.remove("aiming"); },
  unshow() { board.aim(null); },
  show(x, y, w, lesson) {
    if (x == null) { board.aim(null); return; }
    const g = w || board.groundWorld(x, y), r = board.aim("meteor", g.x, g.z, 1.5);
    if (!lesson && r) aimTag(!r.ok ? "Off the field" : r.hits ? `${r.hits} ${r.hits === 1 ? "foe" : "foes"}` : "", around(x, y, 30, 64), r.ok ? "hot" : "bad");
  },
  commit(x, y, w) {
    const g = w || board.groundWorld(x, y);
    if (!board.aim("meteor", g.x, g.z, 1.5)?.ok) return false;
    release();
    board.clearMarks();
    if (!meteorReady(parseHud())) { refuse("Meteor costs 45 gold."); return true; }
    castMeteor(g.x, g.z);
    noteTutorial("meteor");
    buzz(12);
    return true;
  },
});
const rallyHandle = handleOf({
  type: "rally", btn: () => $("btn-rally"), icon: () => "/ui/v3/icon-rally.webp",
  pick: "Click the marked road to move your soldiers.", keys: "Arrows choose, Enter moves your soldiers.",
  lesson: () => "Drag Rally onto the road to move your soldiers.",
  ready: () => hudScratch.hasSel && hudScratch.sel.kind === 5,
  start() { sfx("select"); rallying = true; board.rallying = true; $("inspect").classList.add("rallying"); document.body.classList.add("aiming"); },
  stop() { rallying = false; board.rallying = false; board.aim(null); $("inspect").classList.remove("rallying"); document.body.classList.remove("aiming"); },
  taught() { board.rallying = true; },
  unshow() { board.aim(null); if (!teaching()) board.rallying = false; },
  show(x, y, w, lesson) {
    if (x == null) { board.aim(null); return; }
    const g = w || board.groundWorld(x, y), r = board.aim("rally", g.x, g.z);
    if (!lesson && r) aimTag(r.ok ? "" : "Too far", around(x, y, 20, 44), "bad");
  },
  commit(x, y, w) {
    const g = w || board.groundWorld(x, y), r = board.aim("rally", g.x, g.z);
    if (!r?.ok) return false;
    point(r.x * 64, r.z * 64);
    act(ACT.RALLY);
    release();
    buzz(12);
    return true;
  },
});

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
async function openScout(map) {
  const view = await loadPreview(map);
  if (!view) return;
  scoutMap = map;
  preview.clearSims(view);
  $("map-max").hidden = false;
  $("range-hint").hidden = stored("td.rangehint.v1") === "1";
  audio.music(REGION_CUES[map], 0.5);
  $("btn-max-close").focus({ preventScroll: true });
}
function closeScout() {
  sfx("back");
  $("map-max").hidden = true;
  preview.clearSims(preview.maps[scoutMap]);
  audio.music("menu", 1);
}
function armSim(kind) { preview.arm(kind); }
function bindScout() {
  preview.bind($("map-max"), {
    sfx, range: (kind) => TOWERS[kind].range,
    placed: () => {
      $("range-hint").hidden = true;
      if (stored("td.rangehint.v1") !== "1") { store("td.rangehint.v1", "1"); noteSaved(); }
    },
  });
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
    attr(b, "data-hint", on ? "Mute sound" : "Turn sound on");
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
  buildInspect({
    spec: pickSpec, refuse, sfx,
    upgrade: () => { act(3); refreshHud(); },
    sell: () => { act(4); buzz(12); refreshHud(); },
    cancel: () => { if (performance.now() - droppedAt < 400) return; act(10); sfx("back"); },
    changed: () => refloat("inspect"),
  });
  bindScout();
  board.onBoss = () => showToast("Interrupted!");
  board.onCue = runCue;
  board.onSound = (cue, kind, level, x, y) => { const n = animSound(cue, kind, level); if (n && running) hear(n, x, y); };
  buildRunUi({
    choose: (i) => { act(ACT.CHOOSE, i); buzz(16); refreshHud(); },
    picked: () => sfx("boon_pick"),
    toast: showToast, sfx,
    opened: () => { sfx("boon_open"); dropAll(); $("toast").hidden = true; unexpire("toast"); },
  });

  press("btn-pause", () => act(7), "toggle");
  press("btn-speed", () => { const hud = parseHud(); act(6, hud ? (hud.speed % 3) + 1 : 1); }, "toggle");
  press("btn-book", openBook, "");
  press("btn-close-book", closeBook, "");
  press("btn-menu", openBattleMenu, "");
  press("btn-wave", () => { act(5); noteTutorial("wave"); }, "");
  bindTool($("btn-meteor"), meteorHandle);
  bindTool($("btn-rally"), rallyHandle);
  press("btn-guard", castGuard, "");
  press("btn-aim", () => act(11), "toggle");
  $("preview").onclick = (ev) => { const chip = ev.target.closest("[data-tip]"); if (chip) { sfx("click"); showToast(chip.dataset.tip, 3600); } };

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
      if (stored("td.hint.v1") && !tool) $("hint").hidden = true;
      deeds.reload();
      camp.reloadProgress();
    },
  });
  camp.accountChanged();
  bindFloats({ board, splash: splashPiece((el) => refloat(el, true)), inspectMin: panelMin });
  deeds.startDeeds({ sfx });
  if (query.has("test")) { window.__camp = camp.campDebug; window.__audio = audio; }
  window.addEventListener("resize", () => { board.resize(); refloat(); });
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
    // keep upgraded towers and the music for offline play, in the one format this browser uses
    const ready = await navigator.serviceWorker.ready, net = navigator.connection;
    const spare = !!net?.saveData || net?.type === "cellular";
    setTimeout(() => audio.audioFiles().catch(() => null).then((keep) => ready.active?.postMessage(keep ? { keep, spare } : { later: true, spare })), 6000);
  } catch { /* the game runs without it */ }
}

// ---------- feedback ----------
function buzz(ms) { if (navigator.vibrate && navigator.userActivation?.hasBeenActive !== false) navigator.vibrate(ms); }

async function shareGame() {
  const hud = hudScratch, data = { title: "TD", text: "Hold the realm in TD, a medieval tower defense.", url: location.origin + "/" };
  if (battle?.run) {
    data.text = `I reached wave ${hud.wave} in an endless run on ${DIFFS[battle.diff]}. Can you hold longer?`;
  } else if (battle) {
    data.text = hud.phase === 1 ? `I held ${MAPS[battle.map]} on ${DIFFS[battle.diff]} with ${hud.lives} lives to spare.` : `I held ${MAPS[battle.map]} through ${Math.max(0, hud.wave - 1)} waves. Can you do better?`;
  }
  try {
    if (navigator.share) { await navigator.share(data); return; }
    await navigator.clipboard.writeText(`${data.text} ${data.url}`);
    showToast("Link copied");
  } catch (err) { if (err?.name !== "AbortError") showToast("Could not share from this browser"); }
}

function showToast(msg, ms = 2200, tone = "") {
  const toast = $("toast");
  if (!msg) return;
  toast.hidden = false;
  toast.textContent = msg;
  toast.className = `toast ${tone}`;
  expire(toast, ms, () => { toast.hidden = true; }, () => bump(toast, "in"));
}

// ---------- tutorial ----------
let hintStep = 0;
const hintSteps = [
  { text: coarse ? "Drag to look around. Pinch to zoom, twist two fingers to turn." : "Drag to look around. Right drag turns, scroll zooms.", wait: "next" },
  { text: coarse ? `Drag ${TOWERS[DOCK_ORDER[0]].name} from the build bar onto a plot.` : `Click ${TOWERS[DOCK_ORDER[0]].name}, then click a plot beside the road.`, wait: "place" },
  { text: "Sound the horn when you are ready for the first wave.", wait: "wave" },
  { text: "", wait: "meteor" },
];
function startTutorial(quest) {
  hintSteps[3].text = `${quest ? "Meteor is free and recharges." : "Meteor costs 45 gold."} ${coarse ? "Drag it onto the road." : "Click it, then click the road."}`;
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
  refloat("hint");
  requestAnimationFrame(() => refloat("hint"));
}
function noteTutorial(event) {
  if (stored("td.hint.v1")) return;
  // doing the thing ahead of its turn skips the steps before it
  const i = hintSteps.findIndex((s) => s.wait === event);
  if (i === hintStep || (i === 1 && hintStep === 0)) { hintStep = i; advanceTutorial(); }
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
  if (/WebGL2/.test(String(err?.message))) $("fatal-text").textContent = "This browser cannot draw the battlefield. Try a newer browser or turn on hardware acceleration.";
  $("loading").hidden = true;
  $("fatal").hidden = false;
}

async function boot() {
  const run = runFromQuery(query) || runShortcut(query), mapParam = query.get("map");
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
