// Keeps every floating piece of the interface off the text and controls
// that matter. Measures what is on screen, hands it to place3.js in order
// of priority, and moves each piece where it was told. Also owns the
// styled tooltips and the clocks of passing notices.
import { arrange, union, overlaps, widthOf, heightOf } from "./place3.js";

const $ = (id) => document.getElementById(id);
const PAD = 6, EDGE = 8;

// Who gets room first. Later pieces step around earlier ones or wait.
export const ORDER = ["inspect", "aim-tag", "prompt", "quest-intro", "splash", "extra", "hint", "paused", "range-hint", "c-note", "toast", "deed", "update", "tooltip"];
const rankOf = (id) => ORDER.indexOf(id);

// Fixed controls of the battlefield. Those marked `kids` stretch across the
// screen or have parts hanging out, so what they hold is measured.
const HUD = [[".topbar", 1], ["#sysbar", 1], ["#runbar", 1], ["#preview", 0], ["#dock", 1], ["#actions", 1], ["#viewbar", 2]];
// The same for each screen that covers the battlefield, topmost first.
const LAYERS = [
  ["fatal", ".c-panel"],
  ["loading", "#loading > *"],
  ["reveal", ".reveal-head, .reveal-words, .reveal-more"],
  ["compendium", "#stage-head, #stage-corner, #stage-bar > *, #compendium-body, #book-side, #book-fold"],
  ["boons", "#boons-title, .boon"],
  ["map-max", "#btn-max-close, #btn-scout-reset, #sim-toggles > *"],
  ["c-dialog", "#c-dialog > *"],
  ["spoils", "#spoils > *"],
  ["modes", "#modes .c-ribbon, .mode-card, .mode-nav > *, .c-corner, .acct-slot"],
  ["realm", "#realm .c-top > *, .realm-nav > *, #realm-reset"],
  ["armory", "#armory .c-top > *, .armory-detail"],
  ["quick", "#quick .c-top > *, .quick-card, .quick-bar"],
  ["deeds", "#deeds .db-top > *, .db-rail, .db-title > *, .db-head > *, .db-page"],
  ["title", ".crest, .title-acts, .title-foot"],
];
// Screens whose panels fill the view: a notice may then sit inside them,
// clear of their words and buttons.
const CROWDED = new Set(["fatal", "c-dialog", "spoils", "modes", "quick", "boons", "armory", "reveal", "deeds"]);
const WORDS = "h1, h2, h3, p, li, button:not(.mode-card, .quick-pick, .boon, .up), input, a, .c-ribbon, .run-stats, .c-stars, .spoils-crest, .c-pay, .acct-state, .acct-google, .c-chip, .c-title, .c-corner, .mode-copy, .quick-copy, .boon-copy, .legend-kit, .up strong, .up-cost, .tier header";

let H = {}, probe = null, watchSize = null, watchDom = null, watchHud = null;
const floats = [], byId = {};
let queued = false, busy = false, stale = true, hudRects = [], view = null, layer = "", placed = new Map(), reserved = [];

// ---------- measuring ----------
const shown = (el) => !!el && !el.hidden && el.isConnected;
const outer = (r) => ({ left: Math.floor(r.left), top: Math.floor(r.top), right: Math.ceil(r.right), bottom: Math.ceil(r.bottom) });
const plain = (r) => (r.width > 0 && r.height > 0 ? { left: r.left, top: r.top, right: r.right, bottom: r.bottom } : null);

// The box an element takes at rest, ignoring a passing pop or pulse.
function restBox(el) {
  const r = el.getBoundingClientRect();
  if (!(r.width > 0 && r.height > 0)) return null;
  const w = el.offsetWidth, h = el.offsetHeight;
  if (w && h && (Math.abs(r.width - w) > 1.5 || Math.abs(r.height - h) > 1.5)) {
    const cx = (r.left + r.right) / 2, cy = (r.top + r.bottom) / 2;
    return { left: cx - w / 2, top: cy - h / 2, right: cx + w / 2, bottom: cy + h / 2 };
  }
  return plain(r);
}
// A control together with what hangs out of it.
const HANGS = ".btn-label, .btn-cost, .c-badge, .stage-head, .c-close, .relic b";
function reach(el) {
  const r = restBox(el);
  if (!r) return null;
  const parts = [r];
  for (const c of el.querySelectorAll(HANGS)) { const q = plain(c.getBoundingClientRect()); if (q) parts.push(q); }
  return union(parts);
}

function readView() {
  const W = document.documentElement.clientWidth || innerWidth, Hh = document.documentElement.clientHeight || innerHeight;
  const s = getComputedStyle(probe);
  const [t, r, b, l] = [s.paddingTop, s.paddingRight, s.paddingBottom, s.paddingLeft].map((v) => parseFloat(v) || 0);
  view = { left: l, top: t, right: W - r, bottom: Hh - b };
  Object.assign(view, { W, H: Hh, upright: W <= 820 && Hh > 500, low: Hh <= 500 });
}

