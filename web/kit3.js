// Paints the ground of a battlefield shaped by land3.js from the tiling
// textures of the map kit: meadow, woodland floor, bare earth, cobbles,
// river banks and roads. Light and shadow are left to the renderer.
import { loadImage } from "./art3.js";
import { AREA, Grid, BULK, TREES, rng, valueNoise, sstep } from "./land3.js";

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);

function canvas(w, h) {
  const c = document.createElement("canvas");
  c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h));
  return c;
}
function pixels(img, x, y, w, h) {
  const c = canvas(w, h), g = c.getContext("2d", { willReadFrequently: true });
  g.drawImage(img, x, y, w, h, 0, 0, w, h);
  return { w, h, c, d: g.getImageData(0, 0, w, h).data };
}

let kitPromise = null;
export function loadKit() {
  return (kitPromise ||= (async () => {
    const base = "/assets/v3/kit/";
    const [man, terrain, strips] = await Promise.all([fetch(base + "kit.json").then((r) => r.json()), loadImage(base + "terrain.webp"), loadImage(base + "strips.webp")]);
    const tex = {}, strip = {};
    for (const [k, [x, y]] of Object.entries(man.terrain)) tex[k] = pixels(terrain, x, y, man.cell, man.cell);
    for (const [k, r] of Object.entries(man.strips)) strip[k] = pixels(strips, ...r);
    return { man, tex, N: man.cell, strip };
  })().catch((err) => { kitPromise = null; throw err; }));
}
let winterPromise = null;
const loadWinter = (kit) => (winterPromise ||= loadImage("/assets/v3/kit/winter.webp").then((img) => {
  const tex = { ...kit.tex };
  for (const [k, [x, y]] of Object.entries(kit.man.winter)) tex[k] = pixels(img, x, y, kit.N, kit.N);
  return tex;
}));
// The tiling textures a land is painted with.
export async function landTextures(land) {
  const kit = await loadKit();
  return { kit, tex: land.look.snow ? await loadWinter(kit) : kit.tex };
}

// Distance to the nearest road, distance along it and the side, per pixel.
function roadField(lines, R, S, W, H) {
  const dist = new Float32Array(W * H).fill(1e9), along = new Float32Array(W * H), side = new Float32Array(W * H);
  lines.forEach((pts, n) => {
    let u = (n * 97) % 400;
    for (let i = 1; i < pts.length; i++) {
      const [ax, ay] = pts[i - 1], [bx, by] = pts[i], ex = bx - ax, ey = by - ay, L = Math.hypot(ex, ey);
      if (L < 1e-3) continue;
      const x0 = Math.max(0, Math.floor((Math.min(ax, bx) - R - AREA.x) * S)), x1 = Math.min(W - 1, Math.ceil((Math.max(ax, bx) + R - AREA.x) * S));
      const y0 = Math.max(0, Math.floor((Math.min(ay, by) - R - AREA.y) * S)), y1 = Math.min(H - 1, Math.ceil((Math.max(ay, by) + R - AREA.y) * S));
      const iL = 1 / (L * L);
      for (let y = y0; y <= y1; y++) {
        const py = (y + 0.5) / S + AREA.y - ay;
        for (let x = x0; x <= x1; x++) {
          const px = (x + 0.5) / S + AREA.x - ax;
          let t = (px * ex + py * ey) * iL; t = t < 0 ? 0 : t > 1 ? 1 : t;
          const dx = px - ex * t, dy = py - ey * t, d = Math.sqrt(dx * dx + dy * dy), o = y * W + x;
          if (d < dist[o]) { dist[o] = d; along[o] = u + t * L; side[o] = ex * dy - ey * dx < 0 ? -1 : 1; }
        }
      }
      u += L;
    }
  });
  return { dist, along, side };
}

