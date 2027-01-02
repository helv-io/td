// What each of the 35 towers does when it fights: the life about it between
// shots, the gathering before a shot, the release, the shot in flight and
// its impact. Mixed in beside fx3.js. The host may supply `onSound(cue,
// kind, level, x, y)` for the cues of the clips and `setShake(k)`.
import { TINTS, TOWER_ART } from "./art3.js";
import { ROSTER_TOWERS } from "./roster.js";
import { Keep, pointsOf, towerKey } from "./tower3.js";
import { DUST } from "./fx3.js";

const { ARCANE, FROST, STORM, FIRE, VENOM, GOLD, HOLY } = TINTS;
const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
export const ARCHER = 0, CATAPULT = 1, MAGE = 2, BALLISTA = 3, BANNER = 4, BARRACKS = 5, ALCHEMIST = 6;
// World units per unit of the tower models.
export const TOWER_SCALE = 54;
// On the battlefield towers stand a little larger, to read from afar.
export const FIELD_SCALE = 64;

const PALE = [1, 0.95, 0.8], STEEL = [0.75, 0.88, 1], AMBER = [1, 0.75, 0.35], SMOKE = [0.5, 0.46, 0.44], STEAM = [0.92, 0.92, 0.95];
const LEAF = [0.6, 0.9, 0.35], AZURE = [0.5, 0.55, 1], ROSE = [1, 0.45, 0.9], BLOOD = [1, 0.35, 0.2], GREEK = [1, 0.72, 0.25];

// The shot of every level.
//   m, len, wide, tint   the solid that flies
//   arc                  how high it climbs, as a share of the distance
//   trail, tw, tl        colour, width and length of its wake
//   more                 extra shots loosed beside it, for show
//   spin                 extra shots or motes wound about it
//   wake                 what it sheds on the way
//   hit                  size of the impact
export const SHOTS = [
  [ // archer
    { m: "arrow", len: 24, arc: 0.1, trail: PALE, tw: 4, tl: 30, hit: 1 },
    { m: "arrow", len: 25, arc: 0.1, trail: [0.8, 0.9, 1], tw: 5, tl: 36, more: 1, hit: 1.15 },
    { m: "arrow", len: 27, arc: 0.12, trail: AMBER, tw: 6, tl: 44, more: 2, tint: [1.15, 1.05, 0.85], hit: 1.35, wake: "glint" },
    { m: "arrow", len: 32, arc: 0.24, trail: [0.75, 1, 0.45], tw: 6, tl: 56, hit: 1.3, wake: "leaf", bend: 16 },
    { m: "bolt", len: 20, arc: 0.05, trail: VENOM, tw: 7, tl: 36, tint: [0.7, 1.3, 0.6], hit: 1.1, wake: "drip", halo: 16 },
  ],
  [ // catapult
    { m: "rock", len: 15, arc: 0.4, trail: PALE, tw: 8, tl: 30, ta: 0.25, hit: 1, tumble: 7 },
    { m: "rock", len: 18, arc: 0.42, trail: PALE, tw: 10, tl: 40, ta: 0.3, hit: 1.15, tumble: 7, wake: "grit" },
    { m: "rock", len: 21, arc: 0.45, trail: AMBER, tw: 14, tl: 56, ta: 0.5, hit: 1.3, tumble: 8, wake: "grit", more: 2, tint: [1.1, 1, 0.9] },
    { m: "rock", len: 30, arc: 0.55, trail: [1, 0.85, 0.6], tw: 20, tl: 80, ta: 0.5, hit: 1.8, tumble: 5, wake: "dust" },
    { m: "bomb", len: 19, arc: 0.22, trail: FIRE, tw: 22, tl: 70, ta: 0.8, hit: 1.4, tumble: 8, wake: "smoke", halo: 50, tail: 1 },
  ],
  [ // mage
    { m: "orb", len: 9, arc: 0.08, trail: ARCANE, tw: 14, tl: 44, halo: 36, hit: 1, wake: "star", wobble: 4 },
    { m: "gem", len: 13, arc: 0.1, trail: AZURE, tw: 15, tl: 52, halo: 42, hit: 1.2, wake: "star", spin: 2, bend: 14 },
    { m: "orb", len: 12, arc: 0, trail: ROSE, tw: 18, tl: 60, halo: 50, hit: 1.5, wake: "star", beam: 5 },
    { m: "shard", len: 30, arc: 0.06, trail: FROST, tw: 16, tl: 56, halo: 42, hit: 1.3, wake: "frost", spin: 3 },
    { m: "orb", len: 12, arc: 0, trail: STORM, tw: 16, tl: 50, halo: 46, hit: 1.4 },
  ],
  [ // ballista
    { m: "bolt", len: 40, arc: 0.02, trail: [1, 0.85, 0.6], tw: 9, tl: 70, hit: 1 },
    { m: "bolt", len: 44, arc: 0.02, trail: STEEL, tw: 11, tl: 90, hit: 1.2, rings: 1 },
    { m: "bolt", len: 50, arc: 0.02, trail: GOLD, tw: 14, tl: 110, hit: 1.45, rings: 2, halo: 26, wake: "glint" },
    { m: "lance", len: 66, arc: 0.01, trail: [1, 0.6, 0.22], tw: 22, tl: 150, hit: 2.2, rings: 3, halo: 46, wake: "ember", tail: 1 },
    { m: "bolt", len: 30, arc: 0.02, trail: [1, 0.8, 0.5], tw: 8, tl: 60, hit: 0.8 },
  ],
  [{ trail: [1, 0.6, 0.4], hit: 1 }, { trail: [0.6, 0.75, 1], hit: 1.15 }, { trail: GOLD, hit: 1.3 }, { trail: HOLY, hit: 1.7 }, { trail: GOLD, hit: 1.4 }],
  [{ trail: PALE, hit: 1 }, { trail: STEEL, hit: 1.15 }, { trail: [0.6, 0.8, 1], hit: 1.3 }, { trail: HOLY, hit: 1.6 }, { trail: BLOOD, hit: 1.6 }],
  [ // alchemist
    { m: "flask", len: 13, arc: 0.32, trail: FIRE, tw: 8, tl: 28, halo: 28, hit: 0.55, tumble: 10, wake: "drip" },
    { m: "flask", len: 14, arc: 0.34, trail: [1, 0.45, 0.15], tw: 10, tl: 36, halo: 32, hit: 0.68, tumble: 10, wake: "drip", more: 1 },
    { m: "flask", len: 16, arc: 0.36, trail: [1, 0.5, 0.2], tw: 12, tl: 44, halo: 38, hit: 0.82, tumble: 11, wake: "ember", more: 2 },
    { m: "flask", len: 17, arc: 0.36, trail: VENOM, tw: 14, tl: 50, halo: 40, hit: 1, tumble: 9, wake: "fume", more: 1 },
    { m: "pot", len: 16, arc: 0.22, trail: GREEK, tw: 22, tl: 70, halo: 50, hit: 1.05, tumble: 8, wake: "smoke", tail: 1 },
  ],
];
export const shotOf = (kind, level) => SHOTS[kind][level] || SHOTS[kind][0];

