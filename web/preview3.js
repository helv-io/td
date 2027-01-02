// Live previews of the hero maps for Quick Play. Each card shows a still of
// the 3D map at once; the lands themselves are built one at a time behind
// it and drawn by scout3.js on a single shared WebGL context. The scout view
// is the same land, live, to turn about and try towers on.
import { PAINTED_MAPS, loadImage, towerIconUrl } from "./art3.js";
import { teachDrag, stopLesson, LIFT } from "./hands3.js";
import { track, cardCam, cover, ScoutCam, scoutHome, pickPlot, nearestPlot, orbitBy, wheelBy, pairOf, dragGround, zoomToward, qualityFor, pixelRatio, wrap, viewKey } from "./mapview3.js";

export const stillUrl = (map) => `/assets/v3/previews/${PAINTED_MAPS[map].id}.webp`;
const capture = (el, id) => { try { el.setPointerCapture(id); } catch { /* synthetic events have no active pointer */ } };
const stored = (k) => { try { return localStorage.getItem(k); } catch { return null; } };
const SLOP = 10;
const BARE = ["#4f6a32", "#7a5a34", "#8d9bb5"];

export class Previews {
  constructor() {
    this.maps = [];
    this.simKind = -1;
    const calm = matchMedia("(prefers-reduced-motion: reduce)");
    this.still = calm.matches;
    calm.addEventListener?.("change", () => { this.still = calm.matches; if (this.gl) this.gl.reduced = this.still; this.dirty = true; });
    this.query = new URLSearchParams(location.search);
    this.gl = null; this.glLoad = null; this.flat = !window.WebGL2RenderingContext;
    this.queue = Promise.resolve();
    this.clock = 0; this.dt = 0; this.seen = 0;
    this.ui = { armed: false, hover: null, focus: null, lifted: null };
    this.hooks = {};
  }

  get quality() { return qualityFor(stored("td.quality"), matchMedia("(pointer: coarse)").matches, this.query.has("hq")); }

  async load(map, layout) {
    if (this.maps[map]) return this.maps[map];
    const def = PAINTED_MAPS[map], k = 64 / def.scale;
    // without its still a card waits on bare ground for the land itself
    const img = await loadImage(stillUrl(map)).catch(() => null);
    if (this.maps[map]) return this.maps[map];
    const lanes = (layout.lanes || [layout.path]).map((pts) => track(pts, k));
    const plots = layout.plots.map((p, i) => ({ i, col: p.col, row: p.row, x: p.x * k, y: p.y * k, used: false }));
    const v = { map, def, layout, img, path: lanes[0], lanes, sky: track(layout.sky || [], k), len: lanes[0].len, plots, t: 0, sims: [], draft: null, walkers: [], cam: new ScoutCam(), land: null, shot: null, due: 0, shown: 0 };
    v.plot = (col, row) => this.plot(v, col, row);
    this.maps[map] = v;
    this.warm(v);
    return v;
  }

