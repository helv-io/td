// Cameras, roads and picking for the 3D views of the menus: the scout view
// of Quick Play (preview3.js) and the overworld (realm3.js). No drawing and
// no DOM here, so that tests can check the limits.
import { FieldCam, lookAt, persp, mul4, pick, FOV, PITCH_HOME } from "./cam3.js";
import { STAGES, ROAD, LEGEND } from "./campdefs.js";

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const RAD = Math.PI / 180;
export const wrap = (a) => { a %= Math.PI * 2; return a > Math.PI ? a - Math.PI * 2 : a < -Math.PI ? a + Math.PI * 2 : a; };
export const ease = (t) => { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); };

// ---------------------------------------------------------------- tracks
// A polyline with the distance run at each point.
export function track(pts, k = 1, kz = k) {
  let d = 0;
  const P = pts.map(([x, y], i) => {
    if (i) d += Math.hypot((x - pts[i - 1][0]) * k, (y - pts[i - 1][1]) * kz);
    return { x: x * k, y: y * kz, d };
  });
  P.len = d;
  return P;
}
// The point `d` along a track and the heading there.
export function along(P, d, out = {}) {
  if (P.length < 2) { const p = P[0] || { x: 0, y: 0 }; return Object.assign(out, { x: p.x, y: p.y, dx: 1, dy: 0 }); }
  d = clamp(d, 0, P.len);
  let lo = 0, hi = P.length - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (P[m].d <= d) lo = m; else hi = m; }
  const a = P[lo], b = P[hi], seg = Math.max(1e-3, b.d - a.d), t = (d - a.d) / seg;
  out.x = lerp(a.x, b.x, t); out.y = lerp(a.y, b.y, t); out.dx = (b.x - a.x) / seg; out.dy = (b.y - a.y) / seg;
  return out;
}
export function spline(pts, n = 8) {
  const out = [];
  for (let k = 0; k < pts.length - 1; k++) {
    const a = pts[Math.max(0, k - 1)], b = pts[k], c = pts[k + 1], d = pts[Math.min(pts.length - 1, k + 2)];
    for (let j = 0; j < n; j++) {
      const t = j / n, f = (q) => 0.5 * (2 * b[q] + (c[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t * t + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t * t * t);
      out.push([f(0), f(1)]);
    }
  }
  out.push(pts[pts.length - 1]);
  return out;
}
// The nearest point of any track.
export function nearestOn(tracks, x, y) {
  let best = { x, y: y + 1, d: Infinity, at: 0, track: null };
  for (const P of tracks) for (let i = 1; i < P.length; i++) {
    const a = P[i - 1], b = P[i], ex = b.x - a.x, ey = b.y - a.y, L = ex * ex + ey * ey || 1;
    const t = clamp(((x - a.x) * ex + (y - a.y) * ey) / L, 0, 1), px = a.x + ex * t, py = a.y + ey * t, d = Math.hypot(px - x, py - y);
    if (d < best.d) best = { x: px, y: py, d, at: lerp(a.d, b.d, t), track: P };
  }
  return best;
}

// ---------------------------------------------------------------- gestures
// How far a drag turns the view, and how much a wheel notch zooms.
export const orbitBy = (dx, dy) => [-dx * 0.008, dy * 0.006];
export const wheelBy = (dy, mode = 0, pinch = false) => Math.exp(clamp(mode === 1 ? dy * 30 : dy, -120, 120) * (pinch ? 0.01 : 0.0012));
// The middle, spread and angle of two fingers.
export const pairOf = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: Math.max(24, Math.hypot(b.x - a.x, b.y - a.y)), ang: Math.atan2(b.y - a.y, b.x - a.x), ay: a.y, by: b.y });

