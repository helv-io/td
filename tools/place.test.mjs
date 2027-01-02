// Checks that popups land where they are asked to and never on a reserved
// region, on made up screens and on the game's own layouts.
// usage: node --test tools/place.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { place, arrange, freeRects, largestFree, rect, overlaps, inside, shared, union, apart, grow, areaOf, widthOf, heightOf, SIDES, SPOTS } from "../web/place3.js";

const view = { width: 1000, height: 700 }, V = rect(0, 0, 1000, 700);
const size = (width, height) => ({ width, height });
const clear = (r, hard, v = V, pad = 0) => {
  assert.ok(r, "a rect was found");
  assert.ok(inside(r, v), `${JSON.stringify(r)} lies inside the view`);
  for (const h of hard) assert.ok(!overlaps(r, pad ? grow(h, pad) : h), `${JSON.stringify(r)} covers ${JSON.stringify(h)}`);
};
function rng(s) { return () => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296); }

test("geometry", () => {
  const a = rect(0, 0, 10, 10), b = rect(10, 0, 10, 10), c = rect(5, 5, 10, 10);
  assert.ok(!overlaps(a, b));
  assert.ok(overlaps(a, c));
  assert.equal(shared(a, c), 25);
  assert.equal(shared(a, b), 0);
  assert.deepEqual(union([a, null, c]), rect(0, 0, 15, 15));
  assert.equal(union([]), null);
  assert.equal(apart(a, rect(13, 14, 5, 5)), 5);
  assert.ok(inside(rect(1, 1, 2, 2), a) && !inside(c, a));
});

test("free space is every maximal empty rectangle", () => {
  assert.deepEqual(freeRects(V, []), [V]);
  assert.deepEqual(freeRects(V, [rect(-5, -5, 2000, 2000)]), []);
  const f = freeRects(V, [rect(400, 300, 200, 100)]);
  assert.equal(f.length, 4);
  for (const r of f) assert.ok(!overlaps(r, rect(400, 300, 200, 100)));
  assert.deepEqual(largestFree(V, [rect(0, 0, 1000, 100)]), rect(0, 100, 1000, 600));
  // empty and broken rects are ignored
  assert.deepEqual(freeRects(V, [rect(5, 5, 0, 10), { left: NaN, top: 0, right: 5, bottom: 5 }, null]), [V]);
});

test("a popup takes its first choice when free", () => {
  const a = rect(450, 300, 100, 100);
  const at = (side) => place({ view, size: size(200, 80), anchor: a, prefer: [side], gap: 10 });
  assert.deepEqual(at("right").rect, rect(560, 310, 200, 80));
  assert.deepEqual(at("left").rect, rect(240, 310, 200, 80));
  assert.deepEqual(at("top").rect, rect(400, 210, 200, 80));
  assert.deepEqual(at("bottom").rect, rect(400, 410, 200, 80));
  assert.equal(at("right:start").rect.top, 300);
  assert.equal(at("right:end").rect.bottom, 400);
  assert.equal(at("left").side, "left");
  for (const [spot, [fx, fy]] of Object.entries(SPOTS)) {
    const r = place({ view, size: size(200, 100), prefer: [spot], margin: 10 });
    assert.deepEqual([r.rect.left, r.rect.top], [10 + 780 * fx, 10 + 580 * fy], spot);
  }
  assert.deepEqual(place({ view, size: size(100, 50), prefer: [{ left: 30, top: 40 }] }).rect, rect(30, 40, 100, 50));
  assert.deepEqual(place({ view, size: size(100, 50), prefer: [{ x: 500, y: 600, ay: 1 }] }).rect, rect(450, 550, 100, 50));
  assert.deepEqual(place({ view, size: size(100, 50) }).rect, rect(450, 325, 100, 50));
});

test("it flips to the next side at an edge or an obstacle", () => {
  const edge = place({ view, size: size(200, 80), anchor: rect(850, 300, 100, 100), prefer: ["right", "left"] });
  assert.equal(edge.side, "left");
  const a = rect(450, 300, 100, 100), wall = rect(560, 0, 440, 700);
  const r = place({ view, size: size(200, 80), anchor: a, prefer: ["right", "left", "top"], hard: [wall], gap: 10 });
  assert.equal(r.side, "left");
  clear(r.rect, [wall, a]);
  // sliding a little beats giving up the preferred side
  const s = place({ view, size: size(200, 80), anchor: a, prefer: ["right", "left"], hard: [rect(600, 200, 100, 120)], gap: 10, step: 100 });
  assert.equal(s.side, "right");
  assert.equal(s.rect.top, 320);
});

