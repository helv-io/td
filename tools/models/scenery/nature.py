"""The nature pack: trees, bushes and ground cover. See tools/models/props.py."""
import math
import numpy as np
from scenery._nature import *

WIDTH = 2048

# ---------------------------------------------------------------- palettes
# Given as they should look on screen, from deep shade to full sun.
GREEN = seen(["#0e2020", "#152c24", "#1e3c26", "#2e5228", "#4a6c2a", "#72882f", "#a0a83a", "#d0c858"], d1=0.6)
GREEN2 = seen(["#10201c", "#1a2c20", "#283e22", "#3c5426", "#5c6e28", "#868a2e", "#b0a838", "#d8c456"], d1=0.6)
LIME = seen(["#2a2c10", "#3c3e12", "#565414", "#76721a", "#9a9020", "#c0ae2a", "#e0c83a", "#f8e25c"], d1=0.6)
LIME2 = seen(["#222c12", "#323e14", "#485418", "#62701c", "#848c22", "#a8aa2a", "#cac638", "#e8e058"], d1=0.6)
ORANGE = seen(["#3a1208", "#561c0a", "#762a0c", "#9a3e10", "#be5816", "#de761e", "#f8982e", "#ffba4a"], d1=0.6)
ORANGE2 = seen(["#3a0e08", "#56160a", "#78220c", "#9e3410", "#c24c14", "#e2681c", "#fa8a2a", "#ffac44"], d1=0.6)
RED = seen(["#260a0c", "#3a0e10", "#501214", "#6c1a18", "#8c221c", "#b03022", "#d0462e", "#ea6440"], d1=0.6)
RED2 = seen(["#2a0c0a", "#40100e", "#5a1812", "#782016", "#9a2c1a", "#bc3e20", "#da542c", "#f0743e"], d1=0.6)
GOLD = seen(["#3e2a08", "#5c400a", "#805c0e", "#a67a12", "#c89a18", "#e6b824", "#f8d03c", "#ffe868"], d1=0.6)
GOLD2 = seen(["#3c2608", "#5c3a0a", "#80540c", "#a67010", "#c89016", "#e6ac20", "#f8c434", "#ffdc5c"], d1=0.6)


def green():
    return Leaves("green", "oak", "oak", GREEN, GREEN2)


def lime():
    return Leaves("lime", "birch", "birch", LIME, LIME2, nb=2, nt=2, body=dict(scale=1.75, cover=0.75))


def autumn(name):
    P, P2 = {"orange": (ORANGE, ORANGE2), "red": (RED, RED2), "gold": (GOLD, GOLD2)}[name]
    return Leaves(name, "maple", "maple", P, P2, nb=2, nt=2, body=dict(scale=1.6, gap=1.3, cover=0.7, halo=0.13))


def bark():
    return tile("bark", bark_tile)


# ---------------------------------------------------------------- broadleaf trees
def broadleaf(name, seed, L, clumps, size=(2.1, 2.2), limit=450, fork=0.6, girth=0.15, lean=(0.03, 0.02), boughs=5,
              wood=None, tn=None, em=None, hue=0.07, sway=0.5, roots=4, core=1.05, tint=(1, 1, 1), woodtint=(1, 1, 1),
              axis=(1, 0.4, 1), reach=0.45, **kw):
    B = Build(name, seed)
    rng = B.rng
    K = Crown(clumps)
    bk = wood or bark()
    zc = K.centre[2]
    zlo = (K.c[:, 2] - K.r[:, 2]).min()
    sw = swayf(zlo - 0.25, zc + K.radius[2], sway)
    wt = np.asarray(woodtint, float)
    sh = lambda v: (1 - 0.5 * sstep(zlo - 0.2, zc, v[:, 2]))[:, None] * wt
    top = K.c[np.argmax(K.c[:, 2])]
    at = stem(B, bk, [(0, 0, 0), (lean[0] * 0.6, lean[1] * 0.6, fork * 0.4), (lean[0], lean[1], fork),
                      (lean[0] * 0.7, lean[1], (fork + zc) / 2), top * [0.6, 0.6, 1] - UP * 0.1],
              [girth, girth * 0.82, girth * 0.74, girth * 0.5, girth * 0.2], shade=sh, roots=roots, sway=sw, reach=reach)
    order = [i for i in np.argsort(K.c[:, 2]) if np.hypot(*K.c[i, :2]) > 0.3][:boughs]
    for i in order:
        c = K.c[i]; a = at(fork + rng.uniform(-0.1, 0.15))
        m = a + (c - a) * [0.5, 0.5, 0.35]
        bough(B, bk, [a - UP * 0.06, m, c], girth * 0.55, seg=3, shade=sh, sway=sw)
    Cs = Cards(B, K)
    if core:
        heart(Cs, L, 5, K.radius[0] * core)
    crownfill(Cs, L, limit - B.tris - Cs.tris, **kw)
    H = hues(rng, len(clumps), hue, axis) * np.asarray(tint, float)
    Cs.emit(toner(hues=H, **dict(dict(dark="#7288ac", lw=0.4, hw=0.15, hi=0.78), **(tn or {}))), sway=sw,
            **(em or dict(blend=0.5, lift=0.2)))
    return B.done(size, limit)