// A tower standing at (x, y). `m` is its model, or null while it loads.
export function makeKeep(kind, tier, x, y, m, yaw = 0, sc = TOWER_SCALE) {
  const art = TOWER_ART[kind];
  const t = { kind, tier, x, y, yaw, art, lv: art.levels[tier], key: towerKey(art.key, tier), shot: shotOf(kind, tier), def: ROSTER_TOWERS[kind].tiers[tier],
    sc, top: 90, half: 30, age: 0, kick: 0, jolt: 0, ph: rand(0, 6), since: 99, gap: 2, keep: null, count: 0, fuse: 0, next: rand(1, 4), detail: 1 };
  t.gap = t.def.cd;
  if (m) dress(t, m);
  return t;
}
export function dress(t, m) {
  t.keep = new Keep(m);
  const [lo, hi] = m.body || m.bounds;
  t.top = m.height * t.sc;
  t.half = clamp(Math.min(hi[0] - lo[0], hi[2] - lo[2]) * 0.5 * t.sc, 20, 46);
  t.pts = {};
  for (const k of ["muzzle", "glow", "fire", "smoke", "fizz", "door", "coins", "fuse", "vent"]) t.pts[k] = pointsOf(m, k);
  return t;
}
// From the model's space into the world.
export function toWorld(t, p) {
  const c = Math.cos(t.yaw), s = Math.sin(t.yaw), k = t.sc;
  return { x: t.x + (p[0] * c + p[2] * s) * k, y: t.y + (-p[0] * s + p[2] * c) * k, h: p[1] * k };
}
export const pointOf = (t, name) => (t.keep ? toWorld(t, t.keep.point(name)) : { x: t.x, y: t.y, h: t.top * 0.7 });
export const muzzleOf = (t, i) => (t.keep ? toWorld(t, t.keep.muzzle(i)) : { x: t.x, y: t.y, h: 60 });
export function aimAt(t, x, y, h = 20, snap = false) {
  if (!t.keep) return;
  const dx = x - t.x, dy = y - t.y, c = Math.cos(t.yaw), s = Math.sin(t.yaw);
  const from = t.keep.tilts ? t.keep.m.turns.tilts[1] * t.sc : t.top * 0.7;
  t.keep.face(dx * c - dy * s, dx * s + dy * c, h - from, snap);
}
// The heading the tower aims along, in the world.
const headingOf = (t) => t.yaw + (t.keep ? t.keep.aim : 0);

