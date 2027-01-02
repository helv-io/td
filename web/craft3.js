// Scenery shaped in code, in the same form as the packs of props3.js: pieces
// that only the overworld has, and stand-ins for any prop whose pack is
// missing. All of them share one small painted atlas.
// Model space as in glTF: x east, y up, z toward the front.

const TAU = Math.PI * 2;
const hex = (h) => [((h >> 16) & 255) / 255, ((h >> 8) & 255) / 255, (h & 255) / 255];
const mul = (c, k) => [c[0] * k, c[1] * k, c[2] * k];
const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const norm = (v) => { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
const clamp = (v, a = 0, b = 1) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
function rng(s) { s = (s * 2654435761) >>> 0 || 7; return () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; }; }

// ---------------------------------------------------------------- atlas
const N = 512, T = 128;
const TILES = ["plain", "leaf", "bough", "stone", "roof", "wood", "thatch", "plaster", "grain", "grass", "rock", "cloth", "bark", "door", "bloom", "dark"];
const tileAt = (name) => { const i = TILES.indexOf(name); return [(i % 4) * T, (i >> 2) * T]; };

function paintAtlas() {
  const c = document.createElement("canvas"); c.width = c.height = N;
  const g = c.getContext("2d"), R = rng(11);
  const grey = (v, a = 1) => { const k = Math.round(clamp(v) * 255); return `rgba(${k},${k},${k},${a})`; };
  const dab = (x, y, rx, ry, rot, col) => { g.fillStyle = col; g.beginPath(); g.ellipse(x, y, rx, ry, rot, 0, TAU); g.fill(); };
  const mottle = (n, lo, hi, s = 8, a = 0.25) => { for (let i = 0; i < n; i++) dab(R() * T, R() * T, s * (0.4 + R()), s * (0.3 + R() * 0.6), R() * 3, grey(lo + R() * (hi - lo), a)); };
  const fill = (v) => { g.fillStyle = grey(v); g.fillRect(0, 0, T, T); };
  const paint = {
    plain() { fill(0.93); mottle(160, 0.8, 1, 7, 0.3); },
    leaf() {
      // a cluster of leaves, lighter toward its top
      for (let i = 0; i < 150; i++) {
        const a = R() * TAU, r = Math.sqrt(R()) * 50, x = 64 + Math.cos(a) * r, y = 66 + Math.sin(a) * r * 0.95;
        const v = 0.62 + 0.38 * clamp(1 - y / 120 + (R() - 0.5) * 0.5);
        dab(x, y, 8 + R() * 5, 5 + R() * 3, a + (R() - 0.5), grey(v));
      }
      for (let i = 0; i < 40; i++) { const a = R() * TAU, r = R() * 40; dab(64 + Math.cos(a) * r, 56 + Math.sin(a) * r * 0.8, 5, 3, R() * 3, grey(1, 0.8)); }
    },
    bloom() {
      paint.leaf();
      for (let i = 0; i < 16; i++) { const a = R() * TAU, r = R() * 44; g.fillStyle = ["#fff2f6", "#ffd0e0", "#fff6c0"][i % 3]; for (let k = 0; k < 5; k++) dab(64 + Math.cos(a) * r + Math.cos(k * 1.26) * 3.5, 64 + Math.sin(a) * r + Math.sin(k * 1.26) * 3.5, 3, 3, 0, g.fillStyle); }
    },
    bough() {
      // needles hanging from the top edge, ragged below
      g.fillStyle = grey(0.7); g.fillRect(0, 0, T, 60);
      for (let i = 0; i < 90; i++) {
        const x = R() * T, y = R() * 70, l = 30 + R() * 26, lean = (R() - 0.5) * 16;
        g.fillStyle = grey(0.6 + R() * 0.4); g.beginPath(); g.moveTo(x - 6, y); g.lineTo(x + 6, y); g.lineTo(x + lean, Math.min(124, y + l)); g.fill();
      }
      for (let i = 0; i < 50; i++) { const x = R() * T, y = R() * 80; g.strokeStyle = grey(1, 0.6); g.lineWidth = 2.5; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (R() - 0.5) * 8, y + 16); g.stroke(); }
    },
    stone() {
      fill(0.55);
      for (let r = 0; r < 6; r++) for (let x = -(r % 2) * 16; x < T; x += 32) {
        const y = r * 21.33, v = 0.8 + R() * 0.2;
        g.fillStyle = grey(v); g.beginPath(); g.roundRect ? g.roundRect(x + 1.5, y + 1.5, 29, 18.5, 4) : g.rect(x + 1.5, y + 1.5, 29, 18.5); g.fill();
        g.fillStyle = grey(1, 0.5); g.fillRect(x + 4, y + 2.5, 22, 3);
        g.fillStyle = grey(0.5, 0.35); g.fillRect(x + 3, y + 16, 26, 4);
      }
      mottle(60, 0.7, 1, 5, 0.2);
    },
    roof() {
      fill(0.6);
      for (let r = 7; r >= 0; r--) for (let x = -(r % 2) * 8; x < T + 8; x += 16) {
        const y = r * 16, v = 0.78 + R() * 0.22;
        g.fillStyle = grey(0.5); g.beginPath(); g.ellipse(x, y + 12, 9, 10, 0, 0, TAU); g.fill();
        g.fillStyle = grey(v); g.beginPath(); g.ellipse(x, y + 10, 8, 9, 0, 0, TAU); g.fill(); g.fillRect(x - 8, y - 4, 16, 14);
        dab(x - 2, y + 8, 3, 5, 0, grey(1, 0.35));
      }
    },
    wood() {
      for (let i = 0; i < 6; i++) { g.fillStyle = grey(0.78 + R() * 0.2); g.fillRect(i * 21.33, 0, 22, T); g.fillStyle = grey(0.5); g.fillRect(i * 21.33, 0, 2, T); }
      for (let i = 0; i < 70; i++) { g.fillStyle = grey(R() < 0.5 ? 0.6 : 1, 0.25); g.fillRect(R() * T, R() * T, 1.5, 10 + R() * 30); }
    },
    thatch() {
      fill(0.75);
      for (let r = 0; r < 5; r++) for (let i = 0; i < 70; i++) { const x = R() * T, y = r * 26 + R() * 8; g.strokeStyle = grey(0.62 + R() * 0.38); g.lineWidth = 2.4; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (R() - 0.5) * 6, y + 24 + R() * 8); g.stroke(); }
    },
    plaster() { fill(0.92); mottle(120, 0.75, 1, 9, 0.3); },
    grain() {
      for (let i = 0; i < 46; i++) {
        const x = 8 + R() * 112, top = 14 + R() * 50, lean = (R() - 0.5) * 18;
        g.strokeStyle = grey(0.62 + R() * 0.2); g.lineWidth = 2.6; g.beginPath(); g.moveTo(x, 126); g.lineTo(x + lean, top + 14); g.stroke();
        dab(x + lean, top + 8, 4.2, 11, lean * 0.03, grey(0.85 + R() * 0.15));
      }
      g.fillStyle = grey(0.62); g.fillRect(6, 96, 116, 30);
    },
    grass() {
      for (let i = 0; i < 26; i++) {
        const x = 14 + R() * 100, top = 16 + R() * 60, lean = (R() - 0.5) * 40;
        g.fillStyle = grey(0.6 + R() * 0.4); g.beginPath(); g.moveTo(x - 5, 126); g.quadraticCurveTo(x, 80, x + lean, top); g.quadraticCurveTo(x + 6, 80, x + 5, 126); g.fill();
      }
    },
    rock() {
      fill(0.85);
      for (let i = 0; i < 40; i++) {
        const x = R() * T, y = R() * T, s = 10 + R() * 22;
        g.fillStyle = grey(0.68 + R() * 0.32, 0.7); g.beginPath();
        for (let k = 0; k < 5; k++) g.lineTo(x + Math.cos(k * 1.26) * s * (0.6 + R() * 0.5), y + Math.sin(k * 1.26) * s * (0.6 + R() * 0.5));
        g.fill();
      }
      for (let i = 0; i < 10; i++) { let x = R() * T, y = R() * T; g.strokeStyle = grey(0.5, 0.5); g.lineWidth = 1.6; g.beginPath(); g.moveTo(x, y); for (let k = 0; k < 4; k++) g.lineTo((x += (R() - 0.5) * 20), (y += 10)); g.stroke(); }
    },
    cloth() {
      fill(0.9);
      for (let i = 0; i < 8; i++) { g.fillStyle = grey(i % 2 ? 1 : 0.72, 0.5); g.fillRect(i * 16, 0, 16, T); }
      g.fillStyle = grey(1); g.fillRect(0, 0, T, 10); g.fillRect(0, 0, 10, T); g.fillRect(118, 0, 10, T);
      dab(64, 56, 22, 22, 0, grey(1));
    },
    bark() {
      fill(0.8);
      for (let i = 0; i < 60; i++) { g.fillStyle = grey(R() < 0.6 ? 0.55 : 1, 0.5); g.fillRect(R() * T, R() * T, 3 + R() * 4, 14 + R() * 30); }
    },
    door() {
      fill(0.95);
      g.fillStyle = grey(0.12); g.beginPath(); g.moveTo(24, 128); g.lineTo(24, 56); g.arc(64, 56, 40, Math.PI, 0); g.lineTo(104, 128); g.fill();
    },
    dark() { fill(0.9); mottle(200, 0.6, 1, 6, 0.4); },
  };
  for (const name of TILES) {
    const [x, y] = tileAt(name);
    g.save(); g.beginPath(); g.rect(x, y, T, T); g.clip(); g.translate(x, y); paint[name](); g.restore();
  }
  // bleed colour under the cut-outs so that mipmaps keep no dark fringe
  const img = g.getImageData(0, 0, N, N), d = img.data;
  for (let i = 0; i < d.length; i += 4) if (d[i + 3] < 200) { const k = d[i + 3] / 255; for (let j = 0; j < 3; j++) d[i + j] = d[i + j] * k + 190 * (1 - k); }
  return img;
}

