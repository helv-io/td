// Hosts the battlefield's effects and tower fire away from the battlefield:
// on the compendium's diorama and in the unlock reveal. The mixins run in
// their own units; `k` of those make one unit of the scene that hosts them.
import { TINTS } from "./art3.js";
import { Batch, texture } from "./gl2d.js";
import { Solids } from "./solids3.js";
import { fx, DUST } from "./fx3.js";
import { volley, TOWER_SCALE, MAGE, muzzleOf } from "./volley3.js";

const { FROST, STORM, VENOM, GOLD, HOLY } = TINTS;
const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const lerp = (a, b, t) => a + (b - a) * t;
// battlefield units per simulation unit
export const SIM = 1.25;

// Every effect sprite of the atlas, gathered on a smaller sheet.
const sheets = new WeakMap();
function sheet(atlas) {
  if (sheets.has(atlas)) return sheets.get(atlas);
  const list = Object.entries(atlas.sprites).filter(([k]) => /^(fx|p)-/.test(k))
    .map(([k, s]) => { const f = Math.min(1, (k === "fx-range" ? 384 : 256) / Math.max(s.w, s.h)); return { k, s, w: Math.ceil(s.w * f), h: Math.ceil(s.h * f) }; })
    .sort((a, b) => b.h - a.h);
  const W = 1024, out = {};
  let x = 2, y = 2, row = 0;
  for (const e of list) {
    if (x + e.w + 2 > W) { x = 2; y += row + 4; row = 0; }
    e.x = x; e.y = y; x += e.w + 4; row = Math.max(row, e.h);
  }
  const H = Math.ceil((y + row + 2) / 64) * 64, c = document.createElement("canvas");
  c.width = W; c.height = H;
  const g = c.getContext("2d");
  for (const e of list) {
    g.drawImage(atlas.image, e.s.x, e.s.y, e.s.w, e.s.h, e.x, e.y, e.w, e.h);
    out[e.k] = { w: e.w, h: e.h, u0: e.x / W, v0: e.y / H, u1: (e.x + e.w) / W, v1: (e.y + e.h) / H };
  }
  sheets.set(atlas, { c, S: out });
  return sheets.get(atlas);
}

const nothing = () => {};
const blank = { w: 1, h: 1, u0: 0, v0: 0, u1: 1, v1: 1 };
// A sprite the atlas lacks is drawn as nothing.
const spare = (S) => new Proxy(S, { get: (o, k) => o[k] || blank });

// With `gl` and `atlas` the host can draw; without them it only runs.
export function makeHost({ gl = null, atlas = null, quality = "high", reduced = false, k = TOWER_SCALE } = {}) {
  const H = Object.assign({}, fx, volley, extra, {
    k, quality, reduced, time: 0, frameDt: 0.016, dusk: 0, ward: 0,
    gy: () => 0,
    cam: { vp: new Float32Array(16), eye: [0, 300, 600], view: { r: [1, 0, 0], u: [0, 1, 0], f: [0, 0, -1] }, focal: 1200 },
    towers: new Map(),
  });
  if (gl && atlas) {
    const { c, S } = sheet(atlas);
    H.S = spare(S); H.tex = texture(gl, c);
    H.under = new Batch(gl); H.aloft = new Batch(gl); H.solids = new Solids(gl);
  } else {
    H.S = spare({});
    H.under = H.aloft = { span: nothing, quad3: nothing, quad: nothing };
    H.solids = Object.assign(Object.create(Solids.prototype), { raw: nothing });
  }
  H.reset();
  return H;
}

// Seconds a shot of `def` flies over `d` battlefield units.
export function flight(def, d) {
  const t = Math.max(0.12, d / SIM / def.speed);
  return def.lob ? Math.max(0.55, t) : t;
}
export const chains = (t) => t.kind === MAGE && t.tier === 4;

