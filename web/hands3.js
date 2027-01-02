// Hands on the battlefield: gestures that move the camera, and the tools
// that are dragged out of their buttons onto the field. A tap on a tool
// teaches the drag; the drag does it. With a mouse a click picks the tool
// up, hovering previews and a second click commits.

const $ = (id) => document.getElementById(id);
const capture = (el, id) => { try { el.setPointerCapture(id); } catch { /* synthetic events have no active pointer */ } };
const SLOP = 10;
// A finger hides what it touches, so the aim rides a little above it.
export const LIFT = 44;

// ---------------------------------------------------------------- camera
// h: { board, tap(x, y, ev), hover(x, y), cancel(), busy(), empty(x, y) }
export function bindView(canvas, h) {
  const B = h.board, pts = new Map();
  let down = null, moved = false, multi = false, two = null, orbit = false, lastTap = 0;
  let fling = { x: 0, z: 0, yaw: 0, t: 0 };
  const on = (type, fn, o) => canvas.addEventListener(type, fn, o);
  const local = (x, y) => { const r = canvas.getBoundingClientRect(); return [x - r.left, y - r.top]; };
  const pair = () => {
    const [a, b] = [...pts.values()];
    return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, d: Math.max(24, Math.hypot(b.x - a.x, b.y - a.y)), ang: Math.atan2(b.y - a.y, b.x - a.x), ay: a.y, by: b.y };
  };
  const turn = (dx, dy) => B.cam.turn(-dx * 0.008, dy * 0.006);

  on("pointerdown", (ev) => {
    const cam = B.cam;
    if (!cam) return;
    capture(canvas, ev.pointerId);
    pts.set(ev.pointerId, { x: ev.clientX, y: ev.clientY });
    if (pts.size === 1) {
      moved = multi = false;
      down = { x: ev.clientX, y: ev.clientY, button: ev.button, type: ev.pointerType };
      orbit = ev.button === 1 || ev.button === 2 || ev.shiftKey || ev.altKey;
      if (ev.button === 1) ev.preventDefault();
    } else { multi = moved = true; two = { ...pair(), mode: "", twist: 0, slide: 0, grow: 0 }; }
    cam.held = true; cam.stop(); Object.assign(cam.goal, cam.now);
    fling = { x: 0, z: 0, yaw: 0, t: performance.now() };
  });

  on("pointermove", (ev) => {
    const cam = B.cam, p = pts.get(ev.pointerId);
    if (!cam) return;
    if (!p) { if (ev.pointerType === "mouse") h.hover(ev.clientX, ev.clientY); return; }
    const px = p.x, py = p.y;
    const now = performance.now(), dt = Math.max(0.008, (now - fling.t) / 1000);
    if (pts.size === 1) {
      if (!moved && Math.hypot(ev.clientX - down.x, ev.clientY - down.y) < (down.type === "mouse" ? 5 : SLOP)) return;
      if (!moved) { moved = true; canvas.classList.add("grab"); }
      p.x = ev.clientX; p.y = ev.clientY;
      if (orbit) {
        const k = -(ev.clientX - px) * 0.008;
        turn(ev.clientX - px, ev.clientY - py); cam.snap();
        fling = { x: 0, z: 0, yaw: fling.yaw * 0.5 + (k / dt) * 0.5, t: now };
      } else {
        const [dx, dz] = B.drag(...local(px, py), ...local(ev.clientX, ev.clientY));
        fling = { x: fling.x * 0.4 + (dx / dt) * 0.6, z: fling.z * 0.4 + (dz / dt) * 0.6, yaw: 0, t: now };
      }
      return;
    }
    p.x = ev.clientX; p.y = ev.clientY;
    if (pts.size !== 2 || !two) return;
    const q = pair();
    let da = q.ang - two.ang; da = Math.atan2(Math.sin(da), Math.cos(da));
    two.twist += da; two.grow += Math.abs(Math.log(q.d / two.d));
    const sa = q.ay - two.ay, sb = q.by - two.by;
    if (sa * sb > 0) two.slide += (sa + sb) / 2;
    // two fingers side by side sliding up or down together tilt the view
    if (!two.mode) {
      const level = Math.abs(Math.sin(q.ang)) < 0.6;
      if (level && Math.abs(two.slide) > 14 && two.grow < 0.08 && Math.abs(two.twist) < 0.1) two.mode = "tilt";
      else if (two.grow > 0.08 || Math.abs(two.twist) > 0.1 || (!level && Math.abs(two.slide) > 14)) two.mode = "free";
    }
    if (two.mode === "tilt") { cam.turn(0, (q.y - two.y) * 0.006); cam.snap(); }
    else if (two.mode === "free") {
      const [mx, my] = local(two.x, two.y), a = cam.onPlane(mx, my);
      cam.dolly(two.d / q.d); cam.turn(da, 0); cam.snap();
      const [nx, ny] = local(q.x, q.y), b = cam.onPlane(nx, ny);
      cam.pan(a.x - b.x, a.z - b.z); cam.snap();
      fling = { x: 0, z: 0, yaw: fling.yaw * 0.6 + (da / dt) * 0.4, t: now };
    }
    Object.assign(two, q);
  });

  const end = (ev) => {
    const cam = B.cam, was = pts.size;
    if (!pts.delete(ev.pointerId) || !cam) return;
    two = null;
    if (pts.size) return;
    cam.held = false; canvas.classList.remove("grab");
    if (moved && performance.now() - fling.t < 90 && !matchMedia("(prefers-reduced-motion: reduce)").matches) cam.fling(fling.x, fling.z, fling.yaw * 0.6);
    if (moved || multi || was !== 1 || ev.type === "pointercancel") return;
    if (down.button === 2) { h.cancel(); return; }
    if (down.button !== 0) return;
    const now = performance.now();
    if (now - lastTap < 280 && !h.busy() && h.empty(ev.clientX, ev.clientY)) {
      const [x, y] = local(ev.clientX, ev.clientY), g = cam.onPlane(x, y);
      cam.pan(g.x - cam.goal.x, g.z - cam.goal.z); cam.dolly(0.72);
      lastTap = 0; return;
    }
    lastTap = now;
    h.tap(ev.clientX, ev.clientY, ev);
  };
  on("pointerup", end);
  on("pointercancel", end);
  on("pointerleave", (ev) => { if (ev.pointerType === "mouse" && !pts.size) h.hover(null, null); });
  on("wheel", (ev) => {
    ev.preventDefault();
    if (!B.cam) return;
    const d = ev.deltaMode === 1 ? ev.deltaY * 30 : ev.deltaY;
    B.zoomAt(Math.exp(Math.max(-120, Math.min(120, d)) * (ev.ctrlKey ? 0.01 : 0.0012)), ...local(ev.clientX, ev.clientY));
  }, { passive: false });
  on("contextmenu", (ev) => ev.preventDefault());
  on("auxclick", (ev) => ev.preventDefault());
}

