// Live previews of the hero maps for Quick Play, drawn on a 2D canvas.
import { PAINTED_MAPS, TOWER_ART, ENEMY_ART, loadAtlas, loadImage, mapUrl } from "./art3.js";
import { drawTower2d } from "./rig3.js";

const PARADE = [0, 6, 1, 7, 3, 12, 4, 11];

// The parade is drawn from the same 3D models as the battle, on a small
// offscreen sheet. Until they arrive, or without WebGL, stills stand in.
let herd = null;
function loadHerd() {
  if (herd) return;
  herd = { ready: false };
  import("./foes3.js").then(async (F) => {
    const c = document.createElement("canvas");
    c.width = c.height = 1;
    const gl = c.getContext("webgl2", { antialias: true, premultipliedAlpha: true, preserveDrawingBuffer: true });
    if (!gl) return;
    const models = await Promise.all(PARADE.map((k) => F.loadModel(ENEMY_ART[k].key).then((m) => F.frameOf(m))));
    Object.assign(herd, { F, c, gl, skin: new F.Skinner(gl), models, ready: true });
    c.addEventListener("webglcontextlost", () => { herd.ready = false; });
  }).catch(() => {});
}

export class Previews {
  constructor() {
    this.maps = [];
    this.simKind = -1;
    this.still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  async load(map, layout) {
    if (this.maps[map]) return this.maps[map];
    const def = PAINTED_MAPS[map];
    loadHerd();
    const [atlas, img] = await Promise.all([loadAtlas(), loadImage(mapUrl(map, true))]);
    const k = 64 / def.scale;
    const lanes = (layout.lanes || [layout.path]).map((pts) => {
      let d = 0;
      const P = pts.map(([x, y], i, arr) => {
        if (i) d += Math.hypot(x - arr[i - 1][0], y - arr[i - 1][1]) * k;
        return { x: x * k, y: y * k, d };
      });
      P.len = d;
      return P;
    });
    const path = lanes[0], d = path.len;
    const plots = layout.plots.map((p) => ({ col: p.col, row: p.row, x: p.x * k, y: p.y * k }));
    this.maps[map] = { def, atlas, img, path, lanes, len: d, plots, yaw: 0, pitch: 0.8, dist: 18.5, t: 0, sims: [], draft: null, walkers: [] };
    return this.maps[map];
  }

  view(v, w, h) {
    const { core, top, bottom } = v.def;
    const total = core[1] + top + bottom;
    // tall views show more of the field and leave room to pan
    const fit = w / h > 1.3 ? Math.min(w / core[0], h / core[1]) : Math.min(w / 760, h / core[1]);
    const z = Math.max(w / core[0], h / total, fit) * (18.5 / v.dist) ** 0.8;
    const zoom = Math.max(z, w / core[0], h / total);
    const hw = w / 2 / zoom, hh = h / 2 / zoom;
    const drift = this.still || v.touched || v.draft || v.sims.length ? 0 : Math.sin(v.t * 0.15) * 0.6;
    const pan = Math.max(-1, Math.min(1, -v.yaw * 0.5 + drift));
    const cx = core[0] / 2 + pan * Math.max(0, core[0] / 2 - hw);
    const cy = Math.max(-top + hh, Math.min(core[1] + bottom - hh, 370 + (v.pitch - 0.8) * 400));
    return { zoom, cx, cy, X: (x) => (x - cx) * zoom + w / 2, Y: (y) => (y - cy) * zoom + h / 2 };
  }

  sprite(ctx, v, key, x, y, sc, flip = 1) {
    const s = v.atlas.sprites[key];
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(flip, 1);
    ctx.drawImage(v.atlas.image, s.x, s.y, s.w, s.h, -s.w * s.ax * sc, -s.h * s.ay * sc, s.w * sc, s.h * sc);
    ctx.restore();
  }

  at(P, d) {
    let i = 1;
    while (i < P.length - 1 && P[i].d < d) i++;
    const a = P[i - 1], b = P[i], t = Math.max(0, Math.min(1, (d - a.d) / (b.d - a.d || 1)));
    return { x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t, f: b.x >= a.x ? 1 : -1 };
  }

  draw(v, canvas) {
    const ctx = canvas.getContext("2d");
    const w = canvas.width, h = canvas.height;
    const c = this.view(v, w, h);
    const { core, top, bottom } = v.def;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(v.img, c.X(0), c.Y(-top), core[0] * c.zoom, (core[1] + top + bottom) * c.zoom);
    const sims = [...v.sims, v.draft].filter(Boolean);
    const S = v.atlas.sprites;
    for (const [x, y, r] of v.def.mills || []) {
      const m = S.sails, k = (r / m.w) * c.zoom;
      ctx.save(); ctx.translate(c.X(x), c.Y(y)); ctx.transform(0.82, -0.22, 0, 1, 0, 0); ctx.rotate(0.6 + v.t * 0.7);
      ctx.drawImage(v.atlas.image, m.x, m.y, m.w, m.h, (-m.w / 2) * k, (-m.h / 2) * k, m.w * k, m.h * k);
      ctx.restore();
    }
    if (sims.length) {
      for (const p of v.plots) this.sprite(ctx, v, "plot", c.X(p.x), c.Y(p.y), (64 / S.plot.bw) * c.zoom);
      for (const s of sims) {
        const p = this.plot(v, s.col, s.row);
        const r = (s.range / v.def.scale) * c.zoom, R = S["fx-range"];
        ctx.globalAlpha = 0.9;
        ctx.drawImage(v.atlas.image, R.x, R.y, R.w, R.h, c.X(p.x) - r, c.Y(p.y) - r, r * 2, r * 2);
        ctx.globalAlpha = 1;
      }
    }
    const items = sims.map((s) => ({ p: this.plot(v, s.col, s.row), s }));
    for (let i = 0; i < PARADE.length; i++) {
      const P = v.lanes[i % v.lanes.length];
      const d = (v.t * 60 + i * (P.len / PARADE.length)) % P.len;
      const p0 = this.at(P, Math.max(0, d - 12)), p1 = this.at(P, Math.min(P.len, d + 16));
      items.push({ p: this.at(P, d), i, d, len: P.len, yaw: Math.atan2(p1.x - p0.x, (p1.y - p0.y) / 0.72) });
    }
    const live = herd?.ready ? this.pose(items, c.zoom) : null;
    items.sort((a, b) => a.p.y - b.p.y);
    for (const it of items) {
      const X = c.X(it.p.x), Y = c.Y(it.p.y);
      ctx.fillStyle = "rgba(25,18,40,0.35)";
      if (it.s) {
        const art = TOWER_ART[it.s.kind], key = `${art.key}-1`;
        ctx.beginPath(); ctx.ellipse(X + 6 * c.zoom, Y + 3 * c.zoom, 40 * c.zoom, 22 * c.zoom, 0, 0, 7); ctx.fill();
        drawTower2d(ctx, v.atlas, it.s.kind, 1, X, Y, (art.levels[1].size / S[key].bw) * c.zoom);
      } else {
        const art = ENEMY_ART[PARADE[it.i]], key = art.key;
        const hh = art.h * c.zoom;
        ctx.globalAlpha = Math.max(0, Math.min(1, it.d / 50, (it.len - it.d) / 40));
        ctx.beginPath(); ctx.ellipse(X, Y, hh * 0.35, hh * 0.16, 0, 0, 7); ctx.fill();
        if (live) {
          const q = live[it.i];
          ctx.drawImage(herd.c, q.x, q.y, q.w, q.h, X + q.F.x0 * q.k, Y - q.F.y1 * q.k, q.F.w * q.k, q.F.h * q.k);
        } else this.sprite(ctx, v, key, X, Y, hh / S[key].h, it.p.f);
        ctx.globalAlpha = 1;
      }
    }
  }

  // Draws every walker into its own cell of the sheet.
  pose(items, zoom) {
    const { F, c, gl, skin, models } = herd, cells = [];
    let x = 0;
    for (const it of items) {
      if (it.s) continue;
      const m = models[it.i], art = ENEMY_ART[PARADE[it.i]], k = ((art.size || art.h) / m.height) * zoom;
      const B = F.boxOf(m, it.yaw, false), ss = Math.min(1.5, 160 / Math.max(B.w * k, B.h * k, 1));
      const w = Math.max(4, Math.ceil(B.w * k * ss)), h = Math.max(4, Math.ceil(B.h * k * ss));
      const walk = m.clips.walk, t = it.d / 60;
      const rate = walk.stride ? Math.min(1.7, Math.max(0.6, (60 * walk.dur) / (walk.stride * (k / zoom)))) : 1;
      const u = (t * rate) / walk.dur + it.i * 0.37;
      cells[it.i] = { m, F: B, k, x, y: 0, w, h, yaw: it.yaw, row: F.rowOf(m, "walk", u) };
      x += w + 2;
    }
    const W = x > 1024 ? 2048 : 1024, CH = 256;
    if (c.width !== W || c.height !== CH) { c.width = W; c.height = CH; }
    gl.viewport(0, 0, W, CH);
    gl.clearColor(0, 0, 0, 0); gl.depthMask(true); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    for (const q of cells) {
      const B = q.F, s = 2 / B.h, aspect = B.h / B.w;
      skin.push(q.m, { cell: [((q.x + q.w / 2) / W) * 2 - 1, 1 - ((q.h / 2) / CH) * 2, q.w / W, q.h / CH], s, aspect, x: -((B.x0 + B.x1) / 2) * s * aspect, y: -((B.y0 + B.y1) / 2) * s, depth: B.r * 1.5, yaw: q.yaw, pitch: F.PITCH, a: q.row });
    }
    skin.draw();
    return cells;
  }

  tick(dt) {
    for (const v of this.maps) if (v && !this.still) v.t += dt;
  }

  plot(v, col, row) { return v.plots.find((p) => p.col === col && p.row === row) || v.plots[0]; }

  hitTile(v, canvas, cx, cy) {
    const r = canvas.getBoundingClientRect();
    const c = this.view(v, r.width, r.height);
    const x = (cx - r.left - r.width / 2) / c.zoom + c.cx, y = (cy - r.top - r.height / 2) / c.zoom + c.cy;
    return this.nearest(v, x, y);
  }

  nearest(v, x, y) {
    const free = v.plots.filter((p) => !v.sims.some((s) => s.col === p.col && s.row === p.row));
    const best = (free.length ? free : v.plots).reduce((a, b) => (Math.hypot(a.x - x, a.y - y) < Math.hypot(b.x - x, b.y - y) ? a : b));
    return { col: best.col, row: best.row };
  }

  centerTile(v, canvas) {
    const r = canvas.getBoundingClientRect();
    return this.hitTile(v, canvas, r.left + r.width / 2, r.top + r.height / 2);
  }

  async setDraft(v, kind, col, row, range) {
    this.simKind = kind;
    if (!v.touched && !this.still) { v.yaw -= (Math.sin(v.t * 0.15) * 0.6) * 2; v.touched = true; }
    v.draft = { kind, col, row, range };
  }
  moveDraft(v, col, row, range) {
    if (v.draft) Object.assign(v.draft, { col, row, range });
  }
  commitDraft(v) {
    if (v.draft) { v.sims.push(v.draft); v.draft = null; }
  }
  clearSims(v) {
    this.simKind = -1;
    if (!v) return;
    v.sims = []; v.draft = null; v.touched = false; v.yaw = 0; v.pitch = 0.8; v.dist = 18.5;
  }
}
