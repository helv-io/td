// Renders one still of every creature from its 3D model, for the icons of
// the interface. Pack the results with
//   python3 tools/art/pack.py --repack OUT web/assets/v3/atlas.webp web/assets/v3/atlas.json
// usage: node tools/models/stills.mjs OUT [name ...]
// Dev-only tool: needs playwright and a Chromium (set CHROME to its path).
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const { chromium } = await import("playwright").catch(() => import("playwright-core"));
const WEB = path.join(path.dirname(fileURLToPath(import.meta.url)), "../../web");
const [out, ...only] = process.argv.slice(2);
if (!out) { console.error("usage: node tools/models/stills.mjs OUT [name ...]"); process.exit(1); }
fs.mkdirSync(out, { recursive: true });

// clip, moment, heading in degrees, size in pixels
const POSES = {
  dragon: ["idle", 0.2, 30, 384], wyvern: ["walk", 0.1, 55, 256], bat: ["walk", 0.1, 30, 192], warg: ["idle", 0.2, 60, 224],
  ram: ["idle", 0, 55, 256], caravan: ["idle", 0, 55, 224], troll: ["idle", 0.2, 35, 256],
};

const page = `<script type="module">
import { loadModel, Skinner, rowOf } from "/foes3.js";
import { ENEMY_ART, LOOT_ART } from "/art3.js";
const POSES = ${JSON.stringify(POSES)};
window.keys = [...ENEMY_ART, ...LOOT_ART].map((a) => a.key);
window.still = async (key) => {
  const [clip, u, yaw, size] = POSES[key] || ["idle", 0.25, 35, 224];
  const m = await loadModel(key), N = 1024;
  const c = document.createElement("canvas"); c.width = c.height = N;
  const gl = c.getContext("webgl2", { antialias: true, preserveDrawingBuffer: true });
  const [lo, hi] = m.bounds, ext = Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]);
  const s = 1.3 / ext, pitch = 0.26, cy = (lo[1] + hi[1]) / 2;
  gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  const sk = new Skinner(gl);
  sk.push(m, { cell: [0, 0, 1, 1], x: 0, y: -cy * s * Math.cos(pitch), s, depth: ext * 4, yaw: yaw * Math.PI / 180, pitch, a: rowOf(m, clip, u) });
  sk.draw();
  const flat = document.createElement("canvas"); flat.width = flat.height = N;
  const g = flat.getContext("2d"); g.drawImage(c, 0, 0);
  const d = g.getImageData(0, 0, N, N).data;
  let x0 = N, y0 = N, x1 = 0, y1 = 0;
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (d[(y * N + x) * 4 + 3] > 8) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  const w = x1 - x0 + 1, h = y1 - y0 + 1, pad = 4, k = (size - pad * 2) / Math.max(w, h);
  const o = document.createElement("canvas"); o.width = Math.ceil(w * k) + pad * 2; o.height = Math.ceil(h * k) + pad * 2;
  const q = o.getContext("2d"); q.imageSmoothingQuality = "high";
  // a dark warm rim, as on the battlefield
  const rim = document.createElement("canvas"); rim.width = o.width; rim.height = o.height;
  const r = rim.getContext("2d"); r.imageSmoothingQuality = "high";
  r.drawImage(flat, x0, y0, w, h, pad, pad, w * k, h * k);
  r.globalCompositeOperation = "source-in"; r.fillStyle = "#21140f"; r.fillRect(0, 0, o.width, o.height);
  q.globalAlpha = 0.8;
  for (let i = 0; i < 12; i++) q.drawImage(rim, Math.cos(i * 0.5236) * 1.8, Math.sin(i * 0.5236) * 1.8);
  q.globalAlpha = 1;
  q.drawImage(flat, x0, y0, w, h, pad, pad, w * k, h * k);
  gl.getExtension("WEBGL_lose_context")?.loseContext();
  return o.toDataURL("image/png");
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
for (const key of only.length ? only : await tab.evaluate(() => window.keys)) {
  const url = await tab.evaluate((k) => window.still(k), key);
  fs.writeFileSync(path.join(out, `${key}.png`), Buffer.from(url.split(",")[1], "base64"));
  console.log(key);
}
await browser.close();
server.close();
