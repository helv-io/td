// Shapes a battlefield in three dimensions. Hero maps (heroes3.js) and maps
// from the seeded generator both become one description of the land: a
// height field, water, bridges and the scenery standing on it. kit3.js
// paints its ground and scene3.js draws it. No drawing here.
//
// Coordinates are pixels of the 1280x720 map core; heights share the unit.

import { KIT_PROPS } from "./roster.js";
import { SEG, TER } from "./wire3.js";
import { HEROES } from "./heroes3.js";

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
export const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

export const UNIT = 50; // core pixels per unit of the scenery models
// The stretch of land shaped and painted in detail.
export const AREA = { x: -192, y: -352, w: 1664, h: 1424 };
const CELL = 16;

export function rng(seed) {
  let s = (seed ^ 0x9e3779b9) >>> 0 || 1;
  return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
}
export function valueNoise(seed, n = 256) {
  const r = rng(seed), g = new Float32Array(n * n);
  for (let i = 0; i < g.length; i++) g[i] = r();
  return (x, y) => {
    const xi = Math.floor(x), yi = Math.floor(y), fx = x - xi, fy = y - yi;
    const sx = fx * fx * (3 - 2 * fx), sy = fy * fy * (3 - 2 * fy);
    const a = (xi & 255) + ((yi & 255) << 8), b = ((xi + 1) & 255) + ((yi & 255) << 8);
    const c = (xi & 255) + (((yi + 1) & 255) << 8), d = ((xi + 1) & 255) + (((yi + 1) & 255) << 8);
    return (g[a] + (g[b] - g[a]) * sx) * (1 - sy) + (g[c] + (g[d] - g[c]) * sx) * sy;
  };
}

// ---------------------------------------------------------------- looks
// Character of each country: tints for the ground, trees, light and haze.
export const LOOKS = {
  vale: { grass: [1, 1, 1], road: [1, 1, 1], leaf: [0.95, 0.75, 0.3], leaves: 0.3, trees: ["oak", "oak", "oak2", "oak2", "grove", "birch", "pine", "pine2"], far: ["far_oak", "far_oak", "far_pine"],
    bush: ["bush", "bush", "bloom"], key: [1.12, 1.0, 0.82], shade: [0.56, 0.58, 0.78], haze: [0.86, 0.84, 0.66], sky: [0.55, 0.72, 0.9], water: [0.16, 0.5, 0.62], rock: [1, 0.96, 0.9], rise: 46, cliff: 0.35 },
  amber: { grass: [1.07, 0.93, 0.9], road: [1.0, 0.97, 0.95], leaf: [1, 0.5, 0.2], leaves: 0.6, trees: ["maple", "maple3", "birch", "oak", "pine", "pine2", "maple2"], far: ["far_maple", "far_oak", "far_pine"],
    bush: ["bush", "redbush"], key: [1.14, 0.98, 0.8], shade: [0.58, 0.54, 0.74], haze: [0.92, 0.78, 0.6], sky: [0.6, 0.7, 0.86], water: [0.16, 0.46, 0.58], rock: [1, 0.92, 0.86], rise: 56, cliff: 0.55 },
  cool: { grass: [0.84, 1.0, 1.15], road: [0.97, 0.98, 1.03], leaf: [0.7, 0.9, 0.4], leaves: 0.25, trees: ["pine", "pine2", "pine", "oak2", "grove", "birch"], far: ["far_pine", "far_pine", "far_oak"],
    bush: ["bush", "fern", "bloom"], key: [1.06, 1.02, 0.92], shade: [0.52, 0.6, 0.8], haze: [0.74, 0.84, 0.84], sky: [0.52, 0.7, 0.9], water: [0.14, 0.48, 0.6], rock: [0.92, 0.96, 1], rise: 60, cliff: 0.5 },
  snow: { grass: [1, 1, 1], road: [0.98, 0.9, 0.95], leaf: [1, 1, 1], leaves: 0, snow: true, trees: ["snowpine", "snowpine2", "snowpine", "snowpine2", "frostbirch"], far: ["far_snowpine"],
    bush: ["snowbush", "frostshrub"], key: [1.1, 1.02, 0.96], shade: [0.6, 0.68, 0.92], haze: [0.84, 0.88, 0.98], sky: [0.6, 0.72, 0.92], water: [0.2, 0.52, 0.74], rock: [0.9, 0.95, 1.08], rise: 50, cliff: 0.5 },
  ridge: { grass: [1.12, 0.86, 0.8], road: [1.0, 0.95, 0.92], leaf: [1, 0.42, 0.16], leaves: 0.8, trees: ["maple", "maple2", "maple2", "maple3", "maple", "pine", "pine2"], far: ["far_red", "far_maple", "far_pine"],
    bush: ["redbush", "redbush", "bush"], key: [1.16, 0.96, 0.78], shade: [0.58, 0.5, 0.7], haze: [0.94, 0.72, 0.56], sky: [0.62, 0.68, 0.84], water: [0.14, 0.5, 0.66], rock: [1.1, 0.86, 0.72], rise: 70, cliff: 0.9 },
};
const BIOME_LOOK = ["vale", "amber", "cool", "snow", "ridge"];

