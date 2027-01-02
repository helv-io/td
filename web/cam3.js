// The camera over the battlefield. It orbits a point on the ground: free to
// turn about the vertical, tilted only within limits, and never rolled.
// World axes: x east, y up, z south, in pixels of the 1280x720 map core.
// No drawing here, so that tests can check picking from any angle.

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const RAD = Math.PI / 180;
export const norm = (v) => { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
export const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

export function lookAt(e, t) {
  const f = norm([t[0] - e[0], t[1] - e[1], t[2] - e[2]]), r = norm(cross(f, [0, 1, 0])), u = cross(r, f);
  return { r, u, f, m: new Float32Array([r[0], u[0], -f[0], 0, r[1], u[1], -f[1], 0, r[2], u[2], -f[2], 0, -dot(r, e), -dot(u, e), dot(f, e), 1]) };
}
export function persp(fov, asp, n, f, ox = 0, oy = 0) {
  const t = 1 / Math.tan(fov / 2);
  return new Float32Array([t / asp, 0, 0, 0, 0, t, 0, 0, -ox, -oy, (f + n) / (n - f), -1, 0, 0, (2 * f * n) / (n - f), 0]);
}
export const ortho = (s, n, f) => new Float32Array([1 / s, 0, 0, 0, 0, 1 / s, 0, 0, 0, 0, -2 / (f - n), 0, 0, 0, -(f + n) / (f - n), 1]);
export function mul4(a, b) {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
  return o;
}

export const FOV = 32 * RAD;
export const PITCH_MIN = 28 * RAD, PITCH_MAX = 72 * RAD, PITCH_HOME = 50 * RAD;
export const ZOOM_MIN = 0.36, ZOOM_MAX = 1.3; // share of the home distance
export const FIELD = { x0: 60, x1: 1220, z0: 80, z1: 680 };

const wrap = (a) => { a %= Math.PI * 2; return a > Math.PI ? a - Math.PI * 2 : a < -Math.PI ? a + Math.PI * 2 : a; };

// Distance at which the home view takes in the field.
export function homeDist(W, H) {
  const asp = W / H, t = Math.tan(FOV / 2);
  // wide screens show the whole width; upright ones a window onto it
  const across = asp >= 1.2 ? 1360 : clamp(500 * Math.max(1, asp / 0.6), 500, 900);
  const deep = 640 * Math.sin(PITCH_HOME) + 110;
  const d = Math.max(across / 2 / (t * asp), asp >= 1.2 ? deep / 2 / t : 0);
  return asp >= 1.2 ? d : Math.min(d, 1250 / 2 / t);
}

export class FieldCam {
  constructor() {
    this.W = 1280; this.H = 720;
    this.home = { yaw: 0, pitch: PITCH_HOME, zoom: 1, x: 640, z: 380 };
    this.goal = { ...this.home }; this.now = { ...this.home };
    this.vel = { x: 0, z: 0, yaw: 0 };
    this.held = false;
    this.lift = 0; // height of the point looked at
    this.shift = [0, 0]; this.push = 1; this.toward = null;
    this.update();
  }

  resize(W, H) { this.W = Math.max(1, W); this.H = Math.max(1, H); this.base = homeDist(this.W, this.H); this.limit(); this.update(); }

  setHome(x, z, extra = {}) { this.home = { yaw: 0, pitch: PITCH_HOME, zoom: 1, x, z, ...extra }; this.reset(true); }
  reset(snap = false) {
    Object.assign(this.goal, this.home);
    this.goal.yaw = this.now.yaw + wrap(this.home.yaw - this.now.yaw);
    this.vel.x = this.vel.z = this.vel.yaw = 0;
    this.limit();
    if (snap) this.snap();
  }
  snap() { Object.assign(this.now, this.goal); this.update(); }
  get away() {
    const g = this.goal, h = this.home;
    return Math.abs(wrap(g.yaw - h.yaw)) > 0.04 || Math.abs(g.pitch - h.pitch) > 0.04 || Math.abs(g.zoom - h.zoom) > 0.04 || Math.hypot(g.x - h.x, g.z - h.z) > 60;
  }

  limit() {
    const g = this.goal;
    g.pitch = clamp(g.pitch, PITCH_MIN, PITCH_MAX);
    g.zoom = clamp(g.zoom, ZOOM_MIN, ZOOM_MAX);
    // the further out, the nearer the middle the view must stay
    const k = clamp((g.zoom - 0.5) / 0.6, 0, 1), wide = this.W / this.H >= 1.2;
    const mx = (wide ? 330 : 200) * k, mz = (wide ? 150 : 120) * k;
    g.x = clamp(g.x, FIELD.x0 + mx, FIELD.x1 - mx);
    g.z = clamp(g.z, FIELD.z0 + mz, FIELD.z1 - mz);
  }

  turn(dyaw, dpitch = 0) { this.goal.yaw += dyaw; this.goal.pitch += dpitch; this.limit(); }
  dolly(k) { this.goal.zoom *= k; this.limit(); }
  pan(dx, dz) { this.goal.x += dx; this.goal.z += dz; this.limit(); }
  // Moves across the screen: right and down, in world units.
  slide(right, down) {
    const c = Math.cos(this.goal.yaw), s = Math.sin(this.goal.yaw);
    this.pan(right * c + down * s, -right * s + down * c);
  }
  fling(vx, vz, vyaw = 0) {
    const s = Math.hypot(vx, vz), k = s > 1400 ? 1400 / s : 1;
    this.vel.x = vx * k; this.vel.z = vz * k; this.vel.yaw = clamp(vyaw, -5, 5);
  }
  stop() { this.vel.x = this.vel.z = this.vel.yaw = 0; }

  step(dt, calm = false) {
    const v = this.vel;
    if (!this.held && (Math.abs(v.x) + Math.abs(v.z) > 2 || Math.abs(v.yaw) > 0.02)) {
      this.goal.x += v.x * dt; this.goal.z += v.z * dt; this.goal.yaw += v.yaw * dt; this.limit();
      const d = Math.exp(-dt * 4); v.x *= d; v.z *= d; v.yaw *= Math.exp(-dt * 5);
    }
    const k = calm ? 1 : 1 - Math.exp(-dt * (this.held ? 30 : 9));
    for (const key of ["yaw", "pitch", "zoom", "x", "z"]) this.now[key] += (this.goal[key] - this.now[key]) * k;
    this.now.pitch = clamp(this.now.pitch, PITCH_MIN, PITCH_MAX);
    this.update();
  }

  // Builds the matrices for the present pose.
  update() {
    const c = this.now, base = this.base || homeDist(this.W, this.H);
    let x = c.x, z = c.z, d = base * c.zoom;
    if (this.push !== 1 && this.toward) { x = this.toward[0] + (x - this.toward[0]) / this.push; z = this.toward[1] + (z - this.toward[1]) / this.push; d /= this.push; }
    const cp = Math.cos(c.pitch);
    this.dist = d;
    this.at = [x, this.lift, z];
    this.eye = [x + Math.sin(c.yaw) * cp * d, this.lift + Math.sin(c.pitch) * d, z + Math.cos(c.yaw) * cp * d];
    this.view = lookAt(this.eye, this.at);
    this.near = Math.max(20, d * 0.12); this.far = d + 4200;
    this.vp = mul4(persp(FOV, this.W / this.H, this.near, this.far, (this.shift[0] / this.W) * 2, (-this.shift[1] / this.H) * 2), this.view.m);
    this.focal = this.H / 2 / Math.tan(FOV / 2); // css px per unit at distance 1
    this.scale = this.focal / d;                 // css px per unit at the target
  }

  // World point to css pixels: [x, y, depth].
  project(x, y, z, out = [0, 0, 0]) {
    const m = this.vp, w = m[3] * x + m[7] * y + m[11] * z + m[15];
    const iw = 1 / Math.max(w, 1e-3);
    out[0] = ((m[0] * x + m[4] * y + m[8] * z + m[12]) * iw * 0.5 + 0.5) * this.W;
    out[1] = (0.5 - (m[1] * x + m[5] * y + m[9] * z + m[13]) * iw * 0.5) * this.H;
    out[2] = w;
    return out;
  }

  // Direction of the ray through a css pixel.
  ray(px, py) {
    const { r, u, f } = this.view;
    const a = (px - this.shift[0] - this.W / 2) / this.focal, b = -(py - this.shift[1] - this.H / 2) / this.focal;
    return norm([f[0] + r[0] * a + u[0] * b, f[1] + r[1] * a + u[1] * b, f[2] + r[2] * a + u[2] * b]);
  }

  // Where the ray through a pixel meets the level y = h.
  onPlane(px, py, h = 0) {
    const d = this.ray(px, py), e = this.eye;
    const t = d[1] < -1e-4 ? Math.min((h - e[1]) / d[1], this.far) : this.far;
    return { x: e[0] + d[0] * t, z: e[2] + d[2] * t, t };
  }

  // Where it meets ground of height `ground(x, z)`.
  onGround(px, py, ground, top = 60, low = -40) {
    const d = this.ray(px, py), e = this.eye;
    if (d[1] > -1e-4) return this.onPlane(px, py, 0);
    let t0 = Math.max(0, (top - e[1]) / d[1]);
    const t1 = Math.min((low - e[1]) / d[1], this.far), n = 24, st = (t1 - t0) / n;
    const above = (t) => e[1] + d[1] * t - ground(e[0] + d[0] * t, e[2] + d[2] * t);
    if (above(t0) <= 0) return this.onPlane(px, py, ground(e[0] + d[0] * t0, e[2] + d[2] * t0));
    for (let i = 1; i <= n; i++) {
      let t = t0 + st;
      if (above(t) <= 0) {
        let a = t0, b = t;
        for (let k = 0; k < 14; k++) { const m = (a + b) / 2; if (above(m) > 0) a = m; else b = m; }
        t = (a + b) / 2;
        return { x: e[0] + d[0] * t, z: e[2] + d[2] * t, t };
      }
      t0 = t;
    }
    return this.onPlane(px, py, 0);
  }

  // Distance along the ray to an upright cylinder, or Infinity.
  hitPost(px, py, x, z, y0, y1, r) {
    const d = this.ray(px, py), e = this.eye;
    const ox = e[0] - x, oz = e[2] - z, A = d[0] * d[0] + d[2] * d[2];
    let best = Infinity;
    if (A > 1e-9) {
      const B = ox * d[0] + oz * d[2], C = ox * ox + oz * oz - r * r, D = B * B - A * C;
      if (D < 0) return Infinity;
      const t = (-B - Math.sqrt(D)) / A, y = e[1] + d[1] * t;
      if (t > 0 && y >= y0 && y <= y1) best = t;
    }
    if (d[1] < -1e-6) {
      const t = (y1 - e[1]) / d[1], hx = ox + d[0] * t, hz = oz + d[2] * t;
      if (t > 0 && hx * hx + hz * hz <= r * r) best = Math.min(best, t);
    }
    return best;
  }
}

// Picks what lies under a pixel. `posts` are [{ x, z, y, r, h }] standing on
// the ground; `spots` are flat [{ x, z, y }]. A post struck by the ray wins
// over the ground behind it; otherwise the nearest spot within reach.
export function pick(cam, px, py, ground, posts, spots, reach = 50) {
  const g = cam.onGround(px, py, ground);
  let hit = null, bt = Infinity;
  // keep small targets tappable from afar
  const minR = 20 / cam.scale;
  for (const p of posts) {
    const t = cam.hitPost(px, py, p.x, p.z, p.y - 4, p.y + p.h, Math.max(p.r, minR * 0.8));
    if (t < bt) { bt = t; hit = p; }
  }
  let near = null, bd = Math.max(reach, minR * 1.3);
  for (const s of spots) {
    const d = Math.hypot(s.x - g.x, s.z - g.z);
    if (d < bd) { bd = d; near = s; }
  }
  // a spot squarely under the finger beats the eaves of a post in front
  if (hit && near && bd < 22 && bt > g.t - 30) hit = null;
  return { x: g.x, z: g.z, hit: hit || near };
}
