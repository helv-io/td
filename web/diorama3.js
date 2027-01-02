// Draws the compendium's diorama: a tile of painted country on which one
// creature stands or plays out its showcase. show3.js directs the scene.
import { Skinner, SHADOW_GLSL, compile, loadModel } from "./foes3.js";
import { texture } from "./gl2d.js";
import { loadAtlas, loadImage } from "./art3.js";
import { deathSound } from "./sound3.js";
import { Stage, Orbit, HOME, showHome, CAST, REGIONS, castModels, shotAt } from "./show3.js";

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
uniform vec4 uBlob[4];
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
    for(int i=0;i<4;i++){ if(uBlob[i].z>0.0){ float d=length(vW.xz-uBlob[i].xy)/uBlob[i].z; ao*=1.0-uBlob[i].w*(1.0-smoothstep(0.2,1.0,d)); } }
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

const FX_VS = `#version 300 es
layout(location=0) in vec3 aPos; layout(location=1) in vec2 aUv; layout(location=2) in vec4 aCol; layout(location=3) in float aAdd;
uniform mat4 uVP;
out vec2 vUv; out vec4 vCol; out float vAdd;
void main(){ vUv=aUv; vCol=aCol; vAdd=aAdd; gl_Position=uVP*vec4(aPos,1.0); }`;
const FX_FS = `#version 300 es
precision mediump float;
uniform sampler2D uTex;
in vec2 vUv; in vec4 vCol; in float vAdd;
out vec4 o;
void main(){ vec4 t=texture(uTex,vUv); o=vec4(t.rgb*vCol.rgb*vCol.a,t.a*vCol.a*(1.0-vAdd)); }`;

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
  return { v: new Float32Array(V), i: new Uint16Array(I) };
}

// ---------------------------------------------------------------- effects
const FX_KEYS = ["fx-glow", "fx-dot", "fx-ring", "fx-star", "fx-smoke0", "fx-smoke1", "fx-smoke2", "fx-burst", "fx-slash", "fx-sigil", "fx-fire", "fx-blast", "fx-breath",
  "fx-arrow", "fx-bolt", "fx-streak", "fx-orb", "fx-swirl", "fx-white", "fx-rock", "fx-leaf", "fx-scorch", "p-plank", "p-heal", "p-guard", "p-star"];

// The few effect sprites the diorama uses, gathered on a small sheet.
function fxSheet(atlas) {
  const S = 1024, c = document.createElement("canvas");
  c.width = c.height = S;
  const g = c.getContext("2d"), out = {};
  const list = FX_KEYS.filter((k) => atlas.sprites[k]).map((k) => { const s = atlas.sprites[k], f = Math.min(1, 200 / Math.max(s.w, s.h)); return { k, s, w: Math.ceil(s.w * f), h: Math.ceil(s.h * f) }; }).sort((a, b) => b.h - a.h);
  let x = 2, y = 2, row = 0;
  for (const { k, s, w, h } of list) {
    if (x + w + 2 > S) { x = 2; y += row + 4; row = 0; }
    g.drawImage(atlas.image, s.x, s.y, s.w, s.h, x, y, w, h);
    out[k] = { u0: x / S, v0: y / S, u1: (x + w) / S, v1: (y + h) / S, asp: h / w };
    x += w + 4; row = Math.max(row, h);
  }
  return { c, S: out };
}

const MAXQ = 1500, STRIDE = 10;

let layoutP = null;
const loadLayout = () => (layoutP ||= fetch("/assets/v3/dio/dio.json").then((r) => r.json()).catch((err) => { layoutP = null; throw err; }));

