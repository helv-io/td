// The stage of the compendium. Monsters and towers stand on a live 3D
// diorama that can be orbited and zoomed, either still or in their showcase.
import { ENEMY_ART, TOWER_ART, loadAtlas, loadImage } from "./art3.js";
import { drawTower2d, towerBounds } from "./rig3.js";
import { ROSTER_FOES } from "./roster.js";
import { CAST, REGIONS } from "./show3.js";
import { REGIONS as LANDS } from "./campdefs.js";

const $ = (id) => document.getElementById(id);
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const coarse = matchMedia("(pointer: coarse)").matches;
const BEATS = { enter: "Advances", attack: "Attacks", hit: "Under fire", death: "Falls", rest: "Returns" };
const KEEP_BEATS = { build: "Rises", upgrade: "Upgrades", enter: "Foes approach", fight: "Fights", muster: "Musters", buff: "Rallies", won: "Victory", fell: "Comes down" };

let dio = null, dioP = null, raf = 0, last = 0, turn = 0, open = false;
let mode = "still", current = null, flat = null, hooks = {}, shownMode = "", shownBeat = "";
let touched = false;

export const loreOf = (kind) => CAST[ENEMY_ART[kind].key];
const regionName = (kind) => LANDS[loreOf(kind).region].name;

const root = () => $("compendium");
// matches the stacked layout in book3.css
const narrow = () => matchMedia("(max-width: 820px) and (orientation: portrait)").matches;

// ---------- setup ----------
export function buildStage(h) {
  hooks = h;
  const view = $("stage-view");
  bindOrbit(view);
  $("stage-modes").onclick = (ev) => {
    const b = ev.target.closest("button");
    if (!b || b.dataset.mode === mode) return;
    hooks.sfx?.("click");
    setMode(b.dataset.mode);
  };
  $("stage-hint").textContent = coarse ? "Drag to turn. Pinch to zoom." : "Drag to turn. Scroll to zoom.";
  const press = (id, fn) => { $(id).onclick = () => { hooks.sfx?.("click"); fn(); }; };
  press("stage-reset", () => dio?.orbit.reset());
  press("stage-in", () => dio?.orbit.dolly(0.8));
  press("stage-out", () => dio?.orbit.dolly(1.25));
  press("stage-full", () => setFull(!root().classList.contains("full")));
  press("book-fold", () => setFolded(!root().classList.contains("folded")));
  press("stage-prev", () => hooks.step?.(-1));
  press("stage-next", () => hooks.step?.(1));
  document.addEventListener("fullscreenchange", () => { if (!document.fullscreenElement && root().classList.contains("full") && native) { native = false; setFull(false); } });
  new ResizeObserver(measure).observe($("stage"));
  new ResizeObserver(measure).observe($("book-side"));
  new ResizeObserver(measure).observe($("stage-bar"));
  try { if (localStorage.getItem("td.book.fold") === "1") setFolded(true, true); } catch { /* storage is blocked */ }
}

function setFolded(on, quiet) {
  root().classList.toggle("folded", on);
  const b = $("book-fold");
  b.setAttribute("aria-expanded", String(!on));
  b.setAttribute("aria-label", on ? "Show details" : "Hide details");
  $("book-info").inert = on;
  if (!quiet) try { localStorage.setItem("td.book.fold", on ? "1" : "0"); } catch { /* storage is blocked */ }
  measure();
}

let native = false;
function setFull(on) {
  root().classList.toggle("full", on);
  const b = $("stage-full");
  b.setAttribute("aria-pressed", String(on));
  b.setAttribute("aria-label", on ? "Leave fullscreen" : "Fullscreen");
  b.dataset.hint = b.getAttribute("aria-label");
  b.querySelector("img").src = `/ui/v3/view/${on ? "shrink" : "expand"}.webp`;
  $("book-side").inert = on; $("compendium-body").inert = on;
  // the browser's own fullscreen where it exists; the layout fills the window regardless
  if (on && root().requestFullscreen && !document.fullscreenElement) root().requestFullscreen({ navigationUI: "hide" }).then(() => { native = true; if (!root().classList.contains("full")) document.exitFullscreen().catch(() => {}); }).catch(() => {});
  if (!on && document.fullscreenElement) { native = false; document.exitFullscreen().catch(() => {}); }
  measure();
}