  // ---------- the shared renderer ----------
  renderer() {
    if (this.flat) return Promise.resolve(null);
    if (this.gl && this.gl.quality !== this.quality) this.release();
    return (this.glLoad ||= import("./scout3.js").then(({ Scout }) => {
      const gl = (this.gl = new Scout(this.quality, this.still));
      gl.onLost = () => { if (this.gl === gl) { this.forget(); this.flat = true; this.paintUi(); } };
      gl.onModel = () => { this.dirty = true; for (const v of this.maps) if (v) v.due = 0; };
      return gl;
    }).catch((err) => { console.warn("preview", err); this.flat = true; this.paintUi(); return null; }));
  }
  forget() {
    this.gl = this.glLoad = null; this.queue = Promise.resolve();
    for (const v of this.maps) if (v) { v.land = null; v.building = null; v.later = true; }
  }
  // Gives the GPU back, as when a battle begins. The cards keep their stills.
  release() {
    const gl = this.gl;
    this.forget();
    gl?.dispose();
  }
  // Builds one land after another.
  build(v, full) {
    if (v.land && (v.land.full || !full)) return Promise.resolve(v.land);
    if (v.building && (v.building.full || !full)) return v.building.p;
    const job = { full };
    const run = async () => {
      const gl = await this.renderer();
      if (!gl) return null;
      // a card no longer looked at can wait
      if (!full && performance.now() - this.seen > 4000) { v.later = true; return null; }
      const L = await gl.build(v, full);
      if (this.gl !== gl) return null;
      v.land = L; v.due = 0; this.dirty = true;
      if (!gl.mustered) { gl.mustered = true; gl.muster(); }
      return L;
    };
    // the scout view goes ahead of waiting cards
    job.p = (full ? (this.urgent = (this.urgent || Promise.resolve()).then(run)) : (this.queue = this.queue.then(() => this.urgent).then(run)))
      .catch((err) => { if (err?.message !== "lost") console.warn("preview", v.map, err); return null; })
      .finally(() => { if (v.building === job) v.building = null; });
    if (full) this.urgent = job.p;
    v.building = job;
    return job.p;
  }
  warm(v) {
    if (this.flat) return;
    this.seen = performance.now();
    // let the menu settle first; the chosen map leads
    clearTimeout(this.warmT);
    this.warmT = setTimeout(() => {
      const order = this.maps.filter(Boolean).sort((a, b) => (b.chosen ? 1 : 0) - (a.chosen ? 1 : 0) || (a.locked ? 1 : 0) - (b.locked ? 1 : 0) || a.map - b.map);
      for (const m of order) if (this.lives(m)) this.build(m, false);
    }, 450);
    if (!this.watch) {
      // once the menus have been away a while, let the lands go
      this.watch = setInterval(() => {
        if (!this.gl || performance.now() - this.seen < 6000) return;
        const battle = document.getElementById("view");
        if ((battle && !battle.hidden) || performance.now() - this.seen > 90000) this.release();
      }, 3000);
    }
  }
  // Which cards come alive. On low quality, and for locked maps, the still serves.
  lives(v) { return !v.img || (!v.locked && (this.quality !== "low" || !!v.chosen) && !this.query.has("stills")); }

  tick(dt) { this.dt = dt; this.clock += dt; for (const v of this.maps) if (v && !this.still) v.t += dt; }

  draw(v, canvas) {
    this.seen = performance.now();
    if (canvas === this.canvas || canvas.id === "map-max-canvas") this.drawScout(v, canvas);
    else this.drawCard(v, canvas);
  }

  backdrop(ctx, v, w, h) {
    const im = v.img;
    if (im) { ctx.drawImage(im, ...cover(im.width, im.height, w, h), 0, 0, w, h); return; }
    ctx.fillStyle = BARE[v.map] || BARE[0];
    ctx.fillRect(0, 0, w, h);
  }

  drawCard(v, canvas) {
    const w = canvas.width, h = canvas.height, ctx = canvas.getContext("2d");
    const card = canvas.closest?.(".quick-card");
    const chosen = !!card?.classList.contains("on"), locked = !!card?.classList.contains("quick-locked");
    if (chosen !== v.chosen || locked !== v.locked || canvas._v !== v || v.later) { v.chosen = chosen; v.locked = locked; if (canvas._v !== v || chosen || v.later) this.warm(v); v.later = false; }
    const fresh = canvas._v !== v || canvas._w !== w || canvas._h !== h;
    canvas._v = v; canvas._w = w; canvas._h = h;
    let redraw = fresh;
    const gl = this.gl;
    if (v.land && gl && !gl.lost && this.lives(v)) {
      // one card a frame at most, each at an easy rate
      const every = this.still ? Infinity : chosen ? 1 / 20 : 1 / 10;
      if ((!v.shot || (!this.still && this.clock - v.due > every) || (this.still && v.due === 0)) && this.drewAt !== this.clock) {
        this.drewAt = this.clock;
        const src = gl.drawCard(v.land, this.still ? 0 : Math.min(0.2, v.shot ? this.clock - v.due : 0));
        if (!v.shot) { v.shot = document.createElement("canvas"); v.shot.width = src.width; v.shot.height = src.height; v.shown = this.clock; }
        v.shot.getContext("2d").drawImage(src, 0, 0);
        v.due = this.clock || 1e-3;
        redraw = true;
      }
    }
    const fade = !v.shot ? 0 : this.still ? 1 : Math.min(1, (this.clock - v.shown) / 0.5);
    if (fade > 0 && fade < 1) redraw = true;
    if (!redraw && canvas._fade === fade) return;
    canvas._fade = fade;
    if (fade < 1) this.backdrop(ctx, v, w, h);
    if (v.shot) {
      ctx.globalAlpha = fade;
      ctx.drawImage(v.shot, ...cover(v.shot.width, v.shot.height, w, h), 0, 0, w, h);
      ctx.globalAlpha = 1;
    }
  }

