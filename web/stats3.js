// What the tower panel says: the stats of a built tower, what its next
// upgrade changes, and the traits, perks and training behind them. No DOM.
import { ROSTER_TOWERS, DAMAGE_NAMES } from "./roster.js";
import { UPGRADES } from "./campdefs.js";
import { hasPerk, perkIndex } from "./progress3.js";

export const BANNER = 4, BARRACKS = 5;
export const MODES = ["First", "Last", "Strong", "Close", "Weak"];
export const MODE_NOTES = ["the foe furthest along", "the foe furthest back", "the toughest foe", "the nearest foe", "the weakest foe"];
// A few words on each specialization, for the compact picks.
const GIST = {
  archer: ["Volleys", "Poison"], catapult: ["Stuns", "Fire ground"], mage: ["Freezes", "Lightning"],
  ballista: ["Boss slayer", "Rapid fire"], banner: ["Wider aura", "Earns gold"], barracks: ["Healers", "Cleave"],
  alchemist: ["Poison", "Melts armor"],
};
const RANK = 0.12; // power per veteran rank, as run_might in director.blood

const pct = (v) => `${Math.round(v * 100)}%`;
const secs = (v) => `${v < 10 ? +v.toFixed(2) : Math.round(v)}s`;
const quick = (v) => `${v.toFixed(v < 1 ? 2 : 1).replace(/(\.\d)0$/, "$1")}s`;

export const towerName = (kind, level) => (level > 2 ? ROSTER_TOWERS[kind].specs[level - 3].name : ROSTER_TOWERS[kind].name);

export function hitText(d, dmg = d.dmg) {
  const n = Math.round(dmg);
  if (d.volley > 1) return `${d.volley} x ${n}`;
  if (d.burst > 1) return `${d.burst} x ${n}`;
  return `${n}`;
}

export function traits(kind, d) {
  const out = [];
  if (kind === BANNER) {
    out.push(`+${pct(d.buff)} damage`, `+${pct(d.haste)} speed`);
    if (d.reach) out.push(`+${pct(d.reach)} range`);
    if (d.income) out.push(`+${d.income} gold per wave`);
    return out;
  }
  if (kind === BARRACKS) {
    out.push(`${d.hp} health`, `${pct(d.armor)} armor`);
    if (d.heal) out.push("Heals allies");
    if (d.cleave) out.push("Cleave");
    return out;
  }
  out.push(DAMAGE_NAMES[d.dtype]);
  if (d.splash) out.push("Splash");
  if (d.pierce) out.push(`Pierces ${pct(d.pierce)}`);
  if (d.slow) out.push(`${pct(d.slow)} slow`);
  if (d.freeze) out.push("Freeze");
  if (d.chain) out.push(`Chains ${d.chain}`);
  if (d.stun) out.push("Stun");
  if (d.slay > 1) out.push(`${d.slay}x vs bosses, flyers`);
  if (d.burn) out.push(`Burn ${d.burn}/s`);
  if (d.venom) out.push(`Poison ${d.venom}/s`);
  if (d.zone) out.push(d.zone === 1 ? "Burning ground" : "Plague cloud");
  if (d.shred) out.push(`-${pct(d.shred)} armor`);
  return out;
}

// The same changes quest_def in campaign.blood makes.
export function armed3(kind, base, q) {
  if (!q) return base;
  const has = (k) => hasPerk(q, perkIndex[k]), d = { ...base };
  if (kind === 0 && has("twin")) d.volley = (d.volley || 1) + 1;
  if (kind === 1 && has("quake")) { d.shred = 0.3; d.slow = 0.25; }
  if (kind === 2 && has("snare") && !(d.slow >= 0.25)) d.slow = 0.25;
  if (kind === BARRACKS && has("bulwark")) { d.hp = Math.round(d.hp * 1.5); d.dmg *= 1.5; d.respawn *= 0.5; }
  if (kind === 6 && has("flak")) {
    d.air = true; d.dmg *= 1.4; d.splash *= 1.25;
    for (const k of ["burn", "venom", "zone_dps"]) if (d[k]) d[k] *= 1.4;
  }
  return d;
}

