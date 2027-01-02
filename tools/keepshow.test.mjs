// Checks the towers of the compendium: the still view, every showcase, the
// change between levels and the sounds that go with them.
// usage: node --test tools/keepshow.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseModel } from "../web/foes3.js";
import { TOWER_ART, ENEMY_ART, SOLDIER_ART } from "../web/art3.js";
import { ROSTER_TOWERS } from "../web/roster.js";
import { EFFECTS } from "../web/sound3.js";
import { CUES } from "../web/tower3.js";
import { BANNER, BARRACKS, MAGE, TOWER_SCALE } from "../web/volley3.js";
import { makeHost } from "../web/host3.js";
import { KeepStage, keepModels, castOf, waveOf, keepHome, cueOf } from "../web/keepshow3.js";
import { towerBounds, drawTower2d } from "../web/rig3.js";

const url = (p) => new URL(`../web/assets/v3/${p}`, import.meta.url);
const models = {};
const model = (k) => {
  if (!models[k]) { const b = readFileSync(url(`${/-\d$/.test(k) ? "towers" : "foes"}/${k}.glb`)); models[k] = Object.assign(parseModel(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)), { key: k }); }
  return models[k];
};
const layout = JSON.parse(readFileSync(url("dio/dio.json")));
const set = (keys) => Object.fromEntries(keys.map((k) => [k, model(k)]));
const DT = 1 / 20;

const atlas = JSON.parse(readFileSync(url("atlas.json"))).sprites;
const sprites = Object.fromEntries(Object.entries(atlas).filter(([k]) => /^(fx|p)-/.test(k)).map(([k, [, , w, h]]) => [k, { w, h, u0: 0, v0: 0, u1: 1, v1: 1 }]));
// Draws nothing, but every number must be sound.
const check = (...a) => { for (const v of a.flat(2)) if (typeof v === "number" && !Number.isFinite(v)) assert.fail("a broken number was drawn"); };

function stage(kind, level) {
  const H = makeHost(), heard = [];
  Object.assign(H, { S: sprites, under: { span: check, quad3: check }, aloft: { span: check, quad3: check }, solids: new Proxy({}, { get: () => check }) });
  const s = new KeepStage(kind, level, set([...keepModels(kind, level), ...castOf(kind, level)]), layout, H, (n) => heard.push(n));
  return { s, H, heard };
}

test("the host scales the camera into battlefield units", () => {
  const H = makeHost(), vp = Float32Array.from({ length: 16 }, (_, i) => i + 1);
  H.look(vp, [1, 2, 3], H.cam.view, 900);
  assert.ok(Math.abs(H.cam.vp[0] - 1 / TOWER_SCALE) < 1e-6 && H.cam.vp[15] === 16);
  assert.deepEqual(H.cam.eye, [1, 2, 3].map((v) => v * TOWER_SCALE));
  let put;
  H.stand({ place: (m, o) => (put = o) }).place(null, { x: 54, y: 0, z: 108, s: 54 });
  assert.deepEqual([put.x, put.z, put.s], [1, 2, 1]);
});

test("every level has a wave it can fight", () => {
  TOWER_ART.forEach((t, kind) => {
    for (let l = 0; l < 5; l++) {
      const w = waveOf(kind, l), def = ROSTER_TOWERS[kind].tiers[l];
      assert.ok(w.length >= 2 && w.length <= 6, `${t.key}-${l}`);
      for (const k of w) { const a = ENEMY_ART.find((a) => a.key === k); assert.ok(a, k); assert.ok(def.air || !a.fly, `${t.key}-${l} cannot hit ${k}`); }
      assert.ok(new Set(w).size <= 3, `${t.key}-${l} loads too many models`);
    }
    assert.ok(keepHome(kind, "show").pitch > keepHome(kind, "still").pitch);
  });
  for (const c of CUES) { const n = cueOf(c, 0, 0); assert.ok(n === null || EFFECTS.includes(n), c); }
});

test("a still tower holds its pose and upgrades in place", () => {
  const { s, H, heard } = stage(0, 0);
  const a = s.t.keep.pose().a;
  for (let i = 0; i < 40; i++) s.step(DT);
  assert.equal(s.mode, "still");
  assert.equal(s.t.keep.pose().a, a);
  assert.equal(s.figures.length, 0);
  s.change(1, set(keepModels(0, 1)));
  assert.equal(s.key, "archer-1");
  assert.equal(s.t.keep.once?.clip, "upgrade");
  assert.ok(heard.includes("upgrade"));
  for (let i = 0; i < 60; i++) { s.step(DT); s.draw(); H.fill(); }
  assert.ok(!s.t.keep.busy);
  s.change(0, {});
  assert.ok(!s.t.keep.busy, "stepping down plays no upgrade");
});

