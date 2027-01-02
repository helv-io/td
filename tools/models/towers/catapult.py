"""The catapult family: three wheeled throwing engines on stone bases, the
Trebuchet and the Fire Bombard. Every engine rides on one aim bone at the
centre of its deck and throws toward +y. Its crew rides with it, and each
level plays its own shot: loosing, cheering or ducking, winching back and
heaving in fresh ammunition."""
from kit import *
from kit import scenery as S
from kit.scenery import (TAU, UP, Batch, Faces, ramp3, hsh, col, over, facing, polar, outward, rect,
                         revolve, prism, cbox, flatpoly, disc, surface, Courses, masonry, round_s, course,
                         grime, shade_under, arch_pts, tile, adiff)
from kit.tower import back, TINY
from kit.tw_catapult import *


def build(level):
    return [tier0, tier1, tier2, trebuchet, bombard][level]()


def shop(T, pal=OAK, tone=0.52):
    K = Shop(T)
    K.new("wd", wood(pal, tone), ao=0.6, gloss=0.1)
    K.new("ir", forged(STEEL, 0.46, rust=0.15), gloss=0.45, metal=0.35, ao=0.5, texel=1.1)
    K.new("gd", forged(BRASS, 0.5, amt=0.35), gloss=0.6, metal=0.4, ao=0.5, texel=1.1)
    K.new("rp", rope(), ao=0.5, texel=0.9)
    K.new("rk", rock(), ao=0.6, texel=1.3)
    return K


# ================================================================ the wheeled engine
def dirn(e):
    """Direction of an arm raised e degrees from lying backward."""
    return V(0, -math.cos(math.radians(e)), math.sin(math.radians(e)))


def upn(e):
    """The upper side of that arm."""
    return V(0, math.sin(math.radians(e)), math.cos(math.radians(e)))


class Engine:
    pass


def engine(T, K, deck, s, lv, off=(0, 0), tall=0.40, reach=0.52, rest=16.0, cranks=(1,), cup=1.0, wide=1.0, spread=0.2, cluster=False):
    """Builds the catapult on the deck. lv 0 plain, 1 iron bound, 2 brass.
    Returns its measures in model space and helpers to pose it."""
    E = Engine()
    O = V(off[0], off[1], deck)
    W = lambda *a: O + (V(a[0]) if len(a) == 1 else V(*a)) * s
    E.W, E.s, E.O = W, s, O

    R = 0.105            # wheels
    HX = 0.15 * wide     # rails
    WX = HX + 0.085
    WY = 0.16
    RZ = 0.14
    Y0, Y1 = -0.27, 0.27
    REST, STOP = rest, 90.0
    AL = reach
    AW, AD = 0.11, 0.115
    BAR = 0.052
    PIV = V(0, -0.06, 0.25)
    D, U = dirn(REST), upn(REST)
    hitp = PIV + dirn(STOP) * tall + upn(STOP) * (AD / 2 + BAR + 0.012)
    BY, BZ = float(hitp[1]), float(hitp[2])
    SPREAD = spread

    T.aim((0, 0, deck))
    T.bone("frame", "aim", W(0, 0, 0))
    T.bone("axleF", "frame", W(0, WY, R))
    T.bone("axleB", "frame", W(0, -WY, R))
    T.bone("bar", "frame", W(0, BY, BZ))
    T.bone("arm", "frame", W(PIV), W(PIV + D * 0.3))
    ELB = PIV + D * 0.24
    T.bone("arm2", "arm", W(ELB), W(PIV + D * AL))
    CUP = PIV + D * AL
    CR, CH = 0.135 * cup, 0.17 * cup * (0.8 if cluster else 1)
    CB = CUP - V(0, 0, CH * 0.55)
    SR = 0.125 * cup
    STONE = CB + V(0, 0, CH + 0.04 * cup)
    WIN = V(0, -0.2, 0.33)
    T.bone("winch", "frame", W(WIN))
    # a cluster throws three stones at once, each from its own muzzle
    if cluster:
        load_ = [("stone", STONE + V(0, -0.06, 0.02), SR * 0.85), ("stone1", STONE + V(0.085, 0.06, -0.01), SR * 0.66),
                 ("stone2", STONE + V(-0.085, 0.06, -0.01), SR * 0.66)]
    else:
        load_ = [("stone", STONE, SR)]
    E.stones = [n for n, _, _ in load_]
    for n, c, _ in load_:
        T.bone(n, "arm2", W(c))
        T.fx("muzzle", W(c), bone="arm2")

    K.place(None, O, s)
    K.on("frame")
    wd, ir, gd, rp = K.wd, K.ir, K.gd, K.rp
    fit = gd if lv == 2 else ir

    # ---- chassis
    for sx in (-1, 1):
        b = Beam(wd, (sx * HX, Y0, RZ), (sx * HX, Y1, RZ), 0.11, 0.12, bev=0.022, hide=("-y",))
        inner = "-x" if b.x[0] * sx > 0 else "+x"
        if lv == 0:
            for y in (Y0, Y1):
                boss(ir, (sx * HX, y, RZ), (0, np.sign(y), 0), 0.024, seg=5)
        elif lv == 1:
            for u in (0.045, 0.955):
                b.band(ir, u, 0.055, 0.011, rivet=0.016, hide=("-y",))
            b.band(ir, 0.5, 0.07, 0.011, rivet=0.018, hide=("-y", inner))
        else:
            for y in (Y0, Y1):
                lozenge(gd, (sx * HX, y, RZ), (0, np.sign(y), 0), 0.05, 0.025)
            lozenge(gd, (sx * (HX + 0.055), 0.0, RZ), (sx, 0, 0), 0.05, 0.026)
    for y in (-0.225, 0.225):
        spar(wd, (-HX, y, RZ - 0.005), (HX, y, RZ - 0.005), 0.09, 0.095, caps=(False, False), hide=("-y",), tone=-0.08, bev=0.016)
    if lv == 2:
        # brass ram prow
        turn(gd, (0, 0.27, RZ + 0.0), Y_, [(0.06, 0.0), (0.045, 0.04), (0, 0.11)], 6, 0.05, 4, hard=40)
    elif lv == 1:
        plate(ir, (0, 0.27, RZ - 0.005), (0, 1, 0), 0.13, 0.075, 0.012, rivet=0.016, n=2)

    # ---- A frames
    for sx in (-1, 1):
        x = sx * HX
        top = V(x, BY, BZ)
        inner = "-y" if sx > 0 else "+y"
        for fy in (BY - SPREAD, BY + SPREAD):
            foot = V(x, fy, RZ + 0.03)
            leg = Beam(wd, foot, top + (top - foot) * 0.05, 0.105, 0.095, side=X_, caps=(False, False), bev=0.02, taper=0.84)
            if lv == 0:
                leg.band(rp, 0.22, 0.06, 0.01, rivet=0, hide=(inner,))
            elif lv == 1:
                leg.band(ir, 0.5, 0.065, 0.012, rivet=0.018, hide=(inner,))
                leg.band(ir, 0.15, 0.055, 0.012, rivet=0.016, hide=(inner,))
            else:
                leg.band(gd, 0.15, 0.1, 0.018, rivet=0.022, hide=(inner,))
                leg.band(gd, 0.58, 0.045, 0.011, rivet=0, hide=(inner,))
        tz = RZ + 0.2
        f = (tz - RZ - 0.03) / (BZ - RZ - 0.03)
        sp = SPREAD * (1 - f)
        spar(wd, (x, BY - sp, tz), (x, BY + sp, tz), 0.07, 0.065, side=X_, caps=(False, False), cheap=True, tone=-0.1)
        if lv == 0:
            block(wd, top + V(0, 0, 0.012), (0.105, 0.14, 0.15), bev=0.03, tone=0.05, hide=("-z",))
        elif lv == 1:
            block(ir, top + V(0, 0, 0.012), (0.11, 0.145, 0.155), bev=0.022, k=(0, 0.02, 1), hide=("-z",))
        else:
            block(ir, top + V(0, 0, 0.012), (0.11, 0.145, 0.155), bev=0.022, tone=-0.05, hide=("-z",))
            turn(gd, top + V(sx * 0.052, 0, 0), X_ * sx, [(0.085, 0), (0.08, 0.028), (0.042, 0.034), (0, 0.07)], 7, 0.05, 1, hard=35, a0=22.5)
            turn(gd, top + V(0, 0, 0.085), UP, [(0.045, 0), (0.025, 0.04), (0, 0.12)], 5, 0.08, 4, hard=40)

    # ---- torsion skein
    turn(rp, PIV, X_, [(0.052, -HX), (0.06, 0), (0.052, HX)], 8, 0.0, 1, hard=60)
    for sx in (-1, 1):
        block(wd, (sx * HX, PIV[1], PIV[2] - 0.02), (0.085, 0.12, 0.12), bev=0.018, hide=("-z",), cheap=True, tone=-0.05)
        turn(fit, (sx * (HX + 0.042), PIV[1], PIV[2] + 0.01), X_ * sx, [(0.05, -0.01), (0.045, 0.018), (0, 0.04)], 7, 0.06, 1, hard=35)

    # ---- windlass posts
    for sx in (-1, 1):
        spar(wd, (sx * (HX - 0.01), WIN[1], RZ), (sx * (HX - 0.01), WIN[1], WIN[2] + 0.05), 0.07, 0.05, side=X_, cheap=True, caps=(False, True), tone=-0.08)

    # ---- crossbar with its padded stop
    K.on("bar")
    ext = HX + 0.14 if lv < 2 else HX
    bar = Beam(wd, (-ext, BY, BZ), (ext, BY, BZ), 2 * BAR, 2 * BAR, bev=0.02, tone=0.06, caps=(lv < 2, lv < 2))
    if lv < 2:
        for u in (0.07, 0.93):
            if lv == 0:
                bar.band(rp, u, 0.04, 0.009, rivet=0)
            else:
                bar.band(ir, u, 0.045, 0.011, rivet=0.014)
    turn(rp, (0, BY, BZ), X_, [(0.062, -0.07), (0.075, 0), (0.062, 0.07)], 8, -0.1, 1, hard=60)

    # ---- wheels
    for nm, y in (("axleF", WY), ("axleB", -WY)):
        K.on(nm)
        for sx in (-1, 1):
            wheel(wd, ir, fit, (sx * WX, y, R), sx, R, 0.07, 9 if lv == 2 else 10, tire=0.22 if lv == 0 else 0.26,
                  rivets=5 if lv else 0)
        rod(wd, (-WX, y, R), (WX, y, R), 0.026, seg=4, caps=(False, False), tone=-0.2)

    # ---- windlass and cranks
    K.on("winch")
    turn(rp, WIN, X_, [(0.04, -HX + 0.03), (0.048, 0), (0.04, HX - 0.03)], 7, 0.05, 1, hard=60)
    E.cranks = {}
    CK = 0.085
    for sx in cranks:
        c = WIN + V(sx * (WX + 0.035), 0, 0)
        rod(ir, WIN + V(sx * (HX - 0.04), 0, 0), c, 0.02, seg=5, caps=(False, False))
        crank(wd, fit, c, X_ * sx, CK, 0.07, wheel_=True)
        E.cranks[sx] = (W(c), X_ * sx, CK * s)
    for sx in (-1, 1):
        if sx not in cranks:
            c = WIN + V(sx * (HX + 0.03), 0, 0)
            turn(fit, c, X_ * sx, [(0.045, -0.01), (0.04, 0.015), (0, 0.03)], 6, 0.1, 4)

    # ---- arm
    K.on("arm")
    turn(wd if lv < 2 else ir, PIV, X_, [(0.085, -0.06), (0.085, 0.06)], 8, 0.05, 1, cap0=True, cap1=True)
    spar(wd, PIV - D * 0.02, ELB + D * 0.03, AW, AD, side=U, caps=(False, False), bev=0.02, taper=0.95, tone=0.07)
    K.on("arm2")
    end = PIV + D * (AL - CR * 0.7)
    arm = Beam(wd, ELB - D * 0.01, end, AW * 0.95, AD * 0.95, side=U, caps=(False, False), bev=0.02, taper=0.9, tone=0.07)
    arm.band(ir if lv < 2 else gd, 0.08, 0.055, 0.012, rivet=0.015)
    arm.band(fit, 0.72, 0.065 if lv == 2 else 0.05, 0.018 if lv == 2 else 0.013, rivet=0.018)

    rb = CR * 0.74
    prof = [(0, 0), (rb, 0), (CR * 0.9, CH * 0.5), (CR, CH), (CR * 0.8, CH), (CR * 0.6, CH * 0.3)]
    turn(wd, CB, UP, prof, 10, 0.08, 2, 10, hard=50, cap1=True)
    rad = lambda f: float(np.interp(f, [0, 0.5, 1], [rb, CR * 0.9, CR]))

    def hoopb(b, f0, f1, th=0.012, n=0, lip=False):
        z0, z1 = f0 * CH, f1 * CH
        pr = [(rad(f0) + th * 0.6, z0), (rad(f1) + th, z1 - 0.004), (rad(f1) - (0.03 if lip else 0.004), z1 + (0.008 if lip else 0))]
        turn(b, CB, UP, pr, 10, 0.12 if b is wd else 0.04, 1, n, 0.0, hard=50)
    if lv == 0:
        hoopb(wd, 0.76, 1.0, 0.013, lip=True)
        hoopb(wd, 0.04, 0.24, 0.011)
    elif lv == 1:
        hoopb(wd, 0.84, 1.0, 0.01, lip=True)
        hoopb(ir, 0.48, 0.76, 0.014, 8)
        hoopb(ir, 0.02, 0.26, 0.013, 6)
    else:
        hoopb(gd, 0.66, 1.0, 0.017, 8, lip=True)
        hoopb(gd, 0.02, 0.28, 0.014, 6)

    for i, (n, c, r_) in enumerate(load_):
        K.on(n)
        if cluster:
            boulder(K.rk, c, r_, seed=8 + i, seg=8 if i == 0 else 7, rings=5 if i == 0 else 4, rough=0.2, squash=(1, 1, 1.05), lo=-70, tone=0.06 * i)
        else:
            boulder(K.rk, c, r_, seed=4 + lv, seg=9, rings=6, rough=0.2, squash=(1, 1, 1.08), lo=-70)

    K.place()
    K.on("root")
    E.line = Line(T, W(WIN + V(0, 0, 0.03)), W(arm.at(0.35, 0, -0.8)), r=0.015 * s)

    E.SW = STOP - REST
    E.stone, E.win = W(STONE), W(WIN)
    E.bar, E.ext, E.hx = W(0, BY, BZ), ext * s, HX * s

    def drive(p, a=0.0, bend=0.0, spin_=0.0, go=0.0, hop=0.0, buck=0.0, rear=0.0, roll=0.0, yaw=0.0, knock=0.0, x=0.0, line=1.0):
        """a: arm above rest. buck tips onto the front wheels, rear onto the back."""
        p.move("frame", x * s, go * s, hop * s)
        if yaw:
            p.rot("frame", 0, 0, yaw)
        if buck:
            rock_about(p, "frame", W(0, WY, 0), rotm(buck))
        if rear:
            rock_about(p, "frame", W(0, -WY, 0), rotm(-rear))
        if roll:
            p.rot("frame", 0, roll)
        for nm in ("axleF", "axleB"):
            p.rot(nm, math.degrees(go / R))
        p.rot("arm", a)
        p.rot("arm2", bend)
        p.rot("winch", spin_)
        p.move("bar", 0, 0.03 * s * knock, 0.01 * s * knock)
        p.rot("bar", 0, 4 * knock)
        E.line.pose(p, line)
    E.drive = drive
    return E


