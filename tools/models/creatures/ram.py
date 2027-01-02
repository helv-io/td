"""Siege Ram: a wheeled timber engine with a spiked shingle roof and a
suspended log that ends in an iron ram's head."""
from kit import *
from kit.beasts import *

WOOD, WOOD_D, WOOD_L = "#6a4428", "#2a180e", "#a87c54"
SHAKE, SHAKE_D, SHAKE_L = "#66402a", "#26150e", "#9a7050"
IRON, IRON_D, IRON_L = "#544c48", "#221e1e", "#9a8e84"

R = 0.18               # wheel radius
Y0, Y1 = -0.66, 0.24   # rear and front of the frame
HW = 0.29              # half width of the frame
WX = 0.385             # wheels
WY = (0.06, -0.48)
LZ, LR = 0.53, 0.135   # log axis height and radius
EZ, RZ, EX = 0.74, 1.04, 0.43   # eaves and ridge


def build():
    m = Model("ram", unit=1.0, tex=512, height=1.1, ao_reach=0.18)
    B = Batch(m)
    rng = np.random.default_rng(7)
    yc = (Y0 + Y1) / 2

    # ------------------------------------------------------------ skeleton
    m.bone("body", "root", (0, yc, 0.24), (0, yc + 0.2, 0.24), upper=1.0)
    wheels = []
    for i, y in enumerate(WY):
        m.bone(f"wheel{i}.R", "root", (WX, y, R), (WX + 0.1, y, R), upper=0.0, sym=True)
        wheels += [f"wheel{i}.R", f"wheel{i}.L"]
    m.bone("side.R", "body", (HW, yc, 0.36), (HW, yc, 0.7), sym=True)
    GZ = 0.775
    m.bone("front", "body", (0, Y1 - 0.04, GZ), (0, Y1 - 0.04, 0.95))
    m.bone("back", "body", (0, Y0 + 0.04, GZ), (0, Y0 + 0.04, 0.95))
    m.bone("ridge", "body", (0, yc, RZ), (0, yc + 0.2, RZ))
    slope = norm(V(EX, 0, EZ - RZ)); SL = math.hypot(EX, RZ - EZ)
    rn = V(-slope[2], 0, slope[0])   # outward normal of the right slope
    onroof = lambda s, y, h=0.0: V(0, y, RZ) + slope * s + rn * h
    RY0, RY1 = Y0 - 0.07, Y1 + 0.07
    YM = (RY0 + RY1) / 2
    for nm, y in (("roofA", (YM + RY1) / 2), ("roofB", (RY0 + YM) / 2)):
        c = onroof(SL * 0.5, y)
        m.bone(nm + ".R", "ridge", c, c + slope * 0.2, sym=True)
    m.bone("log", "body", (0, 0.05, LZ), (0, 0.4, LZ))
    HC = V(0, 0.84, LZ + 0.03)
    m.bone("head", "log", HC - V(0, 0.12, 0.02), HC + V(0, 0.2, 0))
    HANG = (0.06, -0.40)
    AZ = 0.90
    for i, y in enumerate(HANG):
        m.bone(f"rope{i}", "body", (0, y, AZ), (0, y, LZ + LR))

    # ------------------------------------------------------------ materials
    wood = woodmat(WOOD, WOOD_D, WOOD_L, var=0.15, f=0.8, ao=0.45, amt=1.3, cracks=0.7)
    woodin = woodmat("#4a3020", "#1e120c", "#7a5638", var=0.1, ao=0.6, texel=0.4)
    ik = dict(rusting=0.3, metal=0.3, gloss=0.4, rust="#6e3e22")
    iron = ironmat(IRON, IRON_D, IRON_L, ao=0.5, **ik)
    ironr = metalmat(IRON, IRON_D, IRON_L, ao=0.5, **ik)
    horn = hornmat("#4a3828", "#9a7e5e", "#cbb896", rings=5, depth=0.25)
    studs = lambda *s: rivets(s, 0.015, "#8e8074", light="#d8c8b0")
    nails = rivets([(0.5, 0.08), (0.5, 0.92)], 0.012, "#80746a", light="#c8b8a0")
    DOWN = [(0, 0, -1)]

    # ------------------------------------------------------------ chassis
    for y in WY:
        B.put(timber((-WX, y, R), (WX, y, R), 0.032, 0.032, caps=(False, False), hide=DOWN), "body", woodin)
    B.put(timber((0.17, Y0 - 0.05, 0.235), (0.17, Y1 + 0.07, 0.235), 0.05, 0.05, bev=0.014, bev_top=True, hide=DOWN), "body", wood, sym=True)
    for y, d in ((Y1, 1), (Y0, -1)):
        B.put(timber((-HW - 0.04, y, 0.235), (HW + 0.04, y, 0.235), 0.05, 0.055, bev=0.015, bev_top=True, extra=nails, hide=DOWN), "body", wood)
        B.put(crate((0.17, y, 0.235), (0.058, 0.058, 0.063), 1, extra=studs((0.5, 0.5)), only=(0, d, 0), hide=DOWN + [(0, -d, 0)]), "body", iron, sym=True)
    B.put(crate((0, yc, 0.28), (HW - 0.02, (Y1 - Y0) / 2, 0.015), 1, boards=5), "body", woodin)
    B.put(timber((HW + 0.01, Y0 - 0.08, 0.355), (HW + 0.01, Y1 + 0.08, 0.355), 0.05, 0.052, bev=0.015,
                 extra=studs((0.5, 0.17), (0.5, 0.33), (0.5, 0.67), (0.5, 0.83)), only=(1, 0, 0)), "body", wood, sym=True)
    B.put(timber((HW - 0.01, Y0 + 0.04, 0.28), (HW - 0.01, Y1 - 0.04, 0.28), 0.025, 0.035, hide=DOWN + [(-1, 0, 0), (0, 0, 1)], caps=(False, False)), "body", wood, sym=True)
    for y in (Y0 - 0.035, Y1 + 0.035):
        B.put(crate((HW + 0.012, y, 0.355), (0.058, 0.032, 0.06), 1, extra=studs((0.5, 0.5)), only=(1, 0, 0), caps=(False, False), hide=DOWN), "body", iron, sym=True)

    # ------------------------------------------------------------ side walls
    for y, d in ((Y0 + 0.04, -1), (Y1 - 0.04, 1)):
        B.put(timber((HW, y, 0.38), (HW - 0.012, y, 0.84), 0.055, 0.055, up=(1, 0, 0), bev=0.014, caps=(False, False),
                     extra=studs((0.5, 0.18), (0.5, 0.7)), only=[(1, 0, 0), (0, d, 0)]), "side.R", wood, sym=True)
    # planks below, an open band above where the hanging log shows
    B.put(timber((HW - 0.005, Y0 + 0.08, 0.485), (HW - 0.005, Y1 - 0.08, 0.485), 0.02, 0.085, caps=(False, False), boards=2,
                 hide=DOWN + [(0, 0, 1)], extra=nails), "side.R", wood, sym=True)
    B.put(timber((HW + 0.005, Y0 + 0.08, 0.585), (HW + 0.005, Y1 - 0.08, 0.585), 0.035, 0.025, bev=0.01, bev_top=True, caps=(False, False), hide=DOWN), "side.R", wood, sym=True)
    B.put(timber((HW, Y0 - 0.04, 0.80), (HW, Y1 + 0.04, 0.80), 0.045, 0.04), "side.R", wood, sym=True)
    for y, d in ((Y0 + 0.08, 1), (Y1 - 0.08, -1)):
        B.put(timber((HW, y, 0.60), (HW, y + 0.16 * d, 0.77), 0.026, 0.028, up=(1, 0, 0), caps=(False, False)), "side.R", wood, sym=True)
    B.put(timber((HW, yc, 0.60), (HW, yc, 0.77), 0.035, 0.03, up=(1, 0, 0), caps=(False, False)), "side.R", wood, sym=True)

    # braces and iron straps over the planks
    for y, d in ((Y0 + 0.10, 1), (Y1 - 0.10, -1)):
        B.put(timber((HW + 0.022, y, 0.42), (HW + 0.022, y + 0.26 * d, 0.555), 0.024, 0.012, up=(1, 0, 0), caps=(False, False), hide=[(-1, 0, 0)], tone=0.08), "side.R", wood, sym=True)
    for y in (yc,):
        B.put(crate((HW + 0.03, y, 0.50), (0.022, 0.035, 0.11), 2, up=(1, 0, 0), extra=studs((0.5, 0.25), (0.5, 0.8)), only=(1, 0, 0), hide=[(-1, 0, 0)]), "side.R", iron, sym=True)
        B.put(crate((HW + 0.064, y, 0.355), (0.008, 0.035, 0.065), 2, up=(1, 0, 0), extra=studs((0.5, 0.5)), only=(1, 0, 0), hide=[(-1, 0, 0)]), "body", iron, sym=True)

    # ------------------------------------------------------------ gables
    for bn, y, d in (("front", Y1 - 0.04, 1), ("back", Y0 + 0.04, -1)):
        B.put(timber((-HW, y + 0.012 * d, GZ), (HW, y + 0.012 * d, GZ), 0.045, 0.038, bev=0.012, caps=(False, False),
                     extra=studs((0.5, 0.18), (0.5, 0.39), (0.5, 0.61), (0.5, 0.82)), only=(0, d, 0)), bn, wood)
        tri = [(-0.27, GZ + 0.03), (0.27, GZ + 0.03), (0.0, RZ - 0.02)]
        B.put(plate(tri, (0, y - 0.015 * d, 0), (-d, 0, 0), (0, 0, 1), 0.03, sides=False, boards=5, tone=-0.15), bn, wood)
        B.put(timber((0, y + 0.022 * d, GZ + 0.03), (0, y + 0.022 * d, RZ - 0.05), 0.035, 0.016, up=(0, d, 0), caps=(False, False), hide=[(0, -d, 0)],
                     extra=studs((0.5, 0.4)), only=(0, d, 0)), bn, wood)

    B.put(timber((-HW + 0.03, Y0 + 0.02, 0.325), (HW - 0.03, Y0 + 0.02, 0.325), 0.02, 0.045, caps=(False, False), hide=DOWN, extra=nails), "body", wood)
    B.put(timber((-HW + 0.03, Y1 - 0.03, 0.315), (HW - 0.03, Y1 - 0.03, 0.315), 0.03, 0.035, caps=(False, False), hide=DOWN, extra=nails), "body", wood)

    # ------------------------------------------------------------ roof
    rows = 4
    STEP = (SL - 0.01) / rows

    def shakecol(t):
        b = Boards(t)
        g = grain(b.x, b.y, b.seed, 1.2)
        k = 0.48 + b.tone + (b.seed - 0.5) * 0.34 + g * 0.3
        u = (b.l - b.y) / STEP   # 0 at the butt, 1 where the next course covers it
        k = k + 0.1 - 0.22 * sstep(0.0, 1.0, u) - 0.3 * sstep(0.75, 1.0, u)
        k = k + sstep(0.018, 0.004, b.l - b.y) * 0.22
        k = k - sstep(0.016, 0.0, b.ex) * 0.35
        # a split up from the butt
        sx = b.w * (0.3 + 0.4 * hash1(np.floor(b.seed * 977), 2))
        k = k - sstep(0.006, 0.001, np.abs(b.x - sx)) * sstep(0.7, 0.1, u) * 0.5 * (hash1(np.floor(b.seed * 977), 3) < 0.6)
        k = np.where(b.kind == 2, 0.6 + g * 0.2 - 0.3 * (1 - b.y / b.l), k)
        k = np.where(b.kind == 1, 0.15, k)
        c = ramp3(SHAKE_D, SHAKE, SHAKE_L, k)
        hue = hash1(np.floor(b.seed * 991), 4)
        c = over(c, c.mean(1, keepdims=True) * [1.1, 1.0, 0.9], (hue > 0.75) * 0.5)
        return over(c, c * [1.1, 0.92, 0.88], (hue < 0.25) * 0.7)
    shakes = stuff(shakecol, "wood", 1.1, 0.4)

    for nm, ya, yb in (("roofA", YM, RY1 - 0.04), ("roofB", RY0 + 0.04, YM)):
        bn = nm + ".R"
        B.put(timber(onroof(SL * 0.5 + 0.01, ya, -0.012), onroof(SL * 0.5 + 0.01, yb, -0.012), SL * 0.5, 0.012, up=rn, boards=4), bn, woodin, sym=True)
        for side in (1, -1):
            ms = []
            for rI in range(rows):
                s1 = SL + 0.035 - rI * STEP
                s0 = max(s1 - STEP * 1.5, 0.02) if rI < rows - 1 else 0.0
                n = 4 if (rI + (nm == "roofB")) % 2 else 3
                cuts = np.linspace(ya, yb, n + 1)
                cuts[1:-1] += rng.uniform(-0.02, 0.02, n - 1)
                for c0, c1 in zip(cuts, cuts[1:]):
                    cut = list(rng.uniform(-0.018, 0.018, 3))
                    q = rng.random()
                    if q < 0.3: cut[1] -= 0.03
                    elif q < 0.5: cut[int(rng.integers(2)) * 2] -= 0.035
                    ms.append(shingle(onroof(s0, (c0 + c1) / 2, 0.0), (0, 1, 0), slope, rn, c1 - c0 - 0.006, s1 - s0,
                                      0.04 + rng.uniform(-0.006, 0.01), 0.04, cut, rng.uniform(0.3, 0.7), rng.random(), skew=rng.uniform(-0.008, 0.008)))
            g = join(ms)
            B.put(g if side > 0 else g.mirrored(), bn if side > 0 else other(bn), shakes)
        y = RY1 - 0.02 if nm == "roofA" else RY0 + 0.02
        B.put(timber(onroof(-0.01, y, 0.02), onroof(SL + 0.06, y, 0.02), 0.045, 0.05, up=rn, bev=0.014, caps=(False, True),
                     extra=studs((0.5, 0.3), (0.5, 0.55)), only=(0, 1 if nm == "roofA" else -1, 0)), bn, wood, sym=True)
        B.put(timber(onroof(SL * 0.66, y, 0.02), onroof(SL * 0.78, y, 0.02), 0.053, 0.058, up=rn, caps=(False, False)), bn, iron, sym=True)
        base = onroof(SL * 0.93, y, 0.055)
        d = norm(rn + V(0.9, 0, -0.2))
        B.put(tusk(base - d * 0.02, d, 0.19, 0.05, (-0.3, 0, 1.3), 6, 5), bn, horn, sym=True)
        B.put(on_axis(revolve([(0.062, -0.01), (0.055, 0.035), (0.035, 0.04)], 6), base - d * 0.01, d), bn, ironr, sym=True)
        sp = onroof(SL * (0.45 if nm == "roofA" else 0.55), (ya + yb) / 2 + (0.02 if nm == "roofA" else -0.02), 0.02)
        B.put(tusk(sp, rn + V(0.3, 0, -0.1), 0.15, 0.046, (-0.4, -0.3, 1.2), 5, 4), bn, horn, sym=True)

    B.put(timber((0, RY0 - 0.05, RZ + 0.015), (0, RY1 + 0.06, RZ + 0.015), 0.055, 0.055, bev=0.016), "ridge", wood)
    for y in (RY0 - 0.015, RY1 + 0.025, yc):
        B.put(crate((0, y, RZ + 0.015), (0.064, 0.032, 0.064), 1, extra=studs((0.5, 0.5)), caps=(False, False)), "ridge", iron)
    d = norm((0, 1, 0.35))
    B.put(tusk((0, RY1 + 0.05, RZ + 0.02), d, 0.26, 0.07, (0, -0.7, 1.3), 7, 5), "ridge", horn)
    B.put(on_axis(revolve([(0.082, -0.02), (0.076, 0.04), (0.05, 0.045)], 7), (0, RY1 + 0.06, RZ + 0.025), d), "ridge", ironr)
    B.put(tusk((0, RY0 - 0.03, RZ + 0.03), (0, -1, 0.5), 0.18, 0.05, (0, 0.6, 1.2), 6, 4), "ridge", horn)
    for y in (yc + 0.26, yc, yc - 0.26):
        B.put(tusk((0, y, RZ + 0.05), (0, 0.1, 1), 0.15 if y == yc else 0.13, 0.046, (0, -0.8, 0.2), 5, 4), "ridge", horn)
    for y in HANG:
        B.put(timber((0, y, AZ - 0.015), (0, y, RZ - 0.03), 0.03, 0.03, up=(0, 1, 0), caps=(True, False)), "ridge", iron)

    # ------------------------------------------------------------ wheels
    def wloc(t):
        q = symp(t.p)
        cy = np.where(q[:, 1] > (WY[0] + WY[1]) / 2, WY[0], WY[1])
        return q - np.stack([np.full_like(cy, WX), cy, np.full_like(cy, R)], 1)

    def wheelwood(t):
        q = wloc(t)
        y, z = q[:, 1], q[:, 2]
        bw = 0.08
        bi = np.floor((y + 0.04) / bw); bx = (y + 0.04) - bi * bw
        sd = hash1(bi, 3)
        k = 0.55 + (sd - 0.5) * 0.3 + grain(bx, z + 1, sd, 1.1) * 0.3
        c_ = ramp3(WOOD_D, "#7c5230", WOOD_L, k)
        c_ = over(c_, "#1e120a", sstep(0.008, 0.003, np.minimum(bx, bw - bx)))
        rr = np.hypot(y, z)
        c_ = over(c_, "#1e120a", sstep(R * 0.6, R * 0.76, rr) * 0.55)
        for a in np.radians([20, 110, 200, 290]):
            c_ = rivet(y - math.cos(a) * R * 0.56, z - math.sin(a) * R * 0.56, 0.017, c_, "#8e8074", light="#d8c8b0")
        return c_
    ww = stuff(wheelwood, "wood", 1.2, 0.4)

    def tirepost(t, col):
        q = wloc(t)
        a = np.arctan2(q[:, 2], q[:, 1]); rr = np.hypot(q[:, 1], q[:, 2])
        sg = (a / (2 * math.pi) * 5) % 1
        col = over(col, "#1a1412", sstep(0.025, 0.008, np.minimum(sg, 1 - sg)) * 0.8)
        col = over(col, IRON_L, sstep(R * 0.95, R, rr) * 0.35 * (np.abs(t.n[:, 0]) > 0.7))
        face = np.abs(t.n[:, 0]) > 0.7
        da = (sg - 0.5) / 5 * 2 * math.pi * rr
        c2 = rivet(da, rr - R * 0.87, 0.013, col, "#9a8c80", light="#e0d0b8")
        c3 = rivet(da, q[:, 0], 0.016, col, "#9a8c80", light="#e0d0b8")
        return np.where(face[:, None], c2, c3)
    tire = metalmat(IRON, IRON_D, IRON_L, post=tirepost, lift=0.0, texel=1.2, ao=0.4, **ik)

    tw = 0.05
    ri = R * 0.75
    disc = revolve([(ri, tw * 0.72), (0, tw * 0.72)], 16)
    inner = revolve([(0, -tw), (R, -tw)], 16)
    rim = revolve([(R, -tw), (R, tw - 0.012), (R - 0.012, tw), (ri, tw), (ri, tw * 0.72)], 16)
    hub = revolve([(0.066, tw * 0.6), (0.06, tw + 0.025), (0.042, tw + 0.03), (0.038, tw + 0.058), (0, tw + 0.07)], 8)
    for i, y in enumerate(WY):
        c = V(WX, y, R); bn = f"wheel{i}.R"
        for g, mt in ((disc, ww), (inner, ww), (rim, tire), (hub, ironr)):
            B.put(g.xf(WHEEL, c), bn, mt, sym=True, texel=0.5 if g is inner else None)

    # ------------------------------------------------------------ log
    LA, LB = -0.60, 0.76

    def bark(t):
        a = np.arctan2(t.x, t.z - LZ)
        x = a * LR
        g = grain(x, t.y, 0.3, 0.8)
        fur = np.abs(n2(x * 24, t.y * 2.5, 1, 5) - 0.5)
        k = 0.5 + g * 0.4 - sstep(0.1, 0.0, fur) * 0.4 + 0.12 * t.n[:, 2]
        c = ramp3(WOOD_D, "#70462a", WOOD_L, k)
        e = t.n[:, 1] < -0.7
        rr = np.hypot(t.x, t.z - LZ)
        ce = ramp3(WOOD_D, "#8a6440", WOOD_L, 0.5 + 0.2 * np.sin(rr * 200) - sstep(LR * 0.75, LR, rr) * 0.4)
        return np.where(e[:, None], ce, c)
    LOGF = np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]])   # local z -> +y
    onlog = lambda g, y: g.xf(LOGF, (0, y, LZ))
    wob = lambda a, i: 1 + 0.02 * np.sin(a * 3 + i)
    B.put(onlog(revolve([(0, 0), (LR * 0.85, 0), (LR * 0.96, 0.03), (LR, 0.6), (LR * 1.04, LB - LA)], 12, wob=wob), LA), "log", stuff(bark, "wood", 1.0, 0.5))

    COLLARS = ((HANG[1], 0.035, 0.018), (HANG[0], 0.035, 0.018), (0.42, 0.06, 0.03), (0.565, 0.022, 0.016))

    def collarpost(t, c):
        for y, w, th in COLLARS:
            c = over(c, IRON_L, sstep(w * 0.55, w * 0.85, np.abs(t.y - y)) * (np.abs(t.y - y) < w * 1.2) * 0.4)
        return c
    collar = metalmat(IRON, IRON_D, IRON_L, post=collarpost, **ik)
    bright = metalmat("#8a7c70", IRON, "#d0c0a8", rusting=0, metal=0.3, ao=0.2)
    for y, w, th in COLLARS:
        rr = LR * (0.97 + 0.06 * (y - LA) / (LB - LA)) + 0.004
        prof = [(rr - 0.01, -w), (rr + th, -w * 0.8), (rr + th, w * 0.8), (rr - 0.01, w)]
        B.put(onlog(revolve(prof, 12, hard=30), y), "log", collar)
        if th > 0.02:
            for a in np.radians(np.arange(0, 360, 45) + 22.5):
                d = V(math.sin(a), 0, math.cos(a))
                B.put(stud(V(0, y, LZ) + d * (rr + th), d, 0.024, 0.028, up=(0, 1, 0)), "log", bright)

    def chainc(t):
        s = (t.v * 6) % 1.0
        alt = (np.floor(t.v * 6) % 2)
        u = np.abs(((t.u * 2 + alt * 0.5) % 1) - 0.5)
        k = 0.25 + 0.7 * np.sin(s * math.pi) * (1 - u)
        return ramp3(IRON_D, "#7a7068", "#c0b0a0", k)
    chainm = stuff(chainc, "metal", 1.5, 0.3, metal=0.3, gloss=0.4)
    for i, y in enumerate(HANG):
        for sx in (1, -1):
            a, b = V(sx * 0.012, y, AZ), V(sx * 0.10, y, LZ + 0.10)
            g = sweep([a, lerp(a, b, 0.5), b], 0.02, 4, phase=45)
            w = np.clip((AZ - g.v[:, 2]) / (AZ - b[2]), 0, 1)
            m.add(g, {f"rope{i}": 1 - w, "log": w}, chainm, texel=1.5, ao=0.3)

    # ------------------------------------------------------------ iron ram's head
    S_ = 1.15
    TILT = rotm(20)
    A = lambda x, y, z: HC + TILT @ (V(x, y, z) * S_)
    Dv = lambda x, y, z: TILT @ V(x, y, z)
    loc = lambda P: ((symp(P) - HC) @ TILT) / S_
    HD, HM, HL = "#221e1e", "#584c44", "#a08e7c"
    E = {}
    UP = Dv(0, 0, 1)

    def headc(t):
        q = loc(t.p)
        x, y, z = q[:, 0], q[:, 1], q[:, 2]
        d1, gp, cid = cells(t.p, 20, 3)
        k = 0.46 + (fbm(t.p, 9, 3, 4) - 0.5) * 0.55 + (cid - 0.5) * 0.14 + (0.45 - d1) * 0.3 + 0.14 * t.n[:, 2]
        k = k - sstep(0.06, 0.0, gp) * 0.1
        # a forged plate down the nose, in overlapping bands
        pw = 0.05 - 0.08 * np.maximum(y - 0.1, 0)
        pl = sstep(pw + 0.004, pw - 0.004, x) * sstep(0.0, 0.04, z + 0.3 * (y - 0.1)) * sstep(0.235, 0.225, y)
        band_ = (y * 18) % 1
        k = k + pl * (0.08 + (band_ - 0.5) * 0.35)
        k = k - sstep(0.008, 0.0, np.abs(x - pw)) * sstep(0.0, 0.04, z + 0.3 * (y - 0.1)) * sstep(0.235, 0.225, y) * 0.35
        c = ramp3(HD, HM, HL, k)
        c = over(c, "#7a4428", sstep(0.56, 0.7, fbm(t.p, 8, 3, 12)) * 0.35)
        eq = (symp(t.p) - E["c"]) / S_
        c = over(c, "#1a1210", sstep(0.064, 0.046, np.linalg.norm(eq / [1.2, 1.2, 0.9], axis=1)))
        mz = -0.088 + 0.3 * np.maximum(0.15 - y, 0)
        c = over(c, "#1a1210", sstep(0.011, 0.005, np.abs(z - mz)) * sstep(0.07, 0.1, y))
        return c
    hm = Mat(headc, "metal", pattern="none", metal=0.5, gloss=0.5)
    Hd = m.sculpt(k=0.03, tris=640, res=0.007, texel=1.6, name="head")
    bl = lambda c, r, rot=None: ball(A(*c), V(r) * S_, rot=TILT if rot is None else TILT @ rot)
    lb = lambda a, b, ra, rb: limb(A(*a), A(*b), ra * S_, rb * S_)
    Hd.add(bl((0, 0.0, 0.03), (0.135, 0.125, 0.135)), "head", hm)
    Hd.add(bl((0.07, -0.01, 0.11), (0.07, 0.08, 0.06)), "head", hm, sym=True)
    Hd.add(bl((0.08, 0.04, -0.05), (0.075, 0.10, 0.09)), "head", hm, sym=True)
    Hd.add(wedge(A(0, 0.03, 0.03), A(0, 0.25, -0.03), 0.11 * S_, 0.078 * S_, 0.10 * S_, 0.072 * S_, 0.045 * S_, up=UP, rb=0.035 * S_), "head", hm, k=0.05)
    Hd.add(lb((0, 0.07, 0.105), (0, 0.17, 0.085), 0.055, 0.05), "head", hm, k=0.04)
    Hd.add(lb((0, 0.17, 0.085), (0, 0.24, 0.03), 0.05, 0.042), "head", hm, k=0.04)
    Hd.add(bl((0.04, 0.235, -0.035), (0.055, 0.05, 0.062)), "head", hm, k=0.03, sym=True)
    Hd.add(wedge(A(0, 0.02, -0.105), A(0, 0.21, -0.118), 0.075 * S_, 0.05 * S_, 0.04 * S_, 0.03 * S_, 0.025 * S_, up=UP), "head", hm, k=0.02)
    Hd.add(limb(V(0, 0.70, LZ), A(0, -0.03, 0.0), 0.13, 0.13), "head", hm, k=0.03)
    pre = Skin(Hd)
    look = norm(Dv(0.62, 1.0, 0.25))
    eyec = pre.hit(A(0.02, 0.05, 0.03), Dv(0.68, 0.75, 0.25)) - look * 0.006
    E["c"] = eyec
    F = look_frame(look)
    ex = F[:, 0] * (1 if F[0, 0] > 0 else -1) * S_; ez = F[:, 1] * S_; lk = look * S_
    BF = np.stack([ex, ez, np.cross(ex, ez)], 1) / S_ @ axis_angle((0, 0, 1), 28)
    Hd.add(limb(eyec - ex * 0.055 + ez * 0.02 + lk * 0.01, eyec + ex * 0.04 + ez * 0.06 - lk * 0.022, 0.032 * S_, 0.028 * S_), "head", hm, k=0.025, sym=True)
    Hd.add(ball(eyec + ez * 0.065 - lk * 0.04, V(0.06, 0.04, 0.05) * S_, rot=BF), "head", hm, k=0.03, sym=True)
    Hd.add(limb(eyec - ex * 0.03 - ez * 0.042 - lk * 0.008, eyec + ex * 0.05 - ez * 0.02 - lk * 0.01, 0.018 * S_, 0.022 * S_), "head", hm, k=0.02, sym=True)
    Hd.sub(ball(eyec + lk * 0.016 - ez * 0.006, V(0.05, 0.033, 0.028) * S_, rot=BF), None, k=0.01, sym=True)
    nos = pre.hit(A(0.0, 0.18, -0.02), Dv(0.55, 1, 0.15))
    Hd.sub(ball(nos + Dv(0.004, 0.012, 0), V(0.011, 0.03, 0.026) * S_, rot=TILT @ rotm(0, 40, 0)), Mat("#140e0c"), k=0.006, sym=True)
    hs = Skin(Hd)

    em, el = almond(eyec - look * 0.002, look, 0.048 * S_, 0.031 * S_, tilt=28, depth=0.015 * S_, n=10, lid=0.6)

    def eyecol(t):
        x, y = el(t)
        c = mix("#f4dca0", "#b88040", sstep(0.3, 1.05, np.hypot(x, y)))
        c = over(c, "#140c08", sstep(0.5, 0.4, np.hypot((x + 0.22) * 1.4, (y + 0.12))))
        c = over(c, "#ffffff", sstep(0.2, 0.1, np.hypot((x + 0.07) * 1.4, y - 0.1)))
        return over(c, "#1a1210", sstep(0.82, 1.0, np.maximum(-y, np.abs(x))))
    m.add(em, "head", Mat(eyecol, "eye", glow=0.35), sym=True, texel=4, ao=0)

    # great curled horns
    hp, hr = [], []
    N_ = 17
    for i in range(N_):
        u = i / (N_ - 1)
        a = math.radians(lerp(50, 50 + 370, u))   # 0 forward, 90 up
        rad = lerp(0.14, 0.08, u ** 1.3)
        y = -0.09 + math.cos(a) * rad + 0.06 * (max(0, u - 0.7) / 0.3) ** 2
        z = 0.02 + math.sin(a) * rad
        x = 0.05 + 0.12 * min(1, u * 3.5) ** 0.6 + 0.02 * u + 0.06 * (max(0, u - 0.6) / 0.4) ** 1.5
        hp.append(A(x, y, z))
        hr.append(lerp(0.076, 0.01, u ** 1.5) * S_)
    prof = [(1, 0.1), (0.7, 0.8), (0, 1.0), (-0.7, 0.8), (-1, 0.1), (-0.55, -0.75), (0.55, -0.75)]
    hmesh = sweep(hp, [(r, r * 0.95) for r in hr], side=(1, 0, 0), prof=prof)

    def rhorn(t):
        s = (t.v * 15 + 0.08 * np.sin(t.u * 6.28)) % 1.0
        k = 0.25 + 0.45 * sstep(0.05, 0.85, s) - 0.25 * sstep(0.92, 1.0, s)
        k = k + (fbm(t.p, 18, 2, 5) - 0.5) * 0.5 + 0.12 * t.n[:, 2]
        c = ramp3("#1e1a18", "#564a42", "#a08c78", k)
        c = over(c, "#1e1612", sstep(0.12, 0.02, s) * 0.6)
        return over(c, "#a08a70", sstep(0.75, 1.0, t.v) * 0.6)
    B.put(hmesh.sharp(48), "head", stuff(rhorn, "metal", 1.4, 0.6, metal=0.4, gloss=0.45), sym=True)

    eb = A(0.10, -0.04, -0.02)
    B.put(ear(eb, A(0.22, -0.12, -0.04), 0.04 * S_, Dv(0.6, 0.5, 0.6), th=0.025, cup=0.015, n=6, rows=4, shape=(0.6, 1.0, 0.8, 0.0)), "head",
          metalmat(HM, HD, HL, metal=0.3, rusting=0), sym=True)
    ivory = hornmat("#7a6448", "#bca684", "#e4d6b8", rings=3, depth=0.1, ao=0.3)
    tb = hs.hit(A(0.0, 0.15, -0.07), Dv(1, 0.1, -0.3))
    B.put(tusk(tb - V(0.02, 0, -0.005), Dv(0.45, 0.3, -1), 0.12, 0.032, Dv(0.2, 0.9, 0.3), 5, 4), "head", ivory, sym=True)
    for yy in (0.195, 0.23):
        tb2 = hs.hit(A(0.0, yy, -0.08), Dv(1, 0.3, -0.6))
        B.put(cone(tb2 - V(0.012, 0, -0.008), tb2 + Dv(0.012, 0.005, -0.055), 0.019, 4), "head", ivory, sym=True)
    beard = metalmat("#5a4a3e", HD, HL, metal=0.25, rusting=0)
    for bx, by, L in ((0, 0.14, 0.11), (0.035, 0.12, 0.085), (0, 0.09, 0.09)):
        bb = A(bx, by, -0.12)
        B.put(quill(bb, bb + Dv(bx * 0.3, -0.03, -L) * S_, 0.045, 0.035, Dv(0, 0.02, 0), (0, 1, 0), 5, 3), "head", beard, sym=bx > 0)
    m.point("mouth", "head", A(0, 0.28, -0.04))
    m.point("cast", "head", A(0, 0.28, -0.04))
    B.done()

    # ------------------------------------------------------------ motion
    roofs = ["roofA.R", "roofA.L", "roofB.R", "roofB.L"]
    DROP = AZ - (LZ + 0.10)

    def act(p, go=0.0, x=0.0, y=0.0, z=0.0, pitch=0.0, roll_=0.0, yaw=0.0, swing=0.0, lift=0.0, sway=0.0, nod=0.0, tilt=0.0,
            look=0.0, roof=0.0, roofp=0.0, roofr=0.0, flap=0.0, jit=0.0, jt=0.0):
        """go rolls the whole engine; swing slides the log on its chains."""
        for w in wheels:
            p.move(w, 0, go, 0)
        roll(p, wheels, go, R)
        p.move("body", x, go + y, z)
        p.rot("body", pitch, roll_, yaw)
        p.move("ridge", 0, 0, roof)
        p.rot("ridge", roofp, roofr)
        for i, b in enumerate(roofs):
            k = 1 if b.endswith("R") else -1
            j = jit * math.sin(jt * 40 + i * 2.1)
            pivot(p, b, (0, m.at(b)[1], RZ), rotm(0, -k * (flap + j)))
        if jit:
            p.rot("front", jit * math.sin(jt * 33))
            p.rot("back", jit * math.sin(jt * 37 + 1))
            for i, b in enumerate(("side.R", "side.L")):
                p.rot(b, 0, jit * 0.5 * math.sin(jt * 45 + i * 3))
        # the hangers give way along the ridge on long hauls
        give = swing * 0.55 * min(1.0, abs(swing) / 0.2)
        d = swing - give
        rise = DROP - math.sqrt(max(DROP ** 2 - min(abs(d), DROP * 0.9) ** 2, 0))
        for i in range(2):
            p.move(f"rope{i}", 0, give, 0)
        p.move("log", sway, swing, rise * 0.6 + lift)
        p.rot("log", nod * 0.3, tilt * 0.4, look * 0.3)
        p.rot("head", nod, tilt, look)

    @m.clip("idle", 3.0, loop=True)
    def _(p, t):
        s = bump(t, 0.1, 0.4, 0.95)
        act(p, z=-0.008 * s, pitch=0.5 * s, roll_=0.6 * s, swing=0.018 * wave(t), nod=1.5 * wave(t, 0.5), roof=-0.004 * bump(t, 0.2, 0.5, 1.0))

    STRIDE = 2 * math.pi * R   # one turn of the wheels

    @m.clip("walk", 2.75, loop=True, stride=round(STRIDE, 4))
    def _(p, t):
        # each axle climbs the same ruts in turn
        gap = (WY[0] - WY[1]) / STRIDE
        kf = knock(t, 0.10, 0.14) + 0.7 * knock(t, 0.62, 0.12)
        kb = knock(t, 0.10 + gap, 0.14) + 0.7 * knock(t, 0.62 + gap, 0.12)
        kr = knock(t, 0.35, 0.14)
        act(p, z=0.012 * (kf + kb) + 0.004 * rattle(t, 22, 1), pitch=-2.2 * kf + 2.0 * kb + 0.5 * rattle(t, 16, 2),
            roll_=-1.8 * kr + 0.8 * wave(t, 0, 2) + 0.5 * rattle(t, 18, 3), x=0.004 * rattle(t, 14, 4),
            swing=0.05 * wave(t, 0.1, 2) - 0.01, sway=0.012 * wave(t, 0.3, 2), nod=3 * wave(t, 0.25, 2) + 3 * kf, tilt=3 * wave(t, 0.2, 2), look=3 * wave(t, 0.4, 1),
            roof=0.006 * rattle(t, 20, 5) + 0.006 * (kf + kb), roofp=0.8 * rattle(t, 12, 6), roofr=1.0 * rattle(t, 12, 7), flap=0.8 * abs(rattle(t, 16, 8)))
        roll(p, wheels, STRIDE * t, R)
        for i, w in enumerate(wheels):
            k = kf if i < 2 else kb
            p.move(w, 0, 0, 0.012 * k + (0.012 * kr if w.endswith("R") else 0))

    # short ram thrust
    @m.clip("attack", 0.875, hit=0.43)
    def _(p, t):
        a = keyed(t, (0, {}),
                  (0.28, dict(go=-0.05, swing=-0.16, pitch=-2.5, nod=-8, roofp=-1)),
                  (0.43, dict(go=0.07, swing=0.24, pitch=2.5, nod=8, roofp=1.5, z=0.01), "f"),
                  (0.52, dict(go=0.06, swing=0.17, pitch=0.5, nod=-4, flap=3, roof=0.01), "q"),
                  (0.72, dict(go=0.0, swing=-0.05, pitch=-0.8, nod=2)),
                  (1, {}))
        k = shake(t, 0.43, 0.8, 3)
        a["roll_"] = 2 * k; a["tilt"] = 6 * k; a["roofr"] = 2 * k; a["jit"] = 3 * abs(k); a["jt"] = t
        act(p, **a)

    # the great blow: haul far back, hold trembling, slam
    @m.clip("cast", 1.625, hit=0.6)
    def _(p, t):
        haul = dict(go=-0.16, swing=-0.27, pitch=-5, nod=-12, roofp=-2, z=0.0, y=-0.02)
        slam = dict(go=0.20, swing=0.40, pitch=4, nod=10, roofp=3, z=0.02, y=0.03, flap=2)
        a = keyed(t, (0, {}),
                  (0.12, dict(go=-0.03, swing=-0.06, pitch=1, nod=4)),
                  (0.40, haul, "q"),
                  (0.50, dict(haul, go=-0.18, swing=-0.29, pitch=-6, nod=-14)),
                  (0.6, slam, "F"),
                  (0.66, dict(slam, go=0.19, swing=0.33, pitch=-1.5, nod=-8, flap=7, roof=0.03, z=0.03), "q"),
                  (0.74, dict(go=0.15, swing=0.26, pitch=1.5, nod=4, flap=1)),
                  (0.88, dict(go=0.03, swing=-0.07, pitch=-1, nod=-2)),
                  (1, {}))
        tr = seg(t, 0.3, 0.45) * (1 - seg(t, 0.5, 0.54))
        k = shake(t, 0.6, 0.95, 4)
        a["roll_"] = 0.8 * tr * math.sin(t * 160) + 3 * k
        a["x"] = 0.006 * tr * math.sin(t * 130)
        a["tilt"] = 3 * tr * math.sin(t * 140) + 10 * k
        a["look"] = 8 * shake(t, 0.6, 0.95, 3, ph=0.25)
        a["roofr"] = 3 * k
        a["jit"] = 1.2 * tr + 5 * abs(shake(t, 0.6, 0.95, 2, ph=0.25)); a["jt"] = t * 2
        act(p, **a)
        # front wheels leave the ground as it rears
        up = max(0.0, -a.get("pitch", 0)) / 6
        for w in wheels[:2]:
            p.move(w, 0, 0, 0.03 * up)

    @m.clip("hit", 0.5)
    def _(p, t):
        a = snap(t, 0, 0.15) * (1 - seg(t, 0.2, 1))
        k = shake(t, 0.05, 1.0, 3.5)
        k2 = shake(t, 0.05, 1.0, 3, ph=0.25)
        act(p, y=-0.05 * a, z=0.025 * a, pitch=-5 * a + 2.5 * k2, roll_=5 * k + 2.5 * a, yaw=4 * a, swing=-0.08 * a + 0.03 * k2, nod=-10 * a,
            tilt=10 * k, look=8 * a, roof=0.02 * a, roofr=-4 * k, roofp=2 * k2, flap=5 * a + 3 * abs(k),
            jit=5 * a, jt=t)

    # ------------------------------------------------------------ wreck
    hull = Hull(m, 80)
    W = Wreck(hull)
    ang = math.degrees(math.atan2(RZ - EZ, EX))
    flatR, flatL = rotm(0, -90), rotm(0, 90)   # wheels lying hub up

    bodyR = rotm(3, -5, -8)
    bodyP = W.rest("body", -0.02, yc - 0.03, bodyR, -0.02)
    # the log lies on the ground with the head lolled over beside it
    logR = rotm(0, 0, -22) @ rotm(7)
    best, lowl, off = None, W.low("log", logR), m.at("head") - m.at("log")
    for hp_ in range(-30, 11, 5):
        for hr_ in range(20, 81, 10):
            C = rotm(hp_, hr_, 0)
            hl = ((W.pts["head"] @ C.T + off) @ logR.T)[:, 2].min()
            sc = abs(hl - lowl + 0.04) + 0.0005 * abs(hr_ - 50)
            if best is None or sc < best[0]:
                best = (sc, C)
    headR = best[1]
    both_ = [("head", headR)]
    logP = W.rest("log", 0.12, 0.30, logR, 0.0, both_)

    PLAN = [
        # bone, leaves, lands, (x, y), rotation, height, how
        ("wheel0.L", 0.08, 0.42, (-0.86, 0.36), rotm(0, 0, -20) @ rotm(0, 80), 0.0, dict(arc=0.2, spin=((1, 0, 0), 360))),
        ("wheel1.R", 0.10, 0.40, (0.80, -0.62), rotm(0, 0, 50) @ flatR, 0.0, dict(arc=0.14, spin=((1, 0, 0), -360))),
        ("wheel1.L", 0.20, 0.52, (-0.50, -0.98), rotm(0, 0, 30) @ rotm(0, 62), 0.0, dict(arc=0.08, spin=((1, 0, 0), -360))),
        ("side.R", 0.20, 0.48, (0.56, -0.20), rotm(0, 0, 12) @ rotm(0, 84), 0.0, dict(drop=True)),
        ("side.L", 0.26, 0.54, (-0.52, -0.26), rotm(0, 0, -14) @ rotm(0, -76), 0.0, dict(drop=True)),
        ("front", 0.26, 0.54, (-0.36, 0.66), rotm(0, 0, 35) @ rotm(86), 0.0, dict(arc=0.16)),
        ("back", 0.30, 0.56, (0.22, -0.98), rotm(0, 0, -25) @ rotm(-86), 0.0, dict(arc=0.12)),
        ("ridge", 0.30, 0.58, (-0.10, -0.22), rotm(0, 0, 24) @ rotm(-8, 70), 0.16, dict(drop=True)),
        ("roofA.R", 0.30, 0.58, (0.30, -0.02), rotm(0, 0, -16) @ rotm(10, -ang - 16), 0.12, dict(drop=True)),
        ("roofA.L", 0.33, 0.60, (-0.30, 0.06), rotm(0, 0, 18) @ rotm(-8, ang + 14), 0.10, dict(drop=True)),
        ("roofB.R", 0.36, 0.63, (0.40, -0.56), rotm(0, 0, 24) @ rotm(-8, -ang + 10), 0.06, dict(drop=True)),
        ("roofB.L", 0.32, 0.60, (-0.30, -0.52), rotm(0, 0, -22) @ rotm(12, ang + 4), 0.10, dict(drop=True)),
    ]
    PLAN = [(b, t0, t1, W.lay(b, x, y, Rm, z), Rm, o) for b, t0, t1, (x, y), Rm, z, o in PLAN]

    @m.clip("death", 1.625, land=0.6)
    def _(p, t):
        j = snap(t, 0, 0.1) * (1 - seg(t, 0.12, 0.32))
        k = shake(t, 0.0, 0.4, 4)
        sag = seg(t, 0.12, 0.34)
        act(p, z=0.06 * j, pitch=-5 * j, roll_=4 * k + 3 * j - 4 * sag, swing=0.05 * j, nod=-12 * j, tilt=8 * k, roof=0.05 * j - 0.05 * sag,
            roofr=-6 * sag, roofp=4 * sag, flap=10 * j, jit=5 * j, jt=t)
        p.side("side", "R", 0, -10 * sag); p.side("side", "L", 0, -6 * sag)
        W.fly(p, "body", t, 0.12, 0.34, bodyP, bodyR, drop=True, bounce_=0.03, wob=2)
        p.set("head", slerp(p.R[p.i("head")], headR, seg(t, 0.2, 0.5)))
        W.fly(p, "log", t, 0.20, 0.48, logP, logR, drop=True, bounce_=0.05, wob=3, also=both_)
        p.rot("head", 0, -8 * abs(bounce(t, 0.48, 0.75, 1)))
        for i, y in enumerate(HANG):
            # snapped chains fall across the log
            u = fall(t, 0.22, 0.5)
            if u > 0:
                b = f"rope{i}"
                end = p.where("log", (0.2 if i else -0.2, y + 0.1, LZ - 0.1))
                end[2] = max(end[2], 0.03)
                p.place(b, lerp(p.where(b), end, u))
        trundle(W, p, "wheel0.R", t, 0.05, 0.62, 0.78, R, (0.55, 0.75), 22, flatR)
        for b, t0, t1, pos, Rm, o in PLAN:
            W.fly(p, b, t, t0, t1, pos, Rm, **o)
    return m
