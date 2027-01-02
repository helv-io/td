// Follows one battle through the snapshots and events the simulation sends,
// and keeps the tallies and the summary that deeds3.js judges. No DOM.
import { ROSTER_TOWERS, ROSTER_FOES, BOONS, WEATHER, AFFIXES } from "./roster.js";
import { UPGRADES } from "./campdefs.js";
import { EV, FLAG, CARAVAN, GEN_MAP, CHAMPION } from "./wire3.js";
import { LEGENDARY } from "./progress3.js";
import { T, TALLIES, SETS } from "./deeds3.js";

const TILE = 64;
const PHYS = 0, SIEGE = 1, MAGIC = 2, FIRE = 3, POISON = 4;
const PERK = { EXECUTE: 1, SKEWER: 2, WILDFIRE: 3, METEOR: 4 };
const METEOR_COST = 45, METEOR_R = 96, WILDFIRE_R = 60, DEEP = 6;
// Player actions worth a look before and after.
const BUILD = 2, UPGRADE = 3, SELL = 4, WAVE = 5, METEOR = 12, GUARD = 13, SPEC = 14, CHOOSE = 16, CHEST = 17;
export const WATCHED = new Set([BUILD, UPGRADE, SELL, WAVE, METEOR, GUARD, SPEC, CHOOSE, CHEST]);
const KNOWN = new Set(TALLIES);
const PURSE = BOONS.findIndex((b) => b.key === "purse");
const bits = (m) => { let n = 0; for (let i = 0; i < ROSTER_TOWERS.length; i++) if (m & (1 << i)) n++; return n; };
const near = (ax, ay, bx, by, r) => (ax - bx) ** 2 + (ay - by) ** 2 <= r * r;
const heavy = (f, kind) => !!ROSTER_FOES[kind]?.heavy || kind === CARAVAN || f?.affix === CHAMPION;

export const blankBattle = () => ({
  mode: "", stage: -1, variant: -1, map: 0, diff: 0, depth: 0, endless: false,
  wave: 0, cleared: 0, over: false, won: false, lost: false, lives: 0, leaked: 0, gold: 0, time: 0,
  built: ROSTER_TOWERS.map(() => 0), builds: 0, upgrades: 0, sold: 0, meteors: 0, guards: 0,
  kinds: 0, specs: 0, rank: 0, aura: 0, unlocked: 0,
  clean: 0, streak: 0, dragons: 0, swiftest: Infinity,
  met: ROSTER_FOES.map(() => false),
  crush: 0, zap: 0, frozen: 0, blast: 0, smote: 0, hushed: 0, warded: 0, wasted: 0, broke: 0,
});

export class DeedTracker {
  // `off` keeps a sandbox battle from counting.
  constructor({ off = false } = {}) {
    this.off = off;
    this.b = blankBattle();
    this.out = { tally: {}, best: {}, marks: new Set() };
    this.dirty = false;
    this.seq = 0;
    this.prev = null;
    this.foes = new Map();
    this.towers = new Map();
    this.bones = [];
    this.began = -1;
    this.echoes = 0;
    this.wave = null;
  }

  add(k, n = 1) {
    if (!(n > 0) || !KNOWN.has(k)) return;
    this.out.tally[k] = (this.out.tally[k] || 0) + n;
    this.dirty = true;
  }
  best(k, n) {
    if (!(n > (this.out.best[k] || 0))) return;
    this.out.best[k] = n;
    this.dirty = true;
  }
  mark(k) { if (!this.out.marks.has(k)) { this.out.marks.add(k); this.dirty = true; } }
  top(k, n) { if (n > this.b[k]) { this.b[k] = n; this.dirty = true; } }
  bump(k) { this.b[k]++; this.dirty = true; }

  // What has gathered since the last call.
  take() {
    const o = this.out;
    this.out = { tally: {}, best: {}, marks: new Set() };
    return { tally: o.tally, best: o.best, marks: [...o.marks] };
  }

