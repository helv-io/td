"""Prop library of the modular map kit. tools/gen_roster.py compiles it into
roster.blood for the generator and web/roster.js for the compositor.

w, h   drawn size in core pixels (h is the height above the ground anchor)
flat   lies on the ground and never hides anything
light  [u, v, radius] in sprite fractions, warm light cast on the ground
smoke  [u, v] chimney
"""

PROPS = []


def prop(key, w, aspect, **kw):
    PROPS.append(dict(key=key, w=w, h=round(w * aspect), **kw))


prop("castle", 224, 1.11, anchor=[0.355, 0.93], torches=[[0.245, 0.775], [0.435, 0.825]], light=[0.36, 0.8, 190])
prop("cave", 150, 0.72, anchor=[0.58, 0.8], lair=True)
prop("camp", 140, 0.86, anchor=[0.46, 0.78], lair=True)
prop("oak", 104, 1.0, tree=True)
prop("birch", 96, 1.07, tree=True)
prop("pine", 70, 1.57, tree=True)
prop("pine2", 78, 1.35, tree=True)
prop("maple", 98, 1.06, tree=True)
prop("grove", 92, 1.15, tree=True)
prop("cottage", 112, 1.1, smoke=[0.63, 0.04], light=[0.4, 0.75, 110])
prop("house", 104, 1.12, smoke=[0.64, 0.04], light=[0.4, 0.78, 110])
prop("mill", 84, 1.67, mill=[0.36, 0.6, 112], light=[0.5, 0.85, 100])
prop("farm", 150, 0.63)
prop("well", 54, 1.33)
prop("barrels", 44, 0.94)
prop("wall", 120, 0.51)
prop("turret", 56, 2.03, light=[0.5, 0.6, 80])
prop("gate", 120, 0.88, light=[0.5, 0.75, 100])
prop("palisade", 110, 0.54)
prop("fence", 84, 0.45)
prop("banner", 26, 2.52)
prop("boulder", 54, 0.94)
prop("rocks", 50, 0.84)
prop("crag", 110, 0.83)
prop("bush", 44, 0.92)
prop("bloom", 44, 0.87)
prop("reeds", 34, 1.1)
prop("lilies", 36, 0.69, flat=True)
prop("stump", 32, 0.87)
prop("torch", 13, 2.96, torches=[[0.5, 0.14]], light=[0.5, 0.9, 90])
prop("sign", 26, 1.52)
prop("flowers", 40, 0.78, flat=True)
prop("boat", 44, 0.97, flat=True)
prop("ledge", 170, 0.58, anchor=[0.5, 0.8])
prop("copse", 170, 0.85, tree=True)
prop("mossrocks", 84, 0.72, anchor=[0.5, 0.82])
prop("pines", 130, 1.13, tree=True)


def render_blood():
    consts = [f"pub const P_{p['key'].upper()}: u8 = {i}" for i, p in enumerate(PROPS)]
    consts.append(f"pub const PROP_KINDS: u8 = {len(PROPS)}")
    arms = "".join(f"        {i} => PropDef {{ w: {p['w']}.0, h: {p['h']}.0, flat: {'true' if p.get('flat') else 'false'} }},\n" for i, p in enumerate(PROPS))
    return ("\n".join(consts) + "\n\n@derive(Copy)\npub struct PropDef {\n    pub w: f32 = 0.0\n    pub h: f32 = 0.0\n    pub flat: bool = false\n}\n\n"
            f"pub fn prop_def(kind: u8) -> PropDef {{\n    match kind {{\n{arms}        _ => PropDef {{}},\n    }}\n}}\n")


# ---------- endless run tables ----------

# (key, name, text, counter)
AFFIXES = [
    ("ironclad", "Ironclad", "Heavy plating turns aside arrows.", "Mage, Alchemist"),
    ("swift", "Swift", "Moves much faster.", "Barracks, Frost Spire"),
    ("hulking", "Hulking", "Far more health.", "Ballista"),
    ("warded", "Warded", "Shrugs off magic.", "Archer, Ballista, Catapult"),
    ("mending", "Mending", "Regenerates health.", "Fire stops its healing"),
    ("stalwart", "Stalwart", "Resists slows and ignores stuns.", "Raw damage"),
]