const ICON = {
  dmg: "/ui/v3/camp/heroic.webp", rate: "/ui/v3/boons/hourglass.webp", range: "/ui/v3/boons/spyglass.webp",
  hp: "/ui/v3/icon-heart.webp", armor: "/ui/v3/boons/shield.webp", squad: "/ui/v3/camp/recruit.webp",
  buff: "/ui/v3/camp/heroic.webp", haste: "/ui/v3/camp/drums.webp", reach: "/ui/v3/boons/spyglass.webp",
  income: "/ui/v3/boons/purse.webp", burn: "/ui/v3/camp/wildfire.webp", venom: "/ui/v3/boons/vial.webp",
};
const TYPE_ICON = { phys: ICON.dmg, siege: "/ui/v3/boons/anvil.webp", magic: "/ui/v3/boons/crystal.webp", fire: "/ui/v3/camp/wildfire.webp", poison: "/ui/v3/boons/vial.webp" };

// Every stat worth a row for one level, scaled by what this tower enjoys.
// Each: { key, label, n, text, low } where `low` means smaller is better.
function sheet(kind, d, k) {
  const rows = [];
  const add = (key, label, n, text, o = {}) => rows.push({ key, label, n, text, icon: ICON[key] || "", ...o });
  const dmg = d.dmg * k.might, cd = d.cd / k.haste, range = d.range * k.reach;
  if (kind === BANNER) {
    add("buff", "Damage aura", d.buff, `+${pct(d.buff)}`, { main: true, say: `Nearby towers deal ${pct(d.buff)} more damage` });
    add("haste", "Speed aura", d.haste, `+${pct(d.haste)}`, { main: true, say: `Nearby towers attack ${pct(d.haste)} faster` });
    add("range", "Range", range, `${Math.round(range)}`, { main: true, say: `Aura range ${Math.round(range)}` });
    if (d.reach) add("reach", "Range aura", d.reach, `+${pct(d.reach)}`);
    if (d.income) add("income", "Gold per wave", d.income, `+${d.income}`);
    if (d.tithe) add("tithe", "Bounty nearby", d.tithe, `+${pct(d.tithe)}`);
    return rows;
  }
  const hit = hitText(d, dmg), total = dmg * Math.max(d.volley, d.burst, 1);
  if (kind === BARRACKS) {
    const hp = d.hp * k.vigor;
    add("dmg", "Damage", total, hit, { main: true, say: `${hit} damage per strike` });
    add("hp", "Health", hp, `${Math.round(hp)}`, { main: true, say: `${Math.round(hp)} health per soldier` });
    add("armor", "Armor", d.armor, pct(d.armor), { main: true, say: `${pct(d.armor)} armor` });
    add("squad", "Soldiers", k.squad, `${k.squad}`);
    add("rate", "Reload", cd, quick(cd), { low: true });
    add("respawn", "Return in", d.respawn, secs(d.respawn), { low: true });
    if (d.heal) add("heal", "Healing", d.heal * k.vigor, `${Math.round(d.heal * k.vigor)}/s`);
    return rows;
  }
  add("dmg", "Damage", total, hit, { main: true, icon: TYPE_ICON[d.dtype] || ICON.dmg, say: `${hit} ${DAMAGE_NAMES[d.dtype].toLowerCase()} damage` });
  add("rate", "Reload", cd, quick(cd), { main: true, low: true, say: `Attacks every ${quick(cd)}` });
  add("range", "Range", range, `${Math.round(range)}`, { main: true, say: `Range ${Math.round(range)}` });
  if (d.burn) add("burn", "Burn", d.burn * k.might, `${Math.round(d.burn * k.might)}/s`);
  if (d.venom) add("venom", "Poison", d.venom * k.might, `${Math.round(d.venom * k.might)}/s`);
  if (d.zone && d.zone_dps) add("zone", d.zone === 1 ? "Burning ground" : "Plague cloud", d.zone_dps * k.might, `${Math.round(d.zone_dps * k.might)}/s`);
  if (d.pierce) add("pierce", "Armor pierced", d.pierce, pct(d.pierce));
  if (d.shred) add("shred", "Armor broken", d.shred, pct(d.shred));
  if (d.slow) add("slow", "Slow", d.slow, pct(d.slow));
  if (d.chain) add("chain", "Chains", d.chain, `${d.chain}`);
  if (d.stun) add("stun", "Stun", d.stun, secs(d.stun));
  if (d.slay > 1) add("slay", "Vs bosses, flyers", d.slay, `${d.slay}x`);
  return rows;
}

