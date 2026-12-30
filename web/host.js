const MAPS = ["Greenvale", "Ironridge", "Frostmere"];
const BIOMES = ["Meadow", "Desert", "Snow"];
const ATLAS_CELL = 128;
const ATLAS_COLS = 16;
const TOWERS = [
  { name: "Bolt", role: "Fast shot" },
  { name: "Mortar", role: "Splash" },
  { name: "Frost", role: "Slow" },
  { name: "Lance", role: "Sniper" },
  { name: "Banner", role: "Buff" },
];
const ENEMIES = ["Runner", "Brute", "Wisp", "Splitter", "Mender", "Boss"];
const SFX = {
  1: "click", 2: "place", 3: "upgrade", 4: "sell", 5: "wave", 6: "leak",
  7: "death", 8: "win", 9: "lose", 10: "bolt", 11: "mortar", 12: "frost",
  13: "lance", 14: "hit", 15: "boom", 16: "invalid",
};
const SAVE_KEY = "td.save.v1";
const SET_KEY = "td.settings.v1";

const canvas = document.getElementById("view");
const ctx = canvas.getContext("2d");
const menu = document.getElementById("menu");
const shop = document.getElementById("shop");

let wasm, handle = 0n, atlas, running = false, last = 0;
let hudBuf, drawBuf, sfxBuf;
let muted = false, musicVol = 0.55, sfxVol = 0.8;
let musicEl, menuMusic, battleMusic, audioUnlocked = false;
let shakeX = 0, shakeY = 0;
let deferredInstall = null;
let current = { map: 0, diff: 1 };

function loadJSON(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
}
function saveJSON(key, value) { localStorage.setItem(key, JSON.stringify(value)); }

function settings() {
  return loadJSON(SET_KEY, { muted: false, music: 55, sfx: 80 });
}
function persistSettings() {
  saveJSON(SET_KEY, { muted, music: Math.round(musicVol * 100), sfx: Math.round(sfxVol * 100) });
}
function records() {
  return loadJSON(SAVE_KEY, { maps: {} });
}
function starCount(lives, startLives) {
  if (lives <= 0) return 0;
  if (lives >= startLives) return 3;
  if (lives >= Math.ceil(startLives * 0.5)) return 2;
  return 1;
}
function writeRecord(map, diff, wave, stars) {
  const data = records();
  const key = `${map}:${diff}`;
  const prev = data.maps[key] || { wave: 0, stars: 0 };
  data.maps[key] = { wave: Math.max(prev.wave, wave), stars: Math.max(prev.stars, stars) };
  saveJSON(SAVE_KEY, data);
}

function unlockAudio() {
  if (audioUnlocked) return;
  audioUnlocked = true;
  if (musicEl) {
    musicEl.volume = muted ? 0 : musicVol;
    musicEl.play().catch(() => {});
  }
}

function playSfx(name) {
  if (muted || !audioUnlocked) return;
  const a = new Audio(`/assets/audio/${name}.ogg`);
  a.volume = sfxVol;
  a.playbackRate = 0.92 + Math.random() * 0.16;
  a.play().catch(() => {});
  if (name === "boom" || name === "wave" || name === "mortar") {
    const b = new Audio(`/assets/audio/${name}.ogg`);
    b.volume = sfxVol * 0.45;
    b.playbackRate = 0.78 + Math.random() * 0.1;
    setTimeout(() => b.play().catch(() => {}), 30);
  }
}

function setMusic(which) {
  if (!menuMusic || !battleMusic) return;
  const next = which === "battle" ? battleMusic : menuMusic;
  const other = which === "battle" ? menuMusic : battleMusic;
  other.pause();
  musicEl = next;
  next.volume = muted ? 0 : musicVol;
  if (audioUnlocked) next.play().catch(() => {});
}

async function loadWasm() {
  const imports = {};
  const resp = await fetch("/td.wasm");
  const buf = await resp.arrayBuffer();
  const { instance } = await WebAssembly.instantiate(buf, imports);
  wasm = instance.exports;
  if (wasm.__wasm_call_ctors) wasm.__wasm_call_ctors();
}