// ---------------------------------------------------------------- geometry helpers
export function smooth(pts, n = 6) {
  if (pts.length < 3) return pts;
  const P = [pts[0].map((v, k) => 2 * v - pts[1][k]), ...pts, pts[pts.length - 1].map((v, k) => 2 * v - pts[pts.length - 2][k])], out = [];
  for (let i = 1; i < P.length - 2; i++) for (let j = 0; j < n; j++) {
    const t = j / n, a = P[i - 1], b = P[i], c = P[i + 1], d = P[i + 2];
    out.push(b.map((_, k) => 0.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t * t * t)));
  }
  out.push(pts[pts.length - 1]);
  return out;
}
function gapTo(pts, x, y) {
  let best = 1e9;
  for (let i = 1; i < pts.length; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], ex = bx - ax, ey = by - ay, L = ex * ex + ey * ey || 1;
    const t = clamp(((x - ax) * ex + (y - ay) * ey) / L, 0, 1), dx = x - ax - ex * t, dy = y - ay - ey * t;
    const d = dx * dx + dy * dy; if (d < best) best = d;
  }
  return Math.sqrt(best);
}
// Signed distance to a closed polygon, negative inside.
function polyDist(P, x, y) {
  let best = 1e9, inside = false;
  for (let i = 0, j = P.length - 1; i < P.length; j = i++) {
    const [ax, ay] = P[j], [bx, by] = P[i], ex = bx - ax, ey = by - ay;
    const t = clamp(((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey || 1), 0, 1);
    best = Math.min(best, (x - ax - ex * t) ** 2 + (y - ay - ey * t) ** 2);
    if ((ay > y) !== (by > y) && x < ax + ((y - ay) / ey) * ex) inside = !inside;
  }
  return inside ? -Math.sqrt(best) : Math.sqrt(best);
}
const heading = (dx, dy) => Math.atan2(dx, dy);

// ---------------------------------------------------------------- fields
// A grid of values over AREA.
export class Grid {
  constructor(cell = CELL, fill = 0) {
    this.cell = cell; this.w = Math.round(AREA.w / cell) + 1; this.h = Math.round(AREA.h / cell) + 1;
    this.a = new Float32Array(this.w * this.h).fill(fill);
  }
  at(x, y) {
    const fx = clamp((x - AREA.x) / this.cell, 0, this.w - 1.001), fy = clamp((y - AREA.y) / this.cell, 0, this.h - 1.001);
    const i = fx | 0, j = fy | 0, u = fx - i, v = fy - j, o = j * this.w + i, a = this.a;
    return (a[o] * (1 - u) + a[o + 1] * u) * (1 - v) + (a[o + this.w] * (1 - u) + a[o + this.w + 1] * u) * v;
  }
  each(fn) { for (let j = 0; j < this.h; j++) for (let i = 0; i < this.w; i++) { const o = j * this.w + i; this.a[o] = fn(AREA.x + i * this.cell, AREA.y + j * this.cell, this.a[o], o); } return this; }
  // Lowers each value to the distance from the lines, less their half width.
  carve(lines, R, along = null) {
    for (const pts of lines) {
      let u = 0;
      for (let k = 1; k < pts.length; k++) {
        const [ax, ay, aw = 0] = pts[k - 1], [bx, by, bw = 0] = pts[k], ex = bx - ax, ey = by - ay, L2 = ex * ex + ey * ey || 1e-6, L = Math.sqrt(L2), r = R + Math.max(aw, bw);
        const i0 = Math.max(0, Math.floor((Math.min(ax, bx) - r - AREA.x) / this.cell)), i1 = Math.min(this.w - 1, Math.ceil((Math.max(ax, bx) + r - AREA.x) / this.cell));
        const j0 = Math.max(0, Math.floor((Math.min(ay, by) - r - AREA.y) / this.cell)), j1 = Math.min(this.h - 1, Math.ceil((Math.max(ay, by) + r - AREA.y) / this.cell));
        for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
          const px = AREA.x + i * this.cell - ax, py = AREA.y + j * this.cell - ay, t = clamp((px * ex + py * ey) / L2, 0, 1);
          const d = Math.hypot(px - ex * t, py - ey * t) - lerp(aw, bw, t), o = j * this.w + i;
          if (d < this.a[o]) { this.a[o] = d; if (along) along.a[o] = u + t * L; }
        }
        u += L;
      }
    }
    return this;
  }
  blur(n = 1) {
    const { w, h } = this;
    for (let k = 0; k < n; k++) {
      const s = this.a.slice();
      for (let j = 1; j < h - 1; j++) for (let i = 1; i < w - 1; i++) { const o = j * w + i; this.a[o] = (s[o] * 4 + s[o - 1] + s[o + 1] + s[o - w] + s[o + w]) / 8; }
    }
    return this;
  }
}

// ---------------------------------------------------------------- sources
const thin = (pts, gap) => { const out = [pts[0]]; for (const p of pts) { const q = out[out.length - 1]; if (Math.hypot(p[0] - q[0], p[1] - q[1]) >= gap) out.push(p); } if (out[out.length - 1] !== pts[pts.length - 1]) out.push(pts[pts.length - 1]); return out; };

// Direction in which a lane leaves its start, and arrives at its end.
function endDir(lane, fromEnd) {
  const P = fromEnd ? [...lane].reverse() : lane, a = P[0];
  let b = P[P.length - 1];
  for (const p of P) if (Math.hypot(p[0] - a[0], p[1] - a[1]) > 45) { b = p; break; }
  const L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
  return [(b[0] - a[0]) / L, (b[1] - a[1]) / L ];
}

// Where each lane crosses the river.
function crossings(lanes, river, len) {
  const out = [];
  if (!river.length) return out;
  for (const L of lanes) for (let i = 1; i < L.length; i++) {
    const [ax, ay] = L[i - 1], [bx, by] = L[i];
    for (let k = 1; k < river.length; k++) {
      const [cx, cy] = river[k - 1], [dx, dy] = river[k];
      const den = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx);
      if (Math.abs(den) < 1e-9) continue;
      const t = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / den, u = ((cx - ax) * (by - ay) - (cy - ay) * (bx - ax)) / den;
      if (t < 0 || t > 1 || u < 0 || u > 1) continue;
      const x = ax + (bx - ax) * t, y = ay + (by - ay) * t;
      if (out.some((b) => Math.hypot(b.x - x, b.y - y) < 60)) continue;
      // take the heading over the whole span
      let p = L[i - 1], q = L[i];
      for (let m = i - 1; m >= 0 && Math.hypot(L[m][0] - x, L[m][1] - y) < len / 2; m--) p = L[m];
      for (let m = i; m < L.length && Math.hypot(L[m][0] - x, L[m][1] - y) < len / 2; m++) q = L[m];
      const n = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1;
      out.push({ x, y, dx: (q[0] - p[0]) / n, dy: (q[1] - p[1]) / n, len });
    }
  }
  return out;
}

