import { Board, portrait, towerIcon, isPainted } from "./board.js";
import { Previews } from "./preview3.js";
import { ROSTER_FOES, ROSTER_TOWERS } from "./roster.js";
import { readWorld3, readHud3, ACT, FOE, ABILITY, GEN_MAP, QUEST_MAP } from "./wire3.js";
import * as camp from "./camp3.js";
import { noteSaved } from "./progress3.js";
import { startSync, setting, setSetting } from "./sync3.js";
import { runFromQuery, newSeed, runUrl, locked, buildRunUi, resetRunUi, hideRunUi, runCue, nextCue, paintRunUi, recordRun } from "./run3.js";
import { ui3Ready, towers3, foes3, towerName, stats3, buildDock, buildInspect, paintInspect3, paintPreview3, resetPreview3, fillBook3, clearBook3 } from "./ui3.js";
import { unlockAudioBus, playSfxBus, playMusicTrack, playStinger, setSfxGain, setMusicGain } from "./audio.js";

const LEGACY_TOWERS = [
  { name: "Bolt", stats: "11 dmg · 118 rng", range: 118 },
  { name: "Mortar", stats: "22 dmg · 52 splash", range: 132 },
  { name: "Frost", stats: "6 dmg · 45% slow", range: 124 },
  { name: "Lance", stats: "38 dmg · 210 rng", range: 210 },
  { name: "Banner", stats: "+18% · 108 aura", range: 108 },
];
const MAPS = ["Greenvale", "Ironridge", "Frostmere"];
const LEGACY_ENEMIES = [
  { name: "Runner", stats: "HP 36 · Fast" },
  { name: "Brute", stats: "HP 120 · Armor 18" },
  { name: "Wisp", stats: "HP 48 · Flying" },
  { name: "Splitter", stats: "HP 70 · Splits" },
  { name: "Mender", stats: "HP 64 · Heals" },
  { name: "Boss", stats: "HP 620 · Armor 22" },
];
let TOWERS = LEGACY_TOWERS;
let ENEMIES = LEGACY_ENEMIES;
let paintedTheme = null;

function icon(name) {
  return paintedTheme && PAINTED_ICONS[name] ? PAINTED_ICONS[name] : `/ui/icon-${name}.png`;
}
function setIcon(btn, name) {
  const img = btn.querySelector(".btn-icon");
  if (img.getAttribute("src") !== icon(name)) img.src = icon(name);
}
const PAINTED_ICONS = Object.fromEntries(["wave", "meteor", "guard", "maps", "target", "upgrade", "sell", "quality", "speaker", "pause", "play", "book", "fast", "coin", "heart", "check", "cancel"].map((n) => [n, `/ui/v3/icon-${n}.webp`]));

async function applyTheme(painted) {
  if (paintedTheme === painted) return;
  paintedTheme = painted;
  document.body.classList.toggle("v3", painted);
  TOWERS = painted ? towers3 : LEGACY_TOWERS;
  ENEMIES = painted ? foes3 : LEGACY_ENEMIES;
  resetPreview3(document.getElementById("preview"));
  if (!painted) paintInspect3({ v3: false, sel: {} });
  document.querySelectorAll("#hud img, #place-confirm img, #btn-close-book img, #btn-max-close img").forEach((img) => {
    const name = img.dataset.icon || ((img.getAttribute("src") || "").match(/\/ui\/icon-(\w+)\.png/) || [])[1];
    if (!name || !PAINTED_ICONS[name]) return;
    img.dataset.icon = name;
    img.src = painted && img.closest("#btn-guard") ? icon("guard") : icon(name);
  });
  const bar = document.querySelector(".topbar"), rail = document.getElementById("actions");
  let sys = document.getElementById("sysbar");
  if (!sys) { sys = document.createElement("div"); sys.id = "sysbar"; sys.className = "sysbar"; bar.after(sys); }
  for (const id of ["btn-pause", "btn-speed", "btn-mute", "btn-book"]) (painted ? sys : bar).append(document.getElementById(id));
  for (const id of painted ? ["btn-quality", "btn-menu"] : ["btn-menu", "btn-quality"]) (painted ? sys : rail).append(document.getElementById(id));
  sys.hidden = !painted;
  if (!painted) document.getElementById("btn-wave").classList.remove("ready");
  document.querySelectorAll("#hud .iconbtn[id]").forEach((el) => { el.title = el.getAttribute("aria-label") || el.querySelector(".btn-label").textContent; });
  hintSteps[1].text = `Pick ${TOWERS[0].name} from the build bar.`;
  hintSteps[2].text = painted ? "Tap a build plot, then confirm Place." : "Tap grass, then confirm Place.";
  document.querySelectorAll(".tower-card").forEach((btn) => {
    const kind = +(btn.dataset.kind ?? btn.dataset.sim);
    btn.hidden = !TOWERS[kind];
    if (!TOWERS[kind]) return;
    btn.querySelector(".btn-label").textContent = TOWERS[kind].name;
    btn.setAttribute("aria-label", TOWERS[kind].name);
    btn.title = painted ? `${TOWERS[kind].name}: ${TOWERS[kind].stats}` : TOWERS[kind].name;
  });
  const icons = await Promise.all(TOWERS.map((_, kind) => towerIcon(kind, painted)));
  if (paintedTheme !== painted) return;
  document.querySelectorAll(".tower-card").forEach((btn) => {
    const kind = +(btn.dataset.kind ?? btn.dataset.sim);
    if (icons[kind]) btn.querySelector(".btn-icon").src = icons[kind];
  });
}

const SFX = {
  1: "click", 2: "place", 3: "upgrade", 4: "sell", 5: "wave", 6: "leak",
  7: "death", 8: "win", 9: "lose", 10: "bolt", 11: "mortar", 12: "frost",
  13: "lance", 14: "hit", 15: "boom", 16: "invalid",
};

const canvas = document.getElementById("view");
const board = new Board(canvas);
let wasm, handle = 0n, running = false, last = 0;
let muted = false, musicVol = 0.55, sfxVol = 0.8;
let menuMusic, battleMusic, audioUnlocked = false;
let world = null, builtMap = -1;
let portraitStop = null;
const seen = loadJSON("td.compendium.v2", { towers: [], enemies: [] });
const seen3 = loadJSON("td.compendium.v3", { towers: [], enemies: [] });
let seenDirty = false;

function loadJSON(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
}
function saveJSON(key, value) { localStorage.setItem(key, JSON.stringify(value)); }

let musicMode = "";
let musicScale = 1;
let stingerPlayed = false;
let lastLives = null;
let lastGold = null;
let hitStop = 0;
function unlockAudio() {
  if (audioUnlocked) return;
  audioUnlocked = true;
  unlockAudioBus().then(() => { setSfxGain(muted ? 0 : 1); playMusic("menu"); }).catch(() => {});
}
function applyMusicGain() {
  setMusicGain(muted ? 0 : musicVol * musicScale);
}
function playMusic(which, scale = 1) {
  musicScale = scale;
  if (!audioUnlocked) return;
  unlockAudioBus().then(() => {
    applyMusicGain();
    if (musicMode === which) return;
    musicMode = which;
    return playMusicTrack(which);
  }).catch(() => {});
}
function biomeOf(map) {
  return ["meadow", "desert", "snow"][map] || "meadow";
}
function playSfx(name, x, z) {
  if (muted || !audioUnlocked) return;
  let vol = sfxVol;
  let pan = 0;
  if (x != null && board.camera) {
    const dx = x * 1.02 - board.camera.position.x;
    const dz = z * 1.02 - board.camera.position.z;
    vol *= Math.max(0.18, 1 - Math.hypot(dx, dz) / 42);
    pan = Math.max(-0.85, Math.min(0.85, dx / 18));
  }
  playSfxBus(name, { volume: vol, pan }).catch(() => {});
}

let wasmLoaded;
const wasmReady = new Promise((r) => { wasmLoaded = r; });
async function loadWasm() {
  const buf = await (await fetch("/td.wasm")).arrayBuffer();
  const { instance } = await WebAssembly.instantiate(buf, {});
  wasm = instance.exports;
  if (wasm.__wasm_call_ctors) wasm.__wasm_call_ctors();
}

let worldPtr = 0;
let worldCap = 0;
let hudPtr = 0;
let hudCap = 0;
let sfxPtr = 0;
let sfxCap = 0;

function ensureBuf(kind, len) {
  const capName = kind === "world" ? "worldCap" : kind === "hud" ? "hudCap" : "sfxCap";
  let ptr = kind === "world" ? worldPtr : kind === "hud" ? hudPtr : sfxPtr;
  let cap = kind === "world" ? worldCap : kind === "hud" ? hudCap : sfxCap;
  if (ptr && cap >= len) return ptr;
  if (ptr) wasm.blood_free(ptr, cap);
  cap = Math.max(len, 4096);
  ptr = wasm.blood_alloc(cap, 16) >>> 0;
  if (kind === "world") { worldPtr = ptr; worldCap = cap; }
  else if (kind === "hud") { hudPtr = ptr; hudCap = cap; }
  else { sfxPtr = ptr; sfxCap = cap; }
  return ptr;
}

const views = { world: null, hud: null, sfx: null };

function copyOut(lenFn, copyFn, kind = "world") {
  const len = lenFn(handle);
  if (!len) return new Uint8Array();
  const ptr = ensureBuf(kind, len);
  const n = copyFn(handle, ptr, len);
  let view = views[kind];
  if (!view || view.buffer !== wasm.memory.buffer || view.byteOffset !== ptr || view.byteLength !== n) {
    view = new Uint8Array(wasm.memory.buffer, ptr, n);
    views[kind] = view;
  }
  return view;
}

const worldScratch = {
  map: 0,
  tiles: new Uint8Array(160),
  enemies: [],
  towers: [],
  shots: [],
  particles: [],
  floats: [],
};

function slot(list, i, blank) {
  if (!list[i]) list[i] = blank();
  return list[i];
}