// ---------------------------------------------------------------- builder
class Craft {
  constructor(name, seed = 1) {
    this.name = name; this.R = rng(seed * 31 + name.length);
    this.p = []; this.n = []; this.t = []; this.c = []; this.f = []; this.i = [];
    this.at = {}; this.M = null;
    this.mat("plain", [1, 1, 1]);
  }
  // tile, colour, and fx: sway, glow, leaf, snow
  mat(tile, col, fx = {}) {
    this.tile = tileAt(tile); this.col = typeof col === "number" ? hex(col) : col;
    this.fx = [fx.sway || 0, fx.glow || 0, fx.leaf || 0, fx.snow ?? 0.8];
    this.shade = fx.shade || null;
    return this;
  }
  // Runs fn with everything it builds moved, turned and scaled.
  group(o, fn) {
    const prev = this.M, c = Math.cos(o.yaw || 0), s = Math.sin(o.yaw || 0), k = o.s || 1, [ox, oy, oz] = o.at || [0, 0, 0];
    const cl = Math.cos(o.lean || 0), sl = Math.sin(o.lean || 0), ct = Math.cos(o.tip || 0), st = Math.sin(o.tip || 0);
    const rot = (v) => {
      let [x, y, z] = v;
      [x, y] = [x * cl - y * sl, x * sl + y * cl];
      [y, z] = [y * ct - z * st, y * st + z * ct];
      return [x * c + z * s, y, -x * s + z * c];
    };
    const own = { p: (v) => add(rot(v).map((q) => q * k), [ox, oy, oz]), n: rot };
    this.M = prev ? { p: (v) => prev.p(own.p(v)), n: (v) => prev.n(own.n(v)) } : own;
    fn();
    this.M = prev;
    return this;
  }
  v(p, n, u, v, col = this.col, fx = this.fx) {
    if (this.shade) col = this.shade(col, p, n);
    if (typeof fx === "function") fx = fx(p);
    if (this.M) { p = this.M.p(p); n = this.M.n(n); }
    this.p.push(p[0], p[1], p[2]); this.n.push(n[0], n[1], n[2]);
    this.t.push((this.tile[0] + 3 + clamp(u) * (T - 6)) / N, (this.tile[1] + 3 + clamp(v) * (T - 6)) / N);
    this.c.push(col[0], col[1], col[2]); this.f.push(fx[0], fx[1], fx[2], fx[3]);
    return this.p.length / 3 - 1;
  }
  // A flat face through 3 or 4 corners, turned away from `inside`.
  face(P, inside, uv, col, fx) {
    let n = norm(cross(sub(P[1], P[0]), sub(P[2], P[0])));
    uv ||= P.length === 4 ? [[0, 1], [1, 1], [1, 0], [0, 0]] : [[0, 1], [1, 1], [0.5, 0]];
    let order = P.map((_, i) => i);
    if (inside) { const m = P.reduce((s, q) => add(s, q, 1 / P.length), [0, 0, 0]); if (dot(n, sub(m, inside)) < 0) { n = n.map((q) => -q); order.reverse(); } }
    const ids = order.map((i) => this.v(P[i], n, uv[i][0], uv[i][1], Array.isArray(col?.[0]) ? col[i] : col || this.col, fx));
    this.i.push(ids[0], ids[1], ids[2]);
    if (ids.length === 4) this.i.push(ids[0], ids[2], ids[3]);
    return this;
  }
  box(x, y, z, w, h, d, o = {}) {
    const a = w / 2, b = d / 2, t = o.taper ?? 1, mid = [x, y + h / 2, z];
    const L = [[x - a, y, z + b], [x + a, y, z + b], [x + a, y, z - b], [x - a, y, z - b]];
    const H = [[x - a * t, y + h, z + b * t], [x + a * t, y + h, z + b * t], [x + a * t, y + h, z - b * t], [x - a * t, y + h, z - b * t]];
    const lo = mul(this.col, o.lo ?? 0.72), hi = this.col;
    for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; this.face([L[i], L[j], H[j], H[i]], mid, null, [lo, lo, hi, hi]); }
    if (o.top !== false) this.face([H[0], H[1], H[2], H[3]], mid);
    return this;
  }
  // A beam between two points.
  beam(a, b, w, d = w) {
    const f = norm(sub(b, a)), r = norm(cross(f, Math.abs(f[1]) > 0.9 ? [1, 0, 0] : [0, 1, 0])), u = cross(r, f);
    const C = (p) => [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([i, j]) => add(add(p, r, (i * w) / 2), u, (j * d) / 2));
    const A = C(a), B = C(b), mid = add(a, sub(b, a), 0.5);
    for (let i = 0; i < 4; i++) { const j = (i + 1) % 4; this.face([A[i], A[j], B[j], B[i]], mid); }
    this.face(B, mid); this.face(A, mid);
    return this;
  }
  // profile [[r, y], ...] from the bottom up, turned about y at (x, z).
  lathe(x, z, prof, seg, o = {}) {
    const y0 = o.y || 0, ph = o.ph ?? Math.PI / seg, jit = o.jit || 0, sz = o.sz || 1;
    const J = Array.from({ length: seg }, () => 1 + (this.R() - 0.5) * 2 * jit);
    const P = (i, j) => { const a = ph + (j / seg) * TAU, [r, y] = prof[i], k = r * J[j % seg] * (o.jj ? 1 + (this.R() - 0.5) * o.jj : 1); return [x + Math.cos(a) * k, y0 + y, z + Math.sin(a) * k * sz]; };
    const G = prof.map((_, i) => Array.from({ length: seg }, (_, j) => P(i, j)));
    const at = (i, j) => G[i][j % seg];
    const lo = prof[0][1], hi = prof[prof.length - 1][1], span = hi - lo || 1;
    const colAt = (i, j) => (o.col ? o.col(i, j % seg, (prof[i][1] - lo) / span) : mul(this.col, (o.lo ?? 0.75) + (1 - (o.lo ?? 0.75)) * ((prof[i][1] - lo) / span)));
    for (let i = 0; i < prof.length - 1; i++) {
      const dr = prof[i + 1][0] - prof[i][0], dy = prof[i + 1][1] - prof[i][1];
      const v0 = o.v ? o.v[1] : 1 - (prof[i][1] - lo) / span, v1 = o.v ? o.v[0] : 1 - (prof[i + 1][1] - lo) / span;
      const rep = o.rep || 1;
      for (let j = 0; j < seg; j++) {
        const a = at(i, j), b = at(i, j + 1), c = at(i + 1, j + 1), d = at(i + 1, j);
        const u0 = ((j * rep) / seg) % 1, u1 = u0 + rep / seg > 1.001 ? 1 : u0 + rep / seg;
        if (o.flat) {
          const mid = [x, (a[1] + c[1]) / 2 - (dy === 0 ? 1 : 0) + (Math.abs(dy) < Math.abs(dr) ? -0.5 * Math.sign(-dr || 1) : 0), z];
          const k = o.vary ? 1 + (this.R() - 0.5) * o.vary : 1;
          const c0 = mul(colAt(i, j), k), c1 = mul(colAt(i + 1, j), k);
          const uv = [[u0, v0], [u1, v0], [u1, v1], [u0, v1]];
          if (prof[i + 1][0] === 0) this.face([a, b, c], mid, [uv[0], uv[1], uv[2]], [c0, c0, c1], o.fx);
          else if (prof[i][0] === 0) this.face([a, c, d], mid, [uv[0], uv[2], uv[3]], [c0, c1, c1], o.fx);
          else this.face([a, b, c, d], mid, uv, [c0, c0, c1, c1], o.fx);
          continue;
        }
        const N_ = (jj, p) => { if (o.nrm) return o.nrm(p, i); const an = ph + (jj / seg) * TAU; return norm([Math.cos(an) * dy, -dr, Math.sin(an) * dy]); };
        const A = this.v(a, N_(j, a), u0, v0, colAt(i, j), o.fx), B = this.v(b, N_(j + 1, b), u1, v0, colAt(i, j + 1), o.fx);
        const C = this.v(c, N_(j + 1, c), u1, v1, colAt(i + 1, j + 1), o.fx), D = this.v(d, N_(j, d), u0, v1, colAt(i + 1, j), o.fx);
        // wound so that the outside faces out
        this.i.push(A, C, B, A, D, C);
      }
    }
    return this;
  }
  // A lumpy ball.
  blob(c, r, o = {}) {
    const seg = o.seg || 7, rings = o.rings || 4, s = o.s || [1, 1, 1], rough = o.rough ?? 0.15;
    const G = [];
    for (let i = 0; i <= rings; i++) {
      const t = (i / rings) * Math.PI, row = [];
      for (let j = 0; j < seg; j++) {
        const a = (j / seg) * TAU + (i % 2) * (Math.PI / seg), k = i === 0 || i === rings ? 1 : 1 + (this.R() - 0.5) * 2 * rough;
        const n = [Math.sin(t) * Math.cos(a), -Math.cos(t), Math.sin(t) * Math.sin(a)];
        let p = [c[0] + n[0] * r * k * s[0], c[1] + n[1] * r * k * s[1], c[2] + n[2] * r * k * s[2]];
        if (o.floor !== undefined) p[1] = Math.max(o.floor, p[1]);
        row.push({ p, n });
      }
      G.push(row);
    }
    const colOf = (q) => (o.col ? o.col(q.n, q.p) : mul(this.col, 0.7 + 0.3 * (q.n[1] * 0.5 + 0.5)));
    for (let i = 0; i < rings; i++) for (let j = 0; j < seg; j++) {
      const a = G[i][j], b = G[i][(j + 1) % seg], cc = G[i + 1][(j + 1) % seg], d = G[i + 1][j];
      const u0 = (j % 3) / 3, u1 = u0 + 1 / 3, v0 = 1 - i / rings, v1 = 1 - (i + 1) / rings;
      const tris = [];
      if (i > 0) tris.push([[a, u0, v0], [cc, u1, v1], [b, u1, v0]]);
      if (i < rings - 1) tris.push([[a, u0, v0], [d, u0, v1], [cc, u1, v1]]);
      for (const tr of tris) {
        if (o.flat) {
          const k = 1 + (this.R() - 0.5) * (o.vary ?? 0.15);
          let n = norm(cross(sub(tr[1][0].p, tr[0][0].p), sub(tr[2][0].p, tr[0][0].p)));
          const col = mul(colOf({ n, p: tr[0][0].p }), k);
          this.face(tr.map((q) => q[0].p), c, tr.map((q) => [q[1], q[2]]), col, o.fx);
        } else for (const [q, u, v] of tr) this.i.push(this.v(q.p, o.nrm ? o.nrm(q.p, q.n) : q.n, u, v, colOf(q), o.fx));
      }
    }
    return this;
  }
  // A card about c spanning half axes r and u.
  card(c, r, u, n, col, fx, col2 = col) {
    const A = this.v(add(add(c, r, -1), u, -1), n, 0, 1, col2, fx), B = this.v(add(add(c, r, 1), u, -1), n, 1, 1, col2, fx);
    const C = this.v(add(add(c, r, 1), u, 1), n, 1, 0, col, fx), D = this.v(add(add(c, r, -1), u, 1), n, 0, 0, col, fx);
    this.i.push(A, B, C, A, C, D);
    return this;
  }
  // A gabled roof whose ridge runs along x.
  gable(x, y, z, w, d, h, over = 0.12, wall) {
    const a = w / 2 + over, b = d / 2 + over, mid = [x, y, z], e = y - over * (h / (d / 2));
    const lo = mul(this.col, 0.8), hi = this.col;
    for (const s of [1, -1]) this.face([[x - a * s, e, z + b * s], [x + a * s, e, z + b * s], [x + a * s, y + h, z], [x - a * s, y + h, z]], mid, null, [lo, lo, hi, hi]);
    if (wall) for (const s of [1, -1]) this.face([[x + (s * w) / 2, y, z + d / 2], [x + (s * w) / 2, y, z - d / 2], [x + (s * w) / 2, y + h, z]], mid, null, wall);
    return this;
  }
  mark(k, x, y, z) { this.at[k] = this.M ? this.M.p([x, y, z]) : [x, y, z]; return this; }

  done() {
    const n = this.p.length / 3, lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
    const pos = new Float32Array(this.p), nrm = new Int8Array(n * 4), uv = new Uint16Array(n * 2), col = new Uint8Array(n * 4), fx = new Uint8Array(n * 4);
    for (let i = 0; i < n; i++) {
      for (let k = 0; k < 3; k++) {
        const v = pos[i * 3 + k]; if (v < lo[k]) lo[k] = v; if (v > hi[k]) hi[k] = v;
        nrm[i * 4 + k] = Math.round(clamp(this.n[i * 3 + k], -1, 1) * 127);
        col[i * 4 + k] = Math.round(clamp(this.c[i * 3 + k]) * 255);
      }
      col[i * 4 + 3] = 255;
      uv[i * 2] = Math.round(this.t[i * 2] * 65535); uv[i * 2 + 1] = Math.round(this.t[i * 2 + 1] * 65535);
      for (let k = 0; k < 4; k++) fx[i * 4 + k] = Math.round(clamp(this.f[i * 4 + k]) * 255);
    }
    return { name: this.name, at: this.at, box: [lo, hi], pos, nrm, uv, col, fx, index: n > 65535 ? new Uint32Array(this.i) : new Uint16Array(this.i) };
  }
}