const STAND = { // generated prop -> model, and how it is set down
  oak: ["oak", "oak2"], birch: ["birch"], pine: ["pine"], pine2: ["pine2"], maple: ["maple", "maple2", "maple3"], grove: ["grove"],
  cottage: ["cottage"], house: ["house"], mill: ["mill"], farm: ["farm"], well: ["well"], barrels: ["barrels", "cart", "woodpile"],
  wall: ["wall"], turret: ["turret"], gate: ["gate"], palisade: ["palisade"], fence: ["fence"], banner: ["banner"],
  boulder: ["boulder"], rocks: ["rocks"], crag: ["crag"], bush: ["bush"], bloom: ["bloom"], reeds: ["reeds"], lilies: ["lilies"],
  stump: ["stump", "log"], torch: ["torch"], sign: ["sign"], flowers: ["flowers", "flowers2"], boat: ["boat"], ledge: ["ledge"], mossrocks: ["mossrocks"],
};
const WINTER = { oak: "snowpine", oak2: "snowpine2", grove: "snowpine", birch: "frostbirch", pine: "snowpine", pine2: "snowpine2", maple: "snowpine", maple2: "snowpine2", maple3: "snowpine",
  cottage: "cabin", house: "cabin", bush: "snowbush", bloom: "crystal2", reeds: "frostshrub", flowers: "frostshrub", flowers2: null, lilies: "floe2", boat: "floe", farm: null, fern: "frostshrub", redbush: "snowbush" };
const AUTUMN = { oak: "maple", oak2: "maple2", grove: "maple3", bush: "redbush", bloom: "redbush" };
export const TREES = new Set(["oak", "oak2", "birch", "grove", "maple", "maple2", "maple3", "pine", "pine2", "snowpine", "snowpine2", "frostbirch"]);
const FAR = { oak: "far_oak", oak2: "far_oak", grove: "far_oak", birch: "far_oak", maple: "far_maple", maple3: "far_maple", maple2: "far_red", pine: "far_pine", pine2: "far_pine", snowpine: "far_snowpine", snowpine2: "far_snowpine", frostbirch: "far_snowpine" };
// Footprint radius and height of the larger pieces, for clearing ground.
export const BULK = {
  castle: [110, 230], cave: [70, 100], camp: [66, 100], mine: [60, 100], forge: [50, 130], furnace: [28, 90], cottage: [52, 110], house: [50, 110], cabin: [50, 105],
  mill: [38, 140], farm: [70, 40], turret: [28, 130], gate: [55, 100], wall: [40, 60], palisade: [36, 55], crag: [50, 70], ledge: [75, 60], mossrocks: [36, 40], well: [24, 60], ruin: [30, 70], cragrock: [50, 120],
};
const FIXED = new Set(["wall", "palisade", "gate", "fence", "drywall"]); // keep their heading
const BUILT = new Set(["cottage", "house", "cabin", "mill", "farm", "well", "turret", "forge", "furnace", "ruin"]);

function fromGen(gen, lanes) {
  const look = BIOME_LOOK[gen.biome] || "vale", L = LOOKS[look], R = rng(gen.seed * 7 + 3);
  const ter = gen.ter, at = (c, r) => ter.at[clamp(r, 0, ter.h - 1) * ter.w + clamp(c, 0, ter.w - 1)];
  const spec = { seed: gen.seed, look, roadW: gen.road, roads: gen.stretches, river: [], depth: look === "ridge" ? 34 : 14, bank: look === "ridge" ? 26 : 16, pools: [], patches: [], junctions: [], props: [], falls: [] };
  // the channel swells and narrows between bridges
  const br = gen.cells.filter((c) => c.seg === SEG.BRIDGE), ph = (gen.seed % 97) * 0.37;
  let u = 0;
  gen.stream.forEach(([x, y], i) => {
    if (i) u += Math.hypot(x - gen.stream[i - 1][0], y - gen.stream[i - 1][1]);
    let k = 1; for (const b of br) k = Math.min(k, sstep(70, 220, Math.hypot(b.x - x, b.y - y)));
    spec.river.push([x, y, gen.river * (1 + k * (0.16 * Math.sin(u / 95 + ph) + 0.08 * Math.sin(u / 41 + ph * 2) + 0.06))]);
  });
  spec.bridgeLen = 150;
  for (const c of gen.cells) if (c.seg === SEG.CROSS || c.seg === SEG.TEE) spec.junctions.push([c.x, c.y, c.seg === SEG.CROSS ? 44 : 30]);
  for (let r = 0; r < ter.h; r++) for (let c = 0; c < ter.w; c++) {
    const t = at(c, r), x = c * ter.cell, y = ter.oy + r * ter.cell;
    if (t === TER.WATER && at(c - 1, r) !== TER.WATER && at(c, r - 1) !== TER.WATER) spec.pools.push([x + ter.cell / 2, y + ter.cell / 2, 62, 54]);
    else if (t === TER.DIRT) spec.patches.push(["dirt", x, y, 46]);
    else if (t === TER.STONE) spec.patches.push(["stone", x, y, 46]);
  }
  // the same rounded outline the generator frames its field with
  const p1 = R() * 6.28, p2 = R() * 6.28;
  spec.outside = (x, y) => {
    const dx = Math.abs(x - 640) - 490, dy = Math.abs(y - 385) - 190;
    return Math.hypot(Math.max(dx, 0), Math.max(dy, 0)) - 120 + Math.min(Math.max(dx, dy), 0) + Math.sin(x * 0.011 + p1) * 22 + Math.sin(y * 0.017 + p2) * 18 - 20;
  };
  spec.cliffy = (x, y) => (at(Math.round(x / ter.cell), Math.round((y - ter.oy) / ter.cell)) === TER.CLIFF ? 1 : 0);
  if (spec.river.length) spec.falls = [40];

  for (const p of gen.props) {
    const key = KIT_PROPS[p.kind].key;
    if (key === "castle" || key === "cave" || key === "camp") continue;
    if (key === "copse" || key === "pines") {
      const set = key === "pines" ? ["pine", "pine2", "pine"] : look === "ridge" ? ["maple", "maple2", "maple3"] : ["oak", "grove", "oak2"];
      [[-38, 6, 0.95], [34, 10, 0.85], [0, -30, 1.05]].forEach(([ox, oy, s], i) => spec.props.push({ k: dress(set[i], look), x: p.x + ox * p.s, y: p.y - 24 + oy * p.s, s: s * p.s }));
      continue;
    }
    const opts = STAND[key]; if (!opts) continue;
    let k = dress(opts[Math.floor(R() * opts.length)], look);
    if (!k) continue;
    if (look === "amber" && k === "birch" && R() < 0.5) k = "maple3";
    // sprites were anchored at their front foot; solids stand on their middle
    const back = TREES.has(k) ? 14 : (BULK[k]?.[0] || 10) * 0.45;
    const q = { k, x: p.x, y: p.y - (FIXED.has(k) || KIT_PROPS[p.kind].flat ? 0 : back * p.s), s: p.s };
    if (FIXED.has(k)) { q.yaw = 0; q.s = k === "palisade" ? 1.0 : k === "fence" ? 1 : 1.0; }
    if (k === "frostshrub" && key === "flowers") q.s = 0.8;
    spec.props.push(q);
  }
  spec.lairs = lanes.map((_, i) => (i === 0 ? (look === "ridge" ? "mine" : "cave") : look === "ridge" ? "mine" : "camp"));
  return spec;
}
function dress(k, look) {
  if (look === "snow" && k in WINTER) return WINTER[k];
  if (look === "ridge" && k in AUTUMN) return AUTUMN[k];
  return k;
}