function readHud() {
  const out = [];
  const take = (el, how, id) => {
    if (!shown(el)) return;
    let r;
    if (how === 1) r = union([...el.children].filter(shown).map(reach));
    else if (how === 2) r = union([restBox(el), ...[...el.children].filter(shown).map(reach)]);
    else r = reach(el);
    if (r) out.push({ ...outer(r), id });
  };
  for (const [sel, how] of HUD) take(document.querySelector(sel), how, sel);
  for (const el of document.querySelectorAll("[data-reserve]")) if (!el.closest("[hidden]")) take(el, 2, el.id || "reserve");
  return out;
}
function boxes(root, sel, deep = false) {
  const out = [];
  for (const el of root.querySelectorAll(sel)) {
    if (el.closest("[hidden]")) continue;
    const r = deep ? reach(el) : restBox(el);
    if (r && overlaps(r, view)) out.push(outer(r));
  }
  return out;
}
function topLayer() {
  for (const [id] of LAYERS) if (shown($(id))) return id;
  return shown($("hud")) ? "hud" : "";
}

// ---------- pieces ----------
function add(id, el, def) {
  if (!el || byId[id]) return byId[id];
  const f = { id, el, where: "hud", rank: rankOf(def.as || id), size: null, res: null, cell: null, box: null, on: false, ...def };
  el.setAttribute("data-placed", "");
  floats.push(f); byId[id] = f;
  watchSize.observe(el);
  watchDom.observe(el, { attributes: true, attributeFilter: ["hidden"], childList: true, subtree: true, characterData: true });
  return f;
}
const forget = (f) => { f.size = null; f.fits = null; };

function loosen(f) {
  const s = f.el.style;
  if (f.tight) { s.width = s.maxWidth = s.maxHeight = s.height = ""; f.el.removeAttribute("data-shrunk"); f.tight = false; }
  if (f.scaled) { s.scale = s.transformOrigin = ""; f.scaled = false; }
}
function tighten(f, w, h) {
  const s = f.el.style;
  f.tight = true;
  f.el.setAttribute("data-shrunk", "");
  s.maxWidth = s.width = `${w}px`;
  s.maxHeight = h ? `${h}px` : "";
  // a grid only gives way inside a fixed height
  if (f.fixed) s.height = h ? `${h}px` : "";
}
function natural(f) {
  if (f.size) return f.size;
  if (f.measure) return (f.size = f.measure());
  loosen(f);
  const el = f.el, w = el.offsetWidth, h = el.offsetHeight, r = el.getBoundingClientRect();
  // offset sizes round; never promise less than is drawn
  const up = (o, v) => (Math.abs(o - v) < 1 ? Math.ceil(v - 0.01) : o);
  return (f.size = { width: up(w, r.width), height: up(h, r.height) });
}
// Height of reflowing content at a given width, remembered per content.
function fitter(f) {
  const fits = (f.fits ||= new Map());
  return (w) => {
    w = Math.floor(w);
    if (!fits.has(w)) {
      const was = f.tight ? [f.el.style.width, f.el.style.maxHeight] : null;
      tighten(f, w, 0);
      const r = f.el.getBoundingClientRect().height, o = f.el.offsetHeight;
      fits.set(w, Math.abs(o - r) < 1 ? Math.ceil(r - 0.01) : o + 1);
      if (was) { [f.el.style.width, f.el.style.maxHeight] = was; f.el.style.maxWidth = was[0]; } else loosen(f);
    }
    return fits.get(w);
  };
}
const reflow = (f, it) => ({ min: { width: Math.min(it.size.width, f.flow), height: 0 }, fit: fitter(f) });

function put(f, res) {
  const el = f.el;
  if (!res.ok) {
    if (!el.hasAttribute("data-wait")) el.setAttribute("data-wait", "");
    clock(f, false);
    return;
  }
  f.res = res;
  const r = res.rect, w = widthOf(r), h = heightOf(r), x = r.left, y = r.top;
  if (f.apply) f.apply(res, x, y, w, h);
  else {
    if (res.shrunk && res.scale < 1) { if (f.tight) loosen(f); el.style.transformOrigin = "0 0"; el.style.scale = String(Math.min(w / f.size.width, h / f.size.height)); f.scaled = true; }
    else if (res.shrunk) tighten(f, w, h);
    else loosen(f);
    const at = `${x},${y}`;
    if (f.at !== at) { el.style.left = `${x}px`; el.style.top = `${y}px`; f.at = at; }
  }
  if (el.dataset.side !== (res.side || "")) el.dataset.side = res.side || "";
  if (el.hasAttribute("data-wait")) el.removeAttribute("data-wait");
  clock(f, true);
}