def layout(seed, rings, top, flat=0.76, jit=0.25, zj=0.09, extra=()):
    rng = np.random.default_rng(seed)
    cl = ring_layout(rng, rings, [(c, (r, r, r * flat)) for c, r in top], flat, jit, zj)
    return cl + [(V(c), V(r, r, r * flat)) for c, r in extra]


def oak():
    cl = layout(5, [(4, 0.42, 1.68, 0.43), (7, 0.7, 1.36, 0.42)], [((0.06, -0.04, 1.88), 0.45)], jit=0.2)
    return broadleaf("oak", 5, green(), cl)


def oak2():
    # lopsided: a high shoulder on one side and a low bough on the other
    cl = layout(8, [(4, 0.4, 1.62, 0.42), (6, 0.7, 1.36, 0.41)], [((0.25, 0.1, 1.88), 0.44), ((-0.2, -0.15, 1.74), 0.4)],
                zj=0.12, extra=[((-0.78, 0.35, 1.12), 0.36)])
    return broadleaf("oak2", 8, green(), cl, lean=(0.08, 0.03), fork=0.55, tint=(1.0, 0.97, 0.86), hue=0.09)


def birch():
    cl = layout(12, [(4, 0.36, 1.7, 0.38), (6, 0.62, 1.36, 0.37)], [((0.04, 0.05, 1.94), 0.4)], flat=0.82)
    return broadleaf("birch", 12, lime(), cl, (1.9, 2.2), girth=0.13, fork=0.65, tn=dict(dark="#a49a9c"),
                     axis=(0.6, 0.8, 0.5))


def grove():
    cl = layout(21, [(3, 0.3, 1.86, 0.38), (5, 0.52, 1.56, 0.38), (5, 0.58, 1.22, 0.36)], [((0.0, 0.03, 2.12), 0.38)],
                flat=0.85)
    return broadleaf("grove", 21, green(), cl, (1.8, 2.4), 400, girth=0.13, fork=0.6, boughs=4, n=4, cs=2.05,
                     tint=(0.93, 1.0, 0.97), aspect=0.95)


WARM = dict(dark="#a4849c")


def maple():
    cl = layout(31, [(4, 0.4, 1.68, 0.41), (7, 0.68, 1.34, 0.39)], [((-0.05, 0.05, 1.9), 0.43)], flat=0.8)
    return broadleaf("maple", 31, autumn("orange"), cl, (2.0, 2.2), girth=0.14, tn=WARM, axis=(0.3, 1, 0.5))


def maple2():
    cl = layout(37, [(4, 0.4, 1.66, 0.42), (6, 0.68, 1.32, 0.41)], [((0.12, -0.08, 1.9), 0.44)], flat=0.8, zj=0.11)
    return broadleaf("maple2", 37, autumn("red"), cl, (2.0, 2.2), girth=0.14, tn=WARM, axis=(0.3, 1, 0.8),
                     lean=(0.05, -0.03))


def maple3():
    cl = layout(41, [(3, 0.34, 1.74, 0.4), (5, 0.58, 1.5, 0.39), (5, 0.66, 1.22, 0.37)], [((0.0, 0.0, 1.96), 0.4)],
                flat=0.8)
    return broadleaf("maple3", 41, autumn("gold"), cl, (2.0, 2.2), girth=0.14, n=4, cs=2.05,
                     tn=dict(dark="#a8989c"), axis=(0.3, 1, 0.5))


# ---------------------------------------------------------------- conifers
PINE = seen(["#0a1c1c", "#122a24", "#1c3c2a", "#2c522c", "#4a6c2e", "#728834", "#9ca43e", "#c4be52"], d1=0.6)
PINE2 = seen(["#0c1c18", "#162a20", "#243e26", "#365428", "#566e2a", "#7e8a30", "#a8a43c", "#ccbc50"], d1=0.6)
FROST = seen(["#0c1a24", "#12262e", "#1a343a", "#24444a", "#34585a", "#4a6e6c"], d1=0.6)
FIRSNOW = pal(["#44587e", "#667aa2", "#8e9fc0", "#b4c2da", "#d4dce8", "#eef0f2"])


def needles_of(snow=False):
    """(boughs, skirt, leader) tiles of green or snow-laden fir."""
    if snow:
        kw = dict(snow=FIRSNOW, P=FROST, amt=0.92, reach=0.65)
        return ([tile(("sf", i), lambda i=i: frond(seed=i, **kw)) for i in range(2)],
                tile("sfb", lambda: skirt(seed=1, **kw)), tile("sfl", lambda: leader_tile(seed=2, snow=FIRSNOW, P=FROST)))
    return ([tile(("f", i), lambda i=i: colour(frond(seed=i), PINE, PINE2)) for i in range(2)],
            tile("fb", lambda: colour(skirt(seed=1), PINE, PINE2)),
            tile("fl", lambda: colour(leader_tile(seed=2), PINE, PINE2)))


