// Creature animation for the painted battlefield: painted key poses blended
// with a deformable mesh that carries the gait, breathing and follow-through.

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;

export function poses(S, key) {
  const out = [S[key]];
  for (let i = 1; S[`${key}_${i}`]; i++) out.push(S[`${key}_${i}`]);
  return out;
}

// Which painted pose a unit shows right now.
export function pickPose(a) {
  const n = a.poses.length, m = a.art.move;
  if (n === 1) return 0;
  if (m === "flap") return [0, 1, 2, 1][Math.floor(a.ph * 1.6) & 3] % n;
  if (m === "soar" || m === "roll") return 0;
  if (a.act) return Math.min(n - 1, a.act);
  if (m === "gallop") return a.moving ? (Math.sin(a.step) > 0 ? 0 : 1) : 0;
  return 0;
}

const grid = new Float32Array(2 * 12 * 12);

// Draws unit `a` through board `B`. o: { scale, lift, lean, rot, still, dx, sy }
export function drawCreature(B, a, st, o = {}) {
  const art = a.art, z = B._z, m = art.move;
  const pi = o.pose ?? pickPose(a);
  const s = a.poses[pi];
  const sc = (art.h / s.bw) * (o.scale || 1);
  const w = s.w * sc * z, hh = s.h * sc * z, H = s.bw * sc * z;
  const walk = o.still ? 0 : a.moving ?? 1;
  const step = a.step || 0, t = a.clock || 0;
  const sn = Math.sin(step), cs = Math.cos(step);
  let bob = 0, squash = 1, lean = o.lean || 0, rot = o.rot || 0, shift = o.dx || 0;

  switch (m) {
    case "walk":
      bob = Math.abs(sn) * art.bob * walk;
      squash = 1 + Math.cos(step * 2) * 0.03 * walk;
      lean += (0.05 + sn * 0.03) * walk * a.face;
      break;
    case "stomp":
      bob = Math.pow(Math.abs(sn), 0.7) * art.bob * walk;
      squash = 1 - Math.pow(1 - Math.abs(sn), 4) * 0.05 * walk;
      rot += sn * 0.045 * walk;
      break;
    case "dragon":
      bob = Math.abs(sn) * art.bob * walk;
      squash = 1 - Math.pow(1 - Math.abs(sn), 4) * 0.03 * walk;
      rot += sn * 0.02 * walk;
      break;
    case "gallop":
      bob = (sn * 0.5 + 0.5) * art.bob * 1.6 * walk;
      rot += cs * 0.09 * walk * a.face;
      squash = 1 - sn * 0.05 * walk;
      break;
    case "glide":
      bob = 3 + Math.sin(t * 2.6) * art.bob;
      lean += 0.06 * walk * a.face;
      break;
    case "roll":
      bob = Math.abs(Math.sin(step * 2.3)) * art.bob * walk;
      rot += Math.sin(step * 1.7) * 0.012 * walk;
      break;
    case "flap":
      bob = Math.sin(a.ph * 1.6 * Math.PI * 0.5) * art.bob;
      break;
    case "soar":
      bob = -Math.sin(a.ph - 0.8) * art.bob;
      rot += Math.sin(a.ph - 0.8) * 0.04 * a.face;
      break;
  }
  // breathing while standing
  if (!art.fly && m !== "roll") squash += Math.sin(t * 3.2) * 0.012 * (1 - walk);
  squash *= (1 - (a.hit || 0) * 0.06) * (o.sy || 1);
  if (o.still) bob = 0;

  const lift = (art.fly || 0) + bob + (o.lift || 0);
  const X = B.sx(a.x) + (shift - a.face * (a.hit || 0) * 2.5) * z, Y = B.sy(a.y, lift);
  const flip = a.face;
  const ax = flip > 0 ? s.ax : 1 - s.ax;
  const wide = m === "soar" || m === "dragon" || m === "roll" || m === "gallop";
  const cols = wide ? 8 : 4, rows = wide ? 6 : 6;
  const cr = Math.cos(rot), sr = Math.sin(rot);
  const flap = Math.sin(a.ph || 0);
  const legs = (m === "walk" || m === "stomp" || m === "dragon") && walk > 0.01 && pi === 0;
  const stride = m === "dragon" ? 0.035 : m === "stomp" ? 0.06 : 0.085;
  const push = o.push || 0;

  let g = 0;
  for (let j = 0; j <= rows; j++) {
    const v = j / rows, up = 1 - v;
    for (let i = 0; i <= cols; i++) {
      const tu = i / cols; // texture u, 1 is the facing side
      const u = flip > 0 ? tu : 1 - tu;
      let px = (u - ax) * w * (2 - squash), py = (v - s.ay) * hh * squash;
      px += lean * up * up * H * 1.2 + lean * up * H * 0.3;
      if (legs) {
        // the two legs scissor and lift in turn
        const foot = clamp((v - 0.62) / 0.36, 0, 1);
        const side = clamp((tu - s.ax) * 5, -1, 1);
        const ph = sn * side;
        px += ph * foot * H * stride * walk * flip;
        py -= Math.max(0, cs * side) * foot * H * 0.05 * walk;
        // shoulders counter-swing
        const arm = clamp(1 - Math.abs(v - 0.5) * 4, 0, 1);
        px -= ph * arm * H * 0.025 * walk * flip;
      }
      if (m === "glide") {
        const hem = clamp((v - 0.5) / 0.5, 0, 1);
        px += Math.sin(t * 5 + tu * 5 + v * 4) * hem * H * 0.035;
      } else if (m === "gallop" && walk) {
        const tail = clamp(1 - tu * 3.5, 0, 1);
        py += Math.sin(step - 1) * tail * H * 0.12;
      } else if (m === "roll") {
        // the ram head draws back and drives forward
        const head = clamp((tu - 0.5) / 0.3, 0, 1) * clamp(1 - Math.abs(v - 0.55) * 2.2, 0, 1);
        px += push * head * H * 0.3 * flip;
      } else if (m === "soar") {
        const wing = clamp(1 - tu / 0.62, 0, 1) * clamp((0.72 - v) / 0.4, 0, 1);
        py += flap * wing * hh * 0.42;
        px += flap * wing * w * 0.06 * flip;
        const tail = clamp(1 - tu / 0.3, 0, 1) * clamp((v - 0.55) / 0.2, 0, 1);
        py += Math.sin(a.ph * 0.8 - tu * 6) * tail * hh * 0.08;
      } else if (m === "dragon") {
        const beat = Math.sin(a.wing ?? t * 2.6) * (a.beat || 1);
        const wing = clamp(1 - tu * 2.2, 0, 1) * clamp(1 - v * 1.7, 0, 1) + clamp((tu - 0.9) * 10, 0, 1) * clamp(1 - Math.abs(v - 0.45) * 4, 0, 1) * 0.6;
        py += beat * wing * hh * 0.07;
        const tail = clamp(1 - tu * 4, 0, 1) * clamp((v - 0.6) * 4, 0, 1);
        py += Math.sin(t * 2.2) * tail * hh * 0.04;
      }
      if (rot) { const qx = px * cr - py * sr; py = px * sr + py * cr; px = qx; }
      grid[g++] = X + px; grid[g++] = Y + py;
    }
  }
  const R = (cols + 1) * 2;
  for (let j = 0; j < rows; j++) {
    const v0 = lerp(s.v0, s.v1, j / rows), v1 = lerp(s.v0, s.v1, (j + 1) / rows);
    for (let i = 0; i < cols; i++) {
      const q = j * R + i * 2, r = q + R;
      B.batch.quad(grid[q], grid[q + 1], grid[q + 2], grid[q + 3], grid[r + 2], grid[r + 3], grid[r], grid[r + 1],
        lerp(s.u0, s.u1, i / cols), v0, lerp(s.u0, s.u1, (i + 1) / cols), v1, st);
    }
  }
  return lift;
}

// Screen-independent offset of a point on the current pose, in core pixels.
// `scale` and `lean` match the options given to drawCreature.
export function posePoint(a, pi, u, v, scale = 1, lean = 0) {
  const s = a.poses[pi], sc = (a.art.h / s.bw) * scale, up = 1 - v;
  const bend = lean * a.art.h * scale * (up * up * 1.2 + up * 0.3);
  return { x: (u - s.ax) * s.w * sc * a.face + bend, h: (s.ay - v) * s.h * sc + (a.art.fly || 0) };
}