function parseWorld(bytes) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let o = 0;
  const u32 = () => { const x = v.getUint32(o, true); o += 4; return x; };
  const u16 = () => { const x = v.getUint16(o, true); o += 2; return x; };
  const u8 = () => bytes[o++];
  const f32 = () => { const x = v.getFloat32(o, true); o += 4; return x; };
  if (u32() !== 0x31574454) return null;
  worldScratch.map = u32();
  const book = isPainted(worldScratch.map) ? seen3 : seen;
  for (let i = 0; i < 160; i++) worldScratch.tiles[i] = u8();
  const en = u16();
  worldScratch.enemies.length = en;
  for (let i = 0; i < en; i++) {
    const enemy = slot(worldScratch.enemies, i, () => ({ id: 0, kind: 0, x: 0, y: 0, dist: 0, hp: 0, max: 0, flash: 0, slow: 0 }));
    enemy.id = u8(); enemy.kind = u8(); enemy.x = f32(); enemy.y = f32(); enemy.dist = f32();
    enemy.hp = f32(); enemy.max = f32(); enemy.flash = f32(); enemy.slow = f32();
    const met = book === seen3 && camp.inQuest() && camp.meetFoe(enemy.kind);
    if (met && enemy.kind !== 0) debuts.push(enemy.kind);
    if (!book.enemies.includes(enemy.kind) && (book !== seen3 || enemy.kind < ROSTER_FOES.length)) {
      book.enemies.push(enemy.kind); seenDirty = true;
      if (book === seen3 && enemy.kind !== 0 && !camp.inQuest()) debuts.push(enemy.kind);
    }
  }
  const tn = u16();
  worldScratch.towers.length = tn;
  for (let i = 0; i < tn; i++) {
    const tower = slot(worldScratch.towers, i, () => ({ id: 0, kind: 0, tier: 0, col: 0, row: 0, x: 0, y: 0, angle: 0 }));
    tower.id = u8(); tower.kind = u8(); tower.tier = u8(); tower.col = u8(); tower.row = u8();
    tower.x = f32(); tower.y = f32(); tower.angle = f32();
    if (!book.towers.includes(tower.kind)) { book.towers.push(tower.kind); seenDirty = true; }
  }
  if (seenDirty) {
    saveJSON(book === seen3 ? "td.compendium.v3" : "td.compendium.v2", book);
    if (book === seen3) noteSaved();
    seenDirty = false;
    if (book === seen3 ? seen3.towers.length >= ROSTER_TOWERS.length && seen3.enemies.length >= ROSTER_FOES.length : seen.towers.length >= 5 && seen.enemies.length >= 6) unlockAch("book");
  }
  const sn = u16();
  worldScratch.shots.length = sn;
  for (let i = 0; i < sn; i++) {
    const shot = slot(worldScratch.shots, i, () => ({ kind: 0, x: 0, y: 0, tx: 0, ty: 0 }));
    shot.kind = u8(); shot.x = f32(); shot.y = f32(); shot.tx = f32(); shot.ty = f32();
  }
  const pn = u16();
  worldScratch.particles.length = pn;
  for (let i = 0; i < pn; i++) {
    const p = slot(worldScratch.particles, i, () => ({ kind: 0, x: 0, y: 0, life: 0, size: 0 }));
    p.kind = u8(); p.x = f32(); p.y = f32(); p.life = f32(); p.size = f32();
  }
  const fn = u16();
  worldScratch.floats.length = fn;
  for (let i = 0; i < fn; i++) {
    const f = slot(worldScratch.floats, i, () => ({ kind: 0, x: 0, y: 0, value: 0, life: 0 }));
    f.kind = u8(); f.x = f32(); f.y = f32(); f.value = u32(); f.life = f32();
  }
  worldScratch.layout = null;
  worldScratch.v3 = false;
  if (o < bytes.byteLength && u8() === 3) readWorld3(bytes, o, worldScratch);
  return worldScratch;
}

const hudScratch = {
  gold: 0, lives: 0, wave: 0, maxWave: 0,
  phase: 0, speed: 1, paused: 0, waveActive: 0,
  countdown: 0, selectedKind: -1, selectedTower: -1,
  hoverCol: -1, hoverRow: -1, canPlace: 0,
  map: 0, diff: 0, kills: 0, leaked: 0, shake: 0,
  preview: [0, 0, 0, 0, 0, 0],
  hasSel: 0,
  sel: { kind: 0, tier: 0, mode: 0, upgrade: 0, sell: 0, damage: 0, range: 0, cooldown: 0 },
  costs: [0, 0, 0, 0, 0],
};

function parseHud(bytes) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let o = 0;
  const u32 = () => { const x = v.getUint32(o, true); o += 4; return x; };
  const i32 = () => { const x = v.getInt32(o, true); o += 4; return x; };
  const u8 = () => bytes[o++];
  const f32 = () => { const x = v.getFloat32(o, true); o += 4; return x; };
  const hud = hudScratch;
  hud.gold = u32(); hud.lives = u32(); hud.wave = u32(); hud.maxWave = u32();
  hud.phase = u8(); hud.speed = u8(); hud.paused = u8(); hud.waveActive = u8();
  hud.countdown = f32(); hud.selectedKind = i32(); hud.selectedTower = i32();
  hud.hoverCol = i32(); hud.hoverRow = i32(); hud.canPlace = u8();
  hud.map = u32(); hud.diff = u32(); hud.kills = u32(); hud.leaked = u32(); hud.shake = f32();
  for (let i = 0; i < 6; i++) hud.preview[i] = u8();
  hud.hasSel = u8();
  if (hud.hasSel) {
    hud.sel.kind = u8(); hud.sel.tier = u8(); hud.sel.mode = u8();
    hud.sel.upgrade = u32(); hud.sel.sell = u32();
    hud.sel.damage = f32(); hud.sel.range = f32(); hud.sel.cooldown = f32();
  }
  for (let i = 0; i < 5; i++) hud.costs[i] = u32();
  hud.v3 = false;
  if (o >= bytes.byteLength) hud.run = hud.quest = null;
  if (o < bytes.byteLength) return readHud3(bytes, o, hud);
  hud.costs.length = 5; hud.preview.length = 6;
  return hud;
}

function refreshHud() {
  if (!wasm || !handle) return null;
  const bytes = copyOut(wasm.td_hud_len, wasm.td_hud_copy, "hud");
  if (bytes.length < 16) return null;
  const hud = parseHud(bytes);
  document.getElementById("gold").textContent = hud.gold;
  document.getElementById("lives").textContent = hud.lives;
  if (lastLives != null && hud.lives < lastLives) {
    const hurt = document.getElementById("hurt");
    hurt.hidden = false;
    hurt.classList.add("on");
    buzz(30);
    setTimeout(() => hurt.classList.remove("on"), 220);
  }
  lastLives = hud.lives;
  if (lastGold != null && hud.gold > lastGold) flyCoin();
  lastGold = hud.gold;
  document.getElementById("wave").textContent = hud.maxWave ? `${hud.wave}/${hud.maxWave}` : `${hud.wave}`;
  if (!hud.maxWave && hud.wave >= 25) unlockAch("endless");
  const speedBtn = document.getElementById("btn-speed").querySelector(".btn-label");
  if (speedBtn) speedBtn.textContent = `${hud.speed || 1}x`;
  const pauseBtn = document.getElementById("btn-pause");
  const pauseLabel = pauseBtn.querySelector(".btn-label");
  const pauseIcon = pauseBtn.querySelector(".btn-icon");
  const paused = !!hud.paused;
  if (pauseLabel) pauseLabel.textContent = paused ? "Play" : "Pause";
  pauseBtn.setAttribute("aria-label", paused ? "Play" : "Pause");
  const pauseSrc = icon(paused ? "play" : "pause");
  if (pauseIcon && pauseIcon.getAttribute("src") !== pauseSrc) pauseIcon.src = pauseSrc;
  board.setShake(shakeAllowed() ? hud.shake : 0);
  board.setHud(hud);
  const fps = document.getElementById("fps");
  if (new URLSearchParams(location.search).has("debug")) {
    fps.hidden = false;
    fps.textContent = `${board.fps.toFixed(0)} fps · ${window.__draws || 0} draws`;
  }
  const previewEl = document.getElementById("preview");
  if (hud.v3) {
    paintPreview3(previewEl, hud);
    document.getElementById("btn-wave").classList.toggle("ready", !hud.waveActive);
    announce3();
  } else {
    previewEl.hidden = false;
    previewEl.textContent = hud.waveActive ? "Wave underway" : `Next ${hud.preview.filter((n) => n).join(" · ") || "0"}`;
  }
  paintRunUi(hud, running);
  document.getElementById("fps").hidden = !new URLSearchParams(location.search).has("debug");
  document.querySelectorAll(".dock .tower-card").forEach((btn) => {
    const i = +btn.dataset.kind;
    if (i >= hud.costs.length) return;
    btn.hidden = locked(hud, i);
    btn.classList.toggle("active", hud.selectedKind === i);
    const price = btn.querySelector(".btn-cost");
    if (price) {
      [...price.childNodes].forEach((node) => { if (node.nodeName !== "IMG") node.remove(); });
      const num = document.createElement("b");
      num.textContent = `${hud.costs[i]}`;
      price.append(num);
    }
    btn.classList.toggle("poor", hud.costs[i] > hud.gold);
  });
  if (hud.quest) camp.paintSpells(hud, world?.ward || 0);
  else {
    document.getElementById("btn-meteor").classList.toggle("poor", hud.gold < 45);
    document.getElementById("btn-guard").classList.toggle("poor", hud.gold < 35 || (hud.v3 && world?.ward > 0));
  }
  const sheet = document.getElementById("inspect");
  if (hud.hasSel) {
    sheet.hidden = false;
    const selTower = board.painted && world ? world.towers.find((t) => t.id === hud.selectedTower) : null;
    const rc = selTower ? selTower.col : hud.hoverCol;
    const rr = selTower ? selTower.row : hud.hoverRow;
    const rangeKey = `${rc},${rr},${hud.sel.range}`;
    if (!ghost && world && board.rangeKey !== rangeKey && (!board.painted || selTower)) {
      board.showRange(rc, rr, hud.sel.range, world.tiles);
      board.rangeKey = rangeKey;
    }
    if (hud.selectedTower !== lastSelected) { lastSelected = hud.selectedTower; if (hud.v3) { armed = null; endRally(); } }
    document.getElementById("inspect-name").textContent = hud.v3 ? towerName(hud.sel.kind, hud.sel.tier) : TOWERS[hud.sel.kind].name;
    const tier = document.getElementById("inspect-tier");
    tier.setAttribute("aria-label", `Tier ${Math.min(4, hud.sel.tier + 1)}`);
    tier.innerHTML = (hud.v3 ? [0, 1, 2, 3] : [0, 1, 2]).map((i) => `<i class="${i <= hud.sel.tier ? "on" : ""}${i === 3 ? " spec" : ""}"></i>`).join("");
    paintInspect3(hud, armed, rallying);
    const modes = ["First", "Last", "Strong", "Close", "Weak"];
    document.getElementById("inspect-stats").textContent = hud.v3 ? stats3(hud.sel, hud.run) : inspectStats(hud.sel);
    const aim = document.getElementById("btn-aim");
    if (aim) {
      aim.querySelector(".btn-label").textContent = modes[hud.sel.mode] || "First";
      aim.setAttribute("aria-label", `Target: ${modes[hud.sel.mode] || "First"}`);
    }
    const upgradeBtn = document.getElementById("btn-upgrade");
    const sellBtn = document.getElementById("btn-sell");
    const upgradeCost = upgradeBtn.querySelector(".btn-cost");
    const sellCost = sellBtn.querySelector(".btn-cost");
    const maxed = !hud.sel.upgrade;
    const poor = hud.sel.upgrade > hud.gold;
    if (maxed && armed === "upgrade") armed = null;
    if (hud.sel.tier !== 2 && armed?.startsWith("spec")) armed = null;
    upgradeBtn.classList.toggle("locked", maxed);
    upgradeBtn.classList.toggle("poor", poor && !maxed);
    setIcon(upgradeBtn, "upgrade");
    if (upgradeCost) {
      upgradeCost.hidden = maxed;
      [...upgradeCost.childNodes].forEach((node) => { if (node.nodeName !== "IMG") node.remove(); });
      const num = document.createElement("b");
      num.textContent = maxed ? "" : `${hud.sel.upgrade}`;
      upgradeCost.append(num);
    }
    upgradeBtn.querySelector(".btn-label").textContent = maxed ? (hud.run && hud.sel.tier === 2 ? "Locked" : "Max") : armed === "upgrade" ? "OK" : hud.run && hud.sel.tier > 2 ? "Train" : "Upgrade";
    if (sellCost) {
      if (armed !== "sell") {
        [...sellCost.childNodes].forEach((node) => { if (node.nodeName !== "IMG") node.remove(); });
        const num = document.createElement("b");
        num.textContent = `${hud.sel.sell}`;
        sellCost.append(num);
      }
    }
    sellBtn.querySelector(".btn-label").textContent = armed === "sell" ? "OK" : "Sell";
    setIcon(sellBtn, "sell");
    lastInspectHud = hud;
    placeInspect(hud);
  } else {
    sheet.hidden = true;
    lastInspectHud = null;
    lastSelected = -1;
    armed = null;
    endRally();
    if (!ghost && !pendingPlot) board.clearMarks();
  }
  board.setBuildGrid(hud.selectedKind >= 0 || !!ghost);
  const banner = document.getElementById("banner");
  if ((hud.phase === 1 || hud.phase === 2) && hud.quest) {
    sheet.hidden = true;
    lastInspectHud = null;
    if (!stingerPlayed) {
      stingerPlayed = true;
      playStinger(hud.phase === 1 ? "victory" : "defeat").catch(() => {});
      clearGhost(); endRally();
      if (aimingMeteor) { aimingMeteor = false; document.getElementById("btn-meteor").classList.remove("active"); }
      document.getElementById("hint").hidden = true;
      document.getElementById("toast").hidden = true;
      const r = camp.questEnds(hud);
      if (r?.won) { unlockAch("hold"); if (r.stars >= 3) unlockAch("stars"); document.getElementById("toast").hidden = true; }
    }
    running = false;
  } else if (hud.phase === 1 || hud.phase === 2) {
    banner.hidden = false;
    sheet.hidden = true;
    lastInspectHud = null;
    if (!hud.run) document.getElementById("banner-title").textContent = hud.phase === 1 ? (paintedTheme ? "The realm holds." : "The island holds.") : "The gate fell.";
    if (!stingerPlayed) {
      stingerPlayed = true;
      if (hud.run) recordRun(hud);
      playStinger(hud.phase === 1 ? "victory" : "defeat").catch(() => {});
      if (hud.phase === 1) recordWin(hud);
    }
    running = false;
  } else banner.hidden = true;
  if (running && world) {
    const boss = hud.waveActive && hud.wave > 0 && (hud.quest ? hud.quest.boss : hud.wave % 5 === 0);
    playMusic(boss ? "boss" : biomeOf(hud.quest && camp.questMusic() >= 0 ? camp.questMusic() : world.map), 1);
  }
  return hud;
}

