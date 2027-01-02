"""The village pack: cottages, a windmill, a farm, yard props, fences,
rocks, cliffs and winter ice. See tools/models/props.py."""
import math
import numpy as np
from scenery._village import *
from kit.scenery import banner as hang


# ================================================================ buildings


def shell(K, hw, hd, G, z0, paint, ze=None):
    """Four walls under gable G. paint(i, x, y, t) colours wall i in its
    own frame. Returns the wall frames."""
    Ws = sides4(hw, hd)
    ze = G.z(hw) + 0.02 if ze is None else ze
    ms = []
    for i, W in enumerate(Ws):
        m = gable_wall(W, hw, z0, ze, G.zr) if i % 2 == 0 else W.rect(-hd, hd, z0, ze)
        ms.append(withuv(m, float(i), 0.0))

    def f(t):
        c = np.zeros((len(t.x), 3))
        idx = np.round(t.u).astype(int)
        for i, W in enumerate(Ws):
            s = idx == i
            if s.any():
                q = W.local(t.p[s])
                c[s] = paint(i, q[:, 0], q[:, 1], Sub(t, s))
        return c
    K.surf(ms, f)
    return Ws


def corners(wd, hw, hd, z0, z1, w=0.11, tone=0.0):
    for sx in (-1, 1):
        for sy in (-1, 1):
            beam(wd, (sx * hw, sy * hd, z0), (sx * hw, sy * hd, z1), w, w, (0, 1, 0), tone=tone,
                 hide=("-x" if sx > 0 else "+x", "-y" if sy > 0 else "+y"))


def barge(wd, G, y, w=0.1, d=0.06, h=0.0, cross=0.12, v1=1.0, tone=0.0):
    """Boards along the gable edge at y, crossing over the ridge."""
    for s in (1, -1):
        a = G.at(s, y, -cross / G.L, h); b = G.at(s, y, v1, h)
        beam(wd, a, b, w, d, (0, 1 if y > 0 else -1, 0), (cross > 0, True), tone)


def step(st, W, x, w=0.5, d=0.2, h=0.1, z=0.0):
    c = W(x, 0, d / 2 + z)
    M = np.stack([W.x, -W.d, UP], 1)
    sblock(st, (c[0], c[1], (h - 0.1) / 2), (w, d, h + 0.1), 0.02, ("-z", "+y"), 0.0, M, joints=1.0)


def cottage():
    K = Kit("cottage", 512, 2.2, reach=0.4, seed=1)
    hw, hd = 0.7, 0.78
    G = Gable(0.9, -0.94, 0.94, 0.98, 1.98, bow=0.05, sag=0.05)
    ze = G.z(hw)
    wd = K.wood("wood", OAK, 0.42)
    st = K.batch("stone", stonep(FIELD))
    fit = Fit(K)
    Z0 = 0.22

    def paint(i, x, y, t):
        c = plaster(t.p, PLASTER, 0.6, i)
        bare = sstep(0.5, 0.6, nz(t.p, 3.5, 7) + 0.45 * (1 - sstep(0.2, 0.55, y)))
        if bare.any():
            c = over(c, rubble(x + i * 2, y, t.p, 0.1, 0.16, FIELD, 0.55, 3), bare)
        if i % 2 == 0:
            segs = [(-hw, ze, hw, ze, 0.05), (-hw, Z0 + 0.03, hw, Z0 + 0.03, 0.04),
                    (-0.29, Z0, -0.29, ze, 0.04), (0.29, Z0, 0.29, ze, 0.04),
                    (-0.19, ze, -0.19, G.z(0.19), 0.035), (0.19, ze, 0.19, G.z(0.19), 0.035),
                    (-0.19, 1.68, 0.19, 1.68, 0.035), (0, 1.68, 0, G.zr, 0.03),
                    (-0.6, ze, -0.2, ze + 0.34, 0.035), (0.6, ze, 0.2, ze + 0.34, 0.035)]
            if i == 2:
                segs += [(-0.29, Z0 + 0.05, 0.29, ze - 0.05, 0.035), (0.29, Z0 + 0.05, -0.29, ze - 0.05, 0.035),
                         (-hw, 0.7, -0.29, 0.7, 0.03), (0.29, 0.7, hw, 0.7, 0.03)]
            else:
                segs += [(-0.66, Z0 + 0.05, -0.31, 0.5, 0.035), (0.66, Z0 + 0.05, 0.31, 0.5, 0.035)]
        else:
            segs = [(-hd, ze - 0.04, hd, ze - 0.04, 0.05), (-hd, Z0 + 0.03, hd, Z0 + 0.03, 0.04),
                    (-0.26, Z0, -0.26, ze, 0.04), (0.26, Z0, 0.26, ze, 0.04),
                    (-hd, Z0 + 0.05, -0.28, ze - 0.08, 0.035), (hd, Z0 + 0.05, 0.28, ze - 0.08, 0.035),
                    (-0.26, 0.46, 0.26, 0.46, 0.035)]
        return framing(c, x, y, segs, OAK, 0.42, i)

    K.post += [roofshade(G, 0.4, 0.35), foot(0.4, 0.22)]
    footing(K, hw, hd, Z0, seed=2)
    Ws = shell(K, hw, hd, G, Z0 - 0.02, paint)
    corners(wd, hw, hd, Z0 - 0.02, ze + 0.03, 0.13)
    F, Rt, B, Lf = Ws
    for W in (F, B):
        plank(wd, W, (-hw, ze), (hw, ze), 0.11, 0.045, tone=0.03)
    fit.door(F, wd, 0.0, 0.12, 0.38, 0.72, 0.065, 0.06)
    step(st, F, 0.0, 0.58, 0.24, 0.12, 0.0)
    fit.window(F, wd, 0.0, 1.47, 0.2, 0.22, mark=True)
    fit.window(F, wd, 0.49, 0.76, 0.17, 0.24, cheap=True)
    fit.window(F, wd, -0.49, 0.76, 0.17, 0.24, cheap=True)
    fit.window(Rt, wd, 0.0, 0.72, 0.28, 0.28, mark=True)
    fit.window(Lf, wd, 0.0, 0.72, 0.28, 0.28, cheap=True)
    fit.window(B, wd, 0.0, 1.47, 0.2, 0.22, cheap=True)
    K.mark("light", F(0, 0.05, 0.6))

    thatch(K, G, rows=4, th=0.13, cols=10, jag=0.05, seed=3, under=0.07, tone=0.58)
    soffit(K, G, 0.0, -0.06)
    ridge_roll(K, G, 0.26, 0.1, 0.07, tone=0.55)
    for y in (G.y0 + 0.03, G.y1 - 0.03):
        barge(wd, G, y, 0.1, 0.08, -0.08, 0.0, 0.95, 0.05)
    chimney(K, fit, (-0.36, -0.38), 0.3, 1.4, 2.2, seed=4)
    K.post.append(warmth(fit.warm))
    fit.emit()
    for p, s in (((0.76, 0.86, 0), 0.36), ((-0.78, 0.84, 0), 0.3), ((-0.82, -0.3, 0), 0.3), ((0.6, -0.9, 0), 0.34), ((0.82, 0.3, 0), 0.28), ((-0.5, -0.9, 0), 0.28)):
        tuft(K, p, s, "bloom" if s > 0.33 else "grass")
    return K.done()


def house():
    K = Kit("house", 512, 2.2, reach=0.4, seed=2)
    hw, hd = 0.7, 0.76
    G = Gable(0.94, -0.94, 0.94, 1.0, 2.02, bow=-0.03, sag=0.03)
    ze = G.z(hw)
    wd = K.wood("wood", OAK, 0.45)
    LIME = ("#3a3026", "#5c4e3e", "#7c6c56", "#98866c", "#ae9c80", "#c0ae92")
    st = K.batch("stone", stonep(LIME))
    sh = K.batch("shut", shutterp(("#22302a", "#32483c", "#44604e", "#587662", "#6e8a74")))
    fit = Fit(K)
    Z0 = 0.16
    C = Courses(6.0, 0.15, 0.26, rows=30, seed=5, jitter=0.4, z0=-0.5)

    def paint(i, x, y, t):
        c = rubble(x + i * 1.7, y, t.p, 0.15, 0.26, LIME, 0.62, 5, C=C, round_=0.3, mortar="#4a3e32")
        if i % 2 == 0:
            up = y > ze
            if up.any():
                g = boards(x, y, 0.12, OAK, 0.5, 0.1, i)
                segs = [(-hw, ze, hw, ze, 0.05), (-0.22, ze, -0.22, G.z(0.22), 0.04), (0.22, ze, 0.22, G.z(0.22), 0.04),
                        (0, 1.72, 0, G.zr, 0.035), (-0.22, 1.72, 0.22, 1.72, 0.035)]
                g = framing(g, x, y, segs, DARKOAK, 0.6, i)
                c = np.where(up[:, None], g, c)
        return c

    K.post += [roofshade(G, 0.4, 0.28), foot(0.4, 0.2)]
    footing(K, hw, hd, Z0, seed=6, tone=0.5)
    Ws = shell(K, hw, hd, G, Z0 - 0.02, paint)
    F, Rt, B, Lf = Ws
    # quoins
    for sx in (-1, 1):
        for sy in (-1, 1):
            for k in range(4):
                z = Z0 + 0.1 + k * 0.25
                a, b = (0.26, 0.16) if k % 2 == 0 else (0.16, 0.26)
                hide = ("-z", "-x" if sx > 0 else "+x", "-y" if sy > 0 else "+y")
                sblock(st, (sx * (hw - a / 2 + 0.03), sy * (hd - b / 2 + 0.03), z), (a, b, 0.2), 0, hide, 0.06)
    for W in (F, B):
        plank(wd, W, (-hw - 0.02, ze), (hw + 0.02, ze), 0.12, 0.06, tone=0.0)
    fit.door(F, wd, -0.22, 0.1, 0.4, 0.74, 0.08, 0.06, stone=st)
    step(st, F, -0.22, 0.6, 0.24, 0.1, 0.0)
    fit.window(F, wd, 0.36, 0.72, 0.22, 0.28, mark=True)
    fit.window(F, wd, 0.0, 1.5, 0.22, 0.24)
    # flower box under the front window
    wblock(wd, F, 0.36, 0.5, 0.34, 0.09, 0.12, tone=0.05)
    for k in (-1, 0, 1):
        tuft(K, F(0.36 + k * 0.1, 0.52, 0.07), 0.2, "bloom", n=1, sway=0.2)
    fit.window(Rt, wd, 0.1, 0.72, 0.28, 0.3, mark=True, shutters=sh)
    fit.window(Lf, wd, -0.1, 0.72, 0.28, 0.3, shutters=sh, cheap=True)
    fit.window(B, wd, 0.2, 0.72, 0.26, 0.28, shutters=sh)
    fit.window(B, wd, 0.0, 1.5, 0.2, 0.22, cheap=True)
    K.mark("light", F(-0.1, 0.05, 0.6))
    for W, x, y in ((F, 0.3, 0.32), (F, -0.5, 1.0), (Rt, -0.45, 0.45), (Rt, 0.5, 0.95), (Lf, 0.45, 0.5), (B, -0.3, 0.6), (B, -0.4, 0.95)):
        wstone(st, W, x, y, 0.2, 0.12, 0.025, 0.05)

    shingle_roof(K, G, rows=6, th=0.055, cols=7, seed=4, tone=0.56, w=0.17, under=0.05, jag=0.035)
    soffit(K, G, 0.0, -0.05)
    beam(wd, (0, G.y0 - 0.06, G.zr + 0.03), (0, G.y1 + 0.06, G.zr + 0.03), 0.14, 0.12, (0.7, 0, 0.7), (True, True), 0.05)
    for y in (G.y0 - 0.02, G.y1 + 0.02):
        barge(wd, G, y, 0.13, 0.07, 0.0, 0.16, 1.03, 0.05)
    # rafter tails under the eaves
    for s in (1, -1):
        for y in (-0.6, -0.2, 0.2, 0.6):
            if s < 0 and y < 0:
                continue
            beam(wd, G.at(s, y, hw / G.W - 0.02, -0.08), G.at(s, y, 0.97, -0.08), 0.07, 0.07, G.N(s), (False, True), -0.05, ("+y",))
    # chimney breast on the outside of the -x wall
    cx, cy = -hw - 0.06, -0.42
    chimney(K, fit, (cx, cy), 0.3, 0.8, 2.2, LIME, seed=8, d=0.36)
    o = rect(0.42, 0.54) + (cx - 0.03, cy); o2 = rect(0.3, 0.36) + (cx, cy)
    R3 = lambda q, z: np.column_stack([q, np.full(4, z)])
    A, B_, C_ = R3(o, -0.12), R3(o, 0.62), R3(o2, 0.86)
    Fc = Faces()
    for i in (0, 2, 3):
        j = (i + 1) % 4
        Fc.poly([A[i], A[j], B_[j], B_[i]]); Fc.poly([B_[i], B_[j], C_[j], C_[i]])
    K.surf(Fc.mesh(), lambda t: rubble(*box_s(t), t.p, 0.15, 0.26, LIME, 0.58, 8, C=C, round_=0.3, mortar="#4a3e32"))
    K.post.append(warmth(fit.warm))
    fit.emit()
    for p, s in (((0.76, 0.84, 0), 0.36), ((-0.78, 0.8, 0), 0.3), ((0.8, -0.5, 0), 0.3), ((0.5, -0.88, 0), 0.34), ((-0.95, -0.1, 0), 0.28)):
        tuft(K, p, s, "bloom" if s > 0.33 else "grass")
    return K.done()


def logend(b, a, c, r, inward, seg=6):
    """The end of a log sticking out of a corner, without the faces that
    look into the house."""
    a, c = V(a), V(c)
    L = np.linalg.norm(c - a)
    M = axes(a, c)
    m = tube_([(0, 0, -L / 2), (0, 0, L / 2)], r, seg, (False, True), True, 30, side=(1, 0, 0))
    fn = fnorms(m) @ M.T
    m = keep(m, (fn @ V(inward) < 0.5) & (fn[:, 2] > -0.9))
    b.add(m, M, (a + c) / 2, h=(r, r, L / 2))


