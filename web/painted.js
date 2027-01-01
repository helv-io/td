// Painted 2.5D battlefield renderer. Implements the same surface as the
// legacy Board in render3d.js so game.js can drive either.
import { Batch, program, texture } from "./gl2d.js";
import { PAINTED_MAPS, TOWER_ART, ENEMY_ART, MINION_ART, loadAtlas, loadImage, mapUrl } from "./art3.js";

const SPAN = 1.02; // legacy camera units per tile, kept for game.js
const BASE_DIST = 20;
const BASE_PITCH = 0.9;
const MAX_LIGHTS = 16;

const GROUND_VS = `#version 300 es
out vec2 vNdc;
void main(){
  vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2)*2.0-1.0;
  vNdc=p; gl_Position=vec4(p,0.0,1.0);
}`;

const GROUND_FS = `#version 300 es
precision highp float;
in vec2 vNdc;
uniform sampler2D uMap, uWater, uNoise;
uniform vec2 uView, uCenter, uShake;
uniform vec4 uRect;   // x, y, w, h of the painting in core px
uniform vec4 uField;
uniform vec4 uFall;
uniform float uZoom, uK, uTime, uDusk, uDetail;
uniform vec4 uLight[${MAX_LIGHTS}];
uniform vec4 uLightCol[${MAX_LIGHTS}];
uniform int uLights;
out vec4 o;

float nz(vec2 p){ return texture(uNoise,p).r; }

void main(){
  vec2 s=vec2(vNdc.x*0.5+0.5,0.5-vNdc.y*0.5)*uView-uShake;
  vec2 w=(s-uView*0.5)/uZoom;
  w=vec2(w.x,w.y/uK)+uCenter;
  vec2 uv=(w-uRect.xy)/uRect.zw;
  float water=texture(uWater,uv).r;
  vec2 f=(w-uFall.xy)/uFall.zw;
  float fall=(1.0-smoothstep(0.7,1.15,abs(f.x)))*(1.0-smoothstep(0.8,1.1,abs(f.y)));
  vec2 duv=uv;
  float t=uTime;
  if(uDetail>0.0 && water+fall>0.01){
    vec2 q=w*vec2(0.012,0.02);
    float a=nz(q+vec2(0.0,-t*0.11));
    float b=nz(q*1.7+vec2(0.3,-t*0.17));
    vec2 off=(vec2(a,b)-0.5)*3.2*water;
    float c=nz(vec2(w.x*0.05,w.y*0.012-t*0.9));
    off+=vec2((c-0.5)*1.5,(c-0.5)*5.0)*fall;
    duv+=(off)/uRect.zw;
  }
  vec3 col=texture(uMap,duv).rgb;
  if(uDetail>0.0){
    if(water>0.01){
      float a=nz(w*vec2(0.02,0.045)+vec2(t*0.01,-t*0.16));
      float b=nz(w*vec2(0.031,0.06)+vec2(-t*0.013,-t*0.1));
      float g=smoothstep(0.36,0.52,a*b);
      float band=sin(w.y*0.35-t*3.0+a*9.0)*0.5+0.5;
      col+=water*(vec3(0.85,0.97,1.0)*g*0.22+vec3(0.01,0.04,0.05)*band);
    }
    if(fall>0.01){
      float c=nz(vec2(w.x*0.09,w.y*0.01-t*1.3));
      col+=fall*smoothstep(0.5,0.75,c)*0.22;
    }
    // drifting cloud shade
    float cl=nz(w*0.00055+vec2(t*0.006,t*0.002))*0.65+nz(w*0.0013+vec2(t*0.011,0.0))*0.35;
    float shade=smoothstep(0.48,0.68,cl);
    col*=mix(vec3(1.03,1.02,1.0),vec3(0.86,0.88,0.97),shade*0.8);
  }
  // settle the surround
  vec2 e=(w-uField.xy)/uField.zw;
  float out_=smoothstep(0.92,1.55,length(e));
  float l=dot(col,vec3(0.3,0.59,0.11));
  col=mix(col,mix(vec3(l),col,0.8)*vec3(0.74,0.78,0.86),out_*0.85);
  // warm key from the upper left
  float key=clamp(1.0-length((w-vec2(-100.0,-250.0))/vec2(1500.0,1100.0)),0.0,1.0);
  col+=vec3(0.10,0.065,0.01)*key*key*(1.0-uDusk);
  // dusk grade
  vec3 dusk=mix(vec3(l),col,0.75)*vec3(0.40,0.44,0.80)+vec3(0.03,0.025,0.08);
  dusk+=vec3(0.26,0.09,0.03)*key*key;
  col=mix(col,dusk,uDusk);
  for(int i=0;i<${MAX_LIGHTS};i++){
    if(i>=uLights) break;
    vec2 d=(w-uLight[i].xy)/vec2(1.0,0.72);
    float r=clamp(1.0-length(d)/uLight[i].z,0.0,1.0);
    r=r*r*uLight[i].w;
    col+=uLightCol[i].rgb*r*(0.25+col*1.6);
  }
  vec2 v=vNdc*vec2(0.85,0.95);
  col*=1.0-0.28*smoothstep(0.55,1.35,length(v));
  o=vec4(col,1.0);
}`;