test("every tower showcase plays through and loops", () => {
  TOWER_ART.forEach((t, kind) => {
    for (let l = 0; l < 5; l++) {
      const { s, H, heard } = stage(kind, l), name = s.key;
      const beats = new Set(), clips = new Set();
      let shots = 0, zaps = 0, men = 0, buffed = false, time = 0;
      s.showcase();
      while (s.loops < 1 && time < 45) {
        s.step(DT); time += DT;
        beats.add(s.beat);
        if (s.t.keep.once) clips.add(s.t.keep.once.clip);
        shots = Math.max(shots, H.shots.length);
        zaps = Math.max(zaps, H.beams.filter((b) => b.type === "zap" && b.w > 1).length);
        men = Math.max(men, s.squad.filter((m) => m.shown && !m.dead).length);
        if (s.ally?.buff) buffed = true;
        for (const f of s.figures) assert.ok(Number.isFinite(f.x + f.y + f.z + f.yaw + f.hp) && Math.hypot(f.x, f.z) < 4.5, `${name}: ${f.key} strays in ${s.beat}`);
        if (Math.round(time / DT) % 7 === 0) { s.draw(); H.fill(); const F = s.focus(); assert.ok(F.r > 0 && F.at.every(Number.isFinite)); }
      }
      assert.equal(s.loops, 1, `${name} stuck in ${s.beat}`);
      assert.ok(s.fought < 16, `${name} fought for ${s.fought.toFixed(1)}s`);
      assert.ok(clips.has("build") && beats.has("build") && beats.has("won"), name);
      assert.equal(s.kills, waveOf(kind, l).length, name);
      if (kind === BARRACKS) { assert.equal(men, 3); assert.ok(beats.has("muster") && beats.has("fight")); assert.ok(s.squad.every((m) => m.art === SOLDIER_ART[l])); }
      else if (kind === BANNER) assert.ok(buffed && beats.has("buff"), name);
      else if (kind === MAGE && l === 4) assert.ok(zaps > 0 && !shots, name);
      else assert.ok(shots >= Math.min(2, ROSTER_TOWERS[kind].tiers[l].volley) && beats.has("fight"), name);
      assert.ok(heard.length > 3, `${name} is silent`);
      for (const n of heard) assert.ok(EFFECTS.includes(n), `${name}: unknown sound ${n}`);
      // and round again
      for (let i = 0; i < 100 && s.beat !== "build"; i++) s.step(DT);
      assert.equal(s.beat, "build", `${name} does not start over`);
      s.hold();
      assert.ok(s.mode === "still" && !s.figures.length && !H.shots.length && s.keeps.length === 1 && !s.t.keep.busy);
    }
  });
});

test("upgrading mid showcase carries on", () => {
  for (const kind of [0, 2, BANNER, BARRACKS]) {
    const { s } = stage(kind, 1);
    s.showcase();
    for (let i = 0; i < 20 * 4.5; i++) s.step(DT);
    s.change(2, set([...keepModels(kind, 2), ...castOf(kind, 2)]));
    for (let i = 0; i < 5; i++) s.step(DT);
    const left = s.foes.filter((f) => s.alive(f)).length;
    s.change(3, set([...keepModels(kind, 3), ...castOf(kind, 3)]));
    assert.equal(s.t.keep.once?.clip, "upgrade");
    assert.equal(s.foes.filter((f) => s.alive(f)).length, left);
    for (let i = 0; i < 20 * 40 && s.loops < 1; i++) s.step(DT);
    assert.equal(s.loops, 1, `${s.key} stuck in ${s.beat}`);
  }
});

test("towers drawn without a pose stay flat", () => {
  const S = { "archer-2": { x: 0, y: 0, w: 100, h: 200, ax: 0.5, ay: 0.8, bw: 90 } };
  assert.deepEqual(towerBounds(S, 0, 2), { x0: -50, y0: -160, x1: 50, y1: 40, w: 100, h: 200 });
  const calls = [], g = { drawImage: (...a) => calls.push(a) };
  drawTower2d(g, { image: "img", sprites: S }, 0, 2, 100, 300, 0.5);
  drawTower2d(g, { image: "img", sprites: S }, 0, 2, 100, 300, 0.5, {});
  assert.equal(calls.length, 2);
  assert.deepEqual(calls[0], ["img", 0, 0, 100, 200, 75, 220, 50, 100]);
});
