// A tower on the compendium's diorama: standing still, or playing out a
// showcase in which it rises, fights off a wave with its own shots and
// effects, and comes down again. Barracks muster soldiers and banners
// hearten an ally. No drawing here; diorama3.js renders the result.
import { TOWER_ART, ENEMY_ART, SOLDIER_ART, TINTS } from "./art3.js";
import { ROSTER_FOES } from "./roster.js";
import { EV } from "./wire3.js";
import { TINT_RGB, TINT } from "./gl2d.js";
import * as sound from "./sound3.js";
import { towerKey } from "./tower3.js";
import { DUST } from "./fx3.js";
import { TOWER_SCALE as K, FIELD_SCALE, ARCHER, CATAPULT, MAGE, BALLISTA, BANNER, BARRACKS, ALCHEMIST, makeKeep, aimAt, pointOf } from "./volley3.js";
import { Road, Figure, SCENERY, REGIONS } from "./show3.js";
import { SIM, chains } from "./host3.js";

const { FROST, VENOM, GOLD, HOLY } = TINTS;
const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const RAD = Math.PI / 180;

const KEEP_HOME = { yaw: -0.35, pitch: 19 * RAD, zoom: 1 };
// the fight is watched from the side, across the line of fire
const SHOW_HOME = { yaw: 0.05, pitch: 23 * RAD, zoom: 1 };
const SHOW_HOMES = { [BARRACKS]: { yaw: 0.0, pitch: 24 * RAD, zoom: 1 }, [BANNER]: { yaw: 0.0, pitch: 25 * RAD, zoom: 1 } };
// upright views look down the road, with the foes in front of the tower
const TALL_HOME = { yaw: -0.7, pitch: 28 * RAD, zoom: 1 };
export const keepHome = (kind, mode, tall = false) => (mode !== "show" ? KEEP_HOME : tall ? TALL_HOME : SHOW_HOMES[kind] || SHOW_HOME);

// The wave each level meets, in marching order, chosen to show what the
// tower is good at.
const WAVES = {
  archer: ["goblin goblin warg goblin", "goblin bat warg bat goblin", "warg bat orc bat warg", "bat orc wyvern bat", "knight orc knight"],
  catapult: ["goblin goblin goblin goblin goblin", "goblin goblin skeleton skeleton goblin", "shield shield goblin goblin orc", "orc orc troll orc", "skeleton skeleton shield skeleton skeleton"],
  mage: ["goblin orc goblin", "knight goblin knight", "knight knight orc", "warg warg warg warg warg", "goblin goblin bat goblin goblin bat"],
  ballista: ["orc goblin orc", "orc knight orc", "knight orc knight", "wyvern wyvern", "orc bat orc bat"],
  banner: ["goblin goblin goblin", "goblin warg goblin", "warg orc warg", "orc knight orc", "goblin orc goblin goblin"],
  barracks: ["goblin goblin goblin goblin", "goblin warg goblin warg", "orc goblin goblin orc", "orc knight orc", "goblin goblin goblin skeleton skeleton goblin"],
  alchemist: ["skeleton skeleton goblin skeleton", "shield shield goblin goblin", "knight shield shield knight", "orc orc goblin goblin orc", "troll knight knight"],
};
// The ally a banner heartens, as [family, level].
const ALLIES = [[ARCHER, 0], [ARCHER, 1], [MAGE, 1], [MAGE, 2], [ARCHER, 2]];

// Every tower stands in the same country, so that moving between them is quick.
export const KEEP_LAND = REGIONS[0];
export const waveOf = (kind, level) => WAVES[TOWER_ART[kind].key][level].split(" ");
const allyOf = (kind, level) => (kind === BANNER ? ALLIES[level] : null);
const keyOf = (kind, level) => towerKey(TOWER_ART[kind].key, level);

// Models the still view needs, and those the showcase adds.
export const keepModels = (kind, level) => [keyOf(kind, level), ...SCENERY[KEEP_LAND]];
export function castOf(kind, level) {
  const a = allyOf(kind, level);
  return [...new Set([...waveOf(kind, level), ...(kind === BARRACKS ? [SOLDIER_ART[level].key] : []), ...(a ? [keyOf(...a)] : [])])];
}

// ---------- sound ----------
// The effect for a cue of a tower's animation, once the sound table has one.
export function cueOf(cue, kind, level) {
  const s = typeof sound.animSound === "function" ? sound.animSound(cue, kind, level) : null;
  return (Array.isArray(s) ? s[0] : s) || null;
}
const heard = (kind, arg, foe, v = 0) => sound.eventSound({ kind, arg, v, x: 0, y: 0, x2: 0, y2: 0 }, { enemies: foe ? [{ kind: foe.kind, x: 0, y: 0, affix: 0 }] : [], towers: [] })?.[0];
const order = (cue, kind) => sound.cueSound?.(cue, { selectedTower: 0 }, { towers: [{ id: 0, kind }], enemies: [] });

function mult(f, def) {
  const armor = f.armor * (1 - (def.shred || 0));
  switch (def.dtype) {
    case "phys": return 1 - armor * (1 - def.pierce);
    case "siege": return 1 - armor * 0.5;
    case "magic": return 1 - f.resist;
    case "fire": return (1 - (armor + f.resist) * 0.25) * f.fire;
    default: return f.venom;
  }
}
const tint = (i, k) => [...TINT_RGB[i], k];
const FOES = Object.fromEntries(ENEMY_ART.map((a, i) => [a.key, i]));

// Seconds a fight is meant to last.
const LENGTH = 5.5;
// Creatures keep the size they have beside towers on the battlefield.
const stature = (art) => (art.size || art.h) / FIELD_SCALE;
// Sturdier foes last longer, though less so than in battle.
const bulk = (d) => Math.sqrt(d.hp) * 8;

export class KeepStage {
  // `host` comes from makeHost; `say(name, vol)` plays a sound.
  constructor(kind, level, models, layout, host, say = () => {}) {
    this.kind = kind; this.models = models; this.layout = layout; this.H = host; this.say = say;
    this.road = new Road(layout.path);
    this.cast = { region: 0 };
    // the tower guards the head of the road, where it opens into the court
    const [gx, gz] = layout.gate;
    this.at = kind === BANNER ? { x: gx - 0.6, z: gz - 0.75 } : { x: gx - 1.0, z: gz - 0.8 };
    this.allyAt = { x: layout.tower[0] - 0.7, z: layout.tower[1] + 0.55 };
    this.prop = (name, x, z, yaw, s) => { const m = models[name]; if (!m) return null; const f = new Figure(m, m.height * s); f.put({ x, z, yaw }); Object.assign(f, { prop: name, shake: 0, burn: 0, home: { x, z }, cover: 1 }); return f; };
    this.gate = this.tower = null;
    this.dressLand();
    this.foes = []; this.squad = []; this.timers = [];
    this.time = 0; this.quake = 0; this.loops = 0; this.beat = ""; this.kills = 0;
    this.startD = this.road.near(-3.0);
    this.endD = this.road.near(0.2);
    this.postD = this.road.near(0.1);
    host.towers = new Map();
    host.onSound = (cue, k, l) => this.sound(cueOf(cue, k, l), 0.4);
    host.setShake = (a) => { this.quake = Math.max(this.quake, clamp(a * 32, 0, 0.8)); };
    this.mode = "still";
    this.raise(level);
    this.hold();
  }