def cranking(p, c, E, sx, ang, w, both=True, side=1):
    ctr, ax, r = E.cranks[sx]
    # the crank turns with the windlass, whose pitch runs the other way on -x
    return crank_hands(p, c, p.where("frame", ctr), ax, -sx * ang, r, w, both, side, 0.045 * E.s)


def extras(T, crew=(), arm="arm", lift=40, stone="stone", line=None, only=("build", "upgrade", "sell")):
    """Character for the stock clips."""
    def over_(p, c, w, **kw):
        if w <= 0:
            return
        ids = [p.i(b) for b in (c.b, c.hd, c.aL, c.aR, c.lL, c.lR) if b]
        keep = [(p.R[i].copy(), p.T[i].copy(), p.S[i]) for i in ids]
        c.pose(p, **kw)
        if w < 1:
            for i, (R0, T0, S0) in zip(ids, keep):
                p.R[i] = slerp(R0, p.R[i], w); p.T[i] = lerp(T0, p.T[i], w); p.S[i] = lerp(S0, p.S[i], w)

    ammo = (stone,) if isinstance(stone, str) else tuple(stone or ())

    def rise(p, t):
        if arm:
            p.rot(arm, lift * (1 - back(lin(t, 0.6, 0.95), 1.2)))
        for i, n in enumerate(ammo):
            reload(p, n, t, -1, 0.78 + 0.03 * i, 0.98, 0.4)
        for i, c in enumerate(crew):
            a = 0.68 + 0.04 * i
            over_(p, c, 1 - seg(t, 0.9, 1.0), z=hops(t, a + 0.05, 0.98, 1, 0.1), sc=max(TINY, back(lin(t, a, a + 0.15))), **CHEER)

    def grow(p, t):
        if arm:
            p.rot(arm, lift * 0.8 * (1 - back(lin(t, 0.45, 0.9), 1.4)))
        for i, n in enumerate(ammo):
            reload(p, n, t, -1, 0.7 + 0.04 * i, 0.92 + 0.03 * i, 0.4)
        for i, c in enumerate(crew):
            a = 0.45 + 0.05 * i
            over_(p, c, env(t, a - 0.1, a, 0.88, 1.0), z=hops(t, a, 0.95, 2, 0.08), **CHEER)

    def wreck(p, t):
        if arm:
            p.rot(arm, lift * 1.3 * snap(t, 0.05, 0.3) - lift * 0.5 * fall(t, 0.3, 0.6))
        for i, n in enumerate(ammo):
            u = lin(t, 0.05, 0.5)
            p.move(n, (0.25, -0.3, 0.05)[i] * u, (-0.3, -0.2, -0.4)[i] * u, 0.5 * 4 * u * (1 - u) - 0.3 * u)
            p.scale(n, max(TINY, 1 - seg(t, 0.4, 0.6)))
        for i, c in enumerate(crew):
            u = lin(t, 0.03 * i, 0.55)
            over_(p, c, seg(t, 0, 0.08), y=-0.25 * u, z=hops(u, 0, 1, 1, 0.35) - 0.2 * u, lean=-200 * u, lf=20,
                  lo=120 + 30 * math.sin(t * 40), rf=20, ro=120 - 30 * math.sin(t * 40), sc=max(TINY, 1 - seg(t, 0.4, 0.6)))

    def tied(fn):
        def f(p, t):
            fn(p, t)
            if line:
                line.pose(p)
        return f
    for nm, fn in (("build", rise), ("upgrade", grow), ("sell", wreck)):
        if nm in only:
            T.also(nm, tied(fn))


def perform(p, c, t, keys_, **more):
    """Pose a crewman from a keyed performance."""
    c.pose(p, **plus(keys_(t), **more))


def play(c, base, ph, end, *ks):
    """A performance of whole poses that leaves the idle stance and returns
    to it at `end`."""
    rest = c.idle(0.0, ph, **base)
    return act((0, rest), *ks, (end, rest))


def idler(T, c, base, ph=0.0, fn=None):
    def f(p, t):
        a = c.idle(t, ph, **base)
        if fn:
            a = fn(a, t)
        c.pose(p, **a)
    T.add_move(f)


def face_to(a, b):
    """Yaw that looks from a toward b."""
    d = V(b) - V(a)
    return math.degrees(math.atan2(-d[0], d[1]))


def local(c, target):
    """Offset in a crewman's frame that takes him to a world point."""
    d = c.Fi @ (V(target) - c.at)
    return dict(x=float(d[0]), y=float(d[1]))


def tray(K, c, r=0.1, seed=1, n=3):
    """A low crate of spare stones."""
    c = V(c)
    for sx in (-1, 1):
        spar(K.wd, c + V(sx * r, -r, 0.035), c + V(sx * r, r, 0.035), 0.025, 0.07, cheap=True, hide=("-y",), tone=-0.02)
        spar(K.wd, c + V(-r, sx * r, 0.035), c + V(r, sx * r, 0.035), 0.025, 0.07, cheap=True, hide=("-y",), caps=(False, False), tone=-0.08)
    pts = [(-0.4, -0.35), (0.42, -0.2), (0.0, 0.42)][:n]
    for i, (x, y) in enumerate(pts):
        boulder(K.rk, c + V(x * r, y * r, 0.07), r * 0.55, seed * 7 + i, 6, 3, 0.18, lo=-40)


def mallet(K, c, sx=1, L=0.2, big=1.0, head=None, band=None):
    """A mallet in a fist, its haft pointing ahead of the hanging arm."""
    g = c.grip(sx)
    d, ax = c.vec(0, 1, 0), c.vec(0, 0, 1)
    K.on(c.aR if sx > 0 else c.aL)
    rod(K.wd, g - d * 0.05, g + d * L, 0.018, seg=5, tone=0.25)
    e = g + d * L
    turn(head or K.wd, e, ax, [(0.04 * big, -0.06 * big), (0.05 * big, -0.045 * big), (0.05 * big, 0.045 * big), (0.04 * big, 0.06 * big)], 7, 0.3, 1, cap0=True, cap1=True)
    turn(band or K.ir, e, ax, [(0.054 * big, -0.018), (0.054 * big, 0.018)], 7, 0.1, 1)
    K.on("root")
    return e


def held(p, c, up=0.07):
    return (c.hand(p, 1) + c.hand(p, -1)) / 2 + V(0, 0, up)


def G(base_, **kw):
    d = dict(base_); d.update(kw); return d


def sword(K, c, sx=1, L=0.26, tilt=0.0):
    """A broad sword in a fist, pointing ahead of the hanging arm or
    `tilt` degrees further down the arm."""
    g = c.grip(sx)
    a = math.radians(tilt)
    d = c.vec(0, math.cos(a), -math.sin(a))
    w = c.vec(0, math.sin(a), math.cos(a))
    K.on(c.aR if sx > 0 else c.aL)
    bl = K.new("blade", forged(("#5a6478", "#8a96ac", "#b8c4d8", "#dce6f4", "#ffffff"), 0.55, amt=0.2), gloss=0.6, metal=0.2, ao=0.2, glow=0.15)
    bl.bone = K.wd.bone
    spar(bl, g + d * 0.03, g + d * L, 0.07, 0.024, side=norm(c.vec(1, 0, 0) + w * 0.6), cheap=True, taper=0.15, mid=[(0.8, 0.85)], caps=(False, False))
    spar(K.gd, g + d * 0.035 - w * 0.065, g + d * 0.035 + w * 0.065, 0.032, 0.032, side=d, cheap=True)
    ball(K.gd, g - d * 0.045, 0.022, 5, 2)
    K.on("root")


def wield(p, bone, grip, d, rest_d=UP):
    """Hold a free prop, modelled along rest_d from its bone, at `grip`
    pointing along d."""
    p.place(bone, grip, between(rest_d, d))


def stand(c, x, y, tx=None, ty=None, yaw=0.0, z=0.0):
    """Pose offsets that stand a crewman at (x, y), looking at (tx, ty)."""
    if tx is not None:
        yaw = (face_to((x, y, 0), (tx, ty, 0)) - c.yaw + 180) % 360 - 180
    return dict(local(c, V(x, y, c.at[2])), yaw=yaw, z=z)


def stump(K, c, h=0.14, r=0.045, cap=None):
    """A squat post on the deck."""
    c = V(c)
    block(K.wd, c + V(0, 0, h / 2), (2 * r, 2 * r, h), bev=0.014, hide=("-z",), cheap=True, tone=-0.02)
    block(cap or K.ir, c + V(0, 0, h), (2 * r + 0.02, 2 * r + 0.02, 0.03), bev=0.008, hide=("-z",), cheap=True)


def red(K):
    """Red paint for knobs and markers."""
    if "red" not in K.b:
        K.new("red", plain("#c8321e", 0.15), gloss=0.4, ao=0.4, texel=0.6)
    K.b["red"].bone = K.wd.bone
    return K.b["red"]


# ================================================================ level 0
def stones(pal=SANDSTONE, seed=3, g=0.25):
    st = Batch(S.stone_painter(pal, edge=0.024), seed=seed, ao=0.7)
    st.post.append(grime(g, 0.28))
    return st


def tier0():
    T = Keep("catapult-0")
    K = shop(T)
    sw = Swatch(T)
    st = stones(g=0.12)
    R, DECK = 0.57, 0.15
    course(st, (0, 0), R, 0.0, 0.08, 18, depth=0.12, bev=0.02, gap=0.012, jit=0.006, tone=-0.07, vary=0.25)
    course(st, (0, 0), R - 0.02, 0.07, 0.08, 16, depth=0.09, bev=0.02, gap=0.012, a0=9, jit=0.005, tone=0.04, vary=0.25, back=True, hv=0.03)
    surface(T, revolve([(R - 0.03, 0.0), (R - 0.04, DECK - 0.01)], 16), lambda t: col(SANDSTONE["mortar"], len(t.x)), texel=0.3)

    def floor(t):
        c = cobbles(t.x, t.y, t.p, COBBLE, 0.12)
        r = np.hypot(t.x, t.y)
        return c * (0.75 + 0.25 * sstep(R - 0.1, R - 0.18, r) - 0.12 * sstep(0.42, 0.1, r))[:, None]
    surface(T, disc((0, 0, DECK), R - 0.09, 16, rings=2), floor, ao=0.6, texel=1.1)

    E = engine(T, K, DECK, 1.06, 0, off=(-0.13, 0.08), tall=0.44, reach=0.52, rest=12, cranks=(1,), cup=1.05)

    # release lever and a tray of spare stones, riding with the engine
    K.on("aim")
    PB = V(0.3, 0.24, DECK)
    stump(K, PB, 0.1)
    PILE = V(0.17, -0.39, DECK)
    tray(K, PILE, 0.085)
    LV = PB + V(0, 0, 0.11)
    LT = LV + V(0.0, 0.03, 0.2)
    T.bone("lever", "aim", LV, LT)
    K.on("lever")
    rod(K.wd, LV, LT, 0.02, 0.017, seg=5, tone=0.15)
    ball(red(K), LT, 0.04, 6, 4)
    # a pennant on the far end of the crossbar
    K.on("frame")
    pb = V(E.O[0] - E.ext + 0.04, E.bar[1], E.bar[2])
    rod(K.wd, pb, pb + V(0, 0, 0.24), 0.016, 0.012, seg=5)
    ball(K.gd, pb + V(0, 0, 0.25), 0.025, 5, 3)
    pennant(T, "frame", pb + V(0, 0, 0.22), (-0.7, -0.7, 0), 0.26, 0.14, "pen")
    K.on("root")

    home = V(0.38, -0.04, DECK)
    c = Hand(T, sw, "lad", home, 30, h=0.5, coat="#3a62c8", trim="#e8c060", apron="#e8dcc0", hat="cap", hatc="#c8402a", legs="#5a4a3a", hair="#7a4020", walk=True)
    K.emit(); sw.emit(); st.emit(T)

    base = dict(lf=15, rf=15, lo=6, ro=6)

    def fidget(a, t):
        # scratches his head
        k = env(t, 0.4, 0.5, 0.7, 0.8)
        return plus(a, rf=150 * k, rt=50 * k + 8 * k * math.sin(TAU * 12 * t), cock=-10 * k, look=-a["look"] * k)
    idler(T, c, base, 0.1, fidget)

    S_ = Shot(2.125, 0.42)
    H = S_.hit
    GO = H - 4 / 24
    SW = E.SW
    W0, W1 = 0.94, 1.3
    SHOW, TOSS, LAND = 1.4, 1.54, 1.7
    A = stand(c, 0.36, 0.08, PB[0], PB[1])
    B = stand(c, 0.39, -0.04, PB[0], PB[1])
    Y = stand(c, 0.34, -0.2, yaw=-50)
    C = stand(c, 0.36, E.win[1] - 0.1, 0.15, E.win[1] + 0.02)
    Dp = stand(c, 0.33, -0.27, PILE[0], PILE[1])
    F = stand(c, 0.3, -0.3, E.stone[0], E.stone[1])
    keys_ = play(c, base, 0.1, 2.09,
        (0.1, G(A, lean=20, lf=80, rf=80, lt=20, rt=20)),
        (GO - 0.04, G(A, lean=28, z=-0.02, lf=70, rf=70, lt=20, rt=20, nod=10)),
        (GO + 0.04, G(A, lean=-28, lf=110, rf=110, lt=15, rt=15, nod=-15), "s"),
        # bowled over onto his backside
        (H + 0.08, G(B, z=0.14, lean=-40, sit=40, lf=120, lo=50, rf=120, ro=50, nod=-10), "q"),
        (H + 0.2, G(B, z=-0.06, lean=-35, sit=70, lf=60, lo=70, rf=60, ro=70, nod=20), "f"),
        (H + 0.36, G(B, z=-0.06, lean=-30, sit=70, lf=50, lo=60, rf=50, ro=60, nod=25)),
        (W0, G(C, lean=12, lf=80, rf=80), "o"),
        (W1, G(C, lean=12, lf=80, rf=80)),
        (SHOW, G(Dp, **G(HOLD, lean=40, z=-0.02))),
        (SHOW + 0.08, G(Dp, **LIFT)),
        (TOSS, G(F, **G(LIFT, lean=-18))),
        (TOSS + 0.07, G(F, lean=22, lf=110, rf=110, lt=10, rt=10), "s"),
        (LAND + 0.12, G(Y, **CHEER)),
        (1.97, G(Y, **CHEER)),
    )

    def shoot(p, t):
        pull = ratchet(t, W0, W1, 4, 0.3)
        if t <= GO:
            a = -8 * seg(t, 0.08, GO) + 1.0 * math.sin(t * 70) * seg(t, 0.1, 0.2)
        elif t <= H:
            a = lerp(-8, SW - 12, lin(t, GO, H) ** 1.5)
        elif t <= W0:
            a = track(t, (H, SW - 12), (H + 0.04, SW + 2, "l"), (H + 0.17, SW - 22, "q"), (H + 0.3, SW - 3), (H + 0.42, SW - 12), (W0, SW - 8))
        else:
            a = lerp(SW - 8, 0, pull) - 4 * bump(t, LAND - 0.02, LAND + 0.05, 1.97)
        bend = track(t, (0, 0), (GO, -8), (GO + 0.1, -16, "l"), (H, 3, "l"), (H + 0.06, 16, "l"), (H + 0.17, -9), (H + 0.3, 5), (H + 0.45, 0))
        sp = -60 * seg(t, 0.08, GO) + 420 * lin(t, GO, H + 0.1) - 360 * pull
        tense = env(t, 0.05, 0.2, GO, GO + 0.08)
        buck = track(t, (GO + 0.08, 0), (H + 0.1, 16, "q"), (H + 0.28, 0, "f"), (H + 0.36, 5, "q"), (H + 0.44, 0, "f"))
        go = -0.03 * tense + track(t, (GO + 0.08, 0), (H + 0.14, 0.06, "q"), (0.8, 0.05), (W0, 0))
        E.drive(p, a, bend + 4 * shake(t, LAND, 1.99, 2), sp, go, hop=0.03 * buck / 16, buck=buck, rear=5 * tense,
                roll=1.5 * tense * math.sin(t * 60) + 4 * shake(t, H + 0.25, 1.0, 3), line=1 - env(t, GO, GO + 0.08, W0 - 0.12, W0), knock=track(t, (H, 0), (H + 0.06, 1.2, "l"), (H + 0.4, 0, "o")))
        pullax = norm(np.cross(UP, V(0.36 - PB[0], 0.08 - PB[1], 0)))
        p.turn("lever", pullax, track(t, (0.1, 0), (GO - 0.04, -12), (GO + 0.04, 50, "s"), (W0, 50), (W1, 0)))

        cw = env(t, W0 - 0.06, W0 + 0.02, W1 - 0.02, W1 + 0.05)
        kick = env(t, H + 0.15, H + 0.2, H + 0.34, H + 0.42)
        ph = math.radians(sp)
        hopz = hops(t, 0, 0.1, 1, 0.05) + hops(t, H + 0.38, W0, 1, 0.12) + hops(t, W1, SHOW, 1, 0.05) + hops(t, LAND + 0.04, 2.02, 2, 0.08)
        perform(p, c, t, keys_, z=hopz + 0.015 * cw * math.sin(ph), side=8 * cw * math.cos(ph),
                stride=30 * kick * math.sin(t * 40), lf=30 * kick * math.sin(t * 45), rf=-30 * kick * math.sin(t * 45), look=25 * kick * math.sin(t * 30))
        gw = env(t, 0.03, 0.1, GO + 0.04, GO + 0.1)
        if gw > 0:
            tip = p.where("lever", LT)
            c.grab(p, 1, tip, gw); c.grab(p, -1, tip - V(0, 0, 0.05), gw)
        if cw > 0:
            cranking(p, c, E, 1, sp, cw)
        load(p, "stone", t, H + 0.02, SHOW, TOSS, LAND, lambda: held(p, c), 0.22)
    S_.done(T, shoot, draw=0.1, whoosh=GO + 0.04, slam=H + 0.04, crank=W0, load=LAND, cheer=LAND + 0.08)
    extras(T, [c], line=E.line)
    return T.done(cuts=[0.09, DECK - 0.005], split=3, style="wood")


