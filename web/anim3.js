// How the 3D creatures move on the battlefield: which clip each one plays,
// where it faces, and how it is laid into the painted scene.
import { Actor, PITCH, pointAt, turnTo } from "./foes3.js";
import { FOE, FLAG, ABILITY } from "./wire3.js";

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const CP = Math.cos(PITCH), SP = Math.sin(PITCH);
// The painted ground is foreshortened to about 0.72 of its depth.
const DEPTH = 1 / 0.72;
const CAST_CLIP = { [ABILITY.ROAR]: "roar", [ABILITY.RAGE]: "roar", [ABILITY.BREATH]: "breath" };
const CAST_LEN = { [ABILITY.ROAR]: 1.2, [ABILITY.RAGE]: 1.2, [ABILITY.BREATH]: 1.1 };
export const WINDUP = { [ABILITY.HEAL]: 0.6, [ABILITY.RAISE]: 0.9, [ABILITY.RAM]: 1.0, [ABILITY.ROAR]: 1.6, [ABILITY.BREATH]: 1.6, [ABILITY.RAGE]: 1.6 };

// Heading for a direction on the painted ground.
const heading = (dx, dy) => Math.atan2(dx, dy * DEPTH);

export function rig(a, model) {
  a.model = model;
  a.actor = new Actor(model);
  a.yaw = a.yawGoal = Math.PI / 2;
  a.gait = Math.random();
  a.blow = -1; // seconds since an attack began, -1 when none
  a.scale3 = (a.art.size || a.art.h) / model.height;
  a.actor.show("walk", a.gait, 0);
  a.moved = 0;
  return a;
}

// Core pixels per model unit.
const sizeOf = (a) => a.scale3 * (a.grow || 1);

export function face(a, dx, dy, snap) {
  if (Math.abs(dx) + Math.abs(dy) < 1e-4) return;
  a.yawGoal = heading(dx, dy);
  if (snap) a.yaw = a.yawGoal;
}

// An attack winds up; its blow lands `lead` seconds from now.
export function windUp(a, lead) {
  const c = a.actor.info("attack"), hit = (c.hit ?? 0.42) * c.dur;
  a.blowRate = clamp(hit / lead, 0.8, 1.6);
  a.blow = Math.max(0, hit - lead * a.blowRate);
  a.waited = 0;
  a.landed = false;
  a.actor.show("attack", a.blow / c.dur, 0.08, true);
}
export function strike(a) {
  const c = a.actor.info("attack"), hit = (c.hit ?? 0.42) * c.dur;
  if (a.blow < 0 || a.landed) { a.blowRate = 1; a.actor.show("attack", hit / c.dur, 0.05, true); }
  a.blow = hit; a.landed = true;
}

function locomotion(a, dt) {
  const A = a.actor, w = A.info("walk");
  if (a.art.fly || !w.stride) {
    a.gait = (a.gait + dt / w.dur) % 1;
    if (a.art.fly || a.moving > 0.5) A.show("walk", a.gait, 0.2); else A.play("idle", dt, 1, 0.25);
    return;
  }
  if (a.moving > 0.5 || a.moved > 0) {
    // feet keep pace with the ground, within a believable cadence
    if (dt > 0) {
      const natural = 1 / w.dur, paced = a.moved / (w.stride * sizeOf(a)) / dt;
      a.pace = a.pace === undefined ? natural : a.pace + (Math.min(paced, natural * 3) - a.pace) * Math.min(1, dt * 5);
      a.gait = (a.gait + clamp(a.pace, natural * 0.6, natural * 1.7) * dt) % 1;
    }
    A.show("walk", a.gait, 0.18);
  } else A.play("idle", dt, 1, 0.22);
  a.moved = 0;
}