// ---------- clocks that run only while seen ----------
const find = (el) => (typeof el === "string" ? byId[el] : floats.find((q) => q.el === el));
// Calls `done` once `el` has been on screen for `ms`.
export function expire(el, ms, done, woke) {
  const f = find(el);
  if (!f) { setTimeout(done, ms); return; }
  unexpire(f.el);
  f.clock = { left: ms, done, woke, t: 0, from: 0, idle: 0, born: topLayer() };
  f.res = null; forget(f);
  refloat(f.el);
}
export function unexpire(el) {
  const f = find(el);
  if (f?.clock) { clearTimeout(f.clock.t); clearTimeout(f.clock.idle); f.clock = null; }
}
function clock(f, on) {
  const c = f.clock;
  if (!c) return;
  // news that finds no room for too long goes stale
  if (on || layer !== "hud" || !f.stale) { clearTimeout(c.idle); c.idle = 0; }
  else c.idle ||= setTimeout(() => { f.clock = null; c.done(); }, f.stale);
  if (on && !c.t) {
    c.from = performance.now();
    c.t = setTimeout(() => { f.clock = null; c.done(); }, c.left);
    c.woke?.();
  } else if (!on && c.t) {
    clearTimeout(c.t); c.t = 0;
    // a notice cut short comes back for long enough to read
    c.left = Math.max(Math.min(1200, c.left), c.left - (performance.now() - c.from));
  }
}

// ---------- scheduling ----------
// Asks for a new pass before the next paint. With an element, only that
// piece is measured again.
export function refloat(el, now = false) {
  if (!watchDom) return;
  const f = el && find(el);
  if (f) forget(f); else stale = true;
  if (now) {
    // placed at once, then looked at again when the rest of this update lands
    if (f) { f.res = f.core = null; f.early = true; }
    stale = true; layout();
    if (f) { f.fresh = true; f.early = false; }
  }
  if (queued) return;
  queued = true;
  queueMicrotask(layout);
}

// Ties a piece to a cell of the battlefield; a null column frees it.
export function anchorAt(id, col, row, others = null) {
  const f = byId[id];
  if (!f) return;
  f.others = others;
  if (col == null) { if (f.cell) { f.cell = f.box = f.res = null; refloat(f.el); } return; }
  if (f.cell && f.cell.col === col && f.cell.row === row) return;
  f.cell = { col, row }; f.box = f.res = null;
  refloat(f.el);
}
// The rect a piece belongs to: `el.near`, set by whoever moves it, or its cell.
function boxFor(f) {
  const n = f.el.near;
  if (n && n.right > n.left && n.bottom > n.top) return n;
  return f.cell ? cellBox(f.cell) : null;
}
function cellBox(c) {
  const b = H.board?.boxOf?.(c.col, c.row);
  return b && Number.isFinite(b.left + b.top + b.right + b.bottom) && b.right > b.left && b.bottom > b.top ? b : null;
}
// Call every frame. Touches no layout unless an anchored cell moved.
export function follow() {
  if (layer !== "hud" || queued) return;
  for (const f of floats) {
    if (!(f.cell || f.el.near) || !f.on) continue;
    if (f.rising && !H.board.gliding()) { layout(); return; }
    const b = boxFor(f), o = f.box;
    if (!b) continue;
    if (!o || Math.abs(b.left - o.left) > 0.75 || Math.abs(b.top - o.top) > 0.75 || Math.abs(b.right - o.right) > 0.75 || Math.abs(b.bottom - o.bottom) > 0.75) { layout(); return; }
  }
}

function layout() {
  queued = false;
  if (busy) return;
  busy = true;
  try { pass(); } finally { busy = false; watchDom.takeRecords(); }
}

