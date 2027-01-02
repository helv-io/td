// Menus of the two game modes: mode select, the Run mode entry, the painted
// overworld, stage intros, the armory, unlock reveals and the spoils screen.
import { STAGES, REGIONS, TIERS, UPGRADES, ROAD, TRIALS, LEGEND, ECON } from "./campdefs.js";
import { ROSTER_TOWERS, ROSTER_FOES, WEATHER } from "./roster.js";
import { TOWER_ART, ENEMY_ART, loadAtlas, loadImage, towerIconUrl } from "./art3.js";
import { thumb, drawTower2d, towerBounds } from "./rig3.js";
import { ACT, GEN_MAP, questId } from "./wire3.js";
import { newSeed, runRecord } from "./run3.js";
import { DOCK_ORDER, towerFacts } from "./ui3.js";
import * as P from "./progress3.js";
import { accountChip, accountButton, accountLine, accountShown, accountLabel, accountActs, accountHold, mountAccount, paintAccount, warmAccount } from "./account3.js";
import { refresh as refreshSync } from "./sync3.js";
import { buildMenus, MAPS } from "./menu3.js";
import { fold, toggleFold, resetFolds } from "./fold3.js";
import { bindHold } from "./hold3.js";
import { deedsButton, hostDeeds } from "./deedbook3.js";

const $ = (id) => document.getElementById(id);
const ic = (n) => `/ui/v3/camp/${n}.webp`;
const img = (src, cls = "") => `<img ${cls ? `class="${cls}" ` : ""}src="${src}" alt="" draggable="false">`;
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const clamp = (v, a, b) => (v < a ? a : v > b ? b : v);
const TRIAL_INFO = [
  { name: "Story", icon: "shield" },
  { name: "Heroic", icon: "heroic" },
  { name: "Iron", icon: "iron" },
  { name: "Legendary", icon: "crown" },
];
const TIER_ICON = ["shield", "recruit", "laurel", "crown"];
const DEPTHS = [[0, "Shallows", "Gentle country"], [3, "Wilds", "More roads in"], [6, "Deep", "Fewer plots"]];

let H = null, save = P.loadProgress(), atlas = null;
const pic = (key, size = 128) => (atlas ? thumb(atlas, key, size) : "");
const towerPic = (k, level = 2, size = 128) => pic(`${TOWER_ART[k].key}-${level}`, size) || towerIconUrl(k);
const foePic = (k, size = 96) => pic(ENEMY_ART[k].key, size);

function upInfo(u) {
  const d = UPGRADES[u], t = ROSTER_TOWERS[d.tower];
  if (d.branch) {
    const s = t.specs[d.branch - 1];
    return { ...d, u, name: s.name, text: s.blurb, tag: `${t.name} specialization`, art: (n) => towerPic(d.tower, 2 + d.branch, n) };
  }
  return { ...d, u, tag: t ? `${t.name} perk` : "Command perk", art: () => ic(d.key) };
}

const stars = (n, cls = "") => `<span class="c-stars ${cls}" role="img" aria-label="${n} of 3 stars">${[0, 1, 2].map((i) => `<img src="${ic(i < n ? "star" : "star-off")}" alt="" style="--i:${i}">`).join("")}</span>`;
const purse = () => `<div class="c-purse">
  <span class="c-chip" data-hint="Stars" role="img" aria-label="${P.totalStars(save)} of ${P.MAX_STARS} stars">${img(ic("star"))}<b>${P.totalStars(save)}</b><small>/${P.MAX_STARS}</small></span>
  <span class="c-chip" data-hint="Renown" role="img" aria-label="${P.renown(save)} renown">${img(ic("renown"))}<b data-renown>${P.renown(save)}</b></span></div>`;
const round = (act, icon, label, extra = "") => `<button type="button" class="c-round" data-act="${act}" aria-label="${label}" data-hint="${label}" ${extra}><span class="c-round-frame">${img(icon)}</span></button>`;
const button = (act, label, kind = "blue", extra = "") => `<button type="button" class="c-btn c-${kind}" data-act="${act}" ${extra}><span>${label}</span></button>`;
const ribbon = (text, red = false, id = "") => `<h2 class="c-ribbon${red ? " red" : ""}${text.length > 13 ? " long" : ""}"${id ? ` id="${id}"` : ""}><span>${text}</span></h2>`;
const closeBtn = `<button type="button" class="c-round c-close" data-act="close" aria-label="Close"><span class="c-round-frame">${img("/ui/v3/icon-cancel.webp")}</span></button>`;

function layer(id, cls, before) {
  const el = document.createElement("div");
  el.id = id; el.className = `camp ${cls}`; el.hidden = true;
  $(before).before(el);
  return el;
}

// ---------- setup ----------
let screens = {}, dialog = null, onAct = {}, menus = null, holdHooks = {};
const SCREENS = ["modes", "realm", "armory", "quick"];
// The cue of each screen, then those likely to follow.
const SCREEN_MUSIC = { modes: ["menu", "realm"], quick: ["menu"], realm: ["realm", "armory"], armory: ["armory", "unlock"] };
// What each control sounds like. "" leaves the sound to its handler.
const ACT_SOUND = {
  back: "back", close: "back", fold: "toggle", "acct-stay": "back", campaign: "map", armory: "door", shop: "door", run: "page", quick: "page",
  legend: "page", settings: "page", "m-settings": "page", account: "page", "set-account": "page", book: "",
  rdiff: "toggle", rdepth: "toggle", qdiff: "toggle", quality: "toggle", up: "select", foe: "select",
  fight: "march", lgo: "march", rgo: "march", again: "march", onward: "",
  node: "", trial: "", buy: "", flip: "", qmap: "", qgo: "",
};
export function buildCamp(handlers) {
  H = handlers;
  loadAtlas().then((a) => { atlas = a; repaint(); }).catch(() => {});
  for (const k of SCREENS) screens[k] = layer(k, "c-screen", "compendium");
  screens.spoils = layer("spoils", "c-modal", "compendium");
  screens.dialog = layer("c-dialog", "c-modal", "compendium");
  screens.reveal = layer("reveal", "c-modal", "compendium");
  for (const k of ["dialog", "spoils", "reveal"]) { screens[k].setAttribute("role", "dialog"); screens[k].setAttribute("aria-modal", "true"); }
  screens.realm.innerHTML = `<div class="realm-view"><div class="realm-map"><img class="realm-art" alt="" draggable="false"><canvas class="realm-fx"></canvas><div class="realm-nodes"></div></div></div><div class="realm-shade"></div><div class="realm-hud"></div><div class="c-note" role="status" hidden></div>`;
  bindPan(screens.realm.querySelector(".realm-view"));
  for (const [k, el] of Object.entries(screens)) el.addEventListener("click", (ev) => {
    if (k === "realm" && pan.dragged) { pan.dragged = false; return; }
    const b = ev.target.closest("[data-act]");
    // a tap meant for the battlefield must not leave the spoils unseen
    if (k === "spoils" && performance.now() - spoilsAt < 600) return;
    if (!b) { if (k === "dialog" && ev.target === el) { H.sfx("back"); closeDialog(); } return; }
    if (b.hasAttribute("data-hold")) return;
    const sound = ACT_SOUND[b.dataset.act] ?? "click";
    if (sound) H.sfx(sound);
    onAct[b.dataset.act]?.(b, ev);
  });
  const hooks = () => (screens.dialog.matches(".acct") ? accountHold : holdHooks);
  bindHold(screens.dialog, {
    start: (b) => hooks().start?.(b), stop: (b) => hooks().stop?.(b),
    tap: (b) => { H.sfx("click"); hooks().tap?.(b); },
    done: (b) => { H.buzz(16); onAct[b.dataset.act]?.(b); },
  });
  window.addEventListener("keydown", onKey, true);
  window.addEventListener("resize", () => { if (!screens.realm.hidden) fitRealm(true); });

  // in battle: which fight this is
  const chip = document.createElement("button");
  chip.id = "quest-chip"; chip.className = "chip"; chip.type = "button"; chip.hidden = true;
  $("runbar").prepend(chip);
  const intro = document.createElement("div");
  intro.id = "quest-intro"; intro.hidden = true; intro.setAttribute("aria-live", "polite");
  $("hud").append(intro);

  menus = buildMenus({
    H, ic, img, stars, round, button, ribbon, closeBtn, onAct, screens, still,
    show, hideCamp, openDialog, closeDialog, openAccount, quickLock, showSpoils,
    repaintDialog: () => dialog?.paint?.(),
    onClosed: (fn) => { dialog.closed = fn; },
    onHold: (hooks) => { holdHooks = hooks; },
    resetCampaign: () => { save = P.resetProgress(save); focusAt = null; repaint(); },
  });
  hostDeeds({ screens, onAct, show, openModes, list: SCREENS, music: SCREEN_MUSIC });
}
export const openSettings = () => menus.openSettings();
export const openQuick = (map) => menus.openQuick(map);
export const quickEnds = (hud, r) => menus.quickEnds(hud, r);
export const runEnds = (hud, r) => menus.runEnds(hud, r);