test("clearance and margins hold", () => {
  const hard = [rect(0, 0, 1000, 60)];
  const r = place({ view, size: size(200, 50), prefer: ["top-center"], hard, pad: 8, margin: 12 });
  assert.equal(r.rect.top, 68);
  const c = place({ view, size: size(200, 50), prefer: ["bottom-right"], margin: 12 });
  assert.deepEqual([c.rect.right, c.rect.bottom], [988, 688]);
  // a view that does not start at the origin, as with safe areas
  const v = rect(40, 20, 800, 400);
  clear(place({ view: v, size: size(100, 100), prefer: [{ left: -50, top: -50 }] }).rect, [], v);
});

test("the anchor stays clear unless asked otherwise", () => {
  const a = rect(400, 300, 200, 100);
  const r = place({ view, size: size(100, 50), anchor: a, prefer: ["center"] });
  clear(r.rect, [a]);
  assert.ok(overlaps(place({ view, size: size(100, 50), anchor: a, prefer: ["center"], overAnchor: true }).rect, a));
});

test("soft rects bend the choice but never forbid it", () => {
  const a = rect(450, 300, 100, 100), soft = [rect(560, 280, 220, 140)];
  const o = { view, size: size(200, 80), anchor: a, prefer: ["right", "left"], gap: 10, soft };
  const r = place(o);
  assert.equal(shared(r.rect, soft[0]), 0);
  const all = place({ ...o, soft: [V] });
  assert.ok(all.fits);
  assert.equal(all.side, "right");
  // the lighter of two evils
  const pick = place({ view, size: size(100, 100), prefer: ["middle-left", "middle-right"], step: 10, soft: [{ ...rect(0, 0, 500, 700), weight: 5 }, { ...rect(500, 0, 500, 700), weight: 0.5 }] });
  assert.ok(pick.rect.left >= 500);
});

test("reach limits how far a popup strays", () => {
  const hard = [rect(0, 0, 1000, 400)];
  assert.ok(place({ view, size: size(100, 50), prefer: ["top-center"], hard }).ok);
  const r = place({ view, size: size(100, 50), prefer: ["top-center"], hard, reach: 100 });
  assert.ok(!r.ok && r.rect === null);
});

test("an earlier place is kept while it works", () => {
  const a = rect(450, 300, 100, 100), o = { view, size: size(200, 80), anchor: a, prefer: ["right", "left"], gap: 10 };
  const kept = place({ ...o, keep: { rect: rect(240, 310, 200, 80), side: "left" } });
  assert.equal(kept.side, "left");
  const lost = place({ ...o, hard: [rect(0, 0, 440, 700)], keep: kept });
  assert.equal(lost.side, "right");
  const loose = place({ view, size: size(100, 50), prefer: ["top-center"], keep: { rect: rect(450, 60, 100, 50), side: "top-center" } });
  assert.equal(loose.rect.top, 60);
});

test("when nothing fits it says so and offers the free room", () => {
  const hard = [rect(0, 0, 1000, 500), rect(0, 500, 700, 200)];
  const r = place({ view, size: size(400, 300), hard });
  assert.deepEqual([r.ok, r.fits, r.shrunk, r.rect], [false, false, false, null]);
  assert.deepEqual(r.free, rect(700, 500, 300, 200));
  assert.deepEqual(r.room, r.free);
  const full = place({ view, size: size(10, 10), hard: [V] });
  assert.deepEqual([full.ok, full.free, full.room], [false, null, null]);
  assert.equal(place({ view, size: size(2000, 10) }).fits, false);
});

test("shrinking, reflowing and scaling", () => {
  const hard = [rect(0, 0, 1000, 500)];
  let r = place({ view, size: size(300, 400), hard, min: size(300, 150) });
  assert.deepEqual([r.ok, r.fits, r.shrunk], [true, false, true]);
  assert.equal(heightOf(r.rect), 200);
  clear(r.rect, hard);
  assert.equal(place({ view, size: size(300, 400), hard, min: size(300, 250) }).ok, false);

  // text that grows taller as it narrows
  const col = [rect(250, 0, 750, 700)], fit = (w) => Math.ceil(12000 / w);
  r = place({ view, size: size(400, 30), hard: col, min: size(150, 0), fit });
  assert.deepEqual([widthOf(r.rect), heightOf(r.rect)], [250, 48]);
  const low = [rect(250, 0, 750, 700), rect(0, 40, 250, 660)];
  assert.equal(place({ view, size: size(400, 30), hard: low, min: size(150, 0), fit }).ok, false);
  r = place({ view, size: size(400, 30), hard: low, min: size(150, 0), fit, scroll: true });
  assert.equal(heightOf(r.rect), 40);

  r = place({ view, size: size(600, 400), hard, scale: 0.4 });
  assert.equal(r.scale, 0.5);
  assert.deepEqual([widthOf(r.rect), heightOf(r.rect)], [300, 200]);
  assert.equal(place({ view, size: size(600, 400), hard, scale: 0.6 }).ok, false);

  // of two rooms, the one that keeps the width wins
  r = place({ view, size: size(300, 300), hard: [rect(0, 0, 1000, 300), rect(200, 300, 100, 400), rect(300, 520, 700, 180)], min: size(150, 150) });
  assert.equal(widthOf(r.rect), 300);
});