function ensureBuf(kind, len) {
  const ptr = wasm.blood_alloc(len + 16, 16) >>> 0;
  return { ptr, len: len + 16 };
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
    map: u32(), diff: u32(), kills: u32(), leaked: u32(),
    shake: f32(),
    preview: [u8(), u8(), u8(), u8(), u8(), u8()],
  };
  hud.hasSel = u8();
  if (hud.hasSel) {
    hud.sel = {
      kind: u8(), tier: u8(), mode: u8(),
      upgrade: u32(), sell: u32(),
      damage: f32(), range: f32(), cooldown: f32(),
    };
  }
  hud.costs = [u32(), u32(), u32(), u32(), u32()];
  return hud;
}

function rgba(n) {
  const a = ((n >>> 24) & 255) / 255;
  const r = (n >>> 16) & 255;
  const g = (n >>> 8) & 255;
  const b = n & 255;
  return `rgba(${r},${g},${b},${a})`;
}

function drawFrame(bytes) {
  ctx.clearRect(0, 0, 1024, 640);
  ctx.save();
  ctx.translate(shakeX, shakeY);
  const v = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let o = 0;
  while (o < bytes.length) {
    const op = bytes[o++];
    if (op === 1) {
      const spr = v.getUint16(o, true); o += 2;
      const x = v.getFloat32(o, true); o += 4;
      const y = v.getFloat32(o, true); o += 4;
      const w = v.getFloat32(o, true); o += 4;
      const h = v.getFloat32(o, true); o += 4;
      const rot = v.getFloat32(o, true); o += 4;
      const alpha = bytes[o++] / 255;
      const sx = (spr % ATLAS_COLS) * ATLAS_CELL;
      const sy = Math.floor(spr / ATLAS_COLS) * ATLAS_CELL;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.translate(x + w / 2, y + h / 2);
      ctx.rotate(rot);
      ctx.drawImage(atlas, sx, sy, ATLAS_CELL, ATLAS_CELL, -w / 2, -h / 2, w, h);
      ctx.restore();
    } else if (op === 2) {
      const x = v.getFloat32(o, true); o += 4;
      const y = v.getFloat32(o, true); o += 4;
      const r = v.getFloat32(o, true); o += 4;
      const col = v.getUint32(o, true); o += 4;
      const fill = bytes[o++];
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.strokeStyle = rgba(col);
      ctx.lineWidth = 2;
      ctx.stroke();
      if (fill) { ctx.fillStyle = rgba(col); ctx.fill(); }
    } else if (op === 3) {
      const x = v.getFloat32(o, true); o += 4;
      const y = v.getFloat32(o, true); o += 4;
      const w = v.getFloat32(o, true); o += 4;
      const h = v.getFloat32(o, true); o += 4;
      const col = v.getUint32(o, true); o += 4;
      ctx.fillStyle = rgba(col);
      ctx.fillRect(x, y, w, h);
    } else if (op === 4) {
      const x = v.getFloat32(o, true); o += 4;
      const y = v.getFloat32(o, true); o += 4;
      const w = v.getFloat32(o, true); o += 4;
      const h = v.getFloat32(o, true); o += 4;
      const pct = v.getFloat32(o, true); o += 4;
      const fg = v.getUint32(o, true); o += 4;
      const bg = v.getUint32(o, true); o += 4;
      ctx.fillStyle = rgba(bg);
      ctx.fillRect(x, y, w, h);
      ctx.fillStyle = rgba(fg);
      ctx.fillRect(x, y, w * pct, h);
    } else if (op === 5) {
      const x = v.getFloat32(o, true); o += 4;
      const y = v.getFloat32(o, true); o += 4;
      const value = v.getInt32(o, true); o += 4;
      const kind = bytes[o++];
      const alpha = bytes[o++] / 255;
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.font = "bold 18px Trebuchet MS, sans-serif";
      ctx.textAlign = "center";
      ctx.lineWidth = 3;
      ctx.strokeStyle = "rgba(12,20,18,0.85)";
      ctx.fillStyle = kind === 1 ? "#f0d36a" : "#fff4d2";
      const label = kind === 1 ? `+${value}` : `${value}`;
      ctx.strokeText(label, x, y);
      ctx.fillText(label, x, y);
      ctx.restore();
    } else {
      break;
    }
  }
  ctx.restore();
}

