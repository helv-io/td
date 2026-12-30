import { Board } from "./render3d.js";

const MAPS = ["Greenvale", "Ironridge", "Frostmere"];
const TOWERS = [
  { name: "Bolt", role: "Fast shot", lore: "A stone keep with a ballista that never stops firing." },
  { name: "Mortar", role: "Splash", lore: "A square battery whose shells break packed ranks." },
  { name: "Frost", role: "Slow", lore: "A crystal spire that rimes the road." },
  { name: "Lance", role: "Sniper", lore: "A long ballista that picks the furthest threat." },
  { name: "Banner", role: "Buff", lore: "A timber standard that steadies nearby crews." },
];
const ENEMIES = [
  { name: "Runner", lore: "A small raider that sprints the bends." },
  { name: "Brute", lore: "Armored and slow, built to soak arrows." },
  { name: "Wisp", lore: "A bat that cuts straight across the island." },
  { name: "Splitter", lore: "Bursts into runners when it falls." },
  { name: "Mender", lore: "Knits wounds in anything standing close." },
  { name: "Boss", lore: "A dragon that walks the road on banner waves." },
];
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
const seen = loadJSON("td.compendium.v2", { towers: [], enemies: [] });

function loadJSON(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
}
function saveJSON(key, value) { localStorage.setItem(key, JSON.stringify(value)); }

function unlockAudio() {
  if (audioUnlocked) return;
  audioUnlocked = true;
  playMusic("menu");
}
function playMusic(which) {
  if (!menuMusic) return;
  const next = which === "battle" ? battleMusic : menuMusic;
  const other = which === "battle" ? menuMusic : battleMusic;
  other.pause();
  next.volume = muted ? 0 : musicVol;
  if (audioUnlocked) next.play().catch(() => {});
}
function playSfx(name, x, z) {
  if (muted || !audioUnlocked) return;
  const a = new Audio(`/assets/audio/${name}.ogg`);
  let vol = sfxVol;
  if (x != null && board.camera) {
    const dx = x - board.camera.position.x;
    const dz = z - board.camera.position.z;
    const dist = Math.hypot(dx, dz);
    vol *= Math.max(0.15, 1 - dist / 40);
    a.playbackRate = 0.92 + Math.random() * 0.16;
  } else {
    a.playbackRate = 0.92 + Math.random() * 0.16;
  }
  a.volume = vol;
  a.play().catch(() => {});
}

async function loadWasm() {
  const buf = await (await fetch("/td.wasm")).arrayBuffer();
  const { instance } = await WebAssembly.instantiate(buf, {});
  wasm = instance.exports;
  if (wasm.__wasm_call_ctors) wasm.__wasm_call_ctors();
}

function copyOut(lenFn, copyFn) {
  const len = lenFn(handle);
  if (!len) return new Uint8Array();
  const ptr = wasm.blood_alloc(len, 16) >>> 0;
  const n = copyFn(handle, ptr, len);
  const out = new Uint8Array(wasm.memory.buffer, ptr, n).slice();
  wasm.blood_free(ptr, len);
  return out;
}

function parseWorld(bytes) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let o = 0;
  const u32 = () => { const x = v.getUint32(o, true); o += 4; return x; };
  const u16 = () => { const x = v.getUint16(o, true); o += 2; return x; };
  const u8 = () => bytes[o++];
  const f32 = () => { const x = v.getFloat32(o, true); o += 4; return x; };
  if (u32() !== 0x31574454) return null;
  const map = u32();
  const tiles = [];
  for (let i = 0; i < 160; i++) tiles.push(u8());
  const enemies = [];
  const en = u16();
  for (let i = 0; i < en; i++) {
    enemies.push({ id: u8(), kind: u8(), x: f32(), y: f32(), dist: f32(), hp: f32(), max: f32(), flash: f32(), slow: f32(), yaw: 0 });
    if (!seen.enemies.includes(enemies[i].kind)) seen.enemies.push(enemies[i].kind);
  }
  const towers = [];
  const tn = u16();
  for (let i = 0; i < tn; i++) {
    towers.push({ id: u8(), kind: u8(), tier: u8(), col: u8(), row: u8(), x: f32(), y: f32(), angle: f32() });
    if (!seen.towers.includes(towers[i].kind)) seen.towers.push(towers[i].kind);
  }
  saveJSON("td.compendium.v2", seen);
  const shots = [];
  const sn = u16();
  for (let i = 0; i < sn; i++) shots.push({ kind: u8(), x: f32(), y: f32(), tx: f32(), ty: f32() });
  return { map, tiles, enemies, towers, shots };
}