  dressLand() {
    const P = this.prop, [a, b, r, fence] = SCENERY[KEEP_LAND], [tx, tz] = this.layout.tower, wide = this.kind === BANNER;
    this.props = [
      P(a, -1.7, -2.6, 0.4, 0.95), P(b, -2.9, -1.55, 1.3, 0.85),
      wide ? P(b, -0.9, -3.15, 2.2, 0.75) : P(b, tx - 0.9, tz - 0.95, 2.2, 0.8),
      wide ? null : P(r, tx - 0.2, tz - 0.3, 1.0, 1.0),
      P(b, 1.9, -2.85, 0.7, 0.85), P(a, 2.95, -2.0, 2.6, 0.7),
      P(r, -2.8, 2.0, 0.5, 0.85), P(r, 1.3, 3.15, 2.0, 0.6), P(r, 3.1, 1.6, 4, 0.75),
      P(fence, -1.8, 2.95, 0.6, 0.7), P(fence, 2.5, 2.6, -0.6, 0.7),
    ].filter(Boolean);
  }

  get figures() { return [...this.foes, ...this.squad].filter((f) => f.shown); }
  get keeps() { return [...this.H.towers.values()].filter((t) => !t.gone); }
  get gun() { return this.ally || this.t; }
  after(t, f) { this.timers.push({ t, f }); }
  sound(n, vol = 0.5) { if (n) this.say(n, vol); }
  clear() {
    this.timers = []; this.script = null; this.wait = 0; this.foes = []; this.squad = []; this.live = this.carry = false; this.quake = 0; this.hailed = 0;
    this.H.reset(); this.H.towers.clear(); this.ally = null;
  }

  // ---------- the tower ----------
  raise(level) {
    const H = this.H, was = this.t;
    this.level = level; this.key = keyOf(this.kind, level);
    const m = this.models[this.key];
    // turned between the road and the viewer
    const yaw = this.kind === BARRACKS ? -0.75 : this.kind === ALCHEMIST ? -0.5 : this.kind === BANNER ? -0.2 : 0.1;
    const t = (this.t = H.enlistKeep(makeKeep(this.kind, level, this.at.x * K, this.at.z * K, m, yaw)));
    t.range = t.def.range * SIM;
    t.gap = this.pace(t);
    t.detail = H.quality === "high" ? 1 : 0.75;
    if (was?.keep) t.keep.aim = t.keep.aimGoal = was.keep.aim;
    const [lo, hi] = m.body || m.bounds;
    // the bulk of the model, for framing
    this.ext = { top: Math.max(m.height, hi[1]), r: Math.max(Math.max(-lo[0], hi[0], -lo[2], hi[2]) * 0.85, t.half / K), cx: (lo[0] + hi[0]) / 2, cz: (lo[2] + hi[2]) / 2 };
    this.ext.r = clamp(this.ext.r, 0.5, 1.2);
    if (this.kind === BARRACKS) { const q = this.road.at(this.postD); t.rx = q.x * K; t.ry = q.z * K; }
    return t;
  }
  // Seconds between shots: the real pace, eased a little for the quickest
  // and the slowest so that each attack can be followed.
  pace(t) { return clamp(Math.max(t.def.cd, t.keep.fireLen * 0.95), 0.75, 2.6); }

  rest() {
    const t = this.t, Kp = t.keep;
    Kp.once = null; Kp.shot = -1; Kp.weight = 0; Kp.onLoose = null;
    Kp.actor.show("idle", 0.2, 0, true);
    // engines rest turned a little across the view
    Kp.aim = Kp.aimGoal = this.kind === CATAPULT || this.kind === BALLISTA ? -1.0 : -0.3;
    Kp.tilt = Kp.tiltGoal = 0;
    t.kick = 0; t.fuse = 0; t.since = 99; t.gone = false; t.age = 9;
  }

  hold() {
    this.clear(); this.mode = "still"; this.beat = "";
    this.H.towers.set(0, this.t);
    this.rest();
    // let the smoke about it gather before it is seen
    for (let i = 0; i < 20; i++) { this.idle(0.1); this.H.step(0.1); }
  }
  // The body holds its pose while its fires and glows live on.
  idle(dt) {
    const t = this.t, Kp = t.keep;
    if (Kp.busy) { this.H.stepKeep(t, dt, dt); if (!Kp.busy) Kp.actor.show("idle", 0.2, 0.25); return; }
    const u = Kp.actor.u;
    this.H.stepKeep(t, dt, 0);
    Kp.actor.u = u;
  }

  // Moves to another level of the same family where it stands.
  change(level, models) {
    Object.assign(this.models, models);
    if (level === this.level) return;
    const up = level > this.level;
    const H = this.H, show = this.mode === "show";
    const t = this.raise(level);
    H.towers.set(0, t);
    if (!show) { this.rest(); if (up) this.upgrade(); return; }
    this.timers = [];
    H.shots = []; H.extras = [];
    t.cd = 0.5; t.burst = 0;
    if (this.kind === BARRACKS) { for (const s of this.squad) s.shown = false; this.squad = []; for (const f of this.foes) f.foe = null; }
    if (this.ally) { H.towers.delete(1); this.ally = null; }
    const fighting = (this.live || this.carry) && this.foes.some((f) => this.alive(f)) && (t.def.air || this.kind === BANNER || !this.foes.some((f) => f.flies && this.alive(f)));
    this.carry = fighting;
    if (up) this.upgrade();
    else { this.rest(); H.burstDust(t.x, t.y, 8, 26); }
    if (!fighting) { this.foes = []; H.zones = []; }
    this.live = false;
    this.script = this.run(fighting ? "on" : "stood");
    this.wait = 0;
  }
  upgrade() {
    const t = this.t;
    t.age = 0;
    this.beat = this.mode === "show" ? "upgrade" : "";
    this.H.raiseFx(t, "upgrade", 1);
    this.sound(order(t.tier > 2 ? "spec" : "upgrade", t.kind), 0.5);
  }