// Tells the camera which part of the view is free of panels.
function measure() {
  if (!open) return;
  const s = $("stage").getBoundingClientRect();
  if (!s.width) return;
  const full = root().classList.contains("full"), side = $("book-side").getBoundingClientRect(), rail = $("compendium-body").getBoundingClientRect(), bar = $("stage-bar").getBoundingClientRect();
  const over = !full && !narrow();
  const inset = {
    l: over ? Math.max(0, rail.right - s.left) : 0,
    r: over && !root().classList.contains("folded") ? Math.max(0, s.right - side.left) : 0,
    t: Math.min(70, s.height * 0.12),
    b: Math.max(0, s.bottom - bar.top),
  };
  root().style.setProperty("--free-l", `${inset.l}px`);
  root().style.setProperty("--free-r", `${inset.r}px`);
  if (dio) dio.inset = inset;
  insets = inset;
  if (flat) flat.dirty = true;
}
let insets = { l: 0, r: 0, t: 0, b: 0 };

// ---------- input ----------
function bindOrbit(el) {
  const pts = new Map();
  let pinch = 0, vel = 0, at = 0, tapAt = 0, moved = 0;
  const spread = () => { const [a, b] = [...pts.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  const live = () => dio?.stage && current && !flat;
  el.addEventListener("pointerdown", (ev) => {
    if (!live()) return;
    try { el.setPointerCapture(ev.pointerId); } catch { /* synthetic events have no active pointer */ }
    pts.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    dio.orbit.held = true; dio.orbit.spin = 0; vel = 0; moved = 0; at = performance.now();
    if (pts.size === 2) pinch = spread();
    el.classList.add("grab");
  });
  el.addEventListener("pointermove", (ev) => {
    const p = pts.get(ev.pointerId);
    if (!p || !live()) return;
    const dx = ev.clientX - p.x, dy = ev.clientY - p.y;
    p.x = ev.clientX; p.y = ev.clientY;
    moved += Math.abs(dx) + Math.abs(dy);
    if (moved > 6) learn();
    if (pts.size === 1) {
      const k = 5.2 / Math.max(320, Math.min(el.clientWidth, el.clientHeight) * 1.4);
      dio.orbit.turn(-dx * k, dy * k * 0.8);
      const now = performance.now(), dt = Math.max(0.004, (now - at) / 1000);
      vel = vel * 0.6 + ((-dx * k) / dt) * 0.4; at = now;
    } else if (pts.size === 2) {
      const d = spread();
      if (pinch > 0 && d > 0) dio.orbit.dolly(pinch / d);
      pinch = d; vel = 0;
    }
  });
  const end = (ev) => {
    if (!pts.delete(ev.pointerId)) return;
    pinch = 0;
    if (pts.size || !dio) return;
    dio.orbit.held = false; el.classList.remove("grab");
    const now = performance.now();
    if (!calm.matches && now - at < 80 && moved > 6) dio.orbit.fling(vel);
    if (moved <= 6 && ev.type === "pointerup") { if (now - tapAt < 320) { dio.orbit.reset(); tapAt = 0; } else tapAt = now; }
  };
  el.addEventListener("pointerup", end);
  el.addEventListener("pointercancel", end);
  el.addEventListener("wheel", (ev) => {
    if (!live()) return;
    ev.preventDefault(); learn();
    const d = ev.deltaMode === 1 ? ev.deltaY * 30 : ev.deltaY;
    dio.orbit.dolly(Math.exp(Math.max(-120, Math.min(120, d)) * (ev.ctrlKey ? 0.01 : 0.0015)));
  }, { passive: false });
  // Safari's own pinch
  let g0 = 1;
  el.addEventListener("gesturestart", (ev) => { ev.preventDefault(); g0 = 1; });
  el.addEventListener("gesturechange", (ev) => { ev.preventDefault(); if (live() && !pts.size) { dio.orbit.dolly(g0 / ev.scale); g0 = ev.scale; } });
}
function learn() { if (!touched) { touched = true; $("stage-hint").classList.add("gone"); } }

// Keys while the compendium is open. Returns true when one was used.
export function stageKey(ev) {
  const key = ev.key.length === 1 ? ev.key.toLowerCase() : ev.key;
  if (key === "Escape") { if (root().classList.contains("full")) { setFull(false); return true; } return false; }
  if (key === "f") { setFull(!root().classList.contains("full")); return true; }
  if (key === "i") { setFolded(!root().classList.contains("folded")); return true; }
  if (key === "[" || key === "PageUp") { hooks.step?.(-1); return true; }
  if (key === "]" || key === "PageDown") { hooks.step?.(1); return true; }
  const inRail = ev.target.closest?.("#compendium-body");
  if (inRail && key.startsWith("Arrow")) {
    const list = [...$("compendium-body").querySelectorAll(".entry")], i = list.indexOf(ev.target.closest(".entry"));
    const across = narrow() ? 1 : Math.max(1, list.filter((b) => b.offsetTop === list[0].offsetTop).length);
    const d = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -across, ArrowDown: across }[key];
    const n = list[Math.max(0, Math.min(list.length - 1, i + d))];
    n?.focus(); n?.click();
    return true;
  }
  if (!current || flat || !dio?.stage) return false;
  const o = dio.orbit;
  switch (key) {
    case "ArrowLeft": case "a": o.turn(0.3, 0); break;
    case "ArrowRight": case "d": o.turn(-0.3, 0); break;
    case "ArrowUp": case "w": o.turn(0, 0.15); break;
    case "ArrowDown": case "s": o.turn(0, -0.15); break;
    case "+": case "=": o.dolly(0.85); break;
    case "-": case "_": o.dolly(1 / 0.85); break;
    case "r": case "0": case "Home": o.reset(); break;
    case "v": setMode(mode === "show" ? "still" : "show"); break;
    default: return false;
  }
  learn();
  return true;
}

// ---------- content ----------
function setMode(m) {
  mode = m;
  if (dio?.stage && !current?.loading) dio.setMode(m);
  paintMode();
}
function paintMode() {
  const st = dio?.stage, now = st && !current?.loading ? (mode = st.mode) : mode;
  if (now !== shownMode) {
    shownMode = now;
    for (const b of $("stage-modes").children) { const on = b.dataset.mode === now; b.classList.toggle("on", on); b.setAttribute("aria-pressed", String(on)); }
    root().classList.toggle("showing", now === "show");
  }
  const beat = st && current && !current.loading && st.mode === "show" ? (current.enemy ? BEATS : KEEP_BEATS)[st.beat] || "" : "";
  if (beat !== shownBeat) { shownBeat = beat; $("stage-beat").textContent = beat; }
}

function ensureDio() {
  if (dioP) return dioP;
  const mine = (dioP = import("./diorama3.js").then(({ Diorama }) => {
    if (dioP !== mine) return null;
    const c = document.createElement("canvas");
    c.className = "stage-gl";
    $("stage-view").prepend(c);
    dio = new Diorama(c, { low: coarse || hooks.quality?.() === "low" });
    dio.onSound = (n, vol) => hooks.sfx?.(n, { vol });
    dio.fixed = new URLSearchParams(location.search).has("hq");
    c.addEventListener("webglcontextlost", (ev) => { ev.preventDefault(); if (dio?.canvas !== c) return; dropDio(); if (open && current) showEntry(current.kind, current.enemy, current.level, current.name); });
    if (new URLSearchParams(location.search).has("test")) window.__dio = dio;
    return dio;
  }).catch((err) => { if (dioP === mine) { dioP = null; $("stage-view").querySelector(".stage-gl")?.remove(); } throw err; }));
  return mine;
}
function dropDio() {
  if (dio) { dio.dispose(); dio.canvas.remove(); }
  dio = null; dioP = null;
}

export function openStage() {
  open = true; last = 0;
  cancelAnimationFrame(raf);
  raf = requestAnimationFrame(loop);
  requestAnimationFrame(measure);
}
export function closeStage() {
  open = false; turn++; current = null; flat = null;
  cancelAnimationFrame(raf);
  if (root().classList.contains("full")) setFull(false);
  // give the memory back; models stay parsed for next time
  dropDio();
}

function loop(ts) {
  if (!open) return;
  raf = requestAnimationFrame(loop);
  const dt = last ? Math.min(0.05, Math.max(0, (ts - last) / 1000)) : 0.016;
  last = ts;
  if (current && !flat && dio?.stage && (!current.loading || current.swap)) { dio.frame(dt); paintMode(); }
  else if (flat) drawFlat(dt);
}

export async function showEntry(kind, enemy, level = 0, name = "") {
  const my = ++turn, stage = $("stage"), view = $("stage-view"), was = current;
  // another level of the same tower takes over where the last one stood
  const swap = !enemy && !!was && !was.enemy && was.kind === kind && !flat && !!dio?.stage && (!was.loading || was.swap);
  current = { kind, enemy, level, name, loading: true, swap };
  flat = null;
  root().classList.add("live");
  $("stage-name").textContent = name;
  $("stage-sub").textContent = enemy ? regionName(kind) : level > 2 ? "Specialization" : `Tier ${level + 1}`;
  $("stage-modes").hidden = false;
  $("stage-tools").hidden = false;
  $("stage-levels").hidden = enemy;
  view.tabIndex = 0;
  view.setAttribute("aria-label", `${enemy ? ROSTER_FOES[kind].name : name}, 3D model. Arrow keys turn it, plus and minus zoom, R resets the view.`);
  const gl = view.querySelector(".stage-gl"), c2 = $("portrait");
  c2.hidden = true;
  const land = enemy ? REGIONS[loreOf(kind).region] : REGIONS[0];
  stage.style.setProperty("--back", `url(/assets/v3/dio/back-${land}.webp)`);
  paintMode();
  if (!swap) { stage.classList.add("loading"); if (gl) gl.hidden = true; }
  try {
    const d = await ensureDio();
    if (my !== turn || !d) return;
    d.still = hooks.shake ? !hooks.shake() : false;
    measure();
    const asked = mode;
    if (!(await (enemy ? d.show(ENEMY_ART[kind].key, asked) : d.showKeep(kind, level, asked))) || my !== turn) return;
    if (mode !== asked) d.setMode(mode);
    current.loading = current.swap = false;
    d.canvas.hidden = false;
    stage.classList.remove("loading");
    measure();
    paintMode();
    d.frame(0);
    return;
  } catch (err) {
    console.warn("viewer", err);
    if (my !== turn) return;
  }
  // without WebGL the still likeness stands in
  $("stage-modes").hidden = true; $("stage-tools").hidden = true;
  root().classList.remove("live", "showing"); shownMode = "";
  $("stage-beat").textContent = ""; shownBeat = "";
  view.tabIndex = -1; view.setAttribute("aria-label", name);
  const g = view.querySelector(".stage-gl");
  if (g) g.hidden = true;
  const [atlas] = await Promise.all([loadAtlas(), loadImage(`/assets/v3/dio/back-${land}.webp`).catch(() => null)]);
  if (my !== turn) return;
  stage.classList.remove("loading");
  c2.hidden = false;
  current.loading = current.swap = false;
  flat = { atlas, kind, enemy, level, pop: swap || (was && !enemy && !was.enemy && was.kind === kind && !calm.matches) ? 0 : 1, dirty: true };
  measure();
  drawFlat(0);
}

// ---------- the likeness without WebGL ----------
function drawFlat(dt) {
  const F = flat, c = $("portrait");
  if (!F.dirty && F.pop >= 1) return;
  F.dirty = false;
  F.pop = Math.min(1, F.pop + dt * 4);
  const W = c.clientWidth, H = c.clientHeight, dpr = Math.min(devicePixelRatio || 1, 2);
  if (!W || !H) { F.dirty = true; return; }
  if (c.width !== Math.round(W * dpr) || c.height !== Math.round(H * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); }
  const g = c.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.clearRect(0, 0, W, H);
  g.imageSmoothingQuality = "high";
  const S = F.atlas.sprites, I = insets;
  const fw = W - I.l - I.r, fh = H - I.t - I.b, cx = I.l + fw / 2;
  const s = S[F.enemy ? ENEMY_ART[F.kind].key : `${TOWER_ART[F.kind].key}-${F.level}`];
  const b = F.enemy ? { x0: -s.ax * s.w, x1: (1 - s.ax) * s.w, y0: -s.ay * s.h, y1: (1 - s.ay) * s.h, w: s.w, h: s.h } : towerBounds(S, F.kind, F.level);
  // one scale for every tier, so that upgrades are seen to grow
  let ref = b;
  if (!F.enemy) { ref = { w: 0, h: 0 }; for (let l = 0; l < 5; l++) { const q = towerBounds(S, F.kind, l); ref.w = Math.max(ref.w, q.w); ref.h = Math.max(ref.h, q.h); } }
  const sc = Math.min((fw * 0.78) / ref.w, (fh * 0.8) / ref.h, 2.6);
  const X = cx - ((b.x0 + b.x1) / 2) * sc, Y = I.t + fh * 0.52 - ((b.y0 + b.y1) / 2) * sc;
  const col = !F.enemy && TOWER_ART[F.kind].levels[F.level].col;
  const rgb = col ? col.map((v) => Math.round(v * 255)).join(",") : "255,226,160";
  const R = Math.max(b.w, b.h) * sc * 0.75, gy = Y + ((b.y0 + b.y1) / 2) * sc;
  let gr = g.createRadialGradient(cx, gy, 0, cx, gy, R);
  gr.addColorStop(0, `rgba(${rgb},0.38)`); gr.addColorStop(1, `rgba(${rgb},0)`);
  g.fillStyle = gr; g.fillRect(cx - R, gy - R, R * 2, R * 2);
  // a patch of shade to stand on
  const bw = F.enemy ? b.w * sc : s.bw * sc;
  g.save(); g.translate(X, Y); g.scale(1, 0.5);
  gr = g.createRadialGradient(0, 0, 0, 0, 0, bw * 0.95);
  gr.addColorStop(0, "rgba(20,12,6,0.6)"); gr.addColorStop(1, "rgba(20,12,6,0)");
  g.fillStyle = gr; g.fillRect(-bw, -bw, bw * 2, bw * 2); g.restore();
  const e = 1 - (1 - F.pop) ** 3, k = sc * (0.94 + 0.06 * e);
  if (F.enemy) g.drawImage(F.atlas.image, s.x, s.y, s.w, s.h, X - s.w * s.ax * k, Y - s.h * s.ay * k, s.w * k, s.h * k);
  else drawTower2d(g, F.atlas, F.kind, F.level, X, Y, k);
}
