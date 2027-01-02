// The record that follows an account between devices, and the rules that
// fold two copies of it together. Shared by the browser and the server.
//
// A device remembers the copy it last agreed on with the server (`base`).
// Merging lays what changed on the device since then over the server's copy:
// stars and bests keep the higher value, unlocks are unioned, tallies such as
// renown and battles played add up, and settings take the newer change.
import { STAGES, UPGRADES, ECON } from "./campdefs.js";
import { ROSTER_TOWERS, ROSTER_FOES } from "./roster.js";
import { clean } from "./progress3.js";

// Raise when the shape changes in a way older clients cannot read.
export const SCHEMA = 1;
export const MAP_KEYS = ["greenvale", "ironridge", "frostmere"];
export const ACHIEVEMENTS = ["tower", "hold", "stars", "meteor", "guard", "endless", "book"];
export const HINTS = ["hint", "rangehint"];
// Synced settings and their defaults. A number is a level from 0 to 100.
export const SETTINGS = { shake: true, endless: false, sound: true, music: 60, effects: 80 };
export const isLevel = (k) => typeof SETTINGS[k] === "number";

const FLAGS = [...ACHIEVEMENTS, ...HINTS];
const QUICK = MAP_KEYS.flatMap((m) => [0, 1, 2].map((d) => `${m}.${d}`));
const STAGE_KEYS = STAGES.map((s) => s.key);
const UP_KEYS = UPGRADES.map((u) => u.key);
const TOWER_KEYS = ROSTER_TOWERS.map((t) => t.key);
const FOE_KEYS = ROSTER_FOES.map((f) => f.key);
const TALLIES = ["plays", "wins", "legendTries", "legendWins"];
const CAP = 1e9;

const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const count = (v, cap = CAP) => (Number.isFinite(v) && v > 0 ? Math.min(cap, Math.floor(v)) : 0);
// Known names only, each once, always in the same order.
const names = (v, known) => { const s = new Set(Array.isArray(v) ? v : []); return known.filter((k) => s.has(k)); };
const stars = (v, known) => { const o = {}; for (const k of known) { const n = count(obj(v)[k], 3); if (n) o[k] = n; } return o; };

function cleanCampaign(raw) {
  const p = clean(obj(raw));
  const stats = {};
  for (const k of Object.keys(p.stats)) stats[k] = count(p.stats[k]);
  return {
    gen: count(p.gen), stars: stars(p.stars, STAGE_KEYS),
    heroic: names(p.heroic, STAGE_KEYS), iron: names(p.iron, STAGE_KEYS),
    earned: count(p.earned), spent: count(p.spent),
    owned: names(p.owned, UP_KEYS), met: names(p.met, FOE_KEYS), stats,
  };
}

// Accepts anything and returns a sound record in canonical form.
export function cleanDoc(raw) {
  const d = obj(raw), run = obj(d.run), quick = obj(d.quick), seen = obj(d.seen), set = obj(d.settings);
  const settings = {};
  for (const k of Object.keys(SETTINGS)) {
    const s = obj(set[k]);
    if (isLevel(k) ? Number.isFinite(s.on) : typeof s.on === "boolean") settings[k] = { on: isLevel(k) ? count(Math.round(s.on), 100) : s.on, at: count(s.at, 8.64e15) };
  }
  return {
    v: SCHEMA,
    campaign: cleanCampaign(d.campaign),
    run: { wave: count(run.wave), score: count(run.score), runs: count(run.runs) },
    quick: { stars: stars(quick.stars, QUICK), wins: count(quick.wins) },
    flags: names(d.flags, FLAGS),
    seen: { towers: names(seen.towers, TOWER_KEYS), foes: names(seen.foes, FOE_KEYS) },
    settings,
  };
}

export const sameDoc = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// Whether a record holds anything a player would miss.
export function hasProgress(d) {
  const c = d.campaign;
  return !!(c.stats.plays || c.earned || Object.keys(c.stars).length || c.owned.length || d.run.runs || d.quick.wins || Object.keys(d.quick.stars).length);
}

