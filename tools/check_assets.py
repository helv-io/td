#!/usr/bin/env python3
"""Stdlib checks for shipped assets: the precache list is current, referenced
art and sound exist, generated sources are current, and game copy has no long
dashes."""
import glob, json, os, re, struct, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
sys.path.insert(0, os.path.join(ROOT, "tools", "art"))
sys.path.insert(0, os.path.join(ROOT, "tools", "audio"))
sys.dont_write_bytecode = True
import campdefs  # noqa: E402
import gen_layout  # noqa: E402
import gen_roster  # noqa: E402
import import_music  # noqa: E402
import kitdefs  # noqa: E402
import precache  # noqa: E402


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def check_audio(front):
    errors = []
    audio = os.path.join(WEB, "assets", "audio")
    sound = read("web/sound3.js")
    names = lambda table: re.findall(r'"(\w+)"', re.search(rf"export const {table} = \[(.*?)\];", sound, re.S).group(1))
    both = lambda base: [f"missing {os.path.relpath(base, WEB)}.{e}" for e in ("ogg", "m4a") if not os.path.isfile(f"{base}.{e}")]

    effects, loops = names("EFFECTS"), names("LOOPS")
    asked = set(re.findall(r'sfx\??\.?\("(\w+)"', front))
    asked |= set(re.findall(r': "(\w+)"', re.search(r"const ACT_SOUND = \{(.*?)\};", front, re.S).group(1)))
    asked |= set(re.findall(r'\}, "(\w+)"\);', read("web/game.js")))
    errors += [f"sound effect {n} is not in EFFECTS in web/sound3.js" for n in sorted(asked - set(effects))]
    if os.path.isfile(f"{audio}/fx/sfx.json"):
        bank = json.loads(read("web/assets/audio/fx/sfx.json"))
        errors += both(f"{audio}/fx/sfx") + both(f"{audio}/fx/amb")
        errors += [f"sfx.json lacks effect {n}" for n in effects if not bank["cues"].get(n, {}).get("clips")]
        errors += [f"sfx.json lacks loop {n}" for n in loops if n not in bank.get("loops", {})]
        errors += [f"sfx.json holds unused effect {n}" for n in bank["cues"] if n not in effects]
    else:
        errors.append("missing web/assets/audio/fx/sfx.json")

    music = json.loads(read("web/assets/audio/music/music.json"))
    table = import_music.cues()
    if len(table) != 12:
        errors.append("could not read the twelve cues of CUES in web/sound3.js")
    errors += [f"music.json lists unknown cue {n}" for n in music["cues"] if n not in table]
    for n in table:
        if n in music["cues"]:
            errors += both(f"{audio}/music/{n}")
        else:
            errors.append(f"music cue {n} is not in music.json: run python3 tools/audio/import_music.py")
    return errors


def glb_meta(path):
    """The notes tools/models/build.py leaves in a model, and its clip names."""
    with open(path, "rb") as f:
        head = f.read(20)
        if head[:4] != b"glTF":
            return None, []
        doc = json.loads(f.read(struct.unpack_from("<I", head, 12)[0]))
    meta = next((json.loads(n["extras"]["td"]) for n in doc.get("nodes", []) if "td" in n.get("extras", {})), None)
    return meta, [a["name"] for a in doc.get("animations", [])]


def glb_meshes(path):
    with open(path, "rb") as f:
        head = f.read(20)
        if head[:4] != b"glTF":
            return []
        doc = json.loads(f.read(struct.unpack_from("<I", head, 12)[0]))
    return [m.get("name") for m in doc.get("meshes", [])]


def check_world(towers):
    """Tower models and the scenery packs of the 3D battlefield."""
    errors = []
    for k in towers:
        if not os.path.isfile(f"{ROOT}/tools/models/towers/{k}.py"):
            errors.append(f"missing source tools/models/towers/{k}.py")
        for level in range(5):
            name = f"{k}-{level}"
            path = f"{WEB}/assets/v3/towers/{name}.glb"
            if not os.path.isfile(path):
                errors.append(f"missing model {name}: run tools/models/build.py")
                continue
            meta, clips = glb_meta(path)
            if not meta:
                errors.append(f"{name}.glb is not a model built by tools/models/build.py")
            else:
                errors += [f"{name}.glb lacks clip {c}" for c in ("idle", "fire", "build", "upgrade", "sell") if c not in clips]
    have = set()
    for pack in re.findall(r'"(\w+)"', re.search(r"export const PACKS = \[(.*?)\]", read("web/props3.js")).group(1)):
        path = f"{WEB}/assets/v3/props/{pack}.glb"
        if not os.path.isfile(f"{ROOT}/tools/models/scenery/{pack}.py"):
            errors.append(f"missing source tools/models/scenery/{pack}.py")
        if not os.path.isfile(path):
            errors.append(f"missing scenery {pack}: run tools/models/props.py")
            continue
        have |= set(glb_meshes(path))
    land = read("web/land3.js")
    stand = dict(re.findall(r'(\w+): \[("[^\]]*)\]', re.search(r"const STAND = \{(.*?)\n\};", land, re.S).group(1)))
    want = {n for v in stand.values() for n in re.findall(r'"(\w+)"', v)}
    want |= set(re.findall(r'(?:scene|sc)\.put\("(\w+)"', "".join(read(f"web/{n}.js") for n in ("painted", "field3", "battle3"))))
    want |= {"castle", "cave", "camp", "bridge", "bridge_long", "sails", "chest", "chest_open"}
    errors += [f"no scenery model {n}" for n in sorted(want - have)]
    errors += [f"web/land3.js has no model for prop {p['key']}" for p in kitdefs.PROPS if p["key"] not in stand and p["key"] not in ("castle", "cave", "camp", "copse", "pines")]
    return errors


