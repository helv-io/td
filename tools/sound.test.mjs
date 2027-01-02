// Checks which music and sounds the game picks, and that the compiled
// simulation still speaks the format web/wire3.js reads.
// usage: node --test tools/sound.test.mjs   (after building web/td.wasm)
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { CUES, EFFECTS, LOOPS, resolveCue, battleCue, cueOf, ambienceOf, eventSound, cueSound, animSound, BattleEar } from "../web/sound3.js";
import { ROSTER_FOES, ROSTER_TOWERS } from "../web/roster.js";
import { STAGES } from "../web/campdefs.js";
import { newWorld, readWorld, newHud, readHud, EV, SFX, ACT, GEN_MAP, questId } from "../web/wire3.js";

test("every cue is installed", () => {
  assert.equal(Object.keys(CUES).length, 12);
  const shipped = JSON.parse(readFileSync(new URL("../web/assets/audio/music/music.json", import.meta.url)));
  for (const name of Object.keys(CUES)) {
    const s = resolveCue(name, shipped);
    assert.ok(s, name);
    assert.equal(s.url, `/assets/audio/music/${name}`);
    assert.ok(s.once ? s.len > 1 && s.len < 30 : s.len > 30, name);
    assert.ok(s.from < (s.to || s.len) && s.to <= s.len, name);
    for (const e of ["ogg", "m4a"]) assert.ok(existsSync(new URL(`../web${s.url}.${e}`, import.meta.url)), `${name}.${e}`);
  }
  assert.deepEqual(Object.keys(CUES).filter((n) => CUES[n].once), ["victory", "defeat", "unlock"]);
  assert.equal(resolveCue("menu", { cues: {} }), null);
  assert.equal(resolveCue("nope", shipped), null);
});

test("each battle gets its cue", () => {
  assert.equal(battleCue({ region: 1 }), "ironridge");
  assert.equal(battleCue({ run: true }), "run");
  assert.equal(battleCue({ run: true, boss: true }), "boss");
  assert.equal(battleCue({ legend: true, boss: true }), "legendary");
  assert.equal(cueOf({ map: 2, wave: 4, waveActive: 1 }), "frostmere");
  assert.equal(cueOf({ map: 2, wave: 5, waveActive: 1 }), "boss");
  assert.equal(cueOf({ map: 2, wave: 5, waveActive: 0 }), "frostmere");
  const stage = STAGES.findIndex((s) => s.region === 1);
  assert.equal(cueOf({ map: 300, run: {}, quest: { stage, variant: 0 } }), "ironridge");
  for (let biome = 0; biome < 5; biome++) for (let weather = 0; weather < 5; weather++) assert.ok(LOOPS.includes(ambienceOf({ map: 100, run: { weather } }, { gen: { biome } })));
});

test("events map to known effects", () => {
  const world = { enemies: [], towers: [] };
  for (const kind of Object.values(EV)) for (let arg = 0; arg < 40; arg++) {
    const s = eventSound({ kind, arg, x: 0, y: 0, x2: 0, y2: 0, v: 50 }, world);
    if (s) assert.ok(EFFECTS.includes(s[0]), s[0]);
  }
  ROSTER_FOES.forEach((f, i) => assert.ok(eventSound({ kind: EV.DEATH, arg: i }, world), f.key));
  ROSTER_TOWERS.forEach((t, k) => {
    if (t.key === "banner" || t.key === "barracks") return;
    t.tiers.forEach((d, l) => {
      const arg = k * 5 + l;
      assert.ok(eventSound({ kind: EV.FIRE, arg }, world), `${t.key} ${l} fires`);
      if (!d.chain) assert.ok(eventSound({ kind: d.splash ? EV.BLAST : EV.HIT, arg, v: d.splash }, world), `${t.key} ${l} lands`);
    });
  });
  for (const cue of Object.values(SFX)) assert.ok(EFFECTS.includes(cueSound(cue, { wave: 1, maxWave: 20 }, world)), cue);
});

