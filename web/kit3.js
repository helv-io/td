// Composes a generated map from the modular kit into one painting, so it
// runs through the same ground shader as the hand-painted maps.
//
// Terrain layers are laid with 16-piece corner autotiles. Roads and rivers
// are assembled from modular pieces (straight, curve, tee, crossroads, end,
// bridge): genmap.blood joins the pieces into stretches, which are textured
// here from cross-section strips and finished with junction and bridge
// pieces. Props are then painted back to front, each with its own cast and
// contact shadow.
import { loadImage } from "./art3.js";
import { KIT_PROPS } from "./roster.js";
import { SEG, TER } from "./wire3.js";

const TOP = 400, BOTTOM = 400, CW = 1280, CH = 720, TH = TOP + CH + BOTTOM;

// Per-biome grading of the shared kit.
const BIOMES = [
  { grass: [1, 1, 1], road: [1, 1, 1], leaf: [0.95, 0.75, 0.3], leaves: 0.3 },
  { grass: [1.07, 0.93, 0.9], road: [1.0, 0.97, 0.95], leaf: [1, 0.5, 0.2], leaves: 0.6 },
  { grass: [0.84, 1.0, 1.15], road: [0.97, 0.98, 1.03], leaf: [0.7, 0.9, 0.4], leaves: 0.25 },
  // campaign regions: deep winter and high autumn
  { grass: [1, 1, 1], road: [0.98, 0.9, 0.95], leaf: [1, 1, 1], leaves: 0, snow: true },
  { grass: [1.12, 0.86, 0.8], road: [1.0, 0.95, 0.92], leaf: [1, 0.42, 0.16], leaves: 0.8, autumn: true },
];
// Summer props and the winter sprite that stands in for each.
const WINTER_PROPS = {
  castle: "castle", cave: "cave", camp: "camp", oak: "pine2", birch: "birch", pine: "pine", pine2: "pine2", maple: "pine",
  grove: "pine2", copse: "pines", pines: "pines", cottage: "cottage", house: "house", boulder: "boulder", rocks: "rocks",
  crag: "crag", bush: "bush", bloom: "crystal", reeds: "bush", stump: "stump", mossrocks: "rocks", flowers: null, lilies: null, boat: null,
};
const AUTUMN_PROPS = { oak: "maple", grove: "maple" };

let kitPromise = null;
export function loadKit() {
  return (kitPromise ||= (async () => {
    const base = "/assets/v3/kit/";
    const [man, terrain, auto, strips, props] = await Promise.all([
      fetch(base + "kit.json").then((r) => r.json()),
      loadImage(base + "terrain.webp"), loadImage(base + "auto.png"), loadImage(base + "strips.webp"), loadImage(base + "props.webp"),
    ]);
    const px = (img, x, y, w, h) => {
      const c = canvas(w, h), g = c.getContext("2d", { willReadFrequently: true });
      g.drawImage(img, x, y, w, h, 0, 0, w, h);
      return { w, h, d: g.getImageData(0, 0, w, h).data };
    };
    const N = man.cell, T = man.auto;
    const tex = {};
    for (const [k, [x, y]] of Object.entries(man.terrain)) tex[k] = px(terrain, x, y, N, N);
    const a = px(auto, 0, 0, T * 4, T * 4);
    const tiles = [];
    for (let i = 0; i < 16; i++) {
      const t = new Uint8Array(T * T);
      for (let y = 0; y < T; y++) for (let x = 0; x < T; x++) t[y * T + x] = a.d[(((i >> 2) * T + y) * T * 4 + (i & 3) * T + x) * 4 + 3];
      tiles.push(t);
    }
    const strip = {};
    for (const [k, r] of Object.entries(man.strips)) strip[k] = px(strips, ...r);
    return { man, tex, N, T, tiles, strip, props, px };
  })());
}

let winterPromise = null;
function loadWinter(kit) {
  return (winterPromise ||= loadImage("/assets/v3/kit/winter.webp").then((img) => {
    const tex = { ...kit.tex };
    for (const [k, [x, y]] of Object.entries(kit.man.winter)) tex[k] = kit.px(img, x, y, kit.N, kit.N);
    return tex;
  }));
}

function canvas(w, h) {
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h));
  return c;
}

function rng(seed) {
  let s = (seed ^ 0x9e3779b9) >>> 0 || 1;
  return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
}
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