// Keys that move the view. Returns true when one was used.
export function viewKey(board, key, shift) {
  const cam = board.cam;
  if (!cam) return false;
  const s = 60 * cam.goal.zoom;
  switch (key) {
    case "w": case "ArrowUp": if (shift) cam.turn(0, 0.12); else cam.slide(0, -s); return true;
    case "s": case "ArrowDown": if (shift) cam.turn(0, -0.12); else cam.slide(0, s); return true;
    case "a": case "ArrowLeft": if (shift) cam.turn(0.3); else cam.slide(-s, 0); return true;
    case "d": case "ArrowRight": if (shift) cam.turn(-0.3); else cam.slide(s, 0); return true;
    case "q": cam.turn(Math.PI / 4); return true;
    case "e": cam.turn(-Math.PI / 4); return true;
    case "+": case "=": cam.dolly(0.88); return true;
    case "-": case "_": cam.dolly(1 / 0.88); return true;
    case "r": case "Home": case "0": cam.reset(); return true;
  }
  return false;
}

// Buttons to turn the view and bring it home.
export function buildViewbar(board, sfx) {
  const bar = $("viewbar");
  const btn = (id, icon, label, hint, cls = "") => `<button class="btn btn-round iconbtn ${cls}" id="${id}" type="button" aria-label="${label}" data-hint="${hint}"><span class="btn-frame"><img class="btn-icon" src="/ui/v3/view/${icon}.webp" alt="" draggable="false"></span></button>`;
  bar.innerHTML = btn("view-left", "next", "Turn view left", "Turn left (Q)", "flip") + btn("view-home", "reset", "Reset view", "Reset view (R)") + btn("view-right", "next", "Turn view right", "Turn right (E)");
  bar.setAttribute("role", "group"); bar.setAttribute("aria-label", "Camera");
  const act = (id, fn) => { $(id).onclick = () => { if (board.cam) { sfx("click"); fn(board.cam); } }; };
  act("view-left", (c) => c.turn(Math.PI / 4));
  act("view-right", (c) => c.turn(-Math.PI / 4));
  act("view-home", (c) => c.reset());
  bar.hidden = false;
  let away = null;
  return () => {
    const now = !!board.cam?.away;
    if (now !== away) { away = now; $("view-home").hidden = !now; }
  };
}

