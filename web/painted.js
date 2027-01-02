// WebGL2 renderer for the 3D battlefield. game.js drives it through
// board.js. The land comes from scene3.js, figures from foes3.js, and the
// fight from the mixins battle3, volley3, fx3, field3 and meteor3.
import { Batch, program, texture } from "./gl2d.js";
import { PAINTED_MAPS, MODEL_KEYS, TOWER_ART, loadAtlas } from "./art3.js";
import { Skinner, loadModel } from "./foes3.js";
import { FieldCam, pick, norm } from "./cam3.js";
import { shapeLand } from "./land3.js";
import { paintLand } from "./kit3.js";
import { Scene, SUN, FIGURE_GLSL, loadScenery } from "./scene3.js";
import { Solids } from "./solids3.js";
import { towerKey } from "./tower3.js";
import { fx } from "./fx3.js";
import { volley, makeKeep, aimAt, FIELD_SCALE } from "./volley3.js";
import { battle } from "./battle3.js";
import { field } from "./field3.js";
import { meteor } from "./meteor3.js";

const FULL_VS = `#version 300 es
out vec2 vNdc;
void main(){
  vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2)*2.0-1.0;
  vNdc=p; gl_Position=vec4(p,0.0,1.0);
}`;

// Vignette over the whole view, deepening and flaring while a meteor falls.
const VEIL_FS = `#version 300 es
precision highp float;
in vec2 vNdc;
uniform vec4 uVeil; // gloom, glare, focus x, focus y in ndc
uniform float uAspect, uCalm;
out vec4 o;
void main(){
  vec2 p=(vNdc-uVeil.zw*0.6)*vec2(uAspect,1.0);
  float r=length(p)/max(1.0,uAspect*0.8);
  float base=0.26*smoothstep(0.6,1.4,length(vNdc*vec2(0.85,0.95)));
  float v=smoothstep(0.25,1.35,r)*uVeil.x;
  float top=smoothstep(0.1,1.0,vNdc.y)*0.35*uVeil.x;
  float a=clamp(max(base,v*0.85+top)+uCalm*0.3*smoothstep(0.5,1.3,r),0.0,0.92);
  vec3 c=mix(vec3(0.05,0.03,0.07),vec3(0.2,0.06,0.03),clamp(top*2.0+uCalm,0.0,1.0));
  float g=uVeil.y*(0.45+0.55*exp(-r*1.6));
  o=vec4(c*a*(1.0-g)+vec3(1.0,0.86,0.62)*g,a*(1.0-g));
}`;
// The pulse of an impact: colours split apart from its centre.
const SPLIT_FS = `#version 300 es
precision highp float;
in vec2 vNdc;
uniform sampler2D uTex; uniform vec3 uSplit;
out vec4 o;
void main(){
  vec2 uv=vNdc*0.5+0.5, d=uv-uSplit.xy;
  float r=length(d);
  vec2 s=d*uSplit.z*(0.006+0.016*r);
  vec2 w=d/(r+1e-3)*sin(r*40.0-uSplit.z*10.0)*0.004*uSplit.z;
  o=vec4(texture(uTex,uv+w+s).r,texture(uTex,uv+w).g,texture(uTex,uv+w-s).b,1.0);
}`;

const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;

function noiseCanvas() {
  const N = 256;
  const c = document.createElement("canvas");
  c.width = c.height = N;
  const ctx = c.getContext("2d");
  const img = ctx.createImageData(N, N);
  let seed = 1234;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const acc = new Float32Array(N * N);
  for (const [cells, amp] of [[8, 0.5], [16, 0.28], [32, 0.15], [64, 0.07]]) {
    const g = Float32Array.from({ length: cells * cells }, rnd);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const fx = (x / N) * cells, fy = (y / N) * cells;
      const x0 = Math.floor(fx), y0 = Math.floor(fy);
      let tx = fx - x0, ty = fy - y0;
      tx = tx * tx * (3 - 2 * tx); ty = ty * ty * (3 - 2 * ty);
      const x1 = (x0 + 1) % cells, y1 = (y0 + 1) % cells;
      const a = lerp(g[y0 * cells + x0], g[y0 * cells + x1], tx);
      const b = lerp(g[y1 * cells + x0], g[y1 * cells + x1], tx);
      acc[y * N + x] += lerp(a, b, ty) * amp;
    }
  }
  for (let i = 0; i < N * N; i++) {
    const v = clamp((acc[i] - 0.5) * 1.8 + 0.5, 0, 1) * 255;
    img.data[i * 4] = img.data[i * 4 + 1] = img.data[i * 4 + 2] = v;
    img.data[i * 4 + 3] = 255;
  }
  ctx.putImageData(img, 0, 0);
  return c;
}

const GLYPHS = "0123456789+";
function glyphCanvas() {
  const c = document.createElement("canvas");
  c.width = 64 * GLYPHS.length; c.height = 80;
  const ctx = c.getContext("2d");
  ctx.font = "800 64px Grenze, serif";
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  ctx.lineJoin = "round";
  [...GLYPHS].forEach((ch, i) => {
    ctx.lineWidth = 11; ctx.strokeStyle = "#2a1608";
    ctx.strokeText(ch, i * 64 + 32, 42);
    ctx.fillStyle = "#fff";
    ctx.fillText(ch, i * 64 + 32, 42);
  });
  return c;
}


