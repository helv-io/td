// Checks the shipped creature models, the compendium's camera and showcase,
// and the timing of the meteor.
// usage: node --test tools/foes.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseModel, rowOf, pointAt, posedPoint, extentAt, Actor, Skinner } from "../web/foes3.js";
import { ENEMY_ART, LOOT_ART, MODEL_KEYS } from "../web/art3.js";
import * as show from "../web/show3.js";
import { Orbit, Stage, CAST, REGIONS, POSES, castModels, PITCH_MIN, PITCH_MAX, ZOOM_MIN, ZOOM_MAX, HOME } from "../web/show3.js";
import { FALL, CALM_FALL, paceAt, descentAt } from "../web/meteor3.js";

const file = (p) => readFileSync(new URL(`../web/assets/v3/${p}`, import.meta.url));
const models = {};
const model = (k) => {
  if (!models[k]) { const b = file(`foes/${k}.glb`); models[k] = Object.assign(parseModel(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)), { key: k }); }
  return models[k];
};
const layout = JSON.parse(file("dio/dio.json"));

// Lowest and highest point of a model in one baked frame.
function span(m, row) {
  let lo = Infinity, hi = -Infinity;
  const n = m.pos.length / 3, r = Math.round(row);
  for (let i = 0; i < n; i += 3) {
    let y = 0;
    for (let j = 0; j < 4; j++) {
      const w = m.weights[i * 4 + j]; if (!w) continue;
      const o = (r * m.nb + m.joints[i * 4 + j]) * 12 + 4, b = m.bones;
      y += w * (b[o] * m.pos[i * 3] + b[o + 1] * m.pos[i * 3 + 1] + b[o + 2] * m.pos[i * 3 + 2] + b[o + 3]);
    }
    lo = Math.min(lo, y); hi = Math.max(hi, y);
  }
  return [lo / m.height, hi / m.height];
}

test("every creature has a rigged model within budget", () => {
  for (const k of MODEL_KEYS) {
    const m = model(k), tris = m.index.length / 3;
    assert.ok(m.nb > 4 && m.nb <= 64, `${k}: ${m.nb} bones`);
    assert.ok(tris <= (k === "dragon" ? 14000 : 6000), `${k}: ${tris} triangles`);
    assert.ok(m.height > 0.2, k);
    for (const c of ["walk", "idle", "attack", "hit", "death"]) assert.ok(m.clips[c], `${k} lacks ${c}`);
    assert.ok(m.clips.walk.loop && m.clips.idle.loop && !m.clips.death.loop && !m.clips.attack.loop, k);
    assert.ok(m.clips.attack.hit > 0 && m.clips.attack.hit < 1, `${k} attack has no hit`);
    assert.ok(m.clips.death.land > 0 && m.clips.death.land <= 1, `${k} death has no land`);
    assert.ok(m.upper.some((v) => v > 0), `${k} has no upper body for flinching`);
    assert.ok(m.bones.every(Number.isFinite), `${k} has broken bones`);
    for (let i = 0; i < m.weights.length; i += 4) assert.ok(Math.abs(m.weights[i] + m.weights[i + 1] + m.weights[i + 2] + m.weights[i + 3] - 1) < 0.02, `${k} weights`);
    for (const p of Object.values(m.points)) assert.ok(p.b !== undefined, k);
  }
  assert.ok(model("dragon").clips.roar && model("dragon").clips.breath && model("dragon").points.mouth);
  for (const k of ["shaman", "necro"]) assert.ok(model(k).clips.cast && model(k).points.cast, k);
  assert.ok(model("ram").clips.cast && model("skeleton").clips.rise);
});

test("creatures stand on the ground and come to rest on it", () => {
  for (const a of [...ENEMY_ART, ...LOOT_ART]) {
    const m = model(a.key);
    const [lo, hi] = span(m, rowOf(m, "idle", 0)), [dlo, dhi] = span(m, rowOf(m, "death", 1));
    if (!a.fly) assert.ok(lo > -0.12 && lo < 0.3, `${a.key} stands at ${lo.toFixed(2)}`);
    assert.ok(dlo > -0.25 && dlo < 0.3, `${a.key} corpse rests at ${dlo.toFixed(2)}`);
    assert.ok(dhi - dlo < (hi - lo) * 0.95 || a.fly, `${a.key} corpse is still standing`);
  }
});

test("clips blend and flinch", () => {
  const m = model("orc"), A = new Actor(m);
  A.play("idle", 0.1);
  A.show("attack", 0.2, 0.2);
  A.step(0.1);
  const p = A.pose();
  assert.ok(p.w > 0 && p.w < 1 && p.a !== p.b);
  A.step(0.2); A.react(); A.step(0.1);
  assert.equal(A.pose().w, 0);
  assert.ok(A.pose().hit > 0);
  A.step(5);
  assert.equal(A.pose().hit, 0);
  for (const c of ["idle", "walk", "attack", "death"]) for (let i = 0; i <= 8; i++) {
    const [lo, hi] = extentAt(m, rowOf(m, c, i / 8));
    assert.ok(hi.every((v, j) => v > lo[j]) && hi[1] > 0, `${c} at ${i / 8}`);
  }
  assert.deepEqual(posedPoint(m, "mouth", A.pose()), pointAt(m, "mouth", A.row));
});