// Follows two fingers. Side by side and sliding up or down together they tilt
// the view; otherwise they zoom, twist and carry it, as on the battlefield.
export const twoFingers = (a, b) => ({ ...pairOf(a, b), from: pairOf(a, b), mode: "", twist: 0, slide: 0, grow: 0 });
export function moveFingers(cam, two, a, b, h = cam.lift || 0) {
  const q = pairOf(a, b), da = wrap(q.ang - two.ang), sa = q.ay - two.ay, sb = q.by - two.by;
  two.twist += da; two.grow += Math.abs(Math.log(q.d / two.d));
  if (sa * sb > 0) two.slide += (sa + sb) / 2;
  let was = two;
  if (!two.mode) {
    const level = Math.abs(Math.sin(q.ang)) < 0.6;
    if (level && Math.abs(two.slide) > 14 && two.grow < 0.08 && Math.abs(two.twist) < 0.1) two.mode = "tilt";
    else if (two.grow > 0.08 || Math.abs(two.twist) > 0.1 || (!level && Math.abs(two.slide) > 14) || Math.abs(q.x - two.from.x) > 24) two.mode = "free";
    was = two.from;
  }
  if (two.mode === "tilt") { cam.turn(0, (q.y - was.y) * 0.006); cam.snap(); }
  else if (two.mode === "free") {
    const p0 = cam.onPlane(was.x, was.y, h);
    cam.dolly(was.d / q.d); cam.turn(wrap(q.ang - was.ang), 0); cam.snap();
    const p1 = cam.onPlane(q.x, q.y, h);
    cam.pan(p0.x - p1.x, p0.z - p1.z); cam.snap();
  }
  Object.assign(two, q);
  return two.mode;
}
// Keys that move the view, the same as on the battlefield. `turnBy` is the
// turn of one press. Returns whether the key was used.
export function viewKey(cam, key, shift, turnBy = Math.PI / 4, calm = false) {
  const s = 70 * cam.goal.zoom, t = turnBy * 0.4;
  switch (key) {
    case "w": case "ArrowUp": if (shift) cam.turn(0, 0.12); else cam.slide(0, -s); return true;
    case "s": case "ArrowDown": if (shift) cam.turn(0, -0.12); else cam.slide(0, s); return true;
    case "a": case "ArrowLeft": if (shift) cam.turn(t); else cam.slide(-s, 0); return true;
    case "d": case "ArrowRight": if (shift) cam.turn(-t); else cam.slide(s, 0); return true;
    case "q": cam.turn(turnBy); return true;
    case "e": cam.turn(-turnBy); return true;
    case "+": case "=": cam.dolly(0.88); return true;
    case "-": case "_": cam.dolly(1 / 0.88); return true;
    case "r": case "Home": case "0": cam.reset(calm); return true;
  }
  return false;
}

// Moves the view so that the ground under one pixel comes under another.
export function dragGround(cam, x0, y0, x1, y1, h = cam.lift || 0) {
  const a = cam.onPlane(x0, y0, h), b = cam.onPlane(x1, y1, h);
  let dx = a.x - b.x, dz = a.z - b.z;
  const l = Math.hypot(dx, dz), cap = cam.dist * 0.4;
  if (l > cap) { dx *= cap / l; dz *= cap / l; }
  cam.pan(dx, dz); cam.snap();
  return [dx, dz];
}
// Zooms toward a pixel.
export function zoomToward(cam, k, x = cam.W / 2, y = cam.H / 2) {
  const before = cam.onPlane(x, y, cam.lift || 0), was = cam.goal.zoom;
  cam.dolly(k);
  const f = 1 - cam.goal.zoom / was;
  if (f > 0) cam.pan((before.x - cam.goal.x) * f, (before.z - cam.goal.z) * f);
}

// ---------------------------------------------------------------- scout view
// The small cards all look through one camera, so that a still rendered
// ahead of time lines up with the live view.
export const CARD = { w: 640, h: 360 };
export function cardCam() {
  const c = new FieldCam();
  c.resize(1280, 720);
  c.setHome(640, 350, { pitch: 50 * RAD, zoom: 1 });
  return c;
}
// The part of a picture of aspect `src` that covers a box of aspect `dst`.
export function cover(sw, sh, dw, dh) {
  const k = Math.max(dw / sw, dh / sh), w = dw / k, h = dh / k;
  return [(sw - w) / 2, (sh - h) / 2, w, h];
}

