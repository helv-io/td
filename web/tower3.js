// How a 3D tower lives: it rises when built, idles, turns toward its target,
// winds up and looses, transforms when upgraded and comes down when sold.
// Shared by the battlefield and the compendium. No drawing here.
import { Actor, rowOf, posedPoint, turnTo } from "./foes3.js";

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const RAD = Math.PI / 180;
export const towerKey = (family, level) => `${family}-${level}`;

// Named points of one kind: muzzle, muzzle1, ...
export function pointsOf(m, kind) {
  const all = (m.kinds ||= {});
  if (!all[kind]) {
    all[kind] = [];
    for (let i = 0; ; i++) {
      const k = i ? kind + i : kind;
      if (!m.points[k]) break;
      all[kind].push({ name: k, size: m.sizes?.[k] ?? 1 });
    }
  }
  return all[kind];
}

// Cues for a shot whose clip names none: [cue, share of the windup] before
// the release and [cue, share of the recovery] after it.
const STOCK = {
  archer: [[["draw", 0.1]], []], catapult: [[["draw", 0.1]], [["slam", 0.03], ["crank", 0.45], ["load", 0.85]]],
  mage: [[["charge", 0.05]], []], ballista: [[["draw", 0.1]], [["crank", 0.4], ["load", 0.85]]],
  banner: [[], [["cheer", 0]]], barracks: [[], [["cheer", 0]]], alchemist: [[["bubble", 0.1]], []],
};
export const CUES = ["draw", "crank", "load", "fuse", "charge", "vent", "slam", "cheer", "drum", "bell", "coins", "bubble", "whoosh", "horn"];
// A cue may repeat within one shot as drum1, drum2.
export const cueKind = (name) => name.replace(/[_\d]+$/, "");

export class Keep {
  constructor(m) {
    this.m = m;
    this.actor = new Actor(m);
    this.actor.show("idle", Math.random(), 0);
    this.once = null;       // build, upgrade or sell
    this.shot = -1;         // seconds into the fire clip
    this.rate = 1; this.held = 0; this.loosed = true; this.weight = 0;
    this.aim = this.aimGoal = 0;
    this.tilt = this.tiltGoal = 0;
    this.out = { a: 0, b: 0, w: 0, hit: 0, hitRow: 0, aim: 0, tilt: 0 };
    const f = m.clips.fire;
    this.fireLen = f ? f.dur : 1; this.lead = f ? (f.hit ?? 0.3) * f.dur : 0.3;
    this.aims = !!m.turns;
    this.tilts = !!m.tilt?.length;
    const [lo, hi] = m.pitch || [-15, 30];
    this.lo = lo * RAD; this.hi = hi * RAD;
    this.muzzles = pointsOf(m, "muzzle");
    this.next = 0;
    this.onLoose = null;
    // moments of the shot that call for a sound or an effect
    let cues = Object.entries(f?.cues || {}).map(([name, u]) => ({ name: cueKind(name), t: u * this.fireLen }));
    const stock = STOCK[(m.key || "").split("-")[0]];
    if (!cues.length && stock && f) cues = [...stock[0].map(([name, u]) => ({ name, t: u * this.lead })), ...stock[1].map(([name, u]) => ({ name, t: this.lead + u * (this.fireLen - this.lead) }))];
    this.cues = cues.sort((a, b) => a.t - b.t);
    this.onCue = null;
  }

  advance(to) {
    if (this.onCue) for (const c of this.cues) if (c.t >= this.shot && c.t < to) this.onCue(c.name, this);
    this.shot = to;
  }
  // 0..1 through the windup, 0 otherwise
  get charge() { return this.shot >= 0 && !this.loosed ? clamp(this.shot / Math.max(0.01, this.lead), 0, 1) : 0; }

  // Plays build, upgrade or sell from the start.
  play(clip, rate = 1) {
    if (!this.m.clips[clip]) return 0;
    this.once = { clip, t: 0, rate, dur: this.m.clips[clip].dur };
    this.actor.show(clip, 0, clip === "sell" ? 0.08 : 0, true);
    this.shot = -1; this.weight = 0; this.onLoose = null;
    return this.once.dur / rate;
  }
  get busy() { return !!this.once; }
  get done() { return !!this.once && this.once.t >= this.once.dur; }

  // Turns toward a direction given in the tower's own frame (x, z as in
  // glTF space, rise in the same units).
  face(dx, dz, rise = 0, snap = false) {
    if (!this.aims) return;
    this.aimGoal = Math.atan2(dx, dz);
    if (this.tilts) this.tiltGoal = clamp(Math.atan2(rise, Math.hypot(dx, dz)), this.lo, this.hi);
    if (snap) { this.aim = this.aimGoal; this.tilt = this.tiltGoal; }
  }

