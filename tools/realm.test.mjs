// Checks the cameras, picking and roads of the 3D menu views: the scout view
// of Quick Play and the overworld.
// usage: node --test tools/realm.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";
import { PITCH_MIN, PITCH_MAX } from "../web/cam3.js";
import { STAGES } from "../web/campdefs.js";
import { canCraft } from "../web/craft3.js";
import * as M from "../web/mapview3.js";

const SCREENS = [[1280, 720], [1920, 1080], [390, 844], [844, 390], [768, 1024], [2560, 1080]];
const near = (a, b, eps = 1e-6) => assert.ok(Math.abs(a - b) <= eps, `${a} is not near ${b}`);
const inside = (cam, x, y, z, m = 0) => { const [px, py, d] = cam.project(x, y, z); return d > 0 && px >= m && px <= cam.W - m && py >= m && py <= cam.H - m; };
const level = (cam) => near(cam.view.r[1], 0, 1e-9);

const file = readFileSync(new URL("../web/assets/v3/realm/relief.bin", import.meta.url));
const relief = M.readRelief(file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength));
const ground = M.sampler(relief), wet = M.sampler(relief, relief.masks, 4, 0);

function realm(W, H, n = 0) {
  const cam = new M.RealmCam();
  cam.resize(W, H);
  cam.home = cam.homeFor(M.SITES[n]);
  cam.reset(true);
  return cam;
}
function scout(W, H, entry = 0) {
  const cam = new M.ScoutCam();
  cam.resize(W, H);
  const { x, z, ...rest } = M.scoutHome(W, H, entry);
  cam.setHome(x, z, rest);
  return cam;
}

test("tracks measure and follow their points", () => {
  const P = M.track([[0, 0], [100, 0], [100, 100]]);
  assert.equal(P.len, 200);
  const p = M.along(P, 150);
  near(p.x, 100); near(p.y, 50); near(p.dy, 1);
  assert.equal(M.along(P, 999).y, 100);
  const q = M.nearestOn([P], 40, 10);
  near(q.d, 10); near(q.at, 40);
  const S = M.spline([[0, 0], [10, 5], [20, 0]]);
  assert.deepEqual(S[0], [0, 0]); assert.deepEqual(S.at(-1), [20, 0]);
});

test("the scout camera keeps its limits and never rolls", () => {
  for (const [W, H] of SCREENS) {
    const cam = scout(W, H);
    assert.ok(!cam.away, `${W}x${H} opens at home`);
    for (const [x, z] of [[100, 100], [1180, 100], [100, 620], [1180, 620], [640, 360]]) assert.ok(inside(cam, x, 0, z), `${x},${z} shows on ${W}x${H}`);
    cam.turn(7, 5); cam.snap(); near(cam.now.pitch, PITCH_MAX); level(cam);
    cam.turn(-3, -9); cam.snap(); near(cam.now.pitch, PITCH_MIN); level(cam);
    cam.dolly(0.01); assert.ok(cam.goal.zoom >= 0.3);
    cam.dolly(1000); assert.ok(cam.goal.zoom <= Math.max(1.3, cam.home.zoom * 1.1) + 1e-9);
    cam.pan(5000, 5000); assert.ok(cam.goal.x < 1280 && cam.goal.z < 720);
    assert.ok(cam.away);
    cam.reset();
    for (let i = 0; i < 200; i++) cam.step(0.016);
    assert.ok(!cam.away); near(Math.sin(cam.now.yaw - cam.home.yaw), 0, 1e-3);
  }
});

test("upright screens show the entrance of a map at the top", () => {
  for (const entry of [0, 1280]) {
    const cam = scout(390, 844, entry);
    assert.ok(cam.project(entry, 0, 360)[1] < cam.project(1280 - entry, 0, 360)[1]);
  }
});