const extra = {
  reset() { this.resetFx(); this.shots = []; this.extras = []; this.zones = []; },

  // Takes the camera of the hosting scene.
  look(vp, eye, view, focal) {
    const c = this.cam, k = this.k;
    for (let i = 0; i < 12; i++) c.vp[i] = vp[i] / k;
    for (let i = 12; i < 16; i++) c.vp[i] = vp[i];
    c.eye = [eye[0] * k, eye[1] * k, eye[2] * k]; c.view = view;
    if (focal) c.focal = focal;
  },
  // Lets placeKeep queue towers on a skinner that draws in scene units.
  stand(skin) {
    return { place: (m, o) => { const k = this.k; o.x /= k; o.y /= k; o.z /= k; o.s /= k; skin.place(m, o); } };
  },

  begin() { for (const B of [this.under, this.aloft]) { B.begin(); B.space(this.cam.vp, true); B.use(this.tex); } },
  fill() {
    this.drawDecals();
    this.drawZones();
    for (const m of this.shots) this.drawShot(m);
    for (const m of this.extras) this.drawShot(m);
    this.drawShells();
    this.drawBeams();
    this.drawParts();
  },
  step(dt) {
    this.time += dt; this.frameDt = this.reduced ? 1e-4 : Math.max(dt, 1e-4);
    if (this.shots.length) {
      const landed = [];
      for (const m of this.shots) {
        m.t += dt / m.dur;
        if (m.follow) m.follow(m);
        if (m.t >= 1) landed.push(m); else this.stepShot(m, dt);
      }
      if (landed.length) { this.shots = this.shots.filter((m) => m.t < 1); for (const m of landed) m.land?.(m); }
    }
    this.stepExtras(dt);
    if (this.zones.length) this.stepZones(dt);
    this.stepFx(dt);
  },

  // ---------- a tower's shot ----------
  // Looses at the first of `marks` ({ x, y, h, ... }) and sends the rest of a
  // volley at the others. `land(m, mark)` runs as each shot arrives.
  fire(t, marks, land, o = {}) {
    const d = t.def, a = marks[0];
    this.loose(t, a.x, a.y, a.h);
    t.fired = (t.fired || 0) + 1;
    const freeze = d.freeze > 0 && t.fired % d.freeze === 0;
    for (let i = 0; i < Math.max(1, d.volley); i++) {
      const q = marks[i % marks.length], again = i >= marks.length;
      const dur = (o.dur || flight(d, Math.hypot(q.x - t.x, q.y - t.y))) + (again ? i * 0.04 : 0);
      const to = d.lob && q.ahead ? q.ahead(dur) : q;
      const m = this.launch(t, { kind: t.kind, level: t.tier, sx: t.x, sy: t.y, tx: to.x + (again && d.lob ? rand(-12, 12) : 0), ty: to.y, t: 0, dur, air: !!q.air, freeze, h1: d.lob ? 6 : q.h });
      if (!d.lob && q.track) m.follow = (m) => { const p = q.track(); if (p) { m.tx = p.x; m.ty = p.y; m.h1 = p.h; } };
      m.land = (m) => { this.strike(t, m, q); land?.(m, q); };
      this.shots.push(m);
    }
  },
  // What a shot does where it lands.
  strike(t, m, q) {
    const d = t.def, r = d.splash * SIM;
    if (d.splash > 0) {
      this.blast(m.kind, m.level, m.tx, m.ty, r);
      if (m.freeze) this.freeze(m.tx, m.ty, r);
      if (d.zone) {
        if (this.zones.length > 3) this.zones.shift();
        this.zones.push({ id: rand(0, 6), kind: d.zone, x: m.tx, y: m.ty, r: r * 0.9, t: d.zone_t, life: d.zone_t, slow: d.slow });
      }
    } else this.impact(m.kind, m.level, m.tx, m.ty, m.h1, q.art ? q : null, { x: t.x, y: t.y });
  },
  freeze(x, y, r) {
    this.add({ s: "fx-flake", x, y, h: 26, life: 0.5, size: 40, grow: 1.8, col: FROST, add: 1, a: 0.7, vr: 1.5 });
    this.decal("fx-sigil", x, y, r * 2.2, FROST, 1.0, 0.45);
    for (let i = 0; i < 5; i++) {
      const a = (i / 5) * 6.28 + rand(0, 1), d = r * rand(0.4, 0.9);
      this.stick("spike", x + Math.cos(a) * d, y + Math.sin(a) * d, 0, rand(28, 44), 1.4, { delay: i * 0.03 });
    }
  },
  // One link of the storm mage's lightning.
  arc(from, to, n) {
    const { x, y, h } = to;
    this.zap(from.x, from.y, from.h, x, y, h, { w: n ? 0.8 : 1.3, life: n ? 0.32 : 0.4 });
    if (!n) {
      this.zap(from.x, from.y, from.h, x, y, h, { w: 0.6, life: 0.25, col: [0.6, 0.8, 1] });
      this.wave(x, y, STORM, 50, 0.35, 18); this.decal("fx-cracks", x, y, 80, STORM, 0.6, 0.8);
      this.glow(x, y, h, STORM, 60, 0.25, 0.6);
      this.light(x, y, 150, 0.8, [1, 0.85, 0.5], 0.35);
    }
    this.burst(x, y, h, STORM, n ? 26 : 40, 0.18);
    this.sparks(n ? 3 : 8, x, y, h, STORM, 110, 6);
  },
  storm(t, marks) {
    const a = marks[0];
    this.loose(t, a.x, a.y, a.h);
    t.fired = (t.fired || 0) + 1;
    let from = muzzleOf(t, 0);
    marks.forEach((q, n) => { this.arc(from, q, n); from = q; });
  },

  // ---------- raising and felling ----------
  raiseFx(t, clip, rate = 1) {
    const len = t.keep.play(clip, rate), c = t.keep.m.clips[clip] || {};
    this.burstDust(t.x, t.y, 12, 26);
    if (clip === "upgrade") {
      this.after((c.hit ?? 0.35) * len * 0.6, () => this.sparkle(t, t.tier > 2));
    } else this.after((c.land ?? 0.2) * len, () => this.burstDust(t.x, t.y, 8, 28));
    return len;
  },
  // The burst of an upgrade, gentler than on the battlefield since it is
  // seen up close.
  sparkle(t, grand) {
    const col = (grand && t.lv.col) || GOLD, { x, y, top, half } = t;
    this.ring(x, y, col, half * (grand ? 5 : 4), 0.6, 0.6);
    this.glow(x, y, top * 0.5, col, top * 1.1, 0.45, 0.3);
    this.band(x, y, 6, col, half + 10, half, 0.6, { rise: top, a: 0.7 });
    if (grand) { this.wave(x, y, col, half * 2.6, 0.6, 20, 0.5); this.decal("fx-sigil", x, y, half * 4, col, 1.2, 0.5); this.band(x, y, 6, col, half + 4, half + 14, 0.7, { rise: top * 0.7, delay: 0.12, a: 0.6 }); }
    for (let i = this.many(grand ? 30 : 18, x, y); i > 0; i--) { const a = rand(0, 6.28), r = half * rand(0.8, 1.4); this.add({ s: "fx-star", x: x + Math.cos(a) * r, y: y + Math.sin(a) * r, h: rand(0, top), vh: rand(30, 70), life: rand(0.5, 1), size: rand(8, 15), grow: 0.2, col, add: 1 }); }
  },
  fellFx(t, rate = 1) {
    t.keep.onCue = null;
    const len = t.keep.play("sell", rate);
    this.burstDust(t.x, t.y, 10, 26);
    this.after((t.keep.m.clips.sell?.land ?? 0.55) * len, () => { this.burstDust(t.x, t.y, 14, 24); this.bits(6, "block", t.x, t.y, 14, 8); this.bits(4, "plank", t.x, t.y, 20, 14); });
    return len;
  },

  // ---------- melee ----------
  // Seen from low down, a stroke reads best stood on its edge and drawn a
  // little toward the eye, clear of the body it strikes.
  stroke(x, y, h, yaw, size, col) {
    const f = this.cam.view.f;
    this.slash(x - f[0] * 14, y - f[2] * 14, h - f[1] * 14, yaw, size, col);
    const s = this.shells[this.shells.length - 1];
    s.roll = (Math.random() < 0.5 ? -1 : 1) * rand(0.8, 1.35); s.life = 0.3;
  },
  blow(level, x, y, x2, y2, h = 22, cleave = 0) {
    const dir = Math.atan2(x2 - x, y2 - y), mx = lerp(x, x2, 0.6), my = lerp(y, y2, 0.6);
    const col = level === 3 ? HOLY : level === 4 ? [1, 0.6, 0.35] : [1, 1, 1];
    this.stroke(mx, my, h, dir, level === 4 ? 50 : 38, col);
    if (level === 4) { this.ring(x2, y2, [1, 0.6, 0.3], (cleave || 36) * SIM * 2.2, 0.3, 0.5); this.slash(x, y, h - 2, dir + 2.5, 50, col); }
    if (level === 3 && Math.random() < 0.4) this.pillar(x2, y2, HOLY, 40, 0.35);
    for (let i = 0; i < 3; i++) this.spark(mx, my, h, col, 70, 5);
  },
  claw(x, y, x2, y2, big, h = 22) {
    this.stroke(lerp(x, x2, 0.65), lerp(y, y2, 0.65), h, Math.atan2(x2 - x, y2 - y), big ? 58 : 36, [1, 0.45, 0.35]);
    if (big) { this.ring(x2, y2, DUST, 80, 0.35, 0.5); for (let i = 0; i < 4; i++) this.puff(x2, y2, 4, { size: 14, col: DUST, life: 0.6, sp: 50 }); }
  },

  // ---------- burning ground and plague ----------
  stepZones(dt) {
    const chance = (r) => Math.random() < dt * r * (this.quality === "low" ? 0.6 : 1);
    for (const z of this.zones) {
      z.t -= dt;
      const n = z.r / 50;
      if (z.kind === 1) {
        if (chance(13 * n)) { const a = rand(0, 6.28), r = Math.sqrt(Math.random()) * z.r * 0.75; this.flame(z.x + Math.cos(a) * r, z.y + Math.sin(a) * r, 0, rand(12, 20), rand(0.4, 0.7)); }
        if (chance(8)) this.ember(z.x + rand(-z.r, z.r) * 0.6, z.y + rand(-z.r, z.r) * 0.6, 10);
      } else {
        if (chance(4.5 * n)) this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x: z.x + rand(-z.r, z.r) * 0.6, y: z.y + rand(-z.r, z.r) * 0.6, h: rand(10, 18), vx: rand(-8, 8), vy: rand(-8, 8), vh: 4, life: 1.6, size: rand(30, 42), grow: 1.3, col: [0.55, 0.82, 0.32], a: 0.3, fadeIn: 0.3, rot: rand(0, 6), vr: 0.3 });
        if (chance(10)) this.mote(z.x + rand(-z.r, z.r) * 0.7, z.y + rand(-z.r, z.r) * 0.7, 4, VENOM, 8);
      }
    }
    this.zones = this.zones.filter((z) => z.t > 0);
  },
  drawZones() {
    const T = this.reduced ? 0 : this.time;
    for (const z of this.zones) {
      const a = Math.min(1, z.t / 0.6, (z.life - z.t) / 0.2 + 0.2), R = z.r * 2.3;
      if (z.kind === 1) {
        this.flat("fx-scorch", z.x, z.y, R, this.style(1, 1, 1, 0.55 * a));
        this.flat("fx-glow", z.x, z.y, R * 1.2, this.style(1, 0.45, 0.1, (0.4 + Math.sin(T * 9 + z.id) * 0.08) * a, 1));
      } else {
        this.flat("fx-frost", z.x, z.y, R, this.style(0.45, 0.7, 0.15, 0.6 * a));
        this.flat("fx-glow", z.x, z.y, R * 1.2, this.style(0.4, 0.9, 0.15, 0.25 * a, 1));
      }
    }
  },
};