function fromHero(id, lanes) {
  const H = HEROES[id];
  const spec = { roadW: 23, depth: 14, bank: 16, pools: [], patches: [], junctions: [], falls: [], bridgeLen: 170, ...H };
  spec.roads = lanes.map((l) => thin(l, 10));
  // shared stretches are painted once
  spec.roads = spec.roads.map((l, i) => {
    if (!i) return l;
    const out = [];
    for (const p of l) { out.push(p); if (spec.roads.slice(0, i).some((o) => gapTo(o, p[0], p[1]) < 6)) break; }
    return out;
  });
  spec.river = H.river ? smooth(H.river, 5) : [];
  // the channel swells and narrows, except under bridges and at falls
  let ru = 0;
  const still = [...crossings(lanes, spec.river, spec.bridgeLen).map((b) => [b.x, b.y]), ...spec.falls.map((q) => { const p = spec.river.find((p) => p[1] >= q[0]); return p ? [p[0], p[1]] : [0, -1e4]; })];
  spec.river = spec.river.map(([x, y, w], i, A) => {
    if (i) ru += Math.hypot(x - A[i - 1][0], y - A[i - 1][1]);
    let k = 1; for (const [sx, sy] of still) k = Math.min(k, sstep(50, 150, Math.hypot(sx - x, sy - y)));
    return [x + k * 5 * Math.sin(ru / 70 + H.seed), y, w * (1 + k * (0.14 * Math.sin(ru / 61 + H.seed) + 0.07 * Math.sin(ru / 27)))];
  });
  const rim = smooth([...H.rim, H.rim[0], H.rim[1]], 4).slice(2, -2);
  spec.outside = (x, y) => polyDist(rim, x, y);
  spec.cliffy = H.cliffy || (() => 0);
  spec.props = (H.props || []).map(([k, x, y, s = 1, yaw]) => ({ k, x, y, s, yaw: yaw === undefined ? undefined : (yaw * Math.PI) / 180 }));
  // runs of wall or fence between points
  for (const [k, ...pts] of H.runs || []) {
    const span = { wall: 112, palisade: 102, fence: 84, drywall: 98 }[k];
    for (let i = 1; i < pts.length; i++) {
      const [ax, ay] = pts[i - 1], [bx, by] = pts[i], L = Math.hypot(bx - ax, by - ay), n = Math.max(1, Math.round(L / span));
      for (let j = 0; j < n; j++) spec.props.push({ k, x: lerp(ax, bx, (j + 0.5) / n), y: lerp(ay, by, (j + 0.5) / n), s: 1, sx: L / n / span, yaw: -Math.atan2(by - ay, bx - ax) });
    }
  }
  spec.hero = true;
  return spec;
}