SNOWY = dict(dark="#6478b0", tone0=0.2, bandtone=(0.0, 0.5), sway=0.3)


def firtree(name, seed, H, W, z0, tiers, snow=False, girth=0.1, **kw):
    B = Build(name, seed)
    F, C, Ld = needles_of(snow)
    wt = np.array([0.7, 0.72, 0.85]) if snow else np.array([0.85, 0.85, 0.85])
    stem(B, bark(), [(0, 0, 0), (0, 0, 0.5), (0, 0, 1.0)], [girth, girth * 0.8, girth * 0.5], roots=3, zs=(0.0, 0.15),
         shade=lambda v: (1 - 0.5 * sstep(0.1, z0 + 0.3, v[:, 2]))[:, None] * wt)
    spruce(B, F, C, tiers, H, W / 2, z0, leader=Ld, **dict(SNOWY if snow else {}, **kw))
    return B.done((W, H), 350)


SLIM = [(6, 6), (6, 6), (6, 6), (5, 5), (5, 5), (4, 4)]
FULL = [(7, 6), (7, 6), (6, 6), (5, 5), (5, 5), (4, 4)]
SLIMKW = dict(kinds=[7, 7, 7, 7, 4, 4], spire=(0.62, 0.22), crown=[(4, 0.0, 1.1, 0.85), (3, 0.28, 0.8, 1.0), (3, 0.55, 0.5, 1.1)],
              droop=(0.45, 0.8), fold=0.32)
FULLKW = dict(kinds=[7, 7, 7, 4, 4, 4], bulge=0.15, prof=0.8, wide=1.15, top=0.32, spire=(0.55, 0.25),
              crown=[(4, 0.0, 1.1, 0.85), (3, 0.28, 0.8, 0.95), (3, 0.55, 0.5, 1.05)], droop=(0.42, 0.78), fold=0.3)


def pine():
    return firtree("pine", 3, 2.6, 1.4, 0.42, SLIM, **SLIMKW)


def pine2():
    return firtree("pine2", 7, 2.3, 1.7, 0.4, FULL, girth=0.12, tint=(1.0, 0.98, 0.88), **FULLKW)


def snowpine():
    return firtree("snowpine", 11, 2.6, 1.45, 0.3, SLIM, True, **dict(SLIMKW, droop=(0.52, 0.85), arch=0.1))


def snowpine2():
    return firtree("snowpine2", 13, 2.3, 1.7, 0.28, FULL, True, girth=0.12, **dict(FULLKW, droop=(0.5, 0.82), arch=0.1))


def far_fir(name, seed, snow):
    B = Build(name, seed)
    F, C, Ld = needles_of(snow)
    v, f, uv, n = limb([(0, 0, -0.2), (0, 0, 0.8)], [0.12, 0.08], 3, tip=True)
    B.add(bark(), v, f, uv, n, 0.7, 0.0, 0.0)
    kw = dict(SNOWY, bandtone=(0.1, 0.7)) if snow else dict(bandtone=(0.0, 0.6))
    spruce(B, F, C, [(5, 5), (5, 5), (4, 4), (4, 4)], 2.5, 0.78, 0.3 if snow else 0.36, kinds=[2, 2, 2, 2],
           bandr=0.85, bandh=1.3, top=0.38, spire=(0.62, 0.28), spireseg=0, crown=[(3, 0.0, 1.0, 0.9), (3, 0.4, 0.6, 1.05)], leader=Ld,
           spirek=2, apexk=2, apexw=1.1, wide=1.2, droop=(0.55, 0.85), jit=0.08, rootw=0.7, tipw=0.85, **dict(kw, sway=0.25))
    return B.done((1.55, 2.5), 90)


