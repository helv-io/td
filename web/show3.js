// What happens on the compendium's diorama: the orbiting camera, the cast of
// each entry, and the showcase in which a creature walks on, attacks, is shot
// by the tower and falls. No drawing here; diorama3.js renders the result.
import { Actor, pointAt, turnTo, rowOf, extentAt } from "./foes3.js";

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const RAD = Math.PI / 180;

// ---------------------------------------------------------------- camera
export const PITCH_MIN = -10 * RAD, PITCH_MAX = 60 * RAD;
export const ZOOM_MIN = 0.45, ZOOM_MAX = 1.9;
export const HOME = { yaw: -0.42, pitch: 16 * RAD, zoom: 1 };
// the showcase is watched more from the side, so both fighters are seen
const SHOW_HOME = { yaw: 0.2, pitch: 20 * RAD, zoom: 1 };
const SHOW_HOMES = { burn: { yaw: -0.3, pitch: 22 * RAD, zoom: 1 }, batter: { yaw: -0.4, pitch: 20 * RAD, zoom: 1 } };
export const showHome = (key) => SHOW_HOMES[CAST[key]?.act] || SHOW_HOME;

// Turns freely about the vertical and tilts within limits. There is no roll.
export class Orbit {
  constructor() { this.home = HOME; this.yaw = this.yawGoal = HOME.yaw; this.pitch = this.pitchGoal = HOME.pitch; this.zoom = this.zoomGoal = 1; this.spin = 0; this.held = false; }
  turn(dyaw, dpitch) {
    this.yawGoal += dyaw;
    this.pitchGoal = clamp(this.pitchGoal + dpitch, PITCH_MIN, PITCH_MAX);
  }
  // k > 1 moves away
  dolly(k) { this.zoomGoal = clamp(this.zoomGoal * k, ZOOM_MIN, ZOOM_MAX); }
  reset(home = this.home) {
    this.home = home; this.spin = 0;
    this.yawGoal = turnTo(this.yaw, home.yaw, 1);
    this.pitchGoal = home.pitch; this.zoomGoal = home.zoom;
  }
  fling(v) { this.spin = clamp(v, -6, 6); }
  step(dt, snap = false) {
    if (!this.held && Math.abs(this.spin) > 0.01) { this.yawGoal += this.spin * dt; this.spin *= Math.exp(-dt * 4.5); }
    const k = snap ? 1 : 1 - Math.exp(-dt * (this.held ? 28 : 10));
    this.yaw += (this.yawGoal - this.yaw) * k;
    this.pitch = clamp(this.pitch + (this.pitchGoal - this.pitch) * k, PITCH_MIN, PITCH_MAX);
    this.zoom = clamp(this.zoom + (this.zoomGoal - this.zoom) * k, ZOOM_MIN, ZOOM_MAX);
  }
  // Unit vector from the target toward the eye.
  dir() { const c = Math.cos(this.pitch); return [Math.sin(this.yaw) * c, Math.sin(this.pitch), Math.cos(this.yaw) * c]; }
}

// ---------------------------------------------------------------- cast
// region: 0 vale, 1 ridge, 2 mere. size: height on the diorama, where a
// soldier stands 1 tall. act: how it attacks in the showcase.
//   melee  trades blows with the defender
//   smash  pounds the defender into the ground
//   batter rams the gate
//   swoop  dives on the defender from the air
//   bolt   hurls spells from a distance
//   burn   scorches the gate and its defender with dragon fire
export const CAST = {
  goblin: { region: 0, size: 1.0, act: "melee", guard: "soldier", lore: "They pour out of the burrows under the old oaks whenever the harvest is in, each sure that the one beside him will catch the arrow." },
  warg: { region: 0, size: 0.95, act: "melee", guard: "soldier", lore: "Bred in the Wolfden for war and never quite tamed. The harness is all that marks them as anyone's hounds." },
  orc: { region: 0, size: 1.4, act: "melee", guard: "soldier", lore: "An orc earns its axe by taking it from the last owner. The bigger the axe, the longer the list." },
  bat: { region: 0, size: 0.8, act: "swoop", guard: "soldier", fly: 1.5, lore: "Cave bats grown fat on the dragon's leavings. Walls mean nothing to them, and neither do spears." },
  knight: { region: 0, size: 1.4, act: "melee", guard: "guard", lore: "Once sworn to the crown, now paid in dragon gold. No one has seen a face behind those visors in years." },
  shield: { region: 0, size: 1.3, act: "melee", guard: "guard", lore: "The crescent on the shield is the mark of the vanguard. They are chosen for patience, a rare gift in an orc." },
  shaman: { region: 0, size: 1.25, act: "bolt", guard: "soldier", col: [0.5, 1.0, 0.4], lore: "Hedge witches of the warrens who bottle stolen summer and pour it back into their kin." },
  skeleton: { region: 1, size: 1.15, act: "melee", guard: "guard", lore: "Miners and soldiers who fell on the Ember Loop. The violet light in their eyes is borrowed, and it is stubborn." },
  troll: { region: 1, size: 1.8, act: "smash", guard: "guard", lore: "Older than the mines and carved with runes no smith can read. Stone knits back to stone unless fire seals the wound." },
  ram: { region: 1, size: 1.5, act: "batter", guard: "guard", lore: "Built in the Twin Cuts from stolen mine timbers. Whatever drives it has never been seen to climb out." },
  wyvern: { region: 1, size: 1.1, act: "swoop", guard: "guard", fly: 1.6, lore: "Lesser kin of the dragon that nest in the fog of Mistfall Gorge. Their scales drink spells like rain." },
  necro: { region: 2, size: 1.45, act: "bolt", guard: "paladin", col: [0.75, 0.4, 1.0], raise: "skeleton", lore: "Keepers of the barrows beyond Rimewood. To them a battlefield is only a muster waiting for its call." },
  dragon: { region: 2, size: 1.75, act: "burn", guard: "paladin", col: [1, 0.5, 0.15], lore: "The Red Dragon has burned this realm three times. Each age forgets, and each age the old debt comes due at the gate." },
};
export const REGIONS = ["vale", "ridge", "mere"];
export const SCENERY = {
  vale: ["dio_oak", "dio_pine", "dio_rocks", "dio_fence"],
  ridge: ["dio_maple", "dio_pine", "dio_rocks", "dio_fence"],
  mere: ["dio_snowpine", "dio_crystal", "dio_rocks", "dio_fence"],
};
export const castModels = (key) => {
  const c = CAST[key];
  return [...new Set([key, c.guard, "dio_tower", "dio_gate", ...SCENERY[REGIONS[c.region]], ...(c.raise ? [c.raise] : [])])];
};

