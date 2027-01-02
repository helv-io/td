// Accounts and sync. The game always reads and writes localStorage. While a
// player is signed in, this module sends local changes to the server and
// folds what comes back into localStorage. Offline play carries on and is
// sent when the connection returns.
import { ROSTER_TOWERS, ROSTER_FOES } from "./roster.js";
import * as P from "./progress3.js";
import { SCHEMA, MAP_KEYS, ACHIEVEMENTS, HINTS, SETTINGS, isLevel, cleanDoc, cleanDeeds, merge, sameDoc, hasProgress } from "./merge3.js";

const LINK_KEY = "td.sync.v1", CONFIG_KEY = "td.sync.config", STAMP_KEY = "td.stamps.v1";
const RUN_KEY = "td.run.v1", BOOK_KEY = "td.compendium.v3", DEEDS_KEY = "td.deeds.v1";
const flagKey = (f) => (HINTS.includes(f) ? `td.${f}.v1` : `td.ach.${f}`);
const QUICK = MAP_KEYS.flatMap((m, i) => [0, 1, 2].map((d) => [`${m}.${d}`, `td.stars.${i}.${d}`]));

const get = (k) => { try { return localStorage.getItem(k); } catch { return null; } };
const put = (k, v) => { try { if (v == null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch { /* storage is full or blocked */ } };
const getJSON = (k) => { try { return JSON.parse(get(k)); } catch { return null; } };
const putJSON = (k, v) => put(k, v == null ? null : JSON.stringify(v));

// ---------- settings ----------
const stored = (name, v) => (isLevel(name) ? String(v) : v ? "1" : "0");
export function setting(name) {
  const v = get(`td.${name}`);
  if (v == null) return SETTINGS[name];
  if (!isLevel(name)) return v === "1";
  const n = Number(v);
  return Number.isFinite(n) ? Math.max(0, Math.min(100, Math.round(n))) : SETTINGS[name];
}
export function setSetting(name, on) {
  if (get(`td.${name}`) != null && setting(name) === on) return;
  const stamps = getJSON(STAMP_KEY) || {};
  stamps[name] = Math.max(Date.now(), (stamps[name] || 0) + 1);
  put(`td.${name}`, stored(name, on));
  putJSON(STAMP_KEY, stamps);
  P.noteSaved();
}

// ---------- achievements ----------
// The first seven also keep their old keys, which older versions read.
const oldDeeds = () => ACHIEVEMENTS.filter((f) => get(flagKey(f)));
export const readDeeds = () => cleanDeeds(getJSON(DEEDS_KEY), oldDeeds());
function putDeeds(d) {
  const any = Object.keys(d.got).length || Object.keys(d.tally).length || Object.keys(d.best).length || d.marks.length;
  putJSON(DEEDS_KEY, any ? d : null);
  for (const f of ACHIEVEMENTS) put(flagKey(f), d.got[f] !== undefined ? "1" : null);
}
export function saveDeeds(d) { putDeeds(cleanDeeds(d)); P.noteSaved(); }

// ---------- localStorage as one record ----------
const keysOf = (list, roster) => (Array.isArray(list) ? list.map((i) => roster[i]?.key) : []);
const indexOf = (keys, roster) => keys.map((k) => roster.findIndex((r) => r.key === k));

export function readLocal() {
  const book = getJSON(BOOK_KEY) || {}, stamps = getJSON(STAMP_KEY) || {};
  const settings = {};
  for (const k of Object.keys(SETTINGS)) {
    // older versions wrote "endless off" on every battle without being asked
    if (get(`td.${k}`) != null && (stamps[k] || setting(k) !== SETTINGS[k])) settings[k] = { on: setting(k), at: stamps[k] || 0 };
  }
  return cleanDoc({
    campaign: P.loadProgress(),
    run: getJSON(RUN_KEY),
    quick: { stars: Object.fromEntries(QUICK.map(([k, at]) => [k, Number(get(at))])), wins: Number(get("td.wins")) },
    flags: [...ACHIEVEMENTS, ...HINTS].filter((f) => get(flagKey(f))),
    seen: { towers: keysOf(book.towers, ROSTER_TOWERS), foes: keysOf(book.enemies, ROSTER_FOES) },
    settings,
    deeds: getJSON(DEEDS_KEY),
  });
}

function writeLocal(d, { keepFresh = true } = {}) {
  const old = P.loadProgress();
  const next = P.clean({ ...d.campaign, at: old.at, fresh: keepFresh ? old.fresh : [] });
  if (JSON.stringify(next) !== JSON.stringify(old)) putJSON(P.SAVE_KEY, { ...next, at: Date.now() });
  putJSON(RUN_KEY, d.run.runs || d.run.wave || d.run.score ? d.run : null);
  for (const [k, at] of QUICK) put(at, d.quick.stars[k] ? String(d.quick.stars[k]) : null);
  put("td.wins", d.quick.wins ? String(d.quick.wins) : null);
  for (const f of [...ACHIEVEMENTS, ...HINTS]) put(flagKey(f), d.flags.includes(f) ? "1" : null);
  putDeeds(d.deeds);
  putJSON(BOOK_KEY, d.seen.towers.length || d.seen.foes.length ? { towers: indexOf(d.seen.towers, ROSTER_TOWERS), enemies: indexOf(d.seen.foes, ROSTER_FOES) } : null);
  const stamps = {};
  for (const k of Object.keys(SETTINGS)) {
    const s = d.settings[k];
    put(`td.${k}`, s ? stored(k, s.on) : null);
    if (s?.at) stamps[k] = s.at;
  }
  putJSON(STAMP_KEY, Object.keys(stamps).length ? stamps : null);
}

// ---------- state ----------
// link: { user, device, seq, epoch, base, pending, at, expired }
function readLink() {
  const l = getJSON(LINK_KEY);
  return l && l.user?.id && l.device ? l : null;
}
const writeLink = (l) => putJSON(LINK_KEY, l);

let clientId = get(CONFIG_KEY) || "";
let off = false; // the server said sign-in is turned off
let busy = "", trouble = "", joined = null;
let H = { changed() {}, applied() {} };

export const localHasProgress = () => hasProgress(readLocal());
// A server from before `deeds` drops them. They then wait on this device.
const alike = (a, b, l) => sameDoc(a, b) || (!!l?.old && sameDoc({ ...a, deeds: 0 }, { ...b, deeds: 0 }));
function unsynced(l) {
  if (!l) return false;
  if (!l.base) return true;
  const base = cleanDoc(l.base);
  return (!!l.pending && !alike(cleanDoc(l.pending.doc), base, l)) || !alike(readLocal(), base, l);
}

// status: out | joining | syncing | synced | waiting | offline | error | expired | outdated
export function account() {
  const l = readLink();
  let status = "out";
  if (busy === "joining") status = "joining";
  // a quiet check with nothing to send keeps showing the last result
  else if (l) status = l.expired ? "expired" : trouble || (unsynced(l) ? (busy ? "syncing" : "waiting") : "synced");
  return { available: !!clientId && !off, clientId, user: l?.user || null, status, at: l?.at || 0, unsynced: unsynced(l), joined };
}
const changed = () => H.changed(account());
export const forgetJoined = () => { joined = null; };

// ---------- network ----------
class Failure extends Error { constructor(status, code) { super(code); this.status = status; this.code = code; } }
async function api(path, body, { keepalive = false, ms = 12000 } = {}) {
  const ctl = new AbortController(), timer = setTimeout(() => ctl.abort(), ms);
  try {
    const res = await fetch(path, {
      method: body ? "POST" : "GET", credentials: "same-origin", cache: "no-store", signal: ctl.signal, keepalive,
      headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined,
    });
    if (!(res.headers.get("content-type") || "").includes("json")) throw new Failure(res.ok ? 404 : res.status, "no_api");
    const data = await res.json();
    if (!res.ok) throw new Failure(res.status, data.error || "error");
    return data;
  } catch (err) {
    throw err instanceof Failure ? err : new Failure(0, "offline");
  } finally { clearTimeout(timer); }
}

// One tab at a time talks to the server.
let chain = Promise.resolve();
function exclusive(fn) {
  if (navigator.locks?.request) return navigator.locks.request("td-sync", fn);
  const run = chain.then(fn, fn);
  chain = run.catch(() => {});
  return run;
}

const randomId = () => Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, "0")).join("");