# ---------------------------------------------------------------- frost birch
def frostbirch():
    B = Build("frostbirch", 17)
    rng = B.rng
    bk = tile("birchbark", birch_bark)
    cl = layout(17, [(3, 0.28, 1.74, 0.34), (5, 0.52, 1.42, 0.34), (4, 0.5, 1.12, 0.3)], [((0.02, 0.0, 2.0), 0.32)], flat=0.95,
                zj=0.1)
    K = Crown(cl)
    sw = swayf(0.7, 2.3, 0.4)
    sh = lambda v: (0.8 + 0.2 * sstep(0.0, 0.8, v[:, 2]))[:, None] * np.ones(3)
    at = stem(B, bk, [(0, 0, 0), (0.03, 0.01, 0.5), (0.0, 0.03, 1.1), (0.03, 0.0, 2.05)], [0.09, 0.072, 0.055, 0.02],
              roots=3, reach=0.35, flare=0.2, shade=sh, sway=sw, zs=(0.0, 0.12, 0.5))
    for i in range(5, len(cl)):
        c = K.c[i]
        a = at(max(0.65, c[2] - 0.4))
        m = a + (c - a) * [0.55, 0.55, 0.85]
        bough(B, bk, [a, m, c + UP * 0.08], 0.035, seg=3, shade=sh, sway=sw)
    side = [tile(("rime", i), lambda i=i: rime_tile(seed=i)) for i in range(2)]
    top = tile("rimet", lambda: rime_tile(seed=5, view="top"))
    Cs = Cards(B, K)
    for i in range(len(cl)):
        c, r = K.c[i], K.r[i]
        g = c * [1, 1, 0]
        az = math.atan2(g[1], g[0]) if i else rng.uniform(0, TAU)
        R = r[0]
        Cs.add(top, c + UP * r[2] * 0.25, norm(UP + g * 1.1), R * 2.0, i, kind="tent", bend=0.4, roll=rng.uniform(0, TAU))
        for o in (-0.75, 0.75) if i else (0, 2.1, 4.2):
            a = az + o + rng.uniform(-0.2, 0.2)
            Cs.add(pick(rng, side), c + dirn(a, 0) * R * 0.35, dirn(a, 0.5), R * 2.2, i, R * 2.1, "vee", 0.3,
                   rng.uniform(-0.2, 0.2))
        if i > 3:
            # one card across, so the spray keeps its body from the side
            Cs.add(pick(rng, side), c, dirn(az + math.pi / 2, 0.25), R * 2.0, i, R * 2.0, "kink", 0.3)
    Cs.emit(toner(dark="#a8b4d4", lw=0.4, hw=0.2, hi=0.75), blend=0.6, lift=0.4, sway=sw, ao=0.7)
    return B.done((1.7, 2.3), 300)


# ---------------------------------------------------------------- distant trees
def far_pine():
    return far_fir("far_pine", 3, False)


def far_snowpine():
    return far_fir("far_snowpine", 11, True)


def far_leaves(name):
    P, P2, st = {"green": (GREEN, GREEN2, "oak"), "orange": (ORANGE, ORANGE2, "maple"), "red": (RED, RED2, "maple")}[name]
    return Leaves("far" + name, "far" + st, st, P, P2, nb=2, nt=1, ns=0, nm=0, S=180,
                  body=dict(scale=1.25 if st == "oak" else 1.2, k=5, heart=0.65, spread=0.52, r=(0.42, 0.5), gap=1.35, fill=0.85))


def far_tree(name, seed, L, size, tn=None, axis=(1, 0.4, 1)):
    B = Build(name, seed)
    rng = B.rng
    cl = layout(seed, [(3, 0.34, 1.66, 0.46), (5, 0.54, 1.38, 0.46)], [((0.05, 0.0, 1.82), 0.48)], flat=0.8, jit=0.12, zj=0.06)
    K = Crown(cl)
    sw = swayf(0.8, 2.2, 0.3)
    v, f, uv, n = limb([(0, 0, -0.2), (0, 0, 1.3)], [0.17, 0.1], 4)
    B.add(bark(), v, f, uv, n, np.array([0.9] * 5 + [0.5] * 5)[:, None] * np.ones(3), 0.0, 0.0)
    Cs = Cards(B, K)
    heart(Cs, L, 3, 1.5, -0.35, spread=0.45)
    for i in range(len(cl)):
        c, r = K.c[i], K.r[i]
        R = r[0]
        g = c * [1, 1, 0]
        Cs.add(pick(rng, L.top), c + UP * r[2] * 0.35, norm(UP + g * 0.8), R * 2.4, i, kind="tent" if i < 4 else "kink",
               bend=0.3, roll=rng.uniform(0, TAU))
        if i == 0:
            for j in range(3):
                a = j * TAU / 3 + 0.4
                Cs.add(pick(rng, L.side), c + dirn(a, 0) * R * 0.45, dirn(a, 0.75), R * 2.1, i, R * 1.8, "kink", 0.2)
            continue
        az = math.atan2(g[1], g[0])
        ring = ((-0.6, 0.65, 0.0), (0.6, 0.65, 0.0)) if i < 4 else ((-0.7, 0.6, 0.0), (0.7, 0.6, 0.0), (0.0, 0.45, -0.1))
        for o, e, dz in ring:
            a = az + o + rng.uniform(-0.12, 0.12)
            Cs.add(pick(rng, L.side), c + dirn(a, 0) * R * 0.4 + UP * r[2] * dz, dirn(a, e), R * 2.35, i, R * 2.0, "kink", 0.2,
                   rng.uniform(-0.15, 0.15))
    H = hues(rng, len(cl), 0.07, axis)
    Cs.emit(toner(hues=H, **dict(dict(dark="#7288ac", lw=0.4, hw=0.15, hi=0.78), **(tn or {}))), sway=sw, blend=0.5, lift=0.2)
    return B.done(size, 90)