// The clips a viewer offers, in order, with their labels.
const LABELS = { idle: "Idle", walk: "Walk", attack: "Attack", hit: "Hit", death: "Death", roar: "Roar", breath: "Fire breath", rise: "Rise" };
const CAST_LABEL = { shaman: "Heal", necro: "Raise dead", ram: "Batter" };
export function clipsOf(key, model) {
  const c = CAST[key];
  return ["idle", "walk", "attack", "cast", "roar", "breath", "hit", "death", "rise"].filter((n) => model.clips[n]).map((n) => ({
    clip: n, label: n === "cast" ? CAST_LABEL[key] || "Cast" : n === "walk" && c?.fly ? "Fly" : n === "walk" && key === "warg" ? "Run" : n === "walk" && key === "necro" ? "Glide" : LABELS[n],
  }));
}

// ---------------------------------------------------------------- road
class Road {
  constructor(pts) {
    this.p = []; let d = 0;
    pts.forEach(([x, z], i) => { if (i) d += Math.hypot(x - pts[i - 1][0], z - pts[i - 1][1]); this.p.push({ x, z, d }); });
    this.len = d;
  }
  at(d) {
    const P = this.p;
    d = clamp(d, 0, this.len);
    let i = 1;
    while (i < P.length - 1 && P[i].d < d) i++;
    const a = P[i - 1], b = P[i], L = b.d - a.d || 1, t = (d - a.d) / L;
    return { x: lerp(a.x, b.x, t), z: lerp(a.z, b.z, t), yaw: Math.atan2(b.x - a.x, b.z - a.z) };
  }
  // distance along the road nearest to x
  near(x) { let b = this.p[0]; for (const p of this.p) if (Math.abs(p.x - x) < Math.abs(b.x - x)) b = p; return b.d; }
}