# ================================================================ level 1
def wallpaint(C, pal=SANDSTONE, **kw):
    kw = dict(dict(gap=0.007, bev=0.02, cracks=0.12), **kw)

    def f(t):
        c = masonry(C, t.u, t.z, t.p, pal, **kw)
        flat = np.abs(t.n[:, 2]) > 0.75
        if flat.any():
            p = cobbles(t.x, t.y, t.p, pal, 0.16, 1.05, seed=8)
            p = np.where((t.n[:, 2] < 0)[:, None], p * 0.55, p)
            c = np.where(flat[:, None], p, c)
        return c
    return f


# ================================================================ round bastion
def bastion(T, K, st, pal, cpal, R, DECK, doors=(), banners=(), seed=1, merlons=16, mh=0.09, seg_=20, busy=(), lip=0.0, dentils=16, tiles=0.25):
    """A round, battered bastion with a crenellated parapet. doors and
    banners are angles. Returns the wall radius function and parapet size."""
    R0, R1 = R - 0.055, R - 0.085
    Z0, Z1 = 0.1, DECK - 0.1
    rad = lambda z: R0 + (R1 - R0) * min(1, max(0, (z - Z0) / (Z1 - Z0))) ** 0.8
    Rm = (R0 + R1) / 2
    C = Courses(TAU * Rm, 0.1, 0.18, seed=seed, z0=0.1)
    dark = pal is BASALT
    post = [grime(0.3, 0.3, "#2a2428" if dark else "#4a4034"), shade_under(Z1 + 0.02, 0.16, 0.35)]
    zs = np.linspace(0.05, Z1 + 0.01, 3)
    surface(T, revolve([(rad(z), z) for z in zs], seg_), lambda t: masonry(C, round_s(t, (0, 0), Rm), t.z, t.p, pal, gap=0.007, bev=0.02, cracks=0.12), post, ao=0.7)

    near = lambda a, L, w: any(abs(adiff(a, b)) < w for b in L)
    course(st, (0, 0), R, 0.0, 0.12, 14, depth=0.12, bev=0.025, lean=0.025, gap=0.012, jit=0.006, vary=0.2, tone=-0.03,
           skip=lambda a: near(a, doors, 14))

    PR = R - 0.01 + lip
    PZ, PT = Z1, DECK + 0.035
    for i in range(dentils):
        a = (i + 0.5) * 360 / dentils
        if near(a, doors, 10):
            continue
        dentil(st, polar(a, R1 - 0.01, PZ), outward(a), 0.08, 0.08, PR - R1 - 0.005)
    C3 = Courses(TAU * PR, 0.075, 0.16, seed=seed + 5, z0=PZ)
    surface(T, revolve([(R1 - 0.01, PZ), (PR, PZ + 0.01), (PR, PT - 0.012), (PR - 0.012, PT), (PR - 0.06, PT), (PR - 0.06, DECK)], seg_, hard=50),
            S.parapet_paint(C3, (0, 0), PR, pal, gap=0.006, bev=0.016, cracks=0.05), ao=0.7)
    course(st, (0, 0), PR + 0.004, PT - 0.005, mh, merlons, depth=0.068, bev=0.016, a0=0, jit=0.003, vary=0.0, hv=0.04, fill=0.58, back=True, tone=0.03)

    def floor(t):
        c = cobbles(t.x, t.y, t.p, cpal, 0.115, seed=seed)
        r = np.hypot(t.x, t.y)
        return c * (0.72 + 0.28 * sstep(PR - 0.06, PR - 0.16, r) - 0.12 * sstep(0.4, 0.1, r))[:, None]
    surface(T, disc((0, 0, DECK), PR - 0.055, seg_, rings=2), floor, ao=0.6)

    def skip(a, z, w, h):
        return near(a, doors, 24) or near(a, banners, 16) or near(a, busy, 14)
    S.wall_tiles(st, C, (0, 0), Rm, 0.12, Z1 - 0.05, d=0.024, chance=tiles, skip=skip, rad=rad, tone=0.03)
    return rad, PR, PZ


def gate(T, K, st, a, rad, R, w=0.17, h=0.27, arch=False, pal=OAK, cheap=False):
    """A doorway between two piers, with steps."""
    d = outward(a)
    X = np.cross(UP, d)
    z = 0.06
    o = d * (rad(z + h * 0.25) + 0.0) + UP * z
    # backing so the door sits in a flat porch
    M = facing(d)
    st.add(prism(rect(w + 0.1, h + 0.06) + [0, (h + 0.06) / 2], 0.1, 0.0, z0=-0.1, skip=(0,)), M, o, k=(-0.15, 0))
    doorway(T, st, K.ir, o, d, w, h, 0.05, 0.055, n=5, jambs=2, cheap=cheap, pal=pal, arch=arch)
    for s in (-1, 1):
        buttress(st, d * (rad(0.1) - 0.01) + X * s * (w / 2 + 0.1), d, 0.09, min(R + 0.05, 0.74) - rad(0.1), h + 0.02, 0.02)
    out = min(R + 0.06, 0.75)
    r0 = rad(z)
    brick(st, d * ((r0 + out) / 2 - 0.02), d, w + 0.12, out - r0 + 0.04, 0.035, 0.01, 0.03, jit=0)
    brick(st, d * ((r0 + out) / 2 - 0.04) + UP * 0.03, d, w + 0.1, out - r0, 0.035, 0.01, 0.06, jit=0)
    return o + UP * h * 0.4


def tier1():
    T = Keep("catapult-1")
    K = shop(T)
    sw = Swatch(T)
    st = stones(seed=5)
    DECK = 0.46
    RC = 0.16
    sq = lambda h, r=RC: rrect(h, h, r, 2, 2)
    H0, H1 = 0.51, 0.49         # half width of the wall at foot and head
    Z0, Z1 = 0.1, DECK - 0.1
    hw = lambda z: H0 + (H1 - H0) * min(1, max(0, (z - Z0) / (Z1 - Z0)))
    C = Courses(perimeter(sq(0.5)), 0.1, 0.18, seed=4, z0=0.1)
    post = [grime(0.3, 0.28), shade_under(Z1 + 0.02, 0.16, 0.35)]
    surface(T, shell([(sq(hw(z)), z) for z in (0.05, 0.25, Z1 + 0.01)]), wallpaint(C), post, ao=0.7)

    # plinth
    C2 = Courses(perimeter(sq(0.55)), 0.12, 0.2, seed=6, z0=0.0)
    surface(T, shell([(sq(0.55, 0.19), 0.0), (sq(0.545, 0.19), 0.09), (sq(0.525, 0.18), 0.115), (sq(0.49), 0.115)]),
            wallpaint(C2, gap=0.008, bev=0.022), [grime(0.2, 0.3)], ao=0.7)

    # corner piers
    for i in range(4):
        a = 45 + 90 * i
        d = outward(a)
        rc = (H0 - RC) * math.sqrt(2) + RC
        c = d * rc
        M = upright(d)
        hh = (Z1 - 0.14) / 2
        for j, (z, h, w, dep) in enumerate(((0.0, 0.14, 0.22, 0.18), (0.14, hh, 0.16, 0.14), (0.14 + hh, hh, 0.19, 0.13))):
            o = rect(w, dep, (0, 0, 0.04, 0.04))
            m = prism(o, h, 0.018, skip=(0,))
            k = np.clip(m.v[:, 2] / h, 0, 1)
            m.v[:, 1] -= 0.02 * k
            st.add(m, M, c - d * (dep / 2 - (0.075 if j == 0 else 0.035 - 0.012 * j)) + UP * z, k=(0.03 * (j % 2), 0))

    # parapet
    PH = 0.585
    PZ, PT = Z1, DECK + 0.035
    for i in range(4):
        d = outward(90 * i)
        X = np.cross(UP, d)
        for u in (-0.27, -0.09, 0.09, 0.27):
            dentil(st, d * (H1 - 0.01) + X * u + UP * PZ, d, 0.08, 0.08, 0.075)
    C3 = Courses(perimeter(sq(PH, 0.17)), 0.075, 0.17, seed=9, z0=PZ)
    surface(T, shell([(sq(H1 - 0.01), PZ), (sq(PH - 0.012, 0.17), PZ), (sq(PH, 0.17), PZ + 0.014), (sq(PH, 0.17), PT - 0.012),
                      (sq(PH - 0.012, 0.16), PT), (sq(PH - 0.055, 0.13), PT), (sq(PH - 0.055, 0.13), DECK)]),
            wallpaint(C3, gap=0.006, bev=0.016), ao=0.7)
    for p, d in walk(sq(PH - 0.03, 0.15), 16, 0.0):
        merlon(st, p + UP * (PT - 0.005), d, 0.13, 0.065, 0.08)

    def floor(t):
        c = cobbles(t.x, t.y, t.p, COBBLE, 0.115, seed=5)
        e = np.maximum(np.abs(t.x), np.abs(t.y))
        return c * (0.72 + 0.28 * sstep(0.52, 0.43, e) - 0.12 * sstep(0.35, 0.1, np.hypot(t.x, t.y)))[:, None]
    surface(T, flatpoly(sq(PH - 0.05, 0.13), DECK), floor, ao=0.6)

    # proud stones
    rng = np.random.default_rng(3)
    for i in range(4):
        d = outward(90 * i)
        X = np.cross(UP, d)
        for (u, z) in ((-0.24, 0.19), (0.23, 0.27), (0.22, 0.17), (-0.22, 0.28)):
            if i in (0, 2) and abs(u) < 0.2:
                continue
            if rng.random() < 0.3:
                continue
            M = facing(d + UP * 0.1)
            tile(st, d * (hw(z) - 0.004) + X * u + UP * z, M, rng.uniform(0.11, 0.15), 0.08, 0.02, tone=0.04)
    dark = []
    for i in (1, 3):
        d = outward(90 * i)
        S.slit(st, dark, d * (hw(0.23) - 0.004) + UP * 0.23, facing(d), w=0.045, h=0.12, fr=0.035)
    surface(T, join(dark), lambda t: col("#1c1820", len(t.x)), texel=0.3, ao=0)

    for i, a in enumerate((0, 180)):
        d = outward(a)
        hanger(T, K.gd, d * (PH + 0.035) + UP * (PZ + 0.07), d, 0.25, 0.36, f"flag{i}_", ph=i * 0.4, amp=1.2, bow=0.02)

    E = engine(T, K, DECK, 1.0, 1, off=(0.0, 0.02), tall=0.5, reach=0.52, rest=18, cranks=(1,), wide=0.82, cup=1.08)

    # trigger post and the iron pin struck to loose
    K.on("aim")
    TB = V(0.365, 0.17, DECK)
    stump(K, TB, 0.12, 0.04)
    PILE = V(-0.35, 0.14, DECK)
    tray(K, PILE, 0.065, seed=2)
    PIN = TB + V(0, 0, 0.17)
    T.bone("pin", "aim", PIN)
    K.on("pin")
    rod(K.ir, PIN - V(0, 0, 0.1), PIN + V(0, 0, 0.03), 0.02, seg=5, caps=(False, False), tone=0.1)
    turn(red(K), PIN + V(0, 0, 0.03), UP, [(0.05, 0), (0.05, 0.03), (0, 0.045)], 7, 0.0, 4, cap0=True)
    K.on("root")

    sm = Hand(T, sw, "smith", (0.37, -0.08, DECK), 10, h=0.48, coat="#2c4cb0", trim="#e0b040", hat="kettle", hatc="#8c92a0",
              beard=True, hair="#8a4a20", belly=1.15, bulk=1.08, glove="#5a3a24", apron="#7a5434")
    mallet(K, sm, 1, 0.22, 1.3, K.ir, K.gd)
    ld = Hand(T, sw, "loader", (-0.37, -0.1, DECK), -40, h=0.47, coat="#3a62c8", trim="#e8e0c8", hat="band", hatc="#e8e0c8",
              skin=SKINS[1], hair="#3a2418", sleeve="#d8ccb0", bulk=1.05)
    K.emit(); sw.emit(); st.emit(T)

    sb = dict(rf=75, rt=10, lo=15, lf=10)          # mallet held up before him
    lb = dict(lo=35, lf=-10, ro=35, rf=-10, lt=60, rt=60)   # hands on hips

    def tap(a, t):
        k = env(t, 0.2, 0.3, 0.6, 0.7)
        return plus(a, rf=-30 * k * abs(math.sin(TAU * 3 * t)), nod=8 * k)
    idler(T, sm, sb, 0.3, tap)
    idler(T, ld, lb, 0.7, lambda a, t: plus(a, z=0.012 * abs(math.sin(TAU * 2 * t)) * env(t, 0.5, 0.6, 0.9, 1.0), side=5 * math.sin(TAU * 2 * t) * env(t, 0.5, 0.6, 0.9, 1.0)))

    S_ = Shot(2.0, 0.42)
    H = S_.hit
    GO = H - 4 / 24
    SW = E.SW
    W0, W1 = 0.95, 1.45
    SHOW, TOSS, LAND = 1.2, 1.55, 1.74

    A = stand(sm, 0.34, -0.1, 0.36, 0.2)
    A2 = stand(sm, 0.37, -0.08, yaw=-10)
    C = stand(sm, 0.36, E.win[1], 0.1, E.win[1] + 0.04)
    sk = play(sm, sb, 0.3, 1.95,
        (0.14, G(A, rf=175, rt=10, lf=150, lt=30, lean=-22, nod=-15, z=0.02), "q"),
        (GO - 0.1, G(A, rf=185, rt=10, lf=160, lt=30, lean=-28, nod=-18, z=0.06)),
        (GO, G(A, rf=85, rt=35, lf=80, lt=40, lean=25, nod=10, z=-0.02), "f"),
        (H + 0.1, G(A, rf=87, rt=35, lf=80, lt=40, lean=22, nod=-10, z=-0.02)),
        (H + 0.25, G(A2, rf=150, ro=30, lo=35, lf=150, lean=-12, nod=-20), "o"),
        (0.85, G(A2, rf=150, ro=30, lo=35, lf=150, lean=-12, nod=-20)),
        (W0, G(C, lean=15, rf=85, ro=10, lf=80)),
        (W1, G(C, lean=15, rf=85, ro=10, lf=80)),
        (1.7, G(sb, nod=10, look=20)),
    )
    B = stand(ld, -0.37, -0.1, yaw=40)
    P_ = stand(ld, -0.37, -0.04, PILE[0], PILE[1])
    Q = stand(ld, -0.33, -0.2, E.stone[0], E.stone[1])
    lk = play(ld, lb, 0.7, 1.96,
        (0.15, G(B, **G(EARS, lean=20))),
        (H, G(B, **G(EARS, lean=28, z=-0.02))),
        (H + 0.12, G(B, **G(EARS, lean=-10, z=0.14)), "q"),
        (H + 0.25, G(B, **G(EARS, lean=30, z=-0.02)), "f"),
        (0.85, G(B, **G(EARS, lean=20))),
        (1.0, G(B, look=-30, nod=-10, lo=20, ro=20)),
        (SHOW, G(P_, **G(HOLD, lean=45, z=-0.03))),
        (SHOW + 0.15, G(stand(ld, -0.36, -0.12, yaw=-60), **G(HOLD, lean=-15))),
        (TOSS - 0.06, G(Q, **G(HOLD, lean=25, z=-0.03))),
        (TOSS + 0.04, G(Q, **G(LIFT, z=0.08)), "s"),
        (LAND, G(Q, lean=10, lf=90, rf=90, lo=20, ro=20)),
    )

    def shoot(p, t):
        pull = ratchet(t, W0, W1, 3, 0.4)
        if t <= GO:
            a = -6 * seg(t, 0.05, GO) + 1.2 * math.sin(t * 80) * seg(t, 0.1, 0.2)
        elif t <= H:
            a = lerp(-6, SW - 8, lin(t, GO, H) ** 1.6)
        elif t <= W0:
            a = track(t, (H, SW - 8), (H + 0.04, SW + 3, "l"), (H + 0.14, SW - 26, "q"), (H + 0.26, SW), (H + 0.36, SW - 14), (H + 0.45, SW - 6), (W0, SW - 10))
        else:
            a = lerp(SW - 10, 0, pull) - 5 * bump(t, LAND - 0.02, LAND + 0.06, 1.97)
        bend = track(t, (0, 0), (GO, -6), (GO + 0.1, -18, "l"), (H, 4, "l"), (H + 0.06, 20, "l"), (H + 0.14, -12), (H + 0.26, 8), (H + 0.4, 0))
        sp = 360 * snap(t, GO, H + 0.2, 2) - 360 * pull
        tense = env(t, 0.05, 0.2, GO, GO + 0.06)
        # rears up on its hind wheels as the arm goes, then slams down
        rear = 3 * tense + track(t, (GO, 0), (H - 0.08, 7, "q"), (H, 0, "f"))
        buck = track(t, (H + 0.1, 0), (H + 0.2, 12, "q"), (H + 0.34, 0, "f"), (H + 0.41, 4, "q"), (H + 0.48, 0, "f"))
        hop = hops(t, H + 0.04, H + 0.3, 1, 0.07)
        go = track(t, (H, 0), (H + 0.3, 0.05, "q"), (0.8, 0.05), (W0, 0))
        E.drive(p, a, bend + 5 * shake(t, LAND, 1.99, 2), sp, go, hop=hop, buck=buck, rear=rear,
                roll=1.5 * tense * math.sin(t * 70) + 5 * shake(t, H + 0.3, 1.05, 3), yaw=6 * shake(t, H + 0.1, 0.95, 1.5),
                line=1 - env(t, GO, GO + 0.08, W0 - 0.12, W0), knock=track(t, (H, 0), (H + 0.06, 1.5, "l"), (H + 0.45, 0, "o")))
        p.move("pin", 0, 0, track(t, (GO - 0.03, 0), (GO + 0.02, -0.06, "l"), (W1, -0.06), (W1 + 0.1, 0, "o")))

        cw = env(t, W0 - 0.1, W0 + 0.04, W1 - 0.02, W1 + 0.1)
        ph = math.radians(sp)
        ch = env(t, H + 0.2, H + 0.28, 0.8, 0.9)
        perform(p, sm, t, sk, z=hops(t, H + 0.22, 0.9, 2, 0.09) + 0.02 * cw * math.sin(ph), side=10 * cw * math.cos(ph),
                lean=8 * cw * math.sin(ph), rf=20 * ch * math.sin(t * 30), lo=20 * ch * math.sin(t * 30 + 1))
        if cw > 0:
            cranking(p, sm, E, 1, sp, cw, both=False, side=-1)
        tr = env(t, 0.1, 0.2, 0.8, 0.9)
        perform(p, ld, t, lk, side=4 * tr * math.sin(t * 60), z=hops(t, 1.0, SHOW, 1, 0.05) + hops(t, SHOW + 0.15, TOSS - 0.06, 2, 0.03) + hops(t, LAND, 1.96, 1, 0.04))
        load(p, "stone", t, H + 0.02, SHOW, TOSS, LAND, lambda: held(p, ld, 0.06), 0.3)
    S_.done(T, shoot, draw=0.08, whoosh=GO + 0.04, slam=H + 0.04, slam1=GO, cheer=H + 0.25, crank=W0, load=LAND)
    extras(T, [sm, ld], line=E.line)
    return T.done(cuts=[0.13, PZ - 0.04, DECK - 0.005], split=2, style="stone", seed=2)


