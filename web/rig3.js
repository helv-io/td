// Articulated siege engines that sit on top of tower bases. A pose is a list
// of parts in pixels of the base sprite, relative to its ground anchor, so the
// battlefield renderer and the 2D previews assemble towers the same way.
import { TOWER_ART } from "./art3.js";

const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const lerp = (a, b, t) => a + (b - a) * t;
const ease = (t) => t * t * (3 - 2 * t);

// Swing of a throwing arm: 0 cocked, 1 released. `since` is seconds since the
// last shot and `reload` the time between shots.
function swing(since, reload) {
  if (since == null || since > reload) return 0;
  const out = 0.13;
  if (since < out) return (since / out) ** 1.5;
  const back = clamp((since - 0.45) / Math.max(0.4, reload - 0.6), 0, 1);
  return 1 - ease(back);
}

// pose: { face, since, reload, tilt }
export function rigParts(S, key, rig, pose = {}) {
  const base = S[key];
  const face = pose.face || 1;
  const mx = (rig.at[0] - base.ax) * base.w, my = (rig.at[1] - base.ay) * base.h;
  const W = rig.w * base.w;
  const parts = [];
  // local x runs toward the facing side
  const put = (name, x, y, width, ox, oy, rot = 0, sy = 1) => {
    const s = S[name];
    parts.push({ s, name, x: mx + x * face, y: my + y, sc: width / s.w, sy, ox, oy, rot: rot * face, flip: face });
    return parts[parts.length - 1];
  };
  const since = pose.since ?? 99, reload = pose.reload || 2;
  let tip, top = my;
  if (rig.type === "catapult") {
    const body = S[rig.body], bh = (W * body.h) / body.w;
    const k = swing(since, reload);
    const jolt = since < 0.4 ? Math.sin((since / 0.4) * Math.PI) * W * 0.04 : 0;
    put(rig.body, -jolt, 0, W, 0.5, 0.82);
    const arm = S[rig.arm], aw = W * 1.1, ah = (aw * arm.h) / arm.w;
    // the painted arm rises about 0.2 rad from cup to hub
    const rot = lerp(0.12, 1.7, k);
    const px = W * 0.12 - jolt, py = -bh * 0.3;
    const cx = (0.17 - 0.88) * aw, cy = (0.36 - 0.32) * ah;
    const c = Math.cos(rot), n = Math.sin(rot);
    const tx = px + cx * c - cy * n, ty = py + cx * n + cy * c;
    put(rig.arm, px, py, aw, 0.88, 0.32, rot);
    if (k < 0.05 && since > 0.3) put("p-rock", tx, ty - ah * 0.08, W * 0.27, 0.5, 0.5);
    tip = [mx + (px + W * 0.25) * face, my + py - aw * 0.7];
    top = my - bh * 0.9;
  } else if (rig.type === "trebuchet") {
    const k = swing(since, reload);
    const L = W * 1.0;
    // cocked: long end down behind; released: long end high and forward
    const rot = lerp(-0.5, 1.95, k) + (since > 0.13 && since < 0.6 ? Math.sin((since - 0.13) * 22) * 0.08 * (1 - (since - 0.13) / 0.47) : 0);
    const c = Math.cos(rot), n = Math.sin(rot);
    const along = (d) => [d * c, d * n];
    const [ex, ey] = along(-L * 0.7), [wx, wy] = along(L * 0.24);
    put("r-weight", wx, wy - L * 0.02, L * 0.25, 0.5, 0.08, Math.sin(since * 9) * 0.25 * Math.max(0, 1 - since));
    put("r-beam", 0, 0, L, 0.72, 0.5, rot, 1.5);
    if (k < 0.05 && since > 0.3) put("p-rock", ex, ey + L * 0.03, L * 0.19, 0.5, 0.5);
    tip = [mx + L * 0.2 * face, my - L * 0.68];
    top = my - L * 0.3;
  } else {
    const body = S[rig.body], bh = (W * body.h) / body.w;
    const kick = since < 0.5 ? Math.exp(-since * 9) : 0;
    const tilt = clamp(pose.tilt || 0, -0.3, 0.25) - kick * 0.12;
    const [ox, oy] = rig.pivot;
    const bx = -kick * W * 0.09;
    put(rig.body, bx, 0, W, ox, oy, tilt);
    const cx = (rig.tip[0] - ox) * W, cy = (rig.tip[1] - oy) * bh;
    const c = Math.cos(tilt), n = Math.sin(tilt);
    tip = [mx + (bx + cx * c - cy * n) * face, my + cx * n + cy * c];
    top = my - bh * oy;
  }
  return { parts, tip, top };
}