// ---------------------------------------------------------------- players
class Figure {
  constructor(model, size) {
    this.m = model; this.actor = new Actor(model);
    this.s = size / model.height; this.size = size;
    const [lo, hi] = model.body;
    this.front = Math.max(0.2, hi[2] * this.s); this.back = Math.max(0.2, -lo[2] * this.s);
    this.half = Math.max(-lo[0], hi[0]) * this.s;
    this.top = hi[1] * this.s; this.low = lo[1] * this.s;
    // how far its blow reaches
    const A = model.clips.attack;
    if (A) {
      model.reach ??= Math.max(...[-0.03, 0, 0.04].map((d) => extentAt(model, rowOf(model, "attack", (A.hit ?? 0.45) + d))[1][2]));
      this.reach = clamp(model.reach * this.s, 0.3, 2.8);
    }
    this.reset();
  }
  reset() {
    Object.assign(this, { x: 0, y: 0, z: 0, yaw: 0, goal: 0, lean: 0, roll: 0, dis: 0, flash: 0, edge: 0, hp: 1, shown: true, once: null, gait: 0, base: "idle", dead: 0, from: undefined, rising: false });
    this.actor = new Actor(this.m);
  }
  get mid() { return [this.x, this.y + (this.top + Math.min(0, this.low)) / 2, this.z]; }
  put(p, snap = true) { this.x = p.x; this.z = p.z; if (p.yaw !== undefined) { this.goal = p.yaw; if (snap) this.yaw = p.yaw; } }
  look(x, z) { this.goal = Math.atan2(x - this.x, z - this.z); }
  point(name) {
    const [px, py, pz] = pointAt(this.m, name, this.actor.row);
    return place(this, px, py, pz);
  }
  info(c) { return this.actor.info(c); }
  // Plays a clip once; `onHit` runs at its moment of impact.
  act(c, onHit, rate = 1, hold = false) {
    const i = this.info(c);
    this.once = { c, t: 0, rate, hit: i.hit ?? 0.45, onHit, hold, dur: i.dur };
    this.actor.show(c, 0, 0.12, true);
    return i.dur / rate;
  }
  // Moves toward (x, z); true on arrival.
  walk(x, z, speed, dt) {
    const dx = x - this.x, dz = z - this.z, L = Math.hypot(dx, dz), st = speed * dt;
    if (L > 1e-3) this.goal = Math.atan2(dx, dz);
    if (L <= st) { this.x = x; this.z = z; this.stride(L, dt); return true; }
    this.x += (dx / L) * st; this.z += (dz / L) * st; this.stride(st, dt);
    return false;
  }
  stride(dist, dt) {
    const w = this.info("walk");
    this.gait = (this.gait + (w.stride && !this.flies ? dist / (w.stride * this.s) : dt / w.dur)) % 1;
    this.striding = true;
  }
  get pace() { const w = this.info("walk"); return w.stride && !this.flies ? (w.stride * this.s) / w.dur : 1.2 * this.size; }
  step(dt) {
    const A = this.actor;
    A.step(dt);
    this.yaw = turnTo(this.yaw, this.goal, 1 - Math.exp(-dt * 8));
    this.flash = Math.max(0, this.flash - dt * 4);
    if (this.once) {
      const o = this.once;
      o.t += dt * o.rate;
      const u = Math.min(1, o.t / o.dur);
      A.show(o.c, u);
      if (o.onHit && u >= o.hit) { const f = o.onHit; o.onHit = null; f(); }
      if (u >= 1 && !o.hold && this.once === o) this.once = null;
    } else if (this.striding) A.show("walk", this.gait, 0.18);
    else A.play(this.base, dt, 1, 0.25);
    this.striding = false;
  }
}

// Model space to the world, as the shader places it.
function place(f, px, py, pz) {
  const cr = Math.cos(f.roll || 0), sr = Math.sin(f.roll || 0);
  let x = px * cr - py * sr, y = px * sr + py * cr, z = pz;
  const cl = Math.cos(f.lean || 0), sl = Math.sin(f.lean || 0);
  [z, y] = [z * cl - y * sl, z * sl + y * cl];
  const c = Math.cos(f.yaw), s = Math.sin(f.yaw);
  return [f.x + (x * c + z * s) * f.s, f.y + y * f.s, f.z + (-x * s + z * c) * f.s];
}

// ---------------------------------------------------------------- the stage
// `fx(kind, at, opts)` is told of every effect; `models` maps keys to parsed
// models; `layout` is dio.json.
export class Stage {
  constructor(key, models, layout, fx = () => {}) {
    this.key = key; this.cast = CAST[key]; this.layout = layout; this.fx = fx;
    this.road = new Road(layout.path);
    const C = this.cast;
    this.foe = new Figure(models[key], C.size);
    this.foe.flies = !!C.fly;
    // the great ones need more room, so the keep is built smaller around them
    const great = C.act === "burn";
    this.k = great ? 0.85 : 1;
    this.guard = new Figure(models[C.guard], great ? 0.95 : 1.05);
    this.minion = C.raise && models[C.raise] ? new Figure(models[C.raise], 1.05) : null;
    const prop = (name, x, z, yaw, s) => { const m = models[name]; if (!m) return null; const f = new Figure(m, m.height * s); f.put({ x, z, yaw }); f.prop = name; f.shake = 0; f.burn = 0; f.home = { x, z }; f.cover = 1; return f; };
    const [gx, gz] = layout.gate, [tx, tz] = layout.tower;
    this.gate = prop("dio_gate", gx + 0.15, gz, -Math.PI / 2, 0.82 * this.k);
    this.tower = prop("dio_tower", tx, tz, -0.5, 0.9 * this.k);
    const [a, b, r, fence] = SCENERY[REGIONS[C.region]];
    const winter = C.region === 2;
    this.props = [
      great ? prop(a, -1.3, -3.0, 0.4, 0.85) : prop(a, -1.5, -2.55, 0.4, 1.0),
      great ? prop(b, -2.6, -2.3, 1.3, 1.1) : prop(b, -2.75, -1.55, 1.3, winter ? 1.1 : 0.85), prop(a, -0.45, -3.2, 2.2, 0.72),
      prop(winter ? a : b, 2.3, -2.35, 0.7, 0.8),
      prop(r, -2.75, 2.0, 0.5, 0.9), prop(winter ? b : r, 1.5, 3.1, 2.0, winter ? 0.8 : 0.6), prop(r, 3.25, 1.75, 4, 0.7),
      // low in front, so that nothing crowds the near view
      prop(fence, -1.75, 2.95, 0.6, 0.7), prop(fence, 2.75, 2.45, -0.75, 0.7),
    ].filter(Boolean);
    // moss gives way to frost in winter
    if (winter) for (const p of this.props) if (p.prop === r) p.tint = [0.72, 0.8, 0.95, 0.6];
    this.shots = []; this.timers = [];
    this.time = 0; this.quake = 0; this.loops = 0; this.beat = "";
    this.homeD = this.road.near(great ? -0.2 : C.act === "batter" ? -0.9 : -0.55);
    this.postD = this.road.len - 1.25;
    this.mode = "inspect"; this.clip = "idle";
    this.inspect("idle");
  }

