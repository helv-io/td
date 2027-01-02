// Checks when the wave splash shows and what it announces, against the
// waves the compiled simulation really sends.
// usage: node --test tools/splash.test.mjs   (after building web/td.wasm)
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { waveSplash, championOf, WaveWatch } from "../web/splash3.js";
import { EFFECTS, bossWave } from "../web/sound3.js";
import { ROSTER_FOES } from "../web/roster.js";
import { STAGES } from "../web/campdefs.js";
import { newWorld, readWorld, newHud, readHud, ACT, GEN_MAP, CHAMPION, questId } from "../web/wire3.js";

const foes = (o) => ROSTER_FOES.map((_, i) => o[i] || 0);
const hudOf = (o) => ({ ...newHud(), maxWave: 20, preview: foes({ 0: 5 }), ...o });

test("each kind of wave has its splash", () => {
  const at = (o, f) => waveSplash(hudOf({ waveActive: 1, ...o }), f);
  let s = at({ wave: 3 }, foes({ 0: 8 }));
  assert.deepEqual([s.kind, s.line, s.say, s.sting], ["wave", "of 20", "Wave 3 of 20", "splash"]);
  s = at({ wave: 37, maxWave: 0 }, foes({ 0: 8 }));
  assert.deepEqual([s.kind, s.line, s.say], ["wave", "", "Wave 37"]);
  s = at({ wave: 5 }, foes({ 0: 8, 5: 1 }));
  assert.deepEqual([s.kind, s.line, s.note, s.sting], ["boss", "The Red Dragon", "", "splash_boss"]);
  assert.match(s.say, /Wave 5 of 20.*Red Dragon/);
  assert.equal(at({ wave: 20 }, foes({ 5: 1 })).note, "Final wave");
  // what the wave holds outranks the rule of thumb
  assert.equal(at({ wave: 5 }, foes({ 0: 8 })).kind, "wave");
  assert.equal(at({ wave: 7 }, foes({ 5: 1 })).kind, "boss");
  assert.equal(at({ wave: 10 }, null).kind, "boss");
  s = at({ wave: 10, maxWave: 10, quest: { stage: 2, variant: 0 } }, foes({ 3: 4 }));
  assert.deepEqual([s.kind, s.line, s.note], ["champ", "Champion Armored Knight", "Final wave"]);
  s = at({ wave: 4, maxWave: 4, quest: { stage: 2, variant: 2 } }, foes({ 3: 4 }));
  assert.deepEqual([s.kind, s.line, s.note], ["champ", "Final wave", ""]);
  for (const k of ["splash", "splash_boss"]) assert.ok(EFFECTS.includes(k));
});

test("only a wave getting underway shows a splash", () => {
  const w = new WaveWatch(), hud = hudOf({ wave: 4, preview: foes({ 5: 1 }) });
  assert.equal(w.see(hud), null);
  Object.assign(hud, { wave: 5, waveActive: 1, preview: foes({ 0: 9 }) });
  assert.equal(w.see(hud).kind, "boss");
  assert.equal(w.see(hud), null);
  hud.wave = 8; // set by hand mid wave
  assert.equal(w.see(hud), null);
  hud.waveActive = 0;
  assert.equal(w.see(hud), null);
  hud.wave = 12; // set by hand between waves
  assert.equal(w.see(hud), null);
  // a jump and a start in one step: the remembered preview is stale
  Object.assign(hud, { wave: 15, waveActive: 1 });
  assert.equal(w.see(hud).kind, "boss");
  w.reset();
  assert.equal(w.see(hudOf({ wave: 3, waveActive: 1, phase: 2 })), null);
});

const wasmPath = new URL("../web/td.wasm", import.meta.url);
test("the splash agrees with the simulation", { skip: !existsSync(wasmPath) && "web/td.wasm is not built" }, async () => {
  const { instance } = await WebAssembly.instantiate(readFileSync(wasmPath), {});
  const w = instance.exports;
  w.__wasm_call_ctors?.();
  const game = (map, diff = 1, seed = 7) => {
    const h = w.td_create(map, diff | 8, seed), world = newWorld(), hud = newHud();
    const out = (kind) => {
      const len = w[`td_${kind}_len`](h), ptr = w.blood_alloc(Math.max(len, 1), 16) >>> 0;
      const n = w[`td_${kind}_copy`](h, ptr, len), b = new Uint8Array(w.memory.buffer, ptr, n).slice();
      w.blood_free(ptr, Math.max(len, 1));
      return b;
    };
    const g = {
      world, hud,
      act: (a, v = 0) => w.td_action(h, a, v),
      step(ms = 0) { w.td_tick(h, ms); readHud(out("hud"), hud); return g; },
      look() { readWorld(out("world"), world); return world; },
      end: () => w.td_destroy(h),
    };
    return g.step();
  };

  // Every wave's contents, read from the preview, against the rule the music follows.
  const scan = (map, diff, seed, waves, label) => {
    const g = game(map, diff, seed), n = g.hud.maxWave || waves;
    let bosses = 0;
    for (let i = 1; i <= n; i++) {
      g.act(22, i - 1); g.step();
      const hud = { ...g.hud, wave: i, waveActive: 1 };
      if (hud.quest) {
        // the campaign reports its own boss flag only once the wave began
        g.act(22, i); g.step();
        hud.quest = { ...g.hud.quest };
        g.act(22, i - 1); g.step();
      }
      const s = waveSplash(hud, g.hud.preview);
      assert.equal(s.kind === "boss", !!bossWave(hud), `${label} wave ${i}`);
      if (s.kind === "boss") bosses++;
      if (g.hud.maxWave && i === n) assert.notEqual(s.kind, "wave", `${label} ends on a finale`);
    }
    g.end();
    return bosses;
  };
  for (const map of [0, 1, 2]) {
    assert.equal(scan(map, 1, 7, 20, `map ${map}`), 4);
    scan(map, 1 | 4, 7, 40, `endless map ${map}`);
  }
  for (const seed of [1, 62, 123, 4242]) assert.equal(scan(GEN_MAP, 1, seed, 40, `run ${seed}`), 8);
  scan(GEN_MAP + 3, 2, 99, 30, "deep run");
  assert.equal(scan(questId(STAGES.length, 3), 1, 5, 15, "legendary"), 3);

  // The last wave of every stage and challenge, started for real.
  STAGES.forEach((st, i) => [0, 1, 2].forEach((v) => {
    scan(questId(i, v), 1, 7, 0, `${st.key}/${v}`);
    const g = game(questId(i, v)), watch = new WaveWatch();
    g.act(ACT.CLEARED, STAGES.length);
    g.act(22, g.hud.maxWave - 1); g.step();
    assert.equal(watch.see(g.hud), null);
    g.act(5); g.step();
    const s = watch.see(g.hud);
    for (let k = 0; k < 12; k++) g.step(50);
    const champ = g.look().enemies.find((e) => e.affix === CHAMPION);
    const label = `${st.key}/${v}`;
    assert.equal(championOf(g.hud), champ ? champ.kind : -1, label);
    if (champ) assert.equal(s.line, `Champion ${ROSTER_FOES[champ.kind].name}`, label);
    else assert.equal(s.line, g.hud.quest.boss ? "The Red Dragon" : "Final wave", label);
    g.end();
  }));
});