// ---------------------------------------------------------------- tools
// Whether a point of the screen lies on the open field.
export function onField(x, y) {
  if (x < 4 || y < 4 || x > innerWidth - 4 || y > innerHeight - 4) return false;
  const el = document.elementFromPoint(x, y);
  return !!el && (el.id === "view" || !!el.closest("#toast, #deed, #paused, #quest-intro, #splash, .splash, #hint"));
}
const inside = (el, x, y, pad = 6) => { const r = el.getBoundingClientRect(); return x >= r.left - pad && x <= r.right + pad && y >= r.top - pad && y <= r.bottom + pad; };

// Makes a button the handle of a tool.
// tool: { begin(how) -> bool, move(x, y), drop(x, y), cancel(), teach(), active() }
// `how` is "drag" while held from the button, "pick" once clicked.
export function bindTool(btn, tool) {
  let g = null, swallow = false;
  btn.classList.add("handle");
  btn.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0 || g) return;
    capture(btn, ev.pointerId);
    swallow = false;
    g = { id: ev.pointerId, x: ev.clientX, y: ev.clientY, touch: ev.pointerType !== "mouse", live: false, dead: false };
  });
  const at = (ev) => {
    const x = ev.clientX, y = ev.clientY;
    // the lift grows in as the finger leaves the button
    const lift = g.touch ? LIFT * Math.min(1, Math.hypot(x - g.x, y - g.y) / 90) : 0;
    const off = inside(btn, x, y) || !onField(x, y);
    return { x, y: Math.max(6, y - lift), off };
  };
  btn.addEventListener("pointermove", (ev) => {
    if (!g || ev.pointerId !== g.id || g.dead) return;
    if (!g.live) {
      if (Math.hypot(ev.clientX - g.x, ev.clientY - g.y) < SLOP) return;
      swallow = true;
      if (!tool.begin("drag")) { g.dead = true; return; }
      g.live = true; btn.classList.add("held");
    }
    const p = at(ev);
    btn.classList.toggle("back", p.off);
    tool.move(p.off ? null : p.x, p.off ? null : p.y);
  });
  const end = (ev) => {
    if (!g || ev.pointerId !== g.id) return;
    const was = g, p = at(ev);
    g = null; btn.classList.remove("held", "back");
    if (!was.live) return;
    setTimeout(() => { swallow = false; }, 0);
    if (ev.type === "pointercancel" || p.off) tool.cancel(); else tool.drop(p.x, p.y);
  };
  btn.addEventListener("pointerup", end);
  btn.addEventListener("pointercancel", end);
  btn.addEventListener("lostpointercapture", (ev) => { if (g && g.id === ev.pointerId) end({ type: "pointercancel", pointerId: ev.pointerId, clientX: -99, clientY: -99 }); });
  let kind = "mouse";
  btn.addEventListener("pointerdown", (ev) => { kind = ev.pointerType; }, true);
  btn.addEventListener("click", (ev) => {
    ev.stopImmediatePropagation();
    if (swallow) { swallow = false; return; }
    if (tool.active()) { tool.cancel(); return; }
    // a key press arrives as a click without a pointer
    const keys = ev.detail === 0;
    if (!keys && kind !== "mouse") tool.teach();
    else tool.begin(keys ? "keys" : "pick");
  }, true);
}