function onKey(ev) {
  const top = ["reveal", "spoils", "dialog"].find((k) => !screens[k].hidden);
  const menu = SCREENS.find((k) => !screens[k].hidden);
  if (!top && !menu) return;
  if (!$("compendium").hidden || !$("map-max").hidden) return;
  // battle shortcuts stay out of the menus
  ev.stopPropagation();
  if ((ev.key === "Enter" || ev.key === " ") && ev.target.matches?.('li[data-act]')) { ev.preventDefault(); ev.target.click(); }
  if (ev.key !== "Escape") return;
  ev.preventDefault();
  if (top === "reveal") nextReveal(true);
  else if (top === "dialog") { H.sfx("back"); closeDialog(); }
  else if (!top) { H.sfx("back"); onAct.back?.(); }
}

function show(name) {
  for (const k of SCREENS) screens[k].hidden = k !== name;
  closeDialog();
  document.body.classList.toggle("in-menu", !!name);
  if (name !== "realm") stopFx();
  if (name) { refreshSync(); H.music(...SCREEN_MUSIC[name]); }
}
export function hideCamp() {
  show(null);
  screens.spoils.hidden = true; screens.reveal.hidden = true;
  stopReveal();
}
export const inCampMenu = () => document.body.classList.contains("in-menu");
export const inDialog = () => !!screens.dialog && ["dialog", "spoils", "reveal"].some((k) => !screens[k].hidden);
function repaint() {
  if (!screens.modes) return;
  if (!screens.modes.hidden) paintModes(true);
  if (!screens.realm.hidden) paintRealm();
  if (!screens.armory.hidden) paintArmory();
  if (dialog?.paint && !screens.dialog.matches(".settings")) dialog.paint();
  menus?.repaint();
  paintAccount();
}

// Progress changed underneath: synced from another device or another tab.
export function reloadProgress() {
  const was = P.cleared(save), gen = save.gen;
  save = P.loadProgress();
  if (!battle && (save.gen !== gen || P.cleared(save) !== was)) {
    focusAt = null; opened = -1;
    if (dialog && screens.dialog.matches(".stage-intro") && pick.i > P.cleared(save)) closeDialog();
    repaint();
    if (!screens.realm.hidden) fitRealm(false);
  } else {
    repaint();
    if (!screens.realm.hidden && still()) drawFx(0);
  }
}

// ---------- account ----------
function openAccount() {
  if (!accountShown()) return;
  closeDialog();
  returnFocus = document.activeElement;
  screens.dialog.className = "camp c-modal acct";
  screens.dialog.setAttribute("aria-label", "Account");
  dialog = { closed: mountAccount(screens.dialog, { sfx: H.sfx, buzz: H.buzz, close: closeDialog, reload: H.reload }, `${closeBtn}<div class="stage-head">${ribbon("Account")}</div>`) };
  (screens.dialog.querySelector(".c-go") || screens.dialog.querySelector(".c-close")).focus({ preventScroll: true });
}
export function accountChanged() {
  if (!screens.modes) return;
  const swap = (sel, html) => {
    const el = document.querySelector(sel);
    if (!el || el._html === html) return;
    const held = el.contains(document.activeElement);
    el._html = html; el.innerHTML = html;
    if (held) el.firstElementChild?.focus({ preventScroll: true });
  };
  swap(".acct-slot", accountChip());
  swap(".acct-slot-round", accountButton());
  swap(".acct-slot-line", accountLine());
  screens.modes.classList.toggle("has-acct", accountShown());
  const label = accountShown() ? accountLabel() : "";
  if (label && !accountChanged.label) warmAccount();
  if (label !== accountChanged.label) { accountChanged.label = label; menus?.repaint(); }
  paintAccount();
}
Object.assign(onAct, accountActs, { account: () => openAccount() });

Object.assign(onAct, {
  back: () => {
    if (!screens.armory.hidden) openRealm();
    else if (!screens.realm.hidden || !screens.quick.hidden) openModes();
    else { show(null); H.title(); }
  },
  close: () => closeDialog(),
  fold: (b) => toggleFold(b),
  settings: () => openSettings(),
  book: () => H.book(),
  campaign: () => openRealm(),
  run: () => openRun(),
  quick: () => openQuick(),
  armory: () => openArmory(),
});

// ---------- dialogs ----------
let returnFocus = null;
function openDialog(cls, label, paint) {
  if (screens.dialog.hidden) returnFocus = document.activeElement;
  resetFolds();
  let drawn = false;
  dialog = { paint: () => {
    screens.dialog.innerHTML = paint(); screens.dialog.setAttribute("aria-label", label);
    // only the first drawing pops in
    if (drawn) screens.dialog.firstElementChild?.classList.add("still");
    drawn = true;
  } };
  screens.dialog.className = `camp c-modal ${cls}`;
  dialog.paint();
  screens.dialog.hidden = false;
  (screens.dialog.querySelector(".c-go:not([aria-disabled])") || screens.dialog.querySelector(".c-close"))?.focus({ preventScroll: true });
}
function closeDialog() {
  if (screens.dialog.hidden) return;
  const d = dialog;
  screens.dialog.hidden = true; screens.dialog.innerHTML = ""; dialog = null;
  d?.closed?.();
  if (returnFocus?.isConnected) returnFocus.focus({ preventScroll: true });
}

// ---------- mode select ----------
export function openModes() {
  show("modes");
  paintModes();
  loadRealm3().then((m) => (m ? m.warmRealm() : loadImage("/assets/v3/realm/world.webp"))).catch(() => {});
}
function paintModes(again = false) {
  const n = P.cleared(save), r = runRecord();
  const camp = !save.stats.plays ? "Begin the march" : n >= STAGES.length ? (save.stats.legendWins ? `Legendary won ${save.stats.legendWins}x` : "Legendary awaits") : `Stage ${n + 1}: ${STAGES[n].name}`;
  const run = r.runs ? `Best: wave ${r.wave}` : "No runs yet";
  screens.modes.classList.toggle("again", again);
  screens.modes.classList.toggle("has-acct", accountShown());
  screens.modes.innerHTML = `<div class="modes-sky"></div>
    <div class="modes-inner">
      ${ribbon("Choose your path")}
      <div class="mode-row">
        <button type="button" class="mode-card mode-campaign" data-act="campaign" style="--i:0">
          <span class="mode-art">${img("/assets/v3/realm/mode-campaign.webp")}</span>
          <span class="mode-copy"><em>Campaign and Legendary</em><strong>Campaign</strong>
            <span class="mode-text">March across the realm. Every battle earns renown for permanent upgrades.</span>
            <span class="mode-foot"><span>${img(ic(n >= STAGES.length ? "crown" : "map"))}${camp}</span>${save.stats.plays ? `<span>${img(ic("star"))}${P.totalStars(save)}</span>` : ""}</span></span>
        </button>
        <button type="button" class="mode-card mode-run" data-act="run" style="--i:1">
          <span class="mode-art">${img("/assets/v3/realm/mode-run.webp")}</span>
          <span class="mode-copy"><em>Endless roguelike</em><strong>Run</strong>
            <span class="mode-text">A new land every time. Draft boons, hold as long as you can, keep nothing.</span>
            <span class="mode-foot"><span>${img(ic("laurel"))}${run}</span>${r.runs ? `<span>${r.score} pts</span>` : ""}</span></span>
        </button>
      </div>
      <nav class="mode-nav">
        ${button("quick", `${img(ic("heroic"))}Quick Play`, "wood")}
        ${deedsButton()}
        ${round("book", "/ui/v3/icon-book.webp", "Compendium")}
        ${round("settings", ic("gear"), "Settings")}
        <div class="acct-slot">${accountChip()}</div>
      </nav>
    </div>
    <div class="c-corner">${round("back", ic("back"), "Back")}</div>`;
}

// ---------- run entry ----------
const runPick = { diff: 1, depth: 0 };
function openRun() {
  const seg = (act, label, cur, opts) => `<div class="run-opt"><h3>${label}</h3><div class="c-seg" role="group" aria-label="${label}">${opts.map(([v, name, sub]) => `<button type="button" data-act="${act}" data-v="${v}" class="${v === cur ? "on" : ""}" aria-pressed="${v === cur}">${name}${sub ? `<small>${sub}</small>` : ""}</button>`).join("")}</div></div>`;
  openDialog("run-setup", "Run", () => { const r = runRecord(); return `<div class="c-panel run-panel">${closeBtn}
    <div class="run-art">${img("/assets/v3/realm/mode-run.webp")}</div>
    <div class="run-body">
      <h2>Run</h2>
      <p class="c-lede">Start with Archer, Barracks and Mage. Pick a boon every three waves.</p>
      ${seg("rdiff", "Difficulty", runPick.diff, [[0, "Easy"], [1, "Normal"], [2, "Hard"]])}
      ${seg("rdepth", "Depth", runPick.depth, DEPTHS)}
      <div class="run-stats">${r.runs ? `<span><b>${r.wave}</b>best wave</span><span><b>${r.score}</b>best score</span><span><b>${r.runs}</b>${r.runs === 1 ? "run" : "runs"}</span>` : `<span>Only your best wave and score are kept.</span>`}</div>
      ${button("rgo", "Begin run", "blue c-go")}
    </div></div>`; });
  const again = (act, v) => { dialog.paint(); screens.dialog.querySelector(`[data-act="${act}"][data-v="${v}"]`)?.focus(); };
  onAct.rdiff = (b) => { runPick.diff = +b.dataset.v; again("rdiff", b.dataset.v); };
  onAct.rdepth = (b) => { runPick.depth = +b.dataset.v; again("rdepth", b.dataset.v); };
  onAct.rgo = () => {
    hideCamp();
    H.start(GEN_MAP + runPick.depth, runPick.diff, newSeed());
  };
}