test("named points sit where they belong", () => {
  const at = (k, p) => { const m = model(k); return pointAt(m, p, rowOf(m, "idle", 0)).map((v) => v / m.height); };
  for (const k of ["dragon", "wyvern", "warg"]) assert.ok(at(k, "mouth")[2] > 0.3, `${k} mouth is in front`);
  assert.ok(at("necro", "cast")[1] > 0.6 && at("shaman", "cast")[1] > 0.4);
  const door = at("dio_gate", "door"), muzzle = at("dio_tower", "muzzle");
  assert.ok(Math.abs(door[0]) < 0.1 && door[1] > 0.15 && door[1] < 0.6 && Math.abs(door[2]) < 0.3);
  assert.ok(muzzle[1] > 0.4 && muzzle[1] < 0.9);
  for (const p of ["torch0", "torch1"]) assert.ok(at("dio_gate", p)[1] > 0.1);
});

test("a horde is queued by kind and level of detail", () => {
  const m = model("orc"), o = model("goblin");
  const S = Object.assign(Object.create(Skinner.prototype), { INST: 24, world: true, queue: new Map() });
  for (let i = 0; i < 60; i++) S.place(i % 3 ? m : o, { x: i, y: 0, z: 2, s: 40, yaw: 0.5, a: 3, lod: i % 2, tint: [1, 0, 0, 0.5] });
  const count = (k) => S.queue.get(k).reduce((n, q) => n + (q ? q.n : 0), 0);
  assert.equal(count(m), 40); assert.equal(count(o), 20);
  if (m.lods.length) assert.ok(S.queue.get(m)[1].n > 0 && m.lods[0].length < m.index.length);
  const d = S.queue.get(o)[0].d;
  assert.deepEqual([d[0], d[2], d[3], d[11], d[12], d[21]], [0, 2, 40, 0.5, 3, 1]);
  S.clear();
  assert.equal(count(m) + count(o), 0);
});

test("the viewer orbits freely and never flips", () => {
  const o = new Orbit();
  o.turn(20, 5); o.dolly(100); o.step(0, true);
  assert.ok(Math.abs(o.yaw - (HOME.yaw + 20)) < 1e-9);
  assert.equal(o.pitch, PITCH_MAX); assert.equal(o.zoom, ZOOM_MAX);
  o.turn(0, -50); o.dolly(1e-6);
  for (let i = 0; i < 200; i++) o.step(0.05);
  assert.ok(Math.abs(o.pitch - PITCH_MIN) < 1e-6 && Math.abs(o.zoom - ZOOM_MIN) < 1e-6);
  o.reset(); o.step(0, true);
  const d = o.dir(), h = new Orbit().dir();
  d.forEach((v, i) => assert.ok(Math.abs(v - h[i]) < 1e-9));
});

test("every showcase plays through and loops", () => {
  assert.equal(REGIONS.length, 3);
  for (const { key } of ENEMY_ART) {
    assert.ok(CAST[key], key);
    const set = Object.fromEntries(castModels(key).map((k) => [k, model(k)]));
    const seen = new Set();
    const s = new Stage(key, set, layout, (k) => seen.add(k));
    // standing still, the creature holds one pose
    assert.ok(POSES[key] && set[key].clips[POSES[key][0]], `${key} has no pose`);
    assert.equal(s.mode, "still");
    const held = { ...s.foe.pose }, y = s.foe.y;
    for (let i = 0; i < 60; i++) s.step(1 / 30);
    assert.deepEqual(s.foe.pose, held, key);
    assert.ok(s.foe.y === y && !s.foe.once && s.beat === "", key);
    const F = s.focus();
    assert.ok(F.r > 0.5 && F.r < 4 && F.at.every(Number.isFinite), key);
    seen.clear();
    s.showcase();
    const beats = new Set();
    let hurt = false;
    for (let i = 0; i < 30 * 60 && s.loops < 2; i++) {
      s.step(1 / 30);
      beats.add(s.beat);
      if (s.guard.hp < 1 || s.gate.shake > 0 || s.tower.burn > 0) hurt = true;
      for (const f of s.figures) assert.ok(Number.isFinite(f.x + f.y + f.z + f.yaw) && Math.hypot(f.x, f.z) < 5, `${key} strays in ${s.beat}`);
    }
    assert.equal(s.loops, 2, `${key} stuck in ${s.beat}`);
    assert.deepEqual([...beats], ["enter", "attack", "hit", "death", "rest"], key);
    assert.ok(hurt && seen.has("loose") && seen.has("death"), key);
    s.hold();
    assert.ok(s.mode === "still" && s.foe.shown && s.foe.hp === 1 && !s.shots.length && !s.foe.dead);
    assert.deepEqual(s.foe.pose, held, key);
  }
  assert.equal(show.clipsOf, undefined);
});

test("slow motion around the meteor is brief and bounded", () => {
  let before = 0, after = 0;
  const dt = 1 / 240;
  for (let t = 0; t < FALL; t += dt) before += paceAt(t) * dt;
  for (let t = FALL; t < FALL + 3; t += dt) after += (1 - paceAt(t)) * dt;
  assert.ok(before < 0.5, `${before}s of battle pass during the fall`);
  assert.ok(after > 0.2 && after < 1);
  assert.ok(paceAt(FALL - 0.2) < 0.2);
  assert.equal(paceAt(FALL + 1.5), 1);
  assert.equal(paceAt(CALM_FALL, true), 1);
  for (const calm of [false, true]) {
    let last = 0;
    const len = calm ? CALM_FALL : FALL;
    for (let t = 0; t <= len; t += dt) { const u = descentAt(t, calm); assert.ok(u >= last - 1e-9 && u <= 1); last = u; }
    assert.ok(Math.abs(descentAt(len, calm) - 1) < 1e-9);
  }
});