// ---------------------------------------------------------------- nature
const BARK = hex(0x6e4a2e);
const swayBy = (h, k = 1, leaf = 1, snow = 0.6) => (p) => [clamp(p[1] / h) * k, 0, leaf, snow];

// A crown of leaf clumps: [x, y, z, r].
function crown(m, clumps, dark, light, h, cards = 7, tile = "leaf", seg = 6) {
  const mid = clumps.reduce((s, c) => add(s, c, 1 / clumps.length), [0, 0, 0]);
  const low = Math.min(...clumps.map((c) => c[1] - c[3])), high = Math.max(...clumps.map((c) => c[1] + c[3]));
  const fx = swayBy(h, 0.8);
  const tone = (p, n) => mix(dark, light, clamp(((p[1] - low) / (high - low)) * 0.7 + n[1] * 0.35 + 0.05 + (m.R() - 0.5) * 0.2));
  const nrm = (c) => (p) => norm(add(norm(sub(p, c)), norm(sub(p, [mid[0], mid[1] - 0.3, mid[2]])), 0.9));
  for (const [x, y, z, r] of clumps) {
    const c = [x, y, z], N_ = nrm(c);
    m.mat("dark", dark, { leaf: 1 });
    m.blob(c, r * (cards < 5 ? 0.86 : 0.78), { seg, rings: 3, rough: 0.14, nrm: (p) => N_(p), col: (n, p) => mul(tone(p, n), cards < 5 ? 0.9 : 0.78), fx });
    m.mat(tile, light, { leaf: 1 });
    for (let i = 0; i < cards; i++) {
      const t = 1 - ((i + 0.5) / cards) * 1.6, a = i * 2.4 + m.R(), q = Math.sqrt(Math.max(0, 1 - t * t));
      const d = [Math.cos(a) * q, t, Math.sin(a) * q], p = add(c, d, r * 0.72);
      const face = norm(add(d, [(m.R() - 0.5) * 0.8, 0.3 + (m.R() - 0.5) * 0.5, (m.R() - 0.5) * 0.8]));
      const rr = norm(cross(face, Math.abs(face[1]) > 0.95 ? [1, 0, 0] : [0, 1, 0])), uu = cross(rr, face), s = r * (cards < 5 ? 0.95 : 0.72);
      const n = N_(p), col = tone(p, n);
      m.card(p, rr.map((v) => v * s), uu.map((v) => v * s), n, mul(col, 1.08), fx, mul(col, 0.86));
    }
  }
}
function trunk(m, h, r = 0.16, col = BARK, seg = 5) {
  m.mat("bark", col);
  m.lathe(0, 0, [[r * 1.5, -0.15], [r, 0.25], [r * 0.7, h]], seg, { lo: 0.7 });
}
function broadleaf(name, seed, dark, light, o = {}) {
  const m = new Craft(name, seed), R = m.R, w = o.w || 1, h = o.h || 2.2, far = !!o.far;
  if (far) { m.mat("bark", o.bark || BARK); m.lathe(0, 0, [[0.18, -0.15], [0.12, h * 0.5]], 4, { lo: 0.7 }); }
  else trunk(m, h * 0.55, o.trunk || 0.17, o.bark || BARK, 6);
  const cy = h * 0.62, clumps = [[0, cy + 0.25 * (h / 2.2), 0, 0.62 * w]];
  const n = far ? 3 : o.n || 5;
  for (let i = 0; i < n; i++) { const a = (i / n) * TAU + R() * 0.6, d = 0.5 * w; clumps.push([Math.cos(a) * d, cy - 0.12 + R() * 0.3, Math.sin(a) * d, (0.42 + R() * 0.12) * w * (far ? 1.15 : 1)]); }
  if (!far) { m.mat("bark", o.bark || BARK); for (let i = 1; i < 4; i++) m.beam([0, h * 0.35, 0], [clumps[i][0] * 0.8, clumps[i][1] - 0.1, clumps[i][2] * 0.8], 0.1); }
  crown(m, clumps, hex(dark), hex(light), h, far ? 3 : 7, "leaf", far ? 5 : 6);
  return m.done();
}
function conifer(name, seed, dark, light, o = {}) {
  const m = new Craft(name, seed), h = o.h || 2.6, w = o.w || 0.7, tiers = o.far ? 3 : 4, seg = o.far ? 6 : 8;
  const D = hex(dark), L = hex(light), SNOW = hex(0xf2f6ff), fx = swayBy(h, 0.5, 1, o.snow ? 0 : 0.7);
  m.mat("bark", BARK); m.lathe(0, 0, [[0.16, -0.15], [0.1, 0.8]], 4, { lo: 0.7 });
  for (let i = 0; i < tiers; i++) {
    const t = i / tiers, y = 0.45 + t * (h - 0.75), r = w * (1 - t * 0.72), th = ((h - 0.45) / tiers) * 1.7;
    const top = Math.min(h, y + th);
    m.mat("bough", L, { leaf: 1 });
    const base = mix(D, L, 0.25 + t * 0.5);
    m.lathe(0, 0, [[r, y], [r * 0.55, y + (top - y) * 0.45], [0.02, top]], seg, {
      ph: i * 0.7, jit: 0.16, fx, rep: 2, v: [0.05, 0.95],
      col: (k, j) => (o.snow && o.far && k > 0 ? mix(SNOW, k === 1 ? L : hex(0xc8d8f4), k === 1 ? 0.35 + (j % 2) * 0.3 : 0.3) : k === 0 ? mul(base, 0.8) : mix(base, L, 0.6)),
      nrm: (p) => norm([p[0], 0.55 * r + 0.15, p[2]]),
    });
    if (o.snow && !o.far) {
      m.mat("plain", SNOW, { leaf: 1, snow: 0 });
      m.lathe(0, 0, [[r * 0.66, y + (top - y) * 0.4], [r * 0.42, y + (top - y) * 0.62], [0.02, top + 0.03]], seg, { ph: i * 0.7, jit: 0.1, fx, col: (k) => (k ? SNOW : hex(0xd0dcf4)), nrm: (p) => norm([p[0], 0.6, p[2]]) });
    }
    if (!o.far) { m.mat("dark", mul(D, 0.6), { leaf: 1 }); m.lathe(0, 0, [[0.05, y + 0.12], [r * 0.85, y + 0.06]], 6, { fx }); }
  }
  return m.done();
}
function bare(name, seed, col) {
  const m = new Craft(name, seed), R = m.R;
  trunk(m, 1.5, 0.1, hex(col), 5);
  m.mat("plain", hex(col), { sway: 0.3 });
  for (let i = 0; i < 7; i++) {
    const a = i * 2.4, y = 0.8 + i * 0.12, e = [Math.cos(a) * 0.6, y + 0.5 + R() * 0.4, Math.sin(a) * 0.6];
    m.beam([0, y, 0], e, 0.06);
    m.beam(add([0, y, 0], sub(e, [0, y, 0]), 0.6), add(e, [Math.cos(a + 1) * 0.3, 0.2, Math.sin(a + 1) * 0.3]), 0.035);
  }
  return m.done();
}
function shrub(name, seed, dark, light, tile = "leaf", o = {}) {
  const m = new Craft(name, seed);
  crown(m, [[0, 0.3, 0, 0.36], [0.25, 0.22, 0.1, 0.26], [-0.22, 0.22, -0.05, 0.27]], hex(dark), hex(light), 0.7, o.cards || 3, tile);
  return m.done();
}
function tuft(name, seed, tile, dark, light, w = 0.25, h = 0.3, n = 3) {
  const m = new Craft(name, seed);
  m.mat(tile, light, { leaf: 1 });
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI + m.R() * 0.5, c = [(m.R() - 0.5) * w * 0.6, h / 2 - 0.02, (m.R() - 0.5) * w * 0.6];
    m.card(c, [Math.cos(a) * w, 0, Math.sin(a) * w], [0, h / 2, 0], [0, 1, 0], hex(light), (p) => [p[1] > 0.1 ? 0.8 : 0, 0, 1, 0], hex(dark));
  }
  return m;
}
function flowers(name, seed, cols) {
  const m = tuft(name, seed, "grass", 0x3e6a24, 0x8ab040, 0.35, 0.22, 3);
  for (let i = 0; i < 9; i++) {
    const a = m.R() * TAU, r = m.R() * 0.38, x = Math.cos(a) * r, z = Math.sin(a) * r, y = 0.16 + m.R() * 0.12;
    m.mat("plain", cols[i % cols.length], { sway: 0.6, glow: 0.15, leaf: 1 });
    m.lathe(x, z, [[0.06, y], [0, y + 0.04]], 4, { lo: 1 });
  }
  return m.done();
}

