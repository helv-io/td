// Plays music, sound effects and ambience through Web Audio. Which sounds
// belong where is decided in sound3.js.
import { CUES, resolveCue } from "./sound3.js";

const FX = "/assets/audio/fx/", MUSIC = "/assets/audio/music/music.json";
const MAX_VOICES = 28;
const KEPT = matchMedia("(pointer: coarse)").matches ? 2 : 3;
// Loudness of each bus with its slider at the top.
const MUSIC_TOP = 0.75, SFX_TOP = 1.3;
// How far the loop steps back under a stinger and under a big moment.
const UNDER_STING = 0.25, UNDER_HIT = 0.6;

let ctx = null, master, sfxBus, musicBus, sceneBus, duckBus, ambBus;
const vol = { on: true, music: 0.6, effects: 0.8 };
let ext = "";
const log = [];
const note = (what) => { log.push(what); if (log.length > 400) log.shift(); };

export function audioExt() {
  if (ext) return ext;
  const ogg = document.createElement("audio").canPlayType('audio/ogg; codecs="opus"');
  const apple = /iP(hone|ad|od)|Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1;
  const safari = /^((?!chrome|android|crios|fxios).)*safari/i.test(navigator.userAgent);
  return (ext = !ogg || apple || safari ? "m4a" : "ogg");
}

// Sliders feel even when gain follows their square.
const curve = (v) => v * v;
const ramp = (param, v, t = 0.08) => { param.cancelScheduledValues(ctx.currentTime); param.setTargetAtTime(v, ctx.currentTime, t); };

// ---------- loading ----------
const fetched = new Map();
function bytes(url) {
  if (!fetched.has(url)) {
    const p = fetch(url).then((r) => {
      // a missing file may come back as the page itself
      if (!r.ok || (r.headers.get("content-type") || "").includes("text/html")) throw new Error(url);
      return r.arrayBuffer();
    });
    p.catch(() => fetched.delete(url));
    fetched.set(url, p);
  }
  return fetched.get(url);
}
const json = (url) => fetch(url).then((r) => { if (!r.ok) throw new Error(url); return r.json(); });
// Before the first tap an offline context decodes, so sound is ready for it.
let early = null;
function decode(data) {
  const OC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
  const c = ctx || (early ||= new OC(1, 1, 48000));
  return new Promise((ok, no) => { const p = c.decodeAudioData(data.slice(0), ok, no); p?.catch?.(no); });
}

// Decodes `base` in the format this browser prefers, or in the other one.
async function load(base, v = "") {
  const first = audioExt();
  for (const e of [first, first === "ogg" ? "m4a" : "ogg"]) {
    const url = `${base}.${e}${v ? `?v=${v}` : ""}`;
    try { const buf = await decode(await bytes(url)); fetched.delete(url); return buf; } catch { fetched.delete(url); }
  }
  throw new Error(`cannot load ${base}`);
}

let bankInfo = null, musicInfo = null;
const getBank = () => (bankInfo ||= json(`${FX}sfx.json`).catch((e) => { bankInfo = null; throw e; }));
const getMusic = () => (musicInfo ||= json(MUSIC).catch((e) => { musicInfo = null; throw e; }));

// Prepares what the first tap will need, so that it sounds at once.
export function warmAudio() {
  if (!vol.on) return;
  if (vol.effects) loadBank();
  getMusic().then((m) => { const s = resolveCue(want || "menu", m); if (s) bytes(trackUrl(s)); }).catch(() => {});
}
const trackUrl = (s) => `${s.url}.${audioExt()}${s.v ? `?v=${s.v}` : ""}`;