function pass() {
  if (!view) readView();
  const now = topLayer();
  if (now !== layer) {
    layer = now; stale = true;
    for (const f of floats) { f.res = null; forget(f); }
    if (tip.el && !inLayer(tip.el)) hideTip();
  }
  adopt();
  const live = [];
  for (const f of floats) {
    if (!shown(f.el) || f.el.parentElement?.closest("[hidden]")) {
      if (f.on) {
        f.on = false; f.res = f.roomed = f.raised = null; f.rising = false; forget(f); loosen(f);
        f.el.removeAttribute("data-wait");
        if (f.clock) unexpire(f.el);
      }
      continue;
    }
    f.on = true;
    if (f.where !== "any" && f.where !== layer) { put(f, { ok: false }); continue; }
    if (f.skip?.()) { f.res = null; continue; }
    live.push(f);
  }
  if (!live.length) { placed = new Map(); return; }

  let hard = [], soft = [], words = null;
  if (layer === "hud") {
    if (stale) hudRects = readHud();
    hard = hudRects;
  } else if (layer) {
    const root = $(layer);
    hard = boxes(root, LAYERS.find(([id]) => id === layer)[1], true);
    if (layer === "realm") soft = boxes(root, ".node.open, .node.open .node-name").map((r) => ({ ...r, weight: 2 }));
    if (layer === "armory") soft = boxes(root, ".armory-list");
  }
  stale = false;
  reserved = hard;
  const inner = () => (words ||= boxes($(layer), WORDS));
  const ctx = { view, hard, soft, layer, hud: (id) => (layer === "hud" ? hudRects.find((r) => r.id === id) : null) };

  // the cell a control points at stays in sight for everything else too
  const cells = [];
  for (const f of live) {
    if (f.where === "any") f.el.classList.toggle("over", layer !== "hud");
    f.box = boxFor(f);
    if (f.box && !f.tag) cells.push({ ...outer(f.box), of: f.id });
  }
  ctx.cells = cells;

  const items = live.map((f) => {
    const size = natural(f);
    const it = { id: f.id, rank: f.rank, size, soft, keep: f.sticky !== false && f.res && !f.fresh ? f.res : null };
    f.fresh = false;
    const plan = f.plan(ctx, f, it);
    if (plan === false) return { id: f.id, rank: f.rank, wait: true };
    Object.assign(it, plan);
    if (f.flow && !it.min && !it.then) it.then = [reflow(f, it)];
    if (CROWDED.has(layer) && f.where === "any") {
      const near = it.reach ? { reach: it.reach } : {};
      it.then = [...(it.then || []),
        () => ({ ...(f.flow ? reflow(f, it) : {}), alone: true, hard: inner(), soft: [], pad: 4, ...near }),
        ...(f.must ? [() => ({ alone: true, hard: [], min: null, fit: null, reach: Infinity, soft: inner().map((r) => ({ ...r, weight: 3 })) })] : [])];
    }
    return it;
  });
  placed = arrange({ left: view.left, top: view.top, right: view.right, bottom: view.bottom }, hard, items, { pad: PAD, margin: EDGE, snap: true });
  for (const f of live) {
    const res = placed.get(f.id);
    // a crest crowded out midway takes its leave
    if (!res.ok && f.leave) { f.leave(); f.on = false; f.res = null; forget(f); refloat(); continue; }
    put(f, res);
    if (f.id === "inspect" && res.ok) makeRoom(ctx, f, res.rect);
  }
}

// A panel that found no room beside its tower asks the camera to slide the
// tower out from under it, once per selection or fold.
function makeRoom(ctx, f, r) {
  if (!f.box || !f.cell) return;
  const key = `${f.cell.col},${f.cell.row},${f.el.classList.contains("open")}`;
  if (f.roomed === key) return;
  f.roomed = key;
  const b = f.box, gap = PAD * 3;
  if (f.rising) return;
  if (!overlaps(r, b)) return;
  if (view.upright) {
    const top = ceiling(ctx) + gap;
    if (floor(ctx) - top - (b.bottom - b.top) >= 160) H.board?.shift?.(0, top - b.top);
    return;
  }
  const right = r.right + gap - b.left, left = r.left - gap - b.right;
  const canR = b.right + right < view.right - 60, canL = b.left + left > view.left + 60;
  if (canR && (!canL || right < -left)) H.board?.shift?.(right, 0);
  else if (canL) H.board?.shift?.(left, 0);
}

// ---------- where each piece likes to be ----------
const midX = () => (view.left + view.right) / 2;
// The lowest edge of the controls along the top, across the given span.
function ceiling(ctx, x0 = view.left, x1 = view.right) {
  let y = view.top;
  for (const r of ctx.hard) if (r.top < view.H * 0.4 && r.right > x0 && r.left < x1) y = Math.max(y, r.bottom);
  return y;
}
function floor(ctx, x0 = view.left, x1 = view.right) {
  let y = view.bottom;
  for (const r of ctx.hard) if (r.bottom > view.H * 0.6 && r.top > view.H * 0.4 && r.right > x0 && r.left < x1) y = Math.min(y, r.top);
  return y;
}
const under = (ctx, w, extra = 0) => ({ x: midX(), y: ceiling(ctx, midX() - w / 2, midX() + w / 2) + PAD + extra, ay: 0, side: "top-center" });
const sides = (b) => (view.right - b.right >= b.left - view.left ? ["right", "left", "bottom", "top"] : ["left", "right", "bottom", "top"]);
const isPrompt = () => $("btn-hint-skip").hidden && $("btn-hint").hidden;
const up = (id) => shown(byId[id]?.el);