function fitCanvas() {
  const stage = document.getElementById("stage");
  const box = stage.getBoundingClientRect();
  const scale = Math.max(0.2, Math.min(box.width / 1024, box.height / 640));
  canvas.style.width = `${Math.floor(1024 * scale)}px`;
  canvas.style.height = `${Math.floor(640 * scale)}px`;
}

function worldFromEvent(ev) {
  const r = canvas.getBoundingClientRect();
  const src = ev.touches ? ev.touches[0] || ev.changedTouches[0] : ev;
  return {
    x: (src.clientX - r.left) * (1024 / r.width),
    y: (src.clientY - r.top) * (640 / r.height),
  };
}

function refreshHud() {
  const bytes = copyOut(wasm.td_hud_len, wasm.td_hud_copy);
  if (bytes.length < 16) return null;
  const hud = parseHud(bytes);
  const shake = hud.shake && localStorage.getItem("td.shake") !== "0" && !matchMedia("(prefers-reduced-motion: reduce)").matches ? Math.min(2, hud.shake * 40) : 0;
  shakeX = shake ? (Math.random() - 0.5) * shake : 0;
  shakeY = shake ? (Math.random() - 0.5) * shake : 0;
  document.getElementById("gold").textContent = hud.gold;
  document.getElementById("lives").textContent = hud.lives;
  document.getElementById("wave").textContent = `${hud.wave}/${hud.maxWave}`;
  const prev = hud.preview.map((n, i) => n ? `${ENEMIES[i]} ${n}` : "").filter(Boolean).join(" · ");
  const wait = hud.waveActive ? "in field" : `${Math.max(0, hud.countdown).toFixed(0)}s`;
  document.getElementById("preview").textContent = prev ? `${prev} (${wait})` : wait;
  document.getElementById("btn-pause").textContent = hud.paused ? "Resume" : "Pause";
  document.getElementById("btn-speed").textContent = `${hud.speed}x`;
  [...shop.children].forEach((btn, i) => {
    btn.classList.toggle("active", hud.selectedKind === i);
    btn.querySelector("small").textContent = `${hud.costs[i]}g`;
  });
  const inspect = document.getElementById("inspect");
  if (hud.hasSel) {
    inspect.hidden = false;
    const modes = ["First", "Last", "Strong", "Close"];
    document.getElementById("inspect-title").textContent = `${TOWERS[hud.sel.kind].name} T${hud.sel.tier + 1}`;
    document.getElementById("inspect-stats").textContent =
      `DMG ${hud.sel.damage.toFixed(0)} · RNG ${hud.sel.range.toFixed(0)} · ${modes[hud.sel.mode]}`;
    document.getElementById("btn-upgrade").textContent = hud.sel.upgrade ? `Upgrade ${hud.sel.upgrade}g` : "Maxed";
    document.getElementById("btn-sell").textContent = `Sell ${hud.sel.sell}g`;
  } else {
    inspect.hidden = true;
  }
  const banner = document.getElementById("banner");
  if (hud.phase === 1 || hud.phase === 2) {
    banner.hidden = false;
    banner.textContent = hud.phase === 1 ? "Victory. The road holds." : "Defeat. The gate fell.";
    const startLives = hud.diff === 0 ? 25 : hud.diff === 1 ? 18 : 12;
    writeRecord(hud.map, hud.diff, hud.wave, hud.phase === 1 ? starCount(hud.lives, startLives) : 0);
    running = false;
  } else {
    banner.hidden = true;
  }
  return hud;
}

