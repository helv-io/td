// Checks the 3D battlefield: the camera and picking from any angle, the
// land shaped for hero and generated maps, the 35 tower models and the
// timing and effects of their attacks, and the slowing while aiming.
// usage: node --test tools/world.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { FieldCam, pick, PITCH_MIN, PITCH_MAX, ZOOM_MIN, ZOOM_MAX } from "../web/cam3.js";
import { shapeLand, AREA } from "../web/land3.js";
import { HEROES } from "../web/heroes3.js";
import { parseModel, posedPoint, rowOf } from "../web/foes3.js";
import { parsePack, PACKS } from "../web/props3.js";
import { Keep, CUES, cueKind, pointsOf, towerKey } from "../web/tower3.js";
import { fx } from "../web/fx3.js";
import { volley, SHOTS, makeKeep, aimAt, muzzleOf } from "../web/volley3.js";
import { meteor, FALL, STOP, AIM_PACE, AIM_EASE, easeAim, aimPace, paceAt } from "../web/meteor3.js";
import { TOWER_ART } from "../web/art3.js";
import { ROSTER_TOWERS } from "../web/roster.js";
import { newWorld, readWorld, EV, GEN_MAP, questId } from "../web/wire3.js";

const file = (p) => { const b = readFileSync(new URL(`../web/assets/v3/${p}`, import.meta.url)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.length); };
const near = (a, b, e = 1e-3) => assert.ok(Math.abs(a - b) <= e, `${a} is not ${b}`);

// ---------- camera ----------
const camAt = (W = 1280, H = 720, o = {}) => { const c = new FieldCam(); c.resize(W, H); Object.assign(c.goal, o); c.limit(); c.snap(); return c; };

test("the camera orbits freely, never flips and never rolls", () => {
  const c = camAt();
  c.turn(40, 10); c.dolly(100); c.step(0, true);
  assert.equal(c.now.pitch, PITCH_MAX); assert.equal(c.now.zoom, ZOOM_MAX);
  c.turn(0, -50); c.dolly(1e-6);
  for (let i = 0; i < 300; i++) { c.step(1 / 60); near(c.view.r[1], 0, 1e-9); assert.ok(c.view.u[1] > 0); }
  near(c.now.pitch, PITCH_MIN, 1e-6); near(c.now.zoom, ZOOM_MIN, 1e-6);
  assert.ok(c.away);
  c.reset();
  assert.ok(Math.abs(c.goal.yaw - c.now.yaw) <= Math.PI + 1e-9, "resets the short way round");
  c.step(0, true);
  assert.ok(!c.away);
  camAt().eye.forEach((v, i) => near(c.eye[i], v, 1e-6));
});

test("picking finds the same ground, plot and tower from every angle", () => {
  const ground = (x, z) => 6 * Math.sin(x / 90) * Math.cos(z / 70);
  const plots = [[400, 300], [520, 300], [640, 420], [760, 380], [700, 500]].map(([x, z], i) => ({ x, z, y: ground(x, z), i }));
  for (const [W, H] of [[1280, 720], [390, 844], [844, 390]]) for (let k = 0; k < 12; k++) {
    const c = camAt(W, H, { yaw: k * 0.61, pitch: PITCH_MIN + ((k % 4) / 3) * (PITCH_MAX - PITCH_MIN), zoom: 0.5 + (k % 3) * 0.3, x: 600, z: 400 });
    for (const p of plots) {
      const [sx, sy] = c.project(p.x, p.y, p.z);
      const r = pick(c, sx, sy, ground, [], plots);
      near(r.x, p.x, 0.5); near(r.z, p.z, 0.5);
      assert.equal(r.hit, p);
      // the body of a tower is picked above its foot
      const post = { ...p, r: 28, h: 100 }, [bx, by] = c.project(p.x, p.y + 70, p.z);
      assert.equal(pick(c, bx, by, ground, [post], plots).hit, post);
    }
  }
});

// ---------- land ----------
const wasmPath = new URL("../web/td.wasm", import.meta.url);
const noWasm = { skip: !existsSync(wasmPath) && "web/td.wasm is not built" };
async function sim() {
  const { instance } = await WebAssembly.instantiate(readFileSync(wasmPath), {});
  const w = instance.exports; w.__wasm_call_ctors?.();
  return (map, seed = 7) => {
    const h = w.td_create(map, 1 | 8, seed), world = newWorld();
    const g = {
      world, act: (a, v = 0) => w.td_action(h, a, v), point: (x, y, k = 0) => w.td_pointer(h, x, y, k),
      step(ms = 0) {
        w.td_tick(h, ms);
        const len = w.td_world_len(h), ptr = w.blood_alloc(len, 16) >>> 0, n = w.td_world_copy(h, ptr, len);
        readWorld(new Uint8Array(w.memory.buffer, ptr, n).slice(), world); w.blood_free(ptr, len);
        return world;
      },
      end: () => w.td_destroy(h),
    };
    g.step();
    return g;
  };
}
let props = null;
const scenery = () => (props ||= Object.assign({}, ...PACKS.map((k) => parsePack(file(`props/${k}.glb`)).props)));