# (key, name, text, counter)
WEATHER = [
    ("clear", "Clear Skies", "Fair weather for a battle.", ""),
    ("fog", "Fog", "Towers see 15% less far.", "Mages and towers beside a War Banner see through it."),
    ("moon", "Blood Moon", "Foes move 15% faster and carry 10% more health.", "Kills pay 30% more and soldiers hold twice as long."),
    ("rain", "Rain", "Mud slows foes by 15%. Fire is 30% weaker.", "Magic hits 20% harder."),
    ("gale", "Gale", "Flyers move 20% faster.", "Archers and Ballistas gain 15% range."),
]

# (key, icon, name, text, max stacks). Order is the wire id.
BOONS = [
    ("whetstone", "sword", "Whetstone", "All towers deal 15% more damage.", 5),
    ("quiver", "arrows", "Fletcher's Quiver", "Archers fire 25% faster.", 3),
    ("prism", "crystal", "Arcane Prism", "Mages deal 30% more damage.", 3),
    ("anvil", "anvil", "Siege Anvil", "Catapults and Ballistas deal 25% more damage.", 3),
    ("purse", "purse", "Merchant's Purse", "Gain a purse of gold at once.", 99),
    ("grail", "chalice", "Grail of Dawn", "Gain 5 lives and raise your limit by 5.", 3),
    ("spyglass", "spyglass", "Spyglass", "Towers gain 10% range.", 3),
    ("hourglass", "hourglass", "Hourglass", "Foes move 8% slower.", 3),
    ("clover", "clover", "Lucky Clover", "+8% chance for a shot to strike twice as hard.", 4),
    ("hammer", "hammer", "Mason's Hammer", "Towers and upgrades cost 10% less.", 3),
    ("charter", "scroll", "Royal Charter", "Unlocks specializations for every tower.", 1),
    ("vial", "vial", "Ember Vial", "Alchemists deal 35% more damage.", 3),
    ("scale", "scale", "Dragon Scale", "Deal 30% more damage to bosses and elites.", 3),
    ("lantern", "lantern", "Wayfarer's Lantern", "Weather no longer hinders you. Its gifts remain.", 1),
    ("horn", "horn", "War Horn", "Kills pay 20% more gold.", 3),
    ("oath", "shield", "Oath Shield", "Soldiers gain 40% health and damage.", 3),
]


def run_blood():
    o = []
    for i, a in enumerate(AFFIXES, 1): o.append(f"pub const X_{a[0].upper()}: u8 = {i}")
    o.append(f"pub const AFFIXES: u8 = {len(AFFIXES)}")
    for i, w in enumerate(WEATHER): o.append(f"pub const W_{w[0].upper()}: u8 = {i}")
    o.append(f"pub const WEATHERS: u8 = {len(WEATHER)}")
    for i, b in enumerate(BOONS): o.append(f"pub const B_{b[0].upper()}: u8 = {i}")
    o.append(f"pub const BOONS: u8 = {len(BOONS)}")
    arms = "".join(f"        {i} => {b[4]},\n" for i, b in enumerate(BOONS))
    return "\n".join(o) + f"\n\npub fn boon_cap(b: u8) -> u8 {{\n    match b {{\n{arms}        _ => 0,\n    }}\n}}\n"


def run_js():
    return {
        "KIT_PROPS": PROPS,
        "AFFIXES": [None] + [dict(key=k, name=n, text=t, counter=c) for k, n, t, c in AFFIXES],
        "WEATHER": [dict(key=k, name=n, text=t, counter=c) for k, n, t, c in WEATHER],
        "BOONS": [dict(key=k, icon=i, name=n, text=t) for k, i, n, t, _ in BOONS],
    }
