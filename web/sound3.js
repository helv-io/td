// What the game sounds like: which music cue belongs to each screen and
// battle, and which sound effect answers each event on the field. Pure
// choices, with no audio in them. audio3.js plays the result.
import { ROSTER_FOES } from "./roster.js";
import { STAGES } from "./campdefs.js";
import { EV, FOE, ABILITY, CARAVAN } from "./wire3.js";

// ---------- music ----------
// Every cue has its files in assets/audio/music/, installed by
// tools/audio/import_music.py. Loops play until the scene changes. Stingers
// (`once`) play through over a lowered loop, and `sfx` is the effect that
// stands in for one when music cannot be heard.
export const CUES = {
  menu: {},
  realm: {},
  armory: {},
  greenvale: {},
  ironridge: {},
  frostmere: {},
  run: {},
  boss: {},
  legendary: {},
  victory: { once: true },
  defeat: { once: true },
  unlock: { once: true, sfx: "unlock" },
};

// Finds what plays for a cue. `have` is the manifest written by the importer:
// { cues: { name: { len, gain, v, from, to } } }.
export function resolveCue(name, have) {
  const cue = CUES[name], t = have?.cues?.[name];
  if (!cue || !t) return null;
  return { cue: name, key: name, url: `/assets/audio/music/${name}`, once: !!cue.once, len: t.len || 0, gain: t.gain ?? 1, v: t.v || "", from: t.from || 0, to: t.to || 0 };
}

export const REGION_CUES = ["greenvale", "ironridge", "frostmere"];
const LEGENDARY = 3;

// The cue of a battle. `region` is the land it is fought in, 0 to 2.
export function battleCue({ region = 0, run = false, legend = false, boss = false }) {
  // the gauntlet keeps its own theme through its three dragons
  if (legend) return "legendary";
  if (boss) return "boss";
  if (run) return "run";
  return REGION_CUES[region] || REGION_CUES[0];
}

export function regionOf(hud) {
  const q = hud.quest;
  return q && q.variant !== LEGENDARY && STAGES[q.stage] ? STAGES[q.stage].region : hud.map < 3 ? hud.map : 0;
}
export const bossWave = (hud) => !!hud.waveActive && hud.wave > 0 && (hud.quest ? hud.quest.boss : hud.wave % 5 === 0);
export const cueOf = (hud) => battleCue({ region: regionOf(hud), run: !!hud.run && !hud.quest, legend: hud.quest?.variant === LEGENDARY, boss: bossWave(hud) });

// The air of the land under the music, and the weather over it.
export function ambienceOf(hud, layout) {
  const w = hud.run?.weather || 0;
  if (w === 3) return "amb_rain";
  if (w === 4) return "amb_gale";
  if (layout?.gen && !hud.quest) return ["amb_vale", "amb_ridge", "amb_vale", "amb_mere", "amb_ridge"][layout.gen.biome] || "amb_vale";
  return ["amb_vale", "amb_ridge", "amb_mere"][regionOf(hud)] || "amb_vale";
}

// ---------- sound effects ----------
const ARCHER = 0, CATAPULT = 1, MAGE = 2, BALLISTA = 3, BANNER = 4, BARRACKS = 5, ALCHEMIST = 6;
// by tower family and level: three tiers, then the two specializations
const FIRE = {
  [ARCHER]: ["bow", "bow", "bow_heavy", "volley", "crossbow"],
  [CATAPULT]: ["catapult", "catapult", "catapult_heavy", "trebuchet", "cannon"],
  [MAGE]: ["magic", "magic", "beam", "frost", "thunder"],
  [BALLISTA]: ["ballista", "ballista", "ballista_heavy", "slayer", "repeater"],
  [ALCHEMIST]: ["flask", "lob", "lob", "flask", "spit"],
};
const HIT = {
  [ARCHER]: ["arrow_hit", "arrow_hit", "arrow_hit", "arrow_hit", "venom_hit"],
  [MAGE]: ["magic_hit", "magic_hit", "beam_hit", "frost_hit", "magic_hit"],
  [BALLISTA]: ["bolt_hit", "bolt_hit", "bolt_hit", "bolt_hit", "arrow_hit"],
};
const BLAST = {
  [CATAPULT]: ["boulder", "boulder", "boulder", "quake", "explode"],
  [MAGE]: ["magic_hit", "magic_hit", "beam_hit", "frost_hit", "magic_hit"],
  [ALCHEMIST]: ["shatter", "shatter", "shatter", "plague", "inferno"],
};
const DEATH = {
  goblin: "die_goblin", orc: "die_orc", bat: "die_bat", knight: "die_knight", shaman: "die_caster", dragon: "die_dragon",
  warg: "die_warg", shield: "die_knight", wyvern: "die_wyvern", ram: "die_ram", necro: "die_caster", skeleton: "die_bones", troll: "die_troll",
};
export const deathSound = (key) => DEATH[key];
const PERK = [null, "execute", "bolt_hit", "wildfire", null, "drums"];
const IRONCLAD = 1;
const pick = (table, code) => table[(code / 5) | 0]?.[code % 5];

