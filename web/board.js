// The battlefield as the game sees it. The renderer loads with the first
// battle, so the menus open without it.
import { loadAtlas, MODEL_KEYS, TOWER_ART } from "./art3.js";

export class Board {
  constructor(canvas) {
    this.canvas = canvas;
    this.impl = null;
    this.chosenQuality = "";
    this._shake = true;
    this.ready = loadAtlas().catch(() => null);
  }

  warm() { import("./foes3.js").then((F) => F.warmModels([...MODEL_KEYS, ...TOWER_ART.map((t) => `${t.key}-0`)])).catch(() => {}); }

  get quality() { return this.chosenQuality || this.impl?.quality || "high"; }
  get cam() { return this.impl?.cam || null; }
  get pace() { return this.impl ? this.impl.pace() : 1; }
  get fps() { return this.impl?.fps || 60; }
  get rangeKey() { return this.impl?.rangeKey; }
  set rangeKey(v) { if (this.impl) this.impl.rangeKey = v; }
  get shakeEnabled() { return this._shake; }
  set shakeEnabled(v) { this._shake = v; if (this.impl) this.impl.shakeEnabled = v; }

  async buildMap(map, layout) {
    if (!this.impl) {
      const { PaintedBoard } = await import("./painted.js");
      this.canvas.hidden = false;
      const impl = (this.impl = new PaintedBoard(this.canvas));
      impl.onBoss = this._onBoss;
      impl.onCue = this._onCue;
      impl.onSound = this._onSound;
      impl.shakeEnabled = this._shake;
      if (this.chosenQuality) { impl.userQuality = true; impl.setQuality(this.chosenQuality); }
    }
    this.canvas.hidden = false;
    this.impl.resize();
    await this.impl.buildMap(map, layout);
  }

  snapDusk() { if (this.impl) { this.impl.dusk = this.impl.duskGoal; this.impl.snapField(); } }

  // The box a tower on a cell fills on screen, in client pixels.
  boxOf(col, row) { return this.impl?.land ? this.impl.boxOf(col, row) : null; }

  // Slows the battle while a meteor is aimed.
  set slowAim(v) { if (this.impl) this.impl.slowAim = !!v; }
  // onSound(cue, kind, level, x, y): a cue of an animation, in simulation units.
  set onSound(fn) { this._onSound = (cue, kind, level, x, y) => fn(cue, kind, level, x * 0.8, y * 0.8); if (this.impl) this.impl.onSound = this._onSound; }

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

for (const name of ["sync", "render", "resize", "drag", "shift", "liftView", "gliding", "zoomAt", "groundWorld", "screenAt", "aim", "suggest",
  "groundHit", "screenOf", "clearMarks", "setBuildGrid", "showRange", "setGhost", "setShake", "hoverAt", "meteor", "tickMeteor", "impactMeteor", "holdSync", "falling", "finale", "markPlot", "hear"]) {
  Board.prototype[name] = function (...args) { return this.impl?.[name]?.(...args); };
}
