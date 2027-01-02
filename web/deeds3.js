// Achievements: what each one asks for and whether a player has earned it.
// Pure data and rules, shared by the browser, the sync server and the tests.
//
// Most achievements read a count from the saved record: campaign progress,
// Run and Quick Play records, or the tallies kept by deedtrack3.js. The rest
// are feats judged on the summary of one battle.
import { STAGES, UPGRADES, LEGEND } from "./campdefs.js";
import { ROSTER_TOWERS, ROSTER_FOES, BOONS, WEATHER, AFFIXES } from "./roster.js";
import * as P from "./progress3.js";

export const RARITIES = ["Common", "Rare", "Epic", "Legendary"];
const [C, R, E, L] = [0, 1, 2, 3];
export const TIER_NAMES = { 2: ["Silver", "Gold"], 3: ["Bronze", "Silver", "Gold"] };
export const MAPS = ["greenvale", "ironridge", "frostmere"];

// Icons: "c/x" campaign icon, "b/x" boon, "u/x" interface icon, "w/x" weather,
// "t/x" tower, "a/x" a sprite of the atlas.
export function iconUrl(icon) {
  const [k, n] = icon.split("/");
  return { c: `/ui/v3/camp/${n}.webp`, b: `/ui/v3/boons/${n}.webp`, u: `/ui/v3/icon-${n}.webp`, w: `/ui/v3/weather-${n}.webp`, t: `/assets/v3/icons/${n}.webp` }[k] || "";
}
export const iconSprite = (icon) => (icon.startsWith("a/") ? icon.slice(2) : "");

const STORY_NOTE = "Named stages mean their Story battle. Battle time counts from the first wave at 1x speed.";
export const CATEGORIES = [
  { key: "campaign", name: "Campaign", icon: "c/map" },
  { key: "run", name: "Run/Endless", icon: "b/hourglass" },
  { key: "legend", name: "Legendary", icon: "c/crown" },
  { key: "towers", name: "Towers", icon: "t/archer" },
  { key: "monsters", name: "Monsters", icon: "c/boss" },
  { key: "abilities", name: "Abilities", icon: "u/meteor" },
  { key: "economy", name: "Economy", icon: "u/coin" },
  { key: "skill", name: "Skill/Challenge", icon: "c/heroic", note: STORY_NOTE },
  { key: "collection", name: "Collection", icon: "c/armory" },
  { key: "secret", name: "Secret", icon: "c/key", hidden: true, note: "Named stages mean their Story battle." },
];

// ---------- what is kept ----------
const index = (list) => Object.fromEntries(list.map((x, i) => [x?.key, i]));
export const T = index(ROSTER_TOWERS), F = index(ROSTER_FOES), S = index(STAGES);
const HUNTED = ["goblin", "knight", "dragon", "ram", "troll"];
// Tallies add up across battles and devices.
export const TALLIES = [
  "kills", ...HUNTED.map((k) => `k_${k}`), "flyers", "elites", "champs", "bones",
  "archer", "ballista", "melee", "fire", "poison",
  "meteors", "breaks", "guards", "mended",
  "gold", "early", "tithe", "caravans", "chests", "flawless",
];
// Bests keep the highest value.
export const BESTS = ["wave", "hard", "deep", "score", "streak", "relics", "legend"];
export const SPECS = UPGRADES.filter((u) => u.branch).map((u) => u.key);
export const RELICS = BOONS.filter((b) => b.key !== "purse").map((b) => b.key);
export const ELITES = AFFIXES.filter(Boolean).map((a) => a.key);
export const SKIES = WEATHER.slice(1).map((w) => w.key);
// Marks are things done once.
export const SETS = {
  spec: SPECS.map((k) => `spec_${k}`),
  elite: ELITES.map((k) => `elite_${k}`),
  relic: RELICS.map((k) => `relic_${k}`),
  sky: SKIES.map((k) => `sky_${k}`),
  legend: MAPS.map((k) => `legend_${k}`),
};
export const MARKS = Object.values(SETS).flat();

