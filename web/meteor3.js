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
export const STOP = 0.09; // the freeze at the moment of impact
export const AIM_PACE = 0.2, AIM_EASE = 0.15;

// Eases the slowing that holds while a meteor is aimed. `k` runs 0..1.
export const easeAim = (k, on, dt) => clamp(k + (on ? dt : -dt) / AIM_EASE, 0, 1);
// The rate of the clock at that easing, whatever speed the game is set to.
export const aimPace = (k, speed = 1) => (k <= 0 ? 1 : lerp(1, AIM_PACE / Math.max(1, speed), k * k * (3 - 2 * k)));

// How fast the battle runs `t` seconds after a cast.
export function paceAt(t, calm = false) {
  if (calm) return t < CALM_FALL ? 0.25 : 1;
  if (t < FALL) return lerp(lerp(0.55, 0.4, sstep(0, 0.5, t)), SLOW, sstep(0.5, 0.78, t));
  if (t < FALL + STOP) return 0;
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

const EMBER = [1, 0.55, 0.18], ASH = [0.24, 0.2, 0.2], BLAZE = [1, 0.6, 0.2];

export const meteor = {
  resetMeteor() {
    this.doom = null;
    this.craters = [];
    this.chunks = [];
    this.gloom = 0;
    this.glare = 0;
    this.push = 0;
    this.split = 0;
    this.slowAim = false;
    this.aimK = 0;
  },
  // How much debris and smoke the moment can afford.
  meteorLod() { return (this.quality === "low" ? 0.4 : this.quality === "medium" ? 0.65 : 1) * (this.reduced ? 0.5 : 1) * (this.horde ? 0.7 : 1) * clamp(this.cam.scale / 0.8, 0.6, 1); },

  // Starts the fall onto a point given in tiles.
  meteor(x, y) {
    if (this.doom && !this.doom.hit) this.impactMeteor();
    const cx = x * this.k2c, cy = y * this.k2c, cam = this.cam;
    // come in from the upper side of the view that has more sky
    const side = cam.project(cx, 0, cy)[0] > this.W * 0.55 ? -1 : 1, r = cam.view.r;
    const rise = 800, out = rise * 0.55;
    const bx = Math.sin(cam.now.yaw), by = Math.cos(cam.now.yaw);
    this.doom = { x: cx, y: cy, t: 0, hit: false, calm: this.reduced, len: this.reduced ? CALM_FALL : FALL,
      ox: r[0] * side * out - bx * out * 0.6, oy: r[2] * side * out - by * out * 0.6, oh: rise, clock: 0, emit: 0, after: 0, smoke: [], bursts: [] };
    this.doom.near = 0.26;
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
    const d = this.doom, held = aimPace(this.aimK, this.speed || 1);
    if (!d) return held;
    const p = paceAt(d.t, d.calm);
    return Math.min(held, d.hit ? p : p / Math.max(1, this.speed || 1));
  },

  // Advances the sequence. Returns true on the frame the rock lands.
  tickMeteor(dt) {
    this.aimK = easeAim(this.aimK, this.slowAim, dt);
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
    return { x: d.x + d.ox * r, y: d.y + d.oy * r, h: 24 + d.oh * r };
  },
  // True through the freeze at impact.
  frozen() { const d = this.doom; return !!d && d.hit && !d.calm && d.after < STOP; },

  updateMeteor(dt) {
    const still = this.paused && !this.over;
    for (const c of this.craters) {
      if (still) continue;
      c.age += dt;
      const heat = 1 - sstep(2, 8, c.age), n = c.n;
      if (heat <= 0) continue;
      if (Math.random() < dt * 16 * heat * n) this.ember(c.x + rand(-80, 80), c.y + rand(-80, 80), 6);
      for (const p of c.fires) {
        const k = heat * (1 - sstep(p.end - 1.5, p.end, c.age));
        if (k > 0 && Math.random() < dt * 4 * k) this.flame(p.x + rand(-8, 8), p.y + rand(-8, 8), 0, rand(16, 28) * p.s * (0.5 + 0.5 * k), 0.6);
      }
      for (const p of c.plumes) if (Math.random() < dt * 5 * (0.3 + heat)) this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x: p.x + rand(-6, 6), y: p.y + rand(-6, 6), h: 14, vx: rand(10, 22), vy: rand(-4, 6), vh: rand(45, 65), life: rand(2.2, 3.2), size: rand(18, 26) * p.s, grow: 3.4, col: ASH, a: 0.5 * (0.4 + heat * 0.6), rot: rand(0, 6), vr: 0.4, fadeIn: 0.12 });
    }
    this.craters = this.craters.filter((c) => c.age < 14);
    if (!still && !this.frozen()) this.stepChunks(dt * (this.doom?.hit && !this.doom.calm ? lerp(0.45, 1, sstep(0.1, 0.7, this.doom.after)) : 1));

    const d = this.doom;
    if (!d) { this.gloom = this.glare = this.push = this.split = 0; return; }
    const t = d.t;
    if (!d.hit) {
      this.gloom = sstep(0, d.calm ? 0.3 : 0.45, t) * (d.calm ? 0.6 : 1);
      const slow = d.calm ? 0 : sstep(0.55, 0.85, t);
      this.push = slow;
      const rate = lerp(1, 0.18, slow);
      d.clock += dt * rate;
      const u = descentAt(t, d.calm, d.near);
      if (u > 0) {
        const p = this.rockAt(u), n = this.meteorLod();
        // the trail is laid by distance, so it stays even at any pace
        const from = d.lastU ?? u;
        const span = Math.hypot(d.ox, d.oy, d.oh) * (u - from);
        d.emit += span * 0.07 * n + dt * rate * 26 * n;
        for (; d.emit >= 1; d.emit--) {
          const q = this.rockAt(lerp(from, u, Math.random()));
          const at = (r) => ({ x: q.x + rand(-r, r), y: q.y + rand(-r, r), h: q.h + rand(-r, r), age: 0, rot: rand(0, 6) });
          d.smoke.push({ ...at(16), vx: rand(-25, 25), vy: rand(-25, 25), vh: rand(5, 40), life: rand(0.7, 1.3), size: rand(40, 64), s: (Math.random() * 3) | 0, kind: 0 });
          if (Math.random() < 0.8) d.smoke.push({ ...at(22), vx: rand(-90, 90) + d.ox * 0.1, vy: rand(-90, 90) + d.oy * 0.1, vh: rand(-40, 120), life: rand(0.4, 0.9), size: rand(8, 16), kind: 1 });
          if (Math.random() < 0.25) d.smoke.push({ ...at(26), vx: rand(-70, 70) + d.ox * 0.15, vy: rand(-70, 70) + d.oy * 0.15, vh: rand(20, 140), life: rand(0.5, 0.9), size: rand(8, 16), kind: 2 });
        }
        d.lastU = u;
        d.rock = p;
      }
      if (!d.calm && t > 0.9) this.jolt(0.15 * sstep(0.9, 1.3, t));
      this.stepTrail(d, dt * rate);
    } else {
      d.after += dt;
      const a = d.after;
      this.gloom = (d.calm ? 0.6 : 1) * (1 - sstep(0.4, 1.7, a));
      this.glare = d.calm ? 0.2 * (1 - sstep(0, 0.5, a)) : Math.max(0, 1 - a / 0.35) ** 2;
      this.split = d.calm || !this.shakeEnabled ? 0 : Math.max(0, 1 - a / 0.6) ** 1.5;
      this.push = d.calm ? 0 : 1 - sstep(0.2, 1.2, a);
      if (this.frozen()) { d.fx = 0.05; return; }
      d.fx += dt * (d.calm ? 1 : lerp(0.4, 1, sstep(0.1, 0.7, a)));
      for (const b of d.bursts) if (!b.done && d.fx >= b.at) { b.done = true; this.afterBurst(b, d); }
      this.stepTrail(d, dt * lerp(0.4, 1, sstep(0, 0.8, a)));
      if (a > 2.6) { this.doom = null; this.gloom = this.glare = this.push = this.split = 0; }
    }
  },

  stepTrail(d, dt) {
    for (const p of d.smoke) { p.age += dt; p.x += p.vx * dt; p.y += p.vy * dt; p.h += p.vh * dt; if (p.kind) p.vh -= 160 * dt; p.rot += dt; }
    d.smoke = d.smoke.filter((p) => p.age < p.life);
  },

  // Burning rock thrown out by the blast. It bounces, settles and smoulders.
  chunk(x, y, h, power = 1, size = 12) {
    const a = rand(0, 6.283), v = rand(90, 330) * power;
    if (this.chunks.length > 70) this.chunks.shift();
    this.chunks.push({ x, y, h, vx: Math.cos(a) * v, vy: Math.sin(a) * v, vh: rand(260, 620) * power, size: size * rand(0.6, 1.4), rot: rand(0, 6), vr: rand(-12, 12), seed: rand(0, 9), age: 0, life: rand(3, 5.5), rest: false, hot: Math.random() < 0.7, hops: 0 });
  },
  stepChunks(dt) {
    if (!this.chunks.length) return;
    for (const c of this.chunks) {
      c.age += dt;
      const heat = 1 - sstep(0.5, c.life, c.age);
      if (!c.rest) {
        c.vh -= 900 * dt; c.x += c.vx * dt; c.y += c.vy * dt; c.h += c.vh * dt; c.rot += c.vr * dt;
        if (c.hot && Math.random() < dt * 16) this.add({ s: "fx-glow", x: c.x, y: c.y, h: c.h + c.size * 0.4, life: 0.3, size: c.size * 1.6, grow: 0.2, col: EMBER, add: 1, a: 0.7 });
        if (c.hot && c.size > 9 && Math.random() < dt * 14) this.puff(c.x, c.y, c.h, { size: c.size * 0.8, col: ASH, life: 0.7, a: 0.35, sp: 5, vh: 10 });
        if (c.h <= 0) {
          c.h = 0; c.hops++;
          if (c.hops === 1) { this.puff(c.x, c.y, 4, { size: c.size * 1.2, col: [0.6, 0.5, 0.42], life: 0.5, a: 0.5 }); if (c.hot) { this.sparks(3, c.x, c.y, 4, EMBER, 70, 5); if (c.size > 12) this.mark("fx-scorch", c.x, c.y, c.size * 3, 5, 0.4); } }
          c.vh *= -0.38; c.vx *= 0.55; c.vy *= 0.55; c.vr *= 0.5;
          if (c.vh < 50) c.rest = true;
        }
      } else if (c.hot) {
        if (Math.random() < dt * 5 * heat) this.ember(c.x, c.y, c.size * 0.6);
        if (c.size > 12 && Math.random() < dt * 2.5) this.puff(c.x, c.y, c.size, { size: 8, col: ASH, life: 1.4, a: 0.3, vh: 30, sp: 4, grow: 3 });
      }
    }
    this.chunks = this.chunks.filter((c) => c.age < c.life);
  },

  // Those the blast kills are thrown clear of it.
  flingBody(c) {
    const d = this.doom;
    if (!d || !d.hit || d.after > 0.1 || c.ally) return;
    let dx = c.x - d.x, dy = c.y - d.y, r = Math.hypot(dx, dy);
    if (r > RADIUS * 1.25) return;
    c.scorched = true;
    if (c.art.boss || c.art.melt || d.calm) return;
    if (r < 4) { const a = rand(0, 6.28); dx = Math.cos(a); dy = Math.sin(a); r = 1; }
    const mass = clamp(50 / c.art.h, 0.35, 1.15), k = (1.15 - (r / RADIUS) * 0.5) * mass;
    const v = rand(230, 340) * k, side = rand(-0.3, 0.3), ux = dx / r, uy = dy / r;
    const turns = mass > 0.7 ? (Math.random() < 0.5 ? 1 : 2) : 0;
    c.flung = { h: c.art.fly || 0.1, vx: (ux - uy * side) * v, vy: (uy + ux * side) * v, vh: rand(340, 480) * Math.sqrt(k), roll: 0, lean: 0, t: 0, hops: 0 };
    const F = c.flung;
    F.air = (F.vh + Math.sqrt(F.vh * F.vh + 2 * 900 * F.h)) / 900;
    F.spin = -turns * Math.PI * 2; F.twist = rand(-0.8, 0.8);
    c.yaw = c.yawGoal = Math.atan2(-ux, -uy); // face the blast, fall away from it
    c.span += F.air; c.linger += F.air * 0.5;
  },
  // Returns true while the body is still in the air.
  flyBody(c, dt) {
    const F = c.flung, d = this.doom;
    // bodies leave faster than the slow motion around them
    if (d?.hit && !d.calm && dt > 0) dt *= lerp(0.6, 1, sstep(0.1, 0.7, d.after)) / Math.max(0.1, paceAt(d.t));
    F.t += dt; F.vh -= 900 * dt;
    c.x += F.vx * dt; c.y += F.vy * dt; F.h += F.vh * dt;
    if (!F.hops) {
      const u = clamp(F.t / F.air, 0, 1);
      F.lean = F.spin ? F.spin * u : -Math.sin(u * Math.PI) * 0.7;
      F.roll = Math.sin(u * Math.PI) * F.twist;
      if (Math.random() < dt * 20) this.ember(c.x, c.y, F.h + 10);
    }
    if (F.h > 0) return true;
    F.h = 0; F.lean = F.roll = 0;
    if (!F.hops++) { F.vh = 110; F.vx *= 0.4; F.vy *= 0.4; F.h = 0.1; this.thud(c); c.down = true; return true; }
    c.flung = null;
    return false;
  },

  afterBurst(b, d) {
    const { x, y, s } = b;
    this.fireball(x, y, 20 * s, 44 * s, 0.65, BLAZE, { rise: 40 * s });
    this.fireball(x + rand(-12, 12), y + rand(-12, 12), 30 * s, 22 * s, 0.5, [1, 0.75, 0.3], { delay: 0.05 });
    this.glow(x, y, 20, EMBER, 110 * s, 0.3, 0.4);
    this.ring(x, y, [1, 0.7, 0.4], 130 * s, 0.35, 0.6);
    this.light(x, y, 160, 0.6, EMBER, 0.4);
    this.mark("fx-scorch", x, y, 70 * s, 6, 0.45);
    for (let i = 0; i < 10 * d.n; i++) this.spark(x, y, 10, [1, rand(0.5, 0.85), 0.2], 200, 8, rand(0.4, 0.9));
    for (let i = 0; i < 3 * d.n; i++) this.chunk(x, y, 10, 0.7, 9);
    for (let i = 0; i < 3; i++) this.puff(x, y, 30, { size: 30 * s, col: ASH, life: 1.4, vh: rand(40, 70), a: 0.5 });
    this.jolt(0.45);
    this.onSound?.("meteor_burst", -1, 0, x, y);
  },

  impactMeteor() {
    const d = this.doom;
    if (!d || d.hit) return;
    d.hit = true; d.fx = 0; d.after = 0; d.t = Math.max(d.t, d.len);
    d.smoke = d.smoke.filter((p) => p.h > 60);
    for (const p of d.smoke) p.life = Math.min(p.life, p.age + rand(0.3, 0.8));
    this.meteorAt = this.time;
    const { x, y } = d, n = (d.n = this.meteorLod());
    const around = (r0, r1, i, m) => { const a = (i / m) * 6.283 + rand(-0.4, 0.4), r = rand(r0, r1); return { x: x + Math.cos(a) * r, y: y + Math.sin(a) * r }; };
    const nf = Math.max(3, Math.round(7 * n)), np = Math.max(1, Math.round(3 * n));
    this.craters.push({ x, y, age: 0, rot: rand(0, 6), n,
      fires: Array.from({ length: nf }, (_, i) => ({ ...around(20, 120, i, nf), s: rand(0.8, 1.5), end: rand(4, 8) })),
      plumes: Array.from({ length: np }, (_, i) => ({ ...around(i ? 40 : 0, i ? 90 : 10, i, np), s: i ? 0.8 : 1.3 })) });
    if (this.craters.length > 3) this.craters.shift();
    const nb = Math.max(2, Math.round(5 * n));
    d.bursts = Array.from({ length: nb }, (_, i) => ({ ...around(60, 150, i * 2, nb), at: 0.12 + i * (0.5 / nb) + rand(0, 0.05), s: rand(0.7, 1.2) }));
    this.jolt(1.6);
    this.punch?.(x, y);
    // make room for the blast even in a crowded fight
    if (this.parts.length > 200) this.parts.splice(0, Math.min(this.parts.length - 100, 260));
    if (this.shells.length > 100) this.shells.splice(0, this.shells.length - 60);
    this.light(x, y, 400, 0.8, [1, 0.5, 0.18], 1.2, 90);
    // the main blast in layers: a white core, a rolling body, a rising cap
    this.fireball(x, y, 50, 110, 0.85, BLAZE, { rise: 80 });
    this.fireball(x, y, 50, 70, 0.6, [1, 0.8, 0.45], { rise: 30 });
    this.fireball(x, y, 90, 64, 0.9, [1, 0.52, 0.15], { rise: 130, delay: 0.06 });
    // a column of fire driven up out of the crater
    for (let i = 0; i < 4; i++) this.fireball(x + rand(-14, 14), y + rand(-14, 14), 60 + i * 30, 46 - i * 5, 0.7 + i * 0.08, i % 2 ? [1, 0.52, 0.15] : BLAZE, { rise: 120 + i * 30, delay: 0.08 + i * 0.06 });
    const lobes = Math.round(4 + 4 * n);
    for (let i = 0; i < lobes; i++) {
      const a = (i / lobes) * 6.283 + 0.4, c = Math.cos(a), s = Math.sin(a);
      this.fireball(x + c * 50, y + s * 50, rand(15, 40), rand(42, 60), rand(0.55, 0.8), BLAZE, { vx: c * 130, vy: s * 130, rise: rand(20, 60), delay: rand(0, 0.08) });
    }
    this.wave(x, y, [1, 0.55, 0.2], 360, 0.7, 50, 0.45);
    this.wave(x, y, [1, 0.8, 0.5], 220, 0.5, 30, 0.5);
    // a wall of dust rolling outward
    const ring = Math.round(28 * n);
    for (let i = 0; i < ring; i++) {
      const ang = (i / ring) * 6.283 + rand(-0.1, 0.1), v = rand(280, 420);
      this.add({ s: "fx-smoke" + (i % 3), x: x + Math.cos(ang) * 20, y: y + Math.sin(ang) * 20, h: rand(10, 22), vx: Math.cos(ang) * v, vy: Math.sin(ang) * v, vh: rand(10, 40), drag: 3.4, life: rand(0.9, 1.6), size: rand(34, 50), grow: 2.3, col: [0.78, 0.66, 0.52], a: 0.75, rot: rand(0, 6), vr: rand(-1, 1) });
    }
    for (let i = 0; i < 16 * n; i++) this.puff(x + rand(-60, 60), y + rand(-60, 60), rand(40, 130), { size: rand(50, 80), col: ASH, life: rand(1.6, 2.8), vh: rand(50, 110), sp: 70, a: 0.55, grow: 2.2 });
    for (let i = 0; i < 70 * n; i++) this.spark(x, y, 20, [1, rand(0.45, 0.85), 0.2], 380, rand(7, 13), rand(0.5, 1.4));
    for (let i = 0; i < 30 * n; i++) {
      const a = rand(0, 6.28), v = rand(300, 700);
      this.add({ s: "fx-glow", x, y, h: 20, vx: Math.cos(a) * v, vy: Math.sin(a) * v, vh: rand(100, 500), g: 500, drag: 1.2, life: rand(0.4, 0.8), size: rand(6, 10), grow: 0.4, col: [1, 0.8, 0.4], add: 1, streak: 1 });
    }
    for (let i = 0; i < 40 * n; i++) this.add({ s: "fx-glow", x: x + rand(-80, 80), y: y + rand(-80, 80), h: rand(20, 120), vx: rand(-40, 40), vy: rand(-40, 40), vh: rand(30, 90), life: rand(1.5, 3), size: rand(5, 9), grow: 0.3, col: EMBER, add: 1 });
    for (let i = 0; i < 34 * n; i++) this.chunk(x + rand(-15, 15), y + rand(-15, 15), rand(10, 30), 1, i % 6 ? 9 : 15);
    for (const t of this.towers.values()) if (Math.hypot(t.x - x, t.y - y) < 260) t.jolt = 1;
  },

  // Light the sequence throws on the ground.
  meteorLights(L) {
    const d = this.doom;
    if (d && !d.hit) {
      const u = descentAt(d.t, d.calm, d.near);
      L(d.x, d.y, 160 + 200 * u, (0.2 + 0.7 * u * u) * this.gloom, [1, 0.5, 0.18], 60);
    }
    for (const c of this.craters) L(c.x, c.y, 230, 0.8 * (1 - sstep(1, 8, c.age)) * (0.9 + Math.sin(this.time * 13) * 0.1), [1, 0.45, 0.15], 40);
  },

  drawMeteorGround() {
    const S = this.solids;
    for (const c of this.craters) {
      const fade = 1 - sstep(10, 14, c.age), heat = 1 - sstep(0.8, 7, c.age);
      const grow = 0.7 + 0.3 * out3(c.age * 5);
      this.flat("fx-scorch", c.x, c.y, 360 * grow, this.style(1, 1, 1, 0.8 * fade), c.rot);
      this.flat("fx-crater", c.x, c.y, 200 * grow, this.style(0.9, 0.85, 0.8, 0.92 * fade), c.rot, 2);
      S.stand("crater", c.x, this.gy(c.x, c.y) - (1 - fade) * 14, c.y, 72 * grow, 72 * grow, null, { yaw: c.rot });
      if (heat > 0) {
        const fl = 0.85 + Math.sin(this.time * 9 + c.rot) * 0.15;
        this.flat("fx-glow", c.x, c.y, 300, this.style(1, 0.4, 0.1, 0.35 * heat * fl, 1));
        this.flat("fx-cracks", c.x, c.y, 280 * grow, this.style(1, 0.55 + 0.4 * heat, 0.3 + 0.5 * heat, heat * fl, 0.85), c.rot, 4);
        c.fires.forEach((p, i) => {
          const k = heat * (1 - sstep(p.end - 1.5, p.end, c.age));
          if (k <= 0) return;
          this.flat("fx-glow", p.x, p.y, 60 * p.s, this.style(1, 0.45, 0.1, 0.5 * k, 1));
          const g = this.gy(p.x, p.y), z = p.s * (0.4 + 0.6 * k);
          S.stand("flame", p.x, g, p.y, 9 * z, 30 * z, BLAZE, { a: Math.min(1, k * 1.5), seed: i + c.rot, time: c.age });
          S.stand("flame", p.x + 8 * p.s, g, p.y + 4, 6 * z, 18 * z, BLAZE, { a: Math.min(1, k * 1.5), seed: i * 1.7, time: c.age + 2 });
        });
      }
    }
    for (const c of this.chunks) {
      const u = c.age / c.life, k = c.size * Math.min(1, (1 - u) * 5), heat = c.hot ? 1 - sstep(0.3, c.life * 0.9, c.age) : 0;
      S.tumble(c.hot ? "ember" : "chip", c.x, this.gy(c.x, c.y) + c.h + k * 0.35, c.y, k, c.rot, c.seed, c.hot ? null : [0.6, 0.5, 0.45], { glow: Math.max(0.02, heat), burn: c.hot });
      if (heat > 0.3 && !c.rest) {
        const h = c.h + k * 0.35, L = 0.11;
        this.seg("fx-glow", c.x - c.vx * L, c.y - c.vy * L, h - c.vh * L, c.x + c.vx * 0.02, c.y + c.vy * 0.02, h + c.vh * 0.02, k * 0.5, this.style(1, 0.42, 0.1, 0.75 * heat, 1), false, k * 1.7);
      } else if (heat > 0.3 && c.size > 8) S.stand("flame", c.x, this.gy(c.x, c.y) + k * 0.3, c.y, k * 0.5 * heat + 1, k * 1.8 * heat + 3, BLAZE, { a: heat, seed: c.seed, time: c.age });
      if (heat > 0.05) this.halo(c.x, c.y, c.h + k * 0.4, k * 3.2, EMBER, 0.45 * heat);
    }
    const d = this.doom;
    if (!d) return;
    if (!d.hit) {
      const u = descentAt(d.t, d.calm, d.near), a = sstep(0, 0.25, d.t), R = RADIUS * 2;
      const spin = d.calm ? 0 : d.clock * 2.2;
      this.flat("fx-range", d.x, d.y, R, this.style(1, 0.4, 0.15, 0.5 * a, 0.7));
      this.flatRot("fx-sigil", d.x, d.y, R * (1.2 - 0.3 * out3(d.t * 2)), spin, this.style(1, 0.55, 0.2, 0.6 * a, 1));
      this.hoop(d.x, d.y, RADIUS * (1.9 - 0.9 * u), 8, this.style(1, 0.65, 0.3, 0.7 * a, 1));
      this.flat("fx-shadow", d.x, d.y, 40 + 110 * u, this.style(0.05, 0.02, 0.02, 0.55 * u));
      this.flat("fx-glow", d.x, d.y, R * (0.7 + 0.8 * u), this.style(1, 0.45, 0.12, (0.2 + 0.45 * u) * a, 1));
      S.stand("hoop", d.x, this.gy(d.x, d.y), d.y, RADIUS, 30 + 40 * u, [1, 0.45, 0.15], { a: 0.6 * a, seed: 1 });
    } else {
      // the shockwave: a bright front with a dark wake
      const f = d.fx, u = clamp(f / 0.75, 0, 1);
      if (u < 1) {
        const R = 30 + 380 * out3(u), a = (1 - u) ** 1.4;
        this.flat("fx-range", d.x, d.y, R * 2, this.style(1, 0.6, 0.3, a * 0.15, 0.8));
        this.hoop(d.x, d.y, R * 0.93, 28 * (1 - u * 0.5), this.style(0.25, 0.12, 0.05, a * 0.35));
        this.hoop(d.x, d.y, R, 36 * (1 - u * 0.6), this.style(1, 0.6, 0.25, a * 0.8, 1));
        this.hoop(d.x, d.y, R, 12, this.style(1, 0.9, 0.7, a * 0.8, 1));
        const v = clamp((f - 0.08) / 0.6, 0, 1);
        if (v > 0 && v < 1) this.hoop(d.x, d.y, 20 + 210 * out3(v), 18, this.style(1, 0.5, 0.2, (1 - v) * 0.8, 1));
      }
    }
  },

  drawMeteorSky() {
    const d = this.doom;
    if (!d) return;
    const S = this.solids, G = this.gy(d.x, d.y);
    for (const p of d.smoke) if (p.kind === 0) {
      const u = p.age / p.life, s = p.size * (1 + u * 1.6), warm = Math.max(0, 1 - u * 3);
      this.air("fx-smoke" + p.s, p.x, p.y, p.h, s, s, this.style(0.22 + warm * 0.7, 0.17 + warm * 0.25, 0.17, 0.55 * (1 - u) * Math.min(1, u * 8)), p.rot);
    }
    for (const p of d.smoke) if (p.kind) {
      const u = p.age / p.life;
      if (p.kind === 1) this.halo(p.x, p.y, p.h, p.size * (1 - u * 0.6) * 1.6, [1, 0.6, 0.2], 1 - u);
      else {
        this.halo(p.x, p.y, p.h, p.size * 3, [1, 0.45, 0.12], 0.7 * (1 - u));
        S.tumble("ember", p.x, this.gy(p.x, p.y) + p.h, p.y, p.size * (1 - u * u), p.rot * 5, p.size, null, { glow: 1, burn: true });
      }
    }
    if (!d.hit) {
      const u = descentAt(d.t, d.calm, d.near);
      if (u <= 0 || !d.rock) return;
      const p = d.rock, len = Math.hypot(d.ox, d.oy, d.oh), c = d.clock;
      const R = (d.calm ? 70 : 70 + 26 * u), a = sstep(0, 0.08, u);
      const wob = 1 + Math.sin(c * 47) * 0.06 + Math.sin(c * 29) * 0.05;
      const tail = Math.min(len * u + R, 620);
      const back = (k) => [p.x + (d.ox / len) * k, G + p.h + (d.oh / len) * k, p.y + (d.oy / len) * k];
      const at = back(0);
      this.halo(p.x, p.y, p.h, R * 5, [1, 0.38, 0.1], 0.3 * a);
      S.tumble("meteor", at[0], at[1], at[2], R * a, c * 2.5, 3, [1.2, 1.0, 0.95], { glow: 0.85, burn: true });
      S.between("tail", back(-R * 0.15), back(tail), R * 0.62 * wob, [1, 0.45, 0.12], { a, seed: 1, time: c });
      S.between("tail", back(R * 0.2), back(tail * 0.55), R * 0.42 / wob, [1, 0.7, 0.3], { a: a * 0.7, seed: 5, time: c * 1.3 });
      const h = back(-R * 0.3);
      this.halo(h[0], h[2], h[1] - this.gy(h[0], h[2]), R * 2, [1, 0.5, 0.15], 0.45 * a);
      return;
    }
    const f = d.fx;
    if (f < 1.4) {
      const g = out3(f / 0.5), fade = 1 - sstep(0.35, 1.3, f);
      this.halo(d.x, d.y, 50, 560 * (0.5 + g), [1, 0.45, 0.12], 0.2 * fade);
      const core = Math.max(0, 1 - f / 0.35);
      if (core > 0) {
        this.halo(d.x, d.y, 40, 320, [1, 0.85, 0.6], core * 0.6);
      }
    }
  },
};