let lastSelected = -1;
let runInfo = null;
const debuts = [];
let bossCue = "";
function announce3() {
  if (!running) return;
  const boss = world?.v3 && world.enemies.find((e) => ROSTER_FOES[e.kind]?.boss && e.state === FOE.WINDUP);
  const cue = boss ? `${boss.uid}:${boss.ability}` : "";
  if (cue && cue !== bossCue) {
    showToast({ [ABILITY.ROAR]: "The dragon draws breath to roar. Strike it with Meteor!", [ABILITY.BREATH]: "The dragon eyes a tower. Meteor or Guard!", [ABILITY.RAGE]: "The dragon is enraged!" }[boss.ability] || "");
  }
  bossCue = cue;
  if (!document.getElementById("boons").hidden || !document.getElementById("toast").hidden || !document.getElementById("quest-intro").hidden) return;
  const next = nextCue();
  if (next) showToast(next, 4200);
  else if (debuts.length) {
    const e = ROSTER_FOES[debuts.shift()];
    showToast(`${e.name}: ${e.threat} Counter: ${e.counter}`, 4200);
  }
}

function pumpSfx() {
  const bytes = copyOut(wasm.td_sfx_len, wasm.td_sfx_copy, "sfx");
  const focus = world && world.enemies[0];
  for (const id of bytes) if (SFX[id]) playSfx(SFX[id], focus ? focus.x : null, focus ? focus.y : null);
  wasm.td_sfx_clear(handle);
}

const SIM_STEP = 1 / 60;
let simAccum = 0;
const prevEnemy = [];

function snapshotEnemies(world) {
  if (!world) return;
  prevEnemy.length = world.enemies.length;
  for (let i = 0; i < world.enemies.length; i++) {
    const e = world.enemies[i];
    if (!prevEnemy[i]) prevEnemy[i] = { id: 0, x: 0, y: 0 };
    prevEnemy[i].id = e.id;
    prevEnemy[i].x = e.x;
    prevEnemy[i].y = e.y;
  }
}

function lerpWorld(world, t) {
  if (!world) return world;
  for (let i = 0; i < world.enemies.length; i++) {
    const dst = world.enemies[i];
    const src = prevEnemy[i];
    if (!src || src.id !== dst.id) {
      dst.rx = dst.x;
      dst.ry = dst.y;
      continue;
    }
    dst.rx = src.x + (dst.x - src.x) * t;
    dst.ry = src.y + (dst.y - src.y) * t;
  }
  return world;
}

async function frame(ts) {
  const dt = last ? Math.min(0.05, (ts - last) / 1000) : 0.016;
  last = ts;
  const cpu0 = performance.now();
  if (world && !board.painted && world.enemies.some((e) => e.flash > 0.08)) hitStop = 0.05;
  if (hitStop > 0) hitStop -= dt;
  if (handle && running) {
    simAccum += hitStop > 0 ? dt * 0.25 : dt;
    let steps = 0;
    while (simAccum >= SIM_STEP && steps < 4) {
      snapshotEnemies(world);
      wasm.td_tick(handle, SIM_STEP * 1000);
      simAccum -= SIM_STEP;
      steps++;
    }
  }
  if (camp.inCampMenu()) {
    // the menus cover the battlefield
    requestAnimationFrame(frame);
    return;
  }
  if (handle) {
    const bytes = copyOut(wasm.td_world_len, wasm.td_world_copy, "world");
    world = parseWorld(bytes);
    if (world && world.map !== builtMap) {
      builtMap = world.map;
      const layout = world.layout;
      if (layout?.gen) {
        // let the loading notice paint before the map is composed
        showToast("Scouting the land...", 20000);
        await new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)));
      }
      await board.buildMap(world.tiles.slice(), world.map, layout);
      if (layout?.gen) {
        document.getElementById("toast").hidden = true;
        if (localStorage.getItem("td.hint.v1") && !camp.inQuest()) showToast(`Endless run. Seed ${layout.seed}`, 2600);
        last = performance.now();
      }
      if (camp.inQuest()) {
        const hud = parseHud(copyOut(wasm.td_hud_len, wasm.td_hud_copy, "hud"));
        camp.questBegins(hud);
        board.setHud(hud);
        board.snapDusk();
      }
    }
    const alpha = Math.max(0, Math.min(1, simAccum / SIM_STEP));
    if (world) await board.sync(lerpWorld(world, alpha), dt);
    if (world) board.syncBuildGrid(world.tiles, world.towers);
    refreshHud();
    pumpSfx();
  }
  board.render(dt, world);
  tickPreview(ts);
  if (ghost) placeConfirmAt(ghost.col, ghost.row);
  else document.getElementById("place-confirm").hidden = true;
  window.__frameMs = performance.now() - cpu0;
  requestAnimationFrame(frame);
}

async function startGame(map, diff, seed, setup = []) {
  unlockAudio();
  if (!wasm) await wasmReady;
  stingerPlayed = false;
  playMusic(biomeOf(map >= QUEST_MAP && camp.questMusic() >= 0 ? camp.questMusic() : map), 1);
  if (handle) wasm.td_destroy(handle);
  const endless = setting("endless") ? 4 : 0;
  const query = new URLSearchParams(location.search);
  const sandbox = query.has("test") && query.has("sandbox") ? 8 : 0;
  handle = wasm.td_create(map, diff | endless | sandbox, seed ?? (Date.now() & 0xffffffff) >>> 0);
  for (const [a, v] of setup) wasm.td_action(handle, a, v);
  resetRunUi();
  const quest = map >= QUEST_MAP && map < 1000;
  camp.resetQuest(quest);
  hintSteps[4].text = quest ? "Meteor is free and recharges. Tap Meteor, then tap the road." : "Meteor costs 45 gold. Tap Meteor, then tap the road.";
  runInfo = map >= GEN_MAP && !quest ? { map, diff, seed } : null;
  const url = new URL(location.href);
  if (url.searchParams.has("seed")) {
    if (runInfo) url.searchParams.set("seed", seed);
    else for (const k of ["seed", "depth", "diff"]) url.searchParams.delete(k);
    history.replaceState(null, "", url);
  }
  window.__tdBoard = board;
  if (query.has("test")) window.__td = { act: (a, v = 0) => wasm.td_action(handle, a, v), point: (x, y, k = 0) => wasm.td_pointer(handle, x, y, k), tick: (ms) => wasm.td_tick(handle, ms), world: () => world, hud: () => hudScratch, read: () => parseWorld(copyOut(wasm.td_world_len, wasm.td_world_copy, "world")), readHud: () => parseHud(copyOut(wasm.td_hud_len, wasm.td_hud_copy, "hud")) };
  applyTheme(isPainted(map)).catch(() => {});
  lastLives = null;
  lastGold = null;
  wasm.td_tick(handle, 0);
  builtMap = -1;
  running = true;
  document.getElementById("title").hidden = true;
  document.getElementById("maps").hidden = true;
  document.getElementById("map-max").hidden = true;
  previewOn = false;
  clearGhost();
  endRally();
  debuts.length = 0;
  if (aimingMeteor) { aimingMeteor = false; document.getElementById("btn-meteor").classList.remove("active"); }
  document.getElementById("btn-hint-skip").hidden = false;
  if (localStorage.getItem("td.hint.v1")) document.getElementById("hint").hidden = true;
  document.getElementById("hud").hidden = false;
  startTutorial();
}