// ---------- quick play ----------
// Greenvale is home ground. The other hero maps open once the march reaches
// them, or when an older save already holds stars there.
export function quickLock(map) {
  if (map === 0) return "";
  const i = STAGES.findIndex((s) => s.hero === map);
  if (P.cleared(save) >= i) return "";
  try { for (let d = 0; d < 3; d++) if (+localStorage.getItem(`td.stars.${map}.${d}`) > 0) return ""; } catch { /* no storage */ }
  return `Reach ${STAGES[i].name} in the campaign`;
}
// ---------- overworld ----------
const MW = 1280, MH = 720;
const pan = { x: 0, y: 0, s: 1, W: 0, H: 0, dragged: false, top: 0, bot: 0 };
let focusAt = null, opened = -1;

function frontier() { const n = P.cleared(save); return n < STAGES.length ? STAGES[n].at : LEGEND.at; }

// The overworld is a 3D diorama where WebGL2 allows; the painted map serves elsewhere.
let realm3 = null, realm3Load = null;
const loadRealm3 = () => (realm3 === false || !window.WebGL2RenderingContext ? Promise.resolve(null) : import("./realm3.js").catch(() => null));
function openRealm3() {
  if (realm3) return true;
  if (realm3 === false || !window.WebGL2RenderingContext) return false;
  screens.realm.classList.add("realm3d-wait");
  const flat = () => {
    realm3 = false; screens.realm.classList.remove("realm3d-wait");
    if (!screens.realm.hidden) openRealm();
  };
  realm3Load ||= loadRealm3().then((m) => m?.openRealm3(screens.realm, { state: () => ({ n: P.cleared(save), opened, focus: focusAt }), sfx: H.sfx, fail: flat }))
    .catch(() => null).then((r) => { if (!r) flat(); else { realm3 = r; if (!screens.realm.hidden) r.start(); } });
  return true;
}

export function openRealm() {
  show("realm");
  if (openRealm3()) { paintRealm(); realm3?.start(); return; }
  const art = screens.realm.querySelector(".realm-art");
  if (!art.getAttribute("src")) art.src = "/assets/v3/realm/world.webp";
  paintRealm();
  fitRealm(false);
  startFx();
  if (opened > 0) H.sfx("ready", { delay: 1.5 });
}

function fitRealm(keep) {
  if (realm3 || screens.realm.classList.contains("realm3d-wait")) return;
  const W = (pan.W = innerWidth), Hh = (pan.H = innerHeight);
  const tall = W / Hh < 1.1;
  const c = keep && pan.s ? [(W / 2 - pan.x) / pan.s, (Hh / 2 - pan.y) / pan.s] : focusAt || frontier();
  if (tall) {
    // phones look through a window onto the map and drag along the road
    pan.top = 0; pan.bot = 0;
    pan.s = Math.max(W / 470, (Hh - 150) / MH);
    pan.s = Math.min(pan.s, Hh / MH);
    const spare = Hh - MH * pan.s;
    pan.top = Math.max(0, spare * 0.42); pan.bot = Math.max(0, spare - pan.top);
  } else {
    pan.top = pan.bot = 0;
    pan.s = Math.max(W / MW, Hh / MH);
    // very wide screens keep the whole road in view
    if (W / Hh > 2) pan.s = Math.max(Hh / MH, Math.min(W / MW, Hh / 600));
  }
  screens.realm.classList.toggle("tall", tall);
  const m = screens.realm.querySelector(".realm-map");
  m.style.width = `${MW * pan.s}px`; m.style.height = `${MH * pan.s}px`;
  m.style.setProperty("--u", `${clamp(pan.s, 0.62, 1.5) * (tall ? 1.05 : Hh <= 500 ? 1.25 : 1)}px`);
  centerOn(c[0], c[1]);
  sizeFx();
}
function centerOn(x, y) { moveTo(pan.W / 2 - x * pan.s, pan.H / 2 - y * pan.s); }
function moveTo(x, y) {
  const w = MW * pan.s, h = MH * pan.s;
  pan.x = w <= pan.W ? (pan.W - w) / 2 : clamp(x, pan.W - w, 0);
  pan.y = h <= pan.H ? pan.top || (pan.H - h) / 2 : clamp(y, pan.H - h, 0);
  screens.realm.querySelector(".realm-map").style.transform = `translate3d(${pan.x}px, ${pan.y}px, 0)`;
}
function glideTo(x, y) {
  const x0 = pan.x, y0 = pan.y;
  centerOn(x, y);
  const x1 = pan.x, y1 = pan.y;
  if (still() || Math.hypot(x1 - x0, y1 - y0) < 2) return;
  const t0 = performance.now();
  const step = (now) => {
    const u = clamp((now - t0) / 900, 0, 1), e = u * u * (3 - 2 * u);
    moveTo(x0 + (x1 - x0) * e, y0 + (y1 - y0) * e);
    if (u < 1 && !pan.held) requestAnimationFrame(step);
  };
  moveTo(x0, y0);
  requestAnimationFrame(step);
}
function bindPan(view) {
  let from = null, vel = 0, last = 0;
  view.addEventListener("pointerdown", (ev) => {
    from = { x: ev.clientX, y: ev.clientY, px: pan.x, py: pan.y, id: ev.pointerId, lx: ev.clientX };
    pan.dragged = false; pan.held = true; vel = 0; last = performance.now();
  });
  view.addEventListener("pointermove", (ev) => {
    if (!from || ev.pointerId !== from.id) return;
    const dx = ev.clientX - from.x, dy = ev.clientY - from.y;
    if (!pan.dragged && Math.hypot(dx, dy) > 8) { pan.dragged = true; try { view.setPointerCapture(ev.pointerId); } catch { /* synthetic */ } }
    if (!pan.dragged) return;
    const now = performance.now();
    vel = vel * 0.6 + ((ev.clientX - from.lx) / Math.max(8, now - last)) * 0.4;
    from.lx = ev.clientX; last = now;
    moveTo(from.px + dx, from.py + dy);
  });
  const end = () => {
    if (!from) return;
    from = null; pan.held = false;
    if (pan.dragged) {
      focusAt = [(pan.W / 2 - pan.x) / pan.s, (pan.H / 2 - pan.y) / pan.s];
      setTimeout(() => { pan.dragged = false; }, 0);
      if (still() || performance.now() - last > 80) return;
      let v = clamp(vel, -3, 3) * 16;
      const glide = () => {
        if (pan.held || Math.abs(v) < 0.3) { focusAt = [(pan.W / 2 - pan.x) / pan.s, (pan.H / 2 - pan.y) / pan.s]; return; }
        moveTo(pan.x + v, pan.y); v *= 0.93; requestAnimationFrame(glide);
      };
      requestAnimationFrame(glide);
    }
  };
  view.addEventListener("pointerup", end);
  view.addEventListener("pointercancel", end);
  view.addEventListener("wheel", (ev) => { ev.preventDefault(); moveTo(pan.x - (ev.deltaX || ev.deltaY), pan.y - (ev.deltaX ? ev.deltaY : 0)); }, { passive: false });
  // keyboard focus brings a node into view
  view.addEventListener("focusin", (ev) => {
    const n = ev.target.closest(".node");
    if (!n || !n.matches(":focus-visible")) return;
    view.scrollLeft = view.scrollTop = 0;
    const r = n.getBoundingClientRect();
    if (r.left < 40 || r.right > pan.W - 40) centerOn(+n.dataset.x, +n.dataset.y);
  });
}

