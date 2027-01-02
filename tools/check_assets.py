#!/usr/bin/env python3
"""Stdlib checks for shipped assets: precache entries exist, painted art is
precached, generated sources are current, and game copy has no long dashes."""
import glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
sys.path.insert(0, os.path.join(ROOT, "tools", "art"))
sys.dont_write_bytecode = True
import campdefs  # noqa: E402
import gen_layout  # noqa: E402
import gen_roster  # noqa: E402
import kitdefs  # noqa: E402


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def main():
    errors = []
    sw = read("web/sw.js")
    listed = re.findall(r'"(/[^"]*)"', sw[sw.index("PRECACHE"):sw.index("];")])
    for url in listed:
        if url not in ("/", "/td.wasm") and not os.path.isfile(WEB + url):
            errors.append(f"sw.js precaches missing file {url}")
    for pattern in ("assets/v3/**/*.*", "ui/v3/**/*.*", "*.js"):
        for path in glob.glob(os.path.join(WEB, pattern), recursive=True):
            url = "/" + os.path.relpath(path, WEB)
            if url not in listed:
                errors.append(f"{url} is not precached in sw.js")

    sprites = json.loads(read("web/assets/v3/atlas.json"))["sprites"]
    art = read("web/art3.js")
    towers, units = art.split("ENEMY_ART", 1)
    tower_keys = re.findall(r'key: "(\w+)"', towers)
    foe_keys = re.findall(r'key: "(\w+)"', units.split("];")[0])
    if tower_keys != [t["key"] for t in gen_roster.TOWERS] or foe_keys != [e["key"] for e in gen_roster.ENEMIES]:
        errors.append("web/art3.js and tools/gen_roster.py list different rosters")
    need = [f"{k}-{t}" for k in tower_keys for t in range(5)]
    need += re.findall(r'key: "(\w+)"', units)
    code = "".join(read(f"web/{n}.js") for n in ("art3", "painted", "battle3", "field3", "rig3"))
    need += re.findall(r'"((?:fx|p|r)-[a-z]+[0-9]?)"(?! \+)', code)
    errors += [f"missing icon for {k}" for k in tower_keys if not os.path.isfile(f"{WEB}/assets/v3/icons/{k}.webp")]
    errors += [f"atlas lacks sprite {k}" for k in sorted(set(need)) if k not in sprites]
    for map_id in re.findall(r'id: "(\w+)"', art):
        for suffix in (".webp", "-lo.webp", "-water.png"):
            if not os.path.isfile(f"{WEB}/assets/v3/{map_id}{suffix}"):
                errors.append(f"missing map art {map_id}{suffix}")

    kit = json.loads(read("web/assets/v3/kit/kit.json"))
    errors += [f"kit lacks prop {p['key']}" for p in kitdefs.PROPS if p["key"] not in kit["props"]]
    errors += [f"kit lacks terrain {t}" for t in ("grass", "dirt", "stone", "water", "cliff") if t not in kit["terrain"]]
    errors += [f"missing boon icon {b[1]}" for b in kitdefs.BOONS if not os.path.isfile(f"{WEB}/ui/v3/boons/{b[1]}.webp")]
    errors += [f"missing weather icon {w[0]}" for w in kitdefs.WEATHER[1:] if not os.path.isfile(f"{WEB}/ui/v3/weather-{w[0]}.webp")]

    camp = read("web/camp3.js") + read("web/account3.js")
    icons = {u["key"] for u in campdefs.UPGRADES if not u["branch"]}
    icons |= set(re.findall(r'ic\("([\w-]+)"\)', camp)) | set(re.findall(r'icon: "([\w-]+)"', camp))
    errors += [f"missing campaign icon {k}" for k in sorted(icons) if not os.path.isfile(f"{WEB}/ui/v3/camp/{k}.webp")]
    errors += [f"missing stage art {s['key']}" for s in campdefs.STAGES if not os.path.isfile(f"{WEB}/assets/v3/realm/stages/{s['key']}.webp")]
    errors += [f"missing menu art {u}" for u in sorted(set(re.findall(r'(/assets/v3/realm/[\w-]+\.webp)', camp + read("web/styles.css")))) if not os.path.isfile(WEB + u)]

    shared = read("web/merge3.js")
    listed_ach = re.findall(r'"(\w+)"', re.search(r"ACHIEVEMENTS = \[(.*?)\]", shared).group(1))
    if listed_ach != re.findall(r'\{ id: "(\w+)", label:', read("web/game.js")):
        errors.append("ACHIEVEMENTS in web/merge3.js and web/game.js differ")
    if re.findall(r'"(\w+)"', re.search(r"MAP_KEYS = \[(.*?)\]", shared).group(1)) != re.findall(r'id: "(\w+)"', art):
        errors.append("MAP_KEYS in web/merge3.js and the maps in web/art3.js differ")

    rules = read("campaign.blood")
    const = lambda name: float(re.search(rf"const {name}: \w+ = ([\d.]+)", rules).group(1))
    for v, (waves, lives) in ((1, ("HEROIC_WAVES", "HEROIC_LIVES")), (2, ("IRON_WAVES", "IRON_LIVES"))):
        if (campdefs.TRIALS[v]["waves"], campdefs.TRIALS[v]["lives"]) != (const(waves), const(lives)):
            errors.append(f"TRIALS in tools/campdefs.py disagrees with {waves} or {lives} in campaign.blood")
    if (const("METEOR_CD"), const("METEOR_CD") / const("COMETS_HASTE"), const("AEGIS_CD"), const("AEGIS_WARD")) != (45, 36, 30, 15):
        errors.append("spell timings in campaign.blood changed: update meteorWait and paintSpells in web/camp3.js")

    if gen_layout.render() != read("layouts.blood"):
        errors.append("layouts.blood is stale: run python3 tools/art/gen_layout.py")

    for path, render in gen_roster.OUTPUTS.items():
        if render() != read(path):
            errors.append(f"{path} is stale: run python3 tools/gen_roster.py")

    for path in glob.glob(os.path.join(WEB, "*.js")) + [os.path.join(WEB, "index.html")]:
        rel = os.path.relpath(path, ROOT)
        if re.search("[\u2013\u2014]", read(rel)):
            errors.append(f"{rel} contains an em or en dash")

    if errors:
        sys.exit("\n".join(errors))
    print("assets ok")


if __name__ == "__main__":
    main()
