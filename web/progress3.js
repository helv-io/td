// Campaign progress: stars, challenges, renown and armory upgrades. Kept in
// localStorage under stable keys. Everything here only grows (stars take the
// higher value, lists are unioned, renown is earned minus spent), so two
// copies can be merged (merge3.js). A reset raises `gen`, and the higher
// `gen` wins.
import { START_TOWERS, STAGES, UPGRADES, TIERS, ECON } from "./campdefs.js";
import { ROSTER_TOWERS, ROSTER_FOES } from "./roster.js";

export const SAVE_KEY = "td.campaign.v1";
export const STORY = 0, HEROIC = 1, IRON = 2, LEGENDARY = 3;
export const MAX_STARS = STAGES.length * 5;
const TRIAL_KEYS = [null, "heroic", "iron"];

const blank = (gen = 0) => ({
  v: 1, gen, at: 0,
  stars: {}, heroic: [], iron: [],
  earned: 0, spent: 0, owned: [],
  met: [], fresh: [],
  stats: { plays: 0, wins: 0, legendTries: 0, legendWins: 0, legendBest: 0 },
});

const count = (v) => (Number.isFinite(v) && v > 0 ? Math.floor(v) : 0);
const list = (v, ok) => (Array.isArray(v) ? [...new Set(v.filter((k) => typeof k === "string" && ok(k)))] : []);
const stageKeys = new Set(STAGES.map((s) => s.key));
const upKeys = new Set(UPGRADES.map((u) => u.key));
const foeKeys = new Set(ROSTER_FOES.map((f) => f.key));

// Accepts whatever storage held and returns a sound record.
export function clean(raw) {
  const p = blank(count(raw?.gen));
  if (!raw || typeof raw !== "object") return p;
  p.at = count(raw.at);
  for (const k of stageKeys) { const n = Math.min(3, count(raw.stars?.[k])); if (n) p.stars[k] = n; }
  p.heroic = list(raw.heroic, (k) => stageKeys.has(k));
  p.iron = list(raw.iron, (k) => stageKeys.has(k));
  p.earned = count(raw.earned);
  p.spent = count(raw.spent);
  p.owned = list(raw.owned, (k) => upKeys.has(k));
  p.met = list(raw.met, (k) => foeKeys.has(k));
  p.fresh = list(raw.fresh, (k) => k.length < 40);
  for (const k of Object.keys(p.stats)) p.stats[k] = count(raw.stats?.[k]);
  return p;
}

export function loadProgress() {
  try { return clean(JSON.parse(localStorage.getItem(SAVE_KEY))); } catch { return blank(); }
}
let saved = () => {};
// Called after every write to local progress, so that it can be synced.
export const onSaved = (fn) => { saved = fn; };
export const noteSaved = () => saved();
export function saveProgress(p) {
  p.at = Date.now();
  try { localStorage.setItem(SAVE_KEY, JSON.stringify(p)); } catch { /* storage is full or blocked */ }
  saved();
  return p;
}
export const resetProgress = (p) => saveProgress(blank(p.gen + 1));

// ---------- reading ----------
export const starsOf = (p, i) => p.stars[STAGES[i].key] || 0;
export const trialDone = (p, i, v) => (v === STORY ? starsOf(p, i) > 0 : p[TRIAL_KEYS[v]].includes(STAGES[i].key));
export function cleared(p) {
  let n = 0;
  while (n < STAGES.length && starsOf(p, n) > 0) n++;
  return n;
}
export const totalStars = (p) => Object.values(p.stars).reduce((a, b) => a + b, 0) + p.heroic.length + p.iron.length;
export const renown = (p) => Math.max(0, p.earned - p.spent);
export const legendOpen = (p) => cleared(p) >= STAGES.length;

export function towersOwned(p) {
  const out = new Set(START_TOWERS);
  for (let i = 0; i < cleared(p); i++) if (STAGES[i].unlock >= 0) out.add(STAGES[i].unlock);
  return out;
}
export const unlockStage = (kind) => STAGES.findIndex((s) => s.unlock === kind);
export const owns = (p, u) => p.owned.includes(UPGRADES[u].key);
export const specIndex = (kind, branch) => kind * 2 + branch - 1;
export const tierOpen = (p, t) => totalStars(p) >= TIERS[t].stars;