// Lays changes made while a request was in flight over its answer.
function rebase(answer, sent, now) {
  if (sameDoc(sent, now)) return answer;
  if (now.campaign.gen > sent.campaign.gen && now.campaign.gen <= answer.campaign.gen) {
    now = { ...now, campaign: { ...now.campaign, gen: answer.campaign.gen + 1 } };
  }
  return merge(answer, sent, now);
}

async function exchange(keepalive) {
  for (let round = 0; round < 4; round++) {
    const l = readLink();
    if (!l || l.expired) return;
    // an unanswered request goes out again unchanged, so it counts once
    if (l.pending?.doc?.v !== SCHEMA) { l.pending = { seq: l.seq + 1, doc: readLocal() }; writeLink(l); }
    const { seq, doc: sent } = l.pending;
    let r;
    try {
      r = await api("/api/sync", { account: l.user.id, device: l.device, seq, epoch: l.epoch, base: l.base, doc: sent }, { keepalive });
    } catch (err) {
      const cur = readLink();
      if (cur?.device === l.device && (err.status === 401 || err.code === "other_account")) { cur.expired = true; writeLink(cur); }
      // a refused request was not applied
      else if (cur?.device === l.device && [400, 413, 426].includes(err.status)) { cur.pending = null; writeLink(cur); }
      throw err;
    }
    const cur = readLink();
    if (cur?.device !== l.device) return;
    if (r.doc?.v !== SCHEMA) throw new Failure(426, "outdated");
    const answer = cleanDoc(r.doc), now = readLocal(), old = !r.doc.deeds;
    let next = rebase(answer, sent, now);
    if (old) next = cleanDoc({ ...next, deeds: { ...now.deeds, got: { ...next.deeds.got, ...now.deeds.got } } });
    const reset = next.campaign.gen !== now.campaign.gen && !!cur.base;
    const link = { ...cur, seq, epoch: r.epoch, base: answer, pending: null, at: Date.now() };
    if (old) link.old = true; else delete link.old;
    writeLink(link);
    if (!sameDoc(now, next)) { writeLocal(next, { keepFresh: !reset }); H.applied(); }
    if (alike(next, answer, link)) return;
  }
}

