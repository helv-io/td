"""Orc Brute: a hulking green brute with a topknot, one great iron
pauldron, a skull on his belt and a double bladed axe."""
from kit import *
from kit.brutes import *

HAFT0, HAFT1, BIT = -0.24, 0.50, 0.385


def axe(R):
    loc = R.prop("R", haft=(0.35, 1, 0.25))
    R.slip["R"], R.give["R"] = 35, 25
    wd, wr = wood(loc), wrapped(loc=loc, f=26)

    def haft(t):
        z = loc(t)[:, 2]
        return np.where(((z > -0.2) & (z < 0.2))[:, None], wr.color(t), wd.color(t))
    R.mount("R", lathe2([(0.023, HAFT0), (0.026, 0.0), (0.025, 0.3), (0.031, HAFT1)], 6, False, True), Mat(haft, "wood", pattern="none"))
    fe = iron("#4e4844", "#262222", "#a09484")
    R.mount("R", lathe2([(0.01, HAFT0 - 0.04), (0.038, HAFT0 - 0.022), (0.038, HAFT0 + 0.018), (0.022, HAFT0 + 0.035)], 6, sharp=40), fe)
    R.mount("R", lathe2([(0.024, 0.262), (0.034, 0.27), (0.034, 0.295), (0.024, 0.303)], 6, sharp=40), fe)

    def sock(t, c):
        q = loc(t)
        d = np.minimum(np.hypot(q[:, 1], q[:, 2] - BIT - 0.035), np.hypot(q[:, 1], q[:, 2] - BIT + 0.035))
        side = np.abs(q[:, 0]) > 0.03
        c = mix(c, "#1e1a1a", sstep(0.024, 0.018, d) * side)
        return mix(c, "#b0a494", sstep(0.016, 0.01, d) * side)
    R.mount("R", brick((0, 0, BIT), (0.036, 0.05, 0.075), 0.012), fe.but(over=sock), texel=1.5)

    # bits: a great crescent in front and a smaller one behind
    def bit(s, sg):
        # (inner y, inner z, outer y, outer z) from the lower horn to the upper
        st = [(0.155, -0.19, 0.16, -0.195), (0.148, -0.13, 0.222, -0.14), (0.11, -0.078, 0.255, -0.075), (0.035, -0.052, 0.266, -0.025),
              (0.035, 0.0, 0.266, 0.02), (0.035, 0.052, 0.255, 0.07), (0.11, 0.075, 0.225, 0.125), (0.16, 0.16, 0.165, 0.165)]
        th = [0.008, 0.022, 0.034, 0.044, 0.044, 0.044, 0.03, 0.008]
        f = lambda y, z: (0, sg * (0.03 + (y - 0.03) * s), BIT + z * s)
        return edge_blade([f(a, b) for a, b, _, _ in st], [f(c, d) for _, _, c, d in st], th, bevel=[0.5, 0.4, 0.3, 0.22, 0.22, 0.22, 0.35, 0.5], root=(1, 0, 0))

    def steel(t, c):
        q = loc(t)
        c = c * (0.82 + 0.36 * fbm(q, 14, 2, 1))[:, None]
        c = mix(c, "#221e1e", sstep(0.07, 0.0, np.abs(t.u - 0.64)) * 0.75)
        return mix(c, "#b8aea0", sstep(0.69, 0.82, t.u) * 0.8)
    st = Mat("#544e4a", "metal", dark="#2c2828", light="#8a8078", metal=0.5, gloss=0.55, amount=0.6, over=steel)
    R.mount("R", join([bit(1.0, 1), bit(0.8, -1)]), st, texel=1.5)