def tier2():
    T = Keep("catapult-2")
    K = shop(T)
    sw = Swatch(T)
    st = stones(seed=7)
    R, DECK = 0.67, 0.58
    doors, flags = (0,), (0, -62, 62)
    rad, PR, PZ = bastion(T, K, st, SANDSTONE, COBBLE, R, DECK, doors, flags, seed=3, merlons=14, lip=0.02, dentils=12, tiles=0.2)
    dp = gate(T, K, st, 0, rad, R, 0.17, 0.28, cheap=True)
    T.fx("door", dp + V(0, 0.05, -0.1))
    for i, a in enumerate(flags):
        hanger(T, K.gd, polar(a, PR + 0.04, PZ + 0.06), outward(a), 0.23, 0.34 if a == 0 else 0.4, f"flag{i}_", ph=i * 0.27, amp=1.2, bow=0.03)

    E = engine(T, K, DECK, 1.08, 2, off=(0.0, 0.02), tall=0.5, reach=0.52, rest=16, cranks=(1,), cup=1.22, wide=0.9, cluster=True)
    W = E.W

    # brass gear train on the far side, driven off the torsion axle
    GC = W(-0.215, -0.06, 0.37)
    T.bone("cog", "frame", GC)
    K.on("cog")
    gear(K.gd, GC, -X_, 0.13, 0.03, 9, hub=K.ir, both=True, sides=False)
    GC2 = W(-0.215, 0.1, 0.5)
    T.bone("cog2", "frame", GC2)
    K.on("cog2")
    gear(K.ir, GC2, -X_, 0.08, 0.03, 7, hub=K.gd)
    K.on("frame")
    rod(K.ir, W(-0.13, 0.1, 0.5), GC2, 0.02, seg=5, caps=(False, False))
    rod(K.ir, W(-0.13, -0.06, 0.37), GC, 0.025, seg=5, caps=(False, False))
    # pennants streaming from the frame heads
    for sx in (-1, 1):
        top = V(sx * E.hx, E.bar[1], E.bar[2]) + V(0, 0, 0.36)
        K.on("frame")
        rod(K.gd, top - V(0, 0, 0.16), top, 0.012, seg=4)
        pennant(T, "frame", top - V(0, 0, 0.01), (sx * 0.5, -1, 0), 0.26, 0.12, f"pen{'R' if sx > 0 else 'L'}", ph=0.3 * sx)

    # the captain's dais and the ammunition
    K.on("aim")
    DAIS = V(0.32, 0.35, DECK)
    turn(K.wd, DAIS, UP, [(0.115, 0), (0.115, 0.06), (0, 0.06)], 8, 0.05, 3, 0.06, hard=40)
    turn(K.gd, DAIS, UP, [(0.121, 0.035), (0.121, 0.062)], 8, 0.05, 1, hard=40)
    PILE = V(-0.35, 0.28, DECK)
    tray(K, PILE, 0.08, seed=3, n=2)
    K.on("root")

    cap = Hand(T, sw, "capt", DAIS + V(0, 0, 0.06), 15, h=0.5, coat="#2448bc", trim="#f0c040", hat="helm", hatc="#b8bcc8", plume="#e83a2a",
               beard=True, hair="#5a3a20", glove="#e8e0d0", bulk=1.1, lite=True)
    sword(K, cap, 1, 0.3, 30)
    ck = Hand(T, sw, "crank", (0.46, E.win[1], DECK), 85, h=0.46, coat="#3458c0", trim="#e0b040", hat="kettle", hatc="#c8a048",
              skin=SKINS[3], hair="#2a1a14", sleeve="#d8ccb0", glove="#5a3a24", lite=True)
    ld = Hand(T, sw, "loader", (-0.46, -0.08, DECK), -40, h=0.5, coat="#8a5a34", trim="#e0b040", hat="band", hatc="#2c50c0",
              skin=SKINS[2], hair="#c8782a", sleeve=SKINS[2], beard=True, belly=1.2, bulk=1.12, apron="#2c4cb0", lite=True)
    K.emit(); sw.emit(); st.emit(T)

    cb = dict(rf=70, rt=10, ro=10, lo=35, lf=-10, lt=60)
    kb = dict(lf=60, rf=60, lt=15, rt=15, lean=8)
    lb = dict(lf=50, rf=50, lt=55, rt=55)   # arms folded

    def salute(a, t):
        k = env(t, 0.55, 0.65, 0.85, 0.95)
        return plus(a, rf=55 * k, lean=-6 * k, nod=-10 * k)
    idler(T, cap, cb, 0.0, salute)
    idler(T, ck, kb, 0.4, lambda a, t: plus(a, lean=6 * math.sin(TAU * 2 * t), lf=10 * math.sin(TAU * 2 * t), rf=10 * math.sin(TAU * 2 * t)))
    idler(T, ld, lb, 0.6, lambda a, t: plus(a, side=4 * math.sin(TAU * t), nod=6 * math.sin(TAU * 2 * t)))

    S_ = Shot(2.125, 0.46)
    H = S_.hit
    GO = H - 4 / 24
    SW = E.SW
    W0, W1 = 0.95, 1.4
    # the loader hurls the big stone and one more, the crank hand the last
    L1 = (1.2, 1.42, 1.6)
    L2 = (1.56, 1.64, 1.8)
    L3 = (1.5, 1.66, 1.88)

    UPW = dict(rf=130, ro=15, lo=60, lf=20, lean=-15, nod=-20)
    CUT = dict(rf=55, rt=15, lo=30, lf=-30, lean=22, nod=5, y=0.03)
    ckeys = play(cap, cb, 0.0, 2.09,
        (0.14, UPW, "o"),
        (GO - 0.08, G(UPW, rf=140, lean=-20, z=0.04)),
        (GO, CUT, "f"),
        (H + 0.15, CUT),
        (H + 0.32, G(UPW, yaw=-15, lo=35, lf=150), "q"),
        (1.05, G(UPW, yaw=-15, lo=35, lf=150)),
        (1.25, G(cb, yaw=110, rf=70)),
        (1.8, G(cb, yaw=110, rf=70)),
        (1.94, G(cb, yaw=20, nod=15, rf=100)),
    )
    Q2 = stand(ck, 0.39, -0.26, E.stone[0], E.stone[1])
    kkeys = play(ck, kb, 0.4, 2.09,
        (0.08, G(kb, lean=20, y=0.02)),
        (GO, G(kb, lean=25, y=0.02)),
        (H + 0.08, dict(y=0.0, lean=-25, lf=120, rf=120, lo=50, ro=50, z=0.06), "q"),
        (H + 0.25, G(EARS, y=0.01, yaw=-60)),
        (0.86, G(EARS, y=0.01, yaw=-60)),
        (W0, G(kb, lean=20, y=0.02)),
        (W1, G(kb, lean=20, y=0.02)),
        (L3[0], G(Q2, **G(HOLD, lean=40, z=-0.03))),
        (L3[1] - 0.04, G(Q2, **G(HOLD, lean=15, z=-0.02))),
        (L3[1] + 0.05, G(Q2, **G(LIFT, z=0.06)), "s"),
        (L3[2] + 0.04, G(Q2, lf=160, lo=35, rf=160, ro=35, nod=-15)),
    )
    P_ = stand(ld, -0.42, 0.12, PILE[0], PILE[1])
    M_ = stand(ld, -0.45, -0.06, yaw=-50)
    Q = stand(ld, -0.37, -0.27, E.stone[0], E.stone[1])
    BR = dict(lean=22, z=-0.02, lf=50, rf=50, lo=30, ro=30, look=30)
    lkeys = play(ld, lb, 0.6, 2.09,
        (0.15, BR),
        (GO, G(BR, lean=26, z=-0.025)),
        (H + 0.2, G(CHEER, yaw=40), "o"),
        (1.0, G(CHEER, yaw=40)),
        (L1[0], G(P_, **G(HOLD, lean=40, z=-0.02))),
        (L1[0] + 0.12, G(M_, **LIFT)),
        (L1[1] - 0.04, G(Q, **G(LIFT, lf=175, rf=175, lean=-25))),
        (L1[1] + 0.05, G(Q, lf=90, rf=90, lt=10, rt=10, lean=30), "s"),
        (L2[0], G(Q, yaw=Q["yaw"] + 30, rf=10, ro=20, lf=60, lean=20, z=-0.02)),
        (L2[1] + 0.04, G(Q, yaw=Q["yaw"] - 20, rf=140, rt=10, lf=-20, lo=40, lean=-10, z=0.06), "s"),
        (L2[2] + 0.06, G(Q, rf=100, lf=20, lo=40, lean=10)),
    )

    def shoot(p, t):
        pull = ratchet(t, W0, W1, 5, 0.25)
        pre = ratchet(t, 0.05, GO - 0.04, 2, 0.3)
        if t <= GO:
            a = -10 * pre + 1.0 * math.sin(t * 90) * seg(t, 0.15, 0.25)
        elif t <= H:
            a = lerp(-10, SW - 12, lin(t, GO, H) ** 1.6)
        elif t <= W0:
            a = track(t, (H, SW - 12), (H + 0.04, SW + 4, "l"), (H + 0.16, SW - 28, "q"), (H + 0.3, SW + 1), (H + 0.4, SW - 14), (W0, SW - 8))
        else:
            a = lerp(SW - 8, 0, pull) - sum(k * bump(t, L[2] - 0.02, L[2] + 0.05, L[2] + 0.2) for k, L in ((5, L1), (3, L2), (3, L3)))
        bend = track(t, (0, 0), (GO, -10), (GO + 0.1, -20, "l"), (H, 4, "l"), (H + 0.06, 22, "l"), (H + 0.16, -12), (H + 0.3, 8), (H + 0.45, 0))
        sp = -120 * pre + 480 * lin(t, GO, H + 0.3) - 360 * seg(t, W0, W1)
        tense = env(t, 0.05, 0.2, GO, GO + 0.06)
        # the whole engine leaps and lands nose down
        hop = hops(t, H - 0.02, H + 0.32, 1, 0.12) + hops(t, H + 0.32, H + 0.46, 1, 0.03)
        buck = track(t, (H - 0.02, 0), (H + 0.12, 18, "q"), (H + 0.32, 4, "f"), (H + 0.36, 0), (H + 0.42, 5, "q"), (H + 0.48, 0, "f"))
        go = -0.02 * tense + track(t, (H - 0.02, 0), (H + 0.3, 0.05, "q"), (0.88, 0.05), (W0 + 0.1, 0))
        E.drive(p, a, bend + 5 * shake(t, L1[2], 2.1, 3), sp, go, hop=hop, buck=buck, rear=4 * tense,
                roll=1.5 * tense * math.sin(t * 70) + 6 * shake(t, H, 1.0, 2.5), yaw=-8 * shake(t, H, 1.0, 1.0),
                line=1 - env(t, GO, GO + 0.08, W0 - 0.12, W0), knock=track(t, (H, 0), (H + 0.06, 1.6, "l"), (H + 0.5, 0, "o")))
        p.rot("cog", a * 2)
        p.rot("cog2", -a * 2 * 1.6)
        for nm in ("penR1", "penL1"):
            p.rot(nm, 0, 0, 40 * shake(t, H, 1.2, 3))
            p.rot(nm, -30 * bump(t, H, H + 0.1, H + 0.5))

        ch = env(t, H + 0.25, H + 0.35, 1.0, 1.1)
        urge = env(t, 1.25, 1.35, 1.7, 1.8)
        perform(p, cap, t, ckeys, z=hops(t, H + 0.28, 1.1, 2, 0.1), rf=18 * ch * math.sin(t * 28) + 25 * urge * math.sin(t * 22),
                ro=15 * ch * math.cos(t * 28), lo=40 * urge * abs(math.sin(t * 11)))
        cw = max(env(t, 0.0, 0.06, GO, GO + 0.05), env(t, W0 - 0.06, W0 + 0.02, W1 - 0.02, W1 + 0.05))
        ph = math.radians(sp)
        perform(p, ck, t, kkeys, z=0.02 * cw * math.sin(ph), side=10 * cw * math.cos(ph), lean=6 * cw * math.sin(ph))
        if cw > 0:
            cranking(p, ck, E, 1, sp, cw)
        lc = env(t, H + 0.15, H + 0.25, 0.95, 1.05)
        perform(p, ld, t, lkeys, z=hops(t, H + 0.18, 1.02, 3, 0.08) + hops(t, 1.02, L1[0], 1, 0.06),
                lo=20 * lc * math.sin(t * 25), ro=-20 * lc * math.sin(t * 25))
        load(p, "stone", t, H + 0.02, *L1, lambda: held(p, ld, 0.07), 0.22)
        load(p, "stone2", t, H + 0.06, *L2, lambda: ld.hand(p, 1) + V(0, 0, 0.06), 0.3, small=0.9)
        load(p, "stone1", t, H + 0.06, *L3, lambda: held(p, ck, 0.06), 0.3, small=0.9)
    S_.done(T, shoot, draw=0.06, whoosh=GO + 0.04, slam=H + 0.04, cheer=H + 0.3, crank=W0, load=L1[2], load1=L2[2], load2=L3[2])
    extras(T, [cap, ck, ld], stone=E.stones, line=E.line)
    return T.done(cuts=[0.13, PZ - 0.04, DECK - 0.005], split=2, style="stone", seed=3)


