// Press and hold to commit. For the few actions that cost something for
// good, in place of a second tap or a second dialog. A short tap only
// teaches. Works for touch, mouse and a held Enter or Space.

const SLOP = 14;

// The click that ends a finished hold must not press whatever took the
// button's place.
let spent = false, spentAt = 0, guarded = false;
function guard() {
  if (guarded) return;
  guarded = true;
  window.addEventListener("pointerdown", () => { spent = false; spentAt = 0; }, true);
  window.addEventListener("pointerup", () => { if (spent) { spent = false; spentAt = performance.now(); } }, true);
  window.addEventListener("pointercancel", () => { spent = false; }, true);
  window.addEventListener("click", (ev) => {
    if (!spent && !(spentAt && performance.now() - spentAt < 600)) return;
    spent = false; spentAt = 0;
    ev.preventDefault(); ev.stopImmediatePropagation();
  }, true);
}

// Binds every `[data-hold]` button under `root`.
// on.done(btn)   the hold ran its course
// on.tap(btn)    let go too early
// on.start(btn), on.stop(btn)   a hold began or ended either way
// The button carries the class `holding` meanwhile and its `.hold-fill`
// sweeps across.
export function bindHold(root, on) {
  guard();
  let cur = null, swallow = 0;
  const find = (t) => { const b = t?.closest?.("[data-hold]"); return b && root.contains(b) && !b.disabled ? b : null; };

  const stop = (early) => {
    if (!cur) return;
    const c = cur;
    cur = null;
    clearTimeout(c.timer);
    c.btn.classList.remove("holding");
    if (c.fill) { const a = c.fill; a.onfinish = () => a.cancel(); a.updatePlaybackRate(-3); a.play(); }
    on.stop?.(c.btn);
    if (early && c.btn.isConnected) on.tap?.(c.btn);
  };
  const start = (btn, how) => {
    stop(false);
    const ms = +btn.dataset.hold || 550;
    btn.classList.add("holding");
    let bar = btn.querySelector(".hold-fill");
    if (!bar) { bar = document.createElement("i"); bar.className = "hold-fill"; btn.prepend(bar); }
    bar.getAnimations().forEach((a) => a.cancel());
    const fill = bar.animate([{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }], { duration: ms, fill: "both" });
    cur = { btn, fill, ...how, timer: setTimeout(() => {
      if (!cur || cur.btn !== btn) return;
      const live = btn.isConnected && btn.hasAttribute("data-hold") && !btn.closest("[hidden]");
      swallow = performance.now();
      if (cur.id !== undefined) spent = true;
      stop(false);
      if (live) on.done(btn);
    }, ms) };
    on.start?.(btn);
  };

  root.addEventListener("pointerdown", (ev) => {
    const btn = find(ev.target);
    if (!btn || ev.button !== 0 || !ev.isPrimary) return;
    try { btn.setPointerCapture(ev.pointerId); } catch { /* synthetic events have no active pointer */ }
    start(btn, { id: ev.pointerId, x: ev.clientX, y: ev.clientY, box: btn.getBoundingClientRect() });
  });
  root.addEventListener("pointermove", (ev) => {
    if (!cur || cur.id !== ev.pointerId) return;
    const b = cur.box;
    // sliding off the button lets go
    if (ev.clientX < b.left - SLOP || ev.clientX > b.right + SLOP || ev.clientY < b.top - SLOP || ev.clientY > b.bottom + SLOP) stop(false);
  });
  root.addEventListener("pointerup", (ev) => { if (cur && cur.id === ev.pointerId) stop(true); });
  for (const type of ["pointercancel", "lostpointercapture"]) root.addEventListener(type, (ev) => { if (cur && cur.id === ev.pointerId) stop(false); });
  root.addEventListener("contextmenu", (ev) => { if (find(ev.target)) ev.preventDefault(); });

  // Keys are heard on the window, ahead of menus that keep them to themselves.
  const isKey = (ev) => ev.key === "Enter" || ev.key === " ";
  let keyed = 0;
  window.addEventListener("keydown", (ev) => {
    if (!isKey(ev) || !root.contains(ev.target)) return;
    keyed = performance.now();
    const btn = find(ev.target);
    if (!btn) return;
    ev.preventDefault(); ev.stopPropagation();
    if (!ev.repeat) start(btn, { key: ev.key });
  }, true);
  window.addEventListener("keyup", (ev) => {
    if (!isKey(ev)) return;
    if (root.contains(ev.target)) keyed = performance.now();
    if (!(cur?.key === ev.key || find(ev.target))) return;
    ev.preventDefault(); ev.stopPropagation();
    if (cur?.key === ev.key) stop(true);
  }, true);
  root.addEventListener("focusout", (ev) => { if (cur?.key && cur.btn === ev.target) stop(false); });

  // Clicks from a pointer or a key are spent by the hold. One that comes
  // from neither is assistive technology, which cannot hold: it commits.
  root.addEventListener("pointerup", () => { keyed = performance.now(); }, true);
  root.addEventListener("click", (ev) => {
    const btn = find(ev.target);
    if (!btn) return;
    ev.preventDefault(); ev.stopPropagation();
    const now = performance.now();
    if (ev.detail === 0 && !ev.pointerType && now - keyed > 400 && now - swallow > 400 && !cur) on.done(btn);
  }, true);

  return { cancel: () => stop(false), get busy() { return !!cur; } };
}