let timer = 0, retry = 0, running = null, again = false, lastTry = 0;
function schedule(ms) { clearTimeout(timer); timer = setTimeout(() => syncNow(), ms); }

export function syncNow({ keepalive = false } = {}) {
  clearTimeout(timer);
  const l = readLink();
  if (!l || l.expired || off) return Promise.resolve(false);
  if (running) { again = true; return running; }
  lastTry = Date.now();
  if (busy !== "joining") busy = "syncing";
  changed();
  running = exclusive(() => exchange(keepalive)).then(() => { trouble = ""; retry = 0; return true; }, (err) => {
    if (err.status === 401 || err.code === "other_account") trouble = "";
    else if (err.status === 426) trouble = "outdated";
    else {
      trouble = err.status === 0 || !navigator.onLine ? "offline" : "error";
      retry = Math.min(retry ? retry * 2 : 5000, 120000);
      schedule(retry);
    }
    return false;
  }).then((ok) => {
    running = null;
    if (busy === "syncing") busy = "";
    changed();
    if (again) { again = false; if (ok && unsynced(readLink())) schedule(300); }
    return ok;
  });
  return running;
}

// Catches up with other devices, at most every little while.
export function refresh() {
  if (Date.now() - lastTry > 15000) syncNow();
}

async function probe() {
  try {
    const r = await api("/api/session");
    off = !r.clientId;
    clientId = r.clientId || "";
    put(CONFIG_KEY, clientId || null);
    if (off) { changed(); return; }
    const l = readLink();
    if (r.schema !== SCHEMA) { trouble = "outdated"; changed(); return; }
    if (l) {
      const live = r.account === l.user.id;
      if (!!l.expired === live) await exclusive(() => { const cur = readLink(); if (cur?.device === l.device) writeLink({ ...cur, expired: !live }); });
      if (live) { await syncNow(); return; }
    }
    changed();
  } catch (err) {
    if (err.status === 404 && err.code === "no_api") { off = true; put(CONFIG_KEY, null); clientId = ""; changed(); return; }
    if (readLink()) syncNow();
    else if (err.status !== 404) setTimeout(probe, 60000);
  }
}

