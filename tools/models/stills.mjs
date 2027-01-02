// Renders one still of every creature, or of the towers, from its 3D model,
// for the icons of the interface. Pack the results with
//   python3 tools/art/pack.py --repack OUT web/assets/v3/atlas.webp web/assets/v3/atlas.json
// usage: node tools/models/stills.mjs OUT [name ...]
// Without names every creature is drawn. `towers` draws all 35 towers, a
// family (`archer`) its five levels, `archer-2` one, and `all` everything.
// Tower stills come with OUT/anchors.json, which tells pack.py where each
// stands on the ground and how wide its footing is.
// Dev-only tool: needs playwright and a Chromium (set CHROME to its path).
// PLAYWRIGHT may name a folder whose node_modules holds playwright.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

async function playwright() {
  if (process.env.PLAYWRIGHT) {
    const req = createRequire(path.join(path.resolve(process.env.PLAYWRIGHT), "x.js"));
    for (const n of ["playwright", "playwright-core"]) try { return req(n); } catch { /* try the next */ }
  }
  return import("playwright").catch(() => import("playwright-core"));
}
const { chromium } = await playwright();
const WEB = path.join(path.dirname(fileURLToPath(import.meta.url)), "../../web");
const [out, ...only] = process.argv.slice(2);
if (!out) { console.error("usage: node tools/models/stills.mjs OUT [name | family | towers | all ...]"); process.exit(1); }
fs.mkdirSync(out, { recursive: true });

// clip, moment, heading in degrees, size in pixels
const POSES = {
  dragon: ["idle", 0.2, 30, 384], wyvern: ["walk", 0.1, 55, 256], bat: ["walk", 0.1, 30, 192], warg: ["idle", 0.2, 60, 224],
  ram: ["idle", 0, 55, 256], caravan: ["idle", 0, 55, 224], troll: ["idle", 0.2, 35, 256],
};

// Towers by family or level: moment of the idle, heading and aim in degrees.
// Engines are seen more from the side, so that their arms read.
const KEEPS = { archer: [0.2, 25, 10], catapult: [0.2, 20, 40], mage: [0.2, 20, 0], ballista: [0.2, 20, 30], banner: [0.3, 15, 0], barracks: [0.2, 25, 0], alchemist: [0.2, 25, 15] };
const KEEP_SIZE = [256, 272, 288, 304, 304];