test("snapping keeps to whole pixels", () => {
  const r = place({ view: size(391, 701), size: size(100.4, 50.2), anchor: rect(100.3, 200.6, 51.1, 60.2), hard: [rect(0, 0, 391, 210.5)], gap: 7.5, pad: 5.5, snap: true });
  for (const v of Object.values(r.rect)) assert.ok(Number.isInteger(v), String(v));
  clear(r.rect, [rect(100.3, 200.6, 51.1, 60.2), rect(0, 0, 391, 210.5)], rect(0, 0, 391, 701));
});

test("many popups are placed by priority", () => {
  const hard = [rect(0, 0, 1000, 60)];
  const out = arrange(view, hard, [
    { id: "toast", rank: 5, size: size(300, 50), prefer: ["top-center"] },
    { id: "panel", rank: 0, size: size(300, 120), prefer: ["top-center"] },
    { id: "skip", rank: 1, wait: true, size: size(10, 10) },
  ], { pad: 6 });
  assert.equal(out.get("panel").rect.top, 66);
  assert.ok(out.get("toast").ok);
  clear(out.get("toast").rect, [...hard, out.get("panel").rect], V, 6);
  assert.ok(out.get("skip").deferred && !out.get("skip").ok);

  // the lesser one waits when the greater fills the room
  const tight = arrange(size(400, 300), [], [{ id: "toast", rank: 9, size: size(200, 100) }, { id: "panel", rank: 0, size: size(400, 250) }]);
  assert.ok(tight.get("panel").ok);
  assert.ok(tight.get("toast").deferred && tight.get("toast").rect === null);

  // fallbacks run in turn; `alone` drops shared rects but not placed ones
  const fb = arrange(size(400, 300), [rect(0, 0, 400, 250)], [
    { id: "a", rank: 0, size: size(400, 50) },
    { id: "b", rank: 1, size: size(200, 100), then: [null, { min: size(200, 90) }, () => ({ alone: true, hard: [rect(0, 0, 400, 100)] })] },
  ]).get("b");
  assert.ok(fb.ok && fb.fallback);
  clear(fb.rect, [rect(0, 0, 400, 100), rect(0, 250, 400, 50)], rect(0, 0, 400, 300));
  const solo = arrange(size(400, 300), [rect(0, 0, 400, 300)], [{ id: "a", size: size(400, 100), prefer: ["top-center"], alone: true }, { id: "b", size: size(400, 100), prefer: ["top-center"], alone: true }]);
  assert.equal(solo.get("a").rect.top, 0);
  assert.equal(solo.get("b").rect.top, 100);
});

// Whether some spot for a w by h box exists, by brute force over edges.
function exists(v, w, h, hard) {
  const xs = [v.left, ...hard.map((r) => r.right)], ys = [v.top, ...hard.map((r) => r.bottom)];
  return xs.some((x) => ys.some((y) => { const r = rect(x, y, w, h); return inside(r, v) && !hard.some((o) => overlaps(r, o)); }));
}