# ================================================================ level 3: Trebuchet
def cagewheel(wd, mt, c, R, W, n=12):
    """A treadwheel big enough to walk in. Its inner (-x) face is spoked,
    the outer one open so the runner shows."""
    c = V(c)
    h = W / 2
    ri = R - 0.036
    for o in (-h, h):
        turn(wd, c + V(o, 0, 0), X_, [(ri, -0.018), (R, -0.018), (R, 0.018), (ri, 0.018), (ri, -0.018)], n, 0.1, 4, hard=30)
    turn(mt, c + V(h, 0, 0), X_, [(R + 0.006, -0.012), (R + 0.006, 0.012)], n, 0.1, 1, n, 0.0)
    F = Faces()
    for i in range(n):
        a = (i + 0.5) * TAU / n
        d = V(0, math.cos(a), math.sin(a))
        t = np.cross(X_, d) * (R * TAU / n * 0.17)
        p = c + d * (R - 0.022)
        F.poly([p - X_ * h - t, p - X_ * h + t, p + X_ * h + t, p + X_ * h - t], d)
    wd.add(F.mesh(), None, (0, 0, 0), world=True, k=(0.0, 4))
    for i in range(3):
        a = i * TAU / 6 + 0.3
        d = V(0, math.cos(a), math.sin(a))
        p = c - X_ * h
        spar(wd, p - d * ri, p + d * ri, 0.045, 0.03, side=X_, cheap=True, caps=(False, False), tone=-0.06)
    turn(mt, c - X_ * h, X_, [(0.07, -0.04), (0.07, 0.03), (0, 0.05)], 6, 0.1, 4)


