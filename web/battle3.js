// Combat presentation for the painted battlefield: turns v3 simulation state
// and events into poses, projectiles and effects. Mixed into PaintedBoard.
import { TOWER_ART, AFFIX_ART, foeArt, SOLDIER_ART, TINTS } from "./art3.js";
import { ROSTER_TOWERS, ROSTER_FOES } from "./roster.js";
import { FOE, FLAG, ABILITY, EV } from "./wire3.js";
import { TINT, tint } from "./gl2d.js";
import { WINDUP, rig, face, windUp, strike, drive, perish, driveCorpse, meltOf, spot, enlist, drawCreature } from "./anim3.js";
import { rigParts, partCorners } from "./rig3.js";

const { ARCANE, FROST, STORM, FIRE, VENOM, GOLD, HOLY } = TINTS;
const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const easeOutBack = (t) => { const c = 1.9; return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2; };

const ARCHER = 0, CATAPULT = 1, MAGE = 2, BALLISTA = 3, BANNER = 4, BARRACKS = 5, ALCHEMIST = 6;
const D_FIRE = 3, D_POISON = 4;
const HEAL = [0.5, 1.0, 0.45], NECRO = [0.75, 0.4, 1.0], RAGE = [1.0, 0.3, 0.15], DUST = [0.9, 0.82, 0.68];