def cabin():
    K = Kit("cabin", 512, 2.2, reach=0.4, seed=3, snow=0.0)
    hw, hd = 0.7, 0.74
    G = Gable(0.88, -0.9, 0.9, 1.0, 1.92)
    ze = G.z(hw)
    LOGW = ("#2a180e", "#4a2c18", "#6a4424", "#865a32", "#9e7244")
    wd = K.wood("wood", OAK, 0.5)
    lg = K.batch("logs", logp(LOGW, 0.55, 6, CUT, 0.55, 3), ao=0.7)
    st = K.batch("stone", stonep(FIELD))
    fit = Fit(K, glow=0.7)
    Z0, LH = 0.12, 0.18
    snow = []

    def paint(i, x, y, t):
        c = logwall(x, y, t.p, LH, LOGW, 0.55, i, Z0)
        if i % 2 == 0:
            up = y > ze
            g = boards(x, y, 0.13, LOGW, 0.58, 0.1, i + 5)
            g = framing(g, x, y, [(-hw, ze, hw, ze, 0.05), (0, 1.68, 0, G.zr, 0.04), (-0.6, ze, -0.2, ze + 0.3, 0.035), (0.6, ze, 0.2, ze + 0.3, 0.035)], DARKOAK, 0.6, i)
            c = np.where(up[:, None], g, c)
        # snow caught on the logs
        f = ((y - Z0) / LH) % 1
        dust = sstep(0.55, 0.8, f) * (1 - sstep(0.85, 0.95, f)) * sstep(0.1, 0.5, nz(t.p, 6, 4)) * (1 - sstep(0.3, 0.9, y)) * (y < ze)
        return over(c, ramp3(SNOWP, 0.6 + 0 * y), dust * 0.8)

    K.post += [roofshade(G, 0.4, 0.35), foot(0.35, 0.2)]
    footing(K, hw, hd, Z0, 0.04, seed=9, tone=0.45)
    Ws = shell(K, hw, hd, G, Z0 - 0.02, paint)
    F, Rt, B, Lf = Ws
    # crossed log ends at the corners
    n = int((ze - Z0) / LH)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for k in range(n):
                z = Z0 + LH * (k + 0.5)
                c = V(sx * hw, sy * hd, z)
                d = V(sx, 0, 0) if k % 2 == 0 else V(0, sy, 0)
                inw = V(0, -sy, 0) if k % 2 == 0 else V(-sx, 0, 0)
                logend(lg, c - d * 0.08 - inw * 0.01, c + d * 0.12 - inw * 0.01, LH * 0.56, inw)
    for W in (F, B):
        plank(wd, W, (-hw, ze), (hw, ze), 0.11, 0.05)
    fit.door(F, wd, 0.0, 0.1, 0.38, 0.7, 0.07, 0.06, rise=0.06, n=3)
    step(st, F, 0.0, 0.6, 0.26, 0.1, 0.0)
    fit.window(F, wd, 0.0, 1.47, 0.22, 0.22, mark=True, cheap=True)
    fit.window(F, wd, 0.47, 0.72, 0.17, 0.24, cheap=True)
    fit.window(F, wd, -0.47, 0.72, 0.17, 0.24, cheap=True)
    fit.window(Rt, wd, 0.0, 0.7, 0.3, 0.28, mark=True, cheap=True)
    fit.window(Lf, wd, 0.0, 0.7, 0.3, 0.28, cheap=True)
    fit.window(B, wd, 0.0, 1.47, 0.2, 0.2, cheap=True)
    K.mark("light", F(0, 0.05, 0.6))
    for W, x, y, w in ((Rt, 0, 0.555, 0.4), (Lf, 0, 0.555, 0.4), (F, 0.47, 0.595, 0.28), (F, -0.47, 0.595, 0.28)):
        q = [W(x - w / 2, y, 0.0), W(x + w / 2, y, 0.0), W(x + w / 2, y, 0.09), W(x - w / 2, y, 0.09)]
        r0, r1 = W(x - w * 0.36, y + 0.045, 0.04), W(x + w * 0.36, y + 0.045, 0.04)
        Fc = Faces()
        poly(Fc, [q[3], q[2], r1, r0], None, None, W.d + UP); poly(Fc, [q[0], q[1], r1, r0], None, None, -W.d + UP)
        poly(Fc, [q[0], q[3], r0], None, None, -W.x + UP); poly(Fc, [q[1], q[2], r1], None, None, W.x + UP)
        snow.append(withuv(Fc.mesh(), 0.8, 0.5))

    # roof deck under the snow
    deck = []
    for s in (1, -1):
        a = [G.at(s, G.y0, 0, 0.02), G.at(s, G.y1, 0, 0.02), G.at(s, G.y1, 1, 0.02), G.at(s, G.y0, 1, 0.02)]
        b = [p - G.N(s) * 0.1 for p in a]
        deck += [quadm(b, -G.N(s)), quadm([a[3], a[2], b[2], b[3]], G.D(s)), quadm([a[0], a[3], b[3], b[0]], (0, -1, 0)), quadm([a[1], a[2], b[2], b[1]], (0, 1, 0))]
    K.surf(deck, lambda t: boards(t.y + t.x, t.z + t.x, 0.14, LOGW, 0.35), texel=0.4, ao=0.4)
    snowroof(K, G, 3, 3, 0.15, seed=5)
    for y in (G.y0 - 0.01, G.y1 + 0.01):
        barge(wd, G, y, 0.12, 0.07, -0.06, 0.0, 1.02, 0.0)

    # icicles
    ice = Faces()
    rng = K.rng
    for s in (1, -1):
        for k in range(4):
            p = G.at(s, lerp(G.y0 + 0.1, G.y1 - 0.1, (k + rng.uniform(0.2, 0.8)) / 4), 1.0, -0.06)
            L = rng.uniform(0.1, 0.22)
            for j in range(3):
                a0, a1 = j * TAU / 3, (j + 1) * TAU / 3
                ice.poly([p + V(math.cos(a1), math.sin(a1), 0) * 0.03, p + V(math.cos(a0), math.sin(a0), 0) * 0.03, p - UP * L])
    K.surf(ice.mesh(), lambda t: ramp3(ICE, 0.75 + nz(t.p, 30, 1, 1) * 0.1), texel=0.5, ao=0, glow=0.2, post=False, occ=False)

    cx, cy = 0.36, -0.36
    chimney(K, fit, (cx, cy), 0.28, 1.4, 2.16, seed=11)
    # snow ring on the chimney cap
    o, i_ = rect(0.38, 0.38), rect(0.18, 0.18)
    m = band_(o, i_, 0.04, 2.22, closed=True, inside=False)
    snow.append(withuv(m.xf(None, (cx, cy, 0)), 0.8, 0.5))

    # drifts against the walls
    for k, (x, y, rx, ry, rz) in enumerate(((0.7, 0.45, 0.26, 0.5, 0.22), (-0.7, -0.25, 0.26, 0.6, 0.24), (0.15, -0.74, 0.6, 0.24, 0.22),
                                             (-0.52, 0.76, 0.26, 0.2, 0.17))):
        snow.append(drift((x, y, -0.08), (rx * 1.15, ry * 1.15, rz), k, 7))
    K.surf(snow, lambda t: snowpillow(t, 0.6, 3), ao=0.4, post=False, texel=0.6)
    K.post.append(warmth(fit.warm, strength=0.5))
    fit.emit()
    return K.done()


HUB = (0.0, 0.86, 1.62)


def mill():
    K = Kit("mill", 512, 2.8, reach=0.4, seed=4)
    wd = K.wood("wood", OAK, 0.45)
    st = K.batch("stone", stonep(FIELD))
    fit = Fit(K)
    seg = 14
    Z1, Z2 = 0.95, 1.82          # top of the stone base, eave
    r0, r1, r2 = 0.62, 0.53, 0.5
    rad = lambda z: np.interp(z, [0, Z1, Z2], [r0, r1, r2])
    C = Courses(TAU * 0.58, 0.15, 0.26, rows=20, seed=3, jitter=0.4, z0=-0.5)
    K.post += [foot(0.4, 0.22), lambda t, c: dim(c, 0.4 * sstep(Z2 - 0.4, Z2, t.z) * (t.z < Z2 + 0.05))]

    base = revolve([(r0 + 0.08, -0.15), (r0 + 0.07, 0.14), (r0 - 0.01, 0.2), (r1, Z1)], seg, a0=180 / seg)
    K.surf(base, lambda t: rubble(round_s(t, (0, 0), 0.58), t.z, t.p, 0.15, 0.26, FIELD, 0.56, 3, C=C, round_=0.3))

    # timber framed upper storey
    N = 8
    bay = TAU * 0.52 / N

    def upper(t):
        s = round_s(t, (0, 0), 0.52) + bay / 2
        k = np.floor(s / bay) % N
        x = (s % bay) - bay / 2
        y = t.z
        c = plaster(t.p, PLASTER, 0.6, 2)
        hb = bay / 2
        sg = np.where(k % 2 == 0, 1, -1)
        segs = [(-hb, Z1, -hb, Z2, 0.045), (hb, Z1, hb, Z2, 0.045), (-hb, 1.4, hb, 1.4, 0.035), (-hb, Z2 - 0.04, hb, Z2 - 0.04, 0.05),
                (-hb, Z1 + 0.08, hb, 1.37, 0.03), (hb, 1.43, -hb * 0.2, Z2 - 0.05, 0.03)]
        return framing(c, x * sg, y, segs, OAK, 0.45, 1)
    K.surf(revolve([(r1 - 0.01, Z1), (r2, Z2 + 0.05)], seg, a0=180 / seg), upper)
    # girdle beam and posts
    g = revolve([(r1 - 0.02, Z1 - 0.06), (r1 + 0.06, Z1 - 0.05), (r1 + 0.06, Z1 + 0.05), (r1 - 0.01, Z1 + 0.07)], seg, a0=180 / seg)
    K.surf(g, lambda t: ramp3(OAK, 0.5 + streaks(t.z + np.hypot(t.x, t.y), round_s(t), 0.3) * 0.12 + 0.12 * t.n[:, 2]))
    for i in range(N):
        a = (i + 0.5) * 360 / N
        beam(wd, polar(a, r1 - 0.005, Z1 + 0.05), polar(a, r2 - 0.005, Z2 + 0.03), 0.08, 0.07, outward(a), hide=("-y",))

    def on(a, z, out=0.0):
        return Wall(polar(a, float(rad(z)) - 0.015 + out, 0), outward(a))
    D = on(0, 0.4)

    def bend(P):
        P = P.copy()
        out = P[:, 1] - D.o[1]
        wall = np.interp(P[:, 2], [0.2, Z1], [r0 - 0.01, r1])
        a = P[:, 0] / 0.6
        rr = wall + out - 0.005
        P[:, 0], P[:, 1] = np.sin(a) * rr, np.cos(a) * rr
        return P
    fit.door(D, wd, 0, 0.16, 0.38, 0.66, 0.08, 0.05, stone=st, bend=bend)
    step(st, D, 0, 0.58, 0.26, 0.17, -0.02)
    K.mark("light", D(0, 0.05, 0.6))
    fit.window(on(90, 0.6), wd, 0, 0.6, 0.2, 0.26, mark=True, cheap=True)
    fit.window(on(180, 1.2), wd, 0, 1.2, 0.18, 0.22, mark=True, cheap=True)
    fit.window(on(-90, 1.2), wd, 0, 1.2, 0.18, 0.22, cheap=True)
    fit.window(on(135, 1.6), wd, 0, 1.6, 0.16, 0.2, cheap=True, sill=False)
    for a, z in ((50, 0.45), (-45, 0.7), (140, 0.5), (-140, 0.4), (200, 0.72)):
        wstone(st, on(a, z, 0.005), 0, z, 0.2, 0.12, 0.03, 0.05)

    # windshaft housing
    hx, hy, hz = HUB
    H = Wall((0, r2 - 0.06, hz), (0, 1, 0))
    wd.add(extrude(ngon(8, 0.2, 22.5), -0.1, 0.16, taper=0.85), H.M, H.o, h=(0.2, 0.2, 0.16), k=(-0.05,))
    post(wd, (0, r2, hz), (0, hy - 0.02, hz), 0.075, 0.07, 6, (False, True), -0.1)
    beam(wd, (0, r1 - 0.02, hz - 0.5), (0, r2 + 0.12, hz - 0.14), 0.08, 0.08, (1, 0, 0), tone=-0.05)
    ir = K.batch("iron", metalp())
    ir.add(tube_([(0, r2 + 0.1, hz), (0, r2 + 0.16, hz)], 0.1, 6, (False, True)))
    K.mark("hub", HUB)

    thatch_cone(K, (0, 0), 0.68, 0.96, Z2 - 0.06, rows=5, seg=seg, flare=0.25, th=0.06, seed=6, tip=0.06)
    top = Z2 - 0.06 + 0.96
    wd.add(lathe_([(0.12, -0.12), (0.09, 0.0), (0.05, 0.04), (0.0, 0.16)], 6), None, (0, 0, top - 0.04), k=(0.05,))
    K.post.append(warmth(fit.warm))
    fit.emit()
    for a, s in ((60, 0.34), (-60, 0.3), (150, 0.32), (230, 0.3), (300, 0.26)):
        tuft(K, polar(a, 0.72), s, "bloom" if a == 60 else "grass")
    return K.done()