let portraitTurn = 0;
async function showPortrait(kind, isEnemy, level) {
  if (portraitStop) portraitStop();
  portraitStop = null;
  const turn = ++portraitTurn;
  const canvasEl = document.getElementById("portrait");
  const stop = await portrait(canvasEl, kind, isEnemy, !!paintedTheme, level);
  if (turn !== portraitTurn) stop?.(); else portraitStop = stop;
}

function fillCompendium() {
  const root = document.getElementById("compendium-body");
  if (paintedTheme) { ui3Ready.then(() => fillBook3(root, showPortrait, camp.bookMarks())); return; }
  clearBook3();
  const card = (item, i, unlocked, enemy) => unlocked
    ? `<button class="entry" data-kind="${i}" data-enemy="${enemy ? 1 : 0}" type="button"><strong>${item.name}</strong><span>${item.stats}</span></button>`
    : `<article class="locked"><strong>Unknown</strong></article>`;
  root.innerHTML = `<h2>Towers</h2>${TOWERS.map((t, i) => card(t, i, seen.towers.includes(i), false)).join("")}
    <h2>Monsters</h2>${ENEMIES.map((e, i) => card(e, i, seen.enemies.includes(i), true)).join("")}`;
  root.querySelectorAll(".entry").forEach((btn) => {
    btn.onclick = () => showPortrait(+btn.dataset.kind, btn.dataset.enemy === "1");
  });
  const first = root.querySelector(".entry");
  if (first) first.click();
}

function capturePointer(el, id) {
  try { el.setPointerCapture(id); } catch { /* synthetic events have no active pointer */ }
}

function bindCamera() {
  const pointers = new Map();
  let grab = null;
  let pinch = null;
  let moved = false;
  let multi = false;
  let downAt = null;
  let pressTimer = 0;
  let lastTap = 0;
  let rightDrag = null;
  let fling = { x: 0, z: 0, t: 0 };

  const onCanvas = (type, fn, opts) => board.canvases.forEach((c) => c.addEventListener(type, fn, opts));
  const holdGround = (clientX, clientY) => {
    const now = board.groundWorld(clientX, clientY);
    if (!grab || !now) return;
    const dx = grab.x - now.x;
    const dz = grab.z - now.z;
    const t = performance.now();
    const dt = Math.max(0.008, (t - (fling.t || t)) / 1000);
    board.panWorld(dx, dz);
    fling = { x: dx / dt, z: dz / dt, t };
  };

  onCanvas("pointerdown", (ev) => {
    capturePointer(ev.currentTarget, ev.pointerId);
    pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    if (pointers.size === 1) {
      moved = false;
      multi = false;
      downAt = { x: ev.clientX, y: ev.clientY };
    } else {
      multi = true;
      moved = true;
    }
    board.dragging = true;
    board.vel.tx = 0;
    board.vel.tz = 0;
    board.snapCamera();
    grab = board.groundWorld(ev.clientX, ev.clientY);
    fling = { x: 0, z: 0, t: performance.now() };
    if (ev.button === 2) rightDrag = { x: ev.clientX, y: ev.clientY };
    pressTimer = setTimeout(() => {
      if (!moved) {
        const hit = board.groundHit(ev.clientX, ev.clientY);
        const info = document.getElementById("info");
        if (new URLSearchParams(location.search).has("debug")) {
          info.hidden = false;
          info.textContent = hit && hit.col >= 0 ? `Tile ${hit.col}, ${hit.row}` : "Drag the ground to pan.";
        }
      }
    }, 480);
  });
  onCanvas("pointermove", (ev) => {
    if (rightDrag && (ev.buttons & 2)) {
      board.goal.yaw -= (ev.clientX - rightDrag.x) * 0.008;
      board.goal.pitch += (ev.clientY - rightDrag.y) * 0.006;
      board.clampTarget();
      board.snapCamera();
      rightDrag = { x: ev.clientX, y: ev.clientY };
      moved = true;
      return;
    }
    if (!pointers.has(ev.pointerId)) {
      const hit = board.groundHit(ev.clientX, ev.clientY);
      board.hoverAt(hit);
      if (hit && handle && !board.painted) wasm.td_pointer(handle, hit.x * 64, hit.z * 64, 0);
      return;
    }
    pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    const pts = [...pointers.values()];
    if (pts.length === 1) {
      const start = grab;
      holdGround(ev.clientX, ev.clientY);
      if (start) {
        const now = board.groundWorld(ev.clientX, ev.clientY);
        if (downAt && Math.hypot(ev.clientX - downAt.x, ev.clientY - downAt.y) > 8) {
          moved = true;
          clearTimeout(pressTimer);
        }
      }
    } else if (pts.length === 2) {
      moved = true;
      multi = true;
      clearTimeout(pressTimer);
      grab = null;
      const d = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      const ang = Math.atan2(pts[1].y - pts[0].y, pts[1].x - pts[0].x);
      const midX = (pts[0].x + pts[1].x) / 2;
      const midY = (pts[0].y + pts[1].y) / 2;
      if (pinch) {
        const anchor = pinch.anchor;
        board.userZoomed = true;
        board.goal.dist *= pinch.d / Math.max(24, d);
        board.goal.yaw -= ang - pinch.ang;
        board.goal.pitch += (midY - pinch.midY) * 0.004;
        board.clampTarget();
        board.snapCamera();
        const after = board.groundWorld(midX, midY);
        if (anchor && after) board.panWorld(anchor.x - after.x, anchor.z - after.z);
      }
      pinch = { d, ang, midY, anchor: board.groundWorld(midX, midY) };
    }
  });
  const end = (ev) => {
    clearTimeout(pressTimer);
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
    if (!moved && !multi && was === 1 && handle) {
      const now = performance.now();
      const hit = board.groundHit(ev.clientX, ev.clientY);
      if (now - lastTap < 280 && hit && !(board.painted && (hit.plot || hit.chest || aimingMeteor || rallying))) {
        board.userZoomed = true;
        board.goal.tx = hit.x * 1.02;
        board.goal.tz = hit.z * 1.02;
        board.goal.dist = Math.max(9, board.goal.dist * 0.72);
        board.clampTarget();
      } else if (hit) {
        if (aimingMeteor && handle) {
          wasm.td_pointer(handle, hit.x * 64, hit.z * 64, 0);
          const ready = hudScratch.quest ? hudScratch.quest.charges > 0 : hudScratch.gold >= 45;
          wasm.td_action(handle, 12, 0);
          if (ready) board.meteor(hit.x, hit.z);
          aimingMeteor = false;
          document.getElementById("btn-meteor").classList.remove("active");
          endMeteorHint();
          board.clearMarks();
          noteTutorial("meteor");
          unlockAch("meteor");
          buzz(20);
        } else if (rallying) {
          wasm.td_pointer(handle, hit.x * 64, hit.z * 64, 0);
          const find = () => parseWorld(copyOut(wasm.td_world_len, wasm.td_world_copy, "world")).towers.find((t) => t.id === hudScratch.selectedTower);
          const before = find(), rx = before?.rx, ry = before?.ry;
          wasm.td_action(handle, ACT.RALLY, 0);
          const after = find();
          endRally();
          if (after && (after.rx !== rx || after.ry !== ry)) buzz(12);
          else showToast("Rally cancelled. Pick a marked stretch of road.");
        } else if (hit.chest) {
          wasm.td_action(handle, ACT.CHEST, 0);
          buzz(16);
        } else onBoardTap(hit);
      }
      lastTap = now;
    }
  };
  onCanvas("pointerup", end);
  onCanvas("pointercancel", end);
  onCanvas("wheel", (ev) => {
    ev.preventDefault();
    board.userZoomed = true;
    board.goal.dist *= ev.deltaY > 0 ? 1.08 : 0.92;
    board.clampTarget();
  }, { passive: false });
  onCanvas("contextmenu", (ev) => ev.preventDefault());
  window.addEventListener("keydown", (ev) => {
    if (!handle) return;
    if (ev.key === "w") board.nudgePan(0, -0.45);
    if (ev.key === "s" || ev.key === "S") board.nudgePan(0, 0.45);
    if (ev.key === "a") board.nudgePan(-0.45, 0);
    if (ev.key === "d") board.nudgePan(0.45, 0);
    if (ev.key === "q") board.goal.yaw -= 0.12;
    if (ev.key === "e") board.goal.yaw += 0.12;
    if (ev.key === "+" || ev.key === "=") { board.userZoomed = true; board.goal.dist *= 0.9; }
    if (ev.key === "-") { board.userZoomed = true; board.goal.dist *= 1.1; }
    if (ev.key === " ") { ev.preventDefault(); wasm?.td_action(handle, 7, 0); }
    if (ev.key === "Enter") wasm?.td_action(handle, 5, 0);
    if (ev.key === "Escape") {
      if (board.painted) { clearGhost(); endRally(); if (aimingMeteor) document.getElementById("btn-meteor").click(); }
      wasm?.td_action(handle, 10, 0);
    }
    if (ev.key === "u") wasm?.td_action(handle, 3, 0);
    board.clampTarget();
  });
}

let lastInspectHud = null;
let ghost = null;
let pendingPlot = null;
let armed = null;
let aimingMeteor = false;
let rallying = false;
let tipText = "";