  // ---------- scout view ----------
  frame(v, canvas, snap = false) {
    const W = canvas.clientWidth || innerWidth, H = canvas.clientHeight || innerHeight, cam = v.cam;
    if (cam.W === W && cam.H === H && cam.framed && !snap) return;
    const home = snap || !cam.framed || !cam.away;
    cam.resize(W, H); cam.framed = true;
    const { x, z, ...rest } = scoutHome(W, H, v.path[0]?.x ?? 0);
    if (home) cam.setHome(x, z, rest); else cam.home = { ...cam.home, x, z, ...rest };
    this.dirty = true;
  }

  drawScout(v, canvas) {
    const ctx = canvas.getContext("2d"), w = canvas.width, h = canvas.height, gl = this.gl;
    if (this.open !== v) this.enter(v, canvas);
    this.frame(v, canvas);
    if (!v.land?.full || !gl || gl.lost) {
      if (canvas._shown !== v || canvas._w !== w || canvas._h !== h) {
        canvas._shown = v; canvas._w = w; canvas._h = h;
        if (v.shot) ctx.drawImage(v.shot, ...cover(v.shot.width, v.shot.height, w, h), 0, 0, w, h); else this.backdrop(ctx, v, w, h);
      }
      return;
    }
    canvas._shown = null;
    if (gl.stage !== v.land) { gl.open(v.land, v.cam); this.dirty = true; this.paintUi(); }
    const cam = v.cam, dt = this.dt;
    cam.step(dt, this.still);
    const away = cam.away;
    if (this.resetBtn && this.resetBtn.hidden === away) this.resetBtn.hidden = !away;
    // with motion reduced, only a change is drawn
    const pose = `${cam.now.x},${cam.now.z},${cam.now.yaw},${cam.now.pitch},${cam.now.zoom},${w},${h}`;
    if (this.still && !this.dirty && !gl.dirty && pose === this.pose) return;
    this.dirty = gl.dirty = false; this.pose = pose;
    const k = pixelRatio(gl.quality, devicePixelRatio, cam.W, cam.H) * (gl.ease || 1);
    gl.dpr = k;
    this.ui.armed = this.simKind >= 0 || !!this.carry;
    const src = gl.drawScout(v, Math.round(cam.W * k), Math.round(cam.H * k), dt, this.ui);
    ctx.drawImage(src, 0, 0, w, h);
    this.govern(gl);
  }
  // Eases the resolution when frames run long.
  govern(gl) {
    const now = performance.now(), gap = now - (this.lastAt || now);
    this.lastAt = now;
    if (this.still || this.query.has("hq") || gap > 500) return;
    gl.slow = (gl.slow || 0) * 0.95 + (gap > 40 ? 0.05 : 0);
    if (gl.slow > 0.7 && (gl.ease || 1) > 0.6) { gl.ease = (gl.ease || 1) * 0.85; gl.slow = 0; }
  }

  enter(v, canvas) {
    this.open = v; this.canvas = canvas; this.failed = null;
    this.frame(v, canvas, true);
    this.carry = null; this.ui.hover = this.ui.focus = this.ui.lifted = null;
    canvas._shown = null;
    if (this.hint) { clearTimeout(this.sayT); this.saying = false; this.hint.textContent = this.hintText; }
    if (!this.flat) {
      this.build(v, true).then((L) => {
        if (!L && this.open === v && !v.land?.full) this.failed = v;
        this.paintUi();
      });
    }
    this.paintUi();
  }
  leave() {
    stopLesson();
    this.open = null; this.carry = null;
    this.ui.hover = this.ui.focus = this.ui.lifted = null;
    if (this.gl) {
      this.gl.clearStage();
      // the full land is heavy; the card's still stands in until it is rebuilt
      for (const v of this.maps) if (v?.land?.full) { this.gl.drop(v.land); v.land = null; v.later = true; }
    }
  }

