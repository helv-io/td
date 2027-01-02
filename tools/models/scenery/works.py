"""The `works` pack: the royal castle, the lairs creatures pour out of,
fortifications, bridges and the fixtures of the battlefield.

Lairs and the castle have their origin on the ground at the threshold,
facing +y, with the body behind toward -y. Everything else is centred.
"""
import math
import numpy as np
from scenery._works import *

WIDTH = 2048


# ================================================================ fortifications
def wall():
    """Curtain wall 2.3 long that tiles end to end."""
    W = Work("wall", tex=280, reach=0.3, budget=350)
    L = 1.15
    W.post = [dirt(0.45, 0.3), vary(0.06)]
    st, wd, gd, ir = kit_up(W, FORT)
    xs = [-L, L]
    # neighbours shade the ends as they would in a run
    for s in (-1, 1):
        W.blockers.append(bx(s * L, s * (L + 1), -0.22, 0.22, -0.2, 1.0, "fbt"))
    C = Courses(2 * L, 0.15, 0.3, rows=20, seed=4, z0=-0.3)

    def body(t):
        s = np.where(t.n[:, 1] > 0, t.x, -t.x) + L
        c = blocks(C, s, t.z, t.p, FORT, gap=0.009, bev=0.03, wob=0.0, cracks=0.06)
        # corbel table painted under the parapet
        u = (t.x + L) / (2 * L / 12)
        fu = np.abs(u - np.floor(u) - 0.5)
        band = sstep(0.70, 0.72, t.z) * (t.z < 0.86)
        cb = (1 - sstep(0.2, 0.26, fu))
        cc = over(col(FORT["dark"], len(u)) * 0.8, tint(FORT, hsh(np.floor(u), 1.0), hsh(np.floor(u), 2.0)) * (0.75 + 0.3 * sstep(0.72, 0.86, t.z))[:, None], cb)
        c = over(c, cc, band)
        c = c * (1 - 0.3 * sstep(0.6, 0.72, t.z) * (t.z < 0.72))[:, None]
        return c
    prof = [(0.25, -0.15), (0.25, 0.12), (0.21, 0.2), (0.21, 0.84), (0.25, 0.88), (0.25, 1.02), (0.13, 1.02), (0.13, 0.95),
            (-0.13, 0.95), (-0.13, 1.02), (-0.25, 1.02), (-0.25, 0.88), (-0.21, 0.84), (-0.21, 0.2), (-0.25, 0.12), (-0.25, -0.15)]

    def paint(t):
        c = body(t)
        top = t.n[:, 2] > 0.8
        if top.any():
            u = (t.x[top] + L) / (2 * L / 8) + 0.5 * (np.abs(t.y[top]) < 0.13)
            i = np.floor(u)
            p = tint(FORT, hsh(i, 5.0), hsh(i, 6.0)) * 0.95
            p = over(p, FORT["mortar"], 1 - sstep(0.02, 0.06, 0.5 - np.abs(u - i - 0.5)))
            c[top] = p
        plinth = t.z < 0.2
        if plinth.any():
            u = (t.x[plinth] + L) / (2 * L / 6)
            i = np.floor(u); x = (u - i - 0.5) * (2 * L / 6)
            c[plinth] = block_shade(x, t.z[plinth] - 0.08, np.full_like(x, 2 * L / 6), np.full_like(x, 0.26), hsh(i, 7.0), hsh(i, 8.0), t.p[plinth], FORT) * 0.95
        return c
    W.put(run_x(prof, xs), paint, tag="body")
    # end caps, seen where a run stops
    W.put(run_x(prof, xs, caps=(True, True), skip=range(20)), wallpaint(FORT, 0.15, 0.3, 9), texel=0.5, tag="caps")
    n = 6
    for i in range(n):
        x = -L + (i + 0.5) * 2 * L / n
        for s in (-1, 1):
            blk(st, (x, s * 0.19, 1.02 + 0.09), (0.23, 0.12, 0.18), bev=0.025, tone=0.04)
    # a few proud stones
    for s, M in ((1, FRONT), (-1, BACK)):
        for k, (x, z) in enumerate([(-0.7, 0.42), (0.15, 0.55), (0.75, 0.33)]):
            boss(st, (x * s, s * 0.205, z), M, 0.26, 0.13, 0.03, tone=0.05, jit=0.008)
    return W.done()


def drum(W, c, R, z0, z1, seg=12, flare=0.08, taper=0.04, pal=FORT, seed=1, foot=0.25, crown=0.2, over_=0.07, h=0.16, w=0.3,
         a0=0.0, arc=360.0, corbels=True, inner=0.1, deck=0.08, k=1.0, texel=1.0, post=None, top_in=None, brackets=0, bskip=None):
    """A round tower shaft with a flared foot and an overhanging parapet.
    Returns (radius at z, outer radius of the parapet)."""
    c3 = (c[0], c[1], 0)
    zc = z1 - crown
    rad = lambda z: R + taper * (1 - np.clip((np.asarray(z) - z0) / (zc - z0), 0, 1))
    CR = R + over_
    prof = []
    if foot:
        prof += [(R + taper + flare, z0 - 0.15 if z0 <= 0 else z0), (R + taper + flare * 0.8, z0 + foot * 0.7), (float(rad(z0 + foot)), z0 + foot)]
    else:
        prof += [(float(rad(z0)), z0 - 0.15 if z0 <= 0 else z0)]
    prof += [(R, zc - 0.1), (CR, zc), (CR, z1)]
    rin = CR - inner if top_in is None else top_in
    prof += [(rin, z1)]
    if deck:
        prof += [(rin, z1 - deck)]
    m = turn(prof, seg, c3, a0, arc, hard=35)
    base = roundpaint(c, R, pal, h, w, seed, k)
    nc = max(8, int(round(TAU * R / 0.17)))
    nf = max(6, int(round(TAU * R / 0.3)))
    if brackets:
        corbels = False
        for i in range(brackets):
            a = a0 + arc * (i + 0.5) / brackets
            if bskip and bskip(a):
                continue
            bracket(W["stone"], polar(a, R - 0.01, zc - 0.02, c), facing(outward(a)), TAU * R / brackets * 0.5, 0.15, over_)

    def paint(t):
        out = base(t)
        a = np.arctan2(t.x - c[0], t.y - c[1]) / TAU
        if brackets:
            s = (t.z > zc - 0.16) & (t.z < zc + 0.005)
            out[s] = dim(out[s], 0.45)
            out *= (1 - 0.2 * sstep(zc - 0.4, zc - 0.16, t.z) * (t.z <= zc - 0.16))[:, None]
        if corbels:
            s = (t.z > zc - 0.16) & (t.z < zc + 0.005)
            if s.any():
                u = a[s] * nc; i = np.floor(u); fu = np.abs(u - i - 0.5)
                zz = (t.z[s] - (zc - 0.16)) / 0.16
                cb = 1 - sstep(0.18 + 0.1 * zz, 0.24 + 0.1 * zz, fu)
                cc = tint(pal, hsh(i, 1.5), hsh(i, 2.5)) * (0.7 + 0.35 * zz)[:, None] * k
                out[s] = over(col(pal["dark"], len(u)) * 0.75, cc, cb)
            out *= (1 - 0.28 * sstep(zc - 0.4, zc - 0.16, t.z) * (t.z <= zc - 0.16))[:, None]
        s = (t.z > zc) & (np.abs(t.n[:, 2]) < 0.7)
        if s.any():
            n = max(6, int(round(TAU * CR / 0.26))); u = a[s] * n; i = np.floor(u); bw = TAU * CR / n
            out[s] = block_shade((u - i - 0.5) * bw, t.z[s] - (zc + z1) / 2, np.full_like(u, bw), np.full_like(u, crown), hsh(i, 3.0 + seed), hsh(i, 4.0), t.p[s], pal, cracks=0) * 1.05 * k
        if foot:
            s = t.z < z0 + foot
            if s.any():
                hh = foot / 2 if foot > 0.28 else foot
                row = np.maximum(np.floor((t.z[s] - z0) / hh), 0)
                u = a[s] * nf + 0.3 + row * 0.5; i = np.floor(u); bw = TAU * (R + flare) / nf
                out[s] = block_shade((u - i - 0.5) * bw, np.maximum(t.z[s] - z0, 0.02) - (row + 0.5) * hh, np.full_like(u, bw), np.full_like(u, hh), hsh(i, 5.0 + seed + row), hsh(i, 6.0 + row), t.p[s], pal, gap=0.011, bev=0.035, cracks=0.08) * 0.96 * k
        return out
    W.put(m, paint, post=post, texel=texel, tag="drum")
    return (lambda z: float(rad(z))), CR


def bracket(b, o, M, w=0.08, h=0.15, d=0.07, tone=0.0):
    """A cheap corbel under an overhang; o is its top on the wall."""
    X, Y, Z = M[:, 0] * w / 2, M[:, 1], M[:, 2]
    o = V(o)
    t0, t1 = o + Z * d - X, o + Z * d + X
    m0, m1 = t0 - Y * h * 0.55 - Z * d * 0.15, t1 - Y * h * 0.55 - Z * d * 0.15
    b0, b1 = o - Y * h - X * 0.8, o - Y * h + X * 0.8
    G = Geo()
    G.face([t0, t1, m1, m0], Z)
    G.face([m0, m1, b1, b0], Z - Y)
    G.face([o - X, t0, m0, b0], -X); G.face([o + X, t1, m1, b1], X)
    b.add(G.mesh(), M, o + Z * d / 2 - Y * h / 2, h=(w / 2, h / 2, d / 2), k=(tone, 0), world=True)


def merlons(W, c, CR, z, n, h=0.16, d=0.11, fill=0.58, a0=0.0, arc=360.0, bev=0.0, skip=None, back=True, tone=0.04):
    st = W["stone"]
    for i in range(n):
        a = a0 + arc * (i + 0.5) / n
        if skip and skip(a):
            continue
        half = math.radians(arc / n * fill) / 2
        ro, ri = CR * math.cos(half), (CR - d) * math.cos(half)
        m = wedge(2 * (CR - d) * math.sin(half), 2 * CR * math.sin(half), ro - ri, h, bev, back=back)
        st.add(m, wall_frame(a), polar(a, (ro + ri) / 2, z - 0.005, c), k=(tone, 0))


def on_drum(c, a, r, z, seg=12):
    """Frame on the face of a faceted drum."""
    rr = r * math.cos(math.pi / seg)
    return Wall(polar(a, rr, z, c), outward(a))


def arrowslit(W, F, h=0.26, w=0.06, fr=True):
    dark(W, F.poly(arch_pts(w, h, 2), 0.02))
    if fr:
        boss(W["stone"], F.at(0, -0.025, 0), F.M, w + 0.1, 0.05, 0.045, tone=0.06, z0=-0.02)
        boss(W["stone"], F.at(0, h + 0.03, 0), F.M, w + 0.1, 0.06, 0.04, tone=0.06, z0=-0.02)


def turret():
    W = Work("turret", tex=280, reach=0.3, budget=600)
    W.post = [dirt(0.5, 0.3), vary(0.06)]
    st, wd, gd, ir = kit_up(W, FORT)
    O, seg = (0, 0), 12
    Z = 1.62
    rad, CR = drum(W, O, 0.40, 0.0, Z, seg, flare=0.1, taper=0.05, foot=0.3, crown=0.2, over_=0.09, a0=15, deck=0.06, inner=0.12)
    merlons(W, O, CR, Z, 10, h=0.15, d=0.11, bev=0.0, back=False)
    W.put(turn([(CR - 0.1, Z - 0.07), (CR - 0.1, Z + 0.16)], seg, a0=15), "#2a2226", post=(), texel=0.3, ao=0)
    spire(W, O, 0.45, 0.72, Z + 0.14, seg, tiers=3, flare=0.45, under=CR - 0.12, lip=0.04, a0=15)
    finial_(gd, (0, 0, Z + 0.84), 0.75)
    F = on_drum(O, 0, rad(1.05), 0.88, seg)
    W.mark("window", window(W, F, 0.15, 0.3, 0.05, 0.05, 4, lit=0.35))
    for a, z in ((90, 0.95), (-90, 0.95), (180, 0.6)):
        arrowslit(W, on_drum(O, a, rad(z + 0.1), z, seg), fr=a != 180)
    for a, z in ((45, 0.6), (-50, 1.15), (140, 0.7), (-140, 1.1), (20, 0.5)):
        F = on_drum(O, a, rad(z), z, seg)
        boss(st, F.at(), F.M, 0.2, 0.12, 0.045, tone=0.05, jit=0.01, z0=-0.02)
    return W.done()


def parapet(W, p0, p1, z, out, d=0.14, h=0.12, lip=0.05, drop=0.16, key="walls", paint=None, ends=(False, False), under=True):
    """A parapet course along p0..p1 whose outer face is on that line,
    overhanging by `lip`. `out` is the outward xy direction."""
    p0, p1, o = V(*p0, 0), V(*p1, 0), norm(V(*out, 0))
    L = np.linalg.norm(p1 - p0); e = (p1 - p0) / L
    prof = [(0.0, z - drop), (lip, z - drop * 0.55), (lip, z + h), (lip - d, z + h), (lip - d, z)]
    if not under:
        prof = [(lip, z - drop * 0.55)] + prof[2:]
    m = run_x(prof, [0, L], caps=ends)
    # run_x: x along, y outward
    M = np.stack([e, o, UP], 1)
    m = m.xf(M, p0)
    W.group(key, m, paint, tag=key)
    return p0 + o * (lip - d / 2), p1 + o * (lip - d / 2)


def corbel_band(pal, z, h=0.16, pitch=0.18, k=1.0):
    """Post effect painting a row of corbels below height z."""
    def f(t, c):
        s = (t.z > z - h) & (t.z < z) & (np.abs(t.n[:, 2]) < 0.9)
        c = c * (1 - 0.25 * sstep(z - h - 0.2, z - h, t.z) * (t.z <= z - h))[:, None]
        if s.any():
            q = np.where(np.abs(t.n[s, 0]) > np.abs(t.n[s, 1]), t.y[s], t.x[s])
            u = q / pitch; i = np.floor(u); fu = np.abs(u - i - 0.5)
            zz = (t.z[s] - (z - h)) / h
            cb = 1 - sstep(0.18 + 0.1 * zz, 0.25 + 0.1 * zz, fu)
            cc = tint(pal, hsh(i, 1.5), hsh(i, 2.5)) * (0.7 + 0.35 * zz)[:, None] * k
            c[s] = over(col(pal["dark"], len(u)) * 0.75, cc, cb)
        return c
    return f


def corbels_on(b, p0, p1, z, out, pitch=0.17, h=0.15, d=0.06, w=0.085):
    """A row of corbels along a straight wall."""
    p0, p1 = V(p0[0], p0[1], z), V(p1[0], p1[1], z)
    L = np.linalg.norm(p1 - p0)
    n = max(1, round(L / pitch))
    M = facing((out[0], out[1], 0))
    for i in range(n):
        bracket(b, lerp(p0, p1, (i + 0.5) / n), M, w, h, d)


def shade_band(z, h=0.17, k=0.6):
    """Post effect darkening the recess behind corbels below height z."""
    def f(t, c):
        side = np.abs(t.n[:, 2]) < 0.9
        inside = (t.z > z - h) & (t.z < z + 0.01) & side
        return dim(c, np.where(inside, k, 0.22 * sstep(z - h - 0.25, z - h, t.z) * (t.z <= z - h) * side))
    return f


def tower(W, c, R, Z, H, z0=0.0, seg=12, nm=10, flag=None, seed=0, foot=0.34, flare=0.07, mast=0.3, mh=0.13, fs=0.8,
          slits=(), skip=None, over_=0.07, crown=0.18, taper=0.03, cuts=(), texel=1.0):
    """A round tower of the castle: flared foot, corbelled crown, merlons,
    a spire of slates and a pennant. slits: [(angle, z)] painted in."""
    pal = ROYAL
    c3 = (c[0], c[1], 0)
    a0 = 180 / seg
    zc = Z - crown
    zb = zc - 0.16
    rad = lambda z: R + taper * (1 - np.clip((np.asarray(z) - z0) / (zb - z0), 0, 1))
    CR = R + over_
    if foot:
        prof = [(R + taper + flare, z0 - 0.15), (R + taper + flare * 0.85, z0 + foot * 0.6), (float(rad(z0 + foot)), z0 + foot)]
    else:
        prof = [(float(rad(z0)), z0)]
    prof += [(float(rad(z)), z) for z in cuts if prof[-1][1] < z < zb]
    prof += [(R, zb), (R, zc - 0.03), (CR, zc), (CR, Z), (CR - 0.14, Z)]
    m = turn(prof, seg, c3, a0, hard=35)
    C = Courses(TAU * R, 0.135, 0.25, rows=int(6 / 0.135), seed=seed, z0=-0.5, jitter=0.3)
    nc = max(6, int(round(TAU * CR / 0.22)))
    nf = max(6, int(round(TAU * R / 0.3)))

    def paint(t):
        a = np.arctan2(t.x - c[0], t.y - c[1])
        out = ashlar(C, (a % TAU) * R, t.z, t.p, pal)
        for sa, sz in slits:
            dx = ((a - math.radians(sa) + math.pi) % TAU - math.pi) * R
            dz = t.z - sz
            d = np.maximum(np.abs(dx) - 0.028, np.where(dz > 0.2, np.hypot(dx, dz - 0.2) - 0.028, -dz))
            out = over(out, pal["light"], (1 - sstep(0.02, 0.035, d)) * 0.45)
            out = over(out, "#1c1618", 1 - sstep(-0.006, 0.006, d))
        out = dim(out, np.where((t.z > zb) & (t.z < zc + 0.005), 0.55, 0.2 * sstep(zb - 0.25, zb, t.z) * (t.z <= zb)))
        s = (t.z > zc) & (np.abs(t.n[:, 2]) < 0.7)
        if s.any():
            row = np.floor((t.z[s] - zc) / (crown / 2)).clip(0, 1)
            u = a[s] / TAU * nc + row * 0.5; i = np.floor(u); bw = TAU * CR / nc
            out[s] = ashlar_shade((u - i - 0.5) * bw, t.z[s] - zc - (row + 0.5) * crown / 2, np.full_like(u, bw), np.full_like(u, crown / 2),
                                  hsh(i, row + seed), hsh(i, 4.0 + row), t.p[s], pal, bev=0.016, cracks=0) * 1.04
        s = t.n[:, 2] >= 0.7
        if s.any():
            u = a[s] / TAU * nc; i = np.floor(u)
            p = tint(pal, hsh(i, 3.3), hsh(i, 8.1), 0.5)
            out[s] = over(p, pal["mortar"], 1 - sstep(0.004, 0.014, (0.5 - np.abs(u - i - 0.5)) * TAU * CR / nc))
        if foot:
            s = t.z < z0 + foot
            if s.any():
                hh = foot / 2
                row = np.maximum(np.floor((t.z[s] - z0) / hh), 0)
                u = a[s] / TAU * nf + 0.3 + row * 0.5; i = np.floor(u); bw = TAU * (R + flare) / nf
                out[s] = ashlar_shade((u - i - 0.5) * bw, np.maximum(t.z[s] - z0, 0.02) - (row + 0.5) * hh, np.full_like(u, bw), np.full_like(u, hh),
                                      hsh(i, 5.0 + seed + row), hsh(i, 6.0 + row), t.p[s], pal, gap=0.008, bev=0.028, cracks=0.06) * 0.96
        return out
    W.put(m, paint, texel=texel, tag="drum")
    nb = max(8, int(round(TAU * R / 0.19)))
    for i in range(nb):
        a = 360 * (i + 0.5) / nb
        if skip and skip(a):
            continue
        bracket(W["trim"], polar(a, R - 0.015, zc - 0.005, c), facing(outward(a)), TAU * R / nb * 0.52, 0.155, over_ + 0.005)
    merlons(W, c, CR, Z, nm, h=mh, d=0.1, fill=0.6, skip=skip, back=False, tone=0.05)
    RZ = Z + mh * 0.92
    W.group("neck", turn([(CR - 0.09, Z - 0.01), (CR - 0.09, RZ)], seg, c3, a0=a0), "#2a2224", post=(), texel=0.2, ao=0, tag="neck")
    royal_spire(W, c, CR * 0.97, H, RZ, seg, seed=seed, a0=a0, under=CR - 0.1)
    top = mast_(W["gold"], (c[0], c[1], RZ + H - 0.02), fs, mast if flag else 0.08)
    if flag:
        pennant(W, top - UP * 0.06, flag, 0.46 * fs / 0.8, 0.18 * fs / 0.8, ph=seed * 1.3, n=3, droop=0.08)
    W.solids.append(solid_cyl(c, R * 0.95, z0 - 1, Z))
    return (lambda z: float(rad(z))), CR, top