// ---------------------------------------------------------------- stone and timber
const STONE = hex(0xb4ab9c), STONE2 = hex(0x9a9288), BLUE = hex(0x3a62c8), GOLD = hex(0xe8b84a), WOOD = hex(0x8a5a34), DARKWOOD = hex(0x5a3a22), LAMP = hex(0xffb850), IRON = hex(0x3a3c46);

function tower(m, x, z, r, h, roofH, wall, roof, o = {}) {
  const seg = o.seg || 10, y = o.y || 0;
  m.mat("stone", wall);
  m.lathe(x, z, [[r * 1.12, -0.15], [r, 0.3], [r * 0.95, h * 0.5], [r * 0.93, h]], seg, { y, rep: 2, v: [0, 1], lo: 0.7 });
  m.lathe(x, z, [[r * 0.93, h], [r * 1.14, h + 0.08], [r * 1.14, h + 0.24], [r * 0.9, h + 0.24]], seg, { y, rep: 2, lo: 0.85 });
  if (roof) {
    m.mat("roof", roof, { snow: 0.7 });
    const prof = o.spire ? [[r * 1.2, h + 0.2], [r * 0.62, h + 0.2 + roofH * 0.3], [r * 0.25, h + 0.2 + roofH * 0.65], [0, h + 0.2 + roofH]] : [[r * 1.28, h + 0.18], [r * 0.8, h + 0.18 + roofH * 0.35], [r * 0.35, h + 0.18 + roofH * 0.72], [0, h + 0.18 + roofH]];
    m.lathe(x, z, prof, seg, { y, rep: 2, lo: 0.75, v: [0, 1] });
    m.mat("plain", o.tip || GOLD, { glow: o.tipGlow || 0.1 });
    m.lathe(x, z, [[0.05, h + roofH + 0.05], [0.08, h + roofH + 0.2], [0, h + roofH + 0.5]], 5, { y, lo: 1 });
  } else {
    m.mat("stone", wall);
    for (let i = 0; i < 6; i++) { const a = (i / 6) * TAU; m.group({ at: [x + Math.cos(a) * r, y + h + 0.22, z + Math.sin(a) * r], yaw: -a }, () => m.box(0, 0, 0, 0.16, 0.18, 0.22)); }
  }
  if (o.win !== false) for (const a of o.wins || [Math.PI / 2]) {
    const wx = x + Math.cos(a) * r * 0.95, wz = z + Math.sin(a) * r * 0.95;
    m.mat("plain", o.win || LAMP, { glow: 1, snow: 0 });
    m.group({ at: [wx, y + h * (o.winAt || 0.68), wz], yaw: Math.PI / 2 - a }, () => m.box(0, 0, 0, 0.12, 0.26, 0.06, { lo: 1 }));
  }
}
function merlons(m, x0, x1, y, z, col, step = 0.36) {
  m.mat("stone", col);
  const n = Math.max(1, Math.round((x1 - x0) / step));
  for (let i = 0; i < n; i++) m.box(x0 + ((i + 0.5) / n) * (x1 - x0), y, z, ((x1 - x0) / n) * 0.55, 0.2, 0.16);
}
function pennant(m, x, y, z, col, len = 0.6) {
  m.mat("wood", DARKWOOD); m.beam([x, y - 0.2, z], [x, y + 0.7, z], 0.04);
  m.mat("cloth", col, { snow: 0 });
  const fx = (p) => [clamp((p[0] - x) / len) * 1.0, 0, 0, 0];
  const A = [x, y + 0.68, z], B = [x, y + 0.4, z], C = [x + len * 0.5, y + 0.66, z + 0.05], D = [x + len * 0.5, y + 0.44, z + 0.05], E = [x + len, y + 0.52, z];
  m.face([B, D, C, A], null, null, null, fx); m.face([D, E, C], null, null, null, fx);
}
function doorway(m, x, y, z, w, h, col = hex(0x2a1a12), glow = 0) {
  m.mat("plain", col, { glow, snow: 0 });
  const P = [[x - w / 2, y, z], [x + w / 2, y, z], [x + w / 2, y + h * 0.65, z], [x - w / 2, y + h * 0.65, z]], back = [x, y + h / 2, z - 1];
  m.face(P, back);
  const arc = (k) => [x + Math.cos((k / 6) * Math.PI) * (w / 2), y + h * 0.65 + Math.sin((k / 6) * Math.PI) * h * 0.35, z];
  for (let k = 0; k < 6; k++) m.face([[x, y + h * 0.65, z], arc(k), arc(k + 1)], back);
}

function castle(name, o = {}) {
  const m = new Craft(name, 5), wall = o.wall || STONE, roof = o.roof || BLUE, win = o.win || LAMP, k = o.tall || 1;
  const T_ = { win, spire: o.spire, tip: o.tip, tipGlow: o.tipGlow, wins: [Math.PI / 2, 0, Math.PI] };
  // keep
  m.mat("stone", wall);
  m.box(0, -0.15, -1.9, 1.9, 2.3 * k, 1.5);
  m.mat("roof", roof); m.gable(0, 2.15 * k, -1.9, 1.9, 1.5, 1.0, 0.12, wall);
  tower(m, 0, -2.1, 0.55, 3.1 * k, 1.5 * k, wall, roof, T_);
  tower(m, -0.95, -2.6, 0.36, 2.5 * k, 1.1 * k, wall, roof, T_);
  tower(m, 0.95, -2.6, 0.36, 2.7 * k, 1.1 * k, wall, roof, T_);
  // curtain
  m.mat("stone", wall);
  m.box(-1.05, -0.15, -0.75, 1.1, 1.45, 0.4); m.box(1.05, -0.15, -0.75, 1.1, 1.45, 0.4);
  m.box(-1.6, -0.15, -1.7, 0.4, 1.45, 2.0); m.box(1.6, -0.15, -1.7, 0.4, 1.45, 2.0); m.box(0, -0.15, -2.75, 3.2, 1.45, 0.4);
  merlons(m, -1.6, -0.5, 1.3, -0.62, wall); merlons(m, 0.5, 1.6, 1.3, -0.62, wall);
  m.mat("stone", wall); m.box(0, 1.05, -0.75, 1.2, 0.75, 0.55); merlons(m, -0.6, 0.6, 1.8, -0.55, wall, 0.3);
  m.mat("stone", mul(wall, 0.85)); m.box(0, -0.15, -1.1, 1.1, 1.4, 0.9);
  doorway(m, 0, 0.1, -0.63, 0.8, 1.1, o.door || hex(0x4a2e1c), o.doorGlow || 0);
  tower(m, -0.68, -0.6, 0.3, 1.9, 0.9 * k, wall, roof, { ...T_, seg: 8, wins: [Math.PI / 2] });
  tower(m, 0.68, -0.6, 0.3, 1.9, 0.9 * k, wall, roof, { ...T_, seg: 8, wins: [Math.PI / 2] });
  tower(m, -1.65, -0.8, 0.42, 2.0 * k, 1.2 * k, wall, roof, T_);
  tower(m, 1.65, -0.8, 0.42, 2.0 * k, 1.2 * k, wall, roof, T_);
  tower(m, -1.65, -2.75, 0.38, 1.9 * k, 1.0 * k, wall, roof, { ...T_, win: false });
  tower(m, 1.65, -2.75, 0.38, 1.9 * k, 1.0 * k, wall, roof, { ...T_, win: false });
  // steps
  m.mat("stone", mul(wall, 0.95));
  for (let i = 0; i < 3; i++) m.box(0, -0.15, -0.1 - i * 0.16, 1.2, 0.2 + i * 0.07, 0.3);
  if (o.spire) {
    // horns of black stone
    m.mat("rock", mul(wall, 0.8), { snow: 0.3 });
    for (const [x, z, h, l] of [[-2.1, -1.6, 2.2, 0.25], [2.1, -1.7, 2.5, -0.25], [-0.5, -3.1, 3.6, 0.12], [0.6, -3.0, 3.2, -0.15], [-1.3, -1.6, 2.8, 0.1], [1.3, -1.5, 3.0, -0.1]])
      m.group({ at: [x, 0, z], lean: l }, () => m.lathe(0, 0, [[0.3, -0.2], [0.2, h * 0.5], [0, h]], 5, { flat: true, vary: 0.3 }));
    for (const [x, y, z] of [[-0.5, 1.3, -1.13], [0.5, 1.3, -1.13], [0, 2.6, -1.53], [-1.65, 0.7, -0.38], [1.65, 0.7, -0.38], [0, 1.35, -0.46]]) { m.mat("plain", win, { glow: 1, snow: 0 }); m.box(x, y * k, z, 0.16, 0.4, 0.06, { lo: 1 }); }
  } else {
    for (const x of [-1.15, 1.15]) { m.mat("cloth", roof, { sway: 0.2, snow: 0 }); m.face([[x - 0.16, 0.45, -0.53], [x + 0.16, 0.45, -0.53], [x + 0.16, 1.2, -0.53], [x - 0.16, 1.2, -0.53]], [x, 0.8, -2]); }
    for (const x of [-0.5, 0.5]) { m.mat("plain", win, { glow: 1, snow: 0 }); m.box(x, 1.5, -1.14, 0.18, 0.36, 0.05, { lo: 1 }); }
    pennant(m, 0, 3.1 * k + 1.5 * k + 0.5, -2.1, hex(0xc83a2a));
  }
  m.mark("torch", -0.62, 0.9, -0.28).mark("torch1", 0.62, 0.9, -0.28).mark("door", 0, 0.6, -0.6).mark("light", 0, 0, 0.4).mark("window", 0, 2.1 * k, -1.55).mark("window1", 1.65, 1.36 * k, -0.38);
  return m.done();
}