def sails():
    K = Kit("sails", 256, 2.3, reach=0.15, ao=0.3, ground=False, seed=5, snow=0.0)
    K.even = True
    wd = K.wood("wood", OAK, 0.52, var=0.05)
    R = 1.15
    cloth, lath = [], []
    CANVAS = ("#8e7c60", "#b0a080", "#c4b494", "#d0c2a4", "#dccfb4")
    z0, z1 = 0.3, R - 0.05
    w0, w1, b0, b1 = 0.16, 0.32, 0.1, 0.2
    for i in range(4):
        M = axis_angle((0, 1, 0), 45 + 90 * i)
        at = lambda x, z, y=0.0: M @ V(x, y, z)
        beam(wd, at(0, 0.05), at(0, R), 0.08, 0.06, (0, 1, 0), (False, False), taper=0.6)
        # canvas on one side of the stock, open lattice on the other
        spar(wd, at(w0, z0 - 0.02, -0.01), at(w1, z1 + 0.04, -0.01), 0.05, (0, 1, 0))
        spar(wd, at(-b0, z0 - 0.02, -0.01), at(-b1, z1 + 0.04, -0.01), 0.05, (0, 1, 0))
        for u in (0.0, 1.0):
            z = lerp(z0, z1, u)
            spar(wd, at(-lerp(b0, b1, u), z, -0.01), at(lerp(w0, w1, u), z, -0.01), 0.045, (0, 1, 0))
        for u in (0.25, 0.5, 0.75):
            z = lerp(z0, z1, u)
            x = -lerp(b0, b1, u)
            lath.append(quadm([at(x, z - 0.018, -0.01), at(0, z - 0.018, -0.01), at(0, z + 0.018, -0.01), at(x, z + 0.018, -0.01)], (0, 1, 0)))
        P = [[at(0.02, lerp(z0, z1, u), -0.01), at(lerp(w0, w1, u) * 0.5, lerp(z0, z1, u), -0.05), at(lerp(w0, w1, u), lerp(z0, z1, u), -0.01)] for u in (0, 1)]
        U = [[(a, u) for a in (0, 0.5, 1)] for u in (0, 1)]
        cloth.append(sheetm(P, U, (0, 1, 0)))
    K.surf(lath, lambda t: ramp3(OAK, 0.55 + nz(t.p, 20, 1, 1) * 0.1), ao=0)

    def paint(t):
        u, v = t.u, t.v
        val = 0.62 + 0.15 * np.sin(u * math.pi) + nz(t.p, 8, 2) * 0.08
        bar = np.abs((v * 4 + 0.5) % 1 - 0.5) / 4 * 0.8
        val = val - 0.15 * (1 - sstep(0.0, 0.08, bar))
        c = ramp3(CANVAS, val)
        e = np.minimum(np.minimum(u, 1 - u) * 0.24, np.minimum(v, 1 - v) * 0.8)
        c = dim(c, 0.3 * (1 - sstep(0, 0.04, e)))
        return over(c, ramp3(OAK, 0.5 + 0 * u), fill(bar - 0.014, 0.005))
    K.surf(cloth, paint, ao=0.3, glow=0.12)
    hub = lathe_([(0.14, -0.06), (0.15, 0.04), (0.07, 0.1)], 6, top=True, bot=True)
    wd.add(hub, axes((0, 0, 0), (0, 1, 0)), (0, 0, 0), h=(0.15, 0.15, 0.1), k=(0.0, 1))
    return K.done()


def paddock(wd, cs, per, h=0.5, rails=(0.22, 0.4), w=0.08, rw=0.06):
    """A closed run of fence around the corners cs with per[i] bays a side."""
    for i in range(len(cs)):
        a, b = V(*cs[i], 0), V(*cs[(i + 1) % len(cs)], 0)
        for k in range(per[i]):
            p = lerp(a, b, k / per[i])
            beam(wd, p - UP * 0.12, p + UP * (h + (0.05 if k == 0 else 0)), w, w, (0.3, 1, 0), (False, True), taper=0.75)
        for z in rails:
            spar(wd, a + UP * z, b + UP * z, rw, UP, 0.05)


def farm():
    K = Kit("farm", 512, 3.0, reach=0.4, seed=6)
    wd = K.wood("wood", OAK, 0.58, texel=1.3)
    X, Y = 1.45, 1.05
    rng = K.rng
    stacks = [((-0.74, -0.3, 0.08), 0.46, 1.1), ((0.16, -0.4, 0.08), 0.4, 0.96), ((0.82, 0.26, 0.08), 0.37, 0.86)]

    # the standing wheat as a low, uneven mass that falls away to bare earth
    nx, ny = 8, 6
    P = np.zeros((ny + 1, nx + 1, 3))
    for i in range(ny + 1):
        for j in range(nx + 1):
            x, y = lerp(-X + 0.08, X - 0.08, j / nx), lerp(-Y + 0.08, Y - 0.08, i / ny)
            if i in (0, ny) or j in (0, nx):
                z = -0.08
            else:
                x += (-0.16 if j == 1 else 0.16 if j == nx - 1 else rng.uniform(-0.08, 0.08))
                y += (-0.14 if i == 1 else 0.14 if i == ny - 1 else rng.uniform(-0.06, 0.06))
                z = 0.12 + rng.uniform(-0.03, 0.04)
            P[i, j] = (x, y, z)

    def field(t):
        e = np.minimum(X - np.abs(t.x), Y - np.abs(t.y))
        s = np.where(X - np.abs(t.x) < Y - np.abs(t.y), t.y, t.x)
        side = 1 - sstep(0.12, 0.3, e)
        top = 0.42 + grassv(t.p, 3, 1.0) * 1.6 + 0.08 * np.sin(t.y * 20 + nz(t.p, 3, 1) * 2)
        flank = 0.15 + 0.3 * np.clip(t.z / 0.13, 0, 1) + strands(s, -t.z, 22, 2) * 1.2
        c = ramp3(WHEAT, lerp(top, flank, side))
        c = over(c, ramp3(EARTH, 0.55 + nz(t.p, 12, 2, 2) * 0.15), (1 - sstep(-0.02, 0.03, t.z + nz(t.p, 10, 5, 1) * 0.03)) * 0.7)
        for (cx, cy, _), r, _ in stacks:
            c = dim(c, 0.4 * (1 - sstep(r * 0.95, r * 1.4, np.hypot(t.x - cx, t.y - cy))))
        return c
    K.surf(sheetm(P, out=UP, alt=True), field, ao=0.5, texel=0.7, lift=0.8)

    for k, (c, r, h) in enumerate(stacks):
        haystack(K, c, r, h, 10, k + 1)

    # a curtain of wheat just inside the fence hides the edge of the mass
    per = [(X, Y), (-X, Y), (-X, -Y), (X, -Y), (X, Y)]
    for (ax, ay), (bx, by) in zip(per, per[1:]):
        a, b = V(ax, ay, 0) * [0.96, 0.945, 1], V(bx, by, 0) * [0.96, 0.945, 1]
        n = 8 if abs(ax - bx) > 1 else 6
        o = norm(V(0, ay, 0) if abs(ax - bx) > 1 else V(ax, 0, 0))
        for k in range(n):
            p, q = lerp(a, b, (k - 0.12) / n), lerp(a, b, (k + 1.12) / n)
            p, q = p - o * rng.uniform(0, 0.05), q - o * rng.uniform(0, 0.05)
            hh = UP * rng.uniform(0.4, 0.5) + o * 0.04
            N = norm(UP + o * 0.4)
            cardq(K, "wheat", p - UP * 0.03, q - UP * 0.03, q + hh, p + hh, N, (0, 0.5), (1.0, rng.uniform(0.94, 1.0), rng.uniform(0.88, 1.0)), 0.3)
    spots = []
    for i in range(18):
        u = (i + rng.uniform(0, 0.8)) / 18 * 2 * (2 * X + 2 * Y)
        for (ax, ay), (bx, by) in zip(per, per[1:]):
            l = math.hypot(bx - ax, by - ay)
            if u <= l:
                x, y = lerp(ax, bx, u / l), lerp(ay, by, u / l)
                spots.append((x * 0.88, y * 0.84, 0.02, math.degrees(math.atan2(by - ay, bx - ax)) + rng.choice([-60, 60])))
                break
            u -= l
    n_in = 0
    while n_in < 56:
        x, y = rng.uniform(-X + 0.3, X - 0.3), rng.uniform(-Y + 0.25, Y - 0.25)
        if any(math.hypot(x - c[0], y - c[1]) < r * 1.1 for c, r, _ in stacks):
            continue
        spots.append((x, y, 0.04, rng.uniform(0, 180))); n_in += 1
    for x, y, z, yaw in spots:
        s = rng.uniform(0.36, 0.46)
        tuft(K, (x, y, z), s, "wheat", yaw, 1, 0.5, (1.0, rng.uniform(0.93, 1.0), rng.uniform(0.85, 1.0)), 0.3, 1.2, 0.2)

    paddock(wd, [(X, Y), (-X, Y), (-X, -Y), (X, -Y)], (4, 3, 4, 3), 0.56, (0.28, 0.46), 0.085, 0.065)
    return K.done()


# ================================================================ yard props


def well():
    K = Kit("well", 256, 1.4, reach=0.3, seed=7)
    wd = K.wood("wood", OAK, 0.5)
    st = K.batch("stone", stonep(FIELD))
    R, r, H, seg = 0.42, 0.29, 0.46, 12
    C = Courses(TAU * R, 0.15, 0.24, rows=10, seed=4, jitter=0.35, z0=-0.5 + 0.04)
    K.post.append(foot(0.25, 0.25))
    K.surf(revolve([(R + 0.04, -0.12), (R, H - 0.08)], seg), lambda t: rubble(round_s(t, (0, 0), R), t.z, t.p, 0.15, 0.24, FIELD, 0.55, 4, C=C))
    # coping stones
    n = 9
    for i in range(n):
        a = i * 360 / n + 10
        half = math.pi / n
        ro, ri = R + 0.035, r - 0.01
        w1, w0 = ro * math.sin(half) - 0.008, ri * math.sin(half) - 0.006
        d = (ro - ri) * math.cos(half)
        o = [(-w0, -d / 2), (w0, -d / 2), (w1, d / 2), (-w1, d / 2)]
        dd = outward(a)
        M = np.stack([np.cross(dd, UP), dd, UP], 1)
        hh = 0.1 + K.rng.uniform(-0.01, 0.015)
        st.add(jitter(prism(o, hh, 0.025, soft=0.6), 0.006, K.rng), M, polar(a, (ro + ri) / 2 * math.cos(half), H - 0.1), k=(0.03,))
    K.surf(revolve([(r + 0.01, H - 0.08), (r + 0.01, 0.1)], seg), lambda t: dim(rubble(round_s(t, (0, 0), R), t.z, t.p, 0.15, 0.24, FIELD, 0.4, 4, C=C), 0.7 * sstep(H, 0.15, t.z)), texel=0.6, ao=0.3)
    K.surf(cap(np.column_stack([ngon(8, r + 0.02), np.full(8, 0.16)]), UP), lambda t: ramp3(("#10202c", "#1c3a4a", "#2e5a6a"), 0.4 + nz(t.p, 12, 1) * 0.3), texel=0.5, ao=0, glow=0.1)

    G = Gable(0.4, -0.52, 0.52, 1.08, 1.42)
    # the roof ridge runs along x here: build in a turned frame
    for s in (-1, 1):
        beam(wd, (s * 0.36, 0, 0.3), (s * 0.36, 0, 1.36), 0.09, 0.09, (0, 1, 0))
        for q in (-1, 1):
            spar(wd, (s * 0.36, 0, 0.98), (s * 0.36, q * 0.26, 1.17), 0.06, (1, 0, 0), -0.05)
    beam(wd, (-0.4, 0, 1.02), (0.4, 0, 1.02), 0.06, 0.06, hide=())
    # windlass, rope and bucket
    post(wd, (-0.36, 0, 0.78), (0.36, 0, 0.78), 0.045, seg=6, caps=(False, False))
    rp = K.batch("rope", ropep())
    rp.add(tube_([(-0.1, 0, 0.78), (0.1, 0, 0.78)], 0.065, 6, (True, True)))
    rp.add(tube_([(0.03, 0.06, 0.78), (0.03, 0.06, 0.56)], 0.014, 3))
    ir = K.batch("iron", metalp())
    spar(ir, (0.4, 0, 0.78), (0.5, 0, 0.78), 0.04)
    spar(ir, (0.49, 0, 0.8), (0.49, 0.08, 0.66), 0.04)
    spar(wd, (0.48, 0.08, 0.66), (0.6, 0.08, 0.66), 0.045, caps=(False, True))
    bk = K.batch("barrel", barrelp(staves=8, hoops=(0.3, 0.75)))
    bk.add(lathe_([(0.07, -0.07), (0.09, 0.07)], 6, top=True, bot=True), None, (0.03, 0.06, 0.5), h=(0.09, 0.09, 0.07))

    n0 = len(K.items)
    shingle_roof(K, G, rows=3, th=0.04, cols=2, seed=8, w=0.14, under=0.03, tone=0.55)
    soffit(K, G, 0.0, -0.03)
    T = rotm(0, 0, 90)
    for it in K.items[n0:]:
        it["m"] = it["m"].xf(T)
    beam(wd, (-0.58, 0, G.zr + 0.02), (0.58, 0, G.zr + 0.02), 0.08, 0.08, (0, 0.7, 0.7), (True, True), 0.05)
    for p, s in (((0.3, 0.36, 0), 0.24), ((-0.4, 0.2, 0), 0.22), ((0.1, -0.46, 0), 0.24)):
        tuft(K, p, s)
    return K.done()


def barrels():
    K = Kit("barrels", 256, 0.9, reach=0.2, seed=8)
    bk = K.batch("barrel", barrelp(staves=12, hoops=(0.18, 0.82)), ao=0.7)
    cr = K.batch("crate", cratep())
    K.post.append(foot(0.15, 0.2))
    crate(cr, (-0.2, -0.16, -0.04), (0.36, 0.36, 0.38), 8, bev=0.015)
    crate(cr, (0.2, -0.2, -0.04), (0.34, 0.34, 0.36), -10, bev=0.015)
    crate(cr, (-0.24, 0.22, -0.04), (0.3, 0.3, 0.3), 20, bev=0.015)
    barrel(bk, (0.12, 0.2, -0.03), 0.16, 0.42, 9, fine=True)
    barrel(bk, (-0.18, -0.16, 0.34), 0.15, 0.38, 9, tone=0.04, fine=True)
    barrel(bk, (0.2, -0.2, 0.32), 0.14, 0.34, 8, fine=True)
    # one lying on its side
    barrel(bk, (0.43, 0.14, 0.11), 0.13, 0.32, 8, rotm(0, 0, -30) @ rotm(90, 0, 0), -0.05, bot=True)
    shift(K, (-0.07, 0, 0))
    return K.done()


