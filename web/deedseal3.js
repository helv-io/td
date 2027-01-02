// Medals and wax seals for achievements, struck in code. One canvas draws
// each medal once and hands back an image for the list and the toast.
import { iconUrl, iconSprite, CATEGORIES } from "./deeds3.js";
import { loadAtlas, loadImage, TOWER_ART } from "./art3.js";
import { drawTower2d, towerBounds } from "./rig3.js";

const N = 160, C = N / 2;
// Enamel of each category: [light, dark].
const ENAMEL = {
  campaign: ["#5a8ae0", "#1c3a80"], run: ["#9a6ae0", "#3a1c6e"], legend: ["#d84a3a", "#6a1410"],
  towers: ["#4fa3b0", "#17485a"], monsters: ["#8a9a48", "#3a4416"], abilities: ["#e8843a", "#7a2c10"],
  economy: ["#b8923a", "#54400e"], skill: ["#b8446e", "#521434"], collection: ["#44aa7a", "#14503a"],
  secret: ["#6a6a90", "#22223a"],
};
// Metal of each rarity, from shadow to highlight.
const METAL = [
  [[58, 30, 14], [140, 84, 44], [206, 142, 88], [255, 222, 180]],
  [[48, 54, 66], [120, 130, 146], [196, 204, 216], [255, 255, 255]],
  [[52, 26, 74], [128, 84, 170], [200, 160, 236], [250, 236, 255]],
  [[84, 46, 6], [186, 124, 24], [246, 200, 84], [255, 248, 210]],
];
const DULL = [[70, 56, 42], [128, 110, 88], [172, 154, 128], [214, 200, 176]];
const WAX = [[30, 8, 10], [92, 22, 24], [150, 44, 40], [230, 140, 120]];

let cv = null, g = null, atlas = null;
const frames = new Map(), done = new Map(), waiting = new Map();
const ctx = () => {
  if (!cv) { cv = document.createElement("canvas"); cv.width = cv.height = N; g = cv.getContext("2d"); }
  g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.globalCompositeOperation = "source-over";
  g.shadowColor = "transparent"; g.shadowBlur = g.shadowOffsetX = g.shadowOffsetY = 0;
  g.clearRect(0, 0, N, N);
  g.imageSmoothingQuality = "high";
  return g;
};

// Outline of the rim at angle a, as a radius in pixels.
function edge(rarity, a) {
  if (rarity === 3) { const k = Math.abs(((a / (Math.PI * 2)) * 16 + 16.5) % 1 - 0.5) * 2; return 66 + 13 * (1 - k) ** 1.4; }
  if (rarity === 2) return 70 + 5 * Math.cos(a * 8);
  if (rarity === 1) return 70 + 1.8 * Math.cos(a * 24);
  return 69;
}
const FIELD = 54;

function ramp(m, v) {
  const x = Math.max(0, Math.min(0.999, v)) * 3, i = x | 0, f = x - i;
  return [0, 1, 2].map((c) => m[i][c] + (m[i + 1][c] - m[i][c]) * f);
}
const hash = (x, y) => { const s = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return s - Math.floor(s); };

// Lights a height field from the upper left.
function strike(height, metal, inside) {
  const H = new Float32Array(N * N), A = new Float32Array(N * N);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    const dx = x + 0.5 - C, dy = y + 0.5 - C, r = Math.hypot(dx, dy), a = Math.atan2(dy, dx);
    const i = y * N + x;
    A[i] = inside(r, a);
    H[i] = A[i] > 0 ? height(r, a, x, y) : 0;
  }
  const img = new ImageData(N, N), d = img.data;
  for (let y = 1; y < N - 1; y++) for (let x = 1; x < N - 1; x++) {
    const i = y * N + x;
    if (A[i] <= 0) continue;
    const nx = (H[i - 1] - H[i + 1]) * 0.9, ny = (H[i - N] - H[i + N]) * 0.9, l = Math.hypot(nx, ny, 1);
    const lam = (nx * -0.55 + ny * -0.65 + 0.52) / l;
    const spec = Math.max(0, (nx * -0.3 + ny * -0.36 + 0.88) / l) ** 28;
    const sheen = 0.1 * Math.cos(Math.atan2(y - C, x - C) * 2 + 1.2);
    const col = ramp(metal, 0.12 + lam * 0.72 + sheen + spec * 0.5 + (hash(x, y) - 0.5) * 0.05);
    d[i * 4] = col[0]; d[i * 4 + 1] = col[1]; d[i * 4 + 2] = col[2]; d[i * 4 + 3] = Math.min(1, A[i]) * 255;
  }
  return img;
}