  plot(v, col, row) { return v.plots.find((p) => p.col === col && p.row === row) || v.plots[0]; }
  ground(v) { return v.land ? v.land.land.walk : () => 0; }
  local(canvas, cx, cy) { const r = canvas.getBoundingClientRect(); return [cx - r.left, cy - r.top]; }
  // What lies under a client pixel: { plot, tower }.
  pickAt(v, canvas, cx, cy, reach = 56, skip = null) {
    const [x, y] = this.local(canvas, cx, cy);
    const towers = v.sims.filter((s) => s !== skip).map((s) => ({ plot: this.plot(v, s.col, s.row), half: s.half, top: s.top, sim: s }));
    return pickPlot(v.cam, x, y, this.ground(v), v.plots, towers, reach);
  }
  hitTile(v, canvas, cx, cy) {
    const [x, y] = this.local(canvas, cx, cy), g = v.cam.onGround(x, y, this.ground(v));
    return this.nearest(v, g.x, g.z);
  }
  nearest(v, x, y) {
    const best = nearestPlot(v.plots, x, y, (p) => v.sims.some((s) => s.col === p.col && s.row === p.row)) || nearestPlot(v.plots, x, y);
    return { col: best.col, row: best.row };
  }
  centerTile(v, canvas) {
    const r = canvas.getBoundingClientRect();
    return this.hitTile(v, canvas, r.left + r.width / 2, r.top + r.height / 2);
  }
  // Where a plot shows, in client pixels.
  screenOf(v, col, row, up = 0) {
    const p = this.plot(v, col, row), r = this.canvas.getBoundingClientRect(), q = v.cam.project(p.x, this.ground(v)(p.x, p.y) + up, p.y);
    return { x: q[0] + r.left, y: q[1] + r.top };
  }

  // Sets a test tower down at once, in place of any already there.
  place(v, kind, col, row, range = this.rangeOf(kind)) {
    v.sims = v.sims.filter((s) => s.col !== col || s.row !== row);
    const s = { kind, col, row, range };
    v.sims.push(s);
    this.ui.focus = s; this.dirty = true;
    this.gl?.wantTower(kind);
    this.hooks.placed?.();
    this.paintUi();
    return s;
  }
  remove(v, s) {
    v.sims = v.sims.filter((o) => o !== s);
    if (this.ui.focus === s) this.ui.focus = null;
    this.dirty = true; this.paintUi();
  }
  clearSims(v, keepView = false) {
    this.simKind = -1;
    this.carry = null; this.ui.focus = this.ui.lifted = this.ui.hover = null;
    this.dirty = true;
    if (v) {
      v.sims = []; v.draft = null;
      if (!keepView) { v.cam.reset(true); if (this.open === v) this.leave(); }
    }
    this.paintUi();
  }