def build():
    m = Model("orc", unit=1.0, tex=512)
    R = orc_rig(m)
    skin = orc_skin(R)
    S = orc_body(R, skin, 1060)
    orc_head(R, skin, 580, crown=0.018)
    axe(R)
    orc_fists(R)
    leather = hide("#6e4a2c", "#3a2416", "#a07448")
    strapm = stitched("#6a4628", "#33200f", "#b08a5a", n=40)
    brass = iron("#7a6444", "#3e3020", "#c0a878", metal=0.45)

    # headband hugging the skull, with a crest over the brow
    H, hs, cran = R.Hd, R.hs, R.cran
    hc0 = H(0, 0.005, 0.062)
    tilt = rotm(-6)
    n = 14
    A = np.linspace(0, 2 * np.pi, n, endpoint=False) + np.pi / 2
    D = np.c_[np.cos(A), np.sin(A), np.zeros(n)] @ tilt.T
    up = tilt[:, 2]
    fr = np.maximum(np.sin(A), 0) ** 2

    def ringr(z):
        C = hc0 + np.outer(z * hs, up)
        return C, np.linalg.norm(cran.out(C, D, 0.3) - C, axis=1)
    z0, z1 = -0.01 + 0.004 * fr, 0.04 + 0.012 * fr
    C0, r0 = ringr(z0)
    C1, r1 = ringr(z1)
    r1 = np.maximum(r1, r0 - 0.03 * hs)
    th = 0.011 * hs
    rows = [C0 + D * (r0 - 0.012 * hs)[:, None], C0 + up * 0.005 * hs + D * (r0 + th)[:, None],
            C1 - up * 0.005 * hs + D * (r1 + th)[:, None], C1 - up * 0.004 * hs + D * (r1 - 0.02 * hs)[:, None]]
    U, W = np.meshgrid(np.arange(n) / n, [0, 0.12, 0.88, 1])
    m.add(seamed(rows, np.dstack([U, W])).sharp(50), "head",
          armor(rims="v", edge=0.2, rivets=[(i / 10, 0.5) for i in range(1, 10)], rr=0.17, aspect=13), texel=1.5)
    # crest: a pointed plate over the brow that runs back over the crown
    fp = C0[0] + D[0] * ((r0[0] + r1[0]) / 2 + th) + up * 0.028 * hs
    o = [(0, 0.056), (-0.022, 0.04), (-0.03, 0.01), (-0.024, -0.022), (0, -0.046), (0.024, -0.022), (0.03, 0.01), (0.022, 0.04)]
    rings = [np.array([(x * hs * s, (d - abs(x) * 0.5) * hs, y * hs * s) for x, y in o]) for s, d in ((1, -0.025), (0.95, 0.006), (0.25, 0.018))]
    m.add(loft(rings, True, sharp=35).xf(rotm(-18), fp), "head", iron("#6a625c", light="#b8ac9c"), texel=1.5)
    cr = [H(0, 0.1, 0.11), H(0, 0.06, 0.13), H(0, 0.01, 0.135), H(0, -0.03, 0.13)]
    cc = H(0, 0, 0.03)
    cp = cran.out(cc, np.array(cr) - cc, 0.3)
    m.add(ribbon(cp, norm(cp - cc), 0.016 * hs, 0.01 * hs, sink=0.01), "head", iron("#5e5752", light="#a89c8c"))
    cheek_straps(R, strapm)

    # topknot
    kb = H(0, -0.035, 0.112)
    kp = [kb, kb + V(0, -0.015, 0.06), kb + V(0, -0.08, 0.1), kb + V(0, -0.17, 0.06)]
    kn = m.chain("knot", "head", kp)

    def hair_c(t):
        q = np.c_[t.u * 14, t.v * 2, t.p[:, 0] * 20]
        return grad3("#1e150f", "#3a2a1c", "#5a402a", t.v * 0.5 + (noise(q, 1, 3) - 0.5) * 1.2 + 0.15 * t.n[:, 2])
    hair = Mat(hair_c, "fur", axis=(0, -1, 0.6), scale=45, amount=0.5)
    locks = [sweep(kp, [(0.03, 0.03), (0.055, 0.052), (0.055, 0.05), (0.01, 0.01)], 6, cap0=False, cap1=False, smooth=5)]
    for dx, dz, dy in ((0.045, -0.02, 0.02), (-0.045, -0.025, 0.03), (0.02, 0.045, 0.03), (-0.025, 0.03, 0.06), (0.0, -0.05, 0.05)):
        q = [kp[1] + V(dx * 0.3, 0.01, dz * 0.3 - 0.02), kp[2] + V(dx * 0.9, dy * 0.5, dz * 0.8), kp[3] + V(dx * 1.3, dy, dz * 1.3)]
        locks.append(sweep(q, [(0.03, 0.03), (0.044, 0.034), (0.005, 0.005)], 4, cap0=False, cap1=False, smooth=4, phase=45))
    m.add(join(locks), kn, hair, soft=0.03)
    m.add(cuff(kb - V(0, 0, 0.012), kb + V(0, -0.01, 0.03), 0.036, 0.036, 7, prof=[(0, -0.004), (0.5, 0.011), (1, -0.004)]), "head", brass)

    # gear
    pauldron(R, "R", armor(rivets=[(0.28, 0.55), (0.5, 0.4), (0.5, 0.72), (0.72, 0.55)], aspect=2.0, rr=0.075), r=0.16,
             under=armor("#443f3c", aspect=3, edge=0.18), follow=0.6)
    bracer(R, "R", armor(rims="v", aspect=5, edge=0.14, rivets=[(i / 6, 0.5) for i in range(6)], rr=0.1), guard=armor(edge=0.16, rivets=[(0.5, 0.5)], rr=0.1))
    bracer(R, "L", Mat("#6a4628", "leather", dark="#33200f", light="#9a7048", pattern="bands", scale=45, axis=mirror(R.wr - R.el)), a=0.35, flare=0.006)
    harness(R, strapm, buckle=brass)
    front = girth(R, 0.445, 0.075, stitched("#5e3c24", "#2e1c10", "#a07a50", n=50, edge=0.15))
    skull_buckle(m, front + V(0, 0.022, -0.005), 0.06, "hips")
    kilt(R, 0.43, 0.215, shag("#6e2a14", "#9c4420", "#6e2c16"), shag("#561e10", "#82341a", "#5a2212", seed=3),
         under=shag("#7e3418", "#aa5026", "#84381c", seed=7), nu=5)
    S.paint(lambda t: sstep(0.45, 0.43, t.z) * sstep(0.30, 0.34, t.z) * (np.abs(t.x) < 0.3), "#4e1a10")
    boot(R, hide("#5a3c2c", "#2e1e18", "#86604a"), "#2a1c14", cuffm=leather)
    kneecop(R, armor(edge=0.14, rivets=[(0.5, 0.5)], rr=0.1))

    dangle(R, kn, "kn", (0.5, 0.8, 1.0))
    moves(R)
    return m