  // Runs the player action `a` through `send`, looking at the battle on both
  // sides of it so that its outcome is known exactly. `look` returns
  // [world, hud].
  act(a, send, look) {
    if (this.off || !WATCHED.has(a) || this.b.over) return send();
    const [w0, h0] = look();
    if (!w0 || !h0) return send();
    this.see(w0, h0);
    const r = send();
    const [w1, h1] = look();
    if (w1 && h1) this.see(w1, h1, [], a);
    return r;
  }

  // One look at the battle. `cues` are the simulation's sound cues and
  // `did` the action that led here, when known.
  see(world, hud, cues = [], did = 0) {
    if (this.off || !world || !hud || this.b.over) return;
    const b = this.b, now = world.time || 0, prev = this.prev;
    if (!prev) this.open(hud);
    const events = [];
    for (const e of world.events || []) if (e.seq > this.seq) { events.push(e); this.seq = e.seq; }

    // foes first seen now, so that a death in this batch finds them
    for (const e of world.enemies) {
      if (this.foes.has(e.uid)) continue;
      this.foes.set(e.uid, { ...e, at: now });
      if (e.kind < ROSTER_FOES.length && !b.met[e.kind]) { b.met[e.kind] = true; this.dirty = true; }
    }

    const cast = this.castMeteor(hud, prev, events, cues, did);
    this.readEvents(events, world, now, cast, did === METEOR);
    if (cast) {
      this.bump("meteors");
      this.add("meteors");
      if (did === METEOR && prev.alive === 0) this.bump("wasted");
    }

    this.readTowers(world);
    this.readFoes(world);
    if (prev) this.readPurse(hud, prev, events, did, cast);
    this.readWaves(hud, now);
    this.readRun(hud);

    b.wave = hud.wave; b.lives = hud.lives; b.leaked = hud.leaked; b.gold = hud.gold;
    if (this.began >= 0) b.time = now - this.began;
    this.prev = {
      gold: hud.gold, lives: hud.lives, wave: hud.wave, active: !!hud.waveActive, countdown: hud.countdown, phase: hud.phase,
      charges: hud.quest ? hud.quest.charges : 0, alive: world.enemies.length, ward: world.ward || 0, leaked: hud.leaked,
    };
    if (hud.phase === 1 || hud.phase === 2) this.close(hud);
  }

  open(hud) {
    const b = this.b, q = hud.quest;
    b.mode = q ? (q.variant === LEGENDARY ? "legend" : "quest") : hud.run ? "run" : "quick";
    if (q) { b.stage = q.stage; b.variant = q.variant; }
    b.map = hud.map; b.diff = hud.diff; b.endless = !hud.maxWave;
    if (b.mode === "run") b.depth = Math.max(0, hud.map - GEN_MAP);
  }

  close(hud) {
    const b = this.b;
    b.over = true; b.won = hud.phase === 1; b.lost = !b.won;
    if (b.won && hud.leaked === 0) this.add("flawless");
    if (b.won && b.mode === "legend" && SETS.legend[b.map]) this.mark(SETS.legend[b.map]);
    this.dirty = true;
  }

  // ---------- spells and purse ----------
  castMeteor(hud, prev, events, cues, did) {
    if (!prev) return false;
    if (did === METEOR) {
      const cast = hud.quest ? hud.quest.charges < prev.charges : prev.phase === 0 && prev.gold >= METEOR_COST;
      if (cast) this.echoes++;
      return cast;
    }
    if (did) return false;
    // the cue of a cast already counted arrives with the next frame
    let stray = 0;
    for (const c of cues) if (c === "meteor") { if (this.echoes > 0) this.echoes--; else stray++; }
    // cast some other way than through act()
    return hud.quest ? events.some((e) => e.kind === EV.PERK && e.arg === PERK.METEOR) : stray > 0;
  }

