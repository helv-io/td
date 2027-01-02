"""Archer tower for the diorama: a round stone tower with a crenellated top,
a timber hoarding, a blue conical roof and blue and gold banners."""
from kit import *
from kit.scenery import *


def build():
    m = Model("dio_tower", unit=2.6, tex=1024, static=True, ao_reach=0.13)
    rig = Rig(m)
    st = Batch(stone_painter(GREY), seed=3, ao=0.8)
    wd = Batch(wood_painter(tone=0.52), seed=4, ao=0.7)
    gd, ir = gold(texel=1.2), iron()
    dark = []
    O = (0, 0)

    DECK = 1.12          # floor of the fighting platform
    PR = 0.555           # outer radius of the parapet

    # ---- shaft
    Z0, Z1, R0, R1 = 0.2, DECK - 0.04, 0.46, 0.425
    rad = lambda z: float(R0 + (R1 - R0) * np.clip((z - Z0) / (Z1 - Z0), 0, 1))
    C = Courses(TAU * 0.44, 0.115, 0.215, seed=5, z0=0.25)
    st.post.append(grime(0.45, 0.25))
    prof = [(rad(z), z) for z in np.linspace(0.1, Z1, 5)]
    surface(m, revolve(prof, 24), lambda t: masonry(C, round_s(t, O, 0.44), t.z, t.p),
            [grime(0.5, 0.3), shade_under(Z1, 0.28, 0.4)], ao=0.7)

    # ---- footing of big blocks
    course(st, O, 0.605, 0.0, 0.15, 13, depth=0.2, bev=0.035, a0=14, jit=0.01, lean=0.02, gap=0.012)
    course(st, O, 0.54, 0.13, 0.14, 10, depth=0.16, bev=0.032, a0=21, arc=318, jit=0.008, lean=0.015, gap=0.012, back=True)

    # ---- door
    dw, dh, dz = 0.21, 0.38, 0.15
    dM = facing(outward(0))
    do = polar(0, 0.462, dz)
    st.add(prism(arch_pts(dw + 0.15, dh + 0.075, 8), 0.14, 0.0, z0=-0.14), dM, do, k=(-0.12, 0))
    voussoirs(st, do, dM, dw, dh, thick=0.072, depth=0.055, n=7, jambs=3, bev=0.014)

    def doorpaint(t):
        q = (t.p - do) @ dM
        c = planks(q[:, 0] + 0.026, q[:, 1], t.p, 0.052, tone=0.45, seed=3)
        return c * (0.7 + 0.3 * sstep(0.0, 0.07, dw / 2 - np.abs(q[:, 0])))[:, None]
    surface(m, flatpoly(arch_pts(dw + 0.01, dh + 0.005, 8), 0.012).xf(dM, do), doorpaint, texel=1.3)
    for zz in (0.08, 0.25):
        ir.add(cbox((dw / 2, 0.015, 0.006), 0.004, ("-z",), edges=False), dM, do + dM @ V(0, zz, 0.016))
        for xx in (-0.07, 0.0, 0.07):
            stud(ir, do + dM @ V(xx, zz, 0.022), dM[:, 2], 0.011)
    ir.add(revolve([(0.016, 0), (0.025, 0.006), (0.016, 0.012), (0.011, 0.006), (0.016, 0)], 6, hard=90), dM, do + dM @ V(0.05, 0.16, 0.014))

    # ---- arrow slits and stones standing proud of the wall
    slits = [(180, 0.62), (90, 0.55), (-90, 0.55)]
    for a, z in slits:
        slit(st, dark, polar(a, rad(z) - 0.004, z), facing(outward(a)))
    banners = [-48, 48, 132, -132]

    def busy(a, z, w, h):
        if abs(adiff(a, 0)) < 34 and z < 0.72:
            return True
        if any(abs(adiff(a, s)) < 22 and abs(z - sz) < 0.2 for s, sz in slits):
            return True
        return any(abs(adiff(a, b)) < 28 and z > 0.42 for b in banners)
    wall_tiles(st, C, O, 0.44, 0.3, 1.0, d=0.03, chance=0.35, skip=busy, rad=rad, cut=0.02)

    # ---- corbel table and crenellated parapet
    PZ = DECK - 0.07
    for i in range(16):
        a = i * 22.5 + 11.25
        corbel(st, polar(a, 0.415, PZ), facing(outward(a)), w=0.085, h=0.16, d=0.125)
    C3 = Courses(TAU * PR, 0.1, 0.2, seed=12, z0=PZ)
    PT = DECK + 0.13
    surface(m, revolve([(0.41, PZ), (PR - 0.015, PZ), (PR, PZ + 0.015), (PR, PT - 0.012), (PR - 0.012, PT), (PR - 0.1, PT), (PR - 0.1, DECK)], 28, hard=50),
            parapet_paint(C3, O, PR, gap=0.005, bev=0.016), ao=0.8)
    course(st, O, PR + 0.004, PT - 0.005, 0.16, 10, depth=0.11, bev=0.022, a0=0, jit=0.003, vary=0.0, hv=0.03, fill=0.6, back=True, tone=0.02)
    surface(m, disc((0, 0, DECK), PR - 0.09, 14), lambda t: planks(t.x, t.y, t.p, 0.075, tone=0.55, length=0.6, seed=2), texel=0.8)

    # ---- timber hoarding: a jettied timber storey over the platform
    K = 8
    A0 = 22.5
    LR, UR = 0.29, 0.405          # lower and upper radius
    JZ, RZ = DECK + 0.27, DECK + 0.76
    ang = [A0 + i * 360 / K for i in range(K + 1)]

    def clad(R, tone, z0, z1, n=40):
        def f(t):
            c = planks(round_s(t, O, R), t.z, t.p, TAU * R / n, tone=tone, seed=8)
            return c * (0.82 + 0.18 * sstep(z0, z1, t.z))[:, None]
        return f
    surface(m, revolve([(LR, DECK), (LR, JZ)], K, a0=A0, flat=True), clad(LR, 0.42, DECK, JZ, 24), texel=0.7)
    apo = LR * math.cos(math.pi / K)
    dark.append(flatpoly(arch_pts(0.13, 0.22, 4), 0.004).xf(facing(outward(0)), polar(0, apo, DECK)))
    surface(m, revolve([(LR - 0.01, JZ), (UR, JZ)], K, a0=A0), lambda t: planks(t.x, t.y, t.p, 0.07, tone=0.3), texel=0.4)
    for i in range(K):
        a = ang[i]
        timber(wd, polar(a, LR, DECK), polar(a, LR, JZ), 0.055, 0.055, side=outward(a), tone=-0.05, cheap=True)
        timber(wd, polar(a, LR - 0.01, JZ - 0.17), polar(a, UR - 0.02, JZ - 0.02), 0.045, 0.05, side=outward(a), tone=-0.06, cheap=True)
        timber(wd, polar(a, LR, JZ - 0.025), polar(a, UR + 0.05, JZ - 0.025), 0.055, 0.055, caps=(False, True), cheap=True)
        b = a + 22.5
        timber(wd, polar(b, LR * 0.92, JZ - 0.025), polar(b, UR * 0.92 + 0.045, JZ - 0.025), 0.045, 0.05, caps=(False, True), cheap=True)

    # framed bays; every other one is open for the archers
    SILL, HEAD = JZ + 0.16, RZ - 0.075
    bays = []
    quad = lambda q, d: bays.append(Faces().poly(q[::-1], d).mesh())
    for i in range(K):
        a, b = ang[i], ang[i + 1]
        d = outward(a + 22.5)
        P = lambda u, z, r=UR: lerp(polar(a, r, z), polar(b, r, z), u)
        timber(wd, P(0, JZ - 0.03), P(0, RZ), 0.07, 0.07, side=outward(a), tone=0.04)
        timber(wd, P(0, JZ + 0.025), P(1, JZ + 0.025), 0.065, 0.065, side=d, tone=-0.05, cheap=True)
        timber(wd, P(0, RZ - 0.045), P(1, RZ - 0.045), 0.07, 0.07, side=d, tone=-0.05, cheap=True)
        timber(wd, P(0, SILL), P(1, SILL), 0.05, 0.075, side=d, tone=0.12)
        r_ = UR - 0.012
        quad([P(0, JZ, r_), P(1, JZ, r_), P(1, SILL, r_), P(0, SILL, r_)], d)
        if i % 2 == 1:
            timber(wd, P(0.08, HEAD - 0.11), P(0.38, HEAD + 0.01), 0.04, 0.04, side=d, cheap=True)
            timber(wd, P(0.92, HEAD - 0.11), P(0.62, HEAD + 0.01), 0.04, 0.04, side=d, cheap=True)
            stud(ir, P(0.5, JZ + 0.09, UR - 0.01), d, 0.016)
        else:
            quad([P(0, SILL, r_), P(1, SILL, r_), P(1, RZ - 0.05, r_), P(0, RZ - 0.05, r_)], d)
            timber(wd, P(0.1, SILL + 0.02), P(0.9, HEAD), 0.045, 0.03, side=d, cheap=True, tone=-0.1)
            timber(wd, P(0.9, SILL + 0.02), P(0.1, HEAD), 0.045, 0.03, side=d, cheap=True, tone=-0.1)
            dark.append(flatpoly(rect(0.03, 0.1), 0.0).xf(facing(d), P(0.5, JZ + 0.105, r_ + 0.004)))
    surface(m, join(bays), clad(UR, 0.58, JZ, RZ, 36), ao=0.6)
    # the dim inside, seen through the openings
    surface(m, revolve([(UR - 0.025, RZ), (UR - 0.025, SILL - 0.02)], K, a0=A0, flat=True), clad(UR, 0.36, SILL, RZ, 36), texel=0.4, ao=0.5)
    surface(m, revolve([(UR - 0.02, SILL - 0.01), (0, SILL - 0.01)], K, a0=A0), lambda t: col("#3a2414", len(t.x)), texel=0.3)

    # ---- roof
    RR, RH = 0.54, 0.55
    cone_roof(m, O, RR, RH, RZ, rows=7, n0=22, seg=24, flare=0.42, under="wood", tip=0.03, lip=0.0, step=0.012)
    hoop(wd, O, RR + 0.03, RZ - 0.015, 0.07, 0.06, 24, bev=0.015, tone=0.1)
    gd.add(revolve([(RR + 0.034, RZ - 0.022), (RR + 0.034, RZ - 0.004)], 24), None, (0, 0, 0))
    for i in range(4):
        p = polar(45 + i * 90, RR + 0.0, RZ + 0.01)
        gd.add(revolve([(0.034, -0.05), (0.04, 0.0), (0.02, 0.03), (0.032, 0.06), (0.0, 0.16)], 5, hard=50), None, p)
    finial(gd, (0, 0, RZ + RH - 0.01), 0.72, seg=7)

    # ---- banners
    for i, a in enumerate(banners):
        d = outward(a)
        top = polar(a, PR + 0.03, PZ + 0.035)
        X = np.cross(UP, d)
        pole(gd, top - X * 0.165, top + X * 0.165, 0.014, caps=(False, False))
        for s in (-1, 1):
            knob(gd, top + X * 0.175 * s, 0.027, 5)
            pole(ir, top + X * 0.1 * s, top + X * 0.1 * s - d * 0.06, 0.012, seg=4, caps=(False, False))
        banner(m, rig, top, d, 0.27, 0.6, "lily", name=f"flag{i}_", ph=i * 0.27, amp=0.8)

    surface(m, join(dark), lambda t: col("#1c1820", len(t.x)), texel=0.3, ao=0)
    for b in (st, wd, gd, ir):
        b.emit(m)
    m.point("muzzle", "root", (0, PR, PT + 0.2))
    rig.done(3.0)
    return m