def far_oak():
    return far_tree("far_oak", 5, far_leaves("green"), (2.1, 2.2))


def far_maple():
    return far_tree("far_maple", 31, far_leaves("orange"), (2.0, 2.2), WARM, axis=(0.3, 1, 0.5))


def far_red():
    return far_tree("far_red", 37, far_leaves("red"), (2.0, 2.2), WARM, axis=(0.3, 1, 0.8))


# ---------------------------------------------------------------- bushes
BUTTER = seen(["#8a5a10", "#c89018", "#f0c028", "#ffe060"], 0.3, 0.7)
BUTTEREYE = pal(["#6a3008", "#a05810", "#c87818"])
BUSHKW = dict(scale=1.3, k=5, heart=0.7, spread=0.45, r=(0.4, 0.5), cover=0.72, lit=0.78, hot=0.95, mid=0.54, dark=0.32,
              hotn=0.3, gap=1.4, halo=0.15, group=0.8, contrast=0.19, local=0.17, fill=0.85)


def bush_leaves(name, P, P2=None, style="bush", post=None):
    return Leaves(name, "b" + style, style, P, P2, nb=2, nt=1, ns=1, nm=0, S=180, S2=116, body=BUSHKW, post=post)


def shrub(name, seed, L, size=(0.9, 0.66), limit=120, tn=None, axis=(1, 0.4, 1), n=4):
    """A compact dome of leaf masses sitting in the ground."""
    B = Build(name, seed)
    rng = B.rng
    cl = layout(seed, [(n, 0.2, 0.2, 0.25)], [((0.02, 0.0, 0.36), 0.28)], flat=0.9, jit=0.2, zj=0.03)
    K = Crown(cl)
    Cs = Cards(B, K)
    heart(Cs, L, 3, 0.6, -0.4)
    ph = rng.uniform(0, TAU)
    # rings of cards shingled up a dome
    for cnt, rad, z, e, s in ((9, 0.31, 0.14, 0.4, 0.4), (8, 0.26, 0.28, 0.65, 0.4), (6, 0.17, 0.41, 0.95, 0.4),
                              (3, 0.07, 0.5, 1.25, 0.4)):
        ph += 0.7
        for j in range(cnt):
            a = ph + TAU * (j + rng.uniform(-0.2, 0.2)) / cnt
            rr = rad * rng.uniform(0.92, 1.08)
            p = V(math.cos(a) * rr, math.sin(a) * rr, z + rng.uniform(-0.03, 0.03))
            i = int(np.argmin(np.linalg.norm(K.c - p, axis=1)))
            k = s * rng.uniform(0.9, 1.1)
            top = e > 1.2
            Cs.add(pick(rng, L.top if top else L.side), p, dirn(a + rng.uniform(-0.15, 0.15), e + rng.uniform(-0.08, 0.08)), k, i,
                   k * (1 if top else 0.85), "kink", 0.2, rng.uniform(0, TAU) if top else rng.uniform(-0.2, 0.2))
    Cs.add(L.top[0], V(0, 0, 0.54), UP, 0.46, 0, kind="tent", bend=0.3, roll=rng.uniform(0, TAU))
    # loose sprays tucked between the rings, following the dome
    for j in range((limit - Cs.tris) // 2):
        a = rng.uniform(0, TAU)
        el = math.asin(rng.uniform(0.1, 0.95))
        d = dirn(a, el)
        p = d * [0.34, 0.34, 0.44] + UP * 0.08
        i = int(np.argmin(np.linalg.norm(K.c - p, axis=1)))
        k = 0.26 * rng.uniform(0.85, 1.15)
        e2 = min(el + 0.3, 1.4)
        Cs.add(pick(rng, L.top if e2 > 1.2 else L.small), p, dirn(a + rng.uniform(-0.2, 0.2), e2), k, i, k * 0.9, "kink", 0.2,
               rng.uniform(0, TAU) if e2 > 1.2 else rng.uniform(-0.25, 0.25), tone=0.08)
    H = hues(rng, len(cl), 0.06, axis)
    Cs.emit(toner(hues=H, **dict(dict(dark="#7288ac", lw=0.3, hw=0.4, hi=0.78), **(tn or {}))), sway=swayf(0.05, 0.65, 0.25),
            blend=0.7, lift=0.2, centre=(0, 0, 0.15))
    return B.done(size, limit)


def bush():
    return shrub("bush", 4, bush_leaves("bush", GREEN, GREEN2))


def bloom():
    post = lambda img, C, tag: bloom_over(C, GREEN, GREEN2, BUTTER, BUTTEREYE, 8 if tag[0] in "st" else 3,
                                          12 if tag[0] in "st" else 11, tag[1] + ord(tag[0]), "top" if tag[0] == "t" else "side")
    return shrub("bloom", 9, bush_leaves("bloom", GREEN, GREEN2, post=post), (0.9, 0.64))


def redbush():
    P2 = RED2 + (ORANGE2 - RED2) * 0.6
    return shrub("redbush", 14, bush_leaves("redbush", RED, P2, "maple"), (0.9, 0.66), tn=WARM, axis=(0.3, 1, 0.8))


def snowbush():
    post = lambda img, C, tag: snow_leaves(C, FROST, None, tag[1] + ord(tag[0]), "top" if tag[0] == "t" else "side",
                                           0.8, 12 if tag[0] in "st" else 10)
    return shrub("snowbush", 6, bush_leaves("snowbush", FROST, post=post), (0.9, 0.62), 100, dict(dark="#8090c0"))


def frostshrub():
    B = Build("frostshrub", 8)
    T = [tile(("shrub", i), lambda i=i: shrub_tile(seed=i)) for i in range(2)]
    top = tile("shrubtop", lambda: shrub_tile(148, 148, 3, view="top"))
    kw = dict(col=("#8890b8", "#ffffff"), sway=0.12, up=1.2)
    cross(B, T, 4, 0.7, 0.52, at=(0, 0, -0.05), lean=0.1, **kw)
    clump(B, T, 6, 0.06, 0.5, 0.44, (0.35, 0.55), at=(0, 0, -0.05), segs=2, bend=0.25, **kw)
    clump(B, T, 5, 0.1, 0.42, 0.34, (0.7, 0.9), at=(0, 0, -0.04), **kw)
    lie(B, top, (0, 0, 0.22), 0.6, 0.3, 0.0, "tent", 0.35, 0.95, 0.08)
    return B.done((0.62, 0.42), 100)


# ---------------------------------------------------------------- ground cover
GRASS = seen(["#26341a", "#3a4c1e", "#566622", "#76802a", "#9a9a32", "#c0b446"], d1=0.6)
STRAWGRASS = seen(["#30301a", "#4a4a1e", "#6a6624", "#8c822c", "#b09c38", "#d0b850"], d1=0.6)
DAISY = seen(["#9a96a8", "#d0ccd0", "#f4f0e6"], 0.3, 0.7)
VIOLET = seen(["#3a3484", "#6458c0", "#9a90e8"], 0.3, 0.7)
PINK = seen(["#8a3468", "#c85c94", "#f09cc0"], 0.3, 0.7)
REED = seen(["#142418", "#22381c", "#3a5422", "#5a7228", "#869432", "#b8bc4c"], d1=0.6)
PAD = seen(["#3e4416", "#5a621c", "#7a8024", "#989a30", "#b4b044"], 0.3, 0.7)
LOTUS = seen(["#a07c98", "#d8b4c4", "#f4e0e4", "#fff6f0"], 0.2, 0.7)
STRAW = seen(["#4a2c0c", "#6e4616", "#966a28", "#bc8a3c", "#dcaa54", "#f6c878"], d0=0.1, d1=0.7, leaf=0.0)
WHEAT = seen(["#5a3a0c", "#86560c", "#ac741a", "#cc942c", "#e8b044", "#facc64"], d1=0.6)
LOW = ("#8c9cb0", "#ffffff")


def tuft():
    B = Build("tuft", 2)
    T = [tile("tuft", lambda: grass_tile(seed=1, P=GRASS, P2=STRAWGRASS))]
    kw = dict(col=LOW, sway=0.3, up=2.0)
    cross(B, T, 3, 0.34, 0.3, at=(0, 0, -0.05), lean=0.12, **kw)
    clump(B, T, 4, 0.03, 0.28, 0.25, (0.45, 0.65), at=(0, 0, -0.05), **kw)
    return B.done((0.35, 0.26), 16)


def tuft2():
    B = Build("tuft2", 5)
    T = [tile("tuft2", lambda: grass_tile(seed=4, P=STRAWGRASS, P2=GRASS, n=18, seeds=4, w=4.2, spread=0.8, tall=0.85))]
    kw = dict(col=LOW, sway=0.35, up=2.0)
    cross(B, T, 3, 0.32, 0.36, at=(0, 0, -0.05), lean=0.1, **kw)
    clump(B, T, 4, 0.03, 0.26, 0.26, (0.45, 0.6), at=(0, 0, -0.05), **kw)
    return B.done((0.35, 0.32), 16)


def meadow(name, seed, **kw):
    B = Build(name, seed)
    rng = B.rng
    T = [tile((name, i), lambda i=i: meadow_tile(seed=seed + i, P=GRASS, **kw)) for i in range(2)]
    top = tile((name, "top"), lambda: meadow_tile(148, 148, seed, GRASS, view="top", **dict(kw, n=11)))
    G = [tile("tuft", lambda: grass_tile(seed=1, P=GRASS, P2=STRAWGRASS))]
    o = dict(col=LOW, sway=0.2, up=2.0)
    spots = [((0.03, -0.02), 1.15), ((0.25, 0.1), 0.9), ((-0.2, 0.17), 0.95), ((-0.08, -0.25), 0.85), ((0.2, -0.2), 0.6)]
    for (x, y), k in spots:
        at = (x, y, -0.05)
        lie(B, top, (x, y, 0.08 * k), 0.44 * k, rng.uniform(0, TAU), 0.0, "tent", 0.25, 0.95, 0.08)
        cross(B, T, 3, 0.48 * k, 0.27 * k, at, 0.25, **o)
    clump(B, G, 5, 0.3, 0.3, 0.22, (0.45, 0.65), at=(0, 0, -0.05), **o)
    return B.done((0.8, 0.26), 60)


def flowers():
    return meadow("flowers", 3, flowers=[(DAISY, BUTTER), (DAISY, BUTTER), (BUTTER, BUTTEREYE)])


def flowers2():
    return meadow("flowers2", 8, flowers=[(VIOLET, BUTTER), (PINK, BUTTER), (PINK, BUTTER), (VIOLET, DAISY)], petals=5,
                  spikes=VIOLET)


def reeds():
    B = Build("reeds", 6)
    rng = B.rng
    T = [tile(("reed", i), lambda i=i: reed_tile(seed=i, P=REED, P2=STRAWGRASS)) for i in range(2)]
    head = tile("cattail", lambda: cattail_tile(P=REED, head=seen(["#3e2010", "#6a3c1c", "#9a6030", "#c08850"], 0.1, 0.7, 0.0)))
    o = dict(col=("#6c84a4", "#ffffff"), sway=0.35, up=1.5)
    sw = swayf(0.0, 0.8, 0.35)
    cross(B, T, 3, 0.66, 0.72, at=(0, 0, -0.1), lean=0.08, **o)
    clump(B, T, 5, 0.06, 0.56, 0.66, (0.15, 0.28), at=(0, 0, -0.1), segs=2, bend=0.4, **o)
    clump(B, T, 4, 0.1, 0.46, 0.46, (0.4, 0.55), at=(0, 0, -0.1), **o)
    for i in range(4):
        a = i * 2.4 + rng.uniform(-0.3, 0.3)
        d = V(math.cos(a), math.sin(a), 0)
        h = (0.86, 0.78, 0.72, 0.8)[i]
        base = d * 0.05 - UP * 0.1
        tip = d * (0.16 + 0.1 * rng.random() if i else 0.04) + UP * h
        ax = norm(tip - base)
        neck = tip - ax * 0.2
        x = V(-d[1], d[0], 0) * 0.011
        v = np.array([base - x, base + x, neck + x * 0.8, neck - x * 0.8])
        B.add(head, v, QUAD, sub(QUV, (0.6, 0, 0.9, 1)), norm(UP + d * 0.5), 0.9, sw(v), 1.0)
        v, f, uv, n = limb([neck - ax * 0.01, neck + ax * 0.15, tip], [0.026, 0.027, 0.0], 3, True, (0.05, 0.0, 0.45, 1.0),
                           rng.uniform(0, TAU))
        B.add(head, v, f, uv, n, 1.0, sw(v), 0.3)
    return B.done((0.7, 0.8), 80)


def lilies():
    B = Build("lilies", 3)
    rng = B.rng
    pad = tile("pad", lambda: lily_tile(seed=1, P=PAD))
    fl = tile("lotus", lambda: lotus_tile(P=LOTUS, eye=BUTTER))
    spots = [(0.2, 0.22, 0.26), (1.3, 0.24, 0.2), (2.3, 0.22, 0.27), (3.5, 0.23, 0.22), (4.5, 0.22, 0.25), (5.45, 0.26, 0.16)]
    for i, (a, d, s) in enumerate(spots):
        c = V(math.cos(a) * d, math.sin(a) * d, 0.012 + 0.004 * i)
        t = rng.uniform(0.88, 1.0)
        lie(B, pad, c, s, rng.uniform(0, TAU), 0.0, col=(t, t, t * 0.97), n=UP)
    lie(B, pad, V(0, 0, 0.01), 0.27, 1.0, col=0.8, n=UP)
    # two rings of petals about a golden heart
    for cnt, L, w, e, ph, k in ((8, 0.12, 0.06, 0.3, 0.0, 0.92), (6, 0.1, 0.055, 0.85, 0.4, 1.0)):
        for j in range(cnt):
            a = ph + TAU * j / cnt
            d = dirn(a, e); x = V(-math.sin(a), math.cos(a), 0)
            root = V(math.cos(a), math.sin(a), 0) * 0.015 + UP * 0.02
            v = quad(root + d * L / 2, x, d, w, L)
            B.add(fl, v, QUAD, sub(QUV, (0, 0, 0.5, 1)), norm(UP + d * 0.6), k, 0.0, 1.0)
    v, f, uv, n = lathe([(0.035, 0.03), (0, 0.075)], 5, tip=True, rect=(0.55, 0.1, 0.95, 0.9))
    B.add(fl, v, f, uv, n, 1.0, 0.0, 1.0)
    return B.done((0.7, None), 60)


def fern():
    B = Build("fern", 4)
    rng = B.rng
    t = tile("fern", lambda: fern_tile(P=GREEN, P2=GREEN2))
    sw = swayf(0.0, 0.28, 0.25)
    dark = rgb("#7c90a8")
    for i in range(10):
        inner = i >= 7
        a = (i * TAU / 7 if not inner else i * TAU / 3 + 0.4) + rng.uniform(-0.2, 0.2)
        d = V(math.cos(a), math.sin(a), 0); x = V(-d[1], d[0], 0)
        L = rng.uniform(0.44, 0.52) * (0.85 if inner else 1)
        rise, reach = (0.62, 0.7) if inner else (0.45, 0.95)
        pts = [d * 0.03 - UP * 0.05, d * L * reach * 0.45 + UP * L * rise, d * L * reach + UP * L * rise * (1.05 if inner else 0.75)]
        w = L * 0.25
        v, f, uv = sheet([[p - x * w, p + x * w] for p in pts])
        g = uv[:, 1]
        N = norm(d * 0.5 + UP)
        k = rng.uniform(0.9, 1.0)
        B.add(t, v, f, uv, N, (dark + (1 - dark) * np.clip(g * 1.4, 0, 1)[:, None]) * k, sw(v), 1.0)
    return B.done((0.8, 0.4), 40)


def hay():
    B = Build("hay", 7)
    rng = B.rng
    body = tile("straw", lambda: straw_tile(372, 148, P=STRAW, rows=2, nb=36))
    fringe = tile("fringe", lambda: straw_tile(372, 52, 2, STRAW, fringe=True, nb=36))
    seg = 10
    K = rng.uniform(0.96, 1.04, seg)
    jit = lambda i, a: K[np.round(a / TAU * seg).astype(int) % seg]
    sh = lambda v: (0.7 + 0.3 * sstep(-0.05, 0.5, v[:, 2]))[:, None] * np.ones(3)
    # a bell of combed straw, with a ragged skirt at the foot
    v, f, uv, n = lathe([(0.38, -0.12), (0.38, 0.1), (0.29, 0.36), (0.14, 0.6), (0.04, 0.73)], seg, jit=jit)
    B.add(body, v, f, uv, n, sh(v), 0.0, 0.0, 0.8)
    v, f, uv, n = lathe([(0.43, -0.04), (0.335, 0.2)], seg, jit=jit)
    B.add(fringe, v, f, uv, n, sh(v), 0.0, 0.0, 0.8)
    # the bound topknot
    v, f, uv, n = lathe([(0.04, 0.71), (0.05, 0.76), (0, 0.83)], 5, tip=True, vs=[0.3, 0.6, 0.8], rect=(0, 0, 0.4, 1))
    col = np.array([0.7] * 6 + [1.0] * 11)[:, None] * np.ones(3)
    B.add(body, v, f, uv, norm(n + UP * 0.3), col, 0.0, 0.0, 0.8)
    return B.done((0.8, 0.82), 120)


def wheat():
    B = Build("wheat", 9)
    T = [tile("wheat", lambda: wheat_tile(seed=1, P=WHEAT))]
    top = tile("wheattop", lambda: wheat_tile(seed=2, P=WHEAT, view="top"))
    o = dict(col=("#9a8488", "#ffffff"), sway=0.35, up=1.5)
    cross(B, T, 3, 0.6, 0.6, at=(0, 0, -0.06), lean=0.1, **o)
    clump(B, T, 6, 0.13, 0.48, 0.56, (0.12, 0.25), 0.1, at=(0, 0, -0.06), **o)
    clump(B, T, 4, 0.06, 0.46, 0.58, (0.2, 0.35), 0.08, at=(0, 0, -0.06), **o)
    lie(B, top, (0, 0, 0.36), 0.46, 0.4, 0.0, "tent", 0.25, 0.95, 0.24)
    return B.done((0.6, 0.56), 30)


PROPS = {
    "oak": oak,
    "oak2": oak2,
    "birch": birch,
    "grove": grove,
    "maple": maple,
    "maple2": maple2,
    "maple3": maple3,
    "pine": pine,
    "pine2": pine2,
    "snowpine": snowpine,
    "snowpine2": snowpine2,
    "frostbirch": frostbirch,
    "far_oak": far_oak,
    "far_maple": far_maple,
    "far_red": far_red,
    "far_pine": far_pine,
    "far_snowpine": far_snowpine,
    "bush": bush,
    "bloom": bloom,
    "redbush": redbush,
    "snowbush": snowbush,
    "frostshrub": frostshrub,
    "tuft": tuft,
    "tuft2": tuft2,
    "flowers": flowers,
    "flowers2": flowers2,
    "reeds": reeds,
    "lilies": lilies,
    "fern": fern,
    "hay": hay,
    "wheat": wheat,
}