function cottage(name, seed, o = {}) {
  const m = new Craft(name, seed), wall = o.wall || hex(0xe8d8b8);
  m.mat("stone", STONE2); m.box(0, -0.15, 0, 1.7, 0.4, 1.3);
  m.mat(o.logs ? "wood" : "plaster", wall); m.box(0, 0.25, 0, 1.6, 0.85, 1.2);
  m.mat("wood", DARKWOOD);
  for (const [x, z] of [[-0.8, -0.6], [0.8, -0.6], [-0.8, 0.6], [0.8, 0.6]]) m.box(x, 0.2, z, 0.12, 0.95, 0.12);
  m.box(0, 1.05, 0, 1.7, 0.1, 1.3);
  m.mat(o.tile || "thatch", o.roof || hex(0xd8a850)); m.gable(0, 1.1, 0, 1.6, 1.2, 0.95, 0.2, wall);
  doorway(m, -0.3, 0.05, 0.615, 0.36, 0.7, DARKWOOD);
  m.mat("plain", LAMP, { glow: 1, snow: 0 }); m.box(0.35, 0.5, 0.61, 0.26, 0.26, 0.04, { lo: 1 }); m.box(0.81, 0.5, 0, 0.04, 0.26, 0.26, { lo: 1 });
  m.mat("stone", STONE2); m.box(0.45, 1.2, -0.3, 0.26, 1.0, 0.26);
  m.mark("smoke", 0.45, 2.25, -0.3).mark("window", 0.35, 0.63, 0.65).mark("light", 0, 0.05, 1.2);
  return m.done();
}
function mill() {
  const m = new Craft("mill", 3);
  m.mat("stone", STONE); m.lathe(0, 0, [[0.75, -0.15], [0.68, 0.6], [0.6, 1.2]], 10, { rep: 2, v: [0, 1] });
  m.mat("plaster", 0xe8d8b8); m.lathe(0, 0, [[0.62, 1.2], [0.52, 2.0]], 10);
  m.mat("thatch", 0xc89848); m.lathe(0, 0, [[0.7, 1.95], [0.4, 2.4], [0, 2.85]], 10, { rep: 2, v: [0, 1] });
  doorway(m, 0, 0, 0.72, 0.36, 0.65, DARKWOOD);
  m.mat("wood", DARKWOOD); m.beam([0, 1.62, 0.4], [0, 1.62, 0.92], 0.14);
  m.mark("hub", 0, 1.62, 0.92).mark("light", 0, 0.05, 1.2);
  return m.done();
}
function sails() {
  const m = new Craft("sails", 3);
  for (let i = 0; i < 4; i++) m.group({ lean: (i * Math.PI) / 2 }, () => {
    m.mat("wood", DARKWOOD, { snow: 0 }); m.box(0, 0, 0, 0.07, 1.1, 0.06);
    m.mat("cloth", 0xf0e4c8, { snow: 0 }); m.box(0.17, 0.3, 0, 0.28, 0.75, 0.03, { lo: 0.9 });
  });
  m.mat("wood", DARKWOOD); m.box(0, -0.1, 0, 0.2, 0.2, 0.14);
  return m.done();
}
function haystack(m, x, z, s = 1) {
  m.mat("thatch", 0xe0b050);
  m.lathe(x, z, [[0.36 * s, -0.05], [0.42 * s, 0.25 * s], [0.3 * s, 0.55 * s], [0, 0.8 * s]], 8, { lo: 0.7, rep: 2 });
}
function fenceRun(m, len, z = 0) {
  m.mat("wood", WOOD);
  for (const x of [-len / 2, 0, len / 2]) m.box(x, -0.1, z, 0.1, 0.8, 0.1);
  m.box(0, 0.25, z, len, 0.08, 0.05); m.box(0, 0.5, z, len, 0.08, 0.05);
}
function farm() {
  const m = new Craft("farm", 4);
  m.mat("plaster", 0x9a7040); m.box(0, -0.1, 0, 2.8, 0.14, 2.0);
  for (const [x, z, yaw, l] of [[0, -1, 0, 2.8], [-1.4, 0, Math.PI / 2, 2], [1.4, 0, Math.PI / 2, 2], [-0.8, 1, 0, 1.2]]) m.group({ at: [x, 0, z], yaw }, () => fenceRun(m, l));
  haystack(m, -0.6, -0.3, 1.1); haystack(m, 0.5, -0.4, 0.9); haystack(m, 0.7, 0.4, 0.7);
  return m.done();
}
function rocks(name, seed, list, col = 0x9c9284, moss) {
  const m = new Craft(name, seed), C = hex(col), M = moss && hex(moss);
  m.mat("rock", C);
  for (const [x, y, z, r, sy = 0.8] of list) m.blob([x, y, z], r, { seg: 6, rings: 4, s: [1, sy, 0.9], rough: 0.22, flat: true, floor: -0.12, col: (n) => (M && n[1] > 0.6 ? M : mul(C, 0.75 + 0.3 * (n[1] * 0.5 + 0.5))) });
  return m.done();
}
function columns(name, seed, n, w, h, col = 0x8c847c, top = 0x7a9a40) {
  const m = new Craft(name, seed), C = hex(col);
  for (let i = 0; i < n; i++) {
    const x = (i / Math.max(1, n - 1) - 0.5) * w, z = (m.R() - 0.5) * 0.5, hh = h * (0.65 + m.R() * 0.4), r = (w / n) * 0.85 + 0.12;
    m.mat("rock", mul(C, 0.85 + m.R() * 0.25));
    m.lathe(x, z, [[r * 1.1, -0.4], [r, hh * 0.6], [r * 0.92, hh]], 6, { flat: true, vary: 0.2, ph: m.R(), v: [0, 1] });
    m.mat("plaster", top ? hex(top) : mul(C, 1.1));
    m.lathe(x, z, [[r * 0.95, hh], [0, hh + 0.06]], 6, { flat: true, lo: 1 });
  }
  return m.done();
}
function spires(name, seed, col, glow, list) {
  const m = new Craft(name, seed), C = hex(col);
  for (const [x, z, r, h, l, yaw] of list) m.group({ at: [x, -0.1, z], yaw, lean: l }, () => {
    m.mat(glow ? "plain" : "rock", C, { glow, snow: glow ? 0 : 0.8 });
    m.lathe(0, 0, [[r, -0.1], [r * 0.85, h * 0.65], [0, h]], 5, { flat: true, vary: 0.35, col: (i) => (glow ? mix(mul(C, 0.6), mix(C, [1, 1, 1], 0.5), i / 2) : mul(C, 0.7 + i * 0.2)) });
  });
  if (glow) m.mark("glow", 0, list[0][3] * 0.45, 0);
  return m.done();
}
function mound(m, col, w, h, d, moss) {
  const C = hex(col), M = moss && hex(moss);
  m.mat("rock", C);
  const o = (x, y, z, r, s) => m.blob([x, y, z], r, { seg: 7, rings: 4, s, rough: 0.2, flat: true, floor: -0.2, col: (n) => (M && n[1] > 0.65 ? M : mul(C, 0.7 + 0.35 * (n[1] * 0.5 + 0.5))) });
  o(0, h * 0.3, -d * 0.8, w * 0.5, [1, (h / w) * 1.5, (d / w) * 1.1]);
  o(-w * 0.34, h * 0.25, -d * 0.35, w * 0.2, [1, 1.6, 1.4]);
  o(w * 0.34, h * 0.25, -d * 0.35, w * 0.2, [1, 1.6, 1.4]);
  o(0, h * 0.8, -d * 0.42, w * 0.3, [1.4, 0.55, 1.1]);
}
// A dark mouth set into rock, framed by boulders.
function mouth(m, col, z, w, h) {
  const C = hex(col);
  m.mat("rock", C);
  m.blob([0, h * 0.45, z - 0.75], 1, { seg: 8, rings: 4, s: [w * 1.05, h * 0.85, 0.8], rough: 0.12, flat: true, floor: -0.2 });
  doorway(m, 0, -0.05, z + 0.12, w, h, hex(0x140e10));
  m.mat("rock", mul(C, 1.05));
  for (let i = 0; i <= 6; i++) {
    const a = (i / 6) * Math.PI;
    m.blob([Math.cos(a) * w * 0.62, Math.sin(a) * h * 0.75 + h * 0.3, z + 0.08], 0.3 + m.R() * 0.08, { seg: 6, rings: 3, s: [1, 1.1, 0.9], rough: 0.2, flat: true });
  }
  for (const s of [-1, 1]) m.blob([s * w * 0.66, 0.1, z + 0.1], 0.32, { seg: 6, rings: 3, rough: 0.2, flat: true, floor: -0.15 });
}
function cave() {
  const m = new Craft("cave", 8);
  mound(m, 0x8e867a, 3, 2, 2.2, 0x6a8a38);
  mouth(m, 0x8e867a, -0.75, 1.0, 1.15);
  return m.done();
}
function mine() {
  const m = new Craft("mine", 9);
  mound(m, 0x8a6a58, 2.6, 2, 2.2);
  mouth(m, 0x8a6a58, -0.75, 1.0, 1.15);
  m.mat("wood", WOOD);
  m.box(-0.6, -0.1, -0.5, 0.18, 1.4, 0.18); m.box(0.6, -0.1, -0.5, 0.18, 1.4, 0.18); m.box(0, 1.2, -0.5, 1.6, 0.2, 0.22);
  m.mark("torch", -0.6, 0.9, -0.35).mark("torch1", 0.6, 0.9, -0.35);
  return m.done();
}
function camp() {
  const m = new Craft("camp", 10);
  m.mat("bark", 0x6a4a30);
  for (const s of [-1, 1]) for (let i = 0; i < 6; i++) { const x = s * (0.7 + i * 0.16), h = 1.9 - i * 0.15 + m.R() * 0.2; m.lathe(x, -0.2 - i * 0.15, [[0.11, -0.1], [0.1, h], [0, h + 0.3]], 5, { flat: true }); }
  m.beam([-1, 1.5, -0.2], [1, 1.5, -0.2], 0.2);
  m.mat("plain", 0xe8dcc0); m.blob([0, 1.8, -0.15], 0.22, { seg: 6, rings: 3 });
  for (const s of [-1, 1]) m.group({ at: [s * 0.15, 1.85, -0.15], lean: -s * 0.9 }, () => m.lathe(0, 0, [[0.07, 0], [0, 0.45]], 4));
  m.mat("cloth", 0xa82a20, { sway: 0.5 }); for (const s of [-1, 1]) m.face([[s * 0.9 - 0.15, 0.7, -0.1], [s * 0.9 + 0.15, 0.7, -0.1], [s * 0.9 + 0.15, 1.4, -0.1], [s * 0.9 - 0.15, 1.4, -0.1]], [s, 1, -2]);
  doorway(m, 0, 0, -0.9, 1.4, 1.4, hex(0x1a1010));
  m.mat("cloth", 0x7a5a40); m.lathe(0, -1.5, [[1.0, -0.1], [0, 1.7]], 6, { flat: true });
  m.mark("torch", -1.0, 1.1, 0.3);
  return m.done();
}
function forge(name, s) {
  const m = new Craft(name, 11);
  m.group({ s }, () => {
    m.mat("stone", 0x8a7a70); m.lathe(0, 0, [[1.0, -0.15], [0.95, 0.8], [0.7, 1.4], [0.35, 1.7], [0.3, 2.6]], 10, { rep: 2, v: [0, 1] });
    doorway(m, 0, 0.1, 0.97, 0.7, 0.8, hex(0xff8a30), 1);
    m.mark("forge", 0, 0.5, 1.0).mark("smoke", 0, 2.65, 0);
  });
  return m.done();
}
function wallRun() {
  const m = new Craft("wall", 12);
  m.mat("stone", STONE); m.box(0, -0.15, 0, 2.3, 1.2, 0.5);
  merlons(m, -1.15, 1.15, 1.05, 0.17, STONE, 0.46);
  return m.done();
}
function turret(name = "turret", roof = hex(0x6a5a50)) {
  const m = new Craft(name, 13);
  tower(m, 0, 0, 0.5, 1.8, 0.85, STONE, roof, { wins: [Math.PI / 2, 0.3] });
  doorway(m, 0, 0, 0.52, 0.3, 0.55, DARKWOOD);
  m.mark("window", 0, 1.3, 0.5);
  return m.done();
}
function gate() {
  const m = new Craft("gate", 14);
  tower(m, -0.85, 0, 0.36, 1.5, 0.6, STONE, BLUE, { seg: 8 }); tower(m, 0.85, 0, 0.36, 1.5, 0.6, STONE, BLUE, { seg: 8 });
  m.mat("stone", STONE); m.box(0, 1.0, 0, 1.4, 0.45, 0.5); merlons(m, -0.6, 0.6, 1.45, 0.18, STONE, 0.3);
  m.mark("light", 0, 0, 0.5);
  return m.done();
}
function bridge(name, len, rise) {
  const m = new Craft(name, 15), n = 10, a = len / 2, w = 0.6, Y = (x) => rise * (1 - (x / a) ** 2);
  const arch = (x) => { const q = Math.abs(x) / (a * 0.72); return q < 1 ? -0.25 - 1.35 * (1 - Math.sqrt(1 - q * q)) : -1.6; };
  for (let i = 0; i < n; i++) {
    const x0 = -a + (i / n) * len, x1 = -a + ((i + 1) / n) * len, mid = [(x0 + x1) / 2, -0.1, 0];
    m.mat("stone", hex(0xc0b4a0)); m.face([[x0, Y(x0), w], [x1, Y(x1), w], [x1, Y(x1), -w], [x0, Y(x0), -w]], [mid[0], -1, 0]);
    m.mat("stone", STONE2);
    for (const s of [1, -1]) {
      m.face([[x0, arch(x0), s * w], [x1, arch(x1), s * w], [x1, Y(x1) + 0.25, s * w], [x0, Y(x0) + 0.25, s * w]], mid, [[0, 1], [0.5, 1], [0.5, 0], [0, 0]]);
      m.face([[x0, Y(x0), s * (w - 0.14)], [x1, Y(x1), s * (w - 0.14)], [x1, Y(x1) + 0.25, s * (w - 0.14)], [x0, Y(x0) + 0.25, s * (w - 0.14)]], [mid[0], 0.1, s * 2]);
      m.face([[x0, Y(x0) + 0.25, s * w], [x1, Y(x1) + 0.25, s * w], [x1, Y(x1) + 0.25, s * (w - 0.14)], [x0, Y(x0) + 0.25, s * (w - 0.14)]], [mid[0], -1, s * 0.5], null, hex(0xc8bca8));
    }
    m.face([[x0, arch(x0), w], [x1, arch(x1), w], [x1, arch(x1), -w], [x0, arch(x0), -w]], [mid[0], 1, 0], null, mul(STONE2, 0.6));
  }
  m.mat("stone", STONE);
  for (const x of [-a, a]) for (const s of [1, -1]) m.box(x, -0.3, s * 0.56, 0.26, 0.7, 0.26);
  return m.done();
}
function pad(name, r, col, ring) {
  const m = new Craft(name, 16);
  m.mat("plaster", col, { snow: 0.45 }); m.lathe(0, 0, [[r, -0.05], [r * 0.95, 0.04], [0, 0.05]], 14, { lo: 0.9 });
  m.mat("rock", ring, { snow: 0.4 });
  for (let i = 0; i < 12; i++) { const a = (i / 12) * TAU; m.group({ at: [Math.cos(a) * r * 0.93, 0, Math.sin(a) * r * 0.93], yaw: -a }, () => m.box(0, -0.04, 0, 0.13, 0.11, r * 0.42, { taper: 0.8 })); }
  return m.done();
}
function small(name, fn) { const m = new Craft(name, name.length * 7); fn(m); return m.done(); }

