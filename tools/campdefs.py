"""Campaign stages, the armory and the renown economy. tools/gen_roster.py
compiles these tables into camp_defs.blood for the simulation and
web/campdefs.js for the interface."""
import json, os

TOWERS = ["archer", "catapult", "mage", "ballista", "banner", "barracks", "alchemist"]
FOES = ["goblin", "orc", "bat", "knight", "shaman", "dragon", "warg", "shield", "wyvern", "ram", "necro", "skeleton", "troll"]
WEATHER = ["clear", "fog", "moon", "rain", "gale"]
FLYERS = {"bat", "wyvern"}

START = ["archer", "barracks", "catapult"]

REGIONS = [
    dict(key="vale", name="The Green Vale", map=0),
    dict(key="ridge", name="The Iron Ridge", map=1),
    dict(key="mere", name="The Frost Mere", map=2),
]

STAGES = []


def stage(key, name, twist, waves, span, foes, iron, fresh=(), champ=None, unlock=None, hero=None,
          seed=0, lay="00000", plots=14, steps=13, biome=0, weather="clear", late="clear", elite=0.0,
          gold=0, at=(0, 0), lead=None):
    """`span` is the stretch of the twenty wave curve this stage covers.
    `lay` flags a second entrance, a third, a crossroads, a river and flyers.
    `fresh` monsters debut here, in order. `lead` is favoured in every mix."""
    STAGES.append(dict(key=key, name=name, twist=twist, waves=waves, span=span, foes=list(foes), fresh=list(fresh),
                       champ=champ, unlock=unlock, hero=hero, seed=seed, lay=lay, plots=plots, steps=steps, biome=biome,
                       weather=weather, late=late, elite=elite, gold=gold, iron=list(iron), at=list(at), lead=lead))


G1 = ["goblin", "warg"]
stage("wheatfield", "Wheatfield Road", "Goblins raid the harvest. Hold the bridge.",
      6, (1, 6), G1, ["archer", "catapult"], fresh=["goblin", "warg"], champ="goblin", unlock="mage",
      seed=621, lay="00010", plots=12, steps=12, biome=0, at=(196, 568))
stage("wolfden", "Wolfden Wood", "Warg packs run the wood and bats cross overhead.",
      8, (1, 9), G1 + ["orc", "bat"], ["archer", "mage"], fresh=["orc", "bat"], champ="warg", unlock="alchemist", lead="warg",
      seed=234, lay="00001", plots=13, steps=13, biome=2, at=(420, 490))
stage("millrace", "The Millrace", "Armored knights march on the mill. Arrows glance off plate.",
      10, (2, 12), G1 + ["orc", "bat", "knight", "shield"], ["mage", "catapult"], fresh=["knight", "shield"], champ="knight", lead="knight",
      seed=147, lay="00011", plots=14, steps=13, biome=0, at=(300, 360))
stage("greenvale", "Greenvale", "The Red Dragon descends on the castle.",
      12, (2, 15), G1 + ["orc", "bat", "knight", "shield", "shaman"], ["archer", "alchemist"], fresh=["shaman"], unlock="ballista",
      hero=0, at=(300, 256))

G2 = ["goblin", "warg", "orc", "bat", "knight", "shield", "shaman"]
stage("emberloop", "Ember Loop", "The road crosses itself. Trolls and the restless dead walk it twice.",
      10, (3, 15), G2 + ["skeleton", "troll"], ["ballista", "alchemist"], fresh=["skeleton", "troll"], champ="troll", unlock="banner", lead="troll",
      seed=258, lay="00111", plots=14, steps=14, biome=4, elite=0.04, at=(560, 212))
stage("twincuts", "The Twin Cuts", "Two roads, and siege rams on both.",
      12, (3, 16), G2 + ["skeleton", "troll", "ram"], ["mage", "barracks"], fresh=["ram"], champ="ram", lead="ram",
      seed=363, lay="10011", plots=15, steps=13, biome=4, elite=0.05, gold=40, at=(556, 350))
stage("mistfall", "Mistfall Gorge", "Fog hides the wyverns until they are close.",
      12, (4, 17), G2 + ["troll", "ram", "wyvern"], ["ballista", "catapult"], fresh=["wyvern"], champ="orc", lead="wyvern",
      seed=376, lay="10011", plots=15, steps=13, biome=4, weather="fog", late="fog", elite=0.06, gold=40, at=(575, 522))
stage("ironridge", "Ironridge", "The dragon returns in iron. Both mines must hold.",
      15, (3, 18), G2 + ["skeleton", "troll", "ram", "wyvern"], ["archer", "mage"],
      hero=1, elite=0.06, gold=40, at=(800, 538))

