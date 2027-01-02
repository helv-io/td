"""Archer towers: a timber watchtower, two stone towers, the great tree of
the Longbow Rangers and the spiked lodge of the Venom Hunters.

Each level has its own crew and its own way of loosing. The fire clips run
0.75 s for the tiers and 1 s for the specializations; the game fits them
to the cooldown in battle."""
from kit import *
from kit.scenery import *
from kit.tower import Tower, TINY
from kit.tw_archer import *


def build(level):
    return (watchtower, roundtower, keep, greattree, lodge)[level]()


# ---------------------------------------------------------------- 0
def watchtower():
    T = Tower("archer-0")
    K = Kit(T, seed=1)
    st, wd = K.st, K.wd
    st.post.append(grime(0.3, 0.22))
    O = (0, 0)
    FZ = 0.28         # top of the footing
    DECK = 0.72

    # ---- stone footing
    course(st, O, 0.575, 0.0, 0.12, 14, depth=0.16, bev=0.035, a0=8, jit=0.008, lean=0.02, gap=0.012)
    C = Courses(TAU * 0.48, 0.1, 0.19, seed=4, z0=0.09)
    rad = lambda z: float(np.interp(z, [0.1, FZ], [0.505, 0.465]))
    shell(K, [(0.505, 0.08), (0.485, 0.2), (0.465, FZ - 0.03)], C, 0.48, 18, post=[grime(0.3, 0.22)])
    course(st, O, 0.485, FZ - 0.07, 0.085, 13, depth=0.13, bev=0.025, a0=3, jit=0.006, gap=0.01, tone=0.04)
    K.surf(disc((0, 0, FZ), 0.44, 14), lambda t: flagstones(t, STONE, 6.0), texel=0.7)
    wall_tiles(st, C, O, 0.48, 0.09, FZ - 0.04, d=0.03, chance=0.6, rad=rad, skip=lambda a, z, w, h: abs(adiff(a, 0)) < 25, cut=0.02)

    # ---- ladder up the footing
    for s in (-1, 1):
        timber(wd, (s * 0.11, 0.67, 0.0), (s * 0.11, 0.48, FZ + 0.06), 0.05, 0.06, side=(0, 1, 0.5), caps=(False, True), tone=0.05)
    for i in range(4):
        u = 0.16 + i * 0.23
        y, z = lerp(0.67, 0.48, u), lerp(0.0, FZ + 0.06, u)
        timber(wd, (-0.11, y, z), (0.11, y, z), 0.045, 0.04, cheap=True, tone=0.12)

    # ---- trestle
    B0, B1 = 0.27, 0.255
    cs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    P = lambda i, z: V(cs[i % 4][0], cs[i % 4][1], 0) * lerp(B0, B1, (z - FZ) / (DECK - FZ)) + V(0, 0, z)
    for i in range(4):
        a = P(i, FZ)
        wd.add(cbox((0.07, 0.07, 0.04), 0.015, ("-z",), edges=False), None, a + UP * 0.035, k=(-0.05,))
        timber(wd, a, P(i, DECK - 0.06), 0.105, 0.105, bev=0.02)
        wd.add(cbox((0.068, 0.068, 0.035), 0.012, ("+z",), edges=False), None, P(i, DECK - 0.13), k=(-0.05,))
        lash(K.rope, P(i, DECK - 0.21), 0.07, 0.05)
        timber(wd, P(i, FZ + 0.1), P(i + 1, FZ + 0.1), 0.06, 0.06, cheap=True, tone=-0.05)
        mid = (P(i, 0) + P(i + 1, 0)) / 2
        nrm = norm(mid)
        timber(wd, mid + UP * FZ, mid * 0.95 + UP * (DECK - 0.06), 0.07, 0.06, side=nrm, cheap=True, tone=-0.03)
        for j in (i, i + 1):
            timber(wd, P(j, FZ + 0.14), mid * 0.96 + UP * (DECK - 0.1), 0.055, 0.05, side=nrm, cheap=True, tone=-0.1)
        stud(K.ir, mid * 0.97 + nrm * 0.03 + UP * (DECK - 0.14), nrm, 0.018)
    # stores under the deck
    crate(K, (0.08, -0.06, FZ), 0.09, 20)
    quiver_barrel(K, (-0.12, 0.06, FZ), 0.07, 0.16)

    # ---- deck
    D = 0.41
    K.surf(wallbox(-D, D, -D, D, DECK - 0.06, DECK, "td", cell=1), lambda t: planks(t.x, t.y, t.p, 0.115, OAK, 0.62, length=0.9, seed=5) * np.where(t.n[:, 2:] > 0, 1, 0.6), texel=0.9, ao=0.7)
    for i in range(4):
        a, b = V(*cs[i], 0) * D, V(*cs[(i + 1) % 4], 0) * D
        e = norm(b - a) * 0.045
        timber(wd, a - e + UP * (DECK - 0.04), b + e + UP * (DECK - 0.04), 0.09, 0.1, bev=0.02, caps=(True, True), tone=0.02)
        nrm = norm(a + b); tg = norm(b - a)
        for k in (-0.14, 0.14):
            q = nrm * 0.25 + tg * k + UP * (DECK - 0.12)
            timber(wd, q, q + nrm * 0.22, 0.07, 0.07, caps=(False, True), cheap=True, tone=-0.05)
    for i in range(4):
        q = V(*cs[i], 0) * (D - 0.02)
        post_(wd, q[0], q[1], DECK - 0.02, DECK + 0.16, 0.1, tone=0.08)
    for i in (0, 1, 3):
        a, b = V(*cs[i], 0) * (D - 0.02), V(*cs[(i + 1) % 4], 0) * (D - 0.02)
        timber(wd, a + UP * (DECK + 0.1), b + UP * (DECK + 0.1), 0.055, 0.05, tone=0.1, bev=0.012)
        m_ = (a + b) / 2
        post_(wd, m_[0], m_[1], DECK, DECK + 0.1, 0.06, cheap=True, cap=False)

    # ---- lean-to sheltering the back of the deck, falling toward the front
    RX, YB, YF = 0.34, -0.36, -0.08
    ZB, ZF = DECK + 0.92, DECK + 0.78
    rz = lambda y: lerp(ZB, ZF, (y - YB) / (YF - YB))
    for s in (-1, 1):
        x = s * RX
        for y in (YB, YF):
            timber(wd, (x, y, DECK), (x, y, rz(y) - 0.04), 0.08, 0.08, bev=0.016)
            lash(K.rope, (x, y, rz(y) - 0.17), 0.055, 0.05)
        timber(wd, (x, YB - 0.14, rz(YB - 0.14) - 0.08), (x, YF + 0.12, rz(YF + 0.12) - 0.08), 0.07, 0.07, caps=(True, True), cheap=True, tone=-0.05)
        timber(wd, (x, YF, rz(YF) - 0.3), (x - s * 0.15, YF, rz(YF) - 0.12), 0.05, 0.05, side=(0, 1, 0), cheap=True)
        timber(wd, (x, YB, rz(YB) - 0.32), (x - s * 0.15, YB, rz(YB) - 0.12), 0.05, 0.05, side=(0, 1, 0), cheap=True)
        timber(wd, (x, YB, rz(YB) - 0.3), (x, YF, rz(YF) - 0.1), 0.045, 0.045, side=(1, 0, 0), cheap=True, tone=-0.08)
        timber(wd, (x, YB, rz(YB) - 0.3), (x, YB - 0.12, rz(YB - 0.12) - 0.1), 0.045, 0.045, side=(1, 0, 0), cheap=True, tone=-0.08)
    for y in (YB, YF):
        timber(wd, (-RX - 0.09, y, rz(y) - 0.11), (RX + 0.09, y, rz(y) - 0.11), 0.07, 0.07, caps=(True, True), tone=-0.03)
    # boarded back
    K.surf(panel((-RX, YB, DECK), (2 * RX, 0, 0), (0, 0, 0.34)), lambda t: planks(t.x, t.z, t.p, 0.1, OAK, 0.45, seed=9), texel=0.8)
    timber(wd, (-RX, YB, DECK + 0.34), (RX, YB, DECK + 0.34), 0.06, 0.05, cheap=True, tone=0.08)
    for sg in (-1, 1):
        timber(wd, (-RX, YB + sg * 0.015, DECK + 0.04), (RX, YB + sg * 0.015, DECK + 0.31), 0.05, 0.03, side=(0, sg, 0), cheap=True, tone=-0.08)

    ya, yb, W = YF + 0.15, YB - 0.15, 0.44
    slope_roof(K, (-W, ya, rz(ya)), (2 * W, 0, 0), (0, yb - ya, rz(yb) - rz(ya)), rows=4, width=0.13, tone=0.52, step=0.03, thick=0.05)
    timber(wd, (-W - 0.06, yb, rz(yb) + 0.0), (W + 0.06, yb, rz(yb) + 0.0), 0.09, 0.09, bev=0.025, caps=(True, True), tone=-0.05)
    for s in (-1, 1):
        timber(wd, (s * W, ya + 0.03, rz(ya + 0.03) - 0.01), (s * W, yb, rz(yb) - 0.01), 0.06, 0.09, caps=(True, False), tone=-0.08)

    # pennant streaming from the high corner
    fp = V(-RX, yb, rz(yb))
    pole(wd, fp, fp + UP * 0.2, 0.02, 0.014, seg=5)
    knob(K.gd, fp + UP * 0.21, 0.03, 5)
    pen = pennant(T, "pen", fp + UP * 0.13, (1, -0.2, 0), 0.34, 0.14)

    quiver_barrel(K, (0.2, -0.25, DECK), 0.065, 0.15)

    crew = Crew(T)
    crew.add(Archer, (0, 0.23, DECK), "scout", idle="scan", act="rookie")
    crew.done(18, 7, dict(draw=("w", 0.3)), flutter(pen, 30))
    K.emit()
    return T.done(idle=4.0, cuts=[FZ + 0.08, DECK - 0.2, DECK + 0.4], style="wood")