  // ---------- the showcase ----------
  showcase() {
    this.clear();
    this.mode = "show"; this.loops = 0; this.kills = 0;
    this.t = this.raise(this.level);
    this.H.towers.set(0, this.t);
    this.t.gone = true;
    this.script = this.run("build");
    this.wait = 0;
  }
  ready() { return castOf(this.kind, this.level).every((k) => this.models[k]); }

  *run(from) {
    for (;;) {
      if (from === "build") yield* this.build();
      else { yield () => !this.t.keep.busy; yield 0.15; }
      yield () => this.ready();
      const on = from === "on";
      from = "build"; this.carry = false;
      if (this.kind === BARRACKS) yield* this.muster(on);
      else if (this.kind === BANNER) yield* this.rally(on);
      else yield* this.defend(on);
      yield* this.won();
      this.loops++;
      yield* this.fell();
    }
  }

  *build() {
    const t = this.t, H = this.H;
    this.beat = "build";
    t.gone = true;
    yield 0.25;
    const p = this.road.at(this.road.near(-1.4));
    this.rest(); t.age = 0; t.fired = 0; t.cd = 0.3; t.burst = 0;
    H.enlistKeep(t);
    if (this.kind !== BARRACKS) aimAt(t, p.x * K, p.z * K, 20, true);
    H.raiseFx(t, "build", 0.9);
    this.sound(order("place", t.kind), 0.5);
    yield () => !t.keep.busy;
    yield 0.2;
  }

  *won() {
    this.beat = "won"; this.live = false;
    const t = this.t;
    if (this.kind === BANNER && t.def.income) {
      yield () => t.keep.shot < 0;
      this.H.cheer(t);
      this.H.after(t.keep.lead, () => { this.H.sparkle(t, true); this.H.bits(10, "coin", t.x, t.y, 40, 8, { up: 1.2, life: 1.3 }); this.sound(heard(EV.COIN, 0), 0.5); });
    } else if (this.kind === BARRACKS || this.kind === BANNER) this.H.cheer(t, true);
    else this.sound(order("cleared", t.kind), 0.3);
    let w = 0;
    while ((w < 1.3 || this.foes.some((f) => f.shown)) && w < 3.2) w += yield 0;
    for (const f of this.foes) f.shown = false;
    this.foes = [];
  }

  *fell() {
    const H = this.H;
    this.beat = "fell";
    for (const s of this.squad) if (s.shown && !s.dead) s.leave = true;
    if (this.ally) H.fellFx(this.ally, 1.2);
    const len = H.fellFx(this.t, 1.1);
    this.sound(order("sell", this.kind), 0.3);
    yield len;
    this.t.gone = true;
    if (this.ally) { H.towers.delete(1); this.ally = null; }
    this.squad = [];
    yield 0.5;
  }

  // ---------- the wave ----------
  spawnWave(tough, o = {}) {
    const keys = waveOf(this.kind, this.level);
    const defs = keys.map((k) => ROSTER_FOES[FOES[k]]);
    // health is scaled so that every wave lasts about as long
    const g = this.gun, def = g.def;
    const soak = defs.reduce((s, d) => s + bulk(d) / Math.max(0.3, mult(d, def)), 0);
    const scale = tough / soak;
    const tight = o.tight ?? (def.splash > 0 || def.chain || def.cleave ? 0.7 : 1.0);
    const slowest = Math.min(...defs.map((d) => d.speed));
    let back = 0;
    keys.forEach((key, i) => {
      const kind = FOES[key], art = ENEMY_ART[kind], d = defs[i];
      const f = new Figure(this.models[key], stature(art));
      Object.assign(f, { key, kind, art, def: d, flies: !!art.fly, max: bulk(d) * scale, ph: rand(0, 6), lane: d.heavy ? 0 : [-0.3, 0.32, 0.0, 0.42, -0.42, 0.1][i % 6] * (art.fly ? 1.8 : 1),
        burn: 0, venom: 0, slow: 0, slowT: 0, frozen: 0, stun: 0, shred: 0, owed: 0, hitAt: -9, cd: rand(0.2, 0.8), foe: null, vel: 0 });
      f.d = this.startD + (o.lead ?? 0.5) - back;
      f.stop = this.endD - Math.min(1.6, back * 0.8);
      f.speed = o.speed || clamp((lerp(d.speed, slowest, 0.6) * SIM) / K, 0.6, 0.95);
      f.y = art.fly ? art.fly / K : 0;
      f.gait = rand();
      f.shown = false; f.queued = true;
      back += tight * (d.heavy ? 1.6 : 1) + (i === 2 && !def.splash && !def.chain && !def.cleave ? 0.5 : 0);
      this.foes.push(f);
    });
  }
  // Damage a tower deals in LENGTH seconds against this wave.
  might(t, len = LENGTH) {
    const d = t.def, n = waveOf(this.kind, this.level).length;
    let per = d.dmg * Math.max(1, d.volley) * Math.max(1, d.burst);
    if (d.splash > 0) per *= Math.min(2.4, 1 + n * 0.3);
    if (d.chain) per *= 2.4;
    if (d.slay > 1) per *= d.slay;
    let dps = per / (t.gap || d.cd);
    dps += (d.burn + d.venom) * (d.splash ? 2.2 : 1.8) + d.zone_dps * 2;
    return dps * len;
  }
  alive(f) { return !f.dead && (f.shown || f.queued); }
  open(f) { return f.shown && !f.dead && !f.rising; }
  spot(f) { const m = f.mid; return { x: m[0] * K, y: m[2] * K, h: m[1] * K }; }
  onRoad(f, d) {
    const p = this.road.at(d), q = this.road.at(d + 0.4), o = this.road.at(d - 0.4);
    const dx = q.x - o.x, dz = q.z - o.z, L = Math.hypot(dx, dz) || 1;
    return { x: p.x - (dz / L) * f.lane, z: p.z + (dx / L) * f.lane, yaw: Math.atan2(dx, dz) };
  }
  march(f, dt) {
    if (f.queued) {
      f.d += f.speed * dt;
      if (f.d < this.startD) return;
      f.queued = false; f.shown = true;
      f.put(this.onRoad(f, f.d));
      f.edge = 2; f.dis = 1; f.rising = true;
      f.actor.show("walk", f.gait, 0);
      return;
    }
    let v = f.speed * (1 - f.slow);
    if (f.frozen > 0 || f.stun > 0 || f.foe) v = 0;
    // the last stretch is taken slowly, so the fight ends on the road
    else if (!f.charging) v *= clamp((f.stop - f.d) / 1.8, 0.1, 1);
    if (f.charging) v = Math.min(v, Math.max(0, (f.limit - f.d) * 3));
    f.vel = v;
    if (v <= 0.01) return;
    f.d += v * dt;
    const p = this.onRoad(f, f.d);
    f.put(p, false); f.stride(v * dt, dt);
  }