// Advances the pose of a living creature by dt seconds of battle time.
export function drive(a, dt) {
  const A = a.actor;
  const before = a.yaw;
  a.yaw = turnTo(a.yaw, a.yawGoal, Math.min(1, dt * (a.art.boss ? 3.5 : a.art.move === "roll" ? 5 : 9)));
  if (dt > 0) a.bank = (a.bank || 0) + (clamp(((a.yaw - before) / dt) * -0.12, -0.45, 0.45) - (a.bank || 0)) * Math.min(1, dt * 4);
  a.face = Math.sin(a.yaw) >= 0 ? 1 : -1;
  if (a.flags & FLAG.FROZEN) { a.moved = 0; return; }
  A.step(dt);
  if (a.flags & FLAG.STUN) { a.moved = 0; a.blow = -1; A.play("idle", dt * 0.3, 1, 0.1); return; }

  if (!a.ally) {
    const st = a.state;
    if (st === FOE.WINDUP || st === FOE.CAST) {
      a.blow = -1; a.moved = 0;
      const name = A.has(CAST_CLIP[a.ability]) ? CAST_CLIP[a.ability] : A.has("cast") ? "cast" : "attack";
      const c = A.info(name), hit = c.hit ?? 0.5;
      // the simulation's timer steps; run a clock of our own beside it
      if (a.castState !== st) { a.castState = st; a.castT = 0; }
      a.castT += dt;
      const len = st === FOE.WINDUP ? WINDUP[a.ability] || 1 : CAST_LEN[a.ability] || 0.6;
      const seen = len - a.timer;
      if (Math.abs(seen - a.castT) > 0.1) a.castT = seen;
      const u = clamp(a.castT / len, 0, 1);
      A.show(name, st === FOE.WINDUP ? u * hit : hit + u * (1 - hit), 0.15);
      return;
    }
    a.castState = 0;
    if (st === FOE.BONES) {
      a.blow = -1;
      const c = A.info("death");
      a.bonesT = (a.bonesT || 0) + dt * 1.6;
      A.show("death", Math.min(1, a.bonesT / c.dur), 0.06);
      return;
    }
    if (st === FOE.RISE) {
      a.riseT = a.wasRise ? a.riseT + dt : 0.8 - a.timer; a.wasRise = true;
      const u = clamp(a.riseT / 0.8, 0, 1);
      if (A.has("rise")) A.show("rise", u, 0.08);
      else if (!a.art.fly) A.show("death", 1 - u, 0.08);
      a.bonesT = 0;
      if (!a.art.fly || A.has("rise")) return;
    } else { a.wasRise = false; a.bonesT = 0; }
  }
  if (a.blow >= 0) {
    const c = A.info("attack"), hit = (c.hit ?? 0.42) * c.dur;
    a.blow += dt * (a.landed ? 1.15 : a.blowRate || 1);
    // hold just short of the blow until the simulation lands it
    if (!a.landed && a.blow > hit * 0.92) { a.blow = hit * 0.92; if ((a.waited += dt) > 0.3) a.landed = true; }
    if (a.blow < c.dur && !(a.landed && a.moving > 0.6 && a.blow > hit + 0.15)) { A.show("attack", a.blow / c.dur); a.moved = 0; return; }
    a.blow = -1;
  }
  locomotion(a, dt);
}

// Starts the fall of a creature that died. Returns how long it lasts.
export function perish(c) {
  c.actor = c.actor.copy();
  c.actor.flinch = -1;
  const d = c.actor.info("death");
  if (c.actor.clip !== "death") c.actor.show("death", 0, 0.08);
  c.fallLen = d.dur; c.landAt = (d.land ?? 0.6) * d.dur;
  c.linger = c.art.boss ? 1.2 : c.ally ? 0.3 : 0.55;
  c.melt = c.art.boss ? 1.4 : c.art.melt ? 0.9 : 0.6;
  if (c.art.melt) { c.linger = -d.dur * 0.45; }
  return d.dur + c.linger + c.melt;
}
export function driveCorpse(c, dt) {
  c.actor.step(dt);
  c.actor.show("death", Math.min(1, Math.max(c.actor.u, c.die / c.fallLen)));
}
export const meltOf = (c) => clamp((c.die - c.fallLen - c.linger) / c.melt, 0, 1);

