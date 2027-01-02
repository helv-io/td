// Combat presentation for the battlefield: turns v3 simulation state and
// events into poses, projectiles and effects. Mixed into PaintedBoard.
import { TOWER_ART, AFFIX_ART, foeArt, SOLDIER_ART, TINTS } from "./art3.js";
import { ROSTER_FOES } from "./roster.js";
import { FOE, FLAG, ABILITY, EV } from "./wire3.js";
import { TINT, tint, tintOf } from "./gl2d.js";
import { WINDUP, rig, face, heading, windUp, strike, drive, perish, driveCorpse, meltOf, spot, stance } from "./anim3.js";
import { towerKey } from "./tower3.js";
import { DUST } from "./fx3.js";
import { CATAPULT, ALCHEMIST, BANNER, BARRACKS, makeKeep, dress, muzzleOf, aimAt, FIELD_SCALE } from "./volley3.js";

const { FROST, STORM, FIRE, VENOM, GOLD, HOLY } = TINTS;
const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;

const D_FIRE = 3, D_POISON = 4;
const HEAL = [0.5, 1.0, 0.45], NECRO = [0.75, 0.4, 1.0], RAGE = [1.0, 0.3, 0.15];
const girth = (a) => { const b = a.model.body, k = a.scale3; return clamp(Math.max(b[1][0] - b[0][0], b[1][2] - b[0][2]) * k * 0.95, a.art.h * 0.6, a.art.h * 1.5); };