export class PaintedBoard {
  constructor(canvas) {
    this.canvas = canvas;
    const q = new URLSearchParams(location.search);
    const coarse = matchMedia("(pointer: coarse)").matches;
    const gl = canvas.getContext("webgl2", { antialias: !coarse, alpha: false, stencil: true, premultipliedAlpha: true, powerPreference: "high-performance" });
    if (!gl) throw new Error("WebGL2 unavailable");
    this.gl = gl;
    this.under = new Batch(gl); this.aloft = new Batch(gl); this.batch = new Batch(gl);
    this.veil = program(gl, FULL_VS, VEIL_FS);
    this.splitter = program(gl, FULL_VS, SPLIT_FS);
    this.noiseTex = texture(gl, noiseCanvas(), { repeat: true });
    this.glyphTex = texture(gl, glyphCanvas());
    document.fonts?.load("800 64px Grenze").then(() => {
      gl.deleteTexture(this.glyphTex);
      this.glyphTex = texture(gl, glyphCanvas());
    }).catch(() => {});
    this.scene = new Scene(gl, this.noiseTex);
    this.skin = new Skinner(gl, true, FIGURE_GLSL);
    this.solids = new Solids(gl);
    this.cam = new FieldCam();
    this.models = {};
    this.reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.quality = coarse ? "medium" : "high";
    this.shake = 0; this.shakeAge = 0; this.shakeEnabled = true;
    this.fps = 60; this.frames = 0; this.fpsTime = 0; this.slowFor = 0;
    this.time = 0;
    this.dusk = 0; this.duskGoal = 0;
    this.duskLock = q.has("dusk") ? clamp(+q.get("dusk") || 0, 0, 1) : null;
    if (this.duskLock != null) this.dusk = this.duskGoal = this.duskLock;
    this.lockQuality = q.has("hq");
    if (this.lockQuality) this.quality = "high";
    this.def = PAINTED_MAPS[0];
    this.k2c = 64 / this.def.scale; // tiles -> core px
    this.W = 1; this.H = 1;
    this.joltK = 0; this.joltT = 0; this.kickK = 0; this.kickDir = [0, 1];
    this.gy = (x, y) => (this.land ? this.land.walk(x, y) : 0);
    this.reset();
    this.ready = Promise.all([
      loadAtlas().then((a) => { this.S = a.sprites; this.atlasTex = texture(gl, a.image); }),
      loadScenery().then((packs) => this.scene.use(packs)),
      ...MODEL_KEYS.map((k) => loadModel(k).then((m) => { this.models[k] = m; })),
      ...TOWER_ART.map((t) => this.want(towerKey(t.key, 0))),
    ]);
    this.resize();
  }

  // Fetches a tower model once.
  want(key) {
    if (this.models[key]) return Promise.resolve(this.models[key]);
    return loadModel(key).then((m) => (this.models[key] = m)).catch((err) => { console.warn(err.message); return null; });
  }

  reset() {
    this.resetBattle();
    this.resetField();
    this.resetMeteor();
    this.ambient = [];
    this.birds = [];
    this.birdT = 4;
    this.ghost = null;
    this.range = null;
    this.rangeKey = "";
    this.buildOn = false;
    this.buildFade = 0;
    this.hover = null;
    this.marked = null;
    this.path = [];
    this.plots = [];
    this.plotByCell = new Map();
    this.emitT = 0;
    this.lodBias = 0;
    this.simDt = 0;
  }

  // ---------- setup ----------
  async buildMap(map, layout) {
    await this.ready;
    this.reset();
    const lo = this.quality === "low";
    const scale = lo ? 0.75 : this.quality === "high" ? 1.25 : 1;
    const key = `${layout.key}:${this.quality}`;
    this.def = PAINTED_MAPS[map] || PAINTED_MAPS[0];
    if (this.built !== key) {
      this.land = null;
      const land = shapeLand(layout, this.def.id, { detail: lo ? 0.6 : this.quality === "medium" ? 0.8 : 1 });
      const paint = await paintLand(land, scale);
      this.scene.build(land, paint, this.quality);
      for (const m of this.scene.marks) m.up = m.h - land.walk(m.x, m.y);
      this.land = land; this.built = key;
      // let go of towers the last battle left on the GPU
      this.skin.evict(new Set(Object.values(this.models).filter((m) => !m.tower || m.key.endsWith("-0"))));
    }
    const k = this.k2c;
    const track = (pts) => {
      let d = 0;
      const P = pts.map(([x, y], i, arr) => {
        if (i) d += Math.hypot(x - arr[i - 1][0], y - arr[i - 1][1]) * k;
        return { x: x * k, y: y * k, d };
      });
      P.len = d;
      return P;
    };
    this.lanes = (layout.lanes || [layout.path]).map(track);
    this.sky = track(layout.sky || []);
    this.path = this.lanes[0];
    this.pathLen = this.path.len;
    this.endless = !!layout.gen;
    this.plots = layout.plots.map((p, i) => ({ i, col: p.col, row: p.row, x: p.x * k, y: p.y * k, used: false }));
    for (const p of this.plots) this.plotByCell.set(p.col + p.row * 16, p);
    for (let i = 0; i < (this.land.look.snow ? 160 : 50); i++) this.ambient.push(this.newMote(true));
    this.dusk = this.duskGoal = this.duskLock ?? 0;
    this.resize();
    this.frameDefault();
  }

  newMote(anywhere) {
    return { x: rand(-100, 1380), y: rand(-100, 820), h: rand(10, this.land.look.snow ? 320 : 110), ph: rand(0, 6.28), sp: rand(0.5, 1.4), leaf: Math.random() < (this.land.look.leaves ?? 0.3), life: anywhere ? rand(0, 8) : 0 };
  }

