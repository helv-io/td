// Checks every achievement: that it can be earned, that falling just short
// earns nothing, and that what it names exists and can be reached.
// usage: node --test tools/deeds.test.mjs   (after building web/td.wasm)
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import * as A from "../web/deeds3.js";
import { DeedTracker, blankBattle } from "../web/deedtrack3.js";
import { STAGES, UPGRADES, TRIALS, LEGEND, START_TOWERS } from "../web/campdefs.js";
import { ROSTER_TOWERS, ROSTER_FOES, BOONS, WEATHER, AFFIXES } from "../web/roster.js";
import { EV, FLAG, ACT, CARAVAN, GEN_MAP, CHAMPION, SFX, questId, newWorld, readWorld, newHud, readHud } from "../web/wire3.js";
import * as P from "../web/progress3.js";
import { cleanDoc, ACHIEVEMENTS, MAP_KEYS } from "../web/merge3.js";

const { DEEDS, BY_ID, T, F, S } = A;
const read = (p) => readFileSync(new URL(`../${p}`, import.meta.url), "utf8");

// ---------- the list ----------
test("about a hundred achievements across all ten categories", () => {
  assert.ok(DEEDS.length >= 95 && DEEDS.length <= 110, `${DEEDS.length} achievements`);
  assert.deepEqual(A.CATEGORIES.map((c) => c.name), ["Campaign", "Run/Endless", "Legendary", "Towers", "Monsters", "Abilities", "Economy", "Skill/Challenge", "Collection", "Secret"]);
  const sum = A.completion({});
  for (const c of A.CATEGORIES) assert.ok(sum.cats[c.key].of >= 5, `${c.name} has ${sum.cats[c.key].of}`);
  for (const d of DEEDS) assert.ok(sum.cats[d.cat], d.id);
});

test("ids are unique and plain, and the first seven survive", () => {
  assert.equal(new Set(A.DEED_IDS).size, DEEDS.length);
  assert.equal(new Set(DEEDS.map((d) => d.name)).size, DEEDS.length, "names are unique");
  assert.equal(new Set(DEEDS.map((d) => d.text)).size, DEEDS.length, "conditions are unique");
  for (const id of [...A.DEED_IDS, ...A.TALLIES, ...A.BESTS, ...A.MARKS]) assert.match(id, /^[a-z0-9_]+$/);
  assert.deepEqual(ACHIEVEMENTS, ["tower", "hold", "stars", "meteor", "guard", "endless", "book"]);
  for (const id of ACHIEVEMENTS) assert.ok(BY_ID[id], id);
  assert.equal(new Set([...A.TALLIES, ...A.BESTS]).size, A.TALLIES.length + A.BESTS.length);
  assert.deepEqual(A.MAPS, MAP_KEYS);
});

test("names are short and conditions are one plain line", () => {
  for (const d of DEEDS) {
    assert.ok(d.name.length >= 3 && d.name.length <= 18 && d.name.split(" ").length <= 4, `name: ${d.name}`);
    assert.ok(d.text.length >= 8 && d.text.length <= 50, `text: ${d.text}`);
    assert.match(d.text, /^[A-Z][^.;!?\n]*[^.\s]$/, `one line without a full stop: ${d.text}`);
    assert.doesNotMatch(d.name + d.text, /[\u2013\u2014_]|undefined|NaN|seed/i, d.id);
    assert.ok(A.RARITIES[d.rarity], d.id);
    assert.ok(!!d.count !== !!d.feat, `${d.id} has one rule`);
    if (d.count) assert.ok(Number.isInteger(d.goal) && d.goal >= 1, d.id);
    if (d.of) assert.ok(A.TALLIES.includes(d.of) || A.BESTS.includes(d.of), d.of);
    // a count worth a bar is stated in the condition
    if (d.count && d.goal > 1 && /\d/.test(d.text)) assert.ok(d.text.includes(A.num(d.goal)), `${d.id} states ${d.goal}`);
    assert.equal(!!d.hidden, d.cat === "secret");
  }
  for (let r = 0; r < A.RARITIES.length; r++) assert.ok(DEEDS.some((d) => d.rarity === r), A.RARITIES[r]);
  for (const k of A.TALLIES) assert.ok(DEEDS.some((d) => d.of === k), `tally ${k} is used`);
});

test("chains climb", () => {
  for (const e of A.entries({}).filter((e) => e.chain)) {
    assert.ok(A.TIER_NAMES[e.deeds.length], e.key);
    e.deeds.forEach((d, i) => {
      assert.equal(d.tier, i);
      assert.equal(d.cat, e.deeds[0].cat);
      if (i) { assert.ok(d.goal > e.deeds[i - 1].goal, d.id); assert.ok(d.rarity >= e.deeds[i - 1].rarity, d.id); }
    });
  }
});

test("every icon exists", () => {
  const sprites = JSON.parse(read("web/assets/v3/atlas.json")).sprites;
  for (const { icon } of [...DEEDS, ...A.CATEGORIES]) {
    const url = A.iconUrl(icon), sp = A.iconSprite(icon);
    assert.ok(url ? existsSync(new URL(`../web${url}`, import.meta.url)) : sprites[sp], `icon ${icon}`);
  }
});

// Towers a player can have on a stage's Story battle, at the earliest and
// on a later replay.
function towersOn(i, replay = false) {
  const out = new Set(START_TOWERS);
  for (let k = 0; k < (replay ? STAGES.length : i); k++) if (STAGES[k].unlock >= 0) out.add(STAGES[k].unlock);
  return out;
}