def trebuchet():
    T = Keep("catapult-3", loop=3.5)
    K = shop(T)
    sw = Swatch(T)
    st = stones(seed=11, g=0.2)
    wd, ir, gd, rp = K.wd, K.ir, K.gd, K.rp
    DECK = 0.38
    H = 0.52
    sq = lambda h: rrect(h, h, 0.03, 1, 3)
    C = Courses(perimeter(sq(H)), 0.095, 0.17, seed=12, z0=0.08)
    surface(T, shell([(sq(H + 0.015), 0.05), (sq(H), 0.2), (sq(H), DECK)]), wallpaint(C), [grime(0.25, 0.28), shade_under(DECK - 0.04, 0.12, 0.3)], ao=0.7)
    C2 = Courses(perimeter(sq(H + 0.04)), 0.1, 0.2, seed=13)
    surface(T, shell([(sq(H + 0.04), 0), (sq(H + 0.035), 0.07), (sq(H + 0.02), 0.09), (sq(H), 0.09)]), wallpaint(C2, bev=0.02), [grime(0.2, 0.3)], ao=0.7)
    # cornice and low kerb
    C3 = Courses(perimeter(sq(H + 0.025)), 0.09, 0.16, seed=14, z0=DECK - 0.05)
    KT = DECK
    E_ = H + 0.05
    surface(T, shell([(sq(H), DECK - 0.07), (sq(E_), DECK - 0.05), (sq(E_), KT)], soft=False),
            wallpaint(C3, gap=0.006, bev=0.015, cracks=0), ao=0.7)

    def floor(t):
        c = pavers(t.x, t.y, t.p, COBBLE, 0.15, 1.02)
        e = np.maximum(np.abs(t.x), np.abs(t.y))
        c = c * (1 - 0.12 * sstep(0.4, 0.1, np.hypot(t.x, t.y)))[:, None]
        return over(c, rgb(SANDSTONE["dark"]), (1 - sstep(0.004, 0.01, np.abs(e - (H - 0.05)))) * 0.8)
    surface(T, flatpoly(sq(E_), DECK), floor, ao=0.6)

    def pier(c, d, w=0.11, up=0.0):
        M = upright(d)
        st.add(prism(rect(w + 0.04, w + 0.04), 0.12, 0.0, taper=0.02), M, c, k=(-0.03, 0))
        st.add(prism(rect(w, w), KT + up - 0.1, 0.0, z0=0.1, front=False), M, c, k=(0.04, 0))
        top = V(c) + UP * (KT + up)
        gd.add(prism(rect(w + 0.025, w + 0.025), 0.045, 0.0, z0=-0.035), M, top, k=(0.0, 0))

    for i in range(4):
        pier(V((1 if i in (0, 3) else -1) * (H - 0.035), (1 if i < 2 else -1) * (H - 0.035), 0), (0, 1, 0), 0.11, 0.0)

    dark = []
    nf = 0
    for i in range(4):
        d = outward(90 * i)
        X = np.cross(UP, d)
        M = facing(d)
        for sx in (-1, 1):
            pier(d * (H + 0.02) + X * sx * 0.17, d, 0.09, -0.03)
            mid = d * E_ + X * sx * 0.345
            if i != 2:
                drape(T, mid + UP * KT, d, 0.22, 0.07, 0.05)
            if i == 0 or (i in (1, 3) and sx == (1 if i == 1 else -1)):
                hanger(T, gd, mid + d * 0.045 + UP * (KT - 0.03), d, 0.17, 0.3, f"flag{nf}_", ph=nf * 0.23, amp=1.2, bow=0.015, reach=0.05)
                nf += 1
            else:
                tile(st, d * (H + 0.004) + X * sx * 0.34 + UP * 0.2, M, 0.13, 0.08, 0.02, tone=0.05)
        o = d * (H + 0.012) + UP * 0.07
        if i == 0:
            doorway(T, st, ir, o, d, 0.15, 0.22, 0.045, 0.045, n=5, jambs=2, cheap=True)
            T.fx("door", o + d * 0.06 + UP * 0.05)
        else:
            dark.append(flatpoly(rect(0.13, 0.12), 0.006).xf(M, o + UP * 0.14))
            for u in (-0.035, 0.035):
                spar(ir, o + d * 0.012 + X * u + UP * 0.08, o + d * 0.012 + X * u + UP * 0.2, 0.018, 0.015, side=d, cheap=True, caps=(False, False), hide=("-y",))
            spar(wd, o + d * 0.015 - X * 0.1 + UP * 0.075, o + d * 0.015 + X * 0.1 + UP * 0.075, 0.035, 0.04, cheap=True, tone=0.0)
            tile(st, o + UP * 0.225, M, 0.2, 0.045, 0.025, tone=0.06)
        if i != 2:
            brick(st, d * (H + 0.07), d, 0.25, 0.14, 0.04, 0.01, 0.03, jit=0)
            brick(st, d * (H + 0.045) + UP * 0.035, d, 0.25, 0.09, 0.04, 0.01, 0.06, jit=0)
    surface(T, join(dark), lambda t: col("#1c1820", len(t.x)), texel=0.3, ao=0)

    # ------------------------------------------------------------ engine
    O = V(-0.1, 0.1, DECK)
    W = lambda *a: O + (V(a[0]) if len(a) == 1 else V(*a))
    FX = 0.18
    PZ = 1.2
    PIV = V(0, 0, PZ)
    REST = -40.0
    LONG, SHORT = 0.95, 0.46
    D, U = dirn(REST), upn(REST)
    FOOT = 0.33

    T.aim((0, 0, DECK))
    T.bone("frame", "aim", W(0, 0, 0))
    T.bone("arm", "frame", W(PIV), W(PIV + D * 0.4))
    ELB = PIV + D * 0.52
    T.bone("arm2", "arm", W(ELB), W(PIV + D * LONG))
    HINGE = PIV - D * SHORT
    T.bone("weight", "arm", W(HINGE), W(HINGE - V(0, 0, 0.3)))
    TIP = PIV + D * LONG
    SR = 0.15
    STONE = TIP + D * 0.06 + V(0, 0, 0.1)
    T.bone("stone", "arm2", W(STONE))
    TWR, TWW = 0.35, 0.3
    TW = V(FX + 0.09 + TWW / 2, 0.02, TWR + 0.025)
    T.bone("tread", "frame", W(TW))
    COG = V(-FX - 0.065, 0.0, TW[2] + 0.23)
    T.bone("cog", "frame", W(COG))
    T.fx("muzzle", W(STONE), bone="arm2")

    K.place(None, O, 1.0)
    K.on("frame")
    for sx in (-1, 1):
        x = sx * FX
        inner = "-y" if sx > 0 else "+y"
        sill = Beam(wd, (x, -0.4, 0.05), (x, 0.36, 0.05), 0.11, 0.1, bev=0.02, hide=("-y",), tone=-0.04)
        for u in (0.05, 0.95):
            sill.band(ir, u, 0.05, 0.01, rivet=0.015, hide=("-y",))
        top = V(x, 0, PZ)
        for sy in (-1, 1):
            foot = V(x, sy * FOOT * (0.9 if sy > 0 else 1), 0.08)
            leg = Beam(wd, foot, top - V(0, 0, 0.02), 0.105, 0.095, side=X_, caps=(False, False), bev=0.02, taper=0.85)
            for u in (0.14, 0.62):
                leg.band(ir, u, 0.07, 0.013, rivet=0.02, hide=(inner,))
        spar(wd, (x, 0, 0.08), (x, 0, PZ), 0.095, 0.08, side=X_, caps=(False, False), bev=0.015, tone=-0.06)
        for z in (0.5, 0.82):
            sp = FOOT * (1 - (z - 0.08) / (PZ - 0.1))
            spar(wd, (x, -sp, z), (x, sp * 0.9, z), 0.07, 0.06, side=X_, caps=(False, False), cheap=True, tone=-0.1)
        block(wd, top, (0.12, 0.18, 0.18), bev=0.025, tone=0.05, hide=("-z",))
        spar(wd, top + V(0, 0, 0.08), top + V(0, 0, 0.2), 0.085, 0.085, side=X_, caps=(False, False), bev=0.015, tone=0.05)
        turn(gd, top + V(0, 0, 0.2), UP, [(0.065, -0.01), (0.065, 0.02), (0, 0.1)], 4, 0.08, 4, flat=True, a0=45)
        turn(ir, top + V(sx * 0.06, 0, 0), X_ * sx, [(0.105, -0.005), (0.1, 0.03), (0.05, 0.036), (0.045, 0.07), (0, 0.085)], 10, 0.05, 1, 8, 0.072, hard=35)
    for y in (-0.34, 0.3):
        spar(wd, (-FX, y, 0.05), (FX, y, 0.05), 0.1, 0.09, caps=(False, False), hide=("-y",), tone=-0.1, bev=0.016)
    # outriggers under the treadwheel
    for sy in (-1, 1):
        spar(wd, (FX, sy * 0.2, 0.04), (FX + 0.12, sy * 0.2, 0.04), 0.08, 0.08, caps=(False, True), cheap=True, hide=("-y",), tone=-0.08)
    rod(ir, (FX, TW[1], TW[2]), TW - V(TWW / 2, 0, 0), 0.035, seg=6, caps=(False, False))

    K.on("tread")
    cagewheel(wd, ir, TW, TWR, TWW)
    # drive gears on the far side
    gear(gd, V(-FX - 0.065, TW[1], TW[2]), -X_, 0.15, 0.03, 10, hub=ir, both=True)
    K.on("cog")
    gear(ir, COG, -X_, 0.1, 0.03, 8, hub=gd, both=True)
    K.on("frame")
    rod(ir, (-FX, TW[1], TW[2]), (-FX - 0.065, TW[1], TW[2]), 0.03, seg=6, caps=(False, False))
    rod(ir, (-FX, COG[1], COG[2]), COG, 0.025, seg=5, caps=(False, False))
    # a standard flying from the far frame head
    MAST = V(-FX, 0, PZ + 0.25)
    rod(wd, MAST, MAST + V(0, 0, 0.42), 0.018, 0.013, seg=5, tone=0.1)
    ball(gd, MAST + V(0, 0, 0.44), 0.03, 6, 3)

    # ---- beam
    K.on("arm")
    rod(ir, PIV - V(FX, 0, 0), PIV + V(FX, 0, 0), 0.04, seg=6, caps=(False, False))
    butt = PIV - D * (SHORT + 0.08)
    main = Beam(wd, butt, ELB + D * 0.03, 0.14, 0.18, side=U, caps=(True, False), bev=0.025, taper=0.78, tone=0.06)
    um = lambda dist: (dist + SHORT + 0.08) / main.L
    main.band(gd, um(-0.2), 0.065, 0.015, rivet=0.02)
    main.band(gd, um(0.2), 0.065, 0.015, rivet=0.02)
    main.band(ir, um(-SHORT), 0.09, 0.015, rivet=0.02)
    for sx in (-1, 1):
        turn(ir, PIV + V(sx * 0.058, 0, 0), X_ * sx, [(0.115, -0.01), (0.11, 0.02), (0, 0.025)], 10, 0.0, 1, 8, 0.078, hard=35)
    K.on("arm2")
    fore = Beam(wd, ELB - D * 0.01, TIP, 0.14 * 0.78, 0.18 * 0.78, side=U, caps=(False, True), bev=0.02, taper=0.75, tone=0.06)
    fore.band(ir, 0.05, 0.065, 0.013, rivet=0.017)
    fore.band(gd, 0.72, 0.06, 0.014, rivet=0.017)
    ax = norm(D * 0.45 + V(0, 0, 1.0))
    cb = STONE - ax * (SR * 1.1)
    turn(wd, cb, ax, [(0, -0.03), (0.085, -0.01), (0.145, 0.065), (0.175, 0.16), (0.15, 0.165), (0.105, 0.075), (0, 0.05)], 10, 0.02, 2, 10, hard=50)
    turn(gd, cb, ax, [(0.168, 0.12), (0.19, 0.16), (0.15, 0.175)], 10, 0.03, 1, 8, 0.0, hard=50)

    K.on("stone")
    boulder(K.rk, STONE, SR, seed=21, seg=10, rings=6, rough=0.18, lo=-75)

    # ---- counterweight
    K.on("weight")
    BW, BL, BH = 0.23, 0.34, 0.32
    HANG = 0.14
    WC = HINGE - V(0, 0, HANG + BH / 2)
    M = np.stack([Z_, Y_, -X_], 1)
    wd.add(cbox((BH / 2, BL / 2, BW / 2), 0.03), M, WC, h=(BH / 2, BL / 2, BW / 2), k=(0.04, 3, BH / 3))
    for sy in (-1, 1):
        c = WC + V(0, sy * 0.09, 0)
        spar(ir, c - V(0, 0.03, 0), c + V(0, 0.03, 0), BW + 0.024, BH + 0.024, side=Z_, caps=(False, False), cheap=True, k=(0, 0.02, 2))
        for sx in (-1, 1):
            spar(ir, V(sx * 0.09, HINGE[1], HINGE[2] + 0.02), WC + V(sx * 0.09, sy * 0.09, BH / 2 - 0.01), 0.04, 0.024, side=X_, cheap=True, caps=(False, False))
    for sx in (-1, 1):
        turn(ir, HINGE + V(sx * 0.085, 0, 0), X_ * sx, [(0.05, -0.01), (0.05, 0.02), (0, 0.035)], 6, 0.1, 4)
        lozenge(gd, WC + V(sx * BW / 2, 0, 0), X_ * sx, 0.055, 0.025)
    # ballast stones heaped in the top
    for k, (yy, xx) in enumerate(((-0.07, 0.03), (0.07, -0.03), (0.0, 0.0))):
        boulder(K.rk, WC + V(xx, yy, BH / 2 + (0.03 if k == 2 else 0.0)), 0.07, 30 + k, 6, 3, 0.2, lo=-20)
    K.place()
    pennant(T, "frame", W(MAST) + V(0, 0, 0.4), (-0.6, -1, 0), 0.42, 0.2, "pen")

    # ---- crew
    K.on("aim")
    PILE = V(-0.44, 0.14, DECK)
    tray(K, PILE, 0.08, seed=4)
    # release post
    POST = V(0.1, -0.42, DECK)
    stump(K, POST, 0.13, 0.04, gd)
    K.on("root")
    LEV = POST + V(0, 0, 0.14)
    LEVT = LEV + V(0.0, 0.03, 0.17)
    T.bone("lever", "aim", LEV, LEVT)
    K.on("lever")
    rod(wd, LEV, LEVT, 0.018, 0.015, seg=5, tone=0.12)
    ball(red(K), LEVT, 0.04, 6, 4)
    K.on("root")

    run = Hand(T, sw, "runner", W(TW[0] + 0.01, 0, TW[2] - TWR + 0.03), 0, parent="frame", h=0.46, coat="#d8402a", trim="#f0d080",
               hat="band", hatc="#f0e8d0", skin=SKINS[2], hair="#3a2418", sleeve=SKINS[2], walk=True, legs="#3a4a80")
    trg = Hand(T, sw, "trigger", (0.29, -0.38, DECK), 80, h=0.47, coat="#2448bc", trim="#f0c040", hat="helm", hatc="#b8bcc8", plume="#f0c040",
               beard=True, hair="#c8c0b0", glove="#5a3a24")
    ld = Hand(T, sw, "loader", (-0.45, -0.12, DECK), -60, h=0.48, coat="#3a62c8", trim="#e8e0c8", hat="kettle", hatc="#8c92a0",
              skin=SKINS[3], hair="#2a1a14", sleeve="#d8ccb0", belly=1.15, bulk=1.08, apron="#8a5a34")
    K.on("frame")
    turn(rp, W(0, -0.34, 0.13), X_, [(0.05, -0.1), (0.058, 0), (0.05, 0.1)], 7, 0.05, 1, hard=60, cap0=True, cap1=True)
    K.on("root")
    line = Line(T, W(0, -0.34, 0.16), W(fore.at(0.15, 0, -0.8)), r=0.017)
    K.emit(); sw.emit(); st.emit(T)

    rb = dict(lf=100, rf=100, lt=10, rt=10, lean=4)
    tb = dict(lf=60, rf=60, lt=20, rt=20, lean=5)
    lb = dict(lo=35, lf=-10, ro=35, rf=-10, lt=60, rt=60)

    def idle(p, t):
        # the runner shifts his weight and the wheel rocks under him
        r = math.sin(TAU * t)
        p.rot("tread", 10 * r)
        p.rot("cog", -15 * r)
        run.pose(p, **plus(run.idle(t, 0.2, **rb), stride=18 * math.sin(TAU * 2 * t), z=0.008 * abs(math.sin(TAU * 2 * t)), y=-0.02 * r))
        trg.pose(p, **trg.idle(t, 0.5, **tb))
        for sx in (-1, 1):
            trg.grab(p, sx, LEVT + V(0, 0, -0.03 * (sx > 0)))
        k = env(t, 0.3, 0.4, 0.6, 0.7)
        ld.pose(p, **plus(ld.idle(t, 0.8, **lb), nod=-20 * k, lean=-8 * k))
    T.add_move(idle)

    # ---- motion
    S_ = Shot(2.6, 0.58)
    H = S_.hit
    GO = H - 8 / 24
    W0, W1 = 1.35, 2.1
    SHOW, TOSS, LAND = 1.85, 2.18, 2.38
    REL, TOP = 130.0, 180.0

    def angle(t):
        if t <= GO:
            return -5 * seg(t, 0.05, GO) + 0.6 * math.sin(t * 60) * seg(t, 0.1, 0.2)
        if t <= H:
            return lerp(-5, REL, lin(t, GO, H) ** 1.7)
        if t <= W0:
            return track(t, (H, REL), (H + 0.16, TOP, "q"), (H + 0.4, TOP - 55), (H + 0.58, TOP - 22), (W0, TOP - 36))
        return lerp(TOP - 36, 0, ratchet(t, W0, W1, 4, 0.2)) - 3 * bump(t, LAND - 0.02, LAND + 0.06, 2.58)

    ts = np.arange(S_.n + 1) / 24
    A = np.array([angle(t) for t in ts])
    path = [(dirn(REST + a) * -SHORT)[1:] for a in A]
    swing = pendulum(path, 0.3, 1 / 24, damp=1.6, g=12.0)
    swing = 40 * np.tanh(swing / 40) * np.array([1 - seg(t, 2.1, 2.55) for t in ts])

    tkeys = play(trg, tb, 0.5, 2.55,
        (0.15, G(tb, lean=25, y=0.03, z=-0.02)),
        (GO - 0.03, G(tb, lean=30, y=0.04, z=-0.03)),
        (GO + 0.06, G(tb, lean=-35, y=-0.05, z=0.02, nod=-15), "s"),
        (H, dict(y=-0.06, lean=-20, lf=120, rf=120, lo=40, ro=40, nod=-25)),
        (H + 0.25, G(CHEER, y=-0.04, yaw=-70), "o"),
        (1.3, G(CHEER, y=-0.04, yaw=-70)),
        (1.55, G(POINT, yaw=-75, nod=-15)),
        (2.2, G(POINT, yaw=-60)),
    )
    P_ = stand(ld, -0.45, -0.03, PILE[0], PILE[1])
    M_ = stand(ld, -0.45, -0.14, yaw=-50)
    sw3 = W(STONE)
    Q = stand(ld, -0.4, -0.3, sw3[0], sw3[1])
    lkeys = play(ld, lb, 0.8, 2.56,
        (0.15, dict(lean=15, lf=40, rf=40, lo=30, ro=30, nod=-20)),
        (GO, dict(lean=20, z=-0.02, lf=40, rf=40, lo=30, ro=30, nod=-20)),
        (H + 0.14, G(DUCK, yaw=40), "q"),
        (H + 0.5, G(DUCK, yaw=40)),
        (H + 0.7, G(CHEER, yaw=60), "o"),
        (1.65, G(CHEER, yaw=60)),
        (SHOW, G(P_, **G(HOLD, lean=45, z=-0.04))),
        (SHOW + 0.16, G(M_, **LIFT)),
        (TOSS - 0.05, G(Q, **G(HOLD, lean=30, z=-0.04))),
        (TOSS + 0.05, G(Q, **G(LIFT, z=0.08)), "s"),
        (LAND, G(Q, lf=100, rf=100, lo=20, ro=20)),
    )

    def shoot(p, t):
        a = angle(t)
        tense = env(t, 0.05, 0.2, GO, GO + 0.1)
        lurch = track(t, (GO + 0.15, 0), (H + 0.14, 1, "q"), (H + 0.4, -0.5), (H + 0.6, 0.25), (W0, 0))
        rock_about(p, "frame", W(0, 0.38 if lurch > 0 else -0.38, 0), rotm(6 * lurch))
        rock_about(p, "frame", W(0, -0.38, 0), rotm(-2.5 * tense))
        p.move("frame", 0, 0.02 * max(lurch, 0), hops(t, H, H + 0.25, 1, 0.04))
        p.rot("frame", 0, 0.8 * tense * math.sin(t * 60) + 2 * shake(t, H, H + 0.7, 3))
        p.rot("arm", a)
        bend = track(t, (0, 0), (GO, -6), (GO + 0.2, -14, "l"), (H, 4, "l"), (H + 0.12, 14, "q"), (H + 0.3, -9), (H + 0.45, 6), (H + 0.6, -3), (W0, 0))
        p.rot("arm2", bend + 3 * shake(t, LAND, 2.59, 2))
        p.rot("weight", float(np.interp(t, ts, swing)) - a)
        line.pose(p, 1 - env(t, GO, GO + 0.1, W0 - 0.15, W0))

        # treadwheel: freewheels at the loose, then is walked round
        walk_ = seg(t, W0 - 0.05, W1)
        tw = -480 * snap(t, GO, H + 0.7, 1.5) + 480 * walk_
        p.rot("tread", tw)
        p.rot("cog", -1.5 * tw)
        wk = env(t, W0 - 0.1, W0, W1 - 0.05, W1 + 0.1)
        tumble = env(t, GO + 0.05, H, H + 0.5, W0 - 0.1)
        ph = math.radians(tw) * 2
        ra = run.idle(0.0, 0.2, **rb)
        ra = mixd(ra, dict(lean=18, lf=90 + 40 * math.sin(ph), rf=90 - 40 * math.sin(ph), stride=40 * math.sin(ph), z=0.02 * abs(math.cos(ph)), y=0.05, nod=-10), wk)
        # flung round inside the freewheeling cage
        ra = mixd(ra, dict(z=0.17, lf=150, rf=150, lo=40, ro=40, stride=30 * math.sin(t * 30)), tumble)
        run.pose(p, **plus(ra, lean=-360 * seg(t, GO + 0.1, H + 0.5)))

        p.rot("lever", 0, track(t, (0.1, 0), (GO - 0.03, -12), (GO + 0.06, 45, "s"), (2.2, 45), (2.45, 0)))
        ch = env(t, H + 0.2, H + 0.3, 1.25, 1.4)
        perform(p, trg, t, tkeys, z=hops(t, H + 0.22, 1.35, 3, 0.1), lo=20 * ch * math.sin(t * 22), ro=-20 * ch * math.sin(t * 22))
        gw = max(1 - seg(t, GO + 0.06, GO + 0.15), seg(t, 2.3, 2.5))
        if gw > 0:
            tip = p.where("lever", LEVT)
            for sx in (-1, 1):
                trg.grab(p, sx, tip + V(0, 0, -0.03 * (sx > 0)), gw)
        lc = env(t, H + 0.65, H + 0.75, 1.6, 1.7)
        perform(p, ld, t, lkeys, z=hops(t, H + 0.68, 1.68, 2, 0.08), lo=15 * lc * math.sin(t * 20), ro=15 * lc * math.sin(t * 20))
        load(p, "stone", t, H + 0.02, SHOW, TOSS, LAND, lambda: held(p, ld, 0.08), 0.35, small=0.7)
    S_.done(T, shoot, draw=0.08, whoosh=GO + 0.12, slam=H + 0.14, cheer=H + 0.3, crank=W0, crank1=W0 + 0.38, load=LAND)

    def hang(p, a, sw_=0.0):
        p.rot("arm", a)
        p.rot("weight", sw_ - a)

    def rise(p, t):
        hang(p, 70 * (1 - back(lin(t, 0.6, 1.0), 1.0)), 15 * shake(t, 0.6, 1.0, 2))
        reload(p, "stone", t, -1, 0.82, 1.0, 0.4)

    def grow(p, t):
        hang(p, 60 * (1 - back(lin(t, 0.45, 0.95), 1.0)), 15 * shake(t, 0.45, 1.0, 2))
        reload(p, "stone", t, -1, 0.72, 0.95, 0.4)

    def wreck(p, t):
        hang(p, 110 * fall(t, 0.05, 0.4), 30 * shake(t, 0.3, 1.0, 2))
        u = lin(t, 0.05, 0.5)
        p.move("stone", 0.3 * u, -0.3 * u, 2.0 * u * (1 - u) - 0.3 * u)
        p.scale("stone", max(TINY, 1 - seg(t, 0.4, 0.6)))
    for nm, fn in (("build", rise), ("upgrade", grow), ("sell", wreck)):
        T.also(nm, fn)
        T.also(nm, lambda p, t: line.pose(p))
    extras(T, [trg, ld], arm=None, stone=None)
    return T.done(cuts=[0.1, DECK - 0.08, DECK - 0.005], split=2, style="wood", seed=4)


