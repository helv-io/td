// Renders stills of the 3D battlefields: those the Quick Play cards show
// before their land is built (web/assets/v3/previews/) and those of the
// campaign stages (web/assets/v3/realm/stages/). Rerun after the scenery
// packs or the renderer change.
// usage: node tools/models/mapstills.mjs [cards | stages] [out_dir]
// Dev-only tool: needs web/td.wasm, playwright and a Chromium (set CHROME to
// its path). PLAYWRIGHT may name a folder whose node_modules holds playwright.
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
const only = process.argv[2], out = process.argv[3];
if (only && only !== "cards" && only !== "stages") { console.error("usage: node tools/models/mapstills.mjs [cards | stages] [out_dir]"); process.exit(1); }
const SETS = { cards: ["assets/v3/previews", 800, 450], stages: ["assets/v3/realm/stages", 640, 360] };

const page = `<!doctype html><body><script type="module">
import { Previews } from "/preview3.js";
import { newWorld, readWorld, questId } from "/wire3.js";
import { STAGES } from "/campdefs.js";
import { PAINTED_MAPS } from "/art3.js";
const { instance } = await WebAssembly.instantiate(await (await fetch("/td.wasm")).arrayBuffer(), {});
const w = instance.exports; w.__wasm_call_ctors?.();
const P = new Previews();
P.warm = () => {};
window.count = (set) => (set === "stages" ? STAGES.length : Object.keys(PAINTED_MAPS).length);
window.still = async (set, i, W, H) => {
  const h = w.td_create(set === "stages" ? questId(i) : i, 1, 1); w.td_tick(h, 0);
  const len = w.td_world_len(h), ptr = w.blood_alloc(len, 16) >>> 0, n = w.td_world_copy(h, ptr, len);
  const { map, layout } = readWorld(new Uint8Array(w.memory.buffer, ptr, n).slice(), newWorld());
  w.blood_free(ptr, len); w.td_destroy(h);
  const at = PAINTED_MAPS[map] ? map : 0;
  P.maps = [];
  const v = await P.load(at, layout);
  const c = await P.renderStill(at, W, H, layout.gen ? 1.08 : 1);
  return { id: set === "stages" ? STAGES[i].key : v.def.id, url: c.toDataURL("image/webp", 0.8) };
};
window.ready = true;
</script>`;
const TYPES = { ".js": "text/javascript", ".json": "application/json", ".wasm": "application/wasm", ".webp": "image/webp", ".png": "image/png" };
const server = http.createServer((req, res) => {
  const u = decodeURIComponent(new URL(req.url, "http://x").pathname);
  if (u === "/") { res.writeHead(200, { "content-type": "text/html" }); res.end(page); return; }
  const f = path.join(WEB, u);
  if (!f.startsWith(WEB)) { res.writeHead(404); res.end(); return; }
  fs.readFile(f, (err, buf) => {
    if (err) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { "content-type": TYPES[path.extname(f)] || "application/octet-stream" }); res.end(buf);
  });
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ["--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
try {
  const p = await b.newPage();
  p.on("pageerror", (e) => console.log("PAGEERR", e.stack));
  p.on("console", (m) => { if ((m.type() === "error" || m.type() === "warning") && !/404|GL Driver/.test(m.text())) console.log("CONSOLE", m.text().slice(0, 600)); });
  await p.goto(`http://127.0.0.1:${server.address().port}/?hq`);
  await p.waitForFunction(() => window.ready, null, { timeout: 60000 });
  for (const [set, [dir, W, H]] of Object.entries(SETS)) {
    if (only && only !== set) continue;
    const to = path.resolve(out || path.join(WEB, dir));
    fs.mkdirSync(to, { recursive: true });
    const n = await p.evaluate((set) => window.count(set), set);
    for (let i = 0; i < n; i++) {
      const { id, url } = await p.evaluate((a) => window.still(...a), [set, i, W, H]);
      const buf = Buffer.from(url.split(",")[1], "base64");
      fs.writeFileSync(path.join(to, `${id}.webp`), buf);
      console.log(set, id, `${(buf.length / 1024) | 0}K`);
    }
  }
} finally { await b.close(); server.close(); }