test("random screens: never an overlap, and a spot is found when one exists", () => {
  const R = rng(20270), n = (a, b) => Math.round(a + R() * (b - a));
  const spots = Object.keys(SPOTS);
  let found = 0, missed = 0;
  for (let i = 0; i < 600; i++) {
    const v = rect(0, 0, n(320, 1600), n(320, 1000)), W = widthOf(v), H = heightOf(v);
    const box = (k) => rect(n(-40, W - 20), n(-40, H - 20), n(20, W * k), n(20, H * k));
    const hard = Array.from({ length: n(0, 9) }, () => box(0.45));
    const soft = Array.from({ length: n(0, 4) }, () => box(0.3));
    const anchor = R() < 0.6 ? rect(n(0, W - 80), n(0, H - 80), n(20, 80), n(20, 80)) : null;
    const pad = n(0, 8), margin = n(0, 12), s = size(n(40, W * 0.6), n(30, H * 0.6));
    const prefer = anchor ? [SIDES[n(0, 3)], SIDES[n(0, 3)], spots[n(0, 8)]] : [spots[n(0, 8)], { left: n(0, W), top: n(0, H) }];
    const o = { view: v, size: s, anchor, prefer, hard, soft, pad, gap: pad + n(0, 10), margin, snap: i % 2 === 0 };
    const walls = [...hard, ...(anchor ? [anchor] : [])].map((r) => grow(r, pad)), room = grow(v, -margin);
    const r = place(o);
    assert.equal(r.fits, exists(room, s.width, s.height, walls), `case ${i}`);
    if (r.fits) { found++; clear(r.rect, walls, room); assert.deepEqual([widthOf(r.rect), heightOf(r.rect)], [s.width, s.height]); continue; }
    missed++;
    assert.equal(r.rect, null);
    if (r.free) clear(r.free, walls, room);
    const min = size(Math.round(s.width * 0.5), Math.round(s.height * 0.4));
    const t = place({ ...o, min });
    assert.equal(t.ok, exists(room, min.width, min.height, walls), `shrunk case ${i}`);
    if (t.ok) { clear(t.rect, walls, room); assert.ok(widthOf(t.rect) >= min.width && heightOf(t.rect) >= min.height); }
    const u = place({ ...o, scale: 0.3 });
    if (u.ok) clear(u.rect, walls, room);
  }
  assert.ok(found > 100 && missed > 50, `${found} found, ${missed} missed`);
});

test("random crowds of popups never overlap each other", () => {
  const R = rng(7), n = (a, b) => Math.round(a + R() * (b - a)), spots = Object.keys(SPOTS);
  for (let i = 0; i < 80; i++) {
    const v = rect(0, 0, n(360, 1280), n(360, 900)), hard = [rect(0, 0, n(100, 300), 50), rect(0, v.bottom - 80, v.right, 80)];
    const items = Array.from({ length: 7 }, (_, k) => ({ id: k, rank: n(0, 5), size: size(n(80, 360), n(30, 200)), prefer: [spots[n(0, 8)]], min: size(80, 30) }));
    const done = [...arrange(v, hard, items, { pad: 6, margin: 8, snap: true }).values()].filter((r) => r.ok).map((r) => r.rect);
    done.forEach((r, k) => clear(r, [...hard, ...done.slice(k + 1)], v, 6));
  }
});

// ---------- the game's own layouts, measured in the browser ----------
const LAYOUTS = {
  desktop: { v: rect(0, 0, 1280, 720), panel: size(356, 122), tower: [88, 122], hard: { topbar: rect(8, 8, 272, 49), sysbar: rect(10, 668, 218, 48), preview: rect(1100, 574, 170, 54), dock: rect(391, 633, 526, 79), actions: rect(1064, 627, 204, 85), runbar: rect(8, 56, 200, 80), viewbar: rect(1210, 250, 56, 180) } },
  phone: { v: rect(0, 0, 390, 844), panel: size(374, 122), tower: [60, 84], hard: { topbar: rect(70, 8, 250, 40), sysbar: rect(86, 52, 218, 48), runbar: rect(90, 104, 210, 34), preview: rect(8, 716, 120, 44), dock: rect(6, 778, 378, 58), actions: rect(202, 693, 180, 73), viewbar: rect(334, 150, 48, 140) } },
  small: { v: rect(0, 0, 360, 640), panel: size(344, 120), tower: [54, 76], hard: { topbar: rect(60, 8, 240, 40), sysbar: rect(71, 52, 218, 48), runbar: rect(80, 104, 200, 34), preview: rect(8, 516, 110, 44), dock: rect(6, 578, 348, 54), actions: rect(172, 493, 180, 73) } },
  landscape: { v: rect(0, 0, 844, 390), panel: size(320, 112), tower: [58, 82], hard: { topbar: rect(8, 8, 214, 37), sysbar: rect(638, 6, 198, 44), runbar: rect(8, 46, 160, 32), preview: rect(700, 284, 134, 40), dock: rect(8, 327, 382, 59), actions: rect(672, 321, 160, 65) } },
};
const upright = (L) => heightOf(L.v) > widthOf(L.v);
const panelPlan = (L, tower) => (upright(L)
  ? { anchor: tower, prefer: ["bottom-center", "top-center"], step: 260 }
  : { anchor: tower, prefer: tower.left < widthOf(L.v) / 2 ? ["right", "left", "bottom", "top"] : ["left", "right", "bottom", "top"], gap: 12, step: 90 });

