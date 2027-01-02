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
    this.fighting = null;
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
    if (hud.waveActive && this.fighting === false) this.muster();
    this.fighting = !!hud.waveActive;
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

  // The live preview of a spell or a rally at a point in tiles.
  aim(kind, x, y, r = 1.5) {
    if (!kind) { this.aiming = null; return null; }
    let ax = x * this.k2c, ay = y * this.k2c, ok = ax > -20 && ax < 1300 && ay > -20 && ay < 740, R = r * this.k2c;
    const sel = this.towers.get(this.selected);
    if (kind === "rally") {
      if (!sel) { this.aiming = null; return null; }
      // the simulation takes a point within 60 units of a road and in range
      const n = this.roadExact(ax, ay);
      ok = n.d < 75 && Math.hypot(n.x - sel.x, n.y - sel.y) < sel.range - 3;
      if (n.d < 75) { ax = n.x; ay = n.y; }
      R = 60;
    }
    this.aiming = { kind, x: ax, y: ay, r: R, ok, born: this.aiming?.born ?? this.time };
    let hits = 0;
    if (ok) for (const e of this.enemies.values()) if (Math.hypot(e.gx - ax, e.gy - ay) <= R) hits++;
    return { ok, hits, x: ax / this.k2c, z: ay / this.k2c };
  },
  roadExact(x, y) {
    let best = { x, y, d: Infinity };
    for (const R of this.lanes) for (let i = 1; i < R.length; i++) {
      const a = R[i - 1], b = R[i], dx = b.x - a.x, dy = b.y - a.y, l = dx * dx + dy * dy || 1;
      const t = clamp(((x - a.x) * dx + (y - a.y) * dy) / l, 0, 1), px = a.x + dx * t, py = a.y + dy * t, d = Math.hypot(px - x, py - y);
      if (d < best.d) best = { x: px, y: py, d };
    }
    return best;
  },

  // A sensible target for a tool, in tiles: the thickest crowd in view for
  // a meteor, a stretch of road for a rally, a free plot for a tower. With
  // `from` and a direction on screen, the next one that way.
  suggest(kind, from = null, dir = null) {
    const seen = (x, y) => { const p = this.cam.project(x, 0, y); return p[0] > this.W * 0.12 && p[0] < this.W * 0.88 && p[1] > this.H * 0.2 && p[1] < this.H * 0.72; };
    const mid = (x, y) => { const p = this.cam.project(x, 0, y); return Math.hypot(p[0] - this.W / 2, p[1] - this.H * 0.45); };
    let list = [];
    if (kind === "plot") list = this.plots.filter((p) => !p.used).map((p) => ({ x: p.x, y: p.y, col: p.col, row: p.row, s: (seen(p.x, p.y) ? 0 : 1e5) + mid(p.x, p.y) }));
    else if (kind === "rally") {
      const t = this.towers.get(this.selected);
      if (t) for (const R of this.lanes) for (let d = 40; d < R.len - 40; d += 36) {
        const p = this.along(d, R);
        if (Math.hypot(p.x - t.x, p.y - t.y) < t.range * 0.92 && !list.some((o) => Math.hypot(o.x - p.x, o.y - p.y) < 20)) list.push({ x: p.x, y: p.y, s: -Math.hypot(p.x - t.rx, p.y - t.ry) + (seen(p.x, p.y) ? 0 : 1e5) });
      }
    } else {
      const foes = [...this.enemies.values()].filter((e) => seen(e.gx, e.gy));
      list = foes.map((e) => ({ x: e.gx, y: e.gy, s: -foes.filter((o) => Math.hypot(o.gx - e.gx, o.gy - e.gy) < 110).length - (e.art.boss ? 20 : 0) }));
      if (!list.length) for (let d = 100; d < this.path.len; d += 60) { const p = this.along(d); list.push({ x: p.x, y: p.y, s: mid(p.x, p.y) }); }
    }
    if (from && dir) {
      const o = this.cam.project(from.x * this.k2c, 0, from.z * this.k2c), far = kind === "rally" ? 30 : 60;
      list = list.filter((c) => {
        if (Math.hypot(c.x - from.x * this.k2c, c.y - from.z * this.k2c) < (kind === "rally" ? 50 : 10)) return false;
        const p = this.cam.project(c.x, 0, c.y), dx = p[0] - o[0], dy = p[1] - o[1];
        const go = dx * dir[0] + dy * dir[1], off = Math.abs(dx * dir[1] - dy * dir[0]);
        c.s = go + off * 2.2;
        return go > far * 0.2 && off < go * 2.5;
      });
    }
    if (!list.length) return null;
    list.sort((a, b) => a.s - b.s);
    const c = list[0];
    return { x: c.x / this.k2c, z: c.y / this.k2c, col: c.col, row: c.row };
  },

  drawAim() {
    const A = this.aiming;
    if (!A) return;
    const T = this.time, g = Math.min(1, (T - A.born) / 0.15), R = A.r * (0.8 + 0.2 * g), S = this.solids, G = this.gy(A.x, A.y);
    const c = !A.ok ? [0.8, 0.3, 0.3] : A.kind === "meteor" ? [1, 0.5, 0.15] : [0.45, 0.75, 1];
    const st = (a, add = 1) => this.style(c[0], c[1], c[2], a * g, add);
    this.flat("fx-range", A.x, A.y, R * 2, st(0.45, 0.3));
    this.hoop(A.x, A.y, R, 20, this.style(0.2, 0.05, 0.02, 0.6 * g));
    this.hoop(A.x, A.y, R, 12, st(1, 0.3));
    this.hoop(A.x, A.y, R, 5, this.style(1, 0.95, 0.85, 0.9 * g, 0.5));
    if (A.kind === "meteor") {
      this.flatRot("fx-sigil", A.x, A.y, R * 1.5, T * 1.2, st(0.35));
      const u = (T * 1.2) % 1;
      this.hoop(A.x, A.y, R * (1 - u * 0.8), 6, st(0.7 * (1 - u)));
      S.stand("hoop", A.x, G, A.y, R, 26, c, { a: 0.7 * g, seed: 2 });
      for (let i = 0; i < 4; i++) {
        const a = (i / 4) * 6.283 + T * 0.8, x = A.x + Math.cos(a) * R, y = A.y + Math.sin(a) * R;
        S.stand("chev", x, this.gy(x, y) + 3, y, 14, 20, c, { yaw: Math.atan2(A.x - x, A.y - y), a: g });
      }
    } else {
      const sel = this.towers.get(this.selected);
      if (sel) {
        const d = Math.hypot(A.x - sel.x, A.y - sel.y), n = Math.max(2, Math.floor(d / 18));
        for (let i = 0; i < n; i++) {
          const q = (i + ((T * 2) % 1)) / n;
          this.air("fx-dot", sel.x + (A.x - sel.x) * q, sel.y + (A.y - sel.y) * q, 8 + Math.sin(q * Math.PI) * 30, 9, 9, st(0.9, 0.4));
        }
      }
      this.scene.put("flag", A.x, G, A.y, 1.3, this.cam.now.yaw, A.ok ? [1, 1, 1] : [1.4, 0.5, 0.5]);
    }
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
      if (Math.random() < dt * 8) this.add({ s: "fx-star", x: this.chest.x + rand(-18, 18), y: this.chest.y + rand(-18, 18), h: rand(5, 40), vh: 20, life: 0.8, size: rand(8, 14), grow: 0.2, col: GOLD, add: 1 });
    }
    if (this.opened && (this.opened.age += dt) > 2.2) this.opened = null;
    const amb = this.reduced ? 0.3 : this.quality === "low" ? 0.4 : 1;
    for (const m of this.scene.marks) {
      if (m.kind === "forge" && Math.random() < dt * 7 * amb) this.ember(m.x, m.y, m.up + 4);
      else if (m.kind === "glow" && Math.random() < dt * 2.5 * amb) this.twinkle(m.x + rand(-22, 22), m.y + rand(-22, 22), m.up + rand(-10, 30), [0.6, 0.85, 1], rand(8, 14), 1.1, 8);
    }
  },

  // a chevron lying on the ground, pointing along (dx, dy)
  chevron(x, y, dx, dy, size, col, a, h = 2) {
    this.solids.stand("chev", x, this.gy(x, y) + h, y, size, size, col, { yaw: Math.atan2(dx, dy), a });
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
        this.flat("fx-shadow", p.x, p.y, 40, this.style(0.25, 0.06, 0.03, 0.5 * f));
        this.chevron(p.x, p.y, dx, dy, 14, [1, 0.8, 0.4], 0.95 * f);
      }
      const s = this.along(20, P), pulse = 0.75 + Math.sin(T * 4 + i) * 0.2, w = (T * 0.8) % 1;
      this.flat("fx-glow", s.x, s.y, 120, this.style(WARN[0], WARN[1], WARN[2], 0.5 * pulse * a, 1));
      this.flat("fx-ring", s.x, s.y, 70 * (1 + w * 0.6), this.style(WARN[0], WARN[1], WARN[2], (1 - w) * a, 1));
    });
    if (this.shownGates & 8 && this.sky.length) {
      // the way the flyers will come, strung through the air
      const gap = 30, off = (T * 40) % (gap * 2);
      for (let d = off; d < this.sky.len - 20; d += gap) {
        const p = this.along(d, this.sky), f = a * clamp(Math.min(d, this.sky.len - d) / 60, 0, 1);
        this.flat("fx-dot", p.x, p.y, 12, this.style(0.08, 0.12, 0.3, 0.35 * f));
        this.solids.stand("gem", p.x, this.gy(p.x, p.y) + 60, p.y, 7, 7, AIR, { a: f, yaw: T * 2 + d });
      }
      for (let k = 0; k < 4; k++) {
        const d = ((T * 90 + (k * this.sky.len) / 4) % this.sky.len), p = this.along(d, this.sky);
        const f = a * clamp(Math.min(d, this.sky.len - d) / 80, 0, 1);
        this.chevron(p.x, p.y, p.dx, p.dy, 16, [0.85, 0.95, 1], f, 60);
      }
    }
  },

  drawChest() {
    const c = this.chest || this.opened;
    if (!c) return;
    const open = !this.chest, T = this.reduced ? 0 : this.time;
    const a = open ? clamp((2.2 - c.age) / 0.6, 0, 1) : c.t < 4 ? 0.55 + 0.45 * Math.sin(T * 14) : 1;
    // dropped in from above, then hopping for attention
    const fall = open || this.reduced ? 0 : Math.max(0, 1 - c.age * 3) ** 2 * 80;
    const hop = open ? 0 : Math.max(0, Math.sin(T * 5)) * (Math.sin(T * 1.3) > 0.3 ? 6 : 0);
    this.flat("fx-glow", c.x, c.y, 100, this.style(1, 0.8, 0.3, 0.6 * a, 1));
    if (!open) this.flat("fx-ring", c.x, c.y, 70 + Math.sin(T * 4) * 6, this.style(1, 0.85, 0.4, 0.9 * a, 1));
    this.flat("fx-shadow", c.x, c.y, 54, this.style(0.1, 0.07, 0.12, 0.5 * a));
    this.scene.put(open ? "chest_open" : "chest", c.x, this.gy(c.x, c.y) + hop + fall, c.y, 1.15, 0.4 + (hop ? Math.sin(T * 10) * 0.1 : 0), [1, 1, 1], a);
    if (!open) this.solids.stand("pillar", c.x, this.gy(c.x, c.y), c.y, 22, 110, GOLD, { a: 0.5 * a, time: T });
  },

  drawFieldGlow() {
    const T = this.reduced ? 0 : this.time, dk = this.dusk;
    for (const m of this.scene.marks) {
      const f = 0.85 + Math.sin(T * 13 + m.x) * 0.1 + Math.sin(T * 7.1 + m.y) * 0.08;
      if (m.kind === "torch") {
        this.halo(m.x, m.y, m.up + 6, 46 * f + dk * 40, [1, 0.55, 0.18], 0.4 + dk * 0.4);
        this.solids.stand("flame", m.x, m.h - 1, m.y, 5, 17 * f, [1, 0.6, 0.2], { seed: m.x * 0.01, time: T });
      } else if (m.kind === "window") { if (dk > 0.05) this.halo(m.x, m.y, m.up, 50, [1, 0.65, 0.3], dk * 0.6); }
      else if (m.kind === "forge") this.halo(m.x, m.y, m.up, 80 * f, [1, 0.5, 0.15], 0.35 + dk * 0.35);
      else if (m.kind === "glow") this.halo(m.x, m.y, m.up, 110, [0.35, 0.7, 1], (0.18 + dk * 0.4) * (0.8 + Math.sin(T * 1.6 + m.x) * 0.2));
    }
  },

  // Weather fills the air about the point looked at.
  drawWeather() {
    const [fog, moon, rain, gale] = this.weather;
    if (fog + moon + rain + gale < 0.02) return;
    const T = this.reduced ? this.time * 0.2 : this.time;
    const k = this.reduced ? 0.25 : this.quality === "low" ? 0.4 : this.quality === "medium" ? 0.7 : 1;
    if (this.drops.length < 320) for (let i = this.drops.length; i < 320; i++) this.drops.push({ x: rand(), y: rand(), z: rand(), s: rand(0.6, 1.4), p: rand(0, 6.28) });
    const wrap = (v) => ((v % 1) + 1) % 1;
    const [cx, , cy] = this.cam.at, R = clamp(this.cam.dist * 0.75, 500, 1500);
    // drops keep their place in the world as the view moves
    const X = (u) => cx + (wrap(u - cx / R) - 0.5) * R, Y = (u) => cy + (wrap(u - cy / R) - 0.5) * R;
    if (fog > 0.02) for (let i = 0; i < 14 * Math.max(0.5, k); i++) {
      const d = this.drops[i], u = wrap(d.x + T * 0.008 * d.s);
      this.air("fx-smoke" + (i % 3), u * 1800 - 260, d.y * 900 - 80, 40, 600 * d.s, 260 * d.s, this.style(0.9, 0.93, 0.97, 0.14 * fog * Math.sin(u * Math.PI)));
    }
    if (rain > 0.02) {
      const n = Math.floor(300 * k);
      for (let i = 0; i < n; i++) {
        const d = this.drops[i], v = wrap(d.z - T * 1.6 * d.s), h = v * 500, x = X(d.x) + h * 0.15, y = Y(d.y), len = 34 * d.s;
        this.seg("fx-dot", x + len * 0.15, y, h + len, x, y, h, 2, this.style(0.8, 0.88, 1, 0.4 * rain * d.s, 0.3), true);
      }
      for (let i = 0; i < n / 6; i++) {
        const d = this.drops[i + 10], c = T * 1.6 * d.s + d.p, u = c % 1, j = Math.floor(c);
        this.flat("fx-ring", X(d.x + j * 0.618), Y(d.y + j * 0.382), 6 + u * 18, this.style(0.85, 0.92, 1, (1 - u) * 0.45 * rain, 0.5));
      }
    }
    if (moon > 0.02) for (let i = 0; i < 70 * k; i++) {
      const d = this.drops[i];
      this.halo(X(d.x) + Math.sin(T + d.p) * 12, Y(d.y), wrap(d.z + T * 0.06 * d.s) * 300, 9 * d.s, [1, 0.3, 0.2], moon * (0.5 + 0.4 * Math.sin(T * 3 + d.p)));
    }
    if (gale > 0.02) {
      for (let i = 0; i < 30 * k; i++) {
        const d = this.drops[i], u = wrap(d.x + T * 0.7 * d.s), x = cx + (u - 0.5) * R, y = Y(d.y), h = 20 + d.z * 200, len = 180 * d.s;
        this.seg("fx-streak", x - len, y, h, x, y + 10, h + Math.sin(u * 6 + d.p) * 15, 8, this.style(1, 1, 1, 0.35 * gale * Math.sin(u * Math.PI), 1));
      }
      const leaf = this.land.look.leaf;
      for (let i = 40; i < 40 + 40 * k; i++) {
        const d = this.drops[i], u = wrap(d.x + T * 0.45 * d.s), x = cx + (u - 0.5) * R, y = Y(d.y);
        this.solids.tumble("leaf", x, this.gy(x, y) + 10 + d.z * 160 + Math.sin(T * 3 + d.p) * 14, y, 10 * d.s * gale, T * 8 * d.s + d.p, d.p, leaf);
      }
    }
  },
};