# ---------------------------------------------------------------- 1
def roundtower():
    T = Tower("archer-1")
    K = Kit(T, seed=11)
    st, wd, gd = K.st, K.wd, K.gd
    st.post.append(grime(0.4, 0.22))
    O = (0, 0)
    DECK = 0.92
    DR = 0.61

    # ---- footing and shaft
    course(st, O, 0.62, 0.0, 0.13, 14, depth=0.18, bev=0.035, a0=6, jit=0.01, lean=0.02, gap=0.012)
    course(st, O, 0.555, 0.12, 0.14, 12, depth=0.15, bev=0.03, a0=20, jit=0.008, lean=0.015, gap=0.014, vary=0.4, hv=0.15)
    Z0, Z1 = 0.2, DECK - 0.06
    rad = lambda z: float(np.interp(z, [Z0, 0.45, Z1], [0.475, 0.44, 0.425]))
    C = Courses(TAU * 0.44, 0.115, 0.21, seed=5, z0=0.2)
    CUT = 0.52
    post = [grime(0.45, 0.25), shade_under(Z1, 0.3, 0.4)]
    shell(K, [(rad(z), z) for z in (0.1, 0.32, CUT)], C, 0.44, 20, post=post)
    shell(K, [(rad(CUT) - 0.001, CUT), (rad(0.7), 0.7), (rad(Z1), Z1)], C, 0.44, 20, post=post)

    slits = [(90, 0.52), (180, 0.55), (-90, 0.52)]
    for a, z in slits:
        slit(st, K.dark, polar(a, rad(z) - 0.004, z), facing(outward(a)), 0.05, 0.18)
    busy = lambda a, z, w, h: abs(adiff(a, 0)) < 22 or any(abs(adiff(a, s)) < 20 and abs(z - sz) < 0.2 for s, sz in slits)
    wall_tiles(st, C, O, 0.44, 0.25, 0.75, d=0.03, chance=0.4, skip=busy, rad=rad, cut=0.02)

    # ---- timber gallery
    deck(K, O, DR - 0.03, DECK, 16, tone=0.62)
    K.surf(disc((0, 0, DECK - 0.07), DR - 0.04, 16, up=False), lambda t: planks(t.x, t.y, t.p, 0.1, OAK, 0.3), texel=0.4)
    beamring(wd, O, DR + 0.02, DECK - 0.04, 0.08, 0.1, 16, tone=0.04)
    for i in range(12):
        a = i * 30 + 15
        corbel(wd, polar(a, 0.41, DECK - 0.08), facing(outward(a)), w=0.075, h=0.17, d=0.18, steps=1, tone=-0.06)
    railing(K, O, DR - 0.015, DECK, 12, 0.08, a0=22, w=0.07)

    # ---- open pavilion set back on the gallery
    G = (0, -0.24)
    GR, RZ = 0.19, DECK + 0.72
    ang = [45, 135, 225, 315]
    for a in ang:
        timber(wd, polar(a, GR, DECK, G), polar(a, GR, RZ, G), 0.08, 0.08, side=outward(a), bev=0.016)
        wd.add(cbox((0.058, 0.058, 0.03), 0.012, ("-z",), edges=False), wall_frame(a), polar(a, GR, DECK + 0.03, G), k=(-0.06,))
        p0, p1 = polar(a, GR, RZ - 0.06, G), polar(a + 90, GR, RZ - 0.06, G)
        d = outward(a + 45)
        timber(wd, p0, p1, 0.065, 0.065, side=d, cheap=True, tone=-0.04)
        timber(wd, p0 - UP * 0.17, lerp(p0, p1, 0.4), 0.04, 0.04, side=d, cheap=True)
        timber(wd, p1 - UP * 0.17, lerp(p0, p1, 0.6), 0.04, 0.04, side=d, cheap=True)
        # struts out to the eave
        if abs(adiff(a, 0)) > 90:
            timber(wd, polar(a, GR, RZ - 0.2, G), polar(a, 0.34, RZ - 0.04, G), 0.045, 0.045, side=outward(a + 90), cheap=True, tone=-0.06)
    walls = []
    for a in (135,):
        p0, p1 = polar(a, GR - 0.01, DECK, G), polar(a + 90, GR - 0.01, DECK, G)
        walls.append(panel(p1, p0 - p1, (0, 0, 0.3)))
        timber(wd, p0 + UP * 0.3, p1 + UP * 0.3, 0.05, 0.045, cheap=True, tone=0.1)
    for a in (45, 225):
        timber(wd, polar(a, GR, DECK + 0.22, G), polar(a + 90, GR, DECK + 0.22, G), 0.045, 0.04, cheap=True, tone=0.08)
    K.surf(join(walls), lambda t: planks(t.x, t.z, t.p, 0.075, OAK, 0.45, seed=8), texel=0.8)
    quiver_barrel(K, polar(180, 0.04, DECK, G), 0.065, 0.15, n=4)

    RR, RH = 0.39, 0.42
    cone_roof(T, G, RR, RH, RZ, rows=5, n0=18, seg=18, flare=0.3, pal=ROOF, under="wood", tip=0.03, lip=0.0, step=0.014)
    beamring(wd, G, RR + 0.035, RZ - 0.015, 0.07, 0.07, 18, tone=0.14)
    for a in (45, 135, 225, 315):
        spikelet(gd, polar(a, RR + 0.005, RZ + 0.015, G), 0.95)
    tip = V(G[0], G[1], RZ + RH - 0.01)
    spire(gd, tip, 0.6)
    pole(gd, tip + UP * 0.1, tip + UP * 0.26, 0.012, 0.008, seg=4)
    vn = vane(T, "vane", tip + UP * 0.2, 0.32)

    def whirl(p, w, u, t):
        p.rot(vn, yaw=360 * out3(lin(u, 0, 0.9)) % 360)

    fl = hang(K, "flag", polar(0, DR + 0.05, DECK - 0.06), outward(0), 0.22, 0.38, "arrows", amp=1.3, nv=5)

    crew = Crew(T)
    crew.add(Archer, polar(52, 0.4, DECK), "bowman", idle="stretch", act="high", flip=True, span=(0.0, 0.8), hair="#c88a3a", skin="#f0b890")
    crew.add(Archer, polar(-52, 0.4, DECK), "bowman", idle="quiver", act="low", lag=1, span=(0.2, 1.0))
    crew.done(18, 7, dict(draw=("w", 0.25), whoosh=("u", 0.2)), both(whirl, gust(fl, (0, 1, 0), 14)))
    K.emit()
    return T.done(idle=4.0, cuts=[0.27, CUT, DECK - 0.2, DECK + 0.3], style="stone")