G3 = ["goblin", "warg", "orc", "bat", "knight", "shield", "shaman", "skeleton", "troll", "ram", "wyvern", "necro"]
stage("rimewood", "Rimewood", "Necromancers raise the fallen in the snow.",
      12, (4, 18), G3, ["ballista", "alchemist"], fresh=["necro"], champ="knight", lead="necro",
      seed=189, lay="00011", plots=15, steps=14, biome=3, elite=0.08, at=(1010, 586))
stage("barrow", "Barrow Crossing", "A blood moon drives the dead through the crossroads.",
      14, (4, 19), G3, ["mage", "catapult"], champ="troll", lead="skeleton",
      seed=394, lay="00101", plots=15, steps=14, biome=3, weather="moon", late="moon", elite=0.09, at=(1200, 478))
stage("howling", "Howling Pass", "Three passes in a gale. Flyers ride the wind.",
      14, (5, 20), G3, ["archer", "ballista"], champ="ram", lead="wyvern",
      seed=305, lay="11001", plots=16, steps=13, biome=3, weather="gale", late="gale", elite=0.1, gold=60, at=(985, 385))
stage("frostmere", "Frostmere", "The last stand. The dragon brings its whole host.",
      20, (1, 20), G3, ["ballista", "mage"],
      hero=2, elite=0.1, at=(1068, 248))

# Where the Legendary altar stands on the overworld.
LEGEND_AT = (1062, 662)
# The painted road between consecutive stages, in overworld pixels.
ROAD = [
    [(216, 557), (244, 552), (273, 557), (301, 563), (330, 562), (356, 550), (379, 533), (400, 513)],
    [(427, 461), (422, 432), (406, 408), (383, 389), (358, 376), (330, 367)],
    [(272, 361), (245, 362), (218, 360), (194, 350), (178, 328), (181, 303), (199, 284), (222, 269), (246, 257), (272, 255)],
    [(328, 258), (354, 265), (381, 272), (408, 271), (434, 264), (461, 257), (486, 246), (509, 233), (534, 221)],
    [(589, 230), (606, 250), (610, 277), (601, 302), (586, 324)],
    [(545, 388), (535, 414), (532, 442), (539, 469), (552, 493)],
    [(602, 531), (630, 540), (658, 545), (686, 549), (715, 550), (743, 548), (772, 543)],
    [(828, 537), (855, 537), (882, 538), (909, 542), (935, 550), (959, 561), (984, 571)],
    [(1038, 587), (1065, 590), (1092, 588), (1117, 581), (1140, 566), (1158, 546), (1174, 525), (1190, 502)],
    [(1199, 450), (1176, 434), (1148, 427), (1120, 424), (1092, 421), (1064, 417), (1036, 410), (1010, 400)],
    [(974, 358), (971, 329), (975, 301), (989, 276), (1013, 260), (1040, 253)],
]

# ---------- armory ----------

# (name, stars needed to open the tier)
TIERS = [("Squire", 0), ("Knight", 10), ("Champion", 24), ("Legend", 40)]
TIER_COST = [110, 260, 520, 950]

UPGRADES = []


def spec(tower, branch, tier, cost=1.0):
    UPGRADES.append(dict(key=f"{tower}{branch}", tower=tower, branch=branch, tier=tier, cost=cost))


def perk(key, tower, tier, name, text, cost=1.0):
    UPGRADES.append(dict(key=key, tower=tower, branch=0, tier=tier, name=name, text=text, cost=cost))


# The first fourteen are the specializations, in roster order.
spec("archer", 1, 0); spec("archer", 2, 1)
spec("catapult", 1, 2); spec("catapult", 2, 0)
spec("mage", 1, 1); spec("mage", 2, 0)
spec("ballista", 1, 2); spec("ballista", 2, 1)
spec("banner", 1, 2); spec("banner", 2, 1)
spec("barracks", 1, 0); spec("barracks", 2, 1)
spec("alchemist", 1, 2); spec("alchemist", 2, 1)