test("what achievements name exists and can be reached", () => {
  const campFoes = new Set(STAGES.flatMap((s) => s.foes));
  for (const d of DEEDS) {
    const r = d.refs || {};
    if (r.stage) {
      const i = S[r.stage];
      assert.ok(i >= 0, `${d.id}: stage ${r.stage}`);
      assert.ok(d.text.includes(STAGES[i].name), `${d.id} names its stage`);
      // a tower to build, or to do without, is there on the first visit
      for (const k of [r.tower, r.without].filter(Boolean)) {
        assert.ok(T[k] >= 0, `${d.id}: tower ${k}`);
        assert.ok(towersOn(i).has(T[k]), `${d.id}: ${k} is available at ${r.stage}`);
        assert.ok(d.text.includes(ROSTER_TOWERS[T[k]].name), `${d.id} names ${k}`);
      }
      if (r.foe) assert.ok(STAGES[i].foes.includes(F[r.foe]), `${d.id}: ${r.foe} walks ${r.stage}`);
      if (r.secs) assert.ok(r.secs >= STAGES[i].waves * 15, `${d.id} leaves time for every wave`);
    }
    if (r.tower) { assert.ok(T[r.tower] >= 0, d.id); assert.ok(towersOn(0, true).has(T[r.tower]), `${r.tower} can be unlocked`); }
    if (r.foe) { assert.ok(F[r.foe] >= 0, d.id); assert.ok(campFoes.has(F[r.foe]), `${r.foe} appears in the campaign`); }
    if (r.spec) {
      const u = UPGRADES[P.perkIndex[r.spec]];
      assert.ok(u?.branch, `${d.id}: ${r.spec}`);
      assert.equal(u.tower, T[r.tower], d.id);
    }
    for (const k of r.upgrades || []) assert.ok(P.perkIndex[k] >= 0, k);
    // any stage named in a condition is declared
    for (const s of STAGES) if (d.text.includes(s.name)) assert.equal(r.stage, s.key, `${d.id} declares ${s.key}`);
    for (const t of ROSTER_TOWERS) for (const sp of t.specs) if (d.text.includes(sp.name)) assert.equal(t.specs[UPGRADES[P.perkIndex[r.spec]].branch - 1].name, sp.name);
  }
  for (const k of A.TALLIES.filter((k) => k.startsWith("k_"))) assert.ok(campFoes.has(F[k.slice(2)]), k);
  assert.equal(BY_ID.stars_60.goal, P.MAX_STARS);
  assert.equal(BY_ID.armory_32.goal, UPGRADES.length);
  assert.ok(BY_ID.legend_10.goal < LEGEND.waves);
  assert.equal(A.SPECS.length, 14);
  assert.equal(A.RELICS.length, 15);
  // the whole Armory can be paid for: replays keep paying
  assert.ok(STAGES.every((s) => s.pay.every(([win]) => win > 0)));
  // the numbers the tracker copies from the simulation
  const battle = read("battle.blood"), camp = read("campaign.blood"), run = read("director.blood");
  for (const s of ["g.gold < 45", "within(x, y, f.x, f.y, 96.0)", "g.countdown > 0.5", "if f.def.heavy { 14.0 }"]) assert.ok(battle.includes(s), s);
  for (const s of ["splash: 38.0", "EV_PERK, 1,", "EV_PERK, 2,", "EV_PERK, 3, f.x, f.y, 0.0, 0.0, 60.0", "EV_PERK, 4,"]) assert.ok(camp.includes(s), s);
  for (const s of ["EV_LOOT, 1,", "EV_CHEST, 1,"]) assert.ok(run.includes(s), s);
  assert.match(read("web/camp3.js"), /\[6, "Deep"/);
});

// ---------- a pretend battle ----------
const clone = (o) => structuredClone(o);
class Field {
  constructor(o = {}) {
    const mode = o.mode || "quick";
    const quest = mode === "quest" || mode === "legend";
    const stage = mode === "legend" ? STAGES.length : o.stage ?? 0, variant = mode === "legend" ? 3 : o.variant ?? 0;
    const maxWave = mode === "run" || o.endless ? 0 : mode === "legend" ? LEGEND.waves : quest ? TRIALS[variant].waves || STAGES[stage].waves : 20;
    const lives = mode === "legend" ? LEGEND.lives : quest ? TRIALS[variant].lives : 20;
    this.t = new DeedTracker({ off: !!o.off });
    this.w = { map: 0, time: 0, ward: 0, enemies: [], towers: [], events: [], soldiers: [] };
    this.h = { ...newHud(), gold: o.gold ?? 5000, lives, maxLives: lives, maxWave, map: mode === "run" ? GEN_MAP + (o.depth || 0) : o.map ?? 0, diff: o.diff ?? 1 };
    if (mode !== "quick") this.h.run = { unlocked: quest ? 127 : 0b100101, taken: BOONS.map(() => 0), offer: [], weather: 0, score: 0 };
    if (quest) this.h.quest = { stage, variant, charges: 1, maxCharges: 1, cleared: 0 };
    this.seq = 0; this.uid = 0; this.tid = 0;
    this.look();
  }
  snap() { return [clone(this.w), clone(this.h)]; }
  look(dt = 0) { this.w.time += dt; this.t.see(...this.snap()); return this; }
  ev(kind, o = {}) { this.w.events.push({ seq: ++this.seq, kind, arg: 0, x: 0, y: 0, x2: 0, y2: 0, v: 0, ...o }); if (this.w.events.length > 96) this.w.events.shift(); return this; }
  act(a, fn) { this.t.act(a, fn, () => this.snap()); return this; }

  wave(n = this.h.wave + 1) { this.act(5, () => { if (this.h.wave > 0 && this.h.countdown > 0.5) this.h.gold += Math.floor(this.h.countdown * 2); Object.assign(this.h, { wave: n, waveActive: 1, countdown: 0 }); }); return this; }
  clear(dt = 10) { this.look(dt); Object.assign(this.h, { waveActive: 0, countdown: 14 }); this.w.enemies = []; return this.look(); }
  waves(n) { for (let i = 0; i < n; i++) this.wave().clear(); return this; }
  leak(n = 1) { this.h.leaked += n; this.h.lives -= n; return this.look(); }
  win(o = {}) { if (!this.h.waveActive) this.wave(); this.look(o.dt ?? 1); Object.assign(this.h, { phase: 1, waveActive: 0, wave: this.h.maxWave }, o.hud); return this.look(); }
  lose() { if (!this.h.waveActive) this.wave(); Object.assign(this.h, { phase: 2, lives: 0 }); this.h.leaked++; return this.look(); }

  pay(n) { this.h.gold -= n; }
  build(kind, o = {}) {
    const k = typeof kind === "string" ? T[kind] : kind, id = this.tid++;
    const tw = { id, kind: k, tier: 0, col: id % 16, row: (id / 16) | 0, x: id * 10, y: 0, buff: 0, range: ROSTER_TOWERS[k].tiers[0].range, rank: 0, ...o };
    this.act(2, () => { this.pay(o.cost ?? 10); this.w.towers.push(tw); });
    return tw;
  }
  up(tw, tier = tw.tier + 1) { this.act(tier > 2 ? ACT.SPEC : 3, () => { this.pay(10); tw.tier = tier; }); return tw; }
  spec(tw, branch = 1) { this.up(tw, 1); this.up(tw, 2); return this.up(tw, 2 + branch); }
  sell(tw) { return this.act(4, () => { this.h.gold += 7; this.w.towers.splice(this.w.towers.indexOf(tw), 1); }); }

  foe(kind = "goblin", o = {}) {
    const e = { uid: ++this.uid, kind: typeof kind === "string" ? F[kind] : kind, x: 5, y: 5, flags: 0, affix: 0, state: 0, ...o };
    this.w.enemies.push(e);
    return e;
  }
  die(e, type = 0) { this.w.enemies.splice(this.w.enemies.indexOf(e), 1); this.h.kills++; this.ev(EV.DEATH, { arg: e.kind, x: e.x * 64, y: e.y * 64, x2: type, v: e.uid }); return e; }
  slay(kind, o = {}, type = 0) { const e = this.foe(kind, o); this.look(); this.die(e, type); return this.look(); }
  shot(kind, e = this.foe()) { this.die(e, 0); this.ev(EV.HIT, { arg: T[kind] * 5, x: e.x * 64, y: e.y * 64 }); return this.look(); }

  meteor(kills = [], { refuse = false } = {}) {
    return this.act(12, () => {
      if (refuse) return;
      if (this.h.quest) { this.h.quest.charges--; this.ev(EV.PERK, { arg: 4, x: 320, y: 320, v: 96 }); } else this.pay(45);
      for (const e of kills) { this.die(e, 3); this.h.gold += 5; }
    });
  }
  guard(mend = 0) { return this.act(13, () => { this.pay(35); this.h.lives += mend; this.w.ward = 10; this.ev(EV.WARD, { v: 10 }); }); }
}

// A player: a record and the battles fought into it.
class Player {
  constructor(raw = {}) { this.doc = cleanDoc(raw); this.got = []; }
  tally(k, n) { this.doc.deeds.tally[k] = n; return this; }
  fight(o, fn) {
    const f = new Field(o);
    fn(f);
    A.gather(this.doc.deeds, f.t.take());
    this.judge(f.t.off ? null : f.t.b);
    return f;
  }
  camp(fn) { const p = P.clean(this.doc.campaign); fn(p); this.doc.campaign = p; return this; }
  beat(i, stars = 1, variant = 0, pay = 0) { return this.camp((p) => P.settle(p, { stage: i, variant, cleared: 6, stars, renown: pay }, true)); }
  march(n, stars = 1) { for (let i = 0; i < n; i++) this.beat(i, stars); return this; }
  judge(b = null) { this.got.push(...A.award(this.doc, b, 1000)); return this; }
  has(id) { return A.isGot(this.doc.deeds.got, id); }
}

// ---------- one case for each achievement ----------
// Each case plays the same story twice: `hit` true earns it, false falls
// just short.
const CASES = {};
const on = (id, fn) => { assert.ok(!CASES[id], id); CASES[id] = fn; };
const battle = (id, o, fn) => on(id, (p, hit) => p.fight(o, (f) => fn(f, hit)));
const record = (id, fn) => on(id, (p, hit) => { fn(p, hit); p.judge(); });
// Starts one short of the goal (or two) and earns `n` more in battle.
const counts = (id, o, fn, n = 1) => on(id, (p, hit) => {
  const d = BY_ID[id];
  p.tally(d.of, d.goal - n - (hit ? 0 : 1));
  p.fight(o, fn);
});
const short = (id, hit) => BY_ID[id].goal - (hit ? 0 : 1);
const story = (key, o = {}) => ({ mode: "quest", stage: S[key], ...o });

// campaign
record("hold", (p, hit) => (hit ? p.beat(0) : p.camp((c) => P.settle(c, { stage: 0, variant: 0, cleared: 5, stars: 0, renown: 20 }, false))));
record("stars", (p, hit) => p.beat(0, hit ? 3 : 2));
for (const [id, key] of [["vale", "greenvale"], ["ridge", "ironridge"], ["mere", "frostmere"]]) record(id, (p, hit) => p.march(S[key] + (hit ? 1 : 0)));
const withStars = (p, n) => p.camp((c) => {
  for (const s of STAGES) { const k = Math.min(3, n); if (k) c.stars[s.key] = k; n -= k; }
  for (const list of ["heroic", "iron"]) for (const s of STAGES) if (n > 0) { c[list].push(s.key); n--; }
});
for (const id of ["stars_15", "stars_36", "stars_60"]) record(id, (p, hit) => withStars(p, short(id, hit)));
for (const [k, v] of [["heroic", 1], ["iron", 2]]) for (const id of [`${k}_1`, `${k}_12`]) record(id, (p, hit) => { p.march(12); for (let i = 0; i < short(id, hit); i++) p.beat(i, 0, v); });
record("wins_50", (p, hit) => { p.camp((c) => { c.stats.wins = 40; }); p.doc.quick.wins = short("wins_50", hit) - 40; });

// run
for (const id of ["wave_10", "endless", "wave_35"]) battle(id, { endless: true }, (f, hit) => f.wave(short(id, hit)));
for (const id of ["score_5000", "score_15000"]) battle(id, { mode: "run" }, (f, hit) => { f.h.run.score = short(id, hit); f.look(); });
record("runs_10", (p, hit) => { p.doc.run = { wave: 5, score: 100, runs: short("runs_10", hit) }; });
on("run_hard", (p, hit) => { p.fight({ mode: "run", diff: 1 }, (f) => f.wave(22)); p.fight({ mode: "run", diff: 2 }, (f) => f.wave(short("run_hard", hit))); });
on("run_deep", (p, hit) => { p.fight({ mode: "run", depth: 3 }, (f) => f.wave(22)); p.fight({ mode: "run", depth: 6 }, (f) => f.wave(short("run_deep", hit))); });
battle("relics_5", { mode: "run" }, (f, hit) => {
  const purse = BOONS.findIndex((b) => b.key === "purse");
  f.act(ACT.CHOOSE, () => { f.h.run.taken[0] = 3; f.h.run.taken[1] = hit ? 2 : 1; f.h.run.taken[purse] = 4; });
});
battle("run_arsenal", { mode: "run" }, (f, hit) => f.act(ACT.CHOOSE, () => { f.h.run.unlocked = hit ? 127 : 63; }));
battle("veteran", { mode: "run" }, (f, hit) => { const t = f.spec(f.build("archer")); for (let i = 0; i < (hit ? 3 : 2); i++) f.act(3, () => { f.pay(100); t.rank++; }); });

// legendary
const LEG = { mode: "legend" };
for (const id of ["legend_5", "legend_10"]) battle(id, LEG, (f, hit) => f.waves(short(id, hit)).lose());
for (const id of ["legend_win", "legend_win5"]) record(id, (p, hit) => {
  p.camp((c) => P.settle(c, { stage: 12, variant: 3, cleared: 14, stars: 0, renown: 100 }, false));
  for (let i = 0; i < short(id, hit); i++) p.beat(12, 0, 3);
});
on("legend_maps", (p, hit) => { for (const m of [0, 1, 1, hit ? 2 : 0]) p.fight({ ...LEG, map: m }, (f) => f.win()); });
battle("legend_clean", LEG, (f, hit) => { f.waves(hit ? 10 : 9); f.wave().leak().clear().waves(2); });
battle("legend_dragons", LEG, (f, hit) => { f.wave(); f.slay("dragon"); f.slay(hit ? "dragon" : "troll"); });

// towers
battle("tower", {}, (f, hit) => { if (hit) f.build("archer"); else f.act(2, () => {}); });
battle("spec", {}, (f, hit) => { const t = f.build("mage"); f.up(t); f.up(t); if (hit) f.up(t, 4); });
battle("roster", {}, (f, hit) => { const all = ROSTER_TOWERS.slice(0, 6).map((t) => f.build(t.key)); if (!hit) f.sell(all[0]); f.build(6); });
battle("spec_10", {}, (f, hit) => { for (let i = 0; i < 10; i++) { const t = f.build(0); if (hit || i) f.spec(t); else { f.up(t); f.up(t); } } });
counts("archer_500", {}, (f) => f.shot("archer"));
battle("boulder", {}, (f, hit) => {
  f.ev(EV.BLAST, { arg: T.catapult * 5 + 3, x: 320, y: 320, v: 70 });
  for (let i = 0; i < (hit ? 4 : 3); i++) f.die(f.foe("goblin", { x: 5 + i * 0.1 }), 1);
  f.die(f.foe("goblin"), 3); // burned beside it
  f.ev(EV.BLAST, { arg: T.catapult * 5 + 3, x: 320, y: 320, v: 70 });
  f.die(f.foe("goblin"), 1);
  f.look();
});
battle("chain_3", {}, (f, hit) => {
  for (let i = 0; i < 5; i++) {
    const e = f.foe("goblin", { x: 2 + i });
    f.ev(EV.ZAP, { arg: i, x2: e.x * 64, y2: e.y * 64 });
    if (i < (hit ? 3 : 2)) f.die(e, 2);
  }
  f.ev(EV.ZAP, { arg: 0, x2: 64, y2: 320 }); f.die(f.foe("goblin", { x: 1 }), 2);
  f.look();
});
battle("frozen_8", {}, (f, hit) => { for (let i = 0; i < 9; i++) f.foe("orc", { flags: i < (hit ? 8 : 7) ? FLAG.FROZEN : FLAG.STUN }); f.look(); });
counts("ballista_500", {}, (f) => f.shot("ballista"));
counts("melee_100", {}, (f) => { const e = f.foe(); f.ev(EV.MELEE, { x2: 320, y2: 320 }); f.die(e); f.look(); });
counts("fire_500", {}, (f) => f.slay("orc", {}, 3));
counts("poison_100", {}, (f) => f.slay("orc", {}, 4));
battle("banner_4", {}, (f, hit) => {
  f.build("banner", { x: 5, y: 5, range: 130 });
  for (let i = 0; i < 4; i++) f.build("archer", { x: 5 + (i === 3 && !hit ? 2.5 : 1), y: 5 + i * 0.2, buff: 0.15 });
});

// monsters
for (const id of ["kills_250", "kills_2500", "kills_10000"]) counts(id, {}, (f) => f.slay("orc"));
for (const d of DEEDS.filter((d) => d.of?.startsWith("k_"))) counts(d.id, {}, (f) => f.slay(d.of.slice(2)));
counts("flyers_400", {}, (f) => { f.slay("goblin"); f.slay("bat"); });
counts("bones_50", {}, (f) => {
  const risen = f.foe("skeleton", { x: 3 });
  f.ev(EV.COLLAPSE, { arg: F.skeleton, x: 192, y: 320 }); f.ev(EV.RISE, { arg: F.skeleton, x: 192, y: 320 }); f.die(risen, 1);
  const e = f.foe("skeleton");
  f.ev(EV.COLLAPSE, { arg: F.skeleton, x: 320, y: 320 }); f.look(); f.die(e, 1); f.look();
});
counts("elites_200", story("rimewood"), (f) => { f.slay("orc", { affix: CHAMPION }); f.slay("orc", { affix: 3 }); });
counts("champs_10", story("rimewood"), (f) => { f.slay("orc", { affix: 2 }); f.slay("knight", { affix: CHAMPION }); });

// abilities
on("meteor", (p, hit) => p.fight({ gold: hit ? 45 : 44 }, (f) => f.meteor([], { refuse: !hit })));
for (const id of ["meteor_50", "meteor_200"]) counts(id, story("wolfden"), (f) => f.meteor());
for (const [id, n] of [["meteor_5", 5], ["meteor_10", 10]]) battle(id, {}, (f, hit) => {
  f.wave(); f.slay("goblin");
  f.meteor(Array.from({ length: hit ? n : n - 1 }, () => f.foe()));
  f.slay("goblin");
});
battle("meteor_dragon", {}, (f, hit) => { f.wave(); const d = f.foe("dragon"); f.look(); if (hit) f.meteor([d]); else { f.meteor([f.foe()]); f.die(d, 3); f.look(); } });
battle("hush", {}, (f, hit) => { f.ev(EV.INTERRUPT, { arg: hit ? F.dragon : F.ram }); f.look(); });
counts("breaks_25", {}, (f) => { f.ev(EV.INTERRUPT, { arg: F.shaman }); f.look(); });
on("guard", (p, hit) => p.fight({}, (f) => (hit ? f.guard() : f.act(13, () => {}))));
counts("mended_30", {}, (f) => { f.wave().leak(5); f.guard(3); }, 3);
battle("fireproof", {}, (f, hit) => { f.wave(); if (hit) f.guard(); f.ev(EV.BREATH); f.look(0.1); if (!hit) f.guard(); });

// economy
for (const id of ["gold_10000", "gold_100000"]) counts(id, {}, (f) => { const t = f.build(0); f.sell(t); f.h.gold += 50; f.look(); }, 50);
counts("early_2000", {}, (f) => { f.wave().clear(); f.h.countdown = 10; f.look(); f.wave(); }, 20);
battle("hoard", { gold: 3000 }, (f, hit) => { f.build(0, { cost: hit ? 2000 : 2001 }); f.win(); });
counts("tithe_1000", {}, (f) => { f.ev(EV.COIN, { v: 65 }); f.look(); }, 65);
on("caravan", (p, hit) => p.fight({ mode: "run" }, (f) => { f.ev(EV.LOOT, { arg: 0, v: 20 }); f.ev(hit ? EV.LOOT : EV.LEAK, { arg: hit ? 1 : CARAVAN, v: 200 }); f.look(); }));
counts("chests_10", { mode: "run" }, (f) => { f.ev(EV.CHEST, { arg: 0 }); f.act(ACT.CHEST, () => { f.ev(EV.CHEST, { arg: 1, v: 80 }); f.h.gold += 80; }); });
record("renown_5000", (p, hit) => p.camp((c) => { c.earned = short("renown_5000", hit); c.spent = 4000; }));

// skill
for (const id of ["flawless_1", "flawless_10"]) {
  on(id, (p, hit) => {
    if (BY_ID[id].goal > 1) p.tally("flawless", BY_ID[id].goal - 1);
    p.fight({}, (f) => { f.wave(); if (!hit) { f.leak(); f.guard(1); } f.win(); });
  });
}
battle("streak_15", {}, (f, hit) => { f.wave().leak().clear(); f.waves(short("streak_15", hit)); f.wave().leak().clear(); });
battle("no_mage", story("frostmere"), (f, hit) => { f.build("archer"); if (!hit) f.sell(f.build("mage")); f.win(); });
battle("only_barracks", story("wheatfield"), (f, hit) => { f.build("barracks"); f.build(hit ? "barracks" : "archer"); f.win(); });
battle("only_mage", story("millrace"), (f, hit) => { f.build("mage"); f.build(hit ? "mage" : "catapult"); f.win(); });
battle("few_6", story("greenvale"), (f, hit) => { for (let i = 0; i < (hit ? 6 : 7); i++) f.build(0); f.win(); });
battle("no_upgrades", story("wolfden"), (f, hit) => { const t = f.build(0); if (!hit) f.up(t); f.win(); });
battle("no_spells", story("greenvale"), (f, hit) => { f.build(0); f.wave(); if (hit) f.meteor([], { refuse: true }); else f.guard(); f.win(); });
battle("fast_wheat", story("wheatfield"), (f, hit) => { f.look(100); f.wave(); f.win({ dt: hit ? 149 : 151 }); });
battle("fast_vale", story("greenvale"), (f, hit) => { f.look(100); f.wave(); f.win({ dt: hit ? 419 : 421 }); });
battle("fast_dragon", {}, (f, hit) => { f.wave(); const d = f.foe("dragon"); f.look(); f.look(hit ? 24 : 26); f.die(d); f.look(); });
record("hard_win", (p, hit) => { p.doc.quick.stars = { [hit ? "greenvale.2" : "greenvale.1"]: 1 }; });

// collection
const own = (p, keys) => p.camp((c) => { c.owned = keys; });
for (const id of ["armory_1", "armory_16", "armory_32"]) record(id, (p, hit) => own(p, UPGRADES.slice(0, short(id, hit)).map((u) => u.key)));
record("command_5", (p, hit) => own(p, [...A.SPECS, ...BY_ID.command_5.refs.upgrades.slice(0, short("command_5", hit))]));
on("specs_14", (p, hit) => {
  const list = A.SPECS.slice(0, short("specs_14", hit)).map((k) => UPGRADES[P.perkIndex[k]]);
  for (const branch of [1, 2]) p.fight({}, (f) => list.filter((u) => u.branch === branch).forEach((u) => f.spec(f.build(u.tower), branch)));
});
on("book", (p, hit) => {
  p.doc.seen = { towers: ROSTER_TOWERS.slice(1).map((t) => t.key), foes: ROSTER_FOES.slice(1).map((f) => f.key) };
  p.fight({}, (f) => { f.build(0); f.foe(hit ? 0 : 1); f.look(); });
});
battle("elites_all", { mode: "run" }, (f, hit) => { for (let i = 1; i <= short("elites_all", hit); i++) f.slay("orc", { affix: i }); f.slay("dragon", { affix: AFFIXES.length - 1 }); });
on("relics_all", (p, hit) => {
  const keys = A.RELICS.slice(0, short("relics_all", hit));
  for (const part of [keys.slice(0, 7), keys.slice(7)]) p.fight({ mode: "run" }, (f) => f.act(ACT.CHOOSE, () => { for (const k of [...part, "purse"]) f.h.run.taken[BOONS.findIndex((b) => b.key === k)] = 1; }));
});
battle("skies_all", { mode: "run" }, (f, hit) => {
  for (let i = 0; i < WEATHER.length; i++) { f.h.run.weather = i; f.wave(); if (!hit && i === WEATHER.length - 1) f.lose(); else f.clear(); }
});
record("quick_all", (p, hit) => { p.doc.quick.stars = { "greenvale.0": 1, "greenvale.2": 2, "ironridge.1": 3, ...(hit ? { "frostmere.0": 1 } : {}) }; });

// secret
battle("last_breath", {}, (f, hit) => f.win({ hud: { lives: hit ? 1 : 2, leaked: 5 } }));
battle("wasted", {}, (f, hit) => { f.wave(); if (!hit) f.foe(); f.look(); f.meteor(); });
battle("open_gates", {}, (f, hit) => { if (!hit) f.sell(f.build(0)); f.lose(); });
battle("lone_tower", story("wheatfield"), (f, hit) => { f.build(2); if (!hit) f.build(2); f.win(); });
battle("bankrupt", { gold: 200 }, (f, hit) => f.build(0, { cost: hit ? 200 : 199 }));
battle("regret", {}, (f, hit) => { for (let i = 0; i < (hit ? 10 : 9); i++) f.sell(f.build(0)); });

test("every achievement has a case", () => {
  assert.deepEqual(A.DEED_IDS.filter((id) => !CASES[id]), [], "achievements without a test");
  assert.deepEqual(Object.keys(CASES).filter((id) => !BY_ID[id]), [], "tests without an achievement");
});

for (const d of DEEDS) {
  test(`${d.id}: earned, and not by falling short`, () => {
    const miss = new Player();
    CASES[d.id](miss, false);
    assert.ok(!miss.has(d.id), `${d.id} was earned by a near miss`);
    const hit = new Player();
    CASES[d.id](hit, true);
    assert.ok(hit.has(d.id), `${d.id} was not earned`);
    assert.equal(hit.doc.deeds.got[d.id], 1000);
    // what was kept survives the trip through storage and sync
    const kept = cleanDoc(JSON.parse(JSON.stringify(hit.doc)));
    assert.deepEqual(kept.deeds.tally, hit.doc.deeds.tally);
    assert.deepEqual(kept.deeds.best, hit.doc.deeds.best);
    assert.equal(kept.deeds.marks.length, hit.doc.deeds.marks.length);
    assert.deepEqual(A.award(kept), [], "nothing is earned twice");
  });
}

// ---------- the tracker ----------
test("a fresh record and an idle battle earn nothing", () => {
  assert.deepEqual(new Player().judge().got, []);
  const p = new Player();
  p.fight({}, (f) => f.look(5));
  p.fight(story("wheatfield"), (f) => f.look(5));
  p.fight({ mode: "run" }, (f) => f.look(5));
  assert.deepEqual(p.got, []);
  assert.deepEqual(A.earned(A.context(cleanDoc(null)), blankBattle()), []);
});

test("stage challenges count only a won Story battle on that stage", () => {
  for (const d of DEEDS.filter((d) => d.feat && d.refs?.stage)) {
    const i = S[d.refs.stage];
    let won = null;
    const p = new Player(), fight = p.fight.bind(p);
    p.fight = (o, fn) => (won = fight(o, fn));
    CASES[d.id](p, true);
    const b = won.t.b;
    assert.ok(d.feat(b));
    assert.ok(!d.feat({ ...b, won: false, lost: true }), `${d.id} needs a win`);
    assert.ok(!d.feat({ ...b, variant: 1 }) && !d.feat({ ...b, variant: 2 }), `${d.id} is for Story`);
    assert.ok(!d.feat({ ...b, stage: (i + 1) % STAGES.length }), `${d.id} is for its stage`);
    assert.ok(!d.feat({ ...b, mode: "quick" }), `${d.id} is for the campaign`);
  }
});

test("old progress is credited", () => {
  const p = new Player({ flags: ["meteor"], run: { wave: 27, score: 16000, runs: 3 }, quick: { stars: { "ironridge.2": 3 }, wins: 2 }, campaign: { stats: { legendWins: 1, legendTries: 4, legendBest: 15, wins: 1 } } });
  p.judge();
  for (const id of ["hold", "stars", "hard_win", "wave_10", "endless", "score_15000", "legend_10", "legend_win"]) assert.ok(p.has(id), id);
  assert.equal(p.doc.deeds.got.meteor, 0, "an old unlock keeps no invented date");
});

test("a sandbox battle counts nothing", () => {
  const p = new Player();
  let sent = 0;
  const f = p.fight({ off: true }, (f) => { f.build(0); f.wave(); f.slay("dragon"); f.meteor(); f.t.act(12, () => sent++, () => f.snap()); f.win(); });
  assert.equal(sent, 1, "the action still runs");
  assert.deepEqual(p.got, []);
  assert.deepEqual(p.doc.deeds.tally, {});
  assert.equal(f.t.b.builds, 0);
});

test("killing blows are credited only where the source is certain", () => {
  const f = new Field(story("frostmere")), at = { x: 320, y: 320 };
  // Headsman, Skewer and Wildfire around one ballista bolt
  f.ev(EV.PERK, { arg: 1, ...at }); f.die(f.foe("orc"), 1);
  f.ev(EV.PERK, { arg: 3, ...at, v: 60 }); f.die(f.foe("goblin", { x: 5.2 }), 3);
  f.ev(EV.PERK, { arg: 2, ...at, x2: 384, y2: 320 }); f.die(f.foe("goblin", { x: 6 }), 0);
  f.ev(EV.CRIT, at); f.ev(EV.HIT, { arg: T.ballista * 5, ...at });
  // an arrow whose kill sets off Wildfire
  f.die(f.foe()); f.ev(EV.PERK, { arg: 3, ...at, v: 60 }); f.die(f.foe("goblin", { x: 5.1 }), 3); f.ev(EV.HIT, { arg: 3, ...at });
  // a cleaving blow, then an arrow landing nearby
  f.ev(EV.MELEE, { x2: 320, y2: 320, v: 36 }); f.die(f.foe()); f.die(f.foe("goblin", { x: 5.3 }));
  f.die(f.foe("goblin", { x: 5.4 })); f.ev(EV.HIT, { arg: 0, x: 5.4 * 64, y: 320 });
  // a death nobody claims
  f.die(f.foe("goblin", { x: 9 })); f.ev(EV.HIT, { arg: 0, ...at });
  f.look();
  const { tally } = f.t.take();
  assert.deepEqual([tally.ballista, tally.archer, tally.melee, tally.fire, tally.kills], [2, 2, 2, 2, 9]);
});

test("gold earned leaves out refunds and counts through a Meteor", () => {
  const f = new Field({ gold: 500 });
  const t = f.build(0, { cost: 100 });
  f.sell(t);
  f.wave();
  // nine kills pay exactly what the Meteor cost
  f.meteor(Array.from({ length: 9 }, () => f.foe()));
  const { tally } = f.t.take();
  assert.equal(tally.gold, 45);
  assert.equal(tally.meteors, 1);
  assert.equal(f.t.b.blast, 9);
});

test("a Meteor cast around the tracker still counts", () => {
  const q = new Field(story("wheatfield"));
  q.wave();
  const e = q.foe(); q.look();
  q.ev(EV.PERK, { arg: 4, x: 320, y: 320, v: 96 }); q.die(e, 3); q.look();
  assert.deepEqual([q.t.b.meteors, q.t.b.blast], [1, 1]);
  const f = new Field();
  f.t.see(...f.snap(), ["meteor"]);
  assert.equal(f.t.b.meteors, 1);
  // and the cue that follows a counted cast adds nothing
  f.meteor();
  f.t.see(...f.snap(), ["meteor"]);
  assert.equal(f.t.b.meteors, 2);
});

test("events seen twice count once", () => {
  const f = new Field();
  f.slay("orc"); f.look(); f.look();
  assert.equal(f.t.take().tally.kills, 1);
  assert.deepEqual(f.t.take().tally, {});
});

// ---------- the screen's lists ----------
test("filters and completion", () => {
  const got = { hold: 5, kills_250: 7, kills_2500: 0 };
  const sum = A.completion(got);
  assert.equal(sum.got, 3);
  assert.equal(sum.cats.monsters.got, 2);
  assert.deepEqual(A.entries(got, "", "got").map((e) => e.key), ["hold", "kills"]);
  const chain = A.entries(got, "monsters", "got")[0];
  assert.equal(chain.deeds[chain.at].id, "kills_2500");
  assert.equal(A.entries(got, "monsters")[0].at, 1);
  const next = A.entries(got, "monsters", "locked")[0];
  assert.equal(next.deeds[next.at].id, "kills_10000");
  assert.ok(!A.entries(got, "campaign", "locked").some((e) => e.key === "hold"));
  assert.deepEqual(A.entries({}, "secret", "got"), []);
  assert.deepEqual(A.entries(Object.fromEntries(A.DEED_IDS.map((id) => [id, 1])), "", "locked"), []);
  const c = A.context(cleanDoc({ deeds: { tally: { kills: 99999 } } }));
  assert.equal(A.progressOf(BY_ID.kills_250, c), 250);
});

// ---------- the real simulation ----------
const wasmPath = new URL("../web/td.wasm", import.meta.url);
const noWasm = { skip: !existsSync(wasmPath) && "web/td.wasm is not built" };
let wasm = null;
async function sim() {
  if (wasm) return wasm;
  const { instance } = await WebAssembly.instantiate(readFileSync(wasmPath), {});
  wasm = instance.exports; wasm.__wasm_call_ctors?.();
  return wasm;
}
const lengthOf = (pts) => pts.reduce((s, p, i) => (i ? s + Math.hypot(p[0] - pts[i - 1][0], p[1] - pts[i - 1][1]) : 0), 0);

async function game(map, { diff = 1, seed = 7, sandbox = false, kit = [], off = false } = {}) {
  const w = await sim(), h = w.td_create(map, diff | (sandbox ? 8 : 0), seed), world = newWorld(), hud = newHud();
  const cap = 1 << 20, ptr = w.blood_alloc(cap, 16) >>> 0;
  const out = (k) => new Uint8Array(w.memory.buffer, ptr, w[`td_${k}_copy`](h, ptr, cap));
  const t = new DeedTracker({ off });
  const look = () => [readWorld(out("world"), world), readHud(out("hud"), hud)];
  const raw = (a, v = 0) => w.td_action(h, a, v);
  const g = {
    world, hud, t, raw, look,
    act: (a, v = 0) => { t.act(a, () => raw(a, v), look); look(); },
    point: (x, y) => w.td_pointer(h, x, y, 0),
    see() { const cues = [...out("sfx")].map((i) => SFX[i]); w.td_sfx_clear(h); t.see(...look(), cues); return g; },
    run(secs, until) { for (let i = 0; i < secs * 20 && !hud.phase; i++) { w.td_tick(h, 50); if (i % 2) g.see(); else readHud(out("hud"), hud); if (until?.()) break; } return g.see(); },
    build(kind, p) { raw(1, kind); g.point((p.col + 0.5) * 64, (p.row + 0.5) * 64); g.act(2); return hud.selectedTower; },
    casts: 0,
    meteor(x, y) { g.casts++; g.point(x * 64, y * 64); g.act(12); },
    spawn(kind, d) { raw(21, kind + Math.round(d) * 100); },
    // plots with the most road in reach first
    plots() {
      const L = world.layout, pts = [];
      for (const lane of L.lanes) for (let i = 1; i < lane.length; i++) {
        const [a, b] = [lane[i - 1], lane[i]], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) * 4));
        for (let k = 0; k < n; k++) pts.push([a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n]);
      }
      const cover = (p) => pts.filter((q) => Math.hypot(q[0] - p.x, q[1] - p.y) < 2.1).length;
      return L.plots.map((p) => ({ ...p, c: cover(p) })).sort((a, b) => b.c - a.c);
    },
    // Plays on with a plain plan: build along `order`, then upgrade.
    play(order, { limit = 99, upgrades = true, spells = true, waves = 99 } = {}) {
      const plots = g.plots();
      let n = 0;
      const spend = () => {
        for (let k = 0; k < 30; k++) {
          const kind = order[n % order.length], cost = hud.costs[kind];
          const low = world.towers.filter((x) => x.tier < 3).sort((a, b) => a.tier - b.tier)[0];
          const room = n < Math.min(limit, plots.length);
          if (upgrades && low && (!room || (n >= 3 && n % 2 === 1 && low.tier === 0) || (n >= 6 && low.tier < 2))) {
            raw(9, low.id); look();
            const price = low.tier < 2 ? hud.sel.upgrade : hud.sel.specA || hud.sel.specB;
            if (price) { if (hud.gold < price) return; if (low.tier < 2) g.act(3); else g.act(ACT.SPEC, hud.sel.specA ? 1 : 2); continue; }
          }
          if (!room || hud.gold < cost) return;
          g.build(kind, plots[n++]);
        }
      };
      while (!hud.phase) {
        spend();
        if (!hud.waveActive) { if (hud.wave >= waves) break; g.act(5); }
        g.run(1);
        if (spells && hud.quest?.charges && world.enemies.length >= 8) {
          const crowd = (e) => world.enemies.filter((o) => Math.hypot(o.x - e.x, o.y - e.y) < 1.4).length;
          const best = world.enemies.reduce((a, e) => (crowd(e) > crowd(a) ? e : a));
          if (crowd(best) >= 5) g.meteor(best.x, best.y);
        }
      }
      return g;
    },
    into(p = new Player()) { A.gather(p.doc.deeds, t.take()); return p.judge(t.off ? null : t.b); },
    end() { w.blood_free(ptr, cap); w.td_destroy(h); },
  };
  if (map >= 300) { const [lo, hi] = P.kitWords({ owned: kit }); raw(ACT.KIT_LO, lo); raw(ACT.KIT_HI, hi); raw(ACT.CLEARED, STAGES.length); }
  w.td_tick(h, 0);
  return g.see();
}