function toggleRally() {
  if (rallying) return endRally();
  if (aimingMeteor) document.getElementById("btn-meteor").click();
  rallying = true; board.rallying = true; armed = null;
  document.getElementById("btn-hint").hidden = true;
  document.getElementById("btn-hint-skip").hidden = true;
  document.getElementById("hint").hidden = false;
  document.getElementById("hint-text").textContent = "Tap the marked road to move your soldiers.";
  document.getElementById("inspect").classList.add("rallying");
}
function endRally() {
  if (!rallying) return;
  rallying = false; board.rallying = false;
  document.getElementById("inspect").classList.remove("rallying");
  endMeteorHint();
}
function pickSpec(branch) {
  const cost = branch === 1 ? hudScratch.sel.specA : hudScratch.sel.specB;
  if (!cost) { showToast("Unlock this specialization in the Armory."); return; }
  if (cost > hudScratch.gold) { wasm.td_action(handle, ACT.SPEC, branch); return; }
  if (armed !== `spec${branch}`) { armed = `spec${branch}`; return; }
  armed = null;
  wasm.td_action(handle, ACT.SPEC, branch);
  buzz(16);
}
let hintStep = 0;
const hintSteps = [
  { text: "Drag the ground. Pinch to zoom.", wait: "next" },
  { text: "Pick Bolt from the build bar.", wait: "tower" },
  { text: "Tap grass, then confirm Place.", wait: "place" },
  { text: "Call a wave when you are ready.", wait: "wave" },
  { text: "Meteor costs 45 gold. Tap Meteor, then tap the road.", wait: "meteor" },
];
const preview = new Previews();
let previewOn = false;
let previewFocus = 0;
let previewLast = 0;
const coarse = matchMedia("(pointer: coarse)").matches;

function confirmBuilds() {
  return true;
}