def wheel(K, c, R, s=1, w=0.06, seg=10, spokes=6):
    """A spoked wheel on an axle along x, its outer face toward s."""
    c = V(c)
    a = np.arange(seg + 1) * TAU / seg
    D = np.stack([np.zeros_like(a), np.cos(a), np.sin(a)], 1)
    X = V(s * w / 2, 0, 0)
    ri = R * 0.78
    o0, o1, i1, i0 = c - X + D * R, c + X + D * R, c + X + D * ri, c - X + D * ri
    G = Faces()
    for j in range(seg):
        for A, B, n, k in ((o0, o1, D[j], 0), (o1, i1, X, 1), (i1, i0, -D[j], 2)):
            poly(G, [A[j], A[j + 1], B[j + 1], B[j]], None, (k, j / seg), n)
    K.wheels.append(G.mesh())
    for j in range(spokes // 2):
        t = j * TAU / spokes + 0.3
        d = V(0, math.cos(t), math.sin(t)) * ri * 1.05
        e = V(0, -math.sin(t), math.cos(t)) * 0.024
        # two crossed strips read from both sides
        K.wheels.append(quadm([c - d - e, c + d - e, c + d + e, c - d + e], None, (3, 0), X))
        f = X * 0.7
        K.wheels.append(quadm([c - d - f, c + d - f, c + d + f, c - d + f], None, (3, 0), e))
    hub = lathe_([(R * 0.24, -w), (R * 0.2, w * 1.3)], 5, top=True).xf(axes((0, 0, 0), (s, 0, 0)), c)
    K.wheels.append(withuv(hub, 4.0, 0.0))


def emit_wheels(K):
    def paint(t):
        k = np.round(t.u)
        g = nz(t.p, 30, 2, 2) * 0.1
        c = ramp3(OAK, 0.55 + g)
        c = np.where((k == 0)[:, None], ramp3(IRONP, 0.5 + g * 2), c)
        c = np.where((k == 2)[:, None], ramp3(OAK, 0.3 + g), c)
        return np.where((k == 4)[:, None], ramp3(OAK, 0.4 + g), c)
    K.surf(K.wheels, paint, ao=0.5)


def cart():
    K = Kit("cart", 256, 1.2, reach=0.25, seed=9)
    K.wheels = []
    wd = K.wood("wood", OAK, 0.52)
    L, W, Z = 0.4, 0.27, 0.3      # half length along y, half width, bed height
    R = 0.24
    # the cart rests tipped forward on its handles
    T = rotm(12, 0, 0)
    piv = V(0, -0.05, R)
    at = lambda x, y, z: piv + T @ (V(x, y, z) - piv)

    bed = cbox((W, L, 0.025), 0, ()).xf(T, at(0, 0, Z))
    K.surf(bed, lambda t: boards(t.x, t.y, 0.108, OAK, 0.5, 0.1, 3))
    # side boards, splayed
    sides = []
    H = 0.17
    for s in (-1, 1):
        q = [at(s * W, -L, Z), at(s * W, L, Z), at(s * (W + 0.05), L, Z + H), at(s * (W + 0.05), -L, Z + H)]
        sides.append(quadm(q, None, [(0, 0), (2 * L, 0), (2 * L, H), (0, H)], (s, 0, 0)))
        for y in (-L + 0.03, L - 0.03):
            spar(wd, at(s * (W + 0.01), y, Z - 0.03), at(s * (W + 0.065), y, Z + H + 0.04), 0.05, (s, 0, 0), -0.08)
        # shafts
        beam(wd, at(s * 0.2, -L - 0.04, Z - 0.05), at(s * 0.2, L + 0.48, Z - 0.05), 0.055, 0.055, UP, (False, True), -0.03, taper=0.8)
    q = [at(-W, -L, Z), at(W, -L, Z), at(W + 0.05, -L - 0.03, Z + H), at(-W - 0.05, -L - 0.03, Z + H)]
    sides.append(quadm(q, None, [(0, 0), (2 * W, 0), (2 * W, H), (0, H)], (0, -1, 0)))
    K.surf(sides, lambda t: boards(t.v, t.u, H / 2, OAK, 0.58, 0.1, 5), ao=0.5)
    for s in (-1, 1):
        spar(wd, at(s * (W + 0.05), -L - 0.02, Z + H), at(s * (W + 0.05), L + 0.02, Z + H), 0.05, UP, 0.08)
    spar(wd, (-W - 0.1, piv[1], R), (W + 0.1, piv[1], R), 0.06, UP, -0.15)
    for s in (-1, 1):
        wheel(K, (s * (W + 0.1), piv[1], R - 0.02), R, s, seg=9)
    emit_wheels(K)
    # load: a barrel and two crates
    bk = K.batch("barrel", barrelp(staves=10, hoops=(0.2, 0.8)))
    barrel(bk, at(-0.06, -0.2, Z + 0.19), 0.16, 0.34, 8, T)
    cr = K.batch("crate", cratep())
    cr.add(cbox((0.13, 0.13, 0.12), 0, ("-z",)), T @ rotm(0, 0, 12), at(0.08, 0.14, Z + 0.14), h=(0.13, 0.13, 0.12))
    cr.add(cbox((0.09, 0.09, 0.08), 0, ("-z",)), T @ rotm(0, 0, -20), at(0.07, 0.13, Z + 0.34), h=(0.09, 0.09, 0.08))
    shift(K, (0, -0.2, 0))
    return K.done()


def woodpile():
    K = Kit("woodpile", 128, 1.0, reach=0.2, seed=10)
    base = logp(BARKP, 0.58, 6, CUT, 0.66, 2, rim=0.0)

    def paint(t, L):
        c = base(t, L)
        end = np.abs(L.n[:, 2]) > 0.75
        x, y, r = L.q[:, 0], L.q[:, 1], L.h[:, 0]
        d = np.hypot(x, y) / r
        a = np.arctan2(y, x) - L.r * 20
        v = 0.75 + (L.r - 0.5) * 0.25 + 0.08 * np.sin(d * 13) - 0.1 * d
        v = v - 0.35 * (1 - sstep(0.03, 0.1, np.abs((a + math.pi) % TAU - math.pi) * d)) * (L.r > 0.4)
        e = over(ramp3(CUT, v), ramp3(BARKP, 0.3 + 0 * d), sstep(0.72, 0.86, d))
        return np.where(end[:, None], e, c)
    lg = K.batch("logs", paint, ao=0.5)
    rng = K.rng
    r, L = 0.095, 0.52
    K.post.append(foot(0.15, 0.2))
    M = axes((0, 0, 0), (0, 1, 0))
    rows = (4, 3, 2)
    for i, n in enumerate(rows):
        for j in range(n):
            x = (j - (n - 1) / 2) * r * 2.0
            z = r * 0.85 + i * r * 1.72
            rr = r * rng.uniform(0.94, 1.06)
            y0, y1 = -L / 2 + rng.uniform(-0.05, 0.03), L / 2 + rng.uniform(-0.04, 0.06)
            outer = j in (0, n - 1) or i == len(rows) - 1
            m = tube_([(0, 0, -(y1 - y0) / 2), (0, 0, (y1 - y0) / 2)], rr * (1.0 if outer else 1.06), 7 if outer else 6, (True, True), ph=rng.uniform(0, 60), side=(1, 0, 0))
            fn = fnorms(m) @ M.T
            end = np.abs(fn[:, 1]) > 0.7
            if outer:
                # faces turned into the pile or to the ground stay unseen
                inward = norm(V(-np.sign(x) if j in (0, n - 1) else 0, 0, -1.0 if i < 2 else -1.5))
                m = keep(m, end | (fn @ inward < 0.55))
            else:
                m = keep(m, end)
            lg.add(m, M, (x, (y0 + y1) / 2, z), h=(rr, rr, (y1 - y0) / 2))
    # one more lying loose in front
    a, b = V(-0.3, 0.42, 0.07), V(0.14, 0.5, 0.07)
    l = np.linalg.norm(b - a); M2 = axes(a, b)
    m = tube_([(0, 0, -l / 2), (0, 0, l / 2)], 0.085, 7, (True, True), side=(1, 0, 0))
    lg.add(keep(m, (fnorms(m) @ M2.T)[:, 2] > -0.6), M2, (a + b) / 2, h=(0.085, 0.085, l / 2))
    # darkness fills the gaps between the logs
    F = Faces()
    for y in (-0.2, 0.2):
        poly(F, [(-0.34, y, -0.03), (0.34, y, -0.03), (0.12, y, 0.42), (-0.12, y, 0.42)], (0, np.sign(y), 0))
    K.surf(F.mesh(), "#24160c", texel=0.2, ao=0, occ=False)
    wd = K.wood("wood", OAK, 0.45)
    for s in (-1, 1):
        spar(wd, (s * 0.4, 0.04, -0.1), (s * 0.41, 0.04, 0.36), 0.07, (s, 0, 0), caps=(False, True))
    shift(K, (0, -0.12, 0))
    return K.done()


def sign():
    K = Kit("sign", 128, 0.8, reach=0.15, seed=11)
    wd = K.wood("wood", OAK, 0.5)
    post(wd, (0, 0, -0.12), (0, 0, 0.86), 0.06, 0.055, 6)
    bd = K.batch("board", signp, texel=1.6)
    for z, s, tilt, L, turn in ((0.7, 1, 5, 0.58, 0), (0.47, -1, -6, 0.54, 25)):
        o = np.array([(-L / 2, -0.085), (L / 2 - 0.11, -0.085), (L / 2, 0), (L / 2 - 0.11, 0.085), (-L / 2, 0.085)])
        o[:, 0] *= s
        m = extrude(o, -0.025, 0.025, back=True)
        d = outward(turn)
        W = Wall(d * 0.08 + UP * z, d)
        # seen from the front the viewer's right is -x
        W = W.sub(-s * 0.08, 0)
        bd.add(m, W.M @ axis_angle((0, 0, 1), tilt), W.o, h=(L / 2, 0.085, 0.025), k=(s,))
    R = Rocks(2)
    cobble(R, (0.09, 0.05, 0), (0.08, 0.07, 0.08), 5, 3, -0.05, mid=0, top=0.7)
    cobble(R, (-0.08, -0.05, 0), (0.07, 0.07, 0.07), 5, 4, -0.05, mid=0, top=0.7)
    R.emit(K, lambda t, L: ramp3(WARMROCK, rockv(t, L, 0.5, 4.0, 0.01, 3, cracks=0)))
    tuft(K, (-0.07, 0.08, 0), 0.22)
    return K.done()


def signp(t, L):
    x, y = L.q[:, 0] * L.k[:, 0], L.q[:, 1]
    hx, hy = L.h[:, 0], L.h[:, 1]
    v = 0.58 + streaks(y, x, L.r) * 0.16 + (L.r - 0.5) * 0.1 + 0.1 * y / hy
    e = np.minimum(np.minimum(hy - np.abs(y), x + hx), (hx - x) * 0.6 - np.abs(y) * 0.77)
    v = v + 0.14 * (1 - sstep(0.0, 0.018, e)) * (y > 0) - 0.12 * (1 - sstep(0.0, 0.018, e)) * (y <= 0)
    # a split running in from the tail and a carved arrow toward the point
    v = v - 0.35 * (1 - sstep(0.002, 0.008, np.abs(y - 0.055 + (x + hx) * 0.05))) * (1 - sstep(0.05, 0.14, x + hx))
    c = ramp3(PALE, v)
    ax = -0.03
    chev = np.minimum(sd_seg(x, y, ax, 0, ax - 0.07, 0.045, 0.011), sd_seg(x, y, ax, 0, ax - 0.07, -0.045, 0.011))
    chev = np.minimum(chev, sd_seg(x, y, ax, 0, ax - 0.17, 0, 0.01))
    c = dim(c, 0.5 * fill(chev, 0.005))
    nail = np.minimum(np.hypot(x - 0.08, y - 0.04), np.hypot(x - 0.08, y + 0.04))
    c = over(c, "#2a2a30", fill(nail - 0.014, 0.004))
    return np.where((np.abs(L.n[:, 2]) < 0.5)[:, None], ramp3(PALE, 0.38 + 0.1 * t.n[:, 2]), c)


def boat():
    K = Kit("boat", 256, 1.2, reach=0.2, ground=False, seed=12)
    L, B = 0.62, 0.28     # half length, half beam
    n = 8
    ts = np.linspace(-1, 1, n + 1)
    ts = np.sign(ts) * np.abs(ts) ** 0.9
    width = lambda t: B * max(1 - abs(t) ** 2.2, 0) ** 0.7 + 0.015
    sheer = lambda t: 0.2 + 0.09 * abs(t) ** 2.5
    keel = lambda t: -0.08 + 0.12 * abs(t) ** 3
    FL = 0.05             # the floor stays above the waterline

    def outer(t):
        w, s, k = width(t), sheer(t), keel(t)
        return [V(px * w, t * L, k + (s - k) * pz) for px, pz in ((-1, 1), (-0.9, 0.5), (-0.55, 0.1), (0, 0), (0.55, 0.1), (0.9, 0.5), (1, 1))]

    def inner(t):
        w, s = max(width(t) - 0.035, 0.004), sheer(t)
        f = max(FL, keel(t) + 0.06)
        return [V(px * w, t * L * 0.95, f + (s - f) * pz) for px, pz in ((-1, 1), (-0.7, 0), (0.7, 0), (1, 1))]
    O = np.array([outer(t) for t in ts]); I = np.array([inner(t) for t in ts])
    UO = np.array([[(j / 6, t * L) for j in range(7)] for t in ts])
    UI = np.array([[(u, t * L) for u in (0, 0.3, 0.7, 1)] for t in ts])
    out = sheetm(O, UO, lambda p: (p - [0, 0, 0.4]) * [1, 0.3, 1])
    inn = sheetm(I, UI, lambda p: -(p - [0, 0, 0.5]) * [1, 0.3, 1])

    def hullp(t):
        a = np.abs(t.u - 0.5) * 2
        c = boards(a * 0.32, t.v, 0.08, OAK, 0.6, 0.1, 2, gap=0.006)
        c = over(c, ramp3(("#5a1c14", "#7a2a1c", "#94382a"), 0.5 + nz(t.p, 20, 1, 1) * 0.2), sstep(0.78, 0.81, a))
        return dim(c, 0.4 * (1 - sstep(-0.02, 0.06, t.z)))

    def innp(t):
        c = boards(t.u * 0.6, t.v, 0.075, OAK, 0.55, 0.1, 4, gap=0.006)
        rib = np.abs((t.v / 0.16 + 0.5) % 1 - 0.5) * 0.16
        c = over(c, ramp3(OAK, 0.4 + 0 * rib), fill(rib - 0.015) * (np.abs(t.u - 0.5) > 0.2))
        return dim(c, 0.35 * (1 - sstep(0.0, 0.12, np.abs(np.abs(t.u - 0.5) - 0.2))))
    K.surf(out, hullp, ao=0.3)
    K.surf(inn, innp, ao=0.6, lift=0.3)
    rim = [sheetm([[O[i, 0], I[i, 0]] for i in range(n + 1)], out=UP, smooth=False), sheetm([[O[i, 6], I[i, 3]] for i in range(n + 1)], out=UP, smooth=False)]
    K.surf(rim, lambda t: ramp3(PALE, 0.5 + nz(t.p, 20, 1, 1) * 0.1), ao=0.3)
    wd = K.wood("wood", PALE, 0.5)
    for t in (-0.5, 0.0, 0.45):
        w = (width(t) - 0.03) * 0.95
        z = sheer(t) - 0.06
        beam(wd, (-w, t * L, z), (w, t * L, z), 0.12, 0.03, UP, hide=("-y",))
    for s in (-1, 1):
        beam(wd, (0, s * (L - 0.03), 0.02), (0, s * (L + 0.01), 0.33), 0.05, 0.06, (0, s, 0), (False, True), -0.15)
    # a pair of oars across the thwarts
    for s in (-1, 1):
        a, b = V(s * 0.13, -0.42, 0.19), V(s * 0.06, 0.22, 0.17)
        spar(wd, a, b, 0.035, UP)
        d = norm(b - a)
        beam(wd, b, b + d * 0.18, 0.08, 0.02, UP, (False, False), 0.1, ("-y",))
    return K.done()


# ================================================================ fences and markers


def fence():
    K = Kit("fence", 128, 1.0, reach=0.15, ao=0.4, seed=13)
    lg = K.batch("logs", logp(OAK, 0.58, 6, CUT, 0.55, 3, rim=0.2))
    K.post.append(foot(0.2, 0.25))
    L = 1.7
    for x, h, lean in ((-L / 4, 0.7, 0.012), (L / 4, 0.67, -0.015)):
        log(lg, (x, 0, -0.12), (x + lean, 0.005, h), 0.065, 0.058, 6, (False, True), ph=15)
    for z, dz in ((0.2, 0.02), (0.37, -0.015), (0.54, 0.015)):
        # rails meet their neighbours end on at the same height
        pts = [(-L / 2, 0.0, z), (-L / 4, 0.0, z + dz), (L / 4, 0.0, z - dz), (L / 2, 0.0, z)]
        m = tube_(pts, 0.042, 5, (False, False), ph=90, side=(0, 1, 0), sy=1.15)
        M = axes((-L / 2, 0, z), (L / 2, 0, z))
        lg.add(m, M, (0, 0, z), h=(0.045, 0.045, L), k=(0.05,), world=True)
    return K.done()


def drywall():
    K = Kit("drywall", 256, 1.0, reach=0.2, seed=14)
    L, H = 2.0, 0.6
    rng = K.rng
    C = Courses(L, 0.13, 0.27, rows=12, seed=21, jitter=0.45, z0=-0.5)
    # core, its section the same at both ends
    n = 4
    xs = np.linspace(-L / 2, L / 2, n + 1)
    P = []
    for i, x in enumerate(xs):
        e = 0.0 if i in (0, n) else 1.0
        w = 0.17 + e * rng.uniform(-0.015, 0.02)
        top = 0.47 + e * rng.uniform(-0.02, 0.02)
        P.append([(x, 0.21, -0.12), (x, w + 0.02, 0.2), (x, w - 0.02, top - 0.03), (x, 0, top), (x, -w + 0.02, top - 0.03), (x, -w - 0.02, 0.2), (x, -0.21, -0.12)])
    P = np.array(P)
    core = sheetm(P, out=lambda p: p * [0, 1, 1] - [0, 0, 0.1], smooth=False)

    def paint(t):
        s = np.where(t.n[:, 1] < 0, -t.x + 0.7, t.x)
        # sample noise on a loop so that the ends agree
        a = t.x / L * TAU
        Q = np.column_stack([np.cos(a) * L / TAU, np.sin(a) * L / TAU, t.z + t.y])
        c = rubble(s, t.z, Q, 0.13, 0.27, WARMROCK, 0.52, 21, 0.014, C=C, round_=0.45)
        k = nz(Q, 6, 3) + 0.5 * t.n[:, 2] - 0.3
        return over(c, ramp3(MOSS, 0.5 + nz(Q, 30, 2, 2) * 0.2), sstep(0.45, 0.55, k) * 0.9)
    K.post.append(foot(0.2, 0.25))
    K.surf(core, paint)
    ends = [quadm(P[0], (-1, 0, 0)), quadm(P[-1], (1, 0, 0))]
    K.surf(ends, lambda t: rubble(t.y, t.z, t.p, 0.13, 0.27, WARMROCK, 0.45, 5), texel=0.4)

    R = Rocks(8)
    # coping of uneven rounded stones
    ws = np.array([0.3, 0.2, 0.26, 0.17, 0.32, 0.22, 0.28, 0.25])
    ws = ws / ws.sum() * L
    hs = [0.15, 0.11, 0.14, 0.1, 0.15, 0.12, 0.13, 0.11]
    x0 = -L / 2
    for i, w in enumerate(ws):
        x = x0 + w / 2; x0 += w
        hw_ = w / 2 * 1.04
        d = rng.uniform(0.17, 0.2)
        z0 = 0.44
        o = np.array([(1, -0.6), (1, 0.6), (0.3, 1), (-1, 0.7), (-1, -0.6), (-0.2, -1)]) * [hw_, d]
        o = o * rng.uniform(0.88, 1.08, (6, 2))
        if i % 2:
            o = o[::-1] * [-1, 1]
        A = np.column_stack([o + (x, 0), np.full(6, z0 - 0.03)])
        A[:, 0] = np.clip(A[:, 0], -L / 2 - 0.01, L / 2 + 0.01)
        mid = (o + np.roll(o, -1, 0)) / 2 * [0.86, 0.82]
        sh = rng.uniform(-0.015, 0.015, 2)
        sl = rng.uniform(-0.15, 0.15, 2)
        B = np.column_stack([mid + (x, 0) + sh, np.minimum(z0 + hs[i] + mid @ sl + rng.uniform(-0.01, 0.01, 6), H)])
        si = R.stone((x, 0, z0 + 0.06), (hw_, d, 0.09), rng.uniform(-0.06, 0.06))
        ctr = V(x, 0, z0 - 0.04)
        N = lambda p: norm((p - ctr) / [hw_, d, 0.2])
        for j in range(6):
            q = (j + 1) % 6
            for T in ((A[j], A[q], B[j]), (A[q], B[q], B[j])):
                T = np.array(T)
                fn = norm(fnorm(T))
                R.facet(si, T, None, norm(lerp(np.broadcast_to(fn, (3, 3)), N(T), 0.55)))
        R.facet(si, B, UP, norm(N(B) + UP))
    # a few stones standing proud of each face
    for s in (1, -1):
        for i in range(3):
            x = -L / 2 + (i + 0.5 + rng.uniform(-0.25, 0.25)) * L / 3
            z = rng.choice([0.1, 0.22, 0.33]) + rng.uniform(-0.02, 0.02)
            w, h = rng.uniform(0.11, 0.16), rng.uniform(0.055, 0.07)
            y = s * (0.2 - z * 0.12)
            A = np.array([(x - w, y - s * 0.03, z - h), (x + w, y - s * 0.03, z - h), (x + w, y - s * 0.03, z + h), (x - w, y - s * 0.03, z + h)])
            j_ = rng.uniform(0.55, 0.85, 4)
            B = np.array([(x - w * j_[0], y + s * 0.035, z - h * 0.7), (x + w * j_[1], y + s * 0.035, z - h * 0.6), (x + w * j_[2], y + s * 0.03, z + h * 0.7), (x - w * j_[3], y + s * 0.03, z + h * 0.6)])
            si = R.stone((x, y, z), (w, 0.05, h), 0.04)
            R.facet(si, B, (0, s, 0), norm((B - [x, y - s * 0.08, z]) / [w, 0.1, h]))
            for j, o in ((2, UP), (1, V(1, 0, 0)), (3, V(-1, 0, 0))):
                k = (j + 1) % 4
                R.facet(si, [A[j], A[k], B[k], B[j]], o)
    R.emit(K, rockp(WARMROCK, 0.4, moss=0.2, seed=5, f=1.2, edge=0.0, foot=0.2, cracks=0.3, facet=0.05, grad=0.1))
    return K.done()


def palisade():
    K = Kit("palisade", 256, 1.2, reach=0.2, seed=15)
    L, n = 2.1, 12
    rng = K.rng
    lg = K.batch("logs", logp(BARKP, 0.62, 6), ao=0.8)
    tips = K.batch("tips", tipp, ao=0.4)
    K.post.append(foot(0.3, 0.3))
    step_ = L / n
    RZ = 0.62
    lg.post.append(lambda t, c: dim(c, 0.4 * (1 - sstep(0.03, 0.1, np.abs(t.z - RZ + 0.02)))))
    seg = 6
    for i in range(n):
        x = -L / 2 + (i + 0.5) * step_
        r = step_ * 0.56 * rng.uniform(0.96, 1.03)
        h = 1.08 + rng.uniform(-0.07, 0.07)
        tip = 0.2
        y = rng.uniform(-0.012, 0.012)
        ph = rng.uniform(0, 20)
        a = math.radians(ph) + np.arange(seg) * TAU / seg
        D = np.stack([np.cos(a), np.sin(a), np.zeros(seg)], 1)
        zt = h - tip + np.where(np.arange(seg) % 2, -0.05, 0.02) * rng.uniform(0.6, 1.3, seg)
        c = V(x, y, 0)
        lo = c + D * r * 1.04 - UP * 0.12
        hi = c + D * r + np.outer(zt, UP)
        G = Faces()
        for j in range(seg):
            k = (j + 1) % seg
            G.poly([lo[j], lo[k], hi[k], hi[j]], [D[j], D[k], D[k], D[j]])
        rr = rng.random()
        lg.add(G.mesh(), None, c, h=(r, r, h), r=rr, world=True)
        apex = c + V(rng.uniform(-0.015, 0.015), rng.uniform(-0.015, 0.015), h)
        T = Faces()
        for f in range(3):
            A, B, Cc = hi[2 * f], hi[2 * f + 1], hi[(2 * f + 2) % seg]
            fn = norm(np.cross(Cc - A, apex - A))
            o = 4.0 * f
            T.poly([apex, A, B], fn, [(o, 1), (o - 1, 0.2), (o, 0)])
            T.poly([B, Cc, apex], fn, [(o, 0), (o + 1, 0.2), (o, 1)])
        tips.add(T.mesh(), None, c, h=(r, r, h), r=rr, world=True)
    # rope along the front, dipping between stakes
    rp = K.batch("rope", ropep(pitch=0.07), texel=1.5, ao=0.3)
    P, U = [], []
    for i in range(n + 1):
        for half in ((0, 1) if i < n else (0,)):
            x = -L / 2 + (i + 0.5 * half) * step_
            y = 0.115 if half else 0.075
            z = RZ + (0.01 if half else -0.012)
            P.append([(x, y - 0.01, z + 0.035), (x, y + 0.02, z), (x, y - 0.01, z - 0.035)])
            U.append([(0, x), (0.3, x), (0.6, x)])
    rp.add(sheetm(P, U, (0, 1, 0)), None, (0, 0, RZ), h=(L, 0.1, 0.05), world=True)
    wd = K.wood("wood", OAK, 0.42)
    for z in (0.3, 0.75):
        beam(wd, (-L / 2, -0.12, z), (L / 2, -0.12, z), 0.1, 0.06, (0, -1, 0), hide=("-y",))
    return K.done()


def tipp(t, L):
    f = np.floor((L.a + 2) / 4)
    x = L.a - f * 4
    r = hsh(f, L.r * 91)
    g = streaks(x * 0.05, L.b * 0.25, r, 1.2)
    v = 0.6 + (r - 0.5) * 0.2 + (L.r - 0.5) * 0.12 + g * 0.12 + 0.15 * L.b - 0.2 * (1 - sstep(0, 0.3, L.b))
    return ramp3(CUT, v)


def cagep(t, L):
    a = (np.arctan2(t.x, t.y) / TAU * 6) % 1
    bar = np.minimum(np.minimum(a, 1 - a) * 0.12, np.minimum(np.abs(t.z - 0.785), np.abs(t.z - 0.7)))
    on = np.maximum(fill(bar - 0.016, 0.005), 1 - sstep(0.62, 0.64, t.z))
    iron_ = ramp3(IRONP, 0.55 + 0.2 * t.n[:, 2] + nz(t.p, 30, 1, 1) * 0.1 - 0.2 * sstep(0.005, 0.016, bar))
    coal = ramp3(("#3a0e06", "#8a2c0a", "#c85a14"), 0.3 + (t.z - 0.62) * 3 + nz(t.p, 40, 3, 2) * 0.4)
    return over(coal, iron_, on)


def torch():
    K = Kit("torch", 128, 0.8, reach=0.12, ao=0.3, seed=16)
    lg = K.batch("logs", logp(BARKP, 0.62, 5))
    ir = K.batch("iron", metalp(tone=0.5))
    cg = K.batch("cage", cagep, glow=0.25, texel=2.0)
    log(lg, (0, 0, -0.12), (0, 0, 0.58), 0.045, 0.04, 5, (False, False))
    cg.add(lathe_([(0.045, 0.55), (0.1, 0.63), (0.135, 0.8)], 6, hard=30))
    ir.add(revolve([(0.135, 0.8), (0.105, 0.72)], 6))
    for i in range(6):
        a = i * 60
        p = polar(a, 0.13, 0.79)
        e = np.cross(outward(a), UP) * 0.022
        ir.add(quadm([p - e, p + e, polar(a, 0.155, 0.86)], outward(a)))
    K.surf(lathe_([(0.11, 0.72), (0.0, 0.78)], 6), lambda t: ramp3(("#5a1406", "#a83a0c", "#d8701c", "#e8a040"), 0.5 + nz(t.p, 40, 2, 2) * 0.5), glow=0.9, ao=0, texel=1.5)
    K.mark("torch", (0, 0, 0.78))
    return K.done()


def banner():
    K = Kit("banner", 128, 1.4, reach=0.1, ao=0.3, seed=17)
    wd = K.wood("wood", OAK, 0.5, texel=0.6)
    gd = K.batch("gold", metalp(GILT, 0.55), texel=0.6)
    # seen from the front the cloth hangs to the viewer's right, toward -x
    px = 0.2
    post(wd, (px, 0, -0.12), (px, 0, 1.3), 0.035, 0.03, 5, (False, False))
    gd.add(lathe_([(0.03, 1.28), (0.055, 1.33), (0.0, 1.42)], 5, (px, 0, 0), flat=True))
    zt = 1.22
    post(wd, (px + 0.08, 0.0, zt), (px - 0.5, 0.0, zt), 0.022, seg=4, caps=(True, True))
    gd.add(lathe_([(0.0, -0.03), (0.035, 0.0), (0.0, 0.03)], 4, (px - 0.52, 0, zt)))
    w, h = 0.36, 0.62
    cx = px - 0.27
    hang(K.P, None, (cx, 0.0, zt - 0.01), (0, 1, 0), w, h, "crest", "point", nu=4, nv=5, still=True, texel=2.2, mark=0.7, folds=2.0)
    K.P.parts[-1].ao = 0.0
    R = Rocks(4)
    cobble(R, (px, 0, 0), (0.1, 0.1, 0.1), 5, 6, -0.05)
    R.emit(K, lambda t, L: ramp3(WARMROCK, rockv(t, L, 0.5, 4.0, 0.012, 3, cracks=0)), texel=0.6)
    # only the cloth moves; the pole and the stone at its foot stay put
    K.P.sway = lambda v: np.clip((zt - 0.03 - v[:, 2]) / h, 0, 1) ** 1.2 * (v[:, 0] < px - 0.07) * (v[:, 2] > 0.3) * 0.8
    return K.done()


def stump():
    K = Kit("stump", 128, 0.6, reach=0.15, seed=18)
    rng = K.rng
    H, r, roots = 0.4, 0.19, 5
    # each root is a blunt ridge of two columns with a hollow after it
    seg = roots * 3
    base = np.arange(roots) * TAU / roots + rng.uniform(-0.15, 0.15, roots) + 0.3
    amp = rng.uniform(0.75, 1.15, roots)
    ang, k = [], []
    for i in range(roots):
        w = TAU / roots
        ang += [base[i] - w * 0.12, base[i] + w * 0.12, base[i] + w * 0.5]
        k += [amp[i], amp[i] * rng.uniform(0.85, 1.05), 0.0]
    a = np.array(ang + [ang[0] + TAU]); k = np.array(k + [k[0]])
    D = np.stack([np.cos(a), np.sin(a), np.zeros(seg + 1)], 1)
    top = H + 0.025 * np.cos(a - 0.5)
    # (height, flare, reach of the roots, how far the roots sink)
    prof = [(-0.1, 1.15, 0.9, 0.0), (0.03, 1.12, 0.85, 0.02), (0.14, 1.04, 0.3, 0.03), (None, 1.0, 0.0, 0.0)]
    P = np.array([D * (r * (s + f * k))[:, None] + np.outer(top if z is None else z - dz * k, UP) for z, s, f, dz in prof])
    U = np.array([[(a[j] / TAU, P[i, j, 2]) for j in range(seg + 1)] for i in range(len(prof))])
    body = sheetm(P, U, lambda p: p * [1, 1, 0])

    def paint(t):
        c = ramp3(BARKP, 0.58 + barkv(t.u, t.v, 0.3, 1.2, 14) + 0.1 * t.n[:, 2] - 0.15 * (1 - sstep(0, 0.12, t.z)))
        m = nz(t.p, 7, 4) + 0.5 * t.n[:, 2] - 0.8 * t.z - 0.1
        return over(c, ramp3(MOSS, 0.5 + nz(t.p, 30, 1, 2) * 0.2), sstep(0.4, 0.5, m))
    K.surf(body, paint)
    K.surf(cap(P[-1, :seg], UP), lambda t: rings(t.x - 0.01, t.y, r, CUT, 0.52, 4, 2.0, BARKP, 0.14), texel=1.5)
    return K.done()


def fallen():
    K = Kit("log", 128, 1.0, reach=0.15, seed=19)
    L, r = 1.25, 0.17
    seg = 8
    xs = [-L / 2, -L / 6, L / 6, L / 2]
    rs = [r, r * 0.97, r * 0.9, r * 0.84]
    cs = [V(x, 0.04 * math.sin(i * 1.3), rr * 0.8) for i, (x, rr) in enumerate(zip(xs, rs))]
    a = np.arange(seg + 1) * TAU / seg + TAU / seg / 2
    D = np.stack([np.zeros_like(a), np.cos(a), np.sin(a)], 1)
    rng = K.rng
    brk = np.append(rng.uniform(-0.06, 0.08, seg), 0); brk[seg] = brk[0]
    P = np.array([c + D * rr for c, rr in zip(cs, rs)])
    P[-1, :, 0] += brk
    U = np.array([[(j / seg, x) for j in range(seg + 1)] for x in xs])
    body = sheetm(P, U, lambda p: p * [0, 1, 1] - [0, 0, r * 0.8])
    body = keep(body, fnorms(body)[:, 2] > -0.9)

    def paint(t):
        c = ramp3(BARKP, 0.58 + barkv(t.u, t.v, 0.6, 1.0, 12) + 0.08 * t.n[:, 2])
        k = nz(t.p, 4, 3) * 0.8 + 0.6 * t.n[:, 2] - 0.62 + nz(t.p, 25, 4, 1) * 0.2
        return over(dim(c, 0.3 * sstep(-0.1, 0, k)), ramp3(MOSS, 0.45 + nz(t.p, 30, 1, 2) * 0.2 + 0.2 * k), sstep(0, 0.06, k))
    K.surf(body, paint)
    K.surf(cap(P[0, :seg], (-1, 0, 0)), lambda t: rings(t.y - cs[0][1], t.z - cs[0][2], r, CUT, 0.58, 4, 3.0), texel=1.4)
    # the broken end, hollowed
    Fc = Faces()
    ctr = cs[-1] - V(0.1, 0, 0)
    for j in range(seg):
        poly(Fc, [P[-1, j], P[-1, j + 1], ctr], None, None, (1, 0, 0))
    K.surf(Fc.mesh(), lambda t: ramp3(CUT, 0.1 + 2.5 * np.hypot(t.y - ctr[1], t.z - ctr[2]) + nz(t.p, 30, 1, 1) * 0.1))
    lg = K.batch("logs", logp(BARKP, 0.58, 5))
    log(lg, cs[1] + V(0, 0.05, 0.08), cs[1] + V(0.1, 0.17, 0.26), 0.065, 0.05, 5, (False, True))
    log(lg, cs[2] + V(0, -0.08, 0.02), cs[2] + V(0.1, -0.27, 0.1), 0.055, 0.045, 5, (False, True))
    return K.done()


# ================================================================ rocks


WORN = ((0.12, 1.0, 0.95), (0.6, 0.85, 0.98), (1.1, 0.5, 0.98))
WORN2 = ((0.15, 1.0, 0.95), (0.75, 0.8, 0.98))


def boulder():
    K = Kit("boulder", 128, 1.0, reach=0.25)
    R = Rocks(3)
    R.hull(worn_pts((-0.05, -0.03, 0.28), (0.5, 0.45, 0.6), 5, 8, 0.09, 20, (0, -4), 0.86, rings_=WORN), soft=0.45, merge=14)
    R.hull(worn_pts((0.36, 0.2, 0.08), (0.22, 0.2, 0.26), 8, 5, 0.12, 50, flat=0.85, rings_=WORN2), soft=0.45, merge=14)
    R.hull(worn_pts((-0.4, 0.26, 0.05), (0.16, 0.14, 0.18), 9, 5, 0.12, 100, flat=0.85, rings_=WORN2), soft=0.45, merge=14)
    R.emit(K, rockp(WARMROCK, 0.46, moss=0.4, seed=2, f=1.2, edge=0.03, split=1.0, cracks=0.7), cull=True, lift=0.2)
    return K.done()


def rocks():
    K = Kit("rocks", 128, 1.0, reach=0.25)
    R = Rocks(4)
    for c, r, s, n, yaw in (((0.0, -0.14, 0.22), (0.34, 0.3, 0.46), 11, 6, 10), ((0.3, 0.06, 0.13), (0.25, 0.22, 0.3), 12, 6, 60),
                            ((-0.3, 0.08, 0.13), (0.26, 0.23, 0.3), 13, 6, 120), ((0.02, 0.3, 0.06), (0.18, 0.16, 0.19), 14, 5, 30),
                            ((0.26, -0.34, 0.05), (0.16, 0.14, 0.18), 15, 5, 80)):
        R.hull(worn_pts(c, r, s, n, 0.12, yaw, (0, 8 * (s % 3 - 1)), 0.85, rings_=WORN if n > 5 and s == 11 else WORN2), soft=0.45, merge=14)
    R.emit(K, rockp(WARMROCK, 0.47, seed=4, f=1.3, edge=0.028, split=0.8, cracks=0.6), cull=True)
    return K.done()


def pebble():
    K = Kit("pebble", 128, 0.5, reach=0.1)
    R = Rocks(5)
    pebble_(R, (-0.08, 0.0, 0.0), (0.12, 0.1, 0.11), 1, seg=6)
    pebble_(R, (0.13, 0.07, 0.0), (0.08, 0.07, 0.075), 2, yaw=40, tone=0.05)
    pebble_(R, (0.07, -0.11, 0.0), (0.065, 0.06, 0.055), 3, seg=4, yaw=80, tone=-0.05)
    pebble_(R, (-0.06, 0.16, 0.0), (0.05, 0.045, 0.045), 4, seg=4, yaw=20)
    R.emit(K, lambda t, L: dim(ramp3(WARMROCK, rockv(t, L, 0.42, 4.0, 0.0, 3, cracks=0, facet=0.06, grad=0.25)), 0.25 * (1 - sstep(0, 0.04, t.z))))
    return K.done()


def crag():
    K = Kit("crag", 256, 2.2, reach=0.4, seed=20)
    R = Rocks(20)
    rng = K.rng
    # the crown stands off to one side; the rest steps down toward +x +y
    C = np.array((-0.2, -0.16))
    H = 1.2
    core = col_rings(C * 0.5, 0.6, [(-0.15, 1.3), (0.55, 1.15), (H - 0.12, 0.8, C[0] * 0.5, C[1] * 0.5)], 7, 1, 0.05)
    R.solid(core, -0.12, top=False)
    # (angle, radius, half width, height, grass)
    ring1 = [(10, 0.5, 0.3, 1.16, 1), (58, 0.48, 0.3, 1.12, 1), (108, 0.56, 0.27, 1.2, 0), (152, 0.6, 0.3, 1.25, 0),
             (200, 0.6, 0.32, 1.2, 0), (248, 0.58, 0.27, 1.27, 0), (292, 0.6, 0.32, 1.23, 0), (332, 0.52, 0.26, 1.15, 1)]
    tops = []
    for i, (a, r, w, h, g) in enumerate(ring1):
        p, o = ring_at(C, r * 1.1, r, a)
        tops.append(cragblock(R, p, o, w, 0.28, h, 100 + i, lean=0.1, twist=rng.uniform(-0.4, 0.4), deep=1.5, kind=float(g),
                              kink=(0.5, 1.0, 0.04) if i in (3, 5) else None))
    mid = [(5, 0.74, 0.3, 0.9, 1), (42, 0.8, 0.32, 0.78, 1), (82, 0.76, 0.28, 0.94, 1), (122, 0.8, 0.3, 0.66, 0),
           (165, 0.84, 0.27, 0.98, 0), (222, 0.86, 0.28, 0.55, 1), (270, 0.84, 0.3, 0.9, 0), (322, 0.78, 0.3, 0.7, 1)]
    mtops = []
    for i, (a, r, w, h, g) in enumerate(mid):
        p, o = ring_at((0, 0), r, r * 0.92, a)
        t = cragblock(R, p, o, w, w * 0.95, h, 200 + i, lean=0.1, twist=rng.uniform(-0.45, 0.45), deep=1.6, topkind=float(g), kind=0.8 * g,
                      tilt=0.16, taper=0.84, kink=(0.5, 1.0, 0.04) if i == 4 else None)
        mtops.append((t, g))
    low = [(24, 1.0, 0.22, 0.42), (64, 1.0, 0.22, 0.5), (104, 0.98, 0.2, 0.32), (145, 0.98, 0.2, 0.4), (250, 1.0, 0.2, 0.36), (342, 0.98, 0.2, 0.44)]
    for i, (a, r, w, h) in enumerate(low):
        p, o = ring_at((0, 0), r * 0.93, r * 0.86, a)
        cragblock(R, p, o, w, w, h, 300 + i, lean=0.06, twist=rng.uniform(-0.6, 0.6), bev=0.06 if i % 2 == 0 else 0.0, tilt=0.25, deep=1.3, rough=0.2, taper=0.8)

    field = lambda P: (0.7 - np.hypot((P[:, 0] - C[0]) / 1.1, P[:, 1] - C[1])) - 2 * (P[:, 2] < 1.02)
    emit_outcrop(K, R, outcropp(3, field))
    cen = np.array([t.mean(0) for t in tops])
    o_ = C + (cen[:, :2] - C) * 1.1
    K.surf(sod(o_, cen[:, 2] - 0.02, 0.14, 0.12, 4), sodp(3, 0.66), ao=0.4)
    for x, y, s, k in ((0.15, 0.1, 0.3, "grass"), (-0.25, -0.1, 0.28, "bloom"), (0.0, -0.28, 0.28, "grass")):
        tuft(K, (C[0] + x, C[1] + y, H + 0.12), s, k, snow=1.0)
    for t, g in mtops:
        if g:
            tuft(K, t.mean(0) - UP * 0.04, 0.26, n=2, wide=1.2, snow=1.0)
    for a in (44, 190, 300):
        p, o = ring_at((0, 0), 1.08, 1.0, a)
        tuft(K, (*p, 0), 0.34, n=2, wide=1.2, snow=1.0)
    return K.done()


def ledge():
    K = Kit("ledge", 512, 3.4, reach=0.4, seed=21)
    R = Rocks(21)
    rng = K.rng
    H = 1.02
    RX, RY = 1.22, 0.8
    wob = lambda a: 1 + 0.08 * np.sin(2 * a + 1) + 0.07 * np.sin(3 * a + 2.2)
    core = col_rings((0, 0), RX, [(-0.15, 0.98), (H - 0.08, 0.9)], 10, 1, 0.02, sy=RY / RX)
    R.solid(core, -0.12, top=False)
    n = 16
    # blocks spaced along the rim by length
    aa = np.linspace(0, TAU, 400)
    pts = np.stack([np.cos(aa) * RX, np.sin(aa) * RY], 1) * wob(aa)[:, None]
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
    ws = rng.uniform(0.7, 1.4, n); ws = ws / ws.sum() * L[-1]
    us = np.cumsum(ws) - ws / 2
    tops = []
    for i in range(n):
        a = np.interp(us[i], L, aa)
        p, o = ring_at((0, 0), RX, RY, math.degrees(a), wob(a) + rng.uniform(-0.04, 0.04))
        h = H + 0.04 * math.sin(a * 2 + 0.5) + rng.uniform(-0.05, 0.05)
        g = 1.0 if i % 4 == 1 else 0.0
        tops.append(cragblock(R, p, o, ws[i] * 0.62, 0.28, h, 400 + i, lean=0.12, twist=rng.uniform(-0.35, 0.35), kind=g,
                              kink=(rng.uniform(0.4, 0.6), 1.0, 0.05) if i % 3 == 0 else None))
    low = [(48, 0.28, 0.66, 1), (66, 0.25, 0.44, 0), (84, 0.2, 0.26, 0), (138, 0.28, 0.58, 1), (200, 0.25, 0.42, 0), (238, 0.3, 0.64, 1), (258, 0.24, 0.4, 0),
           (325, 0.28, 0.52, 1), (112, 0.22, 0.34, 0), (290, 0.22, 0.3, 0)]
    ltops = []
    for i, (a, w, h, g) in enumerate(low):
        p, o = ring_at((0, 0), RX * wob(math.radians(a)) + 0.2, RY * wob(math.radians(a)) + 0.2, a)
        t = cragblock(R, p, o, w, w * 0.9, h, 500 + i, lean=0.08, twist=rng.uniform(-0.4, 0.4), bev=0.06 if i % 2 == 0 else 0.0, tilt=0.2, deep=1.3,
                      topkind=float(g), kind=0.6 * g, rough=0.2, taper=0.82)
        if g:
            ltops.append(t)

    def field(P):
        a = np.arctan2(P[:, 1] / RY, P[:, 0] / RX)
        k = wob(a)
        q = np.hypot(P[:, 0] / (RX * k + 0.08), P[:, 1] / (RY * k + 0.08))
        return (1 - q) * 1.0 - 2 * (P[:, 2] < 0.8)
    emit_outcrop(K, R, outcropp(7, field))
    cen = np.array([t.mean(0) for t in tops])
    K.surf(sod(cen[:, :2], cen[:, 2] - 0.01, 0.1, 0.1, 8, 0.7, rings_=1, rise=0.05), sodp(7, 0.66), ao=0.4)
    for x, y, s, k in ((0.5, 0.1, 0.32, "grass"), (-0.6, -0.2, 0.3, "bloom"), (0.0, -0.4, 0.3, "grass"), (-0.2, 0.4, 0.28, "grass")):
        tuft(K, (x, y, H + 0.1), s, k, snow=1.0)
    for i in (2, 6, 9, 13):
        p = cen[i] * [0.9, 0.85, 1]
        tuft(K, p, 0.24, n=1, wide=1.5, snow=1.0, yaw=math.degrees(math.atan2(p[1], p[0])) + 90)
    for t in ltops:
        tuft(K, t.mean(0) - UP * 0.04, 0.28, n=1, wide=1.3, snow=1.0)
    for a in (20, 165, 222, 350):
        p, o = ring_at((0, 0), RX * wob(math.radians(a)) + 0.3, RY * wob(math.radians(a)) + 0.3, a)
        tuft(K, (*p, 0), 0.36, n=1, wide=1.3, snow=1.0, yaw=a + 90)
    return K.done()


def mossrocks():
    K = Kit("mossrocks", 256, 1.6, reach=0.35, seed=22)
    R = Rocks(22)
    for c, r, s, n, yaw in (((-0.12, -0.18, 0.3), (0.46, 0.42, 0.66), 31, 8, 10), ((0.4, -0.02, 0.2), (0.35, 0.32, 0.46), 32, 7, 70),
                            ((-0.5, 0.14, 0.15), (0.3, 0.28, 0.36), 33, 6, 130), ((0.05, 0.36, 0.1), (0.26, 0.22, 0.26), 34, 6, 40),
                            ((0.28, -0.46, 0.12), (0.26, 0.22, 0.3), 35, 6, 100)):
        R.hull(worn_pts(c, r, s, n, 0.08, yaw, (0, 6 * (s % 3 - 1)), 0.95, -0.12, WORN), soft=0.7, merge=18)
    for i, (x, y, s) in enumerate(((0.52, 0.4, 0.15), (-0.38, 0.5, 0.12), (-0.55, -0.38, 0.17))):
        pebble_(R, (x, y, 0), (s, s * 0.9, s * 1.1), i + 7, -0.06, 6)
    R.emit(K, rockp(WARMROCK, 0.45, moss=0.7, seed=6, f=1.0, edge=0.025, foot=0.3, split=0.7), cull=True, lift=0.3)
    fern(K, (0.6, -0.3, 0.0), 0.42, 4, 20, dry=0.4)
    fern(K, (-0.58, -0.12, 0.0), 0.4, 4, 60, dry=0.3)
    fern(K, (0.28, 0.46, 0.0), 0.32, 4, 0)
    fern(K, (-0.1, -0.58, 0.0), 0.36, 3, 30, dry=0.5)
    tuft(K, (-0.2, 0.56, 0.0), 0.3, snow=1.0)
    return K.done()


def cliffp(seed=0, grass=0.5, pal=BASALT, tone=0.52, H=1.8):
    def paint(t, L):
        side = np.abs(L.fn[:, 2]) < 0.6
        # the broad faces of the body are painted as more columns
        body = (L.kind > 1.5) & side
        u = (t.x + t.y * 0.8) / 0.3 + nz(t.p, 2, seed, 1) * 0.3
        ci = np.floor(u); fu = u - ci
        rr = np.where(body, hsh(ci, seed + 0.5), L.r)
        L.r = rr
        v = rockv(t, L, tone, 0.8, 0.04, seed, cracks=0.7, facet=0.18, grad=0.14, stretch=0.3, joints=0.6)
        v = v + 0.06 * (L.fn[:, 2] > 0.8) * sstep(0.02, 0.1, L.e)
        v = v + body * ((rr - 0.5) * 0.2 + 0.12 * (fu - 0.5) - 0.3 * (1 - sstep(0.0, 0.12, np.minimum(fu, 1 - fu))))
        v = v + 0.18 * (noise(t.p * [1, 1, 0.12], 12, seed + 6) - 0.5)
        # the broad crown behind is broken into the ends of more columns
        lid = (L.kind > 1.5) & ~side
        ox, oy, d, gap, cid = voro2(t.x, t.y, 3.2, seed, 0.7)
        v = v + lid * ((cid - 0.5) * 0.25 - 0.4 * (1 - sstep(0.02, 0.12, gap)) + 0.1 * sstep(0.06, 0.1, gap) * (1 - sstep(0.1, 0.2, gap)))
        c = ramp3(pal, v)
        c = c * (1 + (hsh(rr * 91, 2.0)[:, None] - 0.5) * np.array([0.08, 0.0, -0.06]))
        if grass > 0:
            # grass only where it lies flat, so that winter snow covers all of it
            g = nz(t.p, 2.6, seed + 11) * 0.6 + nz(t.p, 12, seed + 12, 2) * 0.3
            flat = sstep(0.5, 0.62, L.fn[:, 2])
            own = (hsh(np.where(lid, cid * 57, L.r * 57), 6.0) - 0.5) * 0.7
            # each column takes more or less of it, and most lies toward the hill
            k = (grass - 0.5) * 1.6 + g + own + 0.9 * sstep(0.35, -0.35, t.y) - 0.3
            k = k - 0.8 * (1 - sstep(H - 0.9, H - 0.3, t.z))
            k = k - 2 * (1 - flat)
            c = dim(c, 0.25 * sstep(-0.15, 0.0, k))
            c = over(c, sodc(t.p, seed, 0.62, 1.3), sstep(0.0, 0.08, k))
        return dim(c, 0.22 * (1 - sstep(-0.3, 0.5, t.z)))
    return paint


def cliffchunk(name, seed, front, low, grass, lean=0.0):
    """front: [(x, y, r, h)] tall columns; low: shorter ones before them."""
    K = Kit(name, 256, 2.0, reach=0.45, seed=seed)
    R = Rocks(seed)
    rng = K.rng
    H, F = 1.8, -0.4
    # the body behind closes every gap; its back falls away into the hillside
    core = np.array([(-0.62, -0.4), (-0.3, -0.5), (0.05, -0.42), (0.38, -0.5), (0.64, -0.38), (0.74, -0.1), (0.58, 0.1), (0.0, 0.14), (-0.58, 0.1), (-0.74, -0.1)])
    core = core + rng.uniform(-0.05, 0.05, core.shape)
    R3 = lambda q, z: np.column_stack([q, np.broadcast_to(z, (len(q),))])
    fall = np.clip((-core[:, 1] - 0.15) / 0.35, 0, 1)
    zc = H - 0.1 - 0.22 * fall - rng.uniform(0, 0.06, len(core))
    R.solid([R3(core * [1.04, 1.0], F), R3(core * [0.97, 0.97], zc - 0.12), R3(core * [0.88, 0.8], zc)], -0.05, kind=2.0)
    for i, (x, y, r, h) in enumerate(front):
        kink = (rng.uniform(0.4, 0.7), rng.uniform(0.97, 1.08)) if i % 2 == seed % 2 else None
        pillar(R, (x, y), r, F, h, 6 if r > 0.2 else 5, seed * 10 + 20 + i, 0.07, (lean + rng.uniform(-0.06, 0.06), -0.1), 0.22, 0.88,
               flare=1.12, ph=rng.uniform(0, 60), mid=kink, rough=0.2, tone=rng.uniform(-0.06, 0.06))
    for i, (x, y, r, h) in enumerate(low):
        pillar(R, (x, y), r, F, h, 5, seed * 10 + 40 + i, 0.06 if i < 2 else 0.0, (lean * 0.6 + rng.uniform(-0.05, 0.05), -0.08), 0.3, 0.84,
               flare=1.2, kind=1.0, rough=0.2)
    m = R.mesh(cull=True)
    # crowns look straight up, so that snow settles on all of them
    up = m.n[:, 2] > 0.5
    m.n[up] = norm(m.n[up] + UP * 1.5)
    paint = cliffp(seed, grass)
    K.surf(m, lambda t: paint(t, R.look(t)))
    return K.done()


def cliff():
    return cliffchunk("cliff", 31, [(-0.6, 0.06, 0.23, 1.74), (-0.3, 0.2, 0.2, 1.86), (-0.02, 0.12, 0.22, 1.76), (0.3, 0.22, 0.24, 1.84), (0.62, 0.08, 0.21, 1.68)],
                      [(-0.45, 0.36, 0.18, 1.0), (0.12, 0.38, 0.17, 0.55), (0.5, 0.34, 0.16, 1.25), (-0.15, 0.4, 0.12, 0.3)], 0.6)


def cliff2():
    return cliffchunk("cliff2", 32, [(-0.58, 0.12, 0.26, 1.72), (-0.22, 0.16, 0.21, 1.9), (0.1, 0.24, 0.25, 1.8), (0.42, 0.12, 0.19, 1.7), (0.63, 0.04, 0.18, 1.58)],
                      [(0.42, 0.36, 0.2, 1.15), (-0.42, 0.36, 0.18, 0.65), (-0.08, 0.4, 0.14, 0.38)], 0.2, 0.06)


def cliff3():
    return cliffchunk("cliff3", 33, [(-0.6, 0.14, 0.25, 1.84), (-0.24, 0.1, 0.21, 1.74), (0.08, 0.2, 0.23, 1.82), (0.4, 0.12, 0.2, 1.86), (0.65, 0.12, 0.19, 1.72)],
                      [(-0.32, 0.34, 0.2, 1.25), (0.28, 0.36, 0.18, 0.8), (0.62, 0.32, 0.14, 0.42), (-0.66, 0.34, 0.12, 0.6)], 0.9, -0.06)


def spire_pts(c, r, h, seed, lean=(0, 0), sides=5, sy=0.85, yaw=0.0, taper=0.22, crown=0.9, floor=-0.2, chips=2):
    """Corners of a rock spire cut by steep planes and a broken crown."""
    rng = np.random.default_rng(seed)
    c = V(c[0], c[1], 0)
    M = rotm(0, 0, yaw)
    pl = []
    ph = rng.uniform(0, TAU)
    sh = V(lean[0], lean[1], 0) / h

    def cut(a, el, rad, z):
        d = M @ V(math.cos(a) * math.cos(el), math.sin(a) * math.cos(el) / sy, math.sin(el))
        p = c + M @ V(math.cos(a) * rad, math.sin(a) * rad * sy, z)
        d = norm(d)
        # shear the body along its lean
        p = p + sh * z
        d = norm(V(d[0], d[1], d[2] - d[0] * sh[0] - d[1] * sh[1]))
        pl.append((d, d @ p))
    for i in range(sides):
        a = ph + TAU * (i + rng.uniform(-0.2, 0.2)) / sides
        cut(a, taper + rng.uniform(-0.08, 0.08), r * rng.uniform(0.85, 1.1), 0.0)
    for i in range(3):
        a = ph + TAU * (i + rng.uniform(0, 0.6)) / 3
        cut(a, crown + rng.uniform(-0.25, 0.2), r * 0.15, h * rng.uniform(0.9, 1.0))
    # chipped shoulders
    for i in range(chips):
        cut(rng.uniform(0, TAU), rng.uniform(0.4, 0.7), r * rng.uniform(0.6, 0.8), h * rng.uniform(0.35, 0.65))
    pl.append((V(0, 0, -1), -floor))
    return polytope(pl, r * 0.1)


def cragrock():
    K = Kit("cragrock", 256, 2.5, reach=0.5, seed=34)
    R = Rocks(34)

    def stack(c, r, h, seed, lean, tiers=3, n=6, yaw=0.0):
        """A spire of stacked, offset blocks."""
        rng = np.random.default_rng(seed)
        z = -0.2
        for i in range(tiers):
            f = (i + 1) / tiers
            top = h * (f if i == tiers - 1 else f + 0.12)
            k = 1 - 0.55 * i / tiers
            o = np.asarray(c) + np.asarray(lean) * (i / tiers) + rng.uniform(-0.06, 0.06, 2)
            last = i == tiers - 1
            pts = spire_pts(o, r * k, top - z, seed * 7 + i, (lean[0] / tiers, lean[1] / tiers), n if i == 0 else 5, 0.8, yaw + i * 25,
                            0.12 if not last else 0.2, 1.25 if not last else 0.85, 0.0, 1 if not last else 2)
            pts[:, 2] += z
            R.hull(pts, tone=0.03 * i, merge=10)
            z = top - h * 0.3
    stack((-0.15, -0.1), 0.62, 2.55, 1, (0.3, -0.05))
    stack((0.48, 0.15), 0.48, 1.8, 2, (0.2, 0.05), 2, 6, 40)
    stack((-0.58, 0.2), 0.44, 1.5, 3, (0.1, 0.05), 2, 5, 80)
    stack((0.25, -0.55), 0.45, 1.35, 5, (0.12, -0.05), 2, 5, 60)
    for c, r, h, s, yaw in (((0.05, 0.55), 0.42, 1.0, 4, 20), ((-0.5, -0.5), 0.38, 0.9, 6, 10), ((0.72, -0.28), 0.3, 0.7, 7, 30)):
        R.hull(spire_pts(c, r, h, s, (0.08, 0), 5, 0.8, yaw, 0.2, 1.0), tone=-0.03, merge=10)
    R.emit(K, rockp(SPIRE, 0.5, 0.0, seed=9, f=0.8, foot=0.3, edge=0.05, strata=0.5, cracks=0.8, facet=0.2, grad=0.16, stretch=0.5, joints=0.6), cull=True)
    return K.done()


# ================================================================ ice


FROST = ("#0e2c80", "#1648b0", "#1e68cc", "#2e88e0", "#4aa8ee", "#7cc8f6", "#b4e4fc")


def crystals(name, tex, S, spec, seed, heart):
    K = Kit(name, tex, 1.2 * S, reach=0.25 * S, ao=0.4, seed=seed, snow=0.0)
    rng = K.rng
    ice = K.batch("ice", icep, glow=0.55, ao=0.6)

    for a, d, tilt, r, h, seg in spec:
        r, h, d = r * S, h * S, d * S
        out = outward(a)
        ax = norm(out * math.sin(math.radians(tilt)) + UP * math.cos(math.radians(tilt)))
        sink = r * (0.6 + math.sin(math.radians(tilt))) + 0.08
        base = out * d - ax * sink
        M = frame(ax) @ rotm(0, 0, rng.uniform(0, 360))
        m = shard(r, h + sink, rng, seg, rng.uniform(0.3, 0.42), rng.uniform(0.85, 1.0), 0.3).xf(M, base)
        ice.add(m, M, base, h=(r, r, h), k=(rng.uniform(-0.05, 0.05),), world=True)
    hm = lathe_([(heart * S, -0.1), (heart * S * 0.6, 0.1 * S), (0.0, 0.2 * S)], 7, flat=True)
    K.surf(hm, lambda t: ramp3(FROST, 0.3 + nz(t.p, 14, 3, 2) * 0.15), glow=0.4, texel=0.5, ao=0.5)
    K.mark("glow", (0, 0, 0.5 * S))
    return K.done()


def icep(t, L):
    f = np.floor((L.a + 2) / 4)
    x = L.a - f * 4
    tip = L.b > 1.5
    u = np.where(tip, L.b - 2, L.b)
    r = hsh(f + tip * 17, L.r * 77); r2 = hsh(f + tip * 17, L.r * 31 + 5)
    ln, rad = L.h[:, 2], L.h[:, 0]
    along = np.where(tip, 0.65 + 0.35 * u, u * 0.65)
    ex = np.where(tip, (1 - np.abs(x)) * rad * 0.5 * (1 - u), (1 - np.abs(x)) * rad * 0.5)
    ey = np.where(tip, u * ln * 0.35, (1 - u) * ln * 0.65)
    ox, oy, d, gap, cid = voro2(x * 0.5 + f * 3.1 + L.r * 20, along * ln / rad * 0.5, 1.2, 5, 1.0, 0.5)
    v = 0.42 + (r - 0.5) * 0.45 + 0.3 * (along - 0.5) + 0.1 * tip + L.k[:, 0]
    v = v + (cid - 0.5) * 0.22 + oy * 0.2 + 0.12 * x * np.sign(r2 - 0.5) + 0.12 * (1 - sstep(0, 0.08, gap))
    gl = (1 - sstep(0.06, 0.16, np.abs(x - (r2 - 0.5) * 0.8))) * sstep(0.4, 0.55, u) * (1 - sstep(0.8, 0.95, u)) * (r > 0.4)
    v = v + 0.3 * gl
    w = np.clip(rad * 0.1, 0.006, 0.014)
    v = v + 0.12 * (1 - sstep(w, w * 4, ex)) + 0.4 * (1 - sstep(w * 0.4, w * 1.3, ex)) + 0.3 * (1 - sstep(w * 0.4, w * 1.3, ey))
    return ramp3(FROST, v)


def crystal():
    spec = [(200, 0.02, 5, 0.17, 1.2, 6), (70, 0.13, 24, 0.13, 0.85, 6), (250, 0.13, 25, 0.13, 0.8, 6), (320, 0.14, 28, 0.11, 0.68, 6),
            (140, 0.14, 28, 0.11, 0.66, 6), (10, 0.16, 30, 0.1, 0.55, 5), (190, 0.2, 38, 0.09, 0.45, 5), (105, 0.24, 42, 0.08, 0.38, 5),
            (290, 0.24, 44, 0.08, 0.36, 5), (40, 0.27, 48, 0.07, 0.28, 4), (225, 0.28, 50, 0.07, 0.28, 4), (350, 0.3, 50, 0.06, 0.24, 4)]
    return crystals("crystal", 256, 1.0, spec, 40, 0.36)


def crystal2():
    spec = [(160, 0.03, 8, 0.19, 1.2, 6), (60, 0.16, 28, 0.15, 0.85, 6), (270, 0.16, 30, 0.14, 0.75, 6), (350, 0.2, 36, 0.11, 0.55, 5),
            (120, 0.24, 42, 0.1, 0.45, 5), (210, 0.25, 44, 0.1, 0.42, 5), (20, 0.3, 50, 0.08, 0.3, 4), (310, 0.3, 50, 0.08, 0.3, 4)]
    return crystals("crystal2", 128, 0.58, spec, 41, 0.38)


def icefloe(name, tex, r, n, seed, snow, sy=0.85, th=0.05, cracks=3):
    """A flat plate of broken ice, its waterline at z = 0."""
    K = Kit(name, tex, r * 2, reach=0.1, ao=0.0, ground=False, seed=seed, snow=0.0)
    rng = K.rng
    a = (np.arange(n) + rng.uniform(-0.35, 0.35, n)) * TAU / n
    k = rng.uniform(0.8, 1.08, n)
    o = np.stack([np.cos(a) * k * r, np.sin(a) * k * r * sy], 1)
    b = r * 0.04
    R3 = lambda q, z: np.column_stack([q, np.full(n, z)])
    A, B, C = R3(o * 1.02, -0.08), R3(o, th * 0.7), R3(inset(o, b), th)
    tilt = rng.uniform(-0.015, 0.015, 2)
    for Q in (B, C):
        Q[:, 2] += Q[:, :2] @ tilt
    side = sheetm([A, B], out=lambda p: p * [1, 1, 0], wrap=True, smooth=False)
    rim = sheetm([B, C], out=lambda p: p * [1, 1, 0] + [0, 0, 1], wrap=True, smooth=False)
    top = Faces().poly(C, UP, None, triangulate(C[:, :2])).mesh()
    FLOE = ("#3c6c9c", "#5486b4", "#6e9cc6", "#88b0d2", "#a4c2de")
    # a few jagged, branching cracks running in from the rim
    lines = []

    def crack(p, d, w, steps):
        for j in range(steps):
            d = norm(d + rng.uniform(-0.55, 0.55, 2))
            q = p + d * r * rng.uniform(0.12, 0.24)
            w1 = w * 0.82
            lines.append((*p, *q, w, w1))
            if j == 1 and steps > 3:
                crack(q, norm(d + np.array([-d[1], d[0]]) * rng.choice([-1.2, 1.2])), w1 * 0.8, 3)
            p, w = q, w1
    for i in rng.choice(n, cracks, replace=False):
        p = o[i] * 1.05
        crack(p, norm(-p + rng.uniform(-0.5, 0.5, 2) * r), max(r * 0.008, 0.004), 6)

    def paint(t):
        g = nz(t.p, 2.5 / r, seed)
        f = nz(t.p, 10 / r, seed + 1, 2)
        v = 0.5 + g * 0.2 + f * 0.06
        # cloudy streaks frozen into the ice
        v = v + 0.1 * sstep(0.55, 0.8, n2(t.x * 3 / r + t.y * 2 / r, t.y * 9 / r, 1, seed))
        c = ramp3(FLOE, v)
        e = -sd_poly(t.x, t.y, C[:, :2])
        d = np.full_like(e, 9.0)
        for l in lines:
            d = np.minimum(d, sd_seg(t.x, t.y, *l))
        c = over(c, "#b8cce4", np.maximum((1 - sstep(0.0, r * 0.012, d)) * 0.7, (1 - sstep(0.0, r * 0.06, d)) * 0.18))
        c = over(c, "#b8cce4", (1 - sstep(0.0, r * 0.07, e + g * 0.05 * r + f * 0.02 * r)) * 0.8)
        s = nz(t.p, 1.6 / r, seed + 5, 2) * 0.6 + snow + f * 0.06
        return over(c, ramp3(SNOWP, 0.6 + g * 0.1), sstep(0.35, 0.7, s) * 0.85)
    K.surf(top, paint, texel=1.4)
    K.surf(rim, lambda t: over(ramp3(FLOE, 0.8 + 0 * t.x), ramp3(SNOWP, 0.6 + 0 * t.x), sstep(-0.4, 0.3, nz(t.p, 6 / r, seed, 2))), texel=0.5)
    K.surf(side, lambda t: ramp3(FLOE, 0.2 + 4.0 * (t.z + 0.03) + nz(t.p, 10, seed, 1) * 0.1), texel=0.5)
    return K.done()


def floe():
    return icefloe("floe", 256, 0.62, 12, 50, 0.2, cracks=2)


def floe2():
    return icefloe("floe2", 128, 0.31, 9, 51, 0.3, 0.9, 0.06, 1)


PROPS = {
    "cottage": cottage, "house": house, "cabin": cabin, "mill": mill, "sails": sails, "farm": farm, "well": well,
    "barrels": barrels, "cart": cart, "woodpile": woodpile, "sign": sign, "boat": boat, "fence": fence,
    "drywall": drywall, "palisade": palisade, "torch": torch, "banner": banner, "stump": stump, "log": fallen,
    "boulder": boulder, "rocks": rocks, "pebble": pebble, "mossrocks": mossrocks, "crag": crag, "ledge": ledge,
    "cliff": cliff, "cliff2": cliff2, "cliff3": cliff3, "cragrock": cragrock, "crystal": crystal,
    "crystal2": crystal2, "floe": floe, "floe2": floe2,
}
