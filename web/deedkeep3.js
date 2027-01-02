// Keeps the player's achievements: follows each battle, saves tallies now
// and then, unlocks what was earned and announces it in #deed.
import { DEEDS, BY_ID, RARITIES, gather, award, completion, context, iconUrl } from "./deeds3.js";
import { DeedTracker, WATCHED } from "./deedtrack3.js";
import { readLocal, readDeeds, saveDeeds } from "./sync3.js";
import { newWorld, readWorld, newHud, readHud } from "./wire3.js";
import { expire, unexpire } from "./float3.js";

const $ = (id) => document.getElementById(id);
const query = new URLSearchParams(location.search);
const TEST = query.has("test");
// Sandbox battles award nothing unless a test asks for it.
let muted = query.has("sandbox");
const SAVE_EVERY = 30000, FRESH_KEY = "td.deedsnew.v1";

let judgedAt = 0;
let H = { sfx() {} }, sim = null, track = null, doc = null, savedAt = 0, unsaved = false, ended = false, lastWave = 0;
export const deedSfx = (name) => H.sfx(name);
const listeners = new Set();
export const onDeeds = (fn) => { listeners.add(fn); };
const told = () => { for (const fn of listeners) fn(); };

const scratchW = newWorld(), scratchH = newHud();
function look() {
  const w = sim.bytes("world"), world = w && readWorld(w, scratchW);
  const h = sim.bytes("hud");
  return [world, h && h.length >= 16 ? readHud(h, scratchH) : null];
}

// ---------- the record ----------
function load() { if (!doc) doc = readLocal(); return doc; }
function collect() {
  if (!track || track.off) return;
  const o = track.take();
  if (!Object.keys(o.tally).length && !Object.keys(o.best).length && !o.marks.length) return;
  gather(load().deeds, o);
  gather(pending, o);
  unsaved = true;
}
let pending = { tally: {}, best: {}, marks: [] };
let fresh = {};

// Lays what this tab gathered over what storage holds now.
function reread() {
  doc = readLocal();
  gather(doc.deeds, pending);
  for (const id in fresh) if (doc.deeds.got[id] === undefined) doc.deeds.got[id] = fresh[id];
  return doc;
}
export function flush() {
  collect();
  savedAt = Date.now();
  if (!unsaved) return;
  reread();
  pending = { tally: {}, best: {}, marks: [] }; fresh = {}; unsaved = false;
  saveDeeds(doc.deeds);
}

function grant(ids, how = "") {
  if (!ids.length) return;
  for (const id of ids) fresh[id] = doc.deeds.got[id];
  unsaved = true;
  flush();
  markFresh(ids);
  announce(ids, how);
  told();
}

// Awards whatever the saved record already proves.
export function check(how = "") {
  if (muted) return [];
  collect();
  const ids = award(reread());
  grant(ids, how);
  return ids;
}

// The record as it stands, for the screen.
export function ledger() { collect(); return context(reread()); }
export const tallyNow = () => completion(readDeeds().got);

// Unlocks not yet looked at on this device.
export function unseen() { try { return JSON.parse(localStorage.getItem(FRESH_KEY) || "[]").filter((id) => BY_ID[id]); } catch { return []; } }
function markFresh(ids) { try { localStorage.setItem(FRESH_KEY, JSON.stringify([...new Set([...unseen(), ...ids])])); } catch { /* no storage */ } }
export function seenAll() { try { localStorage.removeItem(FRESH_KEY); } catch { /* no storage */ } }

// ---------- battles ----------
// `io.bytes(kind)` returns the raw "world" or "hud" snapshot.
export function begin(io, sandbox = false) {
  flush();
  sim = io; ended = false; lastWave = 0; savedAt = Date.now();
  track = new DeedTracker({ off: muted || (sandbox && !allowed) });
  reread();
  if (!track.off) track.see(...look());
}

// Every player action passes through here.
export function act(a, send) {
  if (!track || track.off || !WATCHED.has(a)) return send();
  let sent = false;
  try { track.act(a, () => { sent = true; send(); }, look); } catch (err) { fail(err); if (!sent) send(); }
}

// Once a frame, with the snapshots the game drew.
export function see(world, hud, cues) {
  if (!track || track.off || ended) return;
  try {
    track.see(world, hud, cues);
    // the end of a battle is judged once its spoils are banked
    if (track.b.over) return;
    if (track.dirty && performance.now() - judgedAt > 200) {
      track.dirty = false; judgedAt = performance.now();
      collect();
      grant(award(load(), track.b));
    }
    if (hud.wave !== lastWave) { lastWave = hud.wave; if (Date.now() - savedAt > SAVE_EVERY) flush(); }
  } catch (err) { fail(err); }
}

