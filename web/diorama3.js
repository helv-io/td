// Draws the compendium's diorama: a tile of painted country on which one
// creature or tower stands or plays out its showcase. show3.js and
// keepshow3.js direct the scene; host3.js carries the effects.
import { Skinner, SHADOW_GLSL, compile, loadModel } from "./foes3.js";
import { texture } from "./gl2d.js";
import { loadAtlas, loadImage } from "./art3.js";
import { deathSound } from "./sound3.js";
import { Stage, Orbit, HOME, showHome, CAST, REGIONS, castModels, shotAt } from "./show3.js";
import { KeepStage, keepModels, castOf, keepHome, KEEP_LAND } from "./keepshow3.js";
import { makeHost } from "./host3.js";
import { TOWER_SCALE, shotOf } from "./volley3.js";

const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const FOV = (30 * Math.PI) / 180;

const LOOKS = {
  vale: { sun: [-0.5, 0.75, 0.45], key: [1.12, 1.0, 0.84], amb: [1, 1, 1], shade: [0.55, 0.55, 0.72], mote: [1, 0.92, 0.6], dust: [0.9, 0.8, 0.64], haze: [0.95, 0.85, 0.6] },
  ridge: { sun: [-0.55, 0.68, 0.45], key: [1.16, 0.96, 0.78], amb: [1, 0.97, 0.95], shade: [0.56, 0.5, 0.68], mote: [1, 0.6, 0.25], dust: [0.85, 0.7, 0.56], haze: [1, 0.7, 0.45] },
  mere: { sun: [-0.5, 0.72, 0.48], key: [1.08, 1.02, 0.98], amb: [0.97, 0.99, 1.04], shade: [0.58, 0.66, 0.88], mote: [1, 1, 1], dust: [0.92, 0.95, 1], haze: [0.7, 0.82, 1], snow: true },
};