  get figures() { return [this.foe, this.guard, this.minion].filter((f) => f && f.shown); }
  after(t, f) { this.timers.push({ t, f }); }
  clear() { this.shots = []; this.timers = []; this.script = null; this.wait = 0; this.breath = null; for (const p of [this.gate, this.tower]) if (p) { p.shake = 0; p.burn = 0; } this.fx("clear"); }

  post() {
    const g = this.guard, p = this.road.at(this.postD);
    g.reset();
    if (this.mode === "show" && this.cast.act === "batter") g.put({ x: p.x + 0.5, z: p.z - 1.35, yaw: -0.6 });
    else if (this.mode === "inspect") {
      // stand aside so the subject has the road
      const long = this.foe.front > 1.1;
      g.put({ x: p.x + (long ? 0.6 : 0.1), z: p.z + (long ? 1.2 : 0.75), yaw: -1.0 });
    } else g.put({ x: p.x, z: p.z, yaw: p.yaw + Math.PI });
    g.post = { x: g.x, z: g.z, yaw: g.yaw };
  }

  // ---------- inspecting ----------
  inspect(clip = "idle") {
    const f = this.foe, fresh = this.mode !== "inspect" || !this.placed;
    if (fresh) {
      this.clear(); this.mode = "inspect"; this.beat = ""; this.placed = true;
      f.reset();
      const p = this.road.at(this.homeD);
      f.put({ x: p.x, z: p.z, yaw: f.back > f.size ? 0.8 : 0.55 });
      f.y = this.cast.fly || 0;
      this.post();
      if (this.minion) this.minion.shown = false;
    }
    this.clip = clip;
    f.dis = 0; f.dead = 0; f.once = null; f.flash = 0; f.rising = false; f.from = undefined;
    this.timers = []; this.breath = null;
    if (clip === "idle" || clip === "walk") { f.base = clip; return; }
    f.base = "idle";
    if (clip === "hit") f.flash = 0.7;
    f.act(clip, () => this.flourish(clip), 1, clip === "death");
    if (clip === "death") { f.dead = 1e-6; f.edge = this.key === "necro" ? 1 : 0; }
  }

  // Effects that go with a clip played on the spot.
  flourish(clip) {
    const f = this.foe, C = this.cast, ahead = (d, y) => [f.x + Math.sin(f.yaw) * d, y, f.z + Math.cos(f.yaw) * d];
    if (clip === "breath") this.breath = { t: 0, len: f.info("breath").dur * (1 - (f.info("breath").hit ?? 0.55)) * 0.85, to: ahead(f.front + 1.8, 0.3) };
    else if (clip === "roar") { this.fx("roar", f.point("mouth")); this.quake = 0.5; }
    else if (clip === "cast" && C.col) { this.fx("spell", f.point("cast"), { col: C.col }); this.fx("sigil", [f.x, 0, f.z], { col: C.col, r: 1.3 }); }
    else if (clip === "cast" || (clip === "attack" && (C.act === "smash" || C.act === "batter" || C.act === "burn"))) { this.fx("dust", ahead(f.front + 0.2, 0), { n: 10, r: 0.8 }); this.quake = 0.35; }
    else if (clip === "attack") this.fx("slash", ahead(f.front + 0.25, f.mid[1]), { size: 0.5 + f.size * 0.3 });
  }

  // ---------- the showcase ----------
  showcase() {
    this.clear();
    this.mode = "show"; this.placed = false; this.loops = 0;
    this.foe.reset(); this.foe.shown = false;
    if (this.minion) this.minion.shown = false;
    this.post();
    this.script = this.run();
    this.wait = 0;
  }

  // Each `yield` is a number of seconds to wait or a test to wait for.
  *run() {
    for (;;) {
      yield* this.enter();
      yield* this[this.cast.act]();
      yield* this.volley();
      yield* this.fall();
      this.loops++;
      yield* this.regroup();
    }
  }