  // ---------- shooting ----------
  *defend(on) {
    const t = this.t;
    if (!on) { this.beat = "enter"; this.spawnWave(this.might(t)); this.fought = 0; }
    else { this.beat = "fight"; this.rescale(this.might(t, 4.5)); }
    t.cd = Math.max(0.45, t.keep.leadFor(t.gap) + 0.05); t.burst = 0; t.aiming = null;
    this.live = true;
    yield () => !this.foes.some((f) => this.alive(f)) && !this.H.shots.length;
  }
  // After an upgrade the foes still standing are matched to the new tower.
  rescale(tough) {
    const left = this.foes.filter((f) => this.alive(f)), def = this.gun.def;
    const soak = left.reduce((s, f) => s + (bulk(f.def) * f.hp) / Math.max(0.3, mult(f.def, def)), 0) || 1;
    for (const f of left) { f.max = (bulk(f.def) * tough) / soak; f.owed = 0; f.burn = f.venom = 0; }
    this.fought = 2;
  }

  // Reach on the diorama, evened out so that every tower covers the road.
  reach(t) { return clamp(t.range / K + 0.3, 3.4, 4.0) + (t.buff > 0 ? this.t.def.reach * 3 : 0); }

  track(t, dt) {
    const d = t.def, R = this.reach(t) + Math.max(0, this.fought - 2), tx = t.x / K, tz = t.y / K;
    const far = (f) => Math.hypot(f.x - tx, f.z - tz);
    const ok = (f) => f && this.open(f) && (d.air || !f.flies);
    t.cd -= dt;
    if (t.burst > 0) {
      if ((t.burstT -= dt) <= 0) {
        t.burstT = 0.16;
        const f = ok(t.aiming) ? t.aiming : this.pick(ok, far, R);
        if (f) { t.burst--; this.shoot(t, f, ok, far, R); } else t.burst = 0;
      }
      return;
    }
    let f = ok(t.aiming) && t.aiming.owed < t.aiming.hp * t.aiming.max ? t.aiming : null;
    if (!f) f = t.aiming = this.pick(ok, far, R);
    if (!f) {
      // watch whoever comes next
      const n = this.foes.find((f) => f.shown && !f.dead);
      if (n && t.since > 0.3) aimAt(t, n.x * K, n.z * K, n.mid[1] * K);
      return;
    }
    const dist = far(f), soon = dist > R ? (dist - R) / Math.max(0.3, f.vel || f.speed) : 0;
    if (t.since > 0.2 || t.keep.shot < 0) aimAt(t, f.x * K, f.z * K, f.mid[1] * K);
    const due = Math.max(t.cd, soon);
    if (due > 0.02) t.keep.expect(due, t.gap);
    if (t.cd <= 0 && dist <= R) {
      this.shoot(t, f, ok, far, R);
      t.cd = t.gap;
      if (d.burst > 1) { t.burst = d.burst - 1; t.burstT = 0.16; }
    }
  }
  pick(ok, far, R) {
    let best = null, bs = -Infinity;
    for (const f of this.foes) {
      if (!ok(f)) continue;
      const s = f.d - (f.owed >= f.hp * f.max ? 10 : 0) - (far(f) > R ? 20 : 0);
      if (s > bs) { bs = s; best = f; }
    }
    return best;
  }

  // What one blow of `def` takes from a foe.
  worth(f, def, dmg) {
    let k = mult(f.def, { ...def, shred: Math.max(def.shred, f.shred) });
    if (def.slay > 1 && (f.flies || f.def.boss)) k *= def.slay;
    return dmg * k * this.press();
  }
  // A fight that drags on is hurried to its end.
  press() { return 1 + Math.max(0, (this.fought || 0) - LENGTH) * 0.8; }

  shoot(t, f, ok, far, R) {
    const H = this.H, d = t.def, code = t.kind * 5 + t.tier, power = t.buff > 0 ? 1 + this.t.def.buff * 2 : 1;
    if (!(this.hailed > this.time)) this.beat = "fight";
    this.sound(heard(EV.FIRE, code), t === this.ally ? 0.35 : 0.5);
    const mark = (g) => ({ ...this.spot(g), f: g, art: g.art, air: g.flies,
      track: () => (g.shown && !g.dead ? this.spot(g) : null),
      ahead: (s) => { const p = g.frozen > 0 || g.stun > 0 || g.foe ? g : this.onRoad(g, g.d + g.vel * s); return { x: p.x * K, y: p.z * K }; } });
    const others = this.foes.filter((g) => g !== f && ok(g) && far(g) <= R * 1.15).sort((a, b) => b.d - a.d);
    if (chains(t)) {
      const hit = [f];
      while (hit.length < d.chain) {
        const c = hit[hit.length - 1];
        let n = null, nd = (95 * SIM * 1.3) / K;
        for (const g of this.foes) if (ok(g) && !hit.includes(g)) { const L = Math.hypot(g.x - c.x, g.z - c.z); if (L < nd) { nd = L; n = g; } }
        if (!n) break;
        hit.push(n);
      }
      H.storm(t, hit.map(mark));
      let dmg = d.dmg * power;
      for (const g of hit) { this.hurt(g, this.worth(g, d, dmg), d, true); dmg *= 0.82; }
      return;
    }
    const marks = [f, ...others.slice(0, Math.max(0, d.volley - 1))].map(mark);
    if (d.splash <= 0) for (let i = 0; i < Math.max(1, d.volley); i++) { const g = marks[i % marks.length].f; g.owed += this.worth(g, d, d.dmg * power); }
    H.fire(t, marks, (m, q) => this.land(t, m, q.f, d.dmg * power, code));
  }