function paintMapDifficulty() {
  const diff = +document.getElementById("diff").value;
  document.querySelectorAll("#diff-toggles [data-diff]").forEach((btn) => {
    const on = +btn.dataset.diff === diff;
    btn.classList.toggle("on", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  });
  document.querySelectorAll(".map-stars").forEach((el) => {
    const n = Number(localStorage.getItem(`td.stars.${el.dataset.stars}.${diff}`) || 0);
    el.innerHTML = [0, 1, 2].map((i) => `<span class="${i < n ? "star-on" : "star-off"}">★</span>`).join("");
  });
}

function currentMapSlide() {
  const carousel = document.getElementById("map-carousel");
  const slides = [...carousel.querySelectorAll(".map-slide")];
  const box = carousel.getBoundingClientRect();
  const mid = box.left + box.width / 2;
  let best = 0;
  let bestDist = Infinity;
  slides.forEach((slide, i) => {
    const rect = slide.getBoundingClientRect();
    const center = rect.left + rect.width / 2;
    const dist = Math.abs(center - mid);
    if (dist < bestDist) { bestDist = dist; best = i; }
  });
  return best;
}

function syncMapCarousel() {
  const map = currentMapSlide();
  previewFocus = map;
  document.querySelectorAll("#map-dots button").forEach((dot, i) => dot.classList.toggle("on", i === map));
  document.getElementById("btn-map-play").dataset.start = String(map);
  camp.paintQuick(map);
  const name = document.getElementById("map-focus-name");
  const stars = document.getElementById("map-focus-stars");
  if (name) name.textContent = MAPS[map] || MAPS[0];
  if (stars) {
    stars.dataset.stars = String(map);
    const diff = +document.getElementById("diff").value;
    const n = Number(localStorage.getItem(`td.stars.${map}.${diff}`) || 0);
    stars.innerHTML = [0, 1, 2].map((i) => `<span class="${i < n ? "star-on" : "star-off"}">★</span>`).join("");
  }
}

function centerMapCarousel() {
  const carousel = document.getElementById("map-carousel");
  const slide = carousel.querySelector(`.map-slide[data-map="${previewFocus}"]`) || carousel.querySelector(".map-slide");
  if (!slide) return;
  const box = carousel.getBoundingClientRect();
  const rect = slide.getBoundingClientRect();
  carousel.scrollLeft += (rect.left + rect.width / 2) - (box.left + box.width / 2);
  syncMapCarousel();
}

function paintSimToggles() {
  document.querySelectorAll("#sim-toggles [data-sim]").forEach((btn) => {
    const on = +btn.dataset.sim === preview.simKind;
    btn.classList.toggle("active", on);
    btn.classList.toggle("on", on);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
  });
}

function hideRangeHint() {
  const hint = document.getElementById("range-hint");
  if (hint) hint.hidden = true;
  if (localStorage.getItem("td.rangehint.v1") === "1") return;
  localStorage.setItem("td.rangehint.v1", "1");
  noteSaved();
}

function showRangeHint() {
  const hint = document.getElementById("range-hint");
  if (!hint) return;
  hint.hidden = localStorage.getItem("td.rangehint.v1") === "1";
}

async function armSim(kind) {
  const view = preview.maps[previewFocus];
  const canvas = document.getElementById("map-max-canvas");
  if (!view || !canvas) return;
  if (view.draft) preview.commitDraft(view);
  const hit = preview.centerTile(view, canvas);
  await preview.setDraft(view, kind, hit.col, hit.row, TOWERS[kind].range);
  paintSimToggles();
  hideRangeHint();
}

function canvasOnScreen(canvas) {
  const r = canvas.getBoundingClientRect();
  return r.width > 8 && r.bottom > 0 && r.top < window.innerHeight && r.right > 0 && r.left < window.innerWidth;
}

function buildable(col, row) {
  if (!world || col < 0 || row < 0 || col > 15 || row > 9) return false;
  const tile = world.tiles[row * 16 + col];
  if (tile !== 0 && tile !== 6) return false;
  return !world.towers.some((t) => t.col === col && t.row === row);
}

function placeConfirmAt(col, row) {
  const box = document.getElementById("place-confirm");
  const at = board.screenOf(col, row);
  box.hidden = false;
  const topbar = document.querySelector(".topbar")?.getBoundingClientRect();
  const rail = document.getElementById("actions")?.getBoundingClientRect();
  const actions = paintedTheme ? null : rail;
  const dock = document.getElementById("dock");
  let dockBox = dock && getComputedStyle(dock).display !== "none" ? dock.getBoundingClientRect() : null;
  if (paintedTheme && rail && (!dockBox || rail.top < dockBox.top)) dockBox = rail;
  const w = box.offsetWidth || 168;
  const h = box.offsetHeight || 84;
  const preview = document.getElementById("preview");
  const previewBox = !paintedTheme && preview && getComputedStyle(preview).display !== "none" ? preview.getBoundingClientRect() : null;
  const sysTop = paintedTheme && window.innerHeight > 500 && window.innerWidth <= 820 ? document.getElementById("sysbar").getBoundingClientRect().bottom + 8 : 0;
  const minTop = Math.max(8, (topbar ? topbar.bottom : 0) + 8, sysTop);
  const maxLeft = Math.max(8, (actions ? actions.left : window.innerWidth) - w - 8);
  const maxTop = Math.max(minTop, (dockBox ? dockBox.top : window.innerHeight) - h - 8);
  let left = Math.max(8, Math.min(at.x + 28, maxLeft));
  let top = Math.max(minTop, Math.min(at.y - h - 8, maxTop));
  if (paintedTheme) {
    // sit clear of the tower body, flipping sides at the screen edge
    const gap = Math.max(34, (board.screenOf(col + 0.6, row).x - at.x));
    left = at.x + gap + w <= window.innerWidth - 8 ? at.x + gap : Math.max(8, at.x - gap - w);
    top = Math.max(minTop, Math.min(at.y - h * 0.75, maxTop));
  }
  if (previewBox && left < previewBox.right && left + w > previewBox.left && top < previewBox.bottom && top + h > previewBox.top) {
    const leftOfPreview = previewBox.left - w - 8;
    if (leftOfPreview >= 8) left = leftOfPreview;
    else top = Math.min(maxTop, previewBox.bottom + 8);
  }
  box.style.left = `${Math.round(left)}px`;
  box.style.top = `${Math.round(top)}px`;
}

async function showGhost(kind, col, row) {
  if (board.painted && !buildable(col, row)) {
    if (ghost) return;
    wasm.td_action(handle, 10, 0);
    if (col >= 0) wasm.td_pointer(handle, (col + 0.5) * 64, (row + 0.5) * 64, 1);
    return;
  }
  ghost = { kind, col, row };
  board.setBuildGrid(true);
  const valid = buildable(col, row);
  await board.setGhost(kind, col, row, valid, TOWERS[kind].range, world.tiles);
  placeConfirmAt(col, row);
}

function clearGhost() {
  const toast = document.getElementById("toast");
  if (tipText && toast.textContent === tipText) { toast.hidden = true; tipText = ""; }
  ghost = null;
  pendingPlot = null;
  board.clearMarks();
  board.setBuildGrid(false);
  document.getElementById("place-confirm").hidden = true;
}

function commitPlace() {
  if (!ghost || !handle) return;
  wasm.td_pointer(handle, (ghost.col + 0.5) * 64, (ghost.row + 0.5) * 64, 0);
  wasm.td_action(handle, 2, 0);
  if (board.painted) {
    // one tower per pick: leave build mode and keep the new tower selected
    const built = parseHud(copyOut(wasm.td_hud_len, wasm.td_hud_copy, "hud")).selectedTower;
    if (built >= 0) wasm.td_action(handle, 9, built);
  }
  buzz(12);
  clearGhost();
  noteTutorial("place");
  unlockAch("tower");
}

function onBoardTap(hit) {
  const col = hit.col;
  const row = hit.row;
  const hud = refreshHud();
  if (hud && hud.selectedKind >= 0) {
    showGhost(hud.selectedKind, col, row);
    return;
  }
  if (board.painted) {
    if (col < 0) { pendingPlot = null; if (hud?.hasSel) wasm.td_action(handle, 10, 0); }
    else if (buildable(col, row)) {
      if (hud?.hasSel) wasm.td_action(handle, 10, 0);
      pendingPlot = { col, row };
      board.markPlot(col, row);
      const dock = document.getElementById("dock");
      dock.classList.remove("nudge"); void dock.offsetWidth; dock.classList.add("nudge");
    } else { pendingPlot = null; wasm.td_pointer(handle, (col + 0.5) * 64, (row + 0.5) * 64, 1); }
    return;
  }
  wasm.td_pointer(handle, hit.x * 64, hit.z * 64, 1);
}

function tilesFor(map) {
  const h = wasm.td_create(map, 1, 1);
  wasm.td_tick(h, 0);
  const len = wasm.td_world_len(h);
  const ptr = wasm.blood_alloc(len, 16) >>> 0;
  const n = wasm.td_world_copy(h, ptr, len);
  const bytes = new Uint8Array(wasm.memory.buffer, ptr, n).slice();
  wasm.blood_free(ptr, len);
  wasm.td_destroy(h);
  const w = parseWorld(bytes);
  return { tiles: w.tiles.slice(), layout: w.layout };
}

async function openMaps() {
  document.getElementById("maps").hidden = false;
  paintMapDifficulty();
  previewFocus = 0;
  requestAnimationFrame(() => centerMapCarousel());
  syncMapCarousel();
  previewOn = true;
  for (const map of [0, 1, 2]) {
    try { const { tiles, layout } = tilesFor(map); await preview.load(map, tiles, layout); }
    catch (err) { console.warn("preview", map, err); }
  }
  showStars();
  paintMapDifficulty();
  centerMapCarousel();
}

function tickPreview(ts) {
  if (!previewOn) return;
  const dt = previewLast ? Math.min(0.05, (ts - previewLast) / 1000) : 0.016;
  previewLast = ts;
  const max = document.getElementById("map-max");
  for (const map of [0, 1, 2]) {
    const view = preview.maps[map];
    if (!view) continue;
    const canvas = document.querySelector(`.map-live[data-map="${map}"]`);
    view.asleep = max.hidden && !(canvas && canvasOnScreen(canvas));
  }
  preview.tick(dt);
  if (!max.hidden) {
    const canvas = document.getElementById("map-max-canvas");
    const view = preview.maps[previewFocus];
    const dpr = view?.painted ? Math.min(devicePixelRatio || 1, 2) : 1;
    const cw = Math.round(Math.max(320, canvas.clientWidth || window.innerWidth) * dpr);
    const ch = Math.round(Math.max(180, canvas.clientHeight || window.innerHeight) * dpr);
    if (!view?.painted || canvas.width !== cw || canvas.height !== ch) { canvas.width = cw; canvas.height = ch; }
    if (view) preview.draw(view, canvas);
    return;
  }
  document.querySelectorAll(".map-live").forEach((canvas) => {
    if (!canvasOnScreen(canvas)) return;
    const view = preview.maps[+canvas.dataset.map];
    if (!view) return;
    const dpr = view.painted ? Math.min(devicePixelRatio || 1, 2) : 1;
    const w = Math.max(160, Math.round(canvas.clientWidth * dpr));
    const h = Math.max(100, Math.round(canvas.clientHeight * dpr));
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    preview.draw(view, canvas);
  });
}

function bindPreviewCanvas(canvas, mapOf) {
  let last = null;
  let pinch = 0;
  let dragged = false;
  canvas.addEventListener("pointerdown", (ev) => {
    capturePointer(canvas, ev.pointerId);
    last = { x: ev.clientX, y: ev.clientY };
    dragged = false;
    const view = preview.maps[mapOf()];
    if (view) view.held = true;
  });
  canvas.addEventListener("pointermove", (ev) => {
    const view = preview.maps[mapOf()];
    if (!view || !last) return;
    const dist = Math.hypot(ev.clientX - last.x, ev.clientY - last.y);
    if (dist > 6) dragged = true;
    if (preview.simKind >= 0 && canvas.id === "map-max-canvas" && view.draft) {
      const hit = preview.hitTile(view, canvas, ev.clientX, ev.clientY);
      if (hit) preview.moveDraft(view, hit.col, hit.row, TOWERS[preview.simKind].range);
      return;
    }
    view.yaw -= (ev.clientX - last.x) * 0.008;
    view.pitch = Math.max(0.45, Math.min(1.2, view.pitch + (ev.clientY - last.y) * 0.006));
    last = { x: ev.clientX, y: ev.clientY };
  });
  canvas.addEventListener("pointerup", (ev) => {
    const view = preview.maps[mapOf()];
    if (view) view.held = false;
    if (preview.simKind >= 0 && canvas.id === "map-max-canvas" && view && !dragged) {
      const hit = preview.hitTile(view, canvas, ev.clientX, ev.clientY);
      if (hit) {
        if (view.draft) preview.moveDraft(view, hit.col, hit.row, TOWERS[preview.simKind].range);
        else preview.setDraft(view, preview.simKind, hit.col, hit.row, TOWERS[preview.simKind].range);
      }
    }
    last = null;
    dragged = false;
  });
  canvas.addEventListener("wheel", (ev) => {
    ev.preventDefault();
    const view = preview.maps[mapOf()];
    if (!view) return;
    view.dist = Math.max(10, Math.min(28, view.dist * (ev.deltaY > 0 ? 1.08 : 0.92)));
  }, { passive: false });
  canvas.addEventListener("touchmove", (ev) => {
    if (ev.touches.length !== 2) return;
    const view = preview.maps[mapOf()];
    if (!view) return;
    const d = Math.hypot(ev.touches[0].clientX - ev.touches[1].clientX, ev.touches[0].clientY - ev.touches[1].clientY);
    if (pinch) view.dist = Math.max(10, Math.min(28, view.dist * (pinch / Math.max(24, d))));
    pinch = d;
  }, { passive: true });
  canvas.addEventListener("touchend", () => { pinch = 0; });
}

function bindSim(btn) {
  btn.onclick = () => { armSim(+btn.dataset.sim); };
}

function bindCard(btn) {
  btn.onclick = () => {
    unlockAudio();
    endRally();
    if (handle) wasm.td_action(handle, 1, +btn.dataset.kind);
    noteTutorial("tower");
    const kind = +btn.dataset.kind;
    if (paintedTheme && !seen3.towers.includes(kind) && localStorage.getItem("td.hint.v1")) showToast(tipText = `${TOWERS[kind].name}: ${TOWERS[kind].stats}`, 3000);
    if (pendingPlot && board.painted) { const p = pendingPlot; pendingPlot = null; showGhost(+btn.dataset.kind, p.col, p.row); }
  };
  btn.addEventListener("pointerdown", (ev) => {
    capturePointer(btn, ev.pointerId);
    btn.dataset.drag = "1";
  });
  btn.addEventListener("pointerup", (ev) => {
    if (btn.dataset.drag !== "1" || !handle || !world) return;
    btn.dataset.drag = "0";
    const hit = board.groundHit(ev.clientX, ev.clientY);
    if (!hit || hit.col < 0 || hit.row < 0 || hit.col > 15 || hit.row > 9) return;
    wasm.td_action(handle, 1, +btn.dataset.kind);
    showGhost(+btn.dataset.kind, hit.col, hit.row);
  });
}

function bindUi() {
  document.getElementById("btn-play").onclick = () => {
    unlockAudio();
    document.getElementById("title").hidden = true;
    camp.openModes();
    playMusic("menu", 1);
    paintMapDifficulty();
  };
  document.getElementById("btn-map-play").onclick = () => {
    syncMapCarousel();
    if (camp.quickLock(previewFocus)) return;
    startGame(+document.getElementById("btn-map-play").dataset.start || 0, +document.getElementById("diff").value);
  };
  document.querySelectorAll("#diff-toggles [data-diff]").forEach((btn) => {
    btn.onclick = () => {
      document.getElementById("diff").value = btn.dataset.diff;
      paintMapDifficulty();
      syncMapCarousel();
    };
  });
  const carousel = document.getElementById("map-carousel");
  carousel.addEventListener("scroll", () => syncMapCarousel(), { passive: true });
  document.querySelectorAll("#map-dots button").forEach((dot) => {
    dot.onclick = () => {
      const slide = carousel.querySelector(`.map-slide[data-map="${dot.dataset.dot}"]`);
      slide?.scrollIntoView({ behavior: "smooth", inline: "center", block: "nearest" });
    };
  });
  const sky = document.getElementById("map-sky");
  document.getElementById("maps").addEventListener("pointermove", (ev) => {
    const x = (ev.clientX / window.innerWidth - 0.5) * 16;
    const y = (ev.clientY / window.innerHeight - 0.5) * 12;
    sky.style.transform = `translate(${x}px, ${y}px) scale(1.06)`;
  });
  document.querySelectorAll("[data-max]").forEach((btn) => {
    btn.onclick = () => {
      previewFocus = +btn.dataset.max;
      const view = preview.maps[previewFocus];
      preview.clearSims(view);
      applyTheme(isPainted(previewFocus)).catch(() => {});
      paintSimToggles();
      document.getElementById("map-max").hidden = false;
      showRangeHint();
      unlockAudio();
      playMusic(biomeOf(previewFocus), 0.45);
    };
  });
  document.querySelectorAll("[data-sim]").forEach(bindSim);
  document.getElementById("btn-sim-clear").onclick = () => {
    preview.clearSims(preview.maps[previewFocus]);
    paintSimToggles();
    showRangeHint();
  };
  document.getElementById("btn-max-close").onclick = () => {
    document.getElementById("map-max").hidden = true;
    preview.clearSims(preview.maps[previewFocus]);
    paintSimToggles();
    playMusic("menu", 1);
  };
  window.addEventListener("resize", () => {
    if (!document.getElementById("maps").hidden) centerMapCarousel();
  });
  document.querySelectorAll(".map-live").forEach((canvas) => bindPreviewCanvas(canvas, () => +canvas.dataset.map));
  bindPreviewCanvas(document.getElementById("map-max-canvas"), () => previewFocus);
  document.getElementById("btn-settings").onclick = () => {
    paintAchievements();
    document.getElementById("settings").hidden = false;
  };
  document.getElementById("btn-settings-close").onclick = () => { document.getElementById("settings").hidden = true; };
  document.getElementById("opt-endless").onclick = () => { setSetting("endless", !setting("endless")); paintSettings(); };
  document.getElementById("opt-sound").onclick = () => { setSetting("sound", !setting("sound")); paintSettings(); };
  document.getElementById("opt-shake").onclick = () => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    setSetting("shake", !setting("shake"));
    paintShakeToggle();
  };
  paintSettings();
  document.getElementById("btn-aim").onclick = () => wasm.td_action(handle, 11, 0);
  document.getElementById("btn-meteor").onclick = () => {
    endRally();
    if (!aimingMeteor && hudScratch.quest && !hudScratch.quest.charges) { showToast(`Meteor is ready in ${camp.meteorWait(hudScratch.quest)} seconds.`); return; }
    aimingMeteor = !aimingMeteor;
    document.getElementById("btn-meteor").classList.toggle("active", aimingMeteor);
    if (aimingMeteor) {
      if (paintedTheme) {
        clearGhost();
        document.getElementById("btn-hint").hidden = true;
        document.getElementById("btn-hint-skip").hidden = true;
      }
      document.getElementById("hint").hidden = false;
      document.getElementById("hint-text").textContent = "Tap the road to drop the meteor.";
    } else endMeteorHint();
  };
  document.getElementById("btn-guard").onclick = () => {
    if (paintedTheme) {
      const before = refreshHud();
      const gold = before?.gold ?? 0, lives = before?.lives ?? 0;
      if (before?.quest && !before.quest.guardCost) {
        const ward = parseWorld(copyOut(wasm.td_world_len, wasm.td_world_copy, "world")).ward;
        if (ward > 0) { showToast("Guard is already holding."); return; }
        if (before.quest.guardWait > 0) { showToast(`Guard is ready in ${Math.ceil(before.quest.guardWait * 30)} seconds.`); return; }
        wasm.td_action(handle, 13, 0);
        const after = parseHud(copyOut(wasm.td_hud_len, wasm.td_hud_copy, "hud"));
        buzz(16);
        unlockAch("guard");
        showToast(after.lives > lives ? "Aegis restored lives and shields your towers" : "Aegis shields your towers for 15 seconds");
        return;
      }
      wasm.td_action(handle, 13, 0);
      const after = parseHud(copyOut(wasm.td_hud_len, wasm.td_hud_copy, "hud"));
      if (after.gold >= gold) { showToast(world?.ward > 0 ? "Guard is already holding." : "Guard costs 35 gold."); return; }
      buzz(16);
      unlockAch("guard");
      showToast(after.lives > lives ? "Guard restored lives and shields your towers" : after.lives < after.maxLives ? "Guard shields your towers. Lives mend once every five waves." : "Guard shields your towers for 10 seconds");
      return;
    }
    wasm.td_action(handle, 13, 0);
    buzz(16);
    unlockAch("guard");
    showToast("Guard restored lives");
  };
  document.getElementById("btn-share").onclick = () => shareGame();
  document.getElementById("btn-share-title").onclick = () => shareGame();
  document.getElementById("btn-place-ok").onclick = () => commitPlace();
  document.getElementById("btn-place-no").onclick = () => {
    clearGhost();
    if (handle) wasm.td_action(handle, 10, 0);
  };
  document.querySelectorAll(".dock .tower-card").forEach(bindCard);
  buildDock((card, attr) => (attr === "kind" ? bindCard(card) : bindSim(card)));
  buildInspect({ spec: pickSpec, rally: toggleRally });
  board.onBoss = () => showToast("Interrupted!");
  board.onCue = runCue;
  buildRunUi({
    choose: (i) => { wasm.td_action(handle, ACT.CHOOSE, i); buzz(16); refreshHud(); },
    toast: showToast,
    opened: () => { clearGhost(); endRally(); if (aimingMeteor) document.getElementById("btn-meteor").click(); document.getElementById("toast").hidden = true; },
    again: () => { document.getElementById("banner").hidden = true; startGame(runInfo.map, runInfo.diff, newSeed()); },
  });
  document.getElementById("btn-pause").onclick = () => wasm.td_action(handle, 7, 0);
  document.getElementById("btn-speed").onclick = () => {
    const hud = refreshHud();
    wasm.td_action(handle, 6, hud ? (hud.speed % 3) + 1 : 1);
  };
  document.getElementById("btn-wave").onclick = () => { wasm.td_action(handle, 5, 0); noteTutorial("wave"); };
  document.getElementById("btn-upgrade").onclick = () => {
    const upLabel = document.getElementById("btn-upgrade").querySelector(".btn-label").textContent;
    if (upLabel === "Locked") { showToast(hudScratch.quest ? "Unlock this tower's specializations in the Armory." : "Find a Royal Charter among your boons to specialize."); return; }
    if (upLabel === "Max") return;
    if (armed !== "upgrade") {
      armed = "upgrade";
      document.getElementById("btn-upgrade").querySelector(".btn-label").textContent = "OK";
      return;
    }
    armed = null;
    wasm.td_action(handle, 3, 0);
  };
  document.getElementById("btn-sell").onclick = () => {
    if (armed !== "sell") {
      armed = "sell";
      document.getElementById("btn-sell").querySelector(".btn-label").textContent = "OK";
      return;
    }
    armed = null;
    wasm.td_action(handle, 4, 0);
  };
  let bookPaused = false;
  document.getElementById("btn-book").onclick = () => {
    // hold the battle while the player reads up on counters
    bookPaused = !!paintedTheme && running && !hudScratch.paused;
    if (bookPaused) wasm.td_action(handle, 7, 0);
    endRally();
    fillCompendium();
    document.getElementById("compendium").hidden = false;
    document.getElementById("hud").hidden = true;
  };
  document.getElementById("btn-close-book").onclick = () => {
    document.getElementById("compendium").hidden = true;
    document.getElementById("hud").hidden = camp.inCampMenu();
    camp.bookClosed();
    if (bookPaused) { bookPaused = false; wasm.td_action(handle, 7, 0); }
    if (portraitStop) portraitStop();
    portraitStop = null;
    portraitTurn++;
  };
  const leaveBattle = () => {
    running = false;
    hideRunUi();
    if (paintedTheme) { clearGhost(); endRally(); document.getElementById("hint").hidden = true; }
    if (aimingMeteor) { aimingMeteor = false; document.getElementById("btn-meteor").classList.remove("active"); }
    document.getElementById("hud").hidden = true;
    document.getElementById("toast").hidden = true;
    playMusic("menu");
  };
  const leaveToMenu = () => {
    leaveBattle();
    if (runInfo) camp.openModes(); else openMaps();
  };
  document.getElementById("btn-menu").onclick = () => {
    if (!camp.inQuest()) { leaveToMenu(); return; }
    const hud = refreshHud();
    let held = false;
    camp.askLeave(hud, () => { held = !hud.paused; if (held) wasm.td_action(handle, 7, 0); }, () => { if (held) wasm.td_action(handle, 7, 0); });
  };
  camp.buildCamp({
    start: startGame,
    leave: () => { leaveBattle(); camp.resetQuest(false); },
    title: () => { document.getElementById("title").hidden = false; },
    quick: () => { openMaps(); paintMapDifficulty(); },
    leaveMaps: () => { document.getElementById("maps").hidden = true; previewOn = false; },
    settings: () => document.getElementById("btn-settings").click(),
    book: () => { fillCompendium(); document.getElementById("compendium").hidden = false; },
    sfx: (name) => playSfx(name),
    reload: reloadGame,
    buzz,
  });
  startSync({
    changed: () => camp.accountChanged(),
    applied: () => {
      const book = loadJSON("td.compendium.v3", { towers: [], enemies: [] });
      seen3.towers = book.towers || []; seen3.enemies = book.enemies || [];
      paintSettings();
      paintMapDifficulty();
      if (!document.getElementById("maps").hidden) syncMapCarousel();
      if (!document.getElementById("settings").hidden) paintAchievements();
      if (localStorage.getItem("td.hint.v1") && !aimingMeteor && !rallying) document.getElementById("hint").hidden = true;
      camp.reloadProgress();
    },
  });
  camp.accountChanged();
  if (new URLSearchParams(location.search).has("test")) window.__camp = camp.campDebug;
  document.getElementById("btn-mute").onclick = () => { setSetting("sound", !setting("sound")); paintSettings(); };
  const cycleQuality = () => {
    const order = ["high", "medium", "low"];
    const next = order[(order.indexOf(board.quality) + 1) % 3];
    board.setQuality(next);
    const label = next === "high" ? "Quality" : next === "medium" ? "Medium" : "Low";
    document.getElementById("btn-quality").querySelector(".btn-label").textContent = label;
    if (paintedTheme && !document.getElementById("hud").hidden) showToast(`Quality: ${next[0].toUpperCase()}${next.slice(1)}`);
    const settingsQuality = document.getElementById("btn-quality-settings");
    if (settingsQuality) settingsQuality.textContent = `Quality: ${label}`;
  };
  document.getElementById("btn-quality").onclick = cycleQuality;
  document.getElementById("btn-quality-settings").onclick = cycleQuality;
  document.getElementById("btn-build").onclick = () => document.getElementById("dock").classList.toggle("open");
  document.getElementById("btn-hint").onclick = () => {
    if (hintSteps[hintStep]?.wait === "next") advanceTutorial();
  };
  document.getElementById("btn-hint-skip").onclick = () => finishTutorial();
  document.getElementById("btn-banner-maps").onclick = () => {
    document.getElementById("banner").hidden = true;
    leaveToMenu();
  };
  window.addEventListener("resize", () => board.resize());
}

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
  const reg = await navigator.serviceWorker.register("/sw.js");
  reg.addEventListener("updatefound", () => {
    const sw = reg.installing;
    sw?.addEventListener("statechange", () => {
      if (sw.state === "installed" && navigator.serviceWorker.controller) document.getElementById("update").hidden = false;
    });
  });
  document.getElementById("btn-update").onclick = () => { reg.waiting?.postMessage("skipWaiting"); location.reload(); };
}

