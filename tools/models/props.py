#!/usr/bin/env python3
"""Build the static scenery of the 3D battlefield.

usage: blender -b --factory-startup --python tools/models/props.py -- [pack ...]
           [--only name,name] [--out DIR]

Each file in tools/models/scenery/ defines PROPS = {name: fn() -> Prop} and
becomes web/assets/v3/props/<pack>.glb: every prop of the pack as a named
mesh over one shared texture. See kit/props.py for the conventions.
--only builds a few props of a pack, for trying them out.

Dev-only tool. Built with Blender 5.2; the game ships the built files.

Points (Prop.mark): torch (open flame), smoke (chimney), window (lit at
dusk), light (warm pool on the ground), forge, glow (cold crystal light),
hub (where a turning part such as mill sails is mounted), door.
"""
import argparse, importlib, os, sys, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
OUT = os.path.join(ROOT, "web", "assets", "v3", "props")


def main():
    from kit import props
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("packs", nargs="*")
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--name", default="")
    a = ap.parse_args(argv)
    d = os.path.join(HERE, "scenery")
    packs = a.packs or sorted(f[:-3] for f in os.listdir(d) if f.endswith(".py") and not f.startswith("_"))
    only = [s for s in a.only.split(",") if s]
    for pack in packs:
        t0 = time.time()
        mod = importlib.import_module(f"scenery.{pack}")
        built = []
        for name, fn in mod.PROPS.items():
            if only and name not in only:
                continue
            P = fn()
            P.name = name
            built.append((P, props.bake_prop(P)))
        props.write_pack(built, os.path.join(a.out, (a.name or pack) + ".glb"), width=getattr(mod, "WIDTH", 2048) if not only else 1024)
        print(f"{pack} took {time.time() - t0:.0f} s")


try:
    main()
except Exception:
    traceback.print_exc()
    sys.stdout.flush()
    os._exit(1)