function pumpSfx() {
  const bytes = copyOut(wasm.td_sfx_len, wasm.td_sfx_copy);
  for (const id of bytes) {
    const name = SFX[id];
    if (name) playSfx(name);
  }
  wasm.td_sfx_clear(handle);
}

function frame(ts) {
  if (!handle) return;
  const dt = last ? Math.min(50, ts - last) : 16;
  last = ts;
  if (running) wasm.td_tick(handle, dt);
  const draw = copyOut(wasm.td_draw_len, wasm.td_draw_copy);
  drawFrame(draw);
  refreshHud();
  pumpSfx();
  requestAnimationFrame(frame);
}

function startGame(map, diff) {
  unlockAudio();
  if (handle) wasm.td_destroy(handle);
  current = { map, diff };
  handle = wasm.td_create(map, diff, (Date.now() & 0xffffffff) >>> 0);
  wasm.td_tick(handle, 0);
  running = true;
  last = 0;
  menu.hidden = true;
  document.getElementById("maps").hidden = true;
  setMusic("battle");
  fitCanvas();
  requestAnimationFrame(frame);
}

function fillMenu() {
  const mapSel = document.getElementById("map");
  mapSel.innerHTML = MAPS.map((n, i) => `<option value="${i}">${n}</option>`).join("");
  const rec = records();
  document.getElementById("records").textContent = MAPS.map((n, i) => {
    const bits = [0, 1, 2].map((d) => {
      const r = rec.maps[`${i}:${d}`];
      return r ? `${["Easy", "Normal", "Hard"][d]} wave ${r.wave}, ${r.stars} stars` : `${["Easy", "Normal", "Hard"][d]} none`;
    });
    return `${n}: ${bits.join("  ")}`;
  }).join(" · ") || "No runs yet. Clear a map to record stars.";
}

function fillShop() {
  shop.innerHTML = "";
  TOWERS.forEach((t, i) => {
    const b = document.createElement("button");
    b.className = "tower-btn";
    b.type = "button";
    b.innerHTML = `${t.name}<small>0g</small><span>${t.role}</span>`;
    b.addEventListener("click", () => {
      unlockAudio();
      wasm.td_action(handle, 1, i);
    });
    shop.appendChild(b);
  });
}