function shakeAllowed() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return false;
  return setting("shake");
}

function paintSettings() {
  for (const name of ["endless", "sound"]) {
    const box = document.getElementById(`opt-${name}`), on = setting(name);
    box.setAttribute("aria-checked", on ? "true" : "false");
    box.classList.toggle("on", on);
  }
  muted = !setting("sound");
  setSfxGain(muted ? 0 : 1);
  applyMusicGain();
  document.getElementById("btn-mute").querySelector(".btn-label").textContent = muted ? "Muted" : "Sound";
  document.getElementById("btn-mute").classList.toggle("muted", muted);
  paintShakeToggle();
}

function paintShakeToggle() {
  const box = document.getElementById("opt-shake");
  if (!box) return;
  const on = shakeAllowed();
  box.setAttribute("aria-checked", on ? "true" : "false");
  box.classList.toggle("on", on);
  board.shakeEnabled = on;
  if (!on) board.setShake(0);
}

function inspectStats(sel) {
  const range = sel.range.toFixed(0);
  if (sel.kind === 4) {
    const buff = Math.round((0.18 + sel.tier * 0.08) * 100);
    return `+${buff}% damage\nRange ${range}`;
  }
  if (sel.kind === 1) return `Damage ${sel.damage.toFixed(0)} · Splash\nRange ${range}`;
  if (sel.kind === 2) {
    const slow = Math.round(Math.min(0.75, 0.45 + sel.tier * 0.1) * 100);
    return `Damage ${sel.damage.toFixed(0)} · Slow ${slow}%\nRange ${range}`;
  }
  return `Damage ${sel.damage.toFixed(0)}\nRange ${range}`;
}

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
  const actions = paintedTheme ? null : rail;
  const build = document.getElementById("btn-build");
  const buildBox = paintedTheme ? rail : build && getComputedStyle(build).display !== "none" ? build.getBoundingClientRect() : null;
  const confirm = document.getElementById("place-confirm");
  const confirmBox = confirm && !confirm.hidden ? confirm.getBoundingClientRect() : null;
  const toast = document.getElementById("toast");
  const toastBox = toast && !toast.hidden ? toast.getBoundingClientRect() : null;
  sheet.style.visibility = "hidden";
  sheet.hidden = false;
  const viewW = window.innerWidth;
  const portraitSheet = viewW <= 820 && window.innerHeight >= viewW;
  const railReserve = paintedTheme ? 8 : actions ? Math.max(72, Math.ceil(viewW - actions.left + 10)) : 80;
  sheet.style.maxWidth = portraitSheet ? `${Math.max(200, viewW - railReserve - 12)}px` : "";
  sheet.style.minWidth = portraitSheet ? "0" : "";
  const box = sheet.getBoundingClientRect();
  const w = box.width;
  const h = box.height;
  const viewH = window.innerHeight;
  const sysTop = paintedTheme && viewH > 500 && viewW <= 820 ? document.getElementById("sysbar").getBoundingClientRect().bottom + 8 : 0;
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
  const blockers = [topbar, dockBox, actions, buildBox, sysBox, confirmBox, toastBox, ...towerBoxes].filter(Boolean);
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
  if (actions) {
    const placedNow = { left, top, right: left + w, bottom: top + h };
    if (rectsOverlap(placedNow, actions, 8)) {
      left = Math.max(safe.left, actions.left - w - 10);
    }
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
    const railLeft = actions ? actions.left - 10 : viewW - safe.right;
    if (rightSlot + w <= railLeft) {
      left = rightSlot;
      top = Math.max(minTop, Math.min(floor - h, at.y - h / 2));
    } else if (selectedBox.left - w - 12 >= safe.left) {
      left = selectedBox.left - w - 12;
      top = Math.max(minTop, Math.min(floor - h, at.y - h / 2));
    } else {
      top = Math.max(minTop, (dockBox ? dockBox.top - 8 : floor) - h);
      left = Math.max(safe.left, Math.min(railLeft - w, safe.left));
    }
  }
  if (actions && left + w > actions.left - 8) {
    left = Math.max(safe.left, actions.left - w - 10);
  }
  sheet.style.left = `${Math.round(left)}px`;
  sheet.style.top = `${Math.round(top)}px`;
  sheet.style.visibility = "visible";
}