test("sim: a real win on Wheatfield Road with only Barracks", noWasm, async () => {
  const g = await game(questId(S.wheatfield));
  g.play([T.barracks]);
  assert.equal(g.hud.phase, 1, `won, reached wave ${g.hud.wave}`);
  const kills = g.hud.kills, clean = g.hud.leaked === 0, p = g.into();
  for (const id of ["tower", "only_barracks", "meteor"]) assert.ok(p.has(id), id);
  assert.equal(p.doc.deeds.tally.meteors, g.casts);
  assert.equal(p.has("flawless_1"), clean);
  assert.ok(!p.has("few_6") && !p.has("lone_tower"));
  const tl = p.doc.deeds.tally;
  assert.equal(tl.kills, kills);
  assert.ok(tl.melee > 20, `soldiers slew ${tl.melee}`);
  assert.ok(tl.early > 100 && tl.early <= 5 * 28, `early ${tl.early}`);
  assert.ok(tl.gold > 800 && tl.gold < 1400, `gold ${tl.gold}`);
  assert.ok(g.t.b.time > 60 && g.t.b.time < 400);
  g.end();
});

test("sim: one tower holds Wheatfield Road, and an empty field falls", noWasm, async () => {
  const g = await game(questId(S.wheatfield), { kit: UPGRADES.map((u) => u.key) });
  g.play([T.mage], { limit: 1 });
  assert.equal(g.hud.phase, 1);
  const p = g.into();
  for (const id of ["lone_tower", "spec"]) assert.ok(p.has(id), id);
  g.end();
  const e = await game(questId(S.wheatfield));
  e.meteor(1, 1);
  e.play([], { limit: 0, spells: false });
  assert.equal(e.hud.phase, 2);
  const q = e.into();
  assert.ok(q.has("open_gates") && q.has("wasted"));
  e.end();
});