  // ---------- hands on the scout view ----------
  // hooks: { sfx(name), range(kind), placed() }
  bind(root, hooks) {
    this.root = root; this.hooks = hooks;
    const c = (this.canvas = root.querySelector("canvas")), bar = root.querySelector("#sim-toggles");
    this.bar = bar;
    const btn = (this.resetBtn = document.createElement("button"));
    btn.type = "button"; btn.id = "btn-scout-reset"; btn.className = "btn btn-round iconbtn scout-reset"; btn.hidden = true;
    btn.setAttribute("aria-label", "Reset view"); btn.dataset.hint = "Reset view";
    btn.innerHTML = `<span class="btn-frame"><img class="btn-icon" src="/ui/v3/view/reset.webp" alt="" draggable="false"></span>`;
    btn.onclick = () => { this.sfx("click"); this.open?.cam.reset(this.still); };
    const close = root.querySelector("#btn-max-close");
    if (close) close.before(btn); else root.append(btn);
    const wait = (this.waitEl = document.createElement("div"));
    wait.className = "scout-wait"; wait.setAttribute("role", "status"); wait.hidden = true; wait.innerHTML = "<i></i><span>Scouting the land</span>";
    root.append(wait);
    this.hint = root.querySelector("#range-hint");
    this.hintText = matchMedia("(pointer: coarse)").matches ? "Drag a tower onto the field to see its reach" : "Drag or pick a tower to see its reach";
    if (this.hint) this.hint.textContent = this.hintText;
    c.setAttribute("aria-label", "Map preview. Drag to turn, scroll or pinch to zoom.");
    c.setAttribute("role", "img");
    this.bindView(c);
    for (const b of bar.querySelectorAll("[data-sim]")) this.bindTool(b);
    const clear = root.querySelector("#btn-sim-clear");
    if (clear) clear.onclick = () => { this.sfx("back"); this.clearSims(this.open, true); };
    window.addEventListener("keydown", (ev) => this.key(ev), true);
  }
  sfx(n) { this.hooks.sfx?.(n); }
  rangeOf(kind) { return this.hooks.range?.(kind) ?? 140; }
  get live() { return !!this.open?.land?.full && !!this.gl && !this.gl.lost; }

  paintUi() {
    if (!this.root) return;
    const v = this.open, kind = this.carry ? this.carry.kind : this.simKind;
    for (const b of this.bar.querySelectorAll("[data-sim]")) {
      const on = +b.dataset.sim === kind;
      b.classList.toggle("active", on); b.setAttribute("aria-pressed", on);
    }
    const clear = this.root.querySelector("#btn-sim-clear");
    if (clear) clear.hidden = !v?.sims.length;
    const flat = this.flat || (!!v && this.failed === v);
    this.waitEl.hidden = !v || this.live || flat;
    this.root.classList.toggle("scout-flat", flat);
    if (!this.live) this.resetBtn.hidden = true;
    this.canvas.classList.toggle("aiming", this.simKind >= 0);
  }
  say(text) {
    if (!this.hint) return;
    clearTimeout(this.sayT);
    if (!text) { if (this.saying) this.hint.hidden = true; this.saying = false; return; }
    this.saying = true; this.hint.textContent = text; this.hint.hidden = false;
    this.sayT = setTimeout(() => this.say(""), 3200);
  }

  // Picks a tower up to be placed with a click, or puts it away again.
  arm(kind, how = "pick") {
    const v = this.open;
    if (!v || !this.live) return;
    if (how === "keys") {
      // from the keyboard there is no pointer to aim: set it down mid view
      const t = this.centerTile(v, this.canvas);
      this.place(v, kind, t.col, t.row); this.sfx("build");
      return;
    }
    if (how === "touch") {
      // a tap teaches the drag
      this.disarm();
      this.gl.wantTower(kind);
      const t = this.centerTile(v, this.canvas), btn = this.bar.querySelector(`[data-sim="${kind}"]`);
      this.sfx("click");
      this.say("Drag a tower onto a plot");
      teachDrag(btn, this.screenOf(v, t.col, t.row), (x, y) => { if (this.open === v && !this.carry) this.aim(kind, x, y ?? 0, false); }, towerIconUrl(kind));
      return;
    }
    stopLesson();
    v.draft = null; this.dirty = true;
    if (this.simKind === kind) { this.disarm(); this.sfx("back"); return; }
    this.simKind = kind;
    this.gl.wantTower(kind);
    this.sfx("select");
    if (this.hint && !this.hint.hidden) this.hint.hidden = true;
    this.paintUi();
  }
  disarm() {
    const v = this.open, was = this.simKind >= 0 || !!this.carry;
    this.simKind = -1; this.carry = null; this.ui.lifted = null;
    if (v) v.draft = null;
    this.dirty = true; this.say(""); this.paintUi();
    return was;
  }