def check_models(units):
    errors = []
    show = read("web/show3.js")
    props = set(re.findall(r'"(dio_\w+)"', show))
    for k in sorted(set(units) | props):
        path = f"{WEB}/assets/v3/foes/{k}.glb"
        if not os.path.isfile(f"{ROOT}/tools/models/creatures/{k}.py"):
            errors.append(f"missing source tools/models/creatures/{k}.py")
        if not os.path.isfile(path):
            errors.append(f"missing model {k}: run tools/models/build.py")
            continue
        meta, clips = glb_meta(path)
        if not meta:
            errors.append(f"{k}.glb is not a model built by tools/models/build.py")
        elif k not in props:
            errors += [f"{k}.glb lacks clip {c}" for c in ("walk", "idle", "attack", "hit", "death") if c not in clips]
    regions = re.findall(r'"(\w+)"', re.search(r"export const REGIONS = \[(.*?)\]", show).group(1))
    for r in regions:
        errors += [f"missing diorama art {p}-{r}.webp" for p in ("ground", "side", "back") if not os.path.isfile(f"{WEB}/assets/v3/dio/{p}-{r}.webp")]
    return errors


def main():
    errors = []
    sw = read("web/sw.js")
    if precache.render(sw) != sw:
        errors.append("the precache list in web/sw.js is stale: run python3 tools/precache.py")

    pages = [os.path.relpath(p, ROOT) for p in sorted(glob.glob(os.path.join(WEB, "*.js")) + glob.glob(os.path.join(WEB, "*.html")))]
    front = "".join(read(p) for p in pages if p != "web/sw.js") + "".join(read(os.path.relpath(p, ROOT)) for p in sorted(glob.glob(os.path.join(WEB, "*.css"))))
    used = set(re.findall(r'(/(?:assets|ui|icons|fonts)/[\w/.-]+\.(?:webp|png|jpg|json|woff2))', front))
    used |= set(re.findall(r'"src": "([^"]+)"', read("web/manifest.webmanifest")))
    errors += [f"missing file {u}" for u in sorted(used) if not os.path.isfile(WEB + u)]

    version = re.search(r'version: "([\d.]+)"', read("package.blood")).group(1)
    if f'VERSION = "{version}"' not in read("web/menu3.js") or f'VERSION = "td-v{version}' not in sw:
        errors.append(f"VERSION in web/menu3.js and web/sw.js must match {version} in package.blood")

    sprites = json.loads(read("web/assets/v3/atlas.json"))["sprites"]
    art = read("web/art3.js")
    towers, units = art.split("ENEMY_ART", 1)
    tower_keys = re.findall(r'key: "(\w+)"', towers)
    foe_keys = re.findall(r'key: "(\w+)"', units.split("];")[0])
    if tower_keys != [t["key"] for t in gen_roster.TOWERS] or foe_keys != [e["key"] for e in gen_roster.ENEMIES]:
        errors.append("web/art3.js and tools/gen_roster.py list different rosters")
    need = [f"{k}-{t}" for k in tower_keys for t in range(5)]
    need += foe_keys + re.findall(r'key: "(\w+)"', re.search(r"LOOT_ART = \[(.*?)\];", units).group(1))
    errors += check_models(re.findall(r'key: "(\w+)"', units))
    errors += check_world(tower_keys)
    code = "".join(read(p) for p in pages if p.endswith(".js"))
    need += re.findall(r'"(?:a/)?((?:fx|p)-[a-z]+[0-9]?)"(?! \+)', code)
    errors += [f"missing icon for {k}" for k in tower_keys if not os.path.isfile(f"{WEB}/assets/v3/icons/{k}.webp")]
    errors += [f"atlas lacks sprite {k}" for k in sorted(set(need)) if k not in sprites]
    for map_id in re.findall(r'id: "(\w+)"', art):
        if not os.path.isfile(f"{WEB}/assets/v3/previews/{map_id}.webp"):
            errors.append(f"missing map preview {map_id}: run tools/models/mapstills.mjs")

    errors += [f"missing overworld file {n}: run tools/art/realm.py" for n in ("land.webp", "cliffs.webp", "relief.bin") if not os.path.isfile(f"{WEB}/assets/v3/realm/{n}")]

    kit = json.loads(read("web/assets/v3/kit/kit.json"))
    errors += [f"kit lacks terrain {t}" for t in ("grass", "dirt", "stone", "water", "cliff") if t not in kit["terrain"]]
    errors += [f"missing boon icon {b[1]}" for b in kitdefs.BOONS if not os.path.isfile(f"{WEB}/ui/v3/boons/{b[1]}.webp")]
    errors += [f"missing weather icon {w[0]}" for w in kitdefs.WEATHER[1:] if not os.path.isfile(f"{WEB}/ui/v3/weather-{w[0]}.webp")]

    camp = read("web/camp3.js") + read("web/account3.js") + read("web/menu3.js")
    icons = {u["key"] for u in campdefs.UPGRADES if not u["branch"]}
    icons |= set(re.findall(r'ic\("([\w-]+)"\)', camp)) | set(re.findall(r'icon: "([\w-]+)"', camp))
    for pair in re.findall(r'ic\([^()"]*\? "([\w-]+)" : "([\w-]+)"\)', camp):
        icons |= set(pair)
    errors += [f"missing campaign icon {k}" for k in sorted(icons) if not os.path.isfile(f"{WEB}/ui/v3/camp/{k}.webp")]
    errors += [f"missing stage art {s['key']}" for s in campdefs.STAGES if not os.path.isfile(f"{WEB}/assets/v3/realm/stages/{s['key']}.webp")]

    shared = read("web/merge3.js")
    listed_ach = re.findall(r'"(\w+)"', re.search(r"ACHIEVEMENTS = \[(.*?)\]", shared).group(1))
    deeds = read("web/deeds3.js")
    deed_ids = re.findall(r'(?:add\(|\[)"([^"]+)", [CREL], "', deeds)
    errors += [f"achievement {k} of ACHIEVEMENTS in web/merge3.js is missing from web/deeds3.js" for k in listed_ach if k not in deed_ids]
    errors += [f"achievement id {k} must be [a-z0-9_]" for k in deed_ids if not re.fullmatch(r"[a-z0-9_]+", k)]
    if len(set(deed_ids)) != len(deed_ids):
        errors.append("web/deeds3.js repeats an achievement id")
    if re.findall(r'"(\w+)"', re.search(r"MAP_KEYS = \[(.*?)\]", shared).group(1)) != re.findall(r'id: "(\w+)"', art):
        errors.append("MAP_KEYS in web/merge3.js and the maps in web/art3.js differ")

    rules = read("campaign.blood")
    const = lambda name: float(re.search(rf"const {name}: \w+ = ([\d.]+)", rules).group(1))
    for v, (waves, lives) in ((1, ("HEROIC_WAVES", "HEROIC_LIVES")), (2, ("IRON_WAVES", "IRON_LIVES"))):
        if (campdefs.TRIALS[v]["waves"], campdefs.TRIALS[v]["lives"]) != (const(waves), const(lives)):
            errors.append(f"TRIALS in tools/campdefs.py disagrees with {waves} or {lives} in campaign.blood")
    if (const("METEOR_CD"), const("METEOR_CD") / const("COMETS_HASTE"), const("AEGIS_CD"), const("AEGIS_WARD")) != (45, 36, 30, 15):
        errors.append("spell timings in campaign.blood changed: update meteorWait and paintSpells in web/camp3.js")

    battle = read("battle.blood")
    if "V3_BREAK: f32 = 14.0" not in battle or "(g.countdown * 2.0)" not in battle:
        errors.append("the early call bonus in battle.blood changed: update paintWave in web/game.js")

    errors += check_audio(front)

    if gen_layout.render() != read("layouts.blood"):
        errors.append("layouts.blood is stale: run python3 tools/art/gen_layout.py")

    for path, render in gen_roster.OUTPUTS.items():
        if render() != read(path):
            errors.append(f"{path} is stale: run python3 tools/gen_roster.py")

    for rel in pages:
        if re.search("[\u2013\u2014]", read(rel)):
            errors.append(f"{rel} contains an em or en dash")

    if errors:
        sys.exit("\n".join(errors))
    print("assets ok")


if __name__ == "__main__":
    main()