function rim(rarity, dull) {
  const key = `${rarity}${dull}`;
  if (frames.has(key)) return frames.get(key);
  const inside = (r, a) => Math.max(0, Math.min(1, edge(rarity, a) - r + 0.5)) * Math.max(0, Math.min(1, r - FIELD + 1.5));
  const height = (r, a) => {
    const e = edge(rarity, a), t = (r - FIELD) / Math.max(1, e - FIELD), turn = (n, o = 0) => ((a / (Math.PI * 2)) * n + n + o) % 1 - 0.5;
    let h = Math.sin(Math.min(1, Math.max(0, t)) * Math.PI) * 5;
    h += Math.exp(-(((r - FIELD - 2.5) / 1.6) ** 2)) * 2.5;
    if (rarity === 0) h -= Math.exp(-(((t - 0.55) / 0.08) ** 2)) * 1.8;
    if (rarity === 1) h += Math.max(0, 3.6 - Math.hypot(turn(30) * 13, r - 62.5)) * 1.1;
    if (rarity === 2) h += Math.max(0, 7 - (Math.abs(turn(8, 0.5) * 50) + Math.abs(r - 64))) * 0.8;
    if (rarity === 3) {
      h = Math.sin(Math.min(1, Math.max(0, (r - FIELD) / 13)) * Math.PI) * 5 + Math.exp(-(((r - FIELD - 2.5) / 1.6) ** 2)) * 2.5;
      if (r > 66) h = 4 * (1 - Math.abs(turn(16, 0.5)) * 2) * (1 - (r - 66) / 16);
      h += Math.max(0, 2.6 - Math.hypot(turn(36) * 10.6, r - 61));
    }
    return h;
  };
  const img = strike(height, dull ? DULL : METAL[rarity], inside);
  frames.set(key, img);
  return img;
}

function wax() {
  if (frames.has("wax")) return frames.get("wax");
  const e = (a) => 68 + 4 * Math.sin(a * 5 + 1) + 2.5 * Math.sin(a * 9 + 2) + 1.5 * Math.sin(a * 13);
  const img = strike((r, a) => {
    const out = e(a);
    const lip = Math.exp(-(((r - (out - 9)) / 7) ** 2)) * 7;
    const body = Math.min(1, (out - r) / 8) * 4;
    return body + lip + Math.exp(-(((r - 47) / 2.2) ** 2)) * 2.4;
  }, WAX, (r, a) => Math.max(0, Math.min(1, e(a) - r + 0.5)));
  frames.set("wax", img);
  return img;
}

// Layers are prepared on two scratch canvases of the same size.
const sheet = () => { const c = document.createElement("canvas"); c.width = c.height = N; const x = c.getContext("2d"); x.imageSmoothingQuality = "high"; return x; };
let lay = null, cut = null;
const spare = () => (lay ||= sheet().canvas).getContext("2d");
const mask = () => (cut ||= sheet());
function over(img) { spare().putImageData(img, 0, 0); g.drawImage(lay, 0, 0); }

