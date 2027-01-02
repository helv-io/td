"""Necromancer: a floating lich in tattered purple robes, horned skull in a
deep hood, bone pauldrons and a skull staff crowned with a violet crystal."""
import math
import numpy as np
from kit import *
from kit.undead import *


def build():
    m = Model("necro", unit=1.0, tex=512, height=1.0)
    B = Rig(m, "R", legs=False, hip=0.46, chest=0.62, neck=0.72, head=0.76, top=1.0, shw=0.165, shz=0.69,
            arm=(0.16, 0.155), spread=34, lean=0.05, hand=0.05)
    m.rig = B
    K = Kit(m)
    y = B.y

    PU, PD, PL = "#4c2868", "#22102f", "#74449a"
    GOLD = "#8c7444"
    BONE, BD, BL = "#d6c4a0", "#86704e", "#f2e6c8"
    GLOW, CORE = "#6a10d0", "#c890ff"

    def runes(t, c):
        # a worn gilt border with a zigzag
        z = 0.13 + 0.035 * np.abs(((t.u * 12) % 1) * 2 - 1)
        wear = 0.55 + 0.45 * noise(t.p, 40)
        return mix(c, GOLD, np.maximum(line(t.v, 0.05, 0.02, 0.02), line(t.v, z, 0.012, 0.015)) * 0.75 * wear)

    def worn(t, c):
        d1, _, cid = cells(t.p * [1, 1, 0.5], 18, 3)
        c = mix(c, "#120a18", (1 - sstep(0.1, 0.17, d1)) * (cid > 0.72) * sstep(0.35, 0.5, t.v))
        return c
    robe = clothmat("#52307a", PD, "#7c4ca4", grime="#1c1028", hem=0.4, folds=2, extra=worn)
    robe2 = clothmat("#40245c", "#1c0e2a", "#64408c", grime="#180e22", hem=0.4, folds=4, seed=3, extra=worn)
    inner = clothmat("#241830", "#100a16", "#3a2a4a", grime="#0c0810", hem=0.5, folds=4, seed=5)
    bone = bonemat(BONE, BD, BL)
    hornm = hornmat("#4a3a2c", "#a8946e", "#e0d4b4", rings=6)
    leather = leathermat("#4e3424", "#24160e", "#74543a")
    brass = steel("#8a7040", "#3e3018", "#c0a468", metal=0.6)

    # ------------------------------------------------------------ head and hood
    hc, hr = V(0, 0.10, 0.845), 0.112
    m.bone("jaw", "head", hc + V(0, 0.14, -0.36 * 1.15) * hr, hc + V(0, 0.86, -0.96 * 1.15) * hr)
    skullhead(m, hc, hr, "head", "jaw", BONE, BD, BL, glow=GLOW, core=CORE, socket="#3a1060", tris=420, angry=1.0, long=1.15, cracks=0.7)
    hoodm = clothmat(PU, PD, PL, hem=0.0, folds=0, extra=over(runes, shade(lambda t: 1 - 0.3 * sstep(0.4, 1, t.v)),
                                                             tint(PD, lambda t: line(t.u, 0.5, 0.006, 0.01) * (t.v > 0.2), 0.8)))
    hcen = hc + V(0, -0.03, 0.005)
    ho, hi = hood(hcen, (0.132, 0.158, 0.145), 14, 5, open_=60, peak=(0, -0.55, 0.3), drop=0.8, brow=0.4, point=0.45, span=2.75)
    K.add(ho, "head", hoodm, texel=1.4)
    K.add(hi, "head", Mat("#140a1c"), ao=0.3)
    # scarf of cloth closing the gap between hood and mantle
    K.add(stack([(0.70, 0.13, 0.12, 0.04), (0.75, 0.115, 0.115, 0.05), (0.80, 0.10, 0.10, 0.05), (0.84, 0.08, 0.08, 0.04)], 10, cap1=True,
                warp=lambda P: P - np.dstack([P[..., 0] * 0, P[..., 0] * 0, 0.06 * np.clip((P[..., 1] - 0.06) / 0.1, 0, 1) * (P[..., 2] > 0.72)])),
          "chest", clothmat("#3a1e50", PD, PL, hem=0, extra=tint("#140a1c", lambda t: sstep(0.08, 0.14, t.y) * sstep(0.72, 0.78, t.z), 0.8)))
    for k in (1, -1):
        pts = [hc + V(0.08 * k, -0.01, 0.05), hc + V(0.16 * k, -0.01, 0.06), hc + V(0.215 * k, 0.02, 0.11), hc + V(0.215 * k, 0.06, 0.18), hc + V(0.18 * k, 0.09, 0.225)]
        K.add(horn(pts, 0.034, 6, 7, taper=0.85), "head", hornm, texel=1.2)

    # ------------------------------------------------------------ torso
    zs = [0.44, 0.50, 0.56, 0.63, 0.69, 0.73, 0.76]
    RX = [0.125, 0.118, 0.12, 0.145, 0.155, 0.12, 0.07]
    RY = [0.10, 0.095, 0.098, 0.112, 0.11, 0.09, 0.065]

    def tr_(z):
        return np.interp(z, zs, RX), np.interp(z, zs, RY), float(y(z))

    def on(a, z, lift=0.0):
        rx, ry, cy = tr_(z); t = math.radians(a)
        return V(math.sin(t) * (rx + lift), cy + math.cos(t) * (ry + lift), z)

    # the soft body rides its own bones so that it can deflate in death
    m.bone("gut", "spine", B.spine + V(0, 0, -0.02), B.chestp)
    m.bone("ribs", "chest", B.chestp + V(0, 0, 0.02), B.neckp)

    def tw(P):
        return along_w(np.interp(P[:, 2], [0.46, 0.54, 0.62, 0.75], [0.4, 1.0, 2.0, 2.8]), ["hips", "gut", "ribs"], soft=0.9)

    def body_col(t, c):
        # wrap-over front with a gilt edge, and a glimpse of ribs at the throat
        front = t.y > y(t.z)
        e = t.x - (t.z - 0.52) * 0.55 + 0.03
        c = mix(c, GOLD, line(e, 0, 0.006, 0.005) * front * 0.8)
        c = c * np.where(front & (e > 0), 0.85, 1.0)[:, None]
        return c
    bodym = Mat(PU, "cloth", dark=PD, light=PL, scale=16, amount=0.6, over=body_col)
    K.add(stack([(z, *tr_(z)) for z in zs], 12, cap1=True), tw, bodym)

    # mantle over the shoulders
    def cowl_top(u):
        return on(u * 360, 0.775, 0.03) + V(0, -0.015, 0.0)

    def cowl_bot(u):
        a = u * 360; t = math.radians(a)
        fr = max(0, math.cos(t))
        return V(math.sin(t) * 0.205, y(0.66) + math.cos(t) * 0.15, 0.625 - 0.05 * fr ** 3 - 0.03 * max(0, -math.cos(t)))
    P, UV = drape(cowl_top, cowl_bot, 18, 3, ragged(18, 0.35, 4, wrap=True), fold=0.01, folds=4.5, wrap=True,
                  bulge=lambda u, w: V(math.sin(u * TAU), math.cos(u * TAU), 0.8) * 0.016 * math.sin(w * math.pi))
    K.add(cloth(P, UV, True, centre=(0, 0.04, 0)), "ribs", clothmat("#52307a", PD, "#7c4ca4", grime="#1e0e2c", hem=0.35, folds=9, seed=2, amount=0.8))

    # strap, belt, tome
    pts = [on(a, z, 0.012) for a, z in ((-50, 0.70), (-25, 0.65), (0, 0.61), (30, 0.565), (65, 0.525))]
    K.add(band(pts, 0.018, 0.01, lambda c: V(c[0], c[1] - 0.03, 0.1)), tw, leather)
    K.add(stack([(0.495, 0.128, 0.104, y(0.5)), (0.50, 0.136, 0.112, y(0.5)), (0.54, 0.134, 0.11, y(0.54)), (0.545, 0.126, 0.102, y(0.54))], 12, sharp=50), "hips", leather)
    K.add(cube(on(0, 0.52, 0.022), (0.026, 0.008, 0.028)), "hips", brass)
    K.add(cube(on(0, 0.52, 0.027), (0.014, 0.008, 0.016)), "hips", leather)
    # tome hanging at the left hip
    tc = on(-62, 0.45, 0.05)
    m.bone("tome", "hips", on(-62, 0.51, 0.03), tc + V(0, 0, -0.06))
    Rt = rotm(0, -8, 62 - 20)
    K.add(cube(tc, (0.05, 0.022, 0.065), Rt), "tome", leathermat("#5a3a26", "#2a1a10", "#7a5638"))
    K.add(cube(tc + Rt @ V(0.006, 0, 0), (0.047, 0.015, 0.058), Rt), "tome", Mat("#c8b48c"))
    K.add(cube(tc + Rt @ V(0, 0, 0), (0.053, 0.025, 0.01), Rt), "tome", brass)
    K.add(stud(tc + Rt @ V(0, 0.024, 0), Rt @ V(0, 1, 0), 0.018, 0.012), "tome", Mat(GLOW, "glow"), ao=0)

    # ------------------------------------------------------------ robe skirt
    R = Robe(m, "hips", 0.51, 0.122, 0.10, 0.46, flare=1.65, n=6, bones=3, cy=0.01, trail=0.10, phase=0, lens=[0.9, 0.97, 1.06, 1.1, 1.06, 0.97])
    R.layer(inner, depth=0.8, grow=0.85, cols=12, rows=3, jag=0.4, seed=1, fold=0.0)
    R.layer(robe2, depth=0.55, grow=1.0, cols=18, rows=3, jag=0.4, seed=2, fold=0.01, folds=4.5)
    tab = clothmat("#5c3684", PD, "#8452ac", grime="#1c1028", hem=0.4, folds=1,
                   extra=tint(GOLD, lambda t: (1 - sstep(0.07, 0.12, np.minimum(t.u, 1 - t.u))) * (1 - sstep(0.5, 0.75, t.v)), 0.7))
    for i in range(6):
        R.strip(i, robe2, width=1.25, start=0.2, end=0.93, grow=1.02, cols=3, rows=4, tip=0.55, off=30, skew=-6, jag=0.3, seed=20)
        if i == 0:
            R.strip(i, tab, width=0.75, start=0.0, end=1.0, grow=1.14, cols=3, rows=5, tip=0.6, jag=0.25, seed=3)
        else:
            R.strip(i, robe, width=1.2, start=0.05, end=1.0, grow=1.08, cols=4, rows=5, tip=0.6, skew=6 * (1 if i % 2 else -1), jag=0.32, seed=5)

    # ------------------------------------------------------------ cape
    cz, cy0, cl = 0.72, y(0.72) - 0.10, 0.52
    cape_b = m.chain("cape", "chest", [V(0, cy0 - 0.16 * (i / 3), cz - cl * i / 3) for i in range(4)])
    P, UV = drape(lambda u: V((u * 2 - 1) * 0.15, cy0 + 0.08 * (u * 2 - 1) ** 2, cz),
                  lambda u: V((u * 2 - 1) * 0.25, cy0 - 0.17 + 0.08 * (u * 2 - 1) ** 2, cz - cl), 12, 5, ragged(12, 0.4, seed=11),
                  fold=0.02, folds=3, out=lambda u, p: V(0, -1, 0))
    cm = cloth(P, UV, outward=(0, -1, 0))
    m.add(cm, uvw(cm, lambda u, v, P: along_w(v * 3, cape_b, "chest", 0.4, 0.9)), clothmat("#3c2054", "#180c26", "#5e3884", grime="#140c1e", hem=0.45, folds=5, seed=9, extra=worn))

    # ------------------------------------------------------------ arms
    sh, el, wr = B.sh, B.el, B.wr
    sleevem = clothmat(PU, PD, PL, grime="#1e0e2c", hem=0.25, folds=3, extra=tint(GOLD, lambda t: line(t.v, 0.62, 0.025, 0.03), 0.6))
    K.add(along(sh, el, [(-0.1, 0.05), (0.5, 0.05), (1.0, 0.05), (1.2, 0.04), (1.3, 0.015)], 7, cap1=True), "arm.R", bodym.but(over=None), sym=True)
    for sd, k in (("R", 1), ("L", -1)):
        e, w_ = el * [k, 1, 1], wr * [k, 1, 1]
        K.add(sleeve(e, w_, 0.05, 0.082, 10, 3, -0.2, 0.8, sag=0.6, jag=0.4, seed=3 + k, down=(-0.3 * k, -1, -0.3)), f"fore.{sd}", sleevem)
        K.add(along(e, w_, [(0.0, 0.036), (0.5, 0.036), (0.55, 0.04), (0.95, 0.034), (1.0, 0.026)], 6), f"fore.{sd}",
              leathermat("#4e3424", "#24160e", "#74543a", extra=tint("#1e120c", lambda t: (np.sin(t.v * 30) > 0.6) * 1.0, 0.6)))
    gR = B.mount_on("R", (0, 1, 0.3))
    gL = B.mount_on("L", (0, 1, 0.3), bone=False)
    K.add(gR(bonefist(0.05, 1, 0.02)), "hand.R", bone)
    K.add(gL(openhand(0.05, -1, 4, curl=0.45, spread=1.3, length=1.25, thick=0.8, claws=True)), "hand.L", bone)

    # bone pauldrons
    m.bone("paul.R", "chest", sh + V(-0.03, 0, 0.03), sh + V(0.1, 0, 0), sym=True)
    # great beast skull on the off shoulder
    pc = (sh + V(0.04, 0.0, 0.045)) * [-1, 1, 1]
    Rp = rotm(22, 0, 55)
    sk, loc = miniskull(pc, 0.075, Rp, n=8, snout=1.5)
    K.add(sk, "paul.L", skullpaint(loc, BONE, BD, snout=1.5), texel=2)
    for k in (1, -1):
        q = lambda x, yy, z: pc + Rp @ V(x * k, yy, z)
        K.add(horn([q(0.04, -0.02, 0.04), q(0.085, -0.03, 0.07), q(0.10, -0.01, 0.12), q(0.085, 0.02, 0.16)], 0.022, 5, 5), "paul.L", hornm)
        K.add(thorn(q(0.055, 0.0, -0.02), q(0.105, 0.0, -0.04), 0.015, 4, rows=2, bend=(0, 0, 0.01)), "paul.L", hornm)
        K.add(thorn(q(0.02, 0.085, -0.05), q(0.022, 0.09, -0.09), 0.01, 3, rows=1), "paul.L", bone)
    K.add(thorn(pc + Rp @ V(0, -0.05, 0.05), pc + Rp @ V(0, -0.10, 0.11), 0.018, 4, rows=2), "paul.L", hornm)
    # ribbed bone plate on the staff shoulder
    pc2 = sh + V(0.025, 0, 0.03)
    R2 = rotm(0, 38, 0)
    K.add(shell([(0.08, -0.02), (0.083, 0.0), (0.066, 0.035), (0.032, 0.055)], 8, sy=1.15, lip=0.012, top=0.06, sharp=50,
                dz=lambda a, i: -0.018 * (np.arange(len(a)) % 2) * (i < 2)).xf(R2, pc2), "paul.R",
          bonemat("#c8b48e", BD, BL, extra=tint("#4a3826", lambda t: (np.sin(t.u * TAU * 8) > 0.5) * sstep(0.2, 0.4, t.v), 0.6)))
    for dy, h in ((-0.04, 0.07), (0.0, 0.10), (0.04, 0.07)):
        b0 = pc2 + R2 @ V(0.01, dy, 0.045)
        K.add(thorn(b0, b0 + R2 @ V(0.03, dy * 0.6, h), 0.019, 5, rows=3, bend=R2 @ V(-0.015, 0, 0)), "paul.R", hornm)

    # ------------------------------------------------------------ staff
    G = lambda mesh, mt, **kw: K.add(gR(mesh), "prop.R", mt, **kw)
    wood = woodmat("#4e3424", "#24160e", "#7a5a3c", axis=B.gaxis("R"))
    top = 0.40
    sp = [(0.0, 0.0, -0.40), (0.008, 0.004, -0.25), (-0.004, 0.0, -0.1), (0, 0, 0.0), (0.006, -0.006, 0.14), (-0.006, 0.006, 0.27), (0, 0, top)]
    G(sweep(sp, [0.008, 0.016, 0.019, 0.02, 0.02, 0.022, 0.03], 6, rows=10, cap0=True), wood)
    # twisted binding
    hel = [(0.024 * math.cos(a), 0.024 * math.sin(a), 0.16 + 0.2 * a / (TAU * 2.5)) for a in np.linspace(0, TAU * 2.5, 11)]
    G(sweep(hel, 0.008, 3, rows=0), leathermat("#3a2418"))
    G(along((0, 0, top - 0.06), (0, 0, top + 0.01), [(0, 0.026), (0.5, 0.036), (1, 0.03)], 6), leathermat("#3a2418"))
    sc_ = V(0, 0.0, top + 0.065)
    sk, loc = miniskull(B.gpt("R", sc_), 0.07, B.props["R"][0] @ rotm(12, 0, 0), n=8, snout=0.8)
    K.add(sk, "prop.R", skullpaint(loc, BONE, BD, glow="#c070ff", snout=0.8), texel=2.5)
    for k in (1, -1):
        G(horn([sc_ + V(0.04 * k, -0.01, 0.03), sc_ + V(0.10 * k, -0.01, 0.05), sc_ + V(0.125 * k, 0.0, 0.12), sc_ + V(0.09 * k, 0.01, 0.19)], 0.024, 5, 6), hornm)
        G(thorn(sc_ + V(0.05 * k, 0, -0.01), sc_ + V(0.11 * k, 0.01, 0.03), 0.015, 4, rows=2, bend=(0, 0, -0.012)), hornm)
    cc = sc_ + V(0, 0.0, 0.10)
    cpos = B.gpt("R", cc)
    gl_ = B.gloc("R")
    def cryc(t):
        q = gl_(t) - cc
        f = (np.floor((np.arctan2(q[:, 1], q[:, 0]) / TAU + 0.5) * 6) % 3) / 2
        return mix(mix("#3c0890", "#8a30e0", sstep(0.1, 1.0, t.v)), "#c080ff", f * 0.35)
    cry = Mat(cryc, "glow", glow=0.8)
    G(crystal(cc, 0.042, 0.10, 0.05, 6, mid=0.025), cry, ao=0, texel=1.5)
    m.point("cast", "prop.R", cpos + B.gaxis("R") * 0.02)
    fm = feathermat("#d8ccb0", "#3a2a30")
    for k, L in ((1, 0.13), (-1, 0.10)):
        b0 = V(0.03 * k, 0, top - 0.01)
        G(feather(b0, b0 + V(0.04 * k, 0.01, -L), 0.02, side=(0.3, 1, 0), bend=(0.01 * k, 0, 0)), fm)

    K.done()

    # ------------------------------------------------------------ motion
    B.give = {"R": 0.4, "L": 0.3}
    carry = ((0.29, 0.17, 0.54), (0.12, 0.22, 1), (0, 1, -0.2), (0.7, -0.6, -0.5))
    claw = ((-0.25, 0.20, 0.52), (-0.3, 0.3, 1), (0.1, 1, -0.3), (-0.8, -0.5, -0.5))
    base = B.base(hip=(0, 0, 0.04), tr=(10, 0, 0), hd=(-2, 0, 0), look=0.7, W=carry, O=claw, free=0.0,
                  jaw=6.0, trail=4.0, amp=5.0, spread=0.0, side=0.0, cape=6.0, empty=0.0)

    def extra(p, s, what, t):
        p.rot("jaw", s["jaw"])
        for sd in "RL":
            follow(p, f"paul.{sd}", f"arm.{sd}", 0.3)
        n = 1 if what in ("walk", "idle") else 2
        R.pose(p, t, s["trail"], s["amp"], n, 0.22, s["spread"], s["side"])
        for j, b in enumerate(cape_b):
            p.rot(b, s["cape"] * (1 if j == 0 else 0.6) + s["amp"] * (0.6 + 0.4 * j) * wave(t, 0.1 - 0.2 * j, n), s["side"] + s["amp"] * 0.5 * wave(t, 0.4 - 0.2 * j, n))
        p.rot("tome", s["trail"] * 0.8 + 3 * wave(t, 0.2, n), 4 * wave(t, 0, n))
    B.hooks.append(extra)

    def walk(t):
        s = st(base)
        b, c = wave(t), wave(t, 0.25)
        s["hip"] = V(0.015 * c, 0, 0.06 + 0.025 * b)
        s["hr"] = V(8 + 2 * b, 3 * c, 4 * c)
        s["tr"] = V(10 - 2 * b, -2 * c, -4 * c)
        s["hd"] = V(-8 + 2 * wave(t, 0.1), 3 * wave(t, 0.4), 5 * wave(t, 0.15))
        add(s, w=(0, 0.01 * c, 0.012 * wave(t, -0.1)), o=(0.01 * c, 0.015 * b, 0.02 * wave(t, -0.15)))
        s["wq"] = rotm(-12 + 3 * wave(t, 0.2), 0, 0) @ s["wq"]
        s["trail"], s["amp"], s["cape"], s["side"] = 11.0, 8.0, 11.0, 3 * wave(t, 0.0)
        s["jaw"] = 6 + 4 * wave(t, 0.3)
        return s
    B.clip("walk", 1.6, walk, loop=True, stride=0.9)

    def idle(t):
        s = st(base)
        b, c = wave(t), wave(t, 0.25)
        add(s, hip=(0.008 * c, 0, 0.02 * b), tr=(2 * wave(t, 0.1), 1.5 * c, 0), hd=(3 * wave(t, 0.2), 4 * wave(t, 0.35), 8 * wave(t, 0.1)),
            w=(0, 0, 0.01 * wave(t, -0.1)), o=(0.01 * c, 0.01 * b, 0.02 * wave(t, 0.3)))
        s["oq"] = rotm(0, 12 * wave(t, 0.2), 0) @ s["oq"]
        s["jaw"] = 6 + 6 * max(0, wave(t, 0.1, 2))
        return s
    B.clip("idle", 3.0, idle, loop=True)

    def hit(t):
        a = snap(t, 0, 0.18) * (1 - seg(t, 0.25, 1))
        s = st(base)
        add(s, tr=(-22 * a, 8 * a, 16 * a), hd=(-18 * a, 10 * a, 14 * a), w=(0.04 * a, -0.06 * a, 0.06 * a), o=(-0.06 * a, -0.04 * a, 0.12 * a))
        s["look"] = 0.7 * (1 - a)
        s["wq"] = rotm(-20 * a, 10 * a, 0) @ s["wq"]
        s["jaw"] = 6 + 28 * a
        s["trail"], s["cape"] = 4 - 14 * a, 6 + 14 * a
        return s
    B.clip("hit", 0.42, hit)

    # attack: draw the staff back and jab the crystal forward
    T = Track(base)
    ht = 9 / 21
    T.key(0.28, "e", hip=(0, -0.06, 0.07), hr=(-5, 0, -10), tr=(-10, 4, -24), hd=(-4, 0, 0), jaw=20.0, trail=-6.0, cape=2.0, lvl=1.0,
          W=((0.30, -0.06, 0.66), (0.0, 0.8, 0.6), (0, 0.6, -0.8), (0.6, -0.5, -0.6)),
          O=((-0.14, 0.34, 0.66), (-0.6, 0.2, 0.8), (0.2, 1, 0.1)))
    T.key(ht, lambda u: u ** 1.5, hip=(0, 0.10, 0.05), hr=(8, 0, 10), tr=(18, -4, 22), hd=(-6, 0, 0), jaw=32.0, trail=16.0, cape=16.0, amp=8.0,
          W=((0.10, 0.36, 0.64), (-0.12, 1, 0.12), (0, 0.12, -1), (0.8, -0.3, -0.6)),
          O=((-0.30, -0.06, 0.56), (-0.3, 0.5, 0.8), (-0.5, -0.6, 0.2)))
    T.key(0.58, "o", hip=(0, 0.12, 0.05), tr=(20, -4, 24), w=(0.10, 0.38, 0.63), jaw=24.0, trail=14.0, cape=16.0)
    T.key(0.80, "e", hip=(0, 0.04, 0.04), hr=(2, 0, 4), tr=(12, 0, 8), lvl=0.5, W=((0.25, 0.26, 0.57), (0.05, 0.55, 0.85), (0, 0.85, -0.55), (0.7, -0.6, -0.5)),
          O=claw, trail=0.0, cape=4.0, jaw=10.0, amp=6.0)
    T.home(1.0)
    B.clip("attack", 21 / 24, T, hit=round(ht, 3))

    # cast: rise with the staff held high, then drive it down to wake the dead
    slam = ((0.22, 0.30, 0.41), (0.05, 0.2, 1), (0, 1, -0.2), (1, -0.3, 0.2))
    C = Track(st(base, WG=slam))
    ht = 22 / 36
    C.key(0.12, "e", hip=(0, 0, 0.0), tr=(20, 0, -6), hd=(10, 0, 0), w=(0.28, 0.2, 0.49), spread=-4.0, jaw=4.0)
    C.key(0.34, "o2", hip=(0, -0.02, 0.15), hr=(-6, 0, 0), tr=(-14, 0, -8), hd=(-16, 0, 0), look=0.3, lvl=1.0,
          W=((0.31, 0.10, 0.95), (0.12, 0.0, 1), (0, 1, 0), (1, -0.2, -0.3)), jaw=26.0, spread=9.0, amp=9.0, trail=2.0, cape=16.0,
          O=((-0.38, 0.14, 0.86), (0, 1, 0.2), (-0.5, 0.2, 0.85), (-1, -0.3, -0.5)))
    C.key(0.50, "l", hip=(0, -0.03, 0.18), tr=(-18, 0, -10), hd=(-20, 0, 0), w=(0.31, 0.08, 0.98), jaw=32.0, spread=12.0)
    C.key(ht, "i", hip=(0, 0.06, 0.0), hr=(8, 0, 6), tr=(24, 0, 10), hd=(-4, 0, 0), look=0.6, wg=1.0, jaw=36.0, spread=16.0, trail=8.0, cape=16.0,
          W=((0.22, 0.26, 0.50), (0.05, 0.2, 1), (0, 1, -0.2), (1, -0.3, 0.2)),
          O=((-0.28, 0.32, 0.62), (0.8, 0.3, 0.3), (-0.3, 1, 0.3), (-1, -0.3, -0.3)))
    C.key(0.67, "o", hip=(0, 0.06, -0.015), tr=(28, 0, 10), spread=19.0)
    C.key(0.80, "e", hip=(0, 0.05, 0.01), tr=(20, 0, 8), hd=(-10, 0, 0), jaw=22.0, spread=10.0, trail=6.0, cape=12.0,
          O=((-0.32, 0.28, 0.74), (0.8, 0.3, 0.3), (-0.3, 0.6, 0.8)))
    C.home(1.0, WG=slam)

    def cast(t):
        s = C(t)
        k = seg(t, 0.3, 0.38) * (1 - seg(t, 0.5, 0.54))
        add(s, w=(0.008 * k * rattle(t, 14), 0, 0.01 * k * rattle(t, 11, 0.3)), tr=(2 * k * rattle(t, 12, 0.5), 0, 0), o=(0, 0, 0.012 * k * rattle(t, 13, 0.7)))
        s["jaw"] += 6 * k * rattle(t, 15)
        return s
    B.clip("cast", 1.5, cast, hit=0.6)

    # death: reel, hang shuddering, then crumple as the robes empty
    land = 0.62
    D = Track(base)
    D.key(0.12, "o", hip=(0, -0.08, 0.10), hr=(-10, 0, 8), tr=(-26, 8, 14), hd=(-26, 10, 10), look=0.0, jaw=38.0, trail=-10.0, cape=10.0, spread=14.0, amp=10.0, lvl=1.0,
          W=((0.40, 0.0, 0.80), (0.5, -0.3, 0.8), (0, 1, 0.3), (0.6, -0.4, -0.8)), O=((-0.42, 0.05, 0.82), (0, 1, 0), (-0.7, 0.2, 0.7)))
    D.key(0.30, "e", hip=(0, -0.08, 0.12), hr=(-6, -4, -6), tr=(-18, -8, -8), hd=(-22, -12, -10), jaw=34.0, wfree=1.0, free=1.0,
          w=(0.40, 0.05, 0.86), o=(-0.40, 0.08, 0.86), spread=18.0, trail=0.0)
    D.key(land, "i", hip=(0, -0.04, -0.40), hr=(25, 6, 0), tr=(45, 10, 10), hd=(10, 15, 20), jaw=20.0, w=(0.36, 0.2, 0.55), o=(-0.36, 0.2, 0.55),
          spread=0.0, amp=0.0, trail=0.0, cape=0.0, empty=1.0)
    D.key(0.72, "o", tr=(40, 10, 10), hd=(4, 15, 22))
    D.key(0.84, "i", tr=(50, 12, 12), hd=(14, 18, 26), jaw=14.0)
    D.key(1.0, "e", jaw=16.0)

    def dstate(t):
        s = D(t)
        k = bump(t, 0.1, 0.2, 0.4)
        add(s, tr=(4 * k * rattle(t, 13), 5 * k * rattle(t, 11, 0.4), 0), hd=(0, 8 * k * rattle(t, 12, 0.2), 0))
        return s

    B.measure()

    def crumple(p, s, t):
        e = s["empty"]
        if e <= 0:
            return
        # the body inside wastes away; bones and skull keep their size
        p.scale("gut", 1 - 0.3 * e); p.scale("ribs", 1 - 0.35 * e)
        for sd, k in (("R", 1), ("L", -1)):
            p.move(f"arm.{sd}", -0.05 * k * e, 0, -0.04 * e)
        c = p.where("hips")
        # tatters pool outward on the ground
        for i, ch in enumerate(R.chains):
            o = R.out(i)
            o = rotm(0, 0, 18 * math.sin(i * 2.3)) @ o
            hang(p, ch, (o[0], o[1], -0.5), 0.85 * e, floor=0.06 + 0.012 * (i % 2), spread=o)
        hang(p, cape_b, (0.1, -1, -0.6), 0.8 * e, floor=0.08, spread=(0, -1, 0))
        g = seg(t, 0.40, land + 0.04)
        hop = 0.03 * bump(t, land, land + 0.07, land + 0.16)
        lay_arm(B, p, "R", (c[0] + 0.32, c[1] + 0.20, 0.06 + hop), (0.5, -0.6, 0.3), g)
        lay_arm(B, p, "L", (c[0] - 0.32, c[1] + 0.14, 0.07 + hop), (-0.5, -0.6, 0.3), g)
        # skull and pauldrons drop onto the heap
        def settle(b, xy, M, lift, w, arc=0.0):
            if w <= 0:
                return
            tgt = B.rest_on(b, M, (c[0] + xy[0], c[1] + xy[1]), lift)
            cur, M0 = p.where(b), p.grot(b)
            p.place(b, lerp(cur, tgt, w) + V(0, 0, arc), slerp(M0, M, w))
        g2 = fall(t, 0.42, land + 0.05, 1.5)
        settle("head", (0.03, 0.22), rotm(-28, 25, -25), -0.01, g2, hop * 1.3)
        settle("paul.L", (-0.17, -0.02), rotm(10, -35, 30), 0.07, fall(t, 0.40, land, 1.5), hop)
        settle("paul.R", (0.16, -0.06), rotm(-10, 40, -20), 0.07, fall(t, 0.43, land + 0.03, 1.5), hop)
        settle("tome", (-0.22, 0.26), rotm(-90, 0, 20), 0.0, fall(t, 0.36, land - 0.04, 2), hop * 0.5)

    toss = Toss(B, "R", B.posed(dstate(0.14), "death", 0.14), 0.14, 0.50, (0.50, 0.0, 0.075), gear((0.15, 1, 0.08), (0.2, 0, 1)), arc=0.12)

    def dpost(p, s, t):
        crumple(p, s, t)
        toss(p, t)
    B.clip("death", 1.6, dstate, post=dpost, land=land)
    return m