test("sim: building, spending, Guard and Meteor in Quick Play", noWasm, async () => {
  const g = await game(0, { diff: 1 });
  const plots = g.plots();
  // 270 gold: two archers and a ballista leave nothing
  g.build(T.archer, plots[0]); g.build(T.archer, plots[1]); g.build(T.ballista, plots[2]);
  assert.equal(g.hud.gold, 0);
  g.act(13); // refused
  g.meteor(2, 2); // refused
  assert.deepEqual([g.t.b.guards, g.t.b.meteors, g.t.b.broke], [0, 0, 1]);
  g.act(4);
  g.act(13);
  g.act(5);
  g.run(60, () => !g.hud.waveActive);
  const p = g.into();
  assert.ok(p.has("bankrupt") && p.has("guard") && !p.has("meteor"));
  assert.ok(p.doc.deeds.tally.archer > 0);
  assert.ok(p.doc.deeds.tally.gold >= 44 && p.doc.deeds.tally.gold < 200, `gold ${p.doc.deeds.tally.gold}`);
  g.end();
});

test("sim: staged feats", noWasm, async () => {
  const g = await game(0, { sandbox: true });
  g.raw(20, 50000);
  const plots = g.plots(), road = lengthOf(g.world.layout.path) * 64;
  // ten goblins under one Meteor
  for (let i = 0; i < 10; i++) g.spawn(F.goblin, road * 0.5 + i * 4);
  g.run(0.2);
  g.meteor(g.world.enemies[4].x, g.world.enemies[4].y);
  g.see();
  assert.deepEqual([g.t.b.blast, g.t.b.meteors], [10, 1]);
  // a dragon's roar broken
  g.spawn(F.dragon, road * 0.3); g.run(0.2);
  g.raw(23, 62); g.run(3, () => g.world.enemies.some((e) => e.state === 2));
  let d = g.world.enemies.find((e) => e.kind === F.dragon);
  g.meteor(d.x, d.y);
  assert.equal(g.t.b.hushed, 1);
  ROSTER_TOWERS.forEach((t, i) => { g.build(i, plots[i]); g.act(3); g.act(3); g.act(ACT.SPEC, i === T.mage ? 2 : 1); });
  for (let i = 7; i < 10; i++) { g.build(T.archer, plots[i]); g.act(3); g.act(3); g.act(ACT.SPEC, 2); }
  const p = g.into();
  for (const id of ["meteor_10", "hush", "roster", "spec_10"]) assert.ok(p.has(id), `${id}: ${p.got}`);
  assert.equal(p.doc.deeds.marks.length, 8);
  g.end();

  // its breath warded and the last blow struck by Meteor
  const h = await game(0, { sandbox: true });
  h.raw(20, 50000);
  h.plots().forEach((q, i) => h.build(i % 2 ? T.ballista : T.archer, q));
  const dragon = () => h.world.enemies.find((e) => e.kind === F.dragon);
  h.spawn(F.dragon, road * 0.2); h.run(0.2); h.raw(23, 62);
  h.run(20, () => dragon()?.state === 2 && dragon().ability === 5);
  h.act(13); h.run(3);
  h.raw(23, 30); h.run(6, () => dragon()?.phase === 2); h.run(1.5);
  h.raw(23, 1); h.see();
  d = dragon();
  h.meteor(d.x, d.y);
  const q = h.into();
  for (const id of ["fireproof", "meteor_dragon", "dragon_1"]) assert.ok(q.has(id), `${id}: ${q.got}`);
  h.end();
});

