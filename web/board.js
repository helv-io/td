// The battlefield as the game sees it. The renderer loads with the first
// battle, so the menus open without it.
import { loadAtlas, MODEL_KEYS } from "./art3.js";

export class Board {
  constructor(canvas) {
    this.canvas = canvas;
    this.impl = null;
    this.idle = { goal: { yaw: 0, pitch: 0.8, dist: 20, tx: 8, tz: 5 }, vel: { tx: 0, tz: 0 } };
    this.chosenQuality = "";
    this._shake = true;
    this.ready = loadAtlas().catch(() => null);
  }

  warm() { import("./foes3.js").then((F) => F.warmModels(MODEL_KEYS)).catch(() => {}); }

  get active() { return this.impl || this.idle; }
  get quality() { return this.chosenQuality || this.impl?.quality || "high"; }
  get goal() { return this.active.goal; }
  get vel() { return this.active.vel; }
  get pace() { return this.impl ? this.impl.pace() : 1; }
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
    this.impl.over = hud.phase !== 0;
    this.impl.speed = hud.speed || 1;
    if (hud.quest) this.impl.setWave(hud.wave, hud.maxWave, hud.quest.variant === 3 ? 0.45 : 0);
    else this.impl.setWave(hud.wave);
    this.impl.setField(hud);
    this.impl.selected = hud.hasSel ? hud.selectedTower : -1;
  }
}

for (const name of ["sync", "render", "resize", "clampTarget", "nudgePan", "snapCamera", "panWorld", "fling", "groundWorld",
  "groundHit", "screenOf", "clearMarks", "setBuildGrid", "showRange", "setGhost", "setShake", "hoverAt", "meteor", "tickMeteor", "impactMeteor", "holdSync", "falling", "finale", "markPlot", "hear"]) {
  Board.prototype[name] = function (...args) { return this.impl?.[name]?.(...args); };
}