def moves(R):
    m = R.m
    carry = lambda a=0.0, o=0.0: swing(54 + a, 16 + o, -16, -15)
    d0, e0 = carry()
    R.base = R.st(hp=(0, 0, -0.035), hr=(0, 0, -8), tr=(10, 0, -6), hd=(-4, 0, 10), look=0.7,
                      fR=(0.035, -0.06, 0), fL=(-0.035, 0.06, 0), aR=(0, 0, -18), aL=(0, 0, 10), kR=(0.4, 1, 0.1), kL=(-0.35, 1, 0.1),
                      hR=(0.37, 0.2, 0.45), dR=d0, nR=e0, eR=(0.7, -0.6, -0.4),
                      hL=(-0.35, 0.14, 0.41), dL=(0.3, 1, 0.3), oL=1.0, eL=(-0.7, -0.6, -0.3), gL=-0.13)

    # ---- idle: heavy breathing, a heft of the axe, a look around
    def idle(t):
        s = R.st()
        b = wave(t, 0, 2)
        heft = bump(t, 0.45, 0.58, 0.75)
        R.add(s, hp=(0.012 * wave(t), 0, -0.008 * b), tr=(2.5 * b - 4 * heft, 1.5 * wave(t), 0),
              hd=(2 * wave(t, 0.1, 2) - 6 * heft, 0, 14 * wave(t, 0.05) * 0.8), jaw=5 * max(0, b) + 8 * heft,
              cR=(4 * b + 6 * heft, 0), cL=(4 * b, 0), hR=(0, 0.01 * heft, 0.012 * b + 0.07 * heft), hL=(-0.01 * b, 0.01, 0.012 * b),
              kn=(6 * wave(t, 0.2, 2), 5 * wave(t, 0.3), 0), ks=(2 * wave(t, 0.2), 0))
        s["dR"], s["nR"] = carry(3 * b + 20 * heft)
        return s
    R.clip("idle", 3.2, idle, loop=True)
    I0 = idle(0.0)

    # ---- walk: a rolling stomp
    stride, dur = 0.64, 1.0

    def walk(t):
        s = R.st(hr=(4, 0, 0), tr=(12, 0, 0), hd=(-6, 0, 0), look=0.6)
        c = gait(R, s, t, stride, 0.6, 0.085, width=0.03, ahead=0.0, yaw=10, heel=-8, push=18, hang=1.0, peak=0.55)
        hitp = thud((t * 2) % 1, 0.14, 3.0)
        sway = math.sin(2 * math.pi * t - 0.3)
        late = math.cos(2 * math.pi * t - 0.5)
        R.add(s, hp=(0.04 * sway, 0, -0.022 - 0.035 * hitp + 0.01 * math.cos(4 * math.pi * (t - 0.3))),
              hr=(0, -5 * sway, 9 * c), tr=(5 * hitp, 9 * sway, -16 * c), hd=(5 * thud((t * 2 - 0.12) % 1, 0.15, 3), -4 * sway, 4 * c),
              jaw=6 * thud((t * 2 - 0.1) % 1, 0.2, 3),
              cR=(5 * math.cos(4 * math.pi * (t - 0.32)), -6 * c), cL=(5 * math.cos(4 * math.pi * (t - 0.32)), 8 * c),
              kn=(14 * wave(t, -0.25, 2), -12 * math.sin(2 * math.pi * t - 1.2), 0),
              ks=(-6 * math.sin(2 * math.pi * t - 1.0), -4), kz=4 * hitp)
        s["hL"] = V(-0.36, 0.10 + 0.13 * late, 0.42 + 0.03 * max(0, late) - 0.02 * hitp)
        s["hR"] = V(0.39, 0.21 - 0.06 * late, 0.46 - 0.025 * thud((t * 2 - 0.1) % 1, 0.15, 3))
        s["dR"], s["nR"] = swing(52 - 8 * late - 6 * hitp, 12, -8, -10)
        return s
    R.clip("walk", dur, walk, loop=True, stride=stride)

    # ---- attack: two handed overhead chop
    W0 = R.to_world(I0)
    def two(s, d, f, th, tilt, yaw, **kw):
        s = R.st(s, **kw)
        return held(R, s, "R", out_from(R, s, "C", d, f), th, tilt, yaw)
    grab = two(R.st(W0, tr=(6, 0, 8), hp=(0, -0.01, -0.05)), (0.25, 1, -0.35), 0.62, 72, 12, -10, two=1, gR=0.03, gL=-0.12, sl=20,
               eR=(0.8, -0.3, -0.6), eL=(-0.8, -0.2, -0.6), cR=(5, 14), cL=(5, 22))
    wind = two(R.st(grab, hp=(0.02, -0.05, -0.015), hr=(-4, 0, -10), tr=(-12, 3, -10), hd=(0, 0, 12), look=0.5, jaw=18,
                    cR=(26, 14), cL=(26, 18), fL=(-0.035, 0.07, 0.035), aL=(12, 0, 10)),
               (0.12, 0.3, 1), 0.78, 140, 10, -6, gR=-0.03, gL=-0.15, eR=(1, 0.4, 0.2), eL=(-1, 0.4, 0.2))
    wind2 = two(R.add(R.st(wind), tr=(-4, 0, -3), hp=(0, -0.01, 0.005)), (0.12, 0.2, 1), 0.78, 155, 10, -6)
    mid = two(R.st(wind, hp=(0.0, 0.03, -0.03), hr=(2, 0, -4), tr=(2, 0, -4), jaw=20, fL=(-0.035, 0.14, 0.05), aL=(0, 0, 10), cR=(18, 18), cL=(18, 22)),
              (0.15, 0.8, 0.6), 0.72, 88, 14, -6, gR=-0.03, eR=(0.8, 0.2, -0.5), eL=(-0.8, 0.2, -0.5))
    hit = two(R.st(wind, hp=(0, 0.08, -0.09), hr=(6, 0, 2), tr=(18, -2, 4), hd=(-6, 0, -4), look=0.8, jaw=20,
                   cR=(4, 24), cL=(4, 26), fL=(-0.03, 0.19, 0), aL=(0, 0, 8), fR=(0.035, -0.07, 0), aR=(18, 0, -18)),
              (0.0, 1, -0.36), 0.7, -16, 12, 4, gR=-0.05, gL=-0.17, eR=(0.8, -0.3, -0.6), eL=(-0.8, -0.3, -0.6))
    after = two(R.add(R.st(hit), hp=(0, 0.01, -0.015), tr=(4, 0, 0), jaw=-10), (0.0, 1, -0.42), 0.7, -20, 12, 4)
    back = held(R, R.to_world(R.st(I0, hp=(0, 0.04, -0.06), tr=(16, 0, 0), fL=(-0.035, 0.13, 0.04))), "R", (0.24, 0.38, 0.5), 30, 14, -12, -10, two=0.4, gL=-0.13, sl=10)
    tr_ = R.track((0, W0), (0.13, grab), (0.25, wind, "o"), (0.29, wind2, "l"), (0.355, mid, "i"), (0.43, hit, "l"), (0.52, after, "o"), (0.64, after), (0.82, back), (1.0, W0))
    lg = lag(R, tr_, 1.0, ("head", m.at("knot1")), 160, 11)

    def attack(t):
        s = tr_(t)
        o = lg(t) * (1 - seg(t, 0.85, 1))
        s["kn"] = s["kn"] + V(clamp(-o[1] * 120 - o[2] * 60, -18, 14), clamp(o[0] * 150, -20, 20), 0)
        s["ks"] = s["ks"] + V(0, clamp(o[1] * 100, -12, 12))
        s["kz"] = 8 * bump(t, 0.42, 0.5, 0.8)
        return s
    R.clip("attack", 1.0, attack, hit=0.43)

    # ---- hit
    def hitf(t):
        a = snap(t, 0, 0.16) * (1 - seg(t, 0.2, 1.0))
        w = wobble(t, 0.12, 2.2, 5) * (1 - t)
        s = R.add(R.st(I0), tr=(-20 * a, 7 * a, 16 * a), hd=(-18 * a + 6 * w, 10 * a, 18 * a), look=-0.5 * a, jaw=18 * a,
                  cR=(14 * a, -8 * a), cL=(14 * a, -8 * a), hR=(0.06 * a, -0.08 * a, 0.08 * a), hL=(-0.08 * a, 0.02 * a, 0.14 * a),
                  kn=(-20 * a + 14 * w, 12 * a, 0))
        s["dR"], s["nR"] = carry(22 * a, 14 * a)
        return s
    R.clip("hit", 0.45, hitf)

    # ---- death: reels, buckles and crashes on his back
    hull = Hull(m, skip=("prop.R",))
    D0 = R.st(W0, xp=W0["hR"], xd=W0["dR"], xn=W0["nR"])
    reel = R.to_world(R.st(I0, hp=(0, -0.06, -0.03), hr=(-6, 0, 6), tr=(-16, 6, 14), hd=(-22, 8, 10), look=0, jaw=22, cR=(15, 0), cL=(15, 0),
                           hR=(0.45, 0.12, 0.62), hL=(-0.45, 0.15, 0.62), fL=(-0.04, 0.0, 0.04)))
    reel = R.st(reel, xp=D0["xp"], xd=D0["xd"], xn=D0["xn"])
    sag = R.to_world(R.st(I0, hp=(0.01, -0.1, -0.17), hr=(-10, 4, 10), tr=(22, 6, 6), hd=(24, 10, 10), look=0, jaw=14, cR=(-6, 6), cL=(-6, 6),
                          hR=(0.36, 0.2, 0.36), hL=(-0.36, 0.22, 0.36), fL=(-0.05, 0.02, 0), fR=(0.05, -0.08, 0)))
    sag = R.st(sag, xp=D0["xp"], xd=D0["xd"], xn=D0["xn"], oR=0.8)
    end = R.st(sag, hp=(0.02, -0.26, -0.25), hr=(-84, 4, 14), tr=(-8, 0, 6), hd=(-16, 0, 40), look=0, jaw=16, cR=(8, -4), cL=(6, -4),
               piv=0, aR=(-65, 0, -35), aL=(-55, 0, 30), kR=(0.9, 1, 0.2), kL=(-0.8, 1, 0.3), eR=(0.2, -0.8, -0.1), eL=(-0.4, -0.8, -0.1), oR=1, oL=1, kf=0.35, kz=-4)
    limbs = dict(feet={"R": (0.13, 0.25, 0.1), "L": (-0.12, 0.21, 0.1)}, hands={"R": (0.32, -0.14, 0.085), "L": (-0.32, 0.1, 0.085)})
    end = settle(R, hull, lie(R, end, **limbs), ("chest", "spine", "hips"), 0.02, keys_=())
    end = rest_on(R, hull, end, "hd", 0, ("head", "knot2", "knot3"), -40, 10, 0.0)
    end = lie(R, end, **limbs)
    land = dict(xp=(0.64, -0.1, 0.045), xd=(0.35, 0.94, 0), xn=(0.94, -0.35, 0))
    fallm = R.mix(sag, end, 0.45)
    fallm = R.st(fallm, tr=(10, 4, 6), hd=(10, 5, 20))
    bounce_ = R.add(R.st(end), hp=(0, 0, 0.03), tr=(8, 0, 0), hd=(14, 0, 0), fR=(0, 0, 0.06), fL=(0, 0, 0.04), hR=(0, 0, 0.08), hL=(0, 0, 0.06))
    dt = R.track((0, D0), (0.13, reel, "o"), (0.40, sag), (0.52, fallm, "i"), (0.64, end, "l"), (0.72, bounce_, "o"), (0.82, end, "i"), (1.0, end))

    def death(t):
        s = dt(t)
        # the axe leaves the hand at the stagger and clatters down
        u = lin(t, 0.16, 0.5)
        if t > 0.16:
            s["drop"] = 1.0
            p0 = reel["hR"]
            s["xp"] = lerp(p0, V(land["xp"]), u) + V(0, 0, 0.12 * math.sin(math.pi * u) + 0.03 * abs(wobble(t, 0.5, 4, 12)))
            M = slerp(basis(reel["dR"], reel["nR"]), basis(land["xd"], land["xn"]), ease(u))
            s["xd"], s["xn"] = M[:, 2], M[:, 1]
        s["kn"] = s["kn"] + V(-15 * bump(t, 0, 0.15, 0.4) + 15 * wobble(t, 0.64, 3, 8), 0, 0)
        return s
    R.clip("death", 1.5, death, land=0.64)