test("hero and generated maps become walkable 3D land", noWasm, async () => {
  const open = await sim(), P = scenery();
  const cases = Object.keys(HEROES).map((id, i) => [i, 1, id]);
  for (let s = 0; s < 10; s++) cases.push([GEN_MAP + (s % 7), 100 + s * 37, "greenvale"]);
  for (const s of [0, 5, 9]) cases.push([questId(s), 3, "greenvale"]);
  for (const [map, seed, id] of cases) {
    const g = open(map, seed), L = g.world.layout, land = shapeLand(L, id, { detail: 0.6 }), name = `${map}/${seed}`;
    assert.ok(land.height.a.every(Number.isFinite), name);
    for (const lane of land.lanes) for (const [x, y] of lane) {
      const h = land.walk(x, y);
      assert.ok(h > -3 && h < 16, `${name}: road at height ${h}`);
    }
    for (const [x, y] of land.plots) assert.ok(Math.abs(land.ground(x, y)) < 4, `${name}: plot at height ${land.ground(x, y)}`);
    assert.ok(land.props.some((p) => p.k === "castle"), name);
    assert.equal(land.marks.length, land.lanes.length + 1);
    for (const p of land.props) {
      assert.ok(P[p.k], `${name}: no scenery model ${p.k}`);
      assert.ok(Number.isFinite(p.x + p.y + p.h + p.s + p.yaw), name);
    }
    let tris = 0;
    for (const p of land.props) if (!p.outer) tris += P[p.k].index.length / 3;
    assert.ok(tris < 260000, `${name}: ${tris} triangles of scenery`);
    g.end();
  }
  assert.ok(AREA.w > 1280 && AREA.h > 720);
});

// ---------- towers ----------
const towers = {};
const tower = (k, l) => { const key = towerKey(TOWER_ART[k].key, l); return (towers[key] ||= Object.assign(parseModel(file(`towers/${key}.glb`)), { key })); };
const ALL = TOWER_ART.flatMap((_, k) => [0, 1, 2, 3, 4].map((l) => [k, l]));
const shoots = (k) => ROSTER_TOWERS[k].tiers[0].dmg > 0 && !ROSTER_TOWERS[k].tiers[0].hp;

test("all 35 towers are rigged, animated and within budget", () => {
  assert.equal(ALL.length, 35);
  for (const [k, l] of ALL) {
    const m = tower(k, l), key = m.key, tris = m.index.length / 3;
    assert.ok(m.tower, key);
    assert.ok(m.nb <= 64, `${key}: ${m.nb} bones`);
    assert.ok(tris <= 6500, `${key}: ${tris} triangles`);
    assert.ok(m.lods.length === 2 && m.lods[0].length < m.index.length && m.lods[1].length < m.lods[0].length, `${key} lacks lighter meshes`);
    for (const c of ["idle", "fire", "build", "upgrade", "sell"]) assert.ok(m.clips[c], `${key} lacks ${c}`);
    assert.ok(m.clips.idle.loop && !m.clips.fire.loop, key);
    const f = m.clips.fire;
    assert.ok(f.hit > 0 && f.hit < 1, `${key}: no moment of release`);
    assert.ok(f.hit * f.dur <= 0.75, `${key}: windup of ${f.hit * f.dur}s`);
    assert.ok(m.upper.some((v) => v > 0), `${key}: the shot moves nothing`);
    const cues = Object.entries(f.cues || {});
    assert.ok(cues.length, `${key} has no cues`);
    for (const [c, u] of cues) { assert.ok(CUES.includes(cueKind(c)), `${key}: unknown cue ${c}`); assert.ok(u >= 0 && u <= 1, `${key}: cue ${c} at ${u}`); }
    for (const p of Object.values(m.points)) assert.ok(p.b !== undefined, key);
    if (shoots(k)) { assert.ok(pointsOf(m, "muzzle").length, `${key} has no muzzle`); assert.ok(m.turns, `${key} cannot aim`); }
    assert.ok(m.bones.every(Number.isFinite), key);
  }
});

test("every tier has an attack of its own", () => {
  for (let k = 0; k < TOWER_ART.length; k++) {
    const seen = new Set(SHOTS[k].map((s) => JSON.stringify(s)));
    assert.equal(seen.size, 5, TOWER_ART[k].key);
  }
});