test("sim: elites, bones, boulders and Treasury income", noWasm, async () => {
  const g = await game(questId(S.rimewood, P.HEROIC), { sandbox: true, kit: UPGRADES.map((u) => u.key).filter((k) => k !== "wildfire") });
  g.raw(20, 50000);
  const plots = g.plots();
  [[1, 1], [2, 2], [2, 1], [4, 2], [3, 1], [0, 1], [5, 2], [1, 1], [2, 2], [6, 2], [0, 2], [2, 1]].forEach(([k, b], i) => { g.build(k, plots[i]); g.act(3); g.act(3); g.act(ACT.SPEC, b); });
  for (let w = 0; w < 6 && !g.hud.phase; w++) { g.act(5); g.run(240, () => !g.hud.waveActive); }
  const p = g.into(), tl = p.doc.deeds.tally;
  for (const k of ["elites", "bones", "ballista", "melee", "fire", "champs"]) assert.ok(tl[k] > 0, `${k}: ${JSON.stringify(tl)}`);
  assert.equal(tl.tithe, 6 * 65);
  assert.ok(g.t.b.crush >= 2 && g.t.b.zap >= 1);
  assert.ok(p.doc.deeds.marks.some((m) => m.startsWith("elite_")));
  g.end();
});

test("sim: a Run's chest, boons and weather", noWasm, async () => {
  const g = await game(GEN_MAP + 6, { sandbox: true, diff: 2, seed: 62 });
  g.raw(20, 20000);
  g.raw(25, 3); g.raw(25, 12); g.see();
  g.plots().slice(0, 8).forEach((p, i) => { g.build([0, 2, 3, 1][i % 4], p); g.act(3); g.act(3); g.act(ACT.SPEC, 1); });
  g.raw(9, g.world.towers[0].id); g.act(3); g.act(3); g.act(3);
  g.raw(25, 10); g.see();
  g.act(ACT.CHOOSE, 0);
  g.act(5);
  g.raw(25, 11); g.act(ACT.CHEST);
  g.spawn(F.orc, 100); g.spawn(CARAVAN, 150);
  g.run(120, () => !g.hud.waveActive);
  const p = g.into();
  assert.ok(p.has("veteran") && p.has("run_arsenal"));
  assert.equal(p.doc.deeds.tally.chests, 1);
  assert.equal(p.doc.deeds.tally.caravans, 1);
  assert.ok(p.doc.deeds.marks.includes("sky_rain"));
  assert.ok(p.doc.deeds.best.score >= 100 && p.doc.deeds.best.hard === 1 && p.doc.deeds.best.deep === 1);
  g.end();
});