// ---------------------------------------------------------------- the overworld's own
function citadel() {
  return castle("citadel", { wall: hex(0x4a4656), roof: hex(0x2c2a3c), win: hex(0xff5a28), door: hex(0xff6a20), doorGlow: 1, spire: true, tall: 1.12, tip: hex(0xff4020), tipGlow: 0.8 });
}
function menhirs() {
  const m = new Craft("menhirs", 21), C = hex(0x8a8c98);
  for (let i = 0; i < 9; i++) {
    const a = (i / 9) * TAU + 0.2, h = i === 4 ? 0.5 : 0.9 + m.R() * 0.5;
    m.mat("rock", mul(C, 0.85 + m.R() * 0.3));
    m.group({ at: [Math.cos(a) * 1.5, 0, Math.sin(a) * 1.5], yaw: -a, lean: (m.R() - 0.5) * 0.15 }, () => {
      m.box(0, -0.2, 0, 0.36, h, 0.55, { taper: 0.8 });
      m.box(0, h - 0.2, 0, 0.29, 0.14, 0.44, { taper: 0.6 });
      m.mat("plain", 0xff6a30, { glow: 1, snow: 0 }); m.box(-0.17, h * 0.35, 0, 0.04, 0.25, 0.08, { lo: 1 });
    });
  }
  m.mat("rock", mul(C, 1.05));
  for (const i of [1, 6]) { const a = ((i + 0.5) / 9) * TAU + 0.2; m.group({ at: [Math.cos(a) * 1.42, 0, Math.sin(a) * 1.42], yaw: -a }, () => m.box(0, 0.95, 0, 0.4, 0.24, 1.4)); }
  m.mat("stone", 0x6a6878); m.lathe(0, 0, [[1.25, -0.2], [1.2, 0.06], [0, 0.08]], 14, { rep: 3, v: [0, 0.5] });
  return m.done();
}
// A stepping stone of the road of progress.
function waystone() {
  return small("waystone", (m) => {
    m.mat("plain", 0xffffff, { snow: 0 });
    m.lathe(0, 0, [[0.5, -0.2], [0.5, 0.14], [0.34, 0.3], [0, 0.34]], 7, { col: (i) => [0.4, 0.62, 1, 1].map((k) => [k, k, k])[i], fx: (p) => [0, p[1] > 0.2 ? 0.6 : 0.1, 0, 0] });
  });
}
// A stretch of a row of ripe wheat, running along x.
function wheatfield() {
  const m = new Craft("sheaves", 22), lo = hex(0xa06a20), mid = hex(0xd8a040), hi = hex(0xf4cc68);
  m.mat("thatch", hi, { leaf: 1, snow: 0 });
  const N = 6, L = 0.75, prof = [[-0.24, -0.04, lo], [-0.2, 0.24, mid], [0, 0.32, hi], [0.2, 0.24, mid], [0.24, -0.04, lo]];
  const fx = (p) => [p[1] > 0.1 ? 0.45 : 0, 0, 1, 0];
  const G = [];
  for (let i = 0; i <= N; i++) {
    const x = -L + (i / N) * 2 * L, end = i === 0 || i === N ? 0.35 : 1, k = (0.85 + m.R() * 0.3) * end, t = 0.9 + m.R() * 0.15;
    G.push(prof.map(([z, y, c]) => m.v([x, y * k, z * (0.6 + 0.4 * end)], norm([0, 1, z * 3]), i / N, Math.abs(z) * 3, mul(c, t), fx)));
  }
  for (let i = 0; i < N; i++) for (let j = 0; j < prof.length - 1; j++) m.i.push(G[i][j], G[i][j + 1], G[i + 1][j], G[i + 1][j], G[i][j + 1], G[i + 1][j + 1]);
  m.mat("grain", 0xffffff, { leaf: 1, snow: 0 });
  for (const z of [-0.1, 0.1]) m.card([0, 0.3, z], [L * 0.9, 0, 0], [0, 0.16, 0], [0, 1, 0], hi, fx, mid);
  return m.done();
}
// A mountain one unit in radius and one tall. Its summit and shoulders are
// one ridged surface; the renderer paints rock and snow over it. The colour
// carries how much each point is ridge (red) and its height (green).
function peak(name, seed) {
  const m = new Craft(name, seed), R = m.R, N = 18;
  m.mat("plain", 0xffffff, { snow: 0 });
  const tops = [[0, 0, 1, 1.05]];
  for (let i = 0; i < 3; i++) { const a = i * 2.1 + R() * 1.2, d = 0.4 + R() * 0.25; tops.push([Math.cos(a) * d, Math.sin(a) * d, 0.45 + R() * 0.3, 0.6 + R() * 0.2]); }
  const ph = Array.from({ length: 6 }, () => R() * 6.28);
  const ridgeAt = (x, z) => {
    const a = Math.atan2(z, x);
    return 0.5 + 0.28 * Math.sin(a * 5 + ph[0] + x * 2) + 0.14 * Math.sin(a * 9 + ph[1] + z * 3) + 0.08 * Math.sin(x * 11 + z * 7 + ph[2]);
  };
  const H = (x, z) => {
    let h = 0;
    for (const [cx, cz, t, r] of tops) { const d = Math.hypot(x - cx, z - cz) / r; if (d < 1) h = Math.max(h, t * Math.pow(1 - d, 1.25)); }
    const g = ridgeAt(x, z), k = Math.abs(Math.sin(x * 6 + ph[3]) * Math.sin(z * 6 + ph[4]));
    return h * (0.78 + 0.4 * g) + h * (k - 0.4) * 0.12 - 0.12 * clamp((Math.hypot(x, z) - 0.8) * 4);
  };
  const S = 1.15, G = [];
  for (let j = 0; j <= N; j++) for (let i = 0; i <= N; i++) {
    const x = ((i / N) * 2 - 1) * S + (i % N ? (R() - 0.5) * 0.05 : 0), z = ((j / N) * 2 - 1) * S + (j % N ? (R() - 0.5) * 0.05 : 0);
    G.push([x, H(x, z) - 0.06, z]);
  }
  const e = 0.06;
  const nrm = G.map(([x, , z]) => norm([H(x - e, z) - H(x + e, z), 2 * e, H(x, z - e) - H(x, z + e)]));
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
    const q = [j * (N + 1) + i, (j + 1) * (N + 1) + i, (j + 1) * (N + 1) + i + 1, j * (N + 1) + i + 1];
    if (q.every((k) => G[k][1] < -0.05)) continue;
    for (const t of [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]) {
      const f = norm(cross(sub(G[t[1]], G[t[0]]), sub(G[t[2]], G[t[0]])));
      for (const k of t) { const g = ridgeAt(G[k][0], G[k][2]); m.i.push(m.v(G[k], norm(add(mul(nrm[k], 0.6), f, 0.4)), 0.5, 0.5, [clamp(g), clamp(G[k][1]), 1])); }
    }
  }
  return m.done();
}
function brazier() {
  return small("brazier", (m) => {
    m.mat("plain", IRON); m.lathe(0, 0, [[0.2, -0.1], [0.08, 0.2], [0.08, 0.6], [0.3, 0.8], [0.32, 0.9]], 7);
    m.mat("plain", 0xff7a20, { glow: 1, snow: 0 }); m.lathe(0, 0, [[0.28, 0.88], [0, 0.98]], 7, { lo: 1 });
    m.mark("torch", 0, 0.9, 0);
  });
}
function barrow() {
  return small("barrow", (m) => {
    m.mat("plaster", 0xdfe8f8, { snow: 0 }); m.blob([0, 0, 0], 1.1, { seg: 9, rings: 5, s: [1, 0.6, 1], rough: 0.08, floor: -0.1 });
    m.mat("rock", 0x7a7c8a); m.box(-0.35, -0.1, 0.95, 0.22, 0.7, 0.3); m.box(0.35, -0.1, 0.95, 0.22, 0.7, 0.3); m.box(0, 0.58, 0.95, 1.05, 0.2, 0.36);
    doorway(m, 0, -0.05, 1.08, 0.5, 0.62, hex(0x1a1420));
  });
}