test("upper tiers have their own voice", () => {
  const world = { enemies: [], towers: [] };
  const heard = (kind, family, level, v = 50) => eventSound({ kind, arg: ROSTER_TOWERS.findIndex((t) => t.key === family) * 5 + level, x: 0, y: 0, v }, world)?.[0];
  const row = (kind, family) => [0, 1, 2, 3, 4].map((l) => heard(kind, family, l));
  assert.deepEqual(row(EV.FIRE, "archer"), ["bow", "bow", "bow_heavy", "volley", "crossbow"]);
  assert.deepEqual(row(EV.FIRE, "catapult"), ["catapult", "catapult", "catapult_heavy", "trebuchet", "cannon"]);
  assert.deepEqual(row(EV.FIRE, "mage"), ["magic", "magic", "beam", "frost", "thunder"]);
  assert.deepEqual(row(EV.FIRE, "ballista"), ["ballista", "ballista", "ballista_heavy", "slayer", "repeater"]);
  assert.deepEqual(row(EV.FIRE, "alchemist"), ["flask", "lob", "lob", "flask", "spit"]);
  assert.equal(heard(EV.HIT, "mage", 1), "magic_hit");
  assert.equal(heard(EV.HIT, "mage", 2), "beam_hit");
  assert.equal(heard(EV.HIT, "archer", 3), "arrow_hit");
  assert.equal(heard(EV.HIT, "archer", 4), "venom_hit");
  assert.equal(heard(EV.BLAST, "catapult", 2), "boulder");
  assert.equal(heard(EV.BLAST, "catapult", 2, 20), "pebble");
  // venom goes through armor that turns a plain arrow
  const armored = { towers: [], enemies: [{ x: 0, y: 0, kind: ROSTER_FOES.findIndex((f) => f.armor >= 0.5) }] };
  assert.equal(eventSound({ kind: EV.HIT, arg: 2, x: 0, y: 0 }, armored)[0], "clank");
  assert.equal(eventSound({ kind: EV.HIT, arg: 4, x: 0, y: 0 }, armored)[0], "venom_hit");
});

test("animation cues map to effects", () => {
  const cues = ["draw", "crank", "load", "fuse", "charge", "vent", "slam", "cheer", "drum", "bell", "coins", "bubble", "whoosh", "horn"];
  const mage = ROSTER_TOWERS.findIndex((t) => t.key === "mage");
  const used = new Set();
  ROSTER_TOWERS.forEach((t, k) => t.tiers.forEach((_, l) => {
    for (const cue of cues) {
      const s = animSound(cue, k, l);
      assert.ok(EFFECTS.includes(s), `${cue} ${t.key} ${l}`);
      if (cue !== "charge") assert.equal(s, `cue_${cue}`);
      used.add(s);
    }
  }));
  assert.deepEqual([0, 1, 2, 3, 4].map((l) => animSound("charge", mage, l)), ["cue_charge", "cue_charge", "cue_charge", "cue_charge_frost", "cue_charge_storm"]);
  assert.equal(animSound("charge", 0, 3), "cue_charge");
  assert.deepEqual([...used].sort(), EFFECTS.filter((n) => n.startsWith("cue_")).sort());
  assert.equal(animSound("meteor_burst", -1, 0), "meteor_burst");
  for (const cue of ["nope", "", "toString", "constructor", "bow", undefined]) assert.equal(animSound(cue, 0, 0), null);
});