const at = ([x, y]) => `left:${(x / MW) * 100}%;top:${(y / MH) * 100}%`;
function paintRealm() {
  const n = P.cleared(save);
  const nodes = STAGES.map((s, i) => {
    const st = i < n ? "done" : i === n ? "open" : "locked";
    const art = s.boss ? (st === "done" ? "boss-done" : "boss-open") : `node-${st}`;
    const won = P.starsOf(save, i);
    const trials = st === "done" ? [1, 2].map((v) => img(ic(TRIAL_INFO[v].icon), P.trialDone(save, i, v) ? "won" : "")).join("") : "";
    const prize = st !== "done" && s.unlock >= 0 ? `<span class="node-prize" data-hint="Unlocks ${ROSTER_TOWERS[s.unlock].name}">${img(towerIconUrl(s.unlock))}</span>` : "";
    const label = `Stage ${i + 1}: ${s.name}. ${st === "done" ? `${won} of 3 stars` : st === "open" ? "Next battle" : "Locked"}${prize ? `. Unlocks ${ROSTER_TOWERS[s.unlock].name}` : ""}`;
    return `<button type="button" class="node ${st}${s.boss ? " boss" : ""}${i === opened ? " fresh" : ""}" data-act="node" data-i="${i}" data-x="${s.at[0]}" data-y="${s.at[1]}" style="${at(s.at)};z-index:${Math.round(s.at[1])}" aria-label="${label}">
      <span class="node-glow"></span>${img(ic(art), "node-art")}${prize}
      ${st === "done" ? `<span class="node-foot">${stars(won)}<span class="node-trials">${trials}</span></span>` : ""}
      <span class="node-name">${s.name}</span></button>`;
  }).join("");
  const open = P.legendOpen(save);
  screens.realm.querySelector(".realm-nodes").innerHTML = nodes + `<button type="button" class="node legend ${open ? "open" : "locked"}${opened === STAGES.length ? " fresh" : ""}" data-act="legend" data-x="${LEGEND.at[0]}" data-y="${LEGEND.at[1]}" style="${at(LEGEND.at)};z-index:700" aria-label="Legendary${open ? "" : ". Locked"}">
    <span class="node-glow"></span>${img(ic("node-legend"), "node-art")}<span class="node-name">Legendary</span></button>`;
  const here = STAGES[Math.min(n, STAGES.length - 1)];
  const can = P.affordable(save);
  screens.realm.querySelector(".realm-hud").innerHTML = `
    <header class="c-top">${round("back", ic("back"), "Back")}<div class="c-title"><strong>${open ? "The realm is free" : REGIONS[here.region].name}</strong><small>${open ? (save.stats.legendWins ? `${save.stats.legendWins} Legendary ${save.stats.legendWins === 1 ? "victory" : "victories"}` : "Legendary awaits") : `Stage ${n + 1} of ${STAGES.length}`}</small></div>${purse()}</header>
    <nav class="realm-nav">
      <button type="button" class="c-btn c-blue armory-btn${can ? " glow" : ""}" data-act="armory"><span>${img(ic("armory"))}Armory</span>${can ? `<b class="c-badge" aria-label="${can} upgrades affordable">${can}</b>` : ""}</button>
      ${round("book", "/ui/v3/icon-book.webp", "Compendium", save.fresh.length ? 'data-new="1"' : "")}
      ${round("settings", ic("gear"), "Settings")}
      <span class="acct-slot-round">${accountButton()}</span>
    </nav>`;
}

function note(text) {
  const el = screens.realm.querySelector(".c-note");
  el.textContent = text; el.hidden = false;
  clearTimeout(note.t); note.t = setTimeout(() => { el.hidden = true; }, 2200);
}

onAct.node = (b) => {
  const i = +b.dataset.i, n = P.cleared(save);
  if (i > n) { H.sfx("invalid"); note(`Clear ${STAGES[n].name} to march on.`); return; }
  H.sfx("page");
  openStage(i);
};
onAct.legend = () => openLegend();

// ---------- life on the overworld ----------
const fx = { raf: 0, t: 0, motes: [], born: 0, dpr: 1 };
function roadPts(i) {
  const pts = [STAGES[i].at, ...ROAD[i], STAGES[i + 1].at], out = [];
  for (let k = 0; k < pts.length - 1; k++) {
    const a = pts[Math.max(0, k - 1)], b = pts[k], c = pts[k + 1], d = pts[Math.min(pts.length - 1, k + 2)];
    for (let j = 0; j < 8; j++) {
      const t = j / 8, f = (q) => 0.5 * (2 * b[q] + (c[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t * t + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t * t * t);
      out.push([f(0), f(1)]);
    }
  }
  out.push(pts[pts.length - 1]);
  let len = 0;
  return out.map((p, k) => { if (k) len += Math.hypot(p[0] - out[k - 1][0], p[1] - out[k - 1][1]); return { x: p[0], y: p[1], d: len }; });
}
const ROADS = ROAD.map((_, i) => roadPts(i));
function along(R, d) {
  let k = 1;
  while (k < R.length - 1 && R[k].d < d) k++;
  const a = R[k - 1], b = R[k], t = clamp((d - a.d) / Math.max(0.01, b.d - a.d), 0, 1);
  return [a.x + (b.x - a.x) * t, a.y + (b.y - a.y) * t];
}
function sizeFx() {
  const c = screens.realm.querySelector(".realm-fx");
  fx.dpr = Math.min(devicePixelRatio || 1, 2, 2400 / (MW * pan.s));
  c.width = Math.round(MW * pan.s * fx.dpr); c.height = Math.round(MH * pan.s * fx.dpr);
  if (fx.raf || still()) drawFx(0);
}
function startFx() {
  stopFx();
  fx.born = performance.now();
  if (!fx.motes.length) for (let i = 0; i < 90; i++) fx.motes.push({ x: Math.random() * MW, y: Math.random() * MH, p: Math.random() * 6.28, s: 0.5 + Math.random() });
  let last = performance.now();
  const tick = (now) => {
    drawFx(Math.min(0.05, (now - last) / 1000)); last = now;
    if (!still()) fx.raf = requestAnimationFrame(tick);
  };
  fx.raf = requestAnimationFrame(tick);
}
function stopFx() { cancelAnimationFrame(fx.raf); fx.raf = 0; if (realm3) realm3.stop(); }

function glowAt(g, x, y, r, col, a) {
  const gr = g.createRadialGradient(x, y, 0, x, y, r);
  gr.addColorStop(0, `rgba(${col},${a})`); gr.addColorStop(1, `rgba(${col},0)`);
  g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2);
}
// Lights painted into the overworld: [x, y, radius, colour].
const REALM_LIGHTS = [[40, 40, 260, "255,220,140"], [1150, 70, 150, "255,70,40"], [1108, 185, 26, "255,120,50"], [945, 610, 40, "90,190,255"], [1180, 630, 40, "90,190,255"], [1030, 480, 26, "90,190,255"], [1235, 560, 34, "90,190,255"], [270, 205, 18, "255,190,90"], [800, 480, 18, "255,170,80"]];

function drawFx(dt) {
  const c = screens.realm.querySelector(".realm-fx"), g = c.getContext("2d");
  const k = c.width / MW, calm = still();
  if (!calm) fx.t += dt;
  const T = fx.t, n = P.cleared(save);
  g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, c.width, c.height);
  g.setTransform(k, 0, 0, k, 0, 0);

  // lands not yet reached lie under a veil
  if (n < STAGES.length) {
    const edge = [470, 930, 1500][STAGES[n].region];
    if (edge < MW) {
      const gr = g.createLinearGradient(edge - 60, 0, edge + 160, 0);
      gr.addColorStop(0, "rgba(30,28,52,0)"); gr.addColorStop(1, "rgba(30,28,52,0.34)");
      g.fillStyle = gr; g.fillRect(edge - 60, 0, MW, MH);
    }
  }
  g.globalCompositeOperation = "lighter";
  REALM_LIGHTS.forEach(([x, y, r, col], i) => glowAt(g, x, y, r, col, (i ? 0.22 : 0.16) + Math.sin(T * (i * 0.7 + 1.3) + i) * 0.07));
  g.globalCompositeOperation = "source-over";

  // the road walked so far, and sparks running toward the next battle
  const grow = opened > 0 && !calm ? clamp((performance.now() - fx.born - 300) / 1400, 0, 1) : 1;
  for (let i = 0; i < Math.min(n, ROADS.length); i++) {
    const R = ROADS[i], L = R[R.length - 1].d, next = i === n - 1;
    const upto = next && opened === n ? L * grow : L;
    for (let d = 26; d < Math.min(upto, L - 22); d += 15) {
      const [x, y] = along(R, d);
      const wave = next ? Math.max(0, Math.sin(d * 0.035 - T * 4)) : 0;
      g.fillStyle = "rgba(70,35,10,0.55)"; g.beginPath(); g.ellipse(x, y + 1.2, 4.4, 3.2, 0, 0, 7); g.fill();
      g.fillStyle = next ? `rgb(255,${225 + wave * 30 | 0},${140 + wave * 100 | 0})` : "rgba(255,240,200,0.9)";
      g.beginPath(); g.ellipse(x, y, 3.2 + wave, 2.3 + wave * 0.7, 0, 0, 7); g.fill();
    }
    if (next && !calm) {
      g.globalCompositeOperation = "lighter";
      const [x, y] = along(R, grow < 1 ? upto : ((T * 110) % (L + 80)));
      glowAt(g, x, y, 26, "255,210,110", 0.8);
      g.globalCompositeOperation = "source-over";
    }
  }
  // motes over the vale, leaves on the ridge, snow on the mere
  for (const m of fx.motes) {
    const zone = m.x < 440 ? 0 : m.x < 920 ? 1 : 2;
    if (!calm) {
      m.x += (zone === 0 ? 5 : 12) * m.s * dt; m.y += (zone === 0 ? -3 : zone === 1 ? 14 : 22) * m.s * dt;
      if (m.y > MH) m.y = 60; if (m.y < 60) m.y = MH - 20; if (m.x > MW) m.x = 0;
    }
    const x = m.x + Math.sin(T + m.p) * 8, y = m.y;
    if (zone === 2) { g.fillStyle = "rgba(255,255,255,0.85)"; g.beginPath(); g.arc(x, y, 1.2 + m.s, 0, 7); g.fill(); }
    else if (zone === 1) { if (m.p > 3.5) continue; g.fillStyle = m.p > 1.7 ? "rgba(230,110,40,0.9)" : "rgba(240,170,50,0.9)"; g.beginPath(); g.ellipse(x, y, 3.4, 1.8, T * 2 + m.p, 0, 7); g.fill(); }
    else if (m.p < 3) { g.globalCompositeOperation = "lighter"; glowAt(g, x, y, 6, "255,230,150", 0.35 + Math.sin(T * 2 + m.p) * 0.3); g.globalCompositeOperation = "source-over"; }
  }
}