const page = `<script type="module">
import { loadModel, Skinner, rowOf, extentAt, posedPoint } from "/foes3.js";
import { ENEMY_ART, LOOT_ART, TOWER_ART } from "/art3.js";
import { Solids } from "/solids3.js";
import { pointsOf } from "/tower3.js";
const POSES = ${JSON.stringify(POSES)}, KEEPS = ${JSON.stringify(KEEPS)}, KEEP_SIZE = ${JSON.stringify(KEEP_SIZE)};
const RAD = Math.PI / 180, N = 1024;
window.keys = [...ENEMY_ART, ...LOOT_ART].map((a) => a.key);
window.families = TOWER_ART.map((t) => t.key);
window.towers = window.families.flatMap((f) => [0, 1, 2, 3, 4].map((l) => f + "-" + l));

// one canvas for every still
const c = document.createElement("canvas"); c.width = c.height = N;
const gl = c.getContext("webgl2", { antialias: true, preserveDrawingBuffer: true });
const flat = document.createElement("canvas"); flat.width = flat.height = N;
const g = flat.getContext("2d", { willReadFrequently: true });
let cells = null, world = null, solids = null;
const SCENE = "uniform vec3 uEye, uSun, uKey; float figureSun(vec3 w, vec3 n){ return 1.0; } vec3 sceneLight(vec3 col, vec3 base, vec3 w, vec3 n, float glow){ return col; }";
const norm = (v) => { const l = Math.hypot(...v); return v.map((x) => x / l); };
function grab() { g.clearRect(0, 0, N, N); g.drawImage(c, 0, 0); return g.getImageData(0, 0, N, N); }
function clear() { gl.viewport(0, 0, N, N); gl.clearColor(0, 0, 0, 0); gl.depthMask(true); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); }

// Draws a tower through a flat camera. Returns its pixels and where its
// origin and footing fall on them.
function keep(m, key) {
  const [fam, l] = key.split("-"), [u, yawD, aimD] = KEEPS[key] || KEEPS[fam] || [0.2, 25, 0];
  const yaw = yawD * RAD, aim = aimD * RAD, pitch = 0.36, row = rowOf(m, "idle", u);
  const [lo, hi] = extentAt(m, row);
  const rad = Math.max(Math.hypot(lo[0], lo[2]), Math.hypot(hi[0], hi[2]), Math.hypot(lo[0], hi[2]), Math.hypot(hi[0], lo[2]));
  const cp = Math.cos(pitch), sp = Math.sin(pitch);
  const top = hi[1] * cp + rad * sp + 0.25, bot = -rad * sp - 0.1, half = Math.max(rad, (top - bot) / 2) * 1.05, cy = (top + bot) / 2;
  // world to clip: x right, y up the screen, depth away from the eye
  const s = 1 / half, D = 1 / (rad * 4 + hi[1] * 2);
  const vp = new Float32Array([s, 0, 0, 0, 0, cp * s, -sp * D, 0, 0, -sp * s, -cp * D, 0, 0, -cy * s, 0, 1]);
  world ||= new Skinner(gl, true, SCENE);
  const sun = norm([-0.55, 0.8, 0.6]), light = [1.12, 1.0, 0.84], eye = [0, sp * 50, cp * 50];
  clear();
  world.evict(new Set([m]));
  world.place(m, { x: 0, y: 0, z: 0, s: 1, yaw, a: row, aim, tilt: 0 });
  world.draw(world.prog, (U) => {
    gl.uniformMatrix4fv(U.uVP, false, vp); gl.uniform3fv(U.uSun, sun); gl.uniform3fv(U.uKey, light); gl.uniform3fv(U.uEye, eye);
    gl.uniform3fv(U.uBack, norm([0.85, 0.45, -0.25])); gl.uniform3f(U.uAmb, 1, 1, 1);
  });
  const body = grab();
  // open flames, which the models leave to the game
  const fires = pointsOf(m, "fire");
  let img = body;
  if (fires.length) {
    solids ||= new Solids(gl);
    const cyw = Math.cos(yaw), syw = Math.sin(yaw);
    fires.forEach((f, i) => {
      const p = posedPoint(m, f.name, { a: row, b: row, w: 0, hit: 0 }, aim, 0);
      solids.stand("flame", p[0] * cyw + p[2] * syw, p[1] - 1 / 54, -p[0] * syw + p[2] * cyw, (5 * f.size) / 54, (16 * f.size) / 54, [1, 0.6, 0.2], { seed: i + 1, time: 0.4 + i, a: 0.95 });
    });
    gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    // read raw, since a 2D canvas would lose light that carries little alpha
    solids.draw({ vp, eye, sun, key: light, amb: [1, 1, 1] }, true);
    const px = new Uint8Array(N * N * 4);
    gl.readPixels(0, 0, N, N, gl.RGBA, gl.UNSIGNED_BYTE, px);
    img = new ImageData(new Uint8ClampedArray(body.data), N, N);
    const o = img.data;
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const i = ((N - 1 - y) * N + x) * 4, j = (y * N + x) * 4, a = Math.max(px[i], px[i + 1], px[i + 2], px[i + 3]) / 255;
      if (a <= 0) continue;
      const b = (o[j + 3] / 255) * (1 - a), t = a + b;
      for (let k = 0; k < 3; k++) o[j + k] = (px[i + k] + o[j + k] * b) / t;
      o[j + 3] = t * 255;
    }
  }
  // the footing is as wide as the model is about its ground line
  const ay = N / 2 + cy * s * (N / 2), unit = s * (N / 2);
  let f0 = N, f1 = 0;
  for (let y = Math.max(0, Math.floor(ay - unit * 0.3)); y < Math.min(N, ay + unit * 0.1); y += 2) for (let x = 0; x < N; x += 2) if (body.data[(y * N + x) * 4 + 3] > 128) { f0 = Math.min(f0, x); f1 = Math.max(f1, x); }
  const foot = Math.min(1.6, Math.max(0.7, (f1 - f0) / unit));
  return { img, body, size: KEEP_SIZE[+l] || 288, ax: N / 2, ay, bw: foot * unit };
}

window.still = async (key) => {
  const m = await loadModel(key);
  let K = null, size;
  if (window.towers.includes(key)) { K = keep(m, key); size = K.size; g.putImageData(K.img, 0, 0); }
  else {
    const [clip, u, yaw, px] = POSES[key] || ["idle", 0.25, 35, 224];
    size = px;
    const [lo, hi] = m.bounds, ext = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]);
    const s = 1.3 / ext, pitch = 0.26, cy = (lo[1] + hi[1]) / 2;
    clear();
    cells ||= new Skinner(gl);
    cells.evict(new Set([m]));
    cells.push(m, { cell: [0, 0, 1, 1], x: 0, y: -cy * s * Math.cos(pitch), s, depth: ext * 4, yaw: yaw * RAD, pitch, a: rowOf(m, clip, u) });
    cells.draw();
    grab();
  }
  const d = K ? K.img.data : g.getImageData(0, 0, N, N).data;
  let x0 = N, y0 = N, x1 = 0, y1 = 0;
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (d[(y * N + x) * 4 + 3] > 8) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  if (x1 < x0) throw new Error(key + " drew nothing");
  // the footing must lie inside the picture
  if (K) { x0 = Math.min(x0, Math.floor(K.ax)); x1 = Math.max(x1, Math.ceil(K.ax)); y1 = Math.max(y1, Math.min(N - 1, Math.ceil(K.ay))); }
  const w = x1 - x0 + 1, h = y1 - y0 + 1, pad = 4, k = (size - pad * 2) / Math.max(w, h);
  const o = document.createElement("canvas"); o.width = Math.ceil(w * k) + pad * 2; o.height = Math.ceil(h * k) + pad * 2;
  const q = o.getContext("2d"); q.imageSmoothingQuality = "high";
  // a dark warm rim, as on the battlefield
  const rim = document.createElement("canvas"); rim.width = o.width; rim.height = o.height;
  const r = rim.getContext("2d"); r.imageSmoothingQuality = "high";
  let src = flat;
  if (K && K.img !== K.body) { src = document.createElement("canvas"); src.width = src.height = N; src.getContext("2d").putImageData(K.body, 0, 0); }
  r.drawImage(src, x0, y0, w, h, pad, pad, w * k, h * k);
  r.globalCompositeOperation = "source-in"; r.fillStyle = "#21140f"; r.fillRect(0, 0, o.width, o.height);
  q.globalAlpha = 0.8;
  for (let i = 0; i < 12; i++) q.drawImage(rim, Math.cos(i * 0.5236) * 1.8, Math.sin(i * 0.5236) * 1.8);
  q.globalAlpha = 1;
  q.drawImage(flat, x0, y0, w, h, pad, pad, w * k, h * k);
  const url = o.toDataURL("image/png");
  if (!K) return { url };
  const r3 = (v) => Math.round(v * 1000) / 1000;
  return { url, anchor: [r3((pad + (K.ax - x0) * k) / o.width), r3((pad + (K.ay - y0) * k) / o.height), Math.round(Math.min(K.bw * k, w * k))] };
};
</script>`;