// Returns { image, mask }: the painted ground over AREA and a coarse mask
// whose red is water depth and green is how far outside the field.
export async function paintLand(land, S = 1) {
  const { kit, tex } = await landTextures(land);
  const { spec, look } = land, snow = !!look.snow;
  const W = Math.round(AREA.w * S), H = Math.round(AREA.h * S);
  const img = new ImageData(W, H), out = img.data;
  const N = kit.N, M = N - 1;
  const nz = valueNoise(spec.seed + 7), nz2 = valueNoise(spec.seed + 99);
  const RW = spec.roadW / 0.82;
  const road = roadField(spec.roads, RW + 26, S, W, H);
  const rs = kit.strip.road;
  const g1 = tex.grass.d, g2 = tex.meadow.d, dd = tex.dirt.d, sd = tex.stone.d, wd = tex.woods.d, cd = tex.cliff.d, wa = tex.water.d;
  const [br, bg, bb] = look.grass, [rr, rg, rb] = look.road;
  const tsc = 1.5;

  // broad fields on a coarse grid
  const G = 8;
  const layer = (fn) => new Grid(G).each(fn);
  const n1s = layer((x, y) => nz(x / 300, y / 300)), n2s = layer((x, y) => nz(x / 110 + 40, y / 110));
  const blob = (kind) => layer((x, y) => { let v = 0; for (const [k, px, py, r] of spec.patches) if (k === kind) { const d = Math.hypot(x - px, y - py) / r; if (d < 1.3) v = Math.max(v, 1.3 - d); } return v; });
  const dirt = blob("dirt"), stone = blob("stone");
  const woods = layer((x, y) => sstep(-10, 90, land.out.at(x, y)) * sstep(30, 90, land.clear.at(x, y)));
  const steep = layer((x, y) => { const g = land.ground; return Math.hypot(g(x + 10, y) - g(x - 10, y), g(x, y + 10) - g(x, y - 10)) / 20; });
  const gw = n1s.w;
  const samp = (A, i, fx, fy) => (A[i] * (1 - fx) + A[i + 1] * fx) * (1 - fy) + (A[i + gw] * (1 - fx) + A[i + gw + 1] * fx) * fy;
  const wetG = layer((x, y) => land.wet.at(x, y));
  const J = spec.junctions;
  const deep = spec.depth > 30;

  for (let y = 0; y < H; y++) {
    const wy = (y + 0.5) / S + AREA.y, ty = (((wy + 4000) * tsc) | 0) & M;
    const gy = (wy - AREA.y) / G, j0 = gy | 0, fy = gy - j0;
    for (let x = 0; x < W; x++) {
      const wx = (x + 0.5) / S + AREA.x, tx = (((wx + 4000) * tsc) | 0) & M, o = y * W + x, q = (ty * N + tx) * 4;
      const gx = (wx - AREA.x) / G, i0 = gx | 0, fx = gx - i0, gi = j0 * gw + i0;
      const n1 = samp(n1s.a, gi, fx, fy), n2 = samp(n2s.a, gi, fx, fy), n3 = nz2(wx / 19, wy / 19);
      const m = sstep(0.3, 0.7, n1 * 0.7 + n2 * 0.3);
      let r = g1[q] + (g2[q] - g1[q]) * m, g = g1[q + 1] + (g2[q + 1] - g1[q + 1]) * m, b = g1[q + 2] + (g2[q + 2] - g1[q + 2]) * m;
      if (snow) { const l = 0.97 + n1 * 0.05 + n2 * 0.03; r = r * l - (1 - l) * 200; g = g * l - (1 - l) * 80; b = b * (l + 0.01); }
      else {
        // broad painterly drifts of warmer and cooler grass
        const lit = 0.9 + n1 * 0.16 + n2 * 0.08, warm = (n2 - 0.5) * 0.12;
        r *= lit * br * (1 + warm); g *= lit * bg; b *= lit * bb * (1 - warm);
      }
      let k = samp(dirt.a, gi, fx, fy);
      if (k > 0) { const a = sstep(0.2, 0.8, k + (n3 - 0.5) * 0.5) * (0.5 + n3 * 0.3) * (snow ? 0.3 : 1); r += (dd[q] - r) * a; g += (dd[q + 1] - g) * a; b += (dd[q + 2] - b) * a; }
      const sq = ((((wy + 4000) * 2.4) | 0) & M) * N * 4 + ((((wx + 4000) * 2.4) | 0) & M) * 4;
      k = samp(stone.a, gi, fx, fy);
      if (k > 0) { const a = sstep(0.35, 0.7, k + (n3 - 0.5) * 0.5) * 0.8; r += (sd[sq] * 1.05 - r) * a; g += (sd[sq + 1] - g) * a; b += (sd[sq + 2] * 0.95 - b) * a; }
      k = samp(woods.a, gi, fx, fy);
      if (k > 0) { const a = sstep(0.1, 0.95, k + (n2 - 0.5) * 0.4) * (snow ? 0.5 : 0.9), sh = 1.0 + n2 * 0.3; r += (wd[q] * sh * br - r) * a; g += (wd[q + 1] * sh * bg - g) * a; b += (wd[q + 2] * sh * bb - b) * a; }
      k = samp(steep.a, gi, fx, fy);
      if (k > 0.4) { const a = sstep(0.45, 0.9, k + (n3 - 0.5) * 0.3); r += (cd[q] * look.rock[0] - r) * a; g += (cd[q + 1] * look.rock[1] - g) * a; b += (cd[q + 2] * look.rock[2] - b) * a; }

      const w = samp(wetG.a, gi, fx, fy);
      if (w < 60) {
        const e = w + (n3 - 0.5) * 9 + (n2 - 0.5) * 10;
        if (!snow && !deep) { const lush = sstep(55, 10, w) * 0.16; r *= 1 - lush * 1.3; g *= 1 - lush * 0.5; b *= 1 - lush * 0.6; }
        const bank = sstep(deep ? 40 : 16, 2, e) * 0.9, src = deep ? cd : dd;
        if (bank > 0) {
          if (snow) { r += (dd[q] * 1.1 - r) * bank * 0.7; g += (dd[q + 1] * 1.2 - g) * bank * 0.7; b += (dd[q + 2] * 1.4 - b) * bank * 0.7; }
          else { const s = deep ? 0.9 : 0.8; r += (src[q] * s * (deep ? look.rock[0] : 1) - r) * bank; g += (src[q + 1] * s * 0.97 * (deep ? look.rock[1] : 1) - g) * bank; b += (src[q + 2] * s * 0.95 * (deep ? look.rock[2] : 1) - b) * bank; }
        }
        const bed = sstep(2, -10, e);
        if (bed > 0) { const s = 0.75 - 0.3 * sstep(0, -30, w); r += (wa[q] * s - r) * bed; g += (wa[q + 1] * s - g) * bed; b += (wa[q + 2] * s - b) * bed; }
      }

      const d = road.dist[o];
      if (d < RW + 26 && w > -4) {
        const verge = sstep(RW + 18, RW - 2, d + (n3 - 0.5) * 14) * (snow ? 0.3 : 0.4);
        r += (dd[q] * 1.05 - r) * verge; g += (dd[q + 1] * 1.05 - g) * verge; b += (dd[q + 2] * 0.95 - b) * verge;
        const lip = sstep(RW * 1.0, RW * 0.84, d + (n3 - 0.5) * 3) * 0.24;
        r *= 1 - lip; g *= 1 - lip * 1.15; b *= 1 - lip * 1.2;
        if (d < RW) {
          const v = clamp(((road.side[o] * d) / RW * 0.5 + 0.5) * rs.h, 0, rs.h - 1) | 0, u = ((road.along[o] * 1.6) | 0) & 511;
          const s = (v * rs.w + u) * 4, a = rs.d[s + 3] / 255, l = 0.97 + n2 * 0.06;
          if (snow) {
            const L0 = (rs.d[s] + rs.d[s + 1] + rs.d[s + 2]) / 3, drift = sstep(RW * 0.6, RW * 0.9, d + (n3 - 0.5) * 12) * 0.7;
            const cr = (rs.d[s] * 0.6 + L0 * 0.4) * l * rr, cg = (rs.d[s + 1] * 0.6 + L0 * 0.4) * l * rg, cb = (rs.d[s + 2] * 0.6 + L0 * 0.4) * l * rb;
            r += (cr + (222 - cr) * drift - r) * a; g += (cg + (230 - cg) * drift - g) * a; b += (cb + (242 - cb) * drift - b) * a;
          } else { r += (rs.d[s] * l * rr - r) * a; g += (rs.d[s + 1] * l * rg - g) * a; b += (rs.d[s + 2] * l * rb - b) * a; }
        }
        for (let j = 0; j < J.length; j++) {
          const [jx0, jy0, R0] = J[j], jx = wx - jx0, jy = wy - jy0;
          if (jx > R0 || jx < -R0 || jy > R0 || jy < -R0) continue;
          const a = sstep(R0, R0 * 0.6, Math.sqrt(jx * jx + jy * jy) + (n3 - 0.5) * 12) * sstep(RW, RW * 0.7, d) * (R0 > 40 ? 0.85 : 0.45);
          r += (sd[sq] * 1.14 - r) * a; g += (sd[sq + 1] * 1.06 - g) * a; b += (sd[sq + 2] * 0.98 - b) * a;
        }
      }
      const p = o * 4;
      out[p] = r; out[p + 1] = g; out[p + 2] = b; out[p + 3] = 255;
    }
  }

  const c = canvas(W, H), g = c.getContext("2d");
  g.putImageData(img, 0, 0);
  g.setTransform(S, 0, 0, S, -AREA.x * S, -AREA.y * S);
  const rand = rng(spec.seed * 31 + 5);
  const soft = (x, y, rad, col, a) => {
    const grd = g.createRadialGradient(x, y, 0, x, y, rad);
    grd.addColorStop(0, `rgba(${col},${a})`); grd.addColorStop(0.6, `rgba(${col},${a * 0.6})`); grd.addColorStop(1, `rgba(${col},0)`);
    g.fillStyle = grd; g.fillRect(x - rad, y - rad, rad * 2, rad * 2);
  };
  // dabs of brushwork over the meadow
  if (!snow) for (let i = 0; i < 2600; i++) {
    const x = rand() * 1500 - 110, y = rand() * 1000 - 120;
    if (land.road.at(x, y) < spec.roadW + 8 || land.wet.at(x, y) < 12) continue;
    g.fillStyle = rand() < 0.5 ? "rgba(235,220,120,0.16)" : "rgba(50,70,20,0.16)";
    g.beginPath(); g.ellipse(x, y, 2 + rand() * 5, 1.2 + rand() * 2, rand() * 3.14, 0, 7); g.fill();
  }
  if (spec.look === "ridge" || spec.look === "amber") for (let i = 0; i < 900; i++) {
    const x = rand() * 1500 - 110, y = rand() * 1000 - 120;
    if (land.wet.at(x, y) < 10 || (land.out.at(x, y) < -80 && rand() < 0.8)) continue;
    g.fillStyle = ["rgba(200,70,20,0.6)", "rgba(230,140,30,0.6)", "rgba(150,40,20,0.55)"][i % 3];
    g.beginPath(); g.ellipse(x, y, 2.2, 1.4, rand() * 3.14, 0, 7); g.fill();
  }
  // cobbles edging the roads
  const kerb = spec.hero ? 1 : 0.55;
  for (const cv of spec.roads) for (let i = 1; i < cv.length; i++) {
    const [ax, ay] = cv[i - 1], [bx, by] = cv[i], L = Math.hypot(bx - ax, by - ay);
    if (L < 1) continue;
    for (let t = rand() * 6; t < L; t += (5 + rand() * 6) / kerb) {
      const s = rand() < 0.5 ? -1 : 1, o = spec.roadW + rand() * 4;
      const px = ax + ((bx - ax) * t) / L - ((by - ay) / L) * o * s, py = ay + ((by - ay) * t) / L + ((bx - ax) / L) * o * s;
      if (land.road.at(px, py) < spec.roadW - 4 || land.wet.at(px, py) < 8) continue;
      const rad = 1.6 + rand() * 2.2;
      g.fillStyle = "rgba(70,48,28,0.45)"; g.beginPath(); g.arc(px + 0.6, py + 0.8, rad * 1.2, 0, 7); g.fill();
      g.fillStyle = snow ? "#b8b4b8" : rand() < 0.5 ? "#c4b094" : "#a8947c"; g.beginPath(); g.arc(px, py, rad, 0, 7); g.fill();
      g.fillStyle = "rgba(255,240,210,0.4)"; g.beginPath(); g.arc(px - rad * 0.3, py - rad * 0.3, rad * 0.5, 0, 7); g.fill();
    }
  }
  // worn earth about each plot
  for (const [x, y] of land.plots) soft(x, y, 46, snow ? "150,150,170" : "120,90,50", 0.35);
  // contact shade under everything that stands
  for (const p of land.props) {
    if (p.small || p.outer || p.bridge) continue;
    const bulk = BULK[p.k];
    if (p.mark) { const r = bulk[0] * 0.7; soft(p.x - Math.sin(p.yaw) * r, p.y - Math.cos(p.yaw) * r, bulk[0] * 1.35 * p.s, "30,24,40", 0.5); }
    else if (bulk) soft(p.x, p.y, bulk[0] * 1.3 * p.s, "30,24,40", 0.42);
    else if (TREES.has(p.k) || p.k.startsWith("far_")) soft(p.x, p.y, 40 * p.s, snow ? "60,80,130" : "24,30,20", 0.4);
    else if (!/lilies|floe|boat|flowers/.test(p.k)) soft(p.x, p.y, 18 * p.s, "30,24,40", 0.3);
  }

  // average colours, for the country beyond
  const avg = (t, k = [1, 1, 1]) => { const s = [0, 0, 0]; for (let i = 0; i < t.d.length; i += 4 * 97) for (let j = 0; j < 3; j++) s[j] += t.d[i + j]; const n = Math.ceil(t.d.length / (4 * 97)); return s.map((v, j) => (v / n / 255) * k[j]); };
  return { image: c, tex, far: avg(tex.woods, look.grass), meadow: avg(tex.grass, look.grass) };
}