# ---------------------------------------------------------------- 2
def keep():
    T = Tower("archer-2")
    K = Kit(T, seed=21)
    st, wd, gd = K.st, K.wd, K.gd
    st.post.append(grime(0.4, 0.22))
    O = (0, 0)
    DECK = 1.0
    PR = 0.68

    # ---- footing and the lower crenellated ring wall
    course(st, O, 0.7, 0.0, 0.12, 14, depth=0.16, bev=0.035, a0=6, jit=0.008, lean=0.02, gap=0.012)
    LR, LZ = 0.645, 0.34
    C0 = Courses(TAU * LR, 0.12, 0.23, seed=7, z0=0.1)
    K.surf(revolve([(LR + 0.01, 0.1), (LR, LZ), (LR - 0.11, LZ), (LR - 0.11, LZ - 0.06), (0.47, LZ - 0.06)], 20, hard=50),
           parapet_paint(C0, O, LR, STONE, gap=0.006, bev=0.02), [grime(0.35, 0.25)], ao=0.8)
    merlons(st, O, LR + 0.005, LZ - 0.005, 0.12, 12, depth=0.12, a0=15)

    # ---- shaft
    Z1 = DECK - 0.08
    rad = lambda z: float(np.interp(z, [0.28, Z1], [0.51, 0.49]))
    C = Courses(TAU * 0.5, 0.12, 0.23, seed=15, z0=0.28)
    CUT = 0.6
    post = [shade_under(Z1, 0.3, 0.4)]
    shell(K, [(rad(0.26), 0.26), (rad(CUT), CUT)], C, 0.5, 20, post=post)
    shell(K, [(rad(CUT) - 0.001, CUT), (rad(Z1), Z1)], C, 0.5, 20, post=post)
    flags = [-40, 40, 180]
    slits = [(115, 0.64), (-115, 0.64)]
    for a, z in slits:
        slit(st, K.dark, polar(a, rad(z) - 0.004, z), facing(outward(a)), 0.05, 0.18)
    busy = lambda a, z, w, h: any(abs(adiff(a, f)) < 24 for f in flags) or any(abs(adiff(a, s)) < 18 and abs(z - sz) < 0.2 for s, sz in slits)
    wall_tiles(st, C, O, 0.5, 0.38, 0.9, d=0.03, chance=0.3, skip=busy, rad=rad)

    # ---- corbels and crenellated parapet
    PZ, PT = DECK - 0.1, DECK + 0.04
    for i in range(12):
        a = i * 30
        corbel(st, polar(a, 0.48, PZ), facing(outward(a)), w=0.1, h=0.15, d=0.17, steps=1)
    C3 = Courses(TAU * PR, 0.14, 0.23, seed=12, z0=PZ)
    K.surf(revolve([(0.48, PZ), (PR, PZ), (PR, PT - 0.015), (PR - 0.015, PT), (PR - 0.09, PT), (PR - 0.09, DECK)], 20, hard=50),
           parapet_paint(C3, O, PR, STONE, gap=0.005, bev=0.018), ao=0.8)
    merlons(st, O, PR + 0.004, PT - 0.005, 0.1, 12, depth=0.09, a0=15)
    K.surf(disc((0, 0, DECK), PR - 0.085, 16), lambda t: flagstones(t, STONE, 6.0, 0.95), texel=0.8, ao=0.8)

    # ---- turret at the back of the platform
    G = (0, -0.27)
    N, A0 = 8, 22.5
    CR, UR = 0.21, 0.27
    JZ, RZ = DECK + 0.4, DECK + 0.78
    gc = (G[0], G[1], 0)
    C4 = Courses(TAU * 0.24, 0.1, 0.17, seed=3, z0=DECK)
    K.surf(revolve([(CR + 0.015, DECK), (CR, DECK + 0.1), (CR, JZ)], N, a0=A0, c=gc, flat=True),
           lambda t: masonry(C4, round_s(t, G, 0.24), t.z, t.p, STONE, gap=0.005, bev=0.015), [shade_under(JZ, 0.25, 0.4)], ao=0.7)
    apo = CR * math.cos(math.pi / N)
    K.surf(flatpoly(arch_pts(0.12, 0.24, 4), 0.006).xf(facing(outward(0)), polar(0, apo, DECK, G)),
           lambda t: planks(t.x, t.z, t.p, 0.04, OAK, 0.4) * (0.6 + 0.4 * sstep(0.06, 0.03, np.abs(t.x)))[:, None], texel=1.0)
    for a in (90, 180, 270):
        K.dark.append(flatpoly(arch_pts(0.04, 0.14, 3), 0.006).xf(facing(outward(a)), polar(a, apo, DECK + 0.16, G)))
    K.surf(revolve([(CR - 0.01, JZ - 0.06), (UR, JZ)], N, a0=A0, c=gc, flat=True), lambda t: planks(round_s(t, G, UR), t.z, t.p, TAU * UR / 24, OAK, 0.32), texel=0.5)

    # open belfry
    K.surf(revolve([(UR, JZ), (UR, JZ + 0.05), (0, JZ + 0.05)], N, a0=A0, c=gc, flat=True), lambda t: planks(t.x, t.y - t.z, t.p, 0.07, OAK, 0.3), texel=0.6)
    K.surf(revolve([(UR, RZ - 0.05), (UR, RZ)], N, a0=A0, c=gc, flat=True), lambda t: planks(t.z, round_s(t, G, UR), t.p, 0.05, OAK, 0.45), texel=0.6)
    for i in range(N):
        a = A0 + i * 45
        if i in (1, 2, 5, 6):
            timber(wd, polar(a, UR - 0.01, JZ - 0.02, G), polar(a, UR - 0.01, RZ, G), 0.06, 0.06, side=outward(a), cheap=True)
        if i % 2 == 0 or abs(adiff(a, 0)) < 30:
            timber(wd, polar(a, CR - 0.005, DECK, G), polar(a, CR - 0.005, JZ - 0.04, G), 0.05, 0.05, side=outward(a), cheap=True, tone=-0.04)
    timber(wd, polar(-90, UR, RZ - 0.03, G), polar(90, UR, RZ - 0.03, G), 0.05, 0.05, cheap=True, tone=-0.1)
    bl = bell(T, "bell", (G[0], G[1], RZ - 0.05), 1.6)
    beamring(wd, G, UR + 0.03, JZ + 0.01, 0.05, 0.055, N, a0=A0, tone=0.05)

    RR, RH = 0.38, 0.5
    cone_roof(T, G, RR, RH, RZ, rows=6, tiers=4, n0=18, seg=16, flare=0.4, pal=ROOF, under="wood", tip=0.03, lip=0.0, step=0.014)
    gd.add(revolve([(RR - 0.03, RZ - 0.04), (RR + 0.03, RZ - 0.03), (RR + 0.03, RZ + 0.005), (RR, RZ + 0.02)], 16, c=gc, hard=50))
    for i in range(6):
        spikelet(gd, polar(i * 60 + 30, RR + 0.01, RZ + 0.01, G), 0.95)
    spire(gd, (G[0], G[1], RZ + RH - 0.01), 0.75)

    # ---- banners
    fx = []
    for i, a in enumerate(flags):
        fl = hang(K, f"flag{i}_", polar(a, PR + 0.03, PZ + 0.03), outward(a), 0.28, 0.52, "lily", ph=i * 0.31, amp=1.0, tail="swallow")
        fx.append(gust(fl, outward(a), 12, i))
    # smaller colours on arms thrust out from the parapet
    for i, sg in enumerate((-1, 1)):
        y, z = -0.12, PZ + 0.06
        x0 = sg * 0.62
        pole(K.ir, (x0, y, z), (sg * 0.93, y, z), 0.016, seg=4, caps=(False, False))
        knob(gd, (sg * 0.94, y, z), 0.03, 4)
        pole(K.ir, (sg * 0.6, y, z - 0.1), (sg * 0.74, y, z), 0.012, seg=3, caps=(False, False))
        fl = hang(K, f"arm{i}_", (sg * 0.83, y, z - 0.01), (0, 1, 0), 0.16, 0.3, "lily", ph=0.2 + i * 0.4, amp=1.6, rod=False, nv=4, nu=2)
        fx.append(gust(fl, (0, 1, 0), 18, i + 3))

    def toll(p, w, u, t):
        e = seg(w, 0.0, 0.3) * (1 - seg(u, 0.4, 0.95))
        p.rot(bl, pitch=28 * e * math.sin(t * TAU * 2.5))

    crew = Crew(T)
    crew.add(Archer, polar(0, 0.385, DECK), "marksman", idle="salute", act="captain", span=(0.0, 0.75),
             cape="#2a50c8", hood="#2448c8", fletch="#ffd040", pad="#e0b040")
    crew.add(Archer, polar(-82, 0.42, DECK), "marksman", idle="test", act="rank", lag=1, span=(0.15, 0.9), hair="#2a1a12", skin="#c88858")
    crew.add(Archer, polar(82, 0.42, DECK), "marksman", idle="eager", act="rank", lag=2, flip=True, span=(0.28, 1.0), hair="#b85a24")
    crew.done(18, 8, dict(bell=("w", 0.1), draw=("w", 0.4), cheer=("u", 0.28)), both(toll, *fx))
    K.emit()
    return T.done(idle=3.6, cuts=[0.4, CUT, DECK - 0.2, DECK + 0.4], style="stone")