# ================================================================ level 4: Fire Bombard
def burst(T, bone, c, ax, k=0.25, L=0.75):
    """A muzzle blast of flame tongues, modelled at `k` of its size inside
    the barrel and blown up when the gun goes off."""
    M = frame(ax, X_)
    ms = []

    def tongue(d, o, r, ln, n=6):
        prof = [(0, -0.05 * ln), (r * 0.8, 0.12 * ln), (r, 0.35 * ln), (r * 0.7, 0.65 * ln), (0, ln)]
        m = revolve(prof, n, hard=85).xf(frame(d), o)
        m.uv = np.column_stack([m.uv[:, 0], np.clip(m.v[:, 2] / L, 0, 1)])
        ms.append(m)
    tongue(UP, V(0, 0, -0.05), 0.2, L * 1.1, 8)
    for i in range(6):
        a = i * TAU / 6 + 0.3
        d = V(math.cos(a), math.sin(a), 0)
        tongue(norm(d * 0.55 + UP), d * 0.08, 0.12, L * (0.8 if i % 2 else 0.62), 6)
    for i in range(6):
        a = i * TAU / 6 + 0.8
        d = V(math.cos(a), math.sin(a), 0)
        tongue(norm(d * 1.4 + UP * 0.8), d * 0.1 + UP * 0.04, 0.09, L * 0.4, 5)
    m = join(ms).xf(M, c, k)
    fire = ("#7a1402", "#c03404", "#ec6408", "#ff9a18", "#ffd050")

    def paint(t):
        q = (t.p - c) / k
        return ramp3(fire, 0.95 - 0.9 * t.v + (fbm(q, 9, 2, 3) - 0.5) * 0.6)
    surface(T, m, paint, glow=0.85, gloss=0, ao=0, bone=bone, texel=4.0)


def cannonballs(b, c, r, yaw=0.0, n=3):
    """A pyramid of shot."""
    M = rotm(0, 0, yaw)
    c = V(c)
    for lvl in range(n):
        m = n - lvl
        for i in range(m):
            for j in range(m - i):
                x = (i + j * 0.5 - (m - 1) / 2) * 2 * r
                y = (j - (m - 1) / 3) * 1.732 * r
                ball(b, c + M @ V(x, y, r * 0.95 + lvl * r * 1.633), r, 7, 4, lo=-60 if lvl == 0 else -90)