perk("mark", "archer", 0, "Hunter's Mark", "Every fourth shot marks its target. Marked foes take 20% more damage.")
perk("twin", "archer", 3, "Twin Nock", "Archers loose one extra arrow with every shot.")
perk("recruit", "barracks", 1, "Fourth Recruit", "Every barracks fields a fourth soldier.")
perk("bulwark", "barracks", 2, "Shield Wall", "Soldiers gain 50% health and damage and return in half the time.")
perk("cluster", "catapult", 3, "Scattershot", "Each impact scatters three smaller stones into the crowd.")
perk("quake", "catapult", 1, "Earthshaker", "Impacts slow foes and crack 30% of their armor.")
perk("echo", "mage", 3, "Arcane Echo", "Every third cast strikes twice.")
perk("snare", "mage", 1, "Rune Snare", "Magic slows every foe it hits by 25%.")
perk("wildfire", "alchemist", 3, "Wildfire", "Foes that die burning, poisoned or inside a plague cloud explode.")
perk("flak", "alchemist", 2, "Skyburst", "Alchemists can hit flyers. Flasks burst wider and hit 40% harder.")
perk("skewer", "ballista", 3, "Skewer", "Bolts punch through into a second foe for 40% damage.")
perk("execute", "ballista", 3, "Headsman", "Ballistas finish off any foe left under 15% health.")
perk("drums", "banner", 2, "War Drums", "Banners reach 20% further and guard nearby towers from stuns.")
perk("comets", None, 3, "Twin Comets", "Meteor holds a second charge and recharges 25% faster.")
perk("crater", None, 2, "Scorched Earth", "Meteor stuns foes and leaves the ground burning.")
perk("aegis", None, 1, "Aegis of Dawn", "Guard is free, lasts longer and raises fallen soldiers.")
perk("chest", None, 0, "War Chest", "Begin every battle with 100 more gold.")
perk("bane", None, 3, "Dragonbane", "Deal 20% more damage to bosses and elites.")

# ---------- economy ----------

ECON = dict(
    wave=4,          # renown per wave cleared, win or lose
    wave_step=0.5,   # added per wave for each stage further along
    win=20,          # for winning
    win_step=3,
    first=40,        # first clear of a stage
    first_step=10,
    star=15,         # each new star
    trial=60,        # first clear of a challenge
    trial_step=10,
    legend_wave=8,   # per Legendary wave cleared
    legend_win=400,
)

# ---------- tuning ----------
# Health scales found with `blood run --release main -- stages`.
# Per stage: (campaign, heroic, iron, boss or champion).
TUNE = {s["key"]: [1.0, 1.0, 1.0, 1.0] for s in STAGES}
TUNE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "camptune.json")
LEGEND = dict(waves=15, lives=15, gold=300, hp=[2.4, 2.3, 2.6], boss=1.0, ramp=0.0)
TRIMS = {}
KITS = []
if os.path.exists(TUNE_FILE):
    with open(TUNE_FILE) as f:
        _t = json.load(f)
    TRIMS.update(_t.get("trims", {}))
    KITS = _t.get("kits", [])
    TUNE.update(_t.get("stages", {}))
    LEGEND.update(_t.get("legend", {}))
    ECON.update(_t.get("econ", {}))
    TIER_COST = _t.get("cost", TIER_COST)


def price(u):
    return int(round(TIER_COST[u["tier"]] * u["cost"] / 10.0) * 10)


def whole(v):
    return int(v + 0.5)


# Mirrors of HEROIC_WAVES, IRON_WAVES and friends in campaign.blood.
TRIALS = [dict(key="story", waves=0, lives=20), dict(key="heroic", waves=6, lives=10), dict(key="iron", waves=4, lives=10)]


def rewards(i, s):
    """Renown of a won battle and of its first clear, as campaign.blood pays it."""
    e = ECON
    out = []
    for v, t in enumerate(TRIALS):
        waves = t["waves"] or s["waves"]
        per = (e["wave"] + e["wave_step"] * i) * (1 if v == 0 else 2)
        win = whole(per * waves + e["win"] + e["win_step"] * i)
        first = whole(e["first"] + e["first_step"] * i) if v == 0 else whole(e["trial"] + e["trial_step"] * i)
        out.append([win, first])
    return out


def trial_foes(s):
    """Iron challenges send no flyers the two towers cannot answer."""
    iron = set(s["iron"])
    foes = [f for f in s["foes"] if f not in FLYERS or iron & {"archer", "ballista", "mage"}]
    return [f for f in foes if f != "wyvern" or iron & {"archer", "ballista"}]


def mask(names, table):
    m = 0
    for n in names: m |= 1 << table.index(n)
    return m


def lit(v):
    s = f"{float(v):.4f}".rstrip("0")
    return s + "0" if s.endswith(".") else s