const TYPES = { ".js": "text/javascript", ".json": "application/json" };
const server = http.createServer((req, res) => {
  if (req.url === "/") { res.writeHead(200, { "content-type": "text/html" }); res.end(page); return; }
  const f = path.join(WEB, path.normalize(decodeURIComponent(req.url)));
  if (!f.startsWith(WEB) || !fs.existsSync(f)) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { "content-type": TYPES[path.extname(f)] || "application/octet-stream" });
  fs.createReadStream(f).pipe(res);
}).listen(0, "127.0.0.1");
await new Promise((r) => server.once("listening", r));
const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ["--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const tab = await browser.newPage();
tab.on("pageerror", (e) => { console.error(e.message); process.exit(1); });
await tab.goto(`http://127.0.0.1:${server.address().port}/`);
await tab.waitForFunction(() => window.still);
const { keys, families, towers } = await tab.evaluate(() => ({ keys: window.keys, families: window.families, towers: window.towers }));
const list = [...new Set((only.length ? only : keys).flatMap((n) => (n === "towers" ? towers : n === "all" ? [...keys, ...towers] : families.includes(n) ? towers.filter((t) => t.startsWith(n + "-")) : [n])))];
const notes = path.join(out, "anchors.json"), anchors = fs.existsSync(notes) ? JSON.parse(fs.readFileSync(notes, "utf8")) : {};
for (const key of list) {
  const { url, anchor } = await tab.evaluate((k) => window.still(k), key);
  fs.writeFileSync(path.join(out, `${key}.png`), Buffer.from(url.split(",")[1], "base64"));
  if (anchor) { anchors[key] = anchor; fs.writeFileSync(notes, JSON.stringify(anchors)); }
  console.log(key);
}
await browser.close();
server.close();