function parseHud(bytes) {
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let o = 0;
  const u32 = () => { const x = v.getUint32(o, true); o += 4; return x; };
  const i32 = () => { const x = v.getInt32(o, true); o += 4; return x; };
  const u8 = () => bytes[o++];
  const f32 = () => { const x = v.getFloat32(o, true); o += 4; return x; };
  const hud = {
    gold: u32(), lives: u32(), wave: u32(), maxWave: u32(),
    phase: u8(), speed: u8(), paused: u8(), waveActive: u8(),
    countdown: f32(), selectedKind: i32(), selectedTower: i32(),
    hoverCol: i32(), hoverRow: i32(), canPlace: u8(),
    map: u32(), diff: u32(), kills: u32(), leaked: u32(), shake: f32(),
    preview: [u8(), u8(), u8(), u8(), u8(), u8()],
  };
  hud.hasSel = u8();
  if (hud.hasSel) hud.sel = { kind: u8(), tier: u8(), mode: u8(), upgrade: u32(), sell: u32(), damage: f32(), range: f32(), cooldown: f32() };
  hud.costs = [u32(), u32(), u32(), u32(), u32()];
  return hud;
}

function refreshHud() {
  const bytes = copyOut(wasm.td_hud_len, wasm.td_hud_copy);
  if (!wasm || !handle || bytes.length < 16) return null;
  const hud = parseHud(bytes);
  document.getElementById("gold").textContent = hud.gold;
  document.getElementById("lives").textContent = hud.lives;
  document.getElementById("wave").textContent = `${hud.wave}/${hud.maxWave}`;
  document.getElementById("fps").textContent = `${board.fps.toFixed(0)} fps`;
  document.getElementById("btn-pause").querySelector("span").textContent = hud.paused ? "Play" : "Pause";
  document.getElementById("btn-speed").querySelector("span").textContent = `${hud.speed}x`;
  document.querySelectorAll(".tower-card").forEach((btn, i) => {
    btn.classList.toggle("active", hud.selectedKind === i);
    btn.querySelector("small").textContent = `${hud.costs[i]}`;
  });
  const sheet = document.getElementById("inspect");
  if (hud.hasSel) {
    sheet.hidden = false;
    document.getElementById("inspect-title").textContent = `${TOWERS[hud.sel.kind].name}  tier ${hud.sel.tier + 1}`;
    document.getElementById("inspect-stats").textContent = `Damage ${hud.sel.damage.toFixed(0)}   Range ${hud.sel.range.toFixed(0)}`;
    document.getElementById("btn-upgrade").querySelector("span").textContent = hud.sel.upgrade ? `${hud.sel.upgrade}` : "Max";
    document.getElementById("btn-sell").querySelector("span").textContent = `${hud.sel.sell}`;
  } else sheet.hidden = true;
  const banner = document.getElementById("banner");
  if (hud.phase === 1 || hud.phase === 2) {
    banner.hidden = false;
    banner.textContent = hud.phase === 1 ? "The island holds." : "The gate fell.";
    running = false;
  } else banner.hidden = true;
  return hud;
}

function pumpSfx() {
  const bytes = copyOut(wasm.td_sfx_len, wasm.td_sfx_copy);
  for (const id of bytes) if (SFX[id]) playSfx(SFX[id]);
  wasm.td_sfx_clear(handle);
}