// ---------------------------------------------------------------- shaping
// layout is the decoded layout of wire3.js; `id` names a hero map.
export function shapeLand(layout, id, { detail = 1 } = {}) {
  const K = 80; // core pixels per tile
  const lanes = (layout.lanes || [layout.path]).map((l) => l.map(([x, y]) => [x * K, y * K]));
  const plots = layout.plots.map((p) => [p.x * K, p.y * K]);
  const spec = layout.gen ? fromGen(layout.gen, lanes) : fromHero(id, lanes);
  const look = LOOKS[spec.look], R = rng(spec.seed * 13 + 1), nz = valueNoise(spec.seed + 5), nz2 = valueNoise(spec.seed + 77);
  const rise = spec.rise ?? look.rise;

  // landmarks on the ends of the roads
  const main = lanes[0], end = main[main.length - 1], [ex, ey] = endDir(main, true);
  const gateYaw = spec.gateYaw !== undefined ? (spec.gateYaw * Math.PI) / 180 : clamp(heading(ex, ey), -0.7, 0.7);
  const marks = [{ k: "castle", x: end[0] - Math.sin(gateYaw) * 6, y: end[1] - Math.cos(gateYaw) * 6, s: spec.castle || 1, yaw: gateYaw, mark: true }];
  lanes.forEach((l, i) => {
    const [dx, dy] = endDir(l, false), k = spec.lairs[i] || "cave";
    // lairs at the edge of a generated field are kept small enough to be seen
    const edge = !spec.hero && (l[0][0] < 180 || l[0][0] > 1100 || l[0][1] > 520);
    marks.push({ k, x: l[0][0] + dx * 8, y: l[0][1] + dy * 8, s: edge ? 0.85 : 1, yaw: heading(dx, dy), mark: true });
  });
  // the middle of each landmark's body
  const body = (m) => { const r = (BULK[m.k]?.[0] || 40) * m.s * (m.k === "castle" ? 0.75 : 0.6); return [m.x - Math.sin(m.yaw) * r, m.y - Math.cos(m.yaw) * r, (BULK[m.k]?.[0] || 40) * m.s]; };
  const bodies = marks.map(body);

  const bridges = crossings(lanes, spec.river, spec.bridgeLen).map((b) => ({ ...b, long: b.len > 190, rise: (b.len > 190 ? 0.26 : 0.22) * UNIT }));

  // distance fields
  const road = new Grid(CELL, 400).carve(lanes.map((l) => thin(l, 12)), 260);
  const along = new Grid(CELL, 0), wet = new Grid(CELL, 400).carve(spec.river.length ? [spec.river] : [], 260, along);
  const riverOnly = new Grid(CELL); riverOnly.a.set(wet.a);
  for (const [px, py, rx, ry] of spec.pools) wet.each((x, y, v) => Math.min(v, (Math.hypot((x - px) / rx, (y - py) / ry) - 1) * Math.min(rx, ry)));
  const clear = new Grid(CELL, 400);
  clear.a.set(road.a);
  const keep = (cx, cy, r) => clear.each((x, y, v) => { const dx = x - cx, dy = y - cy; return Math.abs(dx) > r + 300 || Math.abs(dy) > r + 300 ? v : Math.min(v, Math.hypot(dx, dy) - r); });
  for (const [x, y] of plots) keep(x, y, 44);
  for (const [x, y, r] of bodies) keep(x, y, r * 0.9);
  for (const p of spec.props) if (BUILT.has(p.k) && BULK[p.k]) keep(p.x, p.y, BULK[p.k][0] * p.s);

  // how far outside the field
  const out = new Grid(32).each((x, y) => spec.outside(x, y));
  const cliff = new Grid(32).each((x, y) => clamp(Math.max(spec.cliffy(x, y), sstep(0.62 - look.cliff * 0.5, 0.75 - look.cliff * 0.5, nz(x / 260 + 9, y / 260)) * (y < 300 ? 1 : 0.55 * look.cliff + 0.2)), 0, 1)).blur(1);

  // The river steps down at each fall; land beside it follows.
  const falls = [];
  let len = 0; const riverU = spec.river.map((p, i) => (i ? (len += Math.hypot(p[0] - spec.river[i - 1][0], p[1] - spec.river[i - 1][1])) : 0));
  for (const f of spec.falls) {
    const [fy, drop = rise] = Array.isArray(f) ? f : [f];
    const i = spec.river.findIndex((p) => p[1] >= fy);
    if (i > 0) {
      const a = spec.river[Math.max(0, i - 2)], b = spec.river[Math.min(spec.river.length - 1, i + 2)], n = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      falls.push({ u: riverU[i], x: spec.river[i][0], y: spec.river[i][1], w: spec.river[i][2], drop, dx: (b[0] - a[0]) / n, dy: (b[1] - a[1]) / n });
    }
  }
  const liftAt = (u) => falls.reduce((s, f) => s + f.drop * sstep(f.u + 6, f.u - 10, u), 0);
  // the bed under a fall drops away before the water does
  const bedAt = (u) => falls.reduce((s, f) => s + f.drop * sstep(f.u - 6, f.u - 20, u), 0);
  const depth = spec.depth, bank = spec.bank;

  const height = new Grid(CELL);
  const level = new Grid(CELL); // the lie of the land before the river cut it
  height.each((x, y, _, o) => {
    const c = clear.a[o], w = wet.a[o];
    let d = out.at(x, y) + (nz(x / 90, y / 90) - 0.5) * 30;
    d = Math.min(d, (c - 30) * 1.6);
    const k = cliff.at(x, y);
    // south of the field the land stays low, so the home view is open
    const south = sstep(560, 760, y);
    const up = rise * (1 - 0.75 * south);
    const soft = sstep(-10, 190, d) * up;
    const hard = sstep(0, 26, d) * up + sstep(150, 180, d + (nz2(x / 120, y / 120) - 0.5) * 60) * up * 0.9;
    let h = lerp(soft, hard, k) + sstep(200, 700, d) * 90 * (0.5 + nz2(x / 300, y / 300));
    h += (nz(x / 150 + 40, y / 150) - 0.5) * 16 * sstep(20, 120, d);
    // gentle swells in the open field
    h += (nz2(x / 170, y / 170) - 0.35) * 9 * sstep(30, 110, c) * sstep(10, 80, w);
    // beside the upper river the land keeps pace with the water
    if (falls.length && riverOnly.a[o] < 300) {
      const lift = liftAt(along.a[o]), near = 1 - sstep(60, 260, riverOnly.a[o]);
      // below a fall the land keeps its own shape further off
      const hold = lift > 0 ? near : 1 - sstep(20, 110, riverOnly.a[o]);
      h = lerp(h, Math.max(lift, Math.min(h, lift + 30)), hold * sstep(0, 60, c));
      if (lift > 0) h = Math.max(h, lift * near);
    }
    level.a[o] = h;
    const base = riverOnly.a[o] <= w + 0.01 && falls.length ? lerp(bedAt(along.a[o]), liftAt(along.a[o]), sstep(-6, 14, w)) : 0;
    const wl = base - depth;
    const edge = w + (nz(x / 40, y / 40) - 0.5) * 10;
    const cut = wl - 10 * sstep(4, -26, edge) + (h - wl) * sstep(-6, bank + Math.max(0, h - base) * 0.5, edge);
    return Math.min(h, w > 250 ? h : cut);
  });
  // abutments hold the road up to the ends of each bridge
  for (const b of bridges) height.each((x, y, v) => {
    const a = (x - b.x) * b.dx + (y - b.y) * b.dy, s = Math.abs(-(x - b.x) * b.dy + (y - b.y) * b.dx);
    if (Math.abs(a) > b.len / 2 + 40 || s > 60) return v;
    const k = sstep(b.len / 2 - 34, b.len / 2 - 8, Math.abs(a)) * sstep(52, 30, s);
    return lerp(v, Math.max(v, -1), k);
  });

  const ground = (x, y) => height.at(x, y);
  const waterAt = (x, y) => (falls.length && riverOnly.at(x, y) <= wet.at(x, y) + 0.5 ? liftAt(along.at(x, y)) : 0) - depth;
  // Where feet go: the ground, or the deck of a bridge.
  const walk = (x, y) => {
    for (const b of bridges) {
      const a = (x - b.x) * b.dx + (y - b.y) * b.dy;
      if (Math.abs(a) < b.len / 2 && Math.abs(-(x - b.x) * b.dy + (y - b.y) * b.dx) < 34) { const q = a / (b.len / 2); return b.rise * (1 - q * q); }
    }
    return Math.max(ground(x, y), -2);
  };

  // ---------- scenery ----------
  const props = [];
  const taken = [];
  const free = (x, y, r) => !taken.some((t) => (t[0] - x) ** 2 + (t[1] - y) ** 2 < (t[2] + r) ** 2);
  const put = (p) => {
    const tree = TREES.has(p.k), bulk = BULK[p.k];
    const q = { k: p.k, x: p.x, y: p.y, s: p.s ?? 1, sx: p.sx || 1, yaw: p.yaw, h: 0, tint: 1, mark: !!p.mark };
    if (q.yaw === undefined) q.yaw = BUILT.has(p.k) ? (R() - 0.5) * 1.1 : FIXED.has(p.k) ? 0 : R() * 6.283;
    const afloat = /^(lilies|boat|floe)/.test(p.k);
    if (afloat) q.h = waterAt(p.x, p.y) + 0.5;
    else {
      // sit on the lowest ground under the footprint
      const r = (bulk ? bulk[0] * 0.5 : tree ? 8 : 6) * q.s;
      let [cx, cy] = [p.x, p.y];
      if (p.mark) [cx, cy] = body(p);
      q.h = p.mark ? 0 : Math.min(ground(cx, cy), ground(cx + r, cy), ground(cx - r, cy), ground(cx, cy + r), ground(cx, cy - r));
      if (!bulk && !tree) q.h = lerp(q.h, ground(cx, cy), 0.5);
    }
    if (tree || p.k.startsWith("far_")) { const v = 0.9 + R() * 0.2; q.tint = v; }
    props.push(q);
    if (bulk) { const [cx, cy, r] = p.mark ? body(p) : [p.x, p.y, bulk[0] * q.s]; taken.push([cx, cy, r * 0.85]); }
    else if (tree) taken.push([p.x, p.y, 16 * q.s]);
    return q;
  };
  marks.forEach(put);
  for (const b of bridges) props.push({ k: b.long ? "bridge_long" : "bridge", x: b.x, y: b.y, h: 0, s: 1, sx: b.len / ((b.long ? 4.4 : 3.4) * UNIT), yaw: -Math.atan2(b.dy, b.dx), tint: 1, bridge: true });
  const nearBridge = (x, y, r) => bridges.some((b) => Math.hypot(b.x - x, b.y - y) < b.len / 2 + r);
  const inArea = (x, y, m = 0) => x > AREA.x + m && x < AREA.x + AREA.w - m && y > AREA.y + m && y < AREA.y + AREA.h - m;
  const farOff = (x, y) => out.at(x, y) > (detail < 1 ? 70 : 130);
  // Whether a tree here would hide a plot or the road from the home view.
  const veils = (x, y, s = 1) => {
    for (let k = 0; k <= (y > 600 ? 4 : 3); k++) {
      const yy = y - k * 34 * s;
      if (road.at(x, yy) < 40) return true;
      for (const [a, b] of plots) if (Math.abs(a - x) < 62 * Math.max(0.8, s) && Math.abs(b - yy) < 58) return true;
    }
    return false;
  };

  const order = [...spec.props].sort((a, b) => (TREES.has(a.k) ? 1 : 0) - (TREES.has(b.k) ? 1 : 0));
  for (const p of order) {
    if (!inArea(p.x, p.y, 10)) continue;
    const tree = TREES.has(p.k);
    if (!spec.hero) {
      if (tree && (!free(p.x, p.y, detail < 1 ? 34 : 26) || wet.at(p.x, p.y) < 24)) continue;
      if (tree && veils(p.x, p.y, p.s)) { if (R() < 0.6 && clear.at(p.x, p.y) > 10) put({ k: look.bush[Math.floor(R() * look.bush.length)], x: p.x, y: p.y, s: 0.9 + R() * 0.4 }); continue; }
      if (!tree && !free(p.x, p.y, 4) && p.k !== "banner" && p.k !== "torch") continue;
      if (FIXED.has(p.k) && (wet.at(p.x, p.y) < 40 || wet.at(p.x - 40, p.y) < 10 || wet.at(p.x + 40, p.y) < 10)) continue;
      if (p.k === "ledge" || p.k === "crag") { if (!free(p.x, p.y, 30)) continue; }
    }
    if (tree && farOff(p.x, p.y)) { if (free(p.x, p.y, 50)) { put({ ...p, k: FAR[p.k], s: p.s * 1.3 }); taken.push([p.x, p.y, 20]); } continue; }
    put(p);
  }

  const pickOf = (a) => a[Math.floor(R() * a.length)];
  const slope = (x, y) => Math.hypot(ground(x + 10, y) - ground(x - 10, y), ground(x, y + 10) - ground(x, y - 10)) / 20;

  // rock faces along steep ground
  const rocks = ["cliff", "cliff2", "cliff3"];
  const step = detail < 1 ? 44 : 34;
  for (let y = AREA.y + 60; y < AREA.y + AREA.h - 60; y += step) for (let x = AREA.x + 60; x < AREA.x + AREA.w - 60; x += step) {
    const px = x + (R() - 0.5) * step * 0.6, py = y + (R() - 0.5) * step * 0.6;
    const gx = ground(px + 12, py) - ground(px - 12, py), gy = ground(px, py + 12) - ground(px, py - 12), g = Math.hypot(gx, gy) / 24;
    if (g < 0.95 || out.at(px, py) > 200 || nearBridge(px, py, 10) || py < -160 || py > 860) continue;
    const nx = -gx / (g * 24), ny = -gy / (g * 24); // downhill
    if (falls.some((f) => Math.hypot(f.x - px, f.y - py) < f.w + 6)) continue;
    if (road.at(px, py) < 40 && wet.at(px, py) > 40) continue;
    if (!free(px, py, wet.at(px, py) < 60 ? 34 : 22)) continue;
    const lo = ground(px + nx * 22, py + ny * 22), hi = ground(px - nx * 22, py - ny * 22), tall = hi - lo;
    if (tall < 26) continue;
    const s = clamp(tall / (1.8 * UNIT), 0.45, 1.25), wide = clamp(0.35 + s * 0.7, 0.62, 1.2);
    props.push({ k: pickOf(rocks), x: px - nx * 4, y: py - ny * 4, h: lo - 2, s: wide, sy: (s * 1.05) / wide, sx: 1, yaw: heading(nx, ny) + (R() - 0.5) * 0.4, tint: 0.92 + R() * 0.16, rock: true });
    taken.push([px, py, 12]);
  }

  // woods beyond the rim, and wherever the generator left none
  const gap = 62;
  for (let y = AREA.y + 20; y < AREA.y + AREA.h; y += gap * 0.85) for (let x = AREA.x + 20 + ((y / gap) & 1) * 30; x < AREA.x + AREA.w; x += gap) {
    const px = x + (R() - 0.5) * 44, py = y + (R() - 0.5) * 36, d = out.at(px, py);
    const inside = x > 0 && x < 1280;
    if (!spec.hero && inside) continue;
    if (d < 34 || wet.at(px, py) < 44 || clear.at(px, py) < 40 || slope(px, py) > 0.8) continue;
    if (spec.glade?.(px, py)) continue;
    if (!free(px, py, 24)) continue;
    const k = pickOf(look.trees), s = (0.9 + R() * 0.45) * (py > 640 ? 0.85 : 1);
    if (veils(px, py, s)) continue;
    if (farOff(px, py)) { if (free(px, py, 50)) { put({ k: FAR[k], x: px, y: py, s: s * 1.3 }); taken.push([px, py, 20]); } }
    else if (free(px, py, detail < 1 ? 34 : 26)) put({ k, x: px, y: py, s });
  }
  // the far country, in coarse clumps
  for (let i = 0; i < (detail < 1 ? 90 : 200); i++) {
    const a = R() * 6.283, r = 0.95 + R() * 0.6;
    const px = 640 + Math.cos(a) * 900 * r, py = 360 + Math.sin(a) * 760 * r;
    if (inArea(px, py, -20)) continue;
    props.push({ k: pickOf(look.far), x: px, y: py, s: 1.8 + R() * 1.2, sx: 1, yaw: R() * 6.28, h: outer(px, py, ground, nz2) - 6, tint: 0.85 + R() * 0.2, outer: true });
  }

  // undergrowth on the rim and small life in the field
  const scatter = (n, fn) => { for (let i = 0; i < n * detail; i++) fn(R() * 1400 - 60, R() * 860 - 60); };
  scatter(spec.hero ? 260 : 120, (x, y) => {
    const d = out.at(x, y);
    if (d < -40 || d > 50 || clear.at(x, y) < 16 || wet.at(x, y) < 16 || slope(x, y) > 0.6 || !free(x, y, 10)) return;
    const r = R();
    put({ k: r < 0.6 ? pickOf(look.bush) : r < 0.8 ? "rocks" : r < 0.9 ? "boulder" : look.snow ? "frostshrub" : "fern", x, y, s: 0.7 + R() * 0.6 });
  });
  scatter(look.snow ? 60 : 90, (x, y) => {
    if (out.at(x, y) > -20 || road.at(x, y) < 44 || clear.at(x, y) < 8 || wet.at(x, y) < 20 || !free(x, y, 12)) return;
    const r = R();
    if (look.snow) { if (r < 0.4) put({ k: r < 0.3 ? "frostshrub" : "rocks", x, y, s: 0.6 + R() * 0.4 }); }
    else if (r < 0.3) put({ k: look === "ridge" ? (r < 0.15 ? "redbush" : "pebble") : pickOf(["flowers", "flowers2"]), x, y, s: 0.7 + R() * 0.5 });
    else if (r < 0.42) put({ k: "pebble", x, y, s: 0.8 + R() * 0.8 });
  });
  if (!look.snow) scatter(520, (x, y) => {
    if (road.at(x, y) < 30 || wet.at(x, y) < 10 || out.at(x, y) > 60 || plots.some(([a, b]) => Math.abs(a - x) < 40 && Math.abs(b - y) < 40)) return;
    props.push({ k: R() < 0.5 ? "tuft" : "tuft2", x, y, h: ground(x, y) - 1, s: 0.8 + R() * 0.8, sx: 1, yaw: R() * 6.28, tint: 0.9 + R() * 0.25, small: true });
  });
  // stones and reeds along the banks
  for (let i = 2; i < spec.river.length - 2; i += 1) {
    const [x, y, w] = spec.river[i], [bx, by] = spec.river[i + 1], L = Math.hypot(bx - x, by - y) || 1;
    if (R() > (L / 14) * 0.5 * detail || nearBridge(x, y, 0) || !inArea(x, y, 40)) continue;
    if (falls.some((f) => Math.abs(f.u - riverU[i]) < 30)) continue;
    const s = R() < 0.5 ? -1 : 1, nx = (-(by - y) / L) * s, ny = ((bx - x) / L) * s, o = w + R() * 8 - 2;
    const px = x + nx * o, py = y + ny * o;
    if (road.at(px, py) < 36) continue;
    if (look.snow) { if (R() < 0.3) put({ k: "floe2", x: x + nx * w * 0.6, y: y + ny * w * 0.6, s: 0.4 + R() * 0.5 }); else if (R() < 0.4) put({ k: "pebble", x: px, y: py, s: 1 + R() }); continue; }
    if (depth > 30) continue;
    const r = R();
    if (r < 0.3) put({ k: "reeds", x: px + nx * 4, y: py + ny * 4, s: 0.7 + R() * 0.5 });
    else if (r < 0.36) put({ k: "boulder", x: px + nx * 4, y: py + ny * 4, s: 0.35 + R() * 0.2 });
    else put({ k: r < 0.8 ? "pebble" : "rocks", x: px, y: py, s: r < 0.8 ? 1.1 + R() * 1.1 : 0.35 + R() * 0.25 });
  }
  for (const [cx, cy, rx, ry] of spec.pools) for (let i = 0; i < 14 * detail; i++) {
    const a = R() * 6.283, px = cx + Math.cos(a) * rx, py = cy + Math.sin(a) * ry;
    if (wet.at(px, py) < -8 || road.at(px, py) < 36) continue;
    put(look.snow ? { k: "floe2", x: cx + Math.cos(a) * rx * 0.8, y: cy + Math.sin(a) * ry * 0.8, s: 0.6 + R() * 0.8 } : { k: R() < 0.5 ? "reeds" : "pebble", x: px, y: py, s: 0.8 + R() * 0.6 });
  }

  // rock walls flank each fall
  for (const f of falls) for (const s of [-1, 1]) for (let j = 0; j < 2; j++) {
    const o = f.w + 12 + j * 30, back = 6 + j * 8, px = f.x - f.dy * o * s - f.dx * back, py = f.y + f.dx * o * s - f.dy * back;
    if (!inArea(px, py, 20)) continue;
    const k = clamp((f.drop + 14) / (1.8 * UNIT), 0.5, 1.3);
    props.push({ k: rocks[(j + (s > 0 ? 1 : 0)) % 3], x: px, y: py, h: liftAt(f.u + 8) - depth - 4, s: 0.8, sy: Math.max(0.75, k / 0.8), sx: 1, yaw: heading(f.dx - f.dy * s * -0.5, f.dy + f.dx * s * -0.5), tint: 1, rock: true });
    if (!j) props.push({ k: "rocks", x: f.x - f.dy * (f.w + 4) * s + f.dx * 18, y: f.y + f.dx * (f.w + 4) * s + f.dy * 18, h: liftAt(f.u + 8) - depth - 3, s: 0.8, sx: 1, yaw: R() * 6, tint: 1 });
  }

  // the water's surface: a ribbon down the river, finer about the falls
  const ribbon = [];
  const at = (u) => {
    let i = 1; while (i < riverU.length - 1 && riverU[i] < u) i++;
    const a = spec.river[i - 1], b = spec.river[i], t = clamp((u - riverU[i - 1]) / (riverU[i] - riverU[i - 1] || 1), 0, 1);
    return { x: lerp(a[0], b[0], t), y: lerp(a[1], b[1], t), w: lerp(a[2], b[2], t), u, h: liftAt(u) - depth };
  };
  const us = riverU.filter((u) => !falls.some((f) => Math.abs(u - f.u) < 24));
  for (const f of falls) for (let d = -22; d <= 22; d += 2) if (f.u + d > 0 && f.u + d < len) us.push(f.u + d);
  for (const u of us.sort((a, b) => a - b)) ribbon.push(at(u));

  return { spec, look, lookName: spec.look, lanes, plots, height, level, road, wet, out, clear, cliff, ground, walk, waterAt, bridges, falls: falls.map((f) => ({ ...f, top: liftAt(f.u - 12) - depth, low: liftAt(f.u + 8) - depth })), ribbon, props, marks, depth,
    outer: (x, y) => outer(x, y, ground, nz2) };
}

// Hills rolling away beyond the shaped land.
function outer(x, y, ground, nz) {
  const cx = clamp(x, AREA.x, AREA.x + AREA.w), cy = clamp(y, AREA.y, AREA.y + AREA.h), d = Math.hypot(x - cx, y - cy);
  const h0 = Math.max(ground(cx, cy), 0);
  return lerp(ground(cx, cy), h0 + 60 + nz(x / 500, y / 500) * 260 + nz(x / 170 + 7, y / 170) * 50, sstep(0, 700, d)) + sstep(600, 2200, d) * 300 * nz(x / 700 + 3, y / 700);
}