for (const [name, L] of Object.entries(LAYOUTS)) {
  test(`${name}: the tower panel finds room beside any tower`, () => {
    const hard = Object.values(L.hard), W = widthOf(L.v), H = heightOf(L.v);
    for (let fx = 0.05; fx < 1; fx += 0.1) for (let fy = 0.1; fy < 1; fy += 0.1) {
      const tower = rect(Math.round(W * fx - L.tower[0] / 2), Math.round(H * fy - L.tower[1] / 2), ...L.tower);
      const plan = { view: L.v, size: L.panel, hard, pad: 6, margin: 8, snap: true, ...panelPlan(L, tower) };
      const r = place(plan);
      assert.ok(r.fits, `${name} tower at ${fx.toFixed(2)}, ${fy.toFixed(2)}`);
      clear(r.rect, [...hard, tower], L.v, 6);
      // unfolded, it scrolls inside whatever room there is
      const big = place({ ...plan, size: size(L.panel.width, 420), min: size(L.panel.width, L.panel.height + 70) });
      if (big.ok) clear(big.rect, [...hard, tower], L.v, 6);
      else assert.ok(big.free && areaOf(big.free) > 0);
    }
  });

  test(`${name}: panel, splash, toast and paused share the screen`, () => {
    const hard = Object.values(L.hard), W = widthOf(L.v), H = heightOf(L.v);
    const tower = rect(Math.round(W * 0.3), Math.round(H * 0.35), ...L.tower);
    const splash = upright(L) ? size(W - 16, Math.round(W * 0.55)) : size(Math.round(W * 0.47), Math.round(W * 0.22));
    const out = arrange(L.v, hard, [
      { id: "toast", rank: 10, size: size(Math.min(300, W - 40), 48), prefer: ["top-center"], hard: [tower], then: [{ min: size(170, 0), fit: (w) => Math.ceil(9000 / w) + 20 }] },
      { id: "splash", rank: 4, size: splash, prefer: ["top-center"], hard: [tower], then: [{ scale: 0.5 }] },
      { id: "paused", rank: 7, size: size(170, 70), prefer: ["center"], hard: [tower] },
      { id: "inspect", rank: 0, size: L.panel, ...panelPlan(L, tower) },
    ], { pad: 6, margin: 8, snap: true });
    assert.ok(out.get("inspect").fits);
    assert.ok(out.get("splash").ok, "the splash shows");
    const done = [...out.values()].filter((r) => r.ok).map((r) => r.rect);
    done.forEach((r, k) => clear(r, [...hard, tower, ...done.slice(k + 1)], L.v, 6));
    if (upright(L)) assert.equal(out.get("inspect").side, "bottom-center");
  });
}

test("a docked sheet rises just clear of a tower standing low", () => {
  const L = LAYOUTS.phone, tower = rect(160, 580, 60, 84);
  const r = place({ view: L.v, size: L.panel, hard: Object.values(L.hard), pad: 6, margin: 8, ...panelPlan(L, tower) });
  assert.equal(r.rect.bottom, tower.top - 6);
  assert.equal(r.rect.left, 8);
});

test("a tooltip from inside the panel stays off the panel", () => {
  const L = LAYOUTS.desktop, panel = rect(600, 250, 356, 122), button = rect(700, 315, 150, 44);
  const r = place({ view: L.v, size: size(220, 40), anchor: { left: button.left, right: button.right, top: panel.top, bottom: panel.bottom }, prefer: ["top", "bottom"], hard: [...Object.values(L.hard), panel], pad: 6, gap: 8, reach: 220 });
  clear(r.rect, [panel]);
  assert.ok(apart(r.rect, panel) <= 10);
});

test("the module is pure and every popup goes through it", () => {
  const src = readFileSync(new URL("../web/place3.js", import.meta.url), "utf8");
  assert.doesNotMatch(src, /\b(document|window|getComputedStyle|import)\b/);
  const glue = readFileSync(new URL("../web/float3.js", import.meta.url), "utf8");
  for (const id of ["inspect", "aim-tag", "toast", "hint", "deed", "update", "paused", "splash", "quest-intro", "tooltip", "c-note", "range-hint"]) assert.ok(glue.includes(`add("${id}"`), `${id} is placed`);
  for (const id of [".topbar", "#sysbar", "#runbar", "#preview", "#dock", "#actions", "#viewbar"]) assert.ok(glue.includes(`"${id}"`), `${id} is reserved`);
  assert.match(glue, /boxOf/);
});