// "owned" | "buy" | "poor" | "tier" | "tower"
export function upState(p, u) {
  const d = UPGRADES[u];
  if (owns(p, u)) return "owned";
  if (d.tower >= 0 && !towersOwned(p).has(d.tower)) return "tower";
  if (!tierOpen(p, d.tier)) return "tier";
  return renown(p) >= d.cost ? "buy" : "poor";
}
export const affordable = (p) => UPGRADES.filter((_, u) => upState(p, u) === "buy").length;

// The two words the simulation takes for the upgrades owned.
export function kitWords(p) {
  let lo = 0, hi = 0;
  UPGRADES.forEach((_, u) => {
    if (!owns(p, u)) return;
    if (u < 30) lo |= 1 << u; else hi |= 1 << (u - 30);
  });
  return [lo, hi];
}
export const hasPerk = (q, u) => !!q && (u < 30 ? !!(q.lo & (1 << u)) : !!(q.hi & (1 << (u - 30))));
export const perkIndex = Object.fromEntries(UPGRADES.map((u, i) => [u.key, i]));

// Renown a victory would pay right now.
export function bounty(p, i, v) {
  const [win, first] = STAGES[i].pay[v];
  const more = v === STORY ? (3 - starsOf(p, i)) * ECON.star : 0;
  return win + (trialDone(p, i, v) ? 0 : first) + more;
}

// ---------- writing ----------
const mark = (p, id) => { if (!p.fresh.includes(id)) p.fresh.push(id); };
export const towerId = (k) => `t:${ROSTER_TOWERS[k].key}`;
export const foeId = (k) => `f:${ROSTER_FOES[k].key}`;
export const specId = (u) => `s:${UPGRADES[u].key}`;

export function buy(p, u) {
  if (upState(p, u) !== "buy") return false;
  p.spent += UPGRADES[u].cost;
  p.owned.push(UPGRADES[u].key);
  if (UPGRADES[u].branch) mark(p, specId(u));
  saveProgress(p);
  return true;
}

// Returns true the first time a monster is met in the campaign.
export function meet(p, kind) {
  const key = ROSTER_FOES[kind]?.key;
  if (!key || p.met.includes(key)) return false;
  p.met.push(key);
  mark(p, foeId(kind));
  saveProgress(p);
  return true;
}
export function seenEntry(p, id) {
  const i = p.fresh.indexOf(id);
  if (i < 0) return;
  p.fresh.splice(i, 1);
  saveProgress(p);
}

// Banks one battle. `q` is the quest block of the last HUD snapshot.
export function settle(p, q, won) {
  const before = totalStars(p);
  const out = { stage: q.stage, variant: q.variant, won, waves: q.cleared, stars: 0, gained: 0, pay: q.renown, bonus: 0, first: false, unlocks: [] };
  p.stats.plays++;
  if (won) p.stats.wins++;
  if (q.variant === LEGENDARY) {
    p.stats.legendTries++;
    out.best = q.cleared > p.stats.legendBest && p.stats.legendTries > 1;
    p.stats.legendBest = Math.max(p.stats.legendBest, q.cleared);
    if (won) { out.first = p.stats.legendWins === 0; p.stats.legendWins++; }
  } else if (won) {
    const s = STAGES[q.stage];
    out.first = !trialDone(p, q.stage, q.variant);
    if (out.first) out.bonus += s.pay[q.variant][1];
    if (q.variant === STORY) {
      out.stars = Math.max(1, q.stars);
      out.gained = Math.max(0, out.stars - starsOf(p, q.stage));
      out.bonus += out.gained * ECON.star;
      if (out.gained) p.stars[s.key] = out.stars;
      if (out.first) {
        if (s.unlock >= 0) { out.unlocks.push({ type: "tower", kind: s.unlock }); mark(p, towerId(s.unlock)); }
        if (q.stage === STAGES.length - 1) out.unlocks.push({ type: "legend" });
      }
    } else if (out.first) {
      out.gained = 1;
      p[TRIAL_KEYS[q.variant]].push(s.key);
    }
  }
  p.earned += out.pay + out.bonus;
  const after = totalStars(p);
  TIERS.forEach((t, i) => { if (before < t.stars && after >= t.stars) out.unlocks.push({ type: "tier", tier: i }); });
  saveProgress(p);
  return out;
}