const GREEN = [0x24482a, 0x93b444], GREEN2 = [0x1e4034, 0x6fa04a], LIME = [0x4e6a2a, 0xc4c454];
const ORANGE = [0x7a2c18, 0xec8e2c], RED = [0x5e1620, 0xd8482a], AMBER = [0x84521a, 0xf0c040];
const PINE = [0x183a32, 0x4f8050], FROSTPINE = [0x1e3c58, 0x4f7898];

const MAKERS = {
  oak: () => broadleaf("oak", 1, ...GREEN), oak2: () => broadleaf("oak2", 2, ...GREEN2, { w: 0.95 }),
  birch: () => broadleaf("birch", 3, ...LIME, { w: 0.85, trunk: 0.11, bark: hex(0xd8d0c0) }), grove: () => broadleaf("grove", 4, ...GREEN2, { w: 0.8, h: 2.4, n: 4 }),
  maple: () => broadleaf("maple", 5, ...ORANGE), maple2: () => broadleaf("maple2", 6, ...RED), maple3: () => broadleaf("maple3", 7, ...AMBER),
  pine: () => conifer("pine", 8, ...PINE), pine2: () => conifer("pine2", 9, ...PINE, { h: 2.3, w: 0.85 }),
  snowpine: () => conifer("snowpine", 10, ...FROSTPINE, { snow: true }), snowpine2: () => conifer("snowpine2", 11, ...FROSTPINE, { h: 2.3, w: 0.85, snow: true }),
  frostbirch: () => bare("frostbirch", 12, 0xd8dce8),
  far_oak: () => broadleaf("far_oak", 13, ...GREEN, { far: true }), far_maple: () => broadleaf("far_maple", 14, ...ORANGE, { far: true }),
  far_red: () => broadleaf("far_red", 15, ...RED, { far: true }), far_pine: () => conifer("far_pine", 16, ...PINE, { far: true }),
  far_snowpine: () => conifer("far_snowpine", 17, ...FROSTPINE, { far: true, snow: true }),
  far_gold: () => broadleaf("far_gold", 18, ...AMBER, { far: true }), far_grove: () => broadleaf("far_grove", 19, ...GREEN2, { far: true, w: 0.85, h: 2.5 }),
  bush: () => shrub("bush", 1, ...GREEN), bloom: () => shrub("bloom", 2, 0x3a6a30, 0xc8d890, "bloom"), redbush: () => shrub("redbush", 3, ...RED),
  snowbush: () => shrub("snowbush", 4, 0x8098c0, 0xf4f8ff), frostshrub: () => tuft("frostshrub", 5, "grass", 0x6a5a60, 0xc8d0e0, 0.3, 0.45).done(),
  tuft: () => tuft("tuft", 6, "grass", 0x4a6a20, 0xa8c050, 0.2, 0.28, 2).done(), tuft2: () => tuft("tuft2", 7, "grass", 0x5a6a20, 0xc0c060, 0.22, 0.24, 2).done(),
  fern: () => tuft("fern", 8, "grass", 0x2a5a28, 0x78b048, 0.35, 0.35, 3).done(),
  flowers: () => flowers("flowers", 9, [0xfff0f0, 0xffd040, 0xff90b0]), flowers2: () => flowers("flowers2", 10, [0xa0b0ff, 0xffffff, 0xd090ff]),
  reeds: () => { const m = tuft("reeds", 11, "grass", 0x4a6a28, 0xa0b050, 0.3, 0.7, 3); m.mat("plain", 0x6a4020, { sway: 0.6 }); for (let i = 0; i < 4; i++) m.box((m.R() - 0.5) * 0.4, 0.55, (m.R() - 0.5) * 0.4, 0.06, 0.2, 0.06); return m.done(); },
  lilies: () => small("lilies", (m) => { m.mat("plain", 0x5a9a40); for (const [x, z, r] of [[0, 0, 0.2], [0.25, 0.15, 0.14], [-0.2, 0.2, 0.12]]) m.lathe(x, z, [[r, 0], [0, 0.02]], 7, { lo: 1 }); m.mat("plain", 0xffc0d8); m.lathe(0, 0, [[0.08, 0.02], [0, 0.12]], 5); }),
  hay: () => small("hay", (m) => haystack(m, 0, 0)), wheat: () => tuft("wheat", 12, "grain", 0xb87a28, 0xffd860, 0.3, 0.55, 3).done(),

  cottage: () => cottage("cottage", 1), house: () => cottage("house", 2, { tile: "roof", roof: hex(0xb05a38) }), cabin: () => cottage("cabin", 3, { logs: true, wall: hex(0x8a6040), tile: "plaster", roof: hex(0xeef2ff) }),
  mill, sails, farm,
  well: () => small("well", (m) => { m.mat("stone", STONE); m.lathe(0, 0, [[0.45, -0.1], [0.45, 0.45], [0.35, 0.45]], 9, { rep: 2 }); m.mat("plain", 0x2a5a80); m.lathe(0, 0, [[0.36, 0.35], [0, 0.35]], 9); m.mat("wood", WOOD); m.box(-0.4, 0, 0, 0.08, 1.1, 0.08); m.box(0.4, 0, 0, 0.08, 1.1, 0.08); m.mat("roof", 0xb05a38); m.gable(0, 1.05, 0, 1.0, 0.7, 0.4, 0.05); }),
  barrels: () => small("barrels", (m) => { m.mat("wood", WOOD); for (const [x, z] of [[-0.2, 0], [0.22, 0.1]]) m.lathe(x, z, [[0.18, 0], [0.22, 0.25], [0.18, 0.5], [0, 0.5]], 8); }),
  cart: () => small("cart", (m) => { m.mat("wood", WOOD); m.box(0, 0.3, 0, 0.7, 0.25, 0.9); m.mat("wood", DARKWOOD); m.box(-0.4, 0, 0, 0.08, 0.45, 0.45); m.box(0.4, 0, 0, 0.08, 0.45, 0.45); }),
  woodpile: () => small("woodpile", (m) => { m.mat("bark", WOOD); m.box(0, -0.05, 0, 0.9, 0.45, 0.5, { taper: 0.7 }); }),
  sign: () => small("sign", (m) => { m.mat("wood", WOOD); m.box(0, -0.1, 0, 0.08, 0.9, 0.08); m.box(0.1, 0.6, 0, 0.5, 0.14, 0.05); }),
  boat: () => small("boat", (m) => { m.mat("wood", WOOD); m.lathe(0, 0, [[0.12, -0.06], [0.28, 0.2], [0.22, 0.2], [0, 0.08]], 8, { sz: 2.3 }); }),
  fence: () => small("fence", (m) => fenceRun(m, 1.7)),
  drywall: () => small("drywall", (m) => { m.mat("stone", STONE2); m.box(0, -0.1, 0, 2, 0.65, 0.4, { taper: 0.95 }); }),
  palisade: () => small("palisade", (m) => { m.mat("bark", WOOD); for (let i = 0; i < 9; i++) { const h = 0.85 + m.R() * 0.2; m.lathe(-0.95 + i * 0.237, 0, [[0.12, -0.1], [0.12, h], [0, h + 0.22]], 5, { flat: true }); } }),
  torch: () => small("torch", (m) => { m.mat("wood", DARKWOOD); m.box(0, -0.1, 0, 0.08, 0.85, 0.08); m.mat("plain", IRON); m.lathe(0, 0, [[0.05, 0.68], [0.14, 0.82]], 6); m.mark("torch", 0, 0.8, 0); }),
  banner: () => small("banner", (m) => { m.mat("wood", DARKWOOD); m.box(0, -0.1, 0, 0.06, 1.5, 0.06); m.box(0, 1.3, 0, 0.6, 0.05, 0.05); m.mat("cloth", BLUE, { snow: 0 }); m.face([[-0.25, 0.6, 0.04], [0.25, 0.6, 0.04], [0.25, 1.3, 0.04], [-0.25, 1.3, 0.04]], [0, 1, -1], null, null, (p) => [p[1] < 1 ? 0.6 : 0, 0, 0, 0]); }),
  stump: () => small("stump", (m) => { m.mat("bark", BARK); m.lathe(0, 0, [[0.35, -0.05], [0.25, 0.4], [0, 0.4]], 7); }),
  log: () => small("log", (m) => { m.mat("bark", BARK); m.group({ at: [-0.65, 0.2, 0], lean: -Math.PI / 2 }, () => m.lathe(0, 0, [[0, 0], [0.22, 0], [0.2, 1.3], [0, 1.3]], 7)); }),
  boulder: () => rocks("boulder", 1, [[0, 0.3, 0, 0.58, 0.95]]), rocks: () => rocks("rocks", 2, [[0, 0.2, 0, 0.4], [0.38, 0.12, 0.15, 0.26], [-0.35, 0.1, 0.2, 0.22]]),
  pebble: () => rocks("pebble", 3, [[0, 0.03, 0, 0.12], [0.12, 0.02, 0.08, 0.07]]), mossrocks: () => rocks("mossrocks", 4, [[0, 0.35, 0, 0.7], [0.6, 0.2, 0.2, 0.4], [-0.6, 0.2, 0.1, 0.38]], 0x8c867c, 0x6a8a38),
  crag: () => rocks("crag", 5, [[0, 0.6, 0, 1.0, 1.0], [0.7, 0.3, 0.3, 0.55]], 0x9a9084, 0x7a9a40), ledge: () => columns("ledge", 6, 5, 2.6, 1.3),
  cliff: () => columns("cliff", 7, 4, 1.2, 1.8), cliff2: () => columns("cliff2", 8, 3, 1.1, 1.9), cliff3: () => columns("cliff3", 9, 5, 1.3, 1.8),
  cragrock: () => spires("cragrock", 10, 0x8a7e78, 0, [[0, 0, 0.6, 2.5, 0.1, 0], [0.5, 0.2, 0.45, 1.6, -0.3, 0.3], [-0.5, -0.1, 0.45, 1.4, 0.3, -0.4], [0.1, 0.5, 0.35, 1.0, 0.4, 1.6]]),
  crystal: () => spires("crystal", 11, 0x48a8ff, 0.55, [[0, 0, 0.2, 1.3, 0.05, 0], [0.2, 0.1, 0.14, 0.8, -0.5, -0.4], [-0.2, 0.05, 0.14, 0.9, 0.5, 0.2], [0, 0.22, 0.12, 0.6, 0.6, 1.57], [0.05, -0.2, 0.12, 0.7, -0.5, 1.4]]),
  crystal2: () => spires("crystal2", 12, 0x58b8ff, 0.55, [[0, 0, 0.13, 0.8, 0.1, 0], [0.12, 0.05, 0.1, 0.5, -0.5, 0], [-0.1, 0.08, 0.09, 0.45, 0.5, 0.6]]),
  floe: () => small("floe", (m) => { m.mat("plain", 0xe8f4ff, { snow: 0 }); m.lathe(0, 0, [[0.6, -0.08], [0.56, 0.08], [0, 0.08]], 7, { jit: 0.2, flat: true, lo: 0.8 }); }),
  floe2: () => small("floe2", (m) => { m.mat("plain", 0xe8f4ff, { snow: 0 }); m.lathe(0, 0, [[0.3, -0.08], [0.28, 0.06], [0, 0.06]], 6, { jit: 0.2, flat: true, lo: 0.8 }); }),

  castle: () => castle("castle"), cave, camp, mine, forge: () => forge("forge", 1), furnace: () => forge("furnace", 0.6),
  wall: wallRun, turret: () => turret("turret", BLUE), gate, bridge: () => bridge("bridge", 3.4, 0.22), bridge_long: () => bridge("bridge_long", 4.4, 0.26),
  plot: () => pad("plot", 0.62, hex(0xa88a60), hex(0xa8a090)), footing: () => pad("footing", 0.78, hex(0x9a9084), hex(0x8a8478)),
  flag: () => small("flag", (m) => { m.mat("wood", DARKWOOD); m.box(0, -0.1, 0, 0.05, 0.4, 0.05); m.group({ at: [0, 0.1, 0] }, () => pennant(m, 0, 0, 0, BLUE, 0.5)); }),
  ruin: () => small("ruin", (m) => { m.mat("stone", STONE2); m.box(-0.4, -0.15, 0, 0.7, 1.3, 0.4); m.box(0.25, -0.15, 0, 0.6, 0.8, 0.4); m.box(0.6, -0.1, 0.3, 0.35, 0.35, 0.35); }),

  citadel, menhirs, waystone, sheaves: wheatfield, peak: () => peak("peak", 3), peak2: () => peak("peak2", 8), peak3: () => peak("peak3", 14),
  brazier, barrow, watch: () => turret("watch", hex(0x7a6450)),
};