export const battle = {
  resetBattle() {
    this.enemies = new Map();
    this.soldiers = new Map();
    this.corpses = [];
    this.towers = new Map();
    this.parts = [];
    this.decals = [];
    this.beams = [];
    this.zones = [];
    this.liveShots = [];
    this.shotById = new Map();
    this.floats = [];
    this.seenFloats = [];
    this.lastSeq = -1;
    this.ward = 0;
    this.selected = -1;
    this.rallying = false;
  },

  towerGeom(kind, tier) {
    const art = TOWER_ART[kind], lv = art.levels[tier], key = `${art.key}-${tier}`;
    const s = this.S[key];
    const sc = lv.size / s.bw;
    let top = s.h * s.ay * sc;
    if (lv.rig) top = Math.max(top, -rigParts(this.S, key, lv.rig).top * sc);
    return { s, sc, art, lv, key, top, half: (lv.size / 2) * 0.9 };
  },

  // world position of a point given in sprite fractions
  on(t, u, v) {
    return { x: t.x + (u - t.s.ax) * t.s.w * t.sc, h: (t.s.ay - v) * t.s.h * t.sc };
  },

  muzzleOf(t) {
    if (t.lv.rig) {
      const { tip } = rigParts(this.S, t.key, t.lv.rig, t.pose);
      return { x: t.x + tip[0] * t.sc, h: -tip[1] * t.sc };
    }
    const at = t.lv.at || [0.5, 0.3];
    return this.on(t, at[0], at[1]);
  },

  unit(art, x, y) {
    const M = this.crowd.models;
    return rig({ art, x, y, face: 1, ph: rand(0, 6), moving: 1, wind: 0, hp: 1, lag: 1, flash: 0, age: 0, d: 0, flags: 0 }, M[art.key]);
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
        const def = ROSTER_TOWERS[t.kind].tiers[t.tier];
        a = { ...this.towerGeom(t.kind, t.tier), id: t.id, kind: t.kind, tier: t.tier, plot, x: t.x * k, y: t.y * k, age: 0, kick: 0, fade: 1, ph: rand(0, 6),
          pose: { face: a?.pose.face || 1, since: 99, reload: def.cd, tilt: 0 }, tiltGoal: 0, emit: 0 };
        this.towers.set(t.id, a);
        this.burstDust(a.x, a.y, 12);
        if (up) this.burstSparkle(a.x, a.y, a.top, t.tier > 2 ? a.lv.col || GOLD : null);
      }
      if (t.rank > (a.rank ?? t.rank)) this.burstSparkle(a.x, a.y, a.top, GOLD);
      a.rank = t.rank;
      a.off = t.off; a.buff = t.buff; a.range = t.range * c;
      a.rx = t.rx * k; a.ry = t.ry * k;
    }
    for (const [id, a] of this.towers) if (!seenT.has(id)) { this.burstDust(a.x, a.y, 10); this.towers.delete(id); }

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
        for (const br of this.def.bridges || []) if (Math.abs(p.x - br[0]) < br[2] && Math.abs(p.y - br[1]) < br[3]) narrow = 0.35;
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
        if (fresh1 && this.time > 1) this.puff(x, y, 6, { size: 14, col: DUST, life: 0.5 });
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

    // shots
    const next = [], byId = new Map();
    for (const s of world.shots) {
      let m = this.shotById.get(s.uid);
      const sx = s.sx * k, sy = s.sy * k, tx = s.tx * k, ty = s.ty * k;
      if (!m) {
        const tw = [...this.towers.values()].find((t) => Math.abs(t.x - sx) < 1 && Math.abs(t.y - sy) < 1);
        const mz = s.shard ? { x: sx, h: 6 } : tw ? this.muzzleOf(tw) : { x: sx, h: 50 };
        const jitter = s.kind === ARCHER ? ((s.uid % 3) - 1) * 9 : 0;
        m = { uid: s.uid, kind: s.kind, level: s.level, sx: mz.x, sy, h0: mz.h, h1: s.air ? this.nearest(this.enemies, tx, ty, (a) => a.art.fly)?.art.fly || 62 : 18, air: s.air, freeze: s.freeze, shard: s.shard, mark: s.mark, bend: jitter, spin: rand(0, 6) };
        if (!s.shard) this.muzzle(m);
      }
      m.tx = tx; m.ty = ty;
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
        t.kick = 1; t.dir = x2 > x ? 1 : -1;
        t.pose.since = 0;
        if (Math.abs(x2 - x) > 12) t.pose.face = x2 > x ? 1 : -1;
        const ang = Math.atan2(y2 - y, Math.abs(x2 - x));
        t.tiltGoal = t.pose.tilt = clamp((ang - 0.5) * 0.35, -0.3, 0.2);
        break;
      }
      case EV.HIT: {
        const a = this.nearest(this.enemies, x, y);
        const h = e.v < 0 ? a?.art.fly || 62 : (a?.art.h || 44) * 0.5;
        this.impact(kind, level, a ? a.x : x, a ? a.y : y, h, a);
        break;
      }
      case EV.BLOCK: {
        const a = this.nearest(this.enemies, x, y);
        if (a) { a.flash = 0; a.actor.react(1); }
        const bx = (a ? a.x + a.face * 14 : x), by = a ? a.y : y;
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
          this.beams.push({ type: "spike", x: x + Math.cos(ang) * r, y: y + Math.sin(ang) * r * 0.8, size: rand(26, 40), age: -i * 0.03, life: 1.3, flip: i % 2 ? -1 : 1 });
        }
        break;
      case EV.ZAP: {
        let fx = x, fy = y, fh = this.zapH || 22;
        if (e.arg === 0) {
          const t = [...this.towers.values()].find((t) => Math.abs(t.x - x) < 1 && Math.abs(t.y - y) < 1);
          if (t) { const m = this.muzzleOf(t); fx = m.x; fh = m.h; this.glow(fx, fy, fh, STORM, 56, 0.25, 0.5); }
        }
        const th = e.v ? 66 : 22;
        this.zapH = th;
        this.beams.push({ type: "zap", x: fx, y: fy, h: fh, x2, y2, h2: th, age: 0, life: 0.32, seed: rand(0, 100), w: e.arg ? 0.75 : 1 });
        this.burst(x2, y2, th, STORM, e.arg ? 24 : 32, 0.18);
        if (!e.arg) this.glow(x2, y2, th, STORM, 40, 0.2, 0.4);
        for (let i = 0; i < 3; i++) this.spark(x2, y2, th, STORM, 100, 6);
        if (e.arg === 0) this.lights.push({ x: x2, y: y2, r: 130, i: 0.45, col: [1, 0.85, 0.5], life: 0.35, age: 0 });
        break;
      }
      case EV.MELEE: {
        const s = this.nearest(this.soldiers, x, y);
        if (s) strike(s);
        const dir = x2 > x ? 1 : -1, mx = lerp(x, x2, 0.6), my = lerp(y, y2, 0.6);
        const col = e.arg === 3 ? HOLY : e.arg === 4 ? [1, 0.6, 0.35] : [1, 1, 1];
        this.slash(mx, my, 22, dir, e.arg === 4 ? 44 : 30, col);
        if (e.arg === 4) this.ring(x2, y2, [1, 0.6, 0.3], e.v * c * 2.2, 0.3, 0.5);
        for (let i = 0; i < 3; i++) this.spark(mx, my, 22, col, 70, 5);
        break;
      }
      case EV.CLAW: {
        const a = this.nearest(this.enemies, x, y, (a) => a.kind === e.arg);
        if (a) strike(a);
        const big = a && a.art.h > 68;
        this.slash(lerp(x, x2, 0.65), lerp(y, y2, 0.65), 22, x2 > x ? 1 : -1, big ? 54 : 28, [1, 0.45, 0.35]);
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
        this.lights.push({ x, y, r: 300, i: 1.3, col, life: 1.0, age: 0 });
        for (let i = 0; i < 30; i++) this.spark(x, y, 60, col, 220, 10, rand(0.5, 1.1));
        this.burstDust(x, y, 16);
        if (e.kind === EV.RAGE) this.pillar(x, y, RAGE, 170, 1.1);
        break;
      }
      case EV.BREATH: {
        const a = this.nearest(this.enemies, x, y, (a) => a.art.boss);
        let mx = x, mh = 70;
        if (a) { face(a, x2 - a.x, y2 - a.y, true); drive(a, 0); const p = spot(a, "mouth"); mx = a.x + p.x; mh = p.h; }
        this.beams.push({ type: "breath", src: a, x: mx, y, h: mh, x2, y2, h2: 34, age: 0, life: 1.15, emit: 0 });
        this.lights.push({ x: lerp(x, x2, 0.6), y: lerp(y, y2, 0.6), r: 220, i: 1.0, col: [1, 0.5, 0.15], life: 1.2, age: 0 });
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
        this.slash(x, y, h, 1, 70, MARK); this.slash(x, y, h, -1, 60, [1, 0.8, 0.6]);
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
    const c = { ...a, die: 0, cause: dtype, flash: 0, cell: null, flags: 0 };
    c.span = perish(c);
    // a massacre should not bury the road
    const cap = this.quality === "low" ? 14 : 36;
    if (this.corpses.length >= cap) { const o = this.corpses.find((o) => !o.art.boss && !o.hurry); if (o) { o.hurry = true; o.span = Math.min(o.span, o.die + 0.3); o.linger = o.die - o.fallLen; o.melt = 0.3; } }
    this.corpses.push(c);
  },

  // A creature that reached the gate lands one blow on it and is gone.
  breach(a) {
    const c = { ...a, die: 0, gone: true, cell: null, flags: 0, actor: a.actor.copy() };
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

  // ---------- effects ----------
  add(p) {
    const cap = this.quality === "low" ? 260 : this.quality === "medium" ? 600 : 1100;
    if (this.parts.length >= cap) return;
    p.age = 0;
    p.vx ||= 0; p.vy ||= 0; p.vh ||= 0; p.g ||= 0; p.drag ||= 0; p.rot ||= 0; p.vr ||= 0;
    p.grow ??= 1; p.a ??= 1; p.add ??= 0; p.col ||= [1, 1, 1];
    this.parts.push(p);
  },
  puff(x, y, h, o = {}) {
    const ang = rand(0, 6.28), sp = (o.sp ?? 20) * rand(0.4, 1);
    this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x, y, h, vx: Math.cos(ang) * sp, vy: Math.sin(ang) * sp * 0.6, vh: o.vh ?? rand(8, 22), drag: 2.5, life: o.life ?? 0.8, size: o.size ?? 14, grow: o.grow ?? 2.1, col: o.col || [0.8, 0.75, 0.7], a: o.a ?? 0.7, rot: rand(0, 6), vr: rand(-1, 1), fadeIn: 0.1 });
  },
  spark(x, y, h, col, sp = 90, size = 6, life) {
    const ang = rand(0, 6.28), v = sp * rand(0.3, 1);
    this.add({ s: "fx-glow", x, y, h, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.7, vh: rand(20, sp * 1.3), g: 220, life: life ?? rand(0.25, 0.55), size: size * rand(0.7, 1.3), grow: 0.3, col, add: 1 });
  },
  ember(x, y, h, col = FIRE) {
    this.add({ s: "fx-glow", x: x + rand(-8, 8), y, h, vx: rand(-10, 14), vh: rand(25, 60), life: rand(0.5, 1.1), size: rand(4, 7), grow: 0.2, col, add: 1 });
  },
  mote(x, y, h, col, size = 7) {
    this.add({ s: "fx-glow", x, y, h, vx: rand(-6, 6), vh: rand(14, 34), life: rand(0.6, 1.1), size, grow: 0.2, col, add: 1 });
  },
  flame(x, y, h, size, life = 0.5, col) {
    this.add({ s: "fx-fire", x, y, h: h + size * 0.4, vh: rand(10, 26), life, size, grow: 0.6, col: col || [1, 1, 1], add: 0.35, a: 0.85, rot: rand(-0.15, 0.15), fadeIn: 0.15 });
  },
  debris(s, x, y, h, size) {
    const ang = rand(0, 6.28), v = rand(40, 110);
    this.add({ s, x, y, h, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.6, vh: rand(100, 190), g: 460, life: rand(0.6, 0.9), size: size * rand(0.7, 1.2), rot: rand(0, 6), vr: rand(-12, 12) });
  },
  icon(s, x, y, h, size) {
    this.add({ s, x, y, h, vh: 26, life: 0.8, size, grow: 1.15, fadeIn: 0.15 });
  },
  glow(x, y, h, col, size, life = 0.25, a = 0.9) {
    this.add({ s: "fx-glow", x, y, h, life, size, grow: 1.5, col, add: 1, a });
  },
  burst(x, y, h, col, size, life = 0.18) {
    this.add({ s: "fx-burst", x, y, h, life, size: size * 0.85, grow: 1.3, col, add: 1, a: 0.8, rot: rand(0, 3) });
  },
  slash(x, y, h, dir, size, col) {
    this.add({ s: "fx-slash", x, y, h, life: 0.2, size, grow: 1.25, col, add: 0.9, flip: dir, rot: rand(-0.5, 0.3) * dir });
  },
  pillar(x, y, col, size, life) {
    this.add({ s: "fx-pillar", x, y, h: size * 0.45, life, size, grow: 1.2, col, add: 1, a: 0.6, fadeIn: 0.15 });
  },
  ring(x, y, col, size, life = 0.4, a = 0.55) {
    this.decals.push({ s: "fx-ring", x, y, size, from: 0.2, life, age: 0, col, add: 1, a });
  },
  decal(s, x, y, size, col, life, a) {
    if (this.decals.length < 60) this.decals.push({ s, x, y, size, life, age: 0, col, add: 1, a, hold: true });
  },
  mark(s, x, y, size, life, a, col = [1, 1, 1]) {
    if (this.decals.length < 60) this.decals.push({ s, x, y, size, life, age: 0, col, a, hold: true });
  },
  burstDust(x, y, n) {
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * 6.28;
      this.add({ s: "fx-smoke" + (i % 3), x: x + Math.cos(ang) * 22, y: y + Math.sin(ang) * 13, h: 4, vx: Math.cos(ang) * 50, vy: Math.sin(ang) * 30, vh: rand(5, 18), drag: 3, life: rand(0.5, 0.9), size: rand(14, 22), grow: 2, col: [0.86, 0.76, 0.6], a: 0.75, rot: rand(0, 6) });
    }
  },
  burstSparkle(x, y, top, grand) {
    const col = grand || GOLD;
    this.ring(x, y, col, grand ? 200 : 130, 0.6);
    this.glow(x, y, top * 0.5, col, grand ? 160 : 120, 0.5, grand ? 0.6 : 0.8);
    if (grand) { this.pillar(x, y, col, 120, 0.8); this.decal("fx-sigil", x, y, 150, col, 1.2, 0.8); }
    for (let i = 0; i < (grand ? 30 : 18); i++) this.add({ s: "fx-star", x: x + rand(-30, 30), y: y + rand(-10, 14), h: rand(0, top), vh: rand(30, 80), life: rand(0.5, 1), size: rand(8, 16), grow: 0.2, col, add: 1 });
  },
  explode(x, y, m = 1) {
    this.glow(x, y, 14, [1, 0.6, 0.25], 100 * m, 0.3, 0.55);
    this.add({ s: "fx-blast", x, y, h: 18 * m, life: 0.4, size: 50 * m, grow: 1.5, add: 0.4, a: 0.9, rot: rand(-0.4, 0.4), flip: Math.random() < 0.5 ? -1 : 1 });
    this.ring(x, y, [1, 0.7, 0.4], 120 * m, 0.35);
    this.mark("fx-scorch", x, y, 60 * m, 3, 0.35);
    this.lights.push({ x, y, r: 150 * m, i: 1.1, col: [1, 0.55, 0.2], life: 0.5, age: 0 });
    const n = Math.round(5 * Math.min(m, 1.6));
    for (let i = 0; i < n; i++) {
      const ang = rand(0, 6.28), v = rand(10, 60) * m;
      this.add({ s: "fx-smoke" + (i % 3), x, y, h: rand(6, 18), vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.6, vh: rand(20, 70), drag: 3, life: rand(0.3, 0.55), size: rand(18, 30) * m, grow: 1.7, col: [1, rand(0.45, 0.7), 0.18], add: 0.85, a: 0.6, rot: rand(0, 6), vr: rand(-3, 3) });
    }
    for (let i = 0; i < n; i++) this.puff(x + rand(-14, 14) * m, y + rand(-8, 8) * m, rand(8, 24), { size: rand(16, 26) * m, col: [0.42, 0.37, 0.35], life: rand(0.7, 1.3), vh: rand(18, 40), sp: 40, a: 0.5 });
    for (let i = 0; i < 12 * m; i++) this.spark(x, y, 10, [1, rand(0.5, 0.8), 0.2], 130 * Math.min(m, 1.5), 7, rand(0.4, 0.9));
    for (let i = 0; i < 5; i++) this.debris("fx-rock", x, y, 8, 6);
  },
  quake(x, y, r) {
    this.ring(x, y, [1, 0.9, 0.7], r * 2.3, 0.4, 0.6);
    this.mark("fx-scorch", x, y, r * 1.1, 2.5, 0.3);
    this.burst(x, y, 12, [1, 0.9, 0.7], r * 1.1, 0.16);
    const n = Math.round(8 + r / 10);
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * 6.28, v = r * rand(1.2, 2);
      this.add({ s: "fx-smoke" + (i % 3), x, y, h: 6, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.7, vh: rand(8, 30), drag: 3.2, life: rand(0.6, 1.1), size: rand(16, 26), grow: 2.2, col: [0.85, 0.74, 0.58], a: 0.8, rot: rand(0, 6) });
    }
    for (let i = 0; i < n; i++) this.debris(i % 3 ? "fx-rock" : "p-rock", x, y, 8, i % 3 ? 7 : 8);
  },

  muzzle(m) {
    const { sx: x, sy: y, h0: h, kind, level } = m;
    if (kind === MAGE) { const col = level === 3 ? FROST : ARCANE; this.glow(x, y, h, col, 54, 0.25); this.burst(x, y, h, col, 30, 0.15); }
    else if (kind === BALLISTA) { this.glow(x, y, h, [1, 0.85, 0.6], level === 3 ? 60 : 30, 0.15); this.burst(x, y, h, [1, 0.9, 0.7], level === 3 ? 44 : 24, 0.12); }
    else if (kind === CATAPULT && level === 4) {
      this.add({ s: "fx-blast", x, y, h, life: 0.3, size: 34, grow: 1.6, add: 0.6 });
      for (let i = 0; i < 5; i++) this.puff(x, y, h, { size: 16, col: [0.5, 0.46, 0.44], life: 1.1, a: 0.6, sp: 30 });
      this.lights.push({ x, y, r: 120, i: 0.9, col: FIRE, life: 0.3, age: 0 });
    } else if (kind === CATAPULT) this.puff(x, y, h * 0.5, { size: 12, col: DUST, life: 0.5, a: 0.45 });
    else if (kind === ALCHEMIST) for (let i = 0; i < 4; i++) this.spark(x, y, h, level === 3 ? VENOM : FIRE, 50, 6);
    else if (kind === ARCHER && level === 3) this.glow(x, y, h, GOLD, 26, 0.12, 0.6);
  },

  impact(kind, level, x, y, h, a) {
    if (kind === MAGE) {
      this.glow(x, y, h, ARCANE, 70, 0.3);
      this.burst(x, y, h, ARCANE, 44, 0.2);
      this.add({ s: "fx-swirl", x, y, h, life: 0.35, size: 30, grow: 1.6, col: ARCANE, add: 1, vr: 8, a: 0.8 });
      for (let i = 0; i < 6; i++) this.spark(x, y, h, ARCANE, 90, 7);
      return;
    }
    if (kind === ARCHER && level === 4) {
      this.glow(x, y, h, VENOM, 36, 0.2);
      for (let i = 0; i < 4; i++) this.spark(x, y, h, VENOM, 60, 6);
      return;
    }
    const big = kind === BALLISTA, huge = big && level === 3;
    const col = huge ? [1, 0.7, 0.3] : a?.art.metal ? [0.85, 0.92, 1] : [1, 0.88, 0.6];
    this.glow(x, y, h, col, huge ? 90 : big ? 50 : 24, 0.14);
    this.burst(x, y, h, col, huge ? 70 : big ? 38 : 18, big ? 0.18 : 0.12);
    for (let i = 0; i < (huge ? 14 : big ? 7 : 3); i++) this.spark(x, y, h, col, big ? 120 : 70, 5);
    if (huge) { this.ring(x, y, col, 110, 0.35, 0.7); this.lights.push({ x, y, r: 120, i: 0.8, col, life: 0.3, age: 0 }); }
  },

  blast(kind, level, x, y, r) {
    if (kind === CATAPULT) {
      if (level === 4) {
        this.explode(x, y, 1.35);
        for (let i = 0; i < 6; i++) this.flame(x + rand(-r, r) * 0.5, y + rand(-r, r) * 0.3, 0, rand(18, 28), 0.7);
      } else {
        this.quake(x, y, r);
        if (level === 3) { this.quake(x, y, r * 0.6); this.setShake(0.02); }
      }
    } else if (kind === MAGE) {
      this.glow(x, y, 18, FROST, r * 1.8, 0.3, 0.6);
      this.ring(x, y, FROST, r * 2.2, 0.4, 0.45);
      this.add({ s: "fx-flake", x, y, h: 20, life: 0.35, size: 28, grow: 1.6, col: [0.8, 0.95, 1], add: 1, a: 0.7, vr: 2 });
      this.mark("fx-frost", x, y, r * 1.8, 1.8, 0.6);
      for (let i = 0; i < 9; i++) {
        const ang = rand(0, 6.28), v = rand(40, 110);
        this.add({ s: "fx-shard", x, y, h: 18, vx: Math.cos(ang) * v, vy: Math.sin(ang) * v * 0.6, vh: rand(40, 120), g: 300, life: 0.5, size: rand(8, 13), rot: ang, vr: rand(-8, 8), add: 0.3 });
      }
    } else if (kind === ALCHEMIST) {
      if (level === 3) {
        this.glow(x, y, 14, VENOM, r * 2, 0.4, 0.7);
        this.ring(x, y, VENOM, r * 2.2, 0.45);
        for (let i = 0; i < 5; i++) this.add({ s: "fx-cloud", x: x + rand(-r, r) * 0.5, y: y + rand(-r, r) * 0.3, h: rand(6, 14), vx: rand(-20, 20), vh: rand(4, 12), life: rand(0.7, 1.2), size: rand(26, 38), grow: 1.5, col: [0.55, 0.85, 0.3], a: 0.45, fadeIn: 0.2, flip: i % 2 ? -1 : 1 });
        for (let i = 0; i < 10; i++) this.spark(x, y, 10, VENOM, 100, 7);
      } else {
        const m = level === 4 ? 0.95 : 0.55 + level * 0.1;
        this.explode(x, y, m);
        for (let i = 0; i < (level === 4 ? 5 : 2); i++) this.flame(x + rand(-r, r) * 0.5, y + rand(-r, r) * 0.3, 0, rand(14, 22) * (level === 4 ? 1.4 : 1), 0.6, level === 4 ? [1, 0.8, 0.6] : null);
      }
      for (let i = 0; i < 4; i++) this.debris("fx-shard", x, y, 10, 6);
    }
  },

  shotPos(m, t) {
    const total = Math.hypot(m.tx - m.sx, m.ty - m.sy) || 1;
    const u = clamp(t, 0, 1);
    const arc = m.shard ? 26 : m.kind === CATAPULT ? (m.level === 4 ? 30 + total * 0.2 : 60 + total * 0.4) : m.kind === ALCHEMIST ? 40 + total * 0.3
      : m.kind === ARCHER ? 8 + total * 0.1 : m.kind === MAGE ? 10 : 2;
    const bow = Math.sin(u * Math.PI);
    const h = lerp(m.h0, m.h1, u) + bow * arc;
    const nx = -(m.ty - m.sy) / total, ny = (m.tx - m.sx) / total;
    const side = m.bend * bow * 1.5 + (m.kind === MAGE ? Math.sin(u * 9) * 3 * bow : 0);
    return { x: lerp(m.sx, m.tx, u) + nx * side, y: lerp(m.sy, m.ty, u) + ny * side, h };
  },
  shotU(m) { return clamp(m.t, 0, 1); },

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
    // keeps per-frame emitters steady at any frame rate
    const often = (p) => Math.random() < p * Math.min(1.5, sdt * 45);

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
      if (f & FLAG.BURN && chance(9)) this.flame(a.x + rand(-H, H) * 0.22, a.y + 2, L + rand(0.05, 0.5) * H, clamp(H * 0.22, 9, 18), 0.4);
      if (f & FLAG.VENOM && chance(7)) this.mote(a.x + rand(-10, 10), a.y, L + rand(0.3, 0.9) * H, VENOM, 8);
      if (f & FLAG.REGEN && chance(2.5)) this.icon("p-heal", a.x + rand(-16, 16), a.y, H * rand(0.5, 0.9), 10);
      if (f & FLAG.HASTE && chance(10)) this.add({ s: "fx-streak", x: a.x - a.face * 14, y: a.y, h: L + rand(8, H * 0.8), vx: -a.face * 40, life: 0.3, size: 26, col: [1, 0.6, 0.3], add: 1, flip: a.face });
      if (f & FLAG.FROZEN && chance(4)) this.add({ s: "fx-star", x: a.x + rand(-12, 12), y: a.y, h: L + rand(5, H), life: 0.5, size: 10, grow: 0.2, col: FROST, add: 1 });
      if (art.runes && !(f & FLAG.BURN) && chance(3)) this.mote(a.x - a.face * 10, a.y, H * 0.8, art.runes, 6);
      if (art.boss) {
        const p = spot(a, "mouth");
        if (chance(a.rage ? 30 : 8)) this.ember(a.x + p.x, a.y, p.h);
        if (a.rage && chance(16)) this.flame(a.x + rand(-40, 40), a.y, rand(20, 90), rand(14, 24), 0.5);
        if (a.hp < 0.5 && chance(5)) this.puff(a.x + rand(-20, 20), a.y, 70, { size: 16, col: [0.3, 0.26, 0.26], life: 1.2, a: 0.4 });
        if (a.state === FOE.WINDUP && chance(30)) {
          const ang = rand(0, 6.28);
          this.add({ s: "fx-glow", x: a.x + p.x + Math.cos(ang) * 50, y: a.y, h: p.h + Math.sin(ang) * 50, vx: -Math.cos(ang) * 120, vh: -Math.sin(ang) * 120, life: 0.4, size: 10, grow: 0.4, col: a.ability === ABILITY.RAGE ? RAGE : FIRE, add: 1 });
        }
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
      if ((art.move === "gallop" || art.move === "roll") && a.moving > 0.5 && chance(8)) this.puff(a.x - a.face * 16, a.y, 2, { size: 8, col: DUST, life: 0.5, a: 0.4 });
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
          const hx = c.x + Math.sin(c.yaw) * 22, hy = c.y + Math.cos(c.yaw) * 14;
          this.burst(hx, hy, (c.art.fly || 0) * 0.6 + 24, [1, 0.5, 0.3], c.art.h > 68 ? 60 : 34, 0.2);
          for (let i = 0; i < 4; i++) this.spark(hx, hy, 24, [1, 0.6, 0.3], 90, 6);
        }
        continue;
      }
      driveCorpse(c, cdt);
      if (!c.down && c.die >= c.landAt) { c.down = true; this.thud(c); }
      if (c.art.melt && meltOf(c) > 0 && Math.random() < cdt * 30) this.mote(c.x + rand(-14, 14), c.y, rand(5, 50), NECRO, 9);
      if (c.art.boss && meltOf(c) > 0 && Math.random() < cdt * 40) this.ember(c.x + rand(-60, 60), c.y + rand(-20, 20), rand(5, 50));
    }
    this.corpses = this.corpses.filter((c) => c.die < c.span);

    const amb = this.reduced ? 0.4 : this.quality === "low" ? 0.4 : 1;
    const tick = (rate) => Math.random() < dt * rate * amb;
    for (const t of this.towers.values()) {
      t.age += dt;
      t.kick = Math.max(0, t.kick - dt * 4);
      t.jolt = Math.max(0, (t.jolt || 0) - dt * 2.5);
      t.pose.since += sdt;
      let hidden = 0;
      for (const e of this.enemies.values()) {
        const up = (t.y - e.y) * this._k;
        // only when the tower body covers a real share of the enemy
        if (!e.art.fly && up > 4 && up < t.top - e.art.h * 0.35 && Math.abs(e.x - t.x) < t.half * 0.85 + (e.art.boss ? 30 : 0)) {
          if (e.art.boss) hidden = 2; else { hidden ||= 1; e.behind = true; }
        }
      }
      t.fade += ((hidden === 2 ? 0.45 : hidden ? 0.66 : 1) - t.fade) * Math.min(1, dt * 8);
      const lv = t.lv;
      if (t.off > 0) {
        if (chance(8)) this.flame(t.x + rand(-20, 20), t.y + 4, rand(10, t.top * 0.7), rand(14, 22), 0.6);
        if (chance(6)) this.puff(t.x, t.y, t.top * 0.8, { size: 16, col: [0.25, 0.22, 0.22], life: 1.4, a: 0.55, vh: 30 });
        continue;
      }
      if (t.kind === BANNER && tick(5)) this.add({ s: "fx-star", x: t.x + rand(-26, 26), y: t.y + rand(-8, 10), h: rand(10, t.top), vh: 18, life: 1.2, size: rand(6, 11), grow: 0.2, col: GOLD, add: 1, fadeIn: 0.3 });
      if (t.kind === MAGE && tick(5)) { const p = this.on(t, ...lv.at); this.mote(p.x + rand(-14, 14), t.y, p.h + rand(-10, 10), lv.col); }
      if (lv.rays && tick(4)) this.mote(t.x + rand(-30, 30), t.y + 6, rand(0, t.top * 0.7), lv.col, 8);
      for (const [u, v] of lv.smoke || []) if (tick(3.5)) {
        const p = this.on(t, u, v);
        this.add({ s: "fx-smoke" + ((Math.random() * 3) | 0), x: p.x, y: t.y, h: p.h, vx: rand(5, 11), vh: rand(14, 22), life: rand(1.6, 2.4), size: 8, grow: 3.4, col: t.tier === 3 ? [0.65, 0.85, 0.5] : [0.85, 0.82, 0.8], a: 0.4, rot: rand(0, 6), vr: 0.4, fadeIn: 0.15 });
      }
      for (const [u, v] of lv.fizz || []) if (tick(7)) { const p = this.on(t, u, v); this.mote(p.x + rand(-6, 6), t.y, p.h, lv.col, 6); }
      for (const [u, v] of lv.fire || []) if (tick(2)) { const p = this.on(t, u, v); this.ember(p.x, t.y, p.h + 4); }
      if (lv.leaves && tick(1.5)) this.add({ s: "fx-leaf", x: t.x + rand(-25, 25), y: t.y + 8, h: t.top * 0.85, vx: rand(5, 18), vh: -16, life: 3, size: 6, col: [0.6, 0.9, 0.35], vr: 3, fadeIn: 0.1 });
      if (lv.mist && tick(3)) this.puff(t.x + rand(-30, 30), t.y + rand(0, 14), 4, { size: 18, col: [0.8, 0.92, 1], life: 1.8, a: 0.3, vh: 3 });
      if (lv.coins && tick(4)) { const p = this.on(t, ...lv.coins); this.add({ s: "fx-star", x: p.x + rand(-25, 25), y: t.y, h: p.h + rand(-6, 10), life: 0.6, size: 12, grow: 0.2, col: GOLD, add: 1 }); }
      if (lv.arcs && tick(3)) {
        const p = this.on(t, ...lv.at), ang = rand(3.4, 6.0);
        this.beams.push({ type: "zap", x: p.x, y: t.y, h: p.h, x2: p.x + Math.cos(ang) * 26, y2: t.y, h2: p.h - Math.sin(ang) * 26, age: 0, life: 0.14, seed: rand(0, 100), w: 0.45 });
      }
      if (t.buff > 0 && tick(1.2)) this.add({ s: "p-haste", x: t.x + rand(-22, 22), y: t.y + 10, h: 10, vh: 22, life: 1, size: 8, a: 0.8, fadeIn: 0.3 });
    }

    for (const z of this.zones) {
      const n = z.r / 50;
      if (z.kind === 1) {
        if (chance(13 * n)) { const ang = rand(0, 6.28), r = Math.sqrt(Math.random()) * z.r * 0.75; this.flame(z.x + Math.cos(ang) * r, z.y + Math.sin(ang) * r * 0.75, 0, rand(12, 20), rand(0.4, 0.7)); }
        if (chance(8)) this.ember(z.x + rand(-z.r, z.r) * 0.6, z.y, 10);
      } else {
        if (chance(4.5 * n)) this.add({ s: "fx-cloud", x: z.x + rand(-z.r, z.r) * 0.6, y: z.y + rand(-z.r, z.r) * 0.4, h: rand(6, 12), vx: rand(-8, 8), vh: 4, life: 1.6, size: rand(30, 42), grow: 1.3, col: [0.55, 0.82, 0.32], a: 0.3, fadeIn: 0.3, flip: Math.random() < 0.5 ? -1 : 1 });
        if (chance(10)) this.mote(z.x + rand(-z.r, z.r) * 0.7, z.y + rand(-z.r, z.r) * 0.5, 4, VENOM, 8);
      }
    }

    for (const b of this.beams) {
      b.age += sdt;
      if (b.src && this.enemies.get(b.src.uid) === b.src) { const p = spot(b.src, "mouth"); b.x = b.src.x + p.x; b.y = b.src.y; b.h = p.h; }
      if (b.type === "breath" && live && b.age < b.life * 0.85) for (b.emit += sdt * 70; b.emit >= 1; b.emit--) {
        const T = rand(0.3, 0.42), tongue = Math.random() < 0.3;
        this.add({ s: tongue ? "fx-fire" : "fx-smoke" + ((Math.random() * 3) | 0), x: b.x, y: b.y, h: b.h, vx: (b.x2 - b.x + rand(-20, 20)) / T, vy: (b.y2 - b.y + rand(-12, 12)) / T, vh: (b.h2 - b.h + rand(-14, 14)) / T,
          life: T, size: tongue ? 16 : 12, grow: 2.8, col: tongue ? [1, 0.9, 0.8] : [1, rand(0.35, 0.6), 0.12], add: tongue ? 0.4 : 0.75, a: tongue ? 0.8 : 0.5, rot: rand(0, 6), vr: rand(-4, 4), fadeIn: 0.2 });
        if (Math.random() < 0.3) this.spark(b.x2 + rand(-20, 20), b.y2, b.h2, FIRE, 110, 7, 0.6);
      }
    }
    this.beams = this.beams.filter((b) => b.age < b.life);

    if (live) for (const m of this.liveShots) {
      const p = this.shotPos(m, this.shotU(m));
      const trail = (col, size, life = 0.28) => often(1) && this.add({ s: "fx-glow", x: p.x + rand(-2, 2), y: p.y, h: p.h + rand(-2, 2), life, size, grow: 0.2, col, add: 1 });
      if (m.shard) continue;
      if (m.kind === CATAPULT && m.level === 4) {
        trail(FIRE, 26);
        if (often(0.7)) this.puff(p.x, p.y, p.h, { size: 8, col: [0.35, 0.32, 0.3], life: 0.7, sp: 5, vh: 6, a: 0.5 });
        if (often(0.5)) this.spark(p.x, p.y, p.h, FIRE, 25, 5);
      } else if (m.kind === MAGE) {
        const col = m.level === 3 ? FROST : ARCANE;
        trail(col, m.freeze ? 24 : 16);
        if (often(0.4)) this.add({ s: "fx-star", x: p.x, y: p.y, h: p.h, vh: -20, life: 0.4, size: 10, grow: 0.2, col, add: 1 });
      } else if (m.kind === ALCHEMIST) {
        if (often(0.6)) this.spark(p.x, p.y, p.h, m.level === 3 ? VENOM : FIRE, 20, 6, 0.35);
      } else if (m.kind === ARCHER && m.level === 4 && often(0.5)) trail(VENOM, 8, 0.2);
      else if (m.kind === BALLISTA && m.level === 3) trail([1, 0.7, 0.3], 18, 0.25);
    }
  },

  // ---------- drawing ----------
  drawTower(t, alpha = 1, ghost = false) {
    const pop = ghost || this.reduced ? 1 : t.age < 0.45 ? Math.max(0.05, easeOutBack(t.age / 0.45)) : 1;
    const heavy = t.kind === CATAPULT || t.kind === BALLISTA;
    const kick = this.reduced || ghost ? 0 : Math.sin(t.kick * Math.PI) * (heavy ? 0.35 : t.kind === MAGE ? -0.8 : 0.6);
    const off = !ghost && t.off > 0;
    const st = ghost ? (t.valid ? this.style(0.85, 1, 0.85, alpha) : this.style(1, 0.5, 0.45, alpha))
      : off ? this.style(0.75, 0.68, 0.66, alpha, 0, 0, tint(TINT.ASH, 0.45)) : this.style(1, 0.985, 0.95, alpha, 0, t.kind === MAGE ? t.kick * 0.12 : 0);
    const grow = 0.6 + 0.4 * pop;
    const jolt = t.jolt && !this.reduced ? Math.sin(t.jolt * 40) * 4 * t.jolt : 0;
    if (t.lv.sway && !ghost) this.waving(t, pop, st);
    else this.stand(t.s, t.x + jolt, t.y, 0, t.sc * grow, st, { fy: (pop / grow) * (1 - kick * 0.04), fx: 1 + kick * 0.025, skew: -(t.dir || 1) * kick * 2.5 });
    if (t.lv.rig) {
      const z = this._z * t.sc * grow, X = this.sx(t.x + jolt), Y = this.sy(t.y);
      const pose = ghost ? {} : this.reduced ? { face: t.pose.face } : t.pose;
      for (const p of rigParts(this.S, t.key, t.lv.rig, pose).parts) {
        const [a, b, c, d] = partCorners(p);
        this.batch.quad(X + a[0] * z, Y + a[1] * z, X + b[0] * z, Y + b[1] * z, X + c[0] * z, Y + c[1] * z, X + d[0] * z, Y + d[1] * z, p.s.u0, p.s.v0, p.s.u1, p.s.v1, st);
      }
    }
    if (ghost || t.age < 0.3) return;
    const T = this.reduced ? 0 : this.time;
    if (!off) for (const [u, v, s] of t.lv.fire || []) {
      const p = this.on(t, u, v), f = 1 + Math.sin(T * 13 + u * 9 + t.ph) * 0.12;
      this.air("fx-fire", p.x, t.y, p.h + s * 0.45, s * f, s * 1.35 * (2 - f), this.style(1, 1, 1, 0.9 * alpha, 0.6));
    }
  },

  waving(t, pop, st) {
    const s = t.s, z = this._z, sc = t.sc * pop;
    const w = s.w * sc * z, hh = s.h * sc * z;
    const X = this.sx(t.x) - w * s.ax, Y = this.sy(t.y) - hh * s.ay;
    const [b0, b1] = t.lv.sway, mid = (b0 + b1) / 2, half = (b1 - b0) / 2;
    const rows = 12, amp = this.reduced ? 0 : (t.lv.leaves ? 1.2 : 1.8) * z;
    const off = (v) => Math.sin(this.time * 3.2 + v * 7 + t.ph) * amp * clamp(1.3 - Math.abs(v - mid) / half, 0, 1);
    for (let j = 0; j < rows; j++) {
      const v0 = j / rows, v1 = (j + 1) / rows, o0 = off(v0), o1 = off(v1);
      this.batch.quad(X + o0, Y + hh * v0, X + w + o0, Y + hh * v0, X + w + o1, Y + hh * v1, X + o1, Y + hh * v1, s.u0, lerp(s.v0, s.v1, v0), s.u1, lerp(s.v0, s.v1, v1), st);
    }
  },

  drawTowerGlow(t) {
    const lv = t.lv, T = this.reduced ? 0 : this.time, dk = this.dusk;
    if (t.age < 0.3) return;
    if (this.ward > 0 && t.kind !== BANNER) {
      const a = Math.min(1, this.ward) * (0.35 + Math.sin(T * 4 + t.ph) * 0.1);
      this.air("fx-range", t.x, t.y, t.top * 0.45, t.half * 3.2, t.top * 1.5, this.style(1, 0.9, 0.55, a, 0.8));
    }
    if (t.off > 0) {
      for (let i = 0; i < 3; i++) {
        const ang = T * 4 + i * 2.1;
        this.air("p-star", t.x + Math.cos(ang) * 22, t.y, t.top + 10 + Math.sin(ang) * 6, 15, 15, this.style());
      }
      return;
    }
    if (t.rank > 0) for (let i = 0; i < Math.min(5, t.rank); i++) {
      const n = Math.min(5, t.rank);
      this.air("p-star", t.x + (i - (n - 1) / 2) * 11, t.y + 22, 0, 11, 11, this.style());
    }
    if (!lv.col) return;
    const [r, g, b] = lv.col;
    const pulse = 0.75 + Math.sin(T * 3 + t.ph) * 0.15 + t.kick * 0.6;
    const soft = t.kind === BANNER || lv.rays ? 0.22 : lv.mist || lv.arcs ? 0.28 : 0.4;
    for (const [u, v, s] of lv.glow || []) {
      const p = this.on(t, u, v), sz = s * 1.7 * (1 + t.kick * 0.3);
      this.air("fx-glow", p.x, t.y, p.h, sz, sz, this.style(r, g, b, Math.min(1, soft * pulse * (0.8 + dk * 0.6)), 1));
    }
    if (lv.rays) {
      const p = this.on(t, 0.5, 0.3);
      this.air("fx-burst", p.x, t.y, p.h, 120, 120, this.style(r, g, b, 0.16 + dk * 0.12, 1), T * 0.25);
    }
    if (lv.orbit) {
      const p = this.on(t, ...lv.at);
      for (let i = 0; i < lv.orbit; i++) {
        const ang = T * 1.8 + t.ph + (i / lv.orbit) * 6.28, R = 20 + t.tier * 3;
        const x = p.x + Math.cos(ang) * R, h = p.h + Math.sin(ang) * R * 0.35;
        this.air("fx-glow", x, t.y, h, 16, 16, this.style(r, g, b, 0.8, 1));
        if (t.tier === 3) this.air("fx-shard", x, t.y, h, 12, 6, this.style(1, 1, 1, 0.95, 0.2), 1.57);
        else this.air("fx-dot", x, t.y, h, 4, 4, this.style(1, 0.9, 1, 0.9, 1));
      }
    }
  },

  // Poses every creature in view onto the shared sheet.
  enlistAll() {
    const C = this.crowd, low = this.quality === "low", mid = this.quality === "medium";
    // past a budget of triangles, look-alikes in step share one rendering,
    // then each is redrawn every second or third frame, and last the
    // sharing grows coarser
    const budget = low ? 60000 : mid ? 120000 : 240000;
    let want = 0;
    for (const a of this.enemies.values()) want += a.model.index.length / 3;
    for (const a of this.soldiers.values()) want += a.model.index.length / 3;
    for (const c of this.corpses) want += c.model.index.length / 3;
    this.horde = want > budget * (this.horde ? 0.8 : 1);
    C.clock = (C.clock || 0) + (this.simDt || 0);
    const gather = (share) => {
      C.begin(share);
      for (const a of this.enemies.values()) enlist(this, a);
      for (const a of this.soldiers.values()) enlist(this, a);
      for (const c of this.corpses) enlist(this, c, c.gone ? 0 : meltOf(c));
      return C.tris();
    };
    const share = this.horde ? (this.coarse ? 2 : 1) : 0;
    let tris = gather(share);
    if (share === 1 && tris > budget * 2.5) { this.coarse = true; tris = gather(2); }
    else if (share === 2 && tris < budget * 1.1) { this.coarse = false; tris = gather(1); }
    else if (!share) this.coarse = false;
    const was = this.every || 1, over = tris / budget;
    const every = !this.horde ? 1 : over > (was > 2 ? 1.7 : 2) ? 3 : over > (was > 1 ? 0.85 : 1) ? 2 : 1;
    this.every = every;
    const n = C.items.length;
    // cells are drawn a little larger than shown, which smooths their edges
    const q = low ? 1.0 : mid ? 1.2 : 1.5;
    C.render(q * (n > 90 ? 0.75 : n > 50 ? 0.88 : 1), every);
  },

  drawUnit(a, v, ghosted) {
    const f = a.flags || 0, art = a.art;
    if (a.state === FOE.BONES && !a.ally) {
      drawCreature(this, a, this.style(1, 1, 1, v, 0, 0, tint(TINT.ARCANE, 0.35 * clamp(1 - a.timer / 2.6, 0, 1))));
      return;
    }
    const l = a.ally || art.fly ? 1 : lerp(0.35, 1, clamp(a.d / 70, 0, 1));
    let tn = 0, alpha = v;
    const k = art.boss ? 0.4 : 1;
    if (f & FLAG.FROZEN) tn = tint(TINT.FROST, 0.45);
    else if (a.slow > 0) tn = tint(TINT.FROST, 0.2 * k);
    else if (f & FLAG.BURN) tn = tint(TINT.BURN, (0.13 + Math.sin(this.time * 20 + a.ph) * 0.04) * k);
    else if (f & FLAG.VENOM) tn = tint(TINT.VENOM, 0.14 * k);
    else if (a.mended > 0) tn = tint(a.ally ? TINT.HOLY : TINT.MEND, a.mended * 0.5);
    else if (a.rage) tn = tint(TINT.RAGE, 0.18 + Math.sin(this.time * 6) * 0.08);
    else if (f & FLAG.HASTE) tn = tint(TINT.RAGE, 0.15);
    if (!a.ally) {
      if (a.state === FOE.WINDUP && art.boss) tn = tint(a.ability === ABILITY.RAGE ? TINT.RAGE : TINT.BURN, 0.12 + clamp(1 - a.timer / 1.6, 0, 1) * 0.25);
      if (a.state === FOE.RISE) {
        const u = clamp(1 - a.timer / 0.8, 0, 1);
        alpha *= Math.min(1, u * 2.5);
        tn = tint(art.fly ? TINT.RAGE : TINT.ARCANE, 0.7 * (1 - u));
      }
    }
    drawCreature(this, a, this.style(l, l * 0.98, l * 0.95, alpha, 0, a.flash * (art.boss ? 0.22 : 0.5), tn));
    if (ghosted) return;
    if (f & FLAG.FROZEN && !art.fly) {
      const s = this.S["p-ice"];
      this.stand(s, a.x, a.y + 4, 0, (art.h * 0.8) / s.w, this.style(1, 1, 1, 0.6 * alpha, 0.1), { fy: 0.7 });
    }
  },

  drawCorpse(c) {
    if (c.gone) { drawCreature(this, c, this.style(1, 1, 1, clamp((c.span - c.die) / 0.3, 0, 1))); return; }
    const u = clamp(c.die / c.span, 0, 1), dim = 1 - 0.25 * clamp((c.die - c.fallLen * 0.5) / 0.8, 0, 1);
    const tn = c.cause === D_FIRE ? tint(TINT.ASH, 0.55 * Math.min(1, c.die * 3)) : c.cause === D_POISON ? tint(TINT.VENOM, 0.45) : c.art.melt ? tint(TINT.ARCANE, 0.3 + u * 0.5) : 0;
    drawCreature(this, c, this.style(dim, dim, dim, 1, 0, Math.max(0, 0.6 - c.die * 4), tn));
  },

  drawGroundFx() {
    const T = this.reduced ? 0 : this.time;
    for (const t of this.towers.values()) if (t.kind === BANNER) {
      const r = t.range || 140;
      this.flat("fx-glow", t.x, t.y, r * 2, r * 2, this.style(1, 0.75, 0.3, 0.14 + (t.tier === 3 ? 0.08 : 0) + Math.sin(T * 2) * 0.04, 1));
      if (t.tier === 3) this.flatRot("fx-sigil", t.x, t.y, 130, T * 0.3, this.style(1, 0.8, 0.4, 0.22, 1));
    }
    for (const z of this.zones) {
      const a = Math.min(1, z.t / 0.6, (z.life - z.t) / 0.2 + 0.2), R = z.r * 2.3;
      if (z.kind === 1) {
        this.flat("fx-scorch", z.x, z.y, R, R * 0.8, this.style(1, 1, 1, 0.55 * a));
        this.flat("fx-glow", z.x, z.y, R * 1.2, R, this.style(1, 0.45, 0.1, (0.4 + Math.sin(T * 9 + z.id) * 0.08) * a, 1));
      } else {
        this.flat("fx-frost", z.x, z.y, R, R * 0.8, this.style(0.45, 0.7, 0.15, 0.6 * a));
        this.flat("fx-glow", z.x, z.y, R * 1.2, R, this.style(0.4, 0.9, 0.15, 0.25 * a, 1));
      }
    }
    for (const a of this.enemies.values()) {
      if (a.art.aura && !a.art.fly) {
        const [r, g, b] = a.art.aura, s = 60 + Math.sin(T * 3 + a.ph) * 5;
        this.flat("fx-glow", a.x, a.y, s * 1.3, s, this.style(r, g, b, 0.35, 1));
        this.flatRot("fx-sigil", a.x, a.y, s, T * 0.8, this.style(r, g, b, 0.4, 1));
      }
      if (a.elite || a.art.loot) {
        const [r, g, b] = a.elite ? a.elite.col : GOLD, s = Math.max(54, a.art.h * 1.15) + Math.sin(T * 4 + a.ph) * 5;
        this.flat("fx-glow", a.x, a.y, s * 1.5, s * 1.1, this.style(r, g, b, 0.55, 1));
        this.flat("fx-ring", a.x, a.y, s, s * 0.7, this.style(r, g, b, 0.85, 1));
      }
      if (a.marked) {
        const s = Math.max(46, a.art.h * 0.95);
        this.flatRot("fx-sigil", a.x, a.y, s, T * 2.5, this.style(1, 0.3, 0.22, 0.75, 1));
      }
      if (a.elite?.champ) this.flatRot("fx-sigil", a.x, a.y, a.art.h * 1.5, -T * 0.8, this.style(1, 0.75, 0.25, 0.6, 1));
      if (a.rage) this.flat("fx-glow", a.x, a.y, 220, 150, this.style(1, 0.3, 0.1, 0.45 + Math.sin(T * 6) * 0.1, 1));
      if (a.state === FOE.WINDUP) {
        const u = clamp(1 - a.timer / (WINDUP[a.ability] || 1), 0, 1);
        const blink = 0.6 + Math.sin(this.time * 18) * 0.25;
        if (a.art.boss) {
          this.flat("fx-range", a.x, a.y, 260, 190, this.style(1, 0.3, 0.15, 0.7 * blink, 0.5));
          this.flat("fx-glow", a.x, a.y, 260 * u, 190 * u, this.style(1, 0.35, 0.1, 0.6, 1));
        }
        if (a.aim) {
          this.flat("fx-range", a.aim.x, a.aim.y, 130, 95, this.style(1, 0.25, 0.15, blink, 0.5));
          this.flat("fx-ring", a.aim.x, a.aim.y, 150 * (1.4 - u * 0.6), 110 * (1.4 - u * 0.6), this.style(1, 0.4, 0.2, 0.9, 1));
          for (let i = 1; i < 8; i++) {
            const q = (i + ((this.time * 3) % 1)) / 9;
            this.flat("fx-dot", lerp(a.x, a.aim.x, q), lerp(a.y, a.aim.y, q), 9, 7, this.style(1, 0.35, 0.2, 0.85, 0.6));
          }
        }
      }
    }
    const sel = this.towers.get(this.selected);
    if (sel && sel.kind === BARRACKS) {
      this.flat("fx-ring", sel.rx, sel.ry, 70, 50, this.style(0.5, 0.75, 1, 0.9, 1));
      if (this.rallying) for (const [li, R] of this.lanes.entries()) for (let d = 0; d < R.len; d += 22) {
        const p = this.along(d, R);
        if (Math.hypot(p.x - sel.x, p.y - sel.y) >= sel.range) continue;
        // shared stretches are marked once
        if (li > 0 && this.lanes.slice(0, li).some((O) => O.some((o) => Math.abs(o.x - p.x) < 16 && Math.abs(o.y - p.y) < 16))) continue;
        const g = 0.75 + Math.sin(T * 6 - d * 0.05) * 0.25;
        this.flat("fx-dot", p.x, p.y, 17, 13, this.style(0.1, 0.2, 0.5, 0.7 * g));
        this.flat("fx-dot", p.x, p.y, 12, 9, this.style(0.6, 0.85, 1, g, 0.3));
      }
    }
  },

  // a decal spun in the ground plane
  flatRot(name, x, y, size, rot, st) {
    const s = this.S[name], c = Math.cos(rot) * size / 2, n = Math.sin(rot) * size / 2;
    const P = (u, v) => [this.sx(x + u * c - v * n), this.sy(y + (u * n + v * c) * 0.72)];
    const a = P(-1, -1), b = P(1, -1), d = P(1, 1), e = P(-1, 1);
    this.batch.quad(a[0], a[1], b[0], b[1], d[0], d[1], e[0], e[1], s.u0, s.v0, s.u1, s.v1, st);
  },

  drawPart(p) {
    const u = p.age / p.life;
    const size = p.size * lerp(1, p.grow, u);
    let a = p.add ? p.a * (1 - u) : p.a * Math.min(1, (1 - u) / 0.4);
    if (p.fadeIn) a = p.a * Math.min(1, u / p.fadeIn) * (1 - u);
    const s = this.S[p.s];
    this.air(s, p.x, p.y, p.h, size * (p.flip || 1), (size * s.h) / s.w, this.style(p.col[0], p.col[1], p.col[2], a, p.add), p.rot);
  },

  // a sprite stretched from one screen point to another; `slice` samples only
  // its middle column, which turns a round glow into an even beam
  // `root` is the height in the sprite, 0 to 1, that sits on the line.
  seg(name, x0, y0, x1, y1, w, st, slice, root = 0.5) {
    const s = this.S[name], dx = x1 - x0, dy = y1 - y0, n = Math.hypot(dx, dy) || 1;
    const ox = (dy / n) * w / 2, oy = (-dx / n) * w / 2;
    if (root !== 0.5) { const k = (root - 0.5) * 2; x0 += ox * k; x1 += ox * k; y0 += oy * k; y1 += oy * k; }
    const u0 = slice ? (s.u0 + s.u1) / 2 : s.u0, u1 = slice ? u0 : s.u1;
    this.batch.quad(x0 + ox, y0 + oy, x1 + ox, y1 + oy, x1 - ox, y1 - oy, x0 - ox, y0 - oy, u0, s.v0, u1, s.v1, st);
  },

  drawBeams() {
    const z = this._z;
    for (const b of this.beams) {
      if (b.age < 0 || b.type === "spike") continue;
      const u = b.age / b.life;
      const X0 = this.sx(b.x), Y0 = this.sy(b.y, b.h), X1 = this.sx(b.x2), Y1 = this.sy(b.y2, b.h2);
      const len = Math.hypot(X1 - X0, Y1 - Y0) || 1;
      if (b.type === "lance") {
        this.seg("fx-glow", X0, Y0, X1, Y1, 16 * z, this.style(1, 0.7, 0.3, (1 - u) * 0.7, 1), true);
        this.seg("fx-dot", X0, Y0, X1, Y1, 3 * z, this.style(1, 0.95, 0.8, 1 - u, 1), true);
      } else if (b.type === "zap") {
        const n = Math.max(3, Math.round(len / (16 * z))), nx = -(Y1 - Y0) / len, ny = (X1 - X0) / len;
        const flick = Math.floor(b.age * 30);
        const a = 1 - u * u;
        let px = X0, py = Y0;
        const pts = [[X0, Y0]];
        for (let i = 1; i <= n; i++) {
          const q = i / n, j = i === n ? 0 : Math.sin(b.seed * 7.1 + i * 12.9898 + flick * 78.233) * 11 * z * b.w;
          pts.push([lerp(X0, X1, q) + nx * j, lerp(Y0, Y1, q) + ny * j]);
        }
        for (const [w, col, al] of [[14, [1, 0.72, 0.22], 0.24], [6, [1, 0.86, 0.42], 0.6], [2.6, [1, 1, 0.9], 1]]) {
          const st = this.style(col[0], col[1], col[2], a * al, 1);
          for (let i = 1; i < pts.length; i++) {
            [px, py] = pts[i - 1];
            const ex = (pts[i][0] - px) * 0.08, ey = (pts[i][1] - py) * 0.08;
            this.seg(w > 3 ? "fx-glow" : "fx-dot", px - ex, py - ey, pts[i][0] + ex, pts[i][1] + ey, w * z * b.w * (w > 3 ? 1.6 : 1), st, true);
          }
        }
        if (b.w > 0.6) this.seg("fx-zap", X0, Y0, X1, Y1, Math.min(len * 0.6, 60 * z), this.style(1, 0.85, 0.45, a * 0.35, 1));
      } else if (b.type === "breath") {
        const a = Math.min(1, u * 6, (1 - u) * 4), reach = Math.min(1, u * 5);
        const ex = lerp(X0, X1, reach), ey = lerp(Y0, Y1, reach);
        const wob = 1 + Math.sin(this.time * 40) * 0.08;
        const wide = clamp(len * 0.62, 50 * z, 100 * z);
        // the painted jet leaves from 59% down the sprite; keep its flames rising
        const up = X1 < X0 ? -1 : 1;
        this.seg("fx-breath", X0, Y0, ex + (X1 - X0) * 0.12, ey + (Y1 - Y0) * 0.12, up * wide * wob, this.style(1, 0.95, 0.9, a, 0.25), false, 0.59);
        this.seg("fx-breath", X0, Y0, ex, ey, -up * wide * 0.7 / wob, this.style(1, 0.85, 0.6, a * 0.55, 0.9), false, 0.59);
        this.blit("fx-glow", X0, Y0, 36 * z, 36 * z, 0, this.style(1, 0.7, 0.3, a * 0.7, 1));
        if (reach >= 1) {
          this.blit("fx-glow", X1, Y1, 130 * z, 130 * z, 0, this.style(1, 0.5, 0.15, a * 0.6, 1));
          this.blit("fx-blast", X1, Y1, 74 * z * wob, 70 * z * wob, this.time * 2, this.style(1, 1, 1, a * 0.85, 0.35));
        }
      }
    }
  },

  drawShot(m) {
    const u = this.shotU(m);
    const p = this.shotPos(m, u), q = this.shotPos(m, Math.max(0, u - 0.04));
    const X = this.sx(p.x), Y = this.sy(p.y, p.h);
    let rot = Math.atan2(Y - this.sy(q.y, q.h), X - this.sx(q.x));
    if (u < 0.04) { const r = this.shotPos(m, u + 0.05); rot = Math.atan2(this.sy(r.y, r.h) - Y, this.sx(r.x) - X); }
    const z = this._z, c = Math.cos(rot), n = Math.sin(rot);
    const trail = (len, wd, col, a) => this.blit("fx-streak", X - c * len * z * 0.5, Y - n * len * z * 0.5, len * z, wd * z, rot, this.style(col[0], col[1], col[2], a, 1));
    const spr = (name, w, st, r = rot, h) => { const s = this.S[name]; this.blit(s, X, Y, w * z, (h ?? (w * s.h) / s.w) * z, r, st); };
    const halo = (col, w, a = 0.85) => this.blit("fx-glow", X, Y, w * z, w * z, 0, this.style(col[0], col[1], col[2], a, 1));
    const L = m.level;
    if (m.shard) { spr(L === 4 ? "p-bomb" : "p-rock", 11, this.style(), m.spin + u * 9); return; }
    if (m.kind === ARCHER) {
      if (m.mark) { trail(50, 10, [1, 0.3, 0.25], 0.9); halo([1, 0.35, 0.25], 26, 0.7); }
      if (L === 4) { trail(34, 7, VENOM, 0.8); spr("fx-arrow", 22, this.style(0.7, 1.2, 0.6), rot, 6); }
      else if (L === 3) { trail(50, 6, GOLD, 0.75); spr("fx-arrow", 30, this.style(), rot, 6.5); }
      else { trail(34, 5, [1, 0.95, 0.8], 0.55); spr("fx-arrow", 24, this.style(), rot, 6); }
    } else if (m.kind === BALLISTA) {
      if (L === 3) { trail(130, 20, [1, 0.65, 0.25], 0.9); halo([1, 0.7, 0.3], 40, 0.6); spr("fx-bolt", 58, this.style(1.1, 1, 0.8), rot, 13); }
      else if (L === 4) { trail(56, 8, [1, 0.8, 0.5], 0.7); spr("fx-bolt", 30, this.style(), rot, 7); }
      else { trail(80, 12, [1, 0.8, 0.5], 0.8); spr("fx-bolt", 40 + L * 3, this.style(), rot, 9); }
    } else if (m.kind === CATAPULT) {
      this.flat("fx-shadow", p.x, p.y, 18, 10, this.style(0, 0, 0, 0.3));
      if (L === 4) { trail(50, 20, FIRE, 0.8); halo(FIRE, 48); spr("p-bomb", 19, this.style(), m.spin + u * 8); }
      else { trail(36, 10, [1, 0.95, 0.85], 0.3); spr("p-rock", L === 3 ? 26 : 15 + L * 2, this.style(), m.spin + u * 7); }
    } else if (m.kind === ALCHEMIST) {
      this.flat("fx-shadow", p.x, p.y, 12, 7, this.style(0, 0, 0, 0.25));
      const col = L === 3 ? VENOM : FIRE;
      trail(30, 10, col, 0.6); halo(col, 30, 0.7);
      spr(L === 3 ? "p-flaskg" : L === 4 ? "p-pot" : "p-flask", L === 4 ? 13 : 13 + L, this.style(), m.spin + u * 10);
    } else if (m.kind === MAGE) {
      if (L === 3) {
        const k = m.freeze ? 1.5 : 1;
        trail(50 * k, 16 * k, FROST, 0.9); halo(FROST, 40 * k);
        spr("fx-shard", 26 * k, this.style(), rot, 13 * k);
      } else {
        trail(46, 15, ARCANE, 0.9); halo(ARCANE, 38 + L * 4);
        spr("fx-orb", 20 + L * 3, this.style(0.85, 0.65, 1, 1, 1), u * 12);
        halo([1, 0.9, 1], 12, 1);
      }
    }
  },

  drawBars(vis) {
    let boss = null;
    for (const a of this.enemies.values()) if (a.art.boss) boss = a;
    this.marksLeft = 8;
    const bar = (a) => {
      // keep the dragon's face clear of its escort's bars
      if (boss && !a.art.fly) {
        const up = (boss.y - a.y) * this._k + (a.art.h + 8);
        if (Math.abs(a.x - boss.x) < 72 && up > 0 && up < 140) return;
      }
      this.drawBar(a);
    };
    for (const a of this.soldiers.values()) bar(a);
    for (const a of this.enemies.values()) if (a !== boss && vis(a) > 0.5) bar(a);
    if (boss && vis(boss) > 0.5) this.drawBar(boss);
  },

  drawBar(a) {
    if (!a.ally && (a.state === FOE.BONES)) return;
    const boss = a.art.boss, f = a.flags || 0;
    const z = clamp(this._z, 0.75, 1.6);
    const top = (a.art.fly ? a.art.fly + a.art.h * 0.6 : a.art.h) + (boss ? 26 : 8);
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
      this.blit(s, this.sx(a.x), this.sy(a.y, top) - 22 * z, (k * s.w) / s.h, k, 0, this.style());
    } else if (marks.length) (marks.length > 3 ? marks.slice(-3) : marks).forEach((mk, i, all) => {
      const s = this.S[mk], k = (a.elite?.champ && i === 0 ? 20 : a.elite && i === 0 ? 15 : a.art.loot ? 16 : 10) * z;
      this.blit(s, this.sx(a.x) + (i - (all.length - 1) / 2) * (a.elite ? 14 : 11) * z, this.sy(a.y, top) - (a.elite || a.art.loot ? 11 : 8) * z, (k * s.w) / s.h, k, 0, this.style());
    });
    if (a.hp >= 0.999 && !boss && !a.elite && !a.art.loot) return;
    const champ = a.elite?.champ;
    const w = (boss ? 110 : champ ? 76 : a.ally ? 20 : clamp(a.art.h * 0.55, 22, 52)) * z, h = (boss ? 9 : champ ? 7 : a.ally ? 3 : 4) * z;
    const X = Math.round(this.sx(a.x) - w / 2), Y = Math.round(this.sy(a.y, top));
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