test("aiming turns the muzzle toward the target", () => {
  for (const [k, l] of ALL) {
    const m = tower(k, l);
    if (!m.turns || !m.points.muzzle) continue;
    const g = m.turns.of[m.points.muzzle.b];
    if (!g) continue;
    const o = ((g % 8) - 1) * 4, P = m.turns.pivots, pose = { a: rowOf(m, "idle", 0), b: 0, w: 0, hit: 0 };
    const a = posedPoint(m, "muzzle", pose, 0), b = posedPoint(m, "muzzle", pose, 1.1);
    const ax = a[0] - P[o], az = a[2] - P[o + 2], bx = b[0] - P[o], bz = b[2] - P[o + 2];
    near(Math.hypot(ax, az), Math.hypot(bx, bz), 1e-3);
    if (Math.hypot(ax, az) > 0.05) near(Math.cos(Math.atan2(bx, bz) - Math.atan2(ax, az) - 1.1), 1, 1e-3);
  }
});

test("the windup ends as the simulation fires", () => {
  for (const [k, l] of ALL) {
    if (!shoots(k)) continue;
    const K = new Keep(tower(k, l)), gap = ROSTER_TOWERS[k].tiers[l].cd, dt = 1 / 120, heard = [];
    K.onCue = (c) => heard.push(c);
    for (let shot = 0; shot < 3; shot++) {
      let left = gap;
      while (left > 0) { K.expect(left, gap); K.step(dt); left -= dt; }
      assert.ok(!K.loosed, `${K.m.key} did not wind up`);
      near(K.shot, K.lead, Math.max(0.05, K.lead * 0.1));
      K.loose(gap);
      assert.equal(K.shot, K.lead);
    }
    for (let i = 0; i < 600; i++) K.step(dt);
    assert.equal(K.shot, -1);
    for (const c of K.cues) assert.ok(heard.includes(c.name), `${K.m.key}: cue ${c.name} never sounded`);
    // a windup for a shot that never comes is let go
    K.expect(0.1, gap);
    for (let i = 0; i < 200; i++) K.step(dt);
    assert.equal(K.shot, -1);
  }
});

test("cooldowns read from the simulation foretell its shots", noWasm, async () => {
  const g = (await sim())(0), p = g.world.layout.plots[0];
  g.act(20, 9999); g.act(1, 1); g.point((p.col + 0.5) * 64, (p.row + 0.5) * 64); g.act(2); g.act(10); g.act(5);
  for (let i = 0; i < 6; i++) g.act(21, 12 + (150 + i * 20) * 100);
  const K = new Keep(tower(1, 0)), dt = 1 / 60;
  let seq = 0, shots = 0, ready = 0;
  for (let i = 0; i < 60 * 8; i++) {
    const w = g.step(dt * 1000), t = w.towers[0];
    for (const e of w.events) if (e.seq > seq && e.kind === EV.FIRE) { shots++; if (shots > 1 && !K.loosed) ready++; K.loose(2.2); }
    if (w.events.length) seq = w.events[w.events.length - 1].seq;
    if (t.cd > 0.02) K.expect(t.cd, 2.2);
    K.step(dt);
  }
  assert.ok(shots >= 3 && ready === shots - 1, `${ready} of ${shots - 1} shots anticipated`);
  g.end();
});

// A host for the effects that draws nothing but checks every number.
function host(quality = "high") {
  const man = JSON.parse(readFileSync(new URL("../web/assets/v3/atlas.json", import.meta.url)));
  const S = Object.fromEntries(Object.entries(man.sprites).map(([k, [, , w, h]]) => [k, { w, h, u0: 0, v0: 0, u1: 1, v1: 1 }]));
  const n = { calls: 0 };
  const check = (...a) => { n.calls++; for (const v of a.flat(2)) if (typeof v === "number") assert.ok(Number.isFinite(v), "a broken number was drawn"); assert.ok(a[0] !== undefined); };
  const batch = { span: check, quad3: check };
  const solids = new Proxy({}, { get: () => check });
  const cam = camAt(1280, 720, { x: 640, z: 400, zoom: 0.6 });
  return Object.assign(Object.create(Object.assign({}, fx, volley, meteor)), { cam, S, under: batch, aloft: batch, solids, gy: () => 0, quality, reduced: false, time: 0, n, towers: new Map(), extras: [], k2c: 80, W: 1280, H: 720, def: { scale: 0.8 }, jolt() {}, setShake() {}, thud() {}, shakeEnabled: true, corpses: [] });
}
const frame = (H, dt) => { H.time += dt; H.frameDt = dt; H.stepFx(dt); H.stepExtras(dt); H.drawDecals(); H.drawShells(); H.drawBeams(); H.drawParts(); };