// ---------- modular pieces ----------
// The pieces of the road lattice, each with the stretches that pass through it.
export function roadPieces(gen) {
  const pieces = [];
  for (const cell of gen.cells) {
    if (!cell.road) continue;
    const curves = [];
    for (const s of gen.stretches) {
      let run = [];
      for (const p of s) {
        if (Math.abs(p[0] - cell.x) < 95 && Math.abs(p[1] - cell.y) < 80) run.push(p);
        else if (run.length) { if (run.length > 1) curves.push(run); run = []; }
      }
      if (run.length > 1) curves.push(run);
    }
    pieces.push({ kind: cell.seg, x: cell.x, y: cell.y, curves, mask: cell.road });
  }
  return pieces;
}

// Distance field around a set of polylines: nearest distance, distance
// along, signed side, and how far the offset points away from the light,
// for every pixel within `R`.
function field(lines, R, S, W, H) {
  const dist = new Float32Array(W * H).fill(1e9), along = new Float32Array(W * H), side = new Float32Array(W * H), lit = new Float32Array(W * H);
  for (const { pts, u0 = 0 } of lines) {
    let u = u0;
    for (let i = 1; i < pts.length; i++) {
      const [ax, ay] = pts[i - 1], [bx, by] = pts[i];
      const ex = bx - ax, ey = by - ay, L = Math.hypot(ex, ey);
      if (L < 1e-3) continue;
      const x0 = Math.max(0, Math.floor((Math.min(ax, bx) - R) * S)), x1 = Math.min(W - 1, Math.ceil((Math.max(ax, bx) + R) * S));
      const y0 = Math.max(0, Math.floor((Math.min(ay, by) - R + TOP) * S)), y1 = Math.min(H - 1, Math.ceil((Math.max(ay, by) + R + TOP) * S));
      const iL = 1 / (L * L);
      for (let y = y0; y <= y1; y++) {
        const py = (y + 0.5) / S - TOP - ay;
        for (let x = x0; x <= x1; x++) {
          const px = (x + 0.5) / S - ax;
          let t = (px * ex + py * ey) * iL; t = t < 0 ? 0 : t > 1 ? 1 : t;
          const dx = px - ex * t, dy = py - ey * t, d = Math.sqrt(dx * dx + dy * dy), o = y * W + x;
          if (d < dist[o]) { dist[o] = d; along[o] = u + t * L; side[o] = ex * dy - ey * dx < 0 ? -1 : 1; lit[o] = d > 0.01 ? (dx * 0.6 + dy * 0.8) / d : 0; }
        }
      }
      u += L;
    }
  }
  return { dist, along, side, lit };
}

