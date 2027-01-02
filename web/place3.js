// Where floating things go. Pure geometry, no DOM: given the screen, a
// popup's size, what it points at and the regions it must not cover, finds
// the free spot nearest to where the popup would like to be.
// Rects are { left, top, right, bottom } in pixels.

const EPS = 1e-6;
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);

export const rect = (left, top, width, height) => ({ left, top, right: left + width, bottom: top + height });
export const widthOf = (r) => r.right - r.left;
export const heightOf = (r) => r.bottom - r.top;
export const areaOf = (r) => Math.max(0, widthOf(r)) * Math.max(0, heightOf(r));
export const grow = (r, d) => ({ left: r.left - d, top: r.top - d, right: r.right + d, bottom: r.bottom + d });
// Touching edges do not overlap.
export const overlaps = (a, b) => a.left < b.right - EPS && b.left < a.right - EPS && a.top < b.bottom - EPS && b.top < a.bottom - EPS;
export const inside = (r, o) => r.left >= o.left - EPS && r.top >= o.top - EPS && r.right <= o.right + EPS && r.bottom <= o.bottom + EPS;
export function shared(a, b) {
  const w = Math.min(a.right, b.right) - Math.max(a.left, b.left), h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
  return w > 0 && h > 0 ? w * h : 0;
}
export function union(list) {
  const rs = list.filter(Boolean);
  if (!rs.length) return null;
  return { left: Math.min(...rs.map((r) => r.left)), top: Math.min(...rs.map((r) => r.top)), right: Math.max(...rs.map((r) => r.right)), bottom: Math.max(...rs.map((r) => r.bottom)) };
}
// The gap between two rects, 0 when they touch or overlap.
export function apart(a, b) {
  const dx = Math.max(0, a.left - b.right, b.left - a.right), dy = Math.max(0, a.top - b.bottom, b.top - a.bottom);
  return Math.hypot(dx, dy);
}

// Accepts { left, top, right, bottom } or { x, y, width, height }.
function norm(r) {
  if (!r) return null;
  const o = r.right !== undefined ? { left: r.left, top: r.top, right: r.right, bottom: r.bottom } : rect(r.x ?? r.left ?? 0, r.y ?? r.top ?? 0, r.width, r.height);
  if (![o.left, o.top, o.right, o.bottom].every(Number.isFinite)) return null;
  if (r.weight !== undefined) o.weight = r.weight;
  return o;
}
const solid = (list) => (list || []).map(norm).filter((r) => r && widthOf(r) > 0 && heightOf(r) > 0);

// ---------- free space ----------
// Every maximal rectangle of `view` that no obstacle touches.
export function freeRects(view, obstacles = []) {
  view = norm(view);
  let free = widthOf(view) > 0 && heightOf(view) > 0 ? [view] : [];
  for (const o of solid(obstacles)) {
    const next = [];
    let cut = false;
    for (const f of free) {
      if (!overlaps(f, o)) { next.push(f); continue; }
      cut = true;
      if (o.left > f.left + EPS) next.push({ left: f.left, top: f.top, right: o.left, bottom: f.bottom });
      if (o.right < f.right - EPS) next.push({ left: o.right, top: f.top, right: f.right, bottom: f.bottom });
      if (o.top > f.top + EPS) next.push({ left: f.left, top: f.top, right: f.right, bottom: o.top });
      if (o.bottom < f.bottom - EPS) next.push({ left: f.left, top: o.bottom, right: f.right, bottom: f.bottom });
    }
    if (!cut) continue;
    // drop pieces held whole by another; of equals keep the first
    next.sort((a, b) => areaOf(b) - areaOf(a));
    free = [];
    for (const r of next) if (!free.some((k) => inside(r, k))) free.push(r);
  }
  return free;
}
export const largestFree = (view, obstacles) => freeRects(view, obstacles).reduce((m, r) => (!m || areaOf(r) > areaOf(m) ? r : m), null);