// Traits that are not a number in the sheet.
function marks(kind, d) {
  if (kind === BANNER) return ["Empowers nearby towers"];
  if (kind === BARRACKS) return ["Holds the road", ...(d.cleave ? ["Cleave"] : [])];
  const out = [DAMAGE_NAMES[d.dtype], d.air ? "Hits flyers" : "Ground only"];
  if (d.splash) out.push("Splash");
  if (d.freeze) out.push("Freeze");
  return out;
}

function changes(now, next) {
  const out = [];
  for (const b of next) {
    const a = now.find((r) => r.key === b.key);
    if (a && a.text === b.text) continue;
    out.push({ key: b.key, label: b.label, icon: b.icon, from: a ? a.text : "", to: b.text, good: !a || (b.low ? b.n < a.n : b.n > a.n) });
  }
  for (const a of now) if (!next.some((r) => r.key === a.key)) out.push({ key: a.key, label: a.label, icon: a.icon, from: a.text, to: "none", good: false });
  return out;
}

// The whole story of the selected tower. `sel` and `run` as in the HUD.
export function towerSheet(sel, run) {
  const q = run?.quest, t = ROSTER_TOWERS[sel.kind], kind = sel.kind;
  const def = (l) => armed3(kind, t.tiers[l], q);
  const d = def(sel.tier);
  const might = d.dmg > 0 ? sel.damage / d.dmg : 1;
  const k = {
    might, haste: sel.cooldown > 0 ? d.cd / sel.cooldown : 1, reach: d.range > 0 && sel.range > 0 ? sel.range / d.range : 1,
    // boons and training toughen soldiers in runs; a banner does not
    vigor: run && !q ? might / (1 + (sel.buff || 0)) : 1,
    squad: hasPerk(q, perkIndex.recruit) ? 4 : 3,
  };
  const rows = sheet(kind, d, k), tags = marks(kind, d);
  const ahead = (level, kk = k) => {
    const n = def(level), after = sheet(kind, n, kk);
    return { level, name: towerName(kind, level), range: n.range * kk.reach, changes: changes(rows, after), gains: marks(kind, n).filter((m) => !tags.includes(m)) };
  };

  const fork = sel.tier === 2 && (sel.specA > 0 || sel.specB > 0);
  const trains = !!run && !q && sel.tier > 2 && kind !== BANNER;
  let state = "up", next = null, specs = [];
  if (fork) {
    state = "fork";
    specs = [1, 2].map((b) => {
      const cost = b === 1 ? sel.specA : sel.specB;
      return { ...ahead(2 + b), branch: b, cost, blurb: t.specs[b - 1].blurb, gist: GIST[t.key]?.[b - 1] || "" };
    });
  } else if (!sel.upgrade) state = run && sel.tier === 2 ? "locked" : "max";
  else if (sel.tier < 2) next = { ...ahead(sel.tier + 1), cost: sel.upgrade };
  else if (trains) {
    state = "train";
    const g = (1 + RANK * (sel.rank + 1)) / (1 + RANK * sel.rank);
    next = { ...ahead(sel.tier, { ...k, might: k.might * g, vigor: k.vigor * g }), cost: sel.upgrade, name: `Veteran ${sel.rank + 1}` };
  }

  const perks = q ? UPGRADES.filter((u, i) => u.tower === kind && !u.branch && hasPerk(q, i)).map((u) => ({ key: u.key, name: u.name, text: u.text })) : [];
  return {
    kind, tier: sel.tier, key: t.key, name: towerName(kind, sel.tier),
    about: sel.tier > 2 ? t.specs[sel.tier - 3].blurb : t.role,
    rows, main: rows.filter((r) => r.main), tags, perks, state, next, specs,
    aims: kind !== BANNER && kind !== BARRACKS, rallies: kind === BARRACKS,
    off: sel.off > 0 ? Math.ceil(sel.off) : 0, buff: sel.off > 0 ? 0 : sel.buff || 0,
    veteran: trains ? (sel.rank ? `Veteran ${sel.rank}: +${Math.round(sel.rank * RANK * 100)}% power` : `Train for +${Math.round(RANK * 100)}% power`) : "",
    rank: sel.rank || 0,
    why: state !== "locked" ? "" : q ? "Unlock this tower's specializations in the Armory." : "Find a Royal Charter among your boons to specialize.",
  };
}