// Where the scout view opens. Upright screens turn the land on its side so
// that the whole road shows, with the entrance at the top.
export function scoutHome(W, H, entryX = 0) {
  const asp = W / H;
  if (asp < 0.8) {
    const yaw = entryX < 640 ? Math.PI / 2 : -Math.PI / 2, pitch = 54 * RAD, t = Math.tan(FOV / 2);
    const base = new FieldCam(); base.resize(W, H);
    // across the screen lies the depth of the field, up it its width
    const d = Math.max(700 / 2 / (t * asp), (1240 * Math.sin(pitch)) / 2 / t / 0.86);
    return { x: 640 + (yaw > 0 ? 50 : -50), z: 370, yaw, pitch, zoom: d / base.base };
  }
  return H <= 500 ? { x: 640, z: 440, yaw: 0, pitch: PITCH_HOME, zoom: 1.12 } : { x: 640, z: 395, yaw: 0, pitch: PITCH_HOME, zoom: 1 };
}
export class ScoutCam extends FieldCam {
  limit() {
    const g = this.goal, keep = g.zoom;
    super.limit();
    // the turned home view of upright screens stands further off
    const far = Math.max(1.3, (this.home?.zoom || 1) * 1.1);
    g.zoom = clamp(keep, 0.36, far);
    if (keep > 1.3) { g.x = clamp(g.x, 440, 840); g.z = clamp(g.z, 300, 460); }
  }
}

// What lies under a pixel of the scout view. `towers` are [{ plot, half, top }]
// and `plots` [{ x, y }]. Returns { plot, tower, x, y }.
export function pickPlot(cam, px, py, ground, plots, towers = [], reach = 56) {
  const posts = towers.map((t) => ({ x: t.plot.x, z: t.plot.y, y: ground(t.plot.x, t.plot.y), r: (t.half || 30) * 0.9, h: (t.top || 90) * 0.92, plot: t.plot, tower: t }));
  const taken = new Set(towers.map((t) => t.plot));
  const spots = plots.filter((p) => !taken.has(p)).map((p) => ({ x: p.x, z: p.y, y: 0, plot: p }));
  const r = pick(cam, px, py, ground, posts, spots, reach);
  return { plot: r.hit?.plot || null, tower: r.hit?.tower || null, x: r.x, y: r.z };
}
export function nearestPlot(plots, x, y, skip = () => false) {
  let best = null, bd = Infinity;
  for (const p of plots) { if (skip(p)) continue; const d = Math.hypot(p.x - x, p.y - y); if (d < bd) { bd = d; best = p; } }
  return best;
}

// ---------------------------------------------------------------- overworld
// The overworld keeps the x of the painted map and stretches its depth, which
// the painting foreshortened.
export const DEPTH = 1.25;
export const toWorld = ([x, y]) => [x, y * DEPTH];

export const SITES = [...STAGES.map((s) => toWorld(s.at)), toWorld(LEGEND.at)];
export const LAST = STAGES.length; // the site of the Legendary gauntlet
// The last steps down from the road to the Legendary circle.
const LEGEND_WAY = [[1040, 588], [1052, 606], [1060, 630], LEGEND.at];
export const WAYS = [...ROAD.map((r, i) => track(spline([STAGES[i].at, ...r, STAGES[i + 1].at]), 1, DEPTH)), track(spline(LEGEND_WAY), 1, DEPTH)];

// Stones along each way, clear of the sites at its ends.
export function wayStones(gap = 16, clear = 32) {
  return WAYS.map((P, i) => {
    const out = [], span = P.len - clear * 2, n = Math.max(1, Math.round(span / gap));
    for (let k = 0; k <= n; k++) { const d = clear + (span * k) / n, p = along(P, d); out.push({ way: i, x: p.x, z: p.y, d, u: d / P.len }); }
    return out;
  });
}

// The site the march has reached.
export const frontierOf = (n) => clamp(n, 0, LAST);
export const regionOf = (n) => (n < LAST ? STAGES[Math.max(0, n)].region : 3);
// How far east the veil over unreached lands begins.
export const VEIL = [470, 915, 2400, 2400];
export const veilEdge = (n) => VEIL[regionOf(n)];