  land(t, m, f, dmg, code) {
    const d = t.def;
    if (d.splash > 0) {
      this.sound(heard(m.freeze ? EV.FREEZE : EV.BLAST, code, null, d.splash), 0.5);
      const r = (d.splash * SIM) / K, x = m.tx / K, z = m.ty / K;
      for (const g of this.foes) {
        if (!g.shown || g.dead || (g.flies && !d.air)) continue;
        const L = Math.hypot(g.x - x, g.z - z);
        if (L > r + (g.def.heavy ? 0.3 : 0.12) && g !== f) continue;
        this.afflict(g, d, m.freeze, dmg / d.dmg);
        this.hurt(g, this.worth(g, d, dmg * (L < r * 0.5 || g === f ? 1 : 0.7)), d, true);
      }
      return;
    }
    f.owed = Math.max(0, f.owed - this.worth(f, d, dmg));
    if (f.dead || !f.shown) return;
    this.sound(heard(EV.HIT, code, f, dmg), 0.4);
    this.afflict(f, d, false, dmg / d.dmg);
    this.hurt(f, this.worth(f, d, dmg), d, t.kind === BALLISTA || t.kind === MAGE);
  }
  afflict(f, d, freeze, k) {
    if (d.shred > 0) f.shred = Math.max(f.shred, d.shred);
    if (d.burn > 0) { f.burn = Math.max(f.burn, d.burn * k); f.burnT = d.dot_t; }
    if (d.venom > 0 && f.def.venom > 0) { f.venom = Math.max(f.venom, d.venom * k); f.venomT = d.dot_t; }
    if (d.slow > 0) { f.slow = Math.max(f.slow, d.slow); f.slowT = d.slow_t; }
    if (d.stun > 0) { f.stun = d.stun + 0.3; f.once = null; }
    if (freeze) f.frozen = 1.6;
  }
  hurt(f, dmg, def, big) {
    if (f.dead || !f.shown) return;
    f.hp = Math.max(0, f.hp - dmg / f.max);
    if (f.hp <= 0.001) { this.slay(f, def); return; }
    f.flash = 0.8;
    if (this.time - f.hitAt > (f.def.heavy ? 1 : 0.5) && !(f.frozen > 0)) {
      f.hitAt = this.time;
      if (big && !f.foe && !f.once && !f.flies && def.dtype !== "fire" && def.dtype !== "poison") f.act("hit", null, 1.1);
      else f.actor.react(1);
    }
  }
  slay(f, def) {
    if (f.dead) return;
    const H = this.H, p = this.spot(f);
    f.rising = false; f.dis = 0; f.hp = 0; f.flash = 1; f.dead = 1e-6; f.actor.flinch = -1; f.frozen = f.stun = 0; f.roll = 0; f.foe = null;
    f.cause = def?.dtype;
    f.act("death", null, 1, true);
    if (f.ally) { this.sound(heard(EV.FALLEN, this.level), 0.4); for (let i = 0; i < 5; i++) H.puff(p.x, p.y, 8, { size: 14, col: DUST, life: 0.6, sp: 30 }); return; }
    this.kills++;
    this.sound(heard(EV.DEATH, f.kind), 0.45);
    for (let i = 0; i < 4; i++) H.spark(p.x, p.y, p.h, [1, 0.82, 0.3], 70, 7);
    if (f.art.bones) H.bits(4, "bone", p.x, p.y, 20, 11);
    if (f.art.metal) H.sparks(8, p.x, p.y, 30, [0.9, 0.95, 1], 110, 6);
    if (f.cause === "fire") for (let i = 0; i < 6; i++) H.ember(p.x, p.y, 20);
    if (this.kind === BANNER && this.t.def.tithe) { H.bits(4, "coin", p.x, p.y, p.h, 7, { up: 1.1 }); this.sound("coin", 0.35); }
  }

  // ---------- banners ----------
  *rally(on) {
    const t = this.t, H = this.H, [ak, al] = allyOf(this.kind, this.level), A = this.allyAt;
    const a = (this.ally = H.enlistKeep(makeKeep(ak, al, A.x * K, A.z * K, this.models[keyOf(ak, al)], -0.2)));
    a.range = a.def.range * SIM; a.gap = Math.max(0.8, this.pace(a)); a.cd = 0.6; a.burst = 0; a.buff = 0; a.quiet = true;
    a.detail = H.quality === "high" ? 1 : 0.6;
    H.towers.set(1, a);
    const p = this.road.at(this.road.near(-1.6));
    aimAt(a, p.x * K, p.z * K, 20, true);
    t.range = Math.max(t.range, Math.hypot(a.x - t.x, a.y - t.y) + 30);
    this.beat = "enter";
    if (on) { this.rescale(this.might(a, 4.5) * 1.2); H.burstDust(a.x, a.y, 8, 24); }
    else { this.fought = 0; this.spawnWave(this.might(a, 6) * 1.25, { lead: 0.9 }); H.raiseFx(a, "build", 1.3); yield () => !a.keep.busy; }
    // the ally looses a shot or two alone, then the banner answers
    this.live = true;
    if (!on) { let w = 0; while (w < 2.2 && !(a.fired && w > 1.2)) w += yield 0; }
    this.hearten();
    let again = 3.6;
    while (this.foes.some((f) => this.alive(f)) || H.shots.length) {
      const dt = yield 0;
      if ((again -= dt) <= 0 && this.foes.some((f) => this.open(f))) { again = 4; this.hearten(); }
    }
  }
  hearten() {
    const t = this.t, a = this.ally, H = this.H;
    this.beat = "buff"; this.hailed = this.time + 1.6;
    H.cheer(t);
    if (!t.keep.cues.some((c) => cueOf(c.name, t.kind, t.tier))) this.sound(order("place", BANNER), 0.4);
    H.after(t.keep.lead + 0.1, () => {
      if (this.ally !== a) return;
      const top = pointOf(t, t.pts.glow[0]?.name || "glow"), col = t.shot.trail;
      H.ray(top.x, top.y, top.h, a.x, a.y, a.top * 0.7, col, 2.5 + t.tier * 0.5, 0.7, { hold: true, grow: 3 });
      H.after(0.25, () => {
        if (this.ally !== a) return;
        if (!a.buff) { a.buff = 1; a.gap = Math.max(0.55, a.gap / (1 + t.def.haste * 3)); a.cd = Math.min(a.cd, 0.4); }
        H.glow(a.x, a.y, a.top * 0.6, col, 100, 0.5, 0.35);
        H.ring(a.x, a.y, col, 110, 0.5, 0.7);
        H.light(a.x, a.y, 140, 0.7, col, 0.6, 50);
        for (let i = 0; i < 10; i++) H.twinkle(a.x + rand(-26, 26), a.y + rand(-26, 26), rand(10, a.top), col, 12, 0.8, 40);
        if (t.def.reach) H.ring(a.x, a.y, HOLY, 220, 0.8, 0.6);
      });
    });
  }