def bombard():
    T = Keep("catapult-4")
    K = shop(T, DARKOAK, 0.58)
    sw = Swatch(T)
    K.new("gun", forged(GUNMETAL, 0.5, amt=0.6), gloss=0.45, metal=0.35, ao=0.5, texel=1.3)
    K.new("bz", forged(BRONZE, 0.5, amt=0.4), gloss=0.55, metal=0.4, ao=0.5, texel=1.2)
    K.new("hot", ember(tone=0.6), glow=0.9, gloss=0.0, ao=0.0, texel=0.8)
    K.new("shot", forged(GUNMETAL, 0.6, amt=0.3), gloss=0.6, metal=0.4, ao=0.6, texel=0.8)
    K.new("cask", wood(OAK, 0.5), ao=0.6)
    wd, ir, gd, gun, bz, hot = K.wd, K.ir, K.gd, K.gun, K.bz, K.hot
    st = Batch(S.stone_painter(BASALT, edge=0.024), seed=17, ao=0.7)
    st.post.append(grime(0.25, 0.3, "#2a2428"))
    R, DECK = 0.72, 0.6
    cob = dict(base="#5e524e", warm="#6a584e", cool="#565056", dark="#201a1e", light="#94847a", mortar="#262022")
    doors, flags = (0, -100), (0, -50, 50, 180)
    rad, PR, PZ = bastion(T, K, st, BASALT, cob, R, DECK, doors, flags, seed=8, merlons=16, mh=0.09, seg_=24, busy=(115, 140, -150), lip=0.02)
    dp = gate(T, K, st, 0, rad, R, 0.19, 0.3, cheap=True)
    T.fx("door", dp + V(0, 0.05, -0.1))
    d = outward(-100)
    o = d * (rad(0.14) + 0.005) + UP * 0.08
    st.add(prism(arch_pts(0.22, 0.31, 6), 0.1, 0.0, z0=-0.1, skip=(0,)), facing(d), o, k=(-0.15, 0))
    doorway(T, st, ir, o, d, 0.14, 0.25, 0.045, 0.045, n=5, jambs=2, cheap=True)
    brick(st, d * (R - 0.03), d, 0.24, 0.11, 0.08, 0.015, 0.02, jit=0)
    for a in (115, 140, -150):
        buttress(st, polar(a, rad(0.1) - 0.01), outward(a), 0.1, 0.09, 0.32, 0.03)
    for i, a in enumerate(flags):
        fire_ = i % 2 == 1
        hanger(T, ir if fire_ else gd, polar(a, PR + 0.04, PZ + 0.06), outward(a), 0.25, 0.36 if a == 0 else 0.42, f"flag{i}_",
               cloth=FLAMECLOTH if fire_ else SOOTCLOTH, trim=GILT, charge=SOOTTRIM if fire_ else None, ph=i * 0.27, amp=1.2, bow=0.0)

    # ------------------------------------------------------------ engine
    O = V(-0.07, -0.1, DECK)
    GS = 0.98
    W = lambda *a: O + (V(a[0]) if len(a) == 1 else V(*a)) * GS
    ELEV = 26.0
    AX = V(0, math.cos(math.radians(ELEV)), math.sin(math.radians(ELEV)))
    NU = V(0, -AX[2], AX[1])
    TR = V(0, 0.0, 0.5)
    CX = 0.25

    T.aim((0, 0, DECK))
    T.bone("frame", "aim", W(0, 0, 0))
    T.bone("gun", "frame", W(TR), W(TR + AX * 0.3))
    S1 = 0.62
    at = lambda s: TR + AX * s
    SEG = 16
    MOUTH = at(S1)
    T.bone("core", "gun", W(at(S1 - 0.2)))
    T.bone("blast", "gun", W(at(S1 - 0.22)))
    FD = norm(X_ + NU * 0.55)
    FUSE0 = at(-0.21) + FD * 0.2
    FUSE = FUSE0 + V(0.1, -0.06, 0.12)
    T.bone("spark", "gun", W(FUSE))
    T.fx("muzzle", W(MOUTH), bone="gun")
    T.fx("glow", W(at(S1 - 0.05)), size=1.3, bone="gun")
    T.fx("fuse", W(FUSE), bone="gun")
    T.fx("vent", W(MOUTH + AX * 0.05), bone="gun")

    K.place(None, O, GS)
    K.on("frame")
    for sx in (-1, 1):
        x = sx * CX
        inner = "-y" if sx > 0 else "+y"
        spar(wd, (x, -0.27, 0.065), (x, 0.3, 0.065), 0.12, 0.13, bev=0.022, hide=("-y",))
        for sy in (-1, 1):
            block(wd, (x, sy * 0.23, 0.08), (0.15, 0.15, 0.16), bev=0.028, hide=("-z",), tone=0.06)
            boss(ir, (x + sx * 0.075, sy * 0.23, 0.085), X_ * sx, 0.03, seg=5)
            foot = V(x, sy * 0.2, 0.1)
            head = V(x, TR[1] + sy * 0.035, TR[2])
            leg = Beam(wd, foot, head, 0.14, 0.11, side=X_, caps=(False, False), bev=0.022, taper=0.9, tone=0.05)
            leg.band(ir, 0.32, 0.07, 0.013, rivet=0.02, hide=(inner,))
        block(ir, (x, TR[1], TR[2] - 0.02), (0.12, 0.22, 0.17), bev=0.03, tone=-0.05, hide=("-z",))
        turn(bz, (x + sx * 0.06, TR[1], TR[2]), X_ * sx, [(0.1, -0.005), (0.1, 0.025), (0.08, 0.04), (0.05, 0.04)], 10, 0.05, 1, hard=35)
        turn(ir, (x + sx * 0.095, TR[1], TR[2]), X_ * sx, [(0.052, 0), (0.042, 0.03), (0, 0.045)], 8, 0.12, 4, hard=50)
    for y in (-0.22, 0.23):
        spar(wd, (-CX, y, 0.08), (CX, y, 0.08), 0.12, 0.11, caps=(False, False), hide=("-y",), tone=-0.06, bev=0.018)
    spar(wd, (-CX, 0.13, 0.22), (CX, 0.13, 0.22), 0.1, 0.09, caps=(False, False), tone=-0.08, cheap=True)

    # ---- barrel
    K.on("gun")
    G_ = lambda prof, b=gun, **kw: turn(b, TR, AX, prof, kw.pop("seg", SEG), ref=X_, **kw)
    body = [(-0.34, 0.16), (-0.30, 0.205), (-0.1, 0.215), (0.25, 0.2), (0.5, 0.21)]
    br = lambda s: float(np.interp(s, [q[0] for q in body], [q[1] for q in body]))
    G_([(0, -0.46), (0.05, -0.445), (0.062, -0.41), (0.04, -0.38), (0.1, -0.375), (0.16, -0.34)], hard=50)
    G_([(r, s) for s, r in body], hard=50)

    def hoopg(s0, s1, th=0.025, b=gun, n=0, tone=0.08):
        r0, r1 = br(s0), br(s1)
        G_([(r0 - 0.005, s0), (r0 + th, s0 + 0.012), (r1 + th, s1 - 0.012), (r1 - 0.005, s1)], b, tone=tone, a=n, hard=40)

    def seam(s0, s1):
        r0, r1 = br(s0), br(s1)
        G_([(r0, s0), (r0 + 0.01, (s0 + s1) / 2), (r1, s1)], hot, mode=4, hard=60)
    hoopg(-0.31, -0.25, 0.026, bz, 8)
    hoopg(-0.17, -0.13, 0.018)
    hoopg(0.1, 0.155, 0.03)
    seam(0.155, 0.19)
    hoopg(0.19, 0.245, 0.03)
    hoopg(0.34, 0.375, 0.015)
    seam(0.475, 0.51)
    G_([(0.208, 0.51), (0.24, 0.525), (0.25, 0.57), (0.268, 0.605), (0.255, S1 + 0.012), (0.2, S1 + 0.012), (0.185, S1 - 0.01)], bz, tone=0.05, hard=40)
    for i in range(8):
        a = i * TAU / 8 + 0.39
        dd = X_ * math.cos(a) + NU * math.sin(a)
        S.stud(bz, at(0.128) + dd * 0.232, dd, 0.022)
    rod(gun, TR - V(CX, 0, 0), TR + V(CX, 0, 0), 0.06, seg=8, caps=(False, False))
    for sx in (-1, 1):
        dd = norm(NU + X_ * sx * 0.75)
        block(gun, at(-0.06) + dd * 0.215, (0.05, 0.12, 0.07), np.stack([np.cross(AX, dd), AX, dd], 1), bev=0.015, hide=("-z",), cheap=True, tone=0.12)
    turn(bz, FUSE0 - FD * 0.02, FD, [(0.05, 0), (0.04, 0.045), (0.0, 0.05)], 6, 0.05, 4)
    cord(K.rp, [FUSE0, FUSE0 + V(0.08, -0.01, 0.02), FUSE], 0.018, 4, 4, tone=0.4)

    K.on("core")
    ball(hot, at(S1 - 0.2), 0.13, 10, 5, tone=0.4)

    # effects modelled small inside the barrel and blown up when needed
    HID = 0.25
    K.on("spark")
    for dd in (X_, Y_, Z_, norm(V(1, 1, 1)), norm(V(-1, 1, 1))):
        turn(hot, FUSE, dd, [(0, -0.14 * HID), (0.035 * HID, 0), (0, 0.14 * HID)], 4, 0.35, 4)
    K.place()
    K.on("root")

    burst(T, "blast", W(at(S1 - 0.22)), AX, HID * GS)
    FM = frame(AX, X_)
    bore = revolve([(0.185, S1 - 0.01), (0.17, S1 - 0.12), (0.155, S1 - 0.3), (0, S1 - 0.36)], SEG, hard=60).xf(FM, W(TR), GS)

    def borepaint(t):
        q = (t.p - W(TR)) @ FM / GS
        depth = np.clip((S1 - q[:, 2]) / 0.34, 0, 1)
        ang = np.arctan2(q[:, 1], q[:, 0])
        swirl = np.sin(ang * 5 + depth * 9 + (noise(t.p, 15, 2) - 0.5) * 4) * 0.5
        rings = 0.5 + 0.5 * np.sin(depth * 22)
        return ramp3(EMBER, 0.2 + 0.85 * depth + 0.12 * swirl + 0.1 * rings)
    surface(T, bore, borepaint, glow=0.9, gloss=0, ao=0, bone="gun", texel=1.2)

    def gunpost(t, c):
        q = (t.p - W(TR)) @ FM / GS
        ang = np.arctan2(q[:, 1], q[:, 0]) / TAU * 12
        e = np.abs(ang - np.round(ang))
        rr = np.hypot(q[:, 0], q[:, 1])
        on = (rr < 0.222) & (q[:, 2] > -0.3)
        c = c * (1 - 0.5 * on * (1 - sstep(0.02, 0.08, e)))[:, None]
        c = c * (1 + on * (hsh(np.floor(ang), 3.0) - 0.5) * 0.35)[:, None]
        kk = np.maximum(1 - np.abs(q[:, 2] - 0.17) / 0.13, 1 - np.abs(q[:, 2] - 0.49) / 0.1)
        kk = np.clip(kk, 0, 1)[:, None] ** 1.5
        return c + kk * rgb("#ff5a10") * 0.4
    gun.post.append(gunpost)

    # ---- ammunition riding beside the carriage
    K.on("aim")
    PILE = V(-0.5, 0.12, DECK)
    cannonballs(K.shot, PILE, 0.058, yaw=75, n=2)
    for (x, y, sc) in ((-0.5, -0.14, 1.05), (-0.4, -0.36, 0.95)):
        barrel(K.cask, ir, (x, y, DECK), 0.085 * sc, 0.21 * sc)
    K.on("root")

    # ---- motion of the gun
    S_ = Shot(2.125, 0.54)
    H = S_.hit
    LIGHT = 0.17
    LOW0, LOW1 = 1.0, 1.22         # the gun is run in and lowered for loading
    SHOW, TOSS, IN = 1.04, 1.2, 1.38
    RAM0, RAM1 = 1.42, 1.8
    UP0, UP1 = 1.8, 2.04

    def gunpose(p, t):
        tense = env(t, LIGHT, H - 0.1, H - 0.02, H)
        kick = track(t, (H, 0), (H + 0.06, 1, "q"), (H + 0.2, 0.85), (1.02, 0))
        up = track(t, (H, 0), (H + 0.08, 1, "q"), (H + 0.3, -0.3), (H + 0.42, 0.12), (1.02, 0))
        low = env(t, LOW0, LOW1, UP0, UP1)
        rk = track(t, (H, 0), (H + 0.12, 1, "q"), (H + 0.3, 0, "f"), (H + 0.38, 0.3, "q"), (H + 0.46, 0, "f"))
        slide = track(t, (H, 0), (H + 0.16, 1, "q"), (UP0, 1), (UP1, 0))
        p.move("frame", 0, -0.09 * slide, 0.03 * rk + hops(t, LOW0, LOW1, 1, 0.03) + hops(t, UP0, UP1, 1, 0.04))
        rock_about(p, "frame", W(0, -0.3, 0), rotm(-11 * rk))
        p.rot("frame", 0, 1.2 * tense * math.sin(t * 70) + 3 * shake(t, H + 0.28, 1.1, 3), -14 * low)
        thrust = math.sin(math.pi * 2 * lin(t, RAM0, RAM1)) ** 2 if RAM0 < t < RAM1 else 0.0
        # recoil runs mostly level so the breech clears the deck
        p.move("gun", 0, -0.14 * kick - 0.18 * low - 0.015 * thrust, -0.03 * kick - 0.1 * low)
        p.rot("gun", -18 * up + 4 * tense + 22 * low)
        p.scale("gun", 1 + 0.08 * bump(t, H, H + 0.05, H + 0.2) + 0.015 * tense * math.sin(t * 50))
        return thrust

    q = T.pose()
    gunpose(q, (RAM0 + RAM1) / 2)
    LM = q.where("gun", W(MOUTH))
    LA = norm(q.grot("gun") @ AX)
    flat = norm(V(LA[0], LA[1], 0))
    rgt = np.cross(flat, UP)
    rp_ = LM + flat * 0.32 + rgt * 0.14

    # ---- crew and their tools
    gn = Hand(T, sw, "gunner", (0.46, -0.2, DECK), 60, h=0.5, coat="#c0441a", trim="#3a3034", hat="goggles", hatc="#5a3a24",
              apron="#4a4044", glove="#4a3020", beard=True, hair="#d8d0c0", belly=1.15, bulk=1.1, walk=True)
    rm = Hand(T, sw, "rammer", (0.42, 0.26, DECK), 40, h=0.5, coat="#5a5464", trim="#f07a1a", hat="band", hatc="#f06a1a",
              skin=SKINS[1], hair="#2a1a14", sleeve=SKINS[1], bulk=1.12, legs="#6a4a34")
    ld = Hand(T, sw, "powder", (-0.36, 0.38, DECK), -25, h=0.46, coat="#d06a20", trim="#3a3034", hat="kettle", hatc="#6a6670",
              skin=SKINS[2], hair="#a8501a", apron="#4a4044", glove="#4a3020")

    LS, LL = gn.P(-0.16, 0.1, 0.2), 0.29
    T.bone("stock", "aim", LS)
    K.on("stock")
    rod(K.cask, LS - V(0, 0, 0.18), LS + V(0, 0, LL), 0.016, seg=5, caps=(True, False), tone=0.2)
    turn(bz, LS + V(0, 0, LL), UP, [(0.015, -0.02), (0.034, 0.02), (0.02, 0.04)], 5, 0.05, 4)
    ball(hot, LS + V(0, 0, LL + 0.05), 0.034, 6, 3, tone=0.3)
    RS, RL = rm.P(0.16, 0.1, 0.22), 0.26
    T.bone("ram", "aim", RS)
    K.on("ram")
    rod(K.cask, RS - V(0, 0, 0.17), RS + V(0, 0, RL), 0.018, seg=5, caps=(True, False), tone=0.2)
    turn(K.cask, RS + V(0, 0, RL), UP, [(0.03, -0.01), (0.07, 0.01), (0.07, 0.1), (0, 0.11)], 8, 0.0, 1, cap0=True)
    turn(bz, RS + V(0, 0, RL), UP, [(0.076, 0.035), (0.076, 0.07)], 8, 0.1, 1)
    CHG = PILE + V(0, 0, 0.058 * (0.95 + 2 * 1.633))
    T.bone("charge", "aim", CHG)
    K.on("charge")
    ball(K.shot, CHG, 0.062, 8, 5, tone=0.1)
    K.on("root")
    K.emit(); sw.emit(); st.emit(T)

    gb = dict(lf=50, lt=-10, rf=10, ro=30, rt=50)
    rmb = dict(rf=55, lf=60, lt=50)
    ldb = dict(lf=40, rf=40, lt=30, rt=30)
    TILT = (0.1, 0.15, 1.0)
    TILTL = (-0.1, 0.15, 1.0)
    GONE = 0.05

    def idle(p, t):
        p.scale("core", 1 + 0.07 * wave(t, 0, 3) + 0.04 * wave(t, 0, 7))
        p.turn("core", AX, 360 * t)
        p.scale("blast", GONE); p.scale("spark", GONE)
        gn.pose(p, **plus(gn.idle(t, 0.1, **gb), nod=8 * env(t, 0.2, 0.3, 0.5, 0.6)))
        wield(p, "stock", gn.hand(p, -1), norm(gn.vec(*TILTL)))
        rm.pose(p, **plus(rm.idle(t, 0.5, **rmb), z=0.01 * abs(math.sin(TAU * 2 * t))))
        g, d = rm.hand(p, 1), norm(rm.vec(*TILT))
        wield(p, "ram", g, d)
        rm.grab(p, -1, g + d * 0.1)
        k = env(t, 0.5, 0.6, 0.8, 0.9)
        ld.pose(p, **plus(ld.idle(t, 0.8, **ldb), z=0.05 * k * abs(math.sin(TAU * 4 * t)), lf=60 * k, rf=60 * k))
    T.add_move(idle)

    FZ = W(FUSE)
    gA = stand(gn, 0.48, -0.16, FZ[0], FZ[1])
    gB = stand(gn, 0.45, -0.2, yaw=-60)
    gkeys = play(gn, gb, 0.1, 2.09,
        (LIGHT, G(gA, lean=8, z=0.03, lf=110, rf=60, nod=-10), "q"),
        (LIGHT + 0.08, G(gA, lean=8, z=0.02, lf=110, rf=60, nod=-10)),
        (H - 0.08, G(gB, **G(EARS, lean=22))),
        (H, G(gB, **G(EARS, lean=26, z=-0.02))),
        (H + 0.12, G(gB, z=0.18, lean=-40, sit=40, lf=130, rf=130, lo=50, ro=50, nod=-20), "q"),
        (H + 0.28, G(gB, z=-0.06, lean=-35, sit=70, lf=60, rf=60, lo=70, ro=70, nod=20), "f"),
        (1.18, G(gB, z=-0.06, lean=-30, sit=70, lf=50, rf=50, lo=60, ro=60, nod=20)),
        (1.42, G(gB, yaw=-20, lean=10, lf=30, rf=40), "o"),
        (1.62, G(gB, **CHEER)),
        (1.9, G(gB, **CHEER)),
    )
    rB = stand(rm, 0.44, 0.22, yaw=-70)
    aimp = LM - flat * 0.3 + rgt * 0.08
    RAMP = stand(rm, rp_[0], rp_[1], aimp[0], aimp[1])
    rkeys = play(rm, rmb, 0.5, 2.09,
        (0.2, G(rmb, look=40)),
        (H - 0.1, G(rB, **EARS)),
        (H, G(rB, **G(EARS, z=-0.02))),
        (H + 0.1, G(rB, z=0.18, lean=-30, lf=140, rf=140, lo=50, ro=50), "q"),
        (H + 0.26, G(rB, **DUCK), "f"),
        (1.05, G(rB, **DUCK)),
        (RAM0 - 0.06, G(RAMP, lean=5, lf=80, rf=80)),
        (RAM1, G(RAMP, lean=5, lf=80, rf=80)),
    )
    lB = stand(ld, -0.37, 0.37, yaw=-40)
    P_ = stand(ld, -0.42, 0.32, PILE[0], PILE[1])
    Q = stand(ld, -0.36, 0.38, LM[0], LM[1])
    lkeys = play(ld, ldb, 0.8, 2.09,
        (0.2, G(ldb, look=-40)),
        (H - 0.1, G(lB, **EARS)),
        (H, G(lB, **G(EARS, z=-0.02))),
        (H + 0.1, G(lB, z=0.2, lean=-25, lf=150, rf=150, lo=40, ro=40), "q"),
        (H + 0.26, G(lB, **G(EARS, lean=28)), "f"),
        (0.97, G(P_, lean=20, lf=60, rf=60)),
        (SHOW, G(P_, **G(HOLD, lean=35, z=-0.02))),
        (TOSS - 0.04, G(Q, **G(HOLD, lean=-10))),
        (TOSS + 0.05, G(Q, **G(LIFT, z=0.08)), "s"),
        (IN + 0.1, G(Q, lf=90, rf=90, lo=30, ro=30)),
        (1.68, G(CHEER, yaw=20)),
        (1.92, G(CHEER, yaw=20)),
    )
    PARK_S, PARK_R = V(0.36, -0.44, DECK + 0.18), V(0.54, 0.04, DECK + 0.17)

    def shoot(p, t):
        thrust = gunpose(p, t)
        fl = track(t, (H - 0.01, 0), (H + 0.05, 1.15, "l"), (H + 0.14, 1.0), (H + 0.3, 0, "f"))
        p.scale("blast", max(GONE, fl / HID))
        if fl > 0.02:
            p.turn("blast", AX, t * 300)
            p.move("blast", *(AX * GS * (0.2 + 0.15 * lin(t, H, H + 0.3))))
        sp = env(t, LIGHT, LIGHT + 0.04, H - 0.04, H)
        p.scale("spark", max(GONE, sp / HID * (0.8 + 0.35 * math.sin(t * 90))))
        if sp > 0:
            p.rot("spark", t * 900, t * 700)
        p.scale("core", track(t, (0, 1), (LIGHT, 1), (H - 0.04, 1.25), (H + 0.04, 0.2, "l"), (IN - 0.05, 0.2), (IN + 0.05, 1.0, "o")))
        mouth = p.where("gun", W(MOUTH))
        axw = norm(p.grot("gun") @ AX)

        # gunner
        ch = env(t, 1.58, 1.68, 1.85, 1.95)
        daze = env(t, H + 0.25, H + 0.35, 1.12, 1.22)
        perform(p, gn, t, gkeys, z=hops(t, 1.58, 1.95, 2, 0.07) + hops(t, 1.2, 1.42, 1, 0.08), look=30 * daze * math.sin(t * 14),
                cock=15 * daze * math.sin(t * 14), stride=25 * daze * math.sin(t * 30), lo=15 * ch * math.sin(t * 25))
        lw = env(t, 0.0, LIGHT, LIGHT + 0.08, LIGHT + 0.2)
        g, d0 = gn.hand(p, -1), norm(gn.vec(*TILTL))
        if lw > 0:
            fz = p.where("gun", W(FUSE))
            d1 = norm(fz - p.where(gn.aL))
            g1 = fz - d1 * (LL + 0.05)
            gn.grab(p, -1, g1, lw)
            g, d0 = lerp(g, g1, lw), norm(lerp(d0, d1, lw))
        away = env(t, LIGHT + 0.1, H - 0.1, 1.9, 2.07)
        if away > 0:
            # planted in the deck beside him
            g, d0 = lerp(g, PARK_S, away) + V(0, 0, 0.1 * math.sin(math.pi * away)), norm(lerp(d0, norm(V(0.15, 0.1, 1)), away))
        wield(p, "stock", g, d0)

        # rammer
        rw = env(t, 1.18, RAM0 - 0.03, RAM1, RAM1 + 0.14)
        perform(p, rm, t, rkeys, lean=(24 * thrust - 14) * rw, step=(0.06 * thrust - 0.02) * rw,
                z=hops(t, 1.08, RAM0 - 0.06, 1, 0.1) + hops(t, RAM1, 2.05, 1, 0.08))
        g, d0 = rm.hand(p, 1), norm(rm.vec(*TILT))
        away = env(t, 0.22, H - 0.12, 1.08, 1.22)
        if away > 0:
            g, d0 = lerp(g, PARK_R, away) + V(0, 0, 0.1 * math.sin(math.pi * away)), norm(lerp(d0, norm(V(0.1, 0.0, 1)), away))
        if rw > 0:
            g1 = rm.spot(p, -0.02, 0.12, 0.27)
            into = norm(mouth - axw * 0.1 - g1)
            g1 = g1 + into * (0.07 * thrust - 0.06)
            g, d0 = lerp(g, g1, rw), norm(lerp(d0, into, rw))
            rm.grab(p, 1, g, rw)
        wield(p, "ram", g, d0)
        rm.grab(p, -1, g + d0 * 0.1, max(1 - away, rw))

        # powder monkey
        lc = env(t, 1.63, 1.73, 1.9, 2.0)
        perform(p, ld, t, lkeys, z=hops(t, 1.63, 2.0, 2, 0.08), lo=15 * lc * math.sin(t * 25), ro=-15 * lc * math.sin(t * 25))
        if SHOW <= t < IN:
            grow_ = 1 + 0.7 * seg(t, SHOW, TOSS)
            if t < TOSS:
                put_at(p, "charge", lerp(CHG, held(p, ld, 0.05), seg(t, SHOW, SHOW + 0.08)), s=grow_)
            else:
                u = lin(t, TOSS, IN)
                tgt = mouth + axw * 0.1
                pos = lob(held(p, ld, 0.05), tgt, u / 0.75, 0.22) if u < 0.75 else lerp(tgt, mouth - axw * 0.2, (u - 0.75) / 0.25)
                put_at(p, "charge", pos, s=grow_)
        elif IN <= t < 2.05:
            p.scale("charge", max(TINY, back(lin(t, 1.85, 2.05))))
    S_.done(T, shoot, fuse=LIGHT, slam=H + 0.3, vent=H + 0.4, load=IN, load1=RAM0 + 0.1, load2=RAM0 + 0.29, cheer=1.65)

    def rise(p, t):
        p.rot("gun", 20 * (1 - back(lin(t, 0.62, 1.0), 1.3)))
        for i, (c, b, sx) in enumerate(((gn, "stock", -1), (rm, "ram", 1))):
            a = 0.72 + 0.05 * i
            s = max(TINY, back(lin(t, a, a + 0.15)))
            p.scale(c.b, s); p.scale(b, s)
            p.move(b, *(c.hand(p, sx) - p.where(b)))

    def grow(p, t):
        p.rot("gun", 20 * (1 - back(lin(t, 0.45, 0.95), 1.5)))
        for i, (c, b) in enumerate(((gn, "stock"), (rm, "ram"))):
            z = hops(t, 0.5 + 0.05 * i, 0.95, 2, 0.07)
            p.move(c.b, 0, 0, z); p.move(b, 0, 0, z)

    def wreck(p, t):
        p.rot("gun", 25 * fall(t, 0.1, 0.45), 15 * fall(t, 0.1, 0.45))
        p.scale("core", max(TINY, 1 - seg(t, 0.2, 0.5)))
        for b in ("stock", "ram", "charge"):
            p.scale(b, max(TINY, 1 - seg(t, 0.3, 0.55)))
    T.also("build", rise)
    T.also("upgrade", grow)
    T.also("sell", wreck)
    extras(T, [ld], arm=None, stone=None)
    extras(T, [gn, rm], arm=None, stone=None, only=("sell",))
    return T.done(cuts=[0.13, PZ - 0.04, DECK - 0.005], split=2, style="stone", seed=5)
