// Life of the battlefield outside combat: route markers before a wave,
// weather, treasure chests and the lights of each map. Mixed into PaintedBoard.
import { EV } from "./wire3.js";

const rand = (a = 0, b = 1) => a + Math.random() * (b - a);
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const GOLD = [1.0, 0.8, 0.4], WARN = [1.0, 0.42, 0.25], AIR = [0.75, 0.9, 1.0];

export const field = {
  resetField() {
    this.lanes = [];
    this.sky = [];
    this.gates = 0;
    this.gateFade = 0;
    this.shownGates = 0;
    this.weather = [0, 0, 0, 0];
    this.weatherGoal = 0;
    this.drops = [];
    this.chest = null;
    this.opened = null;
  },

  // Between waves the entrances and the flight path of the next wave are marked.
  setField(hud) {
    this.gates = hud.waveActive || hud.phase !== 0 ? 0 : hud.gates || 0;
    if (this.gates) this.shownGates = this.gates;
    const r = hud.run;
    this.weatherGoal = r ? r.weather : 0;
    const c = 1 / this.def.scale;
    if (r?.chest) {
      if (!this.chest) this.chest = { x: r.chest.x * c, y: r.chest.y * c, age: 0 };
      this.chest.t = r.chest.t;
    } else this.chest = null;
  },

  snapField() { this.weather = this.weather.map((_, i) => (this.weatherGoal === i + 1 ? 1 : 0)); this.gateFade = this.gates ? 1 : 0; },

  chestAt(p) {
    if (!this.chest) return false;
    const R = Math.max(36, 24 / this._z);
    return Math.hypot(p.x - this.chest.x, p.y - (this.chest.y - 12)) < R;
  },

  onFieldEvent(e, x, y) {
    switch (e.kind) {
      case EV.CRIT: {
        if (this.time - (this.critAt || 0) < 0.25) break;
        this.critAt = this.time;
        const h = e.x2 > 0 ? 70 : 30;
        this.burst(x, y, h, [1, 0.6, 0.25], 60, 0.25);
        this.add({ s: "fx-star", x, y, h, life: 0.35, size: 34, grow: 1.6, col: [1, 0.8, 0.4], add: 1, vr: 4 });
        if (this.floats.length < 7) this.floats.push({ x, y, h: h + 34, text: String(Math.round(e.v)), crit: true, age: 0 });
        break;
      }
      case EV.LOOT: {
        const big = e.arg === 1;
        this.burstSparkle(x, y, 50, big ? GOLD : null);
        for (let i = 0; i < (big ? 22 : 7); i++) this.debris("p-coins", x, y, 30, big ? 16 : 12);
        this.floats.push({ x, y, h: 90, text: "+" + Math.round(e.v), gold: true, big: true, age: 0 });
        if (big) this.onCue?.("loot", e.v);
        break;
      }
      case EV.CHEST:
        if (e.arg === 0) {
          this.pillar(x, y, GOLD, 90, 0.9);
          this.ring(x, y, GOLD, 120, 0.7, 0.8);
          this.onCue?.("chest");
        } else {
          this.opened = { x, y, age: 0 };
          this.chest = null;
          this.burstSparkle(x, y, 50, GOLD);
          for (let i = 0; i < 16; i++) this.debris("p-coins", x, y, 24, 14);
          this.floats.push({ x, y, h: 70, text: "+" + Math.round(e.v), gold: true, big: true, age: 0 });
        }
        break;
      case EV.CARAVAN: this.onCue?.("caravan"); break;
      case EV.GATE:
        this.ring(x, y, WARN, 200, 1.0, 0.8);
        this.burstDust(x, y, 14);
        this.onCue?.("gate");
        break;
    }
  },

  updateField(dt) {
    this.gateFade += ((this.gates ? 1 : 0) - this.gateFade) * Math.min(1, dt * 4);
    for (let i = 0; i < 4; i++) this.weather[i] += ((this.weatherGoal === i + 1 ? 1 : 0) - this.weather[i]) * Math.min(1, dt * 0.8);
    if (this.chest) {
      this.chest.age += dt;
      if (Math.random() < dt * 8) this.add({ s: "fx-star", x: this.chest.x + rand(-18, 18), y: this.chest.y, h: rand(5, 40), vh: 20, life: 0.8, size: rand(8, 14), grow: 0.2, col: GOLD, add: 1 });
    }
    if (this.opened && (this.opened.age += dt) > 2.2) this.opened = null;
    const amb = this.reduced ? 0.3 : this.quality === "low" ? 0.4 : 1;
    for (const [x, y, s] of this.def.forges || []) if (Math.random() < dt * 7 * s * amb) this.ember(x, y, 4);
    for (const [x, y, s] of this.def.glows || []) if (Math.random() < dt * 2.5 * s * amb) this.add({ s: "fx-star", x: x + rand(-22, 22), y, h: rand(0, 40), vh: 8, life: 1.1, size: rand(8, 14), grow: 0.3, col: [0.6, 0.85, 1], add: 1, fadeIn: 0.3 });
  },

  // a chevron lying on the ground, pointing along (dx, dy)
  chevron(x, y, dx, dy, size, st) {
    const P = (u, v) => [this.sx(x + (dx * u - dy * v) * size), this.sy(y + (dy * u + dx * v) * size)];
    const tip = P(0.6, 0), w = size * 0.42 * this._z;
    for (const s of [-1, 1]) {
      const end = P(-0.4, s * 0.75);
      this.seg("fx-dot", end[0], end[1], tip[0], tip[1], w, st, true);
    }
  },

  drawFieldGround() {
    const a = this.gateFade;
    if (a < 0.02) return;
    const T = this.reduced ? 0 : this.time;
    const many = this.lanes.length > 1;
    this.lanes.forEach((P, i) => {
      if (!(this.shownGates & (1 << i))) return;
      // arrows march out of each entrance the next wave will use
      const reach = many ? 260 : 170;
      for (let k = 0; k < 6; k++) {
        const u = ((T * 0.45 + k / 6) % 1), d = 30 + u * reach;
        const p = this.along(d, P), q = this.along(d + 10, P);
        const n = Math.hypot(q.x - p.x, q.y - p.y) || 1, dx = (q.x - p.x) / n, dy = (q.y - p.y) / n;
        const f = Math.sin(u * Math.PI) * a;
        this.chevron(p.x + 1.5, p.y + 2, dx, dy, 15, this.style(0.25, 0.06, 0.03, 0.55 * f));
        this.chevron(p.x, p.y, dx, dy, 13, this.style(1, 0.86, 0.5, 0.95 * f));
      }
      const s = P[0], pulse = 0.75 + Math.sin(T * 4 + i) * 0.2;
      this.flat("fx-glow", s.x, s.y, 120, 80, this.style(WARN[0], WARN[1], WARN[2], 0.5 * pulse * a, 1));
      this.flat("fx-ring", s.x, s.y, 70 * (1 + ((T * 0.8) % 1) * 0.6), 48 * (1 + ((T * 0.8) % 1) * 0.6), this.style(WARN[0], WARN[1], WARN[2], (1 - ((T * 0.8) % 1)) * a, 1));
    });
    if (this.shownGates & 8 && this.sky.length) {
      const gap = 26, off = (T * 40) % (gap * 2);
      for (let d = off; d < this.sky.len - 20; d += gap) {
        const p = this.along(d, this.sky), f = a * clamp(Math.min(d, this.sky.len - d) / 60, 0, 1);
        this.flat("fx-dot", p.x, p.y + 1, 17, 13, this.style(0.08, 0.12, 0.3, 0.6 * f));
        this.flat("fx-dot", p.x, p.y, 11, 8.5, this.style(AIR[0], AIR[1], AIR[2], f, 0.2));
      }
      for (let k = 0; k < 4; k++) {
        const d = ((T * 90 + (k * this.sky.len) / 4) % this.sky.len), p = this.along(d, this.sky);
        const f = a * clamp(Math.min(d, this.sky.len - d) / 80, 0, 1);
        this.chevron(p.x + 1, p.y + 1.5, p.dx, p.dy, 19, this.style(0.08, 0.12, 0.3, 0.7 * f));
        this.chevron(p.x, p.y, p.dx, p.dy, 15, this.style(0.9, 0.97, 1, f));
      }
    }
  },

  drawChest() {
    const c = this.chest || this.opened, open = !this.chest;
    const s = this.S[open ? "p-chestopen" : "p-chest"];
    const T = this.reduced ? 0 : this.time;
    let a = open ? clamp((2.2 - c.age) / 0.6, 0, 1) : c.t < 4 ? 0.55 + 0.45 * Math.sin(T * 14) : 1;
    const pop = open || this.reduced ? 1 : Math.min(1, c.age * 3);
    const hop = open ? 0 : Math.max(0, Math.sin(T * 5)) * (Math.sin(T * 1.3) > 0.3 ? 5 : 0);
    this.flat("fx-glow", c.x, c.y, 100, 70, this.style(1, 0.8, 0.3, 0.6 * a, 1));
    if (!open) this.flat("fx-ring", c.x, c.y, 70 + Math.sin(T * 4) * 6, 48 + Math.sin(T * 4) * 4, this.style(1, 0.85, 0.4, 0.9 * a, 1));
    this.flat("fx-shadow", c.x + 3, c.y + 3, 54, 28, this.style(0.1, 0.07, 0.12, 0.5 * a));
    this.stand(s, c.x, c.y, hop, (44 / s.w) * Math.max(0.1, pop), this.style(1, 1, 1, a));
  },

  drawFieldGlow() {
    const T = this.reduced ? 0 : this.time, dk = this.dusk;
    for (const [x, y, s] of this.def.forges || []) {
      const f = 0.9 + Math.sin(T * 9 + x) * 0.07 + Math.sin(T * 15.1) * 0.05;
      this.air("fx-glow", x, y, 0, 80 * s * f, 70 * s * f, this.style(1, 0.5, 0.15, 0.35 + dk * 0.35, 1));
    }
    for (const [x, y, s] of this.def.glows || []) {
      const f = 0.8 + Math.sin(T * 1.6 + x) * 0.2;
      this.air("fx-glow", x, y, 10, 110 * s, 110 * s, this.style(0.35, 0.7, 1, (0.18 + dk * 0.4) * f, 1));
    }
  },

  // Screen-space weather over the whole view.
  drawWeather() {
    const [fog, moon, rain, gale] = this.weather;
    if (fog + moon + rain + gale < 0.02) return;
    const W = this.W, H = this.H, T = this.reduced ? this.time * 0.2 : this.time;
    const k = (this.reduced ? 0.25 : this.quality === "low" ? 0.4 : 1) * clamp((W * H) / 900000, 0.5, 1.3);
    if (this.drops.length < 260) for (let i = this.drops.length; i < 260; i++) this.drops.push({ x: rand(), y: rand(), s: rand(0.6, 1.4), p: rand(0, 6.28) });
    const wrap = (v) => ((v % 1) + 1) % 1;
    const z = clamp(this._z, 0.7, 1.4);
    if (fog > 0.02) for (let i = 0; i < 9; i++) {
      const d = this.drops[i], x = wrap(d.x + T * 0.012 * d.s) * 1.6 - 0.3;
      this.blit("fx-smoke" + (i % 3), x * W, d.y * H, 700 * z * d.s, 260 * z * d.s, 0, this.style(0.9, 0.93, 0.97, 0.16 * fog));
    }
    if (rain > 0.02) {
      const n = Math.floor(220 * k);
      for (let i = 0; i < n; i++) {
        const d = this.drops[i], y = wrap(d.y + T * 1.5 * d.s), x = wrap(d.x - y * 0.18 * (H / W));
        const len = 26 * d.s * z;
        this.seg("fx-dot", x * W, y * H, x * W - len * 0.18, y * H + len, 1.8 * z, this.style(0.8, 0.88, 1, 0.38 * rain * d.s, 0.3), true);
      }
      for (let i = 0; i < n / 6; i++) {
        const d = this.drops[i + 10], c = T * 1.6 * d.s + d.p, u = c % 1, j = Math.floor(c);
        const x = wrap(d.x + j * 0.618) * W, y = wrap(d.y + j * 0.382) * H, r = (6 + u * 16) * z;
        this.blit("fx-ring", x, y, r, r * 0.6, 0, this.style(0.85, 0.92, 1, (1 - u) * 0.4 * rain, 0.5));
      }
    }
    if (moon > 0.02) for (let i = 0; i < 60 * k; i++) {
      const d = this.drops[i], y = wrap(d.y - T * 0.05 * d.s), x = wrap(d.x + Math.sin(T + d.p) * 0.01);
      const r = 7 * d.s * z;
      this.blit("fx-glow", x * W, y * H, r, r, 0, this.style(1, 0.3, 0.2, moon * (0.5 + 0.4 * Math.sin(T * 3 + d.p)), 1));
    }
    if (gale > 0.02) {
      for (let i = 0; i < 26 * k; i++) {
        const d = this.drops[i], u = wrap(d.x + T * 0.7 * d.s), len = 160 * d.s * z;
        this.blit("fx-streak", (u * 1.4 - 0.2) * W, d.y * H + Math.sin(u * 6 + d.p) * 20, len, 7 * z, 0.08, this.style(1, 1, 1, 0.3 * gale * Math.sin(u * Math.PI), 1));
      }
      const leaf = this.def.leaf || [0.95, 0.75, 0.3];
      for (let i = 40; i < 40 + 40 * k; i++) {
        const d = this.drops[i], u = wrap(d.x + T * 0.45 * d.s);
        this.blit("fx-leaf", u * W, wrap(d.y + u * 0.1) * H + Math.sin(T * 3 + d.p) * 14, 9 * z * d.s, 8 * z * d.s, T * 8 * d.s + d.p, this.style(leaf[0], leaf[1], leaf[2], gale));
      }
    }
  },
};