export class Diorama {
  constructor(canvas, { low = false } = {}) {
    this.canvas = canvas;
    const gl = canvas.getContext("webgl2", { antialias: true, alpha: false, powerPreference: "high-performance" });
    if (!gl) throw new Error("WebGL2 unavailable");
    this.gl = gl; this.low = low;
    this.calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
    this.skin = new Skinner(gl, true);
    this.back = compile(gl, BACK_VS, BACK_FS);
    this.land = compile(gl, LAND_VS, LAND_FS);
    this.fxp = compile(gl, FX_VS, FX_FS);
    this.orbit = new Orbit();
    this.parts = []; this.decals = []; this.lamps = [];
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

    // effect batch
    this.fxData = new Float32Array(MAXQ * 4 * STRIDE); this.nq = 0;
    this.fxVao = gl.createVertexArray(); gl.bindVertexArray(this.fxVao);
    this.fxBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, this.fxBuf);
    gl.bufferData(gl.ARRAY_BUFFER, this.fxData.byteLength, gl.DYNAMIC_DRAW);
    [[3, 0], [2, 3], [4, 5], [1, 9]].forEach(([n, o], i) => { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, gl.FLOAT, false, STRIDE * 4, o * 4); });
    const idx = new Uint16Array(MAXQ * 6);
    for (let i = 0; i < MAXQ; i++) idx.set([i * 4, i * 4 + 1, i * 4 + 2, i * 4, i * 4 + 2, i * 4 + 3], i * 6);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
    gl.bindVertexArray(null);

    this.ready = Promise.all([loadLayout(), loadAtlas()]).then(([layout, atlas]) => {
      this.layout = layout;
      const { c, S } = fxSheet(atlas);
      this.S = S; this.fxTex = texture(gl, c);
      const M = landMesh(layout.half);
      this.landVao = gl.createVertexArray(); gl.bindVertexArray(this.landVao);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, M.v, gl.STATIC_DRAW);
      for (let i = 0; i < 3; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 3, gl.FLOAT, false, 36, i * 12); }
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, M.i, gl.STATIC_DRAW);
      gl.bindVertexArray(null);
      this.landN = M.i.length;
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
  async show(key, mode = "inspect") {
    const turn = (this.turn = (this.turn || 0) + 1);
    const name = REGIONS[CAST[key].region];
    const [reg, list] = await Promise.all([this.region(name), Promise.all(castModels(key).map((k) => loadModel(k).then((m) => [k, m]))), this.ready]);
    if (turn !== this.turn) return false;
    const models = Object.fromEntries(list);
    this.skin.evict(new Set(Object.values(models)));
    for (const m of Object.values(models)) this.skin.upload(m);
    this.reg = reg; this.look = LOOKS[name];
    this.sun = norm(this.look.sun);
    const lv = lookAt(this.sun.map((v) => v * 12), [0, 0.5, 0]);
    this.lightVP = mul4(ortho(5.6, 2, 24), lv.m);
    this.stage = new Stage(key, models, this.layout, (k, at, o) => this.effect(k, at, o || {}));
    this.orbit.home = mode === "show" ? showHome(key) : HOME;
    this.orbit.reset(); this.orbit.step(0, true);
    if (mode === "show") this.stage.showcase();
    this.motes = Array.from({ length: this.low ? 24 : 44 }, () => ({ x: rand(-4, 4), y: rand(0, 3.5), z: rand(-4, 4), p: rand(0, 6.28), s: rand(0.6, 1.4) }));
    this.cam = null;
    return true;
  }

  setMode(mode, clip = "idle") {
    const st = this.stage;
    if (!st) return;
    if (mode !== st.mode) this.orbit.reset(mode === "show" ? showHome(st.key) : HOME);
    if (mode === "show") st.showcase(); else st.inspect(clip);
  }

  // ---------- effects ----------
  add(p) {
    if (this.parts.length > (this.low ? 220 : 500)) return;
    this.parts.push(Object.assign({ v: [0, 0, 0], age: 0, life: 0.6, size: 0.2, grow: 1, col: [1, 1, 1], a: 1, add: 1, g: 0, drag: 0, rot: 0, vr: 0 }, p));
  }
  burst(at, col, n, sp = 2, size = 0.12, life = 0.5) {
    for (let i = 0; i < n; i++) {
      const d = norm([rand(-1, 1), rand(-0.4, 1), rand(-1, 1)]), v = sp * rand(0.4, 1);
      this.add({ s: "fx-glow", p: [...at], v: d.map((x) => x * v), g: 4, life: life * rand(0.6, 1.2), size: size * rand(0.7, 1.3), grow: 0.2, col });
    }
  }
  puff(at, o = {}) {
    const a = rand(0, 6.28), v = (o.sp ?? 0.8) * rand(0.4, 1);
    this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), p: [at[0] + Math.cos(a) * 0.1, at[1] + 0.1, at[2] + Math.sin(a) * 0.1], v: [Math.cos(a) * v, rand(0.2, 0.6), Math.sin(a) * v], drag: 2.5, life: o.life ?? rand(0.6, 1.0), size: o.size ?? rand(0.3, 0.45), grow: 2.2, col: o.col || this.look.dust, a: o.a ?? 0.6, add: 0, rot: rand(0, 6), vr: rand(-1, 1) });
  }
  glow(at, col, size, life = 0.3, a = 0.9) { this.add({ s: "fx-glow", p: [...at], size, grow: 1.5, life, col, a }); }
  ring(at, col, r, life = 0.5, a = 0.8, s = "fx-ring") { this.decals.push({ s, p: [at[0], 0.03, at[2]], r, life, age: 0, col, a, spin: s === "fx-sigil" ? 1.5 : 0 }); }
  sound(n, vol = 0.5) { this.onSound?.(n, vol); }

  effect(kind, at, o) {
    const key = this.stage?.key, heavy = this.stage?.foe.size > 1.35;
    switch (kind) {
      case "clear": this.parts = []; this.decals = []; this.lamps = []; this.charge = 0; break;
      case "spawn":
        this.ring(at, [1, 0.85, 0.5], o.r * 1.6, 0.6);
        for (let i = 0; i < 14; i++) this.add({ s: "fx-star", p: [at[0] + rand(-o.r, o.r), at[1] + rand(0, o.r * 1.6), at[2] + rand(-o.r, o.r)], v: [0, rand(0.4, 1), 0], life: rand(0.5, 0.9), size: rand(0.12, 0.24), grow: 0.2, col: [1, 0.85, 0.5] });
        break;
      case "slash":
        this.add({ s: "fx-slash", p: [...at], size: o.size, grow: 1.25, life: 0.22, col: o.foe ? [1, 0.5, 0.38] : [1, 1, 1], rot: rand(-0.8, 0.8), flip: Math.random() < 0.5 ? -1 : 1 });
        this.sound(o.foe ? (heavy ? "smash" : "claw") : "sword", 0.45);
        break;
      case "hit":
        this.add({ s: "fx-burst", p: [...at], size: (o.big ? 0.55 : 0.4) * (0.7 + o.size * 0.3), grow: 1.3, life: 0.18, col: [1, 0.88, 0.6], rot: rand(0, 3), a: 0.85 });
        this.glow(at, [1, 0.8, 0.5], 0.8, 0.18, 0.6);
        this.burst(at, [1, 0.85, 0.5], o.big ? 10 : 6, 2.4);
        if (o.big) this.sound(key === "knight" || key === "ram" ? "clank" : key === "dragon" ? "bolt_hit" : "arrow_hit", 0.5);
        break;
      case "block": this.add({ s: "p-guard", p: [at[0], at[1] + 0.7, at[2]], v: [0, 0.6, 0], size: 0.35, life: 0.8, add: 0 }); this.sound("block"); break;
      case "loose": this.glow(at, [1, 0.9, 0.6], 0.4, 0.12, 0.6); this.sound(key === "dragon" ? "ballista" : "bow", 0.45); break;
      case "death": if (o.who === "foe") this.sound(deathSound(key), 0.55); else this.sound("fallen", 0.35); break;
      case "dust":
        for (let i = 0; i < o.n; i++) this.puff([at[0] + rand(-0.3, 0.3) * o.r, 0, at[2] + rand(-0.3, 0.3) * o.r], { sp: 1.2 * o.r + 0.4, size: rand(0.25, 0.4) * (0.7 + o.r * 0.5) });
        if (o.n > 12) { this.ring(at, this.look.dust, o.r * 1.6, 0.5, 0.6); this.sound("quake", 0.35); }
        break;
      case "splinters":
        for (let i = 0; i < o.n; i++) this.add({ s: i % 3 ? "p-plank" : "fx-rock", p: [...at], v: [rand(-2.5, -0.5), rand(1, 3.5), rand(-1.5, 1.5)], g: 9, life: rand(0.7, 1.1), size: rand(0.1, 0.2), add: 0, rot: rand(0, 6), vr: rand(-10, 10) });
        this.add({ s: "fx-burst", p: [...at], size: 1.2, grow: 1.3, life: 0.25, col: [1, 0.85, 0.6] });
        this.sound("ram", 0.55);
        break;
      case "spell":
        this.glow(at, o.col, o.big ? 1.4 : 0.9, 0.35);
        this.add({ s: "fx-swirl", p: [...at], size: o.big ? 0.8 : 0.5, grow: 1.5, life: 0.4, col: o.col, vr: 8, a: 0.8 });
        this.burst(at, o.col, o.big ? 14 : 8, 1.8, 0.14);
        this.lamps.push({ p: [...at], r: 2.5, col: o.col, age: 0, life: 0.4 });
        this.sound(o.big ? "magic_hit" : "magic", 0.4);
        break;
      case "sigil":
        this.ring(at, o.col, o.r, 1.1, 0.9, "fx-sigil"); this.ring(at, o.col, o.r * 1.4, 0.6);
        for (let i = 0; i < 16; i++) { const a = rand(0, 6.28), r = rand(0.2, o.r); this.add({ s: "fx-glow", p: [at[0] + Math.cos(a) * r, 0.05, at[2] + Math.sin(a) * r], v: [0, rand(0.6, 1.6), 0], life: rand(0.6, 1.1), size: 0.14, grow: 0.2, col: o.col }); }
        this.lamps.push({ p: [at[0], 0.5, at[2]], r: 3, col: o.col, age: 0, life: 1 });
        this.sound(key === "necro" ? "raise" : "heal", 0.45);
        break;
      case "mend": for (let i = 0; i < 3; i++) this.add({ s: "p-heal", p: [at[0] + rand(-0.4, 0.4), at[1] + rand(0, 0.5), at[2] + rand(-0.3, 0.3)], v: [0, 0.7, 0], size: 0.22, life: 0.9, add: 0, age: -i * 0.15 }); break;
      case "roar":
        for (let i = 0; i < 3; i++) this.decals.push({ s: "fx-ring", p: [at[0], 0.03, at[2]], r: 2.5 + i, life: 0.8, age: -i * 0.15, col: [1, 0.65, 0.3], a: 0.7 });
        this.glow(at, [1, 0.6, 0.3], 2.5, 0.6, 0.6); this.sound("roar", 0.5);
        break;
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
    const st = this.stage, chance = (r) => Math.random() < r * dt * (this.low ? 0.6 : 1);
    const b = st.breath;
    if (b && b.from) {
      if (!b.heard) { b.heard = true; this.sound("breath", 0.55); }
      for (this.emit = (this.emit || 0) + dt * (this.low ? 60 : 110); this.emit >= 1; this.emit--) {
        const T = rand(0.35, 0.5), to = [b.to[0] + rand(-0.4, 0.4), b.to[1] + rand(-0.3, 0.4), b.to[2] + rand(-0.4, 0.4)], tongue = Math.random() < 0.35;
        this.add({ s: tongue ? "fx-fire" : "fx-smoke" + ((Math.random() * 3) | 0), p: [...b.from], v: to.map((v, i) => (v - b.from[i]) / T), life: T, size: tongue ? 0.35 : 0.28, grow: 3.2, col: tongue ? [1, 0.9, 0.8] : [1, rand(0.35, 0.6), 0.12], add: tongue ? 0.4 : 0.7, a: tongue ? 0.7 : 0.32, rot: rand(0, 6), vr: rand(-4, 4) });
        if (Math.random() < 0.15) this.burst(b.to, [1, 0.6, 0.2], 1, 2.5, 0.12, 0.8);
      }
    }
    if (this.charge > 0) {
      this.charge -= dt;
      if (chance(30)) { const m = st.foe.point("mouth"), d = norm([rand(-1, 1), rand(-1, 1), rand(-1, 1)]); this.add({ s: "fx-glow", p: m.map((v, i) => v + d[i] * 0.9), v: d.map((v) => -v * 2.4), life: 0.37, size: 0.16, grow: 0.4, col: [1, 0.55, 0.2] }); }
    }
    const T = st.gate;
    if (T && T.burn > 0) {
      const x = T.x - 0.4 * st.k;
      if (chance(26 * T.burn + 4)) this.add({ s: "fx-fire", p: [x + rand(-0.1, 0.2), rand(0.1, 1.5) * st.k, T.z + rand(-0.8, 0.8) * st.k], v: [0, 0.7, 0], life: 0.6, size: rand(0.3, 0.55), grow: 0.6, add: 0.4, a: 0.9 });
      if (chance(6)) this.puff([x, 1.7 * st.k, T.z + rand(-0.5, 0.5)], { col: [0.25, 0.22, 0.22], life: 1.6, size: 0.5, a: 0.5, sp: 0.3 });
    }
    const f = st.foe, C = st.cast;
    if (f.shown && !f.dead) {
      if (C.col && C.act === "bolt" && chance(8)) this.add({ s: "fx-glow", p: [f.x + rand(-0.5, 0.5), rand(0.1, 1), f.z + rand(-0.5, 0.5)], v: [0, 0.5, 0], life: 1, size: 0.1, grow: 0.2, col: C.col });
      if (C.act === "burn" && chance(6)) this.add({ s: "fx-glow", p: f.point("mouth"), v: [rand(-0.2, 0.2), rand(0.4, 0.9), rand(-0.2, 0.2)], life: 0.9, size: 0.1, grow: 0.2, col: [1, 0.55, 0.2] });
    }
    for (const g of st.figures) if (g.dead && g.dis > 0 && chance(30)) this.add({ s: "fx-glow", p: [g.x + rand(-0.5, 0.5) * g.size, rand(0.05, 0.4), g.z + rand(-0.5, 0.5) * g.size], v: [0, rand(0.5, 1.2), 0], life: 0.8, size: 0.1, grow: 0.2, col: g.edge === 1 ? [0.75, 0.4, 1] : [1, 0.6, 0.25] });
    for (const s of st.shots) if (s.kind === "bolt" && chance(60)) this.add({ s: "fx-glow", p: shotAt(s), life: 0.3, size: 0.3, grow: 0.2, col: s.col, a: 0.8 });

    let j = 0;
    for (const p of this.parts) {
      p.age += dt;
      if (p.age >= p.life) continue;
      if (p.age > 0) {
        const dr = p.drag ? Math.exp(-p.drag * dt) : 1;
        p.v[1] -= p.g * dt;
        for (let i = 0; i < 3; i++) { p.v[i] *= dr; p.p[i] += p.v[i] * dt; }
        if (p.g && p.p[1] < 0.03) { p.p[1] = 0.03; p.v[1] *= -0.3; p.v[0] *= 0.5; p.v[2] *= 0.5; p.vr = 0; }
        p.rot += p.vr * dt;
      }
      this.parts[j++] = p;
    }
    this.parts.length = j;
    for (const d of this.decals) d.age += dt;
    this.decals = this.decals.filter((d) => d.age < d.life);
    for (const l of this.lamps) l.age += dt;
    this.lamps = this.lamps.filter((l) => l.age < l.life);
  }

  camera(dt) {
    const st = this.stage, F = st.focus(this.calm), I = this.inset;
    const W = this.W, H = this.H;
    // frame the subject in the part of the view the panels leave free
    const fw = Math.max(100, W - I.l - I.r), fh = Math.max(100, H - I.t - I.b);
    const ox = ((I.l + fw / 2) / W) * 2 - 1, oy = 1 - ((I.t + fh / 2) / H) * 2;
    const fit = Math.min(fw, fh) / H;
    // upright views may crop a little at the sides
    const want = (F.r / (Math.tan(FOV / 2) * fit)) * (fw < fh ? (st.mode === "show" ? 0.8 : 0.85) : 1);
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
    const st = this.stage, f = st.foe, e = this.eye, m = f.shown ? f.mid : this.cam.at;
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
    const gl = this.gl, st = this.stage, look = this.look;
    this.camera(dt);
    this.occlude(dt);
    const put = (f, extra) => this.skin.place(f.m, Object.assign({ x: f.x, y: f.y, z: f.z, s: f.s, yaw: f.yaw, lean: f.lean, roll: f.roll, dis: f.dis, flash: f.flash * 0.4, edge: f.edge }, f.actor.pose(), extra));
    const props = [st.gate, st.tower, ...st.props].filter(Boolean);
    const scenery = (p, cover) => put(p, { cover, tint: p.burn > 0 ? [0.3, 0.2, 0.18, 0.35 * Math.min(1, p.burn * 2)] : p.tint });
    for (const p of props) scenery(p, 1);
    for (const f of st.figures) put(f);

    // shadows
    gl.activeTexture(gl.TEXTURE2); gl.bindTexture(gl.TEXTURE_2D, null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.smFb);
    gl.viewport(0, 0, this.sm, this.sm);
    gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT);
    this.skin.draw(this.skin.depth, (u) => gl.uniformMatrix4fv(u.uVP, false, this.lightVP));
    for (const p of props) if (p.cover >= 1) scenery(p, 1);
    for (const f of st.figures) put(f);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.depthMask(true); gl.clear(gl.DEPTH_BUFFER_BIT);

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
    for (const s of st.shots) if (s.kind === "bolt") lamps.push({ p: shotAt(s), r: 2.2, col: s.col.map((c) => c * 0.8) });
    for (const l of this.lamps) lamps.push({ p: l.p, r: l.r, col: l.col.map((c) => c * (1 - l.age / l.life)) });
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
    const B = new Float32Array(16);
    const blobs = st.figures.map((f) => [f.x, f.z, clamp(Math.max(f.half, (f.front + f.back) / 2) * 1.1, 0.4, 2), 0.45 * (1 - f.dis) * (f.flies ? 0.6 : 1)]);
    if (st.tower) blobs.push([st.tower.x, st.tower.z, 1.0, 0.4]);
    blobs.slice(0, 4).forEach((b, i) => B.set(b, i * 4));
    gl.uniform4fv(u.uBlob, B);
    gl.bindVertexArray(this.landVao);
    gl.drawElements(gl.TRIANGLES, this.landN, gl.UNSIGNED_SHORT, 0);
    gl.bindVertexArray(null);

    const V = this.view, back = norm([V.r[0] * 0.85 + V.f[0] * 0.4, 0.45, V.r[2] * 0.85 + V.f[2] * 0.4]);
    const lit = (u) => { common(u); gl.uniform3fv(u.uBack, back); gl.uniform3fv(u.uAmb, look.amb); };
    this.skin.draw(this.skin.prog, lit);
    const glass = props.filter((p) => p.cover < 1);
    if (glass.length) { for (const p of glass) scenery(p, p.cover); this.skin.drawGlass(lit); }
    this.drawFx();
  }

  // ---------- effect quads ----------
  quad(s, a, b, c, d, col, al, add) {
    if (this.nq >= MAXQ || !s) return;
    const D = this.fxData; let o = this.nq++ * 4 * STRIDE;
    const P = [a, b, c, d], U = [s.u0, s.u1, s.u1, s.u0], W = [s.v0, s.v0, s.v1, s.v1];
    for (let i = 0; i < 4; i++, o += STRIDE) { D[o] = P[i][0]; D[o + 1] = P[i][1]; D[o + 2] = P[i][2]; D[o + 3] = U[i]; D[o + 4] = W[i]; D[o + 5] = col[0]; D[o + 6] = col[1]; D[o + 7] = col[2]; D[o + 8] = al; D[o + 9] = add; }
  }
  // facing the camera
  card(name, p, w, col, a, add = 1, rot = 0, h) {
    const s = this.S[name]; if (!s) return;
    const { r, u } = this.view, hw = w / 2, hh = (h ?? Math.abs(w) * s.asp) / 2, c = Math.cos(rot), n = Math.sin(rot);
    const R = [0, 1, 2].map((i) => (r[i] * c + u[i] * n) * hw), U = [0, 1, 2].map((i) => (u[i] * c - r[i] * n) * hh);
    const P = (i, j) => [p[0] + R[0] * i + U[0] * j, p[1] + R[1] * i + U[1] * j, p[2] + R[2] * i + U[2] * j];
    this.quad(s, P(-1, 1), P(1, 1), P(1, -1), P(-1, -1), col, a, add);
  }
  flat(name, p, r, col, a, add = 1, rot = 0) {
    const c = Math.cos(rot) * r, n = Math.sin(rot) * r, P = (i, j) => [p[0] + c * i - n * j, p[1], p[2] + n * i + c * j];
    this.quad(this.S[name], P(-1, -1), P(1, -1), P(1, 1), P(-1, 1), col, a, add);
  }
  // stretched from a to b, turned to face the camera about that line
  beam(name, a, b, w, col, al, add = 1, root = 0.5) {
    const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], e = [this.eye[0] - a[0], this.eye[1] - a[1], this.eye[2] - a[2]];
    let n = norm(cross(d, e));
    if (n[1] < 0) n = n.map((v) => -v);
    const t = n.map((v) => v * w * root), q = n.map((v) => v * w * (1 - root));
    this.quad(this.S[name], a.map((v, i) => v + t[i]), b.map((v, i) => v + t[i]), b.map((v, i) => v - q[i]), a.map((v, i) => v - q[i]), col, al, add);
  }
  flushFx(depth) {
    const gl = this.gl;
    if (!this.nq) return;
    gl.useProgram(this.fxp.p);
    gl.uniformMatrix4fv(this.fxp.u.uVP, false, this.vp);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, this.fxTex); gl.uniform1i(this.fxp.u.uTex, 0);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    if (depth) gl.enable(gl.DEPTH_TEST); else gl.disable(gl.DEPTH_TEST);
    gl.depthMask(false);
    gl.bindVertexArray(this.fxVao); gl.bindBuffer(gl.ARRAY_BUFFER, this.fxBuf);
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, this.fxData, 0, this.nq * 4 * STRIDE);
    gl.drawElements(gl.TRIANGLES, this.nq * 6, gl.UNSIGNED_SHORT, 0);
    gl.bindVertexArray(null); gl.depthMask(true); gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST);
    this.nq = 0;
  }

  drawFx() {
    const st = this.stage, T = st.time, f = st.foe, C = st.cast, W1 = [1, 1, 1];
    for (const d of this.decals) {
      if (d.age < 0) continue;
      const u = d.age / d.life;
      if (d.spin) this.flat(d.s, d.p, d.r, d.col, d.a * Math.min(1, u * 5, (1 - u) * 3), 1, d.age * d.spin);
      else this.flat(d.s, d.p, d.r * (0.2 + 0.8 * (1 - (1 - u) ** 3)), d.col, d.a * (1 - u));
    }
    if (C.col && C.act === "bolt" && f.shown && !f.dead) {
      this.flat("fx-glow", [f.x, 0.02, f.z], 1.1, C.col, 0.35);
      this.flat("fx-sigil", [f.x, 0.025, f.z], 0.75, C.col, 0.45, 1, T * 0.6);
    }
    // torches of the gate
    if (st.gate && st.gate.cover > 0.6) for (const n of ["torch0", "torch1"]) if (st.gate.m.points[n]) {
      const p = st.gate.point(n), fl = 0.85 + Math.sin(T * 13 + p[2] * 3) * 0.1 + Math.sin(T * 7.3 + p[2]) * 0.08;
      this.card("fx-glow", p, 0.9 * fl, [1, 0.55, 0.2], 0.5);
    }
    for (const s of st.shots) {
      const p = shotAt(s), q = shotAt(s, s.t - 0.05), d = norm([p[0] - q[0], p[1] - q[1], p[2] - q[2]]);
      const back = (k) => [p[0] - d[0] * k, p[1] - d[1] * k, p[2] - d[2] * k];
      if (s.kind === "arrow") {
        this.beam("fx-streak", back(1.4), p, 0.16, [1, 0.9, 0.7], 0.75);
        this.beam("fx-arrow", back(0.7), back(-0.05), 0.17, W1, 1, 0);
      } else if (s.big) {
        this.beam("fx-streak", back(1.8), p, 0.3, s.col, 0.9);
        this.beam("fx-bolt", back(0.9), back(-0.1), 0.2, [1.2, 1.1, 1], 1, 0);
        this.card("fx-glow", p, 0.7, s.col, 0.7);
      } else {
        this.beam("fx-streak", back(1.0), p, 0.35, s.col, 0.9);
        this.card("fx-glow", p, 0.9, s.col, 0.9);
        this.card("fx-orb", p, 0.45, s.col, 1, 1, s.t * 10);
        this.card("fx-glow", p, 0.3, W1, 1);
      }
    }
    const b = st.breath;
    if (b?.from) {
      const u = b.t / b.len, a = Math.min(1, u * 6, (1 - u) * 4), reach = Math.min(1, b.t * 4);
      const e = b.from.map((v, i) => lerp(v, b.to[i], reach)), wob = 1 + Math.sin(T * 40) * 0.08;
      this.beam("fx-breath", b.from, e, 1.3 * wob, [1, 0.8, 0.7], a * 0.95, 0.1, 0.59);
      this.beam("fx-breath", b.from, e, 0.9 / wob, [1, 0.6, 0.35], a * 0.2, 1, 0.59);
      this.card("fx-glow", b.from, 0.8, [1, 0.7, 0.3], a * 0.8);
      if (reach >= 1) { this.card("fx-glow", b.to, 2.6, [1, 0.45, 0.12], a * 0.4); this.card("fx-blast", b.to, 1.3 * wob, W1, a * 0.75, 0.3, T * 2); }
    }
    // far to near
    const E = this.eye, dist = (p) => (p.p[0] - E[0]) ** 2 + (p.p[1] - E[1]) ** 2 + (p.p[2] - E[2]) ** 2;
    const list = this.parts.filter((p) => p.age >= 0).sort((p, q) => (p.add > 0.5) - (q.add > 0.5) || dist(q) - dist(p));
    for (const p of list) {
      const u = p.age / p.life, a = p.add ? p.a * Math.min(1, u * 8) * (1 - u) : p.a * Math.min(1, u * 10, (1 - u) / 0.4);
      this.card(p.s, p.p, p.size * lerp(1, p.grow, u) * (p.flip || 1), p.col, a, p.add, p.rot);
    }
    if (!this.calm) for (const m of this.motes) {
      const L = this.look;
      if (L.snow) { const y = 3.6 - ((m.y + T * 0.5 * m.s) % 3.6); this.card("fx-dot", [m.x + Math.sin(T + m.p) * 0.2, y, m.z], 0.035 * m.s, W1, 0.8 * Math.min(1, y * 3, (3.6 - y) * 3), 0.2); }
      else if (C.region === 1) { const y = 3.4 - ((m.y + T * 0.35 * m.s) % 3.4); this.card("fx-leaf", [m.x + Math.sin(T * 0.8 + m.p) * 0.4, y, m.z], 0.09 * m.s, L.mote, 0.9 * Math.min(1, y * 2, (3.4 - y) * 2), 0, T * 2 + m.p); }
      else this.card("fx-glow", [m.x + Math.sin(T * 0.3 + m.p) * 0.5, 0.3 + (m.y % 2.4) + Math.sin(T * 0.5 + m.p) * 0.2, m.z], 0.09 * m.s, L.mote, 0.35 + 0.35 * Math.sin(T * 1.5 + m.p));
    }
    this.flushFx(true);
    // health over the fighters
    if (st.mode === "show") for (const g of st.figures) {
      if (g.dead || g.hp >= 0.999) continue;
      const top = [g.x, g.y + g.top + 0.25, g.z], w = clamp(g.size * 0.6, 0.6, 1.6), h = g === f && C.act === "burn" ? 0.1 : 0.07, r = this.view.r;
      const seg = (k0, k1, hh, col, a = 1) => { const P = (k) => top.map((v, i) => v + r[i] * (k - 0.5) * w); const s = this.S["fx-white"], U = this.view.u, A = P(k0), B = P(k1), o = (p, j) => p.map((v, i) => v + U[i] * hh * j); const m = { u0: (s.u0 + s.u1) / 2, u1: (s.u0 + s.u1) / 2, v0: (s.v0 + s.v1) / 2, v1: (s.v0 + s.v1) / 2 }; this.quad(m, o(A, 1), o(B, 1), o(B, -1), o(A, -1), col, a, 0); };
      seg(-0.03, 1.03, h * 0.8, [0.13, 0.08, 0.05], 0.9);
      seg(0, 1, h * 0.5, [0.3, 0.1, 0.08]);
      seg(0, g.hp, h * 0.5, g === st.guard ? [0.4, 0.85, 0.35] : [0.93, 0.3, 0.18]);
    }
    this.flushFx(false);
  }

  dispose() { this.turn = -1; this.gl.getExtension("WEBGL_lose_context")?.loseContext(); }
}