const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const easeOutBack = (t) => { const c = 1.9; return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2; };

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
  ctx.font = "800 64px Grenze, Nunito, serif";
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
    this.painted = true;
    const gl = canvas.getContext("webgl2", { antialias: false, alpha: false, premultipliedAlpha: true, powerPreference: "high-performance" });
    if (!gl) throw new Error("WebGL2 unavailable");
    this.gl = gl;
    this.batch = new Batch(gl);
    this.ground = program(gl, GROUND_VS, GROUND_FS);
    this.noiseTex = texture(gl, noiseCanvas(), { repeat: true });
    this.glyphTex = texture(gl, glyphCanvas());
    document.fonts?.load("800 64px Grenze").then(() => {
      gl.deleteTexture(this.glyphTex);
      this.glyphTex = texture(gl, glyphCanvas());
    }).catch(() => {});
    this.st = { r: 1, g: 1, b: 1, a: 1, flash: 0, add: 0, frost: 0, sil: 0 };
    this.goal = { yaw: 0, pitch: BASE_PITCH, dist: BASE_DIST, tx: 8, tz: 4.5 };
    this.cam = { ...this.goal };
    this.camera = { position: { x: 8, y: 10, z: 4.5 } };
    this.vel = { tx: 0, tz: 0 };
    this.dragging = false;
    this.userZoomed = false;
    this.reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.quality = "high";
    this.shake = 0; this.shakeAge = 0; this.shakeEnabled = true;
    this.shakeX = 0; this.shakeY = 0;
    this.fps = 60; this.frames = 0; this.fpsTime = 0; this.slowFor = 0;
    this.time = 0;
    this.dusk = 0; this.duskGoal = 0;
    const q = new URLSearchParams(location.search);
    this.duskLock = q.has("dusk") ? clamp(+q.get("dusk") || 0, 0, 1) : null;
    if (this.duskLock != null) this.dusk = this.duskGoal = this.duskLock;
    this.lockQuality = q.has("hq");
    this.lightBuf = new Float32Array(MAX_LIGHTS * 4);
    this.lightCol = new Float32Array(MAX_LIGHTS * 4);
    this.lights = [];
    this.def = PAINTED_MAPS[0];
    this.k2c = 64 / this.def.scale; // tiles -> core px
    this.W = 1; this.H = 1;
    this.reset();
    this.ready = loadAtlas().then((a) => {
      this.S = a.sprites;
      this.atlasTex = texture(gl, a.image);
    });
    this.resize();
  }

  reset() {
    this.enemies = new Map();
    this.corpses = [];
    this.towers = new Map();
    this.parts = [];
    this.decals = [];
    this.liveShots = [];
    this.floats = [];
    this.seenFloats = [];
    this.ambient = [];
    this.birds = [];
    this.birdT = 4;
    this.ghost = null;
    this.range = null;
    this.rangeKey = "";
    this.buildOn = false;
    this.buildFade = 0;
    this.hover = null;
    this.path = [];
    this.plots = [];
    this.plotByCell = new Map();
    this.emitT = 0;
  }

  // ---------- setup ----------
  async buildMap(tiles, map, layout) {
    await this.ready;
    this.reset();
    this.def = PAINTED_MAPS[map];
    this.k2c = 64 / this.def.scale;
    const maxTex = this.gl.getParameter(this.gl.MAX_TEXTURE_SIZE);
    const lo = maxTex < 4096 || this.quality === "low";
    const [img, water] = await Promise.all([loadImage(mapUrl(map, lo)), loadImage(`/assets/v3/${this.def.id}-water.png`)]);
    if (this.mapImg !== img) {
      if (this.mapTex) { this.gl.deleteTexture(this.mapTex); this.gl.deleteTexture(this.waterTex); }
      this.mapTex = texture(this.gl, img);
      this.waterTex = texture(this.gl, water, { mip: false });
      this.mapImg = img;
    }
    const k = this.k2c;
    let d = 0;
    this.path = layout.path.map(([x, y], i, arr) => {
      if (i) d += Math.hypot(x - arr[i - 1][0], y - arr[i - 1][1]) * k;
      return { x: x * k, y: y * k, d };
    });
    this.pathLen = d;
    this.plots = layout.plots.map((p, i) => ({ i, col: p.col, row: p.row, x: p.x * k, y: p.y * k, used: false }));
    for (const p of this.plots) this.plotByCell.set(p.col + p.row * 16, p);
    for (let i = 0; i < 46; i++) this.ambient.push(this.newMote(true));
    this.dusk = this.duskGoal = this.duskLock ?? 0;
    this.userZoomed = false;
    this.resize();
    this.frameDefault();
    this.snapCamera();
  }

  newMote(anywhere) {
    return {
      x: rand(0, 1280), y: rand(-100, 820), h: rand(10, 90),
      ph: rand(0, 6.28), sp: rand(0.5, 1.4), leaf: Math.random() < 0.3, life: anywhere ? rand(0, 8) : 0,
    };
  }

  along(d) {
    const P = this.path;
    if (!P.length) return { x: 0, y: 0, dx: 1, dy: 0 };
    d = clamp(d, 0, this.pathLen);
    let lo = 0, hi = P.length - 1;
    while (hi - lo > 1) { const m = (lo + hi) >> 1; if (P[m].d <= d) lo = m; else hi = m; }
    const a = P[lo], b = P[hi], seg = Math.max(1e-3, b.d - a.d), t = (d - a.d) / seg;
    return { x: lerp(a.x, b.x, t), y: lerp(a.y, b.y, t), dx: (b.x - a.x) / seg, dy: (b.y - a.y) / seg };
  }

  // ---------- camera ----------
  get k() { return Math.sin(this.cam.pitch) / Math.sin(BASE_PITCH); }
  kOf(p) { return Math.sin(p) / Math.sin(BASE_PITCH); }

  minZoom(k = 1) {
    const total = this.def.core[1] + this.def.top + this.def.bottom;
    return Math.max(this.W / this.def.core[0], this.H / (total * k));
  }
  fitZoom() {
    const aspect = this.W / this.H;
    let z;
    if (aspect >= 1.2) z = Math.min(this.W / 1280, this.H / 700);
    else z = Math.max(this.W / 1280, Math.min(this.W / 580, this.H / 1000));
    return Math.max(z, this.minZoom());
  }
  zoomOf(dist) { return this.fitZoom() * (BASE_DIST / dist); }
  get zoom() { return this.zoomOf(this.cam.dist); }

  frameDefault() {
    const portrait = this.W / this.H < 1.2;
    let [fx, fy] = portrait ? this.def.portraitFocus : this.def.focus;
    // short landscape screens: lift the field clear of the dock
    if (!portrait && this.H <= 500) fy += 40;
    this.goal.dist = BASE_DIST;
    this.goal.pitch = BASE_PITCH;
    this.goal.yaw = 0;
    this.goal.tx = (fx / this.k2c) * SPAN;
    this.goal.tz = (fy / this.k2c) * SPAN;
    this.clampTarget();
  }

  resize() {
    const w = this.canvas.clientWidth || window.innerWidth;
    const h = this.canvas.clientHeight || window.innerHeight;
    const changed = w !== this.W || h !== this.H;
    this.W = w; this.H = h;
    const cap = this.quality === "high" ? 2 : this.quality === "medium" ? 1.5 : 1;
    this.dpr = Math.min(devicePixelRatio || 1, cap);
    const cw = Math.round(w * this.dpr), ch = Math.round(h * this.dpr);
    if (this.canvas.width !== cw || this.canvas.height !== ch) { this.canvas.width = cw; this.canvas.height = ch; }
    if (changed && !this.userZoomed) { this.frameDefault(); this.snapCamera(); }
    else this.clampTarget();
  }

  setQuality(q) { this.quality = q; this.resize(); }

  clampTarget() {
    const g = this.goal;
    g.yaw = 0;
    g.pitch = clamp(g.pitch, 0.68, 1.12);
    const maxDist = (BASE_DIST * this.fitZoom()) / this.minZoom(this.kOf(g.pitch));
    g.dist = clamp(g.dist, 8, Math.max(8, maxDist));
    const z = this.zoomOf(g.dist), k = this.kOf(g.pitch);
    const hw = this.W / 2 / z, hh = this.H / 2 / z / k;
    const u = SPAN / this.k2c;
    const x0 = hw, x1 = this.def.core[0] - hw;
    const y0 = -this.def.top + hh, y1 = this.def.core[1] + this.def.bottom - hh;
    g.tx = (x0 > x1 ? 640 : clamp(g.tx / u, x0, x1)) * u;
    g.tz = (y0 > y1 ? 360 : clamp(g.tz / u, y0, y1)) * u;
  }

  nudgePan(dx, dz) { this.goal.tx += dx; this.goal.tz += dz; this.clampTarget(); }
  snapCamera() { Object.assign(this.cam, this.goal); this.syncLegacyCam(); }
  panWorld(dx, dz) { this.goal.tx += dx; this.goal.tz += dz; this.clampTarget(); this.cam.tx = this.goal.tx; this.cam.tz = this.goal.tz; this.syncLegacyCam(); }
  fling(vx, vz) {
    if (this.reduced) return;
    const s = Math.hypot(vx, vz), c = s > 18 ? 18 / s : 1;
    this.vel.tx = vx * c; this.vel.tz = vz * c;
  }
  syncLegacyCam() { this.camera.position.x = this.cam.tx; this.camera.position.z = this.cam.tz; }

  updateCamera(dt) {
    if (!this.dragging && Math.hypot(this.vel.tx, this.vel.tz) > 0.02) {
      this.goal.tx += this.vel.tx * dt; this.goal.tz += this.vel.tz * dt;
      const damp = Math.pow(0.05, dt);
      this.vel.tx *= damp; this.vel.tz *= damp;
      this.clampTarget();
    }
    const t = this.dragging ? 1 : 1 - Math.pow(0.0008, dt);
    for (const key of ["pitch", "dist", "tx", "tz"]) this.cam[key] += (this.goal[key] - this.cam[key]) * t;
    this.syncLegacyCam();
    this.shakeX = this.shakeY = 0;
    if (this.shakeEnabled && this.shake > 0.002 && this.shakeAge < 0.25) {
      this.shakeAge += dt;
      const amp = this.shake * 90 * Math.max(0, 1 - this.shakeAge / 0.25);
      this.shakeX = rand(-1, 1) * amp; this.shakeY = rand(-1, 1) * amp * 0.6;
    } else { this.shake = 0; this.shakeAge = 0; }
  }

  setShake(amount) {
    if (!this.shakeEnabled) { this.shake = 0; return; }
    const next = clamp(amount || 0, 0, 0.04);
    if (next > this.shake + 0.01 && this.shakeAge === 0) this.shake = next;
  }

  // core px <-> css px
  prep() {
    this._z = this.zoom; this._k = this.k;
    this._cx = (this.cam.tx / SPAN) * this.k2c; this._cy = (this.cam.tz / SPAN) * this.k2c;
  }
  sx(x) { return (x - this._cx) * this._z + this.W / 2 + this.shakeX; }
  sy(y, h = 0) { return ((y - this._cy) * this._k - h) * this._z + this.H / 2 + this.shakeY; }
  toCore(cx, cy) {
    this.prep();
    const r = this.canvas.getBoundingClientRect();
    return { x: (cx - r.left - this.W / 2) / this._z + this._cx, y: (cy - r.top - this.H / 2) / this._z / this._k + this._cy };
  }

  groundWorld(cx, cy) {
    const p = this.toCore(cx, cy);
    return { x: (p.x / this.k2c) * SPAN, z: (p.y / this.k2c) * SPAN };
  }

  groundHit(cx, cy) {
    const p = this.toCore(cx, cy);
    const reach = Math.max(50, 26 / this._z);
    let best = null, bd = Infinity;
    for (const pl of this.plots) {
      let d = Math.hypot(pl.x - p.x, (pl.y - p.y) * 1.25);
      const tw = pl.used ? [...this.towers.values()].find((t) => t.plot === pl) : null;
      if (tw) {
        // the tower body above its footprint is clickable too
        const up = (pl.y - p.y) * this._k;
        if (up > 0 && up < tw.top && Math.abs(pl.x - p.x) < tw.half) d = Math.min(d, 20 + Math.abs(pl.x - p.x) * 0.5);
      }
      if (d < reach && d < bd) { bd = d; best = pl; }
    }
    return { x: p.x / this.k2c, z: p.y / this.k2c, col: best ? best.col : -1, row: best ? best.row : -1, plot: !!best };
  }

  hoverAt(hit) { this.hover = hit && hit.col >= 0 ? this.plotByCell.get(hit.col + hit.row * 16) : null; }

  cellCenter(col, row) {
    const p = this.plotByCell.get(Math.floor(col) + Math.floor(row) * 16);
    return p ? { x: p.x, y: p.y } : { x: (col + 0.5) * this.k2c, y: (row + 0.5) * this.k2c };
  }

  screenOf(col, row) {
    this.prep();
    const c = this.cellCenter(col, row);
    const fx = (col - Math.floor(col)) * this.k2c, fy = (row - Math.floor(row)) * this.k2c;
    const r = this.canvas.getBoundingClientRect();
    return { x: this.sx(c.x + fx) + r.left, y: this.sy(c.y + fy) + r.top };
  }

  // ---------- marks ----------
  markPlot(col, row) { this.clearMarks(); this.marked = this.plotByCell.get(col + row * 16) || null; }
  clearMarks() { this.marked = null; this.rangeKey = ""; this.ghost = null; this.range = null; this.buildOn = false; }
  setBuildGrid(on) { this.buildOn = !!on; }
  syncBuildGrid() {}
  showRange(col, row, range) {
    const c = this.cellCenter(col, row);
    this.range = { x: c.x, y: c.y, r: range / this.def.scale, born: this.range ? this.range.born : this.time };
  }
  async setGhost(kind, col, row, valid, range) {
    if (!this.plotByCell.has(col + row * 16)) return;
    this.showRange(col, row, range);
    const c = this.cellCenter(col, row);
    this.ghost = { kind, x: c.x, y: c.y, valid };
    this.range.bad = !valid;
  }
  setWave(wave) {
    if (this.duskLock != null) return;
    const t = clamp((wave - 9) / 8, 0, 1);
    this.duskGoal = t * t * (3 - 2 * t) * 0.85;
  }

  // ---------- simulation sync ----------
  towerGeom(kind, tier) {
    const art = TOWER_ART[kind];
    const s = this.S[`${art.key}-${tier}`];
    const sc = art.size[tier] / s.bw;
    return { s, sc, art, top: s.h * s.ay * sc, half: (art.size[tier] / 2) * 0.9 };
  }

  sync(world, dt) {
    if (!this.S || !this.path.length) return;
    const k = this.k2c;
    const simDt = this.paused ? 0 : dt * (this.speed || 1);
    this.simDt = simDt;

    // towers
    for (const p of this.plots) p.used = false;
    const seenT = new Set();
    for (const t of world.towers) {
      seenT.add(t.id);
      const plot = this.plotByCell.get(t.col + t.row * 16);
      if (plot) plot.used = true;
      let a = this.towers.get(t.id);
      if (!a || a.kind !== t.kind || a.tier !== t.tier || a.plot !== plot) {
        const up = a && a.kind === t.kind && t.tier > a.tier;
        a = { ...this.towerGeom(t.kind, t.tier), kind: t.kind, tier: t.tier, plot, x: t.x * k, y: t.y * k, age: 0, kick: 0, fade: 1, ph: rand(0, 6) };
        this.towers.set(t.id, a);
        this.burstDust(a.x, a.y, 12);
        if (up) this.burstSparkle(a.x, a.y, a.top);
      }
    }
    for (const [id, a] of this.towers) if (!seenT.has(id)) { this.burstDust(a.x, a.y, 10); this.towers.delete(id); }

    // enemies
    const seenE = new Set();
    for (const e of world.enemies) {
      seenE.add(e.id);
      let a = this.enemies.get(e.id);
      const d = (e.dist / this.def.scale);
      if (a && (a.kind !== e.kind || d < a.d - 30)) { this.kill(a); this.enemies.delete(e.id); a = null; }
      if (!a) {
        const art = e.child ? MINION_ART : ENEMY_ART[e.kind] || ENEMY_ART[0];
        a = { kind: e.kind, art, s: this.S[art.key], lane: art.boss ? 0 : art.fly ? ((e.id * 0.618) % 1 - 0.5) * 60 : [-13, 12, 0, 7, -7][e.id % 5] * (art.h > 60 ? 0.6 : 1), face: 1, ph: rand(0, 6), x: e.x * k, y: e.y * k, d, hp: 1, lag: 1, flash: 0, hit: 0, age: 0 };
        this.enemies.set(e.id, a);
      }
      let x = (e.rx ?? e.x) * k, y = (e.ry ?? e.y) * k;
      let dx = x - a.x;
      if (!a.art.fly) {
        const p = this.along(d);
        const q = this.along(d + 14), r = this.along(d - 14);
        let tx = q.x - r.x, ty = q.y - r.y; const n = Math.hypot(tx, ty) || 1; tx /= n; ty /= n;
        const spread = clamp(Math.min(d, this.pathLen - d) / 80, 0, 1);
        // keep formation tight over the bridge
        const br = this.def.bridge;
        const narrow = br && Math.abs(p.x - br[0]) < br[2] && Math.abs(p.y - br[1]) < br[3] ? 0.35 : 1;
        a.narrow = lerp(a.narrow ?? narrow, narrow, 0.08);
        const off = a.lane * spread * a.narrow;
        x += -ty * off; y += tx * off;
        dx = tx;
        a.left = this.pathLen - d;
      } else {
        const end = this.path[this.path.length - 1];
        a.left = Math.hypot(end.x - x, end.y - y);
        y += a.lane * clamp(Math.min(d, a.left) / 120, 0, 1);
        if (Math.abs(dx) < 0.01) dx = a.face;
      }
      if (Math.abs(dx) > (a.art.fly ? 0.05 : 0.25)) a.face = dx > 0 ? 1 : -1;
      a.x = x; a.y = y; a.d = d;
      a.hp = clamp(e.hp / Math.max(1, e.max), 0, 1);
      if (e.flash > 0 && e.flash > (a.lastFlash || 0) && this.time - (a.hitAt || 0) > (a.art.boss ? 0.45 : 0.18)) {
        a.flash = 1; a.hit = 1; a.hitAt = this.time;
      }
      a.lastFlash = e.flash;
      a.slow = e.slow;
    }
    for (const [id, a] of this.enemies) if (!seenE.has(id)) { this.kill(a); this.enemies.delete(id); }

    // shots
    const next = [];
    const prev = this.liveShots;
    for (const s of world.shots) {
      const sx = s.sx * k, sy = s.sy * k, tx = s.tx * k, ty = s.ty * k;
      let m = prev.find((o) => !o.taken && o.kind === s.kind && Math.abs(o.sx - sx) < 0.5 && Math.abs(o.sy - sy) < 0.5 && s.t >= o.t - 0.01);
      if (m) m.taken = true;
      else {
        const tw = [...this.towers.values()].find((t) => Math.abs(t.x - sx) < 1 && Math.abs(t.y - sy) < 1);
        m = { kind: s.kind, sx, sy, h0: tw ? tw.top * tw.art.muzzle : 50, tier: tw ? tw.tier : 0, trail: 0 };
        if (tw) { tw.kick = 1; tw.dir = tx > sx ? 1 : -1; }
        this.muzzle(m);
      }
      m.tx = tx; m.ty = ty; m.t = s.t;
      m.gx = s.kind === 1 ? lerp(sx, tx, clamp(s.t, 0, 1)) : s.x * k;
      m.gy = s.kind === 1 ? lerp(sy, ty, clamp(s.t, 0, 1)) : s.y * k;
      next.push(m);
    }
    for (const o of prev) if (!o.taken) this.impact(o);
    for (const m of next) m.taken = false;
    this.liveShots = next;

    // floating numbers: only gold and heavy hits, to keep the field clean
    const fl = [];
    for (const f of world.floats) {
      const old = this.seenFloats.find((o) => !o.taken && o.kind === f.kind && o.value === f.value && Math.abs(o.x - f.x) < 0.01 && f.life <= o.life);
      if (old) { old.taken = true; old.life = f.life; fl.push(old); continue; }
      const o = { kind: f.kind, value: f.value, x: f.x, life: f.life };
      fl.push(o);
      const gold = f.kind === 1;
      if (gold || f.value >= 30) {
        const x = f.x * k, y = f.y * k;
        // one number per cluster keeps a busy fight readable
        const crowded = this.floats.some((o) => o.age < (gold ? 0.45 : 0.7) && Math.abs(o.x - x) < 70 && Math.abs(o.y - y) < 64);
        if (!crowded && this.floats.length < 6) {
          // start above the health bar of whatever was hit
          let h = 50;
          for (const e of this.enemies.values()) if (Math.abs(e.x - x) < 24 && Math.abs(e.y - y) < 24) h = Math.max(h, (e.art.fly || 0) + e.art.h);
          this.floats.push({ x: x + rand(-8, 8), y, h: h + 24, text: (gold ? "+" : "") + f.value, gold, age: 0 });
        }
      }
    }
    for (const o of fl) o.taken = false;
    this.seenFloats = fl;
  }

  meteor(x, y) {
    const cx = x * this.k2c, cy = y * this.k2c;
    this.explode(cx, cy, 2.2);
    for (let i = 0; i < 5; i++) this.explode(cx + rand(-70, 70), cy + rand(-45, 45), 0.9);
  }

  kill(a) {
    if (a.left < 30) return;
    this.corpses.push({ ...a, die: 0 });
    const n = a.art.boss ? 26 : 7;
    for (let i = 0; i < n; i++) this.puff(a.x + rand(-8, 8), a.y + rand(-4, 4), rand(4, 16), { size: rand(10, 18) * (a.art.boss ? 2.2 : 1), col: [0.93, 0.86, 0.74], life: rand(0.4, 0.8), sp: 30 });
    for (let i = 0; i < (a.art.boss ? 20 : 4); i++) this.spark(a.x, a.y, a.art.h * 0.5, [1, 0.82, 0.3], 70, 7);
    if (a.art.boss) this.explode(a.x, a.y, 2);
  }

  // ---------- particles ----------
  add(p) {
    const cap = this.quality === "low" ? 220 : this.quality === "medium" ? 500 : 900;
    if (this.parts.length >= cap) return;
    p.age = 0;
    p.vx ||= 0; p.vy ||= 0; p.vh ||= 0; p.g ||= 0; p.drag ||= 0; p.rot ||= 0; p.vr ||= 0;
    p.grow ??= 1; p.a ??= 1; p.add ??= 0; p.col ||= [1, 1, 1];
    this.parts.push(p);
  }
  puff(x, y, h, o = {}) {
    const ang = rand(0, 6.28), sp = (o.sp ?? 20) * rand(0.4, 1);
    this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x, y, h, vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp * 0.6, vh: o.vh ?? rand(8, 22), drag: 2.5, life: o.life ?? 0.8, size: o.size ?? 14, grow: o.grow ?? 2.1, col: o.col || [0.8, 0.75, 0.7], a: o.a ?? 0.7, rot: rand(0, 6), vr: rand(-1, 1), fadeIn: 0.1 });
  }
  spark(x, y, h, col, sp = 90, size = 6, life) {
    const ang = rand(0, 6.28), v = sp * rand(0.3, 1);
    this.add({ s: "fx-glow", x, y, h, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.7, vh: rand(20, sp * 1.3), g: 220, life: life ?? rand(0.25, 0.55), size: size * rand(0.7, 1.3), grow: 0.3, col, add: 1 });
  }
  glow(x, y, h, col, size, life = 0.25, a = 0.9) {
    this.add({ s: "fx-glow", x, y, h, life, size, grow: 1.5, col, add: 1, a });
  }
  ring(x, y, col, size, life = 0.4, a = 0.55) {
    this.decals.push({ s: "fx-ring", x, y, size, from: 0.2, life, age: 0, col, add: 1, a });
  }
  burstDust(x, y, n) {
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * 6.28;
      this.add({ s: "fx-smoke" + (i % 3), x: x + Math.cos(ang) * 22, y: y + Math.sin(ang) * 13, h: 4, vx: Math.cos(ang) * 50, vy: Math.sin(ang) * 30, vh: rand(5, 18), drag: 3, life: rand(0.5, 0.9), size: rand(14, 22), grow: 2, col: [0.86, 0.76, 0.6], a: 0.75, rot: rand(0, 6) });
    }
  }
  burstSparkle(x, y, top) {
    this.ring(x, y, [1, 0.8, 0.35], 130, 0.6);
    this.glow(x, y, top * 0.5, [1, 0.8, 0.4], 120, 0.5);
    for (let i = 0; i < 18; i++) this.add({ s: "fx-star", x: x + rand(-30, 30), y: y + rand(-10, 14), h: rand(0, top), vh: rand(30, 80), life: rand(0.5, 1), size: rand(8, 16), grow: 0.2, col: [1, 0.85, 0.4], add: 1 });
  }
  explode(x, y, m = 1) {
    this.glow(x, y, 14, [1, 0.6, 0.25], 100 * m, 0.3, 0.75);
    this.glow(x, y, 14, [1, 0.9, 0.6], 50 * m, 0.18);
    this.ring(x, y, [1, 0.7, 0.4], 120 * m, 0.35);
    if (this.decals.length < 40) this.decals.push({ s: "fx-scorch", x, y, size: 56 * m, life: 3, age: 0, col: [1, 1, 1], a: 0.3, hold: true });
    this.lights.push({ x, y, r: 150 * m, i: 1.1, col: [1, 0.55, 0.2], life: 0.5, age: 0 });
    const n = Math.round(8 * Math.min(m, 1.6));
    for (let i = 0; i < n; i++) {
      const ang = rand(0, 6.28), v = rand(10, 60) * m;
      this.add({ s: "fx-smoke" + (i % 3), x, y, h: rand(6, 18), vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.6, vh: rand(20, 70), drag: 3, life: rand(0.3, 0.55), size: rand(18, 30) * m, grow: 1.7, col: [1, rand(0.45, 0.7), 0.18], add: 0.85, a: 0.95, rot: rand(0, 6), vr: rand(-3, 3) });
    }
    for (let i = 0; i < n; i++) this.puff(x + rand(-14, 14) * m, y + rand(-8, 8) * m, rand(8, 24), { size: rand(16, 26) * m, col: [0.42, 0.37, 0.35], life: rand(0.7, 1.3), vh: rand(18, 40), sp: 40, a: 0.5 });
    for (let i = 0; i < 12 * m; i++) this.spark(x, y, 10, [1, rand(0.5, 0.8), 0.2], 130 * Math.min(m, 1.5), 7, rand(0.4, 0.9));
    for (let i = 0; i < 5; i++) {
      const ang = rand(0, 6.28), v = rand(40, 100);
      this.add({ s: "fx-rock", x, y, h: 8, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.6, vh: rand(90, 170), g: 420, life: 0.7, size: rand(4, 7), vr: rand(-10, 10), col: [0.7, 0.6, 0.5] });
    }
  }
  muzzle(m) {
    if (m.kind === 2) this.glow(m.sx, m.sy, m.h0, [0.4, 0.8, 1], 46, 0.25);
    else if (m.kind === 3) this.glow(m.sx, m.sy, m.h0, [1, 0.85, 0.6], 30, 0.15);
    else if (m.kind === 1) this.puff(m.sx, m.sy, m.h0, { size: 10, col: [0.5, 0.45, 0.42], life: 0.6, a: 0.5 });
  }
  impact(m) {
    const { tx: x, ty: y } = m;
    if (m.kind === 1) this.explode(x, y, 0.8 + m.tier * 0.15);
    else if (m.kind === 2) {
      this.glow(x, y, 18, [0.4, 0.8, 1], 70, 0.35);
      this.ring(x, y, [0.5, 0.85, 1], 80, 0.4);
      if (this.decals.length < 40) this.decals.push({ s: "fx-frost", x, y, size: 56, life: 1.6, age: 0, col: [1, 1, 1], a: 0.6, hold: true });
      for (let i = 0; i < 7; i++) {
        const ang = rand(0, 6.28), v = rand(30, 80);
        this.add({ s: "fx-shard", x, y, h: 18, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.6, vh: rand(40, 110), g: 300, life: 0.5, size: rand(7, 11), rot: ang, vr: rand(-8, 8), add: 0.3 });
      }
    } else {
      const big = m.kind === 3;
      this.glow(x, y, 20, [1, 0.85, 0.55], big ? 50 : 24, 0.14);
      this.add({ s: "fx-star", x, y, h: 20, life: 0.12, size: big ? 40 : 22, grow: 1.3, col: [1, 0.95, 0.8], add: 1, rot: rand(0, 3) });
      for (let i = 0; i < (big ? 8 : 3); i++) this.spark(x, y, 20, [1, 0.8, 0.5], big ? 110 : 70, 5);
    }
  }

  shotPos(m, t) {
    const total = Math.hypot(m.tx - m.sx, m.ty - m.sy) || 1;
    const u = clamp(t, 0, 1);
    const arc = m.kind === 1 ? 70 + total * 0.35 : m.kind === 0 ? 10 + total * 0.12 : m.kind === 2 ? 8 : 2;
    const h = lerp(m.h0, 16, u) + Math.sin(u * Math.PI) * arc;
    return { x: lerp(m.sx, m.tx, u), y: lerp(m.sy, m.ty, u), h };
  }
  shotU(m) {
    if (m.kind === 1) return clamp(m.t, 0, 1);
    const done = Math.hypot(m.gx - m.sx, m.gy - m.sy), left = Math.hypot(m.tx - m.gx, m.ty - m.gy);
    return done / Math.max(1e-3, done + left);
  }

  // ---------- per-frame update ----------
  update(dt) {
    const sdt = this.simDt ?? dt;
    this.time += dt;
    this.dusk += (this.duskGoal - this.dusk) * Math.min(1, dt * 0.6);
    this.buildFade += ((this.buildOn ? 1 : 0) - this.buildFade) * Math.min(1, dt * 10);

    for (const a of this.enemies.values()) {
      a.age += dt;
      a.flash = Math.max(0, a.flash - dt * 7);
      a.hit = Math.max(0, a.hit - dt * 6);
      a.lag += (a.hp - a.lag) * Math.min(1, dt * 4);
      a.ph += sdt * (a.art.fly ? 14 : 0);
      if (a.art.aura && sdt > 0 && Math.random() < sdt * 8) this.add({ s: "fx-glow", x: a.x + rand(-14, 14), y: a.y + rand(-6, 6), h: rand(5, 40), vh: 30, life: 0.8, size: 8, grow: 0.3, col: a.art.aura, add: 1 });
      if (a.art.aura && sdt > 0) { a.healT = (a.healT ?? 0.6) - sdt; if (a.healT <= 0) { a.healT = 0.9; this.ring(a.x, a.y, a.art.aura, 120, 0.7, 0.28); } }
      if (a.art.boss && sdt > 0 && Math.random() < sdt * 10) this.spark(a.x + a.face * 40, a.y, 70, [1, 0.5, 0.15], 30, 9, 0.8);
      if (!a.art.fly && sdt > 0 && a.art.h > 55 && Math.random() < sdt * 3) this.puff(a.x, a.y, 2, { size: 8, col: [0.85, 0.75, 0.6], life: 0.6, a: 0.4 });
    }
    for (const c of this.corpses) c.die += Math.max(sdt, dt * 0.5);
    this.corpses = this.corpses.filter((c) => c.die < 0.6);

    for (const t of this.towers.values()) {
      t.age += dt;
      t.kick = Math.max(0, t.kick - dt * 5);
      let hidden = 0;
      for (const e of this.enemies.values()) {
        const up = (t.y - e.y) * this._k;
        // only when the tower body covers a real share of the enemy
        if (!e.art.fly && up > 4 && up < t.top - e.art.h * 0.35 && Math.abs(e.x - t.x) < t.half * 0.85 + (e.art.boss ? 30 : 0)) {
          if (e.art.boss) hidden = 2; else { hidden ||= 1; e.behind = true; }
        }
      }
      t.fade += ((hidden === 2 ? 0.45 : hidden ? 0.66 : 1) - t.fade) * Math.min(1, dt * 8);
      if (t.kind === 4 && Math.random() < dt * 5) this.add({ s: "fx-star", x: t.x + rand(-26, 26), y: t.y + rand(-8, 10), h: rand(10, t.top), vh: 18, life: 1.2, size: rand(6, 11), grow: 0.2, col: [1, 0.82, 0.4], add: 1, fadeIn: 0.3 });
      if (t.kind === 2 && Math.random() < dt * 4) this.add({ s: "fx-glow", x: t.x + rand(-14, 14), y: t.y, h: t.top * rand(0.6, 1), vh: rand(8, 20), vx: rand(-8, 8), life: 1, size: 6, grow: 0.2, col: [0.5, 0.85, 1], add: 1 });
    }

    for (const m of this.liveShots) {
      if (sdt <= 0) break;
      const p = this.shotPos(m, this.shotU(m));
      if (m.kind === 1) {
        this.add({ s: "fx-glow", x: p.x, y: p.y, h: p.h, life: 0.22, size: 20, grow: 0.3, col: [1, 0.5, 0.15], add: 1 });
        if (Math.random() < 0.6) this.puff(p.x, p.y, p.h, { size: 7, col: [0.4, 0.36, 0.34], life: 0.6, sp: 5, vh: 6, a: 0.45 });
        if (Math.random() < 0.5) this.spark(p.x, p.y, p.h, [1, 0.6, 0.2], 25, 5);
      } else if (m.kind === 2) {
        this.add({ s: "fx-glow", x: p.x + rand(-3, 3), y: p.y, h: p.h + rand(-3, 3), life: 0.3, size: 14, grow: 0.2, col: [0.35, 0.75, 1], add: 1 });
        if (Math.random() < 0.4) this.add({ s: "fx-star", x: p.x, y: p.y, h: p.h, vh: -20, life: 0.4, size: 9, grow: 0.2, col: [0.7, 0.9, 1], add: 1 });
      }
    }

    // ambience
    const amb = this.reduced ? 0.3 : this.quality === "low" ? 0.4 : 1;
    this.emitT += dt * amb;
    while (this.emitT > 0.08) {
      this.emitT -= 0.08;
      for (const [x, y] of this.def.torches) if (Math.random() < 0.35) this.add({ s: "fx-glow", x: x + rand(-2, 2), y, h: 4, vx: rand(-4, 10), vh: rand(15, 35), life: rand(0.6, 1.4), size: rand(3, 5), grow: 0.2, col: [1, 0.6, 0.2], add: 1 });
      for (const [x, y] of this.def.chimneys) if (Math.random() < 0.22) this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x, y: y + 60, h: 60, vx: rand(6, 12), vh: rand(10, 16), life: rand(3, 4.5), size: 9, grow: 4, col: [0.92, 0.9, 0.9], a: 0.32, rot: rand(0, 6), vr: 0.3, fadeIn: 0.15 });
      for (const [x, y] of this.def.mist) if (Math.random() < 0.4) this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x: x + rand(-22, 22), y: y + rand(-4, 6), h: 2, vx: rand(-8, 8), vy: rand(2, 10), vh: rand(4, 12), life: rand(1.2, 2.2), size: rand(12, 20), grow: 2.4, col: [0.95, 0.98, 1], a: 0.28, rot: rand(0, 6), fadeIn: 0.3 });
    }
    if (!this.reduced) {
      this.birdT -= dt;
      if (this.birdT <= 0 && this.dusk < 0.5) {
        this.birdT = rand(14, 26);
        const y0 = rand(80, 500), n = 3 + ((Math.random() * 4) | 0);
        for (let i = 0; i < n; i++) this.birds.push({ x: -60 - i * 22 - rand(0, 10), y: y0 + (i % 2 ? 1 : -1) * i * 9, ph: rand(0, 6) });
      }
      for (const b of this.birds) { b.x += 70 * dt; b.y -= 8 * dt; b.ph += dt * 9; }
      this.birds = this.birds.filter((b) => b.x < 1400);
    }

    const pdt = this.paused ? 0 : dt * Math.min(2, this.speed || 1);
    let j = 0;
    for (const p of this.parts) {
      p.age += pdt;
      if (p.age >= p.life) continue;
      const dr = p.drag ? Math.exp(-p.drag * pdt) : 1;
      p.vx *= dr; p.vy *= dr; if (p.drag) p.vh *= Math.exp(-p.drag * 0.5 * pdt);
      p.vh -= p.g * pdt;
      p.x += p.vx * pdt; p.y += p.vy * pdt; p.h += p.vh * pdt; p.rot += p.vr * pdt;
      if (p.g && p.h < 0) { p.h = 0; p.vh *= -0.3; p.vx *= 0.5; p.vy *= 0.5; }
      this.parts[j++] = p;
    }
    this.parts.length = j;
    for (const d of this.decals) d.age += pdt;
    this.decals = this.decals.filter((d) => d.age < d.life);
    for (const l of this.lights) l.age += pdt;
    this.lights = this.lights.filter((l) => l.age < l.life);
    for (const f of this.floats) f.age += pdt;
    this.floats = this.floats.filter((f) => f.age < 0.9);
  }

  // ---------- drawing ----------
  style(r = 1, g = 1, b = 1, a = 1, add = 0, flash = 0, frost = 0, sil = 0) {
    const s = this.st;
    s.r = r; s.g = g; s.b = b; s.a = a; s.add = add; s.flash = flash; s.frost = frost; s.sil = sil;
    return s;
  }

  // centred quad in screen space
  blit(s, x, y, w, h, rot, st) {
    if (typeof s === "string") s = this.S[s];
    const hw = w / 2, hh = h / 2;
    if (!rot) { this.batch.quad(x - hw, y - hh, x + hw, y - hh, x + hw, y + hh, x - hw, y + hh, s.u0, s.v0, s.u1, s.v1, st); return; }
    const c = Math.cos(rot), n = Math.sin(rot);
    const ax = c * hw, ay = n * hw, bx = -n * hh, by = c * hh;
    this.batch.quad(x - ax - bx, y - ay - by, x + ax - bx, y + ay - by, x + ax + bx, y + ay + by, x - ax + bx, y - ay + by, s.u0, s.v0, s.u1, s.v1, st);
  }
  flat(s, x, y, w, h, st) { this.blit(s, this.sx(x), this.sy(y), w * this._z, h * this._z * this._k, 0, st); }
  air(s, x, y, h, w, hh, st, rot = 0) { this.blit(s, this.sx(x), this.sy(y, h), w * this._z, hh * this._z, rot, st); }

  // anchored upright sprite; skew shifts the top sideways (in core px)
  stand(s, x, y, h, sc, st, { fx = 1, fy = 1, skew = 0, flip = 1 } = {}) {
    const z = this._z;
    const w = s.w * sc * z * fx, hh = s.h * sc * z * fy;
    const X = this.sx(x), Y = this.sy(y, h);
    const ax = flip > 0 ? s.ax : 1 - s.ax;
    const l = X - w * ax, r = l + w, t = Y - hh * s.ay, b = t + hh;
    const k = skew * z;
    const u0 = flip > 0 ? s.u0 : s.u1, u1 = flip > 0 ? s.u1 : s.u0;
    this.batch.quad(l + k, t, r + k, t, r, b, l, b, u0, s.v0, u1, s.v1, st);
  }

  // cast shadow: the silhouette sheared onto the ground toward the lower right
  castShadow(s, x, y, sc, alpha, flip = 1) {
    const z = this._z;
    const w = s.w * sc * z, len = s.h * s.ay * sc * z;
    const X = this.sx(x), Y = this.sy(y);
    const ax = flip > 0 ? s.ax : 1 - s.ax;
    const l = X - w * ax, r = l + w;
    const ox = len * 0.62, oy = len * 0.2 * this._k;
    const u0 = flip > 0 ? s.u0 : s.u1, u1 = flip > 0 ? s.u1 : s.u0;
    const vb = lerp(s.v0, s.v1, s.ay);
    this.batch.quad(l + ox, Y + oy - len * 0.12, r + ox, Y + oy - len * 0.12, r, Y, l, Y, u0, s.v0, u1, vb, this.style(0.1, 0.08, 0.2, alpha, 0, 0, 0, 1));
  }

  // deformable creature mesh
  creature(a, st, o = {}) {
    const s = a.s, art = a.art, z = this._z;
    const sc = (art.h / s.h) * (o.scale || 1);
    const w = s.w * sc * z, hh = s.h * sc * z;
    const step = (a.d / 100) * art.gait * Math.PI + a.ph;
    const walk = o.still ? 0 : 1;
    const bob = art.fly ? Math.sin(a.ph * 0.5) * art.bob : Math.abs(Math.sin(step)) * art.bob * walk;
    const lift = (art.fly || 0) + bob + (o.lift || 0);
    const X = this.sx(a.x) - a.face * a.hit * 2.5 * z, Y = this.sy(a.y, lift);
    const flip = a.face;
    const ax = flip > 0 ? s.ax : 1 - s.ax;
    const squash = 1 + (art.fly ? 0 : Math.cos(step * 2) * 0.025 * walk) - a.hit * 0.06;
    const lean = (art.fly ? 0 : Math.sin(step) * 0.035 * walk) + (o.lean || 0);
    const cols = art.flap ? 6 : 1, rows = 5;
    const flap = art.fly ? Math.sin(a.ph) : Math.sin(this.time * 3 + a.ph) * 0.6;
    const P = (u, v) => {
      // u across screen 0..1, v 0 top .. 1 bottom
      let px = (u - ax) * w * (2 - squash), py = (v - s.ay) * hh * squash;
      const up = 1 - v;
      px += lean * up * hh;
      if (!art.fly && walk) {
        // stride: feet scissor, body sways
        const foot = clamp((v - 0.7) / 0.3, 0, 1);
        px += Math.sin(step) * foot * w * 0.05;
        px += Math.sin(step + 1) * up * w * 0.02;
      }
      if (art.flap) {
        const tu = flip > 0 ? u : 1 - u; // texture u
        if (art.fly) {
          const wing = Math.abs(tu - 0.55) * 2;
          py += flap * wing * wing * hh * 0.45 - flap * hh * 0.06;
          px *= 1 - Math.abs(flap) * 0.12;
        } else {
          const wing = clamp(1 - tu * 1.6, 0, 1) * clamp(1 - v * 1.8, 0, 1);
          py += flap * wing * hh * 0.12 * art.flap * 2;
        }
      }
      if (o.rot) { const c = Math.cos(o.rot), n = Math.sin(o.rot); const qx = px * c - py * n; py = px * n + py * c; px = qx; }
      return [X + px, Y + py];
    };
    const U = (u) => lerp(s.u0, s.u1, flip > 0 ? u : 1 - u);
    const V = (v) => lerp(s.v0, s.v1, v);
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const u0 = i / cols, u1 = (i + 1) / cols, v0 = j / rows, v1 = (j + 1) / rows;
      const p0 = P(u0, v0), p1 = P(u1, v0), p2 = P(u1, v1), p3 = P(u0, v1);
      this.batch.quad(p0[0], p0[1], p1[0], p1[1], p2[0], p2[1], p3[0], p3[1], U(u0), V(v0), U(u1), V(v1), st);
    }
    return lift;
  }

  drawGround() {
    const gl = this.gl, u = this.ground.u, d = this.def;
    gl.useProgram(this.ground.p);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.mapTex); gl.uniform1i(u.uMap, 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.waterTex); gl.uniform1i(u.uWater, 1);
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, this.noiseTex); gl.uniform1i(u.uNoise, 2);
    gl.uniform2f(u.uView, this.W, this.H);
    gl.uniform2f(u.uCenter, this._cx, this._cy);
    gl.uniform2f(u.uShake, this.shakeX, this.shakeY);
    gl.uniform4f(u.uRect, 0, -d.top, d.core[0], d.core[1] + d.top + d.bottom);
    gl.uniform4f(u.uField, ...d.field);
    gl.uniform4f(u.uFall, ...(d.falls[0] || [-999, -999, 1, 1]));
    gl.uniform1f(u.uZoom, this._z);
    gl.uniform1f(u.uK, this._k);
    gl.uniform1f(u.uTime, this.reduced ? this.time * 0.25 : this.time);
    gl.uniform1f(u.uDusk, this.dusk);
    gl.uniform1f(u.uDetail, this.quality === "low" ? 0 : 1);
    let n = 0;
    const L = (x, y, r, i, c) => {
      if (n >= MAX_LIGHTS || i <= 0.01) return;
      this.lightBuf.set([x, y, r, i], n * 4); this.lightCol.set([c[0], c[1], c[2], 1], n * 4); n++;
    };
    const dk = this.dusk;
    for (const l of this.lights.slice(-3)) L(l.x, l.y, l.r, l.i * (1 - l.age / l.life) * (0.5 + dk), l.col);
    const fl = 0.9 + Math.sin(this.time * 11) * 0.06 + Math.sin(this.time * 17.3) * 0.05;
    const [gx, gy] = d.windows[0];
    L(gx, gy + 28, 190, (0.12 + dk * 0.9) * fl, [1, 0.6, 0.25]);
    if (dk > 0.05) {
      for (const [x, y] of d.hearths) L(x, y, 115, dk * 0.75 * fl, [1, 0.62, 0.28]);
      L(d.lair[0], d.lair[1], 110, dk * 0.6, [0.9, 0.25, 0.15]);
    }
    const lit = [...this.towers.values()].sort((p, q) => (q.kind === 2 || q.kind === 4) - (p.kind === 2 || p.kind === 4));
    for (const t of lit) {
      if (t.kind === 2) L(t.x, t.y, 130, 0.15 + dk * 0.7, [0.3, 0.7, 1]);
      else if (t.kind === 4) L(t.x, t.y, 120, 0.1 + dk * 0.6, [1, 0.75, 0.35]);
      else if (dk > 0.05) L(t.x, t.y + 10, 120, dk * 0.6 * fl, [1, 0.62, 0.28]);
    }
    gl.uniform1i(u.uLights, n);
    if (n) { gl.uniform4fv(u.uLight, this.lightBuf); gl.uniform4fv(u.uLightCol, this.lightCol); }
    gl.disable(gl.BLEND);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  drawPlot(p) {
    const s = this.S[p.used ? "foundation" : "plot"];
    const w = p.used ? 78 : 62;
    const sc = w / s.bw;
    const h = s.h * sc;
    const cy = p.y + (0.5 - s.ay) * h;
    const hov = this.hover === p || this.marked === p ? 1 : 0;
    const lit = Math.max(this.buildFade, hov);
    this.flat("fx-shadow", p.x + 4, p.y + 6, w * 1.3, w * 0.85, this.style(0.16, 0.14, 0.05, 0.28));
    this.flat(s, p.x, cy, s.w * sc, h, p.used ? this.style(0.95, 0.92, 0.86, 0.85) : this.style(lerp(0.93, 1.05, lit), lerp(0.93, 1.03, lit), lerp(0.84, 0.95, lit), lerp(0.82, 1, lit)));
    if (p.used) return;
    const pulse = this.reduced ? 0.7 : 0.6 + Math.sin(this.time * 4 + p.i) * 0.25;
    const g = Math.max(this.buildFade * pulse, hov * 0.9);
    if (g > 0.02) {
      this.flat("fx-glow", p.x, p.y, w * 1.5, w * 1.0, this.style(1, 0.8, 0.35, g * 0.55, 1));
      this.flat("fx-ring", p.x, p.y, w * 1.22, w * 0.8, this.style(1, 0.85, 0.45, g, 1));
    }
  }

  drawMill(x, y, size) {
    const s = this.S.sails, z = this._z;
    const ang = this.reduced ? 0.6 : this.time * 0.7;
    const c = Math.cos(ang), n = Math.sin(ang), h = (size / 2) * z;
    const quad = (X, Y, st) => {
      // foreshorten to sit on the gable plane
      const P = (u, v) => { const px = (u * c - v * n) * h, py = (u * n + v * c) * h; return [X + px * 0.82, Y + py - px * 0.22]; };
      const a = P(-1, -1), b = P(1, -1), d = P(1, 1), e = P(-1, 1);
      this.batch.quad(a[0], a[1], b[0], b[1], d[0], d[1], e[0], e[1], s.u0, s.v0, s.u1, s.v1, st);
    };
    const X = this.sx(x), Y = this.sy(y);
    quad(X + 7 * z, Y + 6 * z, this.style(0.1, 0.07, 0.12, 0.3, 0, 0, 0, 1));
    quad(X, Y, this.style());
  }

  drawTower(t, alpha = 1, ghost = false) {
    const pop = ghost || this.reduced ? 1 : t.age < 0.45 ? Math.max(0.05, easeOutBack(t.age / 0.45)) : 1;
    const kick = this.reduced ? 0 : Math.sin(t.kick * Math.PI) * (t.kind === 1 || t.kind === 3 ? 1 : 0.4);
    const st = ghost ? (t.valid ? this.style(0.85, 1, 0.85, alpha) : this.style(1, 0.5, 0.45, alpha)) : this.style(1, 0.985, 0.95, alpha);
    if (t.kind === 4 && !ghost) this.waving(t, pop, st);
    else {
      const grow = 0.6 + 0.4 * pop;
      this.stand(t.s, t.x, t.y, 0, t.sc * grow, st, { fy: (pop / grow) * (1 - kick * 0.05), fx: 1 + kick * 0.03, skew: -(t.dir || 1) * kick * 3 });
    }
  }

  waving(t, pop, st) {
    const s = t.s, z = this._z, sc = t.sc * pop;
    const w = s.w * sc * z, hh = s.h * sc * z;
    const X = this.sx(t.x) - w * s.ax, Y = this.sy(t.y) - hh * s.ay;
    const rows = 10, amp = this.reduced ? 0 : 1.6 * z;
    const off = (v) => Math.sin(this.time * 3.2 + v * 7 + t.ph) * amp * clamp(1 - Math.abs(v - 0.35) * 2.6, 0, 1);
    for (let j = 0; j < rows; j++) {
      const v0 = j / rows, v1 = (j + 1) / rows, o0 = off(v0), o1 = off(v1);
      this.batch.quad(X + o0, Y + hh * v0, X + w + o0, Y + hh * v0, X + w + o1, Y + hh * v1, X + o1, Y + hh * v1, s.u0, lerp(s.v0, s.v1, v0), s.u1, lerp(s.v0, s.v1, v1), st);
    }
  }

  drawPart(p) {
    const u = p.age / p.life;
    const size = p.size * lerp(1, p.grow, u);
    let a = p.add ? p.a * (1 - u) : p.a * Math.min(1, (1 - u) / 0.4);
    if (p.fadeIn) a = p.a * Math.min(1, u / p.fadeIn) * (1 - u);
    const s = this.S[p.s];
    this.air(s, p.x, p.y, p.h, size, (size * s.h) / s.w, this.style(p.col[0], p.col[1], p.col[2], a, p.add), p.rot);
  }

  drawShot(m) {
    const u = this.shotU(m);
    const p = this.shotPos(m, u), q = this.shotPos(m, Math.max(0, u - 0.04));
    const X = this.sx(p.x), Y = this.sy(p.y, p.h);
    let rot = Math.atan2(Y - this.sy(q.y, q.h), X - this.sx(q.x));
    if (u < 0.04) { const r = this.shotPos(m, u + 0.05); rot = Math.atan2(this.sy(r.y, r.h) - Y, this.sx(r.x) - X); }
    const z = this._z, c = Math.cos(rot), n = Math.sin(rot);
    const trail = (len, wd, col, a) => this.blit("fx-streak", X - c * len * z * 0.5, Y - n * len * z * 0.5, len * z, wd * z, rot, this.style(col[0], col[1], col[2], a, 1));
    if (m.kind === 0) {
      trail(34, 5, [1, 0.95, 0.8], 0.55);
      this.blit("fx-arrow", X, Y, 24 * z, 6 * z, rot, this.style());
    } else if (m.kind === 3) {
      trail(80, 12, [1, 0.8, 0.5], 0.8);
      this.blit("fx-bolt", X, Y, 40 * z, 9 * z, rot, this.style());
    } else if (m.kind === 1) {
      this.flat("fx-shadow", p.x, p.y, 16, 9, this.style(0, 0, 0, 0.3));
      trail(40, 16, [1, 0.5, 0.15], 0.8);
      this.blit("fx-glow", X, Y, 40 * z, 40 * z, 0, this.style(1, 0.5, 0.15, 0.8, 1));
      this.blit("fx-rock", X, Y, 15 * z, 15 * z, u * 9, this.style(1, 0.75, 0.6));
    } else if (m.kind === 2) {
      trail(44, 14, [0.3, 0.7, 1], 0.9);
      this.blit("fx-glow", X, Y, 34 * z, 34 * z, 0, this.style(0.35, 0.75, 1, 0.9, 1));
      this.blit("fx-shard", X, Y, 20 * z, 10 * z, rot, this.style());
    }
  }

  rect(x, y, w, h, st) {
    const s = this.S["fx-white"];
    const u = (s.u0 + s.u1) / 2, v = (s.v0 + s.v1) / 2;
    this.batch.quad(x, y, x + w, y, x + w, y + h, x, y + h, u, v, u, v, st);
  }

  drawBar(a) {
    if (a.hp >= 0.999 && !a.art.boss) return;
    const z = clamp(this._z, 0.75, 1.6);
    const w = (a.art.boss ? 84 : a.art.h * 0.55) * z, h = (a.art.boss ? 7 : 4) * z;
    const X = Math.round(this.sx(a.x) - w / 2), Y = Math.round(this.sy(a.y, (a.art.fly || 0) + a.art.h + 8));
    const b = Math.max(1, 1.3 * z);
    this.rect(X - b, Y - b, w + 2 * b, h + 2 * b, this.style(0.13, 0.08, 0.05, 0.9));
    this.rect(X, Y, w, h, this.style(0.35, 0.1, 0.08, 1));
    this.rect(X, Y, w * a.lag, h, this.style(1, 0.9, 0.6, 1));
    const c = a.hp > 0.5 ? [0.45, 0.82, 0.25] : a.hp > 0.25 ? [0.95, 0.7, 0.2] : [0.92, 0.28, 0.18];
    this.rect(X, Y, w * a.hp, h, this.style(c[0], c[1], c[2], 1));
    this.rect(X, Y, w * a.hp, h * 0.4, this.style(1, 1, 1, 0.25));
  }

  drawText(f) {
    const u = f.age / 0.9;
    const z = clamp(this._z, 0.8, 1.5);
    const pop = u < 0.15 ? 0.6 + (u / 0.15) * 0.6 : u < 0.25 ? 1.2 - (u - 0.15) * 2 : 1;
    const size = (f.gold ? 17 : 14) * z * pop;
    const adv = size * 0.5;
    const a = u > 0.65 ? 1 - (u - 0.65) / 0.35 : 1;
    const X = this.sx(f.x) - (adv * f.text.length) / 2, Y = this.sy(f.y, f.h + u * 26);
    const st = f.gold ? this.style(1, 0.84, 0.3, a) : this.style(1, 0.95, 0.88, a);
    [...f.text].forEach((ch, i) => {
      const g = GLYPHS.indexOf(ch); if (g < 0) return;
      const cx = X + adv * (i + 0.5), hw = size * 0.5, hh = size * 0.62;
      this.batch.quad(cx - hw, Y - hh, cx + hw, Y - hh, cx + hw, Y + hh, cx - hw, Y + hh, g / GLYPHS.length, 0, (g + 1) / GLYPHS.length, 1, st);
    });
  }

  render(dt) {
    const gl = this.gl;
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    if (!this.mapTex || !this.S) { gl.clearColor(0.16, 0.2, 0.12, 1); gl.clear(gl.COLOR_BUFFER_BIT); return; }
    this.updateCamera(dt);
    this.prep();
    for (const e of this.enemies.values()) e.behind = false;
    this.update(dt);
    this.drawGround();
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const B = this.batch;
    B.begin(this.W, this.H);
    B.use(this.atlasTex);
    const dk = this.dusk;
    // sprites keep more light than the ground at dusk so they stay readable
    B.grade = [lerp(1, 0.74, dk), lerp(1, 0.7, dk), lerp(1, 0.88, dk)];
    const T = this.time;

    for (const p of this.plots) this.drawPlot(p);
    for (const d of this.decals) {
      const u = d.age / d.life;
      const sz = d.from ? d.size * lerp(d.from, 1, 1 - (1 - u) ** 3) : d.size;
      const a = d.hold ? d.a * Math.min(1, (1 - u) * 3) : d.a * (1 - u);
      this.flat(d.s, d.x, d.y, sz, sz * 0.72, this.style(d.col[0], d.col[1], d.col[2], a, d.add || 0));
    }
    for (const t of this.towers.values()) if (t.kind === 4) {
      const r = (108 + t.tier * 16) / this.def.scale;
      this.flat("fx-glow", t.x, t.y, r * 2, r * 2, this.style(1, 0.75, 0.3, 0.16 + Math.sin(T * 2) * 0.04, 1));
    }
    if (this.range) {
      const r = this.range, g = this.reduced ? 1 : Math.min(1, (T - r.born) / 0.2);
      const R = r.r * 2 * (0.85 + 0.15 * g);
      const c = r.bad ? [1, 0.4, 0.3] : [1, 0.93, 0.7];
      this.flat("fx-range", r.x, r.y, R, R, this.style(c[0], c[1], c[2], 0.85 * g, 0.15));
    }

    for (const [x, y, r] of this.def.mills || []) this.drawMill(x, y, r);

    // shadows
    const shA = 0.34 * (1 - dk * 0.5);
    const list = [];
    for (const t of this.towers.values()) {
      this.castShadow(t.s, t.x, t.y, t.sc, shA * Math.min(1, t.age * 3));
      this.flat("fx-shadow", t.x + 4, t.y + 4, t.half * 2.9, t.half * 1.7, this.style(0.1, 0.07, 0.12, 0.45));
      list.push({ y: t.y, t });
    }
    const vis = (a) => clamp(Math.min(a.d / 40, a.left / 30), 0, 1);
    for (const a of this.enemies.values()) {
      const v = vis(a), w = a.art.h * (a.art.fly ? 0.9 : 0.75);
      if (!a.art.fly) this.castShadow(a.s, a.x, a.y, a.art.h / a.s.h, shA * 0.8 * v, a.face);
      this.flat("fx-shadow", a.x + (a.art.fly ? 14 : 2), a.y + (a.art.fly ? 8 : 1), w, w * 0.5, this.style(0.1, 0.07, 0.12, (a.art.fly ? 0.3 : 0.5) * v));
      if (a.slow > 0) this.flat("fx-frost", a.x, a.y, w * 1.3, w * 0.7, this.style(1, 1, 1, 0.6 * v));
      if (!a.art.fly) list.push({ y: a.y, a, v });
    }
    for (const c of this.corpses) list.push({ y: c.y - 2, c });
    if (this.ghost) list.push({ y: this.ghost.y, g: this.ghost });
    list.sort((p, q) => p.y - q.y);

    const drawEnemy = (a, v) => {
      const emerge = clamp(a.d / 70, 0, 1);
      const l = lerp(0.35, 1, a.art.fly ? 1 : emerge);
      this.creature(a, this.style(l, l * 0.98, l * 0.95, v, 0, a.flash * (a.art.boss ? 0.22 : 0.5), a.slow > 0 ? (a.art.boss ? 0.12 : 0.3) : 0));
    };
    for (const it of list) {
      if (it.t) this.drawTower(it.t, it.t.fade);
      else if (it.a) drawEnemy(it.a, it.v);
      else if (it.c) {
        const c = it.c, u = c.die / 0.6;
        c.hit = 0;
        this.creature(c, this.style(1 - u * 0.5, 1 - u * 0.6, 1 - u * 0.6, 1 - u * u, 0, Math.max(0, 0.6 - u * 3)), { still: true, rot: -c.face * Math.min(1, u * 2.2) * 1.3, lift: c.art.fly ? -c.art.fly * Math.min(1, u * 1.8) : 0 });
      } else if (it.g) this.drawTower({ ...this.towerGeom(it.g.kind, 0), ...it.g, kick: 0 }, 0.78, true);
    }
    // keep enemies behind towers readable
    for (const a of this.enemies.values()) if (a.behind) this.creature(a, this.style(1, 1, 1, 0.5 * vis(a), 0, a.flash * 0.4, a.slow > 0 ? 0.3 : 0));

    // tower glows
    for (const t of this.towers.values()) {
      const g = t.art.glow?.[t.tier];
      if (!g || t.age < 0.3) continue;
      const pulse = 0.75 + Math.sin(T * 3 + t.ph) * 0.15 + t.kick * 0.5;
      const sz = t.kind === 2 ? 54 : 40;
      this.air("fx-glow", t.x + g[3] * t.half * 2, t.y, t.top * g[4], sz, sz, this.style(g[0], g[1], g[2], (t.kind === 4 ? 0.25 : 0.5) * pulse * (0.8 + dk * 0.6), 1));
    }
    // torches and windows
    this.def.torches.forEach(([x, y], i) => {
      const f = 0.85 + Math.sin(T * 13 + i * 2) * 0.1 + Math.sin(T * 7.1 + i) * 0.08;
      this.air("fx-glow", x, y, 0, 46 * f + dk * 40, 46 * f + dk * 40, this.style(1, 0.55, 0.18, 0.45 + dk * 0.4, 1));
      this.air("fx-flame", x, y, 3, 7, 13 * f, this.style(1, 1, 1, 0.95, 0.6));
    });
    if (dk > 0.05) for (const [x, y, s] of this.def.windows) this.air("fx-glow", x, y, 0, 50 * s, 50 * s, this.style(1, 0.65, 0.3, dk * 0.7, 1));

    for (const p of this.parts) if (!p.add) this.drawPart(p);
    for (const a of this.enemies.values()) if (a.art.fly) drawEnemy(a, vis(a));
    for (const m of this.liveShots) this.drawShot(m);
    for (const p of this.parts) if (p.add) this.drawPart(p);

    // motes, leaves, fireflies
    const nM = this.quality === "low" || this.reduced ? 14 : this.ambient.length;
    for (let i = 0; i < nM; i++) {
      const m = this.ambient[i];
      const sp = this.reduced ? 0.2 : 1;
      m.life += dt * sp;
      m.x += (m.leaf ? 22 : 6) * m.sp * dt * sp;
      m.y += Math.sin(m.life * 0.7 + m.ph) * 6 * dt * sp + (m.leaf ? 8 * dt * sp : 0);
      if (m.x > 1320 || m.y > 860) { m.x = m.leaf ? rand(-40, 600) : -20; m.y = rand(-100, 700); }
      const tw = 0.5 + 0.5 * Math.sin(m.life * 2 * m.sp + m.ph);
      if (m.leaf && dk < 0.6) this.air("fx-leaf", m.x, m.y, m.h, 7, 7 * (0.4 + Math.abs(Math.sin(m.life * 3 + m.ph))), this.style(0.95, 0.75, 0.3, 0.85), m.life * 2 + m.ph);
      else if (dk > 0.3) this.air("fx-glow", m.x, m.y, m.h * 0.5, 12, 12, this.style(0.85, 1, 0.4, tw * dk, 1));
      else this.air("fx-glow", m.x, m.y, m.h, 6, 6, this.style(1, 0.92, 0.65, tw * 0.55, 1));
    }
    for (const b of this.birds) {
      this.flat("fx-shadow", b.x + 60, b.y + 40, 14, 6, this.style(0.1, 0.08, 0.2, 0.18));
      this.air(Math.sin(b.ph) > 0 ? "fx-bird0" : "fx-bird1", b.x, b.y, 160, 18, 11, this.style(1, 1, 1, 0.85));
    }
    // sun shafts
    if (this.quality !== "low" && dk < 0.9) {
      for (let i = 0; i < 4; i++) {
        const a = (0.05 + 0.025 * Math.sin(T * 0.4 + i * 1.7)) * (1 - dk);
        this.air("fx-glow", 120 + i * 230, 180 + (i % 2) * 80, 0, 900, 120 + i * 20, this.style(1, 0.85, 0.55, a, 1), 0.75);
      }
    }

    B.flush();
    B.grade = [1, 1, 1];
    for (const a of this.enemies.values()) if (vis(a) > 0.5) this.drawBar(a);
    B.flush();
    if (this.floats.length) {
      B.use(this.glyphTex);
      for (const f of this.floats) this.drawText(f);
      B.flush();
    }
    window.__draws = B.calls + 1;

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
