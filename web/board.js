// Chooses the renderer for each map: the painted v3 battlefield where one
// exists, the legacy 3D island elsewhere. Each renderer owns a canvas.
import { PAINTED_MAPS, TOWER_ART, ENEMY_ART, loadAtlas, loadImage, mapUrl, towerIconUrl } from "./art3.js";

export const isPainted = (map) => !!PAINTED_MAPS[map];

let legacy = null;
const loadLegacy = () => (legacy ||= import("./render3d.js"));

export class Board {
  constructor(canvas) {
    this.legacyCanvas = canvas;
    this.paintedCanvas = document.createElement("canvas");
    this.paintedCanvas.id = "view-painted";
    this.paintedCanvas.className = "view";
    this.paintedCanvas.hidden = true;
    canvas.after(this.paintedCanvas);
    this.canvases = [canvas, this.paintedCanvas];
    this.impl = null;
    this.paintedImpl = null;
    this.legacyImpl = null;
    this.idle = { goal: { yaw: 0, pitch: 0.8, dist: 20, tx: 8, tz: 5 }, vel: { tx: 0, tz: 0 } };
    this.quality = matchMedia("(max-width: 820px)").matches ? "medium" : "high";
    this._shake = true;
    this.ready = loadAtlas().catch(() => null);
  }

  get active() { return this.impl || this.idle; }
  get painted() { return !!this.impl?.painted; }
  get goal() { return this.active.goal; }
  get vel() { return this.active.vel; }
  get camera() { return this.impl?.camera; }
  get fps() { return this.impl?.fps || 60; }
  get dragging() { return this.active.dragging; }
  set dragging(v) { this.active.dragging = v; }
  get userZoomed() { return this.active.userZoomed; }
  set userZoomed(v) { this.active.userZoomed = v; }
  get rangeKey() { return this.active.rangeKey; }
  set rangeKey(v) { this.active.rangeKey = v; }
  get shakeEnabled() { return this._shake; }
  set shakeEnabled(v) { this._shake = v; if (this.impl) this.impl.shakeEnabled = v; }
  set pitch(v) { if (this.impl) this.impl.pitch = v; }

  async buildMap(tiles, map, layout) {
    let impl;
    if (isPainted(map) && layout) {
      if (!this.paintedImpl) {
        const { PaintedBoard } = await import("./painted.js");
        this.paintedImpl = new PaintedBoard(this.paintedCanvas);
        if (this.chosenQuality) { this.paintedImpl.userQuality = true; this.paintedImpl.setQuality(this.chosenQuality); }
      }
      impl = this.paintedImpl;
    } else {
      if (!this.legacyImpl) {
        const { Board: Legacy } = await loadLegacy();
        this.legacyCanvas.hidden = false;
        this.legacyImpl = new Legacy(this.legacyCanvas);
        await this.legacyImpl.ready;
        if (this.chosenQuality) this.legacyImpl.setQuality(this.chosenQuality);
      }
      impl = this.legacyImpl;
    }
    this.impl = impl;
    impl.shakeEnabled = this._shake;
    this.paintedCanvas.hidden = !impl.painted;
    this.legacyCanvas.hidden = !!impl.painted;
    impl.resize();
    await impl.buildMap(tiles, map, layout);
  }

  setQuality(q) {
    this.quality = this.chosenQuality = q;
    if (this.paintedImpl) this.paintedImpl.userQuality = true;
    this.paintedImpl?.setQuality(q);
    this.legacyImpl?.setQuality(q);
  }

  setHud(hud) {
    if (!this.painted) return;
    this.impl.paused = !!hud.paused || hud.phase !== 0;
    this.impl.speed = hud.speed || 1;
    this.impl.setWave(hud.wave);
  }
}

for (const name of ["sync", "render", "resize", "clampTarget", "nudgePan", "snapCamera", "panWorld", "fling", "groundWorld",
  "groundHit", "screenOf", "clearMarks", "setBuildGrid", "syncBuildGrid", "showRange", "setGhost", "setShake", "hoverAt", "meteor", "markPlot"]) {
  Board.prototype[name] = function (...args) { return this.impl?.[name]?.(...args); };
}

export async function towerIcon(kind, painted) {
  if (painted) return towerIconUrl(kind);
  return (await loadLegacy()).towerIcon(kind);
}

export async function portrait(canvas, kind, isEnemy, painted) {
  // a canvas that held a WebGL context cannot take a 2D one, or the reverse
  const fresh = canvas.cloneNode(false);
  canvas.replaceWith(fresh);
  if (!painted) return (await loadLegacy()).portrait(fresh, kind, isEnemy);
  const [{ image, sprites }, bg] = await Promise.all([loadAtlas(), loadImage(mapUrl(0, true))]);
  const s = sprites[isEnemy ? ENEMY_ART[kind].key : `${TOWER_ART[kind].key}-2`];
  const ctx = fresh.getContext("2d");
  const W = fresh.width, H = fresh.height;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let alive = true;
  const t0 = performance.now();
  const tick = (now) => {
    if (!alive) return;
    const t = still ? 0 : (now - t0) / 1000;
    ctx.drawImage(bg, 180, 400 + 150, 420, 420, 0, 0, W, H);
    const g = ctx.createRadialGradient(W / 2, H / 2, W * 0.2, W / 2, H / 2, W * 0.75);
    g.addColorStop(0, "rgba(255,240,200,0.15)"); g.addColorStop(1, "rgba(30,18,8,0.6)");
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    const sc = Math.min((W * 0.78) / s.w, (H * 0.8) / s.h);
    const bob = isEnemy ? Math.abs(Math.sin(t * 4)) * 0.03 : 0;
    ctx.fillStyle = "rgba(20,12,30,0.35)";
    ctx.beginPath(); ctx.ellipse(W / 2 + 8, H * 0.88, s.w * sc * 0.4, H * 0.06, 0, 0, 7); ctx.fill();
    const w = s.w * sc * (1 - bob * 0.5), h = s.h * sc * (1 + bob);
    ctx.drawImage(image, s.x, s.y, s.w, s.h, W / 2 - w / 2, H * 0.92 - h, w, h);
    if (!still && isEnemy) requestAnimationFrame(tick);
  };
  tick(t0);
  return () => { alive = false; };
}