  readPurse(hud, prev, events, did, cast) {
    let gain = hud.gold - prev.gold;
    const warded = events.some((e) => e.kind === EV.WARD);
    if (warded) {
      this.bump("guards");
      this.add("guards");
      this.add("mended", hud.lives - prev.lives);
    }
    if (did === SELL) return;
    if (did === METEOR && cast && !hud.quest) gain += METEOR_COST;
    else if (did === BUILD || did === UPGRADE || did === SPEC || did === GUARD) {
      if (gain < 0 && hud.gold === 0) this.bump("broke");
      return;
    }
    if (did === METEOR && cast && hud.gold === 0 && prev.gold > 0) this.bump("broke");
    if (did === WAVE && hud.wave === prev.wave + 1 && prev.wave > 0 && !prev.active && prev.countdown > 0.5) this.add("early", gain);
    this.add("gold", gain);
  }

  // ---------- waves ----------
  readWaves(hud, now) {
    const b = this.b;
    // a wave that ended since the last look
    if (this.wave && (hud.wave > this.wave.n || !hud.waveActive) && !(hud.phase === 2 && hud.wave === this.wave.n)) this.cleared(hud);
    if (hud.wave > 0 && hud.waveActive && (!this.wave || this.wave.n !== hud.wave)) {
      if (this.began < 0) this.began = now;
      this.wave = { n: hud.wave, leaked: this.b.leaked, sky: hud.run?.weather || 0 };
      if (b.endless) {
        this.best("wave", hud.wave);
        if (b.mode === "run" && b.diff === 2) this.best("hard", hud.wave);
        if (b.mode === "run" && b.depth >= DEEP) this.best("deep", hud.wave);
      }
      this.dirty = true;
    }
  }

  cleared(hud) {
    const b = this.b, w = this.wave;
    this.wave = null;
    b.cleared = w.n;
    // leaks belong to the wave that just ended
    if (hud.leaked === w.leaked) {
      b.streak++;
      b.clean = Math.max(b.clean, b.streak);
      this.best("streak", b.streak);
    } else b.streak = 0;
    if (w.sky > 0 && WEATHER[w.sky]) this.mark(`sky_${WEATHER[w.sky].key}`);
    if (b.mode === "legend") this.best("legend", w.n);
    this.dirty = true;
  }

  readRun(hud) {
    const r = hud.run;
    if (this.b.mode !== "run" || !r) return;
    this.best("score", r.score);
    this.top("unlocked", bits(r.unlocked));
    let held = 0;
    (r.taken || []).forEach((n, i) => {
      if (!n || i === PURSE || !BOONS[i]) return;
      held += n;
      this.mark(`relic_${BOONS[i].key}`);
    });
    this.best("relics", held);
  }

  // ---------- towers ----------
  readTowers(world) {
    const b = this.b, seen = new Map();
    let changed = world.towers.length !== this.towers.size;
    for (const t of world.towers) {
      const o = this.towers.get(t.id);
      const same = o && o.kind === t.kind && o.col === t.col && o.row === t.row && t.tier >= o.tier;
      if (same && o.tier === t.tier && o.rank === (t.rank || 0) && o.range === t.range) { seen.set(t.id, o); continue; }
      changed = true;
      const from = same ? o.tier : 0;
      if (!same) {
        if (o) this.bump("sold");
        b.built[t.kind] = (b.built[t.kind] || 0) + 1;
        this.bump("builds");
      }
      if (t.tier > from) {
        b.upgrades += Math.min(t.tier, 3) - Math.min(from, 3);
        this.dirty = true;
        if (t.tier > 2) { const u = UPGRADES[t.kind * 2 + t.tier - 3]; if (u) this.mark(`spec_${u.key}`); }
      }
      if ((t.rank || 0) > (same ? o.rank : 0)) { b.upgrades += t.rank - (same ? o.rank : 0); this.top("rank", t.rank); }
      seen.set(t.id, { kind: t.kind, tier: t.tier, col: t.col, row: t.row, rank: t.rank || 0, range: t.range });
    }
    if (!changed) return;
    for (const id of this.towers.keys()) if (!seen.has(id)) this.bump("sold");
    this.towers = seen;
    this.top("kinds", new Set(world.towers.map((t) => t.kind)).size);
    this.top("specs", world.towers.filter((t) => t.tier > 2).length);
    for (const f of world.towers) {
      if (f.kind !== T.banner) continue;
      const r = (f.range || ROSTER_TOWERS[T.banner].tiers[f.tier].range) + 0.01;
      this.top("aura", world.towers.filter((t) => t.kind !== T.banner && t.buff > 0 && near(f.x * TILE, f.y * TILE, t.x * TILE, t.y * TILE, r)).length);
    }
  }