  // ---------- barracks ----------
  door() {
    const t = this.t, p = t.pts.door.length ? pointOf(t, "door") : { x: t.x + Math.sin(t.yaw) * t.half, y: t.y + Math.cos(t.yaw) * t.half };
    let dx = (p.x - t.x) / K, dz = (p.y - t.y) / K;
    const L = Math.hypot(dx, dz);
    if (L < 0.15) { dx = Math.sin(t.yaw); dz = Math.cos(t.yaw); } else { dx /= L; dz /= L; }
    const r = Math.max(L, 0.45) + 0.15;
    return { x: this.at.x + dx * r, z: this.at.z + dz * r, yaw: Math.atan2(dx, dz) };
  }
  enlist(i) {
    const art = SOLDIER_ART[this.level], s = new Figure(this.models[art.key], stature(art)), D = this.door();
    const [along, side] = [[-0.25, 0], [0.3, 0.5], [0.3, -0.5]][i];
    Object.assign(s, { ally: true, art, slot: i, lane: side, cd: rand(0.1, 0.6), foe: null, ph: rand(0, 6), mended: 0 });
    const q = this.onRoad(s, this.postD + along);
    s.post = { x: q.x, z: q.z, yaw: q.yaw + Math.PI };
    s.put(D); s.edge = 2; s.dis = 1; s.rising = true;
    this.H.puff(D.x * K, D.z * K, 6, { size: 14, col: DUST, life: 0.5 });
    this.squad.push(s);
    return s;
  }
  *muster(on) {
    const t = this.t, H = this.H, d = t.def;
    this.beat = "muster";
    H.cheer(t);
    if (on || !t.keep.cues.some((c) => cueOf(c.name, t.kind, t.tier))) this.sound(order("rally", t.kind), 0.35);
    const tough = ((d.dmg / d.cd) * 3 * (d.cleave ? 1.8 : 1)) * (on ? 3.5 : 4.5);
    if (on) this.rescale(tough); else { this.fought = 0; this.spawnWave(tough, { lead: 0.2, speed: 1.05, tight: d.cleave ? 0.55 : 0.8 }); }
    this.foes.forEach((f, i) => { f.charging = true; f.limit = this.postD + 0.1 - (i % 4) * 0.3; f.speed = Math.max(f.speed, 1.0); });
    yield Math.min(0.5, t.keep.lead);
    for (let i = 0; i < 3; i++) { this.enlist(i); yield 0.28; }
    this.live = true; this.mendT = 2.2; this.lost = false;
    yield () => !this.foes.some((f) => this.alive(f));
    for (const s of this.squad) s.foe = null;
    yield 0.4;
  }

  brawl(dt) {
    const t = this.t, H = this.H, d = t.def;
    const men = this.squad.filter((s) => s.shown && !s.dead);
    const post = this.road.at(this.postD);
    for (const f of this.foes) if (f.foe && (f.foe.dead || !f.foe.shown)) f.foe = null;
    for (const s of men) {
      if (s.foe && (s.foe.dead || !s.foe.shown)) s.foe = null;
      if (!s.foe) {
        let best = null, bs = Infinity;
        for (const f of this.foes) {
          if (!this.open(f) || Math.hypot(f.x - post.x, f.z - post.z) > 1.35) continue;
          const sc = Math.hypot(f.x - s.x, f.z - s.z) + (f.foe ? 5 : 0);
          if (sc < bs) { bs = sc; best = f; }
        }
        if (best) { s.foe = best; if (!best.foe) { best.foe = s; best.cd = rand(0.3, 0.7); } this.beat = "fight"; }
      }
      s.cd -= dt;
      const f = s.foe;
      if (!f) { this.home(s, dt); continue; }
      if (!f.foe) f.foe = s;
      const gap = clamp(Math.max(f.reach, s.reach * 0.85) * 0.95 + 0.08, 0.48, 1.1), lead = f.foe === s;
      // the first to engage holds the road; the others close in from the flanks
      const rank = lead ? 0 : men.filter((o) => o.foe === f && o !== f.foe).indexOf(s) + 1;
      const ang = Math.PI / 2 + [0, -1.5, 1.5][rank % 3];
      const gx = f.x + Math.sin(ang) * gap, gz = f.z + Math.cos(ang) * gap;
      if (!s.once && Math.hypot(gx - s.x, gz - s.z) > 0.18 && (Math.hypot(f.x - s.x, f.z - s.z) > gap + 0.2 || !lead)) { s.walk(gx, gz, 2.0, dt); continue; }
      s.look(f.x, f.z);
      if (s.cd <= 0 && !s.once) {
        s.cd = d.cd * rand(0.95, 1.15);
        const info = s.info("attack");
        s.act("attack", () => {
          if (f.dead || !f.shown) return;
          H.blow(this.level, s.x * K, s.z * K, f.x * K, f.z * K, 22, d.cleave);
          this.sound(heard(EV.MELEE, this.level), 0.4);
          if (t.since > 4) H.cheer(t, true);
          const dmg = d.dmg;
          this.hurt(f, this.worth(f, d, dmg), d, false);
          if (d.cleave) for (const g of this.foes) if (g !== f && this.open(g) && Math.hypot(g.x - f.x, g.z - f.z) < (d.cleave * SIM * 1.5) / K) this.hurt(g, this.worth(g, d, dmg * 0.7), d, false);
        }, Math.max(1, info.dur / d.cd));
      }
    }
    for (const f of this.foes) {
      const s = f.foe;
      if (!s || f.dead) continue;
      f.look(s.x, s.z);
      if ((f.cd -= dt) > 0 || f.once || Math.hypot(f.x - s.x, f.z - s.z) > 1.5) continue;
      f.cd = Math.max(0.9, f.def.atk_cd) * rand(0.9, 1.2);
      f.act("attack", () => {
        if (s.dead || !s.shown) return;
        H.claw(f.x * K, f.z * K, s.x * K, s.z * K, f.art.h > 68);
        this.sound(heard(EV.CLAW, f.kind), 0.35);
        // one soldier of the lesser ranks may fall, to show another mustered
        const cut = (0.2 - this.level * 0.03) * (1 - d.armor * 0.6) * (s.slot === 0 ? 1.7 : 1);
        s.hp -= cut; s.flash = 0.8; s.actor.react(0.8);
        if (s.hp <= 0.05) {
          if (this.level < 3 && !this.lost && this.foes.filter((g) => this.alive(g)).length > 1) {
            this.lost = true; this.slay(s);
            this.after(1.6, () => { if (this.live) { this.enlist(s.slot); H.cheer(t, true); } });
          } else s.hp = 0.15;
        }
      }, 1.1);
    }
    if (d.heal && (this.mendT -= dt) <= 0) {
      const s = men.find((s) => s.hp < 0.95);
      if (s) {
        this.mendT = 3;
        H.ring(s.x * K, s.z * K, HOLY, 70 * SIM * 1.3, 0.7, 0.5); H.pillar(s.x * K, s.z * K, HOLY, 50, 0.6);
        this.sound(heard(EV.MEND, 0), 0.4);
        for (const o of men) { o.hp = Math.min(1, o.hp + 0.35); o.mended = 0.6; H.icon("p-heal", o.x * K, o.z * K, o.top * K + 6, 12); }
      } else this.mendT = 0.5;
    }
  }
  home(s, dt) {
    if (s.once) return;
    if (Math.hypot(s.post.x - s.x, s.post.z - s.z) > 0.05) s.walk(s.post.x, s.post.z, 1.9, dt);
    else { s.goal = s.post.yaw; s.hp = Math.min(1, s.hp + dt * 0.2); }
  }