let atlas = null;
const made = {};
// The named pieces as one pack, for Scene.use or any renderer of packs.
// Names with no maker are left out.
export function craftPack(names, key = "craft") {
  const props = {};
  for (const k of names) if (MAKERS[k]) props[k] = made[k] ||= MAKERS[k]();
  return { key, props, bitmap: (atlas ||= paintAtlas()) };
}
export const canCraft = (k) => !!MAKERS[k];

// The scenery packs that could be fetched, and stand-ins for the rest.
let scenery = null;
export function loadCrafted() {
  return (scenery ||= import("./props3.js").then(async ({ PACKS, loadPack }) => {
    const packs = (await Promise.all(PACKS.map((k) => loadPack(k).catch(() => null)))).filter(Boolean);
    const have = new Set(packs.flatMap((p) => Object.keys(p.props)));
    const own = craftPack(Object.keys(MAKERS).filter((k) => !have.has(k)));
    return { packs: [...packs, own], have };
  }));
}

// Tiling value noise for clouds, water and mist.
export function noiseCanvas(n = 128) {
  const c = document.createElement("canvas"); c.width = c.height = n;
  const g = c.getContext("2d"), img = g.createImageData(n, n), R = rng(1234);
  const acc = new Float32Array(n * n * 3);
  for (let ch = 0; ch < 3; ch++) for (const [cells, amp] of [[4, 0.4], [8, 0.3], [16, 0.2], [32, 0.1]]) {
    const G = Float32Array.from({ length: cells * cells }, R);
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
      const fx = (x / n) * cells, fy = (y / n) * cells, x0 = fx | 0, y0 = fy | 0, x1 = (x0 + 1) % cells, y1 = (y0 + 1) % cells;
      let u = fx - x0, v = fy - y0; u = u * u * (3 - 2 * u); v = v * v * (3 - 2 * v);
      const a = G[y0 * cells + x0] + (G[y0 * cells + x1] - G[y0 * cells + x0]) * u, b = G[y1 * cells + x0] + (G[y1 * cells + x1] - G[y1 * cells + x0]) * u;
      acc[(y * n + x) * 3 + ch] += (a + (b - a) * v) * amp;
    }
  }
  for (let i = 0; i < n * n; i++) { for (let ch = 0; ch < 3; ch++) img.data[i * 4 + ch] = clamp((acc[i * 3 + ch] - 0.5) * 2 + 0.5) * 255; img.data[i * 4 + 3] = 255; }
  g.putImageData(img, 0, 0);
  return c;
}