async function frame(ts) {
  const dt = last ? Math.min(0.05, (ts - last) / 1000) : 0.016;
  last = ts;
  if (handle && running) wasm.td_tick(handle, dt * 1000);
  if (handle) {
    const bytes = copyOut(wasm.td_world_len, wasm.td_world_copy);
    world = parseWorld(bytes);
    if (world && world.map !== builtMap) {
      builtMap = world.map;
      await board.buildMap(world.tiles, world.map);
    }
    if (world) await board.sync(world, dt);
    refreshHud();
    pumpSfx();
  }
  board.render(dt, world);
  requestAnimationFrame(frame);
}

async function startGame(map, diff) {
  unlockAudio();
  playMusic("battle");
  if (handle) wasm.td_destroy(handle);
  handle = wasm.td_create(map, diff, (Date.now() & 0xffffffff) >>> 0);
  wasm.td_tick(handle, 0);
  builtMap = -1;
  running = true;
  document.getElementById("title").hidden = true;
  document.getElementById("maps").hidden = true;
  document.getElementById("hud").hidden = false;
}

function fillCompendium() {
  const root = document.getElementById("compendium-body");
  const towers = TOWERS.map((t, i) => seen.towers.includes(i)
    ? `<article><h3>${t.name}</h3><p>${t.role}. ${t.lore}</p></article>`
    : `<article class="locked"><h3>Unknown tower</h3><p>Build it to unlock the entry.</p></article>`).join("");
  const enemies = ENEMIES.map((e, i) => seen.enemies.includes(i)
    ? `<article><h3>${e.name}</h3><p>${e.lore}</p></article>`
    : `<article class="locked"><h3>Unknown creature</h3><p>Face it on the road to unlock the entry.</p></article>`).join("");
  root.innerHTML = `<h2>Towers</h2>${towers}<h2>Monsters</h2>${enemies}`;
}

function bindCamera() {
  const pointers = new Map();
  let lastPan = null;
  let pinch = null;
  let moved = false;
  let pressTimer = 0;
  canvas.addEventListener("pointerdown", (ev) => {
    canvas.setPointerCapture(ev.pointerId);
    pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    moved = false;
    lastPan = { x: ev.clientX, y: ev.clientY };
    pressTimer = setTimeout(() => {
      if (!moved) document.getElementById("info").hidden = false;
    }, 480);
  });
  canvas.addEventListener("pointermove", (ev) => {
    if (!pointers.has(ev.pointerId)) {
      const hit = board.groundHit(ev.clientX, ev.clientY);
      if (hit && handle) wasm.td_pointer(handle, hit.x * 64, hit.z * 64, 0);
      return;
    }
    pointers.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    const pts = [...pointers.values()];
    if (pts.length === 1 && lastPan) {
      const dx = ev.clientX - lastPan.x;
      const dy = ev.clientY - lastPan.y;
      if (Math.hypot(dx, dy) > 6) { moved = true; clearTimeout(pressTimer); }
      board.goal.tx -= dx * 0.012 * Math.cos(board.yaw) + dy * 0.012 * Math.sin(board.yaw);
      board.goal.tz += dx * 0.012 * Math.sin(board.yaw) - dy * 0.012 * Math.cos(board.yaw);
      lastPan = { x: ev.clientX, y: ev.clientY };
    } else if (pts.length === 2) {
      moved = true;
      clearTimeout(pressTimer);
      const d = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      const ang = Math.atan2(pts[1].y - pts[0].y, pts[1].x - pts[0].x);
      const midY = (pts[0].y + pts[1].y) / 2;
      if (pinch) {
        board.goal.dist *= pinch.d / Math.max(20, d);
        board.goal.yaw += ang - pinch.ang;
        board.goal.pitch += (midY - pinch.midY) * 0.004;
      }
      pinch = { d, ang, midY };
    }
  });
  const end = (ev) => {
    clearTimeout(pressTimer);
    const was = pointers.size;
    pointers.delete(ev.pointerId);
    if (pointers.size < 2) pinch = null;
    if (!moved && was === 1 && handle) {
      const hit = board.groundHit(ev.clientX, ev.clientY);
      if (hit) wasm.td_pointer(handle, hit.x * 64, hit.z * 64, 1);
    }
  };
  canvas.addEventListener("pointerup", end);
  canvas.addEventListener("pointercancel", end);
  canvas.addEventListener("wheel", (ev) => {
    ev.preventDefault();
    board.goal.dist *= ev.deltaY > 0 ? 1.08 : 0.92;
  }, { passive: false });
  canvas.addEventListener("dblclick", (ev) => {
    const hit = board.groundHit(ev.clientX, ev.clientY);
    if (!hit) return;
    board.goal.tx = hit.x;
    board.goal.tz = hit.z;
    board.goal.dist = Math.max(8, board.goal.dist * 0.7);
  });
  canvas.addEventListener("contextmenu", (ev) => ev.preventDefault());
  window.addEventListener("keydown", (ev) => {
    if (ev.key === "w") board.goal.tz -= 0.6;
    if (ev.key === "s" && !ev.repeat) wasm?.td_action(handle, 4, 0);
    if (ev.key === "a") board.goal.tx -= 0.6;
    if (ev.key === "d") board.goal.tx += 0.6;
    if (ev.key === "q") board.goal.yaw -= 0.12;
    if (ev.key === "e") board.goal.yaw += 0.12;
    if (ev.key === "+" || ev.key === "=") board.goal.dist *= 0.9;
    if (ev.key === "-") board.goal.dist *= 1.1;
    if (ev.key === " ") { ev.preventDefault(); wasm?.td_action(handle, 7, 0); }
    if (ev.key === "Enter") wasm?.td_action(handle, 5, 0);
    if (ev.key === "Escape") wasm?.td_action(handle, 10, 0);
  });
}