test("plots and towers are picked from any angle", () => {
  const plots = [{ x: 340, y: 360 }, { x: 640, y: 360 }, { x: 940, y: 360 }, { x: 640, y: 660 }];
  const hill = (x, z) => 10 + 8 * Math.sin(x / 90) * Math.cos(z / 70);
  const towers = [{ plot: plots[1], half: 30, top: 100 }];
  const cam = scout(1280, 720);
  for (let i = 0; i < 12; i++) for (const pitch of [PITCH_MIN, 0.8, PITCH_MAX]) {
    Object.assign(cam.goal, { yaw: (i / 12) * Math.PI * 2, pitch, zoom: 0.8 }); cam.snap();
    for (const p of [plots[0], plots[2], plots[3]]) {
      const [x, y] = cam.project(p.x, hill(p.x, p.y), p.y);
      assert.equal(M.pickPlot(cam, x, y, hill, plots, towers).plot, p);
    }
    const t = plots[1], [x, y] = cam.project(t.x, hill(t.x, t.y) + 60, t.y);
    assert.equal(M.pickPlot(cam, x, y, hill, plots, towers).tower, towers[0]);
  }
  assert.equal(M.nearestPlot(plots, 410, 300, (p) => p === plots[0]), plots[1]);
});

test("dragging carries the ground with the pointer", () => {
  const cam = realm(1280, 720);
  cam.dolly(0.6); cam.turn(0.3); cam.snap();
  const a = cam.onPlane(600, 350);
  M.dragGround(cam, 600, 350, 660, 380);
  const [x, y] = cam.project(a.x, 0, a.z);
  near(x, 660, 0.5); near(y, 380, 0.5);
  assert.ok(M.wheelBy(100) > 1 && M.wheelBy(-100) < 1 && M.wheelBy(1e6) < 1.2);
  const [sx, sy, sw, sh] = M.cover(640, 360, 300, 300);
  near(sw, 360); near(sh, 360); near(sx, 140); near(sy, 0);
});

test("two fingers and keys move the view", () => {
  const run = (path) => {
    const cam = realm(1280, 720), two = M.twoFingers(...path(0));
    for (let i = 1; i <= 10; i++) M.moveFingers(cam, two, ...path(i / 10));
    return [two.mode, cam.goal];
  };
  const pair = (r, a, y = 360) => [{ x: 640 - Math.cos(a) * r, y: y - Math.sin(a) * r }, { x: 640 + Math.cos(a) * r, y: y + Math.sin(a) * r }];
  let [mode, g] = run((u) => pair(80 + u * 60, 0));
  assert.equal(mode, "free"); near(g.zoom, 80 / 140, 1e-6);
  [mode, g] = run((u) => pair(80, u * 0.4));
  assert.equal(mode, "free"); near(g.yaw, 0.4, 1e-6);
  [mode, g] = run((u) => pair(80, 0, 360 + u * 40));
  assert.equal(mode, "tilt"); near(g.pitch, M.REALM.pitch + 0.24, 1e-6);
  const cam = scout(1280, 720);
  assert.ok(M.viewKey(cam, "q", false) && cam.away);
  assert.ok(M.viewKey(cam, "r", false, 0.5, true) && !cam.away);
  assert.ok(!M.viewKey(cam, "x", false));
});

test("the overworld camera turns only so far", () => {
  for (const [W, H] of SCREENS) {
    const cam = realm(W, H, 4);
    assert.ok(!cam.away);
    cam.turn(10, 10); cam.snap();
    near(cam.now.yaw, M.REALM.yaw); near(cam.now.pitch, M.REALM.pitchMax); level(cam);
    cam.turn(-20, -20); cam.snap();
    near(cam.now.yaw, -M.REALM.yaw); near(cam.now.pitch, M.REALM.pitchMin); level(cam);
    cam.dolly(0.001); assert.ok(cam.goal.zoom >= M.REALM.zoomMin);
    cam.dolly(1e6); assert.ok(cam.goal.zoom < 2);
    for (const s of [1, -1]) {
      cam.pan(s * 1e5, s * 1e5);
      assert.ok(cam.goal.x > M.BOUNDS.x0 - 200 && cam.goal.x < M.BOUNDS.x1 + 200 && cam.goal.z > M.BOUNDS.z0 - 200 && cam.goal.z < M.BOUNDS.z1 + 200);
    }
    cam.fling(1e5, 0);
    for (let i = 0; i < 300; i++) { cam.step(0.016); level(cam); }
    cam.reset();
    for (let i = 0; i < 100; i++) cam.step(0.016);
    assert.ok(!cam.away && !cam.glide);
    assert.equal(cam.step(0.016), false);
  }
});

test("the overworld opens on the frontier", () => {
  for (const [W, H] of SCREENS) for (let n = 0; n <= M.LAST; n++) {
    const cam = realm(W, H, n), [x, z] = M.SITES[n];
    assert.ok(inside(cam, x, ground(x, z), z, 20), `site ${n} shows on ${W}x${H}`);
    if (M.upright(W, H)) assert.ok(Math.abs(cam.project(x, 0, z)[0] - W / 2) < W * 0.3);
    else if (W / H < 2.3) for (const [a, b] of M.SITES) assert.ok(inside(cam, a, ground(a, b), b), `every site shows on ${W}x${H}`);
  }
});