const sum = (remote, base, local) => Math.min(CAP, remote + Math.max(0, local - base));
const best = (a, b, known) => stars(Object.fromEntries(known.map((k) => [k, Math.max(a[k] || 0, b[k] || 0)])), known);
const both = (a, b, known) => names([...a, ...b], known);

// Renown paid once, for first clears, new stars and challenges.
export function oneTimeRenown(c) {
  let n = 0;
  for (const s of STAGES) {
    const got = c.stars[s.key] || 0;
    if (got) n += s.pay[0][1] + got * ECON.star;
    if (c.heroic.includes(s.key)) n += s.pay[1][1];
    if (c.iron.includes(s.key)) n += s.pay[2][1];
  }
  return n;
}

function mergeCampaign(R, B, L) {
  if (L.gen > R.gen) return L;
  if (L.gen < R.gen) return R;
  // both sides reset on their own: each starts over from nothing
  if (B.gen !== L.gen) B = cleanCampaign({ gen: L.gen });
  const out = {
    gen: R.gen, stars: best(R.stars, L.stars, STAGE_KEYS),
    heroic: both(R.heroic, L.heroic, STAGE_KEYS), iron: both(R.iron, L.iron, STAGE_KEYS),
    earned: 0, spent: 0, owned: both(R.owned, L.owned, UP_KEYS), met: both(R.met, L.met, FOE_KEYS), stats: {},
  };
  // a first clear or a purchase made on both sides counts once
  const paidTwice = Math.max(0, (oneTimeRenown(L) - oneTimeRenown(B)) - (oneTimeRenown(out) - oneTimeRenown(R)));
  let boughtTwice = 0;
  for (const u of UPGRADES) if (L.owned.includes(u.key) && !B.owned.includes(u.key) && R.owned.includes(u.key)) boughtTwice += u.cost;
  out.earned = Math.min(CAP, R.earned + Math.max(0, L.earned - B.earned - paidTwice));
  out.spent = Math.min(CAP, R.spent + Math.max(0, L.spent - B.spent - boughtTwice));
  // the same renown spent on two devices leaves no debt behind
  out.spent = Math.min(out.spent, Math.max(out.earned, R.spent, L.spent));
  for (const k of Object.keys(R.stats)) out.stats[k] = TALLIES.includes(k) ? sum(R.stats[k], B.stats[k], L.stats[k]) : Math.max(R.stats[k], L.stats[k]);
  return out;
}

const sameSetting = (a, b) => a === b || (!!a && !!b && a.on === b.on && a.at === b.at);

function mergeSettings(R, B, L, joining) {
  const out = {};
  for (const k of Object.keys(SETTINGS)) {
    const r = R[k], b = B[k], l = L[k];
    let pick = r || l;
    if (r && l && !joining && !sameSetting(l, b)) pick = sameSetting(r, b) || l.at > r.at ? l : r;
    if (pick) out[k] = pick;
  }
  return out;
}

// Folds `local` into `remote`. `base` is the copy both grew from. Without a
// base, `local` is guest progress joining an account for the first time: it
// always merges, whatever either side reset before, and the account's
// settings win.
export function merge(remote, base, local) {
  const R = cleanDoc(remote), L = cleanDoc(local), joining = !base;
  const B = cleanDoc(base);
  if (joining) B.campaign.gen = L.campaign.gen = R.campaign.gen;
  return {
    v: SCHEMA,
    campaign: mergeCampaign(R.campaign, B.campaign, L.campaign),
    run: { wave: Math.max(R.run.wave, L.run.wave), score: Math.max(R.run.score, L.run.score), runs: sum(R.run.runs, B.run.runs, L.run.runs) },
    quick: { stars: best(R.quick.stars, L.quick.stars, QUICK), wins: sum(R.quick.wins, B.quick.wins, L.quick.wins) },
    flags: both(R.flags, L.flags, FLAGS),
    seen: { towers: both(R.seen.towers, L.seen.towers, TOWER_KEYS), foes: both(R.seen.foes, L.seen.foes, FOE_KEYS) },
    settings: mergeSettings(R.settings, B.settings, L.settings, joining),
  };
}