// ---------- wishes ----------
export const SIDES = ["right", "left", "bottom", "top"];
// Spots on the screen, as fractions of the room left over.
export const SPOTS = {
  "top-left": [0, 0], "top-center": [0.5, 0], "top-right": [1, 0],
  "middle-left": [0, 0.5], center: [0.5, 0.5], "middle-right": [1, 0.5],
  "bottom-left": [0, 1], "bottom-center": [0.5, 1], "bottom-right": [1, 1],
};
const ALIGN = { start: 0, center: 0.5, end: 1 };

// The ideal top left corner for one wish.
function ideal(wish, w, h, view, anchor, gap, align) {
  if (typeof wish === "object") {
    // { left, top } or { x, y, ax, ay }: the point (x, y) holds that fraction of the popup
    if (wish.x !== undefined) return { x: wish.x - w * (wish.ax ?? 0.5), y: wish.y - h * (wish.ay ?? 0.5), side: wish.side || "spot" };
    return { x: wish.left, y: wish.top, side: wish.side || "spot" };
  }
  if (SPOTS[wish]) {
    const [fx, fy] = SPOTS[wish];
    return { x: view.left + (widthOf(view) - w) * fx, y: view.top + (heightOf(view) - h) * fy, side: wish };
  }
  const [side, how] = wish.split(":");
  if (!anchor || !SIDES.includes(side)) return null;
  const k = ALIGN[how || align] ?? 0.5;
  const cx = anchor.left + (widthOf(anchor) - w) * k, cy = anchor.top + (heightOf(anchor) - h) * k;
  if (side === "right") return { x: anchor.right + gap, y: cy, side };
  if (side === "left") return { x: anchor.left - gap - w, y: cy, side };
  if (side === "bottom") return { x: cx, y: anchor.bottom + gap, side };
  return { x: cx, y: anchor.top - gap - h, side };
}

// Whether a rect still lies on the side it was wished for.
function onSide(r, side, a) {
  if (side === "right") return r.left >= a.right - EPS;
  if (side === "left") return r.right <= a.left + EPS;
  if (side === "bottom") return r.top >= a.bottom - EPS;
  if (side === "top") return r.bottom <= a.top + EPS;
  return true;
}