// ---------------------------------------------------------------- teaching
let lesson = null;
// Shows a ghost finger dragging from a button to a point of the screen.
// `show(x, y)` previews the tool along the way and `show(null)` ends it.
export function teachDrag(btn, to, show, icon) {
  stopLesson();
  const r = btn.getBoundingClientRect(), x0 = r.left + r.width / 2, y0 = r.top + r.height / 2;
  const el = document.createElement("div");
  el.id = "lesson"; el.setAttribute("aria-hidden", "true");
  el.innerHTML = `<i class="lesson-trail"></i><span class="lesson-hand">${icon ? `<img src="${icon}" alt="">` : ""}<b></b></span>`;
  document.body.append(el);
  const hand = el.querySelector(".lesson-hand"), trail = el.querySelector(".lesson-trail");
  const len = Math.hypot(to.x - x0, to.y - y0), ang = Math.atan2(to.y - y0, to.x - x0);
  trail.style.cssText = `left:${x0}px;top:${y0}px;width:${len}px;transform:rotate(${ang}rad)`;
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const t0 = performance.now(), SPAN = 1500, N = calm ? 1 : 2;
  const me = (lesson = { el, show, raf: 0, timer: 0 });
  const put = (u, press) => {
    const e = u * u * (3 - 2 * u), x = x0 + (to.x - x0) * e, y = y0 + (to.y - y0) * e - Math.sin(e * Math.PI) * 18;
    hand.style.transform = `translate(${x}px,${y}px) scale(${press})`;
    return [x, y];
  };
  if (calm) { put(1, 1); show(to.x, to.y); me.timer = setTimeout(stopLesson, 2200); return; }
  const step = (now) => {
    if (lesson !== me) return;
    const t = (now - t0) / SPAN;
    if (t >= N) { stopLesson(); return; }
    const u = t % 1, go = Math.min(1, Math.max(0, (u - 0.15) / 0.55));
    const [x, y] = put(go, u < 0.15 ? 1.25 - u * 1.6 : u > 0.8 ? 1 + (u - 0.8) * 1.5 : 1);
    hand.style.opacity = String(Math.min(1, u * 8, (1 - u) * 6));
    show(go > 0.25 && u < 0.92 ? x : null, y);
    me.raf = requestAnimationFrame(step);
  };
  put(0, 1.25);
  me.raf = requestAnimationFrame(step);
}
export function stopLesson() {
  if (!lesson) return;
  const l = lesson; lesson = null;
  cancelAnimationFrame(l.raf); clearTimeout(l.timer);
  l.el.remove(); l.show(null);
}
export const teaching = () => !!lesson;

// A small tag that rides beside what is being aimed. `box` is the rect on
// screen it keeps clear of; float3.js finds its place.
let tagText = "";
export function aimTag(html, box, tone = "") {
  const tag = $("aim-tag");
  if (!html || !box) { if (!tag.hidden) tag.hidden = true; return; }
  tag.near = box;
  if (html !== tagText) tag.innerHTML = tagText = html;
  if (tag.className !== tone) tag.className = tone;
  if (tag.hidden) tag.hidden = false;
}