def lit_window(W, F, w=0.16, h=0.3, lit=0.45, fr=0.045, d=0.04):
    """An arched window in a dressed surround."""
    n = 6
    W.group("winf", F.put(arch_ring(w, h, fr, d, n, inner=True, outer=True)),
            lambda t: over(col(ROYAL["base"], len(t.x)) * 1.08, ROYAL["mortar"], 1 - sstep(0.004, 0.01, np.abs((t.u / 0.11) % 1 - 0.5) * 0.11)),
            texel=1.0, ao=0.4, tag="winframe")
    boss(W["stone"], F.at(0, -fr * 0.4, 0), F.M, w + fr * 2.8, fr * 0.8, d * 1.5, tone=0.06, z0=-0.02)

    def paint(t):
        x, y = t.u / (w / 2), t.v / h
        c = ramp3(("#140e10", "#241c22", "#3a3040"), 0.2 + 0.6 * y - 0.3 * np.abs(x))
        c = over(c, ramp3(("#5a2408", "#a8521a", "#dc8c30"), 0.85 - 0.55 * y - 0.35 * np.abs(x)), lit)
        bar_ = np.maximum(1 - sstep(0.007, 0.014, np.abs(t.u)), 1 - sstep(0.007, 0.014, np.abs(t.v - h * 0.55)))
        return over(c, "#1a1414", bar_ * 0.85)
    W.group(f"win{w:.2f}{h:.2f}{lit}", F.poly(arch_pts(w, h, n), 0.012), paint, post=(), texel=1.2, ao=0.5, glow=lit * 0.6, snow=0.0, tag="win")
    return F.at(0, h * 0.5, 0.05)


# ================================================================ castle
def castle():
    W = Work("castle", tex=1024, reach=0.55, budget=7000, cell=0.07, rays=16, grad=(0.86, 1.08), cull=True)
    pal = ROYAL
    st, wd, gd, ir = kit_up(W, pal, OAK, 0.5)
    st.painter = stonepaint(pal, 0.65, 0.024, 0.05)
    st.texel = 0.8
    W.kind("trim", stonepaint(pal, 0.4, 0.02, 0), texel=0.6, ao=0.5, tag="trim")
    tr = W["trim"]
    gd.painter = giltpaint(-0.04)

    DW, DH, RISE = 0.92, 1.22, 0.44
    FZ = 0.18                      # threshold
    GY = -0.5                      # gate front
    GW = 0.70                      # gatehouse half width
    GT = 2.24                      # gatehouse top
    GB = -1.12
    X, Y0, Y1, CZ = 1.70, -0.82, -2.78, 1.5    # curtain
    torches = [V(s * 0.70, -0.36, 0.8) for s in (1, -1)]
    warm = glow_spots([(p + UP * 0.1, 0.8) for p in torches], strength=0.45)
    W.post = [dirt(0.7, 0.28), vary(0.08, 0.5), warm]
    mk = lambda seed, **kw: ashlar_walls(pal, 0.14, 0.27, seed, **kw)
    W.groups["walls"] = [[], mk(3), dict(post=W.post + [shade_band(CZ - 0.08)], tag="walls")]
    W.groups["gwalls"] = [[], mk(8), dict(post=W.post + [shade_band(GT - 0.08)], tag="gwalls")]
    KZ = 2.12
    W.groups["kwalls"] = [[], mk(5), dict(post=W.post + [shade_band(KZ - 0.08)], tag="kwalls", texel=0.8)]
    W.groups["plain"] = [[], mk(11, k=1.03), dict(post=W.post, tag="plain", texel=0.8)]
    wind = (-1, 0.3, 0)
    roof = slate_roof(W, texel=0.85)

    # ---- steps between stepped cheeks
    nst, run, SW = 4, 0.1, 0.58
    rise = FZ / nst

    def steppaint(t):
        top = t.n[:, 2] > 0.7
        k = np.clip(np.floor(-t.y / run + 1e-3), 0, nst - 1)
        u = t.x / 0.39 + k * 0.5 + 0.25
        i = np.floor(u); x = (u - i - 0.5) * 0.39
        last = k >= nst - 1
        hh = np.where(last, -GY - 3 * run, run)
        y = (-t.y - k * run) - hh / 2
        c = ashlar_shade(x, y, np.full_like(x, 0.39), hh, hsh(i, k), hsh(i, k + 9), t.p, pal, gap=0.005, bev=0.02, relief=0.5)
        r = np.clip((t.z - k * rise) / rise, 0, 1)
        side = tint(pal, hsh(i, 3.0), hsh(i, 4.0), 0.5) * (0.7 + 0.25 * r)[:, None]
        return np.where(top[:, None], c, side)
    G = Geo()
    for i in range(nst):
        y, z = -i * run, rise * (i + 1)
        yb = GY if i == nst - 1 else y - run
        G.face([(-SW, y, z - rise - (0.15 if i == 0 else 0)), (SW, y, z - rise - (0.15 if i == 0 else 0)), (SW, y, z), (-SW, y, z)], (0, 1, 0))
        G.face([(-SW, y, z), (SW, y, z), (SW, yb, z), (-SW, yb, z)], UP)
    W.put(G.mesh(), steppaint, post=[warm], tag="steps", texel=1.2, snow=0.6, ao=0.7)
    for s in (1, -1):
        cx = s * (SW + 0.12)
        for (ya, yb, h) in ((0.02, -0.12, 0.11), (-0.12, -0.24, 0.22)):
            blk(st, (cx, (ya + yb) / 2, (h - 0.15) / 2), (0.2, ya - yb, h + 0.15), bev=0.02, tone=0.03, hide=("-z", "-y"))
        W.group("plain", bx(cx - 0.11, cx + 0.11, GY - 0.02, -0.24, -0.15, 0.36, "flr"))
        blk(st, (cx, -0.37, 0.39), (0.27, 0.3, 0.07), bev=0.02, tone=0.06, hide=())
        p = torches[0 if s > 0 else 1]
        brazier(W, p, 1.05, 6, post=0.24)
        ir.add(turn([(0.08, 0), (0.03, 0.08)], 6), None, (p[0], p[1], 0.42))

    # ---- gatehouse
    F = Wall((0, GY, FZ))
    n = 10
    W.group("gwalls", F.holed(-GW, GW, -0.35, GT - FZ - 0.15, DW, DH, RISE, n, base=0.0))
    W.group("gwalls", bx(-GW, GW, Y0 - 0.05, GY, -0.15, CZ, "lr"))
    W.group("gwalls", bx(-GW, GW, GB, GY, CZ - 0.02, GT - 0.15, "rb"))
    W.group("gwalls", bx(-GW, GW, Y0 - 0.05, GY, CZ, GT - 0.15, "l"))
    W.group("deck", bx(-GW + 0.08, GW - 0.08, GB + 0.08, GY - 0.08, 0, GT, "t"), lambda t: flags(t, pal, 0.2, 0.3, 1, 0.92), texel=0.6, tag="deck")
    W.solids += [solid_box(-GW, -DW / 2, GB, GY, -1, GT), solid_box(DW / 2, GW, GB, GY, -1, GT), solid_box(-GW, GW, GB, GY, FZ + DH + 0.02, GT)]
    voussoirs(st, F.at(0, 0, -0.01), F.M, DW, DH, thick=0.14, depth=0.06, n=11, rise=RISE, bev=0.018, jambs=5, gap=0.008, key=1.3, cheap=True)
    PD = 1.0
    line = arch_line(DW, DH, n, RISE)
    deep = lambda t: 0.15 + 0.85 * sstep(0.0, PD * 0.8, GY - t.y)
    PC = Courses(6.0, 0.15, 0.28, rows=40, seed=14, z0=-1)
    W.put(F.reveal(line, PD), lambda t: over(ashlar(PC, t.y, t.u, t.p, pal) * 0.95, VOID, deep(t)),
          post=[warm], snow=0.0, texel=0.6, keep=True, ao=0.5, tag="passage")
    W.put(bx(-DW / 2, DW / 2, GY - PD, GY, 0, FZ, "t"), lambda t: over(flags(t, pal, 0.2, 0.3, 2), VOID, deep(t)), post=[warm], snow=0.0, texel=0.7, keep=True, ao=0.8, tag="pfloor")
    W.put(F.poly(arch_pts(DW, DH, n, RISE), -PD), VOID, post=(), texel=0.2, ao=0, snow=0, keep=True, tag="end")

    # door leaves swung back against the walls of the passage
    R_, cz, a0 = arch_geom(DW, DH, RISE)
    LW = DW / 2

    def dp(t):
        u, v = t.u, t.v
        c = boards(u, v, t.p, LW / 4, OAK, 0.55, seed=3)
        strap = np.minimum(np.abs(v - 0.22), np.abs(v - 0.66))
        c = over(c, "#2e2c32", (1 - sstep(0.022, 0.03, strap)) * (u < LW - 0.06))
        return over(c, VOID, deep(t) * 0.6)
    for s in (1, -1):
        hinge = V(s * (DW / 2 - 0.005), GY - 0.16, FZ)
        ang = math.radians(80)
        e = V(-s * math.cos(ang), -math.sin(ang), 0)
        nrm = V(-s * math.sin(ang), math.cos(ang), 0)
        topz = lambda u: cz + math.sqrt(max(R_ ** 2 - (LW - u) ** 2, 0)) - 0.02
        out = [(0, 0), (LW - 0.01, 0)] + [(u, topz(u)) for u in np.linspace(LW - 0.01, 0.0, 5)]
        G = Geo()
        for off in (0.0, 0.04):
            P = [hinge + e * u + UP * v + nrm * off for u, v in out]
            ctr = np.mean(P, 0); cu = np.mean(out, 0)
            for j in range(len(P)):
                k = (j + 1) % len(P)
                G.face([ctr, P[j], P[k]], nrm if off else -nrm, None, [cu, out[j], out[k]])
        for j in range(1, len(out) - 1):
            (u0, v0), (u1, v1) = out[j], out[j + 1]
            A, B = hinge + e * u0 + UP * v0, hinge + e * u1 + UP * v1
            G.face([A, B, B + nrm * 0.04, A + nrm * 0.04], (A + B) / 2 - (hinge + e * LW / 2 + UP * 0.5), None, (0.02, 0.4))
        W.group("doors", G.mesh(), dp, post=[warm], snow=0.0, keep=True, ao=0.4, texel=0.7, tag="doors")
    py = GY - 0.08
    zb = FZ + DH - 0.2
    G = Geo()
    for i in range(-3, 4):
        x = i * 0.12
        zt = FZ + cz + math.sqrt(R_ ** 2 - x ** 2) + 0.03
        b_ = min(zb, zt - 0.1)
        G.face([(x - 0.018, py, b_), (x + 0.018, py, b_), (x + 0.018, py, zt), (x - 0.018, py, zt)], (0, 1, 0))
        G.face([(x - 0.026, py, b_), (x, py, b_ - 0.07), (x + 0.026, py, b_)], (0, 1, 0))
    zc = zb + 0.05
    hw = math.sqrt(R_ ** 2 - (zc - FZ - cz) ** 2) + 0.02
    G.face([(-hw, py + 0.006, zc), (hw, py + 0.006, zc), (hw, py + 0.006, zc + 0.036), (-hw, py + 0.006, zc + 0.036)], (0, 1, 0))
    W.put(G.mesh(), ironpaint(0.05), post=(), keep=True, ao=0.4, snow=0, texel=0.6, tag="portcullis")
    W.mark("door", (0, GY - 0.1, FZ + DH * 0.5))
    W.mark("light", (0, 0.4, 0.0))

    W.mark("window", lit_window(W, Wall(F.at(0, DH + 0.23, 0)), 0.2, 0.26, 0.55))
    a, b = parapet(W, (-GW - 0.06, GY), (GW + 0.06, GY), GT, (0, 1), key="gwalls", ends=(True, True), lip=0.06)
    battlements(st, (-GW - 0.05, a[1]), (GW + 0.05, a[1]), GT + 0.12, 6, h=0.15, d=0.13, bev=0.018)
    corbels_on(tr, (-GW + 0.02, GY), (GW - 0.02, GY), GT - 0.08, (0, 1))
    for s in (1, -1):
        a, b = parapet(W, (s * GW, GY - 0.08), (s * GW, GB + 0.08), GT, (s, 0), key="gwalls", lip=0.06)
        battlements(st, (a[0], GY - 0.1), (a[0], GB + 0.1), GT + 0.12, 2, h=0.15, d=0.13)
        corbels_on(tr, (s * GW, GY), (s * GW, GB), GT - 0.08, (s, 0))
        for k in range(9):
            z = 0.1 + k * 0.19
            wq = 0.16 if k % 2 == 0 else 0.1
            if z < DH - 0.3:
                continue
            boss(st, F.at(s * (GW - wq / 2 + 0.012), z, 0), F.M, wq, 0.17, 0.025, tone=0.05)
    a, b = parapet(W, (-GW - 0.06, GB), (GW + 0.06, GB), GT, (0, -1), key="gwalls", ends=(True, True), lip=0.06)
    battlements(st, (0.0, a[1]), (GW + 0.05, a[1]), GT + 0.12, 3, h=0.15, d=0.13)

    # ---- curtain walls
    def curtain(p0, p1, out, nm, key="walls", z=CZ, z0=0.3, ext=0.0, plinth=True):
        p0v, p1v, o = V(*p0, 0), V(*p1, 0), V(*out, 0)
        e = norm(p1v - p0v)
        q0, q1 = p0v - e * ext, p1v + e * ext
        W.group(key, quad(q0 + UP * (z0 - 0.05), q1 + UP * (z0 - 0.05), q1 + UP * (z - 0.15), q0 + UP * (z - 0.15), o))
        if plinth:
            W.group(key, quad(q0 + o * 0.08 - UP * 0.15, q1 + o * 0.08 - UP * 0.15, q1 + UP * z0, q0 + UP * z0, o))
        a, b = parapet(W, q0[:2], q1[:2], z, out, key=key, lip=0.06)
        a, b = a + e * ext, b - e * ext
        battlements(st, a, b, z + 0.12, nm, h=0.15, d=0.13)
        corbels_on(tr, p0v, p1v, z - 0.08, out)

    curtain((GW, Y0), (X - 0.28, Y0), (0, 1), 3)
    W.group("walls", quad((X - 0.28, Y0, -0.15), (X, Y0, -0.15), (X, Y0, CZ), (X - 0.28, Y0, CZ), (0, 1, 0)))
    W.group("walls", quad((-1.3, Y0 - 0.1, -0.15), (-X, Y0 - 0.1, -0.15), (-X, Y0 - 0.1, CZ), (-1.3, Y0 - 0.1, CZ), (0, 1, 0)))
    for s in (1, -1):
        curtain((s * X, Y0 - 0.28), (s * X, Y1 + 0.28), (s, 0), 5, ext=0.15)
    curtain((-X + 0.28, Y1), (X - 0.28, Y1), (0, -1), 11, ext=0.15)
    W.solids += [solid_box(-X, -GW + 0.05, Y1, Y0, -1, CZ), solid_box(GW - 0.05, X, Y1, Y0, -1, CZ), solid_box(-X, X, Y1, GB + 0.05, -1, CZ)]

    # ---- the keep under a steep hipped roof
    KX0, KX1, KY0, KY1 = -1.1, 1.15, -1.42, -2.44
    W.group("kwalls", bx(KX0, KX1, KY1, KY0, CZ + 0.3, KZ - 0.15, "fblr"))
    W.solids.append(solid_box(KX0, KX1, KY1, KY0, -1, KZ))
    for p0, p1, o, nm in (((KX0, KY0), (KX1, KY0), (0, 1), 9), ((KX0, KY1), (KX1, KY1), (0, -1), 9),
                          ((KX1, KY0), (KX1, KY1), (1, 0), 4), ((KX0, KY0), (KX0, KY1), (-1, 0), 4)):
        ex = 0.06 if o[1] else -0.06
        e_ = norm(V(p1[0] - p0[0], p1[1] - p0[1])) * ex
        a, b = parapet(W, np.array(p0) - e_, np.array(p1) + e_, KZ, o, key="kwalls", lip=0.06, d=0.12, h=0.06, ends=(o[1] != 0, o[1] != 0))
        battlements(st, a, b, KZ + 0.06, nm, h=0.12, d=0.11)
        corbels_on(tr, p0, p1, KZ - 0.08, o)
    rx0, rx1, ry0, ry1, rz, RH = KX0 + 0.05, KX1 - 0.05, KY0 - 0.05, KY1 + 0.05, KZ + 0.08, 1.08
    rcy = (ry0 + ry1) / 2
    r0, r1 = V(rx0 + 0.4, rcy, rz + RH), V(rx1 - 0.4, rcy, rz + RH)
    A, B, C_, D = V(rx0, ry0, rz), V(rx1, ry0, rz), V(rx1, ry1, rz), V(rx0, ry1, rz)
    roof(A, B, r1, r0); roof(C_, D, r0, r1); roof(B, C_, r1); roof(D, A, r0)
    bar(gd, r0, r1, 0.04, 0.04, caps=(True, True), tone=-0.15)
    for r in (r0, r1):
        mast_(gd, r, 0.7, 0.06)

    # lean-to roofs over the bailey
    E = CZ + 0.06
    T = CZ + 0.36
    ox, oy0, oy1 = X - 0.08, Y0 - 0.08, Y1 + 0.08
    roof((-ox, oy0, E), (ox, oy0, E), (KX1, KY0, T), (KX0, KY0, T))
    roof((ox, oy1, E), (-ox, oy1, E), (KX0, KY1, T), (KX1, KY1, T))
    roof((ox, oy0, E), (ox, oy1, E), (KX1, KY1, T), (KX1, KY0, T))
    roof((-ox, oy1, E), (-ox, oy0, E), (KX0, KY0, T), (KX0, KY1, T))

    # ---- towers: name, centre, radius, top, spire, foot, segments, merlons, slits
    spec = [
        ("great", (-1.02, -1.1), 0.38, 3.04, 0.96, 0.0, 14, 13, [(-75, 1.9), (45, 2.5), (-50, 2.3), (150, 2.5), (100, 2.45)]),
        ("fl", (X, Y0), 0.32, 2.3, 0.86, 0.0, 12, 11, [(15, 0.8), (75, 1.2), (30, 1.6)]),
        ("fr", (-X, Y0 - 0.14), 0.3, 1.95, 0.78, 0.0, 12, 10, [(-20, 0.7), (-80, 1.0), (-25, 1.3)]),
        ("bl", (X, Y1), 0.31, 2.4, 0.84, 0.0, 12, 10, [(110, 0.9), (165, 1.3), (120, 1.75)]),
        ("br", (-X, Y1), 0.31, 2.3, 0.82, 0.0, 12, 10, [(-110, 1.0), (-165, 1.5), (-160, 0.7)]),
        ("il", (0.9, -1.4), 0.32, 2.75, 0.86, 1.3, 12, 10, [(80, 2.15), (-60, 2.2), (30, 1.95)]),
        ("ir", (-1.12, -2.3), 0.29, 2.8, 0.8, 1.3, 12, 10, [(-80, 2.2), (-170, 2.2)]),
        ("ib", (0.3, -2.44), 0.3, 2.92, 0.82, 1.3, 12, 10, [(170, 2.3), (110, 2.1)]),
    ]
    towers = {}
    for i, (nm, c, R, Z, H, z0, seg, nmm, sl) in enumerate(spec):
        big = nm == "great"
        towers[nm] = (c, R, Z, seg) + tower(W, c, R, Z, H, z0, seg, nmm, wind, seed=i + 1, foot=0.36 if z0 == 0 else 0,
                                            flare=0.06, mast=0.24 if big else 0.22, fs=1.0 if big else 0.8, mh=0.15 if big else 0.13,
                                            slits=sl, cuts=(1.8, 2.1) if z0 else ((1.45, 2.2) if big else (1.45,)))

    def on(nm, a, z):
        c, R, Z, seg, rad, CR, top = towers[nm]
        return on_drum(c, a, rad(z + 0.15), z, seg)

    W.mark("window", lit_window(W, on("great", -5, 2.4), 0.16, 0.28))
    W.mark("window", lit_window(W, on("il", 5, 2.12), 0.14, 0.25))
    roof.done()

    # buttresses breaking up the long walls
    def buttress(o, d, h=1.15):
        o, d = V(o[0], o[1], 0), V(d[0], d[1], 0)
        M = np.stack([d, UP, np.cross(d, UP)], 1)
        W.group("plain", prism([(-0.02, -0.15), (0.16, -0.15), (0.13, 0.5), (0.09, 0.56), (0.07, h - 0.14), (-0.02, h)], 0.2, 0.0, back=True, skip=(0, 5), z0=-0.1).xf(M, o))
    buttress((0, Y1), (0, -1))
    for s in (1, -1):
        for y in (-1.3, -2.3):
            buttress((s * X, y), (s, 0))

    hanging(W, (1.04, Y0 + 0.13, CZ + 0.06), (0, 1, 0), 0.42, 0.92, "crest", rod=gd, reach=0.1, texel=1.8)
    c, R = towers["great"][:2]
    hanging(W, (c[0] - 0.04, c[1] + R + 0.08, 2.1), (-0.1, 1, 0), 0.42, 1.0, "crest", rod=gd, reach=0.12, texel=1.8)
    for s in (1, -1):
        hanging(W, (s * (X + 0.13), (Y0 + Y1) / 2, CZ + 0.06), (s, 0, 0), 0.42, 0.92, "lily", rod=gd, reach=0.1, texel=1.3)
        hanging(W, (s * 0.72, Y1 - 0.13, CZ + 0.06), (0, -1, 0), 0.42, 0.92, "crest", rod=gd, reach=0.1, texel=1.2)
    return W.done()


