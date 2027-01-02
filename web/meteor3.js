// The Meteor spell as the player sees it: the sky darkens, a burning rock
// falls, time slows just before it lands, and the blast rolls out in slow
// motion before the battle picks up its pace again. Mixed into PaintedBoard.
//
// The simulation resolves the strike the moment it is cast. While the rock
// falls, game.js keeps that outcome back and slows the rate at which it feeds
// fixed steps to the simulation; the steps themselves never change.

import { FOE, FLAG } from "./wire3.js";

const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const out3 = (t) => 1 - (1 - clamp(t, 0, 1)) ** 3;

export const FALL = 1.3; // seconds from the cast to the impact
export const CALM_FALL = 0.7; // the same under reduced motion
const ENTER = 0.12; // the rock appears
const SLOW = 0.12;
const LINGER = 0.3, RECOVER = 0.75; // slow motion after the impact
const RADIUS = 120; // blast radius in core pixels

// How fast the battle runs `t` seconds after a cast.
export function paceAt(t, calm = false) {
  if (calm) return t < CALM_FALL ? 0.25 : 1;
  if (t < FALL) return lerp(lerp(0.55, 0.4, sstep(0, 0.5, t)), SLOW, sstep(0.5, 0.78, t));
  return lerp(0.16, 1, sstep(FALL + LINGER, FALL + LINGER + RECOVER, t));
}

// Share of the descent covered `t` seconds after a cast: a rush out of the
// sky, a crawl through the slow motion, and a last lunge into the ground.
// `near` is the share left to cover when the crawl begins.
export function descentAt(t, calm = false, near = 0.3) {
  if (calm) { const u = clamp(t / CALM_FALL, 0, 1); return u * u; }
  const a = 0.7, b = 1.2, crawl = near * 0.4, k = 1 - near;
  if (t <= ENTER) return 0;
  if (t < a) {
    // arrive at the crawl's own speed
    const u = (t - ENTER) / (a - ENTER), v = ((crawl / (b - a)) * (a - ENTER)) / k;
    return k * (v * u + (1 - v) * (1 - (1 - u) ** 2.2));
  }
  if (t < b) return k + crawl * ((t - a) / (b - a));
  const u = clamp((t - b) / (FALL - b), 0, 1);
  return k + crawl + (near - crawl) * u * u;
}

const EMBER = [1, 0.55, 0.18], ASH = [0.24, 0.2, 0.2];