  along(d, P = this.path) {
    if (!P.length) return { x: 0, y: 0, dx: 1, dy: 0 };
    d = clamp(d, 0, P.len);
    let lo = 0, hi = P.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (P[m].d <= d) lo = m; else hi = m; }
    const a = P[lo], b = P[hi], seg = Math.max(1e-3, b.d - a.d), t = (d - a.d) / seg;
    return { x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t), dx: (b.x - a.x) / seg, dy: (b.y - a.y) / seg };
  }

  // ---------- camera ----------
  frameDefault() {
    const portrait = this.W / this.H < 1.2;
    let fx = 640, fy = 372;
    if (portrait && this.path.length) {
      // upright screens open on the stretch where the fighting starts
      const p = this.along(this.path.len * 0.3);
      fx = p.x; fy = lerp(385, p.y, 0.5);
    }
    // short landscape screens: lift the field clear of the dock
    if (!portrait && this.H <= 500) fy += 40;
    this.cam.setHome(fx, fy, !portrait && this.endless ? { zoom: 1.08 } : {});
  }

  resize() {
    const w = this.canvas.clientWidth || window.innerWidth;
    const h = this.canvas.clientHeight || window.innerHeight;
    const changed = w !== this.W || h !== this.H;
    this.W = w; this.H = h;
    const cap = this.quality === "high" ? 2 : this.quality === "medium" ? 1.5 : 1;
    // keep the fill cost in hand on very large screens
    this.dpr = Math.min(devicePixelRatio || 1, cap, Math.max(1, Math.sqrt(3.2e6 / (w * h))));
    const cw = Math.round(w * this.dpr), ch = Math.round(h * this.dpr);
    if (this.canvas.width !== cw || this.canvas.height !== ch) { this.canvas.width = cw; this.canvas.height = ch; }
    const home = !this.cam.away;
    this.cam.resize(w, h);
    if (changed && home) this.frameDefault();
  }

  setQuality(q) { this.quality = q; this.resize(); }

  // Moves the view so that the ground under one pixel comes under another.
  drag(x0, y0, x1, y1) {
    const a = this.cam.onPlane(x0, y0), b = this.cam.onPlane(x1, y1);
    let dx = a.x - b.x, dz = a.z - b.z;
    const l = Math.hypot(dx, dz); if (l > 400) { dx *= 400 / l; dz *= 400 / l; }
    this.cam.pan(dx, dz); this.cam.snap();
    return [dx, dz];
  }
  // Eases the view so that what is on screen moves by (dx, dy) pixels.
  shift(dx, dy) {
    const c = this.cam, x = this.W / 2, y = this.H / 2, a = c.onPlane(x, y), b = c.onPlane(x + dx, y + dy);
    c.stop(); c.pan(a.x - b.x, a.z - b.z);
  }
  // Eases the view so that a cell's box rises `dy` pixels, or as near as the
  // camera may go, keeping its top below `top`. Moves only if `fits` accepts
  // the box where it would come to rest.
  liftView(col, row, dy, top, fits) {
    const c = this.cam, was = { ...c.now }, from = { ...c.goal };
    const ahead = () => { Object.assign(c.now, c.goal); c.update(); return this.boxOf(col, row); };
    const b0 = ahead(), r = this.canvas.getBoundingClientRect(), x = (b0.left + b0.right) / 2 - r.left, y = b0.bottom - r.top;
    let b = b0, by = dy;
    for (let i = 0; i < 3; i++) {
      Object.assign(c.now, from); Object.assign(c.goal, from); c.update();
      const p = c.onPlane(x, y), q = c.onPlane(x, y - by);
      c.pan(p.x - q.x, p.z - q.z);
      b = ahead();
      const miss = b.top < top ? b.top - top : b.bottom - (b0.bottom - dy);
      if (Math.abs(miss) < 2) break;
      by += miss;
    }
    Object.assign(c.now, was); c.update();
    if (b0.bottom - b.bottom < 4 || !fits(b)) { Object.assign(c.goal, from); return false; }
    c.stop();
    return true;
  }
  gliding() { const c = this.cam; return Math.hypot(c.goal.x - c.now.x, c.goal.z - c.now.z) > 1.5; }
  // Zooms toward a pixel.
  zoomAt(k, x = this.W / 2, y = this.H / 2) {
    const c = this.cam, before = c.onPlane(x, y), was = c.goal.zoom;
    c.dolly(k);
    const f = 1 - c.goal.zoom / was;
    if (f > 0) c.pan((before.x - c.goal.x) * f, (before.z - c.goal.z) * f);
  }

  updateCamera(dt) {
    const c = this.cam;
    let sx = 0, sy = 0;
    if (this.shakeEnabled && this.shake > 0.002 && this.shakeAge < 0.25) {
      this.shakeAge += dt;
      const amp = this.shake * 90 * Math.max(0, 1 - this.shakeAge / 0.25);
      sx = rand(-1, 1) * amp; sy = rand(-1, 1) * amp * 0.6;
    } else { this.shake = 0; this.shakeAge = 0; }
    const size = Math.min(1.3, Math.max(0.7, this.W / 1100));
    if (this.joltK > 0.01) {
      this.joltT += dt; this.joltK *= Math.exp(-dt * 6.5);
      const a = Math.min(2.2, this.joltK * this.joltK) * 15 * size;
      sx += (Math.sin(this.joltT * 61) + Math.sin(this.joltT * 37.7) * 0.6) * a * 0.6;
      sy += (Math.sin(this.joltT * 53 + 1) + Math.sin(this.joltT * 29.3) * 0.6) * a * 0.6;
    }
    if (this.kickK > 0.01) {
      // one hard shove that springs back
      this.kickT += dt; this.kickK *= Math.exp(-dt * 9);
      const a = Math.cos(this.kickT * 38) * this.kickK * 22 * size;
      sx += this.kickDir[0] * a; sy += this.kickDir[1] * a;
    }
    c.shift = [sx, sy];
    const lean = this.push > 0 && this.doom && this.shakeEnabled;
    c.push = lean ? 1 + 0.08 * this.push + this.kickK * 0.05 : 1;
    c.toward = lean ? [this.doom.x, this.doom.y] : null;
    c.step(dt, this.reduced);
  }

  // A rolling quake of the camera, 0 to 1 and beyond.
  jolt(k) { if (this.shakeEnabled && !this.reduced) this.joltK = Math.min(1.6, Math.max(this.joltK, k)); }
  punch() { if (this.shakeEnabled && !this.reduced) { this.kickK = 1; this.kickT = 0; this.kickDir = [rand(-0.4, 0.4), 1]; } }

  setShake(amount) {
    if (!this.shakeEnabled || this.reduced) { this.shake = 0; return; }
    const next = clamp(amount || 0, 0, 0.04);
    if (next > this.shake + 0.01 && this.shakeAge === 0) this.shake = next;
  }

  local(cx, cy) { const r = this.canvas.getBoundingClientRect(); return [cx - r.left, cy - r.top]; }
  // The ground under a client pixel, in tiles.
  groundWorld(cx, cy) {
    const [x, y] = this.local(cx, cy), g = this.cam.onGround(x, y, this.gy, 20, -4);
    return { x: g.x / this.k2c, z: g.z / this.k2c };
  }

  // `free` looks only for empty plots, as when placing a tower.
  groundHit(cx, cy, free = false) {
    const [px, py] = this.local(cx, cy), posts = [], spots = [];
    if (free) {
      for (const p of this.plots) if (!p.used) spots.push({ x: p.x, z: p.y, y: 0, plot: p });
      const r = pick(this.cam, px, py, this.gy, posts, spots, 62), p = r.hit?.plot;
      return { x: r.x / this.k2c, z: r.z / this.k2c, col: p ? p.col : -1, row: p ? p.row : -1, plot: !!p };
    }
    for (const t of this.towers.values()) if (t.plot) posts.push({ x: t.x, z: t.y, y: this.gy(t.x, t.y), r: t.half * 0.9, h: t.top * 0.92, plot: t.plot });
    if (this.chest) posts.push({ x: this.chest.x, z: this.chest.y, y: this.gy(this.chest.x, this.chest.y), r: 26, h: 36, chest: true });
    for (const p of this.plots) spots.push({ x: p.x, z: p.y, y: 0, plot: p });
    const r = pick(this.cam, px, py, this.gy, posts, spots);
    const out = { x: r.x / this.k2c, z: r.z / this.k2c };
    if (r.hit?.chest) return { ...out, col: -1, row: -1, plot: false, chest: true };
    const p = r.hit?.plot;
    return { ...out, col: p ? p.col : -1, row: p ? p.row : -1, plot: !!p };
  }

  hoverAt(hit) { this.hover = hit && hit.col >= 0 ? this.plotByCell.get(hit.col + hit.row * 16) : null; }

  cellCenter(col, row) {
    const p = this.plotByCell.get(Math.floor(col) + Math.floor(row) * 16);
    return p ? { x: p.x, y: p.y } : { x: (col + 0.5) * this.k2c, y: (row + 0.5) * this.k2c };
  }
  toClient(x, y, h = 0) {
    const r = this.canvas.getBoundingClientRect(), p = this.cam.project(x, this.gy(x, y) + h, y);
    return { x: p[0] + r.left, y: p[1] + r.top };
  }
  screenOf(col, row) {
    const c = this.cellCenter(col, row);
    return this.toClient(c.x + (col - Math.floor(col)) * this.k2c, c.y + (row - Math.floor(row)) * this.k2c);
  }
  // Where a point given in tiles shows on screen.
  screenAt(x, z, h = 0) { return this.toClient(x * this.k2c, z * this.k2c, h / this.def.scale); }
  boxOf(col, row) {
    const c = this.cellCenter(col, row), g = this.ghost;
    const t = this.towerAt(c.x, c.y) || (g && g.x === c.x && g.y === c.y && g.top ? g : { half: 32, top: 100 });
    const r = this.cam.view.r, a = this.toClient(c.x - r[0] * t.half, c.y - r[2] * t.half), b = this.toClient(c.x + r[0] * t.half, c.y + r[2] * t.half);
    const top = this.toClient(c.x, c.y, t.top), f = [Math.sin(this.cam.now.yaw), Math.cos(this.cam.now.yaw)], low = this.toClient(c.x + f[0] * t.half, c.y + f[1] * t.half);
    return { left: Math.min(a.x, b.x), right: Math.max(a.x, b.x), top: top.y, bottom: Math.max(low.y, a.y) };
  }

  // How a sound at a point of the simulation reaches the listener: panned
  // across the view and quieter outside it.
  hear(x, y) {
    const c = 1 / this.def.scale, p = this.cam.project(x * c, 0, y * c);
    const u = (p[0] - this.W / 2) / (this.W / 2), v = (p[1] - this.H / 2) / (this.H / 2);
    const out = Math.max(0, Math.abs(u) - 1, Math.abs(v) - 1);
    return { pan: clamp(u, -1, 1) * 0.6, vol: Math.max(0.35, 1 - out * 0.6) };
  }

  // ---------- marks ----------
  markPlot(col, row) { this.clearMarks(); this.marked = this.plotByCell.get(col + row * 16) || null; }
  clearMarks() { this.marked = null; this.rangeKey = ""; this.ghost = null; this.range = null; this.buildOn = false; }
  setBuildGrid(on) { this.buildOn = !!on; }
  showRange(col, row, range) {
    const c = this.cellCenter(col, row);
    this.range = { x: c.x, y: c.y, r: range / this.def.scale, born: this.range ? this.range.born : this.time };
  }
  setGhost(kind, col, row, valid, range) {
    if (!this.plotByCell.has(col + row * 16)) return;
    this.showRange(col, row, range);
    const c = this.cellCenter(col, row);
    let g = this.ghost;
    if (!g || g.kind !== kind || !g.keep) g = makeKeep(kind, 0, c.x, c.y, this.models[towerKey(TOWER_ART[kind].key, 0)], 0, FIELD_SCALE);
    Object.assign(g, { x: c.x, y: c.y, valid, yaw: this.keepYaw(kind, c.x, c.y) });
    const r = this.roadNear(c.x, c.y);
    aimAt(g, r.x, r.y, 20, true);
    this.ghost = g;
    this.range.bad = !valid;
  }
  setWave(wave, last = 0, floor = 0) {
    if (this.duskLock != null) return;
    // endless runs pass through dusk and back to dawn every thirty waves
    const t = last ? Math.max(floor, clamp((wave / last - 0.45) / 0.4, 0, 1)) : this.endless ? clamp(1.25 - Math.abs(((wave + 4) % 30) - 21) / 8, 0, 1) : clamp((wave - 9) / 8, 0, 1);
    this.duskGoal = t * t * (3 - 2 * t) * 0.85;
  }

  // ---------- per-frame update ----------
  update(dt) {
    this.time += dt;
    this.dusk += (this.duskGoal - this.dusk) * Math.min(1, dt * 0.6);
    this.buildFade += ((this.buildOn ? 1 : 0) - this.buildFade) * Math.min(1, dt * 10);

    this.updateMeteor(dt);
    const held = this.frozen();
    if (!held) this.updateBattle(dt);
    this.updateField(dt);
    if (this.ghost?.keep) this.ghost.keep.step(dt);

    const amb = this.reduced ? 0.3 : this.quality === "low" ? 0.4 : 1;
    this.emitT += dt * amb;
    const smoke = this.land.lookName === "ridge" ? [0.62, 0.58, 0.58] : [0.92, 0.9, 0.9];
    while (this.emitT > 0.08) {
      this.emitT -= 0.08;
      for (const m of this.scene.marks) {
        if (m.kind === "torch" && Math.random() < 0.3) this.add({ s: "fx-glow", x: m.x + rand(-2, 2), y: m.y, h: m.up + 8, vx: rand(-4, 10), vh: rand(15, 35), life: rand(0.6, 1.4), size: rand(3, 5), grow: 0.2, col: [1, 0.6, 0.2], add: 1 });
        else if (m.kind === "smoke" && Math.random() < 0.22) this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x: m.x, y: m.y, h: m.up, vx: rand(6, 12), vy: rand(-2, 4), vh: rand(10, 16), life: rand(3, 4.5), size: 10, grow: 4, col: smoke, a: 0.32, rot: rand(0, 6), vr: 0.3, fadeIn: 0.15 });
      }
      for (const f of this.land.falls) if (Math.random() < 0.5) {
        const o = rand(-f.w, f.w), l = rand(8, 24), x = f.x - f.dy * o + f.dx * l, y = f.y + f.dx * o + f.dy * l;
        this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x, y, h: f.low - this.gy(x, y) + 6, vx: rand(-8, 8), vy: rand(4, 14), vh: rand(6, 16), life: rand(1.2, 2.2), size: rand(14, 24), grow: 2.4, col: [0.95, 0.98, 1], a: 0.3, rot: rand(0, 6), fadeIn: 0.3 });
      }
    }
    if (!this.reduced) {
      this.birdT -= dt;
      if (this.birdT <= 0 && this.dusk < 0.5) {
        this.birdT = rand(14, 26);
        const y0 = rand(80, 500), n = 3 + ((Math.random() * 4) | 0);
        for (let i = 0; i < n; i++) this.birds.push({ x: -200 - i * 26 - rand(0, 10), y: y0 + (i % 2 ? 1 : -1) * i * 12, h: 220 + rand(-10, 10), ph: rand(0, 6) });
      }
      for (const b of this.birds) { b.x += 80 * dt; b.y -= 10 * dt; b.ph += dt * 9; }
      this.birds = this.birds.filter((b) => b.x < 1500);
    }

    const pdt = held ? 0 : this.over ? dt * this.pace() : this.paused ? 0 : dt * Math.min(2, this.speed || 1) * this.pace();
    this.stepFx(pdt);
    for (const f of this.floats) f.age += pdt;
    this.floats = this.floats.filter((f) => f.age < 0.9);
  }

  // ---------- drawing ----------
  // Large marks follow the lie of the land.
  drape(s, x, y, c, n, st, lift) {
    const N = 6, P = [];
    for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++) {
      const u = (i / N) * 2 - 1, v = (j / N) * 2 - 1, px = x + u * c - v * n, py = y + u * n + v * c;
      P.push([px, this.gy(px, py) + lift, py]);
    }
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const o = j * (N + 1) + i;
      this.under.quad3(P[o], P[o + 1], P[o + N + 2], P[o + N + 1], lerp(s.u0, s.u1, i / N), lerp(s.v0, s.v1, j / N), lerp(s.u0, s.u1, (i + 1) / N), lerp(s.v0, s.v1, (j + 1) / N), st);
    }
  }

  // centred quad in screen space
  blit(s, x, y, w, h, rot, st) {
    if (typeof s === "string") s = this.S[s];
    const hw = w / 2, hh = h / 2, c = Math.cos(rot), n = Math.sin(rot);
    const ax = c * hw, ay = n * hw, bx = -n * hh, by = c * hh;
    this.batch.quad(x - ax - bx, y - ay - by, x + ax - bx, y + ay - by, x + ax + bx, y + ay + by, x - ax + bx, y - ay + by, s.u0, s.v0, s.u1, s.v1, st);
  }
  rect(x, y, w, h, st) {
    const s = this.S["fx-white"], u = (s.u0 + s.u1) / 2, v = (s.v0 + s.v1) / 2;
    this.batch.quad(x, y, x + w, y, x + w, y + h, x, y + h, u, v, u, v, st);
  }

  lightUp() {
    const sc = this.scene, cap = this.quality === "low" ? 5 : this.quality === "medium" ? 8 : 12;
    sc.lamps = 0;
    const L = (x, y, r, i, c, h = 40) => { if (sc.lamps < cap) sc.lamp(x, this.gy(x, y) + h, y, r * 1.15, i, c); };
    const dk = Math.max(this.dusk, this.gloom * 0.8);
    this.meteorLights(L);
    for (const l of this.lights.slice(-4)) L(l.x, l.y, l.r, l.i * (1 - l.age / l.life) * (0.5 + dk), l.col, l.h ?? 30);
    if (this.aiming?.ok) L(this.aiming.x, this.aiming.y, this.aiming.r * 1.6, 0.5, this.aiming.kind === "meteor" ? [1, 0.5, 0.15] : [0.4, 0.7, 1]);
    const fl = 0.9 + Math.sin(this.time * 11) * 0.06 + Math.sin(this.time * 17.3) * 0.05;
    const marks = sc.marks;
    for (const m of marks) if (m.kind === "light" && m.of === "castle") L(m.x, m.y, 200, (0.12 + dk * 0.9) * fl, [1, 0.6, 0.25], 50);
    for (const m of marks) if (m.kind === "forge") L(m.x, m.y, 170, (0.25 + dk * 0.8) * fl, [1, 0.5, 0.18], m.up + 10);
    if (this.chest) L(this.chest.x, this.chest.y, 100, 0.3 + dk * 0.6, [1, 0.8, 0.35]);
    for (const z of this.zones.slice(-2)) L(z.x, z.y, z.r * 2.4, (0.4 + dk * 0.6) * Math.min(1, z.t), z.kind === 1 ? [1, 0.5, 0.15] : [0.4, 0.9, 0.2]);
    for (const e of this.enemies.values()) if (e.art.boss && (e.rage || dk > 0.05)) L(e.x, e.y, 180, 0.3 + dk * 0.5, [1, 0.4, 0.15], 70);
    for (const t of this.towers.values()) {
      if (t.off > 0) L(t.x, t.y, 130, 0.5 * fl, [1, 0.45, 0.15]);
      else if (t.lv.col) L(t.x, t.y, 140, 0.12 + dk * 0.7 + t.kick * 0.2, t.lv.col, t.top * 0.6);
    }
    if (dk > 0.05) {
      for (const m of marks) if (m.kind === "light" && m.of !== "castle") L(m.x, m.y, 130, dk * 0.75 * fl, [1, 0.62, 0.28]);
      for (const m of this.land.marks) if (m.k !== "castle") L(m.x, m.y, 120, dk * 0.6, [0.9, 0.25, 0.15]);
      for (const m of marks) if (m.kind === "glow") L(m.x, m.y, 130, dk * 0.7, [0.35, 0.7, 1]);
      for (const t of this.towers.values()) if (!t.lv.col && !(t.off > 0)) L(t.x, t.y, 130, dk * 0.6 * fl, [1, 0.62, 0.28], 60);
    }
  }

  drawVeil() {
    const gl = this.gl, u = this.veil.u, d = this.doom;
    gl.useProgram(this.veil.p);
    const p = d ? this.cam.project(d.x, 0, d.y) : [this.W / 2, this.H / 2];
    gl.uniform4f(u.uVeil, this.gloom * 0.8, this.glare * 0.45, clamp((p[0] / this.W) * 2 - 1, -1, 1), clamp(1 - (p[1] / this.H) * 2, -1, 1));
    gl.uniform1f(u.uAspect, this.W / this.H);
    gl.uniform1f(u.uCalm, this.aimK);
    gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.bindVertexArray(null);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  drawSplit() {
    const gl = this.gl, w = this.canvas.width, h = this.canvas.height, d = this.doom;
    gl.activeTexture(gl.TEXTURE0);
    if (!this.splitTex || this.splitW !== w || this.splitH !== h) {
      if (this.splitTex) gl.deleteTexture(this.splitTex);
      this.splitTex = gl.createTexture(); this.splitW = w; this.splitH = h;
      gl.bindTexture(gl.TEXTURE_2D, this.splitTex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, w, h, 0, gl.RGB, gl.UNSIGNED_BYTE, null);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    }
    gl.bindTexture(gl.TEXTURE_2D, this.splitTex);
    gl.copyTexSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 0, 0, w, h);
    const u = this.splitter.u, p = this.cam.project(d.x, 0, d.y);
    gl.useProgram(this.splitter.p);
    gl.uniform1i(u.uTex, 0);
    gl.uniform3f(u.uSplit, p[0] / this.W, 1 - p[1] / this.H, this.split);
    gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST);
    gl.bindVertexArray(null);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  drawPlot(p) {
    const g = this.gy(p.x, p.y), hov = this.hover === p || this.marked === p ? 1 : 0, lit = Math.max(this.buildFade, hov);
    if (p.used) { this.scene.put("footing", p.x, g, p.y, 1.1, p.i * 1.3); return; }
    const k = lerp(0.95, 1.15, lit);
    this.scene.put("plot", p.x, g, p.y, 1.1, p.i * 1.3, [k, k, k * 0.97]);
    const pulse = this.reduced ? 0.7 : 0.6 + Math.sin(this.time * 4 + p.i) * 0.25;
    const a = Math.max(this.buildFade * pulse, hov * 0.9);
    if (a > 0.02) {
      this.flat("fx-glow", p.x, p.y, 96, this.style(1, 0.8, 0.35, a * 0.55, 1), 0, 5);
      this.flat("fx-ring", p.x, p.y, 78, this.style(1, 0.85, 0.45, a, 1), 0, 5);
    }
  }

  drawText(f) {
    const u = f.age / 0.9;
    const [px, py, depth] = this.cam.project(f.x, this.gy(f.x, f.y) + f.h + u * 26, f.y);
    const z = clamp(this.cam.focal / depth, 0.8, 1.5);
    const pop = u < 0.15 ? 0.6 + (u / 0.15) * 0.6 : u < 0.25 ? 1.2 - (u - 0.15) * 2 : 1;
    const size = (f.big ? 24 : f.crit ? 20 : f.gold ? 17 : 14) * z * pop;
    const adv = size * 0.5;
    const a = u > 0.65 ? 1 - (u - 0.65) / 0.35 : 1;
    const X = px - (adv * f.text.length) / 2, Y = py;
    const st = f.gold ? this.style(1, 0.84, 0.3, a) : f.crit ? this.style(1, 0.55, 0.25, a) : this.style(1, 0.95, 0.88, a);
    [...f.text].forEach((ch, i) => {
      const g = GLYPHS.indexOf(ch); if (g < 0) return;
      const cx = X + adv * (i + 0.5), hw = size * 0.5, hh = size * 0.62;
      this.batch.quad(cx - hw, Y - hh, cx + hw, Y - hh, cx + hw, Y + hh, cx - hw, Y + hh, g / GLYPHS.length, 0, (g + 1) / GLYPHS.length, 1, st);
    });
  }

  drawAmbient(dt) {
    const look = this.land.look, dk = this.dusk, S = this.solids;
    const nM = this.quality === "low" || this.reduced ? (look.snow ? 50 : 14) : this.ambient.length;
    const sp = this.reduced ? 0.2 : 1;
    for (let i = 0; i < nM; i++) {
      const m = this.ambient[i];
      m.life += dt * sp;
      if (look.snow) {
        m.x += (14 + Math.sin(m.life * 0.9 + m.ph) * 12) * m.sp * dt * sp;
        m.h -= 36 * m.sp * dt * sp;
        if (m.h < 0) { m.h = 320; m.x = rand(-100, 1380); m.y = rand(-100, 820); }
        const r = 2.5 + m.sp * 3;
        this.air("fx-glow", m.x, m.y, m.h, r * 1.8, r * 1.8, this.style(1, 1, 1, 0.9));
        continue;
      }
      m.x += (m.leaf ? 22 : 6) * m.sp * dt * sp;
      m.y += Math.sin(m.life * 0.7 + m.ph) * 6 * dt * sp + (m.leaf ? 8 * dt * sp : 0);
      if (m.leaf) { m.h -= 10 * dt * sp; if (m.h < 2) m.h = 140; }
      if (m.x > 1380 || m.y > 860) { m.x = m.leaf ? rand(-100, 600) : -100; m.y = rand(-100, 700); }
      const tw = 0.5 + 0.5 * Math.sin(m.life * 2 * m.sp + m.ph);
      if (m.leaf && dk < 0.6) S.tumble("leaf", m.x, this.gy(m.x, m.y) + m.h, m.y, 8, m.life * 3 + m.ph, m.ph, look.leaf);
      else if (dk > 0.3) this.halo(m.x, m.y, m.h * 0.5, 12, [0.85, 1, 0.4], tw * dk);
      else this.halo(m.x, m.y, m.h, 6, [1, 0.92, 0.65], tw * 0.55);
    }
    for (const b of this.birds) {
      this.flat("fx-shadow", b.x + 120, b.y + 90, 16, this.style(0.1, 0.08, 0.2, 0.15));
      S.along("bird", b.x, b.h, b.y, 1, 0, -0.12, 24, null, { time: b.ph });
    }
  }

  render(dt) {
    const gl = this.gl, W = this.canvas.width, H = this.canvas.height;
    gl.viewport(0, 0, W, H);
    if (!this.land || !this.S) { gl.clearColor(0.16, 0.2, 0.12, 1); gl.clear(gl.COLOR_BUFFER_BIT); return; }
    this.updateCamera(dt);
    this.update(dt);
    const cam = this.cam, sc = this.scene, skin = this.skin, T = this.reduced ? this.time * 0.25 : this.time;
    const low = this.quality === "low", mid = this.quality === "medium";

    // gather everything the frame holds
    const dk = this.dusk, [, moon, rain, gale] = this.weather, gm = this.gloom;
    const grade = [lerp(1, 0.74, dk) * (1 - rain * 0.12) * (1 - gm * 0.38), lerp(1, 0.7, dk) * (1 - moon * 0.16 - rain * 0.08) * (1 - gm * 0.45), lerp(1, 0.88, dk) * (1 - moon * 0.16) * (1 - gm * 0.36)];
    for (const B of [this.under, this.aloft]) { B.begin(); B.space(cam.vp, true); B.use(this.atlasTex); B.grade = grade; }
    skin.clear();
    this.enlistAll();
    for (const p of this.plots) this.drawPlot(p);
    this.drawMeteorGround();
    this.drawDecals();
    this.drawGroundFx();
    this.drawFieldGround();
    if (this.range) {
      const r = this.range, g = this.reduced ? 1 : Math.min(1, (this.time - r.born) / 0.2);
      const R = r.r * (0.85 + 0.15 * g), c = r.bad ? [1, 0.4, 0.3] : [1, 0.93, 0.7];
      this.flat("fx-range", r.x, r.y, R * 2, this.style(c[0], c[1], c[2], 0.85 * g, 0.15), 0, 3);
      this.solids.stand("hoop", r.x, this.gy(r.x, r.y), r.y, R * 0.97, 16, c, { a: 0.35 * g, seed: 1 });
    }
    this.drawAim();
    this.drawUnitFx();
    this.drawChest();
    const sel = this.towers.get(this.selected);
    if (sel && sel.kind === 5) sc.put("flag", sel.rx, this.gy(sel.rx, sel.ry), sel.ry, 1.1, cam.now.yaw);
    this.drawFieldGlow();
    for (const m of this.liveShots) this.drawShot(m);
    for (const m of this.extras) this.drawShot(m);
    this.drawShells();
    this.drawBeams();
    this.drawMeteorSky();
    this.drawParts();
    this.drawAmbient(dt);
    this.drawWeather();

    // shadows of what moves
    sc.moving = !low && !!sc.sm2;
    let calls = 0, tris = 0;
    if (sc.moving) sc.castMoving((vp) => { skin.draw(skin.depth, (u) => gl.uniformMatrix4fv(u.uVP, false, vp), true, false, { lighter: mid ? 2 : 1 }); calls += skin.calls; });
    gl.viewport(0, 0, W, H);

    const E = sc.env;
    E.air = [dk, gm, T, low ? 0 : mid ? 0.7 : 1]; E.sky = this.weather; E.wind = (this.reduced ? 0.3 : 1) + gale * 2.5;
    this.lightUp();
    const focus = [[cam.at[0], 0, cam.at[2], 160]];
    if (sel) focus.push([sel.x, 30, sel.y, 40]);
    if (this.ghost) focus.push([this.ghost.x, 30, this.ghost.y, 40]);
    if (this.aiming) focus.push([this.aiming.x, 0, this.aiming.y, 60]);
    sc.occlude(cam, dt, focus, Math.abs(Math.sin(cam.now.yaw / 2)) > 0.2 || cam.now.pitch < 0.68);
    sc.draw(cam, this.reduced ? 0 : dt * (1 + gale));
    calls += sc.calls; tris += sc.tris;

    this.under.flush();
    const back = norm([cam.view.r[0] * 0.8 + cam.view.f[0] * 0.5, 0.5, cam.view.r[2] * 0.8 + cam.view.f[2] * 0.5]);
    const lit = (u) => { sc.common(u); gl.uniform3fv(u.uBack, back); gl.uniform3f(u.uAmb, 1, 1, 1); };
    const isKeep = (m) => !!m.tower, isFoe = (m) => !m.tower;
    const xray = !low && this.enemies.size > 0 && this.towers.size > 0;
    if (xray) { gl.clear(gl.STENCIL_BUFFER_BIT); gl.enable(gl.STENCIL_TEST); gl.stencilFunc(gl.ALWAYS, 1, 255); gl.stencilOp(gl.KEEP, gl.KEEP, gl.REPLACE); }
    skin.draw(skin.prog, lit, true, false, { only: isKeep }); calls += skin.calls; tris += skin.tris;
    // creatures hidden behind towers show through them, once per pixel
    if (xray) {
      gl.stencilFunc(gl.EQUAL, 1, 255); gl.stencilOp(gl.KEEP, gl.KEEP, gl.ZERO);
      skin.draw(skin.ghost, (u) => { gl.uniformMatrix4fv(u.uVP, false, cam.vp); gl.uniform3f(u.uGhost, 1, 0.5, 0.35); }, true, true, { only: isFoe, func: gl.GREATER, lighter: mid ? 2 : 1 }); calls += skin.calls;
      gl.disable(gl.STENCIL_TEST);
    }
    skin.draw(skin.prog, lit, false, false, { only: isFoe }); calls += skin.calls; tris += skin.tris;
    skin.clear();

    const env = { vp: cam.vp, sun: SUN, eye: cam.eye, key: this.land.look.key, amb: grade };
    this.solids.draw(env);
    if (this.ghost?.keep) {
      this.placeKeep(this.ghost, skin, { cover: 0.7, tint: this.ghost.valid ? [0.6, 1, 0.6, 0.25] : [1, 0.3, 0.25, 0.6], lod: 0 });
      skin.drawGlass(lit);
    }
    this.aloft.flush();
    this.solids.draw(env, true);
    calls += this.solids.calls; tris += this.solids.tris;

    if (this.split > 0.02 && this.doom && !low) this.drawSplit();
    this.drawVeil();

    const B = this.batch;
    B.begin(); B.screen(this.W, this.H); B.use(this.atlasTex); B.grade = [1, 1, 1];
    this.drawBars((a) => clamp(Math.min(a.d / 40, a.left / 6), 0, 1));
    B.flush();
    if (this.floats.length) {
      B.use(this.glyphTex);
      for (const f of this.floats) this.drawText(f);
      B.flush();
    }
    window.__draws = calls + this.under.calls + this.aloft.calls + B.calls + 1;
    window.__tris = tris;

    this.frames++; this.fpsTime += dt;
    if (this.fpsTime >= 1) {
      this.fps = this.frames / this.fpsTime; this.frames = 0; this.fpsTime = 0;
      this.slowFor = this.fps < 40 ? this.slowFor + 1 : 0;
      if (this.slowFor >= 3 && !this.lockQuality && this.quality !== "low" && !this.userQuality) {
        this.slowFor = 0;
        this.setQuality(this.quality === "high" ? "medium" : "low");
      }
    }
  }
}

Object.assign(PaintedBoard.prototype, fx, volley, battle, field, meteor);