function field(cat, dull) {
  const [hi, lo] = dull ? ["#c9b593", "#9c8668"] : ENAMEL[cat] || ENAMEL.campaign;
  const gr = g.createRadialGradient(C - 14, C - 16, 4, C, C, FIELD + 4);
  gr.addColorStop(0, hi); gr.addColorStop(1, lo);
  g.fillStyle = gr; g.beginPath(); g.arc(C, C, FIELD + 1, 0, 7); g.fill();
  // a faint diaper pattern, as in painted initials
  g.save(); g.beginPath(); g.arc(C, C, FIELD, 0, 7); g.clip();
  g.strokeStyle = dull ? "rgba(40,28,16,.12)" : "rgba(255,230,170,.13)"; g.lineWidth = 1.2;
  const k = Math.max(0, CATEGORIES.findIndex((c) => c.key === cat));
  g.beginPath();
  if (k % 3 === 0) for (let i = -100; i <= 100; i += 14) { g.moveTo(C + i - 60, C - 60); g.lineTo(C + i + 60, C + 60); g.moveTo(C + i + 60, C - 60); g.lineTo(C + i - 60, C + 60); }
  else if (k % 3 === 1) for (let i = 0; i < 16; i++) { const a = (i / 16) * 6.283; g.moveTo(C, C); g.lineTo(C + Math.cos(a) * 60, C + Math.sin(a) * 60); }
  else for (let r = 16; r < 56; r += 12) { g.moveTo(C + r, C); g.arc(C, C, r, 0, 7); }
  g.stroke();
  const sh = g.createRadialGradient(C + 5, C + 6, FIELD - 14, C, C, FIELD + 2);
  sh.addColorStop(0, "rgba(0,0,0,0)"); sh.addColorStop(1, dull ? "rgba(60,40,20,.35)" : "rgba(0,0,0,.4)");
  g.fillStyle = sh; g.fillRect(0, 0, N, N);
  g.restore();
}

function paint(c, src, size) {
  if (src.img) {
    const w = src.img.naturalWidth || src.img.width, h = src.img.naturalHeight || src.img.height, s = size / Math.max(w, h);
    c.drawImage(src.img, C - (w * s) / 2, C - (h * s) / 2, w * s, h * s);
  } else if (src.tower) {
    const [kind, level] = src.tower, b = towerBounds(atlas.sprites, kind, level), s = size / Math.max(b.w, b.h);
    drawTower2d(c, atlas, kind, level, C - ((b.x0 + b.x1) / 2) * s, C - ((b.y0 + b.y1) / 2) * s, s);
  } else if (src.sp) {
    const p = src.sp, s = size / Math.max(p.w, p.h);
    c.drawImage(atlas.image, p.x, p.y, p.w, p.h, C - (p.w * s) / 2, C - (p.h * s) / 2, p.w * s, p.h * s);
  }
}
function emblem(src, size, dull) {
  g.save();
  if (dull) {
    // faded to the brown of old ink
    const c = spare();
    c.clearRect(0, 0, N, N);
    paint(c, src, size);
    c.globalCompositeOperation = "saturation"; c.fillStyle = "#808080"; c.fillRect(0, 0, N, N);
    c.globalCompositeOperation = "multiply"; c.fillStyle = "#b89c78"; c.fillRect(0, 0, N, N);
    c.globalCompositeOperation = "destination-in";
    const m = mask(); m.clearRect(0, 0, N, N); paint(m, src, size); c.drawImage(m.canvas, 0, 0);
    c.globalCompositeOperation = "source-over";
    g.globalAlpha = 0.78; g.drawImage(lay, 0, 0);
  } else {
    g.shadowColor = "rgba(0,0,0,.6)"; g.shadowBlur = 6; g.shadowOffsetY = 3;
    paint(g, src, size);
  }
  g.restore();
}

function gloss() {
  const gr = g.createLinearGradient(C - 30, C - 52, C, C);
  gr.addColorStop(0, "rgba(255,255,255,.22)"); gr.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = gr; g.beginPath(); g.ellipse(C - 10, C - 24, 38, 24, -0.4, 0, 7); g.fill();
}

function gem(x, y, r, col) {
  const gr = g.createRadialGradient(x - r / 3, y - r / 3, 0.5, x, y, r);
  gr.addColorStop(0, "#fff"); gr.addColorStop(0.35, col); gr.addColorStop(1, "#1a0610");
  g.fillStyle = gr; g.strokeStyle = "rgba(40,20,5,.8)"; g.lineWidth = 1.5;
  g.beginPath(); g.arc(x, y, r, 0, 7); g.fill(); g.stroke();
}

