// WebGL2 renderer for the painted battlefield. game.js drives it through
// board.js.
import { Batch, program, texture } from "./gl2d.js";
import { PAINTED_MAPS, MODEL_KEYS, loadAtlas, loadImage, mapUrl } from "./art3.js";
import { Crowd } from "./foes3.js";
import { shadeCreature, meltOf } from "./anim3.js";
import { battle } from "./battle3.js";
import { field } from "./field3.js";
import { meteor } from "./meteor3.js";

const SPAN = 1.02; // camera units per tile, as game.js measures them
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
uniform float uZoom, uK, uTime, uDusk, uDetail, uGloom;
uniform vec3 uKey;
uniform vec4 uSky;    // fog, blood moon, rain, gale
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
  col+=uKey*key*key*(1.0-uDusk);
  // dusk grade
  vec3 dusk=mix(vec3(l),col,0.75)*vec3(0.40,0.44,0.80)+vec3(0.03,0.025,0.08);
  dusk+=vec3(0.26,0.09,0.03)*key*key;
  col=mix(col,dusk,uDusk);
  // weather
  if(uSky.y>0.0) col=mix(col,mix(vec3(l),col,0.55)*vec3(0.98,0.5,0.56)+vec3(0.06,0.0,0.03),uSky.y*0.75);
  if(uSky.z>0.0) col=mix(col,mix(vec3(l),col,0.65)*vec3(0.7,0.78,0.92),uSky.z);
  if(uSky.w>0.0) col=mix(col,mix(vec3(l),col,0.85)*vec3(0.9,0.95,1.02),uSky.w);
  if(uSky.x>0.0){
    float m=nz(w*0.0009+vec2(t*0.012,t*0.003))*0.6+nz(w*0.0021+vec2(-t*0.008,t*0.01))*0.4;
    float fog=uSky.x*(0.22+0.5*smoothstep(0.35,0.75,m)+0.2*smoothstep(0.5,1.1,length(e)));
    col=mix(col,mix(vec3(0.82,0.86,0.9),vec3(0.36,0.4,0.58),uDusk),min(fog,0.75));
  }
  // the sky closes over for a falling meteor
  if(uGloom>0.0) col=mix(col,mix(vec3(l),col,0.6)*vec3(0.42,0.36,0.52)+vec3(0.03,0.01,0.03),uGloom);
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