function planInspect(ctx, f, it) {
  const b = f.box && outer(f.box), w = it.size.width, h = it.size.height;
  const least = H.inspectMin?.() || { width: 290, height: h, fair: h };
  const min = { width: Math.min(w, least.width), height: Math.min(h, least.height) };
  const fair = { width: w, height: Math.min(h, least.fair ?? least.height) };
  let o, stay = [];
  if (view.upright) {
    // docked above the controls, rising just clear of a tower that stands there
    const dock = { x: midX(), y: floor(ctx) - PAD, ay: 1, side: "bottom-center" };
    o = { anchor: b, prefer: [dock, under(ctx, w)], step: 260, keep: null };
    // unfolding keeps the sheet docked and scrolls, while enough of it shows
    if (b && fair.height < h) stay = [{ prefer: [dock], reach: 0 }, { prefer: [dock], reach: 0, min: fair }];
    const key = f.cell && `${f.cell.col},${f.cell.row},${f.el.classList.contains("open")}`;
    if (key !== f.raised) {
      f.raised = key; f.rising = false;
      // Unfolding under a low tower slides the view up, so that the sheet
      // stays under the thumb and grows as the tower makes way.
      const need = b ? b.bottom + PAD + h - dock.y : 0;
      if (stay.length && need > PAD && f.res?.side === "bottom-center" && !up("splash")) {
        const lift = (top) => !!H.board?.liftView?.(f.cell.col, f.cell.row, need + 4, ceiling(ctx) + top, (n) => dock.y - n.bottom - PAD >= fair.height + 2);
        // where it can, keep a strip above the tower for passing notices
        f.rising = lift(76) || lift(PAD * 2);
      }
    } else if (f.rising && !H.board.gliding()) f.rising = false;
    if (f.rising && stay.length) {
      const low = { width: w, height: Math.min(h, least.bare ?? least.height) };
      stay.push({ prefer: [dock], reach: 0, min: low }, { prefer: [dock], reach: 0, anchor: null, hard: [{ left: view.left, right: view.right, top: view.top, bottom: dock.y - low.height - PAD }], min: low });
    }
  } else if (b) {
    const others = (f.others?.() || []).map(cellBox).filter(Boolean).map((r) => ({ ...r, weight: 0.6 }));
    o = { anchor: b, prefer: sides(b), gap: 12, step: 90, stick: 260, soft: others };
  } else o = { prefer: ["bottom-center"] };
  // unfolded details leave some room for a wave crest
  const sp = byId.splash;
  if (sp?.on && up("splash") && fair.height < h) {
    const size = natural(sp), cw = size.width * 0.62, ch = size.height * 0.62, crest = sp.res?.rect;
    if (!sp.core) {
      const cx = crest ? (crest.left + crest.right) / 2 : midX();
      const top = crest ? (crest.top + crest.bottom - ch) / 2 : ceiling(ctx, cx - cw / 2, cx + cw / 2) + PAD;
      sp.core = [{ left: cx - cw / 2, right: cx + cw / 2, top, bottom: top + ch }];
    }
    const core = sp.core, home = stay[0] || {};
    stay = [{ ...home, hard: core }, { ...home, hard: core, min: fair }, ...(stay.length ? [{ hard: core, min: fair }] : []), ...stay];
  }
  // and for a notice, which often answers a tap on the panel itself
  const note = ["toast", "deed"].map((id) => byId[id]).find((n) => n?.on && up(n.id) && !(n.clock && n.clock.born !== "hud"));
  if (note && stay.length && !up("splash")) {
    const nh = natural(note).height + PAD * 2;
    const band = (y) => [{ left: view.left, right: view.right, top: y, bottom: y + nh }];
    const low = { width: w, height: min.height };
    const above = ceiling(ctx) + PAD, give = [above + nh + PAD <= b.top ? band(above) : band(b.bottom + PAD)].flatMap((core) => [{ prefer: stay[0].prefer, reach: 0, hard: core, min: fair }, { prefer: stay[0].prefer, reach: 0, hard: core, min: low }]);
    stay = [...give, ...stay];
  }
  const free = { hard: [], reach: Infinity, prefer: o.prefer, min: null };
  const tries = [...stay, {}, { min: { width: w, height: min.height } }, { min }];
  // A short phone with the tower mid screen, or a deep zoom, leaves no
  // usable room beside the tower. Then the controls and the panel win.
  if (b) {
    const loose = { anchor: null, soft: [{ ...b, weight: 4 }], prefer: view.upright ? o.prefer : ["bottom-center", "middle-left", "middle-right"] };
    tries.push(loose, { ...loose, min });
  }
  // squeezed on every side: the panel must stay usable
  const bare = { width: Math.min(w, 240), height: Math.min(h, least.bare ?? least.height) };
  tries.push({ anchor: null, prefer: ["bottom-center"], min: bare, pad: 0 });
  const [first, ...then] = tries.map((t) => ({ ...free, ...t }));
  return { ...o, ...first, then };
}
function planHint(ctx, f, it) {
  const prompt = isPrompt();
  if (!prompt && (up("splash") || up("quest-intro"))) return false;
  const w = it.size.width, spot = under(ctx, w, view.upright ? 4 : 0);
  if (!view.upright && !view.low) spot.y = Math.max(spot.y, view.top + 64);
  const hard = ctx.cells;
  return {
    rank: rankOf(prompt ? "prompt" : "hint"), prefer: [spot], hard,
    then: [reflow(f, it), { ...reflow(f, it), min: { width: Math.min(w, 200), height: Math.min(it.size.height, 90) }, scroll: true }, { hard: [] }],
  };
}
function planIntro(ctx, f, it) {
  if (up("inspect")) return false;
  return { prefer: [{ x: midX(), y: Math.max(view.H * (view.low ? 0.18 : 0.24), ceiling(ctx, midX() - it.size.width / 2, midX() + it.size.width / 2) + PAD), ay: 0, side: "top-center" }], scale: 0.6 };
}
function planPaused(ctx, f, it) {
  return { prefer: [{ x: midX(), y: view.H * 0.42, side: "center" }], hard: ctx.cells, then: [{ scale: 0.6 }, { hard: [] }] };
}
function planToast(ctx, f, it) {
  const w = it.size.width;
  // news of the battle stays with the battle
  if (f.clock?.born === "hud" && layer !== "hud") return false;
  if (layer !== "hud") return { prefer: ["top-center", "bottom-center"], step: 200 };
  const wide = !view.upright && !view.low;
  const spot = wide ? { x: view.right - 12, y: view.top + 12, ax: 1, ay: 0, side: "top-right" } : under(ctx, w);
  return { prefer: [spot], hard: ctx.cells, stick: 160, then: [reflow(f, it), { scale: 0.8 }] };
}
function planDeed(ctx, f, it) {
  if (layer !== "hud") return { prefer: ["top-center", "bottom-center"], step: 200 };
  // news earned as a wave begins waits for its crest, or it would sit mid field
  if (!f.res && up("splash")) return false;
  return { prefer: [under(ctx, it.size.width)], hard: ctx.cells, stick: 160, then: [{ scale: 0.75 }] };
}
function planUpdate() {
  if (shown($("hud"))) return false;
  return { prefer: ["bottom-center", "top-center"], step: 200, then: [{ scale: 0.8 }] };
}
function planNote(ctx, f, it) { return { prefer: [under(ctx, it.size.width, 8)] }; }
function planRange() { return { prefer: ["top-left", "top-center"] }; }