test("sim: every stage offers what its challenges ask", noWasm, async () => {
  for (const d of DEEDS.filter((d) => d.refs?.stage && (d.refs.tower || d.refs.without))) {
    const i = S[d.refs.stage], g = await game(questId(i));
    g.raw(ACT.CLEARED, i); g.see();
    const k = T[d.refs.tower || d.refs.without];
    assert.ok(g.hud.run.unlocked & (1 << k), d.id);
    assert.equal(g.hud.maxWave, STAGES[i].waves);
    g.end();
  }
  // a War Banner can reach four neighbours on the first map
  const g = await game(0, { sandbox: true });
  g.raw(20, 9000);
  const L = g.world.layout.plots, n = (a) => L.filter((b) => b !== a && Math.hypot(a.x - b.x, a.y - b.y) * 64 <= 170).length;
  const mid = L.reduce((a, b) => (n(b) > n(a) ? b : a));
  g.build(T.banner, mid); g.act(3); g.act(3); g.act(ACT.SPEC, 1);
  for (const p of L) if (p !== mid) g.build(T.archer, p);
  assert.ok(g.t.b.aura >= 4);
  g.end();
});

// ---------- this device's copy ----------
test("the device keeps achievements and syncs them, even with an older server", async () => {
  const store = new Map();
  globalThis.localStorage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)), removeItem: (k) => store.delete(k) };
  const { merge } = await import("../web/merge3.js");
  let remote = null, old = false, calls = 0;
  const strip = ({ deeds, ...rest }) => rest;
  const realFetch = globalThis.fetch;
  globalThis.fetch = async (path, o) => {
    const body = JSON.parse(o.body);
    let out = { ok: true };
    if (path === "/api/auth/google") out = { user: { id: "u1" } };
    if (path === "/api/sync") {
      calls++;
      remote = old ? cleanDoc(strip(merge(remote, body.base && strip(body.base), strip(body.doc)))) : merge(remote, body.base, body.doc);
      out = { doc: old ? strip(remote) : remote, epoch: "e" };
    }
    return new Response(JSON.stringify(out), { headers: { "content-type": "application/json" } });
  };
  try {
    const Y = await import("../web/sync3.js");
    localStorage.setItem("td.ach.tower", "1");
    assert.deepEqual(Y.readDeeds().got, { tower: 0 });
    Y.saveDeeds({ got: { tower: 0, guard: 50, vale: 60 }, tally: { kills: 10 } });
    assert.equal(localStorage.getItem("td.ach.guard"), "1");
    assert.deepEqual(Y.readLocal().flags, ["tower", "guard"]);

    old = true;
    assert.equal(await Y.signIn("x"), "");
    assert.equal(calls, 1, "no endless resending");
    assert.deepEqual(Y.readDeeds(), { got: { tower: 0, vale: 60, guard: 50 }, tally: { kills: 10 }, best: {}, marks: [] });
    assert.equal(Y.account().unsynced, false);

    old = false;
    remote = merge(remote, null, cleanDoc({ deeds: { got: { vale: 40, ridge: 70 }, tally: { kills: 5 } } }));
    assert.ok(await Y.syncNow());
    assert.deepEqual(Y.readDeeds().got, { vale: 40, ridge: 70, tower: 0, guard: 50 });
    assert.equal(Y.readDeeds().tally.kills, 15);
    assert.deepEqual(remote.deeds, Y.readDeeds());

    assert.ok(await Y.signOut());
    assert.deepEqual([...store.keys()].filter((k) => /ach|deeds/.test(k)), []);
  } finally { globalThis.fetch = realFetch; delete globalThis.localStorage; }
});