  // ---------- foes ----------
  readFoes(world) {
    let frozen = 0;
    for (const e of world.enemies) {
      const f = this.foes.get(e.uid);
      f.x = e.x; f.y = e.y; f.state = e.state; f.affix = e.affix; f.flags = e.flags;
      if (e.flags & FLAG.FROZEN) frozen++;
    }
    this.top("frozen", frozen);
    if (this.foes.size > world.enemies.length) {
      const live = new Set(world.enemies.map((e) => e.uid));
      for (const id of this.foes.keys()) if (!live.has(id)) this.foes.delete(id);
    }
  }

  slain(e, now) {
    const kind = e.arg, def = ROSTER_FOES[kind], f = this.foes.get(e.v), type = e.x2;
    this.foes.delete(e.v);
    if (!def) return;
    this.add("kills");
    this.add(`k_${def.key}`);
    if (def.fly) this.add("flyers");
    if (type === FIRE) this.add("fire");
    if (type === POISON) this.add("poison");
    if (def.key === "skeleton") {
      const i = this.bones.findIndex((p) => p.x === e.x && p.y === e.y);
      if (i >= 0) { this.bones.splice(i, 1); this.add("bones"); }
    }
    if (def.boss) {
      this.bump("dragons");
      if (f && now - f.at < this.b.swiftest) { this.b.swiftest = now - f.at; this.dirty = true; }
    }
    if (f?.affix === CHAMPION) this.add("champs");
    else if (f?.affix && !def.boss && AFFIXES[f.affix]) { this.add("elites"); this.mark(`elite_${AFFIXES[f.affix].key}`); }
  }

  // Who struck each killing blow, read from the order of events in
  // battle.blood. Only blows whose source is certain are credited.
  credit(ev) {
    const by = new Map();
    // a single shot reports its hit after the death it caused
    const shotOf = (i) => {
      const e = ev[i];
      let j = i + 1, after = false;
      for (; j < ev.length; j++) {
        const n = ev[j];
        if (n.kind === EV.PERK && (n.arg === PERK.WILDFIRE || n.arg === PERK.SKEWER)) after = true;
        else if (n.kind !== EV.CRIT && !(after && n.kind === EV.DEATH)) break;
      }
      const h = ev[j];
      return h && (h.kind === EV.HIT || h.kind === EV.BLOCK) && h.x === e.x && h.y === e.y ? (h.arg / 5) | 0 : -1;
    };
    let src = null;
    const close = () => {
      if (src?.kind === "crush") this.top("crush", src.n);
      if (src?.kind === "zap") this.top("zap", src.n);
      src = null;
    };
    for (let i = 0; i < ev.length; i++) {
      const e = ev[i];
      switch (e.kind) {
        case EV.MELEE: close(); src = { kind: "melee", x: e.x2, y: e.y2, r: e.v, n: 0, first: true }; break;
        case EV.ZAP:
          if (e.arg === 0 || src?.kind !== "zap") { close(); src = { kind: "zap", n: 0 }; }
          src.x = e.x2; src.y = e.y2; src.first = true;
          break;
        case EV.BLAST: {
          close();
          // only boulders deal siege damage here; scattered stones are smaller
          if (e.arg === T.catapult * 5 + 3 && e.v >= 40) src = { kind: "crush", x: e.x, y: e.y, r: e.v, n: 0 };
          break;
        }
        case EV.PERK:
          if (e.arg === PERK.WILDFIRE) {
            // foes caught in the blast that follows a death
            let j = i + 1;
            while (j < ev.length && ev[j].kind === EV.DEATH && ev[j].x2 === FIRE && near(e.x, e.y, ev[j].x, ev[j].y, WILDFIRE_R)) by.set(j++, "wild");
            i = j - 1;
          } else if (e.arg === PERK.EXECUTE || e.arg === PERK.SKEWER) {
            close();
            const d = ev[i + 1], exec = e.arg === PERK.EXECUTE;
            if (d?.kind === EV.DEATH && d.x === (exec ? e.x : e.x2) && d.y === (exec ? e.y : e.y2) && d.x2 === (exec ? SIEGE : PHYS)) { by.set(i + 1, "ballista"); i++; }
          } else if (e.arg === PERK.METEOR) close();
          break;
        case EV.COLLAPSE: if (src) src.first = false; break;
        case EV.CRIT: break;
        case EV.DEATH: {
          const shot = e.x2 === PHYS ? shotOf(i) : -1;
          if (src?.kind === "melee" && e.x2 === PHYS && shot < 0 && ((src.first && e.x === src.x && e.y === src.y) || (src.r > 0 && near(src.x, src.y, e.x, e.y, src.r)))) { by.set(i, "melee"); src.first = false; break; }
          if (src?.kind === "zap" && src.first && e.x2 === MAGIC && e.x === src.x && e.y === src.y) { src.n++; src.first = false; break; }
          if (src?.kind === "crush" && e.x2 === SIEGE && near(src.x, src.y, e.x, e.y, src.r + (heavy(this.foes.get(e.v), e.arg) ? 14.01 : 0.01))) { src.n++; break; }
          close();
          if (shot === T.archer) by.set(i, "archer");
          else if (shot === T.ballista) by.set(i, "ballista");
          break;
        }
        default: close();
      }
    }
    close();
    return by;
  }

