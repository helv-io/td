#!/usr/bin/env python3
"""Single source for the v3 roster and the Greenvale campaign.

Writes roster.blood for the simulation and web/roster.js for the interface,
so the numbers shown in the compendium always match the ones in play.
Run `python3 tools/gen_roster.py` after editing.
"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DMG = {"phys": 0, "siege": 1, "magic": 2, "fire": 3, "poison": 4}
DMG_NAME = {"phys": "Physical", "siege": "Siege", "magic": "Magic", "fire": "Fire", "poison": "Poison"}

# Every tower stat. Distances are simulation units, times are seconds.
T_FIELDS = [
    ("cost", "u32", 0), ("range", "f32", 0.0), ("dmg", "f32", 0.0), ("cd", "f32", 1.0),
    ("splash", "f32", 0.0), ("speed", "f32", 400.0), ("dtype", "u8", 0), ("air", "bool", True),
    ("lob", "bool", False), ("pierce", "f32", 0.0), ("slow", "f32", 0.0), ("slow_t", "f32", 0.0),
    ("burn", "f32", 0.0), ("venom", "f32", 0.0), ("dot_t", "f32", 0.0), ("shred", "f32", 0.0),
    ("volley", "u8", 1), ("burst", "u8", 1), ("chain", "u8", 0), ("freeze", "u8", 0),
    ("stun", "f32", 0.0), ("slay", "f32", 1.0), ("zone", "u8", 0), ("zone_t", "f32", 0.0),
    ("zone_dps", "f32", 0.0), ("buff", "f32", 0.0), ("haste", "f32", 0.0), ("reach", "f32", 0.0),
    ("income", "u32", 0), ("tithe", "f32", 0.0), ("hp", "f32", 0.0), ("armor", "f32", 0.0),
    ("heal", "f32", 0.0), ("respawn", "f32", 0.0), ("cleave", "f32", 0.0),
]
E_FIELDS = [
    ("hp", "f32", 0.0), ("speed", "f32", 0.0), ("armor", "f32", 0.0), ("resist", "f32", 0.0),
    ("fire", "f32", 1.0), ("venom", "f32", 1.0), ("gold", "u32", 0), ("leak", "u32", 1),
    ("fly", "bool", False), ("atk", "f32", 0.0), ("atk_cd", "f32", 1.2), ("heal", "f32", 0.0),
    ("regen", "f32", 0.0), ("shield", "f32", 0.0), ("ability", "f32", 0.0), ("heavy", "bool", False),
    ("boss", "bool", False), ("undead", "bool", False),
]


def tiers(base, steps):
    """Shared tiers scale the base; each step overrides or multiplies."""
    out = [dict(base)]
    for s in steps:
        cur = dict(out[-1]); cur.update(s); out.append(cur)
    return out


def spec(prev, **kw):
    cur = dict(prev); cur.update(kw); return cur


def r5(v):
    return int(round(v / 5.0) * 5)


TOWERS = []


def tower(key, name, role, dtype, cost, base, ups, specs):
    b = dict(base, cost=cost, dtype=dtype)
    t = tiers(b, [dict(ups[0], cost=r5(cost * 0.8)), dict(ups[1], cost=r5(cost * 1.2))])
    out = {"key": key, "name": name, "role": role, "tiers": t, "specs": []}
    for sname, blurb, mult, kw in specs:
        t.append(spec(t[2], cost=r5(cost * mult * 0.95), **kw))
        out["specs"].append({"name": sname, "blurb": blurb})
    TOWERS.append(out)


tower("archer", "Archer", "Cheap, rapid arrows. Hits flyers.", "phys", 70,
      dict(range=140, dmg=10, cd=0.6, speed=460),
      [dict(range=150, dmg=15, cd=0.58), dict(range=160, dmg=22, cd=0.55)],
      [("Longbow Rangers", "Long range volleys of three arrows.", 2.6, dict(range=210, dmg=26, cd=0.85, volley=3, speed=560)),
       ("Venom Hunters", "Twin bolts that poison through armor.", 2.5, dict(range=165, dmg=14, cd=0.75, volley=2, venom=16, dot_t=4.0))])

tower("catapult", "Catapult", "Hurls boulders into crowds. Ground only.", "siege", 110,
      dict(range=145, dmg=32, cd=2.2, splash=52, speed=230, air=False, lob=True),
      [dict(range=152, dmg=48, splash=54), dict(range=160, dmg=70, splash=56)],
      [("Trebuchet", "Enormous range. Impacts stun.", 2.4, dict(range=270, dmg=130, cd=3.0, splash=70, speed=260, stun=0.8)),
       ("Fire Bombard", "Explosive shells leave burning ground.", 2.3, dict(range=170, dmg=75, cd=2.3, splash=58, speed=320, dtype="fire", zone=1, zone_t=3.0, zone_dps=20))])

tower("mage", "Mage", "Arcane bolts that ignore armor.", "magic", 100,
      dict(range=130, dmg=30, cd=1.4, speed=340),
      [dict(range=138, dmg=48), dict(range=146, dmg=74)],
      [("Frost Spire", "Deep chill. Every third cast freezes.", 2.4, dict(range=155, dmg=75, cd=1.6, splash=40, slow=0.5, slow_t=2.2, freeze=3)),
       ("Storm Spire", "Lightning chains through five foes.", 2.5, dict(range=160, dmg=100, cd=1.8, chain=5, speed=2000))])

tower("ballista", "Ballista", "Heavy long range bolts that pierce armor.", "phys", 130,
      dict(range=200, dmg=55, cd=2.2, speed=700, pierce=0.5),
      [dict(range=212, dmg=92), dict(range=225, dmg=145)],
      [("Dragonslayer", "Bonus damage against bosses and flyers.", 2.4, dict(range=260, dmg=280, cd=2.5, speed=850, pierce=1.0, slay=1.6)),
       ("Repeater", "Rapid bursts of four bolts.", 2.2, dict(range=225, dmg=72, cd=2.0, burst=4, speed=750))])

tower("banner", "War Banner", "Nearby towers hit harder and faster.", "phys", 100,
      dict(range=120, cd=9.0, buff=0.15, haste=0.05),
      [dict(range=128, buff=0.22, haste=0.08), dict(range=136, buff=0.30, haste=0.12)],
      [("Royal Standard", "A wider, stronger aura that adds range.", 2.2, dict(range=165, buff=0.45, haste=0.2, reach=0.15)),
       ("Treasury", "Pays gold every wave and taxes nearby kills.", 2.0, dict(range=150, buff=0.2, haste=0.1, income=90, tithe=0.25))])

tower("barracks", "Barracks", "Three soldiers hold the road.", "phys", 70,
      dict(range=130, dmg=7, cd=1.0, air=False, hp=90, armor=0.1, respawn=8.0),
      [dict(dmg=11, hp=140, armor=0.25), dict(dmg=16, hp=210, armor=0.4)],
      [("Paladins", "Stalwart knights who heal their allies.", 2.6, dict(range=140, dmg=30, hp=420, armor=0.6, heal=14, respawn=10.0)),
       ("Berserkers", "Whirling axes cleave whole crowds.", 2.5, dict(range=140, dmg=28, cd=0.95, hp=260, armor=0.15, cleave=36, respawn=6.0))])

tower("alchemist", "Alchemist", "Fire flasks burn foes and crack armor.", "fire", 100,
      dict(range=130, dmg=10, cd=1.6, splash=34, speed=260, air=False, lob=True, burn=7, dot_t=3.0, shred=0.3),
      [dict(range=138, dmg=16, burn=12, shred=0.4), dict(range=146, dmg=24, splash=38, burn=19, shred=0.5)],
      [("Plague Works", "Lingering clouds poison and slow.", 2.3, dict(range=155, dmg=30, cd=2.0, splash=50, dtype="poison", burn=0, venom=12, dot_t=3.0, zone=2, zone_t=4.5, zone_dps=20, slow=0.3, slow_t=1.0)),
       ("Greek Fire", "Searing flames melt all armor.", 2.4, dict(range=155, dmg=45, cd=1.6, splash=44, burn=45, dot_t=4.0, shred=1.0))])


def foe(key, name, threat, counter, **kw):
    return dict(key=key, name=name, threat=threat, counter=counter, stats=kw)


ENEMIES = [
    foe("goblin", "Goblin", "Weak alone, dangerous in swarms.", "Catapult, Alchemist",
        hp=40, speed=52, gold=8, atk=4, atk_cd=1.0),
    foe("orc", "Orc Brute", "A thick hide and a lot of health.", "Ballista, Mage",
        hp=190, speed=36, armor=0.15, gold=14, leak=2, atk=14, atk_cd=1.4),
    foe("bat", "Dire Bat", "Flies straight over your soldiers.", "Archer, Ballista",
        hp=50, speed=48, gold=8, fly=True),
    foe("knight", "Armored Knight", "Heavy plate turns aside most arrows.", "Mage, Alchemist",
        hp=170, speed=34, armor=0.7, gold=16, leak=2, atk=14, atk_cd=1.5),
    foe("shaman", "Shaman", "Heals the allies around it.", "Ballista set to Strong",
        hp=120, speed=38, resist=0.3, gold=15, atk=5, heal=0.12, ability=3.0),
    foe("dragon", "Red Dragon", "Roars to rally its horde and burns towers silent.", "Mixed defense. Meteor breaks its windup, Guard shields towers.",
        hp=2300, speed=25, armor=0.35, resist=0.35, fire=0.5, venom=0.7, gold=200, leak=10, atk=60, atk_cd=1.6, ability=9.0, heavy=True, boss=True),
    foe("warg", "Warg", "Outruns slow towers.", "Barracks, Frost Spire",
        hp=70, speed=92, gold=10, atk=8, atk_cd=0.9),
    foe("shield", "Shield-bearer", "Blocks arrows from the front.", "Catapult, Alchemist, Barracks",
        hp=130, speed=38, armor=0.2, shield=0.75, gold=13, atk=8, atk_cd=1.3),
    foe("wyvern", "Wyvern", "A tough flyer that shrugs off magic.", "Ballista, Archer",
        hp=280, speed=34, armor=0.1, resist=0.5, fire=0.7, gold=26, leak=2, fly=True),
    foe("ram", "Siege Ram", "Batters nearby towers out of action.", "Ballista, fire",
        hp=900, speed=22, armor=0.5, resist=0.3, fire=1.6, venom=0.0, gold=50, leak=5, atk=45, atk_cd=2.0, ability=8.0, heavy=True),
    foe("necro", "Necromancer", "Raises the fallen as skeletons.", "Ballista, burst damage",
        hp=240, speed=32, resist=0.5, gold=26, leak=2, atk=10, ability=6.0, undead=True, venom=0.5),
    foe("skeleton", "Skeleton", "Rises again unless burned or crushed.", "Fire, Catapult, heavy hits",
        hp=80, speed=42, gold=7, atk=7, undead=True, venom=0.0, fire=1.25),
    foe("troll", "Troll", "Regenerates and resists magic.", "Fire stops its healing",
        hp=650, speed=28, armor=0.1, resist=0.65, fire=1.5, regen=0.02, gold=40, leak=4, atk=30, atk_cd=1.8, heavy=True),
]
EID = {e["key"]: i for i, e in enumerate(ENEMIES)}

# (monster, count, gap seconds, delay before the group starts)
WAVES = [
    [("goblin", 10, 1.4, 0)],
    [("goblin", 8, 1.2, 0), ("goblin", 8, 1.0, 4)],
    [("warg", 4, 1.8, 0), ("goblin", 10, 1.0, 4)],
    [("orc", 3, 3.0, 0), ("goblin", 12, 1.0, 1.5)],
    [("dragon", 1, 1, 0), ("goblin", 10, 1.2, 5)],
    [("bat", 8, 1.3, 0), ("warg", 6, 1.2, 3), ("goblin", 10, 0.8, 3)],
    [("knight", 4, 2.8, 0), ("goblin", 14, 0.8, 1.5), ("orc", 3, 2.4, 3)],
    [("shield", 7, 1.8, 0), ("orc", 5, 2.2, 1.5), ("bat", 8, 0.9, 2)],
    [("orc", 7, 1.8, 0), ("shaman", 2, 5.0, 1.5), ("warg", 10, 0.7, 2), ("knight", 4, 2.2, 1.5)],
    [("dragon", 1, 1, 0), ("orc", 6, 2.4, 5), ("shaman", 1, 1, 1.5)],
    [("skeleton", 14, 0.9, 0), ("necro", 2, 6, 1.5), ("skeleton", 10, 0.8, 2), ("warg", 8, 0.8, 2)],
    [("wyvern", 3, 4.0, 0), ("shield", 9, 1.4, 1), ("bat", 8, 1.0, 2), ("knight", 5, 2, 1.5)],
    [("troll", 2, 6.0, 0), ("goblin", 24, 0.5, 1), ("shaman", 2, 5, 1.5), ("orc", 6, 1.6, 2)],
    [("ram", 1, 1, 0), ("knight", 8, 1.8, 1.5), ("necro", 2, 6, 1.5), ("warg", 12, 0.7, 2)],
    [("dragon", 1, 1, 0), ("knight", 7, 2.2, 5), ("wyvern", 2, 6, 1.5)],
    [("troll", 3, 4.5, 0), ("shaman", 3, 4.5, 1.5), ("skeleton", 18, 0.7, 2), ("necro", 2, 6, 1.5)],
    [("wyvern", 5, 3.2, 0), ("bat", 12, 1.0, 1.5), ("warg", 14, 0.7, 2), ("shield", 8, 1.3, 1.5)],
    [("ram", 2, 10, 0), ("shield", 12, 1.2, 1.5), ("orc", 10, 1.5, 2), ("shaman", 3, 4, 1.5)],
    [("knight", 12, 1.4, 0), ("troll", 3, 5, 1.5), ("necro", 3, 5, 2), ("skeleton", 20, 0.7, 1), ("wyvern", 4, 3, 2)],
    [("dragon", 1, 1, 0), ("troll", 2, 6, 5), ("knight", 8, 2.0, 1.5), ("wyvern", 3, 5, 1.5), ("shaman", 2, 6, 1.5)],
]

# Health growth per wave and the boss's share of its full health by appearance.
GROWTH = 0.12
CURVE = 0.0068
BOSS = {5: 0.4, 10: 0.6, 15: 0.8, 20: 1.0}


def hp_mul(w):
    return 1.0 + GROWTH * (w - 1) + CURVE * (w - 1) ** 2


def schedule(groups):
    """A delay of 1.5 or less starts the group alongside the previous one;
    longer delays count from the end of everything scheduled so far."""
    out, t = [], 0.3
    prev_start = t
    for i, (k, n, gap, delay) in enumerate(groups):
        start = (prev_start + delay) if (i and delay <= 1.5) else (t + delay if i else t)
        if i and groups[i - 1][0] == "dragon":
            start = prev_start + delay
        for j in range(n):
            out.append((round(start + j * gap, 2), EID[k]))
        prev_start = start
        t = max(t, start + (n - 1) * gap)
    return sorted(out)


def lit(v, ty):
    if ty == "bool": return "true" if v else "false"
    if ty == "f32":
        s = f"{float(v):.4f}".rstrip("0")
        return s + "0" if s.endswith(".") else s
    if isinstance(v, str): v = DMG[v]
    return str(int(v))


def struct(name, fields):
    body = "".join(f"    pub {f}: {ty} = {lit(d, ty)}\n" for f, ty, d in fields)
    return f"@derive(Copy)\npub struct {name} {{\n{body}}}\n"


def value(name, fields, d):
    known = {f: (ty, dv) for f, ty, dv in fields}
    for f in d: assert f in known, f
    parts = [f"{f}: {lit(d[f], ty)}" for f, ty, dv in fields if f in d and lit(d[f], ty) != lit(dv, ty)]
    return f"{name} {{ {', '.join(parts)} }}"


def render_blood():
    o = ["namespace td\n\n// Generated by tools/gen_roster.py. Do not edit.\n"]
    consts = [f"pub const V3_TOWERS: u8 = {len(TOWERS)}", f"pub const V3_FOES: u8 = {len(ENEMIES)}",
              f"pub const V3_WAVES: u32 = {len(WAVES)}", f"pub const V3_GROWTH: f32 = {lit(GROWTH, 'f32')}", f"pub const V3_CURVE: f32 = {lit(CURVE, 'f32')}"]
    consts += [f"pub const D_{k.upper()}: u8 = {v}" for k, v in DMG.items()]
    consts += [f"pub const T_{t['key'].upper()}: u8 = {i}" for i, t in enumerate(TOWERS)]
    consts += [f"pub const E_{e['key'].upper()}: u8 = {i}" for i, e in enumerate(ENEMIES)]
    o.append("\n".join(consts) + "\n")
    o.append(struct("KeepDef", T_FIELDS))
    o.append(struct("FoeDef", E_FIELDS))
    arms = "".join(f"        {i * 5 + j} => {value('KeepDef', T_FIELDS, d)},\n" for i, t in enumerate(TOWERS) for j, d in enumerate(t["tiers"]))
    o.append(f"// level 0..2 are shared tiers, 3 and 4 the two specializations\npub fn keep_def(kind: u8, level: u8) -> KeepDef {{\n    match kind.to_u32() * 5 + level.to_u32() {{\n{arms}        _ => KeepDef {{}},\n    }}\n}}\n")
    arms = "".join(f"        {i} => {value('FoeDef', E_FIELDS, e['stats'])},\n" for i, e in enumerate(ENEMIES))
    o.append(f"pub fn foe_def(kind: u8) -> FoeDef {{\n    match kind {{\n{arms}        _ => FoeDef {{}},\n    }}\n}}\n")
    arms = "".join(f"        {w} => {lit(m, 'f32')},\n" for w, m in BOSS.items())
    last = lit(BOSS[20], "f32")
    o.append(f"pub fn boss_share(wave: u32) -> f32 {{\n    match wave {{\n{arms}        _ => {last},\n    }}\n}}\n")
    arms = ""
    for w, g in enumerate(WAVES, 1):
        flat = ", ".join(f"{lit(t, 'f32')}, {lit(k, 'f32')}" for t, k in schedule(g))
        arms += f"        {w} => [{flat}],\n"
    o.append(f"// flat pairs of (seconds, monster)\npub fn wave_plan(wave: u32) -> Vec<f32> {{\n    match wave {{\n{arms}        _ => [],\n    }}\n}}\n")
    return "\n".join(o)


def full(fields, d):
    return {f: d.get(f, dv) for f, _, dv in fields}


def render_js():
    towers = [{"key": t["key"], "name": t["name"], "role": t["role"], "specs": t["specs"],
               "tiers": [{f: v for f, v in d.items()} for d in t["tiers"]]} for t in TOWERS]
    foes = [{"key": e["key"], "name": e["name"], "threat": e["threat"], "counter": e["counter"], **full(E_FIELDS, e["stats"])} for e in ENEMIES]
    defaults = {f: dv for f, _, dv in T_FIELDS}
    defaults["dtype"] = "phys"
    j = lambda v: json.dumps(v, separators=(",", ":"))
    lines = ["// Generated by tools/gen_roster.py. Do not edit.", f"const DEFAULTS = {j(defaults)};",
             f"export const DAMAGE_NAMES = {j(DMG_NAME)};", "export const ROSTER_TOWERS = ["]
    lines += [f"  {j(t)}," for t in towers]
    lines += ["];", "for (const t of ROSTER_TOWERS) t.tiers = t.tiers.map((d) => ({ ...DEFAULTS, ...d }));", "export const ROSTER_FOES = ["]
    lines += [f"  {j(e)}," for e in foes]
    lines += ["];", ""]
    return "\n".join(lines)


OUTPUTS = {"roster.blood": render_blood, "web/roster.js": render_js}

if __name__ == "__main__":
    for path, fn in OUTPUTS.items():
        with open(os.path.join(ROOT, path), "w") as f:
            f.write(fn())
    total = 0
    for w, g in enumerate(WAVES, 1):
        s = schedule(g)
        hp = sum(ENEMIES[k]["stats"]["hp"] * hp_mul(w) * (BOSS.get(w, 1) if k == 5 else 1) for _, k in s)
        gold = sum(ENEMIES[k]["stats"]["gold"] for _, k in s)
        total += gold
        print(f"wave {w:2d}  n={len(s):3d}  len={s[-1][0]:5.1f}s  hp={hp:7.0f}  gold={gold:4d}  total={total}")