export const meteor = {
  resetMeteor() {
    this.doom = null;
    this.craters = [];
    this.gloom = 0;
    this.glare = 0;
    this.push = 0;
  },

  // Starts the fall onto a point given in tiles.
  meteor(x, y) {
    if (this.doom && !this.doom.hit) this.impactMeteor();
    const cx = x * this.k2c, cy = y * this.k2c;
    this.prep();
    // come in from the upper side that has more sky
    const side = this.sx(cx) > this.W * 0.55 ? -1 : 1;
    const rise = clamp((this.sy(cy) + 120) / this._z, 480, 900);
    this.doom = { x: cx, y: cy, t: 0, hit: false, calm: this.reduced, len: this.reduced ? CALM_FALL : FALL,
      ox: side * rise * 0.5, oh: rise, clock: 0, emit: 0, after: 0, smoke: [] };
    this.doom.near = clamp(190 / rise, 0.2, 0.42);
    this.meteorAt = this.time;
  },

  // Seconds worth waiting before the tally of a finished battle.
  finale() {
    if (this.reduced) return 0;
    const boss = this.corpses.find((c) => c.art.boss && !c.gone);
    return Math.max(this.doom ? Math.max(0, 1.5 - this.doom.after) : 0, boss ? clamp(boss.landAt + 0.5 - boss.die, 0, 2.6) : 0);
  },

  falling() { return !!this.doom && !this.doom.hit; },

  // The rate of the battle clock. Before the impact a faster game speed is
  // divided out, so the same stretch of battle passes at any speed.
  pace() {
    const d = this.doom;
    if (!d) return 1;
    const p = paceAt(d.t, d.calm);
    return d.hit ? p : p / Math.max(1, this.speed || 1);
  },

  // Advances the sequence. Returns true on the frame the rock lands.
  tickMeteor(dt) {
    const d = this.doom;
    if (!d) return false;
    d.t += dt;
    if (!d.hit && d.t >= d.len) { d.t = d.len; return true; }
    return false;
  },

  // While the rock falls the field keeps showing the battle as it stood.
  // Those who will live walk on with the simulation; the doomed walk on at
  // the pace they had.
  holdSync(world, dt) {
    const k = this.k2c, c = 1 / this.def.scale;
    const simDt = this.paused ? 0 : dt * (this.speed || 1);
    this.simDt = simDt;
    const live = new Map();
    for (const e of world.enemies) live.set(e.uid, e);
    for (const a of this.enemies.values()) {
      const e = live.get(a.uid);
      if (a.state !== FOE.WALK || a.flags & (FLAG.FROZEN | FLAG.STUN)) continue;
      const step = e && e.state === FOE.WALK ? Math.max(0, e.dist * c - a.d) : e ? 0 : (a.vel || 0) * simDt;
      if (step <= 0 || step > 60) continue;
      const R = a.art.fly ? this.sky : a.track;
      if (!R || R.length < 2) continue;
      const p = this.along(a.d, R), q = this.along(a.d + step, R);
      a.x += q.x - p.x; a.y += q.y - p.y; a.gx += q.x - p.x; a.gy += q.y - p.y;
      a.d += step; a.moved += step;
    }
    for (const s of world.soldiers) {
      const a = this.soldiers.get(s.id);
      if (!a || a.state !== 1) continue;
      const x = s.x * k, y = s.y * k, m = Math.hypot(x - a.tx, y - a.ty);
      if (m > 60) continue;
      a.moved += m; a.tx = x; a.ty = y;
      const f = Math.min(1, dt * 18);
      a.x += (x - a.x) * f; a.y += (y - a.y) * f;
    }
    for (const m of this.liveShots) m.t = Math.min(1, m.t + simDt / (m.dur || 0.5));
    this.liveShots = this.liveShots.filter((m) => m.t < 1);
  },

  rockAt(u) {
    const d = this.doom, r = 1 - u;
    return { x: d.x + d.ox * r, y: d.y, h: 24 + d.oh * r };
  },

  updateMeteor(dt) {
    for (const c of this.craters) {
      c.age += dt;
      const heat = 1 - sstep(1.5, 6, c.age);
      if (heat > 0 && !this.paused) {
        const n = this.quality === "low" ? 0.5 : 1;
        if (Math.random() < dt * 14 * heat * n) this.ember(c.x + rand(-70, 70), c.y + rand(-40, 40), 6);
        if (Math.random() < dt * 9 * heat * n) this.flame(c.x + rand(-60, 60), c.y + rand(-34, 34), 0, rand(16, 30), 0.6);
        if (Math.random() < dt * 5 * n) this.puff(c.x + rand(-40, 40), c.y + rand(-20, 20), 10, { size: rand(26, 40), col: ASH, life: rand(1.6, 2.4), vh: rand(30, 50), a: 0.4, grow: 2.4 });
      }
    }
    this.craters = this.craters.filter((c) => c.age < 12);

    const d = this.doom;
    if (!d) { this.gloom = this.glare = this.push = 0; return; }
    const t = d.t;
    if (!d.hit) {
      this.gloom = sstep(0, d.calm ? 0.3 : 0.45, t) * (d.calm ? 0.6 : 1);
      const slow = d.calm ? 0 : sstep(0.55, 0.85, t);
      this.push = slow;
      const rate = lerp(1, 0.18, slow);
      d.clock += dt * rate;
      const u = descentAt(t, d.calm, d.near);
      if (u > 0) {
        const p = this.rockAt(u), n = this.quality === "low" ? 0.5 : 1;
        // the trail is laid by distance, so it stays even at any pace
        const from = d.lastU ?? u;
        const span = Math.hypot(d.ox, d.oh) * (u - from);
        d.emit += span * 0.09 * n + dt * rate * 30 * n;
        for (; d.emit >= 1; d.emit--) {
          const q = this.rockAt(lerp(from, u, Math.random()));
          d.smoke.push({ x: q.x + rand(-14, 14), h: q.h + rand(-10, 14), vx: rand(-25, 25), vh: rand(5, 40), age: 0, life: rand(0.7, 1.3), size: rand(34, 56), rot: rand(0, 6), s: (Math.random() * 3) | 0, kind: 0 });
          if (Math.random() < 0.8) d.smoke.push({ x: q.x + rand(-20, 20), h: q.h + rand(-16, 16), vx: rand(-90, 90) + d.ox * 0.1, vh: rand(-40, 120), age: 0, life: rand(0.4, 0.9), size: rand(7, 15), rot: 0, kind: 1 });
          if (Math.random() < 0.22) d.smoke.push({ x: q.x + rand(-24, 24), h: q.h + rand(-10, 20), vx: rand(-70, 70) + d.ox * 0.15, vh: rand(20, 140), age: 0, life: rand(0.5, 0.9), size: rand(8, 16), rot: rand(0, 6), kind: 2 });
        }
        d.lastU = u;
        d.rock = p;
      }
      if (!d.calm && t > 0.9) this.jolt(0.12 * sstep(0.9, 1.3, t));
      this.stepTrail(d, dt * rate);
    } else {
      d.after += dt;
      const a = d.after;
      this.gloom = (d.calm ? 0.6 : 1) * (1 - sstep(0.35, 1.5, a));
      this.glare = d.calm ? 0.25 * (1 - sstep(0, 0.5, a)) : Math.max(0, 1 - a / 0.45) ** 2;
      this.push = d.calm ? 0 : 1 - sstep(0.2, 1.2, a);
      d.fx += dt * (d.calm ? 1 : lerp(0.3, 1, sstep(0.15, 0.9, a)));
      this.stepTrail(d, dt * lerp(0.4, 1, sstep(0, 0.8, a)));
      if (a > 2.4) { this.doom = null; this.gloom = this.glare = this.push = 0; }
    }
  },

  stepTrail(d, dt) {
    for (const p of d.smoke) { p.age += dt; p.x += p.vx * dt; p.h += p.vh * dt; if (p.kind) p.vh -= 160 * dt; p.rot += dt; }
    d.smoke = d.smoke.filter((p) => p.age < p.life);
  },

  impactMeteor() {
    const d = this.doom;
    if (!d || d.hit) return;
    d.hit = true; d.fx = 0; d.after = 0; d.t = Math.max(d.t, d.len);
    d.smoke = d.smoke.filter((p) => p.h > 60);
    for (const p of d.smoke) p.life = Math.min(p.life, p.age + rand(0.3, 0.8));
    this.meteorAt = this.time;
    const { x, y } = d, n = this.quality === "low" ? 0.5 : d.calm ? 0.5 : 1;
    this.craters.push({ x, y, age: 0, rot: rand(0, 6) });
    if (this.craters.length > 4) this.craters.shift();
    this.jolt(1.2);
    // make room for the blast even in a crowded fight
    if (this.parts.length > 200) this.parts.splice(0, Math.min(this.parts.length - 100, 220));
    this.lights.push({ x, y, r: 380, i: 1.0, col: [1, 0.55, 0.2], life: 1.1, age: 0 });
    // a wall of dust rolling outward
    const ring = Math.round(26 * n);
    for (let i = 0; i < ring; i++) {
      const ang = (i / ring) * 6.283 + rand(-0.1, 0.1), v = rand(260, 380);
      this.add({ s: "fx-smoke" + (i % 3), x: x + Math.cos(ang) * 20, y: y + Math.sin(ang) * 14, h: rand(6, 16), vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.72, vh: rand(10, 40), drag: 3.4, life: rand(0.8, 1.4), size: rand(30, 46), grow: 2.3, col: [0.78, 0.66, 0.52], a: 0.75, rot: rand(0, 6), vr: rand(-1, 1) });
    }
    for (let i = 0; i < 10 * n; i++) {
      const ang = rand(0, 6.28), v = rand(20, 150);
      this.add({ s: "fx-smoke" + (i % 3), x, y, h: rand(10, 60), vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.6, vh: rand(60, 200), drag: 2.6, life: rand(0.4, 0.8), size: rand(50, 80), grow: 1.8, col: [1, rand(0.4, 0.7), 0.15], add: 0.7, a: 0.4, rot: rand(0, 6), vr: rand(-3, 3) });
    }
    for (let i = 0; i < 14 * n; i++) this.puff(x + rand(-60, 60), y + rand(-30, 30), rand(30, 110), { size: rand(44, 70), col: ASH, life: rand(1.4, 2.4), vh: rand(40, 90), sp: 60, a: 0.55, grow: 2.2 });
    for (let i = 0; i < 60 * n; i++) this.spark(x, y, 20, [1, rand(0.45, 0.85), 0.2], 340, rand(7, 13), rand(0.5, 1.3));
    for (let i = 0; i < 26 * n; i++) {
      const ang = rand(0, 6.28), v = rand(80, 280), hot = i % 3 === 0;
      this.add({ s: hot ? "fx-meteor" : i % 2 ? "p-rock" : "fx-rock", x, y, h: rand(10, 30), vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.7, vh: rand(220, 480), g: 720, life: rand(1.0, 1.7), size: rand(9, 22), rot: rand(0, 6), vr: rand(-10, 10), col: hot ? [1.3, 1, 0.8] : [0.75, 0.62, 0.55] });
      if (hot) this.add({ s: "fx-glow", x, y, h: 20, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.7, vh: 340, g: 720, life: 0.9, size: 30, grow: 0.3, col: EMBER, add: 1, a: 0.8 });
    }
    for (const t of this.towers.values()) if (Math.hypot(t.x - x, t.y - y) < 220) t.jolt = 0.8;
  },

  // Light the sequence throws on the ground: [x, y, r, i, col].
  meteorLights(L) {
    const d = this.doom;
    if (d && !d.hit) {
      const u = descentAt(d.t, d.calm, d.near);
      L(d.x, d.y, 140 + 200 * u, (0.2 + 0.9 * u * u) * this.gloom, [1, 0.5, 0.18]);
    }
    for (const c of this.craters) L(c.x, c.y, 200, 0.7 * (1 - sstep(1, 6, c.age)) * (0.9 + Math.sin(this.time * 13) * 0.1), [1, 0.45, 0.15]);
  },

  drawMeteorGround() {
    for (const c of this.craters) {
      const fade = 1 - sstep(8, 12, c.age), heat = 1 - sstep(0.8, 6, c.age);
      const grow = 0.7 + 0.3 * out3(c.age * 5);
      this.flat("fx-scorch", c.x, c.y, 330 * grow, 240 * grow, this.style(1, 1, 1, 0.75 * fade));
      this.flat("fx-crater", c.x, c.y, 190 * grow, 137 * grow, this.style(0.9, 0.85, 0.8, 0.92 * fade));
      if (heat > 0) {
        const fl = 0.85 + Math.sin(this.time * 9 + c.rot) * 0.15;
        this.flat("fx-glow", c.x, c.y, 300, 216, this.style(1, 0.4, 0.1, 0.55 * heat * fl, 1));
        this.flatRot("fx-cracks", c.x, c.y, 250 * grow, c.rot, this.style(1, 0.55 + 0.4 * heat, 0.3 + 0.5 * heat, heat * fl, 0.85));
      }
    }
    const d = this.doom;
    if (!d) return;
    if (!d.hit) {
      const u = descentAt(d.t, d.calm, d.near), a = sstep(0, 0.25, d.t), R = RADIUS * 2;
      const spin = d.calm ? 0 : d.clock * 2.2;
      this.flat("fx-range", d.x, d.y, R, R * 0.72, this.style(1, 0.4, 0.15, 0.5 * a, 0.7));
      this.flatRot("fx-sigil", d.x, d.y, R * (1.2 - 0.3 * out3(d.t * 2)), spin, this.style(1, 0.55, 0.2, 0.6 * a, 1));
      this.hoop(d.x, d.y, RADIUS * (1.9 - 0.9 * u), 7, this.style(1, 0.65, 0.3, 0.7 * a, 1));
      this.flat("fx-shadow", d.x, d.y, 40 + 100 * u, 28 + 72 * u, this.style(0.05, 0.02, 0.02, 0.55 * u));
      this.flat("fx-glow", d.x, d.y, R * (0.7 + 0.8 * u), R * 0.72 * (0.7 + 0.8 * u), this.style(1, 0.45, 0.12, (0.2 + 0.45 * u) * a, 1));
    } else {
      // the shockwave: a bright front with a dark wake
      const f = d.fx, u = clamp(f / 0.75, 0, 1);
      if (u < 1) {
        const R = 30 + 340 * out3(u), a = (1 - u) ** 1.4;
        this.flat("fx-range", d.x, d.y, R * 2, R * 1.44, this.style(1, 0.6, 0.3, a * 0.4, 0.8));
        this.hoop(d.x, d.y, R * 0.93, 26 * (1 - u * 0.5), this.style(0.25, 0.12, 0.05, a * 0.35));
        this.hoop(d.x, d.y, R, 34 * (1 - u * 0.6), this.style(1, 0.6, 0.25, a * 0.8, 1));
        this.hoop(d.x, d.y, R, 12, this.style(1, 0.9, 0.7, a * 0.8, 1));
        const v = clamp((f - 0.08) / 0.6, 0, 1);
        if (v > 0 && v < 1) this.hoop(d.x, d.y, 20 + 190 * out3(v), 18, this.style(1, 0.5, 0.2, (1 - v) * 0.8, 1));
      }
    }
  },

  // A ring of even thickness lying on the ground.
  hoop(x, y, r, w, st) {
    const s = this.S["fx-glow"], u = (s.u0 + s.u1) / 2, n = 48;
    const P = (a, q) => [this.sx(x + Math.cos(a) * q), this.sy(y + Math.sin(a) * q * 0.72)];
    const r0 = Math.max(0, r - w / 2), r1 = r + w / 2;
    let A = P(0, r0), B = P(0, r1);
    for (let i = 1; i <= n; i++) {
      const a = (i / n) * 6.2832, C = P(a, r0), D = P(a, r1);
      this.batch.quad(B[0], B[1], D[0], D[1], C[0], C[1], A[0], A[1], u, s.v0, u, s.v1, st);
      A = C; B = D;
    }
  },

  drawMeteorSky() {
    const d = this.doom;
    if (!d) return;
    const z = this._z;
    for (const p of d.smoke) if (p.kind === 0) {
      const u = p.age / p.life, s = p.size * (1 + u * 1.6);
      const warm = Math.max(0, 1 - u * 3);
      this.air("fx-smoke" + p.s, p.x, d.y, p.h, s, s, this.style(0.22 + warm * 0.7, 0.17 + warm * 0.25, 0.17, 0.55 * (1 - u) * Math.min(1, u * 8)), p.rot);
    }
    for (const p of d.smoke) if (p.kind) {
      const u = p.age / p.life;
      if (p.kind === 1) this.air("fx-glow", p.x, d.y, p.h, p.size * (1 - u * 0.6) * 1.6, p.size * (1 - u * 0.6) * 1.6, this.style(1, 0.6, 0.2, 1 - u, 1));
      else {
        this.air("fx-glow", p.x, d.y, p.h, p.size * 3, p.size * 3, this.style(1, 0.45, 0.12, 0.7 * (1 - u), 1));
        this.air("fx-meteor", p.x, d.y, p.h, p.size, p.size, this.style(1.3, 1, 0.8, 1 - u * u), p.rot * 5);
      }
    }
    if (!d.hit) {
      const u = descentAt(d.t, d.calm, d.near);
      if (u <= 0 || !d.rock) return;
      const p = d.rock, X = this.sx(p.x), Y = this.sy(p.y, p.h);
      const len = Math.hypot(d.ox, d.oh), dx = -d.ox / len, dy = d.oh / len; // heading on screen
      const ang = Math.atan2(dy, dx), c = d.clock;
      const S = (d.calm ? 70 : 70 + 26 * u) * z, a = sstep(0, 0.08, u);
      const wob = 1 + Math.sin(c * 47) * 0.06 + Math.sin(c * 29) * 0.05;
      const tail = Math.min(len * u * z + S, 560 * z);
      const back = (k) => [X - dx * k, Y - dy * k];
      this.blit("fx-glow", X, Y, S * 6, S * 6, 0, this.style(1, 0.38, 0.1, 0.45 * a, 1));
      let [bx, by] = back(tail * 0.5);
      this.blit("fx-streak", bx, by, tail * 1.4, S * 2.0, ang, this.style(1, 0.35, 0.08, 0.6 * a, 1));
      // layered painted fire, each layer breathing on its own
      [bx, by] = back(-S * 0.75);
      let [ex, ey] = back(tail * 1.15);
      this.seg("fx-comet", ex, ey, bx, by, S * 1.5 * wob, this.style(1, 0.6, 0.45, 0.8 * a, 0.6));
      [ex, ey] = back(tail * 0.75);
      this.seg("fx-comet", ex, ey, bx, by, -S * 2.1 / wob, this.style(1, 0.85, 0.75, 0.95 * a, 0.3));
      for (let i = 0; i < 6; i++) {
        const q = (c * 3.2 + i / 6) % 1, [gx, gy] = back(q * tail * 0.65), off = Math.sin(i * 2.4 + c * 9) * S * 0.3 * (1 - q);
        const s = S * (1.5 - q * 0.9);
        this.blit("fx-fire", gx - dy * off, gy + dx * off, s * 0.8, s * 1.3, ang - Math.PI / 2, this.style(1, 0.85, 0.7, (1 - q) * 0.55 * a, 0.8));
      }
      this.blit("fx-meteor", X, Y, S, S, c * 2.5, this.style(1.15, 0.8, 0.65, a));
      this.blit("fx-meteor", X, Y, S, S, c * 2.5, this.style(1.4, 0.6, 0.25, 0.7 * a, 1));
      // white heat on the leading face, flames licking over the body
      const [hx, hy] = back(-S * 0.3);
      [ex, ey] = back(tail * 0.45);
      this.seg("fx-comet", ex, ey, bx, by, S * 1.7 * wob, this.style(1, 0.7, 0.5, 0.3 * a, 1));
      this.blit("fx-glow", hx, hy, S * 2.2, S * 2.2, 0, this.style(1, 0.5, 0.15, 0.55 * a, 1));
      this.blit("fx-glow", hx, hy, S * 0.9, S * 0.9, 0, this.style(1, 0.85, 0.6, 0.6 * a, 1));
      return;
    }
    const f = d.fx, X = this.sx(d.x), Y = this.sy(d.y);
    if (f < 1.3) {
      const g = out3(f / 0.5), fade = 1 - sstep(0.35, 1.2, f);
      this.blit("fx-glow", X, Y - 40 * z, 620 * z * (0.5 + g), 480 * z * (0.5 + g), 0, this.style(1, 0.45, 0.12, 0.45 * fade, 1));
      // pillar of fire
      const ph = (120 + 230 * out3(f / 0.35)) * z, pw = ph * 0.75 * (1 - 0.4 * sstep(0.3, 1.1, f));
      const pa = 1 - sstep(0.3, 1.0, f);
      if (pa > 0) {
        this.blit("fx-erupt", X, Y - ph * 0.42, pw, ph, 0, this.style(1, 1, 1, pa, 0.3));
        this.blit("fx-erupt", X, Y - ph * 0.36, -pw * 0.7, ph * 0.8, 0, this.style(1, 0.85, 0.6, pa * 0.35, 1));
      }
      const s = (90 + 210 * g) * z;
      this.blit("fx-nova", X, Y - s * 0.22 - f * 40 * z, s, s, 0.3 + f * 0.4, this.style(1, 1 - f * 0.3, 1 - f * 0.5, fade, 0.25));
      this.blit("fx-nova", X, Y - s * 0.25 - f * 50 * z, -s * 0.75, s * 0.75, -f * 0.7, this.style(1, 0.8, 0.6, fade * 0.35, 1));
      for (let i = 0; i < 6; i++) {
        const ang = (i / 6) * 6.283 + 0.4, r = (40 + 90 * out3((f - i * 0.03) / 0.5)) * z, k = clamp((f - i * 0.03) / 0.7, 0, 1);
        if (k <= 0 || k >= 1) continue;
        const q = (60 + 70 * out3(k)) * z;
        this.blit("fx-blast", X + Math.cos(ang) * r, Y + Math.sin(ang) * r * 0.6 - 20 * z - k * 30 * z, i % 2 ? -q : q, q, i, this.style(1, 0.95, 0.9, (1 - k) * 0.85, 0.2));
      }
      const core = Math.max(0, 1 - f / 0.35);
      if (core > 0) {
        this.blit("fx-glow", X, Y - 30 * z, 340 * z, 300 * z, 0, this.style(1, 0.85, 0.6, core * 0.8, 1));
      }
    }
  },
};