// Height above the ground at which the model's origin is drawn.
function liftOf(a) {
  if (!a.art.fly) return 0;
  if (a.die === undefined) return a.art.fly;
  const u = clamp(a.die / Math.max(0.2, a.landAt), 0, 1);
  return a.art.fly * (1 - u * u);
}

// Offset on screen, in core pixels, of a named point of the model.
export function spot(a, name) {
  const [x, y, z] = pointAt(a.model, name, a.actor.row), k = sizeOf(a);
  const c = Math.cos(a.yaw), s = Math.sin(a.yaw);
  const X = x * c + z * s, Z = -x * s + z * c;
  return { x: X * k, h: (y * CP - Z * SP) * k + liftOf(a) };
}

// Queues the creature for this frame's sheet.
export function enlist(B, a, dis = 0) {
  const m = a.model, k = sizeOf(a), z = B._z;
  const X = B.sx(a.x), Y = B.sy(a.y, liftOf(a));
  const A = a.actor, wide = !CALM[A.clip] || (A.fade < 1 && !!a.wasWide);
  a.wasWide = wide;
  const R = Math.max(m.wideBoxes[4].w, m.wideBoxes[4].h) * k * z;
  a.cell = null;
  if (X < -R || Y < -R || X > B.W + R || Y > B.H + R) return;
  const o = Object.assign({ yaw: a.yaw, pitch: PITCH, wide, dis, who: a, roll: a.art.fly && a.die === undefined ? a.bank || 0 : a.sway || 0 }, A.pose());
  if (B.crowd.share && !a.art.boss && !a.elite && !dis && !(a.flags & FLAG.FROZEN)) {
    const c = A.info();
    if (c.loop) {
      const file = (a.file ??= Math.floor(Math.random() * 3)), rate = (a.march || 1) / c.dur;
      o.same = [A.clip, file, B.crowd.clock * (A.clip === "walk" ? rate : 1 / c.dur) + file / 3];
    } else {
      const q = Math.round(clamp(A.u, 0, 1) * 14);
      o.same = [A.clip, q, q / 14];
    }
  }
  a.cell = B.crowd.add(m, k * z * B.dpr, o);
  a.cell.X = X; a.cell.Y = Y; a.cell.k2 = k * z;
}
const CALM = { walk: 1, idle: 1, hit: 1 };

export function drawCreature(B, a, st) {
  const c = a.cell; if (!c) return;
  const F = c.src.F, k = c.k2, l = c.X + F.x0 * k, r = c.X + F.x1 * k, t = c.Y - F.y1 * k, b = c.Y - F.y0 * k;
  const s = c.src;
  B.batch.quad(l, t, r, t, r, b, l, b, s.u0 + 2, s.v0, s.u1 + 2, s.v1, st);
}

// The silhouette sheared onto the ground toward the lower right.
export function shadeCreature(B, a, st) {
  const c = a.cell; if (!c) return;
  const F = c.src.F, k = c.k2, X = c.X, Y = c.Y;
  const up = F.y1 * k, dn = Math.min(0, F.y0) * k;
  const P = (x, h) => { const u = Math.max(0, h); return [X + x + u * 0.62, Y + u * 0.2 * B._k - u * 0.12 - Math.min(0, h) * 0.5]; };
  const p0 = P(F.x0 * k, up), p1 = P(F.x1 * k, up), p2 = P(F.x1 * k, dn), p3 = P(F.x0 * k, dn);
  const s = c.src;
  B.batch.quad(p0[0], p0[1], p1[0], p1[1], p2[0], p2[1], p3[0], p3[1], s.u0 + 2, s.v0, s.u1 + 2, s.v1, st);
}