def grille(w, h, rise, z0, pitch=0.13, bar_=0.04, d=0.03, y=0.0):
    """An iron portcullis filling an arch from z0 up, in the xz plane."""
    R, cz, a0 = arch_geom(w, h, rise)
    top = lambda x: cz + math.sqrt(max(R * R - x * x, 0))
    half = lambda z: w / 2 if z <= cz + R * math.sin(a0) else math.sqrt(max(R * R - (z - cz) ** 2, 0))
    G = Geo()
    n = int(round(w / pitch))
    b = bar_ / 2
    for i in range(n):
        x = -w / 2 + (i + 0.5) * w / n
        zt = top(x) + 0.03
        # each upright is a ridge, so that it reads from both sides
        for s in (1, -1):
            G.face([(x - b, y, z0), (x, y + s * d / 2, z0), (x, y + s * d / 2, zt), (x - b, y, zt)], (-1, s, 0))
            G.face([(x + b, y, z0), (x, y + s * d / 2, z0), (x, y + s * d / 2, zt), (x + b, y, zt)], (1, s, 0))
        G.face([(x - b * 1.4, y, z0), (x, y, z0 - 0.09), (x + b * 1.4, y, z0)], (0, 1, 0))
    z = z0 + 0.08
    while z < h - 0.08:
        hw = half(z) + 0.03
        G.face([(-hw, y, z - b), (hw, y, z - b), (hw, y, z + b), (-hw, y, z + b)], (0, 1, 0))
        G.face([(-hw, y - d / 2, z + b), (hw, y - d / 2, z + b), (hw, y + d / 2, z + b), (-hw, y + d / 2, z + b)], UP)
        z += pitch
    return G.mesh()


def gate():
    """Gatehouse: two crenellated towers and an arched way between them."""
    W = Work("gate", tex=400, reach=0.35, budget=1000)
    pal = FORT
    W.post = [dirt(0.5, 0.3), vary(0.06)]
    st, wd, gd, ir = kit_up(W, pal)
    TX, TR, TZ, seg = 0.83, 0.30, 1.86, 12
    DW, DH, RISE = 0.84, 1.22, 0.40
    D, GT = 0.2, 1.52
    W.groups["walls"] = [[], wallpaint(pal, 0.15, 0.28, 6), dict(post=W.post + [corbel_band(pal, GT - 0.09, 0.14, 0.15)], tag="walls")]
    n = 8
    for s in (1, -1):
        F = Wall((0, s * D, 0), (0, s, 0))
        W.group("walls", F.holed(-0.7, 0.7, -0.15, GT - 0.15, DW, DH, RISE, n, base=0.0))
        W.group("ring", F.put(arch_ring(DW, DH, 0.12, 0.05, n, RISE, z0=-0.1, bev=0.0)), ringpaint(pal, 0.17, 0.12), tag="ring")
        boss(st, F.at(0, DH + 0.07, 0), F.M, 0.13, 0.2, 0.08, tone=0.1)
        a, b = parapet(W, (-0.7, s * D), (0.7, s * D), GT, (0, s), d=0.13, h=0.1, lip=0.05, drop=0.16)
        battlements(st, (-0.5, a[1]), (0.5, a[1]), GT + 0.1, 4, h=0.15, d=0.12)
    W.put(bx(-0.7, 0.7, -D + 0.07, D - 0.07, 0, GT, "t"), lambda t: paving(t, pal, 4, 0.95), texel=0.6, tag="deck")
    C = courses(0.15, 0.28, 7)
    W.put(Wall((0, D, 0)).reveal(arch_line(DW, DH, n, RISE, -0.1), 2 * D), lambda t: blocks(C, t.y + 0.4, t.u, t.p, pal) * 0.85, snow=0.0, texel=0.7, tag="way")
    # the gate stands in a boundary wall, so its portcullis is down
    W.put(grille(DW, DH, RISE, 0.1, 0.14, 0.05, 0.04, 0.03), ironpaint(0.0, ("#241412", "#3e201c", "#5a2e26", "#744034", "#8c5444")), post=(), ao=0.5, snow=0.3, texel=0.6, tag="grille")
    for i, s in enumerate((1, -1)):
        c = (s * TX, 0)
        rad, CR = drum(W, c, TR, 0, TZ, seg, flare=0.05, taper=0.03, foot=0.26, crown=0.18, over_=0.07, h=0.15, w=0.27, seed=3 + i, a0=15, deck=0.1, inner=0.1)
        merlons(W, c, CR, TZ, 8, h=0.15, d=0.1)
        W.group("td", turn([(CR - 0.09, TZ - 0.1), (0, TZ - 0.1)], seg, (c[0], 0, 0), a0=15), lambda t: boards(t.x, t.y, t.p, 0.1, OAK, 0.45), texel=0.6, tag="td")
        W.solids.append(solid_cyl(c, TR * 0.93, -1, TZ - 0.1))
        for a, z in ((0, 1.12), (180, 1.12), (s * 90, 1.3)):
            arrowslit(W, on_drum(c, a, rad(z + 0.1), z, seg), 0.24, 0.06, fr=a == 0)
    W.mark("light", (0, 0.55, 0))
    return W.done()


# ================================================================ bridges
def span_bridge(name, L, rise, aw, crown, ar, pal, paved, tex, seed=1):
    """An arched bridge along x. aw half span of the arch, crown height of
    its soffit, ar rise of the arch."""
    W = Work(name, tex=tex, reach=0.4, budget=1200, ground=None, grad=(0.82, 1.05), cell=0.06)
    st, wd, gd, ir = kit_up(W, pal)
    zf = lambda x: rise * (1 - (np.asarray(x) / L) ** 2)
    HW, PT, PH = 0.575, 0.15, 0.25
    O = HW + PT
    BOT = -1.6
    spring = crown - ar
    wet = -0.3 if not paved else -1.5
    W.post = [vary(0.07, 0.6), lambda t, c: dim(c, 0.3 * sstep(wet + 0.25, wet - 0.3, t.z))]
    if not paved:
        W.post.append(lambda t, c: mossed(c, t, mossmask(t, -0.42 + 0.7 * sstep(-0.05, -0.35, t.z), 3, 1.5), 3, f=1.5))
    na = 12
    A = [(aw * math.cos(math.pi * i / na), spring + ar * math.sin(math.pi * i / na)) for i in range(na + 1)]
    th = 0.16 if not paved else 0.22
    ns = 10 if not paved else 12
    xs = np.linspace(-L, L, ns + 1)

    # deck, on the curve creatures walk
    G = Geo()
    ys = [-HW, -HW + 0.16, HW - 0.16, HW]
    for i in range(ns):
        for j in range(3):
            q = [(xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1])]
            P = [(x, y, float(zf(x))) for x, y in q]
            N = [norm(V(2 * rise * x / L ** 2, 0, 1)) for x, y in q]
            G.face(P, UP, N, q)
    COB = dict(base="#a88c66", warm="#b49468", cool="#9a8468", dark="#5a4634", light="#d4b88c", mortar="#6e563c")
    CC = courses(0.16, 0.24, seed + 4)

    def deck(t):
        e = HW - np.abs(t.y)
        end = L - np.abs(t.x)
        dirtc = earth(t.x, t.y, t.p, ROAD, 0.55, 1.0, seed)
        if paved:
            c = blocks(CC, t.y + 3, t.x + 3, t.p, COB, gap=0.01, bev=0.035, relief=0.7, cracks=0.03, round_=0.35)
            c = over(c, dirtc, 0.25 * (1 - sstep(0.1, 0.4, np.abs(t.y))) + sstep(0.5, 0.05, end + mottle(t.p, 2, 5) * 0.12))
            return c * (0.8 + 0.2 * sstep(0, 0.15, e))[:, None]
        g = sstep(0.12, 0.05, e + mottle(t.p, 3, 8) * 0.06)
        c = over(dirtc, ramp3(GRASS, 0.55 + 0.3 * mottle(t.p, 6, 2)), g * 0.85)
        return c * (0.82 + 0.18 * sstep(0, 0.2, e))[:, None]
    W.put(G.mesh(), deck, post=(), ao=0.6, texel=1.3, snow=lambda v: 0.75 * sstep(HW - 0.2, HW, np.abs(v[:, 1])) + 0.08, tag="deck")

    # parapets with coping
    C = courses(0.15, 0.3, seed, z0=-2.0)

    def side(t):
        rel = t.z - zf(t.x)
        c = blocks(C, t.x + np.where(t.y < 0, 2.1, 0), t.z, t.p, pal, gap=0.01, bev=0.03)
        return c * (1 - 0.25 * sstep(-0.14, -0.04, rel) * (rel < 0.0))[:, None]

    def cope(t):
        rel = t.z - zf(t.x)
        pitch = 0.28
        u = t.x / pitch + 0.5 * (t.y < 0)
        i = np.floor(u); x = (u - i - 0.5) * pitch
        cap = rel > PH - 0.09
        flat = t.n[:, 2] > 0.6
        yy = np.where(flat, np.abs(t.y) - (HW + PT / 2), rel - (PH - 0.045))
        hh = np.where(flat, PT + 0.06, 0.1)
        c = block_shade(x, yy, np.full_like(x, pitch), hh, hsh(i, 1.0), hsh(i, 2.0), t.p, pal, gap=0.008, bev=0.03, cracks=0.08) * 1.06
        w = blocks(C, t.x + np.where(t.y < 0, 2.1, 0), rel + 0.02, t.p, pal, gap=0.01, bev=0.03)
        w = w * (1 - 0.25 * sstep(PH - 0.17, PH - 0.09, rel))[:, None]
        return np.where(cap[:, None], c, w)
    prof = [(O, -0.02), (O, PH - 0.1), (O + 0.025, PH - 0.085), (O + 0.025, PH - 0.02), (O + 0.005, PH), (HW - 0.005, PH), (HW - 0.025, PH - 0.02),
            (HW - 0.025, PH - 0.085), (HW, PH - 0.1), (HW, -0.01)]
    px_ = np.linspace(-L + 0.1, L - 0.1, ns - 1)
    for s in (1, -1):
        W.group("cope", run_x(prof, px_, zf, y_sign=s), cope, tag="cope", texel=1.2)
        # end posts
        for e in (1, -1):
            x = e * (L - 0.12)
            z = float(zf(x))
            blk(st, (x, s * (HW + PT / 2 + 0.02), z + 0.05), (0.24, 0.22, 0.5), tone=0.03)
            blk(st, (x, s * (HW + PT / 2 + 0.02), z + 0.335), (0.27, 0.25, 0.07), bev=0.025, tone=0.06)

    # spandrels; what lies deep in the bank gets few texels
    cut = -0.75 if not paved else BOT
    G, D = Geo(), Geo()
    cols = list(np.linspace(L, aw, 4)[:-1]) + [a[0] for a in A] + list(np.linspace(-aw, -L, 4)[1:])
    low = [cut] * 3 + [a[1] for a in A] + [cut] * 3
    for s in (1, -1):
        y = s * O
        for i in range(len(cols) - 1):
            x0, x1 = cols[i], cols[i + 1]
            G.face([(x0, y, low[i]), (x1, y, low[i + 1]), (x1, y, float(zf(x1))), (x0, y, float(zf(x0)))], (0, s, 0))
        for e in (1, -1):
            G.face([(cols[2] if e > 0 else cols[-3], y, cut), (e * aw, y, cut), (e * aw, y, spring)], (0, s, 0))
            if cut > BOT:
                D.face([(e * L, y, BOT), (e * aw, y, BOT), (e * aw, y, cut), (e * L, y, cut)], (0, s, 0))
    for e in (1, -1):
        D.face([(e * L, -O, BOT), (e * L, O, BOT), (e * L, O, 0), (e * L, -O, 0)], (e, 0, 0))
    W.put(G.mesh(), side, tag="body", texel=1.1)
    W.put(D.mesh(), lambda t: blocks(C, t.x + t.y, t.z, t.p, pal, gap=0.01, bev=0.03), tag="deep", texel=0.4)

    # soffit
    G = Geo()
    path = [(aw, BOT)] + A + [(-aw, BOT)]
    acc = 0
    for (x0, z0), (x1, z1) in zip(path, path[1:]):
        ln = math.hypot(x1 - x0, z1 - z0)
        out = V(-(x0 + x1) / 2, 0, min(0, spring - (z0 + z1) / 2) - 0.01)
        G.face([(x0, -O, z0), (x1, -O, z1), (x1, O, z1), (x0, O, z0)], out, None, [(acc, -O), (acc + ln, -O), (acc + ln, O), (acc, O)])
        acc += ln
    W.put(G.mesh(), lambda t: blocks(C, t.v, t.u, t.p, pal) * 0.8, texel=0.4, snow=0.0, tag="soffit")

    # voussoirs
    nv = 11 if not paved else 15
    for s in (1, -1):
        M = FRONT if s > 0 else BACK
        for i in range(nv):
            a, b = math.pi * i / nv + 0.012, math.pi * (i + 1) / nv - 0.012
            key = i == nv // 2
            t_ = th * (1.25 if key else W.rng.uniform(0.93, 1.07))
            P = lambda q, k: np.array([(aw + k) * math.cos(q), spring + (ar + k) * math.sin(q)])
            q = np.array([P(a, 0), P(a, t_), P(b, t_), P(b, 0)])
            ctr = q.mean(0)
            mid = (a + b) / 2
            ca, sa = math.cos(mid), math.sin(mid)
            Rl = np.array([[sa, ca, 0], [-ca, sa, 0], [0, 0, 1.0]])
            loc = (q - ctr) @ Rl[:2, :2]
            d = 0.07 if key else 0.045
            st.add(prism(loc, d, 0.0, taper=0.018, soft=0.5), M @ Rl, V(0, s * (O - 0.005), 0) + M @ V(ctr[0], ctr[1], 0), k=(0.1 if key else 0.05, 0))
        # imposts and jamb stones
        for e in (1, -1):
            boss(st, (e * (aw + 0.12), s * (O - 0.005), spring - 0.06), M, 0.28, 0.12, 0.08, tone=0.06)
            k = 0
            z = spring - 0.12
            while z > (BOT + 0.3 if paved else -0.8):
                hh = 0.24
                ww = 0.2 if k % 2 else 0.14
                boss(st, (e * (aw + ww / 2), s * (O - 0.005), z - hh / 2), M, ww, hh - 0.015, 0.04, tone=0.03)
                z -= hh; k += 1
    return W, zf, O, spring