  *go(f, d1, speed) {
    while (f.d < d1) {
      const dt = yield 0;
      const st = Math.min(d1 - f.d, speed * dt);
      f.d += st;
      const p = this.road.at(f.d), q = this.road.at(f.d + 0.5);
      f.put({ x: p.x, z: p.z }); f.look(q.x + (q.x === p.x ? 1 : 0), q.z);
      f.stride(st, dt);
    }
  }
  *play(f, c, onHit, rate = 1) { const len = f.act(c, onHit, rate); yield len; }

  get stopD() {
    const f = this.foe, C = this.cast;
    switch (C.act) {
      case "bolt": return this.postD - 2.5;
      case "batter": {
        const door = this.gate ? this.gate.point("door")[0] : this.layout.gate[0];
        return this.road.len - (this.layout.gate[0] - door) - f.reach + 0.05;
      }
      case "burn": return this.road.near(-0.95);
      case "swoop": return this.postD - 1.9;
      default: return this.postD - (C.act === "smash" ? 0.2 : 0.45) - this.gap;
    }
  }

  // The longer blow reaches a little into its target.
  // A club comes down with its head on the target.
  get gap() { return this.cast.act === "smash" ? this.foe.reach - 0.25 : Math.max(this.foe.reach, this.guard.reach * 0.85) * 0.95 + 0.12; }

  *enter() {
    const f = this.foe, C = this.cast;
    this.beat = "enter";
    f.reset();
    const stop = this.stopD;
    // brisk enough that the walk on takes a few seconds at most
    const speed = f.flies ? 1.7 : clamp(f.pace * 1.3, Math.min(0.8, f.pace * 1.8), 2.4);
    const start = Math.max(this.road.near(C.act === "burn" ? -3.0 : -3.5), stop - speed * 3.2);
    f.d = start; f.put(this.road.at(start));
    f.y = C.fly || 0;
    this.appear(f);
    f.actor.show("walk", 0, 0);
    this.fx("spawn", [f.x, f.y, f.z], { r: f.size * 0.6 });
    yield* this.go(f, stop, speed);
    f.dis = 0; f.edge = 0;
  }

  hurt(f, k, big) {
    f.hp = Math.max(0, f.hp - k); f.flash = 0.8; f.actor.react(1);
    this.fx("hit", f.mid, { big, size: f.size });
  }

  *duel(n) {
    const f = this.foe, g = this.guard;
    f.look(g.x, g.z); g.look(f.x, f.z);
    for (let i = 0; i < n; i++) {
      const rate = clamp(f.info("attack").dur / 0.9, 0.9, 1.3);
      yield* this.play(f, "attack", () => { this.fx("slash", mid3(f.mid, g.mid, 0.7), { size: 0.6 + f.size * 0.3, foe: true }); this.hurt(g, 0.3); }, rate);
      if (i < n - 1) yield* this.play(g, "attack", () => { this.fx("slash", mid3(g.mid, f.mid, 0.7), { size: 0.7 }); this.hurt(f, 0.12); }, 1.2);
    }
  }

  *advance() {
    const f = this.foe, g = this.guard;
    const gap = this.gap;
    // meet along the road, so that the fight is seen from the side
    const ahead = this.road.at(f.d + gap), dx = ahead.x - f.x, dz = Math.max(ahead.z - f.z, -0.1 * gap), L = Math.hypot(dx, dz) || 1;
    const tx = f.x + (dx / L) * gap, tz = f.z + (dz / L) * gap;
    let there = false;
    while (!there) there = g.walk(tx, tz, 1.8, yield 0);
    g.look(f.x, f.z);
  }

  *melee() {
    this.beat = "attack";
    yield* this.advance();
    yield* this.duel(2);
  }

  *smash() {
    this.beat = "attack";
    const f = this.foe, g = this.guard;
    yield* this.advance();
    f.look(g.x, g.z);
    yield 0.2;
    yield* this.play(f, "attack", () => {
      this.fx("dust", [g.x, 0, g.z], { n: 16, r: 1.2 }); this.quake = 0.7;
      this.slay(g);
    });
    yield 0.3;
  }

  *batter() {
    this.beat = "attack";
    const f = this.foe, G = this.gate, door = G ? G.point("door") : [this.layout.gate[0], 0.8, 0];
    f.look(door[0], door[2]);
    this.guard.look(f.x, f.z);
    const blow = (k) => { if (G) G.shake = k; this.quake = 0.6 * k; this.fx("splinters", door, { n: 14 * k }); this.fx("dust", [door[0] - 0.3, 0, door[2]], { n: 10, r: 1 }); };
    yield* this.play(f, "attack", () => blow(0.6));
    yield* this.play(f, f.actor.has("cast") ? "cast" : "attack", () => blow(1));
    yield 0.2;
  }