  // ---------- per frame ----------
  step(dt) {
    const H = this.H;
    this.time += dt;
    this.quake = Math.max(0, this.quake - dt * 2.2);
    for (const p of this.props) p.actor.play("idle", dt);
    if (this.mode === "still") { this.idle(dt); H.step(dt); return; }
    if (this.script) {
      if (typeof this.wait === "number" && this.wait > 0) this.wait = Math.max(0, this.wait - dt);
      for (let n = 0; n < 20; n++) {
        if (typeof this.wait === "function" ? !this.wait() : this.wait > 0) break;
        this.wait = this.script.next(dt).value ?? 0;
        if (this.wait === 0) break;
      }
    }
    for (const t of this.timers) t.t -= dt;
    const due = this.timers.filter((t) => t.t <= 0);
    if (due.length) { this.timers = this.timers.filter((t) => t.t > 0); due.forEach((t) => t.f()); }

    if (this.live) {
      if (this.beat !== "enter" && this.beat !== "muster") this.fought += dt;
      if (this.kind === BARRACKS) this.brawl(dt);
      else if (!this.gun.keep.busy) this.track(this.gun, dt);
      // nothing may stall the story
      if (this.fought > 22 || (this.stall = (this.stall || 0) + dt) > 40) for (const f of this.foes) if (this.alive(f)) { if (f.queued) f.queued = false; else this.slay(f); }
    } else {
      this.stall = 0;
      for (const s of this.squad) if (s.shown && !s.dead && !s.leave) this.home(s, dt);
    }
    for (const f of this.foes) {
      if (f.queued) { this.march(f, dt); continue; }
      if (!f.shown) continue;
      if (!f.dead) { this.suffer(f, dt); this.march(f, dt); }
      this.move(f, dt);
    }
    for (const s of this.squad) if (s.shown) {
      if (s.leave) { s.rising = false; s.edge = 2; s.dis += dt * 2.2; if (s.dis >= 1) s.shown = false; }
      s.mended = Math.max(0, s.mended - dt);
      s.tint = s.mended > 0 ? tint(TINT.HOLY, s.mended * 0.5) : null;
      if (s.art.aura && !s.dead && Math.random() < dt * 3) H.mote(s.x * K + rand(-8, 8), s.z * K, rand(10, 40), s.art.aura, 6);
      this.move(s, dt);
    }
    for (const t of this.keeps) H.stepKeep(t, dt, dt);
    H.step(dt);
  }

  move(f, dt) {
    if (f.rising) { f.dis = Math.max(0, f.dis - dt * 2.6); if (!f.dis) { f.edge = 0; f.rising = false; } }
    if (f.frozen > 0) { f.flash = Math.max(0, f.flash - dt * 4); f.striding = false; return; }
    f.step(f.stun > 0 ? dt * 0.3 : dt);
    if (f.stun > 0 && !this.H.reduced) f.roll = Math.sin(this.time * 9) * 0.07; else if (!f.dead) f.roll = 0;
    if (!f.dead) return;
    const i = f.info("death"), land = (i.land ?? 0.6) * i.dur, was = f.dead;
    f.dead += dt;
    if (f.flies) { f.from ??= f.y; const u = clamp(f.dead / Math.max(0.2, land), 0, 1); f.y = f.from * (1 - u * u); }
    if (was < land && f.dead >= land) for (let n = f.art.h > 60 ? 6 : 3; n > 0; n--) this.H.puff(f.x * K + rand(-8, 8), f.z * K, 4, { size: rand(10, 15), col: DUST, life: 0.7, sp: 30, a: 0.55 });
    f.dis = clamp((f.dead - i.dur - 0.4) / 0.6, 0, 1);
    if (f.ally) f.edge = 2;
    f.tint = f.cause === "fire" ? tint(TINT.ASH, 0.5 * Math.min(1, f.dead * 3)) : f.cause === "poison" ? tint(TINT.VENOM, 0.4) : tint(TINT.ASH, 0.25 * clamp((f.dead - i.dur * 0.5) / 0.8, 0, 1));
    if (f.dis >= 1) { f.shown = false; f.dis = 0; }
  }

  // Burns, poison, chill and the ground underfoot.
  suffer(f, dt) {
    const H = this.H, x = f.x * K, y = f.z * K, h = f.size * K, L = f.flies ? f.y * K - h * 0.5 : 0;
    const chance = (r) => Math.random() < dt * r;
    let dot = 0, cause = null;
    for (const z of H.zones) if (!f.flies && Math.hypot(z.x - x, z.y - y) < z.r) {
      const d = this.gun.def;
      dot += d.zone_dps * (z.kind === 1 ? f.def.fire : f.def.venom);
      cause = z.kind === 1 ? "fire" : "poison";
      if (z.slow) { f.slow = Math.max(f.slow, z.slow); f.slowT = Math.max(f.slowT, 0.5); }
      if (z.kind === 1 && !f.burn) { f.burn = d.zone_dps * 0.3; f.burnT = 1; }
    }
    if (f.burn > 0) {
      dot += f.burn * f.def.fire; cause = "fire";
      if ((f.burnT -= dt) <= 0) f.burn = 0;
      if (chance(9)) H.flame(x + rand(-h, h) * 0.22, y + rand(-h, h) * 0.22, L + rand(0.05, 0.5) * h, clamp(h * 0.22, 9, 18), 0.4);
    }
    if (f.venom > 0) {
      dot += f.venom * f.def.venom; cause ||= "poison";
      if ((f.venomT -= dt) <= 0) f.venom = 0;
      if (chance(8)) H.mote(x + rand(-10, 10), y, L + rand(0.3, 0.9) * h, VENOM, 8);
    }
    if (f.slow > 0 && (f.slowT -= dt) <= 0) f.slow = 0;
    if (f.frozen > 0) { f.frozen -= dt; if (chance(5)) H.add({ s: "fx-star", x: x + rand(-12, 12), y, h: L + rand(5, h), life: 0.5, size: 10, grow: 0.2, col: FROST, add: 1 }); }
    if (f.stun > 0) f.stun -= dt;
    if (f.art.move === "gallop" && f.vel > 0.4 && chance(6)) H.puff(x - Math.sin(f.yaw) * 16, y - Math.cos(f.yaw) * 16, 2, { size: 8, col: DUST, life: 0.5, a: 0.4 });
    f.tint = f.frozen > 0 ? tint(TINT.FROST, 0.45) : f.slow > 0 && !f.venom ? tint(TINT.FROST, 0.22) : f.burn > 0 ? tint(TINT.BURN, 0.15 + Math.sin(this.time * 20 + f.ph) * 0.04) : f.venom > 0 ? tint(TINT.VENOM, 0.16) : null;
    if (dot > 0 && this.live) {
      f.hp = Math.max(0, f.hp - (dot * dt * this.press()) / f.max);
      if (f.hp <= 0.001) this.slay(f, { dtype: cause });
    }
  }