// The painted part of a sprite, without its empty margins.
const trims = new Map();
function trimmed(p) {
  if (trims.has(p)) return trims.get(p);
  const c = document.createElement("canvas"), k = Math.min(1, 128 / Math.max(p.w, p.h));
  c.width = Math.max(1, Math.round(p.w * k)); c.height = Math.max(1, Math.round(p.h * k));
  const x = c.getContext("2d", { willReadFrequently: true });
  x.drawImage(atlas.image, p.x, p.y, p.w, p.h, 0, 0, c.width, c.height);
  const d = x.getImageData(0, 0, c.width, c.height).data;
  let x0 = c.width, y0 = c.height, x1 = -1, y1 = -1;
  for (let j = 0; j < c.height; j++) for (let i = 0; i < c.width; i++) if (d[(j * c.width + i) * 4 + 3] > 40) { x0 = Math.min(x0, i); x1 = Math.max(x1, i); y0 = Math.min(y0, j); y1 = Math.max(y1, j); }
  const out = x1 < 0 ? p : { x: p.x + x0 / k, y: p.y + y0 / k, w: (x1 - x0 + 1) / k, h: (y1 - y0 + 1) / k };
  trims.set(p, out);
  return out;
}

async function source(icon) {
  const sp = iconSprite(icon);
  try {
    if (!sp) return { img: await loadImage(iconUrl(icon)) };
    atlas ||= await loadAtlas();
    const m = /^(\w+)-(\d)$/.exec(sp), kind = m ? TOWER_ART.findIndex((t) => t.key === m[1]) : -1;
    if (kind >= 0) return { tower: [kind, +m[2]] };
    return atlas.sprites[sp] ? { sp: trimmed(atlas.sprites[sp]) } : {};
  } catch { return {}; }
}

const toUrl = () => new Promise((res) => {
  if (cv.toBlob) cv.toBlob((b) => res(b ? URL.createObjectURL(b) : ""), "image/png");
  else res(cv.toDataURL());
});

function draw(d, state, src) {
  ctx();
  if (state === "hidden") {
    over(wax());
    g.font = "800 76px Grenze, Georgia, serif"; g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = "rgba(20,0,0,.8)"; g.fillText("?", C + 2, C + 6);
    g.fillStyle = "#f0b48a"; g.fillText("?", C, C + 3);
    return;
  }
  const dull = state === "off";
  field(d.cat, dull);
  if (!dull) {
    const glow = g.createRadialGradient(C, C, 0, C, C, FIELD);
    glow.addColorStop(0, "rgba(255,240,200,.35)"); glow.addColorStop(1, "rgba(255,240,200,0)");
    g.fillStyle = glow; g.beginPath(); g.arc(C, C, FIELD, 0, 7); g.fill();
  }
  over(rim(d.rarity, dull));
  if (!dull) gloss();
  // the emblem may break out over the rim a little
  emblem(src, src.tower || src.sp ? 96 : 88, dull);
  if (!dull && d.rarity === 3) for (let i = 0; i < 4; i++) { const a = (i * Math.PI) / 2 - Math.PI / 4; gem(C + Math.cos(a) * 61, C + Math.sin(a) * 61, 6, "#e0302a"); }
  if (!dull && d.rarity === 2) gem(C, C + 64, 6.5, "#c070ff");
  if (!dull && d.rarity === 1) gem(C, C + 62.5, 5.5, "#4a90e8");
}

const keyOf = (d, state) => (state === "hidden" ? "hidden" : `${d.icon}|${d.cat}|${d.rarity}|${state}`);
export const stateOf = (d, got) => (got ? "on" : d.hidden ? "hidden" : "off");

// The image if it is ready, else "".
export const sealNow = (d, state) => done.get(keyOf(d, state)) || "";

// Medals are struck a few at a time so that the page stays responsive.
let queue = Promise.resolve(), spent = 0;
const breathe = () => new Promise((r) => setTimeout(r, 0));
export function seal(d, state) {
  const key = keyOf(d, state);
  if (done.has(key)) return Promise.resolve(done.get(key));
  if (waiting.has(key)) return waiting.get(key);
  const p = (state === "hidden" ? Promise.resolve({}) : source(d.icon)).then((src) => {
    const job = queue.then(async () => {
      if (performance.now() - spent > 24) { await breathe(); spent = performance.now(); }
      draw(d, state, src);
      return { url: toUrl() };
    });
    queue = job.catch(() => {});
    return job.then((j) => j.url);
  }).then((url) => { done.set(key, url); waiting.delete(key); return url; });
  waiting.set(key, p);
  return p;
}