  *swoop() {
    this.beat = "attack";
    const f = this.foe, g = this.guard, H = this.cast.fly, big = f.size - 0.8;
    const low = 0.95 + big * 0.6, back = 0.3 + big * 0.8;
    for (let i = 0; i < 2; i++) {
      // down through the target, on past it, and round in a climbing turn
      // the turn keeps to the open side, clear of the tower
      const A = [f.x, f.y, f.z], side = 1, T = [g.x - back, low, g.z];
      const E = [g.x - 1.9 - big, H, g.z + (i ? 0.1 : 0.5)];
      const wide = (i ? 0.9 : 1.2) + big;
      const pts = [A, [lerp(A[0], T[0], 0.55), lerp(A[1], T[1], 0.6), lerp(A[2], T[2], 0.55)], T,
        [g.x + 0.25 - big, low + 0.45, g.z + side * wide * 0.75], [lerp(g.x, E[0], 0.45), H + 0.15, g.z + side * wide * 1.3], E];
      const path = sweep(pts), hitAt = path.marks[2];
      const len = 1.7, info = f.info("attack"), lead = (info.hit ?? 0.45) * info.dur;
      let t = 0, began = false, struck = false;
      g.look(f.x, f.z);
      while (t < len) {
        const dt = yield 0;
        t += dt;
        const u = Math.min(1, t / len), v = u * 0.7 + 0.3 * u * u * (3 - 2 * u);
        const p = path.at(v), q = path.at(Math.min(1, v + 0.03)), o = path.at(Math.max(0, v - 0.03));
        const dx = q[0] - o[0], dy = q[1] - o[1], dz = q[2] - o[2], run = Math.hypot(dx, dz) || 1e-3;
        const was = f.yaw;
        if (u < 0.85) f.goal = Math.atan2(dx, dz); else f.look(g.x, g.z);
        const ease = 1 - Math.exp(-dt * 8);
        f.lean = lerp(f.lean, u < 0.9 ? clamp(Math.atan2(dy, run) * 0.7, -0.6, 0.45) : 0, ease);
        f.roll = lerp(f.roll, u < 0.9 && dt > 0 ? clamp(((turnTo(was, f.goal, 1) - was)) * -0.8, -0.7, 0.7) : 0, ease);
        [f.x, f.y, f.z] = p;
        if (!began && v >= hitAt - lead / len) { began = true; f.act("attack"); }
        if (!struck && v >= hitAt) { struck = true; this.fx("slash", g.mid, { size: 0.8 + big, foe: true }); this.hurt(g, 0.3); }
        if (u > 0.6) g.look(f.x, f.z);
        if (!f.once) f.stride(0, dt);
      }
      f.lean = 0; f.roll = 0;
      f.look(g.x, g.z); g.look(f.x, f.z);
      yield 0.2;
    }
  }

  shoot(kind, from, target, o = {}) {
    const to = target.mid || target;
    const L = Math.hypot(to[0] - from[0], to[1] - from[1], to[2] - from[2]);
    this.shots.push({ kind, from, target, to, t: 0, len: o.len || clamp(L / (kind === "arrow" ? 9 : 5), 0.25, 0.7), arc: o.arc ?? (kind === "arrow" ? L * 0.08 : 0.25), ...o });
  }

  *bolt() {
    this.beat = "attack";
    const f = this.foe, g = this.guard, col = this.cast.col, m = this.minion;
    f.look(g.x, g.z); g.look(f.x, f.z);
    const src = () => (f.m.points.cast ? f.point("cast") : f.mid);
    const cast = f.actor.has("cast") ? "cast" : "attack";
    if (m) {
      yield* this.play(f, cast, () => {
        const p = this.road.at(f.d + 1.0);
        m.reset(); m.put(p); m.look(g.x, g.z); m.yaw = m.goal; this.appear(m, 1);
        this.fx("sigil", [m.x, 0, m.z], { col, r: 1 }); this.fx("spell", src(), { col });
        if (m.actor.has("rise")) m.act("rise");
      }, 1.2);
      const gap = 1.0, dx = g.x - m.x, dz = g.z - m.z, L = Math.hypot(dx, dz) || 1;
      const tx = g.x - (dx / L) * gap, tz = g.z - (dz / L) * gap;
      while (!m.walk(tx, tz, 1.6, yield 0));
      m.act("attack", () => { this.fx("slash", mid3(m.mid, g.mid, 0.7), { size: 0.7, foe: true }); this.hurt(g, 0.15); });
    }
    for (let i = 0; i < 2; i++) {
      let landed = false;
      const c = i === 0 && !m ? cast : "attack";
      yield* this.play(f, c, () => {
        this.fx("spell", src(), { col });
        this.shoot("bolt", src(), g, { col, done: () => { landed = true; this.fx("spell", g.mid, { col, big: true }); this.hurt(g, 0.25); } });
      }, 1.15);
      yield () => landed;
      if (i === 0 && !m) { this.fx("sigil", [f.x, 0, f.z], { col, r: 1.1 }); this.fx("mend", f.mid, { col }); }
    }
  }