function bindUi() {
  menuMusic = new Audio("/assets/audio/menu.ogg");
  battleMusic = new Audio("/assets/audio/battle.ogg");
  menuMusic.loop = battleMusic.loop = true;
  document.getElementById("btn-play").onclick = () => {
    unlockAudio();
    document.getElementById("title").hidden = true;
    document.getElementById("maps").hidden = false;
  };
  document.querySelectorAll(".map-card").forEach((card) => {
    card.onclick = () => startGame(+card.dataset.map, +document.getElementById("diff").value);
  });
  document.querySelectorAll(".tower-card").forEach((btn) => {
    btn.onclick = () => { unlockAudio(); wasm.td_action(handle, 1, +btn.dataset.kind); };
  });
  document.getElementById("btn-pause").onclick = () => wasm.td_action(handle, 7, 0);
  document.getElementById("btn-speed").onclick = () => {
    const hud = refreshHud();
    wasm.td_action(handle, 6, hud ? (hud.speed % 3) + 1 : 1);
  };
  document.getElementById("btn-wave").onclick = () => wasm.td_action(handle, 5, 0);
  document.getElementById("btn-upgrade").onclick = () => wasm.td_action(handle, 3, 0);
  document.getElementById("btn-sell").onclick = () => wasm.td_action(handle, 4, 0);
  document.getElementById("btn-book").onclick = () => { fillCompendium(); document.getElementById("compendium").hidden = false; };
  document.getElementById("btn-close-book").onclick = () => { document.getElementById("compendium").hidden = true; };
  document.getElementById("btn-menu").onclick = () => {
    running = false;
    document.getElementById("hud").hidden = true;
    document.getElementById("maps").hidden = false;
    playMusic("menu");
  };
  document.getElementById("btn-mute").onclick = () => {
    muted = !muted;
    if (menuMusic) menuMusic.volume = muted ? 0 : musicVol;
    if (battleMusic) battleMusic.volume = muted ? 0 : musicVol;
  };
  document.getElementById("btn-quality").onclick = () => {
    const order = ["high", "medium", "low"];
    const next = order[(order.indexOf(board.quality) + 1) % 3];
    board.setQuality(next);
    document.getElementById("btn-quality").querySelector("span").textContent = next;
  };
  window.addEventListener("resize", () => board.resize());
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

async function boot() {
  bindUi();
  bindCamera();
  await board.ready;
  await loadWasm();
  registerSW();
  requestAnimationFrame(frame);
}
boot().catch((err) => {
  document.getElementById("banner").hidden = false;
  document.getElementById("banner").textContent = String(err);
});