def check():
    owned = set(START)
    seen = set()
    for i, s in enumerate(STAGES):
        if s["unlock"]: owned.add(s["unlock"])
        assert set(s["iron"]) <= owned, s["key"]
        assert set(s["fresh"]) <= set(s["foes"]) and not set(s["fresh"]) & seen, s["key"]
        assert set(s["foes"]) - set(s["fresh"]) <= seen, s["key"]
        seen |= set(s["fresh"])
        sky = s["hero"] is not None or s["lay"][4] == "1"
        assert sky or not set(s["foes"]) & FLYERS, s["key"]
        assert (s["hero"] is None) != (s["champ"] is None), s["key"]
        assert (s["hero"] is not None) == (i % 4 == 3)
    assert owned == set(TOWERS) and seen == set(FOES) - {"dragon"}
    assert len(UPGRADES) <= 60


def render_blood():
    check()
    o = ["namespace td\n\n// Generated by tools/gen_roster.py from tools/campdefs.py. Do not edit.\n"]
    c = [f"pub const STAGES: u32 = {len(STAGES)}", f"pub const START_TOWERS: u32 = {mask(START, TOWERS)}",
         f"pub const UPGRADES: u32 = {len(UPGRADES)}", f"pub const ARMORY_TIERS: u32 = {len(TIERS)}"]
    c += [f"pub const U_{u['key'].upper()}: u32 = {i}" for i, u in enumerate(UPGRADES) if not u["branch"]]
    for k, v in ECON.items():
        c.append(f"pub const R_{k.upper()}: f32 = {lit(v)}")
    c += [f"pub const LEGEND_WAVES: u32 = {LEGEND['waves']}", f"pub const LEGEND_LIVES: u32 = {LEGEND['lives']}",
          f"pub const LEGEND_GOLD: u32 = {LEGEND['gold']}", f"pub const LEGEND_BOSS: f32 = {lit(LEGEND['boss'])}",
          f"pub const LEGEND_RAMP: f32 = {lit(LEGEND['ramp'])}"]
    o.append("\n".join(c) + "\n")
    fields = [("hero", "i32", "-1"), ("seed", "u64", "0"), ("lay", "u32", "0"), ("plots", "u32", "14"), ("steps", "i32", "13"),
              ("biome", "u8", "0"), ("waves", "u32", "10"), ("v0", "f32", "1.0"), ("v1", "f32", "20.0"),
              ("foes", "u32", "0"), ("fresh", "u32", "0"), ("champ", "u8", "0"), ("lead", "u8", "255"), ("unlock", "u8", "255"),
              ("weather", "u8", "0"), ("late", "u8", "0"), ("elite", "f32", "0.0"), ("gold", "u32", "0"), ("iron", "u32", "0"),
              ("hp", "f32", "1.0"), ("heroic", "f32", "1.0"), ("irons", "f32", "1.0"), ("boss", "f32", "1.0")]
    o.append("@derive(Copy)\npub struct StageDef {\n" + "".join(f"    pub {f}: {t} = {d}\n" for f, t, d in fields) + "}\n")
    arms = ""
    for i, s in enumerate(STAGES):
        t = TUNE[s["key"]]
        v = dict(hero=-1 if s["hero"] is None else s["hero"], seed=s["seed"], lay=sum(1 << j for j, ch in enumerate(s["lay"]) if ch == "1"),
                 plots=s["plots"], steps=s["steps"], biome=s["biome"], waves=s["waves"], v0=lit(s["span"][0]), v1=lit(s["span"][1]),
                 foes=mask(s["foes"], FOES), fresh=mask(s["fresh"], FOES), champ=FOES.index(s["champ"]) if s["champ"] else 0,
                 lead=FOES.index(s["lead"]) if s["lead"] else 255, unlock=TOWERS.index(s["unlock"]) if s["unlock"] else 255,
                 weather=WEATHER.index(s["weather"]), late=WEATHER.index(s["late"]), elite=lit(s["elite"]), gold=s["gold"],
                 iron=mask(s["iron"], TOWERS), hp=lit(t[0]), heroic=lit(t[1]), irons=lit(t[2]), boss=lit(t[3]))
        arms += f"        {i} => StageDef {{ " + ", ".join(f"{f}: {v[f]}" for f, _, _ in fields) + " },\n"
    o.append(f"pub fn stage_def(i: u32) -> StageDef {{\n    match i {{\n{arms}        _ => StageDef {{}},\n    }}\n}}\n")
    arms = ""
    for i, s in enumerate(STAGES):
        for v, trims in enumerate(TRIMS.get(s["key"], [])):
            arms += "".join(f"        {(i * 4 + v) * 100 + w} => {lit(x)},\n" for w, x in enumerate(trims, 1) if abs(x - 1) > 0.005)
    o.append(f"// per wave health corrections found by the simulation\npub fn quest_trim(stage: u32, variant: u8, wave: u32) -> f32 {{\n    match (stage * 4 + variant.to_u32()) * 100 + wave {{\n{arms}        _ => 1.0,\n    }}\n}}\n")
    arms = "".join(f"        {i} => [{', '.join(str(FOES.index(f)) for f in s['fresh'])}],\n" for i, s in enumerate(STAGES) if s["fresh"])
    o.append(f"// monsters that debut on a stage, in order\npub fn stage_fresh(i: u32) -> Vec<u8> {{\n    match i {{\n{arms}        _ => [],\n    }}\n}}\n")
    o.append("@derive(Copy)\npub struct UpgradeDef {\n    pub tower: u8 = 255\n    pub tier: u32 = 0\n    pub cost: u32 = 0\n}\n")
    arms = "".join(f"        {i} => UpgradeDef {{ tower: {TOWERS.index(u['tower']) if u['tower'] else 255}, tier: {u['tier']}, cost: {price(u)} }},\n" for i, u in enumerate(UPGRADES))
    o.append(f"pub fn upgrade_def(i: u32) -> UpgradeDef {{\n    match i {{\n{arms}        _ => UpgradeDef {{}},\n    }}\n}}\n")
    arms = "".join(f"        {i} => {t[1]},\n" for i, t in enumerate(TIERS))
    o.append(f"// stars that open each tier of the armory\npub fn tier_stars(t: u32) -> u32 {{\n    match t {{\n{arms}        _ => 999,\n    }}\n}}\n")
    arms = "".join(f"        {i} => {k},\n" for i, k in enumerate(KITS))
    o.append(f"// upgrades a typical player owns on reaching each stage\npub fn stage_kit(i: u32) -> u32 {{\n    match i {{\n{arms}        _ => i * 3 / 2,\n    }}\n}}\n")
    arms = "".join(f"        {i} => {lit(h)},\n" for i, h in enumerate(LEGEND["hp"]))
    o.append(f"pub fn legend_hp(map_id: u32) -> f32 {{\n    match map_id {{\n{arms}        _ => 1.0,\n    }}\n}}\n")
    return "\n".join(o)