// The hero's walk to a newly opened site: where along the way at time t.
export const MARCH = { wait: 0.35, walk: 2.2 };
const REST = 52;
export function marchAt(t, len) {
  const u = clamp((t - MARCH.wait) / MARCH.walk, 0, 1);
  const from = Math.min(30, len * 0.2), to = Math.max(from, len - REST);
  // ease in and out gently, keeping an even stride between
  const e = u < 0.15 ? (u * u) / 0.3 / 0.85 : u > 0.85 ? 1 - ((1 - u) * (1 - u)) / 0.3 / 0.85 : (u - 0.075) / 0.85;
  return { u, d: lerp(from, to, e), walking: u > 0 && u < 1, done: u >= 1 };
}
// Where the hero waits beside the frontier.
// `fits(x, z)` may rule out ground the hero cannot stand on.
export function restAt(n, fits = () => true) {
  const i = frontierOf(n), [x, z] = SITES[i];
  const P = WAYS[Math.max(0, i - 1)], p = along(P, Math.max(0, P.len - REST));
  // step out to the side the hero came from, clear of the button and its name
  const side = i === 0 ? -1 : p.x - x > 8 ? 1 : p.x - x < -8 ? -1 : i % 2 ? 1 : -1, gap = i === LAST ? 80 : STAGES[i].boss ? 72 : 62;
  for (const [s, dz] of [[side, 14], [-side, 14], [side, -14], [-side, -14], [side, 40], [-side, 40]]) {
    const q = { x: x + s * gap, z: z + dz, dx: -s, dy: -0.3 };
    if (fits(q.x, q.z, x, z)) return q;
  }
  return i === 0 ? { x: x - gap, z: z + 14, dx: 1, dy: 0 } : { x: p.x, z: p.y, dx: p.dx, dy: p.dy };
}

export const REALM = { fov: 30 * RAD, yaw: 38 * RAD, pitchMin: 34 * RAD, pitchMax: 68 * RAD, pitch: 45 * RAD, pitchTall: 52 * RAD, zoomMin: 0.42, zoomMax: 1.25 };
// The box that holds every site.
export const BOUNDS = { x0: 150, x1: 1240, z0: 190 * DEPTH, z1: 680 * DEPTH };

// Distance at which the home view shows the realm, or on narrow screens the
// country about the frontier.
export function realmDist(W, H) {
  const asp = W / H, t = Math.tan(REALM.fov / 2);
  const deep = (BOUNDS.z1 - BOUNDS.z0 + 330) * Math.sin(REALM.pitch);
  if (!upright(W, H)) return Math.max(1340 / 2 / (t * asp), (deep / 2 / t) * (H <= 500 ? 0.95 : 1.02));
  return Math.max(440 / 2 / (t * asp), 640 / 2 / t);
}
export const upright = (W, H) => W / H < 1.1;

export class RealmCam extends FieldCam {
  constructor() {
    super();
    this.ground = () => 0;
    this.glide = null;
    this.rate = 7;
  }
  resize(W, H) { this.W = Math.max(1, W); this.H = Math.max(1, H); this.base = realmDist(this.W, this.H); this.limit(); this.update(); }

  // The home view about a site.
  homeFor([x, z]) {
    const tall = upright(this.W, this.H);
    // wide screens hold the whole realm; narrow ones look at the site
    const home = { yaw: 0, pitch: tall ? REALM.pitchTall : REALM.pitch, zoom: 1, x: tall ? x : lerp(670, x, 0.1), z: tall ? lerp(z, 580, 0.3) : this.midZ };
    return this.clampPose(home);
  }
  get midZ() { return (this.H <= 500 ? 435 : 420) * DEPTH; }
  setHome(x, z, extra = {}) { this.home = this.clampPose({ yaw: 0, pitch: REALM.pitch, zoom: 1, x, z, ...extra }); this.reset(true); }
  reset(snap = false) {
    this.stop();
    if (snap) { this.glide = null; Object.assign(this.goal, this.home); this.limit(); this.lift = this.ground ? this.ground(this.goal.x, this.goal.z) : 0; this.snap(); }
    else this.glideTo(this.home, 0.8);
  }
  get away() {
    const g = this.glide ? this.glide.to : this.goal, h = this.home;
    return Math.abs(g.yaw - h.yaw) > 0.03 || Math.abs(g.pitch - h.pitch) > 0.03 || Math.abs(g.zoom - h.zoom) > 0.04 || Math.hypot(g.x - h.x, g.z - h.z) > 30;
  }