function endMeteorHint() {
  if (!paintedTheme) return;
  document.getElementById("btn-hint-skip").hidden = false;
  if (localStorage.getItem("td.hint.v1")) document.getElementById("hint").hidden = true;
  else paintTutorial();
}

function buzz(ms) {
  if (navigator.vibrate) navigator.vibrate(ms);
}

function recordWin(hud) {
  const stars = hud.lives >= 15 ? 3 : hud.lives >= 8 ? 2 : 1;
  const key = `td.stars.${hud.map}.${hud.diff}`;
  const prev = Number(localStorage.getItem(key) || 0);
  if (stars > prev) localStorage.setItem(key, String(stars));
  paintMapDifficulty();
  const wins = Number(localStorage.getItem("td.wins") || 0) + 1;
  localStorage.setItem("td.wins", String(wins));
  noteSaved();
  unlockAch("hold");
  if (stars >= 3) unlockAch("stars");
  document.querySelectorAll(".map-card").forEach((card) => {
    const n = Number(localStorage.getItem(`td.stars.${card.dataset.map}.${hud.diff}`) || 0);
    let mark = card.querySelector(".stars");
    if (!mark) {
      mark = document.createElement("div");
      mark.className = "stars glass";
      card.append(mark);
    }
    mark.textContent = n ? "★".repeat(n) : "";
  });
}

function flyCoin() {
  const host = document.getElementById("coins");
  const chip = document.getElementById("gold").getBoundingClientRect();
  const coin = document.createElement("img");
  coin.src = icon("coin");
  coin.className = "coin-fly";
  coin.style.left = `${window.innerWidth * 0.5}px`;
  coin.style.top = `${window.innerHeight * 0.55}px`;
  host.append(coin);
  requestAnimationFrame(() => {
    coin.style.transform = `translate(${chip.left - window.innerWidth * 0.5}px, ${chip.top - window.innerHeight * 0.55}px)`;
    coin.style.opacity = "0.2";
  });
  setTimeout(() => coin.remove(), 560);
}

async function shareGame() {
  const wave = document.getElementById("wave")?.textContent || "";
  const data = {
    title: "TD",
    text: paintedTheme ? (wave ? `I held the realm through wave ${wave}.` : "Hold the realm in a medieval tower defense.") : wave ? `I held the island through wave ${wave}.` : "Tower defense on a floating island.",
    url: location.origin + "/",
  };
  if (runInfo && !document.getElementById("hud").hidden) {
    data.text = `I reached wave ${wave} on seed ${runInfo.seed}. Can you hold longer?`;
    data.url = runUrl(runInfo.seed, runInfo.map, runInfo.diff);
  }
  try {
    if (navigator.share) await navigator.share(data);
    else await navigator.clipboard.writeText(`${data.text} ${data.url}`);
  } catch {}
}

const ACHIEVEMENTS = [
  { id: "tower", label: "First tower: place a tower" },
  { id: "hold", label: "First hold: win a map" },
  { id: "stars", label: "Three stars: earn 3 stars on a map" },
  { id: "meteor", label: "Skyfall: cast Meteor" },
  { id: "guard", label: "Second wind: call Guard" },
  { id: "endless", label: "Endless: reach wave 25" },
  { id: "book", label: "Field notes: unlock every compendium entry" },
];

function achDone(id) {
  return localStorage.getItem(`td.ach.${id}`) === "1";
}

function unlockAch(id) {
  if (achDone(id)) return;
  localStorage.setItem(`td.ach.${id}`, "1");
  noteSaved();
  const row = ACHIEVEMENTS.find((item) => item.id === id);
  if (row) showToast(row.label.replace(/:.*$/, " unlocked"));
}

function placeToast() {
  const toast = document.getElementById("toast");
  if (!toast || toast.hidden) return;
  const topbar = document.querySelector(".topbar")?.getBoundingClientRect();
  const preview = document.getElementById("preview")?.getBoundingClientRect();
  const sys = paintedTheme && (window.innerHeight <= 500 || window.innerWidth <= 820) ? document.getElementById("sysbar").getBoundingClientRect().bottom : 0;
  const bar = document.getElementById("runbar");
  const runTop = bar && !bar.hidden && window.innerWidth <= 820 && window.innerHeight > 500 ? bar.getBoundingClientRect().bottom : 0;
  const top = Math.max(topbar ? topbar.bottom : 0, sys, runTop, preview && !paintedTheme ? preview.bottom : 0) + 8;
  toast.style.top = `${Math.round(top)}px`;
  if (lastInspectHud) placeInspect(lastInspectHud);
}

function showToast(text, ms = 2200) {
  const toast = document.getElementById("toast");
  if (!toast) return;
  toast.hidden = false;
  toast.textContent = text;
  placeToast();
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => { toast.hidden = true; }, ms);
}

function paintAchievements() {
  document.getElementById("achievements").innerHTML = ACHIEVEMENTS.map((row) => (
    `<div>${achDone(row.id) ? "Done · " : ""}${row.label}</div>`
  )).join("");
}

function startTutorial() {
  const hint = document.getElementById("hint");
  if (!hint || localStorage.getItem("td.hint.v1")) return;
  hintStep = 0;
  hint.hidden = false;
  paintTutorial();
}

function paintTutorial() {
  const step = hintSteps[hintStep];
  if (!step) return finishTutorial();
  document.getElementById("hint-text").textContent = step.text;
  document.getElementById("btn-hint").hidden = step.wait !== "next";
  document.getElementById("btn-hint").textContent = "Next";
}

function noteTutorial(event) {
  if (localStorage.getItem("td.hint.v1")) return;
  if (hintSteps[hintStep]?.wait === event) advanceTutorial();
}

function advanceTutorial() {
  hintStep += 1;
  if (hintStep >= hintSteps.length) finishTutorial();
  else paintTutorial();
}

function finishTutorial() {
  localStorage.setItem("td.hint.v1", "1");
  noteSaved();
  document.getElementById("hint").hidden = true;
}

function showStars() {
  const diff = +document.getElementById("diff").value;
  document.querySelectorAll(".map-card").forEach((card) => {
    const n = Number(localStorage.getItem(`td.stars.${card.dataset.map}.${diff}`) || 0);
    let mark = card.querySelector(".stars");
    if (!mark) {
      mark = document.createElement("div");
      mark.className = "stars glass";
      card.append(mark);
    }
    mark.textContent = n ? "★".repeat(n) : "";
  });
}

async function boot() {
  bindUi();
  bindCamera();
  window.addEventListener("pointerdown", () => unlockAudio(), { once: true });
  const blockChrome = (ev) => ev.preventDefault();
  document.addEventListener("contextmenu", blockChrome);
  document.addEventListener("selectstart", blockChrome);
  document.addEventListener("dragstart", blockChrome);
  document.querySelectorAll("img").forEach((img) => { img.draggable = false; });
  await board.ready;
  window.__tdBoard = board;
  window.__tdPreview = preview;
  await applyTheme(true);
  const upgrade = document.getElementById("btn-upgrade").querySelector(".btn-icon");
  const sell = document.getElementById("btn-sell").querySelector(".btn-icon");
  if (upgrade) upgrade.dataset.fallback = upgrade.src;
  if (sell) sell.dataset.fallback = sell.src;
  if (new URLSearchParams(location.search).has("carve")) {
    board.goal.pitch = 0.52;
    board.pitch = 0.52;
    board.userZoomed = true;
    board.goal.dist = 14;
  }
  await loadWasm();
  wasmLoaded();
  const mapParam = new URLSearchParams(location.search).get("map");
  const run = runFromQuery(new URLSearchParams(location.search));
  if (run) {
    document.getElementById("title").hidden = true;
    await startGame(run.map, run.diff, run.seed);
  } else if (mapParam != null && ["0", "1", "2"].includes(mapParam)) {
    document.getElementById("title").hidden = true;
    await startGame(+mapParam, +document.getElementById("diff").value);
  }
  registerSW();
  requestAnimationFrame(frame);
}
boot().catch((err) => {
  console.error(err);
  const banner = document.getElementById("banner");
  banner.hidden = false;
  document.getElementById("banner-title").textContent = "Could not start";
});