def bridge():
    W, zf, O, spring = span_bridge("bridge", 1.7, 0.22, 0.78, 0.1, 0.44, FORT, False, 440, 1)
    return W.done()


def bridge_long():
    pal = dict(base="#94846f", warm="#a28e76", cool="#887e7c", dark="#443a3c", light="#ccb8a0", mortar="#544a48")
    W, zf, O, spring = span_bridge("bridge_long", 2.2, 0.26, 1.0, 0.08, 0.95, pal, True, 480, 5)
    # buttresses on the piers
    for e in (1, -1):
        for s in (1, -1):
            x = e * 1.45
            prof = [(0, -1.6), (0.2, -1.6), (0.12, -0.6), (0.0, -0.45)]
            M = np.stack([V(0, s, 0), UP, V(s, 0, 0)], 1)
            W.group("butt", prism(prof, 0.3, 0.0, back=True, skip=(0, 3), z0=-0.15).xf(M, (x, s * (O - 0.01), 0)), wallpaint(pal, 0.16, 0.3, 9, k=1.03), tag="butt")
    return W.done()


# ================================================================ lairs
def bore(W, y0, y1, w, h, n=8, rings=3, paint=None, z0=-0.05, shrink=0.85, rough=0.0, seed=0, floor=None, bend=0.0, rise=None, **kw):
    """A dark tunnel running back from y0 to y1. Returns its end outline."""
    rng = np.random.default_rng(seed)
    line = arch_line(w, h, n, rise, z0)
    R, U = [], []
    acc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    for i in range(rings + 1):
        u = i / rings
        k = 1 + (shrink - 1) * u
        q = line * [k, k]
        if rough and i:
            q = q + rng.uniform(-rough, rough, q.shape) * [1, 0.6]
            q[0, 1] = q[-1, 1] = z0
        y = y0 + (y1 - y0) * u
        R.append(np.column_stack([q[:, 0] + bend * u * u, np.full(len(q), y), q[:, 1]]))
        U.append(np.column_stack([acc, np.full(len(q), u)]))
    R = np.array(R)
    G = Geo()
    for i in range(rings):
        for j in range(len(line) - 1):
            P = [R[i, j], R[i, j + 1], R[i + 1, j + 1], R[i + 1, j]]
            c = np.mean(P, 0)
            G.face(P, V(bend * (i / rings) ** 2, c[1], h * 0.3) - c, None, [U[i][j], U[i][j + 1], U[i + 1][j + 1], U[i + 1][j]])
    m = G.mesh()
    m.n = vnormals(m.v, m.f)
    opts = dict(post=(), snow=0.0, ao=0.4, texel=0.6, keep=True, tag="bore")
    opts.update(kw)
    W.put(m, paint or (lambda t: col(VOID, len(t.x))), **opts)
    end = R[-1]
    G = Geo()
    c = end.mean(0)
    for j in range(len(end)):
        G.face([c, end[j], end[(j + 1) % len(end)]], (0, 1, 0))
    W.put(G.mesh(), VOID, post=(), texel=0.2, ao=0.0, snow=0.0, keep=True, tag="end")
    if floor is not None:
        G = Geo()
        for i in range(rings):
            a, b, c_, d = R[i, 0].copy(), R[i, -1].copy(), R[i + 1, -1].copy(), R[i + 1, 0].copy()
            for p in (a, b, c_, d):
                p[2] = 0.015
            G.face([a, b, c_, d], UP, None, [(0, i / rings), (1, i / rings), (1, (i + 1) / rings), (0, (i + 1) / rings)])
        W.put(G.mesh(), floor, **{**opts, "tag": "floor"})
    return R


def bone(b, a, c, r=0.025):
    a, c = V(a), V(c)
    L = np.linalg.norm(c - a)
    m = turn([(r * 1.7, 0), (r, L * 0.2), (r, L * 0.8), (r * 1.7, L)], 4, hard=80)
    b.add(m.along(a, c), None, (0, 0, 0), world=True)


def skull(W, p, d, s=0.2, horns=0.0, tilt=0.0, seg=8, key="skull", lite=False):
    """A chunky skull of half width s centred at p, looking along d."""
    d = norm(V(d))
    x = norm(np.cross(UP, d)); z = np.cross(d, x)
    M = np.stack([x, d, z], 1) @ rotm(tilt, 0, 0)
    # cranium and jaw as one lathe, in local frame (y forward)
    prof = [(0.0, -1.05, 0.35), (0.5, -0.95, 0.3), (0.62, -0.5, 0.22), (0.95, -0.15, 0.05), (1.0, 0.3, 0.0), (0.75, 0.75, -0.05), (0.0, 1.0, -0.05)]
    if lite:
        prof = [(0.0, -1.05, 0.35), (0.55, -0.85, 0.28), (0.98, -0.05, 0.05), (0.88, 0.6, -0.03), (0.0, 1.0, -0.05)]
    A = np.arange(seg) * TAU / seg + TAU / seg / 2
    R = [np.stack([np.sin(A) * r * 0.92, np.cos(A) * r * (1.05 if zz > -0.3 else 0.9) + fwd, np.full(seg, zz)], 1) for r, zz, fwd in prof]
    m = drop_degenerate(loft(R, True, True, centre=(0, 0, 0)))
    W.skulls = getattr(W, "skulls", [])
    W.skulls.append((V(p), M, s))
    m.uv = np.column_stack([m.v[:, 0] + 10 * (len(W.skulls) - 1), m.v[:, 2]])
    m.v = m.v * s
    mw = m.xf(M, p)

    def paint(t):
        i = np.round(t.u / 10).astype(int)
        q = np.zeros_like(t.p)
        for k, (pp, MM, ss) in enumerate(W.skulls):
            sel = i == k
            q[sel] = (t.p[sel] - pp) @ MM / ss
        X, Y, Z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
        v = 0.55 + 0.25 * Z + 0.12 * mottle(t.p, 8, 3)
        c = ramp3(BONE, v)
        front = sstep(0.2, 0.5, Y)
        eye = np.hypot((X - 0.4) / 0.28, (Z + 0.05) / 0.26)
        c = c * (1 - 0.3 * (1 - sstep(1.0, 1.6, eye)) * front)[:, None]
        c = over(c, "#1a100c", (1 - sstep(0.85, 1.05, eye)) * front)
        nose = np.maximum(X - (0.03 + (-0.28 - Z) * 0.45), np.maximum(Z + 0.28, -0.56 - Z))
        c = over(c, "#1a100c", (1 - sstep(-0.02, 0.03, nose)) * front)
        teeth = (Z < -0.66) & (Z > -0.94)
        gap = 1 - sstep(0.02, 0.05, np.abs(((X / 0.18) % 1) - 0.5) * 0.18)
        c = over(c, "#3a2a1c", (teeth * gap + (1 - sstep(0.02, 0.05, np.abs(Z + 0.8)))) * front * 0.8)
        c = over(c, "#4a3828", (1 - sstep(0.0, 0.3, np.hypot(Y - 0.1, Z + 0.55))) * 0.6)
        return c
    W.group(key, mw, paint, post=(), texel=2.0, ao=0.6, snow=0.6, tag="skull")
    if horns:
        for sg in (1, -1):
            pts = [V(sg * 0.7, 0.0, 0.3), V(sg * 1.6, 0.1, 0.35), V(sg * 2.2, 0.3, 0.85), V(sg * 2.2, 0.5, 1.6)]
            pts = [V(p) + M @ (q * s * (1 if i == 0 else horns)) for i, q in enumerate(pts)]
            W.group("horns", horn(pts, s * 0.36, 0.0, 4, 4), lambda t: ramp3(("#3a2c20", "#6a5640", "#a08a68", "#d0c2a4"), t.v * 1.1 + 0.08 * np.sin(t.v * 30)),
                    post=(), texel=1.0, ao=0.5, snow=0.5, tag="horns")


def archring(w, h, y, K, z0=-0.2, pw=2.0, lean=0.0, x0=0.0):
    """K + 1 points over an arch in the xz plane from +x to -x."""
    a = np.linspace(0, math.pi, K + 1)
    ca, sa = np.cos(a), np.maximum(np.sin(a), 0)
    x = w * np.sign(ca) * np.abs(ca) ** (2 / pw)
    z = z0 + (h - z0) * sa ** (2 / pw)
    return np.column_stack([x + x0, y - lean * (z - z0) / (h - z0) + 0 * x, z])


def cave():
    W = Work("cave", tex=480, reach=0.45, budget=1200, cell=0.05, cull=True, grad=(0.84, 1.08))
    rng = np.random.default_rng(11)
    OW, OH = 0.58, 1.24
    MY = -0.12          # plane of the mouth

    def hole(P):
        return np.hypot(P[:, 0] / OW, np.maximum(P[:, 2] - (OH - OW), 0) / OW)

    # ---- the mound: rings running from inside the mouth out over the lip and back
    K = 14
    secs = [  # half width, height, y, squareness, lean back
        (OW - 0.02, OH - 0.02, MY - 0.5, 2.6, 0.0),
        (OW, OH, MY - 0.1, 2.6, 0.0),
        (OW + 0.1, OH + 0.1, MY + 0.0, 2.5, 0.02),
        (OW + 0.34, OH + 0.32, MY - 0.04, 2.3, 0.1),
        (1.16, 1.78, -0.45, 2.2, 0.2),
        (1.32, 1.94, -0.95, 2.2, 0.12),
        (1.32, 1.86, -1.4, 2.2, 0.0),
        (1.14, 1.55, -1.85, 2.2, -0.1),
        (0.78, 1.0, -2.18, 2.2, -0.12),
        (0.3, 0.3, -2.36, 2.2, -0.05),
    ]
    R = np.array([archring(w, h, y, K, -0.2, pw, ln) for w, h, y, pw, ln in secs])
    # flare the foot, roughen the body and push the crown off centre
    for i in range(3, len(R)):
        for j in range(K + 1):
            p = R[i, j].copy()
            out = norm(V(p[0], (p[1] + 1.2) * 0.8, p[2] * 0.6))
            g = min(1.0, (i - 2) / 2)
            R[i, j] = p + out * g * (0.2 * (noise(p[None] + 3, 1.1, 5)[0] - 0.5) * 2 + rng.uniform(-0.04, 0.04))
            R[i, j, 0] += 0.12 * g * max(p[2], 0) / 1.9
            if j in (0, K):
                R[i, j, 2] = -0.2
                R[i, j, :2] += out[:2] * 0.1
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(R[:, K // 2], axis=0), axis=1))])
    U = np.zeros(R.shape[:2] + (2,))
    for i in range(len(R)):
        acc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(R[i], axis=0), axis=1))])
        U[i, :, 0] = acc - acc[-1] / 2
        U[i, :, 1] = along[i]
    # winding: rings go from +x over to -x, travelling inward then back
    shell = loft(R, False, True, uv=U)
    t3 = shell.v[shell.f]
    fn = np.cross(t3[:, 1] - t3[:, 0], t3[:, 2] - t3[:, 0])
    top = t3.mean(1)[:, 2].argmax()
    if fn[top, 2] < 0:
        shell.f = shell.f[:, ::-1].copy(); shell.n = -shell.n
    # close the back
    G = Geo()
    end = R[-1]; tip = V(end[:, 0].mean(), end[:, 1].min() - 0.08, -0.2)
    for j in range(0, K, 2):
        G.face([end[j], end[j + 2], tip], (0, -1, 0.3), None, (0, along[-1]))
    cap = G.mesh()
    shell = join([shell, cap]); shell.n = vnormals(shell.v, shell.f)
    lipv = along[2]

    def inside(P):
        return (1 - sstep(1.05, 1.4, hole(P))) * sstep(MY + 0.05, MY - 0.45, P[:, 1]) * (P[:, 1] > -1.9)
    shade_in = lambda t, c: over(c, VOID, 0.85 * inside(t.p))
    snowf = lambda v: 1 - inside(v)
    # lean the shading normals skyward, so that winter snow reaches down over the moss
    lift = sstep(lipv + 0.2, lipv + 0.8, shell.uv[:, 1]) * sstep(0.2, 0.8, shell.v[:, 2]) * (1 - inside(shell.v))
    shell.n = norm(shell.n + UP * (0.4 * lift)[:, None])

    def body(t):
        # stones laid around the mound so that they stand upright, moss filling between them
        a = np.arctan2(t.x, t.y + 1.2)
        rr = np.hypot(t.x, t.y + 1.2)
        s = a * 1.25
        hgt = t.z + (1.4 - rr) * 0.7
        st, cov = cobbles(s, hgt, t.p, 3.0, 3, CRAG, 0.47, 0.1, 0.7)
        near = 1 - sstep(lipv + 0.25, lipv + 0.9, t.v)
        k = mossmask(t, 0.5 - 0.8 * near - 0.3 * (1 - sstep(0.2, 0.9, t.z)), 2) - 0.25 * cov
        k = k - 0.6 * (1 - sstep(0.5, 0.75, t.n[:, 2]))
        c = mossed(st, t, k, 2, tone=0.5)
        c = dim(c, 0.3 * (1 - sstep(0.0, 0.35, t.z)))
        return over(c, VOID, 0.9 * sstep(lipv, lipv - 0.5, t.v))
    W.put(shell, body, snow=snowf, tag="body", keep=True)
    hit = probe(shell)

    # ---- real stones
    S = Crags(5)

    def bed(o, d, r, sink=0.35, **kw):
        h = hit(o, d)
        if h is None:
            return
        p, n = h
        n = norm(n + UP * kw.pop("lift", 0.3))
        S.lump(p - n * r[2] * sink, r, M=onto(n, rng.uniform(0, 360)), **kw)

    # the arch about the mouth: upright stones leaning in over it
    spring = OH - OW
    for s in (1, -1):
        S.lump((s * (OW + 0.18), MY - 0.06, 0.22), (0.21, 0.28, 0.46), 6, rotm(0, -s * 5, s * 15), rows=2, moss=-0.3)
        S.lump((s * (OW + 0.17), MY - 0.08, 0.76), (0.2, 0.27, 0.27), 6, rotm(0, -s * 24, 0), rows=2, moss=-0.3)
    for i, (a, big) in enumerate(((40, 1.0), (74, 1.15), (110, 1.1), (141, 0.95))):
        q = math.radians(a)
        rr = OW + 0.16
        d = V(math.cos(q), 0.35, math.sin(q))
        S.lump((rr * math.cos(q), MY - 0.1, spring + rr * math.sin(q)), (0.22 * big, 0.28, 0.23 * big), 6, onto(norm(d), 20 * i), rows=2, foot=1.0, tone=0.04, moss=-0.15)
    # shoulders flanking the mouth
    S.lump((1.1, -0.3, 0.32), (0.28, 0.3, 0.62), 6, rotm(-8, -14, 30), rows=3, crown=0.45)
    S.lump((-1.08, -0.32, 0.26), (0.27, 0.3, 0.52), 6, rotm(-8, 16, 70), rows=3, crown=0.45)
    S.lump((1.36, -0.55, 0.1), (0.18, 0.2, 0.28), 5, rotm(0, -10, 0), rows=1)
    for s in (1, -1):
        bed((s * 1.25, 1.0, 1.5 + 0.1 * s), (-s * 0.3, -1, -0.4), (0.26, 0.22, 0.24), rows=2)
        bed((s * 0.5, 0.6, 2.4), (0, -0.8, -0.6), (0.25, 0.2, 0.17), rows=2, moss=-0.05)
    # around the foot
    for i, deg in enumerate((100, 128, 150, 178, 204, 232, 258)):
        a = math.radians(deg + rng.uniform(-5, 5))
        d = V(math.sin(a), math.cos(a), 0)
        h = hit(V(0, -1.2, 0.25) + d * 3, -d)
        if h:
            r = (0.3, 0.24, 0.34, 0.26, 0.32, 0.25, 0.3)[i]
            S.lump(h[0] - d * r * 0.5 - UP * 0.05, (r, r * 0.9, r * rng.uniform(1.2, 1.7)), 6, onto(norm(UP + d * 0.3), rng.uniform(0, 360)), rows=2, crown=0.5)
    # bedded in the slopes
    for i in range(8):
        a = math.radians(88 + i * 26 + rng.uniform(-8, 8))
        d = V(math.sin(a), math.cos(a), 0)
        z = rng.uniform(0.8, 1.45)
        r = rng.uniform(0.2, 0.3)
        bed(V(0, -1.2, z + 1.0) + d * 2.5, -d - UP * 0.4, (r, r * 0.85, r * 0.8), rows=2 if i % 2 else 1, moss=-0.2)
    for (x, y, r) in ((0.2, -1.0, 0.26), (-0.4, -1.4, 0.22), (0.55, -1.55, 0.2)):
        bed((x, y, 4), (0, 0, -1), (r, r * 0.85, r * 0.6), rows=1, moss=-0.3, sink=0.2)
    # loose stones
    for (x, y, r) in ((1.25, 0.06, 0.15), (-1.28, 0.0, 0.13), (0.84, 0.18, 0.08)):
        S.lump((x, y, r * 0.3), (r, r * 0.85, r * 0.85), 5, rows=1, moss=-0.2)
    S.emit(W, tone=0.5, moss=0.05, seed=3, post=[shade_in], snow=snowf, f=1.2, where=lambda t: -0.5 * (1 - sstep(0.4, 0.7, t.n[:, 2])))

    # ---- tunnel
    base = rockpaint(CRAG, 0.45, 1.2, 2)
    bore(W, MY - 0.45, -1.8, OW * 2 + 0.04, OH + 0.02, 8, 2, lambda t: over(base(t) * 0.6, VOID, 0.8 + 0.2 * sstep(0.0, 0.5, t.v)), rough=0.04, shrink=0.8, rise=0.45,
         floor=lambda t: over(earth(t.y, t.x, t.p, ROAD, 0.45), VOID, 0.7 + 0.3 * sstep(0.0, 0.5, t.v)))
    apron(W, MY - 0.05, MY - 0.47, OW + 0.02, 0.7)

    bn = W.kind("bone", plain(BONE, 0.6, 0.1), texel=1.2, snow=0.5, tag="bone")
    skull(W, (-0.98, 0.2, 0.15), (-0.2, 1, 0.25), 0.16, tilt=-6, seg=7)
    bone(bn, (0.92, 0.36, 0.04), (1.28, 0.24, 0.04), 0.026)
    bone(bn, (1.0, 0.2, 0.07), (1.2, 0.44, 0.05), 0.024)
    return W.done()


def apron(W, y0, y1, hw, dark_=0.6, pal=ROAD, tone=0.5):
    """Earth on the threshold, darkening inward."""
    G = Geo()
    ys = np.linspace(y0, y1, 3)
    zs = (-0.005, 0.015, 0.015)
    for i, (a, b) in enumerate(zip(ys, ys[1:])):
        ua, ub = i / 2, i / 2 + 0.5
        G.face([(-hw, a, zs[i]), (hw, a, zs[i]), (hw, b, zs[i + 1]), (-hw, b, zs[i + 1])], UP, None, [(0, ua), (1, ua), (1, ub), (0, ub)])
    W.put(G.mesh(), lambda t: over(earth(t.y, t.x, t.p, pal, tone), VOID, 0.1 + (dark_ - 0.1) * t.v), post=(), snow=0.0, ao=0.3, texel=0.6, keep=True, tag="apron")


