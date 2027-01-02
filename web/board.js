// The battlefield as the game sees it. The renderer loads with the first
// battle, so the menus open without it.
import { ENEMY_ART, loadAtlas, loadImage, mapUrl } from "./art3.js";
import { drawTower2d, towerBounds } from "./rig3.js";
import { poses } from "./anim3.js";

export class Board {
  constructor(canvas) {
    this.canvas = canvas;
    this.impl = null;
    this.idle = { goal: { yaw: 0, pitch: 0.8, dist: 20, tx: 8, tz: 5 }, vel: { tx: 0, tz: 0 } };
    this.chosenQuality = "";
    this._shake = true;
    this.ready = loadAtlas().catch(() => null);
  }

  get active() { return this.impl || this.idle; }
  get quality() { return this.chosenQuality || this.impl?.quality || "high"; }
  get goal() { return this.active.goal; }
  get vel() { return this.active.vel; }
  get fps() { return this.impl?.fps || 60; }
  get dragging() { return this.active.dragging; }
  set dragging(v) { this.active.dragging = v; }
  get userZoomed() { return this.active.userZoomed; }
  set userZoomed(v) { this.active.userZoomed = v; }
  get rangeKey() { return this.active.rangeKey; }
  set rangeKey(v) { this.active.rangeKey = v; }
  get shakeEnabled() { return this._shake; }
  set shakeEnabled(v) { this._shake = v; if (this.impl) this.impl.shakeEnabled = v; }

  async buildMap(map, layout) {
    if (!this.impl) {
      const { PaintedBoard } = await import("./painted.js");
      this.canvas.hidden = false;
      const impl = (this.impl = new PaintedBoard(this.canvas));
      impl.onBoss = this._onBoss;
      impl.onCue = this._onCue;
      impl.shakeEnabled = this._shake;
      if (this.chosenQuality) { impl.userQuality = true; impl.setQuality(this.chosenQuality); }
    }
    this.canvas.hidden = false;
    this.impl.resize();
    await this.impl.buildMap(map, layout);
  }

  snapDusk() { if (this.impl) { this.impl.dusk = this.impl.duskGoal; this.impl.snapField(); } }

  set rallying(v) { if (this.impl) this.impl.rallying = v; }
  set onCue(fn) { this._onCue = fn; if (this.impl) this.impl.onCue = fn; }
  set onBoss(fn) { this._onBoss = fn; if (this.impl) this.impl.onBoss = fn; }

  setQuality(q) {
    this.chosenQuality = q;
    if (this.impl) { this.impl.userQuality = true; this.impl.setQuality(q); }
  }

  setHud(hud) {
    if (!this.impl) return;
    this.impl.paused = !!hud.paused || hud.phase !== 0;
    this.impl.speed = hud.speed || 1;
    if (hud.quest) this.impl.setWave(hud.wave, hud.maxWave, hud.quest.variant === 3 ? 0.45 : 0);
    else this.impl.setWave(hud.wave);
    this.impl.setField(hud);
    this.impl.selected = hud.hasSel ? hud.selectedTower : -1;
  }
}

for (const name of ["sync", "render", "resize", "clampTarget", "nudgePan", "snapCamera", "panWorld", "fling", "groundWorld",
  "groundHit", "screenOf", "clearMarks", "setBuildGrid", "showRange", "setGhost", "setShake", "hoverAt", "meteor", "markPlot", "hear"]) {
  Board.prototype[name] = function (...args) { return this.impl?.[name]?.(...args); };
}

export async function portrait(canvas, kind, isEnemy, level = 2) {
  const fresh = canvas.cloneNode(false);
  canvas.replaceWith(fresh);
  fresh.width = fresh.height = 480;
  const [atlas, bg] = await Promise.all([loadAtlas(), loadImage(mapUrl(0, true))]);
  const { image, sprites } = atlas;
  const ctx = fresh.getContext("2d");
  const W = fresh.width, H = fresh.height;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const art = isEnemy ? ENEMY_ART[kind] : null;
  const P = isEnemy ? poses(sprites, art.key) : null;
  // fit every pose so the figure holds still while it acts
  let b;
  if (isEnemy) {
    b = { x0: 0, x1: 0, y0: 0, y1: 0 };
    for (const s of P) {
      b.x0 = Math.min(b.x0, -s.ax * s.w); b.x1 = Math.max(b.x1, (1 - s.ax) * s.w);
      b.y0 = Math.min(b.y0, -s.ay * s.h); b.y1 = Math.max(b.y1, (1 - s.ay) * s.h);
    }
    b.w = b.x1 - b.x0; b.h = b.y1 - b.y0;
  } else b = towerBounds(sprites, kind, level);
  const sc = Math.min((W * 0.8) / b.w, (H * 0.8) / b.h);
  const X = W / 2 - ((b.x0 + b.x1) / 2) * sc, Y = H * 0.52 - ((b.y0 + b.y1) / 2) * sc;
  let alive = true;
  const t0 = performance.now();
  const tick = (now) => {
    if (!alive) return;
    const t = still ? 0 : Math.max(0, (now - t0) / 1000);
    ctx.drawImage(bg, 180, 400 + 150, 420, 420, 0, 0, W, H);
    const g = ctx.createRadialGradient(W / 2, H / 2, W * 0.2, W / 2, H / 2, W * 0.75);
    g.addColorStop(0, "rgba(255,240,200,0.15)"); g.addColorStop(1, "rgba(30,18,8,0.6)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = "rgba(20,12,30,0.35)";
    ctx.beginPath(); ctx.ellipse(X + 10, Y + 4, Math.min(W * 0.36, b.w * sc * 0.4), H * 0.05, 0, 0, 7); ctx.fill();
    if (isEnemy) {
      const cyc = t % 3.2;
      let p = 0, lift = 0, dx = 0, sy = 1;
      if (art.move === "flap") { p = [0, 1, 2, 1][Math.floor(t * 9) & 3]; lift = Math.sin(t * 4) * 8; }
      else if (art.move === "soar") { p = Math.sin(t * 5) > 0.3 ? 1 : 0; lift = Math.sin(t * 5) * 8; }
      else if (art.move === "gallop" && cyc < 2) { p = Math.floor(t * 6) & 1; lift = Math.abs(Math.sin(t * 9.4)) * 10; }
      else if (cyc > 2 && cyc < 2.5) { p = 1; dx = -6; }
      else if (cyc >= 2.5 && cyc < 2.9) { p = art.boss ? 2 : 2; dx = 12; }
      else { lift = Math.abs(Math.sin(t * 5)) * 6; sy = 1 + Math.sin(t * 10) * 0.015; }
      if (art.move === "roll") { lift = 0; dx = cyc > 2 && cyc < 2.5 ? -14 : cyc >= 2.5 && cyc < 2.8 ? 18 : 0; }
      const s = P[Math.min(p, P.length - 1)];
      ctx.drawImage(image, s.x, s.y, s.w, s.h, X + dx - s.w * s.ax * sc, Y - lift - s.h * s.ay * sc * sy, s.w * sc, s.h * sc * sy);
    } else drawTower2d(ctx, atlas, kind, level, X, Y, sc, still ? {} : { since: (t + 1) % 2.6, reload: 2.2 });
    if (!still) requestAnimationFrame(tick);
  };
  tick(t0);
  return () => { alive = false; };
}