  // Marks and glows that belong to this frame alone.
  draw() {
    const H = this.H, S = H.solids, T = H.reduced ? 0 : H.time, t = this.t;
    for (const k of this.keeps) {
      H.drawKeepGlow(k);
      if (k.buff > 0) {
        const c = t.shot.trail;
        H.flat("fx-glow", k.x, k.y, 110, H.style(c[0], c[1], c[2], 0.35 + Math.sin(T * 4) * 0.08, 1));
        H.flat("fx-ring", k.x, k.y, k.half * 2.8, H.style(c[0], c[1], c[2], 0.6, 1));
        for (let i = 0; i < 3; i++) { const a = T * 1.6 + i * 2.09, u = (T * 0.5 + i / 3) % 1; S.along("gem", k.x + Math.cos(a) * (k.half + 8), 10 + u * k.top, k.y + Math.sin(a) * (k.half + 8), 0, 1, 0, 9 * Math.sin(u * Math.PI), c, { spin: T * 3, glow: 1 }); }
      }
    }
    if (this.mode !== "show") return;
    if (this.kind === BANNER && !t.gone && !t.keep.busy) {
      const r = Math.min(t.range, 150);
      H.flat("fx-glow", t.x, t.y, r * 2, H.style(1, 0.75, 0.3, 0.16 + (t.tier === 3 ? 0.08 : 0) + Math.sin(T * 2) * 0.04, 1));
      if (t.tier === 3) H.flat("fx-sigil", t.x, t.y, 130, H.style(1, 0.8, 0.4, 0.25, 1), T * 0.3);
    }
    for (const f of this.foes) {
      if (!f.shown || f.dead) continue;
      const x = f.x * K, y = f.z * K, w = clamp(Math.max(f.half * 2, f.front + f.back) * K, f.art.h * 0.6, f.art.h * 1.5);
      if (f.slow > 0 && !f.flies && !f.venom) H.flat("fx-frost", x, y, w * 1.3, H.style(1, 1, 1, 0.6));
      if (f.frozen > 0 && !f.flies) S.stand("spike", x, -2, y, w * 1.5, f.art.h * 0.75, null, { yaw: f.ph, a: 0.75 });
      if (f.stun > 0) for (let i = 0; i < 3; i++) { const a = T * 5 + i * 2.09; S.stand("star", x + Math.cos(a) * 14, f.top * K + 10, y + Math.sin(a) * 14, 10, 10, null, { yaw: T * 5 + i }); }
    }
  }

  // Soft shade on the ground: [x, z, radius, strength].
  blobs() {
    const out = [];
    for (const t of this.keeps) out.push([t.x / K, t.y / K, (t.half / K) * 1.6, 0.45 * Math.min(1, t.age * 3)]);
    for (const f of this.figures) out.push([f.x, f.z, clamp(Math.max(f.half, (f.front + f.back) / 2) * 1.1, 0.35, 1.5), 0.45 * (1 - f.dis) * (f.flies ? 0.6 : 1)]);
    return out;
  }
  // What scenery must not hide.
  get subject() { return { mid: [this.at.x, this.ext.top * 0.5, this.at.z], size: 1.6 }; }

  // `yaw` is the heading the camera looks from.
  focus(still = false, yaw = 0) {
    const E = this.ext, { x, z } = this.at;
    if (this.mode === "still") {
      // frame each tower to fill the view, yet let upgrades be seen to grow
      const size = Math.max(E.top, E.r * 1.9), c = Math.cos(this.t.yaw), s = Math.sin(this.t.yaw);
      const ox = clamp(E.cx, -0.4, 0.4) * 0.6, oz = clamp(E.cz, -0.4, 0.4) * 0.6;
      return { at: [x + ox * c + oz * s, E.top * 0.47, z - ox * s + oz * c], r: lerp(size, 2.1, 0.3) * 0.62 + 0.12 };
    }
    const top = Math.max(E.top, 1.3), wide = this.kind === BANNER;
    const mid = this.road.at(this.road.near(this.kind === BARRACKS ? -0.6 : -1.2));
    let fx = mid.x, fz = mid.z;
    const lead = this.foes.find((f) => f.shown && !f.dead);
    if (lead && !still) { fx = lerp(mid.x, clamp(lead.x, -2.2, 0.2), 0.45); fz = lerp(mid.z, lead.z, 0.3); }
    const cx = wide ? lerp(x, this.allyAt.x, 0.4) : x, cz = wide ? lerp(z, this.allyAt.z, 0.4) : z;
    if (!still && (this.beat === "build" || this.beat === "upgrade" || this.beat === "fell")) return { at: [lerp(cx, fx, 0.15), top * 0.42, lerp(cz, fz, 0.15)], r: top * 0.62 + 0.55, w: 1.6 };
    const lob = this.kind === CATAPULT ? (this.level === 3 ? 0.9 : 0.6) : this.kind === ALCHEMIST ? 0.3 : 0, air = waveOf(this.kind, this.level).some((k) => ENEMY_ART[FOES[k]].fly) ? 0.2 : 0;
    const dx = cx - fx, dz = cz - fz, c = Math.cos(yaw), s = Math.sin(yaw);
    const span = Math.abs(dx * c - dz * s), deep = Math.abs(dx * s + dz * c);
    const w = deep > 1.5 ? 0.6 : 0.62;
    return { at: [lerp(cx, fx, w), top * 0.4 + lob * 0.5, lerp(cz, fz, w)], r: top * 0.55 + 0.65 + deep * 0.2 + lob + air + (wide ? 0.2 : 0) + (still ? 0.2 : 0), w: span * 0.5 + 1.4 + (wide ? 0.3 : 0) + (still ? 0.3 : 0) };
  }
}