// Vignette and flash laid over the whole scene while a meteor falls.
const VEIL_FS = `#version 300 es
precision highp float;
in vec2 vNdc;
uniform vec4 uVeil; // gloom, glare, focus x, focus y in ndc
uniform float uAspect;
out vec4 o;
void main(){
  vec2 p=(vNdc-uVeil.zw*0.6)*vec2(uAspect,1.0);
  float r=length(p)/max(1.0,uAspect*0.8);
  float v=smoothstep(0.25,1.35,r)*uVeil.x;
  float top=smoothstep(0.1,1.0,vNdc.y)*0.35*uVeil.x;
  float a=clamp(v*0.85+top,0.0,0.92);
  vec3 c=mix(vec3(0.05,0.02,0.07),vec3(0.16,0.04,0.03),top*2.0);
  float g=uVeil.y*(0.45+0.55*exp(-r*1.6));
  o=vec4(c*a*(1.0-g)+vec3(1.0,0.86,0.62)*g,a*(1.0-g));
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
    const gl = canvas.getContext("webgl2", { antialias: false, alpha: false, premultipliedAlpha: true, powerPreference: "high-performance" });
    if (!gl) throw new Error("WebGL2 unavailable");
    this.gl = gl;
    this.batch = new Batch(gl);
    this.ground = program(gl, GROUND_VS, GROUND_FS);
    this.veil = program(gl, GROUND_VS, VEIL_FS);
    this.noiseTex = texture(gl, noiseCanvas(), { repeat: true });
    this.glyphTex = texture(gl, glyphCanvas());
    document.fonts?.load("800 64px Grenze").then(() => {
      gl.deleteTexture(this.glyphTex);
      this.glyphTex = texture(gl, glyphCanvas());
    }).catch(() => {});
    this.st = { r: 1, g: 1, b: 1, a: 1, flash: 0, add: 0, frost: 0, sil: 0 };
    this.goal = { yaw: 0, pitch: BASE_PITCH, dist: BASE_DIST, tx: 8, tz: 4.5 };
    this.cam = { ...this.goal };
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
    this.crowd = new Crowd(gl, 2048);
    this.batch.alt = this.crowd.tex;
    this.batch.rim = 1.3 / this.crowd.size;
    this.joltK = 0; this.joltT = 0;
    this.ready = Promise.all([loadAtlas().then((a) => {
      this.S = a.sprites;
      this.atlasTex = texture(gl, a.image);
    }), this.crowd.load(MODEL_KEYS)]);
    this.resize();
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
    this.path = [];
    this.plots = [];
    this.plotByCell = new Map();
    this.emitT = 0;
  }

  // ---------- setup ----------
  async buildMap(map, layout) {
    await this.ready;
    this.reset();
    const maxTex = this.gl.getParameter(this.gl.MAX_TEXTURE_SIZE);
    const lo = maxTex < 4096 || this.quality === "low";
    let img, water;
    if (layout.gen) {
      const scale = lo ? 1 : this.quality === "high" ? 1.5 : 1.25;
      const key = `${layout.key}:${scale}`;
      if (this.composed?.key !== key) {
        const { composeMap } = await import("./kit3.js");
        this.composed = { key, ...(await composeMap(layout.gen, { scale })) };
      }
      ({ image: img, water, def: this.def } = this.composed);
    } else {
      this.composed = null;
      this.def = PAINTED_MAPS[map];
      [img, water] = await Promise.all([loadImage(mapUrl(map, lo)), loadImage(`/assets/v3/${this.def.id}-water.png`)]);
    }
    this.k2c = 64 / this.def.scale;
    if (this.mapImg !== img) {
      if (this.mapTex) { this.gl.deleteTexture(this.mapTex); this.gl.deleteTexture(this.waterTex); }
      this.mapTex = texture(this.gl, img);
      this.waterTex = texture(this.gl, water, { mip: false });
      this.mapImg = img;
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
    for (let i = 0; i < (this.def.snow ? 150 : 46); i++) this.ambient.push(this.newMote(true));
    this.dusk = this.duskGoal = this.duskLock ?? 0;
    this.userZoomed = false;
    this.resize();
    this.frameDefault();
    this.snapCamera();
  }

  newMote(anywhere) {
    return {
      x: rand(0, 1280), y: rand(-100, 820), h: rand(10, 90),
      ph: rand(0, 6.28), sp: rand(0.5, 1.4), leaf: Math.random() < (this.def.leaves ?? 0.3), life: anywhere ? rand(0, 8) : 0,
    };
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
  snapCamera() { Object.assign(this.cam, this.goal); }
  panWorld(dx, dz) { this.goal.tx += dx; this.goal.tz += dz; this.clampTarget(); this.cam.tx = this.goal.tx; this.cam.tz = this.goal.tz; }
  fling(vx, vz) {
    if (this.reduced) return;
    const s = Math.hypot(vx, vz), c = s > 18 ? 18 / s : 1;
    this.vel.tx = vx * c; this.vel.tz = vz * c;
  }

  updateCamera(dt) {
    if (!this.dragging && Math.hypot(this.vel.tx, this.vel.tz) > 0.02) {
      this.goal.tx += this.vel.tx * dt; this.goal.tz += this.vel.tz * dt;
      const damp = Math.pow(0.05, dt);
      this.vel.tx *= damp; this.vel.tz *= damp;
      this.clampTarget();
    }
    const t = this.dragging ? 1 : 1 - Math.pow(0.0008, dt);
    for (const key of ["pitch", "dist", "tx", "tz"]) this.cam[key] += (this.goal[key] - this.cam[key]) * t;
    this.shakeX = this.shakeY = 0;
    if (this.shakeEnabled && this.shake > 0.002 && this.shakeAge < 0.25) {
      this.shakeAge += dt;
      const amp = this.shake * 90 * Math.max(0, 1 - this.shakeAge / 0.25);
      this.shakeX = rand(-1, 1) * amp; this.shakeY = rand(-1, 1) * amp * 0.6;
    } else { this.shake = 0; this.shakeAge = 0; }
    if (this.joltK > 0.01) {
      this.joltT += dt; this.joltK *= Math.exp(-dt * 5.5);
      const a = this.joltK * this.joltK * 16 * Math.min(1.3, Math.max(0.7, this.W / 1100));
      this.shakeX += (Math.sin(this.joltT * 61) + Math.sin(this.joltT * 37.7) * 0.6) * a * 0.6;
      this.shakeY += (Math.sin(this.joltT * 53 + 1) + Math.sin(this.joltT * 29.3) * 0.6) * a * 0.6;
    }
  }

  // A rolling quake of the camera, 0 to 1.
  jolt(k) { if (this.shakeEnabled && !this.reduced) this.joltK = Math.min(1.2, Math.max(this.joltK, k)); }

  setShake(amount) {
    if (!this.shakeEnabled) { this.shake = 0; return; }
    const next = clamp(amount || 0, 0, 0.04);
    if (next > this.shake + 0.01 && this.shakeAge === 0) this.shake = next;
  }

  // core px <-> css px
  prep() {
    this._z = this.zoom; this._k = this.k;
    this._cx = (this.cam.tx / SPAN) * this.k2c; this._cy = (this.cam.tz / SPAN) * this.k2c;
    // lean in a little toward a falling meteor
    if (this.push > 0 && this.doom && this.shakeEnabled) {
      const k = 1 + 0.07 * this.push;
      this._cx = lerp(this.doom.x, this._cx, 1 / k); this._cy = lerp(this.doom.y, this._cy, 1 / k);
      this._z *= k;
    }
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
    if (this.chestAt(p)) return { x: p.x / this.k2c, z: p.y / this.k2c, col: -1, row: -1, plot: false, chest: true };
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

  // How a sound at a point of the simulation reaches the listener: panned
  // across the view and quieter outside it.
  hear(x, y) {
    this.prep();
    const c = 1 / this.def.scale;
    const u = (this.sx(x * c) - this.W / 2) / (this.W / 2), v = (this.sy(y * c) - this.H / 2) / (this.H / 2);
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
  async setGhost(kind, col, row, valid, range) {
    if (!this.plotByCell.has(col + row * 16)) return;
    this.showRange(col, row, range);
    const c = this.cellCenter(col, row);
    this.ghost = { kind, x: c.x, y: c.y, valid };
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
    this.updateBattle(dt);
    this.updateField(dt);

    // ambience
    const amb = this.reduced ? 0.3 : this.quality === "low" ? 0.4 : 1;
    this.emitT += dt * amb;
    while (this.emitT > 0.08) {
      this.emitT -= 0.08;
      for (const [x, y] of this.def.torches) if (Math.random() < 0.35) this.add({ s: "fx-glow", x: x + rand(-2, 2), y, h: 4, vx: rand(-4, 10), vh: rand(15, 35), life: rand(0.6, 1.4), size: rand(3, 5), grow: 0.2, col: [1, 0.6, 0.2], add: 1 });
      for (const [x, y] of this.def.chimneys) if (Math.random() < 0.22) this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x, y: y + 60, h: 60, vx: rand(6, 12), vh: rand(10, 16), life: rand(3, 4.5), size: 9, grow: 4, col: this.def.smoke || [0.92, 0.9, 0.9], a: 0.32, rot: rand(0, 6), vr: 0.3, fadeIn: 0.15 });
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

    const pdt = this.over ? dt * this.pace() : this.paused ? 0 : dt * Math.min(2, this.speed || 1) * this.pace();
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
    gl.uniform1f(u.uGloom, this.gloom);
    gl.uniform1f(u.uDetail, this.quality === "low" ? 0 : 1);
    gl.uniform3f(u.uKey, ...(d.key || [0.1, 0.065, 0.01]));
    gl.uniform4f(u.uSky, ...this.weather);
    let n = 0;
    const L = (x, y, r, i, c) => {
      if (n >= MAX_LIGHTS || i <= 0.01) return;
      this.lightBuf.set([x, y, r, i], n * 4); this.lightCol.set([c[0], c[1], c[2], 1], n * 4); n++;
    };
    const dk = Math.max(this.dusk, this.gloom * 0.8);
    this.meteorLights(L);
    for (const l of this.lights.slice(-3)) L(l.x, l.y, l.r, l.i * (1 - l.age / l.life) * (0.5 + dk), l.col);
    const fl = 0.9 + Math.sin(this.time * 11) * 0.06 + Math.sin(this.time * 17.3) * 0.05;
    const [gx, gy] = d.windows[0];
    L(gx, gy + 28, 190, (0.12 + dk * 0.9) * fl, [1, 0.6, 0.25]);
    for (const [x, y, s] of d.forges || []) L(x, y + 30, 150 * s + 30, (0.22 + dk * 0.8) * fl, [1, 0.5, 0.18]);
    if (this.chest) L(this.chest.x, this.chest.y, 90, 0.3 + dk * 0.6, [1, 0.8, 0.35]);
    if (dk > 0.05) {
      if (!d.forges) for (const [x, y] of d.hearths) L(x, y, 115, dk * 0.75 * fl, [1, 0.62, 0.28]);
      for (const [x, y] of d.lairs) L(x, y, 110, dk * 0.6, [0.9, 0.25, 0.15]);
      for (const [x, y, s] of d.glows || []) L(x, y, 120 * s, dk * 0.7, [0.35, 0.7, 1]);
    }
    for (const z of this.zones.slice(-2)) L(z.x, z.y, z.r * 2.4, (0.4 + dk * 0.6) * Math.min(1, z.t), z.kind === 1 ? [1, 0.5, 0.15] : [0.4, 0.9, 0.2]);
    for (const e of this.enemies.values()) if (e.art.boss && (e.rage || dk > 0.05)) L(e.x, e.y, 170, 0.3 + dk * 0.5, [1, 0.4, 0.15]);
    const lit = [...this.towers.values()].sort((p, q) => !!q.lv.col - !!p.lv.col);
    for (const t of lit) {
      if (t.off > 0) L(t.x, t.y, 120, 0.5 * fl, [1, 0.45, 0.15]);
      else if (t.lv.col) L(t.x, t.y, 130, 0.12 + dk * 0.7, t.lv.col);
      else if (dk > 0.05) L(t.x, t.y + 10, 120, dk * 0.6 * fl, [1, 0.62, 0.28]);
    }
    gl.uniform1i(u.uLights, n);
    if (n) { gl.uniform4fv(u.uLight, this.lightBuf); gl.uniform4fv(u.uLightCol, this.lightCol); }
    gl.disable(gl.BLEND);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  drawVeil(gloom, glare) {
    const gl = this.gl, u = this.veil.u, d = this.doom;
    this.batch.flush();
    gl.useProgram(this.veil.p);
    const fx = d ? clamp((this.sx(d.x) / this.W) * 2 - 1, -1, 1) : 0, fy = d ? clamp(1 - (this.sy(d.y) / this.H) * 2, -1, 1) : 0;
    gl.uniform4f(u.uVeil, gloom, glare, fx, fy);
    gl.uniform1f(u.uAspect, this.W / this.H);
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
    const [tr, tg, tb] = this.def.plot || [1, 1, 1];
    this.flat(s, p.x, cy, s.w * sc, h, p.used ? this.style(0.95 * tr, 0.92 * tg, 0.86 * tb, 0.85) : this.style(lerp(0.93, 1.05, lit) * tr, lerp(0.93, 1.03, lit) * tg, lerp(0.84, 0.95, lit) * tb, lerp(0.82, 1, lit)));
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

  rect(x, y, w, h, st) {
    const s = this.S["fx-white"];
    const u = (s.u0 + s.u1) / 2, v = (s.v0 + s.v1) / 2;
    this.batch.quad(x, y, x + w, y, x + w, y + h, x, y + h, u, v, u, v, st);
  }

  drawText(f) {
    const u = f.age / 0.9;
    const z = clamp(this._z, 0.8, 1.5);
    const pop = u < 0.15 ? 0.6 + (u / 0.15) * 0.6 : u < 0.25 ? 1.2 - (u - 0.15) * 2 : 1;
    const size = (f.big ? 24 : f.crit ? 20 : f.gold ? 17 : 14) * z * pop;
    const adv = size * 0.5;
    const a = u > 0.65 ? 1 - (u - 0.65) / 0.35 : 1;
    const X = this.sx(f.x) - (adv * f.text.length) / 2, Y = this.sy(f.y, f.h + u * 26);
    const st = f.gold ? this.style(1, 0.84, 0.3, a) : f.crit ? this.style(1, 0.55, 0.25, a) : this.style(1, 0.95, 0.88, a);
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
    this.enlistAll();
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    this.drawGround();
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const B = this.batch;
    B.begin(this.W, this.H);
    B.use(this.atlasTex);
    const dk = this.dusk;
    // sprites keep more light than the ground at dusk so they stay readable
    const [, moon, rain] = this.weather, gm = this.gloom;
    B.grade = [lerp(1, 0.74, dk) * (1 - rain * 0.12) * (1 - gm * 0.38), lerp(1, 0.7, dk) * (1 - moon * 0.16 - rain * 0.08) * (1 - gm * 0.45), lerp(1, 0.88, dk) * (1 - moon * 0.16) * (1 - gm * 0.36)];
    const T = this.time;

    for (const p of this.plots) this.drawPlot(p);
    this.drawMeteorGround();
    for (const d of this.decals) {
      const u = d.age / d.life;
      const sz = d.from ? d.size * lerp(d.from, 1, 1 - (1 - u) ** 3) : d.size;
      const a = d.hold ? d.a * Math.min(1, (1 - u) * 3) : d.a * (1 - u);
      this.flat(d.s, d.x, d.y, sz, sz * 0.72, this.style(d.col[0], d.col[1], d.col[2], a, d.add || 0));
    }
    this.drawGroundFx();
    this.drawFieldGround();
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
    const vis = (a) => clamp(Math.min(a.d / 40, a.left / 6), 0, 1);
    const girth = (a) => { const b = a.model.body, k = a.scale3; return clamp(Math.max(b[1][0] - b[0][0], b[1][2] - b[0][2]) * k * 0.95, a.art.h * 0.6, a.art.h * 1.5); };
    for (const a of this.enemies.values()) {
      if (!a.cell) continue;
      const v = vis(a), w = girth(a);
      if (!a.art.fly && a.state !== 4) shadeCreature(this, a, this.style(0.1, 0.08, 0.2, shA * 0.8 * v, 0, 0, 0, 1));
      this.flat("fx-shadow", a.x + (a.art.fly ? 14 : 2), a.y + (a.art.fly ? 8 : 1), w, w * 0.55, this.style(0.1, 0.07, 0.12, (a.art.fly ? 0.3 : 0.5) * v));
      if (a.slow > 0 && !a.art.fly) this.flat("fx-frost", a.x, a.y, w * 1.3, w * 0.7, this.style(1, 1, 1, 0.6 * v));
      if (!a.art.fly) list.push({ y: a.y, a, v });
    }
    for (const a of this.soldiers.values()) {
      if (!a.cell) continue;
      shadeCreature(this, a, this.style(0.1, 0.08, 0.2, shA * 0.8, 0, 0, 0, 1));
      this.flat("fx-shadow", a.x + 2, a.y + 1, 30, 15, this.style(0.1, 0.07, 0.12, 0.5));
      list.push({ y: a.y, a, v: 1 });
    }
    for (const c of this.corpses) {
      if (!c.cell) continue;
      const w = girth(c), k = c.gone ? 0 : 1 - meltOf(c);
      if (k > 0) this.flat("fx-shadow", c.x + 2, c.y + 1, w * 1.2, w * 0.6, this.style(0.1, 0.07, 0.12, 0.4 * k));
    }
    for (const c of this.corpses) if (c.cell && !(c.art.fly && !c.down)) list.push({ y: c.y - (c.down ? 12 : 2), c });
    if (this.chest || this.opened) list.push({ y: (this.chest || this.opened).y, chest: true });
    for (const b of this.beams) if (b.type === "spike" && b.age > 0) list.push({ y: b.y, b });
    const sel = this.towers.get(this.selected);
    if (sel && sel.kind === 5) list.push({ y: sel.ry - 6, flag: sel });
    if (this.ghost) list.push({ y: this.ghost.y, g: this.ghost });
    list.sort((p, q) => p.y - q.y);

    for (const it of list) {
      if (it.t) this.drawTower(it.t, it.t.fade);
      else if (it.a) this.drawUnit(it.a, it.v);
      else if (it.c) this.drawCorpse(it.c);
      else if (it.chest) this.drawChest();
      else if (it.b) {
        const b = it.b, s = this.S["p-ice"], u = b.age / b.life;
        this.stand(s, b.x, b.y, 0, b.size / s.w, this.style(1, 1, 1, Math.min(1, (1 - u) * 3) * 0.9), { fy: Math.min(1, b.age * 8), flip: b.flip });
      } else if (it.flag) {
        const s = this.S["p-flag"];
        this.stand(s, it.flag.rx, it.flag.ry - 6, 0, 34 / s.h, this.style(), { skew: this.reduced ? 0 : Math.sin(T * 5) * 1.5 });
      } else if (it.g) this.drawTower({ ...this.towerGeom(it.g.kind, 0), ...it.g, kick: 0 }, 0.78, true);
    }
    // keep enemies behind towers readable
    for (const a of this.enemies.values()) if (a.behind) this.drawUnit(a, 0.5 * vis(a), true);

    for (const t of this.towers.values()) this.drawTowerGlow(t);
    // torches and windows
    this.def.torches.forEach(([x, y], i) => {
      const f = 0.85 + Math.sin(T * 13 + i * 2) * 0.1 + Math.sin(T * 7.1 + i) * 0.08;
      this.air("fx-glow", x, y, 0, 46 * f + dk * 40, 46 * f + dk * 40, this.style(1, 0.55, 0.18, 0.45 + dk * 0.4, 1));
      this.air("fx-flame", x, y, 3, 7, 13 * f, this.style(1, 1, 1, 0.95, 0.6));
    });
    if (dk > 0.05) for (const [x, y, s] of this.def.windows) this.air("fx-glow", x, y, 0, 50 * s, 50 * s, this.style(1, 0.65, 0.3, dk * 0.7, 1));
    this.drawFieldGlow();

    for (const p of this.parts) if (!p.add) this.drawPart(p);
    for (const c of this.corpses) if (c.cell && c.art.fly && !c.down) this.drawCorpse(c);
    for (const a of this.enemies.values()) if (a.art.fly && a.cell) this.drawUnit(a, vis(a));
    if (this.gloom > 0.01) this.drawVeil(this.gloom, 0);
    for (const m of this.liveShots) this.drawShot(m);
    this.drawBeams();
    this.drawMeteorSky();
    for (const p of this.parts) if (p.add) this.drawPart(p);

    // motes, leaves, fireflies
    const nM = this.quality === "low" || this.reduced ? (this.def.snow ? 40 : 14) : this.ambient.length;
    const leaf = this.def.leaf || [0.95, 0.75, 0.3];
    for (let i = 0; i < nM; i++) {
      const m = this.ambient[i];
      const sp = this.reduced ? 0.2 : 1;
      if (this.def.snow) {
        m.life += dt * sp;
        m.x += (14 + Math.sin(m.life * 0.9 + m.ph) * 12) * m.sp * dt * sp;
        m.y += 34 * m.sp * dt * sp;
        if (m.y > 900) { m.y = -150; m.x = rand(-60, 1280); }
        if (m.x > 1320) m.x = -30;
        const r = 2.5 + m.sp * 3.2;
        this.air("fx-glow", m.x, m.y, m.h, r * 1.8, r * 1.8, this.style(1, 1, 1, 0.9));
        this.air("fx-dot", m.x, m.y, m.h, r * 0.7, r * 0.7, this.style(1, 1, 1, 0.8));
        continue;
      }
      m.life += dt * sp;
      m.x += (m.leaf ? 22 : 6) * m.sp * dt * sp;
      m.y += Math.sin(m.life * 0.7 + m.ph) * 6 * dt * sp + (m.leaf ? 8 * dt * sp : 0);
      if (m.x > 1320 || m.y > 860) { m.x = m.leaf ? rand(-40, 600) : -20; m.y = rand(-100, 700); }
      const tw = 0.5 + 0.5 * Math.sin(m.life * 2 * m.sp + m.ph);
      if (m.leaf && dk < 0.6) this.air("fx-leaf", m.x, m.y, m.h, 7, 7 * (0.4 + Math.abs(Math.sin(m.life * 3 + m.ph))), this.style(leaf[0], leaf[1], leaf[2], 0.85), m.life * 2 + m.ph);
      else if (dk > 0.3) this.air("fx-glow", m.x, m.y, m.h * 0.5, 12, 12, this.style(0.85, 1, 0.4, tw * dk, 1));
      else this.air("fx-glow", m.x, m.y, m.h, 6, 6, this.style(1, 0.92, 0.65, tw * 0.55, 1));
    }
    for (const b of this.birds) {
      this.flat("fx-shadow", b.x + 60, b.y + 40, 14, 6, this.style(0.1, 0.08, 0.2, 0.18));
      this.air(Math.sin(b.ph) > 0 ? "fx-bird0" : "fx-bird1", b.x, b.y, 160, 18, 11, this.style(1, 1, 1, 0.85));
    }
    // sun shafts
    this.drawWeather();
    const clear = 1 - Math.max(...this.weather);
    if (this.quality !== "low" && dk < 0.9 && clear > 0.05) {
      const sun = this.def.sun || [1, 0.85, 0.55];
      for (let i = 0; i < 4; i++) {
        const a = (0.05 + 0.025 * Math.sin(T * 0.4 + i * 1.7)) * (1 - dk) * clear * (1 - gm);
        this.air("fx-glow", 120 + i * 230, 180 + (i % 2) * 80, 0, 900, 120 + i * 20, this.style(sun[0], sun[1], sun[2], a, 1), 0.75);
      }
    }

    B.flush();
    if (this.glare > 0.01) this.drawVeil(0, this.glare * 0.6);
    B.grade = [1, 1, 1];
    this.drawBars(vis);
    B.flush();
    if (this.floats.length) {
      B.use(this.glyphTex);
      for (const f of this.floats) this.drawText(f);
      B.flush();
    }
    window.__draws = B.calls + 1 + this.crowd.skin.calls;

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

Object.assign(PaintedBoard.prototype, battle, field, meteor);
