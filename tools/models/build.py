#!/usr/bin/env python3
"""Build the rigged, animated models of the game: creatures and towers.

usage: blender -b --factory-startup --python tools/models/build.py -- [name ...]
           [--out DIR] [--blend DIR] [--jobs N]

Each file in tools/models/creatures/ defines build() -> Model. The result is
web/assets/v3/foes/<name>.glb: a glTF 2.0 skinned mesh with a baked texture
and one animation per clip. Each file in tools/models/towers/ defines
build(level) -> Tower for levels 0 to 4 (three tiers, then the two
specializations), written to web/assets/v3/towers/<family>-<level>.glb.
Name a family (`archer`) for all its levels or one level (`archer-3`).
Without names every creature is built; `towers` builds every tower.
--blend also saves the Blender scene of each model for inspection.

Dev-only tool. Built with Blender 5.2; the game ships the built files.

Conventions shared with web/foes3.js
  Clips: walk (loop), idle (loop), attack, hit, death.
    Optional: cast (a spell or the ram's blow), roar and breath (dragon),
    rise (played when summoned or reassembled; otherwise death runs backward).
  Clip meta:
    hit    = moment of impact in 0..1. In cast, roar and breath the part
             before `hit` fills the windup and the rest the release.
    stride = ground covered by one walk cycle, in model units. Without it
             the walk plays at its own pace.
    land   = moment a dying body hits the ground, in 0..1.
  Model meta:
    height = model units shown as the creature's height on screen.
    static = True for scenery, which needs no clips.
  Points (Model.point): mouth, cast, and on scenery muzzle, door, torch0,
  torch1. The game emits effects there.
  Flyers are modelled around the origin; the game lifts them, and lowers
  them to the ground as they die.

Towers (see kit/tower.py)
  All share one scale. The front is +y in model space.
  Clips: idle (loop), fire, build, upgrade, sell.
    fire     hit = moment the shot leaves. Before it is the windup.
    build    rises from the ground and ends at rest.
    upgrade  takes the place of the level below and ends at rest.
    sell     land = moment the wreck meets the ground.
  aim    bones the game turns about the vertical toward the target.
  tilt   bones under them that the game pitches, within `pitch` degrees.
  Points: muzzle (where shots leave), glow, fire, smoke, fizz, door, coins,
  numbered from 1 when there are several. `sizes` scales single effects.
"""
import argparse, importlib, json, os, subprocess, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
OUT = os.path.join(ROOT, "web", "assets", "v3", "foes")
TOWERS = os.path.join(ROOT, "web", "assets", "v3", "towers")


def families():
    d = os.path.join(HERE, "towers")
    return sorted(f[:-3] for f in os.listdir(d) if f.endswith(".py") and not f.startswith("_")) if os.path.isdir(d) else []


def expand(todo):
    out = []
    for n in todo:
        for k in (families() if n == "towers" else [n]):
            out += [f"{k}-{i}" for i in range(5)] if k in families() else [k]
    return out


def names():
    d = os.path.join(HERE, "creatures")
    return sorted(f[:-3] for f in os.listdir(d) if f.endswith(".py") and not f.startswith("_"))


def gl(p):
    """model space -> glTF space"""
    return [round(float(-p[0]), 4), round(float(p[2]), 4), round(float(p[1]), 4)]


def one(name, out, blend):
    import numpy as np
    from kit import bake, export
    t0 = time.time()
    bake.clear()
    if "-" in name:
        fam, lv = name.split("-")
        model = importlib.import_module(f"towers.{fam}").build(int(lv))
        model.name = name
        out = out or TOWERS
    else:
        model = importlib.import_module(f"creatures.{name}").build()
        out = out or OUT
    if model.meta.get("tower"):
        pass
    elif model.meta.get("static"):
        if "idle" not in model.clips:
            model.clip("idle", 0.5, lambda p, t: None, loop=True)
    else:
        for need in ("walk", "idle", "attack", "hit", "death"):
            assert need in model.clips, f"{name} lacks clip {need}"
    M = bake.bake(model)
    assert len(model.bones) <= 64, f"{name} has {len(model.bones)} bones, 64 at most"
    tower = model.meta.get("tower")
    if tower:
        for need in ("idle", "fire", "build", "upgrade", "sell"):
            assert need in model.clips, f"{name} lacks clip {need}"
    clips = bake.sample(model)

    # bounds over every clip, in glTF space, and the size at rest
    sub = np.arange(0, len(M["v"]), max(1, len(M["v"]) // (4000 if tower else 600)))
    v, J, W = M["v"][sub], M["j"][sub], M["w"][sub]
    heads = np.array([b.head for b in model.bones])
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    rest = None
    for cname, frames in clips.items():
        if tower and cname not in ("idle", "fire"):
            continue
        for k, fr in enumerate(frames[::2]):
            G, H = fr.world()
            P = np.zeros_like(v)
            for c in range(4):
                j = J[:, c]
                P += W[:, c, None] * (np.einsum("nij,nj->ni", G[j], v - heads[j]) + H[j])
            lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
            if cname == ("walk" if "walk" in clips else "idle") and k == 0:
                rest = (P.min(0), P.max(0))
    meta = {k: v for k, v in model.meta.items() if k != "ao_reach"}
    a, b = np.array(gl(lo)), np.array(gl(hi))
    extras = dict(meta)
    extras.setdefault("height", round(float(rest[1][2] - max(rest[0][2], 0)), 4))
    extras["bounds"] = [np.minimum(a, b).round(3).tolist(), np.maximum(a, b).round(3).tolist()]
    a, b = np.array(gl(rest[0])), np.array(gl(rest[1]))
    extras["body"] = [np.minimum(a, b).round(3).tolist(), np.maximum(a, b).round(3).tolist()]
    extras["clips"] = {n: dict(c.meta, dur=c.dur, loop=c.loop) for n, c in model.clips.items()}
    extras["upper"] = {b.name: b.upper for b in model.bones if b.upper}
    extras["points"] = {n: {"bone": b, "at": gl(p - model.at(b))} for n, (b, p) in model.points.items()}
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, name + ".glb")
    export.export(model, M, clips, extras, path, os.path.join(blend, name + ".blend") if blend else None)
    print(f"built {name}: {os.path.getsize(path) / 1024:.0f} KB in {time.time() - t0:.0f} s")


def main():
    import bpy
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--out", default="")
    ap.add_argument("--blend", default="")
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args(argv)
    todo = expand(a.names) or names()
    if a.blend:
        os.makedirs(a.blend, exist_ok=True)
    if a.jobs > 1 and len(todo) > 1:
        def run(n):
            cmd = [bpy.app.binary_path, "-b", "--factory-startup", "--python", os.path.abspath(__file__), "--", n] + (["--out", a.out] if a.out else [])
            if a.blend:
                cmd += ["--blend", a.blend]
            r = subprocess.run(cmd, capture_output=True, text=True)
            print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if "built " in l or "triangles" in l or r.returncode), flush=True)
            return r.returncode
        with ThreadPoolExecutor(a.jobs) as ex:
            if any(list(ex.map(run, todo))):
                sys.exit(1)
        return
    for n in todo:
        try:
            one(n, a.out, a.blend)
        except Exception:
            traceback.print_exc()
            sys.stdout.flush()
            os._exit(1)


main()
