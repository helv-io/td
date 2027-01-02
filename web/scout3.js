// The one WebGL context behind the Quick Play previews. It draws each hero
// map with the battlefield's own renderer into an offscreen canvas, which
// preview3.js copies into the canvases on the page.
import { Batch, texture } from "./gl2d.js";
import { TOWER_ART, ENEMY_ART, SOLDIER_ART, loadAtlas } from "./art3.js";
import { Skinner, loadModel, compile } from "./foes3.js";
import { norm } from "./cam3.js";
import { shapeLand, Grid, LOOKS, TREES } from "./land3.js";
import { Scene, SUN, FIGURE_GLSL } from "./scene3.js";
import { Solids } from "./solids3.js";
import { towerKey } from "./tower3.js";
import { fx } from "./fx3.js";
import { volley, makeKeep, dress, aimAt, CATAPULT, ALCHEMIST, BANNER, BARRACKS, FIELD_SCALE as SCALE } from "./volley3.js";
import { rig, face, drive, stance, heading, windUp } from "./anim3.js";
import { loadCrafted, noiseCanvas } from "./craft3.js";
import { CARD, cardCam, along, nearestOn } from "./mapview3.js";

const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const idle = () => new Promise((r) => setTimeout(r, 30));

export const PARADE = [0, 6, 1, 7, 3, 12, 4, 11];
const PACE = 52;
const TIER = 1; // the model shown for a test tower
const FAR = { oak: "far_oak", oak2: "far_oak", grove: "far_oak", birch: "far_oak", maple: "far_maple", maple3: "far_maple", maple2: "far_red", pine: "far_pine", pine2: "far_pine", snowpine: "far_snowpine", snowpine2: "far_snowpine", frostbirch: "far_snowpine" };
// Lays a kept picture of a land, colour and depth, under what moves over it.
// A blit cannot reach a multisampled canvas.
const COPY_VS = `#version 300 es
void main(){ gl_Position=vec4(vec2((gl_VertexID<<1)&2, gl_VertexID&2)*2.0-1.0,0.0,1.0); }`;
const COPY_FS = `#version 300 es
precision highp float;
uniform sampler2D uCol; uniform highp sampler2D uDep; out vec4 o;
void main(){ ivec2 p=ivec2(gl_FragCoord.xy); o=vec4(texelFetch(uCol,p,0).rgb,1.0); gl_FragDepth=texelFetch(uDep,p,0).r; }`;
// What Scene keeps for one land.
const HELD = ["owned", "land", "look", "quality", "ground", "water", "mapTex", "rockTex", "turfTex", "waterTex", "far", "kinds", "marks", "tall", "spinners", "loose", "lightVP", "lightVP2", "sm", "sm2"];

// ---------------------------------------------------------------- building lands
let worker = null, jobs = 0;
const waiting = new Map();
function work(msg) {
  if (worker === false) return Promise.reject(new Error("no worker"));
  try {
    if (!worker) {
      if (typeof OffscreenCanvas === "undefined" || typeof Worker === "undefined") throw new Error("no worker");
      worker = new Worker(new URL("./landwork3.js", import.meta.url), { type: "module" });
      worker.onmessage = ({ data }) => { const j = waiting.get(data.id); waiting.delete(data.id); if (j) data.error ? j.no(new Error(data.error)) : j.ok(data); };
      worker.onerror = (e) => { e.preventDefault?.(); stopWork(); };
    }
  } catch (err) { worker = false; return Promise.reject(err); }
  return new Promise((ok, no) => { const id = ++jobs; waiting.set(id, { ok, no }); worker.postMessage({ id, ...msg }); });
}
function stopWork() {
  if (worker) worker.terminate();
  worker = false;
  for (const j of waiting.values()) j.no(new Error("worker stopped"));
  waiting.clear();
}
// Lets an idle worker go; the next land starts another.
function restWork() { if (worker && !waiting.size) { worker.terminate(); worker = null; } }
const regrid = (g) => Object.assign(Object.create(Grid.prototype), g);
function revive(L) {
  for (const k in L) if (L[k]?.grid) L[k] = regrid(L[k]);
  const { height, water } = L, O = L.outer;
  const ground = (x, y) => height.at(x, y);
  const walk = (x, y) => {
    for (const b of L.bridges) {
      const a = (x - b.x) * b.dx + (y - b.y) * b.dy;
      if (Math.abs(a) < b.len / 2 && Math.abs(-(x - b.x) * b.dy + (y - b.y) * b.dx) < 34) { const q = a / (b.len / 2); return b.rise * (1 - q * q); }
    }
    return Math.max(ground(x, y), -2);
  };
  const outer = (x, y) => {
    const fx = clamp((((x - O.cx) / O.r) * 0.5 + 0.5) * (O.n - 1), 0, O.n - 1.001), fy = clamp((((y - O.cz) / O.r) * 0.5 + 0.5) * (O.n - 1), 0, O.n - 1.001);
    const i = fx | 0, j = fy | 0, u = fx - i, v = fy - j, o = j * O.n + i, a = O.a;
    return (a[o] * (1 - u) + a[o + 1] * u) * (1 - v) + (a[o + O.n] * (1 - u) + a[o + O.n + 1] * u) * v;
  };
  return { ...L, look: LOOKS[L.lookName], ground, walk, waterAt: (x, y) => water.at(x, y), outer };
}
async function makeLand(layout, name, detail, scale) {
  try {
    const r = await work({ layout, name, detail, scale });
    const tex = {};
    for (const k in r.paint.tex) tex[k] = { c: r.paint.tex[k] };
    return { land: revive(r.land), paint: { ...r.paint, tex } };
  } catch (err) {
    if (worker !== false) console.warn("preview worker:", err?.message);
    stopWork();
    const { paintLand } = await import("./kit3.js");
    await idle();
    const land = shapeLand(layout, name, { detail });
    await idle();
    return { land, paint: await paintLand(land, scale) };
  }
}