  clampPose(g) {
    g.yaw = clamp(g.yaw, -REALM.yaw, REALM.yaw);
    g.pitch = clamp(g.pitch, REALM.pitchMin, REALM.pitchMax);
    const tall = upright(this.W, this.H);
    g.zoom = clamp(g.zoom, tall ? 0.6 : REALM.zoomMin, tall ? 1.9 : REALM.zoomMax);
    // the further out, the nearer the middle the view must stay
    const t = Math.tan(REALM.fov / 2), d = (this.base || realmDist(this.W, this.H)) * g.zoom;
    const hw = d * t * (this.W / this.H), hh = (d * t) / Math.sin(g.pitch);
    const span = (lo, hi, half, slack, mid) => { const a = Math.min(lo + half - slack, mid - 20), b = Math.max(hi - half + slack, mid + 20); return [a, b]; };
    const [x0, x1] = tall ? [BOUNDS.x0 + 60, BOUNDS.x1 - 80] : span(40, 1260, hw, 110, 660), [z0, z1] = tall ? [BOUNDS.z0 + 60, BOUNDS.z1 - 60] : span(110 * DEPTH, 740 * DEPTH, hh, 90, this.midZ);
    g.x = clamp(g.x, x0, x1); g.z = clamp(g.z, z0, z1);
    return g;
  }
  limit() { this.clampPose(this.goal); }

  turn(dyaw, dpitch = 0) { this.glide = null; super.turn(dyaw, dpitch); }
  dolly(k) { this.glide = null; super.dolly(k); }
  pan(dx, dz) { this.glide = null; super.pan(dx, dz); }
  fling(vx, vz) { const s = Math.hypot(vx, vz), cap = 900 * this.goal.zoom, k = s > cap ? cap / s : 1; this.vel.x = vx * k; this.vel.z = vz * k; this.vel.yaw = 0; }

  // Eases to a pose over `dur` seconds.
  glideTo(pose, dur = 1, calm = false) {
    const to = this.clampPose({ ...this.goal, ...pose });
    this.stop();
    if (calm || dur <= 0) { this.glide = null; Object.assign(this.goal, to); this.lift = this.ground(to.x, to.z); this.snap(); return; }
    this.glide = { from: { ...this.now }, to, t: 0, dur };
  }
  // Brings a point of the ground into the safe middle of the view.
  reveal(x, y, z, calm = false) {
    const probe = Object.assign(Object.create(RealmCam.prototype), this, { now: { ...(this.glide ? this.glide.to : this.goal) } });
    probe.update();
    const [px, py] = probe.project(x, y, z);
    const mx = Math.min(110, this.W * 0.22), top = Math.min(150, this.H * 0.26), bot = Math.min(130, this.H * 0.24);
    if (px > mx && px < this.W - mx && py > top && py < this.H - bot) return false;
    const tx = clamp(px, mx + 20, this.W - mx - 20), ty = clamp(py, top + 20, this.H - bot - 20);
    const a = probe.onPlane(px, py, y), b = probe.onPlane(tx, ty, y);
    this.glideTo({ x: probe.now.x + a.x - b.x, z: probe.now.z + a.z - b.z }, 0.5, calm);
    return true;
  }

  // Advances the camera. Returns whether it moved.
  step(dt, calm = false) {
    const v = this.vel, n = this.now, g = this.goal;
    let moved = false;
    if (this.glide) {
      const G = this.glide;
      G.t += dt;
      const e = calm ? 1 : ease(G.t / G.dur);
      for (const k of ["yaw", "pitch", "zoom", "x", "z"]) n[k] = g[k] = lerp(G.from[k], G.to[k], e);
      if (e >= 1) this.glide = null;
      moved = true;
    } else {
      if (!this.held && Math.abs(v.x) + Math.abs(v.z) > 2) {
        if (calm) this.stop();
        else { g.x += v.x * dt; g.z += v.z * dt; this.limit(); const d = Math.exp(-dt * 4.5); v.x *= d; v.z *= d; }
      } else if (!this.held) this.stop();
      const k = calm ? 1 : 1 - Math.exp(-dt * (this.held ? 30 : this.rate));
      for (const key of ["yaw", "pitch", "zoom", "x", "z"]) {
        const d = g[key] - n[key], eps = key === "x" || key === "z" ? 0.05 : 1e-4;
        if (Math.abs(d) > eps) { n[key] += d * k; moved = true; } else if (d) { n[key] = g[key]; moved = true; }
      }
    }
    n.pitch = clamp(n.pitch, REALM.pitchMin, REALM.pitchMax);
    n.yaw = clamp(n.yaw, -REALM.yaw, REALM.yaw);
    const lift = this.ground(n.x, n.z), dl = lift - this.lift;
    if (Math.abs(dl) > 0.05) { this.lift += calm ? dl : dl * (1 - Math.exp(-dt * 5)); moved = true; }
    if (moved) this.update();
    return moved;
  }