// ---------- start ----------
function build() {
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return false;
  ctx = new AC({ latencyHint: "interactive" });
  const limit = ctx.createDynamicsCompressor();
  limit.threshold.value = -8; limit.knee.value = 6; limit.ratio.value = 8; limit.attack.value = 0.004; limit.release.value = 0.2;
  const gain = (to) => { const g = ctx.createGain(); g.connect(to); return g; };
  limit.connect(ctx.destination);
  master = gain(limit); sfxBus = gain(master); ambBus = gain(sfxBus); musicBus = gain(master); sceneBus = gain(musicBus); duckBus = gain(sceneBus);
  sceneBus.gain.value = scale;
  applyVolume(true);
  ctx.onstatechange = () => { if (ctx.state === "running") settle(); };
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) ctx.suspend().catch(() => {});
    else if (vol.on) ctx.resume().catch(() => {});
  });
  return true;
}

// Call from every tap or key press until sound runs. Browsers only let audio
// start inside a gesture, and may stop it again after a call or a lock.
export function unlockAudio() {
  try {
    if (!ctx && !build()) return;
    if (ctx.state !== "running" && !document.hidden) ctx.resume().then(settle, () => {});
    else settle();
  } catch { /* no audio on this device */ }
}
export const audioRunning = () => ctx?.state === "running";

function settle() {
  if (!ctx || !vol.on) return;
  loadBank();
  flush();
  if (want) startMusic();
  if (ambWant) startAmbience();
}

export function setVolume({ on = vol.on, music = vol.music, effects = vol.effects }) {
  const woke = on && !vol.on;
  Object.assign(vol, { on, music, effects });
  if (!ctx) return;
  applyVolume();
  if (woke) { if (ctx.state !== "running") ctx.resume().catch(() => {}); settle(); }
  else if (on) { if (want && !now) startMusic(); if (ambWant && !amb) startAmbience(); }
}
function applyVolume(now = false) {
  const set = (g, v) => (now ? (g.gain.value = v) : ramp(g.gain, v, 0.04));
  set(master, vol.on ? 1 : 0);
  set(musicBus, curve(vol.music) * MUSIC_TOP);
  set(sfxBus, curve(vol.effects) * SFX_TOP);
}

// ---------- sound effects ----------
let bank = null, bankLoad = null, waiting = [];
const voices = [], last = new Map(), recent = new Map();

// Where the sync click landed tells how far this decoder shifted the clips.
function shiftOf(buf, sync) {
  const d = buf.getChannelData(0), n = Math.min(d.length, Math.floor(buf.sampleRate * (sync + 0.15)));
  let at = -1, top = 0;
  for (let i = 0; i < n; i++) { const a = Math.abs(d[i]); if (a > top) { top = a; at = i; } }
  return top > 0.05 ? at / buf.sampleRate - sync : 0;
}
function loadBank() {
  if (bank || bankLoad) return bankLoad;
  bankLoad = getBank().then(async (info) => {
    const buf = await load(`${FX}sfx`, info.v);
    bank = { info, buf, shift: shiftOf(buf, info.sync ?? 0.1) };
    flush();
  }).catch(() => {
    if (!ctx) { bankLoad = null; return; }
    waiting = []; setTimeout(() => { bankLoad = null; }, 10000);
  });
  return bankLoad;
}

function flush() {
  if (!bank || ctx.state !== "running") return;
  const t = performance.now(), w = waiting;
  waiting = [];
  for (const { name, o, at } of w) if (t - at < 1000) sfx(name, o);
}