  readEvents(ev, world, now, cast, exact) {
    if (!ev.length) return;
    // Through act() every death in the batch is the Meteor's. Otherwise only
    // a campaign Meteor marks where its strike began.
    let strike = null;
    if (cast && exact) strike = { at: -1 };
    else if (cast) { const at = ev.findIndex((e) => e.kind === EV.PERK && e.arg === PERK.METEOR); if (at >= 0) strike = { at, x: ev[at].x, y: ev[at].y }; }
    const by = exact && cast ? new Map() : this.credit(ev);
    let blast = 0, warded = false;
    const held = this.prev?.ward > 0 && world.ward > 0;
    for (let i = 0; i < ev.length; i++) {
      const e = ev[i];
      switch (e.kind) {
        case EV.DEATH: {
          const who = by.get(i);
          if (who && who !== "wild") this.add(who);
          if (strike && i > strike.at && e.arg !== CARAVAN) {
            const direct = exact || (e.x2 === FIRE && near(strike.x, strike.y, e.x, e.y, METEOR_R));
            if (direct) { blast++; if (ROSTER_FOES[e.arg]?.boss) this.bump("smote"); }
          }
          this.slain(e, now);
          break;
        }
        case EV.LEAK: this.foes.delete(e.v); break;
        case EV.COLLAPSE: this.bones.push({ x: e.x, y: e.y }); break;
        case EV.RISE: { const k = this.bones.findIndex((p) => p.x === e.x && p.y === e.y); if (k >= 0) this.bones.splice(k, 1); break; }
        case EV.INTERRUPT:
          this.add("breaks");
          if (ROSTER_FOES[e.arg]?.boss) this.bump("hushed");
          break;
        case EV.WARD: warded = true; break;
        case EV.BREATH:
          // Guard turns the breath aside while its ward holds
          if (warded || held) this.bump("warded");
          break;
        case EV.COIN: this.add("tithe", e.v); break;
        case EV.LOOT: if (e.arg === 1) this.add("caravans"); break;
        case EV.CHEST: if (e.arg === 1) this.add("chests"); break;
      }
      if (strike && !exact && i > strike.at && ![EV.DEATH, EV.INTERRUPT, EV.COLLAPSE, EV.PERK].includes(e.kind)) strike = null;
    }
    this.top("blast", blast);
  }
}