  *burn() {
    this.beat = "attack";
    const f = this.foe, g = this.guard, G = this.gate;
    // the defender comes out to meet it
    const stand = this.road.at(this.postD - 0.3);
    while (!g.walk(stand.x, stand.z, 1.5, yield 0));
    g.look(f.x, f.z);
    const door = G ? G.point("door") : [this.layout.gate[0], 0.6, 0];
    const to = [door[0] - 0.25, 0.55, door[2]];
    f.look(to[0], to[2]);
    yield 0.4;
    const c = f.actor.has("breath") ? "breath" : "attack", i = f.info(c), rate = 1.15;
    const len = (i.dur * (1 - (i.hit ?? 0.55)) * 0.85) / rate;
    this.fx("inhale", f.point("mouth"), { len: ((i.hit ?? 0.55) * i.dur) / rate });
    yield* this.play(f, c, () => {
      this.breath = { t: 0, len, to };
      this.after(0.2, () => this.slay(g));
      this.after(0.3, () => { if (G) { G.burn = 1; G.shake = 0.8; } this.quake = 0.4; });
    }, rate);
    this.breath = null;
  }

  muzzle() { return this.tower ? this.tower.point("muzzle") : [this.layout.tower[0], 2, this.layout.tower[1]]; }

  loose(target, done, n = 1) {
    for (let i = 0; i < n; i++) this.after(i * 0.09, () => {
      const from = this.muzzle();
      from[0] += (i - (n - 1) / 2) * 0.15;
      this.fx("loose", from);
      this.shoot(this.cast.act === "burn" ? "bolt" : "arrow", from, target, { col: [1, 0.7, 0.3], off: [(Math.random() - 0.5) * 0.3, (Math.random() - 0.5) * 0.3, (Math.random() - 0.5) * 0.3], done: i === 0 ? done : null, big: this.cast.act === "burn" });
    });
    if (this.tower) this.tower.shake = 0.25;
  }

  *volley() {
    this.beat = "hit";
    const f = this.foe, g = this.guard, m = this.minion, boss = this.cast.act === "burn";
    if (m && m.shown) {
      this.loose(m, () => this.slay(m));
      yield 0.5;
    }
    const n = boss ? 3 : 2;
    for (let i = 0; i < n; i++) {
      let landed = false;
      if (g.shown && !g.dead && Math.hypot(g.x - f.x, g.z - f.z) < this.gap + 0.4 && !f.flies && i === 0) g.act("attack", () => this.fx("slash", mid3(g.mid, f.mid, 0.7), { size: 0.7 }));
      this.loose(f, () => {
        landed = true;
        f.hp = Math.max(0.15, f.hp - (boss ? 0.3 : 0.38)); f.flash = 0.8;
        this.fx("hit", f.mid, { big: true, size: f.size });
        if (this.key === "shield" && i === 0) this.fx("block", f.mid);
        f.act("hit", null, 0.85);
      }, boss ? 3 : 1);
      yield () => landed;
      yield Math.max(0.45, f.info("hit").dur / 0.85);
    }
  }

  slay(f) {
    if (f.dead) return;
    f.rising = false; f.dis = 0;
    f.hp = 0; f.flash = 1; f.dead = 1e-6; f.actor.flinch = -1;
    f.act("death", null, 1, true);
    this.fx("hit", f.mid, { big: true, size: f.size });
    this.fx("death", f.mid, { who: f === this.foe ? "foe" : "other" });
  }

  *fall() {
    this.beat = "death";
    const f = this.foe, boss = this.cast.act === "burn";
    let landed = false;
    this.loose(f, () => { landed = true; f.edge = this.key === "necro" ? 1 : 0; this.slay(f); }, boss ? 3 : 2);
    yield () => landed;
    yield () => !f.shown;
  }

  *regroup() {
    this.beat = "rest";
    const g = this.guard;
    for (const p of [this.gate, this.tower]) if (p) p.burn = 0;
    if (!g.shown || g.dead) {
      yield () => !g.shown;
      this.post(); this.appear(g);
      this.fx("spawn", [g.x, 0, g.z], { r: 0.5 });
      yield 0.6;
    } else {
      g.hp = 1;
      if (Math.hypot(g.x - g.post.x, g.z - g.post.z) > 0.05) { while (!g.walk(g.post.x, g.post.z, 1.8, yield 0)); }
      g.goal = g.post.yaw;
      yield 0.4;
    }
  }

  appear(f, edge = 2) { f.edge = edge; f.dis = 1; f.rising = true; }