# ---------------------------------------------------------------- 3
ELM = ("#22160e", "#46301e", "#6a4c30", "#8e6c46", "#b08e62")
GROVE = ("#3a2a1a", "#5e4630", "#826646", "#a2845c", "#bea276")
LEAVES = ("#0c1c0c", "#142c10", "#1e4014", "#2c5618", "#3e6c1c", "#568424", "#72982c")
LEAVES2 = ("#121e0a", "#1e300e", "#2e4612", "#405c16", "#56721c", "#6e8824", "#8a9c30")
IVORY = ("#a89878", "#cfc2a4", "#e8dec6", "#f6f0de", "#fffaf0")
MOSSROCK = ("#34343a", "#52525a", "#706e70", "#8e8a86", "#aaa498", "#c4bcae")
GALE = ("#4c8a14", "#a0c020", "#e8d040")
RUIN = dict(base="#84786a", warm="#96826a", cool="#74726e", dark="#3a3234", light="#c0b098", mortar="#3e3630")


def greattree():
    T = Tower("archer-3")
    K = Kit(T, stone=RUIN, wood=GROVE, tone=0.5, seed=31)
    wd = K.wd
    rng = np.random.default_rng(7)
    O = (0, 0)
    DECK = 0.96
    DR = 0.7
    G = (0, -0.26)          # axis of the upper trunk
    CZ = DECK + 0.8         # underside of the crown
    CC = (0, -0.16)         # centre of the crown

    # ---- trunk
    def rad(z):
        return float(np.interp(z, [0, 0.15, 0.4, 0.7, DECK, DECK + 0.25, DECK + 0.5, DECK + 0.7, DECK + 0.95],
                               [0.5, 0.45, 0.4, 0.38, 0.27, 0.22, 0.22, 0.27, 0.36]))

    def cen(z):
        return (0.0, G[1] * float(sstep(0.45, DECK + 0.05, z)))
    flare = lambda z, a: 0.3 * max(0.0, 1 - z / 0.5) ** 2 * (0.5 + 0.5 * np.cos(6 * a + 0.4))

    def barkp(t, girth=1.6, ridges=11, seed=3):
        c = bark(t, t.u, t.v, girth, ELM, 0.55, ridges, seed)
        c = c * (0.75 + 0.5 * sstep(0.3, 0.7, noise(t.p * [1, 1, 0.2], 14, seed)))[:, None]
        k = (1 - 0.4 * sstep(DECK - 0.4, DECK - 0.1, t.z) * (t.z < DECK)) * (1 - 0.45 * sstep(CZ - 0.3, CZ + 0.1, t.z))
        moss = sstep(0.55, 0.7, fbm(t.p, 6, 2, 9)) * (1 - sstep(0.1, 0.6, t.z))
        return over(c, "#4e6e1e", moss * 0.6) * k[:, None]
    K.surf(trunk([0.0, 0.12, 0.26, 0.4, 0.55], rad, cen, 18, 6, 0.12, 35, 2, flare), barkp, ao=0.8)
    K.surf(trunk([0.549, 0.68, 0.8, DECK + 0.01], lambda z: rad(z) - 0.002, cen, 18, 6, 0.12, 35, 2, flare), barkp, ao=0.8)
    K.surf(trunk([DECK, DECK + 0.2, DECK + 0.4, DECK + 0.6, DECK + 0.75, DECK + 0.95], lambda z: rad(z) - 0.004, cen, 15, 5, 0.16, 60, 5), barkp, ao=0.8, texel=1.2)

    # ---- roots gripping a mound of rocks
    roots = []
    NR = 7
    for i in range(NR):
        a = i * 360 / NR + 10 + rng.uniform(-7, 7)
        w = rng.uniform(-16, 16)
        L = rng.uniform(0.68, 0.75)
        pts = [polar(a, 0.3, 0.7), polar(a + w * 0.4, 0.42, 0.48), polar(a + w, 0.54, 0.3), polar(a + w * 0.5, 0.64, 0.14), polar(a + w, L, -0.01)]
        roots.append(limbmesh(pts, [0.11, 0.11, 0.085, 0.055, 0.02], 6, 6, seed=i, rough=0.12, twist=60))
        if i % 2 == 0 or i == 3:
            b = a + w + (20 if i % 4 else -20)
            roots.append(limbmesh([pts[2], polar(b, 0.63, 0.15), polar(b + 6, L - 0.02, -0.01)], [0.05, 0.035, 0.012], 4, 4, seed=i + 20))
    # roots that buttress the platform
    for i in range(6):
        a = i * 60 + 30
        c0 = cen(0.6)
        roots.append(limbmesh([polar(a, 0.3, 0.5, c0), polar(a + 6, 0.42, 0.66, c0), polar(a, 0.52, DECK - 0.3), polar(a - 4, 0.6, DECK - 0.22)],
                              [0.09, 0.075, 0.06, 0.04], 5, 5, seed=i + 40))
    K.surf(join(roots), lambda t: barkp(t, 0.5, 5, 4), ao=0.8, texel=0.9)

    rocks = []
    for i in range(NR):
        a = i * 360 / NR + 10 + 180 / NR
        s = rng.uniform(0.14, 0.18)
        rocks.append(rock(polar(a, 0.55, 0), (s, s * 0.9, s * rng.uniform(1.3, 1.8)), rng, 6, rng.uniform(0, 360)))
        if i % 2 == 0:
            rocks.append(rock(polar(a + 12, 0.68, 0), (0.08, 0.07, 0.09), rng, 5, rng.uniform(0, 360)))
        if i % 2:
            rocks.append(rock(polar(a - 6, 0.46, 0.18), (0.13, 0.12, 0.18), rng, 5, rng.uniform(0, 360)))

    def rockp(t):
        v = 0.5 + (fbm(t.p, 7, 3, 2) - 0.5) * 0.7 + 0.15 * t.n[:, 2] - 0.2 * (1 - sstep(0, 0.12, t.z))
        _, _, gap, cid = voro(t.p, 10, 3)
        v = v + (cid - 0.5) * 0.18 - 0.22 * (1 - sstep(0, 0.06, gap))
        c = ramp3(MOSSROCK, v)
        m = sstep(0.6, 0.7, t.n[:, 2] * 0.6 + (fbm(t.p, 8, 2, 5) - 0.5) * 1.6 + 0.1)
        return over(c, ramp3(LEAVES, 0.45 + 0.3 * noise(t.p, 50, 1)), m * 0.9)
    K.surf(join(rocks), rockp, ao=0.8, texel=0.8)

    def earth(t):
        hit, A, X, I, *_ = strokes(t.x, t.y, 22, 3, 1.0, 0.5, 0.0, 3.0)
        return over(ramp3(("#2a2014", "#4a3820", "#5e4a2a"), noise(t.p, 12, 1)), ramp3(LEAVES, 0.3 + 0.3 * I + 0.15 * A), hit * 0.85)
    K.surf(revolve([(0.76, 0.0), (0.62, 0.08), (0.4, 0.24)], 16, rmod=lambda r, z, a, j, i: r * (1 + 0.04 * math.sin(j * 2.3))), earth, texel=0.6)

    sprigs = [sprig(polar(a, r, z), s, rng, 4) for a, r, z, s in
              ((20, 0.7, 0.03, 0.1), (-35, 0.68, 0.06, 0.09), (75, 0.68, 0.05, 0.1), (-100, 0.68, 0.06, 0.1), (140, 0.68, 0.05, 0.1),
               (200, 0.68, 0.05, 0.1), (5, 0.5, 0.36, 0.08), (-60, 0.5, 0.36, 0.08))]
    K.surf(join(sprigs), lambda t: ramp3(LEAVES, 0.6 + 0.3 * (noise(t.p, 20, 4) - 0.3) + 0.2 * t.v), texel=0.7, ao=0.5)

    # ---- ring platform of old stone bound in timber
    K.surf(disc((0, 0, DECK), DR - 0.03, 18), lambda t: flagstones(t, RUIN, 7.0, 1.1), texel=0.8, ao=0.7)
    C = Courses(TAU * DR, 0.11, 0.18, seed=5, z0=DECK - 0.3)
    K.surf(revolve([(0.3, DECK - 0.32), (DR - 0.14, DECK - 0.3), (DR - 0.03, DECK - 0.2), (DR, DECK), (DR - 0.06, DECK + 0.01)], 18, hard=50),
           parapet_paint(C, O, DR, RUIN, gap=0.007, bev=0.02), ao=0.8)
    beamring(wd, O, DR + 0.01, DECK - 0.2, 0.06, 0.06, 18, tone=0.04)
    beamring(wd, O, DR + 0.03, DECK - 0.01, 0.08, 0.06, 18, tone=0.12, inner=True, under=False)
    for i in range(12):
        a = i * 30 + 15
        q = polar(a, DR, 0)
        post_(wd, q[0], q[1], DECK - 0.26, DECK + 0.06, 0.08, 0.02, cheap=True, M=wall_frame(a))

    fx = []
    for i, a in enumerate((-38, 38)):
        fl = hang(K, f"flag{i}_", polar(a, DR + 0.07, DECK + 0.03), outward(a), 0.24, 0.58, "lily", ph=i * 0.4, amp=1.0, cloth=IVORY, tail="point", reach=0.08)
        fx.append(gust(fl, outward(a), 14, i))

    # ---- boughs and crown
    top = V(G[0], G[1], CZ)
    clumps = [((0, CC[1] - 0.03, CZ + 0.36), (0.38, 0.36, 0.3), 0.0, 0.5),
              ((0.0, CC[1], CZ + 0.2), (0.52, 0.48, 0.3), -0.04, 0.3),
              ((0.0, CC[1] + 0.3, CZ + 0.17), (0.36, 0.26, 0.25), 0.0, 0.4)]
    for i in range(7):
        a = i * 360 / 7
        if i == 0:
            continue
        c = polar(a, 0.43, CZ + 0.12 + rng.uniform(-0.02, 0.05), CC)
        s = rng.uniform(0.26, 0.3)
        clumps.append((tuple(c), (s, s, s * 0.92), rng.uniform(-0.04, 0.03), rng.uniform(0, 0.8)))
    for i in range(5):
        a = i * 72 + 36
        clumps.append((tuple(polar(a, 0.28, CZ + 0.33 + rng.uniform(0, 0.05), CC)), (0.26, 0.26, 0.23), 0.0, rng.uniform(0.2, 0.9)))
    crown = Crown(clumps, 4, lobes=4, scale=0.56, flat=0.7)
    T.bone("crown", "root", top - UP * 0.1, top + UP * 0.5)
    S = crown.build(T, LEAVES, LEAVES2, tris=1000, k=0.04, rough=0.035, texel=1.2, tone=-0.02, contrast=0.8, fine=11, group=4.5)
    rebind(S, "crown")
    boughs = []
    for i in range(6):
        a = i * 60 + 30
        boughs.append(limbmesh([polar(a, 0.12, DECK + 0.45, G), polar(a + 8, 0.2, DECK + 0.66, G), polar(a, 0.36, CZ + 0.0, CC), polar(a - 6, 0.52, CZ + 0.1, CC)],
                               [0.1, 0.085, 0.06, 0.03], 5, 4, seed=60 + i))
    K.surf(join(boughs), lambda t: barkp(t, 0.5, 5, 6), ao=0.8, texel=0.8)

    # golden laurel on the brow of the crown
    lau = gold(texel=1.4, bone="crown")
    lau.ao = 0.3
    shape = S.shape()
    ctr = V(CC[0], CC[1], CZ + 0.18)

    def seat(az, el, lift=0.03):
        """Outermost point of the crown seen from its heart."""
        e = math.radians(el)
        d = outward(az) * math.cos(e) + UP * math.sin(e)
        rs = np.linspace(1.0, 0.1, 180)
        P = ctr + rs[:, None] * d
        i = int(np.argmax(shape(P) < 0))
        return ctr + d * (rs[i] + lift), d
    hub = seat(0, 0, 0.03)[0]
    lau.add(revolve([(0, -0.13), (0.08, -0.01), (0.06, 0.06), (0, 0.15)], 4, a0=45, flat=True).xf(None, (0, 0, 0), (1, 0.6, 1)), rotm(-15), hub)
    for s in (-1, 1):
        raw = [seat(s * az, el, 0.015) for az, el in zip(np.linspace(6, 64, 8), np.linspace(-3, 32, 8))]
        # smooth the radius so the bough rides over the lobes
        rr = np.array([np.linalg.norm(p - ctr) for p, _ in raw])
        rr = np.maximum(rr - 0.01, np.convolve(np.pad(rr, 1, mode="edge"), [0.25, 0.5, 0.25], "valid"))
        path = np.array([ctr + d * r for (p, d), r in zip(raw, rr)])
        lau.add(sweep(path, ngon(3, 0.02), scale=[1.2, 0.6], smooth=True))
        for j in range(1, 8):
            p = path[j]; d = norm(path[min(j + 1, 7)] - path[j - 1])
            nrm = norm(p - ctr + V(0, 0.15, 0.15))
            side = norm(np.cross(nrm, d))
            L = 0.16 - 0.008 * j
            for e in (-1, 1):
                lau.add(leaf_at(p, d + side * e * 0.75 + nrm * 0.12, nrm, L, 0.048, 0.5))
        lau.add(leaf_at(path[-1], path[-1] - path[-2], nrm, 0.12, 0.042, 0.5))
    K.more.append(lau)

    def sway(p, t):
        p.rot("crown", 1.2 * wave(t, 0.1), 1.5 * wave(t, 0.35), 1.0 * wave(t, 0.6))
    T.add_move(sway)

    # leaves whirled up around the tree by the volley
    sw = Skin(gloss=0.1, glow=0.25, texel=0.6, ao=0.0)
    whirls = []
    for k in range(2):
        c0 = V(0, -0.05, DECK + 0.2 + 0.25 * k)
        nm = hidden(T, f"whirl{k}", c0)
        whirls.append(nm)
        ms = []
        for i in range(9):
            a = i * 40 + k * 20 + rng.uniform(-10, 10)
            q = polar(a, 0.78 + rng.uniform(-0.05, 0.08), rng.uniform(-0.15, 0.2))
            tg = outward(a + 90)
            ms.append(leaf_at(q, tg + UP * 0.5, outward(a) + UP * 0.6, 0.13, 0.045, 0.4))
        sw.add(join(ms), nm, lambda q, n, uv: ramp3(("#3c7a14", "#8cc028", "#e0d040"), 0.3 + 0.6 * noise(q, 5, 1)), None, c0)
    sw.emit(T)

    def gale(p, w, u, t):
        gather = seg(w, 0.2, 1.0) * (1 - snap(u, 0, 0.1))
        e = jolt(u, 0.1, 0.95)
        p.rot("crown", -3 * gather + 6 * bounce(u, 0, 0.9, 2.0), 3 * bounce(u, 0.05, 0.9, 1.5), 4 * e)
        p.scale("crown", 1 - 0.03 * gather + 0.06 * e * (0.7 + 0.3 * math.sin(u * 20)))
        for k, nm in enumerate(whirls):
            g = seg(w, 0.3 + 0.1 * k, 0.6 + 0.1 * k) * (1 - seg(u, 0.5, 0.75))
            p.scale(nm, max(TINY, g * (1 + 0.1 * u)))
            p.rot(nm, yaw=(t * 300 + 120 * out3(lin(u, 0, 0.8))) * (1 if k == 0 else 0.8))
            p.move(nm, z=-0.2 + 0.2 * seg(w, 0.2, 1) + 0.45 * out3(lin(u, 0, 0.8)))

    crew = Crew(T)
    crew.add(Archer, polar(0, 0.42, DECK), "ranger", idle="scan", act="sky", glow=GALE, span=(0.0, 0.75))
    crew.add(Archer, polar(-82, 0.45, DECK), "ranger", idle="stretch", act="sky", glow=GALE, lean=1, span=(0.15, 0.9), hair="#7a4a20")
    crew.add(Archer, polar(82, 0.45, DECK), "ranger", idle="quiver", act="sky", glow=GALE, lean=1, flip=True, span=(0.28, 1.0), hair="#e0c070", skin="#f0c098")
    crew.done(24, 10, dict(charge=("w", 0.2), draw=("w", 0.3), whoosh=("u", 0.02)), both(gale, *fx))
    K.emit()
    return T.done(idle=4.0, cuts=[0.5, DECK - 0.3, DECK + 0.3, CZ - 0.05], style="tree")