// The moments of a tower's animation that have a sound.
const ANIM = new Set(["draw", "crank", "load", "fuse", "charge", "vent", "slam", "cheer", "drum", "bell", "coins", "bubble", "whoosh", "horn"]);
const CHARGE = ["cue_charge", "cue_charge", "cue_charge", "cue_charge_frost", "cue_charge_storm"];
// Layers of the meteor, which may come through the same channel under their
// own names. meteor_debris is meant to start 0.3 s after the impact.
const METEOR_ANIM = new Set(["meteor_boom", "meteor_debris", "meteor_burst", "meteor_aim", "meteor_cancel"]);

// The effect for a cue in the animation of a tower of family `kind` at
// `level` 0 to 4, or null when the cue is silent.
export function animSound(cue, kind, level) {
  if (cue === "charge") return (kind === MAGE && CHARGE[level]) || "cue_charge";
  if (ANIM.has(cue)) return `cue_${cue}`;
  return METEOR_ANIM.has(cue) ? cue : null;
}

// Every effect the game may ask for. tools/check_assets.py holds the sound
// bank to this list.
export const EFFECTS = [
  "click", "back", "toggle", "select", "invalid", "page", "book", "map", "dice", "door", "forge", "star", "tally", "achieve", "ready", "aim",
  "build", "upgrade", "specialize", "sell", "banner", "muster", "rally", "coin", "coins", "chest_appear", "chest_open", "caravan", "loot",
  "wave", "drums", "boss", "splash", "splash_boss", "cleared", "leak", "boon_open", "boon_pick", "unlock", "march",
  "bow", "volley", "crossbow", "catapult", "trebuchet", "cannon", "magic", "frost", "thunder", "ballista", "slayer", "repeater", "flask",
  "bow_heavy", "catapult_heavy", "beam", "beam_hit", "ballista_heavy", "lob", "venom_hit", "spit",
  "cue_draw", "cue_crank", "cue_load", "cue_fuse", "cue_charge", "cue_charge_frost", "cue_charge_storm", "cue_vent",
  "cue_slam", "cue_cheer", "cue_drum", "cue_bell", "cue_coins", "cue_bubble", "cue_whoosh", "cue_horn",
  "arrow_hit", "clank", "block", "bolt_hit", "magic_hit", "frost_hit", "freeze", "boulder", "quake", "explode", "pebble", "shatter", "plague", "inferno", "crit", "execute", "wildfire",
  "sword", "cleave", "smite", "claw", "smash", "fallen", "mend",
  "meteor", "meteor_call", "meteor_fall", "meteor_boom", "meteor_debris", "meteor_burst", "meteor_aim", "meteor_cancel", "ward", "interrupt",
  "die_goblin", "die_orc", "die_knight", "die_warg", "die_bat", "die_wyvern", "die_troll", "die_bones", "die_caster", "die_ram", "die_dragon",
  "heal", "raise", "rise", "ram", "inhale", "roar", "rage", "breath",
];
export const LOOPS = ["amb_vale", "amb_ridge", "amb_mere", "amb_rain", "amb_gale"];

function foeNear(world, x, y) {
  let best = null, bd = 0.6;
  for (const e of world.enemies) {
    const d = Math.hypot(e.x - x / 64, e.y - y / 64);
    if (d < bd) { bd = d; best = e; }
  }
  return best;
}