// ---------- signing in and out ----------
// Returns "" or the reason it failed.
export async function signIn(credential) {
  if (busy === "joining") return "busy";
  busy = "joining"; joined = null; changed();
  let why = "";
  try {
    await exclusive(async () => {
      const { user } = await api("/api/auth/google", { credential });
      const l = readLink();
      if (l && l.user.id !== user.id) {
        // this device still holds another account's progress
        await api("/api/auth/logout", {}).catch(() => {});
        throw new Failure(409, "held");
      }
      writeLink(l ? { ...l, user, expired: false } : { user, device: randomId(), seq: 0, epoch: null, base: null, pending: null, at: 0, expired: false });
      if (!readLink()) throw new Failure(0, "storage");
    });
    const before = readLocal(), fresh = !readLink().base;
    trouble = "";
    const ok = await syncNow();
    if (fresh && ok) {
      const after = readLocal();
      before.campaign.gen = after.campaign.gen;
      const found = !sameDoc({ ...before, settings: 0, flags: 0, seen: 0, deeds: 0 }, { ...after, settings: 0, flags: 0, seen: 0, deeds: 0 });
      joined = { brought: hasProgress(before), found };
    }
  } catch (err) {
    why = err.code || "error";
  }
  busy = "";
  changed();
  return why;
}

// Sends what is left, then clears this device. Without `force` it stops and
// returns false when changes could not be sent.
export async function signOut(force = false) {
  clearTimeout(timer);
  if (running) await running;
  let l = readLink();
  if (!l) return true;
  if (unsynced(l) && !force) {
    if (l.expired || !(await syncNow()) || unsynced(readLink())) return false;
  }
  await exclusive(async () => {
    l = readLink();
    if (!l) return;
    const sent = await api("/api/auth/logout", {}, { ms: 5000 }).then(() => true, () => false);
    const d = readLocal();
    // settings and seen hints stay with the device
    writeLocal(cleanDoc({ settings: d.settings, flags: d.flags.filter((f) => HINTS.includes(f)) }), { keepFresh: false });
    writeLink(null);
    put("td.sync.bye", sent ? null : "1");
  });
  trouble = ""; retry = 0; joined = null;
  clearTimeout(timer);
  H.applied();
  changed();
  return true;
}

// Erases the account from the server and signs this device out. The progress
// stays here as guest progress. Returns "" or the reason it failed.
export async function deleteAccount() {
  clearTimeout(timer);
  if (running) await running;
  try {
    await exclusive(async () => {
      const l = readLink();
      if (!l) return;
      try { await api("/api/account/delete", { account: l.user.id }); } catch (err) {
        if (err.status === 401 || err.code === "other_account") { writeLink({ ...l, expired: true }); throw new Failure(401, "expired"); }
        throw err;
      }
      writeLink(null);
    });
  } catch (err) {
    changed();
    return err.code || "error";
  }
  trouble = ""; retry = 0; joined = null;
  clearTimeout(timer);
  changed();
  return "";
}

// ---------- start ----------
export function startSync(handlers) {
  H = { ...H, ...handlers };
  P.onSaved(() => {
    const l = readLink();
    if (!l || l.expired || off || !unsynced(l)) return;
    if (running) { again = true; return; }
    if (!trouble) { schedule(1200); changed(); }
  });
  addEventListener("online", () => { retry = 0; if (readLink()) syncNow(); else if (!clientId) probe(); });
  addEventListener("offline", () => { const l = readLink(); if (l && !l.expired) { trouble = "offline"; changed(); } });
  document.addEventListener("visibilitychange", () => {
    if (document.visibilityState === "visible") refresh();
    else if (unsynced(readLink()) && !trouble) syncNow({ keepalive: true });
  });
  let elsewhere = 0;
  addEventListener("storage", (ev) => {
    if (ev.key === LINK_KEY) { if (!readLink()) trouble = ""; changed(); }
    else if (ev.key?.startsWith("td.")) { clearTimeout(elsewhere); elsewhere = setTimeout(() => H.applied(), 50); }
  });
  if (get("td.sync.bye")) {
    // finish a sign-out made offline
    put("td.sync.bye", null);
    exclusive(() => (readLink() ? null : api("/api/auth/logout", {}).catch(() => put("td.sync.bye", "1")))).then(probe);
  } else probe();
}