  // Shows the tower in hand under a client pixel.
  aim(kind, cx, cy, loose) {
    const v = this.open;
    if (!v) return null;
    if (cx == null) { if (v.draft) { v.draft = null; this.dirty = true; } return null; }
    const skip = this.carry?.sim || null;
    const hit = this.pickAt(v, this.canvas, cx, cy, loose ? 90 : 60, skip);
    let p = hit.plot;
    if (skip && hit.tower) p = null;
    const range = this.rangeOf(kind);
    if (p) v.draft = { kind, col: p.col, row: p.row, range, valid: true };
    else if (loose) v.draft = { kind, col: -1, row: -1, x: hit.x, y: hit.y, range, valid: false };
    else v.draft = null;
    this.dirty = true;
    return p;
  }

  onField(x, y) {
    const el = document.elementFromPoint(x, y);
    return el === this.canvas || (!!el && el === this.hint);
  }

  bindTool(btn) {
    const kind = +btn.dataset.sim;
    let g = null, swallow = false, type = "mouse";
    btn.classList.add("scout-tool");
    const at = (ev) => {
      const lift = g.touch ? LIFT * Math.min(1, Math.hypot(ev.clientX - g.x, ev.clientY - g.y) / 90) : 0;
      return { x: ev.clientX, y: Math.max(6, ev.clientY - lift), off: !this.onField(ev.clientX, ev.clientY) };
    };
    btn.addEventListener("pointerenter", () => { if (this.live) this.gl.wantTower(kind); });
    btn.addEventListener("pointerdown", (ev) => {
      type = ev.pointerType;
      if (ev.button !== 0 || g) return;
      capture(btn, ev.pointerId);
      swallow = false;
      if (this.live) this.gl.wantTower(kind);
      g = { id: ev.pointerId, x: ev.clientX, y: ev.clientY, touch: ev.pointerType !== "mouse", live: false };
    });
    btn.addEventListener("pointermove", (ev) => {
      if (!g || ev.pointerId !== g.id) return;
      if (!g.live) {
        if (Math.hypot(ev.clientX - g.x, ev.clientY - g.y) < SLOP) return;
        swallow = true;
        if (!this.live) { g = null; return; }
        stopLesson();
        g.live = true; g.job = this.carry = { kind };
        this.simKind = -1; this.say("");
        if (this.hint) this.hint.hidden = true;
        btn.classList.add("held"); this.sfx("select"); this.paintUi();
      }
      if (this.carry !== g.job) return;
      const p = at(ev);
      this.aim(kind, p.off ? null : p.x, p.y, true);
    });
    const end = (ev) => {
      if (!g || ev.pointerId !== g.id) return;
      const was = g, p = at(ev);
      g = null; btn.classList.remove("held");
      if (!was.live) return;
      setTimeout(() => { swallow = false; }, 0);
      if (this.carry !== was.job) return;
      const v = this.open, plot = ev.type === "pointerup" && !p.off ? this.aim(kind, p.x, p.y, true) : null;
      this.disarm();
      if (plot) { this.place(v, kind, plot.col, plot.row); this.sfx("build"); } else this.sfx("back");
    };
    btn.addEventListener("pointerup", end);
    btn.addEventListener("pointercancel", end);
    btn.addEventListener("lostpointercapture", (ev) => { if (g && g.id === ev.pointerId) end({ type: "pointercancel", pointerId: ev.pointerId, clientX: -99, clientY: -99 }); });
    btn.addEventListener("click", (ev) => {
      ev.stopImmediatePropagation();
      if (swallow) { swallow = false; return; }
      this.arm(kind, ev.detail === 0 ? "keys" : type === "mouse" ? "pick" : "touch");
    }, true);
  }

  tap(cx, cy, type) {
    const v = this.open;
    if (!this.live) return;
    const hit = this.pickAt(v, this.canvas, cx, cy, type === "mouse" ? 56 : 70);
    const s = hit.tower?.sim;
    stopLesson();
    if (this.simKind >= 0) {
      if (!hit.plot) return;
      this.place(v, this.simKind, hit.plot.col, hit.plot.row); this.sfx("build");
      v.draft = null;
      return;
    }
    if (s) {
      this.ui.focus = s; this.sfx("select");
      this.say(type === "mouse" ? "Drag to move it, right click to remove" : "Drag to move it, or drag it off the field to remove");
    }
    this.dirty = true;
  }