test("every tower's attack plays through and clears away", () => {
  for (const [k, l] of ALL) {
    const H = host(); H.resetFx();
    const t = H.enlistKeep(makeKeep(k, l, 600, 400, tower(k, l), 0.3));
    t.range = 200; t.rx = 700; t.ry = 420;
    const heard = []; H.onSound = (c) => heard.push(c);
    H.towers.set(1, t);
    aimAt(t, 760, 430, 20, true);
    const def = t.def;
    if (shoots(k)) {
      for (let left = 0.6; left > 0; left -= 1 / 30) { t.keep.expect(left, def.cd); H.stepKeep(t, 1 / 30, 1 / 30); H.drawKeepGlow(t); frame(H, 1 / 30); }
      H.loose(t, 760, 430, 20);
      const shots = def.chain ? [] : Array.from({ length: def.volley }, () => H.launch(t, { kind: k, level: l, sx: 600, sy: 400, tx: 760, ty: 430, h1: 20, dur: 0.5 }));
      const m0 = muzzleOf(t, 0);
      assert.ok(Math.hypot(m0.x - 600, m0.y - 400) < 120 && m0.h > 0 && m0.h < 250, `${t.key}: muzzle astray`);
      for (let i = 0; i < 15; i++) { for (const m of shots) { m.t += 1 / 15; H.stepShot(m, 1 / 30); H.drawShot(m); } H.extras.forEach((e) => H.drawShot(e)); H.stepKeep(t, 1 / 30, 1 / 30); frame(H, 1 / 30); }
      if (def.splash) H.blast(k, l, 760, 430, def.splash * 1.25); else if (!def.chain) H.impact(k, l, 760, 430, 20, null, { x: 600, y: 400 });
    } else H.cheer(t);
    // idle life, which never ends, stops before the last second
    for (let i = 0; i < 150; i++) { if (i === 110) t.detail = 0; H.stepKeep(t, 1 / 30, 1 / 30); H.drawKeepGlow(t); frame(H, 1 / 30); }
    assert.ok(heard.length, `${t.key} made no sound`);
    assert.ok(H.n.calls > 20, `${t.key} showed nothing`);
    assert.equal(H.extras.length + H.beams.length + H.later.length, 0, t.key);
  }
});

// ---------- meteor ----------
test("aiming eases to a fifth of normal speed from any speed", () => {
  for (const speed of [1, 2, 3]) {
    let k = 0;
    for (let t = 0; t < AIM_EASE / 2; t += 0.005) k = easeAim(k, true, 0.005);
    const mid = aimPace(k, speed) * speed;
    assert.ok(mid < speed && mid > AIM_PACE);
    for (let t = 0; t < AIM_EASE; t += 0.005) k = easeAim(k, true, 0.005);
    near(aimPace(k, speed) * speed, AIM_PACE, 1e-9);
    for (let t = 0; t < AIM_EASE + 0.01; t += 0.005) k = easeAim(k, false, 0.005);
    assert.equal(aimPace(k, speed), 1);
  }
  assert.equal(paceAt(FALL + STOP / 2), 0, "the freeze at impact");
});

test("the meteor's blast scales with quality and flings its victims", () => {
  const run = (q) => {
    const H = host(q); H.resetFx(); H.resetMeteor();
    H.meteor(8, 5);
    let landed = false;
    for (let i = 0; i < 200 && !landed; i++) { landed = H.tickMeteor(1 / 60); H.updateMeteor(1 / 60); H.drawMeteorGround(); H.drawMeteorSky(); }
    assert.ok(landed);
    H.impactMeteor();
    assert.ok(H.frozen());
    const c = { x: 680, y: 400, art: { h: 46 }, span: 2, linger: 0.5 };
    H.flingBody(c);
    assert.ok(c.flung);
    const count = H.chunks.length + H.parts.length;
    let top = 0;
    for (let i = 0; i < 60 * 16; i++) {
      H.tickMeteor(1 / 60); H.updateMeteor(1 / 60); frame(H, 1 / 60);
      if (c.flung) { H.flyBody(c, 1 / 60); top = Math.max(top, c.flung?.h || 0); }
      if (i % 5 === 0) { H.drawMeteorGround(); H.drawMeteorSky(); }
    }
    assert.ok(top > 20 && c.x > 700 && !c.flung);
    assert.equal(H.chunks.length + H.craters.length + H.parts.length, 0);
    assert.equal(H.pace(), 1);
    return count;
  };
  assert.ok(run("low") < run("high") * 0.7);
});