def render_js():
    check()
    j = lambda v: json.dumps(v, separators=(",", ":"))
    idx = lambda n, t: t.index(n) if n else -1
    stages = []
    for i, s in enumerate(STAGES):
        stages.append(dict(key=s["key"], name=s["name"], twist=s["twist"], region=i // 4, waves=s["waves"],
                           hero=-1 if s["hero"] is None else s["hero"], boss=s["hero"] is not None,
                           foes=[FOES.index(f) for f in s["foes"]] + ([5] if s["hero"] is not None else []),
                           fresh=[FOES.index(f) for f in s["fresh"]], champ=idx(s["champ"], FOES), unlock=idx(s["unlock"], TOWERS),
                           weather=WEATHER.index(s["weather"] if s["weather"] != "clear" else s["late"]),
                           iron=[TOWERS.index(t) for t in s["iron"]], at=s["at"], biome=s["biome"],
                           ironFoes=[FOES.index(f) for f in trial_foes(s)], pay=rewards(i, s),
                           warlord=FOES.index(s["champ"] or ["knight", "ram", "troll"][s["hero"]])))
    ups = []
    for u in UPGRADES:
        d = dict(key=u["key"], tower=idx(u["tower"], TOWERS), branch=u["branch"], tier=u["tier"], cost=price(u))
        if not u["branch"]: d.update(name=u["name"], text=u["text"])
        ups.append(d)
    lines = ["// Generated by tools/gen_roster.py from tools/campdefs.py. Do not edit.",
             f"export const START_TOWERS = {j([TOWERS.index(t) for t in START])};",
             f"export const REGIONS = {j(REGIONS)};",
             f"export const TIERS = {j([dict(name=n, stars=s) for n, s in TIERS])};",
             f"export const ECON = {j(ECON)};",
             f"export const ROAD = {j(ROAD)};",
             f"export const TRIALS = {j(TRIALS)};",
             f"export const LEGEND = {j(dict(waves=LEGEND['waves'], lives=LEGEND['lives'], at=list(LEGEND_AT)))};",
             "export const STAGES = ["] + [f"  {j(s)}," for s in stages] + ["];", "export const UPGRADES = ["] + [f"  {j(u)}," for u in ups] + ["];", ""]
    return "\n".join(lines)