  bindView(c) {
    const pts = new Map();
    let down = null, moved = false, multi = false, two = null, mode = "", grab = null, fling = { x: 0, z: 0, yaw: 0, t: 0 };
    const on = (type, fn, o) => c.addEventListener(type, fn, o);
    const pair = () => pairOf(...pts.values());
    const drop = () => { if (grab?.lifted) this.disarm(); grab = null; };

    on("pointerdown", (ev) => {
      const v = this.open;
      if (!v || !this.live) return;
      capture(c, ev.pointerId);
      pts.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
      const cam = v.cam;
      if (pts.size === 1) {
        moved = multi = false;
        down = { x: ev.clientX, y: ev.clientY, button: ev.button, type: ev.pointerType };
        mode = ev.button === 1 || ev.button === 2 || ev.shiftKey || ev.ctrlKey ? "pan" : "orbit";
        if (ev.button === 1) ev.preventDefault();
        const hit = mode === "orbit" ? this.pickAt(v, c, ev.clientX, ev.clientY, 0) : null;
        grab = hit?.tower ? { sim: hit.tower.sim, lifted: false } : null;
      } else { multi = moved = true; drop(); two = pair(); }
      cam.held = true; cam.stop(); Object.assign(cam.goal, cam.now);
      fling = { x: 0, z: 0, yaw: 0, t: performance.now() };
    });
    on("pointermove", (ev) => {
      const v = this.open, p = pts.get(ev.pointerId);
      if (!v || !this.live) return;
      const cam = v.cam;
      if (!p) {
        if (ev.pointerType !== "mouse" || this.carry) return;
        if (this.simKind >= 0) { this.aim(this.simKind, ev.clientX, ev.clientY, false); this.ui.hover = null; }
        else {
          const hit = this.pickAt(v, c, ev.clientX, ev.clientY);
          const hov = hit.tower ? null : hit.plot;
          if (hov !== this.ui.hover) { this.ui.hover = hov; this.dirty = true; }
          if (hit.tower && this.ui.focus !== hit.tower.sim) { this.ui.focus = hit.tower.sim; this.dirty = true; }
          c.classList.toggle("over", !!hit.tower);
        }
        return;
      }
      const px = p.x, py = p.y, now = performance.now(), dt = Math.max(0.008, (now - fling.t) / 1000);
      if (pts.size === 1) {
        if (!moved && Math.hypot(ev.clientX - down.x, ev.clientY - down.y) < (down.type === "mouse" ? 5 : SLOP)) return;
        if (!moved) {
          moved = true;
          if (grab) { grab.lifted = true; grab.job = this.carry = { kind: grab.sim.kind, sim: grab.sim }; this.ui.lifted = grab.sim; this.simKind = -1; this.say(""); this.sfx("select"); this.paintUi(); }
          else c.classList.add("grab");
        }
        p.x = ev.clientX; p.y = ev.clientY;
        if (grab) {
          if (this.carry !== grab.job) return;
          const lift = down.type === "mouse" ? 0 : LIFT * 0.6;
          this.aim(grab.sim.kind, this.onField(p.x, p.y) ? p.x : null, p.y - lift, true);
        } else if (mode === "orbit") {
          const [a, b] = orbitBy(p.x - px, p.y - py);
          cam.turn(a, b); cam.snap();
          fling = { x: 0, z: 0, yaw: fling.yaw * 0.5 + (a / dt) * 0.5, t: now };
        } else {
          const [dx, dz] = dragGround(cam, ...this.local(c, px, py), ...this.local(c, p.x, p.y));
          fling = { x: fling.x * 0.4 + (dx / dt) * 0.6, z: fling.z * 0.4 + (dz / dt) * 0.6, yaw: 0, t: now };
        }
        return;
      }
      p.x = ev.clientX; p.y = ev.clientY;
      if (pts.size !== 2 || !two) return;
      // two fingers zoom, twist and carry the view
      const q = pair(), a = cam.onPlane(...this.local(c, two.x, two.y));
      cam.dolly(two.d / q.d); cam.turn(wrap(q.ang - two.ang), 0); cam.snap();
      const b = cam.onPlane(...this.local(c, q.x, q.y));
      cam.pan(a.x - b.x, a.z - b.z); cam.snap();
      fling = { x: 0, z: 0, yaw: 0, t: now };
      two = q;
    });
    const end = (ev) => {
      const v = this.open, was = pts.size;
      if (!pts.delete(ev.pointerId) || !v) return;
      two = null;
      if (pts.size) return;
      const cam = v.cam;
      cam.held = false; c.classList.remove("grab");
      if (grab?.lifted) {
        const { sim, job } = grab; grab = null;
        if (this.carry !== job) return;
        const ok = ev.type === "pointerup", off = !this.onField(ev.clientX, ev.clientY);
        const plot = ok && !off ? this.aim(sim.kind, ev.clientX, ev.clientY - (down.type === "mouse" ? 0 : LIFT * 0.6), true) : null;
        this.disarm();
        if (plot) { if (plot.col !== sim.col || plot.row !== sim.row) { Object.assign(sim, { col: plot.col, row: plot.row, moved: true }); this.sfx("build"); } this.ui.focus = sim; }
        else if (ok && off) { this.remove(v, sim); this.sfx("sell"); }
        return;
      }
      grab = null;
      if (moved && !this.still && performance.now() - fling.t < 90) cam.fling(fling.x, fling.z, fling.yaw * 0.5);
      if (moved || multi || was !== 1 || ev.type === "pointercancel") return;
      if (down.button === 2) {
        if (this.disarm()) { this.sfx("back"); return; }
        const hit = this.pickAt(v, c, ev.clientX, ev.clientY, 0);
        if (hit.tower) { this.remove(v, hit.tower.sim); this.sfx("sell"); }
        return;
      }
      if (down.button === 0) this.tap(ev.clientX, ev.clientY, down.type);
    };
    on("pointerup", end);
    on("pointercancel", end);
    on("pointerleave", (ev) => { if (ev.pointerType === "mouse" && !pts.size && !this.carry) { this.ui.hover = null; this.aim(0, null); this.dirty = true; } });
    on("wheel", (ev) => {
      ev.preventDefault();
      if (this.live) zoomToward(this.open.cam, wheelBy(ev.deltaY, ev.deltaMode, ev.ctrlKey), ...this.local(c, ev.clientX, ev.clientY));
    }, { passive: false });
    on("contextmenu", (ev) => ev.preventDefault());
  }