// ---------- stage intro ----------
let pick = { i: 0, v: 0 };
const fact = (icon, text, title = "", act = "") => `<li${title ? ` data-hint="${title}"` : ""}${act ? ` data-act="${act}" role="button" tabindex="0"` : ""}>${img(icon)}<span>${text}</span></li>`;
function foeRow(list, fresh = []) {
  const order = [...list].sort((a, b) => fresh.includes(b) - fresh.includes(a) || ROSTER_FOES[b].hp - ROSTER_FOES[a].hp);
  return `<div class="c-foes">${order.map((k) => `<button type="button" class="c-foe${fresh.includes(k) ? " new" : ""}" data-act="foe" data-k="${k}" aria-label="${ROSTER_FOES[k].name}${fresh.includes(k) ? ", new" : ""}" data-hint="${ROSTER_FOES[k].name}">${img(foePic(k))}${fresh.includes(k) ? "<em>New</em>" : ""}</button>`).join("")}</div>`;
}
const foeLine = (k) => `<b>${ROSTER_FOES[k].name}.</b> ${ROSTER_FOES[k].threat} <span>Counter: ${ROSTER_FOES[k].counter}</span>`;

function openStage(i, v = 0) {
  pick = { i, v };
  focusAt = STAGES[i].at;
  const s = STAGES[i];
  openDialog(`stage-intro${s.boss ? " is-boss" : ""}`, s.name, () => {
    const v = pick.v, done = P.trialDone(save, i, 0), t = TRIALS[v], waves = t.waves || s.waves;
    const won = P.trialDone(save, i, v);
    const foes = (v === 2 ? s.ironFoes : s.foes).filter((k) => !ROSTER_FOES[k].boss);
    const fresh = v === 0 && !done ? s.fresh : [];
    const lead = v === 0 && s.boss ? 5 : v === 2 ? -1 : s.warlord;
    const lede = v === 0 ? s.twist : v === 1 ? "Six hard waves thick with elites." : `Four long waves with only ${s.iron.map((k) => ROSTER_TOWERS[k].name).join(" and ")}.`;
    const w = WEATHER[s.weather];
    const prize = v === 0 && !done && s.unlock >= 0 ? `<div class="c-prize">${img(towerPic(s.unlock, 2, 128))}<span><small>Unlocks a new tower</small><b>${ROSTER_TOWERS[s.unlock].name}</b><i>${ROSTER_TOWERS[s.unlock].role}</i></span></div>`
      : v === 0 && !done && i === STAGES.length - 1 ? `<div class="c-prize">${img(ic("crown"))}<span><small>Unlocks</small><b>Legendary</b><i>The final gauntlet</i></span></div>` : "";
    return `<div class="c-panel stage-panel">${closeBtn}
      <div class="stage-head">${ribbon(s.name, s.boss || v > 0)}</div>
      <div class="stage-left">
        <div class="stage-art">${img(`/assets/v3/realm/stages/${s.key}.webp`)}
          ${lead >= 0 ? `<span class="stage-lead${lead === 5 ? " dragon" : ""}">${img(foePic(lead, 256))}<small>${lead === 5 ? "Boss" : "Champion"}</small></span>` : ""}
          <span class="stage-no">Stage ${i + 1}</span></div>
        <div class="stage-score">${v === 0 ? `${stars(P.starsOf(save, i), "big")}<small>${done ? (P.starsOf(save, i) < 3 ? "Keep 18 lives for three stars" : "Flawless") : "18 lives for three stars, 10 for two"}</small>`
          : `<span class="c-stars big">${img(ic(won ? "star" : "star-off"))}</span><small>${won ? "Challenge won" : "Win for a bonus star"}</small>`}</div>
        ${prize}
        <div class="trials" role="tablist">${[0, 1, 2].map((k) => {
          const shut = k > 0 && !done, got = P.trialDone(save, i, k);
          return `<button type="button" role="tab" class="trial t${k}${k === v ? " on" : ""}${shut ? " shut" : ""}" data-act="trial" data-v="${k}" aria-selected="${k === v}"${shut ? ' aria-disabled="true"' : ""}>${img(ic(shut ? "lock" : TRIAL_INFO[k].icon))}<span>${TRIAL_INFO[k].name}</span>${got && k ? img(ic("star"), "got") : ""}</button>`;
        }).join("")}</div>
      </div>
      <div class="stage-right">
        <p class="c-lede">${lede}</p>
        <ul class="c-facts">${fact("/ui/v3/icon-wave.webp", `${waves} waves`)}${fact("/ui/v3/icon-heart.webp", `${t.lives} lives`)}${s.weather ? fact(`/ui/v3/weather-${w.key}.webp`, w.name, `${w.text} ${w.counter}`, "sky") : ""}${v === 1 || (v === 0 && i >= 4) ? fact(ic("boss"), "Elites") : ""}</ul>
        ${s.weather ? `<p class="c-sub stage-sky">${w.text} ${w.counter}</p>` : ""}
        ${v === 2 ? `<h3>Your towers</h3><div class="c-only">${s.iron.map((k) => `<span>${img(towerIconUrl(k))}${ROSTER_TOWERS[k].name}</span>`).join("")}</div>` : ""}
        <div class="stage-horde"><h3>The horde</h3>${foeRow(foes, fresh)}
        <p class="c-foe-line" aria-live="polite">${foeLine(fresh[0] ?? [...foes].sort((a, b) => ROSTER_FOES[b].hp - ROSTER_FOES[a].hp)[0])}</p></div>
        <div class="stage-go"><div class="c-pay" data-hint="Renown for victory">${img(ic("renown"))}<span><small>${v === 0 && P.starsOf(save, i) < 3 ? "Up to" : "Reward"}</small><b>${P.bounty(save, i, v)}<span class="unseen"> renown</span></b></span></div>${button("fight", won ? "Replay" : "Battle", v ? "red c-go" : "blue c-go")}</div>
      </div></div>`;
  });
}
onAct.trial = (b) => {
  const v = +b.dataset.v;
  if (v && !P.trialDone(save, pick.i, 0)) { H.sfx("invalid"); screens.dialog.querySelector(".stage-score small").textContent = "Win the story battle to open challenges"; return; }
  H.sfx("toggle");
  pick.v = v; dialog.paint();
  screens.dialog.querySelector(`.trial[data-v="${v}"]`).focus({ preventScroll: true });
};
onAct.foe = (b) => {
  screens.dialog.querySelectorAll(".c-foe.on").forEach((e) => e.classList.remove("on"));
  b.classList.add("on");
  tellFoe(foeLine(+b.dataset.k));
};
onAct.sky = () => {
  const w = WEATHER[STAGES[pick.i].weather];
  screens.dialog.querySelectorAll(".c-foe.on").forEach((e) => e.classList.remove("on"));
  tellFoe(`<b>${w.name}.</b> ${w.text} <span>${w.counter}</span>`);
};
// Small screens keep this line folded until a foe or the weather is tapped.
function tellFoe(html) {
  const el = screens.dialog.querySelector(".c-foe-line");
  el.innerHTML = html;
  el.classList.add("told");
}
onAct.fight = () => fight(pick.i, pick.v);