# ---------------------------------------------------------------- 4
BASALT = dict(base="#66646a", warm="#766c62", cool="#5c6070", dark="#26242e", light="#aaa49e", mortar="#28262c")
DUSK = ("#1e1612", "#3a2a20", "#5a4230", "#7a5e44", "#9a7c5a")


def lodge():
    T = Tower("archer-4")
    K = Kit(T, stone=BASALT, wood=DUSK, tone=0.5, seed=41)
    st, wd, ir = K.st, K.wd, K.ir
    rng = np.random.default_rng(11)
    O = (0, 0)
    DECK = 0.98
    DR = 0.7
    S = Skin(gloss=0.25, texel=1.2, ao=0.6)          # bone
    Gl = Skin(gloss=0.3, glow=0.85, texel=1.0, ao=0.0)  # venom

    POT = V(-0.17, 0.25, DECK)
    PR, PH, ORB = 0.155, 0.22, 0.27
    HX, HY0, HY1 = 0.29, -0.6, -0.25                  # the house
    A1 = V(0.45, 0.17, DECK)                         # the cranker
    A2 = POT + V(-0.26, -0.06, 0)                     # the dipper, who circles the cauldron
    K.post.append(glow_spots([(POT + UP * 0.32, 0.75), (V(0, HY1 + 0.1, DECK + 0.25), 0.5)], "#70d020", 0.45))
    st.post.append(grime(0.35, 0.25, "#2a2a24"))

    # ---- footing and drum
    course(st, O, 0.75, 0.0, 0.13, 14, depth=0.2, bev=0.035, a0=5, jit=0.012, lean=0.03, gap=0.012, hv=0.25, skip=lambda a: abs(adiff(a, 0)) < 14)
    course(st, O, 0.68, 0.11, 0.12, 12, depth=0.16, bev=0.03, a0=17, jit=0.01, lean=0.03, gap=0.012, hv=0.25, skip=lambda a: abs(adiff(a, 0)) < 18)
    Z1 = DECK - 0.16
    rad = lambda z: float(np.interp(z, [0.1, 0.45, Z1], [0.63, 0.56, 0.54]))
    C = Courses(TAU * 0.56, 0.12, 0.2, seed=9, z0=0.1)
    CUT = 0.5
    post = [grime(0.4, 0.3, "#2a2a24"), shade_under(Z1, 0.3, 0.4)]
    shell(K, [(rad(z), z) for z in (0.05, 0.3, CUT)], C, 0.56, 20, post=post, gap=0.008, bev=0.022)
    shell(K, [(rad(CUT) - 0.001, CUT), (rad(Z1), Z1)], C, 0.56, 20, post=post, gap=0.008, bev=0.022)

    # ---- gate
    GY = 0.6
    gw, gh, gz = 0.26, 0.44, 0.1
    M = facing((0, 1, 0))
    go = V(0, GY, gz)
    C2 = Courses(2.0, 0.11, 0.17, seed=3, z0=0.0)
    K.surf(prism(arch_pts(gw + 0.2, gh + 0.1 + gz, 6), 0.3, 0.0, z0=-0.3).xf(M, (0, GY, 0)),
           lambda t: masonry(C2, *box_s(t), t.p, BASALT, gap=0.007, bev=0.02), post, ao=0.7)
    voussoirs(st, go, M, gw, gh, thick=0.08, depth=0.06, n=7, jambs=3, bev=0.014, cheap=True, tone=0.08)

    def gate(t):
        q = (t.p - go) @ M
        x, y = q[:, 0], q[:, 1]
        c = planks(x + gw / 12, y, t.p, gw / 6, DUSK, 0.55, seed=3)
        c = c * (0.5 + 0.5 * sstep(0.0, 0.008, np.abs(x)))[:, None]
        # a lozenge of bronze
        d = np.abs(np.abs(x) / 0.08 + np.abs(y - 0.2) / 0.13 - 1)
        d2 = np.abs(x) / 0.035 + np.abs(y - 0.2) / 0.06
        c = over(c, "#b08a48", np.maximum(1 - sstep(0.08, 0.14, d), 1 - sstep(0.9, 1.05, d2)))
        band = (np.abs(y - 0.05) < 0.014) | (np.abs(y - 0.35) < 0.014)
        c = np.where(band[:, None], rgb("#34363f"), c)
        return c * (0.6 + 0.4 * sstep(0.0, 0.05, gw / 2 - np.abs(x)))[:, None]
    K.surf(flatpoly(arch_pts(gw + 0.01, gh + 0.005, 6), 0.01).xf(M, go), gate, texel=1.4)
    stone(st, (0, GY + 0.1, 0.025), (0.4, 0.14, 0.05), bev=0.012, cheap=True, tone=0.1)
    stone(st, (0, GY + 0.04, 0.05), (0.34, 0.1, 0.1), bev=0.012, cheap=True, tone=0.12)
    T.fx("door", (0, GY + 0.1, 0.1))

    # ---- windows glowing from within, buttresses and tusks
    wins = [70, -70, 180]
    for a in wins:
        o = polar(a, rad(0.5) - 0.01, 0.4)
        Mw = facing(outward(a))
        wd.add(prism(arch_pts(0.17, 0.3, 4), 0.06, 0.0, z0=-0.04), Mw, o - UP * 0.03, k=(-0.05,))
        Gl.add(flatpoly(arch_pts(0.1, 0.23, 4), 0.026), "root",
               lambda q, n, uv: over(ramp3(VENOM, 0.15 + 0.5 * (1 - sstep(0, 0.05, np.abs(q[:, 0]))) * (1 - q[:, 1] * 2)), "#14180e",
                                     np.maximum(1 - sstep(0.006, 0.01, np.abs(q[:, 0])), 1 - sstep(0.006, 0.01, np.abs(q[:, 1] - 0.1)))), Mw, o)
    ribs = [38, 105, 142, -38, -105, -142]
    for a in ribs:
        timber(wd, polar(a, 0.65, 0.1), polar(a, 0.565, Z1), 0.11, 0.1, side=outward(a), bev=0.02, tone=-0.05)
        timber(wd, polar(a, 0.56, Z1 - 0.22), polar(a, DR - 0.02, DECK - 0.08), 0.08, 0.08, side=outward(a + 90), cheap=True, tone=-0.05)
        ir.add(cbox((0.065, 0.06, 0.025), 0.0, ("-z", "-y"), edges=False), wall_frame(a), polar(a, 0.61, 0.45))
        tusk(S, polar(a, 0.62, 0.16), outward(a) + UP * 0.2, 0.34, 0.07, 1.1)
    busy = lambda a, z, w, h: abs(adiff(a, 0)) < 30 or any(abs(adiff(a, s)) < 16 for s in wins + ribs)
    wall_tiles(st, C, O, 0.56, 0.2, 0.8, d=0.03, chance=0.6, skip=busy, rad=rad, cut=0.02)
    # stone fangs about the foot
    for a in (24, -24, 124, -124, 162, -162):
        b = polar(a, 0.68, 0.08)
        h = 0.42 if abs(a) < 30 else rng.uniform(0.22, 0.32)
        thorn(st, b, b + outward(a) * 0.03 + UP * h, 0.07 if abs(a) < 30 else 0.06, 4, 0.1)

    # ---- deck
    def floor(t):
        c = flagstones(t, BASALT, 7.0, 1.25)
        # a worn round hearth about the cauldron
        d = np.hypot(t.x - POT[0], t.y - POT[1])
        a = np.arctan2(t.x - POT[0], t.y - POT[1])
        ringc = ramp3(("#2a2830", "#4a4650", "#6a6470"), 0.5 + 0.3 * (noise(t.p, 20, 3) - 0.5) + 0.2 * np.sin(d * 60))
        seg_ = np.abs(((a / TAU * 16) % 1) - 0.5)
        ringc = ringc * (0.7 + 0.3 * sstep(0.0, 0.06, 0.5 - seg_))[:, None]
        c = over(c, ringc, 1 - sstep(ORB + 0.1, ORB + 0.11, d))
        c = over(c, "#5aa018", (1 - sstep(0.006, 0.014, np.abs(d - (ORB + 0.1)))) * 0.7)
        return over(c, "#4c9a14", (1 - sstep(PR, PR + 0.12, d + (noise(t.p, 15, 1) - 0.5) * 0.1)) * 0.6)
    K.surf(disc((0, 0, DECK), DR - 0.03, 20), floor, texel=0.9, ao=0.7)
    C3 = Courses(TAU * DR, 0.1, 0.18, seed=12, z0=Z1)
    K.surf(revolve([(0.54, Z1 - 0.02), (DR - 0.04, DECK - 0.1), (DR, DECK - 0.08), (DR, DECK + 0.015), (DR - 0.05, DECK + 0.015), (DR - 0.06, DECK)], 20, hard=50),
           parapet_paint(C3, O, DR, BASALT, gap=0.007, bev=0.02), ao=0.8)
    beamring(wd, O, DR + 0.025, DECK - 0.04, 0.05, 0.07, 20, tone=0.08)
    for i in range(14):
        a = i * 360 / 14 + 360 / 28
        if abs(adiff(a, 0)) < 15:
            continue
        q = polar(a, DR, 0)
        back_ = abs(adiff(a, 0)) > 115
        hgt = 0.2 if back_ else 0.02
        post_(wd, q[0], q[1], DECK - 0.16, DECK + hgt, 0.08, 0.05, cheap=True, M=wall_frame(a))
        if back_:
            thorn(ir, q + UP * (DECK + hgt), q + UP * (DECK + hgt + 0.1), 0.045)
    # great tusks sweeping out from under the rim
    for a in (55, 100, 140, 180, -55, -100, -140):
        big = abs(a) > 120
        tusk(S, polar(a, DR - 0.03, DECK - 0.12), outward(a) - UP * 0.1, 0.34 if big else 0.26, 0.065 if big else 0.055, 0.8 if big else 0.4)

    # ---- the serpent skull over the gate
    head, jaw = serpent_skull(T, S, Gl, (0, 0.64, DECK - 0.15), 1.1, 24)

    # ---- the house
    EZ, RH = DECK + 0.62, 0.56
    RW, RY0, RY1 = HX + 0.14, HY0 - 0.1, HY1 + 0.1
    roof = gable(K, 0, RY0, RY1, RW, EZ - 0.1, RH + 0.1, rows=5, sag=0.06, lift=0.07)
    WZ = roof(HX, (HY0 + HY1) / 2) - 0.05
    boards = lambda t: planks(t.x + t.y, t.z, t.p, 0.08, DUSK, 0.5, seed=4)
    dw, dh = 0.28, 0.44
    K.surf(arch_wall(-HX, HX, DECK, WZ, dw, dh, n=6, y=HY1), boards, ao=0.7)
    K.surf(wallbox(-HX, HX, HY0, HY1, DECK, WZ, "blr", cell=1), boards, ao=0.7)
    K.surf(arch_tunnel(dw, dh, HY1 - 0.16, HY1, n=6, z0=DECK), lambda t: over(col("#1a1612", len(t.x)), "#3a6a14", sstep(HY1, HY1 - 0.16, t.y) * 0.8), texel=0.5)
    Gl.add(flatpoly(arch_pts(dw, dh, 6), 0.0), "root",
           lambda q, n, uv: over(over(col("#0c1408", len(q)), ramp3(VENOM, 0.5 - q[:, 1]), (1 - sstep(0.0, 0.3, np.hypot(q[:, 0] * 1.5, q[:, 1]))) * 0.8), "#90d030",
                                 (1 - sstep(0.12, 0.2, cells(q, 30, 3)[0])) * 0.9),
           M, (0, HY1 - 0.16, DECK))
    for y, f in ((HY1, 1), (HY0, -1)):
        out_ = [(-HX, -0.02), (HX, -0.02)] + [(x, max(roof(x, y) - 0.02 - WZ, 0.0)) for x in np.linspace(HX, -HX, 7)]
        K.surf(flatpoly(out_).xf(facing((0, f, 0)), (0, y, WZ)), boards, ao=0.7)
        # frame
        yy = y + f * 0.015
        timber(wd, (-HX, yy, DECK + dh + 0.06), (HX, yy, DECK + dh + 0.06), 0.06, 0.05, side=(0, f, 0), cheap=True, tone=0.1)
        timber(wd, (0, yy, DECK + dh + 0.06), (0, yy, roof(0, y) - 0.05), 0.05, 0.05, side=(0, f, 0), cheap=True, tone=0.1)
        for sg in (-1, 1):
            timber(wd, (0, yy, WZ + 0.08), (sg * 0.16, yy, roof(0.16, y) - 0.06), 0.04, 0.04, side=(0, f, 0), cheap=True, tone=0.15)
            if f < 0:
                timber(wd, (sg * HX, yy, DECK + 0.05), (0, yy, DECK + dh), 0.05, 0.04, side=(0, f, 0), cheap=True)
    for sg in (-1, 1):
        for y in (HY0, HY1):
            timber(wd, (sg * HX, y, DECK), (sg * HX, y, WZ), 0.09, 0.09, bev=0.02, tone=0.05)
        timber(wd, (sg * (dw / 2 + 0.03), HY1 + 0.01, DECK), (sg * (dw / 2 + 0.03), HY1 + 0.01, DECK + dh + 0.06), 0.06, 0.06, cheap=True, tone=0.1)
        x = sg * (HX + 0.012)
        timber(wd, (x, HY0, DECK + 0.3), (x, HY1, DECK + 0.3), 0.06, 0.04, side=(sg, 0, 0), cheap=True, tone=0.1)
        timber(wd, (x, HY0 + 0.04, DECK + 0.03), (x, HY1 - 0.04, DECK + 0.28), 0.05, 0.035, side=(sg, 0, 0), cheap=True)
        timber(wd, (x, HY1 - 0.04, DECK + 0.32), (x, HY0 + 0.04, WZ - 0.02), 0.05, 0.035, side=(sg, 0, 0), cheap=True)
        # tusks curling about the doorway
        tusk(S, (sg * 0.22, HY1 + 0.02, DECK + dh + 0.08), (-sg * 0.2, 0.12, -1), 0.2, 0.045, 0.5, up=(-sg, 0.0, 0))
    # barge boards and ridge
    for y in (RY0, RY1):
        for sg in (-1, 1):
            pts = [V(sg * RW * a, y, roof(sg * RW * a, y) - 0.01) for a in np.linspace(1.04, 0, 6)]
            wd.add(sweep(pts, rect(0.05, 0.08), up=(0, 1, 0), caps=(True, False)), None, (0, 0, 0), k=(0.0,), world=True)
            tusk(S, pts[0], (sg, 0.3 if y > -0.3 else -0.3, 0.1), 0.28, 0.065, 0.8)
    rp = [V(0, y, roof(0, y) + 0.01) for y in np.linspace(RY0 - 0.04, RY1 + 0.04, 6)]
    wd.add(sweep(rp, rect(0.08, 0.08, 0.02), caps=(True, True)), None, (0, 0, 0), k=(0.05,), world=True)
    tusk(S, rp[-1] - V(0, 0.05, 0.02), (0, 1, 0.6), 0.3, 0.07, 0.7, k=5)
    tusk(S, rp[0] + V(0, 0.05, -0.02), (0, -1, 0.6), 0.24, 0.06, 0.7)
    for sg in (-1, 1):
        for y, a, L in ((-0.3, 0.66, 0.26), (-0.55, 0.66, 0.22)):
            b = V(sg * RW * a, y, roof(sg * RW * a, y) - 0.03)
            tusk(S, b, (sg, 0, 0.6), L, 0.06, 0.7)
    for y in (-0.34, -0.52):
        thorn(ir, (0, y, roof(0, y) + 0.03), (0, y - 0.03, roof(0, y) + 0.17), 0.035)

    # stores tucked behind the house
    quiver_barrel(K, (0.45, -0.36, DECK), 0.07, 0.16, n=4, fletch="#a0d030")
    crate(K, (-0.45, -0.42, DECK), 0.075, 25)

    # ---- the cauldron
    top = cauldron(K, Gl, POT, PR, PH, drips=(-30, 60, 200))
    T.fx("glow", top + UP * 0.08, 1.2)
    T.fx("fizz", top + UP * 0.02, 1.0)
    # a heap of froth that heaves
    T.bone("froth", "root", top, top + UP * 0.1)
    froth = [blob((x, y, 0.0), (r, r, r * 0.8), 6, 2) for x, y, r in ((0, 0, 0.055), (0.06, 0.03, 0.04), (-0.05, 0.04, 0.042), (-0.02, -0.06, 0.04))]
    Gl.add(join(froth), "froth", venom, None, top)
    bubs = []
    for i in range(3):
        b = top + polar(i * 120 + 30, 0.06, 0)
        nm = f"bub{i}"
        T.bone(nm, "root", b)
        Gl.add(blob((0, 0, 0), 0.04 - 0.006 * i, 6, 2), nm, lambda q, n, uv: ramp3(VENOM, 0.6 + 8 * q[:, 2] + 4 * q[:, 0]), None, b)
        bubs.append(nm)
    sp = hidden(T, "splash", top)
    Gl.add(splash_mesh(0.15, 0.2, 6, 5), sp, lambda q, n, uv: ramp3(VENOM, 0.95 - q[:, 2] * 2.5), None, top)

    def idle(p, t):
        p.scale("froth", 1 + 0.08 * wave(t, 0, 4))
        p.rot("froth", yaw=20 * wave(t, 0, 1))
        for i, nm in enumerate(bubs):
            u = (t * 3 + i / 3) % 1.0
            p.move(nm, 0.03 * math.sin(u * 6 + i), 0.02 * math.cos(u * 5 + i), 0.32 * u)
            p.scale(nm, max(TINY, arc(u) ** 0.6 * (1.2 if u < 0.9 else 0.3)))
        p.turn(jaw, (1, 0, 0), 26 + 5 * wave(t, 0, 2))
        p.rot(head, pitch=1.5 * wave(t, 0.2))
    T.add_move(idle)

    def erupt(p, w, u, t):
        g = seg(w, 0, 1) * (1 - snap(u, 0, 0.1))
        e = jolt(u, 0.1, 0.9)
        p.scale("froth", 1 + 0.3 * g + 0.5 * e + 0.1 * math.sin(t * 40) * (g + e))
        p.move("froth", z=0.03 * g + 0.04 * e)
        s_ = snap(u, 0, 0.12) * (1 - fall(u, 0.15, 0.6)) if 0 < u < 0.6 else 0
        p.scale(sp, max(TINY, 1.1 * s_))
        p.rot(sp, yaw=90 * u)
        p.move(sp, z=0.05 * arc(lin(u, 0, 0.6)))
        # the skull gapes and snaps
        gape = 18 * seg(w, 0.1, 0.9) * (1 - snap(u, 0, 0.08))
        p.turn(jaw, (1, 0, 0), gape - 22 * e + 12 * abs(bounce(u, 0.08, 0.7, 2)))
        p.rot(head, pitch=-8 * g + 6 * e)

    S.emit(T); Gl.emit(T)
    crew = Crew(T)
    crew.add(Hunter, A1, "hunter", idle="scan", act="crank", flip=True, span=(0.0, 0.8))
    crew.add(Hunter, A2, "hunter", idle="admire", act="dip", span=(0.15, 1.0), vat=(0.26, 0.06, top[2] - DECK + 0.01, PR), hood="#5c5a66", hood2="#30303a", tunic="#7a6a40", trim="#b8c848")
    crew.done(24, 7, dict(draw=("w", 0.2), crank=("u", 0.22), bubble=("u", 0.43), load=("u", 0.82)), erupt)
    K.emit()
    return T.done(idle=4.0, cuts=[0.25, CUT, DECK - 0.2, DECK + 0.4], style="stone")