  key(ev) {
    if (!this.root || this.root.hidden || !this.live || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    const k = ev.key.length === 1 ? ev.key.toLowerCase() : ev.key, cam = this.open.cam;
    if (k === "Escape") { if (this.disarm()) { this.sfx("back"); ev.preventDefault(); ev.stopPropagation(); } return; }
    if (k === "Delete" || k === "Backspace") { const f = this.ui.focus || this.open.sims[this.open.sims.length - 1]; if (f) { this.remove(this.open, f); this.sfx("sell"); } return; }
    if (viewKey(cam, k, ev.shiftKey, Math.PI / 4, this.still)) ev.preventDefault();
  }

  // Renders the still a card shows before its land is built.
  async renderStill(map, w = 960, h = 540, zoom = 1) {
    const v = this.maps[map], gl = await this.renderer();
    if (!gl) throw new Error("WebGL2 unavailable");
    const L = await gl.build(v, true);
    await gl.muster();
    const cam = cardCam();
    cam.dolly(zoom); cam.snap();
    gl.open(L, cam); gl.dpr = w / 1280;
    for (let i = 0; i < 12; i++) { gl.time += 0.25; gl.march(gl.walkers(L, 8), 0.25); gl.ambient(0.25); gl.stepFx(0.25); }
    const out = document.createElement("canvas"); out.width = w; out.height = h;
    out.getContext("2d").drawImage(gl.drawScout(v, w, h, 0.016, { bare: true }), 0, 0);
    gl.clearStage(); gl.drop(L);
    return out;
  }
}