export function end() {
  if (!track || ended) return;
  ended = true;
  if (track.off) return;
  try {
    if (!track.b.over) track.see(...look());
    collect();
    const ids = award(reread(), track.b);
    if (ids.length) grant(ids); else flush();
  } catch (err) { fail(err); }
}

export function leave() {
  if (!track) return;
  const live = !track.off && !ended;
  flush();
  track = null; sim = null;
  // a retreat banks its renown just before leaving
  if (live) check();
}

function fail(err) { console.warn("achievements", err); if (track) track.off = true; }

// Progress arrived from another device or tab.
export function reload() {
  collect();
  reread();
  check("past");
  told();
}

// ---------- the toast ----------
const GATHER = 350, SHOW = 3400;
let batch = [], past = false, timer = 0, showing = false;

function announce(ids, how) {
  if (showing && $("deed").hidden) hush();
  if (how === "past") past = true;
  for (const id of ids) if (!batch.includes(id)) batch.push(id);
  if (showing) { paint(); arm(false); return; }
  clearTimeout(timer);
  timer = setTimeout(show, GATHER);
}

function paint() {
  const el = $("deed"), list = batch.map((id) => BY_ID[id]).sort((a, b) => b.rarity - a.rarity);
  const d = list[0], n = list.length, img = el.querySelector("img");
  el.dataset.rarity = d.rarity;
  el.querySelector("small").textContent = n > 1 ? (past ? "From your past deeds" : "Achievements") : d.hidden ? "Secret found" : d.rarity ? `${RARITIES[d.rarity]} achievement` : "Achievement";
  el.querySelector("b").textContent = n > 1 && past ? `${n} achievements` : d.name;
  let more = el.querySelector("em");
  if (!more) { more = document.createElement("em"); el.append(more); }
  more.hidden = n < 2 || past;
  more.textContent = `+${n - 1}`;
  if (img.dataset.of !== d.id) {
    img.dataset.of = d.id;
    img.src = iconUrl(d.icon) || "/ui/v3/boons/chalice.webp";
    import("./deedseal3.js").then((m) => m.seal(d, "on")).then((url) => { if (url && img.dataset.of === d.id) img.src = url; }).catch(() => {});
  }
}

function show() {
  const el = $("deed");
  if (!el || !batch.length) return;
  // news of past deeds waits until the player is past the title
  if (past && !$("title")?.hidden) { timer = setTimeout(show, 500); return; }
  showing = true;
  paint();
  el.hidden = false;
  arm(true);
}
function arm(first) {
  const el = $("deed");
  let ring = first;
  expire(el, batch.length > 1 ? SHOW + 800 : SHOW, () => { el.hidden = true; showing = false; batch = []; past = false; }, () => {
    el.classList.remove("in"); void el.offsetWidth; el.classList.add("in");
    if (ring) { ring = false; H.sfx("achieve", { delay: 0.2 }); }
  });
}
function hush() { clearTimeout(timer); const el = $("deed"); if (el) { unexpire(el); el.hidden = true; } showing = false; batch = []; past = false; }

// ---------- start ----------
let allowed = false;
export function startDeeds(hooks) {
  H = { ...H, ...hooks };
  const el = $("deed");
  if (el) el.classList.add("deed3");
  addEventListener("pagehide", flush);
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") flush(); });
  // an Armory purchase shows its reveal first
  document.addEventListener("click", (ev) => { if (ev.target.closest?.('#armory [data-act="buy"]')) setTimeout(() => check(), 0); });
  check("past");
  if (TEST) window.__deeds = {
    allow(on = true) { allowed = on; muted = !on && query.has("sandbox"); if (track && on && track.off) { track = new DeedTracker(); track.see(...look()); } },
    grant: (...ids) => { const d = reread(), now = Date.now(), got = ids.filter((id) => BY_ID[id] && d.deeds.got[id] === undefined); for (const id of got) d.deeds.got[id] = now; grant(got); return got; },
    toast: (...ids) => announce(ids.filter((id) => BY_ID[id])),
    set: (rec) => { hush(); saveDeeds(rec); reread(); told(); },
    check, flush, hush, read: readDeeds, battle: () => track?.b, ids: DEEDS.map((d) => d.id),
  };
}