def frustum(x0, x1, z0, z1, c=(0, 0), faces="fblrt", y0=None, y1=None):
    """A tapered square block: half widths x0 at z0 and x1 at z1."""
    y0 = x0 if y0 is None else y0; y1 = x1 if y1 is None else y1
    B = [V(c[0] + sx * x0, c[1] + sy * y0, z0) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    T = [V(c[0] + sx * x1, c[1] + sy * y1, z1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    G = Geo()
    idx = dict(b=(0, 1, (0, -1, 0)), r=(1, 2, (1, 0, 0)), f=(2, 3, (0, 1, 0)), l=(3, 0, (-1, 0, 0)))
    for k in faces:
        if k == "t":
            G.face(T, UP)
        elif k == "d":
            G.face(B, -UP)
        else:
            i, j, o = idx[k]
            G.face([B[i], B[j], T[j], T[i]], o)
    return G.mesh()


def hearth(W, F, w, h, depth, n=6, rise=None, heat=1.0, seed=0, bed=0.12):
    """The glowing inside of a furnace mouth on frame F."""
    line = arch_line(w, h, n, rise)

    def heatf(t):
        q = F.loc(t)
        return fire(q[:, 0] / (w / 2), q[:, 1] / h, seed, heat)

    def walls(t):
        q = F.loc(t)
        x, y, bw, bh, r, r2 = HC.at(t.u, t.v + 1)
        e = np.minimum(bw / 2 - np.abs(x), bh / 2 - np.abs(y))
        v = 0.1 + 0.42 * (1 - q[:, 1] / h) * (0.4 + 0.6 * t.v / depth) + 0.08 * mottle(t.p, 5, seed) + (r - 0.5) * 0.12
        v = v + 0.12 * (1 - sstep(0.0, 0.015, e))
        return ramp3(FIRE, v * heat)
    W.put(F.reveal(line, depth, scale=0.9, about=(0, h * 0.3)), walls, post=(), glow=0.8, ao=0, snow=0, keep=True, texel=0.8, tag="hearth")
    out = arch_pts(w, h, n, rise)
    out = np.array([0, h * 0.3]) + (out - [0, h * 0.3]) * 0.9
    W.put(F.poly(out, -depth), lambda t: ramp3(FIRE, 0.08 + 0.8 * heatf(t)), post=(), glow=1.0, ao=0, snow=0, keep=True, texel=1.6, tag="fire")
    if bed:
        G = Geo()
        hw = w / 2
        pts = [(-hw, 0.0, 0), (hw, 0.0, 0), (hw * 0.9, 0.02, -depth), (-hw * 0.9, 0.02, -depth)]
        mid = (0, bed, -depth * 0.55)
        for i in range(4):
            G.face([pts[i], pts[(i + 1) % 4], mid], (0, 1, 0))
        W.put(F.put(G.mesh()), lambda t: embers(t.p, 16, seed, 0.6), post=(), glow=1.0, ao=0, snow=0, keep=True, tag="bed")


HC = Courses(4.0, 0.1, 0.18, rows=30, seed=3, z0=-0.5)


BASALT = ("#261e1c", "#3e322c", "#584a3e", "#726252", "#8a7a68", "#a0907c")
AUTUMN = ("#2a280c", "#423e14", "#5a541c", "#706826", "#867c32")


def mine():
    W = Work("mine", tex=440, reach=0.45, budget=900, cell=0.06, cull=True)
    pal = RIDGE
    OW, OH, RISE = 1.16, 1.32, 0.42
    FY = -0.12
    HW, TOP, D = 0.95, 1.6, 0.6
    tl = [V(s * 0.8, FY + 0.36, 0.72) for s in (1, -1)]
    warm = glow_spots([(p + UP * 0.1, 0.8) for p in tl] + [(V(0, -1.0, 0.5), 0.9)], "#ff8a30", 0.6)
    W.post = [dirt(0.5, 0.3), vary(0.08, 0.7), warm]
    st, wd, gd, ir = kit_up(W, pal, DARKOAK, 0.62)
    walls = wallpaint(pal, 0.16, 0.3, 3)
    W.groups["walls"] = [[], walls, dict(tag="walls")]
    F = Wall((0, FY, 0))
    n = 8
    W.group("walls", F.holed(-HW, HW, -0.2, TOP, OW, OH, RISE, n, base=0.0))
    W.group("walls", bx(-HW, HW, FY - D, FY, -0.2, TOP, "lr"))
    W.group("walls", bx(-HW, HW, FY - D, FY, 0, TOP, "t"))
    W.solids += [solid_box(-HW, -OW / 2, FY - D, FY, -1, TOP), solid_box(OW / 2, HW, FY - D, FY, -1, TOP)]
    W.put(F.put(arch_ring(OW, OH, 0.15, 0.06, n, RISE, z0=-0.1)), ringpaint(pal, 0.2, 0.15), tag="ring")
    boss(st, F.at(0, OH + 0.08, 0), F.M, 0.18, 0.24, 0.1, tone=0.1)
    # cornice and merlons
    W.group("walls", bx(-HW - 0.05, HW + 0.05, FY - 0.3, FY + 0.08, TOP - 0.04, TOP + 0.1, "flrtd"))
    battlements(st, (-HW - 0.02, FY - 0.04), (HW + 0.02, FY - 0.04), TOP + 0.1, 6, h=0.2, d=0.17, bev=0.0, fill=0.6)
    for s in (1, -1):
        # battered pier at each corner
        prof = [(0.0, -0.2), (0.26, -0.2), (0.1, TOP - 0.06), (0.0, TOP - 0.04)]
        M = np.stack([V(0, 1, 0), UP, V(1, 0, 0)], 1)
        W.group("walls", prism(prof, 0.28, 0.0, back=True, skip=(0, 3), z0=-0.14).xf(M, (s * (HW - 0.12), FY - 0.01, 0)))
        M2 = np.stack([V(s, 0, 0), UP, V(0, -s, 0)], 1)
        W.group("walls", prism([(0, -0.2), (0.24, -0.2), (0.06, 1.15), (0, 1.25)], 0.32, 0.0, back=True, skip=(0, 3), z0=-0.16).xf(M2, (s * (HW - 0.01), FY - 0.22, 0)))
        torch(W, Wall((s * 0.8, FY + 0.16, 0.62), (0, 1, 0)), 1.1, 0.2)

    # tunnel
    deep = lambda u: sstep(0.05, 0.75, u)
    C = courses(0.18, 0.32, 8)
    bore(W, FY, -1.8, OW, OH, n, 2, lambda t: over(warm(t, blocks(C, t.y, t.u, t.p, pal) * 0.8), VOID, 0.45 + 0.55 * deep(t.v)), rise=RISE, shrink=0.92,
         floor=lambda t: over(warm(t, paving(t, pal, 4, 0.9)), VOID, 0.15 + 0.85 * deep(t.v)), texel=0.7)
    # timber sets shoring the way
    tim = W.kind("set", woodpaint(("#2e1c10", "#4e321c", "#6e4a2a", "#8c643c", "#a67e52"), 0.6), snow=0, keep=True, post=False, ao=0.5, tag="set")
    tim.post += [warm, toward(lambda t: 0.92 * sstep(0.3, 1.3, -t.y))]
    for k, y in enumerate((FY - 0.14, FY - 0.62, FY - 1.1)):
        for s in (1, -1):
            bar(tim, (s * 0.52, y, -0.05), (s * 0.45, y, 1.06), 0.13, 0.13, side=(0, 1, 0))
            if k < 2:
                bar(tim, (s * 0.47, y, 0.76), (s * 0.25, y, 1.06), 0.08, 0.08, side=(0, 1, 0))
        bar(tim, (-0.56, y, 1.1), (0.56, y, 1.1), 0.14, 0.15, side=(0, 1, 0))
    # a short run of rails for the ore carts
    for s in (1, -1):
        ir.add(bx(s * 0.22 - 0.02, s * 0.22 + 0.02, -1.5, 0.12, 0.0, 0.05, "lrt"), None, (0, 0, 0), world=True)
    ir.opts.update(keep=True)
    ir.post.append(toward(lambda t: 0.9 * sstep(0.3, 1.3, -t.y)))
    for i in range(3):
        y = 0.04 - i * 0.36
        W.group("tie", bx(-0.34, 0.34, y - 0.05, y + 0.05, 0.0, 0.03, "tf"), lambda t: over(ramp3(DARKOAK, 0.55 + 0.2 * mottle(t.p, 8)), VOID, 0.9 * sstep(0.3, 1.3, -t.y)),
                post=(), snow=0.3, keep=True, ao=0.4, texel=0.7, tag="tie")

    # columns of basalt behind, deep enough to bed into a cliff
    S = Crags(7)
    cols = [  # x, y, r, h
        (0.96, -0.86, 0.27, 1.3), (-0.96, -0.9, 0.27, 1.5),
        (0.52, -0.84, 0.33, 1.86), (-0.52, -0.86, 0.33, 1.96), (0.0, -0.88, 0.33, 2.04),
        (0.94, -1.36, 0.3, 1.7), (-0.94, -1.4, 0.3, 1.42),
        (0.86, -1.88, 0.32, 1.5), (-0.86, -1.92, 0.32, 1.74),
        (0.4, -2.22, 0.38, 1.8), (-0.36, -2.24, 0.38, 1.92),
        (0.15, -1.55, 0.4, 2.12), (-0.48, -1.72, 0.25, 2.0),
    ]
    for x, y, r, h in cols:
        z0 = 1.3 if abs(x) < 0.7 and y > -2.0 else -0.25
        S.column((x, y), r, h, 6, z0=z0, taper=0.84, mid=0.55 if z0 < 0 else 0, bev=0.06, tilt=0.25, flare=1.06)
    S.emit(W, BASALT, 0.5, moss=-0.22, mosspal=AUTUMN, mtone=0.42, strata=0.8, seed=4, texel=0.75, post=[vary(0.06)])
    # the heart of the outcrop under a cap of turf
    W.put(frustum(0.96, 0.86, -0.2, 1.76, (0, -1.5), "lrb", 0.85, 0.75), rockpaint(BASALT, 0.34), texel=0.3, tag="heart")
    W.solids.append(solid_box(-0.84, 0.84, -2.22, -0.78, -1, 1.74))
    rng = np.random.default_rng(3)
    out = []
    for a in np.linspace(0, TAU, 13)[:-1]:
        ca, sa = math.cos(a), math.sin(a)
        k = rng.uniform(0.94, 1.06)
        out.append((np.sign(ca) * abs(ca) ** 0.6 * 0.96 * k, -1.52 + np.sign(sa) * abs(sa) ** 0.6 * 0.86 * k))
    W.put(cushion(out, 1.74, 0.1, 0.06, 0.14, 5, 0.14), cushionpaint(AUTUMN, 0.42, 3), post=(), texel=0.7, tag="turf")
    return W.done()


def forge():
    W = Work("forge", tex=440, reach=0.4, budget=900, cell=0.05, cull=True)
    pal = SLATE
    rng = np.random.default_rng(8)
    MW, MH = 0.78, 0.78
    FZ, FY = 0.2, 0.42
    mouth = V(0, FY, FZ + 0.3)
    warm = glow_spots([(mouth + V(0, 0.15, 0), 1.0), (mouth - V(0, 0.1, 0.1), 0.7)], "#ff7a20", 0.9)
    soot = toward(lambda t: 0.55 * sstep(0.9, 1.5, t.z) * (1 - sstep(0.2, 0.6, np.abs(t.x) + mottle(t.p, 3) * 0.1)) * (t.y > 0.0), "#1e1a1c")
    W.post = [dirt(0.4, 0.25), vary(0.08, 0.8), soot, warm]
    st, wd, gd, ir = kit_up(W, pal, DARKOAK, 0.55)

    # round stepped hearth
    C0 = (0, -0.05)
    hp = roundpaint(C0, 0.95, pal, 0.12, 0.34, 2, z0=-0.02)

    def flags(t):
        r = np.hypot(t.x - C0[0], t.y - C0[1]); a = np.arctan2(t.x - C0[0], t.y - C0[1])
        row = np.floor(r / 0.25); n = 6 + 6 * row
        u = a / TAU * n + row * 0.5; i = np.floor(u); bw = TAU * (row + 0.5) * 0.25 / n
        c = block_shade((u - i - 0.5) * bw, r - (row + 0.5) * 0.25, bw, np.full_like(r, 0.25), hsh(i, row), hsh(row, i + 3), t.p, pal, relief=0.5, cracks=0.05)
        return np.where((t.n[:, 2] > 0.7)[:, None], c * 1.05, hp(t))
    W.put(turn([(1.0, -0.15), (1.0, 0.1), (0.9, 0.1), (0.9, FZ), (0.0, FZ)], 12, (*C0, 0), a0=-90, arc=180), flags, tag="hearthfloor")
    W.put(turn([(0.9, -0.15), (0.9, FZ), (0.0, FZ)], 8, (*C0, 0), a0=90, arc=180), flags, texel=0.6, tag="backfloor")
    for s in (1, -1):
        W.group("stepend", quad((s * 0.9, C0[1], -0.15), (s * 1.0, C0[1], -0.15), (s * 1.0, C0[1], 0.1), (s * 0.9, C0[1], 0.1), (0, -1, 0)), pal["dark"], texel=0.5)

    # the oven: a barrel vault running back into a half dome
    R, VZ = 0.72, 0.62
    C = courses(0.2, 0.34, 5)

    def shell(t):
        # courses follow the vault
        back = t.y < -0.2
        u = np.where(back, np.arctan2(t.x, -(t.y + 0.2)) * R + 3, t.y + np.sign(t.x) * 2)
        rad_ = np.hypot(t.x, np.minimum(t.y + 0.2, 0))
        ang2 = np.where(t.z >= VZ, np.arctan2(rad_, t.z - VZ), math.pi / 2 + (VZ - t.z) / R)
        along = (math.pi / 2 + 0.8 - ang2) * R
        return blocks(C, u, along, t.p, pal, gap=0.012, bev=0.04, var=0.9, round_=0.25)
    prof = [(R, FZ - 0.02), (R, VZ)] + [(R * math.cos(a), VZ + R * math.sin(a)) for a in np.linspace(0, math.pi / 2, 6)[1:]]
    # half dome behind y = -0.2
    W.group("shell", turn(prof, 8, (0, -0.2, 0), a0=90, arc=180, hard=50), shell, tag="shell")
    full = [(x, z) for x, z in prof] + [(-x, z) for x, z in prof[-2::-1]]
    rings = [[(x, y, z) for x, z in full] for y in (FY, -0.2)]
    W.group("shell", loft(rings, False, True, centre=(0, 0.1, 0.5)))
    # front face
    F = Wall((0, FY, FZ))
    G = Geo()
    outer = [(x, z - FZ) for x, z in full]
    inner = [tuple(p) for p in arch_line(MW, MH, 8)]
    # zip the two outlines together
    def resample(P, k):
        P = np.asarray(P); acc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
        u = np.linspace(0, acc[-1], k)
        return np.column_stack([np.interp(u, acc, P[:, 0]), np.interp(u, acc, P[:, 1])])
    outer[0] = (R, 0.0); outer[-1] = (-R, 0.0)
    o2, i2 = resample(outer, 13), resample(inner, 13)
    for i in range(12):
        G.face([(*o2[i], 0), (*o2[i + 1], 0), (*i2[i + 1], 0), (*i2[i], 0)], (0, 0, 1))
    W.put(F.put(G.mesh()), wallpaint(pal, 0.18, 0.3, 6), tag="face")
    voussoirs(st, F.at(0, 0, -0.01), F.M, MW, MH, thick=0.17, depth=0.1, n=9, bev=0.025, jambs=2, gap=0.014, cheap=True)
    hearth(W, F, MW, MH, 0.5, 8, seed=3, bed=0.0)
    W.put(bx(-MW / 2, MW / 2, FY - 0.5, FY, 0, FZ + 0.01, "t"), lambda t: embers(t.p, 14, 2, 0.35), post=(), glow=0.8, ao=0, snow=0, keep=True, texel=0.6, tag="bed")
    # crucible
    cp = V(0, FY - 0.2, FZ)
    ir.add(turn([(0.2, 0.0), (0.29, 0.12), (0.3, 0.17), (0.26, 0.17)], 8, a0=-110, arc=220), None, cp)
    ir.opts.update(keep=True)
    W.put(turn([(0.27, 0.15), (0.14, 0.18), (0, 0.19)], 8, cp, hard=80), lambda t: ramp3(FIRE, 0.92 - 1.5 * np.hypot(t.x - cp[0], t.y - cp[1]) + 0.12 * mottle(t.p, 8)),
          post=(), glow=1.0, ao=0, snow=0, keep=True, tag="melt")
    W.mark("forge", (0, FY - 0.05, FZ + 0.38))
    # a heavy rib over the vault
    rib_o = [(x * 1.1, VZ + (z - VZ) * 1.1 if z > VZ else z) for x, z in full]
    rib_i = [(x * 0.97, VZ + (z - VZ) * 0.97 if z > VZ else z) for x, z in full]
    y0, y1 = -0.12, -0.36
    G = Geo()
    acc = 0
    for i in range(len(full) - 1):
        (ax, az), (bx_, bz) = rib_o[i], rib_o[i + 1]
        (cx, cz_), (dx, dz) = rib_i[i], rib_i[i + 1]
        ln = math.hypot(bx_ - ax, bz - az)
        o = V((ax + bx_) / 2, 0, max((az + bz) / 2 - VZ, 0))
        G.face([(ax, y0, az), (bx_, y0, bz), (bx_, y1, bz), (ax, y1, az)], o, None, [(acc, 0), (acc + ln, 0), (acc + ln, 1), (acc, 1)])
        G.face([(ax, y0, az), (bx_, y0, bz), (dx, y0, dz), (cx, y0, cz_)], (0, 1, 0), None, [(acc, 0), (acc + ln, 0), (acc + ln, 1), (acc, 1)])
        G.face([(ax, y1, az), (bx_, y1, bz), (dx, y1, dz), (cx, y1, cz_)], (0, -1, 0), None, [(acc, 0), (acc + ln, 0), (acc + ln, 1), (acc, 1)])
        acc += ln
    W.put(G.mesh(), ringpaint(pal, 0.26, 0.24, 1.08, gap=0.014, bev=0.04), tag="rib")
    # chimney
    cc = (0, -0.62)
    ch = roundpaint(cc, 0.24, pal, 0.18, 0.3, 9)
    W.put(turn([(0.36, 0.6), (0.3, 1.4), (0.25, 1.5), (0.21, 2.3), (0.27, 2.36), (0.27, 2.52), (0.24, 2.58), (0.15, 2.58), (0.15, 2.4)], 8, (*cc, 0), a0=22.5),
          ch, [W.post[1], toward(lambda t: 0.6 * sstep(2.0, 2.6, t.z), "#1c181a")], tag="chimney")
    dark(W, turn([(0.16, 2.42), (0, 2.42)], 8, (*cc, 0), a0=22.5))
    ir.add(turn([(0.262, 1.62), (0.255, 1.7)], 8, a0=22.5), None, (*cc, 0))
    W.mark("smoke", (cc[0], cc[1], 2.6))
    # sloping buttresses at the flanks, each with a glowing vent
    for s in (1, -1):
        M2 = np.stack([V(s, 0, 0), UP, V(0, -s, 0)], 1)
        W.group("butt", prism([(0, FZ - 0.02), (0.24, FZ - 0.02), (0.2, 0.62), (0.02, 0.9), (0, 0.9)], 0.4, 0.0, back=True, skip=(0, 4), z0=-0.2).xf(M2, (s * 0.66, 0.12, 0)),
                wallpaint(pal, 0.15, 0.26, 8, k=1.04), tag="butt")
        W.group("vent", Wall((s * 0.885, 0.12, 0.4), (s, 0, 0.1)).rect(-0.07, 0.07, -0.04, 0.04, 0.012), lambda t: ramp3(FIRE, 0.6 + 0.2 * mottle(t.p, 10)),
                post=(), glow=0.9, ao=0, snow=0, keep=True, tag="vent")
    # a heap of ore
    S = Crags(8)
    for (x, y, z, r) in ((-0.98, 0.55, 0.06, 0.17), (-0.84, 0.78, 0.04, 0.12), (-1.1, 0.78, 0.03, 0.1), (-0.97, 0.66, 0.2, 0.11)):
        S.lump((x, y, z), (r, r, r * 0.9), 5, rotm(rng.uniform(-15, 15), 0, rng.uniform(0, 90)), rows=1, soft=0.1, edge=1.5, rough=0.25)
    S.emit(W, ("#16141a", "#26242c", "#3a3842", "#524e5a", "#6e6874"), 0.5, facet=0.3, texel=0.7, f=2, tag="ore")
    return W.done()


def furnace():
    W = Work("furnace", tex=280, reach=0.3, budget=400)
    pal = RIDGE
    MW, MH, FZ = 0.42, 0.46, 0.1
    H, B0, B1 = 0.92, 0.52, 0.46
    mouth = V(0, 0.5, FZ + 0.2)
    warm = glow_spots([(mouth + V(0, 0.12, 0), 0.7), (V(0.55, 0, 0.4), 0.4), (V(-0.55, 0, 0.4), 0.4)], "#ff7a20", 0.8)
    W.post = [dirt(0.3, 0.25), vary(0.07), warm]
    st, wd, gd, ir = kit_up(W, pal)
    walls = wallpaint(pal, 0.14, 0.26, 4)
    lean = (B0 - B1) / H
    F = Wall((0, B0 - lean * FZ, FZ), (0, 1, lean))
    # front with the mouth, sheared to lean back
    m = arch_wall_lite(-B0, B0, 0, H, MW, MH + FZ, None, 6)
    m = m + panel((-B0, -0.15, 0), (2 * B0, 0, 0), (0, 0.15, 0))
    v = m.v.copy()
    k = (B0 - lean * np.maximum(v[:, 1], 0)) / B0
    sx = np.where(np.abs(v[:, 0]) > MW / 2 + 1e-3, v[:, 0] * k, v[:, 0])
    m.v = np.column_stack([-sx, B0 - lean * np.maximum(v[:, 1], 0), v[:, 1]])
    m.n = np.tile(norm(V(0, 1, lean)), (len(v), 1))
    W.group("walls", m, walls, tag="walls")
    W.group("walls", frustum(B0, B1, -0.15, H, faces="blr"))
    W.group("walls", bx(-B1 - 0.04, B1 + 0.04, -B1 - 0.04, B1 + 0.04, H - 0.02, H + 0.1, "fblrtd"))
    W.group("walls", bx(-B1 - 0.02, B1 + 0.02, -B1 - 0.02, B1 + 0.02, H - 0.1, H - 0.02, "fblrd"))
    W.put(F.put(arch_ring(MW, MH, 0.1, 0.05, 6, z0=-0.02)), ringpaint(pal, 0.14, 0.1), tag="ring")
    hearth(W, Wall((0, B0 - 0.01, FZ)), MW, MH, 0.25, 6, seed=5, bed=0.07)
    W.group("walls", bx(-MW / 2, MW / 2, B0 - 0.3, B0 - lean * FZ, -0.15, FZ, "ft"))
    blk(st, (0, B0 + 0.03, 0.0), (0.62, 0.2, 0.2), bev=0.02, tone=0.04)
    W.mark("forge", (0, B0, FZ + 0.22))
    # vents on the flanks
    for s in (1, -1):
        S = Wall((s * (B0 - lean * 0.42), 0, 0.42), (s, 0, lean))
        W.group("vent", S.rect(-0.14, 0.14, -0.04, 0.04, 0.012), lambda t: ramp3(FIRE, 0.55 + 0.3 * mottle(t.p, 10)), post=(), glow=0.9, ao=0, snow=0, tag="vent")
        boss(st, S.at(0, 0.08, 0), S.M, 0.38, 0.08, 0.04, tone=0.05)
        boss(st, S.at(0, -0.08, 0), S.M, 0.38, 0.08, 0.04, tone=0.05)
    # corner piers
    for sx in (1, -1):
        for sy in (1, -1):
            W.group("walls", frustum(0.11, 0.08, -0.15, H - 0.02, (sx * (B0 - 0.06), sy * (B0 - 0.06)), "fblr"))
    boss(st, F.at(0, MH + 0.06, 0), F.M, 0.1, 0.14, 0.08, tone=0.1)
    for x, z in ((-0.3, 0.72), (0.28, 0.3)):
        boss(st, F.at(x, z, 0), F.M, 0.16, 0.1, 0.03, tone=0.06, jit=0.008)
    B = Wall((0, -B0 + lean * 0.5, 0.5), (0, -1, lean))
    for x, z in ((-0.15, 0.1), (0.18, -0.2)):
        boss(st, B.at(x, z, 0), B.M, 0.18, 0.1, 0.03, tone=0.06, jit=0.008)
    # a hipped cap drawing in to a tall flue
    z0 = H + 0.1
    CC = courses(0.1, 0.2, 7)
    ch = lambda t: blocks(CC, np.where(np.abs(t.n[:, 0]) > np.abs(t.n[:, 1]), t.y + 1.3, t.x + np.where(t.n[:, 1] < 0, 2.1, 0)),
                          t.z - 0.6 * np.maximum(np.abs(t.x), np.abs(t.y)), t.p, pal, gap=0.007, bev=0.02)
    cm = join([frustum(B1 - 0.02, 0.24, z0, z0 + 0.14, faces="fblr"), frustum(0.24, 0.16, z0 + 0.14, z0 + 0.3, faces="fblr"),
               frustum(0.16, 0.11, z0 + 0.3, 1.7, faces="fblr"), bx(-0.14, 0.14, -0.14, 0.14, 1.68, 1.8, "fblrd")])
    W.put(cm, ch, [vary(0.07), toward(lambda t: 0.55 * sstep(1.4, 1.8, t.z), "#1c181a")], tag="chimney")
    G = Geo(); I = Geo()
    sq = lambda r, z: [V(sx * r, sy * r, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    o, i, j = sq(0.14, 1.8), sq(0.085, 1.8), sq(0.085, 1.7)
    for k in range(4):
        l = (k + 1) % 4
        G.face([o[k], o[l], i[l], i[k]], UP)
        I.face([i[k], i[l], j[l], j[k]], -(i[k] + i[l]) * [1, 1, 0])
    I.face(j, UP)
    W.put(G.mesh(), "#4a4444", post=(), tag="rim")
    dark(W, I.mesh())
    W.mark("smoke", (0, 0, 1.82))
    return W.done()


ORCWOOD = ("#20160f", "#3a2a1c", "#54402c", "#6e563c", "#8a6e50")
HEWNP = ("#4a3220", "#6a4a30", "#886646", "#a07e5a", "#b4926e")
HIDE = ("#2c1e14", "#46321f", "#604830", "#7a5e40", "#927652")
TATTER = ("#2c0e0e", "#4a1816", "#66221c", "#803026", "#964434")


class Stakes:
    """Sharpened logs gathered for one painter. Lashings are painted on."""

    def __init__(self, seed=0):
        self.rng = np.random.default_rng(seed)
        self.G = Geo()
        self.info = []   # radius, random, tone, lash 1, lash 2, shaft length

    def add(self, a, b, r, tip=0.25, seg=6, face=None, lash=(-9, -9), tone=0.0, jag=0.25):
        """A stake from a to its point b. With `face` only the half turned
        that way is built. lash: distances along it of rope bindings."""
        rng = self.rng
        a, b = V(a), V(b)
        L = np.linalg.norm(b - a); ax = (b - a) / L
        X = norm(np.cross(ax, (0.3, 0.5, 0.8))) if face is None else norm(V(face) - ax * (V(face) @ ax))
        Y = np.cross(ax, X)
        k = len(self.info)
        zs = L - tip
        self.info.append((r, rng.random(), tone, lash[0], lash[1], zs))
        if face is None:
            A = rng.uniform(0, TAU) + np.arange(seg + 1) * TAU / seg
        else:
            A = np.linspace(-math.pi * 0.62, math.pi * 0.62, seg + 1)
        D = np.outer(np.cos(A), X) + np.outer(np.sin(A), Y)
        zt = zs + np.where(np.arange(seg + 1) % 2, -1.0, 0.3) * jag * tip * rng.uniform(0.6, 1.3, seg + 1)
        if face is None:
            zt[-1] = zt[0]
        lo = a + D * r * 1.05
        hi = a + D * r * 0.97 + np.outer(zt, ax)
        o = k * 4 + 1
        for j in range(seg):
            u0, u1 = o + j / seg, o + (j + 1) / seg
            self.G.poly([lo[j], lo[j + 1], hi[j + 1], hi[j]], [D[j], D[j + 1], D[j + 1], D[j]], [(u0, 0), (u1, 0), (u1, zt[j + 1]), (u0, zt[j])])
        apex = b + X * rng.uniform(-0.15, 0.15) * r
        # the point, marked by negative v
        for j in range(0, seg - 1, 2):
            p, q, s = hi[j], hi[j + 1], hi[j + 2]
            fn = norm(np.cross(s - p, apex - p))
            f = o + 0.25 * j
            self.G.poly([apex, p, q], fn, [(f + 0.2, -2), (f, -1.2), (f + 0.2, -1)])
            self.G.poly([q, s, apex], fn, [(f + 0.2, -1), (f + 0.4, -1.2), (f + 0.2, -2)])

    def emit(self, W, pal=ORCWOOD, tone=0.55, cut=HEWNP, ctone=0.5, post=None, **kw):
        I = np.array(self.info)

        def paint(t):
            k = np.clip((t.u // 4).astype(int), 0, len(I) - 1)
            u = t.u - k * 4 - 1
            r, rr, tn, l1, l2, zs = I[k].T
            c = np.zeros_like(t.p)
            s = t.v > -0.5
            if s.any():
                a = u[s] * TAU; g = 0.1
                P = np.column_stack([np.cos(a) * g + rr[s] * 13, np.sin(a) * g, t.v[s] + rr[s] * 5])
                w = fbm(P * [1, 1, 0.3], 10, 2, 3) - 0.5
                off, d, gap, cid = voro((P + w[:, None] * 0.04) * [1, 1, 0.16], 11, 4)
                v = tone + tn[s] + (rr[s] - 0.5) * 0.2 + (cid - 0.5) * 0.2 + 0.22 * (0.5 - d) - 0.3 * (1 - sstep(0.04, 0.3, gap)) + w * 0.5
                cc = ramp3(pal, v)
                dl = np.minimum(np.abs(t.v[s] - l1[s]), np.abs(t.v[s] - l2[s]))
                cc = dim(cc, 0.4 * (1 - sstep(0.04, 0.1, dl)))
                tw = np.sin((u[s] * 14 + t.v[s] * 40) * TAU) * 0.5 + 0.5
                cc = over(cc, ramp3(ROPE, 0.2 + 0.4 * tw + 0.2 * (1 - dl / 0.045)), 1 - sstep(0.035, 0.048, dl))
                c[s] = dim(cc, 0.35 * (1 - sstep(0.0, 0.35, t.z[s])))
            s = ~s
            if s.any():
                f = np.floor(u[s] / 0.5 + 1e-3); x = (u[s] - f * 0.5) / 0.2 - 1
                up = -t.v[s] - 1
                q = hsh(f, rr[s] * 91)
                g = (n2(x * 3 + q * 20, up * 2, 1, 3) - 0.5)
                v = ctone + (q - 0.5) * 0.22 + (rr[s] - 0.5) * 0.15 + g * 0.3 + 0.18 * up - 0.2 * (1 - sstep(0, 0.3, up))
                c[s] = ramp3(cut, v)
            return c
        kw.setdefault("tag", "stakes")
        return W.put(self.G.mesh(), paint, post=post, **kw)


class Rags:
    """Torn cloth hanging in strips and swags, stirring in the wind."""

    def __init__(self, seed=0):
        self.rng = np.random.default_rng(seed)
        self.G = Geo()
        self.sw = {}
        self.o = 0.0

    def _f(self, P, U, S, d):
        self.G.face(P, d, None, [(self.o + u, v) for u, v in U])
        for p, s in zip(P, S):
            self.sw[tuple(np.round(p, 4))] = s

    def hang(self, a, b, d, drop, n=5, sag=0.0, sway=0.35, out=0.05, belly=0.0, tear=0.6, ends=1.0):
        """Cloth slung from a to b, hanging `drop` with torn points."""
        rng = self.rng
        a, b, d = V(a), V(b), norm(V(d))
        L = np.linalg.norm(b - a)
        top = lambda u: lerp(a, b, u) - UP * sag * 4 * u * (1 - u) + d * belly * math.sin(u * math.pi)
        k = lambda u: drop * (ends + (1 - ends) * math.sin(u * math.pi))
        at = lambda u, v: top(u) - UP * v + d * (out * v / max(drop, 1e-3) + 0.015 * math.sin(u * 13 + self.o))
        sw = lambda v: sway * min(1.0, v / max(drop, 1e-3))
        mid = [k(i / n) * rng.uniform(0.4, 0.6) for i in range(n + 1)]
        for i in range(n):
            u0, u1 = i / n, (i + 1) / n
            um = (u0 + u1) / 2 + rng.uniform(-0.2, 0.2) / n
            m0, m1 = mid[i], mid[i + 1]
            tip = k(um) * rng.uniform(1 - tear * 0.5, 1 + tear * 0.3)
            tip = max(tip, max(m0, m1) * 1.2)
            Q = [(u0, 0), (u1, 0), (u1, m1), (u0, m0)]
            self._f([at(*q) for q in Q], [(u * L, v) for u, v in Q], [sw(v) for _, v in Q], d)
            Q = [(u0, m0), (u1, m1), (um, tip)]
            self._f([at(*q) for q in Q], [(u * L, v) for u, v in Q], [sw(v) for _, v in Q], d)
        self.o += L + 1.0

    def emit(self, W, pal=TATTER, tone=0.55, **kw):
        def paint(t):
            fold = np.sin(t.u * 34 + n2(t.u * 5, t.v * 3, 1, 2) * 4)
            v = tone + 0.2 * fold - 0.35 * t.v + 0.12 * mottle(t.p, 6, 3) - 0.2 * (1 - sstep(0, 0.06, t.v))
            c = ramp3(pal, v)
            return over(c, "#24120e", sstep(0.58, 0.72, fbm(t.p, 10, 2, 7)) * 0.55)
        m = self.G.mesh()
        m.n = norm(vnormals(m.v, m.f) + UP * 0.3)
        sw = lambda v: np.array([self.sw.get(tuple(np.round(p, 4)), 0.0) for p in v])
        W.put(m, paint, post=(), texel=1.2, ao=0.5, cast=False, keep=True, snow=0.3, sway=sw, tag="rag", **kw)


def camp():
    W = Work("camp", tex=480, reach=0.4, budget=1200, cell=0.06)
    rng = np.random.default_rng(21)
    tp = V(0.98, 0.24, 0.92)
    warm = glow_spots([(tp + UP * 0.1, 0.9)], "#ff8a30", 0.6)
    W.post = [warm]
    S = Stakes(4)
    logs = W.kind("log", lambda t, L: logbark(L.a, L.b, L.r, 0.6, ORCWOOD, 0.6, 6), tag="log")
    wd = W.kind("wood", woodpaint(DARKOAK, 0.5), tag="wood")
    W.kind("iron", ironpaint(-0.05), texel=0.7, tag="iron")

    GY, LZ = -0.2, 1.34          # line of the front and height of the lintel
    OX = 0.54                    # half width of the way in

    def post(x, y, h, r=0.11, tip=0.3, lean=(0, 0), **kw):
        S.add((x, y, -0.15), (x + lean[0], y + lean[1], h), r, tip, **kw)

    # the front: tall stakes either side of the way, stepping down outward
    front = [(0.66, 2.2, 0.13), (0.88, 1.98, 0.115), (1.08, 1.74, 0.11), (1.26, 1.45, 0.105)]
    for s in (1, -1):
        for i, (x, h, r) in enumerate(front):
            y = GY - 0.025 * i * i + rng.uniform(-0.02, 0.02)
            post(s * x, y, h + rng.uniform(-0.08, 0.08), r, 0.36 - 0.02 * i, (s * 0.035 * i, rng.uniform(-0.04, 0.04)), lash=(0.6 + 0.06 * i, -9))
    # over the way
    for x, h in ((-0.4, 2.05), (-0.13, 2.4), (0.14, 2.25), (0.4, 2.12)):
        S.add((x, GY - 0.04, LZ - 0.05), (x * 1.1, GY - 0.06, h), 0.145, 0.38, seg=6)
    # shorter stakes before the wings
    for (x, y, h) in ((1.22, -0.08, 0.8), (-0.76, 0.04, 0.72), (-1.18, -0.1, 0.95)):
        post(x, y, h, 0.085, 0.24, (x * 0.06, 0.05), lash=(0.45, -9), tone=0.05, seg=4)

    # the stockade running round behind
    CY, RX, RY = -1.0, 1.18, 0.92
    n = 19
    on = lambda deg, k=1.0, z=0.0: V(math.sin(math.radians(deg)) * RX * k, CY + math.cos(math.radians(deg)) * RY * k, z)
    for i in range(n):
        deg = lerp(64, 296, i / (n - 1))
        p = on(deg); d = norm(p - V(0, CY, 0))
        h = 1.2 + 0.15 * math.sin(i * 1.3 + 1) + rng.uniform(-0.12, 0.12) + (0.2 if i % 5 == 2 else 0)
        post(p[0], p[1], h, 0.17, 0.3, (d[0] * 0.08, d[1] * 0.08), seg=4, face=d, lash=(0.75 + 0.1 * math.sin(i), -9))
    A = np.linspace(50, 310, 11)
    ring_ = lambda k, z: np.array([on(a, k, z) for a in A])
    W.put(loft([ring_(0.97, -0.1), ring_(1.0, 0.95)], False, True, centre=(0, CY, 0.5)),
          lambda t: dim(boards(np.arctan2(t.x, t.y - CY) * 1.1, t.z, t.p, 0.14, ORCWOOD, 0.4), 0.3), texel=0.4, tag="lining")

    # lintel
    lm = tube_([(-1.08, GY + 0.1, LZ - 0.04), (0, GY + 0.15, LZ + 0.02), (1.08, GY + 0.1, LZ - 0.03)], [0.085, 0.1, 0.085], 6, caps=(True, True))
    logs.add(lm, None, (0, 0, 0), world=True)

    # the way in
    bore(W, GY, -1.2, OX * 2 + 0.06, LZ, 4, 2, lambda t: over(boards(t.y, t.u, t.p, 0.16, ORCWOOD, 0.5), VOID, 0.5 + 0.5 * sstep(0, 0.6, t.v)), shrink=0.8, rise=0.08,
         floor=lambda t: over(earth(t.y, t.x, t.p, ROAD, 0.45), VOID, 0.35 + 0.65 * sstep(0, 0.5, t.v)))

    # a war tent of hides filling the stockade
    TC = V(0, CY - 0.05, 0)
    K = 12
    TH = 2.05
    ang = np.arange(K + 1) * TAU / K
    D = np.stack([np.sin(ang), np.cos(ang), np.zeros(K + 1)], 1)
    sag = np.where(np.arange(K + 1) % 2, 0.9, 1.0)[:, None]
    lv = [(1.16, 0.6), (0.84, 1.12), (0.45, 1.55), (0.0, TH - 0.08)]
    R = np.array([TC + D * [1.0, 0.82, 1] * r * (sag if 0 < i < 3 else 1) + UP * z for i, (r, z) in enumerate(lv)])
    # lift the front over the way in and tuck it behind the gate
    for i in range(2):
        for j in range(K + 1):
            if R[i, j, 1] > GY - 0.6 and abs(R[i, j, 0]) < 0.8:
                R[i, j, 2] = max(R[i, j, 2], LZ + 0.12 - 0.1 * (GY - R[i, j, 1]) + 0.1 * i)
                R[i, j, 1] = min(R[i, j, 1], GY - 0.1)
    U = [[(j / K * 6, i / 3) for j in range(K + 1)] for i in range(4)]
    tent = drop_degenerate(loft(R, False, False, uv=U, centre=TC + UP * 0.5))

    def hide(t):
        i = np.floor(t.u); x = t.u - i
        yy = t.v * 3 + hsh(i, 1.0) * 0.5
        j = np.floor(yy); y = yy - j
        r = hsh(i, j, 3.0)
        v = 0.5 + (r - 0.5) * 0.3 + 0.12 * mottle(t.p, 3, 2) + 0.1 * (1 - y) - 0.05
        c = ramp3(HIDE, v)
        c = over(c, ramp3(TATTER, v), ((i % 4 == 1) | (hsh(i, j, 7.0) > 0.85)) * 0.85)
        e = np.minimum(np.minimum(x, 1 - x) * 0.5, np.minimum(y, 1 - y) * 0.5)
        c = over(c, "#1e140e", (1 - sstep(0.008, 0.025, e)) * 0.8)
        st_ = (np.abs(e - 0.045) < 0.015) & (((t.u + t.v * 3) * 7) % 1 < 0.5)
        return over(c, "#a08a68", st_ * 0.5)
    W.put(tent, hide, tag="tent", texel=0.9)
    for k in range(3):
        a = k * TAU / 3 + 0.4; d = V(math.cos(a), math.sin(a), 0)
        S.add(TC + d * 0.2 + UP * (TH - 0.5), TC - d * 0.25 + UP * (TH + 0.25), 0.05, 0.18, seg=4)
    # spikes jutting from the stockade
    for deg in (120, 180, 245):
        p = on(deg, 1.0, 0.5); d = norm((p - V(0, CY, 0)) * [1, 1, 0])
        S.add(p - d * 0.1, p + d * 0.3 + UP * 0.35, 0.06, 0.2, seg=4)
    S.emit(W)

    # skulls and rags
    C = Rags(8)
    skull(W, (0, GY + 0.32, LZ + 0.16), (0, 1, 0.12), 0.21, horns=1.05, tilt=-8)
    C.hang((-0.56, GY + 0.25, LZ), (0.56, GY + 0.25, LZ), (0, 1, 0), 0.36, 6, sag=0.06, ends=0.55, sway=0.3)
    for s in (1, -1):
        d = norm(V(s * 0.3, 1, 0))
        sp = V(s * 1.0, GY + 0.16, 1.4)
        skull(W, sp, d + UP * 0.1, 0.16, horns=1.0, tilt=-8, seg=6, lite=True)
        X = np.cross(UP, d)
        q = sp - d * 0.08 - UP * 0.02
        C.hang(q - X * 0.27, q + X * 0.27, d, 0.95, 5, sag=0.06, ends=0.7, out=0.12, sway=0.25)
        C.hang((s * 0.15, GY + 0.28, LZ + 0.1), sp + V(-s * 0.1, -0.04, 0.05), (s * 0.2, 1, 0), 0.24, 4, sag=0.12, ends=0.4, belly=0.04, sway=0.2)
    # rags on the back of the stockade
    for deg in (132, 232):
        p = on(deg, 1.0, 1.0); d = norm((p - V(0, CY, 0)) * [1, 1, 0]); X = np.cross(UP, d)
        p = p + d * 0.22
        C.hang(p - X * 0.28, p + X * 0.28, d, 0.65, 4, sag=0.06, ends=0.7, sway=0.2)
    C.emit(W)

    # torch
    stick(wd, (tp[0], tp[1], -0.1), tp - UP * 0.1, 0.05, 0.04, 5)
    brazier(W, tp, 1.3, 6)
    R_ = Crags(3)
    for (x, y, r) in ((-1.0, 0.16, 0.14), (-1.26, 0.1, 0.1)):
        R_.lump((x, y, r * 0.3), (r, r * 0.85, r * 0.8), 5, rows=1)
    R_.emit(W, tone=0.5, texel=0.7)
    return W.done()


# ================================================================ fixtures
def topdown(R):
    """Planar mapping from above; skirts below ground are pushed outward."""
    def f(P):
        r = np.hypot(P[:, 0], P[:, 1])
        k = (r + np.maximum(-P[:, 2], 0) * 0.8) / np.maximum(r, 1e-6)
        return 0.5 + P[:, :2] * k[:, None] / (2 * R)
    return f


def pad(prof, seg, rng=None, rough=0.0):
    A = np.arange(seg) * TAU / seg
    j = 1 + (rng.uniform(-rough, rough, seg) if rng is not None else np.zeros(seg))
    R = [np.stack([np.cos(A) * r * j, np.sin(A) * r * j, np.full(seg, z)], 1) for r, z in prof]
    return drop_degenerate(loft(R, True, True))


def cobble_(G, c, e, d, l, w, h, z0=-0.01, tag=0.0, top=0.6):
    """A low cobble: a hexagonal foot drawn up to a four sided crown, 12 triangles."""
    ang = np.arange(6) * TAU / 6
    off = [e * math.cos(q) * l + d * math.sin(q) * w * 1.12 for q in ang]
    foot = [c + o + UP * z0 for o in off]
    co = [e * sx * l * top + d * sy * w * top for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    cr = [c + o + UP * h for o in co]
    nf = [norm(norm(o) + UP * 1.0) for o in off]
    nc = [norm(norm(o) * 0.5 + UP) for o in co]
    U = (tag, 0)
    F = lambda i: (foot[i], nf[i]); K = lambda i: (cr[i], nc[i])
    for q in ((F(0), F(1), K(0)), (F(1), F(2), K(1), K(0)), (F(2), F(3), K(1)), (F(3), F(4), K(2)), (F(4), F(5), K(3), K(2)), (F(5), F(0), K(3)),
              (F(0), K(0), K(3)), (F(3), K(2), K(1))):
        P = [p for p, _ in q]
        G.face(P, np.mean(P, 0) - c + UP * 0.03, [n for _, n in q], U)
    G.face(cr, UP, nc, U)


PEBBLE = dict(base="#9a8a74", warm="#a69074", cool="#8e867c", dark="#54463a", light="#c4b49a", mortar="#54463a")
PLOTSOIL = ("#5c4024", "#785632", "#906a40", "#a07a4c", "#ae8a5a")


def plot():
    """An empty building plot: packed earth in a ring of stones."""
    R = 0.62
    W = Work("plot", tex=256, reach=0.1, budget=200, planar=topdown(R + 0.07), grad=(1, 1), cell=0.015, rays=12, snow=0.3)
    rng = np.random.default_rng(3)
    n = 14
    S = Geo()
    cs = []
    for i in range(n):
        a = TAU * (i + rng.uniform(-0.04, 0.04)) / n
        d, e = V(math.cos(a), math.sin(a), 0), V(-math.sin(a), math.cos(a), 0)
        w = rng.uniform(0.068, 0.074)
        c = d * (R - 0.072 + rng.uniform(-0.004, 0.004))
        l, h = rng.uniform(0.12, 0.128), rng.uniform(0.05, 0.06)
        cobble_(S, c, e, d, l, w, h, -0.005, i, 0.62)
        cs.append((c, e, d, l, w))
    C_, E_, D_ = (np.array([q[k] for q in cs]) for k in range(3))
    L_, W_ = (np.array([q[k] for q in cs]) for k in (3, 4))

    def near(t):
        a = (np.arctan2(t.y, t.x) % TAU) / TAU * n
        return np.round(a).astype(int) % n

    def cob(t):
        i = np.clip(np.round(t.u).astype(int), 0, n - 1)
        q = t.p - C_[i]
        x, y = (q * E_[i]).sum(1) / L_[i], (q * D_[i]).sum(1) / W_[i]
        rr = (np.abs(x) ** 2.5 + np.abs(y) ** 2.5) ** 0.4
        c = tint(PEBBLE, hsh(i, 1.0), hsh(i, 2.0), 0.9) * (1 + 0.1 * mottle(t.p, 8, 2))[:, None]
        c = over(c, PEBBLE["light"], 0.35 * (1 - sstep(0.1, 0.7, rr)))
        c = over(c, PEBBLE["dark"], crack(x * 0.1, y * 0.1, hsh(i, 5.0), 0.2, 0.15, 0.2, 0.005) * 0.4)
        return over(c, PEBBLE["dark"], 0.5 * sstep(0.7, 1.1, rr))
    W.put(S.mesh(), cob, post=(), ao=0.4, snow=0.7, tag="cobbles", over=1)

    def soil(t):
        r = np.hypot(t.x, t.y)
        c = earth(t.x * 0.8 + t.y * 0.6, t.y * 0.8 - t.x * 0.6, t.p, PLOTSOIL, 0.6, 0.7, 4)
        c = c * (1.05 - 0.1 * sstep(0.1, 0.45, r))[:, None]
        c = over(c, PLOTSOIL[1], 0.3 * sstep(0.55, 0.7, fbm(t.p, 6, 2, 9)))
        i = near(t)
        q = t.p - C_[i]
        rr = np.hypot((q * E_[i]).sum(1) / L_[i], (q * D_[i]).sum(1) / W_[i])
        c = dim(c, 0.4 * (1 - sstep(0.9, 1.6, rr)) + 0.12 * sstep(0.38, 0.48, r))
        return dim(c, 0.5 * sstep(0.5, 0.57, r))
    W.put(pad([(R, -0.06), (R - 0.03, 0.012), (0.0, 0.03)], 10), soil, post=(), ao=0.6, tag="soil")
    return W.done()


def footing():
    """The stone foundation under a built tower."""
    R = 0.78
    W = Work("footing", tex=256, reach=0.12, budget=200, planar=topdown(R + 0.1), grad=(1, 1), cell=0.02, rays=12, snow=0.35)
    pal = dict(base="#94846e", warm="#9e8a70", cool="#8a8076", dark="#50443a", light="#bcaa90", mortar="#54483a")
    rng = np.random.default_rng(5)
    # kerb of wedge stones around a paved middle
    n = 16
    G = Geo()
    ri = 0.62
    P = lambda a, r, z: V(r * math.cos(a), r * math.sin(a), z)
    for i in range(n):
        a0, a1 = TAU * i / n, TAU * (i + 1) / n
        am = (a0 + a1) / 2
        h = rng.uniform(0.068, 0.08); ro = R + rng.uniform(-0.015, 0.0)
        o = P(am, 1, 0)
        U = (i, 0)
        g = 0.02
        G.face([P(a0 + g, ri, h), P(a0 + g, ro - 0.035, h), P(a1 - g, ro - 0.035, h), P(a1 - g, ri, h)], UP, None, U)
        nb = norm(o + UP * 1.5)
        G.face([P(a0 + g, ro - 0.035, h), P(a0, ro, h - 0.035), P(a1, ro, h - 0.035), P(a1 - g, ro - 0.035, h)], o + UP, nb, U)
        G.face([P(a0, ro, h - 0.035), P(a0, ro, -0.1), P(a1, ro, -0.1), P(a1, ro, h - 0.035)], o, None, U)
        G.face([P(a0 + g, ri, h), P(a0, ri - 0.02, 0.045), P(a1, ri - 0.02, 0.045), P(a1 - g, ri, h)], -o + UP, None, U)

    def kerb(t):
        i = np.round(t.u)
        a = np.arctan2(t.y, t.x) % TAU
        u = (a / TAU * n) % 1
        r = np.hypot(t.x, t.y)
        bw = TAU * 0.7 / n
        x = (u - 0.5) * bw
        y = r - 0.705 - np.minimum(t.z - 0.04, 0) * 0.8
        c = block_shade(x, y, np.full_like(x, bw), np.full_like(x, 0.2), hsh(i, 1.0), hsh(i, 2.0), t.p * 1.5, pal, gap=0.005, bev=0.03, px=0.006, relief=0.6, cracks=0.2)
        return c * (1 - 0.3 * sstep(0.04, -0.05, t.z))[:, None]
    W.put(G.mesh(), kerb, post=(), ao=0.6, tag="kerb", over=1)

    def floor(t):
        r = np.hypot(t.x, t.y)
        c = paving(t, pal, 3.8, 0.98, 3, 0.06)
        c = over(c, ramp3(GRASS, 0.45 + 0.3 * mottle(t.p, 14)), sstep(0.66, 0.7, fbm(t.p, 9, 3, 4)) * sstep(0.3, 0.5, r) * 0.8)
        return dim(c, 0.25 * sstep(0.52, 0.62, r))
    W.put(pad([(R - 0.03, -0.1), (R - 0.03, 0.03), (ri, 0.05), (0, 0.05)], 14), floor, post=(), ao=0.7, tag="floor")
    return W.done()


CHESTWOOD = ("#2a140a", "#482612", "#663a1a", "#82502a", "#9c6a3a")
BRASS = ("#46300f", "#72521c", "#9c762c", "#bc9642", "#d8b868")


def coins(P, f=16.0, seed=0, tone=0.6):
    """A heap of overlapping coins."""
    best = np.full(len(P), -1.0); out = np.full(len(P), tone - 0.5)
    for k in range(6):
        off, d, g, cid = voro(P + k * 0.37, f, seed + k, 0.8)
        a = cid * TAU
        ax = norm(np.column_stack([np.cos(a) * 0.7, np.sin(a) * 0.7, np.ones(len(a))]))
        along = (off * ax).sum(1)
        r = np.sqrt(np.maximum(d * d - along * along, 0) + (along * 1.6) ** 2) / 0.6
        pri = hsh(cid * 91, k + 3.0)
        take = (r < 1) & (pri > best)
        val = tone + (cid - 0.5) * 0.35 + 0.5 * (off[:, 1] + off[:, 2] * 0.5) - 0.5 * sstep(0.7, 1.0, r) + 0.15 * (1 - sstep(0.0, 0.1, np.abs(r - 0.6)))
        out = np.where(take, val, out); best = np.where(take, pri, best)
    return ramp3(GILT, out)


def chest_(opened):
    W = Work("chest_open" if opened else "chest", tex=256, reach=0.2, budget=300, cell=0.025, snow=0.15)
    X, Y, H = 0.39, 0.25, 0.36
    LH = 0.2
    bw = 0.045

    def trim(x, y, hx, hy, t, straps=True):
        """Brass edging and straps on a face; returns (distance, edge)."""
        ex, ey = hx - np.abs(x), hy - np.abs(y)
        e = np.minimum(ex, ey)
        m = e - bw
        if straps:
            m = np.minimum(m, np.abs(np.abs(x) - hx * 0.52) - bw * 0.5)
        return m, e

    def dress(t, x, y, hx, hy, wood, straps=True):
        m, e = trim(x, y, hx, hy, t, straps)
        g = 1 - sstep(-0.004, 0.004, m)
        c = wood * (1 - 0.35 * (1 - sstep(0.0, 0.03, m)))[:, None]
        val = 0.5 + 0.25 * t.n[:, 2] + 0.15 * (y / hy) + 0.1 * mottle(t.p, 10, 3) + 0.25 * (1 - sstep(0.0, 0.012, -m)) * (y > 0) - 0.25 * (1 - sstep(0, 0.012, -m)) * (y <= 0)
        val = val + 0.2 * (1 - sstep(0.0, 0.012, e))
        # rivets along the straps and corners
        rx = np.abs(np.abs(x) - hx * 0.52) if straps else np.full_like(x, 9.0)
        ry = (y / 0.1) % 1 - 0.5
        rv = np.hypot(rx, ry * 0.1)
        cx, cy = np.abs(np.abs(x) - (hx - bw / 2)), np.abs(np.abs(y) - (hy - bw / 2))
        rv = np.minimum(rv, np.hypot(cx, cy))
        val = val + 0.4 * (1 - sstep(0.006, 0.014, rv)) - 0.2 * (1 - sstep(0.014, 0.02, rv)) * sstep(0.01, 0.014, rv)
        return over(c, ramp3(BRASS, val), g)

    def body(t):
        side = np.abs(t.n[:, 0]) > 0.5
        x = np.where(side, t.y, t.x); hx = np.where(side, Y, X)
        y = t.z - H / 2
        wood = boards(t.z, x, t.p, H / 3, CHESTWOOD, 0.55, seed=2, gap=0.006)
        c = dress(t, x, y, hx, H / 2, wood, True)
        cs = dress(t, x, y, hx, H / 2, wood, False)
        # handle plate on the ends
        hp = sd_poly(x, y - 0.02, [(-0.07, 0.06), (0.07, 0.06), (0.07, -0.02), (0, -0.08), (-0.07, -0.02)])
        ring_ = np.abs(np.hypot(x, y + 0.0) - 0.045) - 0.012
        cs = over(cs, ramp3(BRASS, 0.45 + y * 3), 1 - sstep(-0.004, 0.004, hp))
        cs = over(cs, "#3a2408", (1 - sstep(-0.004, 0.004, ring_)) * 0.8)
        # a shield of brass hanging below the lock
        sh = np.abs(sd_poly(x, t.z - H, [(-0.1, 0.0), (0.1, 0.0), (0.1, -0.14), (0.0, -0.25), (-0.1, -0.14)])) - 0.014
        c = over(c, ramp3(BRASS, 0.5 + y * 2), (1 - sstep(-0.004, 0.004, sh)) * (t.y > 0))
        return np.where(side[:, None], cs, c)
    # body, very slightly flared
    W.put(frustum(X * 0.96, X, -0.02, H, faces="fblr" if opened else "fblrd", y0=Y * 0.96, y1=Y), body, tag="body")

    # lid in its own frame: hinge at y = -Y, z = H
    ns = 6
    prof = [(Y * 1.03 * math.cos(math.pi * i / ns), LH * math.sin(math.pi * i / ns) ** 0.8) for i in range(ns + 1)]
    prof = [(Y * 1.03, -0.0)] + [(p[0], p[1] + 0.03) for p in prof] + [(-Y * 1.03, 0.0)]
    LX = X * 1.02
    ang = -105 if opened else 0
    piv = V(0, -Y, H)
    M = rotm(ang, 0, 0)
    place = lambda m: m.xf(M, piv - M @ piv)
    toloc = lambda P: (P - piv) @ M + piv - V(0, 0, H)
    G = Geo()
    acc = np.concatenate([[0], np.cumsum([math.dist(a, b) for a, b in zip(prof, prof[1:])])])
    tot = acc[-1]
    for i in range(len(prof) - 1):
        (y0, z0), (y1, z1) = prof[i], prof[i + 1]
        n0 = norm(V(0, y0 / Y, (z0 - 0.03) / LH * 1.2 + 0.01)); n1 = norm(V(0, y1 / Y, (z1 - 0.03) / LH * 1.2 + 0.01))
        if i == 0: n0 = n1 = V(0, 1, 0)
        if i == len(prof) - 2: n0 = n1 = V(0, -1, 0)
        G.face([(-LX, y0, z0), (LX, y0, z0), (LX, y1, z1), (-LX, y1, z1)], V(0, (y0 + y1) / 2, (z0 + z1) / 2 - 0.01), [n0, n0, n1, n1],
               [(-LX, acc[i]), (LX, acc[i]), (LX, acc[i + 1]), (-LX, acc[i + 1])])
    for s in (1, -1):
        G.face([(s * LX, y, z) for y, z in prof], (s, 0, 0), None, (0, -1))

    def lid(t):
        q = toloc(t.p)
        wood = boards(t.v, t.u, t.p, tot / 6, CHESTWOOD, 0.58, seed=5, gap=0.006)
        c = dress(t, t.u, t.v - tot / 2, LX, tot / 2, wood, True)
        # ends
        r = np.hypot(q[:, 1] / (Y * 1.03), np.maximum(q[:, 2] - 0.03, 0) / LH)
        e = np.minimum((1 - r) * LH, q[:, 2])
        w2 = boards(q[:, 2], q[:, 1], t.p, 0.09, CHESTWOOD, 0.5, seed=6, gap=0.006)
        c2 = over(w2, ramp3(BRASS, 0.45 + q[:, 2] * 1.5), 1 - sstep(0.04, 0.048, e))
        return np.where((t.v < -0.5)[:, None], c2, c)
    W.put(place(G.mesh().at((0, 0, H))), lid, tag="lid")

    br = W.kind("brass", giltpaint(-0.08, BRASS), ao=0.6, texel=1.2, tag="brass")
    # lock plate
    lock = [(-0.07, 0.0), (0.07, 0.0), (0.07, -0.09), (0.0, -0.16), (-0.07, -0.09)]
    lm = prism(lock, 0.025, 0.0, taper=0.01).xf(FRONT, (0, Y - 0.005, H - 0.01))
    W.put(lm, lambda t: over(ramp3(BRASS, 0.55 + (t.z - H + 0.08) * 3 + 0.2 * t.n[:, 2]), "#1e1206",
                             1 - sstep(0.0, 0.006, np.minimum(np.hypot(t.x, t.z - (H - 0.07)) - 0.016, sd_box(t.x, t.z, 0, H - 0.1, 0.007, 0.025)))),
          post=(), texel=2, ao=0.5, tag="lock")
    hasp = prism([(-0.035, 0.0), (0.035, 0.0), (0.03, 0.1), (-0.03, 0.1)], 0.02, 0.0, taper=0.008).xf(FRONT, (0, Y * 1.03 - 0.005, H))
    br.add(place(hasp), None, (0, 0, 0), world=True)
    # raised straps over the lid
    for s in (1, -1):
        x = s * LX * 0.52
        G = Geo()
        for i in range(len(prof) - 1):
            (y0, z0), (y1, z1) = prof[i], prof[i + 1]
            k = 1.06
            a, b = V(0, y0 * k, z0 * k + 0.004), V(0, y1 * k, z1 * k + 0.004)
            o = V(0, (y0 + y1) / 2, (z0 + z1) / 2)
            G.face([a + V(x - 0.028, 0, 0), a + V(x + 0.028, 0, 0), b + V(x + 0.028, 0, 0), b + V(x - 0.028, 0, 0)], o)
            for e in ((1, -1) if not opened else ()):
                G.face([a + V(x + e * 0.028, 0, 0), b + V(x + e * 0.028, 0, 0), V(x + e * 0.028, y1, z1), V(x + e * 0.028, y0, z0)], (e, 0, 0))
        br.add(place(G.mesh().at((0, 0, H))), None, (0, 0, 0), world=True)

    if opened:
        # inside of the lid
        ins = 0.04
        ip = [(y * 0.86, max(z * 0.8, 0.0)) for y, z in prof[1:-1]]
        G = Geo()
        IX = LX - ins
        for i in range(len(ip) - 1):
            (y0, z0), (y1, z1) = ip[i], ip[i + 1]
            G.face([(-IX, y0, z0), (IX, y0, z0), (IX, y1, z1), (-IX, y1, z1)], -V(0, (y0 + y1) / 2, (z0 + z1) / 2), None, [(-IX, i * 0.1), (IX, i * 0.1), (IX, i * 0.1 + 0.1), (-IX, i * 0.1 + 0.1)])
        for s in (1, -1):
            G.face([(s * IX, y, z) for y, z in ip], (-s, 0, 0), None, ip)
        W.put(place(G.mesh().at((0, 0, H))), lambda t: boards(t.v, t.u, t.p, 0.1, CHESTWOOD, 0.4, seed=8, gap=0.006), ao=0.6, snow=0, tag="inlid")
        G = Geo()
        o4 = [(-LX, -Y * 1.03, 0), (LX, -Y * 1.03, 0), (LX, Y * 1.03, 0), (-LX, Y * 1.03, 0)]
        i4 = [(-IX, -Y * 0.88, 0), (IX, -Y * 0.88, 0), (IX, Y * 0.88, 0), (-IX, Y * 0.88, 0)]
        for i in range(4):
            G.face([o4[i], o4[(i + 1) % 4], i4[(i + 1) % 4], i4[i]], -UP)
        br.add(place(G.mesh().at((0, 0, H))), None, (0, 0, 0), world=True)
        # heap of gold
        rng = np.random.default_rng(2)
        gx, gy = 6, 4
        R = []
        for j in range(gy + 1):
            row = []
            for i in range(gx + 1):
                u, v = i / gx * 2 - 1, j / gy * 2 - 1
                hgt = 0.2 * max(0, (1 - u * u) * (1 - v * v)) ** 0.7
                edge = i in (0, gx) or j in (0, gy)
                row.append((u * (X - 0.025), v * (Y - 0.025), H + hgt + (0 if edge else rng.uniform(-0.015, 0.02))))
            R.append(row)
        W.put(loft(R, False, True), lambda t: coins(t.p, 14, 1, 0.55) * (0.7 + 0.35 * sstep(H, H + 0.18, t.z))[:, None], post=(), glow=0.2, ao=0.4, texel=1.8, snow=0, tag="gold")
        # brass rim about the mouth
        G = Geo()
        o4 = [(-X, -Y, H), (X, -Y, H), (X, Y, H), (-X, Y, H)]
        i4 = [(-X + 0.03, -Y + 0.03, H + 0.004), (X - 0.03, -Y + 0.03, H + 0.004), (X - 0.03, Y - 0.03, H + 0.004), (-X + 0.03, Y - 0.03, H + 0.004)]
        for i in range(4):
            G.face([o4[i], o4[(i + 1) % 4], i4[(i + 1) % 4], i4[i]], UP)
        br.add(G.mesh(), None, (0, 0, 0), world=True)
        # a few coins spilled in front
        gm = W.kind("coin", lambda t, L: ramp3(GILT, 0.55 + 0.2 * t.n[:, 2] - 0.3 * sstep(0.03, 0.045, np.hypot(L.q[:, 0], L.q[:, 1])) + (L.r - 0.5) * 0.2),
                    glow=0.15, ao=0.3, snow=0, tag="coin")
        for (x, y, z, tl) in ((0.18, 0.33, 0.0, 0), (0.25, 0.32, 0.012, 14), (-0.14, 0.34, 0.0, 0), (0.31, 0.4, 0.0, 0)):
            gm.add(turn([(0.045, 0), (0.042, 0.014), (0, 0.014)], 7), rotm(tl, 0, 0), (x, y, z))
    return W.done()


def flag():
    W = Work("flag", tex=128, reach=0.1, budget=80, ao=0.5, snow=0.3)
    pal = ("#0c1c60", "#16308e", "#2248b8", "#3a68dc", "#6a94f0")

    def pole_(t):
        wood = ramp3(OAK, 0.5 + 0.25 * woodgrain(t.u, t.z, 0.3, 1.0) + 0.3 * (t.n[:, 2] > 0.7))
        b = np.minimum(np.abs(t.z - 0.71), np.abs(t.z - 0.49))
        return over(wood, ramp3(pal, 0.75 - b * 12), 1 - sstep(0.028, 0.034, b))
    W.put(turn([(0.03, -0.1), (0.027, 0.78), (0.02, 0.8), (0, 0.8)], 6, hard=50), pole_, post=(), tag="pole")
    # swallow tailed cloth flying toward the viewer's right
    L, top, h = 0.52, 0.75, 0.31
    d = V(-1, 0, 0)
    G = Geo()

    def at(u, v):
        hh = h * (1 - 0.3 * u)
        z = top - 0.03 * u - 0.04 * u * u - (1 - v) * hh
        return V(-0.024, 0, 0) + d * (u * L) + V(0, 0.05 * math.sin(u * 6.0 + 0.5 + v * 0.8) * (0.2 + u), z)
    us = [0, 0.15, 0.3, 0.45, 0.6, 0.72]
    for u0, u1 in zip(us, us[1:]):
        for v0, v1 in ((0, 0.5), (0.5, 1)):
            G.face([at(u0, v0), at(u1, v0), at(u1, v1), at(u0, v1)], (0, 1, 0), None, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)])
    G.face([at(0.72, 0), at(1.0, 0), at(0.72, 0.5)], (0, 1, 0), None, [(0.72, 0), (1, 0), (0.72, 0.5)])
    G.face([at(0.72, 0.5), at(1.0, 1), at(0.72, 1)], (0, 1, 0), None, [(0.72, 0.5), (1, 1), (0.72, 1)])
    m = G.mesh(); m.n = vnormals(m.v, m.f)

    def cloth(t):
        fold = np.cos(t.u * 6.0 + 0.5 + t.v * 0.8)
        c = ramp3(pal, 0.55 + 0.25 * fold + 0.12 * (t.v - 0.5) + (n2(t.u * 20, t.v * 8, 1, 3) - 0.5) * 0.12)
        c = dim(c, 0.3 * (1 - sstep(0.0, 0.08, t.u)))
        return over(c, ramp3(pal, 0.85), (1 - sstep(0.05, 0.09, np.minimum(t.v, 1 - t.v))) * 0.6)
    W.put(m, cloth, post=(), ao=0.2, snow=0, cast=False, sway=lambda v: np.clip((-v[:, 0] - 0.02) / L, 0, 1) ** 1.1, texel=1.5, tag="cloth")
    return W.done()


def ruin():
    """A broken stub of wall beside a snapped pillar."""
    W = Work("ruin", tex=280, reach=0.3, budget=300)
    rng = np.random.default_rng(12)
    pal = dict(base="#968a7a", warm="#a2927c", cool="#8a8684", dark="#463e40", light="#ccbea8", mortar="#544c46")
    W.post = [dirt(0.4, 0.3), vary(0.08), lambda t, c: mossed(c, t, mossmask(t, -0.15 + 0.3 * (1 - sstep(0.0, 0.3, t.z)), 4, 1.5), 4, f=1.5)]
    st, wd, gd, ir = kit_up(W, pal)
    # stepped broken wall
    T, WY = 0.16, -0.1
    steps = [(-0.55, 1.0), (-0.3, 1.0), (-0.3, 0.8), (-0.06, 0.8), (-0.06, 0.6), (0.2, 0.6), (0.2, 0.4), (0.4, 0.4), (0.4, 0.2), (0.62, 0.2)]
    out = [(-0.55, -0.15), (0.62, -0.15)] + steps[::-1]
    M = np.stack([V(1, 0, 0), UP, V(0, -1, 0)], 1)
    C = Courses(6.0, 0.2, 0.3, rows=12, seed=3, z0=-0.4)
    C.zs = np.arange(13) * 0.2

    def wallp(t):
        s, z = box_s(t)
        c = blocks(C, s, z, t.p, pal, gap=0.012, bev=0.04, var=0.9, cracks=0.2, round_=0.25)
        top = t.n[:, 2] > 0.7
        return np.where(top[:, None], tint(pal, hsh(np.floor(t.x * 4), 1.0), hsh(np.floor(t.x * 4), 2.0)) * (0.95 + 0.1 * mottle(t.p, 5))[:, None], c)
    W.put(prism(out, 2 * T, 0.0, back=True, skip=(0,), z0=-T).xf(M, (0, WY, 0)), wallp, tag="wall")
    # loose stones left on the steps
    for (x, z, w) in ((-0.4, 1.0, 0.2), (-0.17, 0.8, 0.18), (0.08, 0.6, 0.22), (0.3, 0.4, 0.16)):
        blk(st, (x, WY + rng.uniform(-0.02, 0.02), z + 0.06), (w, 0.3, 0.16), bev=0.0, M=rotm(rng.uniform(-5, 5), rng.uniform(-6, 6), rng.uniform(-10, 10)), jit=0.012, tone=0.04)
    for s, F in ((1, FRONT), (-1, BACK)):
        for x, z in ((-0.2, 0.5), (0.1, 0.3)):
            boss(st, (x, WY + s * (T - 0.005), z), F, 0.22, 0.16, 0.03, tone=0.05, jit=0.01)
    # pillar stump at the tall end
    pc = (-0.58, WY)
    blk(st, (*pc, 0.05), (0.48, 0.48, 0.4), bev=0.04)
    A = np.arange(8) * TAU / 8 + 0.3
    ring_ = lambda r, z: np.stack([pc[0] + r * np.cos(A), pc[1] + r * np.sin(A), np.broadcast_to(z, 8)], 1)
    jag = 1.28 + 0.14 * np.cos(A - 2.5) + rng.uniform(-0.07, 0.07, 8)
    col_ = loft([ring_(0.22, 0.25), ring_(0.18, 0.36), ring_(0.17, jag)], True, True)
    G = Geo(); top = ring_(0.17, jag); ctr = V(pc[0] + 0.03, pc[1], 1.22)
    for i in range(8):
        G.face([top[i], top[(i + 1) % 8], ctr], UP)

    def shaft(t):
        a = np.arctan2(t.x - pc[0], t.y - pc[1])
        k = (t.z - 0.36) / 0.34; i = np.floor(k)
        e = np.abs(k - np.round(k)) * 0.34
        c = tint(pal, hsh(i, 3.0), hsh(i, 4.0), 0.7) * (1 + 0.1 * mottle(t.p, 4) + 0.1 * np.cos(a * 8) + 0.1 * (k - i - 0.5))[:, None]
        return over(c, pal["mortar"], (1 - sstep(0.005, 0.015, e)) * (t.z > 0.3))
    W.put(col_, shaft, tag="pillar")
    W.put(G.mesh(), lambda t: col(pal["light"], len(t.x)) * (0.8 + 0.1 * mottle(t.p, 8))[:, None], tag="break")
    # fallen drum and rubble
    dm = turn([(0, -0.15), (0.16, -0.15), (0.16, 0.15), (0, 0.15)], 8, hard=50)
    st.add(dm, rotm(90, 0, 35), (0.3, 0.42, 0.12), k=(0.03, 0))
    for (x, y, s, yaw, tl) in ((-0.15, 0.3, (0.3, 0.2, 0.18), 20, 8), (0.7, 0.15, (0.24, 0.2, 0.16), -30, -10), (-0.1, -0.45, (0.28, 0.2, 0.16), 50, 5),
                               (0.45, -0.45, (0.2, 0.16, 0.14), 70, 0)):
        blk(st, (x, y, s[2] * 0.35), s, bev=0.03, M=rotm(tl, tl * 0.5, yaw), jit=0.012)
    return W.done()


PROPS = {"castle": castle, "cave": cave, "camp": camp, "mine": mine, "forge": forge, "furnace": furnace,
         "wall": wall, "turret": turret, "gate": gate, "bridge": bridge, "bridge_long": bridge_long,
         "plot": plot, "footing": footing, "chest": lambda: chest_(False), "chest_open": lambda: chest_(True),
         "flag": flag, "ruin": ruin}

# Where each texture lies on the two sheets that fill the atlas around the castle.
PROPS = shelve(PROPS, [
    ((1000, 1024), [("cave", 0, 0, 629, 510), ("camp", 0, 514, 629, 510), ("turret", 633, 0, 367, 348), ("wall", 633, 352, 367, 348),
                   ("furnace", 633, 704, 367, 320)]),
    ((2036, 1000), [("mine", 0, 0, 510, 620), ("bridge_long", 514, 0, 569, 620), ("bridge", 1087, 0, 491, 620), ("forge", 1582, 0, 454, 620),
                   ("plot", 0, 624, 376, 376), ("footing", 380, 624, 376, 376), ("gate", 760, 624, 483, 376), ("ruin", 1247, 624, 241, 376),
                   ("chest", 1492, 624, 274, 267), ("flag", 1492, 895, 274, 105), ("chest_open", 1770, 624, 266, 376)]),
])