export const battle = {
  resetBattle() {
    this.enemies = new Map();
    this.soldiers = new Map();
    this.corpses = [];
    this.towers = new Map();
    this.wrecks = [];
    this.extras = [];
    this.resetFx();
    this.zones = [];
    this.liveShots = [];
    this.shotById = new Map();
    this.floats = [];
    this.seenFloats = [];
    this.lastSeq = -1;
    this.ward = 0;
    this.selected = -1;
    this.rallying = false;
    this.aiming = null;
  },

  // The nearest point of any road to (x, y).
  roadNear(x, y) {
    let best = null, bd = Infinity;
    for (const R of this.lanes) for (const p of R) { const d = (p.x - x) ** 2 + (p.y - y) ** 2; if (d < bd) { bd = d; best = p; } }
    return best ? { x: best.x, y: best.y, d: Math.sqrt(bd), at: best } : { x, y: y + 1, d: 0 };
  },
  // Buildings turn a little toward their road; engines face it outright.
  keepYaw(kind, x, y) {
    const r = this.roadNear(x, y), h = heading(r.x - x, r.y - y);
    return kind === BARRACKS || kind === ALCHEMIST ? clamp(h, -1.1, 1.1) : clamp(h * 0.3, -0.5, 0.5);
  },
  raise(kind, tier, x, y, clip) {
    const key = towerKey(TOWER_ART[kind].key, tier), t = makeKeep(kind, tier, x, y, this.models[key], this.keepYaw(kind, x, y), FIELD_SCALE);
    const ready = () => {
      this.enlistKeep(t);
      const r = this.roadNear(x, y);
      aimAt(t, r.x, r.y, 20, true);
      if (clip && !this.reduced) t.keep.play(clip, clip === "build" ? 1.25 : 1.2);
      // the next levels are fetched while this one stands
      if (tier < 2) this.want(towerKey(t.art.key, tier + 1)); else if (tier === 2) for (const l of [3, 4]) this.want(towerKey(t.art.key, l));
    };
    if (t.keep) ready();
    else this.want(key).then((m) => { if (m) { dress(t, m); ready(); } });
    return t;
  },
  towerAt(x, y) { for (const t of this.towers.values()) if (Math.abs(t.x - x) < 1 && Math.abs(t.y - y) < 1) return t; return null; },

  unit(art, x, y) {
    return rig({ art, x, y, face: 1, ph: rand(0, 6), moving: 1, wind: 0, hp: 1, lag: 1, flash: 0, age: 0, d: 0, flags: 0 }, this.models[art.key]);
  },

  // ---------- simulation sync ----------
  sync(world, dt) {
    if (!this.S || !this.path.length) return;
    const k = this.k2c, c = 1 / this.def.scale;
    const simDt = this.paused ? 0 : dt * (this.speed || 1);
    this.simDt = simDt;
    this.ward = world.ward;

    for (const p of this.plots) p.used = false;
    const seenT = new Set();
    for (const t of world.towers) {
      seenT.add(t.id);
      const plot = this.plotByCell.get(t.col + t.row * 16);
      if (plot) plot.used = true;
      let a = this.towers.get(t.id);
      if (!a || a.kind !== t.kind || a.tier !== t.tier || a.plot !== plot) {
        const up = a && a.kind === t.kind && a.plot === plot && t.tier > a.tier;
        const was = a;
        a = Object.assign(this.raise(t.kind, t.tier, t.x * k, t.y * k, up ? "upgrade" : "build"), { id: t.id, plot });
        if (up && was.keep && a.keep) { a.keep.aim = a.keep.aimGoal = was.keep.aim; }
        this.towers.set(t.id, a);
        this.burstDust(a.x, a.y, 12, 26);
        if (up) this.burstSparkle(a.x, a.y, a.top, t.tier > 2 ? a.lv.col || GOLD : null);
        else this.after(0.2, () => this.burstDust(a.x, a.y, 8, 28));
      }
      if (t.rank > (a.rank ?? t.rank)) this.burstSparkle(a.x, a.y, a.top, GOLD);
      a.rank = t.rank;
      a.off = t.off; a.buff = t.buff; a.range = t.range * c;
      const rx = t.rx * k, ry = t.ry * k;
      if (a.kind === BARRACKS && a.rx !== undefined && Math.hypot(rx - a.rx, ry - a.ry) > 4) { a.rx = rx; a.ry = ry; this.cheer(a); }
      a.rx = rx; a.ry = ry;
      // learn how fast this tower's clock runs
      if (t.cd > (a.cd ?? 0) + 0.2) a.full = t.cd;
      else if (simDt > 0 && a.cd > t.cd && t.cd > 0) a.rate = lerp(a.rate || 1, clamp((a.cd - t.cd) / simDt, 0.5, 3), 0.1);
      if (a.full) a.gap = a.full / (a.rate || 1);
      a.cd = t.cd;
    }
    for (const [id, a] of this.towers) if (!seenT.has(id)) {
      this.towers.delete(id);
      this.burstDust(a.x, a.y, 10, 26);
      if (a.keep && !this.reduced) {
        a.keep.onCue = null; a.keep.play("sell", 1.15);
        this.wrecks.push(a);
        const land = (a.keep.m.clips.sell.land ?? 0.55) * a.keep.m.clips.sell.dur / 1.15;
        this.after(land, () => { this.burstDust(a.x, a.y, 14, 24); this.bits(6, "block", a.x, a.y, 14, 8); this.bits(4, "plank", a.x, a.y, 20, 14); });
      }
    }

    // events first, so deaths know their cause
    const evs = world.events;
    const newest = evs.length ? evs[evs.length - 1].seq : 0;
    if (this.lastSeq < 0 || newest < this.lastSeq) this.lastSeq = newest;
    const fresh = evs.filter((e) => e.seq > this.lastSeq);
    this.lastSeq = newest;
    const cause = new Map();
    for (const e of fresh) if (e.kind === EV.DEATH || e.kind === EV.LEAK) cause.set(e.v, e);

    const seenE = new Set();
    for (const e of world.enemies) {
      seenE.add(e.uid);
      let a = this.enemies.get(e.uid);
      const d = e.dist * c;
      if (!a) {
        let art = foeArt(e.kind);
        const elite = AFFIX_ART[e.affix] || null;
        const grow = elite?.champ ? Math.max(84 / art.h, 1.4) : elite && !art.boss ? elite.grow || 1.14 : 1;
        if (grow !== 1) art = { ...art, h: art.h * grow, size: (art.size || art.h) * grow };
        a = this.unit(art, e.x * k, e.y * k);
        a.elite = elite; a.affix = e.affix;
        a.track = this.lanes[e.lane] || this.path;
        if (elite) this.onCue?.(elite.champ ? "champ" : "elite", elite.champ ? e.kind : e.affix);
        Object.assign(a, { uid: e.uid, kind: e.kind, d, foe: ROSTER_FOES[e.kind],
          lane: art.boss || art.loot || art.h > 68 ? 0 : art.fly ? ((e.uid * 0.618) % 1 - 0.5) * 60 : [-13, 12, 0, 7, -7][e.uid % 5] * (art.h > 58 ? 0.6 : 1) });
        a.laneK = 1; a.fresh = true;
        const w = a.actor.info("walk");
        if (w.stride && a.foe && !art.fly) a.march = clamp((a.foe.speed * c * w.dur) / (w.stride * a.scale3), 0.6, 1.7);
        this.enemies.set(e.uid, a);
      }
      let x = (e.rx ?? e.x) * k, y = (e.ry ?? e.y) * k;
      a.gx = e.x * k; a.gy = e.y * k;
      const moved = Math.max(0, d - a.d);
      if (moved < 60) {
        a.moved += moved;
        if (simDt > 0 && moved > 0) a.vel = lerp(a.vel ?? moved / simDt, Math.min(200, moved / simDt), 0.2);
      }
      // read from state, since frames between simulation steps see no movement
      const walking = e.state === FOE.WALK && !(e.flags & (FLAG.FROZEN | FLAG.STUN));
      if (simDt > 0) a.moving += ((walking ? 1 : 0) - a.moving) * Math.min(1, simDt * 10);
      a.laneK += ((e.state === FOE.FIGHT ? 0 : 1) - a.laneK) * Math.min(1, dt * 6);
      if (!a.art.fly) {
        const R = a.track, p = this.along(d, R), q = this.along(d + 14, R), r = this.along(d - 14, R);
        let tx = q.x - r.x, ty = q.y - r.y; const n = Math.hypot(tx, ty) || 1; tx /= n; ty /= n;
        const spread = clamp(Math.min(d, R.len - d) / 80, 0, 1);
        // keep formation tight over bridges
        let narrow = 1;
        for (const br of this.land.bridges) if (Math.hypot(p.x - br.x, p.y - br.y) < br.len * 0.6) narrow = 0.35;
        a.narrow = lerp(a.narrow ?? narrow, narrow, 0.08);
        const off = a.lane * spread * a.narrow * a.laneK;
        x += -ty * off; y += tx * off;
        // look a little ahead so that turns begin before the bend
        const look = a.art.boss || a.art.move === "roll" ? 34 : 20, f1 = this.along(d + look, R), f0 = this.along(d - look * 0.5, R);
        face(a, f1.x - f0.x, f1.y - f0.y, a.fresh);
        a.left = R.len - d;
      } else {
        const end = this.path[this.path.length - 1];
        a.left = Math.hypot(end.x - x, end.y - y);
        if (this.sky.length > 1) { const f1 = this.along(d + 30, this.sky), f0 = this.along(d - 10, this.sky); face(a, f1.x - f0.x, f1.y - f0.y, a.fresh); }
        else face(a, end.x - x, end.y - y, a.fresh);
        y += a.lane * clamp(Math.min(d, a.left) / 120, 0, 1);
      }
      if (a.fresh) { a.face = Math.sin(a.yaw) >= 0 ? 1 : -1; a.fresh = false; }
      a.x = x; a.y = y; a.d = d;
      a.hp = clamp(e.hp / Math.max(1, e.max), 0, 1);
      if (e.flash > 0 && e.flash > (a.lastFlash || 0) && this.time - (a.hitAt || 0) > (a.art.boss ? 0.45 : 0.18)) {
        a.flash = 1; a.hitAt = this.time;
        if (this.time - (a.flinchAt || -9) > (a.art.boss ? 1.6 : a.art.h > 68 ? 0.9 : 0.55) && e.state !== FOE.WINDUP && e.state !== FOE.CAST) {
          a.flinchAt = this.time; a.actor.react(a.art.boss ? 0.6 : 1);
        }
      }
      a.lastFlash = e.flash;
      a.slow = e.slow;
      a.marked = e.marked;
      a.state = e.state; a.flags = e.flags; a.ability = e.ability; a.phase = e.phase; a.timer = e.timer;
      a.aim = this.towers.get(e.aim) || null;
      a.blocker = e.blocker;
      a.rage = e.phase >= 2;
      const wind = e.flags & FLAG.SWING ? 1 : 0;
      if (wind && !a.wind) windUp(a, 0.3);
      a.wind = wind;
    }
    for (const [id, a] of this.enemies) if (!seenE.has(id)) {
      const ev = cause.get(id);
      if (ev ? ev.kind === EV.DEATH : a.left > 30) this.kill(a, ev ? ev.x2 : 0);
      else if (!a.art.loot) this.breach(a);
      this.enemies.delete(id);
    }

    const seenS = new Set();
    for (const s of world.soldiers) {
      seenS.add(s.id);
      let a = this.soldiers.get(s.id);
      const x = s.x * k, y = s.y * k;
      if (!a || a.level !== s.level) {
        const fresh1 = !a;
        a = this.unit(SOLDIER_ART[s.level], x, y);
        a.level = s.level; a.ally = true; a.tx = x; a.ty = y; a.moving = 0;
        face(a, s.face, 0.35, true); a.actor.show("idle", Math.random(), 0);
        this.soldiers.set(s.id, a);
        if (fresh1 && this.time > 1) {
          this.puff(x, y, 6, { size: 14, col: DUST, life: 0.5 });
          const home = this.barracksOf(x, y, s.level);
          if (home && home.since > 2) this.cheer(home, home.age > 3);
        }
      }
      const moved = Math.hypot(x - a.tx, y - a.ty);
      if (moved > 80) { a.x = x; a.y = y; }
      else { a.moved += moved; if (moved > 0.3 && s.state === 1) face(a, x - a.tx, y - a.ty); }
      a.tx = x; a.ty = y;
      const f = Math.min(1, dt * 18);
      a.x += (x - a.x) * f; a.y += (y - a.y) * f;
      a.moving += ((s.state === 1 ? 1 : 0) - a.moving) * Math.min(1, dt * 12);
      if (s.state !== 1) {
        let foe = null;
        for (const e of this.enemies.values()) if (e.state === FOE.FIGHT && e.blocker === s.id) { foe = e; break; }
        if (foe) face(a, foe.x - x, foe.y - y); else if (Math.sin(a.yawGoal) * s.face < 0.3) face(a, s.face, 0.35);
      }
      if (s.swing && !a.wind) windUp(a, 0.25);
      a.wind = s.swing ? 1 : 0; a.state = s.state;
      if (s.hp < a.hp - 0.01) { a.flash = 0.8; a.actor.react(0.8); }
      a.hp = s.hp;
    }
    this.fallen = [];
    for (const [id, s] of this.soldiers) if (!seenS.has(id)) { this.fallen.push(s); this.soldiers.delete(id); }

    for (const a of this.enemies.values()) {
      const b = a.state === FOE.FIGHT ? this.soldiers.get(a.blocker) : null;
      if (b) face(a, b.x - a.x, b.y - a.y);
      if (a.aim && (a.state === FOE.WINDUP || a.state === FOE.CAST)) face(a, a.aim.x - a.x, a.aim.y - a.y);
    }

    for (const e of fresh) this.onEvent(e, c);
    if (simDt > 0) for (const t of this.towers.values()) this.track(t, simDt);

    // shots
    const next = [], byId = new Map();
    for (const s of world.shots) {
      let m = this.shotById.get(s.uid);
      const sx = s.sx * k, sy = s.sy * k, tx = s.tx * k, ty = s.ty * k;
      if (!m) {
        const tw = s.shard ? null : this.towerAt(sx, sy);
        const lob = s.kind === CATAPULT || s.kind === ALCHEMIST;
        const foe = lob ? null : this.nearest(this.enemies, tx, ty);
        m = this.launch(tw, { uid: s.uid, kind: s.kind, level: s.level, sx, sy, tx, ty, t: s.t, dur: s.dur, air: s.air, freeze: s.freeze, shard: s.shard, mark: s.mark,
          h1: s.air ? foe?.art.fly || 62 : lob ? 6 : foe ? clamp(foe.art.h * 0.5, 14, 50) : 20 });
        m.foe = foe;
      }
      // follow the foe where it is drawn
      const foe = m.foe && this.enemies.get(m.foe.uid) === m.foe ? m.foe : null;
      m.tx = foe ? tx + foe.x - foe.gx : tx; m.ty = foe ? ty + foe.y - foe.gy : ty;
      // carry shots smoothly between simulation steps
      m.t = s.t === m.raw ? Math.min(s.t + 0.05 / s.dur, m.t + simDt / s.dur) : s.t;
      m.raw = s.t; m.dur = s.dur;
      next.push(m); byId.set(s.uid, m);
    }
    this.liveShots = next; this.shotById = byId;

    this.zones = world.zones.map((z) => ({ id: z.id, kind: z.kind, x: z.x * k, y: z.y * k, r: z.r * c, t: z.t, life: z.life }));

    // floating numbers: only gold and heavy hits, to keep the field clean
    const fl = [];
    for (const f of world.floats) {
      const old = this.seenFloats.find((o) => !o.taken && o.kind === f.kind && o.value === f.value && Math.abs(o.x - f.x) < 0.01 && f.life <= o.life);
      if (old) { old.taken = true; old.life = f.life; fl.push(old); continue; }
      fl.push({ kind: f.kind, value: f.value, x: f.x, life: f.life });
      const gold = f.kind === 1;
      const x = f.x * k, y = f.y * k;
      const crowded = this.floats.some((o) => o.age < (gold ? 0.45 : 0.7) && Math.abs(o.x - x) < 70 && Math.abs(o.y - y) < 64);
      if (crowded) continue;
      if (this.floats.length < (gold ? 5 : 3)) {
        let h = 50;
        for (const e of this.enemies.values()) if (Math.abs(e.x - x) < 24 && Math.abs(e.y - y) < 24) h = Math.max(h, e.art.fly ? e.art.fly + e.art.h * 0.6 : e.art.h);
        this.floats.push({ x: x + rand(-8, 8), y, h: h + 24, text: (gold ? "+" : "") + f.value, gold, age: 0 });
      }
    }
    for (const o of fl) o.taken = false;
    this.seenFloats = fl;
  },

  nearest(map, x, y, test) {
    let best = null, bd = 30;
    for (const a of map.values()) {
      if (test && !test(a)) continue;
      const d = Math.hypot((a.gx ?? a.tx) - x, (a.gy ?? a.ty) - y);
      if (d < bd) { bd = d; best = a; }
    }
    return best;
  },

  onEvent(e, c) {
    const x = e.x * c, y = e.y * c, x2 = e.x2 * c, y2 = e.y2 * c;
    const kind = (e.arg / 5) | 0, level = e.arg % 5;
    switch (e.kind) {
      case EV.FIRE: {
        const t = this.towers.get(e.v);
        if (!t) break;
        const a = this.nearest(this.enemies, x2, y2);
        if (a) t.mark = a;
        this.loose(t, x2, y2, a ? a.art.fly || a.art.h * 0.5 : 20);
        break;
      }
      case EV.HIT: {
        const a = this.nearest(this.enemies, x, y);
        const h = e.v < 0 ? a?.art.fly || 62 : (a?.art.h || 44) * 0.5;
        this.impact(kind, level, a ? a.x : x, a ? a.y : y, h, a, { x: x2, y: y2 });
        break;
      }
      case EV.BLOCK: {
        const a = this.nearest(this.enemies, x, y);
        if (a) { a.flash = 0; a.actor.react(1); }
        const bx = (a ? a.x + Math.sin(a.yaw) * 14 : x), by = a ? a.y + Math.cos(a.yaw) * 14 : y;
        this.burst(bx, by, 28, [1, 0.95, 0.75], 30, 0.16);
        for (let i = 0; i < 5; i++) this.spark(bx, by, 28, [1, 0.9, 0.6], 90, 5);
        if (!a || this.time - (a.blockIcon || 0) > 1.2) { if (a) a.blockIcon = this.time; this.icon("p-guard", bx, by, 62, 15); }
        break;
      }
      case EV.BLAST:
        if (kind === CATAPULT && e.v < 40) {
          // a scattered stone
          if (level === 4) this.explode(x, y, 0.5);
          else { this.ring(x, y, DUST, e.v * c * 2, 0.3, 0.5); for (let i = 0; i < 4; i++) this.puff(x, y, 6, { size: 14, col: DUST, life: 0.6, sp: 50 }); for (let i = 0; i < 3; i++) this.debris("fx-rock", x, y, 8, 7); }
          break;
        }
        this.blast(kind, level, x, y, e.v * c); break;
      case EV.PERK: this.perkFx(e, x, y, x2, y2, c); break;
      case EV.FREEZE:
        this.blast(kind, level, x, y, e.v * c);
        this.add({ s: "fx-flake", x, y, h: 26, life: 0.5, size: 40, grow: 1.8, col: FROST, add: 1, a: 0.7, vr: 1.5 });
        this.decal("fx-sigil", x, y, e.v * c * 2.2, FROST, 1.0, 0.45);
        for (let i = 0; i < 5; i++) {
          const ang = (i / 5) * 6.28 + rand(0, 1), r = e.v * c * rand(0.4, 0.9);
          this.stick("spike", x + Math.cos(ang) * r, y + Math.sin(ang) * r, 0, rand(28, 44), 1.4, { delay: i * 0.03 });
        }
        break;
      case EV.ZAP: {
        let fx = e.arg ? this.zx ?? x : x, fy = e.arg ? this.zy ?? y : y, fh = this.zapH || 22;
        if (e.arg === 0) {
          const t = this.towerAt(x, y);
          if (t) { const m = muzzleOf(t, 0); fx = m.x; fy = m.y; fh = m.h; }
        }
        const th = e.v ? 66 : 22;
        this.zapH = th;
        const v = this.nearest(this.enemies, x2, y2), ex = v ? v.x : x2, ey = v ? v.y : y2;
        this.zap(fx, fy, fh, ex, ey, th, { w: e.arg ? 0.8 : 1.3, life: e.arg ? 0.32 : 0.4 });
        if (!e.arg) { this.zap(fx, fy, fh, ex, ey, th, { w: 0.6, life: 0.25, col: [0.6, 0.8, 1] }); this.wave(ex, ey, STORM, 50, 0.35, 18); this.decal("fx-cracks", ex, ey, 80, STORM, 0.6, 0.8); }
        this.zx = ex; this.zy = ey;
        this.burst(ex, ey, th, STORM, e.arg ? 26 : 40, 0.18);
        if (!e.arg) this.glow(ex, ey, th, STORM, 60, 0.25, 0.6);
        this.sparks(e.arg ? 3 : 8, ex, ey, th, STORM, 110, 6);
        if (e.arg === 0) this.light(ex, ey, 150, 0.8, [1, 0.85, 0.5], 0.35);
        break;
      }
      case EV.MELEE: {
        const s = this.nearest(this.soldiers, x, y);
        if (s) strike(s);
        const dir = heading(x2 - x, y2 - y), mx = lerp(x, x2, 0.6), my = lerp(y, y2, 0.6);
        const home = this.barracksOf(x, y, e.arg);
        if (home && home.since > 5) this.cheer(home, !this.mayHail());
        const col = e.arg === 3 ? HOLY : e.arg === 4 ? [1, 0.6, 0.35] : [1, 1, 1];
        this.slash(mx, my, 22, dir, e.arg === 4 ? 44 : 30, col);
        if (e.arg === 4) { this.ring(x2, y2, [1, 0.6, 0.3], e.v * c * 2.2, 0.3, 0.5); this.slash(x, y, 20, dir + 2.5, 50, col); }
        if (e.arg === 3 && Math.random() < 0.4) this.pillar(x2, y2, HOLY, 40, 0.35);
        for (let i = 0; i < 3; i++) this.spark(mx, my, 22, col, 70, 5);
        break;
      }
      case EV.CLAW: {
        const a = this.nearest(this.enemies, x, y, (a) => a.kind === e.arg);
        if (a) strike(a);
        const big = a && a.art.h > 68;
        this.slash(lerp(x, x2, 0.65), lerp(y, y2, 0.65), 22, heading(x2 - x, y2 - y), big ? 54 : 28, [1, 0.45, 0.35]);
        if (big) { this.ring(x2, y2, DUST, 80, 0.35, 0.5); for (let i = 0; i < 4; i++) this.puff(x2, y2, 4, { size: 14, col: DUST, life: 0.6, sp: 50 }); }
        break;
      }
      case EV.HEAL: {
        const r = e.v * c;
        this.ring(x, y, HEAL, r * 1.8, 0.7, 0.35);
        this.decal("fx-sigil", x, y, 90, HEAL, 0.9, 0.5);
        this.glow(x, y, 40, HEAL, 70, 0.4, 0.7);
        for (const a of this.enemies.values()) if (Math.hypot(a.x - x, a.y - y) < r && a.kind !== 4 && a.hp < 1) {
          a.mended = 0.5;
          this.icon("p-heal", a.x, a.y, a.art.fly ? a.art.fly + a.art.h * 0.4 : a.art.h * 0.8, 13);
        }
        break;
      }
      case EV.RAISE:
        this.decal("fx-sigil", x, y, 150, NECRO, 1.3, 0.8);
        this.ring(x, y, NECRO, e.v * c * 2, 0.7, 0.6);
        this.glow(x, y, 50, NECRO, 110, 0.5);
        this.pillar(x, y, NECRO, 70, 0.7);
        break;
      case EV.RISE:
      case EV.COLLAPSE:
        for (let i = 0; i < 5; i++) this.debris("p-bone", x, y, 16, 8);
        this.puff(x, y, 6, { size: 20, col: DUST, life: 0.6 });
        if (e.kind === EV.RISE) { this.glow(x, y, 20, NECRO, 60, 0.5); this.ring(x, y, NECRO, 60, 0.5); }
        break;
      case EV.RAM: {
        this.burst(x2, y2, 30, [1, 0.85, 0.6], 90, 0.3);
        this.ring(x2, y2, DUST, 150, 0.5, 0.7);
        this.burstDust(x2, y2, 12);
        for (let i = 0; i < 8; i++) this.debris(i % 2 ? "p-plank" : "fx-rock", x2, y2, 30, 9);
        const t = this.towers.get(e.v); if (t) t.jolt = 1;
        break;
      }
      case EV.ROAR:
      case EV.RAGE: {
        const col = e.kind === EV.RAGE ? RAGE : [1, 0.65, 0.3];
        for (let i = 0; i < 3; i++) this.decals.push({ s: "fx-ring", x, y, size: 220 + i * 150, from: 0.15, life: 0.7 + i * 0.2, age: 0, col, add: 0.8, a: 0.5 });
        this.glow(x, y, 80, col, 220, 0.6, 0.45);
        this.light(x, y, 300, 1.3, col, 1.0, 60); this.wave(x, y, col, 240, 0.8, 50);
        for (let i = 0; i < 30; i++) this.spark(x, y, 60, col, 220, 10, rand(0.5, 1.1));
        this.burstDust(x, y, 16);
        if (e.kind === EV.RAGE) this.pillar(x, y, RAGE, 170, 1.1);
        break;
      }
      case EV.BREATH: {
        const a = this.nearest(this.enemies, x, y, (a) => a.art.boss);
        const b = { type: "breath", x, y, h: 70, x2, y2, h2: 34, age: 0, life: 1.15, emit: 0 };
        if (a) {
          face(a, x2 - a.x, y2 - a.y, true); drive(a, 0);
          b.follow = (b) => { if (this.enemies.get(a.uid) !== a) return; const p = spot(a, "mouth"); b.x = a.x + p.x; b.y = a.y + p.y; b.h = p.h; };
          b.follow(b);
        }
        this.beams.push(b);
        this.light(lerp(x, x2, 0.6), lerp(y, y2, 0.6), 220, 1.0, [1, 0.5, 0.15], 1.2);
        const t = this.towers.get(e.v); if (t) t.jolt = 1;
        break;
      }
      case EV.INTERRUPT:
        this.nearest(this.enemies, x, y)?.actor.react(1);
        this.burst(x, y, 60, [0.8, 0.9, 1], 140, 0.4);
        this.ring(x, y, [0.8, 0.9, 1], 220, 0.5, 0.8);
        this.onBoss?.();
        break;
      case EV.FALLEN: {
        const a = this.unit(SOLDIER_ART[e.arg], x, y);
        a.ally = true;
        const was = this.fallen?.find((s) => Math.hypot(s.x - x, s.y - y) < 20);
        if (was) { a.actor = was.actor; a.yaw = a.yawGoal = was.yaw; } else face(a, e.x2 < 0 ? -1 : 1, 0.3, true);
        this.lay(a, 0);
        for (let i = 0; i < 5; i++) this.puff(x, y, 8, { size: 14, col: DUST, life: 0.6, sp: 30 });
        break;
      }
      case EV.MEND:
        if (this.time - (this.mendAt || 0) < 1.5) break;
        this.mendAt = this.time;
        this.ring(x, y, HOLY, e.v * c * 1.3, 0.7, 0.4);
        this.pillar(x, y, HOLY, 50, 0.6);
        for (const s of this.soldiers.values()) if (Math.hypot(s.x - x, s.y - y) < e.v * c) s.mended = 0.5;
        break;
      case EV.COIN:
        { const t = this.towerAt(x, y); if (t) this.cheer(t); }
        this.burstSparkle(x, y, 60, GOLD);
        for (let i = 0; i < 6; i++) this.debris("p-coins", x, y, 40, 12);
        break;
      case EV.WARD:
        for (const t of this.towers.values()) { this.pillar(t.x, t.y, HOLY, 90, 0.8); this.ring(t.x, t.y, HOLY, 120, 0.6); }
        break;
      default: this.onFieldEvent(e, x, y);
    }
  },

  // Effects of the armory's upgrades.
  perkFx(e, x, y, x2, y2, c) {
    const MARK = [1, 0.3, 0.25];
    switch (e.arg) {
      case 0: {
        const h = e.x2 > 0 ? 70 : 34;
        this.add({ s: "fx-ring", x, y, h, life: 0.35, size: 60, grow: 0.4, col: MARK, add: 1 });
        break;
      }
      case 1: {
        const h = e.x2 > 0 ? 70 : 30;
        this.slash(x, y, h, 1, 70, MARK); this.slash(x, y, h, -1.5, 60, [1, 0.8, 0.6]);
        this.burst(x, y, h, MARK, 70, 0.25);
        break;
      }
      case 2: {
        const h = e.v % 2 ? 66 : 24, h2 = e.v >= 2 ? 66 : 24;
        this.beams.push({ type: "lance", x, y, h, x2, y2, h2, age: 0, life: 0.22 });
        this.burst(x2, y2, h2, [1, 0.8, 0.5], 34, 0.15);
        for (let i = 0; i < 4; i++) this.spark(x2, y2, h2, [1, 0.8, 0.5], 90, 5);
        break;
      }
      case 3:
        if (this.time - (this.wildAt || 0) < 0.08) break;
        this.wildAt = this.time;
        this.explode(x, y, 0.8);
        this.ring(x, y, FIRE, e.v * c * 2, 0.35, 0.7);
        break;
      case 4:
        // the player's own meteor is already playing
        if (!this.doom && this.time - (this.meteorAt ?? -9) > 1) { this.meteor(e.x / 64, e.y / 64); this.impactMeteor(); }
        break;
      case 5:
        this.ring(x, y, GOLD, 140, 0.5, 0.8);
        this.glow(x, y, 40, GOLD, 110, 0.4);
        break;
    }
  },

  lay(a, dtype) {
    const c = { ...a, die: 0, cause: dtype, flash: 0, flags: 0, o: null };
    c.span = perish(c);
    this.flingBody(c);
    // a massacre should not bury the road
    const cap = this.quality === "low" ? 14 : this.quality === "medium" ? 24 : 36;
    if (this.corpses.length >= cap) { const o = this.corpses.find((o) => !o.art.boss && !o.hurry); if (o) { o.hurry = true; o.span = Math.min(o.span, o.die + 0.3); o.linger = o.die - o.fallLen; o.melt = 0.3; } }
    this.corpses.push(c);
    return c;
  },

  // A creature that reached the gate lands one blow on it and is gone.
  breach(a) {
    const c = { ...a, die: 0, gone: true, o: null, flags: 0, actor: a.actor.copy() };
    c.actor.flinch = -1;
    const k = c.actor.info("attack");
    c.from = Math.max(0, (k.hit ?? 0.42) - 0.3);
    c.span = Math.min(0.9, (1 - c.from) * k.dur + 0.1);
    c.actor.show("attack", c.from, 0.08, true);
    this.corpses.push(c);
  },

  kill(a, dtype) {
    this.lay(a, dtype);
    if (a.art.loot) {
      this.burstDust(a.x, a.y, 12);
      for (let i = 0; i < 8; i++) this.debris("p-plank", a.x, a.y, 30, 11);
      return;
    }
    if (a.elite) { this.ring(a.x, a.y, a.elite.col, 110, 0.5, 0.8); this.glow(a.x, a.y, 30, a.elite.col, 90, 0.4); }
    const m = a.art.move;
    for (let i = 0; i < (a.art.boss ? 30 : 4); i++) this.spark(a.x, a.y, a.art.fly || a.art.h * 0.5, [1, 0.82, 0.3], 70, 7);
    if (a.art.bones) for (let i = 0; i < 4; i++) this.debris("p-bone", a.x, a.y, 20, 8);
    if (a.art.metal) for (let i = 0; i < 8; i++) this.spark(a.x, a.y, 30, [0.9, 0.95, 1], 110, 6);
    if (a.art.melt) {
      this.glow(a.x, a.y, 30, NECRO, 120, 0.6);
      this.add({ s: "fx-swirl", x: a.x, y: a.y, h: 30, life: 0.7, size: 70, grow: 0.2, col: NECRO, add: 1, vr: 6 });
      this.icon("p-skull", a.x, a.y, 50, 20);
    }
    if (m === "roll") {
      this.explode(a.x, a.y, 1.3);
      for (let i = 0; i < 12; i++) this.debris("p-plank", a.x, a.y, 30, 12);
    }
    if (dtype === D_FIRE) for (let i = 0; i < 6; i++) this.ember(a.x, a.y, 20);
    if (a.art.boss) {
      this.pillar(a.x, a.y, GOLD, 220, 1.6);
      this.ring(a.x, a.y, GOLD, 420, 1.0, 0.8);
      for (let i = 0; i < 10; i++) this.debris("p-coins", a.x, a.y, 50, 16);
    }
  },

  // The body meets the ground.
  thud(c) {
    const big = c.art.h > 68, boss = c.art.boss;
    if (c.art.melt || c.art.loot) return;
    const n = boss ? 30 : big ? 10 : c.art.h > 50 || c.art.fly ? 4 : 2;
    for (let i = 0; i < n; i++) this.puff(c.x + rand(-8, 8) * (boss ? 5 : 1), c.y + rand(-4, 4) * (boss ? 4 : 1), rand(2, 8), { size: rand(9, 15) * (boss ? 2.6 : big ? 1.5 : 1), col: DUST, life: rand(0.5, 0.9) * (boss ? 1.6 : 1), sp: boss ? 90 : 30, a: 0.55 });
    if (boss) { this.ring(c.x, c.y, DUST, 360, 0.8, 0.7); this.quake(c.x, c.y, 90); this.jolt(0.8); }
    else if (c.art.h > 80) this.ring(c.x, c.y, DUST, 110, 0.45, 0.45);
  },

  barracksOf(x, y, level) {
    let best = null, bd = 260;
    for (const t of this.towers.values()) {
      if (t.kind !== BARRACKS || t.tier !== level) continue;
      const d = Math.min(Math.hypot(t.x - x, t.y - y), Math.hypot((t.rx ?? t.x) - x, (t.ry ?? t.y) - y));
      if (d < bd) { bd = d; best = t; }
    }
    return best;
  },

  // Keeps a tower turned toward the foe it will likely shoot next, and
  // starts its windup so that the release meets the simulation's shot.
  track(t, dt) {
    if (!t.keep || t.off > 0 || t.kind === BANNER || t.kind === BARRACKS) return;
    const left = Math.max(0, t.cd) / (t.rate || 1), R = t.range || 160;
    const ok = (e) => e && this.enemies.get(e.uid) === e && (t.def.air || !e.art.fly) && e.state !== FOE.BONES && e.state !== FOE.RISE;
    const dist = (e) => Math.hypot(e.gx - t.x, e.gy - t.y);
    // when the foe will be in reach
    const soon = (e) => { const d = dist(e) - R; return d <= 0 ? 0 : e.moving > 0.5 ? d / Math.max(15, e.vel || 40) : Infinity; };
    let m = ok(t.mark) && soon(t.mark) < 0.8 ? t.mark : null;
    if (!m || (t.look = (t.look || 0) - dt) <= 0) {
      t.look = 0.25;
      let best = m, bs = m ? (soon(m) > 0 ? 1e6 + soon(m) : m.left - 40) : Infinity;
      for (const e of this.enemies.values()) {
        if (!ok(e)) continue;
        const w = soon(e);
        if (w > 1.5) continue;
        const s = w > 0 ? 1e6 + w : e.left;
        if (s < bs) { bs = s; best = e; }
      }
      m = t.mark = best;
    }
    if (!m) { if (t.since > 4 && t.keep.shot < 0) t.keep.tiltGoal = 0; return; }
    if (t.since > 0.25 || t.keep.shot < 0) aimAt(t, m.x, m.y, m.art.fly || m.art.h * 0.5);
    const due = Math.max(left, soon(m));
    if (due > 0.02 && !(t.def.burst > 1 && t.since < 0.3)) t.keep.expect(due, t.gap);
  },

  // ---------- per-frame update ----------
  animate(a, sdt, dt) {
    a.age += dt;
    a.flash = Math.max(0, a.flash - dt * 7);
    a.lag += (a.hp - a.lag) * Math.min(1, dt * 4);
    if (a.mended > 0) a.mended -= dt;
    a.sway = a.flags & FLAG.STUN && !(a.flags & FLAG.FROZEN) && !this.reduced ? Math.sin(this.time * 9) * 0.07 : 0;
    a.grow = (a.grow || 1) + ((a.rage ? 1.07 : 1) - (a.grow || 1)) * Math.min(1, dt * 3);
    drive(a, sdt);
  },

  updateBattle(dt) {
    const sdt = this.simDt ?? dt;
    const live = sdt > 0;
    const chance = (rate) => live && Math.random() < sdt * rate;
    this.frameDt = this.reduced ? 0 : dt;

    for (const a of this.enemies.values()) {
      this.animate(a, sdt, dt);
      // flyers are modelled about their middle
      const art = a.art, H = art.h, L = art.fly ? art.fly - H * 0.5 : 0, f = a.flags;
      if (a.state === FOE.BONES) { if (chance(6)) this.mote(a.x + rand(-10, 10), a.y, 4, NECRO); continue; }
      if (a.state === FOE.RISE && !a.rose) { a.rose = true; this.ring(a.x, a.y, art.fly ? RAGE : NECRO, 70, 0.6, 0.7); this.glow(a.x, a.y, art.fly || 16, art.fly ? RAGE : NECRO, 60, 0.5); }
      if (a.state !== FOE.RISE) a.rose = false;
      if (a.elite && chance(8)) this.mote(a.x + rand(-16, 16), a.y + rand(-6, 6), L + rand(5, H * 0.8), a.elite.col, 8);
      if (art.loot && chance(10)) this.add({ s: "fx-star", x: a.x + rand(-20, 20), y: a.y, h: rand(20, 50), vh: 14, life: 0.7, size: rand(8, 14), grow: 0.2, col: GOLD, add: 1 });
      if (art.aura && chance(7)) this.mote(a.x + rand(-14, 14), a.y + rand(-6, 6), rand(5, 40), art.aura);
      if (f & FLAG.BURN && chance(9)) this.flame(a.x + rand(-H, H) * 0.22, a.y + rand(-H, H) * 0.22, L + rand(0.05, 0.5) * H, clamp(H * 0.22, 9, 18), 0.4);
      if (f & FLAG.VENOM && chance(7)) this.mote(a.x + rand(-10, 10), a.y, L + rand(0.3, 0.9) * H, VENOM, 8);
      if (f & FLAG.REGEN && chance(2.5)) this.icon("p-heal", a.x + rand(-16, 16), a.y, H * rand(0.5, 0.9), 10);
      if (f & FLAG.HASTE && chance(10)) this.add({ s: "fx-glow", x: a.x - Math.sin(a.yaw) * 14, y: a.y - Math.cos(a.yaw) * 14, h: L + rand(8, H * 0.8), vx: -Math.sin(a.yaw) * 300, vy: -Math.cos(a.yaw) * 300, life: 0.12, size: 8, col: [1, 0.6, 0.3], add: 1, streak: 1 });
      if (f & FLAG.FROZEN && chance(4)) this.add({ s: "fx-star", x: a.x + rand(-12, 12), y: a.y, h: L + rand(5, H), life: 0.5, size: 10, grow: 0.2, col: FROST, add: 1 });
      if (art.runes && !(f & FLAG.BURN) && chance(3)) this.mote(a.x - Math.sin(a.yaw) * 10, a.y - Math.cos(a.yaw) * 10, H * 0.8, art.runes, 6);
      if (art.boss) {
        const p = spot(a, "mouth");
        if (chance(a.rage ? 30 : 8)) this.ember(a.x + p.x, a.y + p.y, p.h);
        if (a.rage && chance(16)) this.flame(a.x + rand(-40, 40), a.y, rand(20, 90), rand(14, 24), 0.5);
        if (a.hp < 0.5 && chance(5)) this.puff(a.x + rand(-20, 20), a.y, 70, { size: 16, col: [0.3, 0.26, 0.26], life: 1.2, a: 0.4 });
        if (a.state === FOE.WINDUP && chance(30)) this.gather(1.5, a.x + p.x, a.y + p.y, p.h, a.ability === ABILITY.RAGE ? RAGE : FIRE, 50, 0.4, 10);
      }
      // footfalls
      if (!art.fly && a.moving > 0.5 && (art.move === "stomp" || art.move === "dragon")) {
        const n = Math.floor(a.gait * 2);
        if (n !== a.foot) {
          a.foot = n;
          if (H > 60) for (let i = 0; i < (art.boss ? 4 : 2); i++) this.puff(a.x + rand(-10, 10), a.y, 2, { size: art.boss ? 16 : 9, col: DUST, life: 0.6, a: 0.45, sp: 25 });
          if (art.boss || H > 80) this.ring(a.x, a.y, DUST, H * 0.9, 0.4, 0.25);
        }
      }
      if ((art.move === "gallop" || art.move === "roll") && a.moving > 0.5 && chance(8)) this.puff(a.x - Math.sin(a.yaw) * 16, a.y - Math.cos(a.yaw) * 16, 2, { size: 8, col: DUST, life: 0.5, a: 0.4 });
    }
    for (const s of this.soldiers.values()) {
      this.animate(s, sdt, dt);
      if (s.art.aura && chance(2)) this.mote(s.x + rand(-8, 8), s.y, rand(10, 40), s.art.aura, 6);
    }
    // the fallen finish falling even when the battle has stopped for good
    const cdt = this.over ? dt * this.pace() : sdt;
    for (const c of this.corpses) {
      c.die += cdt;
      if (c.gone) {
        const k = c.actor.info("attack"), was = c.actor.u;
        c.actor.step(cdt); c.actor.show("attack", Math.min(1, c.from + c.die / k.dur));
        if (was < (k.hit ?? 0.42) && c.actor.u >= (k.hit ?? 0.42)) {
          const hx = c.x + Math.sin(c.yaw) * 22, hy = c.y + Math.cos(c.yaw) * 22;
          this.burst(hx, hy, (c.art.fly || 0) * 0.6 + 24, [1, 0.5, 0.3], c.art.h > 68 ? 60 : 34, 0.2);
          for (let i = 0; i < 4; i++) this.spark(hx, hy, 24, [1, 0.6, 0.3], 90, 6);
        }
        continue;
      }
      driveCorpse(c, cdt);
      if (c.flung && this.flyBody(c, cdt)) continue;
      if (!c.down && c.die >= c.landAt) { c.down = true; this.thud(c); }
      if (c.art.melt && meltOf(c) > 0 && Math.random() < cdt * 30) this.mote(c.x + rand(-14, 14), c.y, rand(5, 50), NECRO, 9);
      if (c.art.boss && meltOf(c) > 0 && Math.random() < cdt * 40) this.ember(c.x + rand(-60, 60), c.y + rand(-20, 20), rand(5, 50));
    }
    this.corpses = this.corpses.filter((c) => c.die < c.span);

    for (const t of this.towers.values()) {
      this.stepKeep(t, dt, sdt);
      if (t.kind === BANNER && live && (t.next -= sdt) <= 0) { t.next = rand(7, 10); if (this.enemies.size) this.cheer(t, !this.mayHail()); }
    }
    for (const w of this.wrecks) w.keep.step(dt);
    this.wrecks = this.wrecks.filter((w) => !w.keep.done);

    for (const z of this.zones) {
      const n = z.r / 50;
      if (z.kind === 1) {
        if (chance(13 * n)) { const ang = rand(0, 6.28), r = Math.sqrt(Math.random()) * z.r * 0.75; this.flame(z.x + Math.cos(ang) * r, z.y + Math.sin(ang) * r, 0, rand(12, 20), rand(0.4, 0.7)); }
        if (chance(8)) this.ember(z.x + rand(-z.r, z.r) * 0.6, z.y + rand(-z.r, z.r) * 0.6, 10);
      } else {
        if (chance(4.5 * n)) this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x: z.x + rand(-z.r, z.r) * 0.6, y: z.y + rand(-z.r, z.r) * 0.6, h: rand(10, 18), vx: rand(-8, 8), vy: rand(-8, 8), vh: 4, life: 1.6, size: rand(30, 42), grow: 1.3, col: [0.55, 0.82, 0.32], a: 0.3, fadeIn: 0.3, rot: rand(0, 6), vr: 0.3 });
        if (chance(10)) this.mote(z.x + rand(-z.r, z.r) * 0.7, z.y + rand(-z.r, z.r) * 0.7, 4, VENOM, 8);
      }
    }

    for (const m of this.liveShots) this.stepShot(m, sdt);
    this.stepExtras(sdt);
  },

  // Between waves' starts, one flourish in a while is heard.
  mayHail() {
    if (this.time - (this.hailAt ?? -99) < 14) return false;
    this.hailAt = this.time;
    return true;
  },

  // A wave has begun: banners and barracks answer.
  muster() {
    let i = 0;
    this.hailAt = this.time;
    for (const t of this.towers.values()) if (t.kind === BANNER || t.kind === BARRACKS) { const q = i++ > 0; t.next = rand(6, 9); this.after(0.3 + i * 0.25, () => { if (this.towers.get(t.id) === t) this.cheer(t, q); }); }
  },

  // ---------- drawing ----------
  // Chooses how finely each figure is drawn and queues it.
  enlistAll() {
    const low = this.quality === "low", mid = this.quality === "medium", cam = this.cam;
    const budget = low ? 70000 : mid ? 130000 : 260000;
    const P = [0, 0, 0], seen = [];
    const look = (x, y, h, r) => {
      cam.project(x, this.gy(x, y) + h * 0.5, y, P);
      const px = cam.focal / Math.max(1, P[2]), m = r * px;
      return P[2] > 0 && P[0] > -m && P[0] < this.W + m && P[1] > -m && P[1] < this.H + m ? px : 0;
    };
    const tris = (m, l) => (l > 0 && m.lods.length ? m.lods[Math.min(l, m.lods.length) - 1].length : m.index.length) / 3;
    const bias = (low ? 1 : 0) + (this.lodBias || 0);
    let want = 0;
    const consider = (a, kind) => {
      const px = look(a.x, a.y, a.art.h, a.art.h * 1.6 + (a.art.fly || 0));
      a.seen = px > 0;
      if (!a.seen) return;
      const s = a.art.h * px * this.dpr;
      let l = (s > 150 ? 0 : s > 60 ? 1 : 2) + bias;
      if (a.art.boss || a.elite?.champ) l = Math.min(l, 1) - (s > 200 ? 1 : 0);
      a.lod = clamp(l, 0, 2);
      want += tris(a.model, a.lod);
      seen.push(a);
    };
    for (const a of this.enemies.values()) consider(a);
    for (const a of this.soldiers.values()) consider(a);
    for (const c of this.corpses) consider(c);
    for (const t of [...this.towers.values(), ...this.wrecks]) {
      if (!t.keep) { t.seen = false; continue; }
      const px = look(t.x, t.y, t.top, t.top + 40);
      t.seen = px > 0;
      t.detail = t.seen ? clamp((px * this.dpr) / 1.1, 0.3, 1) * (low ? 0.5 : mid ? 0.75 : 1) : 0;
      if (!t.seen) continue;
      const s = t.top * px * this.dpr;
      t.lod = clamp((s > 130 ? 0 : s > 70 ? 1 : 2) + (low ? 1 : 0) + (this.lodBias > 1 ? 1 : 0), 0, 2);
      want += tris(t.keep.m, t.lod);
    }
    // over budget, everything steps down a level until it fits again
    if (want > budget && (this.lodBias || 0) < 2) this.lodBias = (this.lodBias || 0) + 1;
    else if (this.lodBias && want < budget * 0.4) this.lodBias--;
    this.crowdK = seen.length > 60 ? 0.6 : 1;
    this.horde = seen.length > 60;

    const skin = this.skin, A = this.aiming;
    for (const t of this.towers.values()) if (t.seen) this.placeKeep(t, skin);
    for (const w of this.wrecks) if (w.seen) this.placeKeep(w, skin);
    for (const a of seen) {
      const o = stance(a, this.gy(a.x, a.y), (a.o ||= {}));
      o.lod = a.lod; o.cover = 1; o.edge = 0; o.dis = 0; o.flash = 0;
      let tn;
      if (a.die !== undefined) tn = this.corpseLook(a, o);
      else {
        tn = this.unitLook(a, o);
        a.doomed = !!A && A.ok && !a.ally && Math.hypot(a.gx - A.x, a.gy - A.y) <= A.r;
        if (a.doomed) { o.tint = A.kind === "meteor" ? [1, 0.3, 0.08, 0.42 + Math.sin(this.time * 12) * 0.12] : [0.5, 0.75, 1, 0.35]; o.flash = 0.08; tn = -1; }
      }
      if (tn !== -1) o.tint = tintOf(tn);
      skin.place(a.model, o);
    }
  },

  unitLook(a, o) {
    const f = a.flags || 0, art = a.art;
    if (a.state === FOE.BONES && !a.ally) return tint(TINT.ARCANE, 0.35 * clamp(1 - a.timer / 2.6, 0, 1));
    let tn = 0;
    const k = art.boss ? 0.4 : 1;
    if (f & FLAG.FROZEN) tn = tint(TINT.FROST, 0.45);
    else if (a.slow > 0) tn = tint(TINT.FROST, 0.2 * k);
    else if (f & FLAG.BURN) tn = tint(TINT.BURN, (0.13 + Math.sin(this.time * 20 + a.ph) * 0.04) * k);
    else if (f & FLAG.VENOM) tn = tint(TINT.VENOM, 0.14 * k);
    else if (a.mended > 0) tn = tint(a.ally ? TINT.HOLY : TINT.MEND, a.mended * 0.5);
    else if (a.rage) tn = tint(TINT.RAGE, 0.18 + Math.sin(this.time * 6) * 0.08);
    else if (f & FLAG.HASTE) tn = tint(TINT.RAGE, 0.15);
    if (!a.ally) {
      // out of the dark of the lair
      if (!art.fly && a.d < 60) tn = tint(TINT.ASH, 0.7 * (1 - a.d / 60));
      if (a.state === FOE.WINDUP && art.boss) tn = tint(a.ability === ABILITY.RAGE ? TINT.RAGE : TINT.BURN, 0.12 + clamp(1 - a.timer / 1.6, 0, 1) * 0.25);
      if (a.state === FOE.RISE) {
        const u = clamp(1 - a.timer / 0.8, 0, 1);
        o.dis = (1 - u) * 0.8; o.edge = art.fly ? 0 : 1;
        tn = tint(art.fly ? TINT.RAGE : TINT.ARCANE, 0.7 * (1 - u));
      }
    }
    o.flash = a.flash * (art.boss ? 0.22 : 0.5);
    return tn;
  },

  corpseLook(c, o) {
    if (c.gone) { o.dis = 1 - clamp((c.span - c.die) / 0.3, 0, 1); return tint(TINT.ASH, 0.5); }
    const u = clamp(c.die / c.span, 0, 1);
    o.dis = meltOf(c); o.edge = c.art.melt ? 1 : c.ally ? 2 : 0;
    o.flash = Math.max(0, 0.6 - c.die * 4);
    return c.cause === D_FIRE || c.flung || c.scorched ? tint(TINT.ASH, 0.55 * Math.min(1, c.die * 3)) : c.cause === D_POISON ? tint(TINT.VENOM, 0.45) : c.art.melt ? tint(TINT.ARCANE, 0.3 + u * 0.5) : tint(TINT.ASH, 0.25 * clamp((c.die - c.fallLen * 0.5) / 0.8, 0, 1));
  },

  // Contact shade, ice and the marks of what a spell would strike.
  drawUnitFx() {
    const S = this.solids, T = this.time;
    for (const a of this.enemies.values()) {
      if (!a.seen) continue;
      const v = clamp(Math.min(a.d / 40, a.left / 6), 0, 1), w = girth(a);
      this.flat("fx-shadow", a.x, a.y, w, this.style(0.1, 0.07, 0.12, (a.art.fly ? 0.3 : 0.45) * v));
      if (a.slow > 0 && !a.art.fly) this.flat("fx-frost", a.x, a.y, w * 1.3, this.style(1, 1, 1, 0.6 * v));
      if (a.flags & FLAG.FROZEN && !a.art.fly) S.stand("spike", a.x, this.gy(a.x, a.y) - 2, a.y, w * 1.5, a.art.h * 0.75, null, { yaw: a.ph, a: 0.75 });
      if (a.doomed) {
        const c = this.aiming.kind === "meteor" ? [1, 0.5, 0.15] : [0.5, 0.8, 1], top = (a.art.fly || 0) + a.art.h + 16 + Math.sin(T * 10 + a.ph) * 3;
        this.flat("fx-ring", a.x, a.y, w * 1.5, this.style(c[0], c[1], c[2], 1, 1));
        this.flat("fx-glow", a.x, a.y, w * 1.8, this.style(c[0], c[1], c[2], 0.6, 1));
        S.along("gem", a.x, this.gy(a.x, a.y) + top, a.y, 0, -1, 0, 16, c, { spin: T * 4, glow: 1, wide: 0.8 });
      }
    }
    for (const a of this.soldiers.values()) if (a.seen) this.flat("fx-shadow", a.x, a.y, 30, this.style(0.1, 0.07, 0.12, 0.45));
    for (const c of this.corpses) {
      if (!c.seen || c.gone) continue;
      const k = 1 - meltOf(c);
      if (k > 0) this.flat("fx-shadow", c.x, c.y, girth(c) * 1.2, this.style(0.1, 0.07, 0.12, 0.4 * k * (c.flung ? clamp(1 - c.flung.h / 150, 0.3, 1) : 1)));
    }
    for (const t of this.towers.values()) {
      this.flat("fx-shadow", t.x, t.y, t.half * 3, this.style(0.1, 0.07, 0.12, 0.45 * Math.min(1, t.age * 3)));
      if (t.seen) this.drawKeepGlow(t);
    }
  },

  drawGroundFx() {
    const T = this.reduced ? 0 : this.time;
    for (const t of this.towers.values()) if (t.kind === BANNER) {
      const r = t.range || 140;
      this.flat("fx-glow", t.x, t.y, r * 2, this.style(1, 0.75, 0.3, 0.14 + (t.tier === 3 ? 0.08 : 0) + Math.sin(T * 2) * 0.04, 1));
      if (t.tier === 3) this.flatRot("fx-sigil", t.x, t.y, 130, T * 0.3, this.style(1, 0.8, 0.4, 0.22, 1));
    }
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
    for (const a of this.enemies.values()) {
      if (a.art.aura && !a.art.fly) {
        const [r, g, b] = a.art.aura, s = 60 + Math.sin(T * 3 + a.ph) * 5;
        this.flat("fx-glow", a.x, a.y, s * 1.3, this.style(r, g, b, 0.35, 1));
        this.flatRot("fx-sigil", a.x, a.y, s, T * 0.8, this.style(r, g, b, 0.4, 1));
      }
      if (a.elite || a.art.loot) {
        const [r, g, b] = a.elite ? a.elite.col : GOLD, s = Math.max(54, a.art.h * 1.15) + Math.sin(T * 4 + a.ph) * 5;
        this.flat("fx-glow", a.x, a.y, s * 1.5, this.style(r, g, b, 0.55, 1));
        this.flat("fx-ring", a.x, a.y, s, this.style(r, g, b, 0.85, 1));
      }
      if (a.marked) {
        const s = Math.max(46, a.art.h * 0.95);
        this.flatRot("fx-sigil", a.x, a.y, s, T * 2.5, this.style(1, 0.3, 0.22, 0.75, 1));
      }
      if (a.elite?.champ) this.flatRot("fx-sigil", a.x, a.y, a.art.h * 1.5, -T * 0.8, this.style(1, 0.75, 0.25, 0.6, 1));
      if (a.rage) this.flat("fx-glow", a.x, a.y, 220, this.style(1, 0.3, 0.1, 0.45 + Math.sin(T * 6) * 0.1, 1));
      if (a.state === FOE.WINDUP) {
        const u = clamp(1 - a.timer / (WINDUP[a.ability] || 1), 0, 1);
        const blink = 0.6 + Math.sin(this.time * 18) * 0.25;
        if (a.art.boss) {
          this.flat("fx-range", a.x, a.y, 260, this.style(1, 0.3, 0.15, 0.7 * blink, 0.5));
          this.flat("fx-glow", a.x, a.y, 260 * u, this.style(1, 0.35, 0.1, 0.6, 1));
        }
        if (a.aim) {
          this.flat("fx-range", a.aim.x, a.aim.y, 130, this.style(1, 0.25, 0.15, blink, 0.5));
          this.flat("fx-ring", a.aim.x, a.aim.y, 150 * (1.4 - u * 0.6), this.style(1, 0.4, 0.2, 0.9, 1));
          for (let i = 1; i < 8; i++) {
            const q = (i + ((this.time * 3) % 1)) / 9;
            this.flat("fx-dot", lerp(a.x, a.aim.x, q), lerp(a.y, a.aim.y, q), 9, this.style(1, 0.35, 0.2, 0.85, 0.6));
          }
        }
      }
    }
    const sel = this.towers.get(this.selected);
    if (sel && sel.kind === BARRACKS) {
      this.flat("fx-ring", sel.rx, sel.ry, 70, this.style(0.5, 0.75, 1, 0.9, 1));
      if (this.rallying) for (const [li, R] of this.lanes.entries()) for (let d = 0; d < R.len; d += 22) {
        const p = this.along(d, R);
        if (Math.hypot(p.x - sel.x, p.y - sel.y) >= sel.range) continue;
        // shared stretches are marked once
        if (li > 0 && this.lanes.slice(0, li).some((O) => O.some((o) => Math.abs(o.x - p.x) < 16 && Math.abs(o.y - p.y) < 16))) continue;
        const g = 0.75 + Math.sin(T * 6 - d * 0.05) * 0.25;
        this.flat("fx-dot", p.x, p.y, 17, this.style(0.1, 0.2, 0.5, 0.7 * g));
        this.flat("fx-dot", p.x, p.y, 12, this.style(0.6, 0.85, 1, g, 0.3));
      }
    }
  },

  drawBars(vis) {
    let boss = null;
    for (const a of this.enemies.values()) if (a.art.boss) boss = a;
    this.marksLeft = 8;
    const bar = (a) => { if (a.seen) this.drawBar(a); };
    for (const a of this.soldiers.values()) bar(a);
    for (const a of this.enemies.values()) if (a !== boss && vis(a) > 0.5) bar(a);
    if (boss && vis(boss) > 0.5) this.drawBar(boss);
  },

  drawBar(a) {
    if (!a.ally && (a.state === FOE.BONES)) return;
    const boss = a.art.boss, f = a.flags || 0;
    const top = (a.art.fly ? a.art.fly + a.art.h * 0.6 : a.art.h) + (boss ? 26 : 8);
    const [SX, SY, depth] = this.cam.project(a.x, this.gy(a.x, a.y) + top, a.y);
    const z = clamp(this.cam.focal / depth, 0.75, 1.4);
    // status marks ride above the bar
    const marks = [];
    // crowds would drown in marks, so only sturdier foes carry the common ones
    if (a.foe && a.foe.hp >= 160 && !boss && this.marksLeft > 0) {
      if (f & FLAG.BURN) marks.push("p-burn");
      if (f & FLAG.VENOM) marks.push("p-poison");
      if (a.slow > 0 || f & FLAG.FROZEN) marks.push("p-chill");
      if (marks.length) this.marksLeft--;
    }
    if (a.elite) marks.unshift(a.elite.mark);
    if (a.marked && !boss) marks.push("p-alert");
    if (a.art.loot) marks.push("p-coins");
    if (f & FLAG.SHRED) marks.push("p-broken");
    if (f & FLAG.HASTE) marks.push("p-haste");
    if (f & FLAG.STUN) marks.push("p-star");
    if (!a.ally && a.state === FOE.WINDUP && (boss || a.ability === ABILITY.RAM)) {
      const s = this.S["p-alert"], k = (1 + Math.sin(this.time * 14) * 0.15) * (boss ? 30 : 22) * z;
      this.blit(s, SX, SY - 22 * z, (k * s.w) / s.h, k, 0, this.style());
    } else if (marks.length) (marks.length > 3 ? marks.slice(-3) : marks).forEach((mk, i, all) => {
      const s = this.S[mk], k = (a.elite?.champ && i === 0 ? 20 : a.elite && i === 0 ? 15 : a.art.loot ? 16 : 10) * z;
      this.blit(s, SX + (i - (all.length - 1) / 2) * (a.elite ? 14 : 11) * z, SY - (a.elite || a.art.loot ? 11 : 8) * z, (k * s.w) / s.h, k, 0, this.style());
    });
    if (a.hp >= 0.999 && !boss && !a.elite && !a.art.loot) return;
    const champ = a.elite?.champ;
    const w = (boss ? 110 : champ ? 76 : a.ally ? 20 : clamp(a.art.h * 0.55, 22, 52)) * z, h = (boss ? 9 : champ ? 7 : a.ally ? 3 : 4) * z;
    const X = Math.round(SX - w / 2), Y = Math.round(SY);
    const b = Math.max(1, (boss ? 2 : 1.3) * z);
    if (boss) this.rect(X - b * 2, Y - b * 2, w + 4 * b, h + 4 * b, this.style(0.8, 0.6, 0.25, 1));
    else if (a.elite) this.rect(X - b * 2, Y - b * 2, w + 4 * b, h + 4 * b, this.style(a.elite.col[0], a.elite.col[1], a.elite.col[2], 1));
    this.rect(X - b, Y - b, w + 2 * b, h + 2 * b, this.style(0.13, 0.08, 0.05, 0.9));
    this.rect(X, Y, w, h, this.style(0.3, 0.1, 0.08, 1));
    this.rect(X, Y, w * a.lag, h, this.style(1, 0.9, 0.6, 1));
    const c = a.ally ? [0.4, 0.85, 0.35] : a.art.loot ? [1, 0.8, 0.25] : boss ? (a.rage ? [1, 0.25, 0.1] : [0.9, 0.3, 0.15]) : [0.93, 0.3 + (1 - a.hp) * 0.25, 0.18];
    this.rect(X, Y, w * a.hp, h, this.style(c[0], c[1], c[2], 1));
    this.rect(X, Y, w * a.hp, h * 0.4, this.style(1, 1, 1, 0.25));
    if (boss) {
      for (const q of [0.33, 0.66]) this.rect(X + w * q - 1, Y - b, 2 * z, h + 2 * b, this.style(0.95, 0.8, 0.45, 1));
      const s = this.S["p-skull"], k = 20 * z;
      this.blit(s, X - 12 * z, Y + h / 2, k, (k * s.h) / s.w, 0, this.style());
    }
  },
};