const wasmPath = new URL("../web/td.wasm", import.meta.url);
test("a battle is heard from start to end", { skip: !existsSync(wasmPath) && "web/td.wasm is not built" }, async () => {
  const { instance } = await WebAssembly.instantiate(readFileSync(wasmPath), {});
  const w = instance.exports;
  w.__wasm_call_ctors?.();
  const game = (map, diff = 1, seed = 7) => {
    const h = w.td_create(map, diff | 8, seed), world = newWorld(), hud = newHud(), ear = new BattleEar(), heard = {};
    const out = (kind) => {
      const len = w[`td_${kind}_len`](h), ptr = w.blood_alloc(Math.max(len, 1), 16) >>> 0;
      const n = w[`td_${kind}_copy`](h, ptr, len), b = new Uint8Array(w.memory.buffer, ptr, n).slice();
      w.blood_free(ptr, Math.max(len, 1));
      return b;
    };
    const g = {
      world, hud, heard,
      act: (a, v = 0) => w.td_action(h, a, v),
      at: (p, k = 0) => w.td_pointer(h, (p.col + 0.5) * 64, (p.row + 0.5) * 64, k),
      step(ms = 0) {
        w.td_tick(h, ms);
        assert.ok(readWorld(out("world"), world));
        readHud(out("hud"), hud);
        const cues = [...out("sfx")].map((i) => SFX[i]);
        w.td_sfx_clear(h);
        ear.listen(world, hud, cues, (n) => { heard[n] = (heard[n] || 0) + 1; });
        return g;
      },
      run(secs) { for (let i = 0; i < secs * 20; i++) g.step(50); return g; },
      end: () => w.td_destroy(h),
    };
    return g.step();
  };

  const g = game(0);
  assert.deepEqual([g.hud.gold, g.hud.lives, g.hud.maxWave, g.hud.diff], [270, 20, 20, 1]);
  assert.equal(g.hud.costs.length, ROSTER_TOWERS.length);
  g.act(20, 20000);
  const plots = g.world.layout.plots;
  [0, 5, 4, 1, 2, 3, 6].forEach((k, i) => { g.act(1, k); g.at(plots[i * 2]); g.act(2); g.step(); });
  assert.equal(g.world.towers.length, 7);
  g.act(10); g.at(plots[0], 1); g.act(3); g.act(3); g.act(ACT.SPEC, 1); g.step();
  g.act(5); g.run(40); g.act(13); g.step();
  for (const n of ["select", "build", "muster", "banner", "upgrade", "specialize", "wave", "volley", "coin", "ward"]) assert.ok(g.heard[n], `heard ${n}: ${Object.keys(g.heard)}`);
  for (const n of Object.keys(g.heard)) assert.ok(EFFECTS.includes(n));
  g.act(27, 12); g.step();
  assert.deepEqual([g.hud.phase, g.hud.lives], [1, 12]);
  g.end();

  const r = game(GEN_MAP, 2, 62);
  assert.ok(r.world.layout.gen && r.hud.run && !r.hud.quest);
  assert.equal(cueOf(r.hud), "run");
  r.act(25, 3); r.step();
  assert.equal(ambienceOf(r.hud, r.world.layout), "amb_rain");
  r.act(22, 4); r.act(5); r.step();
  assert.equal(cueOf(r.hud), "boss");
  assert.ok(r.heard.boss);
  r.end();

  const q = game(questId(0));
  q.act(ACT.CLEARED, 0); q.step();
  assert.equal(q.hud.quest.stage, 0);
  assert.equal(cueOf(q.hud), "greenvale");
  q.end();

  const l = game(questId(STAGES.length, 3));
  l.act(ACT.CLEARED, STAGES.length); l.act(5); l.step();
  assert.equal(cueOf(l.hud), "legendary");
  l.end();
});

test("the sound bank holds every effect", () => {
  const bank = JSON.parse(readFileSync(new URL("../web/assets/audio/fx/sfx.json", import.meta.url)));
  assert.deepEqual(Object.keys(bank.cues).sort(), [...EFFECTS].sort());
  assert.deepEqual(Object.keys(bank.loops).sort(), [...LOOPS].sort());
  const clips = [];
  for (const [n, c] of Object.entries(bank.cues)) {
    assert.ok(c.clips.length && c.gain > 0 && c.gain <= 1 && c.max >= 1 && c.prio >= 0 && c.prio <= 3, n);
    clips.push(...c.clips);
  }
  clips.sort((a, b) => a[0] - b[0]);
  clips.forEach(([at, len], i) => assert.ok(len > 0 && at > (i ? clips[i - 1][0] + clips[i - 1][1] : bank.sync + 0.15)));
  // three victory stars ring 0.26 s apart
  assert.ok(bank.cues.star.max >= 3 && bank.cues.star.gap < 0.26);
  // animation cues stay short and give way to the shots
  for (const n of EFFECTS.filter((n) => n.startsWith("cue_"))) {
    const c = bank.cues[n];
    assert.ok(c.prio === 0 && c.max <= 2 && c.gap >= 0.25 && c.gain < bank.cues.bow.gain, n);
    for (const [, len] of c.clips) assert.ok(len >= 0.15 && len <= 0.6, `${n} ${len}`);
  }
  assert.ok(bank.cues.meteor_burst.clips.length >= 2);
});