// ---------- the wave splash ----------
let splash = null;
function planSplash(ctx, f, it) {
  const w = it.size.width, home = splash.home();
  const y = Math.max(home, ceiling(ctx, midX() - w * (view.upright ? 0.5 : 0.3), midX() + w * (view.upright ? 0.5 : 0.3)) + (view.low ? PAD : 10));
  const spot = { x: midX(), y, ay: 0, side: "top-center" };
  // full size first; a smaller crest near home beats a full one far away
  // the wave preview leaves as the wave begins, a moment after this
  const rest = f.early ? ctx.hard.filter((r) => r.id !== "#preview") : ctx.hard, cells = [...rest, ...ctx.cells];
  return {
    prefer: [spot], alone: true, hard: cells, reach: Math.max(160, view.H * 0.3), stick: 80,
    then: [{ alone: true, scale: 0.7 }, { alone: true, reach: Infinity }, { alone: true, reach: Infinity, scale: 0.6 }, { alone: true, reach: Infinity, hard: rest, scale: 0.6 }],
  };
}

// A tag that rides beside what is being aimed.
function planTag(ctx, f) {
  if (!f.box) return false;
  return { anchor: outer(f.box), prefer: ["top", "right", "left", "bottom"], gap: 6, step: 50, reach: 160, stick: 60 };
}
// Pieces other code adds with `data-float`.
function adopt() {
  if (!adoptDue) return;
  adoptDue = false;
  for (const el of document.querySelectorAll("[data-float]:not([data-placed])")) {
    const id = el.id || `extra${floats.length}`;
    add(id, el, { as: "extra", flow: 160, plan: (ctx, f, it) => (f.box ? planTag(ctx, f) : { prefer: [el.dataset.float || under(ctx, it.size.width)], hard: ctx.cells }) });
  }
}
let adoptDue = true;

// ---------- tooltips ----------
const tip = { box: null, el: null, timer: 0, gone: 0, touch: false };
const TIPPED = "[data-hint], [data-tip]";
const tipText = (el) => el.dataset.hint || el.dataset.tip || "";
const inLayer = (el) => el.isConnected && !el.closest("[hidden]") && (layer === "hud" ? !el.closest(".camp, #compendium, #map-max") : !!$(layer)?.contains(el));

// Native titles cannot be placed, so any that turn up become tooltips.
function tame(el) {
  const t = el.getAttribute("title");
  if (t == null || el.closest("svg, iframe")) return;
  el.removeAttribute("title");
  if (!t) return;
  el.dataset.hint = t;
  const named = el.getAttribute("aria-label") || el.getAttribute("aria-labelledby") || el.textContent.trim() || el.querySelector("img[alt]:not([alt=''])");
  if (!named) el.setAttribute("aria-label", t);
  else if (!String(named).includes(t) && !el.textContent.includes(t)) el.setAttribute("aria-description", t);
}
function tameAll(root) {
  if (root.nodeType !== 1) return;
  if (root.hasAttribute("title")) tame(root);
  for (const el of root.querySelectorAll("[title]")) tame(el);
}