// Corners of a part: top-left, top-right, bottom-right, bottom-left on screen.
export function partCorners(p) {
  const w = p.s.w * p.sc, h = p.s.h * p.sc * p.sy;
  const c = Math.cos(p.rot), n = Math.sin(p.rot);
  const at = (u, v) => {
    const x = (u - p.ox) * w * p.flip, y = (v - p.oy) * h;
    return [p.x + x * c - y * n, p.y + x * n + y * c];
  };
  return [at(0, 0), at(1, 0), at(1, 1), at(0, 1)];
}

export function towerRig(kind, level) {
  return TOWER_ART[kind].levels[level].rig;
}

// Bounds of an assembled tower around its anchor, in base pixels.
export function towerBounds(S, kind, level) {
  const key = `${TOWER_ART[kind].key}-${level}`, s = S[key], rig = towerRig(kind, level);
  let x0 = -s.ax * s.w, x1 = x0 + s.w, y0 = -s.ay * s.h, y1 = y0 + s.h;
  if (rig) for (const p of rigParts(S, key, rig).parts) for (const [x, y] of partCorners(p)) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  return { x0, y0, x1, y1, w: x1 - x0, h: y1 - y0 };
}

export function drawTower2d(ctx, atlas, kind, level, x, y, sc, pose) {
  const S = atlas.sprites, key = `${TOWER_ART[kind].key}-${level}`, s = S[key], rig = towerRig(kind, level);
  ctx.drawImage(atlas.image, s.x, s.y, s.w, s.h, x - s.w * s.ax * sc, y - s.h * s.ay * sc, s.w * sc, s.h * sc);
  if (!rig) return;
  for (const p of rigParts(S, key, rig, pose).parts) {
    ctx.save();
    ctx.translate(x + p.x * sc, y + p.y * sc);
    ctx.rotate(p.rot);
    ctx.scale(p.flip, 1);
    const w = p.s.w * p.sc * sc, h = p.s.h * p.sc * p.sy * sc;
    ctx.drawImage(atlas.image, p.s.x, p.s.y, p.s.w, p.s.h, -w * p.ox, -h * p.oy, w, h);
    ctx.restore();
  }
}

const thumbs = new Map();
// A square thumbnail of any atlas sprite or assembled tower, as an object URL.
export function thumb(atlas, key, size = 128) {
  const id = `${key}@${size}`;
  if (thumbs.has(id)) return thumbs.get(id);
  const c = document.createElement("canvas");
  c.width = c.height = size;
  const ctx = c.getContext("2d");
  ctx.imageSmoothingQuality = "high";
  const m = /^(\w+)-(\d)$/.exec(key);
  const kind = m ? TOWER_ART.findIndex((t) => t.key === m[1]) : -1;
  if (kind >= 0) {
    const b = towerBounds(atlas.sprites, kind, +m[2]);
    const sc = (size * 0.94) / Math.max(b.w, b.h);
    drawTower2d(ctx, atlas, kind, +m[2], size / 2 - ((b.x0 + b.x1) / 2) * sc, size / 2 - ((b.y0 + b.y1) / 2) * sc, sc);
  } else {
    const s = atlas.sprites[key];
    const sc = (size * 0.94) / Math.max(s.w, s.h);
    ctx.drawImage(atlas.image, s.x, s.y, s.w, s.h, (size - s.w * sc) / 2, (size - s.h * sc) / 2, s.w * sc, s.h * sc);
  }
  const url = c.toDataURL("image/png");
  thumbs.set(id, url);
  return url;
}