  update() {
    const c = this.now, d = (this.base || realmDist(this.W, this.H)) * c.zoom, cp = Math.cos(c.pitch);
    this.dist = d;
    this.at = [c.x, this.lift, c.z];
    this.eye = [c.x + Math.sin(c.yaw) * cp * d, this.lift + Math.sin(c.pitch) * d, c.z + Math.cos(c.yaw) * cp * d];
    this.view = lookAt(this.eye, this.at);
    this.near = Math.max(20, d * 0.15); this.far = d + 5000;
    this.vp = mul4(persp(REALM.fov, this.W / this.H, this.near, this.far, (this.shift[0] / this.W) * 2, (-this.shift[1] / this.H) * 2), this.view.m);
    this.focal = this.H / 2 / Math.tan(REALM.fov / 2);
    this.scale = this.focal / d;
  }
}

// Size of the stage buttons, as the --u of styles.css.
export function nodeUnit(W, H) {
  if (upright(W, H)) return clamp(W / 470, 0.7, 1.1) * 0.92;
  return clamp(Math.min(W / 1280, H / 720), 0.6, 1.4) * (H <= 500 ? 1.05 : 0.86);
}
// Buttons grow a little as the view closes in, and shrink with distance.
export const nodeScale = (cam, depth) => clamp(Math.pow(cam.focal / Math.max(1, depth) / (cam.focal / cam.base), 0.45), 0.72, 1.35);

// ---------------------------------------------------------------- relief
// Reads the relief written by tools/art/realm.py.
export function readRelief(buf) {
  const dv = new DataView(buf);
  if (dv.getUint32(0, false) !== 0x524c4d31) throw new Error("not a relief");
  const jl = dv.getUint32(4, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 8, jl)));
  let o = 8 + jl; o += (4 - (o % 4)) % 4;
  const { w, h } = head, n = w * h;
  const raw = new Int16Array(buf.slice(o, o + n * 2)); o += n * 2;
  const height = new Float32Array(n);
  // rows are stored as steps from the sample before
  for (let j = 0; j < h; j++) { let acc = 0; for (let i = 0; i < w; i++) { acc += raw[j * w + i]; height[j * w + i] = acc / 16; } }
  const masks = new Uint8Array(buf, o, n * 4); o += n * 4;
  const P = new Int16Array(buf.slice(o, o + head.count * 12)), props = [];
  for (let i = 0; i < P.length; i += 6) props.push({ k: head.kinds[P[i]], x: P[i + 1], y: P[i + 2] / 4, z: P[i + 3], s: P[i + 4] / 100, yaw: P[i + 5] * RAD });
  return { ...head, height, masks, props };
}
// Bilinear lookup into a grid of the relief.
export function sampler(R, a = R.height, stride = 1, off = 0) {
  const { x0, z0, cell, w, h } = R;
  return (x, z) => {
    const fx = clamp((x - x0) / cell, 0, w - 1.001), fz = clamp((z - z0) / cell, 0, h - 1.001);
    const i = fx | 0, j = fz | 0, u = fx - i, v = fz - j, o = (j * w + i) * stride + off, s = w * stride;
    return (a[o] * (1 - u) + a[o + stride] * u) * (1 - v) + (a[o + s] * (1 - u) + a[o + s + stride] * u) * v;
  };
}

// Quality for the menu views: the player's choice, else what suits the device.
export function qualityFor(chosen, coarse, forced = false) {
  if (forced) return "high";
  if (chosen === "low" || chosen === "medium" || chosen === "high") return chosen;
  return coarse ? "medium" : "high";
}
export const BUDGET = {
  low: { dpr: 1, pixels: 1.0e6, shadow: 1024, trees: 0.5, motes: 0.3, clouds: 4, fps: 30 },
  medium: { dpr: 1.5, pixels: 1.8e6, shadow: 2048, trees: 0.75, motes: 0.6, clouds: 6, fps: 60 },
  high: { dpr: 2, pixels: 3.2e6, shadow: 2048, trees: 1, motes: 1, clouds: 8, fps: 60 },
};
export const pixelRatio = (q, dpr, W, H) => { const b = BUDGET[q] || BUDGET.high; return Math.min(dpr || 1, b.dpr, Math.max(0.75, Math.sqrt(b.pixels / (W * H)))); };