function openLegend() {
  focusAt = LEGEND.at;
  openDialog("legend-intro", "Legendary", () => {
    const open = P.legendOpen(save), st = save.stats, have = save.owned.length, all = UPGRADES.length;
    return `<div class="legend-panel">${closeBtn}
      <div class="legend-art">${img("/assets/v3/realm/legend.webp")}</div>
      <div class="legend-body">
        ${ribbon("Legendary", true)}
        <p class="c-lede">${open ? "The dragon's last host. Even a full armory often falls." : `Clear ${STAGES[STAGES.length - 1].name} to face the dragon's last host.`}</p>
        <ul class="c-facts">${fact("/ui/v3/icon-wave.webp", `${LEGEND.waves} waves`)}${fact("/ui/v3/icon-heart.webp", `${LEGEND.lives} lives`)}${fact(ic("boss"), "3 dragons")}${fact("/ui/v3/weather-moon.webp", "Elites and weather")}${fact(ic("dice"), "New land each try")}</ul>
        <div class="legend-kit"><span>${img(ic("armory"))}Armory ${have}/${all}</span><i style="--f:${have / all}"></i></div>
        ${st.legendTries ? `<div class="run-stats"><span><b>${st.legendWins}</b>${st.legendWins === 1 ? "victory" : "victories"}</span><span><b>${st.legendBest}</b>best wave</span><span><b>${st.legendTries}</b>${st.legendTries === 1 ? "attempt" : "attempts"}</span></div>` : ""}
        <div class="stage-go"><div class="c-pay">${img(ic("renown"))}<span><small>Victory</small><b>${ECON.legend_wave * LEGEND.waves + ECON.legend_win}</b></span></div>
        ${open ? button("lgo", "Challenge", "red c-go") : `<span class="legend-sealed">${img(ic("lock"))}Sealed</span>`}</div>
      </div></div>`;
  });
}
onAct.lgo = () => fight(STAGES.length, P.LEGENDARY);

// ---------- battle ----------
let battle = null;
function fight(stage, variant, seed = newSeed()) {
  hideCamp();
  battle = { stage, variant, settled: false };
  opened = -1;
  const [lo, hi] = P.kitWords(save);
  H.start(questId(stage, variant), 1, seed, [[ACT.KIT_LO, lo], [ACT.KIT_HI, hi], [ACT.CLEARED, P.cleared(save)]]);
}
export const inQuest = () => !!battle;

export function resetQuest(on) {
  if (!on) battle = null;
  $("quest-chip").hidden = true; $("quest-intro").hidden = true;
  clearTimeout(questBegins.t);
  document.body.classList.remove("in-quest", "in-legend");
  shownSpell = "";
  for (const id of ["btn-meteor", "btn-guard"]) {
    const b = $(id), c = b.querySelector(".btn-cost");
    b.classList.remove("cooling", "charged"); b.style.removeProperty("--cd");
    c.hidden = false; c.querySelector("img").hidden = false;
    if (id === "btn-meteor") { b.setAttribute("aria-label", "Meteor"); b.dataset.hint = "Meteor (M)"; }
    c.lastChild.textContent = id === "btn-meteor" ? "45" : "35";
  }
}

// Called once the battlefield is drawn.
export function questBegins(hud) {
  const q = hud.quest;
  if (!q || !battle) return;
  const legend = q.variant === P.LEGENDARY, s = STAGES[q.stage];
  const name = legend ? MAPS[hud.map] : s.name, info = TRIAL_INFO[q.variant];
  battle.title = legend ? `Legendary: ${name}` : q.variant ? `${info.name}: ${name}` : name;
  document.body.classList.add("in-quest");
  document.body.classList.toggle("in-legend", legend);
  const chip = $("quest-chip");
  chip.innerHTML = `${img(ic(info.icon))}<span>${legend ? "Legendary" : q.variant ? `${info.name}: ${name}` : name}</span>`;
  chip.dataset.tip = legend ? `Legendary on ${name}. Survive ${hud.maxWave} waves.` : `${name}. ${q.variant === 0 ? s.twist : q.variant === 1 ? "Heroic challenge." : "Iron challenge."}`;
  chip.hidden = false;
  showIntro(legend ? "Legendary" : q.variant ? `${info.name} challenge` : `Stage ${q.stage + 1}`, name, legend || q.variant ? `${hud.maxWave} waves. ${hud.lives} lives.` : s.twist, legend || q.variant > 0 || s.boss);
}
// The title card that opens a battle.
export function showIntro(over, name, line, red = false) {
  const intro = $("quest-intro");
  intro.innerHTML = `<em>${over}</em>${ribbon(name, red)}<p>${line}</p>`;
  intro.hidden = false;
  clearTimeout(questBegins.t);
  questBegins.t = setTimeout(() => { intro.hidden = true; }, 3200);
}
// The title card gives way once the player gets to work.
export function hideIntro(hud) { if (hud.wave > 0 || hud.hasSel || hud.selectedKind >= 0) $("quest-intro").hidden = true; }

let shownSpell = "";
// Seconds until Meteor is ready. Twin Comets recharges a quarter faster.
export const meteorWait = (q) => Math.ceil(q.recharge * (q.maxCharges > 1 ? 36 : 45));
export function paintSpells(hud, ward) {
  const q = hud.quest, m = $("btn-meteor"), g = $("btn-guard");
  m.style.setProperty("--cd", q.recharge.toFixed(3));
  g.style.setProperty("--cd", q.guardWait.toFixed(3));
  m.classList.toggle("poor", !q.charges);
  m.classList.toggle("cooling", !q.charges);
  g.classList.toggle("poor", hud.gold < q.guardCost || ward > 0 || q.guardWait > 0);
  g.classList.toggle("cooling", q.guardWait > 0);
  const ms = q.charges ? "" : `${meteorWait(q)}`, gs = q.guardWait > 0 ? `${Math.ceil(q.guardWait * 30)}` : "";
  const key = `${q.charges}/${q.maxCharges}:${ms}:${gs}:${q.guardCost}`;
  if (key === shownSpell) return;
  shownSpell = key;
  const set = (b, text, coin) => { const c = b.querySelector(".btn-cost"); c.hidden = !text; c.querySelector("img").hidden = !coin; c.lastChild.textContent = text; };
  set(m, ms ? `${ms}s` : q.maxCharges > 1 ? `x${q.charges}` : "", false);
  m.classList.toggle("charged", q.charges > 0);
  m.setAttribute("aria-label", ms ? `Meteor, ready in ${ms} seconds` : `Meteor, ${q.charges} ready`);
  m.dataset.hint = m.getAttribute("aria-label");
  set(g, gs ? `${gs}s` : q.guardCost ? `${q.guardCost}` : "", !gs);
}

export function meetFoe(kind) { return battle ? P.meet(save, kind) : false; }

// The menu inside a battle. Leaving a campaign battle under way keeps the
// renown of the waves cleared. `o` describes any other battle.
export function battleMenu(hud, o) {
  const where = hud.maxWave ? `Wave ${hud.wave} of ${hud.maxWave}` : `Wave ${hud.wave}`;
  const sub = `${where}. ${hud.lives} ${hud.lives === 1 ? "life" : "lives"} left.`;
  if (!battle) { menus.openBattleMenu({ ...o, sub }); return; }
  const q = { ...hud.quest }, b = battle, live = hud.wave > 0;
  const kept = q.renown ? `You keep ${q.renown} renown for the ${q.cleared} ${q.cleared === 1 ? "wave" : "waves"} cleared.` : "No waves cleared yet, so no renown.";
  const bank = () => { b.settled = true; if (q.cleared > 0) P.settle(save, q, false); };
  menus.openBattleMenu({
    ...o, sub, title: b.title || "Battle", leave: "Retreat", restart: "Restart",
    leaveNote: live ? kept : "", restartNote: live ? kept : "",
    quit: () => { bank(); leave(); },
    again: () => { bank(); fight(b.stage, b.variant); },
  });
}
function leave() {
  battle = null;
  H.leave();
  openRealm();
}

// ---------- spoils ----------
let spoilsAt = 0;
export function questEnds(hud) {
  if (!battle || battle.settled) return;
  battle.settled = true;
  const q = { ...hud.quest }, won = hud.phase === 1;
  const r = P.settle(save, q, won);
  const legend = r.variant === P.LEGENDARY, s = STAGES[r.stage];
  if (won && r.first && r.variant === 0) { opened = r.stage + 1; focusAt = s.at; }
  const title = legend ? (won ? "Legend!" : `Fell on wave ${hud.wave}`) : won ? (r.variant ? "Challenge won" : "Victory") : "Defeat";
  const sub = legend ? (won ? `${MAPS[hud.map]} holds against the last host.` : r.best ? `A new best: ${r.waves} waves cleared.` : `${r.waves} of ${hud.maxWave} waves cleared.`)
    : won ? `${s.name}. ${hud.lives} ${hud.lives === 1 ? "life" : "lives"} kept.` : `${r.waves} of ${hud.maxWave} waves cleared at ${s.name}.`;
  const next = won && r.variant === 0 && r.stage + 1 < STAGES.length;
  const can = P.affordable(save);
  const total = r.pay + r.bonus;
  const go = (then) => () => { screens.spoils.hidden = true; revealAll(r.unlocks, then); };
  onAct.home = go(leave);
  onAct.shop = go(() => { battle = null; H.leave(); openArmory(); });
  onAct.again = go(() => fight(r.stage, r.variant));
  onAct.next = go(() => { leave(); openStage(r.stage + 1); });
  const shop = can ? button("shop", `${img(ic("armory"))}Armory`, "wood") : "";
  const acts = won
    ? `${button("home", "Map", next ? "wood" : "blue c-go")}${shop}${next ? button("next", "Next stage", "blue c-go") : ""}`
    : `${button("home", "Map", "wood")}${shop}${button("again", "Retry", "blue c-go")}`;
  showSpoils(`${won ? "won" : "lost"}${legend ? " legend" : ""}`, title,
    won ? (r.variant === 0 ? stars(r.stars, "huge") : `<div class="spoils-crest">${img(ic(legend ? "crown" : "star"))}</div>`) : `<div class="spoils-crest">${img(ic("boss"))}</div>`, `
    <p class="c-lede">${sub}</p>
    <ul class="spoils-list">
      <li><span>${won ? "Battle won" : "Waves cleared"}</span><b>${r.pay}</b></li>
      ${r.bonus ? `<li><span>${r.first ? (r.variant ? "First clear" : "First clear and stars") : "New stars"}</span><b>${r.bonus}</b></li>` : ""}
      <li class="sum"><span>${img(ic("renown"))}Renown</span><b data-count="${total}">+${total}</b></li>
    </ul>
    ${!won && !can ? `<p class="c-sub">Renown is yours to keep. Spend it in the Armory.</p>` : ""}`, acts, won ? (r.variant === 0 ? r.stars : 1) : 0, legend);
  countUp(screens.spoils.querySelector("[data-count]"), total);
  if (total) H.sfx("tally", { delay: 0.5 });
  return r;
}
// The panel that closes any battle. Each of `chimes` stars lands with a note.
function showSpoils(cls, title, crest, body, acts, chimes = 0, red = false) {
  closeDialog();
  screens.spoils.className = `camp c-modal ${cls}`;
  screens.spoils.setAttribute("aria-label", title);
  screens.spoils.innerHTML = `<div class="c-panel spoils-panel">
    <div class="stage-head">${ribbon(title, red || cls.startsWith("lost"))}</div>
    ${crest}${body}
    <div class="acct-slot-line">${accountLine()}</div>
    <div class="c-row">${acts}</div></div>`;
  screens.spoils.hidden = false;
  spoilsAt = performance.now();
  for (let i = 0; i < chimes; i++) H.sfx("star", { delay: 0.4 + i * 0.26, rate: [1, 1.26, 1.5][i] });
  screens.spoils.querySelector(".c-go")?.focus({ preventScroll: true });
}
function countUp(el, n) {
  if (still() || !n) return;
  const t0 = performance.now() + 500;
  const step = (now) => {
    const u = clamp((now - t0) / 800, 0, 1);
    el.textContent = `+${Math.round(n * (1 - (1 - u) ** 3))}`;
    if (u < 1 && el.isConnected) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// ---------- armory ----------
let chosen = -1;
const order = (t) => UPGRADES.map((u, i) => i).filter((i) => UPGRADES[i].tier === t)
  .sort((a, b) => { const A = UPGRADES[a], B = UPGRADES[b]; return (B.branch ? 1 : 0) - (A.branch ? 1 : 0) || rank(A.tower) - rank(B.tower); });
const rank = (k) => (k < 0 ? 99 : DOCK_ORDER.indexOf(k));

function openArmory() {
  show("armory");
  const all = TIERS.flatMap((_, t) => order(t));
  if (chosen < 0 || P.upState(save, chosen) === "owned") chosen = all.find((u) => P.upState(save, u) === "buy") ?? all.find((u) => P.upState(save, u) === "poor") ?? all[0];
  resetFolds();
  screens.armory.innerHTML = `<div class="armory-bg"></div><header class="c-top"></header><div class="armory-body"><div class="armory-list"></div><aside class="c-panel armory-detail" aria-live="polite"></aside></div>`;
  paintArmory();
  const el = screens.armory.querySelector(".up.on");
  if (el && UPGRADES[chosen].tier > 1) el.closest(".tier").scrollIntoView({ block: "start" });
}
function paintArmory() {
  const root = screens.armory, have = P.totalStars(save);
  root.querySelector(".c-top").innerHTML = `${round("back", ic("back"), "Back")}<div class="c-title"><strong>Armory</strong><small>${save.owned.length} of ${UPGRADES.length} upgrades</small></div>${purse()}`;
  root.querySelector(".armory-list").innerHTML = TIERS.map((t, i) => {
    const list = order(i), open = P.tierOpen(save, i), got = list.filter((u) => P.owns(save, u)).length;
    return `<section class="tier tier${i}${open ? "" : " shut"}">
      <header>${img(ic(open ? TIER_ICON[i] : "lock"))}<h3>${t.name}</h3>${open ? `<span>${got}/${list.length}</span>` : `<span class="need">${img(ic("star"))}${have}/${t.stars}</span><i class="c-bar" style="--f:${have / t.stars}"></i>`}</header>
      <div class="ups">${list.map((u) => {
        const d = upInfo(u), st = P.upState(save, u);
        return `<button type="button" class="up ${st}${d.branch ? " spec" : ""}${u === chosen ? " on" : ""}" data-act="up" data-u="${u}" aria-pressed="${u === chosen}" aria-label="${d.name}, ${st === "owned" ? "owned" : `${d.cost} renown`}">
          <span class="up-art">${img(d.art(128))}${st === "owned" ? img("/ui/v3/icon-check.webp", "up-mark") : st === "tower" || st === "tier" ? img(ic("lock"), "up-mark") : ""}</span>
          <strong>${d.name}</strong><span class="up-cost">${st === "owned" ? "Owned" : `${img(ic("renown"))}${d.cost}`}</span></button>`;
      }).join("")}</div></section>`;
  }).join("");
  paintDetail();
}
function paintDetail() {
  const d = upInfo(chosen), st = P.upState(save, chosen), t = TIERS[d.tier];
  const facts = d.branch ? [...towerFacts(d.tower, 2 + d.branch)] : [];
  const why = st === "tower" ? `Clear ${STAGES[P.unlockStage(d.tower)].name} to unlock the ${ROSTER_TOWERS[d.tower].name}.`
    : st === "tier" ? `${t.name} upgrades open at ${t.stars} stars. You have ${P.totalStars(save)}.`
    : st === "poor" ? `${d.cost - P.renown(save)} more renown needed.` : "";
  const act = st === "owned" ? `<p class="c-owned">${img("/ui/v3/icon-check.webp")}Owned</p>`
    : button("buy", `${img(ic(st === "buy" || st === "poor" ? "renown" : "lock"))}${st === "buy" ? `Unlock ${d.cost}` : d.cost}`, `blue c-go${st === "buy" ? "" : " off"}`, st === "buy" ? "" : 'aria-disabled="true"');
  screens.armory.querySelector(".armory-detail").innerHTML = `
    <div class="detail-art ${d.branch ? "spec" : ""} t${d.tier}">${img(d.art(256))}</div>
    <div class="detail-copy"><em>${d.tag}</em><h2>${d.name}</h2><p>${d.text}</p>
      ${facts.length ? fold("facts", "detail-facts", "Stats", `<ul class="c-tags">${facts.map((f) => `<li>${f}</li>`).join("")}</ul>`) : ""}</div>
    <div class="detail-act">${st === "poor" ? `<i class="c-bar" style="--f:${P.renown(save) / d.cost}"></i>` : ""}${why ? `<p class="c-sub">${why}</p>` : ""}${act}</div>`;
}
onAct.up = (b) => {
  chosen = +b.dataset.u;
  screens.armory.querySelectorAll(".up").forEach((e) => { const on = e === b; e.classList.toggle("on", on); e.setAttribute("aria-pressed", on); });
  paintDetail();
};
onAct.buy = (b) => {
  if (!P.buy(save, chosen)) { b.classList.remove("nope"); void b.offsetWidth; b.classList.add("nope"); H.sfx("invalid"); return; }
  const u = chosen;
  H.sfx("forge");
  revealAll([{ type: "up", u }], () => {
    paintArmory();
    screens.armory.querySelector(`.up[data-u="${u}"]`)?.focus({ preventScroll: true });
  });
};

// ---------- reveal ----------
const rv = { queue: [], then: null, raf: 0, at: 0 };
function revealInfo(r) {
  if (r.type === "tower") {
    const t = ROSTER_TOWERS[r.kind];
    return { head: "New tower", name: t.name, text: t.role, facts: towerFacts(r.kind, 0), tower: [r.kind, 2] };
  }
  if (r.type === "up") {
    const d = upInfo(r.u);
    return d.branch ? { head: "Specialization", name: d.name, text: d.text, facts: towerFacts(d.tower, 2 + d.branch), tower: [d.tower, 2 + d.branch] }
      : { head: "Perk unlocked", name: d.name, text: d.text, facts: [d.tag], icon: ic(d.key) };
  }
  if (r.type === "tier") {
    const list = order(r.tier);
    return { head: "Armory expanded", name: `${TIERS[r.tier].name} tier`, text: `${list.length} new upgrades await in the Armory.`, facts: [], icon: ic(TIER_ICON[r.tier]), row: list.slice(0, 5).map((u) => upInfo(u).art(96)) };
  }
  return { head: "The realm is free", name: "Legendary", text: `${LEGEND.waves} waves against the dragon's last host. Fill the Armory and try your strength.`, facts: [], icon: ic("node-legend"), red: true };
}
function revealAll(list, then) {
  rv.queue = [...list]; rv.then = then;
  if (!rv.queue.length) { rv.then = null; then(); return; }
  showReveal(rv.queue.shift());
}
function showReveal(r) {
  const d = revealInfo(r), el = screens.reveal;
  stopReveal();
  resetFolds();
  el.className = `camp c-modal${d.red ? " red" : ""}`;
  el.setAttribute("aria-label", `${d.head}: ${d.name}`);
  el.innerHTML = `<div class="reveal-bg"></div><div class="reveal-rays"></div><canvas class="reveal-stage"></canvas><div class="reveal-flash"></div>
    <div class="reveal-head">${ribbon(d.head, d.red)}</div>
    <div class="reveal-copy"><div class="reveal-words"><h3>${d.name}</h3><p>${d.text}</p></div>
      <div class="reveal-more">${d.facts.length > 1 ? fold("reveal", "reveal-facts", "Stats", `<ul class="c-tags">${d.facts.map((f) => `<li>${f}</li>`).join("")}</ul>`) : d.facts.length ? `<ul class="c-tags"><li>${d.facts[0]}</li></ul>` : ""}
      ${d.row ? `<div class="reveal-row">${d.row.map((s) => img(s)).join("")}</div>` : ""}
      ${button("onward", "Continue", `${d.red ? "red" : "blue"} c-go`)}</div></div>`;
  el.hidden = false;
  rv.at = performance.now();
  H.stinger("unlock"); H.buzz(30);
  el.querySelector(".c-go").focus({ preventScroll: true });
  stageReveal(d);
}
function nextReveal(force) {
  if (screens.reveal.hidden || (!force && performance.now() - rv.at < 500)) return;
  if (rv.queue.length) { screens.reveal.hidden = true; void screens.reveal.offsetWidth; showReveal(rv.queue.shift()); return; }
  stopReveal();
  H.endStinger();
  screens.reveal.hidden = true; screens.reveal.innerHTML = "";
  const then = rv.then; rv.then = null; then?.();
}
onAct.onward = () => nextReveal(false);
function stopReveal() { cancelAnimationFrame(rv.raf); rv.raf = 0; }

// Where the dais of the backdrop sits, as fractions of the painting.
const DAIS = { x: 0.5, y: 0.775 };

async function stageReveal(d) {
  const c = screens.reveal.querySelector("canvas");
  let icon = null;
  try { if (d.icon) icon = await loadImage(d.icon); else atlas ||= await loadAtlas(); } catch { return; }
  if (!c.isConnected) return;
  const g = c.getContext("2d"), calm = still(), t0 = performance.now();
  const sparks = Array.from({ length: 70 }, () => ({ a: Math.random() * 6.28, v: 0.4 + Math.random(), r: Math.random(), s: 0.5 + Math.random() }));
  const col = d.red ? "255,120,70" : d.tower && TOWER_ART[d.tower[0]].levels[d.tower[1]].col ? TOWER_ART[d.tower[0]].levels[d.tower[1]].col.map((v) => Math.round(v * 255)).join(",") : "255,210,110";
  const sprite = (name, x, y, w, a, rot = 0) => {
    const s = atlas?.sprites[name]; if (!s) return;
    g.save(); g.globalAlpha = a; g.translate(x, y); g.rotate(rot);
    g.drawImage(atlas.image, s.x, s.y, s.w, s.h, -w / 2, (-w * s.h) / s.w / 2, w, (w * s.h) / s.w); g.restore();
  };
  const frame = (now) => {
    const W = innerWidth, Hh = innerHeight, dpr = Math.min(devicePixelRatio || 1, 2);
    if (c.width !== Math.round(W * dpr) || c.height !== Math.round(Hh * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(Hh * dpr); }
    const t = calm ? 5 : Math.max(0, (now - t0) / 1000);
    // lay the backdrop so the dais lands where the layout wants it
    const L = revealLayout(W, Hh);
    const bg = screens.reveal.querySelector(".reveal-bg");
    bg.style.backgroundSize = `${L.bw}px ${L.bh}px`; bg.style.backgroundPosition = `${L.bx}px ${L.by}px`;
    bg.style.setProperty("--t0", `${L.by}px`); bg.style.setProperty("--t1", `${L.by + 120}px`);
    const rays = screens.reveal.querySelector(".reveal-rays");
    rays.style.left = `${L.x}px`; rays.style.top = `${L.y - L.size * 0.5}px`; rays.style.width = rays.style.height = `${L.size * 2.6}px`;
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, W, Hh);
    const land = 0.55, u = clamp((t - 0.15) / (land - 0.15), 0, 1), after = Math.max(0, t - land);
    const S = L.size;
    // light pooling on the dais
    g.globalCompositeOperation = "lighter";
    g.save(); g.translate(L.x, L.y); g.scale(1, 0.28);
    glowAt(g, 0, 0, S * 0.95, "255,200,110", 0.4 * u);
    if (after > 0 && after < 1.2) { g.strokeStyle = `rgba(255,225,150,${1 - after / 1.2})`; g.lineWidth = 10; g.beginPath(); g.arc(0, 0, S * (0.3 + after * 1.1), 0, 7); g.stroke(); }
    g.restore();
    glowAt(g, L.x, L.y - S * 0.5, S * 0.9, col, 0.3 * u + Math.max(0, 0.5 - after) * (after > 0 ? 1 : 0));
    g.globalCompositeOperation = "source-over";
    if (u > 0) {
      const drop = (1 - u * u) * S * 0.9;
      const squash = after > 0 ? Math.exp(-after * 7) * Math.cos(after * 22) * 0.12 : 0;
      g.save(); g.globalAlpha = Math.min(1, u * 2.5);
      if (d.tower) {
        const b = towerBounds(atlas.sprites, ...d.tower), sc = Math.min(S / b.h, (S * 1.05) / b.w);
        g.save(); g.translate(L.x + S * 0.04, L.y - S * 0.03); g.scale(1, 0.3); glowAt(g, 0, 0, b.w * sc * 0.62, "20,10,5", 0.7); g.restore();
        g.translate(L.x, L.y - drop); g.scale(1 + squash, 1 - squash);
        drawTower2d(g, atlas, ...d.tower, -((b.x0 + b.x1) / 2) * sc, -b.y1 * sc * 0.6, sc, calm ? {} : { since: t, room: S, drop });
      } else {
        const w = S * 0.78, h = (w * icon.height) / icon.width, bob = Math.sin(t * 2) * S * 0.025;
        g.save(); g.translate(L.x, L.y); g.scale(1, 0.2); glowAt(g, 0, 0, w * 0.55, "20,10,5", 0.6); g.restore();
        g.translate(L.x, L.y - S * 0.46 - drop + bob); g.scale(1 + squash, 1 - squash);
        g.shadowColor = "rgba(0,0,0,0.5)"; g.shadowBlur = 18; g.shadowOffsetY = 8;
        g.drawImage(icon, -w / 2, -h / 2, w, h);
      }
      g.restore();
    }
    g.globalCompositeOperation = "lighter";
    if (after > 0 && !calm) for (const p of sparks) {
      if (after < 1.6) {
        const k = after * p.v * S * 1.3;
        sprite("fx-star", L.x + Math.cos(p.a) * k, L.y - S * 0.4 + Math.sin(p.a) * k * 0.8 + after * after * S * 0.3, 16 * p.s * (S / 260), 1 - after / 1.6, p.a);
      }
      const life = (t * 0.25 * p.s + p.r) % 1;
      sprite("fx-star", L.x + Math.cos(p.a) * S * (0.3 + p.v * 0.4), L.y - life * S * 1.5, 11 * p.s * (S / 260), Math.sin(life * Math.PI) * 0.8);
    }
    g.globalCompositeOperation = "source-over";
    if (!calm || now - t0 < 100) rv.raf = requestAnimationFrame(frame);
  };
  rv.raf = requestAnimationFrame(frame);
  if (calm) { const again = () => { if (c.isConnected) frame(performance.now() + 1000); else removeEventListener("resize", again); }; addEventListener("resize", again); }
}
function revealLayout(W, Hh) {
  const tall = W / Hh < 1.1;
  if (tall) {
    const bh = Math.max(Hh * 0.66, W * 0.5625), bw = bh * (16 / 9), y = Hh * 0.49;
    return { bw, bh, bx: W / 2 - bw * DAIS.x, by: y - bh * DAIS.y, x: W / 2, y, size: Math.min(W * 0.66, Hh * 0.3) };
  }
  // raise the dais to leave room for the words beneath it
  const k = Math.max(W / 1280, Hh / 720) * 1.12, bw = 1280 * k, bh = 720 * k;
  const y = Hh * 0.63;
  return { bw, bh, bx: (W - bw) / 2, by: y - bh * DAIS.y, x: W / 2, y, size: Hh * 0.43 };
}

// ---------- compendium ----------
// What the compendium marks while the player is in the campaign.
export function bookMarks() {
  if (!battle && screens.realm.hidden) return null;
  const owned = P.towersOwned(save);
  const isNew = (id) => save.fresh.includes(id);
  return {
    tower(k) {
      const specs = [1, 2].map((b) => P.specIndex(k, b));
      return { locked: owned.has(k) ? "" : `Clear ${STAGES[P.unlockStage(k)].name} to unlock`, fresh: isNew(P.towerId(k)) || specs.some((u) => isNew(P.specId(u))) };
    },
    spec(k, b) {
      const u = P.specIndex(k, b);
      return { locked: P.owns(save, u) ? "" : `Unlock in the Armory for ${UPGRADES[u].cost} renown`, fresh: isNew(P.specId(u)) };
    },
    foe(k) { return { fresh: isNew(P.foeId(k)) }; },
    perks(k) { return UPGRADES.map((d, u) => (d.tower === k && !d.branch && P.owns(save, u) ? d.name : null)).filter(Boolean); },
    seen(kind, k, b) { P.seenEntry(save, kind === "foe" ? P.foeId(k) : b ? P.specId(P.specIndex(k, b)) : P.towerId(k)); },
  };
}
export function bookClosed() { if (!screens.realm.hidden) paintRealm(); }

// Test hook: `?test` exposes the campaign to scripted checks.
export const campDebug = { get save() { return save; }, set(raw) { save = P.saveProgress(P.clean(raw)); focusAt = null; repaint(); }, fight, reveal: (list) => revealAll(list, () => {}), openRealm, openArmory, openStage, openLegend, openModes, openAccount, openSettings, openQuick };