function valueNoise(seed, n = 256) {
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

// Scale of the river's width at each distance downstream. It holds steady
// under bridges.
function riverWidth(gen) {
  const pins = [];
  let u = 0;
  const br = gen.cells.filter((c) => c.seg === SEG.BRIDGE);
  for (let i = 1; i < gen.stream.length; i++) {
    const [x, y] = gen.stream[i], [px, py] = gen.stream[i - 1];
    u += Math.hypot(x - px, y - py);
    if (br.some((b) => Math.hypot(b.x - x, b.y - y) < 12)) pins.push(u);
  }
  const ph = (gen.seed % 97) * 0.37;
  return (a) => {
    let k = 1;
    for (const p of pins) k = Math.min(k, sstep(70, 220, Math.abs(a - p)));
    return 1 + k * (0.16 * Math.sin(a / 95 + ph) + 0.08 * Math.sin(a / 41 + ph * 2) + 0.06);
  };
}

// ---------- ground ----------
function paintGround(kit, gen, S, tex = kit.tex) {
  const W = Math.round(CW * S), H = Math.round(TH * S);
  const img = new ImageData(W, H), out = img.data;
  const { N, T, tiles } = kit, M = N - 1;
  const biome = BIOMES[gen.biome] || BIOMES[0];
  const nz = valueNoise(gen.seed + 7), nz2 = valueNoise(gen.seed + 99);
  const ter = gen.ter, at = (c, r) => ter.at[clamp(r, 0, ter.h - 1) * ter.w + clamp(c, 0, ter.w - 1)];

  // autotile index per layer per tile
  const LAYERS = [[TER.DIRT, tex.dirt.d, 1.0], [TER.STONE, tex.stone.d, 1.3], [TER.WOODS, tex.woods.d, 1.0], [TER.WATER, tex.water.d, 1.0], [TER.CLIFF, tex.cliff.d, 1.4]];
  const idx = LAYERS.map(([t]) => {
    const a = new Uint8Array(ter.w * ter.h);
    // woods run under cliffs so no grass seam shows between them
    const on = (c, r) => { const v = at(c, r); return v === t || (t === TER.WOODS && v === TER.CLIFF) ? 1 : 0; };
    for (let r = 0; r < ter.h; r++) for (let c = 0; c < ter.w; c++) a[r * ter.w + c] = on(c, r) | (on(c + 1, r) << 1) | (on(c, r + 1) << 2) | (on(c + 1, r + 1) << 3);
    return a;
  });
  // woods and ponds take a broader, rounder edge from the same corners
  const broad = (test) => {
    const F = Float32Array.from(ter.at, (t) => (test(t) ? 1 : 0));
    return (x, y) => {
      const fx = clamp(x / ter.cell, 0, ter.w - 1.001), fy = clamp((y - ter.oy) / ter.cell, 0, ter.h - 1.001), c = fx | 0, r = fy | 0, u = fx - c, v = fy - r, i = r * ter.w + c;
      return (F[i] * (1 - u) + F[i + 1] * u) * (1 - v) + (F[i + ter.w] * (1 - u) + F[i + ter.w + 1] * u) * v;
    };
  };
  const grove = broad((t) => t === TER.WOODS || t === TER.CLIFF);
  // each block of water corners becomes one oval pool
  const pools = [];
  for (let r = 0; r < ter.h; r++) for (let c = 0; c < ter.w; c++) {
    if (at(c, r) === TER.WATER && at(c - 1, r) !== TER.WATER && at(c, r - 1) !== TER.WATER) pools.push([(c + 0.5) * ter.cell, ter.oy + (r + 0.5) * ter.cell]);
  }
  const pond = (x, y) => {
    for (const [px, py] of pools) {
      const dx = (x - px) / 88, dy = (y - py) / 70, q = dx * dx + dy * dy;
      if (q < 1) return 1 - Math.sqrt(q);
    }
    return 0;
  };
  const cover = (L, x, y) => {
    const fx = x / ter.cell, fy = (y - ter.oy) / ter.cell, c = Math.floor(fx), r = Math.floor(fy);
    const i = idx[L][clamp(r, 0, ter.h - 1) * ter.w + clamp(c, 0, ter.w - 1)];
    if (i === 0) return 0; if (i === 15) return 1;
    return tiles[i][(((fy - r) * T) | 0) * T + (((fx - c) * T) | 0)] / 255;
  };

  const pieces = roadPieces(gen);
  const RW = gen.road / 0.82, VW = gen.river / 0.87;
  const road = field(gen.stretches.map((pts, i) => ({ pts, u0: (i * 97) % 400 })), RW + 26, S, W, H);
  const river = gen.stream.length ? field([{ pts: gen.stream }], VW + 60, S, W, H) : null;
  const rs = kit.strip.road, ws = kit.strip.water;
  const widen = riverWidth(gen);
  const water = new Uint8Array(W * H);
  const junctions = pieces.filter((p) => p.kind === SEG.CROSS || p.kind === SEG.TEE);
  const g1 = tex.grass.d, g2 = tex.meadow.d, dd = tex.dirt.d, sd = tex.stone.d;
  const [br, bg, bb] = biome.grass, [rr, rg, rb] = biome.road;
  const tsc = 1.6; // texels per core pixel
  const snow = !!biome.snow;

  // broad noise is smooth, so sample it on a coarse grid
  const G = 8, gw = Math.ceil(CW / G) + 2, gh = Math.ceil(TH / G) + 2;
  const n1s = new Float32Array(gw * gh), n2s = new Float32Array(gw * gh);
  for (let j = 0; j < gh; j++) for (let i = 0; i < gw; i++) {
    const wx = i * G, wy = j * G - TOP;
    n1s[j * gw + i] = nz(wx / 300, wy / 300); n2s[j * gw + i] = nz(wx / 110 + 40, wy / 110);
  }

  for (let y = 0; y < H; y++) {
    const wy = (y + 0.5) / S - TOP, ty = (((wy + 2000) * tsc) | 0) & M;
    const gy = (wy + TOP) / G, j0 = gy | 0, fy = gy - j0;
    for (let x = 0; x < W; x++) {
      const wx = (x + 0.5) / S, tx = ((wx * tsc) | 0) & M, o = y * W + x, q = (ty * N + tx) * 4;
      const gx = wx / G, i0 = gx | 0, fx = gx - i0, gi = j0 * gw + i0;
      const n1 = (n1s[gi] * (1 - fx) + n1s[gi + 1] * fx) * (1 - fy) + (n1s[gi + gw] * (1 - fx) + n1s[gi + gw + 1] * fx) * fy;
      const n2 = (n2s[gi] * (1 - fx) + n2s[gi + 1] * fx) * (1 - fy) + (n2s[gi + gw] * (1 - fx) + n2s[gi + gw + 1] * fx) * fy;
      const n3 = nz2(wx / 19, wy / 19);
      // broad painterly variation hides the repeat
      const m = sstep(0.3, 0.7, n1 * 0.7 + n2 * 0.3);
      const lit = 0.9 + n1 * 0.14 + n2 * 0.07;
      let r = (g1[q] + (g2[q] - g1[q]) * m) * lit * br, g = (g1[q + 1] + (g2[q + 1] - g1[q + 1]) * m) * lit * bg, b = (g1[q + 2] + (g2[q + 2] - g1[q + 2]) * m) * lit * bb;
      // snow keeps its light and only cools in the hollows
      if (snow) { const l = 0.97 + n1 * 0.05 + n2 * 0.03; r = (r / lit) * l - (1 - l) * 200; g = (g / lit) * l - (1 - l) * 80; b = (b / lit) * (l + 0.01); }
      let wet = 0;
      for (let L = 0; L < LAYERS.length; L++) {
        let k = cover(L, wx, wy);
        if (L === 2) { const s = grove(wx, wy); k = s <= 0 || s >= 1 ? s : sstep(0.1, 0.95, s * 0.6 + k * 0.4 + (n2 - 0.5) * 0.3); }
        else if (L === 3) { const s = pond(wx, wy); k = s <= 0 ? 0 : s + 0.08 + (n3 - 0.5) * 0.06 + (n2 - 0.5) * 0.15 + (k - 0.5) * 0.05; }
        if (k <= 0) continue;
        const [t, d, sc] = LAYERS[L];
        const qq = ((((wy + 2000) * tsc * sc) | 0) & M) * N * 4 + (((wx * tsc * sc) | 0) & M) * 4;
        let a = k, sh = 0.94 + n2 * 0.1;
        if (t === TER.DIRT) { a = k * (0.5 + n3 * 0.3) * (snow ? 0.3 : 1); }
        else if (t === TER.STONE) { a = sstep(0.25, 0.8, k + (n3 - 0.5) * 0.4) * 0.8; }
        else if (t === TER.WATER) {
          const bank = sstep(0.12, 0.3, k), pool = sstep(0.3, 0.38, k);
          if (snow) { r += (170 - r) * bank * 0.6; g += (190 - g) * bank * 0.6; b += (220 - b) * bank * 0.6; }
          else { r += (dd[q] * 0.8 - r) * bank * 0.85; g += (dd[q + 1] * 0.78 - g) * bank * 0.85; b += (dd[q + 2] * 0.72 - b) * bank * 0.85; }
          a = pool; wet = pool; sh = (1.12 - 0.35 * sstep(0.35, 0.9, k)) * (0.75 + 0.25 * sstep(0.1, 0.45, pond(wx - 12, wy - 14)));
        } else if (t === TER.WOODS) { sh = 0.95 + n2 * 0.3; a = k * 0.92; }
        else if (t === TER.CLIFF) { a = k * 0.4; sh = 0.75 + n2 * 0.2; }
        r += (d[qq] * sh - r) * a; g += (d[qq + 1] * sh - g) * a; b += (d[qq + 2] * sh - b) * a;
      }

      if (river && river.dist[o] < VW + 60) {
        // the channel swells and narrows between bridges
        const d = river.dist[o] / widen(river.along[o]), e = d + (n3 - 0.5) * 9 + (n2 - 0.5) * 14, l = river.lit[o];
        // lush verge, then a narrow earthy bank
        const lush = snow ? 0 : sstep(VW + 55, VW + 10, d) * 0.16;
        r *= 1 - lush * 1.3; g *= 1 - lush * 0.5; b *= 1 - lush * 0.6;
        const bank = sstep(VW + 11, VW + 2, e) * 0.9;
        if (bank > 0) {
          const bs = 0.78 + l * 0.12;
          if (snow) { r += (dd[q] * (bs + 0.3) - r) * bank * 0.7; g += (dd[q + 1] * (bs + 0.45) - g) * bank * 0.7; b += (dd[q + 2] * (bs + 0.65) - b) * bank * 0.7; }
          else { r += (dd[q] * bs - r) * bank; g += (dd[q + 1] * bs * 0.97 - g) * bank; b += (dd[q + 2] * bs * 0.95 - b) * bank; }
        }
        if (d < VW) {
          const v = clamp(((river.side[o] * d) / VW * 0.5 + 0.5) * ws.h, 0, ws.h - 1) | 0, u = ((river.along[o] * 1.5) | 0) & 511;
          const s = (v * ws.w + u) * 4, a = ws.d[s + 3] / 255;
          // the bank toward the light shades the water beside it
          const shade = 1 - 0.3 * sstep(0.1, -0.8, l) * sstep(VW * 0.3, VW, d);
          if (snow) {
            // ice shelves along both banks
            const ice = sstep(VW * 0.55, VW * 0.85, d + (n3 - 0.5) * 12);
            const wr = ws.d[s] * 1.1 + 20, wg = ws.d[s + 1] * 1.05 + 10, wb = ws.d[s + 2] * 1.3 + 40;
            r += ((wr + (205 - wr) * ice) * shade - r) * a; g += ((wg + (228 - wg) * ice) * shade - g) * a; b += ((wb + (245 - wb) * ice) * shade - b) * a;
          } else { r += (ws.d[s] * shade - r) * a; g += (ws.d[s + 1] * shade - g) * a; b += (ws.d[s + 2] * shade - b) * a; }
          wet = Math.max(wet, a);
        }
      }

      const d = road.dist[o];
      if (d < RW + 26) {
        // worn verge, then a crisp darker lip
        const verge = sstep(RW + 18, RW - 2, d + (n3 - 0.5) * 14) * (snow ? 0.3 : 0.4);
        r += (dd[q] * 1.05 - r) * verge; g += (dd[q + 1] * 1.05 - g) * verge; b += (dd[q + 2] * 0.95 - b) * verge;
        const lip = sstep(RW * 1.0, RW * 0.84, d + (n3 - 0.5) * 3) * (0.26 - road.lit[o] * 0.08);
        r *= 1 - lip; g *= 1 - lip * 1.15; b *= 1 - lip * 1.2;
        if (d < RW) {
          const v = clamp(((road.side[o] * d) / RW * 0.5 + 0.5) * rs.h, 0, rs.h - 1) | 0, u = ((road.along[o] * 1.6) | 0) & 511;
          const s = (v * rs.w + u) * 4, a = rs.d[s + 3] / 255, l = 0.97 + n2 * 0.06;
          if (snow) {
            // trodden, half frozen earth with snow creeping in from the edges
            const L0 = (rs.d[s] + rs.d[s + 1] + rs.d[s + 2]) / 3, drift = sstep(RW * 0.6, RW * 0.9, d + (n3 - 0.5) * 12) * 0.7;
            const cr = (rs.d[s] * 0.6 + L0 * 0.4) * l * rr, cg = (rs.d[s + 1] * 0.6 + L0 * 0.4) * l * rg, cb = (rs.d[s + 2] * 0.6 + L0 * 0.4) * l * rb;
            r += (cr + (222 - cr) * drift - r) * a; g += (cg + (230 - cg) * drift - g) * a; b += (cb + (242 - cb) * drift - b) * a;
          } else { r += (rs.d[s] * l * rr - r) * a; g += (rs.d[s + 1] * l * rg - g) * a; b += (rs.d[s + 2] * l * rb - b) * a; }
          wet *= 1 - a;
        }
        // junctions are cobbled where the roads meet
        for (let j = 0; j < junctions.length; j++) {
          const J = junctions[j], cross = J.kind === SEG.CROSS, R0 = cross ? 44 : 30;
          const jx = wx - J.x, jy = (wy - J.y) * 1.15;
          if (jx > R0 || jx < -R0 || jy > R0 || jy < -R0) continue;
          const jd = Math.sqrt(jx * jx + jy * jy);
          const a = sstep(R0, R0 * 0.55, jd + (n3 - 0.5) * 14) * sstep(RW, RW * 0.7, d) * (cross ? 0.85 : 0.45);
          const qq = ((((wy + 2000) * 2.6) | 0) & M) * N * 4 + (((wx * 2.6) | 0) & M) * 4;
          r += (sd[qq] * 1.14 - r) * a; g += (sd[qq + 1] * 1.06 - g) * a; b += (sd[qq + 2] * 0.98 - b) * a;
        }
      }
      const p = o * 4;
      out[p] = r; out[p + 1] = g; out[p + 2] = b; out[p + 3] = 255;
      water[o] = wet * 255;
    }
  }
  return { img, water, W, H, pieces, road };
}

// ---------- props ----------
function spriteOf(kit, key) { return kit.man.props[key]; }

// A summer prop dusted with snow from above.
function frosted(kit, key, cache) {
  const id = "f:" + key;
  if (cache[id]) return cache[id];
  const [x, y, w, h] = spriteOf(kit, key);
  const c = canvas(w, h), g = c.getContext("2d");
  g.drawImage(kit.props, x, y, w, h, 0, 0, w, h);
  const top = canvas(w, h), t = top.getContext("2d");
  t.drawImage(c, 0, 0);
  t.globalCompositeOperation = "source-in"; t.fillStyle = "rgb(236,242,252)"; t.fillRect(0, 0, w, h);
  t.globalCompositeOperation = "destination-out"; t.drawImage(c, 0, Math.max(6, h * (key === "farm" ? 0.5 : 0.12)));
  g.globalCompositeOperation = "source-atop";
  g.fillStyle = key === "farm" ? "rgba(215,226,242,0.7)" : "rgba(150,175,220,0.32)"; g.fillRect(0, 0, w, h);
  g.globalAlpha = 0.9; g.drawImage(top, 0, 0);
  return (cache[id] = c);
}

function shadowSprite(kit, key, cache) {
  if (cache[key]) return cache[key];
  const [x, y, w, h] = spriteOf(kit, key);
  const c = canvas(w / 4 + 8, h / 4 + 8), g = c.getContext("2d");
  g.drawImage(kit.props, x, y, w, h, 4, 4, c.width - 8, c.height - 8);
  g.globalCompositeOperation = "source-in";
  g.fillStyle = "rgb(30,26,60)"; g.fillRect(0, 0, c.width, c.height);
  return (cache[key] = c);
}

function soft(g, x, y, rx, ry, col, a) {
  const grd = g.createRadialGradient(0, 0, 0, 0, 0, 1);
  grd.addColorStop(0, `rgba(${col},${a})`); grd.addColorStop(0.6, `rgba(${col},${a * 0.6})`); grd.addColorStop(1, `rgba(${col},0)`);
  g.save(); g.translate(x, y); g.scale(rx, ry); g.fillStyle = grd; g.fillRect(-1, -1, 2, 2); g.restore();
}

// The deck of the bridge sprite spans half its height, centred 0.44 down.
const BRIDGE_DECK = 0.43;
function bridgeBox(kit, p, gen) {
  const [, , w, h] = spriteOf(kit, "bridgeh");
  const bh = (gen.road * 2 + 8) / 0.5, bw = Math.max(gen.river * 2 + 100, bh * (w / h) * 0.88);
  return { x: p.x - bw / 2, y: p.y - bh * BRIDGE_DECK, w: bw, h: bh };
}
function drawBridge(g, kit, p, gen, stone, cold) {
  const [x, y, w, h] = spriteOf(kit, "bridgeh"), B = bridgeBox(kit, p, gen);
  soft(g, p.x + 12, B.y + B.h * 0.95, B.w * 0.42, 20, "15,25,50", 0.55);
  if (cold) g.drawImage(cold, B.x, B.y, B.w, B.h);
  else g.drawImage(kit.props, x, y, w, h, B.x, B.y, B.w, B.h);
  // abutments bed the walls into the banks
  for (const s of [-1, 1]) {
    const ex = p.x + s * (B.w / 2 - B.w * 0.06);
    stone("boulder", ex, B.y + B.h * 0.16, 17);
    stone("mossrocks", ex + s * 2, B.y + B.h * 0.93, 30);
  }
}

export async function composeMap(gen, { scale = 1.5 } = {}) {
  const kit = await loadKit();
  const S = scale;
  const biome = BIOMES[gen.biome] || BIOMES[0];
  const snow = !!biome.snow && !!kit.man.winter;
  const { img, water, W, H, pieces, road } = paintGround(kit, gen, S, snow ? await loadWinter(kit) : kit.tex);
  const c = canvas(W, H), g = c.getContext("2d");
  g.putImageData(img, 0, 0);
  g.setTransform(S, 0, 0, S, 0, TOP * S);
  g.imageSmoothingQuality = "high";
  const rand = rng(gen.seed * 31 + 5);
  const look = (key) => (snow && WINTER_PROPS[key] ? "w-" + WINTER_PROPS[key] : biome.autumn && AUTUMN_PROPS[key] ? AUTUMN_PROPS[key] : key);
  const roadGap = (x, y) => {
    const px = clamp((x * S) | 0, 0, W - 1), py = clamp(((y + TOP) * S) | 0, 0, H - 1);
    return road.dist[py * W + px];
  };

  const stone = (key, x, y, w, a = 1) => {
    const [sx, sy, sw, sh] = spriteOf(kit, look(key)), h = (w * sh) / sw;
    g.globalAlpha = a; g.drawImage(kit.props, sx, sy, sw, sh, x - w / 2, y - h * 0.7, w, h); g.globalAlpha = 1;
  };
  // grass tufts break up the open meadow
  for (let i = 0; i < (snow ? 0 : 900); i++) {
    const x = rand() * CW, y = rand() * 900 - 80;
    if (roadGap(x, y) < gen.road + 6) continue;
    const o = (((y + TOP) * S) | 0) * W + ((x * S) | 0);
    if (water[o] || img.data[o * 4 + 1] < img.data[o * 4] * 0.8 || img.data[o * 4 + 1] < 95) continue;
    const light = rand() < 0.5;
    g.strokeStyle = light ? "rgba(235,220,120,0.28)" : "rgba(60,70,20,0.25)";
    g.lineWidth = 1.1; g.beginPath();
    for (let k = -1; k <= 1; k++) { g.moveTo(x + k * 2, y); g.lineTo(x + k * 4 + rand() * 2, y - 4 - rand() * 5); }
    g.stroke();
  }
  // stones edging the banks, in loose clusters
  const bridges = pieces.filter((p) => p.kind === SEG.BRIDGE);
  const widen = riverWidth(gen);
  let along = 0;
  for (let i = 1; i < gen.stream.length - 1; i++) {
    const [ax, ay] = gen.stream[i - 1], [bx, by] = gen.stream[i + 1], [x, y] = gen.stream[i];
    along += Math.hypot(x - ax, y - ay);
    const L = Math.hypot(bx - ax, by - ay) || 1, nx = -(by - ay) / L, ny = (bx - ax) / L;
    for (const s of [-1, 1]) {
      if (rand() < 0.4) continue;
      const o = gen.river * widen(along) + rand() * 9 - 3, px = x + nx * o * s + (rand() - 0.5) * 8, py = y + ny * o * s + (rand() - 0.5) * 8;
      if (roadGap(px, py) < 40 || bridges.some((b) => Math.abs(b.y - py) < 70 && Math.abs(b.x - px) < 90)) continue;
      const w = 8 + rand() * rand() * 18;
      soft(g, px + 2, py + 2, w * 0.7, w * 0.4, "20,25,40", 0.4);
      stone(rand() < 0.55 ? "rocks" : "boulder", px, py, w);
    }
  }
  // pebbles along the road edges
  for (const cv of gen.stretches) for (let i = 1; i < cv.length; i++) {
    const [ax, ay] = cv[i - 1], [bx, by] = cv[i], L = Math.hypot(bx - ax, by - ay);
    if (L < 1) continue;
    for (let t = rand() * 10; t < L; t += 8 + rand() * 18) {
      const s = rand() < 0.5 ? -1 : 1, o = gen.road + rand() * 5;
      const px = ax + ((bx - ax) * t) / L - ((by - ay) / L) * o * s, py = ay + ((by - ay) * t) / L + ((bx - ax) / L) * o * s;
      if (roadGap(px, py) < gen.road - 2) continue;
      const rr = 1.3 + rand() * 2.2;
      g.fillStyle = "rgba(70,48,28,0.45)"; g.beginPath(); g.ellipse(px + 0.8, py + 1, rr * 1.2, rr * 0.8, 0, 0, 7); g.fill();
      g.fillStyle = rand() < 0.5 ? "#bba88c" : "#a3907a"; g.beginPath(); g.ellipse(px, py, rr * 1.1, rr * 0.75, 0, 0, 7); g.fill();
      g.fillStyle = "rgba(255,240,210,0.45)"; g.beginPath(); g.ellipse(px - rr * 0.3, py - rr * 0.25, rr * 0.5, rr * 0.3, 0, 0, 7); g.fill();
    }
  }
  const cold = snow ? frosted(kit, "bridgeh", {}) : null;
  for (const p of bridges) drawBridge(g, kit, p, gen, stone, cold);

  const def = { scale: 0.8, core: [CW, CH], top: TOP, bottom: BOTTOM, focus: [640, 372], torches: [], windows: [], chimneys: [], mills: [], falls: [], mist: [], hearths: [], lairs: [], bridges: [], field: [640, 375, 660, 370], leaf: biome.leaf, leaves: biome.leaves };
  for (const p of bridges) def.bridges.push([p.x, p.y, 80, 40]);
  if (snow) Object.assign(def, { snow: true, sun: [0.85, 0.92, 1.0], key: [0.05, 0.05, 0.04], plot: [0.86, 0.92, 1.08], glows: [] });

  const props = gen.props.filter((p) => !(snow && WINTER_PROPS[KIT_PROPS[p.kind].key] === null)).map((p) => {
    const k = KIT_PROPS[p.kind], key = look(k.key), [sx, sy, sw, sh] = spriteOf(kit, key);
    let w = k.w * p.s, h = (w * sh) / sw;
    if (key !== k.key) {
      // stand-ins keep to the footprint the generator cleared
      const [, , ow, oh] = spriteOf(kit, k.key), H0 = (w * oh) / ow;
      if (h > H0 * 1.08) { h = H0 * 1.08; w = (h * sw) / sh; }
    }
    const [ax, ay] = k.anchor || [0.5, k.flat ? 0.5 : k.tree ? 0.95 : 0.9];
    return { ...p, k, key, sx, sy, sw, sh, w, h, ax, ay, left: p.x - w * ax, top: p.y - h * ay };
  }).sort((a, b) => (b.k.flat ? 1 : 0) - (a.k.flat ? 1 : 0) || a.y - b.y);

  const cache = {};
  const draw = (p) => {
    if (!p.k.flat) {
      const sh = shadowSprite(kit, p.key, cache), len = p.h * p.ay, cx = p.x + (0.5 - p.ax) * p.w;
      // sheared silhouette falling to the lower right, as in painted.js
      g.save();
      const broad = !p.k.tree && p.w > 90;
      g.globalAlpha = p.k.tree ? 0.24 : broad ? 0.2 : 0.26;
      g.transform(1, 0, broad ? -0.4 : -0.5, broad ? -0.14 : -0.2, p.x, p.y - (broad ? p.h * 0.08 : 2));
      g.drawImage(sh, 4, 4, sh.width - 8, (sh.height - 8) * p.ay, -p.w * p.ax, -len, p.w, len);
      g.restore();
      soft(g, cx + p.w * 0.08, p.y - p.h * (broad ? 0.06 : 0.03), p.w * 0.64, Math.max(8, p.w * 0.28), "26,20,34", 0.5);
    } else if (p.k.key !== "flowers") soft(g, p.x + 3, p.y + 4, p.w * 0.6, p.h * 0.5, "15,30,45", 0.35);
    if (snow && p.key === p.k.key) g.drawImage(frosted(kit, p.key, cache), p.left, p.top, p.w, p.h);
    else g.drawImage(kit.props, p.sx, p.sy, p.sw, p.sh, p.left, p.top, p.w, p.h);
    if (p.key === "w-crystal" && def.glows.length < 4) def.glows.push([p.x, p.y - p.h * 0.3, 0.6]);
  };
  for (const p of props) {
    draw(p);
    const P = ([u, v]) => [p.left + u * p.w, p.top + v * p.h];
    for (const t of p.k.torches || []) def.torches.push(P(t));
    if (p.k.smoke) def.chimneys.push(P(snow ? [p.k.key === "house" ? 0.27 : 0.68, 0.06] : p.k.smoke));
    if (p.k.mill) def.mills.push([...P(p.k.mill), p.k.mill[2] * p.s]);
    if (p.k.light) {
      const [lx, ly] = P(p.k.light);
      if (p.k.key === "castle") def.windows.unshift([lx, ly, 1.2]);
      else { if (p.k.smoke || p.k.mill) def.windows.push([lx, ly, 0.6]); if (def.hearths.length < 4) def.hearths.push([lx, ly + 10]); }
    }
    if (p.k.lair) def.lairs.push([p.x, p.y + 10]);
  }
  const [lx] = def.lairs[0];
  def.portraitFocus = [clamp(lx + (lx < 640 ? 200 : -200), 300, 980), 372];
  def.torches = def.torches.slice(0, 10);

  // water mask at half resolution
  const mw = CW / 2, mh = TH / 2, mc = canvas(mw, mh), mg = mc.getContext("2d"), md = mg.createImageData(mw, mh);
  for (let y = 0; y < mh; y++) for (let x = 0; x < mw; x++) {
    const v = water[Math.min(H - 1, ((y * 2 + 1) * S) | 0) * W + Math.min(W - 1, ((x * 2 + 1) * S) | 0)], o = (y * mw + x) * 4;
    md.data[o] = md.data[o + 1] = md.data[o + 2] = v; md.data[o + 3] = 255;
  }
  mg.putImageData(md, 0, 0);
  // keep the shimmer off bridges and anything standing over water
  mg.setTransform(0.5, 0, 0, 0.5, 0, TOP / 2); mg.fillStyle = "#000";
  for (const p of bridges) { const B = bridgeBox(kit, p, gen); mg.fillRect(B.x, B.y + B.h * 0.08, B.w, B.h * 0.85); }
  for (const p of props) if (p.k.flat && p.k.key !== "flowers") mg.fillRect(p.left + p.w * 0.15, p.top + p.h * 0.15, p.w * 0.7, p.h * 0.7);
  return { image: c, water: mc, def };
}