// ---------- reading a record ----------
// `doc` is a record as merge3.js shapes it. `b` adds what one battle met.
export function context(doc, b = null) {
  const camp = P.clean(doc?.campaign), d = doc?.deeds || {};
  const tally = d.tally || {}, best = d.best || {}, marks = new Set(d.marks || []);
  const quick = doc?.quick?.stars || {};
  const qs = (m, lv) => quick[`${MAPS[m]}.${lv}`] || 0;
  const seenT = new Set(doc?.seen?.towers || []), seenF = new Set([...(doc?.seen?.foes || []), ...camp.met]);
  if (b) {
    ROSTER_TOWERS.forEach((t, i) => { if (b.built[i]) seenT.add(t.key); });
    ROSTER_FOES.forEach((f, i) => { if (b.met[i]) seenF.add(f.key); });
  }
  const owned = UPGRADES.filter((u) => camp.owned.includes(u.key));
  return {
    camp, owned, run: doc?.run || {}, quickWins: doc?.quick?.wins || 0, qs,
    n: (k) => tally[k] || best[k] || 0,
    set: (k) => SETS[k].filter((m) => marks.has(m)).length,
    towers: ROSTER_TOWERS.filter((t) => seenT.has(t.key)).length,
    foes: ROSTER_FOES.filter((f) => seenF.has(f.key)).length,
    got: d.got || {},
  };
}
const tally = (k) => (c) => c.n(k);
const cleared = (key) => (c) => (P.starsOf(c.camp, S[key]) > 0 ? 1 : 0);
const anyQuick = (c, f) => MAPS.some((_, m) => [0, 1, 2].some((lv) => f(c.qs(m, lv), lv, m)));
const wins = (c) => c.camp.stats.wins + c.quickWins;
const runWave = (c) => c.run.wave || 0;
const legendWave = (c) => (c.camp.stats.legendWins ? LEGEND.waves : c.camp.stats.legendBest);

// ---------- judging one battle ----------
const story = (b, key) => b.won && b.mode === "quest" && b.variant === P.STORY && b.stage === S[key];
const only = (b, key) => b.builds > 0 && b.built[T[key]] === b.builds;