// Plays one effect. o: { vol, pan, rate, delay }.
export function sfx(name, o = {}) {
  if (!vol.on || !vol.effects || !ctx) return false;
  if (!bank || ctx.state !== "running") {
    // the tap that wakes the audio is heard too
    if (waiting.length < 4 && !document.hidden) waiting.push({ name, o, at: performance.now() });
    return false;
  }
  const c = bank.info.cues[name];
  if (!c) { note(`missing:${name}`); return false; }
  const t = ctx.currentTime + (o.delay || 0), prio = c.prio ?? 1;
  for (let i = voices.length - 1; i >= 0; i--) if (voices[i].end <= ctx.currentTime) voices.splice(i, 1);
  const prev = last.get(name);
  if (prev && Math.abs(t - prev.t) < (c.gap ?? 0.04)) return false;
  const same = voices.filter((v) => v.name === name);
  if (same.length >= (c.max || 3)) {
    if (prio < 2) return false;
    stopVoice(same[0]);
  }
  if (voices.length >= MAX_VOICES) {
    const low = voices.reduce((a, b) => (b.prio < a.prio ? b : a));
    if (low.prio > prio || (low.prio === prio && prio < 2)) return false;
    stopVoice(low);
  }
  // never the same take twice running
  let i = Math.floor(Math.random() * c.clips.length);
  if (c.clips.length > 1 && prev && i === prev.i) i = (i + 1) % c.clips.length;
  last.set(name, { t, i });
  const [start, dur] = c.clips[i];
  const jitter = c.pitch || 0;
  const rate = (o.rate || 1) * (1 + (Math.random() * 2 - 1) * jitter);
  // a crowd of the same sound, or of many, is turned down a little
  const crowd = prio < 2 ? 1 / Math.sqrt(1 + same.length * 0.6 + Math.max(0, voices.length - 8) * 0.08) : 1;
  const src = ctx.createBufferSource(), g = ctx.createGain();
  src.buffer = bank.buf; src.playbackRate.value = rate;
  g.gain.value = Math.max(0, (c.gain ?? 0.5) * (o.vol ?? 1) * crowd * (jitter ? 0.92 + Math.random() * 0.16 : 1));
  src.connect(g);
  let out = g;
  if (o.pan && ctx.createStereoPanner) { const p = ctx.createStereoPanner(); p.pan.value = Math.max(-1, Math.min(1, o.pan)); g.connect(p); out = p; }
  out.connect(sfxBus);
  src.start(t, Math.max(0, start + bank.shift), dur);
  const v = { name, prio, src, g, end: t + dur / rate };
  src.onended = () => { out.disconnect(); };
  voices.push(v);
  recent.set(name, (recent.get(name) || 0) + 1);
  note(name);
  if (prio >= 3) duck(UNDER_HIT, Math.min(dur, 2.2));
  return true;
}
function stopVoice(v) {
  voices.splice(voices.indexOf(v), 1);
  ramp(v.g.gain, 0, 0.015);
  try { v.src.stop(ctx.currentTime + 0.08); } catch { /* already over */ }
}

// ---------- ambience ----------
let amb = null, ambWant = "", ambBank = null, ambLevel = 1;
export function ambience(name, level = 1) {
  if (level !== ambLevel) { ambLevel = level; if (ctx) ramp(ambBus.gain, level, 0.5); }
  if (name === ambWant) return;
  ambWant = name || "";
  if (amb) { fadeOut(amb, 1.5); amb = null; }
  if (ambWant && ctx) startAmbience();
}
async function startAmbience() {
  if (!vol.on || !vol.effects || amb) return;
  const name = ambWant;
  try {
    ambBank ||= getBank().then(async (info) => { const buf = await load(`${FX}amb`, info.v); return { info, buf, shift: shiftOf(buf, info.sync ?? 0.1) }; });
    const b = await ambBank.catch((e) => { ambBank = null; throw e; });
    const l = b.info.loops?.[name];
    if (!l || name !== ambWant || amb) return;
    const src = ctx.createBufferSource(), g = ctx.createGain(), s = l.clip[0] + b.shift;
    src.buffer = b.buf; src.loop = true; src.loopStart = s; src.loopEnd = s + l.clip[1];
    g.gain.value = 0; src.connect(g); g.connect(ambBus);
    ambBus.gain.value = ambLevel;
    src.start(0, s + Math.random() * l.clip[1] * 0.9);
    g.gain.linearRampToValueAtTime(l.gain ?? 0.2, ctx.currentTime + 2);
    amb = { name, src, g };
  } catch { /* the land stays quiet */ }
}

