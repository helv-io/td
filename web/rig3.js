// Towers on 2D canvases: thumbnails and stills cut from the atlas, and the
// live 3D tower of the unlock reveal.
import { TOWER_ART } from "./art3.js";

const spriteOf = (S, kind, level) => S[`${TOWER_ART[kind].key}-${level}`];

// Bounds of a tower around its anchor, in pixels of its sprite.
export function towerBounds(S, kind, level) {
  const s = spriteOf(S, kind, level), x0 = -s.ax * s.w, y0 = -s.ay * s.h;
  return { x0, y0, x1: x0 + s.w, y1: y0 + s.h, w: s.w, h: s.h };
}

function still(ctx, atlas, s, x, y, sc) {
  ctx.drawImage(atlas.image, s.x, s.y, s.w, s.h, x - s.w * s.ax * sc, y - s.h * s.ay * sc, s.w * sc, s.h * sc);
}

// The one live view, fetched the first time a tower is asked to move.
let live = null, asked = false;
function wake() {
  if (asked || typeof document === "undefined") return;
  asked = true;
  import("./reveal3.js").then((m) => { live = m; }).catch(() => {});
}

// Draws a tower with its ground anchor at (x, y). Given a moving `pose`
// ({ since, room, drop }) it is the animated 3D model, once loaded;
// otherwise the still.
export function drawTower2d(ctx, atlas, kind, level, x, y, sc, pose) {
  const s = spriteOf(atlas.sprites, kind, level);
  if (pose && pose.since != null) {
    wake();
    if (live?.draw(ctx, atlas, kind, level, x, y, sc, pose, towerBounds(atlas.sprites, kind, level))) return;
  }
  still(ctx, atlas, s, x, y, sc);
}

const thumbs = new Map();
// A square thumbnail of any atlas sprite, as a data URL.
export function thumb(atlas, key, size = 128) {
  const id = `${key}@${size}`;
  if (thumbs.has(id)) return thumbs.get(id);
  const c = document.createElement("canvas");
  c.width = c.height = size;
  const ctx = c.getContext("2d");
  ctx.imageSmoothingQuality = "high";
  const s = atlas.sprites[key];
  const sc = (size * 0.94) / Math.max(s.w, s.h);
  ctx.drawImage(atlas.image, s.x, s.y, s.w, s.h, (size - s.w * sc) / 2, (size - s.h * sc) / 2, s.w * sc, s.h * sc);
  const url = c.toDataURL("image/png");
  thumbs.set(id, url);
  return url;
}