// ---------------------------------------------------------------- the renderer
export class Scout {
  constructor(quality, reduced) {
    const c = (this.canvas = document.createElement("canvas"));
    c.width = CARD.w; c.height = CARD.h;
    const coarse = matchMedia("(pointer: coarse)").matches;
    const gl = c.getContext("webgl2", { antialias: !coarse && quality !== "low", alpha: false, premultipliedAlpha: true, powerPreference: "high-performance" });
    if (!gl) throw new Error("WebGL2 unavailable");
    this.gl = gl; this.quality = quality; this.reduced = reduced;
    this.lost = false;
    c.addEventListener("webglcontextlost", (e) => { e.preventDefault(); this.lost = true; this.onLost?.(); });
    this.under = new Batch(gl); this.aloft = new Batch(gl);
    this.scene = new Scene(gl, texture(gl, noiseCanvas(256), { repeat: true }));
    this.skin = new Skinner(gl, true, FIGURE_GLSL);
    this.solids = new Solids(gl);
    this.models = {}; this.asked = new Map();
    this.lands = new Map();
    this.card = cardCam();
    this.cam = this.card;
    this.time = 0; this.dusk = 0; this.ward = 0; this.dpr = 1;
    this.gy = (x, y) => (this.cur ? this.cur.land.walk(x, y) : 0);
    this.clearStage();
    this.ready = Promise.all([
      loadAtlas().then((a) => { this.S = a.sprites; this.atlasTex = texture(gl, a.image); }),
      loadCrafted().then(({ packs }) => { if (!this.lost) this.scene.use(packs); }),
    ]);
  }

  want(key) {
    if (!this.asked.has(key)) this.asked.set(key, loadModel(key).then((m) => (this.models[key] = m)).catch(() => null));
    return this.asked.get(key);
  }
  // The parade arrives one creature at a time.
  async muster(list = PARADE) { for (const k of list) { if (this.lost) return; await this.want(ENEMY_ART[k].key); this.onModel?.(); } }
  // Offline, only the first model of a tower may be at hand.
  async wantTower(kind) {
    const key = TOWER_ART[kind].key;
    return (await this.want(towerKey(key, TIER))) || this.want(towerKey(key, 0));
  }

  dispose() {
    this.lost = true;
    restWork();
    this.gl.getExtension("WEBGL_lose_context")?.loseContext();
    this.lands.clear();
  }

  // ---------- lands ----------
  hold() { const s = {}; for (const k of HELD) s[k] = this.scene[k]; return s; }
  use(L) {
    if (this.cur === L) return;
    if (this.cur) this.cur.held = this.hold();
    Object.assign(this.scene, L.held);
    this.cur = L; this.land = L.land;
  }
  drop(L) {
    if (this.cur === L) { this.scene.clear(); this.cur = null; this.land = null; } else for (const f of L.held.owned) f();
    if (L.cache) this.freeTarget(L.cache);
    this.lands.delete(L.map);
  }

  // Builds a land: `full` for the scout view, otherwise light for a card.
  build(v, full) {
    const job = (this.chain || Promise.resolve()).catch(() => {}).then(() => this.make(v, full));
    this.chain = job;
    return job;
  }
  async make(v, full) {
    if (this.lost) throw new Error("lost");
    const had = this.lands.get(v.map);
    if (had && (had.full || !full)) return had;
    await this.ready;
    const q = this.quality, lo = !full || q === "low";
    const detail = full ? (q === "low" ? 0.5 : q === "medium" ? 0.7 : 0.9) : 0.35;
    const scale = full ? (q === "low" ? 0.6 : q === "medium" ? 0.8 : 1) : 0.4;
    const { land, paint } = await makeLand(v.layout, v.def.id, detail, scale);
    if (this.lost) throw new Error("lost");
    if (!full) land.props = land.props.filter((p) => !p.small && !p.outer && !/tuft|pebble|flowers|fern|reeds/.test(p.k)).map((p) => (TREES.has(p.k) && land.out.at(p.x, p.y) > 40 ? { ...p, k: FAR[p.k] } : p));
    else if (q !== "high") land.props = land.props.filter((p, i) => !p.outer || i % 2);
    await idle();
    if (this.lost) throw new Error("lost");
    const old = this.lands.get(v.map);
    if (old) this.drop(old);
    if (this.cur) { this.cur.held = this.hold(); this.cur = null; }
    const sc = this.scene;
    sc.owned = [];
    this.gl.activeTexture(this.gl.TEXTURE0);
    sc.build(land, paint, lo ? "low" : full && q === "high" ? "high" : "medium");
    for (const m of sc.marks) m.up = m.h - land.walk(m.x, m.y);
    paint.image.close?.();
    for (const k in paint.tex) paint.tex[k].c.close?.();
    const L = { map: v.map, v, land, full, held: this.hold(), cache: null, walkers: [] };
    this.cur = L; this.land = land;
    this.lands.set(v.map, L);
    return L;
  }