// ---------- music ----------
let ending = false, want = "", now = null, loading = "", scale = 1, sting = null, stingTurn = 0, hitUntil = 0;
const tracks = new Map(); // decoded loops, newest last
const places = new Map(); // where each loop was left

function track(s) {
  let p = tracks.get(s.key);
  if (p) tracks.delete(s.key);
  else { p = load(s.url, s.v); p.catch(() => { if (tracks.get(s.key) === p) tracks.delete(s.key); }); }
  tracks.set(s.key, p);
  // two minutes of decoded music take some 45 MB, so few are kept
  const loops = [...tracks.keys()].filter((k) => !CUES[k].once);
  while (loops.length > KEPT) { const k = loops.find((k) => k !== now?.key && k !== s.key); loops.splice(loops.indexOf(k), 1); tracks.delete(k); }
  return p;
}

// Moves a gain along an equal power curve, so that two loops crossing keep
// their loudness between them.
function glide(param, to, secs) {
  const t = ctx.currentTime, from = param.value, steps = 12;
  param.cancelScheduledValues(t);
  param.setValueAtTime(from, t);
  for (let i = 1; i <= steps; i++) {
    const u = i / steps, k = Math.sin((u * Math.PI) / 2) ** 2;
    param.linearRampToValueAtTime(Math.sqrt(Math.max(0, from * from + (to * to - from * from) * k)), t + u * secs);
  }
}
function fadeOut(n, secs) {
  glide(n.g.gain, 0, secs);
  try { n.src.stop(ctx.currentTime + secs + 0.05); } catch { /* already over */ }
  n.src.onended = () => n.g.disconnect();
}
function leaveMusic(secs) {
  if (!now) return;
  places.set(now.key, (now.from + ctx.currentTime - now.at) % now.len);
  fadeOut(now, secs);
  now = null;
}

// Asks for a looping cue, or "" for silence. `level` lowers it, as in a menu
// over a battle.
export function music(name, level = 1) {
  name = name || "";
  if (level !== scale) { scale = level; if (ctx) ramp(sceneBus.gain, scale, 0.25); }
  if (name === want) return;
  want = name;
  note(`music:${name}`);
  // moving on lets a closing stinger ring out briefly
  if (name && ending) endSting(1.2);
  if (!ctx) return;
  if (!name) { leaveMusic(1.0); return; }
  startMusic();
}

async function startMusic() {
  if (!vol.on || !vol.music || !want) return;
  const name = want;
  let s;
  try { s = resolveCue(name, await getMusic()); } catch { return; }
  if (!s || s.once || name !== want || now?.key === s.key || loading === s.key) return;
  loading = s.key;
  let buf;
  try { buf = await track(s); } catch { if (loading === s.key) loading = ""; return; }
  if (loading === s.key) loading = "";
  if (want !== name || now?.key === s.key) return;
  const fade = name === "boss" ? 0.8 : 1.6;
  leaveMusic(fade);
  const src = ctx.createBufferSource(), g = ctx.createGain();
  src.buffer = buf; src.loop = true;
  // decoders may pad the end; the manifest knows the true length
  const len = s.len && Math.abs(buf.duration - s.len) < 0.2 ? Math.min(buf.duration, s.len) : buf.duration;
  src.loopStart = 0; src.loopEnd = len;
  const from = name === "boss" ? 0 : (places.get(s.key) || 0) % len;
  g.gain.value = 0; src.connect(g); g.connect(duckBus);
  src.start(0, from);
  glide(g.gain, s.gain, fade);
  now = { cue: name, key: s.key, src, g, from, at: ctx.currentTime, len };
  note(`playing:${s.key}`);
}

// Fetches cues likely to be needed soon. Stingers are decoded ahead so they
// land on time.
export async function prepareMusic(...names) {
  if (!ctx || !vol.on || !vol.music) return;
  try {
    const m = await getMusic();
    for (const n of names) {
      const s = resolveCue(n, m);
      if (!s) continue;
      if (s.once) track(s).catch(() => {}); else if (!tracks.has(s.key)) bytes(trackUrl(s)).catch(() => {});
    }
  } catch { /* later */ }
}