// ---------- placing one ----------
// o.view     the screen: a rect or { width, height }
// o.size     { width, height } of the popup
// o.anchor   the rect it belongs to, kept clear unless o.overAnchor
// o.prefer   wishes in order: a side ("right", "top:start"), a spot
//            ("bottom-center") or a point ({ left, top } or { x, y, ax, ay })
// o.hard     rects never covered
// o.soft     rects covered only when it is worth it; each may carry a weight
// o.gap      distance from the anchor; o.pad clearance around hard rects
// o.margin   inset from the edges of the view
// o.step     how many pixels of detour one rank of preference is worth
// o.reach    the furthest a popup may stray from its wishes
// o.keep     an earlier result to stay with while it still works
// o.min      { width, height }: shrink down to this when nothing fits
// o.fit      (width) => height, for content that reflows when narrowed
// o.scale    smallest factor for content that scales evenly instead
// o.snap     keep to whole pixels
// Returns { ok, fits, shrunk, rect, side, scale, free, room }.
// `fits` is true at full size. Otherwise `free` is the largest free region
// and `room` the one that holds most of the popup. `ok` says a rect exists.
export function place(o) {
  const snap = !!o.snap, up = snap ? (v) => Math.ceil(v - EPS) : (v) => v, down = snap ? (v) => Math.floor(v + EPS) : (v) => v;
  const out = (r) => (snap && r ? { ...r, left: down(r.left), top: down(r.top), right: up(r.right), bottom: up(r.bottom) } : r);
  const margin = up(o.margin ?? 0), pad = up(o.pad ?? 0), gap = up(o.gap ?? pad);
  let view = grow(norm(o.view), -margin);
  if (snap) view = { left: up(view.left), top: up(view.top), right: down(view.right), bottom: down(view.bottom) };
  const anchor = out(norm(o.anchor));
  const hard = solid(o.hard).map((r) => out(pad ? grow(r, pad) : r));
  if (anchor && !o.overAnchor && areaOf(anchor) > 0) hard.push(pad ? grow(anchor, Math.min(pad, gap)) : anchor);
  const soft = solid(o.soft);
  const W = up(Math.max(0, o.size.width)), H = up(Math.max(0, o.size.height));
  const wishes = (o.prefer?.length ? o.prefer : anchor ? SIDES : ["center"]).filter(Boolean);
  const step = o.step ?? 60, reach = o.reach ?? Infinity, align = o.align || "center";
  const free = freeRects(view, hard);

  const goals = (w, h) => {
    const out = [];
    wishes.forEach((wish, i) => {
      const g = ideal(wish, w, h, view, anchor, gap, align);
      if (g && snap) { g.x = Math.round(g.x); g.y = Math.round(g.y); }
      if (g) out.push({ ...g, cost: i * step + (wish.cost || 0) });
    });
    if (!out.length) { const g = ideal("center", w, h, view); out.push({ ...g, x: down(g.x), y: down(g.y), cost: 0 }); }
    if (o.keep?.rect) {
      const k = o.keep, same = out.find((g) => g.side === k.side);
      // an anchored popup keeps its side; a loose one keeps its place
      if (same && SIDES.includes(k.side)) out.unshift({ ...same, cost: -(o.stick ?? 120) });
      else out.unshift({ x: down(k.rect.left), y: down(k.rect.top), side: k.side || "spot", cost: -(o.stick ?? 120) });
    }
    return out;
  };
  const penalty = (r) => {
    let p = 0;
    for (const s of soft) { const a = shared(r, s); if (a) p += (s.weight ?? 1) * (20 + 200 * (a / Math.max(1, Math.min(areaOf(s), areaOf(r))))); }
    return p;
  };

  const search = (w, h) => {
    if (w > widthOf(view) + EPS || h > heightOf(view) + EPS) return null;
    const rooms = free.filter((f) => widthOf(f) >= w - EPS && heightOf(f) >= h - EPS);
    if (!rooms.length) return null;
    let best = null;
    for (const g of goals(w, h)) {
      if (best && g.cost >= best.cost) continue;
      const sided = anchor && !o.overAnchor && SIDES.includes(g.side);
      for (const f of rooms) {
        const x0 = f.left, x1 = Math.max(f.left, f.right - w), y0 = f.top, y1 = Math.max(f.top, f.bottom - h);
        const bx = clamp(g.x, x0, x1), by = clamp(g.y, y0, y1);
        const tries = [[bx, by]];
        // step around whatever soft rect lies there
        if (soft.length) {
          const at = rect(bx, by, w, h);
          for (const s of soft) {
            if (!overlaps(at, s)) continue;
            for (const x of [down(s.left - w), up(s.right)]) if (x >= x0 && x <= x1) tries.push([x, by]);
            for (const y of [down(s.top - h), up(s.bottom)]) if (y >= y0 && y <= y1) tries.push([bx, y]);
          }
        }
        for (const [x, y] of tries) {
          const d = Math.hypot(x - g.x, y - g.y);
          if (d > reach && !(g.cost < 0)) continue;
          let cost = g.cost + d;
          if (best && cost >= best.cost) continue;
          const r = rect(x, y, w, h);
          let side = g.side;
          if (sided && !onSide(r, g.side, anchor)) { cost += step * 2 + 40; side = SIDES.find((s) => onSide(r, s, anchor)) || g.side; }
          if (soft.length) cost += penalty(r);
          if (!best || cost < best.cost) best = { rect: r, side, cost };
        }
      }
    }
    return best;
  };

  const hit = search(W, H);
  if (hit) return { ok: true, fits: true, shrunk: false, rect: hit.rect, side: hit.side, scale: 1, free: null, room: null };

  // nothing fits whole
  const largest = free.reduce((m, r) => (!m || areaOf(r) > areaOf(m) ? r : m), null);
  const held = (f) => Math.min(W, widthOf(f)) * Math.min(H, heightOf(f));
  const room = free.reduce((m, r) => (!m || held(r) > held(m) || (held(r) === held(m) && areaOf(r) > areaOf(m)) ? r : m), null);
  const none = { ok: false, fits: false, shrunk: false, rect: null, side: null, scale: 1, free: largest, room };
  const done = (s, scale = 1) => (s ? { ...none, ok: true, shrunk: true, rect: s.rect, side: s.side, scale } : none);

  if (o.scale && o.scale < 1) {
    const ks = free.map((f) => Math.min(1, widthOf(f) / W, heightOf(f) / H)).filter((k) => k >= o.scale).sort((a, b) => b - a);
    for (const k of ks) { const s = search(down(W * k), down(H * k)); if (s) return done(s, k); }
    return none;
  }
  if (!o.min) return none;
  const mw = Math.min(W, o.min.width ?? W), mh = Math.min(H, o.min.height ?? H);
  let best = null, seen = new Set();
  for (const f of free) {
    const w = Math.min(W, widthOf(f));
    if (w < mw - EPS || heightOf(f) < mh - EPS) continue;
    let h = Math.min(H, heightOf(f));
    if (o.fit) {
      // reflowed content needs its full height at this width, unless it may scroll
      h = w < W - EPS ? up(o.fit(w)) : H;
      if (h > heightOf(f) + EPS) { if (!o.scroll) continue; h = heightOf(f); }
    }
    const key = `${w}x${h}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const s = search(w, h);
    if (!s) continue;
    // losing area costs more than a detour, and losing width most of all
    const cost = s.cost + 600 * (1 - (w * Math.min(h, H)) / Math.max(1, W * H)) + 300 * (1 - w / Math.max(1, W));
    if (!best || cost < best.cost) best = { ...s, cost };
  }
  return done(best);
}

// ---------- placing many ----------
// Places items in order of priority (lower first, ties in the order given).
// Each placed rect becomes reserved for those after it. An item takes the
// options of place() plus `id`, `rank`, `wait` (skip it), and `then`, a list
// of fallback options tried in turn when it finds no room. An item or
// fallback with `alone` drops the shared hard rects but still avoids placed items.
// Returns a Map of id to result; results without room have `deferred` set.
export function arrange(view, hard, items, base = {}) {
  const taken = [], out = new Map();
  hard = hard || [];
  const order = items.map((it, i) => [it, i]).sort((a, b) => (a[0].rank ?? 0) - (b[0].rank ?? 0) || a[1] - b[1]).map(([it]) => it);
  for (const it of order) {
    if (it.wait) { out.set(it.id, { ok: false, fits: false, shrunk: false, rect: null, side: null, scale: 1, free: null, room: null, deferred: true }); continue; }
    const opts = typeof it.plan === "function" ? { ...it, ...it.plan(out) } : it;
    const common = { ...base, ...opts, view, hard: [...(opts.alone ? [] : hard), ...taken, ...(opts.hard || [])] };
    let res = place(common);
    for (const alt of opts.then || []) {
      if (res.ok) break;
      const a = typeof alt === "function" ? alt(res) : alt;
      if (!a) continue;
      const next = place({ ...common, ...a, hard: [...(a.alone ? [] : hard), ...taken, ...(a.hard || opts.hard || [])] });
      if (next.ok) res = { ...next, fallback: true };
    }
    res.deferred = !res.ok;
    if (res.ok) taken.push(res.rect);
    out.set(it.id, res);
  }
  return out;
}