function showTip(el, touch = false) {
  const text = tipText(el);
  if (!text || !inLayer(el)) return;
  clearTimeout(tip.gone);
  if (tip.told && tip.told !== el) { tip.told.removeAttribute("aria-describedby"); tip.told = null; }
  tip.el = el; tip.touch = touch;
  tip.box.textContent = text;
  tip.box.hidden = false;
  const name = el.getAttribute("aria-label") || el.textContent.trim();
  if (!name.includes(text) && !el.hasAttribute("aria-description") && !el.hasAttribute("aria-describedby")) { el.setAttribute("aria-describedby", "tooltip"); tip.told = el; }
  const f = byId.tooltip;
  f.res = null; forget(f);
  refloat(tip.box);
  if (touch) tip.gone = setTimeout(hideTip, 2600);
}
export function hideTip() {
  clearTimeout(tip.timer); clearTimeout(tip.gone);
  if (tip.told) { tip.told.removeAttribute("aria-describedby"); tip.told = null; }
  tip.el = null; tip.next = null;
  if (tip.box && !tip.box.hidden) tip.box.hidden = true;
}
function planTip(ctx, f, it) {
  const el = tip.el;
  if (!el || !inLayer(el)) { queueMicrotask(hideTip); return false; }
  const text = tipText(el);
  if (!text) { queueMicrotask(hideTip); return false; }
  if (tip.box.textContent !== text) { tip.box.textContent = text; forget(f); it.size = natural(f); }
  const a = restBox(el);
  if (!a) return false;
  // inside a panel the tip hangs off the panel's edge, in line with its control
  const host = el.closest("[data-tip-host]");
  let anchor = outer(a);
  const low = (a.top + a.bottom) / 2 > view.H / 2;
  let prefer = low ? ["top", "bottom", "left", "right"] : ["bottom", "top", "left", "right"];
  if (host) {
    const h = byId[host.id]?.res?.rect || restBox(host);
    if (h) {
      anchor = { left: anchor.left, right: anchor.right, top: Math.floor(h.top), bottom: Math.ceil(h.bottom) };
      const above = h.top - view.top, below = view.bottom - h.bottom;
      prefer = above >= below ? ["top", "bottom"] : ["bottom", "top"];
    }
  }
  return { anchor, prefer, gap: PAD + 2, step: 50, reach: 220, keep: null, hard: ctx.cells, then: [{ ...reflow(f, it), reach: 320 }, ...(tip.touch ? [{ ...reflow(f, it), reach: Infinity, hard: [] }] : [])] };
}

function bindTips() {
  tip.box = document.createElement("div");
  tip.box.id = "tooltip"; tip.box.setAttribute("role", "tooltip"); tip.box.hidden = true;
  document.body.append(tip.box);
  add("tooltip", tip.box, { where: "any", plan: planTip, flow: 140, sticky: false });

  const target = (t) => t?.closest?.(TIPPED);
  document.addEventListener("pointerover", (ev) => {
    if (ev.pointerType !== "mouse") return;
    if (ev.target.hasAttribute?.("title")) tame(ev.target);
    const el = target(ev.target);
    if (el === (tip.next || tip.el)) return;
    const warm = !!tip.el && !tip.touch;
    hideTip();
    if (!el || ev.buttons) return;
    tip.next = el;
    tip.timer = setTimeout(() => { tip.next = null; showTip(el); }, warm ? 60 : 380);
  });
  document.addEventListener("pointerout", (ev) => {
    if (ev.pointerType === "mouse" && !ev.relatedTarget) hideTip();
  });
  document.addEventListener("pointerdown", (ev) => {
    const was = tip.el;
    hideTip();
    tip.was = was;
  }, true);
  // a tap on something that only informs shows its tip for a moment
  document.addEventListener("click", (ev) => {
    const el = target(ev.target);
    if (!el || el.dataset.tip || el.matches("button, a, input, [role=button], [data-act]") || el.closest("button, [data-act]")) return;
    if (ev.pointerType === "mouse" || (!ev.pointerType && matchMedia("(hover: hover)").matches)) return;
    if (tip.was !== el) showTip(el, true);
  });
  document.addEventListener("focusin", (ev) => {
    if (ev.target.hasAttribute?.("title")) tame(ev.target);
    const el = target(ev.target);
    if (el && keyed && el.matches(":focus-visible")) showTip(el);
  });
  document.addEventListener("focusout", (ev) => { if (tip.el && tip.el === target(ev.target) && !tip.touch) hideTip(); });
  let keyed = false;
  window.addEventListener("keydown", (ev) => {
    keyed = ev.key === "Tab";
    if (ev.key === "Escape" && tip.el) hideTip();
  }, true);
  window.addEventListener("wheel", () => { if (tip.el) hideTip(); }, { passive: true });
  document.addEventListener("scroll", () => { if (tip.el) hideTip(); if (layer !== "hud") refloat(); }, { capture: true, passive: true });
  // a fullscreen element hides whatever lies outside it
  document.addEventListener("fullscreenchange", () => { hideTip(); (document.fullscreenElement || document.body).append(tip.box); });
}