function duck(level, secs) {
  const t = ctx.currentTime;
  if (sting) return;
  hitUntil = Math.max(hitUntil, t + secs);
  duckBus.gain.cancelScheduledValues(t);
  duckBus.gain.setTargetAtTime(level, t, 0.08);
  duckBus.gain.setTargetAtTime(1, hitUntil, 0.5);
}
function unduck() { if (ctx) { hitUntil = 0; ramp(duckBus.gain, 1, 0.6); } }

// Plays a stinger over the lowered loop. One that ends a battle gives way
// when the player moves on to another scene.
export async function stinger(name) {
  note(`sting:${name}`);
  if (!ctx || !vol.on) return;
  endSting(0.3);
  ending = name !== "unlock";
  const turn = ++stingTurn, asked = performance.now();
  // with the music off, or out of reach, an effect stands in
  const standIn = () => { const fx = CUES[name]?.sfx; ending = false; if (fx && sfx(fx)) duck(UNDER_STING, 2.5); };
  let s = null, buf = null;
  if (vol.music) {
    try { s = resolveCue(name, await getMusic()); if (s) buf = await track(s); } catch { /* stand in */ }
  }
  if (turn !== stingTurn) return;
  if (!buf) { standIn(); return; }
  if (performance.now() - asked > 4000) { ending = false; return; }
  const t = ctx.currentTime, len = Math.min(buf.duration, s.to || buf.duration) - s.from;
  const src = ctx.createBufferSource(), g = ctx.createGain();
  src.buffer = buf;
  src.connect(g); g.connect(musicBus);
  g.gain.setValueAtTime(s.from ? 0 : s.gain, t);
  if (s.from) g.gain.linearRampToValueAtTime(s.gain, t + 0.25);
  if (s.to) { g.gain.setValueAtTime(s.gain, t + len - 1.2); g.gain.linearRampToValueAtTime(0, t + len); }
  src.start(t, s.from, len);
  const me = (sting = { name, src, g });
  duckBus.gain.cancelScheduledValues(t);
  duckBus.gain.setTargetAtTime(UNDER_STING, t, 0.1);
  // the loop comes back as the stinger dies away
  duckBus.gain.setTargetAtTime(1, t + Math.max(0, len - 1.2), 0.6);
  src.onended = () => { g.disconnect(); if (sting === me) { sting = null; ending = false; unduck(); } };
  note(`playing:${s.key}`);
}
export function endSting(secs = 1.5) {
  stingTurn++; ending = false;
  if (!sting) return;
  const s = sting; sting = null;
  fadeOut(s, secs);
  unduck();
}

// Every file this browser would play, for keeping offline.
export async function audioFiles() {
  const m = await getMusic(), e = audioExt(), out = [];
  const b = await getBank().catch(() => null);
  if (b) for (const f of ["sfx", "amb"]) out.push(`${FX}${f}.${e}${b.v ? `?v=${b.v}` : ""}`);
  for (const n of Object.keys(CUES)) { const s = resolveCue(n, m); if (s) out.push(trackUrl(s)); }
  return out;
}

// What is sounding, for scripted checks.
export const audioDebug = () => ({
  state: ctx?.state || "none", ext: audioExt(), bank: !!bank, want, cue: now?.cue || "", track: now?.key || "",
  loop: now ? { on: now.src.loop, len: now.len, at: (now.from + ctx.currentTime - now.at) % now.len, gain: now.g.gain.value } : null,
  sting: sting?.name || "", amb: amb?.name || "", voices: voices.length, kept: [...tracks.keys()],
  gain: ctx ? { master: master.gain.value, music: musicBus.gain.value, effects: sfxBus.gain.value, duck: duckBus.gain.value, scene: sceneBus.gain.value } : null,
  counts: Object.fromEntries(recent), log: [...log],
});