export const volley = {
  // ---------- the tower itself ----------
  enlistKeep(t) {
    if (t.keep) t.keep.onCue = (name) => this.cue(t, name);
    return t;
  },

  // The simulation loosed a shot at (x, y).
  loose(t, x, y, h = 20) {
    const burst = t.def.burst > 1 && t.since < 0.3;
    t.kick = 1; t.since = 0; t.count++; t.fuse = 0; t.n = 0;
    t.tx = x; t.ty = y; t.th = h;
    if (t.keep) {
      // a late turn is hurried along so the shot leaves forward
      aimAt(t, x, y, h);
      let d = (t.keep.aimGoal - t.keep.aim) % (Math.PI * 2);
      if (d > Math.PI) d -= Math.PI * 2; if (d < -Math.PI) d += Math.PI * 2;
      if (Math.abs(d) > 0.5) t.keep.aim += d * 0.8;
      t.keep.next = t.shot.more || t.def.volley > 1 ? 0 : t.keep.next;
      t.inBurst = burst ? (t.inBurst || 0) + 1 : 0;
      t.keep.loose(t.inBurst < t.def.burst - 1 ? 0.16 : t.gap - t.inBurst * 0.16);
    }
    if (t.kind === MAGE && t.tier === 4) this.release(t, muzzleOf(t, 0), x, y, h);
  },

  // A flourish of a tower that does not shoot.
  cheer(t, quiet = false) {
    if (!t.keep || t.keep.busy || t.keep.shot >= 0 || t.off > 0) return;
    t.quiet = quiet;
    t.keep.volley(() => { t.kick = 1; t.since = 0; this.flourish(t); });
  },

  cue(t, name) {
    // towers that shoot often keep their fanfare for now and then
    if ((name === "cheer" || name === "bell" || name === "horn") && t.def.dmg > 0 && t.kind !== BARRACKS) {
      if (this.time - (t.hailed ?? -99) < 7) return;
      t.hailed = this.time;
    }
    if (!t.quiet || name === "coins") this.onSound?.(name, t.kind, t.tier, t.x, t.y);
    if (t.detail < 0.3) return;
    const col = t.lv.col || t.shot.trail, P = (k) => (t.pts[k]?.length ? pointOf(t, t.pts[k][0].name) : null);
    const M = P("muzzle") || P("glow") || P("door") || { x: t.x, y: t.y, h: t.top * 0.7 };
    switch (name) {
      case "draw": if (t.tier >= 2) this.twinkle(M.x, M.y, M.h, t.shot.trail, 12, 0.3, 0); break;
      case "crank": if (t.kind !== ARCHER) this.sparks(2, M.x, M.y, M.h * 0.8, AMBER, 40, 4); break;
      case "load": this.puff(M.x, M.y, M.h, { size: 8, col: DUST, life: 0.4, a: 0.4 }); break;
      case "fuse": t.fuse = 1; { const F = P("fuse") || M; this.sparks(6, F.x, F.y, F.h, FIRE, 60, 5); this.glow(F.x, F.y, F.h, FIRE, 24, 0.2); } break;
      case "charge":
        this.gather(8 + t.tier * 4, M.x, M.y, M.h, col, 34 + t.tier * 6, Math.max(0.2, t.keep.lead * 0.8));
        if (t.tier >= 1) this.band(M.x, M.y, M.h, col, 34 + t.tier * 5, 6, Math.max(0.2, t.keep.lead * 0.8), { a: 0.7 });
        break;
      case "vent": {
        const list = t.pts.vent.length ? t.pts.vent.map((p) => pointOf(t, p.name)) : [M];
        for (const V of list) for (let i = 0; i < 4; i++) this.puff(V.x, V.y, V.h, { size: 10, col: t.kind === ALCHEMIST && t.tier === 3 ? [0.7, 0.9, 0.55] : STEAM, life: 0.8, a: 0.55, vh: rand(30, 60), sp: 30 });
        break;
      }
      case "slam":
        this.burstDust(t.x, t.y, 6 + t.tier * 2, t.half);
        if (t.tier >= 2) this.ring(t.x, t.y, DUST, t.half * 3.4, 0.35, 0.4);
        break;
      case "cheer": for (let i = 0; i < 3 + t.tier; i++) this.twinkle(t.x + rand(-20, 20), t.y + rand(-20, 20), t.top * rand(0.6, 1), col, 10, 0.6, 30); break;
      case "drum":
        this.ring(t.x, t.y, t.shot.trail, t.half * 4, 0.45, 0.6);
        this.wave(t.x, t.y, t.shot.trail, t.half * 2.2, 0.4, 14, 0.6);
        this.burstDust(t.x, t.y, 5, t.half);
        break;
      case "bell": case "horn":
        for (let i = 0; i < 3; i++) this.band(M.x, M.y, M.h, name === "bell" ? HOLY : GOLD, 8, 40 + i * 14, 0.5, { delay: i * 0.1, a: 0.7 });
        break;
      case "coins": { const C = P("coins") || M; this.bits(10, "coin", C.x, C.y, C.h, 7, { up: 1.1 }); this.glow(C.x, C.y, C.h, GOLD, 60, 0.4); } break;
      case "bubble": { const F = P("fizz") || M; for (let i = 0; i < 6; i++) this.mote(F.x + rand(-8, 8), F.y + rand(-8, 8), F.h, col, 8); this.glow(F.x, F.y, F.h, col, 34, 0.3, 0.6); } break;
      case "whoosh": this.slash(M.x, M.y, M.h, headingOf(t), 26, t.shot.trail); break;
    }
  },

  // Advances one tower. dt runs its body, sdt its fighting.
  stepKeep(t, dt, sdt) {
    t.age += dt;
    t.kick = Math.max(0, t.kick - dt * 4);
    t.jolt = Math.max(0, t.jolt - dt * 2.5);
    t.since += sdt;
    if (!t.keep) return;
    const K = t.keep, off = t.off > 0;
    const heavy = t.kind === CATAPULT || t.kind === BALLISTA;
    // far towers move their crews at a lower rate
    t.acc = (t.acc || 0) + dt; t.sacc = (t.sacc || 0) + sdt;
    const every = t.detail < 0.5 && K.shot < 0 && !K.busy ? 1 / 15 : 0;
    if (t.acc >= every) { K.step(off ? 0 : t.acc * (this.reduced ? 0.5 : 1), t.sacc, heavy ? 7 : 11); t.acc = t.sacc = 0; }
    if (K.busy || t.detail <= 0) return;
    const amb = (this.reduced ? 0.4 : 1) * t.detail;
    const tick = (rate) => Math.random() < dt * rate * amb;
    const lv = t.lv, col = lv.col || t.shot.trail, L = t.tier;
    if (off) {
      if (Math.random() < sdt * 8) this.flame(t.x + rand(-20, 20), t.y + rand(-20, 20), rand(10, t.top * 0.7), rand(14, 22), 0.6);
      if (Math.random() < sdt * 6) this.puff(t.x, t.y, t.top * 0.8, { size: 16, col: [0.25, 0.22, 0.22], life: 1.4, a: 0.55, vh: 30 });
      return;
    }
    const M = () => pointOf(t, t.pts.muzzle[0]?.name || t.pts.glow[0]?.name || "muzzle");
    // gathering
    const ch = K.charge;
    if (ch > 0 && sdt > 0) {
      if (t.kind === MAGE) {
        const p = M();
        if (Math.random() < sdt * (20 + L * 12) * amb) this.gather(1, p.x, p.y, p.h, col, 40 + L * 6, 0.25, 9);
        if (Math.random() < sdt * (6 + L * 6) * amb) {
          const g = t.pts.glow.length > 1 && Math.random() < 0.5 ? pointOf(t, t.pts.glow[1 + ((Math.random() * (t.pts.glow.length - 1)) | 0)].name) : null;
          const a = rand(0, 6.28), r = 22 + L * 5;
          const q = g || { x: p.x + Math.cos(a) * r, y: p.y + Math.sin(a) * r, h: p.h + rand(-r, r * 0.6) };
          this.zap(q.x, q.y, q.h, p.x, p.y, p.h, { life: 0.12, w: 0.35 + L * 0.06, col });
        }
      } else if (t.kind === ALCHEMIST && Math.random() < sdt * 20 * amb) { const p = M(); this.mote(p.x, p.y, p.h, col, 8); }
      else if (L >= 2 && (t.kind === BALLISTA || t.kind === ARCHER) && Math.random() < sdt * 14 * amb) { const p = M(); this.gather(1, p.x, p.y, p.h, t.shot.trail, 22, 0.2, 6); }
    }
    if (t.fuse > 0 && sdt > 0) {
      const F = pointOf(t, t.pts.fuse[0]?.name || "muzzle");
      if (Math.random() < sdt * 40) this.spark(F.x, F.y, F.h, [1, 0.8, 0.3], 60, 5, 0.25);
      if (Math.random() < sdt * 8) this.puff(F.x, F.y, F.h, { size: 5, col: SMOKE, life: 0.6, a: 0.4 });
      if ((t.fuse -= sdt) < 0) t.fuse = 0;
    }
    // idle life
    for (const s of t.pts.smoke) if (tick(3.5)) {
      const p = pointOf(t, s.name);
      this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x: p.x, y: p.y, h: p.h, vx: rand(5, 11), vy: rand(-3, 3), vh: rand(14, 22), life: rand(1.6, 2.4), size: 8 * s.size, grow: 3.4, col: t.kind === ALCHEMIST && L === 3 ? [0.65, 0.85, 0.5] : [0.85, 0.82, 0.8], a: 0.4, rot: rand(0, 6), vr: 0.4, fadeIn: 0.15 });
    }
    for (const s of t.pts.fizz) if (tick(7)) { const p = pointOf(t, s.name); this.mote(p.x + rand(-6, 6), p.y + rand(-6, 6), p.h, col, 6 * s.size); }
    for (const s of t.pts.fire) if (tick(2)) { const p = pointOf(t, s.name); this.ember(p.x, p.y, p.h + 6); }
    for (const s of t.pts.coins) if (tick(4)) { const p = pointOf(t, s.name); this.twinkle(p.x + rand(-22, 22), p.y + rand(-22, 22), p.h + rand(-4, 10), GOLD, 12, 0.6, 0); }
    if (t.kind === BANNER && tick(3 + L)) this.twinkle(t.x + rand(-26, 26), t.y + rand(-26, 26), rand(10, t.top), GOLD, rand(6, 11), 1.2, 18);
    if (t.kind === MAGE && tick(4 + L)) { const p = M(); this.mote(p.x + rand(-14, 14), p.y + rand(-14, 14), p.h + rand(-10, 10), col); }
    if (lv.rays && tick(4)) this.mote(t.x + rand(-30, 30), t.y + rand(-30, 30), rand(0, t.top * 0.7), col, 8);
    if (lv.leaves && tick(1.5)) this.add({ s: "fx-leaf", x: t.x + rand(-25, 25), y: t.y + rand(-25, 25), h: t.top * 0.85, vx: rand(5, 18), vh: -22, life: 3, size: 6, col: LEAF, vr: 3 });
    if (lv.mist && tick(3)) this.puff(t.x + rand(-30, 30), t.y + rand(-30, 30), 6, { size: 18, col: [0.8, 0.92, 1], life: 1.8, a: 0.3, vh: 3 });
    if (lv.arcs && tick(3)) {
      const p = M(), a = rand(0, 6.28);
      this.zap(p.x, p.y, p.h, p.x + Math.cos(a) * 24, p.y + Math.sin(a) * 24, p.h + rand(-10, 24), { life: 0.14, w: 0.45 });
    }
    if (t.buff > 0 && tick(1.2)) this.add({ s: "p-haste", x: t.x + rand(-22, 22), y: t.y + rand(-22, 22), h: 10, vh: 22, life: 1, size: 8, a: 0.8, fadeIn: 0.3, icon: 1 });
  },

  // Queues the body of a tower for drawing.
  placeKeep(t, skin, o = {}) {
    if (!t.keep) return;
    const j = t.jolt && !this.reduced ? Math.sin(t.jolt * 40) * 3 * t.jolt : 0;
    const p = t.keep.pose();
    skin.place(t.keep.m, Object.assign({ x: t.x + j, y: this.gy(t.x, t.y), z: t.y, s: t.sc, yaw: t.yaw, roll: j * 0.012,
      tint: t.off > 0 ? [0.42, 0.4, 0.42, 0.5] : null, flash: t.kind === MAGE ? t.kick * 0.1 + t.keep.charge * 0.05 : 0, lod: t.lod || 0 }, p, o));
  },

  drawKeepGlow(t) {
    if (!t.keep || t.keep.busy) return;
    const lv = t.lv, T = this.reduced ? 0 : this.time, dk = this.dusk || 0, S = this.solids, g = this.gy(t.x, t.y), L = t.tier;
    if (this.ward > 0 && t.kind !== BANNER) {
      const a = Math.min(1, this.ward) * (0.5 + Math.sin(T * 4 + t.ph) * 0.12);
      S.stand("dome", t.x, g, t.y, t.half * 1.6, t.top * 1.15, HOLY, { a, time: T + t.ph });
    }
    if (t.off > 0) {
      for (let i = 0; i < 3; i++) {
        const ang = T * 4 + i * 2.1;
        S.stand("star", t.x + Math.cos(ang) * 20, g + t.top + 12, t.y + Math.sin(ang) * 20, 13, 13, null, { yaw: T * 5 + i });
      }
      return;
    }
    if (t.rank > 0) {
      const n = Math.min(5, t.rank);
      for (let i = 0; i < n; i++) {
        const ang = (i / n) * 6.28 + T * 0.8;
        S.stand("star", t.x + Math.cos(ang) * (t.half + 8), g + 10 + Math.sin(T * 3 + i) * 2, t.y + Math.sin(ang) * (t.half + 8), 10, 10, null, { yaw: ang + Math.PI / 2 });
      }
    }
    const ch = t.keep.charge, far = t.detail < 0.5;
    t.pts.fire.forEach((s, i) => {
      const p = pointOf(t, s.name), k = s.size * (1 + t.kick * 0.5);
      S.stand("flame", p.x, g + p.h - 1, p.y, 5 * k, 16 * k, [1, 0.6, 0.2], { seed: t.ph + i, time: T, a: 0.95 });
      if (!far) this.halo(p.x, p.y, p.h + 6, 30 * k, FIRE, 0.3 + dk * 0.3);
    });
    if (t.fuse > 0) { const F = pointOf(t, t.pts.fuse[0]?.name || "muzzle"); this.halo(F.x, F.y, F.h, 22 + Math.sin(T * 60) * 6, [1, 0.8, 0.4], 1, "fx-star"); }
    if (ch > 0 && t.pts.muzzle.length) {
      const p = pointOf(t, "muzzle"), c = lv.col || t.shot.trail;
      if (t.kind === MAGE) {
        this.halo(p.x, p.y, p.h, (30 + L * 10) * (0.4 + ch), c, ch);
        this.halo(p.x, p.y, p.h, 14 * ch + 4, [1, 1, 1], ch);
        if (L >= 1 && !far) for (let i = 0; i < Math.min(3, L); i++) {
          const r = (28 + L * 4) * (1 - ch * 0.7), a = T * 6 + i * 2.1;
          this.orbit(p, r, a, i, c, 0.7 * ch);
        }
      } else if (L >= 2 || t.kind === ALCHEMIST) this.halo(p.x, p.y, p.h, 26 * ch, c, 0.6 * ch);
    }
    if (!lv.col) return;
    const col = lv.col, pulse = 0.75 + Math.sin(T * 3 + t.ph) * 0.15 + t.kick * 0.6 + ch * 0.6;
    const soft = t.kind === BANNER || lv.rays ? 0.22 : lv.mist || lv.arcs ? 0.28 : 0.4;
    for (const s of far ? t.pts.glow.slice(0, 1) : t.pts.glow) {
      const p = pointOf(t, s.name);
      this.halo(p.x, p.y, p.h, 48 * s.size * (1 + t.kick * 0.3 + ch * 0.3), col, Math.min(1, soft * pulse * (0.8 + dk * 0.6)));
    }
    if (lv.rays) {
      const p = pointOf(t, t.pts.glow[0]?.name || "glow");
      this.air("fx-burst", p.x, p.y, p.h, 120, 120, this.style(col[0], col[1], col[2], 0.16 + dk * 0.12 + t.kick * 0.3, 1), T * 0.25);
    }
    if (lv.orbit && !far) {
      const p = pointOf(t, "muzzle");
      t.spinA = (t.spinA || 0) + (this.frameDt || 0.016) * (1.8 + ch * 10 + t.kick * 6);
      for (let i = 0; i < lv.orbit; i++) {
        const ang = t.spinA + t.ph + (i / lv.orbit) * 6.28, R = (20 + L * 4) * (1 - ch * 0.5 + t.kick * 0.5);
        const x = p.x + Math.cos(ang) * R, y = p.y + Math.sin(ang) * R, h = p.h + Math.sin(ang * 2 + i) * 6;
        this.halo(x, y, h, 16, col, 0.7);
        S.tumble(L === 3 ? "shard" : "gem", x, g + h, y, L === 3 ? 12 : 6, ang * 2, i + 1, col, { glow: 0.8 });
      }
    }
  },
  // A tilted ring about a point.
  orbit(p, r, a, i, col, alpha) {
    const tilt = 0.6 + i * 0.7, c = Math.cos(a), s = Math.sin(a), ct = Math.cos(tilt), st = Math.sin(tilt);
    const X = [c * r, 0, s * r], Y = [-s * st * r, ct * r, c * st * r], Z = [-s * ct * r, -st * r, c * ct * r];
    this.solids.raw("torus", p.x, this.gy(p.x, p.y) + p.h, p.y, X, Y, Z, col, alpha, 0, 0, a);
  },

  // ---------- release ----------
  // Starts a shot. `o` carries tx, ty, h1, dur and the flags of the shot.
  launch(t, o) {
    const S = shotOf(o.kind, o.level), i = t && !o.shard ? (t.n = (t.n || 0) + 1) - 1 : 0;
    const mz = o.shard ? { x: o.sx, y: o.sy, h: 6 } : t ? muzzleOf(t, S.more || t.def.volley > 1 ? i : undefined) : { x: o.sx, y: o.sy, h: 60 };
    const m = { h1: 18, t: 0, dur: 0.5, ...o, S, sx: mz.x, sy: mz.y, h0: mz.h, spin: rand(0, 6), bend: o.bend ?? (S.bend ? (i % 2 ? 1 : -1) * S.bend * (i === 0 && o.kind === ARCHER ? 0.3 : 1) : o.kind === ARCHER ? rand(-6, 6) : 0), from: t, emit: 0 };
    if (S.beam) m.bend = 0;
    if (!o.shard && t) {
      if (i === 0) this.release(t, mz, m.tx, m.ty, m.h1, m);
      else this.glow(mz.x, mz.y, mz.h, S.trail, 22, 0.12, 0.7);
      // the rest of the crew looses with the first
      if (i === 0 && S.more && !o.alone) {
        const n = t.detail < 0.5 ? Math.min(1, S.more) : S.more, lob = t.def.lob;
        for (let k = 1; k <= n; k++) {
          const side = k % 2 ? 1 : -1, q = muzzleOf(t, k), a = rand(0, 6.28), r = lob ? rand(14, 26) : 0;
          (this.extras ||= []).push({ ...m, extra: true, sx: q.x, sy: q.y, h0: q.h, ox: Math.cos(a) * r, oy: Math.sin(a) * r, tx: m.tx + Math.cos(a) * r, ty: m.ty + Math.sin(a) * r,
            lead: m, t: -1, lag: Math.min(0.4, (0.05 * k) / Math.max(0.2, m.dur)), bend: side * (lob ? 10 : 12), spin: rand(0, 6), small: 0.75 });
        }
      }
    }
    return m;
  },

  release(t, p, tx, ty, th, m) {
    const S = t.shot, L = t.tier, { x, y, h } = p;
    const d = Math.hypot(tx - x, ty - y) || 1, dx = (tx - x) / d, dy = (ty - y) / d, dh = (th - h) / d, dir = [dx, dh, dy];
    switch (t.kind) {
      case ARCHER:
        if (L === 0) this.glow(x, y, h, PALE, 14, 0.1, 0.5);
        else if (L === 1) this.glow(x, y, h, S.trail, 20, 0.12, 0.6);
        else if (L === 2) { this.glow(x, y, h, AMBER, 28, 0.14, 0.7); this.band(x, y, h, AMBER, 3, 12, 0.2, { d: dir, rise: 14, a: 0.6 }); }
        else if (L === 3) { this.glow(x, y, h, GOLD, 34, 0.16, 0.7); this.bits(3, "leaf", x, y, h, 6, { col: LEAF, sp: 0.5, up: 0.5 }); }
        else { this.glow(x, y, h, VENOM, 28, 0.16, 0.8); this.spray(4, x, y, h, dx, dy, dh, VENOM, 80, 5); }
        break;
      case CATAPULT:
        if (L === 4) {
          this.jet(x, y, h, dx, dy, 0.45, 70, 22, [1, 0.62, 0.22], 0.35);
          this.fireball(x + dx * 10, y + dy * 10, h + 4, 20, 0.4, [1, 0.6, 0.2], { vx: dx * 40, vy: dy * 40 });
          this.band(x, y, h, AMBER, 8, 30, 0.35, { d: [dx, 0.45, dy], rise: 40 });
          for (let i = this.many(8, x, y); i > 0; i--) this.puff(x, y, h, { size: 18, col: SMOKE, life: 1.3, a: 0.6, sp: 30, vx: dx * rand(30, 110), vy: dy * rand(30, 110), vh: rand(15, 45) });
          this.spray(14, x, y, h, dx, dy, 0.5, FIRE, 200, 7);
          this.light(x, y, 150, 1.1, FIRE, 0.35, h);
          this.burstDust(t.x, t.y, 8, t.half);
          this.setShake?.(0.012);
        } else {
          this.burstDust(t.x, t.y, 4 + L * 3, t.half * 0.9);
          this.puff(x, y, h, { size: 10 + L * 3, col: DUST, life: 0.5, a: 0.45 });
          if (L >= 2) this.band(x, y, h, S.trail, 6, 20 + L * 6, 0.3, { d: [dx, 1, dy], rise: 20, a: 0.5 });
          if (L === 3) { this.ring(t.x, t.y, DUST, 130, 0.45, 0.5); this.bits(4, "chip", t.x, t.y, 6, 5); this.setShake?.(0.01); }
        }
        break;
      case MAGE: {
        const col = t.lv.col;
        this.glow(x, y, h, col, 54 + L * 10, 0.28);
        this.burst(x, y, h, col, 30 + L * 6, 0.16);
        this.light(x, y, 110 + L * 15, 0.6, col, 0.35, h);
        if (L >= 1) this.band(x, y, h, col, 8, 34 + L * 6, 0.35, { d: dir, rise: 16 });
        if (L === 2 && m) {
          const b = this.ray(x, y, h, tx, ty, th, ARCANE, S.beam, m.dur + 0.25, { hold: true, grow: (m.dur + 0.25) / Math.max(0.08, m.dur) });
          b.follow = (b) => { b.x2 = m.tx; b.y2 = m.ty; };
          this.band(x, y, h, ROSE, 10, 40, 0.4, { d: dir, rise: 50, delay: 0.08 });
          this.decal("fx-sigil", t.x, t.y, 110, ARCANE, 0.7, 0.6);
        }
        if (L === 3) { this.bits(m?.freeze ? 8 : 4, "shard", x, y, h, 8, { col: FROST, glow: 0.6, sp: 0.6 }); if (m?.freeze) { this.wave(t.x, t.y, FROST, 70, 0.5, 20); this.decal("fx-sigil", t.x, t.y, 120, FROST, 0.8, 0.7); } }
        if (L === 4) {
          this.band(x, y, h, STORM, 10, 60, 0.4); this.band(x, y, h, STORM, 10, 44, 0.35, { d: dir, rise: 30 });
          this.zap(x + rand(-30, 30), y + rand(-30, 30), h + 160, x, y, h, { life: 0.25, w: 0.9 });
          this.sparks(10, x, y, h, STORM, 120, 7);
        }
        break;
      }
      case BALLISTA: {
        const k = S.hit;
        this.glow(x, y, h, S.trail, 30 * k, 0.15);
        this.burst(x, y, h, S.trail, 24 * k, 0.12);
        for (let i = 0; i < (S.rings || 0); i++) this.band(x, y, h, S.trail, 5, (16 + i * 6) * Math.min(k, 1.5), 0.3, { d: dir, rise: 30 + i * 40, delay: i * 0.04, a: 0.7 });
        if (L < 4) this.puff(t.x - dx * 10, t.y - dy * 10, h * 0.6, { size: 10 * k, col: DUST, life: 0.5, a: 0.4, vx: -dx * 40, vy: -dy * 40 });
        if (L === 3) { this.spray(12, x, y, h, dx, dy, dh, FIRE, 220, 7, 0.35); this.light(x, y, 130, 0.8, FIRE, 0.3, h); this.burstDust(t.x, t.y, 8, t.half); this.setShake?.(0.012); }
        break;
      }
      case ALCHEMIST: {
        const col = S.trail;
        this.spray(4 + L * 2, x, y, h, dx, dy, 0.8, col, 90, 6);
        this.glow(x, y, h, col, 26 + L * 5, 0.2, 0.7);
        if (L === 1 || L === 2) for (let i = 0; i < 2 + L; i++) this.puff(x, y, h, { size: 10, col: STEAM, life: 0.7, a: 0.5, vx: dx * 40, vy: dy * 40, vh: 40 });
        if (L === 2) this.band(x, y, h, col, 5, 20, 0.3, { d: [dx, 1, dy], rise: 20 });
        if (L === 3) for (let i = 0; i < 3; i++) this.puff(x, y, h, { size: 12, col: [0.55, 0.85, 0.3], life: 0.8, a: 0.45, vh: 25 });
        if (L === 4) {
          this.jet(x, y, h, dx, dy, 0.35, 80, 18, GREEK, 0.45);
          this.fireball(x + dx * 8, y + dy * 8, h, 14, 0.35, GREEK, { vx: dx * 60, vy: dy * 60 });
          this.light(x, y, 140, 0.9, FIRE, 0.4, h);
        }
        break;
      }
    }
  },

  // What a banner or barracks throws off at the height of its flourish.
  flourish(t) {
    const L = t.tier, col = t.shot.trail, R = Math.min(t.range || 150, 190);
    const top = pointOf(t, t.pts.glow[0]?.name || "glow");
    if (t.kind === BANNER) {
      this.ring(t.x, t.y, col, R * 2, 0.8, 0.45);
      if (L >= 1) this.wave(t.x, t.y, col, R * (0.5 + L * 0.12), 0.7, 16 + L * 5, 0.55);
      this.glow(top.x, top.y, top.h, col, 60 + L * 15, 0.5, 0.6);
      if (L >= 2) this.band(top.x, top.y, top.h, GOLD, 10, 50, 0.6);
      if (L === 3) { this.pillar(t.x, t.y, HOLY, 150, 1.0); this.decal("fx-sigil", t.x, t.y, 170, GOLD, 1.4, 0.7); this.after(0.2, () => this.wave(t.x, t.y, GOLD, R, 0.8, 30, 0.5)); }
      if (L === 4) { const C = pointOf(t, t.pts.coins[0]?.name || "glow"); this.bits(14, "coin", C.x, C.y, C.h + 10, 8, { up: 1.3, life: 1.3 }); }
      // hearten those it reaches
      for (const o of this.towers?.values?.() || []) {
        if (o === t || o.kind === BANNER || Math.hypot(o.x - t.x, o.y - t.y) > (t.range || 150)) continue;
        this.after(0.25 + Math.random() * 0.2, () => {
          this.band(o.x, o.y, 8, col, o.half + 6, o.half, 0.6, { rise: o.top * 0.8, a: 0.7 });
          if (L >= 2) this.zap(top.x, top.y, top.h, o.x, o.y, o.top * 0.8, { life: 0.3, w: 0.3, col });
          this.icon("p-haste", o.x, o.y, o.top + 6, 12);
        });
      }
      return;
    }
    const D = t.pts.door.length ? pointOf(t, "door") : { x: t.x, y: t.y, h: 0 };
    this.burstDust(D.x, D.y, 4 + L, 12);
    if (L >= 1) this.ring(t.x, t.y, col, 110 + L * 15, 0.5, 0.5);
    if (L === 2) { this.wave(t.x, t.y, col, 70, 0.5, 18, 0.5); this.sparks(6, t.x, t.y, t.top * 0.8, STEEL, 80, 6); }
    if (L === 3) { this.pillar(t.x, t.y, HOLY, 130, 0.9); this.bubble(t.x, t.y, 0, HOLY, 70, 0.7, 0.6); this.light(t.x, t.y, 150, 0.8, HOLY, 0.8, 60); }
    if (L === 4) {
      this.wave(t.x, t.y, BLOOD, 90, 0.5, 24, 0.7); this.sparks(14, t.x, t.y, t.top * 0.6, FIRE, 140, 8);
      for (const s of t.pts.fire) { const p = pointOf(t, s.name); this.fireball(p.x, p.y, p.h + 8, 12, 0.5); }
      this.light(t.x, t.y, 140, 0.8, FIRE, 0.6);
    }
    // and on to the soldiers at their post
    if (t.rx !== undefined && L >= 1) this.after(0.2, () => {
      this.ring(t.rx, t.ry, col, 70 + L * 10, 0.5, 0.6);
      if (L === 3) this.pillar(t.rx, t.ry, HOLY, 60, 0.6);
      if (L === 4) this.sparks(8, t.rx, t.ry, 20, BLOOD, 90, 7);
    });
  },

  // ---------- flight ----------
  shotPos(m, t) {
    const total = Math.hypot(m.tx - m.sx, m.ty - m.sy) || 1, u = clamp(t, 0, 1), S = m.S;
    const lob = m.kind === CATAPULT || m.kind === ALCHEMIST;
    const arc = m.shard ? 26 : S.arc ? (lob ? 30 : 4) + total * S.arc : 0;
    const bow = 4 * u * (1 - u);
    const nx = -(m.ty - m.sy) / total, ny = (m.tx - m.sx) / total;
    const side = m.bend * bow * 1.5 + (S.wobble ? Math.sin(u * 9) * S.wobble * bow : 0);
    return { x: lerp(m.sx, m.tx, u) + nx * side, y: lerp(m.sy, m.ty, u) + ny * side, h: lerp(m.h0, m.h1, u) + bow * arc };
  },

  stepShot(m, dt) {
    if (dt <= 0 || m.shard || m.t < 0) return;
    const S = m.S, p = this.shotPos(m, m.t), k = this.lod(p.x, p.y) * (m.extra ? 0.3 : 1);
    const often = (r) => Math.random() < r * dt * 45 * k;
    const col = m.mark ? [1, 0.3, 0.25] : S.trail;
    switch (S.wake) {
      case "glint": if (often(0.25)) this.twinkle(p.x, p.y, p.h, col, 9, 0.3, 0); break;
      case "leaf": if (often(0.12)) this.add({ s: "fx-leaf", x: p.x, y: p.y, h: p.h, vh: -20, vx: rand(-10, 10), life: 0.8, size: 5, col: LEAF, vr: 6 }); if (often(0.3)) this.mote(p.x, p.y, p.h, col, 6); break;
      case "drip": if (often(0.6)) this.add({ s: "fx-glow", x: p.x, y: p.y, h: p.h, vx: rand(-10, 10), vy: rand(-10, 10), vh: 0, g: 200, life: 0.35, size: 7, grow: 0.3, col, add: 1 }); break;
      case "grit": if (often(0.15)) this.add({ s: "fx-rock", x: p.x, y: p.y, h: p.h, vx: rand(-15, 15), vy: rand(-15, 15), g: 300, life: 0.5, size: 4, vr: 8 }); break;
      case "dust": if (often(0.7)) this.puff(p.x, p.y, p.h, { size: 12, col: DUST, life: 0.6, sp: 8, vh: 0, a: 0.35 }); if (often(0.2)) this.add({ s: "fx-rock", x: p.x, y: p.y, h: p.h, vx: rand(-20, 20), vy: rand(-20, 20), g: 300, life: 0.6, size: 6, vr: 8 }); break;
      case "smoke":
        if (often(0.8)) this.puff(p.x, p.y, p.h, { size: 9, col: [0.35, 0.32, 0.3], life: 0.8, sp: 5, vh: 6, a: 0.45 });
        if (often(0.6)) this.spark(p.x, p.y, p.h, col, 30, 6);
        break;
      case "star": if (often(0.5)) this.add({ s: "fx-star", x: p.x + rand(-4, 4), y: p.y + rand(-4, 4), h: p.h, vh: -20, life: 0.4, size: 11, grow: 0.2, col, add: 1 }); break;
      case "frost": if (often(0.6)) this.add({ s: "fx-star", x: p.x, y: p.y, h: p.h, vh: -25, life: 0.45, size: 10, grow: 0.2, col: FROST, add: 1 }); if (often(0.3)) this.puff(p.x, p.y, p.h, { size: 8, col: [0.85, 0.95, 1], life: 0.5, a: 0.3, sp: 5, vh: 0 }); break;
      case "ember": if (often(1)) this.spark(p.x, p.y, p.h, col, 40, 7, 0.4); break;
      case "fume": if (often(0.6)) this.puff(p.x, p.y, p.h, { size: 9, col: [0.55, 0.85, 0.3], life: 0.6, sp: 6, vh: 4, a: 0.4 }); break;
    }
  },

  // Shots loosed for show fly beside the real one and land with it.
  stepExtras(dt) {
    if (!this.extras?.length) return;
    for (const e of this.extras) {
      e.age = (e.age ?? e.lead.t * e.dur) + dt;
      const L = e.lead;
      e.tx = L.tx + e.ox; e.ty = L.ty + e.oy;
      e.t = (e.age / e.dur - e.lag) / (1 - e.lag);
      if (e.t >= 1) {
        if (e.kind === ARCHER) { this.burst(e.tx, e.ty, e.h1, e.S.trail, 14, 0.1); this.spark(e.tx, e.ty, e.h1, e.S.trail, 60, 5); }
        else if (e.kind === CATAPULT) { this.puff(e.tx, e.ty, 6, { size: 14, col: DUST, life: 0.6, sp: 40 }); this.bits(2, "chip", e.tx, e.ty, 6, 5); }
        else if (e.S.trail === VENOM) this.sparks(4, e.tx, e.ty, 8, VENOM, 70, 6);
        else this.fireball(e.tx, e.ty, 8, 11, 0.35, e.S.trail);
      } else this.stepShot(e, dt);
    }
    this.extras = this.extras.filter((e) => e.t < 1);
  },

  drawShot(m) {
    if (m.t < 0) return;
    const u = clamp(m.t, 0, 1), S = m.S, G = this.solids;
    const p = this.shotPos(m, u), a = this.shotPos(m, Math.max(0, u - 0.03)), b = this.shotPos(m, Math.min(1, u + 0.03));
    const g = this.gy(p.x, p.y), Y = g + p.h, dx = b.x - a.x, dy = b.y - a.y, dh = b.h - a.h;
    if (m.shard) { G.tumble(m.level === 4 ? "bomb" : "rock", p.x, Y, p.y, 10, m.spin + u * 9, m.spin); return; }
    const k = (m.small || 1) * (m.freeze ? 1.5 : 1), col = m.mark ? [1, 0.3, 0.25] : S.trail;
    const total = Math.hypot(m.tx - m.sx, m.ty - m.sy, m.h1 - m.h0) || 1;
    // the wake follows the curve of the flight
    const span = Math.min(u, (S.tl * k * (m.mark ? 1.5 : 1)) / total);
    if (span > 0.005 && !S.beam) {
      const n = S.arc > 0.08 || m.bend ? 4 : 1, al = (S.ta ?? 0.8) * (m.extra ? 0.6 : 1), w = S.tw * k * (m.mark ? 1.6 : 1);
      let q = p;
      for (let i = 1; i <= n; i++) {
        const r = this.shotPos(m, u - (span * i) / n), f0 = 1 - (i - 1) / n, f1 = 1 - i / n;
        this.seg("fx-glow", r.x, r.y, r.h, q.x, q.y, q.h, w * (0.2 + 0.8 * f1) * 1.3, this.style(col[0], col[1], col[2], al * (0.3 + 0.7 * f0), 1), n > 1, w * (0.2 + 0.8 * f0) * 1.3);
        q = r;
      }
      if (S.tail && !m.extra) {
        const r = this.shotPos(m, Math.max(0, u - span * 0.8));
        G.between("tail", [p.x, Y, p.y], this.W3(r.x, r.y, r.h), S.len * 0.55, col, { a: 0.9, seed: m.spin, time: this.time });
      }
    }
    if (S.halo || m.mark) this.halo(p.x, p.y, p.h, (S.halo || 26) * k, col, 0.75);
    const len = S.len * k;
    if (S.tumble) {
      this.flat("fx-shadow", p.x, p.y, len * 1.3, this.style(0, 0, 0, 0.3));
      G.tumble(S.m, p.x, Y, p.y, len, m.spin + u * S.tumble, m.spin, S.m === "flask" ? col : S.tint);
    } else if (S.m === "orb") {
      G.stand("orb", p.x, Y, p.y, len, len, col.map((v) => lerp(v, 1, 0.5)));
      this.air("fx-orb", p.x, p.y, p.h, len * 2.4, len * 2.4, this.style(col[0], col[1], col[2], 0.9, 1), u * 12);
    } else if (S.m === "gem" || S.m === "shard") G.along(S.m, p.x, Y, p.y, dx, dh, dy, len, col, { spin: u * 14, glow: 0.7 });
    else G.along(S.m, p.x, Y, p.y, dx, dh, dy, len, S.tint, { wide: m.kind === ARCHER ? 1.25 : 1.1 });
    if (S.spin && !m.extra) for (let i = 0; i < S.spin; i++) {
      const ang = u * 16 + (i / S.spin) * 6.28, r = 11 * k * Math.sin(Math.min(1, u * 1.2) * Math.PI * 0.9 + 0.2);
      const nl = Math.hypot(dx, dy) || 1, ox = (-dy / nl) * Math.cos(ang) * r, oy = (dx / nl) * Math.cos(ang) * r, oh = Math.sin(ang) * r;
      this.halo(p.x + ox, p.y + oy, p.h + oh, 14, col, 0.9);
      G.along(S.m === "shard" ? "shard" : "gem", p.x + ox, Y + oh, p.y + oy, dx, dh, dy, S.m === "shard" ? 12 : 6, col, { glow: 0.8 });
    }
  },

  // ---------- impact ----------
  impact(kind, level, x, y, h, a, from) {
    const S = shotOf(kind, level), k = S.hit;
    let dx = 0, dy = 0;
    if (from) { const d = Math.hypot(x - from.x, y - from.y) || 1; dx = (x - from.x) / d; dy = (y - from.y) / d; }
    if (kind === MAGE) {
      const col = level === 1 ? AZURE : ARCANE;
      this.glow(x, y, h, col, 70 * k, 0.3);
      this.burst(x, y, h, col, 44 * k, 0.2);
      this.add({ s: "fx-swirl", x, y, h, life: 0.35, size: 30 * k, grow: 1.6, col, add: 1, vr: 8, a: 0.8 });
      this.sparks(6 * k, x, y, h, col, 90 * k, 7);
      if (level >= 1) { this.band(x, y, h, col, 6, 30 * k, 0.3); this.bits(4, "gem", x, y, h, 5, { col, glow: 1, life: 0.6 }); }
      if (level === 2) {
        this.pillar(x, y, ARCANE, 70, 0.45); this.ring(x, y, ROSE, 90, 0.4, 0.7);
        this.decal("fx-sigil", x, y, 70, ARCANE, 0.6, 0.7);
        this.band(x, y, h, ROSE, 8, 40, 0.35, { d: [dx || 1, 0.3, dy], delay: 0.05 });
        this.light(x, y, 110, 0.7, ARCANE, 0.35);
      }
      return;
    }
    if (kind === ARCHER && level === 4) {
      this.glow(x, y, h, VENOM, 40, 0.22);
      this.sparks(5, x, y, h, VENOM, 70, 6);
      this.puff(x, y, h, { size: 10, col: [0.55, 0.85, 0.3], life: 0.5, a: 0.4 });
      return;
    }
    const big = kind === BALLISTA, huge = big && level === 3;
    const col = a?.art.metal && !huge ? [0.85, 0.92, 1] : big || level >= 2 ? S.trail : [1, 0.88, 0.6];
    const base = big ? 46 : 22;
    this.glow(x, y, h, col, base * 1.1 * k, 0.14);
    this.burst(x, y, h, col, base * 0.85 * k, big ? 0.18 : 0.12);
    if (from) this.spray((big ? 7 : 3) * k, x, y, h, big ? dx : -dx * 0.5, big ? dy : -dy * 0.5, 0.4, col, big ? 160 : 90, 5, 0.7);
    else this.sparks((big ? 7 : 3) * k, x, y, h, col, big ? 120 : 70, 5);
    if (kind === ARCHER) {
      if (level === 3) this.bits(2, "leaf", x, y, h, 6, { col: LEAF, sp: 0.6, up: 0.6 });
      // now and then an arrow stays in the ground
      if (from && h < 50 && Math.random() < 0.3 * this.lod(x, y)) this.stick("arrow", x + rand(-14, 14), y + rand(-14, 14), 6, 20, 1.6, { d: [dx, -1.1, dy] });
      return;
    }
    if (level >= 1 && level < 4) this.band(x, y, h, col, 6, 26 * k, 0.25, { d: [dx || 1, 0, dy] });
    if (level === 2 || huge) { this.bits(3, "plank", x, y, h, 10); this.ring(x, y, col, 60 * k, 0.3, 0.6); }
    if (from && h < 50 && level < 4) this.ray(x, y, h, x + dx * 50 * k, y + dy * 50 * k, Math.max(2, h - 16), col, 2.5 * k, 0.18);
    if (huge) {
      this.fireball(x, y, h, 20, 0.4, [1, 0.6, 0.25]);
      this.wave(x, y, col, 60, 0.4, 20);
      this.light(x, y, 140, 0.9, col, 0.35);
      if (from && h < 50) this.stick("lance", x + dx * 40, y + dy * 40, 14, 50, 1.4, { d: [dx, -0.8, dy] });
      this.setShake?.(0.012);
    }
  },

  blast(kind, level, x, y, r) {
    const S = shotOf(kind, level);
    if (kind === CATAPULT) {
      if (level === 4) {
        this.explode(x, y, 1.35);
        for (let i = 0; i < 3; i++) { const a = rand(0, 6.28); this.fireball(x + Math.cos(a) * r * 0.5, y + Math.sin(a) * r * 0.5, 10, 16, 0.45, FIRE, { delay: 0.1 + i * 0.07 }); }
        for (let i = this.many(6, x, y); i > 0; i--) this.flame(x + rand(-r, r) * 0.5, y + rand(-r, r) * 0.5, 0, rand(18, 28), 0.7);
        this.bits(5, "ember", x, y, 10, 7, { burn: true, sp: 1.3, up: 1.3 });
        this.setShake?.(0.015);
        return;
      }
      this.quake(x, y, r * (0.85 + level * 0.1));
      if (level >= 1) { this.wave(x, y, [0.9, 0.75, 0.55], r, 0.4, 14 + level * 5, 0.35); this.mark("fx-cracks", x, y, r * 1.3, 2.2, 0.5, [0.25, 0.18, 0.12]); }
      if (level >= 2) {
        // stones heaved up around the strike
        const n = this.many(level === 3 ? 7 : 4, x, y);
        for (let i = 0; i < n; i++) { const a = (i / n) * 6.28 + rand(0, 0.5), d = r * rand(0.35, 0.6); this.stick("crag", x + Math.cos(a) * d, y + Math.sin(a) * d, 0, rand(16, 24) * (level === 3 ? 1.5 : 1), 0.9, { delay: i * 0.02 }); }
      }
      if (level === 3) {
        this.quake(x, y, r * 0.6); this.setShake?.(0.025);
        this.after(0.1, () => { this.ring(x, y, DUST, r * 3, 0.6, 0.5); this.wave(x, y, [1, 0.85, 0.6], r * 1.4, 0.5, 26, 0.4); });
        for (let i = this.many(6, x, y); i > 0; i--) this.puff(x + rand(-10, 10), y + rand(-10, 10), rand(10, 50), { size: 26, col: DUST, life: 1.2, vh: rand(40, 90), a: 0.6 });
        this.bits(5, "rock", x, y, 10, 11, { up: 1.5, sp: 1.3, life: 1.3 });
      }
    } else if (kind === MAGE) {
      this.glow(x, y, 18, FROST, r * 1.8, 0.3, 0.6);
      this.ring(x, y, FROST, r * 2.2, 0.4, 0.45);
      this.bubble(x, y, 0, FROST, r, 0.4, 0.6);
      this.add({ s: "fx-flake", x, y, h: 24, life: 0.35, size: 28, grow: 1.6, col: [0.8, 0.95, 1], add: 1, a: 0.7, vr: 2 });
      this.mark("fx-frost", x, y, r * 1.8, 1.8, 0.6);
      this.bits(8, "shard", x, y, 18, 12, { col: FROST, glow: 0.5, life: 0.7 });
      for (let i = this.many(3, x, y); i > 0; i--) { const a = rand(0, 6.28), d = r * rand(0.2, 0.7); this.stick("spike", x + Math.cos(a) * d, y + Math.sin(a) * d, 0, rand(14, 22), 0.7); }
    } else if (kind === ALCHEMIST) {
      if (level === 3) {
        this.glow(x, y, 14, VENOM, r * 2, 0.4, 0.7);
        this.ring(x, y, VENOM, r * 2.2, 0.45);
        this.bubble(x, y, 0, VENOM, r * 0.9, 0.5, 0.6);
        for (let i = this.many(7, x, y); i > 0; i--) this.puff(x + rand(-r, r) * 0.5, y + rand(-r, r) * 0.5, rand(8, 18), { size: rand(24, 34), col: [0.55, 0.85, 0.3], life: rand(0.8, 1.3), a: 0.45, grow: 1.6, vh: 10 });
        this.sparks(12, x, y, 10, VENOM, 110, 8, 0.6);
      } else {
        const m = S.hit, col = level === 4 ? GREEK : [1, 0.6, 0.22];
        this.explode(x, y, m, col);
        for (let i = this.many(2 + level, x, y); i > 0; i--) this.flame(x + rand(-r, r) * 0.5, y + rand(-r, r) * 0.5, 0, rand(14, 22) * (level === 4 ? 1.4 : 1), 0.6, col);
        if (level >= 1) this.spray(6 + level * 2, x, y, 8, 0, 0, 1, col, 150, 7, 0.8);
        if (level === 2) this.pillar(x, y, col, 60, 0.4);
        if (level === 4) {
          this.pillar(x, y, GREEK, 90, 0.6);
          for (let i = 0; i < 4; i++) { const a = i * 1.57 + rand(0, 1); this.jet(x, y, 6, Math.cos(a), Math.sin(a), 0.15, r * 1.1, 14, GREEK, 0.4); }
          this.bits(4, "ember", x, y, 10, 6, { burn: true, up: 1.2 });
        }
      }
      if (level !== 4) this.bits(4, "shard", x, y, 10, 7, { col: S.trail, glow: 0.4 });
    }
  },
};