  // How long before a shot the windup begins, given the gap between shots.
  leadFor(gap = 2) { return Math.min(this.lead, 0.6, gap * 0.45); }

  // A shot is due in `left` seconds: begin the windup so that it ends then.
  expect(left, gap = 2) {
    if (this.once || (this.shot >= 0 && !this.loosed)) return false;
    const lead = this.leadFor(gap);
    if (left > lead || left <= 0) return false;
    if (this.shot >= 0 && this.shot < this.lead + (this.fireLen - this.lead) * 0.4) return false;
    this.windRate = this.lead / lead;
    this.shot = 0; this.loosed = false; this.held = 0;
    this.advance(Math.max(0, this.lead - left * this.windRate));
    return true;
  }

  // The shot leaves now. `gap` is the time until the next may follow.
  loose(gap = 2) {
    if (this.once) { if (this.once.clip === "sell") return; this.settle(); }
    // of a windup that was skipped, only the last cue still sounds
    if (this.shot < 0 || this.loosed) { const c = this.cues.filter((c) => c.t < this.lead).pop(); if (c && this.onCue && gap > 0.4) this.onCue(c.name, this); this.shot = this.lead; }
    else this.advance(this.lead);
    this.loosed = true; this.onLoose = null;
    // the recovery makes way for the next windup
    const room = gap - this.leadFor(gap);
    this.rate = clamp((this.fireLen - this.lead) / Math.max(0.1, room), 1, 3.5);
    this.weight = Math.max(this.weight, 0.6);
  }

  // Winds up and looses by itself, calling `fn` as the shot leaves.
  // Returns the seconds until then.
  volley(fn, rate = 1) {
    if (this.once) this.settle();
    this.shot = 0; this.windRate = this.rate = rate; this.loosed = false; this.held = -1; this.onLoose = fn;
    return this.lead / rate;
  }

  settle() { this.once = null; this.actor.show("idle", Math.random(), 0.15); }

  // dt runs the body; sdt runs the fighting.
  step(dt, sdt = dt, turn = 9) {
    const A = this.actor;
    A.step(dt);
    if (this.once) {
      const o = this.once;
      o.t += dt * o.rate;
      A.show(o.clip, Math.min(1, o.t / o.dur));
      if (o.t >= o.dur && o.clip !== "sell") this.settle();
    } else {
      A.play("idle", dt, 1, 0.2);
      const k = 1 - Math.exp(-sdt * turn);
      this.aim = turnTo(this.aim, this.aimGoal, k);
      this.tilt += (this.tiltGoal - this.tilt) * k;
    }
    let want = 0;
    if (this.shot >= 0) {
      if (!this.loosed) {
        const to = this.shot + sdt * this.windRate;
        if (to >= this.lead) {
          if (this.held < 0) { this.advance(this.lead); this.loosed = true; const f = this.onLoose; this.onLoose = null; f?.(); }
          else { this.advance(Math.max(this.shot, this.lead * 0.97)); this.held += sdt; if (this.held > 0.35) this.shot = -1; }
        } else this.advance(to);
        want = this.shot >= 0 ? 1 : 0;
      } else {
        this.advance(this.shot + sdt * this.rate);
        want = this.shot < this.fireLen ? clamp((this.fireLen - this.shot) / 0.15, 0, 1) : 0;
        if (this.shot >= this.fireLen) this.shot = -1;
      }
    }
    this.weight = want > this.weight ? Math.min(want, this.weight + Math.max(sdt, 0.001) * 12) : this.shot < 0 ? Math.max(0, this.weight - dt * 6) : want;
    if (this.shot >= 0) this.row = rowOf(this.m, "fire", this.shot / this.fireLen);
  }

  pose() {
    const p = this.actor.pose(), o = this.out;
    o.a = p.a; o.b = p.b; o.w = p.w;
    o.hit = this.once ? 0 : this.weight; o.hitRow = this.row || 0;
    o.aim = this.aim; o.tilt = this.tilt;
    return o;
  }

  // A named point in model space.
  point(name) { return posedPoint(this.m, name, this.pose(), this.aim, this.tilt); }

  // The next muzzle in turn, where the shot leaves at the moment of release.
  muzzle(i = this.next++) {
    if (!this.muzzles.length) return [0, this.m.height * 0.7, 0];
    const { name } = this.muzzles[i % this.muzzles.length];
    const p = this.pose(), row = rowOf(this.m, "fire", this.lead / this.fireLen);
    return posedPoint(this.m, name, { a: p.a, b: p.b, w: p.w, hit: 1, hitRow: row }, this.aim, this.tilt);
  }
}