// ---------- setup ----------
// hooks: { board, splash: splashPiece(), inspectMin() }
export function bindFloats(hooks) {
  H = hooks;
  probe = document.createElement("div");
  probe.id = "float-probe";
  document.body.append(probe);

  watchSize = new ResizeObserver((entries) => {
    for (const e of entries) {
      const f = find(e.target);
      if (!f) { refloat(); continue; }
      if (!f.on || !f.size || f.measure) continue;
      const w = f.el.offsetWidth, h = f.el.offsetHeight;
      if (!w || !h) continue;
      if (f.tight) {
        // content inside a squeezed piece changed
        if (h < heightOf(f.res.rect) - 2) refloat(f.el);
      } else if (Math.abs(w - f.size.width) > 1 || Math.abs(h - f.size.height) > 1) refloat(f.el);
    }
  });
  watchDom = new MutationObserver((list) => {
    for (const m of list) {
      const f = floats.find((q) => q.el === m.target || q.el.contains(m.target));
      if (!f) continue;
      if (m.type === "attributes" && m.target === f.el) { if (f.on === !f.el.hidden) continue; }
      else if (f.quiet) continue;
      refloat(f.el);
    }
  });

  // the fixed controls: appearing, vanishing, changing content
  const hud = $("hud");
  watchHud = new MutationObserver((list) => {
    let due = false;
    for (const m of list) {
      const t = m.target.nodeType === 1 ? m.target : m.target.parentElement;
      if (!t || t.closest("[data-placed]")) continue;
      if (m.type === "attributes" && m.attributeName === "hidden" && (m.oldValue !== null) === t.hidden) continue;
      if (m.type === "childList") adoptDue = true;
      due = true;
    }
    if (due) refloat();
  });
  watchHud.observe(hud, { attributes: true, attributeFilter: ["hidden"], attributeOldValue: true, childList: true, subtree: true, characterData: true });
  for (const [sel] of HUD) {
    const el = document.querySelector(sel);
    if (!el) continue;
    watchSize.observe(el);
    // a chosen card lifts and shows its name
    if (sel === "#dock" || sel === "#sysbar" || sel === "#viewbar") watchHud.observe(el, { attributes: true, attributeFilter: ["class", "hidden"], attributeOldValue: true, childList: true, subtree: true, characterData: true });
  }

  // screens coming and going, and titles to tame
  const screens = new MutationObserver((list) => {
    let due = false;
    for (const m of list) {
      if (m.type === "attributes") {
        if (m.attributeName === "title") { tame(m.target); continue; }
        if (m.target.parentElement === document.body && !m.target.hasAttribute("data-placed")) due = true;
      } else {
        for (const n of m.addedNodes) if (n.nodeType === 1) { tameAll(n); if (m.target === document.body) { adoptDue = true; due = true; } }
        if (layer !== "hud" && m.target.closest?.(".camp, #boons, #map-max") && floats.some((f) => f.on && f.where !== "hud")) due = true;
      }
    }
    if (due) refloat();
  });
  screens.observe(document.body, { attributes: true, attributeFilter: ["hidden", "title"], childList: true, subtree: true });
  tameAll(document.body);
  // panels settle after their entrance
  document.addEventListener("animationend", (ev) => { if (layer !== "hud" && ev.target.closest?.(".camp, #boons") && floats.some((f) => f.on && f.where !== "hud")) refloat(); });

  // while rallying the panel steps out of the way of the road
  const panel = add("inspect", $("inspect"), { plan: planInspect, fixed: true, skip: () => panel.el.classList.contains("rallying") });
  let aside = false;
  new MutationObserver(() => {
    const now = panel.el.classList.contains("rallying");
    if (now !== aside) { aside = now; refloat(panel.el); }
  }).observe(panel.el, { attributes: true, attributeFilter: ["class"] });
  add("aim-tag", $("aim-tag"), { plan: planTag, tag: true });
  add("hint", $("hint"), { plan: planHint, flow: 220 });
  add("quest-intro", $("quest-intro"), { plan: planIntro, sticky: false });
  add("paused", $("paused"), { plan: planPaused });
  add("range-hint", $("range-hint"), { where: "map-max", plan: planRange, flow: 160 });
  add("c-note", document.querySelector(".c-note"), { where: "realm", plan: planNote, flow: 180 });
  add("toast", $("toast"), { where: "any", plan: planToast, flow: 170, must: true, stale: 8000 });
  add("deed", $("deed"), { where: "any", plan: planDeed });
  add("update", $("update"), { where: "any", plan: planUpdate, must: true });
  if (hooks.splash) {
    splash = hooks.splash;
    add("splash", splash.root, { plan: planSplash, measure: splash.measure, apply: splash.apply, leave: splash.leave, quiet: true });
  }
  bindTips();

  const resized = () => { view = null; for (const f of floats) { forget(f); f.res = null; } hideTip(); refloat(); };
  window.addEventListener("resize", resized);
  document.fonts?.ready.then(resized);
  document.fonts?.addEventListener?.("loadingdone", resized);
  refloat();
}

// What the last pass decided, for scripted checks.
export const floatState = () => ({
  layer, order: ORDER, reserved: reserved.map((r) => ({ ...r })),
  placed: Object.fromEntries([...placed].map(([id, r]) => [id, { ok: r.ok, fits: !!r.fits, shrunk: !!r.shrunk, rect: r.rect, side: r.side }])),
});