// ---------------------------------------------------------------- matrices
const norm = (v) => { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
function lookAt(e, t) {
  const f = norm([t[0] - e[0], t[1] - e[1], t[2] - e[2]]), r = norm(cross(f, [0, 1, 0])), u = cross(r, f);
  return { r, u, f, m: new Float32Array([r[0], u[0], -f[0], 0, r[1], u[1], -f[1], 0, r[2], u[2], -f[2], 0, -dot(r, e), -dot(u, e), dot(f, e), 1]) };
}
function persp(fov, asp, n, f, ox = 0, oy = 0) {
  const t = 1 / Math.tan(fov / 2);
  return new Float32Array([t / asp, 0, 0, 0, 0, t, 0, 0, -ox, -oy, (f + n) / (n - f), -1, 0, 0, (2 * f * n) / (n - f), 0]);
}
const ortho = (s, n, f) => new Float32Array([1 / s, 0, 0, 0, 0, 1 / s, 0, 0, 0, 0, -2 / (f - n), 0, 0, 0, -(f + n) / (f - n), 1]);
function mul4(a, b) {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
  return o;
}

// ---------------------------------------------------------------- shaders
const BACK_VS = `#version 300 es
out vec2 vP;
void main(){ vec2 p=vec2((gl_VertexID<<1)&2, gl_VertexID&2)*2.0-1.0; vP=p; gl_Position=vec4(p,0.999,1.0); }`;
const BACK_FS = `#version 300 es
precision highp float;
in vec2 vP; uniform sampler2D uTex; uniform vec4 uMap; uniform vec3 uHaze; uniform float uAsp;
out vec4 o;
void main(){
  vec2 uv=vec2(vP.x,-vP.y)*uMap.xy+uMap.zw;
  vec3 c=texture(uTex,uv).rgb;
  float r=length(vP*vec2(min(uAsp,1.3),1.0));
  c=c*0.82+uHaze*0.10*exp(-r*r*2.0);
  c*=1.0-0.55*smoothstep(0.5,1.7,r);
  o=vec4(c,1.0);
}`;

const LAND_VS = `#version 300 es
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNrm; layout(location=2) in vec3 aUv;
uniform mat4 uVP;
out vec3 vW; out vec3 vN; out vec3 vUv;
void main(){ vW=aPos; vN=aNrm; vUv=aUv.xyz; gl_Position=uVP*vec4(aPos,1.0); }`;
const LAND_FS = `#version 300 es
precision highp float;
${SHADOW_GLSL}
uniform sampler2D uTop, uSide;
uniform vec3 uSun, uKey, uShade, uEye;
uniform vec4 uBlob[8];
uniform vec4 uLamp[3]; uniform vec3 uLampCol[3];
in vec3 vW; in vec3 vN; in vec3 vUv;
out vec4 o;
void main(){
  vec3 n=normalize(vN);
  vec3 col;
  if(vUv.z<0.5){
    vec3 base=texture(uTop,vUv.xy).rgb;
    float s=sunlight(vW,n);
    float ao=1.0;
    for(int i=0;i<8;i++){ if(uBlob[i].z>0.0){ float d=length(vW.xz-uBlob[i].xy)/uBlob[i].z; ao*=1.0-uBlob[i].w*(1.0-smoothstep(0.2,1.0,d)); } }
    col=base*mix(uShade,uKey*0.98,s)*ao;
  } else {
    vec3 base=texture(uSide,vUv.xy).rgb;
    float d=clamp(dot(n,uSun)*0.7+0.45,0.0,1.0);
    col=base*mix(uShade*0.8,uKey*1.05,d);
    float rim=pow(1.0-max(dot(n,normalize(uEye-vW)),0.0),3.0);
    col+=rim*vec3(0.10,0.10,0.14);
  }
  for(int i=0;i<3;i++){
    if(uLamp[i].w<=0.0) continue;
    float k=clamp(1.0-length(uLamp[i].xyz-vW)/uLamp[i].w,0.0,1.0);
    col+=uLampCol[i]*k*k*(0.12+col*0.55);
  }
  o=vec4(col,1.0);
}`;

// ---------------------------------------------------------------- the tile
// Outline of the tile: a squircle with a worn edge.
const outline = (a) => {
  const c = Math.abs(Math.cos(a)), s = Math.abs(Math.sin(a));
  return 3.85 / Math.pow(c ** 3.2 + s ** 3.2, 1 / 3.2) * (1 + 0.012 * Math.sin(a * 7 + 1) + 0.008 * Math.sin(a * 13 + 2) + 0.006 * Math.sin(a * 23));
};
function landMesh(half) {
  const V = [], I = [], N = 128;
  const vert = (p, n, uv) => { V.push(...p, ...n, ...uv); return V.length / 9 - 1; };
  const top = (x, y, z, n = [0, 1, 0]) => vert([x, y, z], n, [x / half / 2 + 0.5, z / half / 2 + 0.5, 0]);
  const c0 = top(0, 0, 0);
  const rings = [[0.6, 0], [0.985, 0], [1.0, -0.05]];
  let prev = null;
  for (const [k, y] of rings) {
    const first = V.length / 9;
    for (let i = 0; i <= N; i++) {
      const a = (i / N) * Math.PI * 2, r = outline(a) * k, ca = Math.cos(a), sa = Math.sin(a);
      top(ca * r, y, sa * r, y < 0 ? norm([ca, 0.8, sa]) : [0, 1, 0]);
    }
    for (let i = 0; i < N; i++) {
      if (prev === null) I.push(c0, first + i + 1, first + i);
      else I.push(prev + i, prev + i + 1, first + i, first + i, prev + i + 1, first + i + 1);
    }
    prev = first;
  }
  const topN = I.length;
  // the cut face, tapering to a root of rock
  const prof = [[1.0, -0.05, 0], [1.012, -0.14, 0.08], [0.99, -0.3, 0.2], [0.975, -0.6, 0.4], [0.93, -0.95, 0.6], [0.78, -1.35, 0.78], [0.52, -1.8, 0.9], [0.22, -2.2, 0.97], [0.02, -2.4, 1]];
  const jag = (i, j) => { const h = Math.sin((i % N) * 12.9898 + j * 78.233) * 43758.5453; return h - Math.floor(h) - 0.5; };
  const lump = (a, j) => Math.sin(a * 5 + j * 0.7) * 0.5 + Math.sin(a * 11 + j * 1.3) * 0.3 + Math.sin(a * 19 - j) * 0.2;
  prev = null;
  prof.forEach(([k, y, v], j) => {
    const first = V.length / 9, rough = j < 2 ? 0 : Math.min(1, (j - 1) / 4);
    const [k2, y2] = prof[Math.min(prof.length - 1, j + 1)], [k1, y1] = prof[Math.max(0, j - 1)];
    const slope = ((k2 - k1) * 3.85) / (y1 - y2 || 1);
    for (let i = 0; i <= N; i++) {
      const a = (i / N) * Math.PI * 2, ca = Math.cos(a), sa = Math.sin(a);
      const r = outline(a) * k * (1 + lump(a, j) * 0.07 * rough + jag(i >> 1, j) * 0.03 * rough);
      vert([ca * r, y + lump(a + 2, j) * 0.12 * rough, sa * r], norm([ca, slope * 0.8 + (j === 0 ? 0.5 : 0), sa]), [(i / N) * 6, v, 1]);
    }
    if (prev !== null) for (let i = 0; i < N; i++) I.push(prev + i, prev + i + 1, first + i, first + i, prev + i + 1, first + i + 1);
    prev = first;
  });
  return { v: new Float32Array(V), i: new Uint16Array(I), topN };
}

// Creatures of the monster showcase stand larger than on the battlefield,
// so their effects are drawn larger to match.
const FOE_K = 44;
// What the watchtower looses, and the spells of casters.
const ARROW = { ...shotOf(0, 1), len: 30, tw: 6, tl: 50 };
const BOLT = { ...shotOf(3, 2), len: 44, tw: 12, tl: 80, tail: 1 };
const spell = (col) => ({ ...shotOf(2, 1), m: "orb", len: 11, trail: col, tw: 16, tl: 46, halo: 44, spin: 2, wobble: 3, bend: 0 });

let layoutP = null;
const loadLayout = () => (layoutP ||= fetch("/assets/v3/dio/dio.json").then((r) => r.json()).catch((err) => { layoutP = null; throw err; }));

export class Diorama {
  constructor(canvas, { low = false } = {}) {
    this.canvas = canvas;
    const gl = canvas.getContext("webgl2", { antialias: true, alpha: false, stencil: true, powerPreference: "high-performance" });
    if (!gl) throw new Error("WebGL2 unavailable");
    this.gl = gl; this.low = low; this.clip = !!gl.getContextAttributes()?.stencil;
    this.calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.skin = new Skinner(gl, true);
    this.back = compile(gl, BACK_VS, BACK_FS);
    this.land = compile(gl, LAND_VS, LAND_FS);
    this.orbit = new Orbit();
    this.inset = { l: 0, r: 0, t: 0, b: 0 };
    this.regions = {};
    this.scale = 1; this.slow = 0;
    this.onSound = null;

    // shadow map
    const SM = (this.sm = low ? 1024 : 2048);
    this.smTex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, this.smTex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SM, SM);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    this.smFb = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.smFb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, this.smTex, 0);
    gl.drawBuffers([gl.NONE]); gl.readBuffer(gl.NONE);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);

    this.ready = Promise.all([loadLayout(), loadAtlas()]).then(([layout, atlas]) => {
      this.layout = layout;
      this.host = makeHost({ gl, atlas, quality: low ? "medium" : "high", reduced: this.calm });
      this.stand = this.host.stand(this.skin);
      const M = landMesh(layout.half);
      this.landVao = gl.createVertexArray(); gl.bindVertexArray(this.landVao);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, M.v, gl.STATIC_DRAW);
      for (let i = 0; i < 3; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 3, gl.FLOAT, false, 36, i * 12); }
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, M.i, gl.STATIC_DRAW);
      gl.bindVertexArray(null);
      this.landN = M.i.length; this.topN = M.topN;
    });
  }

  region(name) {
    return (this.regions[name] ||= Promise.all(["ground", "side", "back"].map((k) => loadImage(`/assets/v3/dio/${k}-${name}.webp`))).then(([g, s, b]) => {
      const gl = this.gl, top = texture(gl, g), side = texture(gl, s, { repeat: true });
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      const aniso = gl.getExtension("EXT_texture_filter_anisotropic");
      if (aniso) { gl.bindTexture(gl.TEXTURE_2D, top); gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, 4); }
      const back = texture(gl, b, { mip: false });
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.MIRRORED_REPEAT);
      return { top, side, back };
    }).catch((err) => { delete this.regions[name]; throw err; }));
  }

  // Brings on a creature. Resolves false when another was asked for meanwhile.
  async show(key, mode = "still") {
    const turn = (this.turn = (this.turn || 0) + 1);
    const name = REGIONS[CAST[key].region];
    const [reg, models] = await Promise.all([this.region(name), this.load(castModels(key)), this.ready]);
    if (turn !== this.turn) return false;
    this.enter(name, reg, models, FOE_K);
    this.stage = new Stage(key, models, this.layout, (k, at, o) => this.effect(k, at, o || {}));
    this.open(mode === "show" ? showHome(key) : HOME);
    if (mode === "show") this.stage.showcase();
    return true;
  }

  // Brings on a tower. Another level of the tower on stage takes its place.
  async showKeep(kind, level, mode = "still") {
    const turn = (this.turn = (this.turn || 0) + 1);
    const name = KEEP_LAND, cast = castOf(kind, level), need = keepModels(kind, level);
    const same = this.stage instanceof KeepStage && this.stage.kind === kind;
    const [reg, models] = await Promise.all([this.region(name), this.load(mode === "show" ? [...need, ...cast] : need), this.ready]);
    if (turn !== this.turn) return false;
    if (same) {
      // keep what this family has used, within reason
      if (this.skin.gpu.size > 24) this.skin.evict(new Set([...Object.values(models), ...this.stage.figures.map((f) => f.m)]));
      for (const m of Object.values(models)) this.skin.upload(m);
      this.stage.change(level, models);
      if (this.stage.mode !== mode) this.setMode(mode);
    } else {
      this.enter(name, reg, models, TOWER_SCALE);
      this.stage = new KeepStage(kind, level, models, this.layout, this.host, (n, vol) => this.sound(n, vol));
      this.open(keepHome(kind, mode, this.tall()));
      if (mode === "show") this.stage.showcase();
    }
    this.muster(mode === "show" ? 0 : 700);
    return true;
  }
  // Fetches the cast of a tower's showcase ahead of time, and its next level.
  muster(wait = 0) {
    const st = this.stage;
    if (!(st instanceof KeepStage)) return;
    if (wait > 0) { clearTimeout(this.soon); this.soon = setTimeout(() => { if (this.stage === st && this.turn >= 0) this.muster(); }, wait); return; }
    const next = st.level < 2 ? [st.level + 1] : st.level === 2 ? [3, 4] : [];
    this.load(castOf(st.kind, st.level)).then((ms) => { if (this.stage === st) Object.assign(st.models, ms); }).catch((err) => { console.warn(err.message); if (this.stage === st && st.mode === "show" && !st.ready()) this.setMode("still"); });
    for (const l of next) loadModel(keepModels(st.kind, l)[0]).catch(() => {});
  }
  load(keys) { return Promise.all(keys.map((k) => loadModel(k).then((m) => [k, m]))).then(Object.fromEntries); }
  enter(name, reg, models, k) {
    this.skin.evict(new Set(Object.values(models)));
    for (const m of Object.values(models)) this.skin.upload(m);
    this.reg = reg; this.look = LOOKS[name];
    this.sun = norm(this.look.sun);
    const lv = lookAt(this.sun.map((v) => v * 12), [0, 0.5, 0]);
    this.lightVP = mul4(ortho(5.6, 2, 24), lv.m);
    const H = this.host;
    H.reset(); H.k = k; H.towers = new Map(); H.onSound = H.setShake = null;
    this.charge = 0;
  }
  open(home) {
    this.orbit.home = home;
    this.orbit.reset(); this.orbit.step(0, true);
    this.motes = Array.from({ length: this.low ? 24 : 44 }, () => ({ x: rand(-4, 4), y: rand(0, 3.5), z: rand(-4, 4), p: rand(0, 6.28), s: rand(0.6, 1.4) }));
    this.cam = null;
  }

  tall() { const I = this.inset, c = this.canvas.parentElement || this.canvas; return c.clientWidth - I.l - I.r < (c.clientHeight - I.t - I.b) * 0.95; }

  setMode(mode) {
    const st = this.stage;
    if (!st || mode === st.mode) return;
    const keep = st instanceof KeepStage;
    this.orbit.reset(keep ? keepHome(st.kind, mode, this.tall()) : mode === "show" ? showHome(st.key) : HOME);
    if (mode === "show") { st.showcase(); if (keep) this.muster(); } else st.hold();
  }

  // ---------- effects of the monster showcase ----------
  sound(n, vol = 0.5) { this.onSound?.(n, vol); }
  dust(x, y, n, r, o = {}) {
    const H = this.host;
    for (let i = Math.max(2, H.many(n, x, y)); i > 0; i--) H.puff(x + rand(-0.3, 0.3) * r, y + rand(-0.3, 0.3) * r, 5, { sp: r * 1.2 + 18, size: rand(11, 18) * (0.7 + r / 90), col: this.look.dust, a: 0.6, life: rand(0.6, 1.0), ...o });
  }

  effect(kind, at, o) {
    const H = this.host, k = H.k;
    if (kind === "clear") { H.reset(); this.charge = 0; return; }
    const key = this.stage.key, heavy = this.stage.foe.size > 1.35;
    const x = at[0] * k, h = at[1] * k, y = at[2] * k, GOLDEN = [1, 0.85, 0.5];
    switch (kind) {
      case "spawn": {
        const r = o.r * k;
        H.ring(x, y, GOLDEN, r * 3.2, 0.6, 0.8);
        for (let i = H.many(14, x, y); i > 0; i--) H.twinkle(x + rand(-r, r), y + rand(-r, r), h + rand(0, r * 1.6), GOLDEN, rand(6, 11), rand(0.5, 0.9), rand(18, 44));
        break;
      }
      case "slash":
        H.stroke(x, y, h, o.yaw ?? 0, o.size * k * 1.6, o.foe ? [1, 0.5, 0.38] : [1, 1, 1]);
        this.sound(o.foe ? (heavy ? "smash" : "claw") : "sword", 0.45);
        break;
      case "hit": {
        const s = (o.big ? 24 : 18) * (0.7 + o.size * 0.3);
        H.burst(x, y, h, [1, 0.88, 0.6], s, 0.18);
        H.glow(x, y, h, [1, 0.8, 0.5], 36, 0.18, 0.6);
        H.sparks(o.big ? 10 : 6, x, y, h, GOLDEN, 110, 6);
        if (o.big) {
          if (key === "dragon") H.band(x, y, h, BOLT.trail, 6, 30, 0.28, { a: 0.6 });
          else if (key === "skeleton") H.bits(2, "bone", x, y, h, 10);
          this.sound(key === "knight" || key === "ram" ? "clank" : key === "dragon" ? "bolt_hit" : "arrow_hit", 0.5);
        }
        break;
      }
      case "block": H.icon("p-guard", x, y, h + 30, 16); H.band(x, y, h, [1, 0.95, 0.75], 8, 30, 0.25); this.sound("block"); break;
      case "loose": H.glow(x, y, h, [1, 0.9, 0.6], key === "dragon" ? 34 : 18, 0.12, 0.6); this.sound(key === "dragon" ? "ballista" : "bow", 0.45); break;
      case "death":
        if (o.who === "foe") {
          this.sound(deathSound(key), 0.55);
          if (key === "skeleton") H.bits(6, "bone", x, y, h, 12);
          if (key === "ram") { H.explode(x, y, 1.1); H.bits(12, "plank", x, y, h, 16, { sp: 1.2, life: 1.3 }); }
        } else this.sound("fallen", 0.35);
        break;
      case "dust":
        this.dust(x, y, o.n, o.r * k);
        if (o.n > 12) {
          H.ring(x, y, this.look.dust, o.r * k * 3.2, 0.5, 0.6);
          H.wave(x, y, this.look.dust, o.r * k * 1.4, 0.45, 18, 0.4);
          H.mark("fx-cracks", x, y, o.r * k * 1.8, 2.4, 0.5, [0.25, 0.18, 0.12]);
          H.bits(o.n * 0.6, "chip", x, y, 8, 7, { sp: 1.2 }); H.bits(3, "rock", x, y, 8, 9);
          if (o.smash) for (let i = 0; i < 4; i++) { const a = (i / 4) * 6.28 + rand(0, 0.8), d = o.r * k * 0.5; H.stick("crag", x + Math.cos(a) * d, y + Math.sin(a) * d, 0, rand(16, 24), 0.9, { delay: i * 0.03 }); }
          this.sound("quake", 0.35);
        }
        break;
      case "splinters":
        for (let i = H.many(o.n, x, y); i > 0; i--) {
          const wood = i % 3;
          Object.assign(H.debris(wood ? "plank" : "block", x, y, h, wood ? 13 : 7, { life: 1.3 }), { vx: rand(-120, -25), vy: rand(-70, 70), vh: rand(60, 170) });
        }
        H.burst(x, y, h, [1, 0.85, 0.6], 60, 0.25);
        H.band(x, y, h, [1, 0.85, 0.6], 10, 50, 0.3, { d: [-1, 0, 0], a: 0.6 });
        this.sound("ram", 0.55);
        break;
      case "spell":
        H.glow(x, y, h, o.col, o.big ? 64 : 42, 0.35);
        H.add({ s: "fx-swirl", x, y, h, life: 0.4, size: o.big ? 36 : 22, grow: 1.5, col: o.col, add: 1, vr: 8, a: 0.8 });
        H.sparks(o.big ? 14 : 8, x, y, h, o.col, 90, 7);
        H.band(x, y, h, o.col, 6, o.big ? 34 : 22, 0.32);
        if (o.big) H.bits(5, "gem", x, y, h, 5, { col: o.col, glow: 1, life: 0.7 });
        H.light(x, y, 110, 1, o.col, 0.4, h);
        this.sound(o.big ? "magic_hit" : "magic", 0.4);
        break;
      case "sigil": {
        const r = o.r * k;
        H.decal("fx-sigil", x, y, r * 2, o.col, 1.1, 0.7); H.ring(x, y, o.col, r * 2.8, 0.6, 0.6);
        H.pillar(x, y, o.col, r * 1.1, 0.8); H.wave(x, y, o.col, r * 1.2, 0.6, 16, 0.4);
        for (let i = H.many(16, x, y); i > 0; i--) { const a = rand(0, 6.28), d = rand(0.2, 1) * r; H.add({ s: "fx-glow", x: x + Math.cos(a) * d, y: y + Math.sin(a) * d, h: 2, vh: rand(26, 70), life: rand(0.6, 1.1), size: 7, grow: 0.2, col: o.col, add: 1 }); }
        H.light(x, y, 130, 0.7, o.col, 1, 22);
        this.sound(key === "necro" ? "raise" : "heal", 0.45);
        break;
      }
      case "mend": for (let i = 0; i < 3; i++) H.after(i * 0.15, () => H.icon("p-heal", x + rand(-18, 18), y + rand(-12, 12), h + rand(0, 22), 11)); break;
      case "inhale": this.sound("inhale", 0.4); this.charge = o.len; break;
    }
  }

  // ---------- frame ----------
  resize() {
    const w = this.canvas.clientWidth || 1, h = this.canvas.clientHeight || 1;
    const dpr = Math.min(devicePixelRatio || 1, this.low ? 1.5 : 2) * this.scale;
    const cw = Math.max(1, Math.round(w * dpr)), ch = Math.max(1, Math.round(h * dpr));
    if (this.canvas.width !== cw || this.canvas.height !== ch) { this.canvas.width = cw; this.canvas.height = ch; }
    this.W = w; this.H = h;
  }

  frame(dt) {
    const st = this.stage;
    if (!st) return;
    // trade sharpness for smoothness on slow devices
    if (dt > 0 && !this.fixed) {
      this.slow = clamp(this.slow + (dt > 0.026 ? dt : -dt * 0.5), 0, 3);
      if (this.slow > 2 && this.scale > 0.7) { this.scale -= 0.15; this.slow = 0; }
    }
    this.resize();
    this.orbit.step(dt, this.calm);
    st.step(dt);
    this.update(dt);
    this.draw(dt);
  }

  update(dt) {
    const st = this.stage, H = this.host, k = H.k;
    if (st instanceof KeepStage) return;
    const chance = (r) => Math.random() < r * dt * (this.low ? 0.6 : 1);
    const b = st.breath;
    if (b && b.from && !b.beam) {
      this.sound("breath", 0.55);
      const B = (b.beam = { type: "breath", x2: b.to[0] * k, h2: b.to[1] * k, y2: b.to[2] * k, age: b.t, life: b.len, emit: 0, wide: 26 });
      B.follow = (B) => { B.x = b.from[0] * k; B.h = b.from[1] * k; B.y = b.from[2] * k; };
      B.follow(B);
      H.beams.push(B);
      H.mark("fx-scorch", B.x2 - 20, B.y2, 110, 6, 0.5);
    }
    if (b?.beam && b.t > 0.25) {
      const B = b.beam;
      if (chance(8)) H.fireball(lerp(B.x, B.x2, rand(0.5, 1)), lerp(B.y, B.y2, rand(0.6, 1)) + rand(-10, 10), lerp(B.h, B.h2, 0.8) + rand(-6, 10), rand(9, 15), 0.4, [1, 0.5, 0.12], { vx: 40, a: 0.7 });
      if (chance(16)) H.flame(B.x2 - rand(0, 60), B.y2 + rand(-30, 30), 0, rand(16, 28), 0.6);
    }
    if (this.charge > 0) {
      this.charge -= dt;
      if (chance(30)) { const m = st.foe.point("mouth"); H.gather(1.5, m[0] * k, m[2] * k, m[1] * k, [1, 0.55, 0.2], 42, 0.37, 8); }
    }
    const T = st.gate;
    if (T && T.burn > 0) {
      const x = (T.x - 0.4 * st.k) * k;
      if (chance(24 * T.burn + 4)) H.flame(x + rand(-4, 9), T.z * k + rand(-36, 36) * st.k, rand(4, 64) * st.k, rand(14, 26), 0.6);
      if (chance(6)) H.puff(x, T.z * k + rand(-22, 22), 76 * st.k, { col: [0.25, 0.22, 0.22], life: 1.6, size: 22, a: 0.5, sp: 12, vh: 26 });
      if (chance(8)) H.ember(x, T.z * k + rand(-30, 30), rand(20, 60));
    }
    const f = st.foe, C = st.cast;
    if (f.shown && !f.dead) {
      if (C.col && C.act === "bolt" && chance(8)) H.mote(f.x * k + rand(-22, 22), f.z * k + rand(-22, 22), rand(4, 44), C.col, 6);
      if (C.act === "burn" && chance(6)) { const m = f.point("mouth"); H.ember(m[0] * k, m[2] * k, m[1] * k); }
    }
    for (const g of st.figures) if (g.dead && g.dis > 0 && chance(30)) H.add({ s: "fx-glow", x: (g.x + rand(-0.5, 0.5) * g.size) * k, y: (g.z + rand(-0.5, 0.5) * g.size) * k, h: rand(2, 18), vh: rand(22, 52), life: 0.8, size: 5, grow: 0.2, col: g.edge === 1 ? [0.75, 0.4, 1] : [1, 0.6, 0.25], add: 1 });
    for (const s of st.shots) H.stepShot(this.shot(s), dt);
    H.step(dt);
  }

  // A shot of the monster showcase as the battlefield's effects draw it.
  shot(s) {
    const k = this.host.k;
    const m = (s.m ||= { S: s.kind === "arrow" ? ARROW : s.big ? BOLT : spell(s.col), kind: s.kind === "arrow" ? 0 : s.big ? 3 : 2, level: 1, sx: s.from[0] * k, h0: s.from[1] * k, sy: s.from[2] * k, dur: s.len, spin: rand(0, 6), bend: s.kind === "arrow" ? rand(-5, 5) : 0 });
    m.t = s.t; m.tx = s.to[0] * k; m.h1 = s.to[1] * k; m.ty = s.to[2] * k;
    return m;
  }

  camera(dt) {
    const st = this.stage, F = st.focus(this.calm, this.orbit.home.yaw), I = this.inset;
    const W = this.W, H = this.H;
    // frame the subject in the part of the view the panels leave free
    const fw = Math.max(100, W - I.l - I.r), fh = Math.max(100, H - I.t - I.b);
    const ox = ((I.l + fw / 2) / W) * 2 - 1, oy = 1 - ((I.t + fh / 2) / H) * 2;
    const fit = Math.min(fw, fh) / H;
    // upright views may crop a little at the sides
    let want = (F.r / (Math.tan(FOV / 2) * fit)) * (fw < fh ? (st.mode === "show" ? 0.8 : 0.85) : 1);
    // a focus may ask for room across as well as up
    if (F.w) want = (Math.max(F.r / fh, (F.w * (fw < fh ? 0.95 : 1)) / fw) * H) / Math.tan(FOV / 2);
    if (!this.cam) this.cam = { at: [...F.at], d: want, ox, oy };
    const k = this.calm ? 1 : 1 - Math.exp(-dt * (st.mode === "show" ? 2.2 : 6)), k2 = this.calm ? 1 : 1 - Math.exp(-dt * 10);
    for (let i = 0; i < 3; i++) this.cam.at[i] = lerp(this.cam.at[i], F.at[i], k);
    this.cam.d = lerp(this.cam.d, want, k);
    this.cam.ox = lerp(this.cam.ox, ox, k2); this.cam.oy = lerp(this.cam.oy, oy, k2);
    const d = this.cam.d * this.orbit.zoom, dir = this.orbit.dir();
    const at = [...this.cam.at];
    if (st.quake > 0 && !this.calm && !this.still) { const q = st.quake * st.quake * 0.08; at[0] += Math.sin(st.time * 60) * q; at[1] += Math.sin(st.time * 47) * q; }
    const eye = at.map((v, i) => v + dir[i] * d);
    const V = lookAt(eye, at);
    this.view = V; this.eye = eye;
    this.vp = mul4(persp(FOV, W / H, Math.max(0.1, d * 0.05), d + 30, this.cam.ox, this.cam.oy), V.m);
  }

  // Scenery between the eye and the subject turns to gauze.
  occlude(dt) {
    const st = this.stage, f = st.subject || st.foe, e = this.eye, m = f.shown !== false ? f.mid : this.cam.at;
    const dx = m[0] - e[0], dy = m[1] - e[1], dz = m[2] - e[2], L = Math.hypot(dx, dz) || 1;
    for (const p of [st.gate, st.tower, ...st.props]) {
      if (!p) continue;
      const t = ((p.x - e[0]) * dx + (p.z - e[2]) * dz) / (L * L);
      let hide = false;
      if (t > -0.1 && t < 1.05) {
        const off = Math.abs((p.x - e[0]) * dz - (p.z - e[2]) * dx) / L, y = e[1] + dy * t;
        const rad = Math.max(p.half, p.front) * (p === st.gate ? 0.8 : 0.85) + f.size * 0.25;
        hide = off < rad && y < p.top && t * L < L - 0.2;
      }
      p.cover = lerp(p.cover, hide ? 0.3 : 1, 1 - Math.exp(-dt * 8));
      if (p.cover > 0.995) p.cover = 1;
    }
  }

  draw(dt) {
    const gl = this.gl, st = this.stage, look = this.look, H = this.host, k = H.k, keep = st instanceof KeepStage;
    this.camera(dt);
    this.occlude(dt);
    H.look(this.vp, this.eye, this.view, this.H / 2 / Math.tan(FOV / 2));
    const figs = st.figures, keeps = keep ? st.keeps : [];
    // on slow phones the crowd of a tower's showcase is drawn a step coarser
    const lod = keep && this.low && this.scale < 1 ? 1 : 0;
    const put = (f, extra) => this.skin.place(f.m, Object.assign({ x: f.x, y: f.y, z: f.z, s: f.s, yaw: f.yaw, lean: f.lean, roll: f.roll, dis: f.dis, flash: f.flash * 0.4, edge: f.edge, tint: f.tint, lod }, f.held ? f.pose : f.actor.pose(), extra));
    const props = [st.gate, st.tower, ...st.props].filter(Boolean);
    const scenery = (p, cover) => put(p, { cover, lod: 0, tint: p.burn > 0 ? [0.3, 0.2, 0.18, 0.35 * Math.min(1, p.burn * 2)] : p.tint });
    const cast = () => { for (const f of figs) put(f); for (const t of keeps) H.placeKeep(t, this.stand); };
    for (const p of props) scenery(p, 1);
    cast();

    // shadows
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.smFb);
    gl.viewport(0, 0, this.sm, this.sm);
    gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT);
    this.skin.draw(this.skin.depth, (u) => gl.uniformMatrix4fv(u.uVP, false, this.lightVP), false, false, { lighter: this.low ? 1 : 0 });
    for (const p of props) if (p.cover >= 1) scenery(p, 1);
    cast();
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT | gl.STENCIL_BUFFER_BIT);

    // backdrop, drifting a little against the orbit
    const asp = this.W / this.H, cover = Math.max(asp / (16 / 9), 1) * 1.25;
    const sy = 0.5 / cover, sx = (sy * asp) / (16 / 9);
    gl.useProgram(this.back.p); gl.disable(gl.DEPTH_TEST); gl.disable(gl.BLEND);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.reg.back); gl.uniform1i(this.back.u.uTex, 0);
    gl.uniform4f(this.back.u.uMap, sx, sy, 0.5 - this.orbit.yaw * 0.12, 0.5 + clamp((this.orbit.pitch - 0.3) * 0.12, sy - 0.5, 0.5 - sy));
    gl.uniform3fv(this.back.u.uHaze, look.haze); gl.uniform1f(this.back.u.uAsp, asp);
    gl.drawArrays(gl.TRIANGLES, 0, 3);

    // lamps
    const lamps = [];
    if (st.breath?.from) { const b = st.breath, fl = 0.85 + Math.sin(st.time * 40) * 0.15; lamps.push({ p: b.to, r: 4.5, col: [1.0 * fl, 0.45 * fl, 0.12 * fl] }, { p: b.from, r: 3, col: [0.9, 0.45, 0.15] }); }
    else if (st.gate?.burn > 0) lamps.push({ p: [st.gate.x - 1, 0.9, st.gate.z], r: 3.5, col: [0.9 * st.gate.burn, 0.4 * st.gate.burn, 0.1] });
    if (!keep) for (const s of st.shots) if (s.kind === "bolt") lamps.push({ p: shotAt(s), r: 2.2, col: s.col.map((c) => c * 0.8) });
    for (let i = H.lights.length - 1; i >= 0 && lamps.length < 3; i--) {
      const l = H.lights[i], a = (1 - l.age / l.life) * Math.min(1, l.i) * (look.snow ? 0.55 : 0.85);
      lamps.push({ p: [l.x / k, (l.h ?? 30) / k, l.y / k], r: (l.r / k) * 1.1, col: l.col.map((c) => c * a) });
    }
    for (const s of H.shots) if (s.S.halo && !s.extra) { const p = H.shotPos(s, s.t); lamps.push({ p: [p.x / k, p.h / k, p.y / k], r: 1.8, col: s.S.trail.map((c) => c * 0.6) }); }
    for (const z of H.zones) lamps.push({ p: [z.x / k, 0.4, z.y / k], r: (z.r / k) * 2.4, col: (z.kind === 1 ? [0.8, 0.4, 0.12] : [0.3, 0.7, 0.15]).map((c) => c * Math.min(1, z.t)) });
    for (const t of keeps) if (t.lv.col && !t.keep.busy) lamps.push({ p: [t.x / k, (t.top / k) * 0.6, t.y / k], r: 2.6, col: t.lv.col.map((c) => c * (0.3 + t.kick * 0.3)) });
    const LP = new Float32Array(12), LC = new Float32Array(9);
    lamps.slice(0, 3).forEach((l, i) => { LP.set([...l.p, l.r], i * 4); LC.set(l.col, i * 3); });
    const common = (u) => {
      gl.uniformMatrix4fv(u.uVP, false, this.vp);
      gl.uniformMatrix4fv(u.uLightVP, false, this.lightVP);
      gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, this.smTex); gl.uniform1i(u.uShadow, 2);
      gl.activeTexture(gl.TEXTURE0);
      gl.uniform1f(u.uTexel, 1 / this.sm);
      gl.uniform3fv(u.uSun, this.sun); gl.uniform3fv(u.uKey, look.key); gl.uniform3fv(u.uEye, this.eye);
      gl.uniform4fv(u.uLamp, LP); gl.uniform3fv(u.uLampCol, LC);
    };

    // ground
    const u = this.land.u;
    gl.useProgram(this.land.p); gl.enable(gl.DEPTH_TEST);
    common(u);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.reg.top); gl.uniform1i(u.uTop, 0);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, this.reg.side); gl.uniform1i(u.uSide, 1);
    gl.uniform3fv(u.uShade, look.shade);
    const B = new Float32Array(32);
    const blobs = keep ? st.blobs() : figs.map((f) => [f.x, f.z, clamp(Math.max(f.half, (f.front + f.back) / 2) * 1.1, 0.4, 2), 0.45 * (1 - f.dis) * (f.flies ? 0.6 : 1)]);
    if (st.tower) blobs.push([st.tower.x, st.tower.z, 1.0, 0.4]);
    blobs.slice(0, 8).forEach((b, i) => B.set(b, i * 4));
    gl.uniform4fv(u.uBlob, B);
    // the top of the tile is marked, so that marks on the ground stop at its edge
    gl.enable(gl.STENCIL_TEST); gl.stencilFunc(gl.ALWAYS, 1, 0xff); gl.stencilOp(gl.KEEP, gl.KEEP, gl.REPLACE);
    gl.bindVertexArray(this.landVao);
    gl.drawElements(gl.TRIANGLES, this.topN, gl.UNSIGNED_SHORT, 0);
    gl.disable(gl.STENCIL_TEST);
    gl.drawElements(gl.TRIANGLES, this.landN - this.topN, gl.UNSIGNED_SHORT, this.topN * 2);
    gl.bindVertexArray(null);

    H.begin();
    if (keep) st.draw(); else this.drawFx();
    H.fill();
    this.drawMotes();
    if (this.clip) gl.enable(gl.STENCIL_TEST); gl.stencilFunc(gl.EQUAL, 1, 0xff); gl.stencilOp(gl.KEEP, gl.KEEP, gl.KEEP);
    H.under.flush();
    gl.disable(gl.STENCIL_TEST);

    const V = this.view, back = norm([V.r[0] * 0.85 + V.f[0] * 0.4, 0.45, V.r[2] * 0.85 + V.f[2] * 0.4]);
    const lit = (u) => { common(u); gl.uniform3fv(u.uBack, back); gl.uniform3fv(u.uAmb, look.amb); };
    this.skin.draw(this.skin.prog, lit);
    const glass = props.filter((p) => p.cover < 1);
    if (glass.length) { for (const p of glass) scenery(p, p.cover); this.skin.drawGlass(lit); }
    const env = { vp: H.cam.vp, sun: this.sun, eye: H.cam.eye, key: look.key, amb: look.amb };
    H.solids.draw(env);
    H.aloft.flush();
    H.solids.draw(env, true);
    this.drawBars(figs);
  }

  // What the monster showcase shows in this frame alone.
  drawFx() {
    const st = this.stage, T = st.time, f = st.foe, C = st.cast, H = this.host, k = H.k;
    if (C.col && C.act === "bolt" && f.shown && !f.dead) {
      const [r, g, b] = C.col;
      H.flat("fx-glow", f.x * k, f.z * k, 2.2 * k, H.style(r, g, b, 0.35, 1));
      H.flat("fx-sigil", f.x * k, f.z * k, 1.5 * k, H.style(r, g, b, 0.45, 1), T * 0.6);
    }
    this.torches();
    for (const s of st.shots) H.drawShot(this.shot(s));
  }
  torches() {
    const st = this.stage, T = st.time, H = this.host, k = H.k;
    if (st.gate && st.gate.cover > 0.6) for (const n of ["torch0", "torch1"]) if (st.gate.m.points[n]) {
      const p = st.gate.point(n), fl = 0.85 + Math.sin(T * 13 + p[2] * 3) * 0.1 + Math.sin(T * 7.3 + p[2]) * 0.08;
      H.halo(p[0] * k, p[2] * k, p[1] * k, 0.9 * fl * k, [1, 0.55, 0.2], 0.5);
    }
  }

  drawMotes() {
    const st = this.stage, T = st.time, H = this.host, k = H.k, L = this.look;
    if (this.calm) return;
    for (const m of this.motes) {
      if (L.snow) { const y = 3.6 - ((m.y + T * 0.5 * m.s) % 3.6), s = 0.035 * m.s * k; H.air("fx-dot", (m.x + Math.sin(T + m.p) * 0.2) * k, m.z * k, y * k, s, s, H.style(1, 1, 1, 0.8 * Math.min(1, y * 3, (3.6 - y) * 3), 0.2)); }
      else if (st.cast.region === 1) { const y = 3.4 - ((m.y + T * 0.35 * m.s) % 3.4); H.solids.tumble("leaf", (m.x + Math.sin(T * 0.8 + m.p) * 0.4) * k, y * k, m.z * k, 0.1 * m.s * k * Math.min(1, y * 2, (3.4 - y) * 2), T * 2 + m.p, m.p, L.mote); }
      else H.halo((m.x + Math.sin(T * 0.3 + m.p) * 0.5) * k, m.z * k, (0.3 + (m.y % 2.4) + Math.sin(T * 0.5 + m.p) * 0.2) * k, 0.09 * m.s * k, L.mote, 0.35 + 0.35 * Math.sin(T * 1.5 + m.p));
    }
  }

  // Health over the fighters.
  drawBars(figs) {
    const st = this.stage, H = this.host, k = H.k;
    if (st.mode !== "show") return;
    const s = H.S["fx-white"], u = (s.u0 + s.u1) / 2, v = (s.v0 + s.v1) / 2, dot = { u0: u, u1: u, v0: v, v1: v };
    const { r, u: up } = this.view, B = H.aloft;
    B.space(H.cam.vp, false);
    for (const g of figs) {
      if (g.dead || g.hp >= 0.999) continue;
      const boss = g === st.foe && st.cast.act === "burn";
      const w = clamp(g.size * 0.6, 0.55, 1.6) * k, h = (boss ? 0.1 : g.size < 0.9 ? 0.055 : 0.07) * k;
      const X = g.x * k, Y = (g.y + g.top + 0.25) * k, Z = g.z * k;
      const seg = (k0, k1, hh, c, a = 1) => {
        const o = ((k0 + k1) / 2 - 0.5) * w, hw = ((k1 - k0) / 2) * w;
        B.span(X + r[0] * o, Y + r[1] * o, Z + r[2] * o, r[0] * hw, r[1] * hw, r[2] * hw, up[0] * hh, up[1] * hh, up[2] * hh, dot, H.style(c[0], c[1], c[2], a));
      };
      seg(-0.03, 1.03, h * 0.8, [0.13, 0.08, 0.05], 0.9);
      seg(0, 1, h * 0.5, [0.3, 0.1, 0.08]);
      seg(0, g.hp, h * 0.5, g.ally ? [0.4, 0.85, 0.35] : [0.93, 0.3, 0.18]);
    }
    B.flush();
  }

  dispose() { this.turn = -1; clearTimeout(this.soon); this.gl.getExtension("WEBGL_lose_context")?.loseContext(); }
}