  // ---------- per frame ----------
  step(dt) {
    this.time += dt;
    this.quake = Math.max(0, this.quake - dt * 2.2);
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

    for (const f of this.figures) {
      if (f.rising) { f.dis = Math.max(0, f.dis - dt * 2.4); if (!f.dis) { f.edge = 0; f.rising = false; } }
      f.step(dt);
      if (f.dead) this.dying(f, dt);
      else if (f === this.foe && this.cast.fly && this.mode === "inspect") f.y = lerp(f.y, this.cast.fly, 1 - Math.exp(-dt * 6));
    }
    if (this.mode === "inspect" && !this.foe.once && this.clip !== "idle" && this.clip !== "walk") this.clip = "idle";

    for (const s of this.shots) {
      s.t += dt / s.len;
      if (s.target.mid) { const m = s.target.mid, o = s.off || [0, 0, 0]; s.to = [m[0] + o[0], m[1] + o[1], m[2] + o[2]]; }
      if (s.t >= 1 && s.done) s.done();
    }
    this.shots = this.shots.filter((s) => s.t < 1);
    if (this.breath) {
      this.breath.t += dt; this.breath.from = this.foe.point("mouth");
      if (this.breath.t > this.breath.len) this.breath = null;
    }
    for (const p of [this.gate, this.tower, ...this.props]) if (p) {
      p.actor.play("idle", dt);
      p.shake = Math.max(0, p.shake - dt * 2.5);
      p.x = p.home.x + Math.sin(this.time * 70) * 0.04 * p.shake;
      if (p.burn > 0 && this.beat !== "attack") p.burn = Math.max(0, p.burn - dt * 0.2);
    }
  }

  dying(f, dt) {
    const i = f.info("death"), land = (i.land ?? 0.6) * i.dur, boss = f === this.foe && this.cast.act === "burn";
    const was = f.dead;
    f.dead += dt;
    if (f.flies) {
      f.from ??= f.y;
      const u = clamp(f.dead / Math.max(0.2, land), 0, 1);
      f.y = f.from * (1 - u * u); f.lean *= 0.9; f.roll *= 0.9;
    }
    if (was < land && f.dead >= land) {
      this.fx("dust", [f.x, 0, f.z], { n: boss ? 24 : 6 + f.size * 4, r: 0.4 + f.size * 0.4 });
      if (boss) this.quake = 1; else if (f.size > 1.6) this.quake = 0.4;
    }
    const melt = this.key === "necro" && f === this.foe;
    const hold = i.dur + (melt ? -i.dur * 0.4 : this.mode === "inspect" ? 1.4 : boss ? 1.0 : 0.6), span = boss ? 1.3 : 0.8;
    f.dis = clamp((f.dead - hold) / span, 0, 1);
    if (f.dis >= 1) {
      f.from = undefined; f.dead = 0;
      if (this.mode === "inspect") {
        f.once = null; f.y = this.cast.fly || 0; f.actor.show("idle", 0, 0); this.appear(f); this.clip = "idle";
      } else { f.shown = false; f.dis = 0; }
    }
  }

  // Where the camera should look and how much it should take in.
  // With `still` the showcase is watched from one fixed place.
  focus(still = false) {
    const f = this.foe, C = this.cast;
    const ext = Math.max(f.top - Math.min(0, f.low), Math.min(f.half, f.size) * 1.5, (f.front + f.back) * 0.75);
    if (this.mode === "inspect") {
      const y = (C.fly || 0) + (f.top + Math.min(0, f.low)) / 2;
      return { at: [f.x, y, f.z], r: ext * 0.72 + 0.2 };
    }
    const g = (C.act === "burn" || C.act === "batter") && this.gate ? this.gate : this.guard;
    const follow = f.shown && !still, at = follow ? f : this.road.at(this.stopD), fx = at.x, fz = at.z;
    const w = this.beat === "enter" && !still ? 0.25 : 0.42;
    const span = Math.hypot(g.x - fx, g.z - fz);
    return { at: [lerp(fx, g.x, w), (C.fly ? 1.0 : f.top * 0.5) + 0.1, lerp(fz, g.z, w)], r: clamp(Math.max(ext * 0.75, Math.min(span, 3) * 0.55) + 0.6, 1.55, 3.1) + (still ? 0.6 : 0) };
  }
}

// A smooth curve through points, walked by distance.
function sweep(P) {
  const out = [], marks = [0], N = 12;
  let d = 0;
  const cr = (a, b, c, e, t) => 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - e) * t * t + (3 * b - a - 3 * c + e) * t * t * t);
  out.push({ p: P[0], d: 0 });
  for (let i = 0; i < P.length - 1; i++) {
    const a = P[Math.max(0, i - 1)], b = P[i], c = P[i + 1], e = P[Math.min(P.length - 1, i + 2)];
    for (let k = 1; k <= N; k++) {
      const p = [0, 1, 2].map((j) => cr(a[j], b[j], c[j], e[j], k / N)), q = out[out.length - 1].p;
      d += Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
      out.push({ p, d });
    }
    marks.push(d);
  }
  return {
    marks: marks.map((m) => m / d),
    at(u) {
      const s = clamp(u, 0, 1) * d;
      let i = 1;
      while (i < out.length - 1 && out[i].d < s) i++;
      const A = out[i - 1], B = out[i];
      return mid3(A.p, B.p, (s - A.d) / (B.d - A.d || 1));
    },
  };
}

const mid3 = (a, b, t) => [lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t)];
export function shotAt(s, t = s.t) {
  const u = clamp(t, 0, 1);
  return [lerp(s.from[0], s.to[0], u), lerp(s.from[1], s.to[1], u) + Math.sin(u * Math.PI) * s.arc, lerp(s.from[2], s.to[2], u)];
}