function bind() {
  const s = settings();
  muted = !!s.muted;
  musicVol = (s.music ?? 55) / 100;
  sfxVol = (s.sfx ?? 80) / 100;
  document.getElementById("vol-music").value = Math.round(musicVol * 100);
  document.getElementById("vol-sfx").value = Math.round(sfxVol * 100);
  document.getElementById("btn-mute").textContent = muted ? "Muted" : "Sound";

  menuMusic = new Audio("/assets/audio/music/menu.ogg");
  battleMusic = new Audio("/assets/audio/music/meadow.ogg");
  menuMusic.loop = true;
  battleMusic.loop = true;
  musicEl = menuMusic;
  menuMusic.volume = muted ? 0 : musicVol;
  battleMusic.volume = muted ? 0 : musicVol;

  document.getElementById("btn-play").onclick = () => {
    unlockAudio();
    setMusic("menu");
    menu.hidden = true;
    document.getElementById("maps").hidden = false;
  };
  document.querySelectorAll(".map-card").forEach((card) => {
    card.addEventListener("click", () => {
      startGame(+card.dataset.map, +document.getElementById("diff").value);
    });
  });
  document.getElementById("btn-pause").onclick = () => wasm.td_action(handle, 7, 0);
  document.getElementById("btn-speed").onclick = () => {
    const hud = refreshHud();
    const next = hud ? (hud.speed % 3) + 1 : 1;
    wasm.td_action(handle, 6, next);
  };
  document.getElementById("btn-wave").onclick = () => wasm.td_action(handle, 5, 0);
  document.getElementById("btn-cancel").onclick = () => wasm.td_action(handle, 10, 0);
  document.getElementById("btn-upgrade").onclick = () => wasm.td_action(handle, 3, 0);
  document.getElementById("btn-sell").onclick = () => wasm.td_action(handle, 4, 0);
  document.getElementById("btn-target").onclick = () => wasm.td_action(handle, 11, 0);
  document.getElementById("btn-menu").onclick = () => {
    running = false;
    menu.hidden = true;
    document.getElementById("maps").hidden = false;
    setMusic("menu");
    fillMenu();
  };
  document.getElementById("btn-mute").onclick = () => {
    muted = !muted;
    document.getElementById("btn-mute").textContent = muted ? "Muted" : "Sound";
    if (menuMusic) menuMusic.volume = muted ? 0 : musicVol;
    if (battleMusic) battleMusic.volume = muted ? 0 : musicVol;
    persistSettings();
  };
  document.getElementById("vol-music").oninput = (e) => {
    musicVol = e.target.value / 100;
    if (menuMusic) menuMusic.volume = muted ? 0 : musicVol;
    if (battleMusic) battleMusic.volume = muted ? 0 : musicVol;
    persistSettings();
  };
  document.getElementById("vol-sfx").oninput = (e) => {
    sfxVol = e.target.value / 100;
    persistSettings();
  };

  const point = (kind) => (ev) => {
    if (!handle) return;
    ev.preventDefault();
    unlockAudio();
    const p = worldFromEvent(ev);
    wasm.td_pointer(handle, p.x, p.y, kind);
  };
  canvas.addEventListener("pointermove", point(0));
  canvas.addEventListener("pointerdown", point(1));

  window.addEventListener("resize", fitCanvas);
  window.addEventListener("orientationchange", fitCanvas);
  window.addEventListener("keydown", (ev) => {
    if (!handle || menu.hidden === false || document.getElementById("maps").hidden === false) return;
    if (ev.key === " ") { ev.preventDefault(); wasm.td_action(handle, 7, 0); }
    if (ev.key === "1") wasm.td_action(handle, 6, 1);
    if (ev.key === "2") wasm.td_action(handle, 6, 2);
    if (ev.key === "3") wasm.td_action(handle, 6, 3);
    if (ev.key === "q") wasm.td_action(handle, 1, 0);
    if (ev.key === "w") wasm.td_action(handle, 1, 1);
    if (ev.key === "e") wasm.td_action(handle, 1, 2);
    if (ev.key === "r") wasm.td_action(handle, 1, 3);
    if (ev.key === "t") wasm.td_action(handle, 1, 4);
    if (ev.key === "u") wasm.td_action(handle, 3, 0);
    if (ev.key === "s") wasm.td_action(handle, 4, 0);
    if (ev.key === "Enter") wasm.td_action(handle, 5, 0);
    if (ev.key === "Escape") wasm.td_action(handle, 10, 0);
  });

  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    deferredInstall = e;
    document.getElementById("btn-install").hidden = false;
  });
  document.getElementById("btn-install").onclick = async () => {
    if (!deferredInstall) return;
    deferredInstall.prompt();
    await deferredInstall.userChoice;
    deferredInstall = null;
    document.getElementById("btn-install").hidden = true;
  };
}

async function registerSW() {
  if (!("serviceWorker" in navigator)) return;
  const reg = await navigator.serviceWorker.register("/sw.js");
  if (reg.waiting) document.getElementById("update").hidden = false;
  reg.addEventListener("updatefound", () => {
    const sw = reg.installing;
    sw?.addEventListener("statechange", () => {
      if (sw.state === "installed" && navigator.serviceWorker.controller) {
        document.getElementById("update").hidden = false;
      }
    });
  });
  document.getElementById("btn-update").onclick = () => {
    reg.waiting?.postMessage("skipWaiting");
    location.reload();
  };
}

async function boot() {
  fillMenu();
  fillShop();
  bind();
  atlas = new Image();
  atlas.src = "/assets/atlas.webp";
  setMusic("menu");
  await atlas.decode();
  await loadWasm();
  registerSW();
}

boot().catch((err) => {
  document.getElementById("banner").hidden = false;
  document.getElementById("banner").textContent = String(err);
});