// ---------- the list ----------
export const DEEDS = [];
let cat = "";
// rule: [count, goal] reads the record; a function judges one battle.
function add(id, rarity, name, text, icon, rule, more = {}) {
  const d = { id, cat, rarity, name, text, icon, ...more };
  if (typeof rule === "function") d.feat = rule;
  else { d.count = typeof rule[0] === "string" ? tally(rule[0]) : rule[0]; d.goal = rule[1] ?? 1; if (typeof rule[0] === "string") d.of = rule[0]; }
  if (cat === "secret") d.hidden = true;
  DEEDS.push(d);
}
// A chain of tiers over one count: [id, rarity, name, goal] each.
function chain(key, icon, count, text, tiers, more = {}) {
  tiers.forEach(([id, rarity, name, goal], i) => add(id, rarity, name, text(num(goal), goal), icon, [count, goal], { ...more, chain: key, tier: i, tiers: tiers.length }));
}
export const num = (n) => String(Math.floor(n)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
const stage = (key, more = {}) => ({ refs: { stage: key, ...more } });

cat = "campaign";
add("hold", C, "First Hold", "Win a battle", "c/shield", [(c) => wins(c) || Object.keys(c.camp.stars).length || (anyQuick(c, (s) => s > 0) ? 1 : 0)]);
add("stars", C, "Three Stars", "Earn three stars in one battle", "c/star", [(c) => (Object.values(c.camp.stars).includes(3) || anyQuick(c, (s) => s >= 3) ? 1 : 0)]);
add("vale", C, "Vale Restored", "Clear Greenvale in the campaign", "c/node-done", [cleared("greenvale")], stage("greenvale"));
add("ridge", R, "Ridge Taken", "Clear Ironridge in the campaign", "c/boss-done", [cleared("ironridge")], stage("ironridge"));
add("mere", E, "Realm Restored", "Clear Frostmere in the campaign", "c/map", [cleared("frostmere")], stage("frostmere"));
chain("stars", "c/star", (c) => P.totalStars(c.camp), (n, g) => (g === P.MAX_STARS ? `Earn all ${n} campaign stars` : `Earn ${n} campaign stars`),
  [["stars_15", C, "Rising Star", 15], ["stars_36", R, "Constellation", 36], ["stars_60", L, "Starlit Realm", P.MAX_STARS]]);
chain("heroic", "c/heroic", (c) => c.camp.heroic.length, (n, g) => (g === 1 ? "Win a Heroic challenge" : `Win all ${n} Heroic challenges`),
  [["heroic_1", C, "Hero's Call", 1], ["heroic_12", E, "True Hero", STAGES.length]]);
chain("iron", "c/iron", (c) => c.camp.iron.length, (n, g) => (g === 1 ? "Win an Iron challenge" : `Win all ${n} Iron challenges`),
  [["iron_1", C, "Iron Will", 1], ["iron_12", E, "Forged in Iron", STAGES.length]]);
add("wins_50", R, "Warlord", "Win 50 battles", "c/laurel", [wins, 50]);

cat = "run";
chain("wave", "b/hourglass", (c) => Math.max(c.n("wave"), runWave(c)), (n) => `Reach wave ${n} in a Run or Endless`,
  [["wave_10", C, "Long Watch", 10], ["endless", R, "Endless", 25], ["wave_35", E, "Unending", 35]]);
chain("score", "c/laurel", (c) => Math.max(c.n("score"), c.run.score || 0), (n) => `Score ${n} points in one Run`,
  [["score_5000", C, "Making a Name", 5000], ["score_15000", E, "Living Myth", 15000]]);
add("runs_10", R, "Wanderer", "Finish 10 Runs", "c/again", [(c) => c.run.runs || 0, 10]);
add("run_hard", E, "Hard Road", "Reach wave 20 in a Run on Hard", "c/heroic", ["hard", 20]);
add("run_deep", E, "Into the Deep", "Reach wave 20 in a Run at Deep depth", "c/node-legend", ["deep", 20]);
add("relics_5", R, "Relic Hoard", "Hold 5 relics in one Run", "b/crystal", ["relics", 5]);
add("run_arsenal", R, "Full Muster", "Unlock all 7 towers in one Run", "b/scroll", (b) => b.mode === "run" && b.unlocked >= ROSTER_TOWERS.length);
add("veteran", R, "Old Guard", "Train a tower to Veteran 3 in a Run", "c/knight", (b) => b.mode === "run" && b.rank >= 3);

cat = "legend";
chain("legend_wave", "c/node-legend", (c) => Math.max(legendWave(c), c.n("legend")), (n) => `Clear ${n} waves in one Legendary battle`,
  [["legend_5", R, "Into the Fire", 5], ["legend_10", E, "Through the Fire", 10]]);
chain("legend_wins", "c/crown", (c) => c.camp.stats.legendWins, (n, g) => (g === 1 ? "Win a Legendary battle" : `Win ${n} Legendary battles`),
  [["legend_win", L, "Legend", 1], ["legend_win5", L, "Immortal", 5]]);
add("legend_maps", L, "Thrice Crowned", "Win Legendary on all three maps", "c/boss-done", [(c) => c.set("legend"), 3]);
add("legend_clean", E, "Unbroken Line", "Clear 10 Legendary waves in a row losing no lives", "c/aegis", (b) => b.mode === "legend" && b.clean >= 10);
add("legend_dragons", E, "Twin Trophies", "Slay 2 Red Dragons in one Legendary battle", "c/bane", (b) => b.mode === "legend" && b.dragons >= 2, { refs: { foe: "dragon" } });

cat = "towers";
add("tower", C, "First Tower", "Build a tower", "t/archer", [(c) => c.towers]);
add("spec", C, "Fork in the Road", "Specialize a tower", "a/archer-3", [(c) => c.set("spec")]);
add("roster", R, "Grand Garrison", "Have all 7 tower types standing at once", "c/armory", (b) => b.kinds >= ROSTER_TOWERS.length);
add("spec_10", R, "Elite Corps", "Have 10 specialized towers at once", "c/recruit", (b) => b.specs >= 10);
add("archer_500", R, "Arrow Storm", "Slay 500 foes with Archer arrows", "b/arrows", ["archer", 500], { refs: { tower: "archer" } });
add("boulder", R, "Rockslide", "Slay 4 foes with one Trebuchet shot", "a/catapult-3", (b) => b.crush >= 4, { refs: { tower: "catapult", spec: "catapult1" } });
add("chain_3", R, "Thunderstruck", "Slay 3 foes with one Storm Spire bolt", "a/mage-4", (b) => b.zap >= 3, { refs: { tower: "mage", spec: "mage2" } });
add("frozen_8", R, "Deep Freeze", "Have 8 foes frozen at once", "a/p-ice", (b) => b.frozen >= 8, { refs: { tower: "mage", spec: "mage1" } });
add("ballista_500", R, "Deadeye", "Slay 500 foes with Ballistas", "c/skewer", ["ballista", 500], { refs: { tower: "ballista" } });
add("melee_100", R, "Hold the Line", "Slay 100 foes with soldiers", "a/barracks-4", ["melee", 100], { refs: { tower: "barracks" } });
add("fire_500", R, "Pyre", "Slay 500 foes with fire", "a/p-burn", ["fire", 500], { refs: { tower: "alchemist" } });
add("poison_100", R, "Slow Poison", "Slay 100 foes with poison", "a/p-poison", ["poison", 100], { refs: { tower: "archer", spec: "archer2" } });
add("banner_4", R, "Rally the Ranks", "Buff 4 towers with one War Banner", "t/banner", (b) => b.aura >= 4, { refs: { tower: "banner" } });

cat = "monsters";
chain("kills", "a/p-skull", "kills", (n) => `Slay ${n} foes`, [["kills_250", C, "Skirmisher", 250], ["kills_2500", R, "Slayer", 2500], ["kills_10000", E, "Scourge", 10000]]);
chain("dragons", "a/dragon", "k_dragon", (n, g) => (g === 1 ? "Slay a Red Dragon" : `Slay ${n} Red Dragons`),
  [["dragon_1", C, "Dragonfall", 1], ["dragon_25", E, "Wyrm Hunter", 25]], { refs: { foe: "dragon" } });
add("goblin_500", C, "Goblin Bane", "Slay 500 Goblins", "a/goblin", ["k_goblin", 500], { refs: { foe: "goblin" } });
add("knight_250", R, "Plate Cracker", "Slay 250 Armored Knights", "a/knight", ["k_knight", 250], { refs: { foe: "knight" } });
add("flyers_400", R, "Grounded", "Slay 400 flying foes", "a/wyvern", ["flyers", 400], { refs: { foe: "wyvern" } });
add("troll_50", R, "Troll Toll", "Slay 50 Trolls", "a/troll", ["k_troll", 50], { refs: { foe: "troll" } });
add("ram_25", R, "Kindling", "Destroy 25 Siege Rams", "a/ram", ["k_ram", 25], { refs: { foe: "ram" } });
add("bones_50", R, "Bone Dust", "Destroy 50 fallen Skeletons before they rise", "a/p-bone", ["bones", 50], { refs: { foe: "skeleton" } });
add("elites_200", R, "Giant Killer", "Slay 200 elites", "c/execute", ["elites", 200]);
add("champs_10", R, "Champion's End", "Slay 10 champions", "c/boss-open", ["champs", 10]);

cat = "abilities";
chain("meteors", "u/meteor", "meteors", (n, g) => (g === 1 ? "Cast Meteor" : `Cast Meteor ${n} times`),
  [["meteor", C, "Skyfall", 1], ["meteor_50", R, "Star Caller", 50], ["meteor_200", E, "Heaven's Wrath", 200]]);
add("meteor_5", C, "Impact", "Slay 5 foes with one Meteor", "c/crater", (b) => b.blast >= 5);
add("meteor_10", E, "Cataclysm", "Slay 10 foes with one Meteor", "c/comets", (b) => b.blast >= 10);
add("meteor_dragon", R, "Falling Star", "Slay a Red Dragon with Meteor", "b/scale", (b) => b.smote > 0, { refs: { foe: "dragon" } });
add("hush", C, "Hush", "Break a Red Dragon's windup with Meteor", "c/snare", (b) => b.hushed > 0, { refs: { foe: "dragon" } });
add("breaks_25", R, "Silencer", "Break 25 windups with Meteor", "c/echo", ["breaks", 25]);
add("guard", C, "Second Wind", "Call Guard", "u/guard", ["guards", 1]);
add("mended_30", R, "Field Medic", "Restore 30 lives with Guard", "u/heart", ["mended", 30]);
add("fireproof", R, "Fireproof", "Block a Red Dragon's fire with Guard", "c/aegis", (b) => b.warded > 0, { refs: { foe: "dragon" } });

cat = "economy";
chain("gold", "u/coin", "gold", (n) => `Earn ${n} gold in battle`, [["gold_10000", C, "Full Purse", 10000], ["gold_100000", R, "Royal Coffers", 100000]]);
add("early_2000", R, "Sound the Horn", "Earn 2,000 gold by calling waves early", "c/herald", ["early", 2000]);
add("hoard", R, "Miser", "Win a battle with 1,000 gold unspent", "b/purse", (b) => b.won && b.gold >= 1000);
add("tithe_1000", R, "Tax Collector", "Collect 1,000 gold in Treasury income", "a/banner-4", ["tithe", 1000], { refs: { tower: "banner", spec: "banner2" } });
add("caravan", C, "Highwayman", "Break open a treasure caravan", "a/caravan", ["caravans", 1]);
add("chests_10", R, "Treasure Hunter", "Open 10 treasure chests", "a/p-chestopen", ["chests", 10]);
add("renown_5000", R, "Renowned", "Earn 5,000 renown", "c/renown", [(c) => c.camp.earned, 5000]);

cat = "skill";
chain("flawless", "b/shield", "flawless", (n, g) => (g === 1 ? "Win a battle without losing a life" : `Win ${n} battles without losing a life`),
  [["flawless_1", C, "Untouched", 1], ["flawless_10", E, "Impregnable", 10]]);
add("streak_15", R, "Iron Gate", "Clear 15 waves in a row without losing a life", "c/bulwark", ["streak", 15]);
add("no_mage", E, "Cold Steel", "Win Frostmere without building a Mage", "t/mage", (b) => story(b, "frostmere") && !b.built[T.mage], stage("frostmere", { without: "mage" }));
add("only_barracks", C, "Foot Soldiers", "Win Wheatfield Road building only Barracks", "t/barracks", (b) => story(b, "wheatfield") && only(b, "barracks"), stage("wheatfield", { tower: "barracks" }));
add("only_mage", R, "Arcane Order", "Win The Millrace building only Mages", "a/mage-2", (b) => story(b, "millrace") && only(b, "mage"), stage("millrace", { tower: "mage" }));
add("few_6", R, "Lean Defense", "Win Greenvale building 6 towers or fewer", "c/node-open", (b) => story(b, "greenvale") && b.builds <= 6, stage("greenvale"));
add("no_upgrades", R, "Bare Timber", "Win Wolfden Wood without upgrading a tower", "b/hammer", (b) => story(b, "wolfden") && !b.upgrades, stage("wolfden"));
add("no_spells", R, "Mortal Means", "Win Greenvale without Meteor or Guard", "c/dove", (b) => story(b, "greenvale") && !b.meteors && !b.guards, stage("greenvale"));
add("fast_wheat", R, "Swift Harvest", "Win Wheatfield Road within 150 seconds", "u/fast", (b) => story(b, "wheatfield") && b.time <= 150, stage("wheatfield", { secs: 150 }));
add("fast_vale", E, "Lightning March", "Win Greenvale within 7 minutes", "a/p-haste", (b) => story(b, "greenvale") && b.time <= 420, stage("greenvale", { secs: 420 }));
add("fast_dragon", E, "Quick Draw", "Slay a Red Dragon within 25 seconds of arrival", "c/mark", (b) => b.swiftest <= 25, { refs: { foe: "dragon", secs: 25 } });
add("hard_win", R, "Trial by Fire", "Win a Quick Play battle on Hard", "c/wildfire", [(c) => (anyQuick(c, (s, lv) => lv === 2 && s > 0) ? 1 : 0)]);

cat = "collection";
chain("armory", "c/armory", (c) => c.owned.length, (n, g) => (g === 1 ? "Buy an Armory upgrade" : g === UPGRADES.length ? `Own all ${n} Armory upgrades` : `Own ${n} Armory upgrades`),
  [["armory_1", C, "Outfitted", 1], ["armory_16", R, "Well Stocked", 16], ["armory_32", L, "Grand Armory", UPGRADES.length]]);
add("command_5", E, "High Command", "Own all 5 command perks", "c/comets", [(c) => c.owned.filter((u) => u.tower < 0).length, UPGRADES.filter((u) => u.tower < 0).length], { refs: { upgrades: UPGRADES.filter((u) => u.tower < 0).map((u) => u.key) } });
add("specs_14", E, "Master Builder", "Build all 14 specializations", "a/ballista-3", [(c) => c.set("spec"), SPECS.length]);
add("book", R, "Field Notes", "Build every tower and meet every monster", "u/book", [(c) => c.towers + c.foes, ROSTER_TOWERS.length + ROSTER_FOES.length]);
add("elites_all", R, "Know Your Foe", "Slay an elite of each of the 6 kinds", "c/lens", [(c) => c.set("elite"), ELITES.length]);
add("relics_all", E, "Curator", "Take each of the 15 relics in Runs", "b/chalice", [(c) => c.set("relic"), RELICS.length]);
add("skies_all", R, "All Weather", "Clear a wave in each of the 4 weathers", "w/rain", [(c) => c.set("sky"), SKIES.length]);
add("quick_all", R, "Tour of Duty", "Win Quick Play on all three maps", "c/dice", [(c) => MAPS.filter((_, m) => [0, 1, 2].some((lv) => c.qs(m, lv) > 0)).length, 3]);

cat = "secret";
add("last_breath", R, "Last Breath", "Win a battle with exactly 1 life left", "u/heart", (b) => b.won && b.lives === 1);
add("wasted", C, "Overkill", "Cast Meteor with no foes on the field", "a/p-alert", (b) => b.wasted > 0);
add("open_gates", C, "Open Gates", "Lose a battle without building a tower", "a/p-broken", (b) => b.lost && b.builds === 0);
add("lone_tower", R, "Lone Tower", "Win Wheatfield Road building a single tower", "a/p-flag", (b) => story(b, "wheatfield") && b.builds === 1, stage("wheatfield"));
add("bankrupt", C, "Empty Pockets", "Spend your gold down to exactly 0", "a/p-coins", (b) => b.broke > 0);
add("regret", C, "Second Thoughts", "Sell 10 towers in one battle", "u/sell", (b) => b.sold >= 10);

export const DEED_IDS = DEEDS.map((d) => d.id);
export const BY_ID = Object.fromEntries(DEEDS.map((d) => [d.id, d]));

// ---------- judging ----------
export const isGot = (got, id) => got[id] !== undefined;
export const progressOf = (d, c) => (d.count ? Math.min(d.goal, Math.max(0, d.count(c) || 0)) : isGot(c.got, d.id) ? 1 : 0);

// Ids newly earned from the record in `c` and, when given, the battle `b`.
export function earned(c, b = null) {
  const out = [];
  for (const d of DEEDS) {
    if (isGot(c.got, d.id)) continue;
    if (d.count ? d.count(c) >= d.goal : b && d.feat(b)) out.push(d.id);
  }
  return out;
}

// { got, of } overall and for each category.
export function completion(got) {
  const out = { got: 0, of: DEEDS.length, cats: Object.fromEntries(CATEGORIES.map((k) => [k.key, { got: 0, of: 0 }])) };
  for (const d of DEEDS) {
    const k = out.cats[d.cat], on = isGot(got, d.id) ? 1 : 0;
    k.of++; k.got += on; out.got += on;
  }
  return out;
}

// The entries of a list: single achievements and whole chains, in order.
// filter: "all" | "got" | "locked".
export function entries(got, catKey = "", filter = "all") {
  const out = [], chains = {};
  for (const d of DEEDS) {
    if (catKey && d.cat !== catKey) continue;
    if (!d.chain) { out.push({ key: d.id, deeds: [d] }); continue; }
    if (!chains[d.chain]) out.push((chains[d.chain] = { key: d.chain, deeds: [], chain: true }));
    chains[d.chain].deeds.push(d);
  }
  for (const e of out) {
    e.done = e.deeds.filter((d) => isGot(got, d.id)).length;
    // the tier in front: the best one earned, or the next to earn
    const next = e.deeds.findIndex((d) => !isGot(got, d.id));
    const last = e.deeds.findLastIndex((d) => isGot(got, d.id));
    e.at = filter === "locked" || last < 0 ? Math.max(0, next) : last;
  }
  return out.filter((e) => (filter === "got" ? e.done > 0 : filter === "locked" ? e.done < e.deeds.length : true));
}

// Folds what a tracker gathered into a deeds record, in place.
export function gather(rec, { tally = {}, best = {}, marks = [] }) {
  for (const k in tally) rec.tally[k] = (rec.tally[k] || 0) + tally[k];
  for (const k in best) if (best[k] > (rec.best[k] || 0)) rec.best[k] = best[k];
  for (const m of marks) if (!rec.marks.includes(m)) rec.marks.push(m);
  return rec;
}

// Unlocks everything earned in `doc` and, when given, the battle `b`.
// Writes into doc.deeds and returns the new ids.
export function award(doc, b = null, at = Date.now()) {
  const ids = earned(context(doc, b), b);
  for (const id of ids) doc.deeds.got[id] = at;
  return ids;
}