// The effect for one battle event as [name, x, y] in simulation units, or
// [name] for one heard everywhere. Null when the event is silent.
export function eventSound(e, world) {
  const at = (name, x = e.x, y = e.y) => (name ? [name, x, y] : null);
  switch (e.kind) {
    case EV.FIRE: return at(pick(FIRE, e.arg));
    case EV.HIT: {
      const name = pick(HIT, e.arg);
      if (name === "arrow_hit") {
        const f = foeNear(world, e.x, e.y), d = f && ROSTER_FOES[f.kind];
        if (d && (d.armor >= 0.5 || f.affix === IRONCLAD)) return at("clank");
      }
      return at(name);
    }
    case EV.BLOCK: return at("block");
    case EV.BLAST: return at(((e.arg / 5) | 0) === CATAPULT && e.v < 40 ? "pebble" : pick(BLAST, e.arg));
    case EV.FREEZE: return at("freeze");
    case EV.DEATH: return e.arg === CARAVAN ? null : at(DEATH[ROSTER_FOES[e.arg]?.key]);
    case EV.MELEE: return at(e.arg === 3 ? "smite" : e.arg === 4 ? "cleave" : "sword", e.x2, e.y2);
    case EV.CLAW: return at(ROSTER_FOES[e.arg]?.heavy ? "smash" : "claw", e.x2, e.y2);
    case EV.HEAL: return at("heal");
    case EV.RAISE: return at("raise");
    case EV.RAM: return at("ram", e.x2, e.y2);
    case EV.ROAR: return at("roar");
    case EV.RAGE: return at("rage");
    case EV.BREATH: return at("breath");
    case EV.COLLAPSE: return at("die_bones");
    case EV.RISE: return at("rise");
    case EV.FALLEN: return at("fallen");
    case EV.MEND: return at("mend");
    case EV.COIN: return at("coins");
    case EV.INTERRUPT: return at("interrupt");
    case EV.WARD: return ["ward"];
    case EV.LEAK: return e.arg === CARAVAN ? null : ["leak"];
    case EV.CRIT: return at("crit");
    case EV.LOOT: return at(e.arg === 1 ? "loot" : "coins");
    case EV.CHEST: return at(e.arg ? "chest_open" : "chest_appear");
    case EV.CARAVAN: return at("caravan");
    case EV.GATE: return ["drums"];
    case EV.PERK: return at(PERK[e.arg]);
    default: return null;
  }
}

// The effect for a cue the simulation pushed.
export function cueSound(cue, hud, world) {
  switch (cue) {
    case "click": return "select";
    case "place": {
      const t = world.towers.find((t) => t.id === hud.selectedTower);
      return t?.kind === BANNER ? "banner" : t?.kind === BARRACKS ? "muster" : "build";
    }
    case "upgrade": return "upgrade";
    case "spec": return "specialize";
    case "sell": return "sell";
    case "wave":
      if (bossWave(hud)) return "boss";
      return hud.maxWave && hud.wave === hud.maxWave ? "drums" : "wave";
    case "cleared": return hud.run?.offer.length ? null : "cleared";
    case "rally": return "rally";
    case "meteor": return "meteor";
    case "invalid": return "invalid";
    default: return null;
  }
}

// Follows one battle and reports what should be heard each frame.
export class BattleEar {
  constructor() { this.reset(); }
  reset() { this.seq = -1; this.winding = new Set(); this.charges = -1; }

  // Calls `play(name, x, y)` for everything new in this snapshot.
  listen(world, hud, cues, play) {
    const evs = world.events || [];
    const newest = evs.length ? evs[evs.length - 1].seq : 0;
    if (this.seq < 0 || newest < this.seq) this.seq = newest;
    let kills = null;
    for (const e of evs) {
      if (e.seq <= this.seq) continue;
      const s = eventSound(e, world);
      if (s) play(s[0], s[1], s[2]);
      if (e.kind === EV.DEATH && e.arg !== CARAVAN) kills = e;
    }
    this.seq = newest;
    if (kills) play("coin", kills.x, kills.y, 0.12);

    const winding = new Set();
    for (const e of world.enemies) {
      if (e.state === FOE.WINDUP && e.ability >= ABILITY.ROAR) {
        winding.add(e.uid);
        if (!this.winding.has(e.uid)) play("inhale", e.x * 64, e.y * 64);
      }
    }
    this.winding = winding;

    const c = hud.quest ? hud.quest.charges : -1;
    if (this.charges >= 0 && c > this.charges && hud.phase === 0) play("ready");
    this.charges = c;

    for (const cue of cues) { const s = cueSound(cue, hud, world); if (s) play(s); }
  }
}
