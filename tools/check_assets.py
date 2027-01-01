#!/usr/bin/env python3
"""Stdlib checks for shipped assets: precache entries exist, painted art is
precached, layouts.blood is current, and game copy has no long dashes."""
import glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
sys.path.insert(0, os.path.join(ROOT, "tools", "art"))
sys.dont_write_bytecode = True
import gen_layout  # noqa: E402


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
    for pattern in ("assets/v3/**/*.*", "ui/v3/*", "*.js"):
        for path in glob.glob(os.path.join(WEB, pattern), recursive=True):
            url = "/" + os.path.relpath(path, WEB)
            if url not in listed:
                errors.append(f"{url} is not precached in sw.js")

    sprites = json.loads(read("web/assets/v3/atlas.json"))["sprites"]
    art = read("web/art3.js")
    towers, enemies = art.split("ENEMY_ART")[0], art.split("ENEMY_ART")[1]
    need = [f"{k}-{t}" for k in re.findall(r'key: "(\w+)"', towers) for t in range(3)]
    need += re.findall(r'key: "(\w+)"', enemies)
    need += re.findall(r'"(fx-[a-z]+[0-9]?)"(?! \+)', read("web/painted.js"))
    errors += [f"atlas lacks sprite {k}" for k in sorted(set(need)) if k not in sprites]
    for map_id in re.findall(r'id: "(\w+)"', art):
        for suffix in (".webp", "-lo.webp", "-water.png"):
            if not os.path.isfile(f"{WEB}/assets/v3/{map_id}{suffix}"):
                errors.append(f"missing map art {map_id}{suffix}")

    if gen_layout.render() != read("layouts.blood"):
        errors.append("layouts.blood is stale: run python3 tools/art/gen_layout.py")

    for path in glob.glob(os.path.join(WEB, "*.js")) + [os.path.join(WEB, "index.html")]:
        rel = os.path.relpath(path, ROOT)
        if re.search("[\u2013\u2014]", read(rel)):
            errors.append(f"{rel} contains an em or en dash")

    if errors:
        sys.exit("\n".join(errors))
    print("assets ok")


if __name__ == "__main__":
    main()