  // ---------- the parade ----------
  walkers(L, n) {
    const v = L.v;
    for (let i = 0; i < n; i++) {
      if (L.walkers[i]) continue;
      const art = ENEMY_ART[PARADE[i]], m = this.models[art.key];
      if (!m) continue;
      const P = v.lanes[i % v.lanes.length], w = m.clips.walk;
      const a = rig({ art, x: 0, y: 0, ph: i * 1.7, moving: 1, flash: 0, d: 0, flags: 0 }, m);
      a.track = P; a.d = ((i + 0.5) / PARADE.length) * P.len; a.side = [-10, 9, 0, 6, -6][i % 5] * (art.h > 68 ? 0.4 : 1);
      // each keeps a pace its legs can follow
      a.speed = w.stride ? clamp(((w.stride * a.scale3) / w.dur) * 1.15, PACE * 0.7, PACE * 1.25) : PACE;
      a.fresh = true;
      L.walkers[i] = a;
    }
    return L.walkers.slice(0, n).filter(Boolean);
  }
  march(list, dt) {
    for (const a of list) {
      const P = a.track, step = a.speed * dt;
      a.d += step;
      if (a.d > P.len) { a.d -= P.len; a.fresh = true; }
      const p = along(P, a.d), q = along(P, a.d + 18), o = along(P, a.d - 10);
      let dx = q.x - o.x, dy = q.y - o.y; const l = Math.hypot(dx, dy) || 1; dx /= l; dy /= l;
      const k = a.side * clamp(Math.min(a.d, P.len - a.d) / 80, 0, 1);
      a.x = p.x - dy * k; a.y = p.y + dx * k;
      face(a, dx, dy, a.fresh); a.fresh = false;
      a.moved += step;
      a.flash = Math.max(0, a.flash - dt * 5);
      drive(a, dt);
    }
  }
  enlist(a, lod, grow = 1) {
    const o = stance(a, this.gy(a.x, a.y), (a.o ||= {}));
    const left = a.track ? a.track.len - a.d : 999;
    o.s *= grow; o.lod = lod; o.flash = a.flash * 0.5; o.edge = 0;
    o.dis = a.track ? clamp(1 - Math.min(a.d / 30, left / 30), 0, 1) : 0;
    o.tint = a.lit ? [1, 0.85, 0.45, 0.3] : a.track && a.d < 70 ? [0.42, 0.4, 0.42, 0.6 * (1 - a.d / 70)] : null;
    this.skin.place(a.model, o);
  }
  lighter() {
    const cam = this.cam, gl = this.gl, sc = this.scene;
    const back = norm([cam.view.r[0] * 0.8 + cam.view.f[0] * 0.5, 0.5, cam.view.r[2] * 0.8 + cam.view.f[2] * 0.5]);
    return (u) => { sc.common(u); gl.uniform3fv(u.uBack, back); gl.uniform3f(u.uAmb, 1, 1, 1); };
  }
  size(w, h) { if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; } }

  // ---------- cards ----------
  target(w, h) {
    const gl = this.gl, fb = gl.createFramebuffer();
    const tex = (fmt) => {
      const t = gl.createTexture();
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 1, fmt, w, h);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
      return t;
    };
    const col = tex(gl.RGBA8), dep = tex(gl.DEPTH_COMPONENT24);
    gl.bindTexture(gl.TEXTURE_2D, null);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, col, 0);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, dep, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    return { fb, col, dep, w, h };
  }
  freeTarget(t) { const gl = this.gl; gl.deleteFramebuffer(t.fb); gl.deleteTexture(t.col); gl.deleteTexture(t.dep); }

  plots(v, lit = 0) {
    for (const p of v.plots) {
      const g = this.gy(p.x, p.y);
      if (p.used) { this.scene.put("footing", p.x, g, p.y, 1.1, p.i * 1.3); continue; }
      const k = lerp(0.95, 1.18, lit);
      this.scene.put("plot", p.x, g, p.y, 1.1, p.i * 1.3, [k, k, k * 0.97]);
    }
  }
  lamps() {
    const sc = this.scene, fl = 0.9 + Math.sin(this.time * 11) * 0.06;
    sc.lamps = 0;
    for (const l of this.lights.slice(-3)) sc.lamp(l.x, this.gy(l.x, l.y) + (l.h ?? 30), l.y, l.r * 1.15, l.i * (1 - l.age / l.life) * 0.5, l.col);
    for (const m of sc.marks) {
      if (m.kind === "light" && m.of === "castle") sc.lamp(m.x, this.gy(m.x, m.y) + 50, m.y, 230, 0.12 * fl, [1, 0.6, 0.25]);
      else if (m.kind === "forge") sc.lamp(m.x, m.h + 10, m.y, 195, 0.25 * fl, [1, 0.5, 0.18]);
    }
    for (const t of this.towers.values()) if (t.lv.col) sc.lamp(t.x, this.gy(t.x, t.y) + t.top * 0.6, t.y, 160, 0.12 + t.kick * 0.2, t.lv.col);
  }

  // Draws a card: the land once, then only the creatures over it.
  drawCard(L, dt, crowd = 5) {
    const gl = this.gl, sc = this.scene, { w, h } = CARD, cam = this.card;
    this.use(L);
    const was = this.cam; this.cam = cam;
    this.size(w, h);
    const E = sc.env;
    E.air = [0, 0, 3, 0]; E.sky = [0, 0, 0, 0]; E.wind = 0; E.vp = cam.vp; E.eye = cam.eye;
    sc.moving = false; sc.lamps = 0;
    if (!L.cache) {
      L.cache = this.target(w, h);
      gl.bindFramebuffer(gl.FRAMEBUFFER, L.cache.fb); gl.viewport(0, 0, w, h);
      gl.clearColor(L.land.look.haze[0], L.land.look.haze[1], L.land.look.haze[2], 1); gl.clear(gl.COLOR_BUFFER_BIT);
      this.lamps();
      for (const p of L.v.plots) sc.put("plot", p.x, this.gy(p.x, p.y), p.y, 1.1, p.i * 1.3);
      sc.draw(cam, 0);
    }
    const C = (this.copy ||= compile(gl, COPY_VS, COPY_FS));
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, w, h);
    gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.ALWAYS); gl.depthMask(true);
    gl.useProgram(C.p); gl.bindVertexArray(null);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, L.cache.dep); gl.uniform1i(C.u.uDep, 1);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, L.cache.col); gl.uniform1i(C.u.uCol, 0);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.depthFunc(gl.LEQUAL);
    gl.bindTexture(gl.TEXTURE_2D, null); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, null); gl.activeTexture(gl.TEXTURE0);
    const list = this.walkers(L, crowd);
    this.march(list, dt);
    const B = this.under;
    B.begin(); B.space(cam.vp, true); B.use(this.atlasTex);
    for (const a of list) this.flat("fx-shadow", a.x, a.y, a.art.h * 1.3, this.style(0.1, 0.07, 0.12, 0.5));
    B.flush();
    this.skin.clear();
    // a touch larger than life, to read at this size
    for (const a of list) this.enlist(a, 2, 1.35);
    this.skin.draw(this.skin.prog, this.lighter());
    this.cam = was;
    return this.canvas;
  }

  // ---------- the scout view ----------
  clearStage() {
    this.resetFx();
    this.towers = new Map(); this.wrecks = []; this.extras = []; this.shots = []; this.allies = [];
    this.ghost = null; this.motes = []; this.birds = []; this.birdT = 2; this.emitT = 0; this.buildFade = 0;
    this.stage = null;
  }
  open(L, cam) {
    this.clearStage();
    this.stage = L; this.cam = cam;
    for (const p of L.v.plots) p.used = false;
    for (let i = 0; i < (L.land.look.snow ? 110 : 36); i++) this.motes.push({ x: rand(-100, 1380), y: rand(-100, 820), h: rand(10, L.land.look.snow ? 320 : 110), ph: rand(0, 6.28), sp: rand(0.5, 1.4), leaf: Math.random() < (L.land.look.leaves ?? 0.3), life: rand(0, 8) });
  }
  keepYaw(kind, x, y) {
    const r = nearestOn(this.stage.v.lanes, x, y), h = heading(r.x - x, r.y - y);
    return kind === BARRACKS || kind === ALCHEMIST ? clamp(h, -1.1, 1.1) : clamp(h * 0.3, -0.5, 0.5);
  }
  raise(kind, x, y, clip) {
    const key = towerKey(TOWER_ART[kind].key, TIER), t = makeKeep(kind, TIER, x, y, this.models[key] || this.models[towerKey(TOWER_ART[kind].key, 0)], this.keepYaw(kind, x, y), SCALE);
    t.quiet = true; t.born = this.time; t.cool = 0.6;
    const ready = () => {
      if (!this.stage) return;
      this.enlistKeep(t);
      const r = nearestOn(this.stage.v.lanes, t.x, t.y);
      aimAt(t, r.x, r.y, 20, true);
      if (clip && !this.reduced) t.keep.play(clip, 1.3);
      this.dirty = true;
    };
    if (t.keep) ready(); else this.wantTower(kind).then((m) => { if (m) { dress(t, m); ready(); } });
    return t;
  }

  // Brings the towers on stage in line with the test towers of the view.
  sync(v) {
    const c = 1 / v.def.scale, live = new Set(v.sims);
    for (const p of v.plots) p.used = false;
    for (const [s, t] of this.towers) {
      const p = v.plot(s.col, s.row);
      if (live.has(s) && t.kind === s.kind && t.plot === p) continue;
      this.towers.delete(s);
      this.allies = this.allies.filter((a) => a.home !== t);
      if (this.reduced) continue;
      this.burstDust(t.x, t.y, 8, 24);
      if (!live.has(s) && t.keep?.m.clips.sell) { t.keep.onCue = null; t.keep.play("sell", 1.4); this.wrecks.push(t); }
    }
    for (const s of v.sims) {
      const p = v.plot(s.col, s.row);
      p.used = true;
      let t = this.towers.get(s);
      if (!t) {
        t = this.raise(s.kind, p.x, p.y, s.moved ? null : "build");
        t.plot = p; t.sim = s; s.moved = false;
        this.towers.set(s, t);
        if (!this.reduced) this.burstDust(t.x, t.y, 10, 26);
        if (s.kind === BARRACKS) this.garrison(t);
      }
      t.range = s.range * c;
      s.half = t.half; s.top = t.top;
    }
    const d = v.draft;
    if (!d) { this.ghost = null; return; }
    const x = d.x ?? v.plot(d.col, d.row).x, y = d.y ?? v.plot(d.col, d.row).y;
    let g = this.ghost;
    if (!g || g.kind !== d.kind) g = this.ghost = this.raise(d.kind, x, y, null);
    if (g.x !== x || g.y !== y) {
      g.x = x; g.y = y; g.yaw = this.keepYaw(g.kind, x, y);
      const r = nearestOn(v.lanes, x, y); aimAt(g, r.x, r.y, 20, true);
    }
    g.range = d.range * c; g.valid = d.valid !== false;
  }
  // Three soldiers take post on the road before a barracks.
  garrison(t) {
    const art = SOLDIER_ART[TIER], r = nearestOn(this.stage.v.lanes, t.x, t.y);
    t.rx = r.x; t.ry = r.y;
    this.want(art.key).then((m) => {
      if (!m || ![...this.towers.values()].includes(t)) return;
      for (let i = 0; i < 3; i++) {
        const p = along(r.track, r.at + (i - 1) * 16), s = (i % 2 ? 1 : -1) * 9;
        const a = rig({ art, x: t.x, y: t.y, ph: i, moving: 1, flash: 0, ally: true, home: t, tx: p.x - p.dy * s, ty: p.y + p.dx * s, hx: -p.dx, hy: -p.dy, wait: i * 0.25 + 0.4, next: rand(1, 3) }, m);
        if (this.reduced) { a.x = a.tx; a.y = a.ty; a.moving = 0; a.wait = 0; face(a, a.hx, a.hy, true); drive(a, 0.5); drive(a, 0.5); }
        this.allies.push(a);
      }
      this.dirty = true;
    });
  }

  fight(dt, list) {
    for (const a of this.allies) {
      if ((a.wait -= dt) > 0) continue;
      const dx = a.tx - a.x, dy = a.ty - a.y, d = Math.hypot(dx, dy);
      if (d > 2) { const s = Math.min(d, 90 * dt); a.x += (dx / d) * s; a.y += (dy / d) * s; a.moved += s; a.moving = 1; face(a, dx, dy); }
      else {
        a.moving = 0;
        const foe = list.find((f) => Math.hypot(f.x - a.x, f.y - a.y) < 60);
        if (foe) { face(a, foe.x - a.x, foe.y - a.y); if ((a.next -= dt) <= 0) { a.next = rand(1.2, 2); windUp(a, 0.3); this.after(0.3, () => { foe.flash = 0.6; this.sparks(4, foe.x, foe.y, 24, [1, 0.9, 0.7], 70, 5); }); } }
        else face(a, a.hx, a.hy);
      }
      drive(a, dt);
    }
    for (const t of this.towers.values()) {
      this.stepKeep(t, dt, dt);
      if (!t.keep || t.keep.busy || dt <= 0) continue;
      if (t.kind === BANNER || t.kind === BARRACKS) { if ((t.next -= dt) <= 0) { t.next = rand(6, 9); this.cheer(t, true); } continue; }
      // the foremost creature within reach
      let foe = null;
      for (const f of list) if (f.d > 40 && Math.hypot(f.x - t.x, f.y - t.y) <= t.range && (!foe || f.d > foe.d)) foe = f;
      t.cool -= dt;
      if (!foe) { t.cool = Math.max(t.cool, 0.25); continue; }
      aimAt(t, foe.x, foe.y, foe.art.h * 0.5);
      const gap = Math.max(t.def.cd, 1.1);
      t.gap = gap;
      t.keep.expect(t.cool, gap);
      if (t.cool > 0) continue;
      t.cool = gap;
      const lob = t.kind === CATAPULT || t.kind === ALCHEMIST, dist = Math.hypot(foe.x - t.x, foe.y - t.y);
      const dur = clamp(dist / ((t.def.speed || 400) / 0.8), 0.2, 1.2), h1 = lob ? 6 : clamp(foe.art.h * 0.5, 14, 50);
      const to = lob ? along(foe.track, foe.d + foe.speed * dur) : foe;
      this.loose(t, to.x, to.y, h1);
      const m = this.launch(t, { kind: t.kind, level: t.tier, sx: t.x, sy: t.y, tx: to.x, ty: to.y, t: 0, dur, h1 });
      m.foe = lob ? null : foe; m.splash = (t.def.splash || 40) / 0.8;
      this.shots.push(m);
    }
    for (const w of this.wrecks) w.keep.step(dt);
    this.wrecks = this.wrecks.filter((w) => !w.keep.done);
    for (const m of this.shots) {
      m.t += dt / m.dur;
      if (m.foe && Math.hypot(m.foe.x - m.tx, m.foe.y - m.ty) < 80) { m.tx = m.foe.x; m.ty = m.foe.y; }
      if (m.t < 1) { this.stepShot(m, dt); continue; }
      if (m.foe) { this.impact(m.kind, m.level, m.tx, m.ty, m.h1, m.foe, { x: m.sx, y: m.sy }); m.foe.flash = 0.7; m.foe.actor.react(0.7); }
      else {
        this.blast(m.kind, m.level, m.tx, m.ty, m.splash);
        for (const f of list) if (Math.hypot(f.x - m.tx, f.y - m.ty) < m.splash) { f.flash = 0.7; f.actor.react(0.8); }
      }
    }
    this.shots = this.shots.filter((m) => m.t < 1);
    this.stepExtras(dt);
  }

  // Large marks follow the lie of the land.
  drape(s, x, y, c, n, st, lift) {
    const N = 8, P = [];
    for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++) {
      const u = (i / N) * 2 - 1, v = (j / N) * 2 - 1, px = x + u * c - v * n, py = y + u * n + v * c;
      P.push([px, this.gy(px, py) + lift, py]);
    }
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const o = j * (N + 1) + i;
      this.under.quad3(P[o], P[o + 1], P[o + N + 2], P[o + N + 1], lerp(s.u0, s.u1, i / N), lerp(s.v0, s.v1, j / N), lerp(s.u0, s.u1, (i + 1) / N), lerp(s.v0, s.v1, (j + 1) / N), st);
    }
  }
  reach(t, strong) {
    const g = this.reduced ? 1 : Math.min(1, (this.time - t.born) / 0.25), R = t.range * (0.85 + 0.15 * g);
    const c = t.valid === false ? [1, 0.4, 0.3] : t.kind === BANNER ? [1, 0.82, 0.45] : t.kind === BARRACKS ? [0.7, 0.85, 1] : [1, 0.93, 0.7];
    const a = (strong ? 0.9 : 0.6) * g;
    this.flat("fx-range", t.x, t.y, R * 2, this.style(c[0], c[1], c[2], a, 0.15), 0, 3);
    // a darker edge keeps the ring readable on snow
    const snow = this.land.look.snow;
    this.hoop(t.x, t.y, R * 0.985, strong ? 18 : 13, this.style(0.2, 0.12, 0.08, a * (snow ? 0.6 : 0.3)));
    this.hoop(t.x, t.y, R * 0.985, strong ? 9 : 6, this.style(c[0], c[1], c[2], a, snow ? 0.2 : 0.6));
    // the stretch of road it covers
    if (!strong || t.valid === false || t.kind === BANNER) return;
    if (t.cover?.x !== t.x || t.cover?.y !== t.y) t.cover = { x: t.x, y: t.y, pts: this.covered(t) };
    for (const [x0, y0, x1, y1] of t.cover.pts) this.line(x0, y0, x1, y1, 30, this.style(1, 0.8, 0.35, 0.4 * g, snow ? 0.4 : 1));
  }
  covered(t) {
    const out = [], seen = new Set();
    for (const P of this.stage.v.lanes) for (let d = 0; d < P.len - 12; d += 12) {
      const a = along(P, d), b = along(P, d + 12), key = `${Math.round(a.x / 8)},${Math.round(a.y / 8)}`;
      if (seen.has(key) || Math.hypot((a.x + b.x) / 2 - t.x, (a.y + b.y) / 2 - t.y) > t.range) continue;
      seen.add(key); out.push([a.x, a.y, b.x, b.y]);
    }
    return out;
  }

  ambient(dt) {
    const L = this.stage, look = L.land.look, S = this.solids, sc = this.scene, T = this.time;
    const amb = this.reduced ? 0 : this.quality === "low" ? 0.4 : 1;
    this.emitT += dt * amb;
    const smoke = L.land.lookName === "ridge" ? [0.62, 0.58, 0.58] : [0.92, 0.9, 0.9];
    while (this.emitT > 0.1) {
      this.emitT -= 0.1;
      for (const m of sc.marks) {
        if (m.kind === "smoke" && Math.random() < 0.25) this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x: m.x, y: m.y, h: m.up, vx: rand(6, 12), vy: rand(-2, 4), vh: rand(10, 16), life: rand(3, 4.5), size: 10, grow: 4, col: smoke, a: 0.32, rot: rand(0, 6), vr: 0.3, fadeIn: 0.15 });
        else if (m.kind === "forge" && Math.random() < 0.5) this.ember(m.x, m.y, m.up + 4);
      }
      for (const f of L.land.falls) if (Math.random() < 0.5) {
        const x = f.x + rand(-f.w, f.w), y = f.y + rand(6, 20);
        this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x, y, h: f.low - this.gy(x, y) + 6, vx: rand(-8, 8), vy: rand(4, 14), vh: rand(6, 16), life: rand(1.2, 2.2), size: rand(14, 24), grow: 2.4, col: [0.95, 0.98, 1], a: 0.3, rot: rand(0, 6), fadeIn: 0.3 });
      }
    }
    for (const m of sc.marks) {
      const f = 0.85 + Math.sin(T * 13 + m.x) * 0.1 + Math.sin(T * 7.1 + m.y) * 0.08;
      if (m.kind === "torch") { this.halo(m.x, m.y, m.up + 6, 46 * f, [1, 0.55, 0.18], 0.4); S.stand("flame", m.x, m.h - 1, m.y, 5, 17 * f, [1, 0.6, 0.2], { seed: m.x * 0.01, time: T }); }
      else if (m.kind === "forge") this.halo(m.x, m.y, m.up, 80 * f, [1, 0.5, 0.15], 0.35);
      else if (m.kind === "glow") this.halo(m.x, m.y, m.up, 110, [0.35, 0.7, 1], 0.18 * (0.8 + Math.sin(T * 1.6 + m.x) * 0.2));
    }
    if (this.reduced) return;
    const n = this.quality === "low" ? this.motes.length / 3 : this.motes.length;
    for (let i = 0; i < n; i++) {
      const m = this.motes[i];
      m.life += dt;
      if (look.snow) {
        m.x += (14 + Math.sin(m.life * 0.9 + m.ph) * 12) * m.sp * dt; m.h -= 36 * m.sp * dt;
        if (m.h < 0) { m.h = 320; m.x = rand(-100, 1380); m.y = rand(-100, 820); }
        const r = (2.5 + m.sp * 3) * 1.8;
        this.air("fx-glow", m.x, m.y, m.h, r, r, this.style(1, 1, 1, 0.9));
        continue;
      }
      m.x += (m.leaf ? 22 : 6) * m.sp * dt; m.y += Math.sin(m.life * 0.7 + m.ph) * 6 * dt + (m.leaf ? 8 * dt : 0);
      if (m.leaf) { m.h -= 10 * dt; if (m.h < 2) m.h = 140; }
      if (m.x > 1380 || m.y > 860) { m.x = m.leaf ? rand(-100, 600) : -100; m.y = rand(-100, 700); }
      if (m.leaf) S.tumble("leaf", m.x, this.gy(m.x, m.y) + m.h, m.y, 8, m.life * 3 + m.ph, m.ph, look.leaf);
      else this.halo(m.x, m.y, m.h, 6, [1, 0.92, 0.65], (0.5 + 0.5 * Math.sin(m.life * 2 * m.sp + m.ph)) * 0.55);
    }
    if ((this.birdT -= dt) <= 0) {
      this.birdT = rand(14, 24);
      const y0 = rand(100, 500), k = 3 + ((Math.random() * 3) | 0);
      for (let i = 0; i < k; i++) this.birds.push({ x: -200 - i * 26, y: y0 + (i % 2 ? 1 : -1) * i * 12, h: 220 + rand(-10, 10), ph: rand(0, 6) });
    }
    for (const b of this.birds) {
      b.x += 80 * dt; b.y -= 10 * dt; b.ph += dt * 9;
      this.flat("fx-shadow", b.x + 120, b.y + 90, 16, this.style(0.1, 0.08, 0.2, 0.15));
      S.along("bird", b.x, b.h, b.y, 1, 0, -0.12, 24, null, { time: b.ph });
    }
    this.birds = this.birds.filter((b) => b.x < 1500);
  }

  // Arrows march out of each entrance, and the flyers' way hangs in the air.
  routes(v, a) {
    const T = this.reduced ? 0.6 : this.time, S = this.solids;
    v.lanes.forEach((P, i) => {
      for (let k = 0; k < 5; k++) {
        const u = (T * 0.4 + k / 5) % 1, p = along(P, 30 + u * 200), f = Math.sin(u * Math.PI) * a;
        S.stand("chev", p.x, this.gy(p.x, p.y) + 2, p.y, 13, 13, [1, 0.8, 0.4], { yaw: Math.atan2(p.dx, p.dy), a: 0.9 * f });
      }
      const s = along(P, 20);
      this.flat("fx-glow", s.x, s.y, 110, this.style(1, 0.42, 0.25, (0.4 + Math.sin(T * 4 + i) * 0.1) * a, 1));
    });
    const K = v.sky;
    if (K?.len > 100) {
      for (let d = (T * 30) % 40; d < K.len - 20; d += 40) {
        const p = along(K, d), f = a * clamp(Math.min(d, K.len - d) / 60, 0, 1);
        this.flat("fx-dot", p.x, p.y, 10, this.style(0.08, 0.12, 0.3, 0.3 * f));
        S.stand("gem", p.x, this.gy(p.x, p.y) + 60, p.y, 6, 6, [0.75, 0.9, 1], { a: f * 0.9, yaw: T * 2 + d });
      }
    }
  }

  // ui: { armed, hover, focus }
  drawScout(v, w, h, dt, ui) {
    const L = this.stage, gl = this.gl, sc = this.scene, skin = this.skin, cam = this.cam, low = this.quality === "low";
    this.use(L);
    this.size(w, h);
    const sdt = this.reduced ? 0 : dt;
    this.time += sdt; this.frameDt = sdt || 1e-4;
    this.sync(v);
    this.buildFade = this.reduced ? (ui.armed ? 1 : 0) : this.buildFade + ((ui.armed ? 1 : 0) - this.buildFade) * Math.min(1, dt * 10);
    const list = this.walkers(L, low ? 6 : PARADE.length);
    this.march(list, sdt);
    this.fight(sdt, list);
    if (this.ghost?.keep) this.ghost.keep.step(sdt);
    this.stepFx(sdt);

    for (const B of [this.under, this.aloft]) { B.begin(); B.space(cam.vp, true); B.use(this.atlasTex); }
    skin.clear();
    const g = this.ghost, focus = g || this.towers.get(ui.focus) || [...this.towers.values()].pop();
    const px = cam.scale * this.dpr, bias = low ? 1 : 0;
    this.plots(v, this.buildFade);
    for (const p of v.plots) {
      if (p.used) continue;
      const hov = ui.hover === p ? 1 : 0, a = Math.max(this.buildFade * (this.reduced ? 0.7 : 0.6 + Math.sin(this.time * 4 + p.i) * 0.25), hov * 0.9);
      if (a > 0.02) { this.flat("fx-glow", p.x, p.y, 90, this.style(1, 0.8, 0.35, a * 0.3, 1), 0, 5); this.flat("fx-ring", p.x, p.y, 78, this.style(1, 0.85, 0.45, a * 0.8, 1), 0, 5); }
    }
    if (!ui.bare) this.routes(v, g ? 0.5 : 1);
    this.drawDecals();
    for (const t of this.towers.values()) {
      if (t.sim === ui.lifted) continue;
      this.reach(t, t === focus);
      this.flat("fx-shadow", t.x, t.y, t.half * 3, this.style(0.1, 0.07, 0.12, 0.45));
      t.lod = clamp((t.top * px > 120 ? 0 : 1) + bias, 0, 2); t.detail = low ? 0.5 : 0.9;
      this.placeKeep(t, skin);
      this.drawKeepGlow(t);
      // a tower still on its way shows as a column of light
      if (!t.keep) this.solids.stand("pillar", t.x, this.gy(t.x, t.y), t.y, 26, 110, [1, 0.85, 0.5], { a: 0.7, time: this.time });
    }
    for (const t of this.wrecks) this.placeKeep(t, skin);
    if (g) this.reach(g, true);
    for (const a of list) {
      a.lit = !!g && g.valid && g.kind !== BANNER && Math.hypot(a.x - g.x, a.y - g.y) <= g.range;
      this.flat("fx-shadow", a.x, a.y, a.art.h, this.style(0.1, 0.07, 0.12, 0.45));
      if (a.lit) this.flat("fx-ring", a.x, a.y, a.art.h * 1.3, this.style(1, 0.85, 0.45, 0.9, 1));
      this.enlist(a, clamp((a.art.h * px > 130 ? 0 : a.art.h * px > 50 ? 1 : 2) + bias, 0, 2));
    }
    for (const a of this.allies) if (a.wait <= 0) { this.flat("fx-shadow", a.x, a.y, 30, this.style(0.1, 0.07, 0.12, 0.45)); this.enlist(a, 1 + bias); }
    for (const m of this.shots) this.drawShot(m);
    for (const m of this.extras) this.drawShot(m);
    this.drawShells(); this.drawBeams(); this.drawParts();
    this.ambient(sdt);

    sc.moving = !low && !!sc.sm2;
    if (sc.moving) sc.castMoving((vp) => skin.draw(skin.depth, (u) => gl.uniformMatrix4fv(u.uVP, false, vp), true, false, { lighter: 1 }));
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, w, h);
    const E = sc.env, hz = L.land.look.haze;
    gl.clearColor(hz[0], hz[1], hz[2], 1); gl.clear(gl.COLOR_BUFFER_BIT);
    E.air = [0, 0, this.time, low ? 0 : 1]; E.sky = [0, 0, 0, 0]; E.wind = this.reduced ? 0 : 1;
    this.lamps();
    const look = [[cam.at[0], 0, cam.at[2], 160]];
    if (focus) look.push([focus.x, 30, focus.y, 40]);
    sc.occlude(cam, this.reduced ? 1 : dt, look, Math.abs(Math.sin(cam.now.yaw / 2)) > 0.2 || cam.now.pitch < 0.68);
    sc.draw(cam, sdt);
    this.under.flush();
    const lit = this.lighter();
    skin.draw(skin.prog, lit, true, false, { only: (m) => !!m.tower });
    if (!low) skin.draw(skin.ghost, (u) => { gl.uniformMatrix4fv(u.uVP, false, cam.vp); gl.uniform3f(u.uGhost, 1, 0.55, 0.4); }, true, true, { only: (m) => !m.tower, func: gl.GREATER, lighter: 2 });
    skin.draw(skin.prog, lit, false, false, { only: (m) => !m.tower });
    skin.clear();
    const env = { vp: cam.vp, sun: SUN, eye: cam.eye, key: L.land.look.key, amb: [1, 1, 1] };
    this.solids.draw(env);
    if (g?.keep) { this.placeKeep(g, skin, { cover: 0.72, tint: g.valid ? [0.6, 1, 0.6, 0.22] : [1, 0.3, 0.25, 0.6], lod: 0 }); skin.drawGlass(lit); }
    this.aloft.flush();
    this.solids.draw(env, true);
    return this.canvas;
  }
}
Object.assign(Scout.prototype, fx, volley);