test("keyboard focus brings a site into view", () => {
  for (const [W, H] of SCREENS) {
    const cam = realm(W, H, 0);
    cam.dolly(0.6); cam.snap();
    for (const [x, z] of M.SITES) {
      cam.reveal(x, 0, z, true);
      assert.ok(inside(cam, x, 0, z, 20), `${x},${z} revealed on ${W}x${H}`);
    }
  }
});

test("a glide eases to its goal and yields to the hand", () => {
  const cam = realm(390, 844, 0), to = cam.homeFor(M.SITES[8]);
  cam.glideTo(to, 1);
  cam.step(0.5);
  assert.ok(cam.now.x > cam.home.x && cam.now.x < to.x);
  cam.step(0.6);
  near(cam.now.x, to.x);
  cam.glideTo(cam.home, 1); cam.turn(0.1);
  assert.equal(cam.glide, null);
});

test("the road joins every site and the march ends at the next", () => {
  assert.equal(M.WAYS.length, M.LAST);
  M.WAYS.forEach((P, i) => {
    const end = P.at(-1), [x, z] = M.SITES[i + 1];
    near(end.x, x); near(end.y, z);
    assert.ok(P.len > 40);
    assert.ok(!M.marchAt(0, P.len).walking);
    let d = -1;
    for (let t = 0; t <= M.MARCH.wait + M.MARCH.walk + 0.1; t += 0.05) { const m = M.marchAt(t, P.len); assert.ok(m.d >= d - 1e-9 && m.d <= P.len); d = m.d; }
    assert.ok(M.marchAt(M.MARCH.wait + M.MARCH.walk, P.len).done);
  });
  for (const L of M.wayStones()) for (const s of L) assert.ok(s.u > 0 && s.u < 1);
  for (let n = 0; n <= M.LAST; n++) {
    const r = M.restAt(n), [x, z] = M.SITES[n];
    assert.ok(Math.hypot(r.x - x, r.z - z) > 20 && Math.hypot(r.x - x, r.z - z) < 100);
    if (n) assert.ok(M.veilEdge(n) >= M.veilEdge(n - 1));
    if (n < STAGES.length) assert.ok(M.veilEdge(n) > x, `site ${n} stands clear of the veil`);
  }
});

test("the relief fits the road", () => {
  assert.equal(relief.depth, M.DEPTH);
  assert.equal(relief.props.length, relief.count);
  assert.equal(relief.props.filter((p) => p.k.startsWith("peak")).length, relief.peaks.length);
  for (const [x, z] of M.SITES) {
    assert.ok(wet(x, z) < 10, "sites stand on dry land");
    assert.ok(Math.abs(ground(x + 15, z) - ground(x - 15, z)) < 12 && Math.abs(ground(x, z + 15) - ground(x, z - 15)) < 12, "sites are level");
  }
  const b = relief.bridge;
  assert.ok(M.nearestOn(M.WAYS, b.x, b.z).d < 8, "the bridge carries the road");
  for (const P of M.WAYS) for (const p of P) if (Math.hypot(p.x - b.x, p.y - b.z) > b.len / 2) assert.ok(wet(p.x, p.y) < 60, "the road keeps out of the water");
  for (const k of [...relief.kinds, "waystone"]) assert.ok(canCraft(k), `${k} can be drawn without its pack`);
  for (const f of ["land.webp", "cliffs.webp"]) assert.ok(existsSync(new URL(`../web/assets/v3/realm/${f}`, import.meta.url)));
});

test("quality follows the choice, then the device", () => {
  assert.equal(M.qualityFor("low", false), "low");
  assert.equal(M.qualityFor(null, true), "medium");
  assert.equal(M.qualityFor("odd", false), "high");
  assert.equal(M.pixelRatio("low", 3, 390, 844), 1);
  const k = M.pixelRatio("high", 3, 2560, 1440);
  assert.ok(2560 * 1440 * k * k <= M.BUDGET.high.pixels + 1);
  for (const [W, H] of SCREENS) assert.ok(M.nodeUnit(W, H) > 0.5 && M.nodeUnit(W, H) < 1.5);
});
