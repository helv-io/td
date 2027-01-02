// Effects in the 3D world: marks on the ground, glows and smoke in the air,
// tumbling debris, shells of light and beams. Mixed into whatever hosts a
// fight, the battlefield or a stage. The host supplies `cam` (vp, eye, view),
// `S` (sprites), `under` and `aloft` (batches), `solids`, `gy(x, y)` for the
// height of the ground, `quality`, `reduced` and `time`.
//
// Positions are x east, y south and h above the ground at that point.

const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const out3 = (t) => 1 - (1 - clamp(t, 0, 1)) ** 3;
export const DUST = [0.9, 0.82, 0.68], GOLD = [1.0, 0.8, 0.4], FIRE = [1.0, 0.55, 0.18];

// Debris by the name it was once drawn under: shape, scale, colour.
const BITS = {
  "fx-rock": ["chip", 0.8], "p-rock": ["rock", 0.8], "p-plank": ["plank", 1.5], "p-bone": ["bone", 1.4], "p-coins": ["coin", 0.6],
  "fx-shard": ["shard", 1.1, [0.7, 0.9, 1]], "fx-leaf": ["leaf", 1.2], "fx-meteor": ["ember", 1],
};

export const fx = {
  resetFx() {
    this.parts = []; this.decals = []; this.beams = []; this.lights = []; this.shells = []; this.later = [];
    this.st = { r: 1, g: 1, b: 1, a: 1, flash: 0, add: 0, frost: 0, sil: 0 };
  },

  // How much of an effect to spend at a point: less on low quality, less
  // far from the eye, nothing out of view.
  lod(x, y) {
    const q = this.quality === "low" ? 0.45 : this.quality === "medium" ? 0.7 : 1;
    const e = this.cam.eye, d = Math.hypot(x - e[0], y - e[2], e[1]);
    const px = (this.cam.focal || 1200) / Math.max(1, d) * (this.unit || 1);
    return q * clamp(px / 0.9, 0.4, 1) * (this.crowdK || 1);
  },
  many(n, x, y) { const v = n * this.lod(x, y); return Math.floor(v) + (Math.random() < v % 1 ? 1 : 0); },

  // ---------- primitives ----------
  style(r = 1, g = 1, b = 1, a = 1, add = 0, flash = 0, frost = 0, sil = 0) {
    const s = this.st;
    s.r = r; s.g = g; s.b = b; s.a = a; s.add = add; s.flash = flash; s.frost = frost; s.sil = sil;
    return s;
  },
  // A round mark lying on the ground.
  flat(s, x, y, w, st, rot = 0, lift = 1.5) {
    if (typeof s === "string") s = this.S[s];
    const r = w / 2, c = Math.cos(rot) * r, n = Math.sin(rot) * r;
    if (w > 150 && this.drape) return this.drape(s, x, y, c, n, st, lift);
    this.under.span(x, this.gy(x, y) + lift, y, c, 0, n, n, 0, -c, s, st);
  },
  flatRot(s, x, y, size, rot, st) { this.flat(s, x, y, size, st, rot); },
  // A glow or puff facing the eye, drawn a little toward it so that what it
  // surrounds does not cut it.
  air(s, x, y, h, w, hh, st, rot = 0) {
    if (typeof s === "string") s = this.S[s];
    const { r, u, f } = this.cam.view, hw = w / 2, hv = hh / 2;
    let rx = r[0] * hw, ry = r[1] * hw, rz = r[2] * hw, ux = u[0] * hv, uy = u[1] * hv, uz = u[2] * hv;
    if (rot) {
      const c = Math.cos(rot), n = Math.sin(rot);
      rx = (r[0] * c - u[0] * n) * hw; ry = (r[1] * c - u[1] * n) * hw; rz = (r[2] * c - u[2] * n) * hw;
      ux = (u[0] * c + r[0] * n) * hv; uy = (u[1] * c + r[1] * n) * hv; uz = (u[2] * c + r[2] * n) * hv;
    }
    const k = Math.min(Math.max(Math.abs(hw), hv) * 0.6, 40);
    this.aloft.span(x - f[0] * k, this.gy(x, y) + h - f[1] * k, y - f[2] * k, rx, ry, rz, ux, uy, uz, s, st);
  },
  halo(x, y, h, size, col, a = 0.85, s = "fx-glow") { this.air(s, x, y, h, size, size, this.style(col[0], col[1], col[2], a, 1)); },
  // A streak from one point to another, turned to face the eye. `slice`
  // samples only the middle of the sprite, for an even beam.
  seg(name, x0, y0, h0, x1, y1, h1, w, st, slice = false, w1 = w) {
    const s = this.S[name], Y0 = this.gy(x0, y0) + h0, Y1 = this.gy(x1, y1) + h1, e = this.cam.eye;
    const dx = x1 - x0, dy = Y1 - Y0, dz = y1 - y0, vx = e[0] - x0, vy = e[1] - Y0, vz = e[2] - y0;
    let ox = dy * vz - dz * vy, oy = dz * vx - dx * vz, oz = dx * vy - dy * vx;
    const n = (Math.hypot(ox, oy, oz) || 1) * 2; ox /= n; oy /= n; oz /= n;
    const u0 = slice ? (s.u0 + s.u1) / 2 : s.u0, u1 = slice ? u0 : s.u1;
    this.aloft.quad3([x0 + ox * w, Y0 + oy * w, y0 + oz * w], [x1 + ox * w1, Y1 + oy * w1, y1 + oz * w1], [x1 - ox * w1, Y1 - oy * w1, y1 - oz * w1], [x0 - ox * w, Y0 - oy * w, y0 - oz * w], u0, s.v0, u1, s.v1, st);
  },
  // A streak lying on the ground.
  line(x0, y0, x1, y1, w, st, name = "fx-glow") {
    const s = this.S[name], u = (s.u0 + s.u1) / 2, dx = x1 - x0, dy = y1 - y0, n = (Math.hypot(dx, dy) || 1) * 2 / w, ox = -dy / n, oy = dx / n;
    const a = this.gy(x0, y0) + 2, b = this.gy(x1, y1) + 2;
    this.under.quad3([x0 + ox, a, y0 + oy], [x1 + ox, b, y1 + oy], [x1 - ox, b, y1 - oy], [x0 - ox, a, y0 - oy], u, s.v0, u, s.v1, st);
  },
  // A ring of even thickness lying on the ground, or `h` above it.
  hoop(x, y, r, w, st, h = 0, from = 0, to = 1) {
    const s = this.S["fx-glow"], u = (s.u0 + s.u1) / 2, n = r > 80 ? 56 : 28, B = h ? this.aloft : this.under, g0 = this.gy(x, y);
    const r0 = Math.max(0, r - w / 2), r1 = r + w / 2;
    const P = (a, q) => { const px = x + Math.cos(a) * q, py = y + Math.sin(a) * q; return [px, (h ? g0 + h : this.gy(px, py) + 2), py]; };
    let A = P(from * 6.2832, r0), C0 = P(from * 6.2832, r1);
    const m = Math.max(2, Math.ceil(n * (to - from)));
    for (let i = 1; i <= m; i++) {
      const a = lerp(from, to, i / m) * 6.2832, C = P(a, r0), D = P(a, r1);
      B.quad3(C0, D, C, A, u, s.v0, u, s.v1, st);
      A = C; C0 = D;
    }
  },
  W3(x, y, h) { return [x, this.gy(x, y) + h, y]; },

  // ---------- spawning ----------
  add(p) {
    const cap = this.quality === "low" ? 260 : this.quality === "medium" ? 600 : 1100;
    if (this.parts.length >= cap) return p;
    p.age = 0;
    p.vx ||= 0; p.vy ||= 0; p.vh ||= 0; p.g ||= 0; p.drag ||= 0; p.rot ||= 0; p.vr ||= 0;
    p.grow ??= 1; p.a ??= 1; p.add ??= 0; p.col ||= [1, 1, 1];
    const bit = p.s && BITS[p.s];
    if (bit) { p.m = bit[0]; p.size *= bit[1]; if (bit[2]) p.col = bit[2]; p.seed = rand(0, 9); p.s = null; }
    this.parts.push(p);
    return p;
  },
  // Runs `fn` after `t` seconds of battle time.
  after(t, fn) { if (t <= 0) fn(); else this.later.push({ t, fn }); },
  puff(x, y, h, o = {}) {
    const ang = rand(0, 6.28), sp = (o.sp ?? 20) * rand(0.4, 1);
    return this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x, y, h, vx: Math.cos(ang) * sp + (o.vx || 0), vy: Math.sin(ang) * sp + (o.vy || 0), vh: o.vh ?? rand(8, 22), drag: 2.5, life: o.life ?? 0.8, size: o.size ?? 14, grow: o.grow ?? 2.1, col: o.col || [0.8, 0.75, 0.7], a: o.a ?? 0.7, rot: rand(0, 6), vr: rand(-1, 1), fadeIn: 0.1 });
  },
  spark(x, y, h, col, sp = 90, size = 6, life) {
    const ang = rand(0, 6.28), v = sp * rand(0.3, 1);
    this.add({ s: "fx-glow", x, y, h, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v, vh: rand(20, sp * 1.3), g: 220, life: life ?? rand(0.25, 0.55), size: size * rand(0.7, 1.3), grow: 0.3, col, add: 1 });
  },
  sparks(n, x, y, h, col, sp, size, life) { for (let i = this.many(n, x, y); i > 0; i--) this.spark(x, y, h, col, sp, size, life); },
  // A spray of sparks along a direction.
  spray(n, x, y, h, dx, dy, dh, col, sp = 120, size = 6, spread = 0.5) {
    for (let i = this.many(n, x, y); i > 0; i--) {
      const v = sp * rand(0.4, 1.1);
      this.add({ s: "fx-glow", x, y, h, vx: (dx + rand(-spread, spread)) * v, vy: (dy + rand(-spread, spread)) * v, vh: (dh + rand(-spread, spread)) * v, g: 160, drag: 1.5, life: rand(0.2, 0.5), size: size * rand(0.7, 1.3), grow: 0.3, col, add: 1, streak: 1 });
    }
  },
  // Motes drawn in toward a point.
  gather(n, x, y, h, col, r = 40, life = 0.35, size = 8) {
    for (let i = this.many(n, x, y); i > 0; i--) {
      const a = rand(0, 6.28), b = rand(-1, 1), c = Math.sqrt(1 - b * b), ox = Math.cos(a) * c * r, oy = Math.sin(a) * c * r, oh = b * r;
      this.add({ s: "fx-glow", x: x + ox, y: y + oy, h: h + oh, vx: -ox / life, vy: -oy / life, vh: -oh / life, life, size, grow: 0.4, col, add: 1, fadeIn: 0.4, streak: 1 });
    }
  },
  ember(x, y, h, col = FIRE) {
    this.add({ s: "fx-glow", x: x + rand(-8, 8), y: y + rand(-8, 8), h, vx: rand(-10, 14), vy: rand(-10, 10), vh: rand(25, 60), life: rand(0.5, 1.1), size: rand(4, 7), grow: 0.2, col, add: 1 });
  },
  mote(x, y, h, col, size = 7) {
    this.add({ s: "fx-glow", x, y, h, vx: rand(-6, 6), vy: rand(-6, 6), vh: rand(14, 34), life: rand(0.6, 1.1), size, grow: 0.2, col, add: 1 });
  },
  twinkle(x, y, h, col, size = 12, life = 0.6, vh = 14) {
    this.add({ s: "fx-star", x, y, h, vh, life, size, grow: 0.2, col, add: 1, fadeIn: 0.15 });
  },
  flame(x, y, h, size, life = 0.5, col) {
    if (this.shells.length < 160) this.shells.push({ type: "flame", x, y, h, size, life, age: 0, col: col || [1, 0.6, 0.2], seed: rand(0, 9) });
  },
  debris(s, x, y, h, size, o = {}) {
    const ang = rand(0, 6.28), v = rand(40, 110) * (o.sp || 1);
    return this.add({ s: BITS[s] ? s : null, m: BITS[s] ? null : s, seed: rand(0, 9), x, y, h, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v, vh: rand(100, 190) * (o.up || 1), g: 460, life: rand(0.6, 0.9) * (o.life || 1), size: size * rand(0.7, 1.2), rot: rand(0, 6), vr: rand(-12, 12), col: o.col, glow: o.glow, burn: o.burn });
  },
  bits(n, s, x, y, h, size, o) { for (let i = this.many(n, x, y); i > 0; i--) this.debris(s, x, y, h, size, o); },
  icon(s, x, y, h, size) { this.add({ s, x, y, h, vh: 26, life: 0.8, size, grow: 1.15, fadeIn: 0.15, icon: 1 }); },
  glow(x, y, h, col, size, life = 0.25, a = 0.9) { this.add({ s: "fx-glow", x, y, h, life, size, grow: 1.5, col, add: 1, a }); },
  burst(x, y, h, col, size, life = 0.18) { this.add({ s: "fx-burst", x, y, h, life, size: size * 0.85, grow: 1.3, col, add: 1, a: 0.8, rot: rand(0, 3) }); },
  // A sword stroke swept about the heading `yaw`.
  slash(x, y, h, yaw, size, col) {
    this.shells.push({ type: "arc", x, y, h, yaw, size: size * 0.55, life: 0.24, age: 0, col, roll: rand(-0.9, 0.9), flip: Math.random() < 0.5 });
  },
  pillar(x, y, col, size, life) {
    this.shells.push({ type: "pillar", x, y, h: 0, size, life, age: 0, col, seed: rand(0, 9) });
    this.add({ s: "fx-glow", x, y, h: size * 0.3, life, size: size * 0.8, grow: 1.2, col, add: 1, a: 0.35, fadeIn: 0.15 });
  },
  // A ball of fire that swells and burns out.
  fireball(x, y, h, size, life = 0.5, col = [1, 0.6, 0.2], o = {}) {
    if (this.shells.length < 200) this.shells.push({ type: "ball", x, y, h, size, life, age: -(o.delay || 0), col, seed: rand(0, 9), rise: o.rise ?? size * 0.6, vx: o.vx || 0, vy: o.vy || 0, a: o.a ?? 1 });
  },
  // A wall of light rolling outward over the ground.
  wave(x, y, col, r, life = 0.45, tall = 24, a = 0.8) { this.shells.push({ type: "wave", x, y, h: 0, size: r, tall, life, age: 0, col, a, seed: rand(0, 9) }); },
  bubble(x, y, h, col, r, life = 0.4, a = 0.8) { this.shells.push({ type: "dome", x, y, h, size: r, life, age: 0, col, a }); },
  // A ring of light about an axis, swelling or closing.
  band(x, y, h, col, r0, r1, life = 0.35, o = {}) { this.shells.push({ type: "band", x, y, h, r0, r1, life, age: -(o.delay || 0), col, a: o.a ?? 0.9, d: o.d || [0, 1, 0], rise: o.rise || 0 }); },
  // A jet of fire from a point along a direction.
  jet(x, y, h, dx, dy, dh, len, r, col = [1, 0.6, 0.2], life = 0.3) { this.shells.push({ type: "jet", x, y, h, d: [dx, dh, dy], len, r, life, age: 0, col, seed: rand(0, 9) }); },
  // Something solid left standing or stuck for a while.
  stick(m, x, y, h, size, life, o = {}) { if (this.shells.length < 200) this.shells.push({ type: "stick", m, x, y, h, size, life, age: -(o.delay || 0), yaw: o.yaw ?? rand(0, 6.28), d: o.d, col: o.col, glow: o.glow || 0, tall: o.tall || 1 }); },
  ring(x, y, col, size, life = 0.4, a = 0.55) { this.decals.push({ s: "fx-ring", x, y, size, from: 0.2, life, age: 0, col, add: 1, a }); },
  decal(s, x, y, size, col, life, a) { if (this.decals.length < 60) this.decals.push({ s, x, y, size, life, age: 0, col, add: 1, a, hold: true, rot: rand(0, 6) }); },
  mark(s, x, y, size, life, a, col = [1, 1, 1]) { if (this.decals.length < 60) this.decals.push({ s, x, y, size, life, age: 0, col, a, hold: true, rot: rand(0, 6) }); },
  light(x, y, r, i, col, life = 0.4, h = 30) { this.lights.push({ x, y, h, r, i, col, life, age: 0 }); },
  zap(x, y, h, x2, y2, h2, o = {}) { this.beams.push({ type: "zap", x, y, h, x2, y2, h2, age: 0, life: o.life || 0.32, seed: rand(0, 100), w: o.w || 1, col: o.col }); },
  ray(x, y, h, x2, y2, h2, col, w = 6, life = 0.3, o = {}) { const b = { type: "ray", x, y, h, x2, y2, h2, col, w, age: 0, life, seed: rand(0, 9), ...o }; this.beams.push(b); return b; },

  burstDust(x, y, n, r = 22) {
    n = Math.max(3, this.many(n, x, y));
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * 6.28;
      this.add({ s: "fx-smoke" + (i % 3), x: x + Math.cos(ang) * r, y: y + Math.sin(ang) * r, h: 6, vx: Math.cos(ang) * 50, vy: Math.sin(ang) * 50, vh: rand(5, 18), drag: 3, life: rand(0.5, 0.9), size: rand(14, 22), grow: 2, col: [0.86, 0.76, 0.6], a: 0.75, rot: rand(0, 6) });
    }
  },
  burstSparkle(x, y, top, grand) {
    const col = grand || GOLD;
    this.ring(x, y, col, grand ? 200 : 130, 0.6);
    this.glow(x, y, top * 0.5, col, grand ? 160 : 120, 0.5, grand ? 0.6 : 0.8);
    this.band(x, y, 6, col, 40, 30, 0.6, { rise: top });
    if (grand) { this.pillar(x, y, col, 130, 0.9); this.decal("fx-sigil", x, y, 150, col, 1.2, 0.8); this.wave(x, y, col, 90, 0.6); }
    for (let i = this.many(grand ? 30 : 18, x, y); i > 0; i--) this.add({ s: "fx-star", x: x + rand(-30, 30), y: y + rand(-30, 30), h: rand(0, top), vh: rand(30, 80), life: rand(0.5, 1), size: rand(8, 16), grow: 0.2, col, add: 1 });
  },
  explode(x, y, m = 1, col = [1, 0.6, 0.22]) {
    this.glow(x, y, 14, col, 100 * m, 0.3, 0.55);
    this.fireball(x, y, 14 * m, 24 * m, 0.5, col);
    if (m > 0.7) for (let i = 0; i < 2; i++) this.fireball(x + rand(-14, 14) * m, y + rand(-14, 14) * m, rand(10, 24) * m, 15 * m, 0.45, col, { delay: 0.06 + i * 0.05 });
    this.ring(x, y, [1, 0.7, 0.4], 120 * m, 0.35);
    if (m >= 0.8) this.wave(x, y, col, 55 * m, 0.35, 16 * m, 0.6);
    this.mark("fx-scorch", x, y, 60 * m, 3, 0.35);
    this.light(x, y, 150 * m, 1.1, col, 0.5);
    const n = Math.max(2, this.many(5 * Math.min(m, 1.6), x, y));
    for (let i = 0; i < n; i++) {
      const ang = rand(0, 6.28), v = rand(10, 60) * m;
      this.add({ s: "fx-smoke" + (i % 3), x, y, h: rand(6, 18), vx: Math.cos(ang) * v, vy: Math.sin(ang) * v, vh: rand(20, 70), drag: 3, life: rand(0.3, 0.55), size: rand(18, 30) * m, grow: 1.7, col: [col[0], col[1] * rand(0.8, 1.15), col[2]], add: 0.85, a: 0.5, rot: rand(0, 6), vr: rand(-3, 3) });
    }
    for (let i = 0; i < n; i++) this.puff(x + rand(-14, 14) * m, y + rand(-14, 14) * m, rand(8, 24), { size: rand(16, 26) * m, col: [0.42, 0.37, 0.35], life: rand(0.7, 1.3), vh: rand(18, 40), sp: 40, a: 0.5 });
    for (let i = this.many(12 * m, x, y); i > 0; i--) this.spark(x, y, 10, [1, rand(0.5, 0.8), 0.2], 130 * Math.min(m, 1.5), 7, rand(0.4, 0.9));
    this.bits(4, "chip", x, y, 8, 5);
  },
  quake(x, y, r) {
    this.ring(x, y, [1, 0.9, 0.7], r * 2.3, 0.4, 0.6);
    this.mark("fx-scorch", x, y, r * 1.1, 2.5, 0.3);
    this.burst(x, y, 12, [1, 0.9, 0.7], r * 1.1, 0.16);
    const n = Math.max(5, this.many(8 + r / 10, x, y));
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * 6.28, v = r * rand(1.2, 2);
      this.add({ s: "fx-smoke" + (i % 3), x, y, h: 8, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v, vh: rand(8, 30), drag: 3.2, life: rand(0.6, 1.1), size: rand(16, 26), grow: 2.2, col: [0.85, 0.74, 0.58], a: 0.8, rot: rand(0, 6) });
    }
    this.bits(n * 0.6, "chip", x, y, 8, 6);
    this.bits(n * 0.25, "rock", x, y, 8, 8);
  },

  // ---------- stepping ----------
  stepFx(dt) {
    if (this.later.length) {
      const due = [];
      this.later = this.later.filter((l) => ((l.t -= dt) <= 0 ? (due.push(l), false) : true));
      for (const l of due) l.fn();
    }
    let j = 0;
    for (const p of this.parts) {
      p.age += dt;
      if (p.age >= p.life) continue;
      const dr = p.drag ? Math.exp(-p.drag * dt) : 1;
      p.vx *= dr; p.vy *= dr; if (p.drag) p.vh *= Math.exp(-p.drag * 0.5 * dt);
      p.vh -= p.g * dt;
      p.x += p.vx * dt; p.y += p.vy * dt; p.h += p.vh * dt; p.rot += p.vr * dt;
      if (p.g && p.h < 0) {
        p.h = 0; p.vh *= -(p.bounce || 0.3); p.vx *= 0.5; p.vy *= 0.5; p.vr *= 0.5;
        if (p.onLand) { p.onLand(p); p.onLand = null; }
      }
      if (p.each) p.each(p, dt);
      this.parts[j++] = p;
    }
    this.parts.length = j;
    const age = (list) => { for (const d of list) d.age += dt; return list.filter((d) => d.age < d.life); };
    this.decals = age(this.decals); this.lights = age(this.lights); this.shells = age(this.shells);
    for (const b of this.beams) {
      if (b.follow) b.follow(b, dt);
      if (b.type === "breath" && dt > 0 && b.age < b.life * 0.85) for (b.emit += dt * 40 * this.lod(b.x, b.y); b.emit >= 1; b.emit--) {
        const T = rand(0.3, 0.42);
        this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x: b.x, y: b.y, h: b.h, vx: (b.x2 - b.x + rand(-20, 20)) / T, vy: (b.y2 - b.y + rand(-20, 20)) / T, vh: (b.h2 - b.h + rand(-14, 14)) / T,
          life: T, size: 12, grow: 2.8, col: [1, rand(0.35, 0.6), 0.12], add: 0.75, a: 0.4, rot: rand(0, 6), vr: rand(-4, 4), fadeIn: 0.2 });
        if (Math.random() < 0.4) this.spark(b.x2 + rand(-20, 20), b.y2 + rand(-20, 20), b.h2, FIRE, 110, 7, 0.6);
      }
    }
    this.beams = age(this.beams);
  },

  // ---------- drawing ----------
  drawDecals() {
    for (const d of this.decals) {
      const u = d.age / d.life;
      const sz = d.from ? d.size * lerp(d.from, 1, out3(u)) : d.size;
      const a = d.hold ? d.a * Math.min(1, (1 - u) * 3) : d.a * (1 - u);
      this.flat(d.s, d.x, d.y, sz, this.style(d.col[0], d.col[1], d.col[2], a, d.add || 0), d.rot || 0);
    }
  },

  drawPart(p) {
    const u = p.age / p.life;
    const size = p.size * lerp(1, p.grow, u);
    if (p.m) {
      // debris shrinks away at the end of its life
      const k = size * Math.min(1, (1 - u) * 4);
      this.solids.tumble(p.m, p.x, this.gy(p.x, p.y) + p.h + k * 0.3, p.y, k, p.rot, p.seed, p.col, { glow: p.burn ? 1 - u * 0.8 : p.glow || 0, burn: !!p.burn });
      if (p.burn) this.halo(p.x, p.y, p.h, k * 3, FIRE, 0.5 * (1 - u));
      return;
    }
    let a = p.add ? p.a * (1 - u) : p.a * Math.min(1, (1 - u) / 0.4);
    if (p.fadeIn) a = p.a * Math.min(1, u / p.fadeIn) * (1 - u);
    const st = this.style(p.col[0], p.col[1], p.col[2], a, p.add);
    if (p.streak) { this.seg("fx-glow", p.x - p.vx * 0.06, p.y - p.vy * 0.06, p.h - p.vh * 0.06, p.x + p.vx * 0.01, p.y + p.vy * 0.01, p.h + p.vh * 0.01, size, st); return; }
    const s = this.S[p.s];
    this.air(s, p.x, p.y, p.h, size * (p.flip || 1), (size * s.h) / s.w, st, p.rot);
  },
  drawParts() {
    for (const p of this.parts) if (!p.add) this.drawPart(p);
    for (const p of this.parts) if (p.add) this.drawPart(p);
  },

  drawShells() {
    const S = this.solids;
    for (const s of this.shells) {
      if (s.age < 0) continue;
      const u = s.age / s.life, g = this.gy(s.x, s.y), Y = g + s.h;
      switch (s.type) {
        case "flame": {
          const k = Math.sin(Math.min(1, u * 1.3 + 0.15) * Math.PI * 0.5) * (1 - u * 0.6);
          S.stand("flame", s.x, Y, s.y, s.size * 0.42 * k, s.size * 1.5 * k, s.col, { a: Math.min(1, u * 6, (1 - u) * 2.5) * 0.9, seed: s.seed, time: s.age + s.seed, yaw: s.seed });
          break;
        }
        case "ball": {
          const r = s.size * (0.5 + 0.6 * out3(u * 3.5));
          S.stand("sphere", s.x + s.vx * s.age, Y + s.rise * u, s.y + s.vy * s.age, r, r, s.col, { a: s.a * Math.min(1, (1 - u) * 3), glow: u, seed: s.seed, time: s.age * 1.5 });
          break;
        }
        case "pillar": {
          const a = Math.min(1, u * 6) * (1 - u), r = s.size * 0.28 * (0.7 + 0.5 * u);
          S.stand("pillar", s.x, Y, s.y, r, s.size * 1.5, s.col, { a: a * 1.3, seed: s.seed, time: s.age });
          break;
        }
        case "wave": S.stand("hoop", s.x, Y, s.y, s.size * (0.15 + 0.85 * out3(u)), s.tall * (1 - u * 0.7), s.col, { a: s.a * (1 - u), seed: s.seed }); break;
        case "dome": { const r = s.size * (0.4 + 0.6 * out3(u * 1.5)); S.stand("dome", s.x, Y, s.y, r, r, s.col, { a: s.a * (1 - u), time: s.age }); break; }
        case "arc": {
          const c = Math.cos(s.yaw), n = Math.sin(s.yaw), cr = Math.cos(s.roll), sr = Math.sin(s.roll), k = s.size * (0.85 + 0.3 * u), f = s.flip ? -k : k;
          // the crescent lies ahead of the striker, tilted by `roll`
          const X = [c * cr * f, sr * f, -n * cr * f], Z = [n * k, 0, c * k], Up = [-c * sr * k, cr * k, n * sr * k];
          S.raw("arc", s.x - n * k * 0.6, Y, s.y - c * k * 0.6, X, Up, Z, s.col, 1, 0, 0, u);
          break;
        }
        case "band": {
          const r = lerp(s.r0, s.r1, out3(u)), [dx, dy, dz] = s.d;
          // the torus lies about y; turn y onto d
          const l = Math.hypot(dx, dy, dz) || 1, ax = [dx / l, dy / l, dz / l];
          let t = Math.abs(ax[1]) > 0.9 ? [1, 0, 0] : [0, 1, 0];
          let X = [t[1] * ax[2] - t[2] * ax[1], t[2] * ax[0] - t[0] * ax[2], t[0] * ax[1] - t[1] * ax[0]];
          const xl = Math.hypot(...X); X = X.map((v) => v / xl);
          t = [X[1] * ax[2] - X[2] * ax[1], X[2] * ax[0] - X[0] * ax[2], X[0] * ax[1] - X[1] * ax[0]];
          const m = s.rise * out3(u);
          S.raw("torus", s.x + ax[0] * m, Y + ax[1] * m, s.y + ax[2] * m, X.map((v) => v * r), ax.map((v) => v * r), t.map((v) => v * r), s.col, s.a * (1 - u * u), 0, 0, s.age);
          break;
        }
        case "jet": {
          const k = out3(u * 3);
          S.along("cone", s.x, Y, s.y, s.d[0], s.d[1], s.d[2], s.r * (0.6 + 0.6 * u), s.col, { reach: s.len * k, a: (1 - u) * 1.2, seed: s.seed, time: s.age * 2 });
          break;
        }
        case "stick": {
          const k = Math.min(1, s.age * 10) * Math.min(1, (1 - u) * 5);
          if (s.d) S.along(s.m, s.x, Y, s.y, s.d[0], s.d[1], s.d[2], s.size * k, s.col, { glow: s.glow });
          else S.stand(s.m, s.x, Y - 1, s.y, s.size * (0.5 + 0.5 * k), s.size * s.tall * k, s.col, { yaw: s.yaw, glow: s.glow });
          break;
        }
      }
    }
  },

  drawBeams() {
    const S = this.solids;
    for (const b of this.beams) {
      if (b.age < 0) continue;
      const u = b.age / b.life;
      const dx = b.x2 - b.x, dy = b.y2 - b.y, dh = b.h2 - b.h, len = Math.hypot(dx, dy, dh) || 1;
      if (b.type === "lance" || b.type === "ray") {
        const col = b.col || [1, 0.7, 0.3], w = b.w || 4, a = 1 - u;
        const reach = b.grow ? out3(u * b.grow) : 1;
        const ex = b.x + dx * reach, ey = b.y + dy * reach, eh = b.h + dh * reach;
        const k = b.hold ? Math.min(1, u * 8, (1 - u) * 3) * (1 + Math.sin(b.age * 50) * 0.12) : a;
        S.between("beam", this.W3(b.x, b.y, b.h), this.W3(ex, ey, eh), w * k, col, { a: Math.min(1, k * 1.2), seed: b.seed || 0, time: b.age });
        this.seg("fx-glow", b.x, b.y, b.h, ex, ey, eh, w * 5, this.style(col[0], col[1], col[2], Math.min(1, k) * 0.6, 1), true);
      } else if (b.type === "zap") {
        const n = clamp(Math.round(len / 16), 3, 18), flick = Math.floor(b.age * 30), a = 1 - u * u;
        // two axes across the bolt
        let px = -dy, py = dx; const pl = Math.hypot(px, py) || 1; px /= pl; py /= pl;
        const col = b.col || [1, 0.72, 0.22], mid = col.map((v) => lerp(v, 1, 0.35)), core = col.map((v) => lerp(v, 1, 0.8));
        let q = [b.x, b.y, b.h];
        const amp = Math.min(11, len * 0.12) * b.w;
        for (let i = 1; i <= n; i++) {
          const t = i / n, j = i === n ? 0 : Math.sin(b.seed * 7.1 + i * 12.9898 + flick * 78.233) * amp, k = i === n ? 0 : Math.sin(b.seed * 3.3 + i * 39.34 + flick * 11.1) * amp;
          const r = [b.x + dx * t + px * j, b.y + dy * t + py * j, b.h + dh * t + k + (b.bow || 0) * Math.sin(t * Math.PI)];
          const ex = (r[0] - q[0]) * 0.08, ey = (r[1] - q[1]) * 0.08, eh = (r[2] - q[2]) * 0.08;
          this.seg("fx-glow", q[0] - ex, q[1] - ey, q[2] - eh, r[0] + ex, r[1] + ey, r[2] + eh, 22 * b.w, this.style(col[0], col[1], col[2], a * 0.3, 1), true);
          this.seg("fx-glow", q[0] - ex, q[1] - ey, q[2] - eh, r[0] + ex, r[1] + ey, r[2] + eh, 10 * b.w, this.style(mid[0], mid[1], mid[2], a * 0.7, 1), true);
          this.seg("fx-dot", q[0] - ex, q[1] - ey, q[2] - eh, r[0] + ex, r[1] + ey, r[2] + eh, 2.8 * b.w, this.style(core[0], core[1], core[2], a, 1), true);
          if (b.w > 0.8 && i === (n >> 1)) {
            const o = (Math.sin(b.seed + flick) > 0 ? 1 : -1) * 26;
            this.seg("fx-glow", r[0], r[1], r[2], r[0] + px * o + dx * 0.12, r[1] + py * o + dy * 0.12, r[2] - 14, 7, this.style(mid[0], mid[1], mid[2], a * 0.7, 1), true, 1);
          }
          q = r;
        }
      } else if (b.type === "breath") {
        const a = Math.min(1, u * 6, (1 - u) * 4), reach = Math.min(1, u * 5), col = b.col || [1, 0.55, 0.15];
        const wob = 1 + Math.sin(this.time * 40) * 0.08, wide = (b.wide || clamp(len * 0.26, 22, 44));
        const A = this.W3(b.x, b.y, b.h), E = this.W3(b.x + dx * reach * 1.1, b.y + dy * reach * 1.1, b.h + dh * reach);
        S.between("cone", A, E, wide * wob, col, { a: a * 1.1, seed: 1, time: b.age });
        S.between("cone", A, E, wide * 0.55 / wob, [1, 0.8, 0.4], { a: a * 0.8, seed: 4, time: b.age * 1.3 });
        this.halo(b.x, b.y, b.h, 40, [1, 0.7, 0.3], a * 0.7);
        if (reach >= 1) {
          this.halo(b.x2, b.y2, b.h2, 130 * (wide / 36), [1, 0.5, 0.15], a * 0.6);
          const r = wide * 0.8 * wob;
          S.stand("sphere", b.x2, this.gy(b.x2, b.y2) + b.h2, b.y2, r, r, col, { a: a * 0.9, glow: 0.25, seed: 3, time: b.age * 2 });
        }
      }
    }
  },
};
