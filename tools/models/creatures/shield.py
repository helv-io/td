"""Shield-bearer: an orc in an iron cap behind a tall plank tower shield
painted with a gold crescent, a short broad blade in his right hand."""
from kit import *
from kit.brutes import *

PAL = dict(base="#62802a", dark="#33441c", light="#90a43c", warm="#94783a")
SW, SH, BOW = 0.24, 0.37, 0.06     # half width, half height and bow of the shield
FACE = 0.1                         # from the grip to the face of the shield
LIFT = 0.06                        # the grip sits this far above the middle


def board(u, v, out=0.0):
    """Point on the shield face; u across, v up, both 0..1."""
    x = (u * 2 - 1)
    # arched top, shallow point below
    top = SH - 0.06 * x * x
    bot = -SH + 0.07 * abs(x) ** 1.5
    w = SW * (0.94 + 0.06 * v)
    return V(x * w, FACE - BOW * x * x + out, lerp(bot, top, v) - LIFT)


def horn(x, z, a, b, c, w):
    """Signed distance to a tapered stroke curving from a through b to c."""
    a, b, c = (np.array(p, float) for p in (a, b, c))
    ts = np.linspace(0, 1, 9)
    P = [(1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c for t in ts]
    d = np.full(np.shape(x), 9.0)
    for i in range(8):
        p, q = P[i], P[i + 1] - P[i]
        u = np.clip(((x - p[0]) * q[0] + (z - p[1]) * q[1]) / (q @ q), 0, 1)
        r = w * (1 - (i + u) / 8) ** 0.75
        d = np.minimum(d, np.hypot(x - p[0] - u * q[0], z - p[1] - u * q[1]) - r)
    return d


def emblem(x, z):
    """Signed distances to the gold crescent and the ivory horns in it."""
    z = z * 0.8
    gold = crescent(x, z + 0.01, 0.185, 0.15, 0.1)
    ax = np.abs(x)
    side = horn(ax, z, (0.09, -0.07), (0.16, -0.01), (0.125, 0.08), 0.025)
    fork = horn(ax, z, (0.0, -0.1), (0.058, -0.095), (0.048, 0.005), 0.026)
    return gold, np.minimum(side, fork)


def tower_shield(m, bone, F, g):
    loc = local(F, g)
    put = lambda mesh, mat, **kw: m.add(mesh.xf(F, g), bone, mat, **kw)

    def planks(q):
        x = (q[:, 0] + SW) / (2 * SW) * 5
        i = np.floor(x)
        f = x - i
        s = np.c_[q[:, 0] * 1.0 + i * 3.1, q[:, 1] * 0, q[:, 2] * 0.1]
        w = fbm(s, 40, 2, 3)
        tone = (np.sin(i * 12.9898) * 43758.5) % 1
        c = grad3("#3e2a1a", "#6a4a2c", "#8e6a44", 0.3 + 0.25 * tone + 0.3 * (np.sin(w * 26) * 0.5) + (fbm(s, 12, 2, 8) - 0.5) * 0.8)
        return mix(c, "#24170e", sstep(0.07, 0.02, np.minimum(f, 1 - f)) * 0.9)

    def front(t):
        q = loc(t)
        c = planks(q)
        gold, ivory = emblem(q[:, 0], q[:, 2] + LIFT + 0.01)
        wear = 0.82 + 0.25 * fbm(q, 25, 2, 4)
        c = mix(c, "#2a1a0c", sstep(0.008, 0.002, gold) * 0.6)
        c = mix(c, mix("#b87a10", "#e0a828", sstep(-0.2, 0.2, q[:, 2])) * wear[:, None], sstep(0.003, -0.003, gold))
        c = mix(c, "#3a2410", sstep(0.01, 0.004, ivory) * 0.85)
        return mix(c, mix("#c8b088", "#f0e2c0", sstep(-0.15, 0.1, q[:, 2])) * wear[:, None], sstep(0.003, -0.003, ivory))
    fr, rest = curved(board, 8, 4, 0.04)
    put(fr, Mat(front, "wood", pattern="none"), texel=2.2)
    put(rest, Mat(lambda t: planks(loc(t)) * 0.8, "wood", pattern="none"), texel=0.6)

    # wooden rails and iron brackets
    rail = Mat(lambda t: planks(loc(t)[:, [2, 1, 0]]) * 1.15, "wood", pattern="none")
    for v0, v1 in ((0.9, 0.985), (0.015, 0.1)):
        a, b = curved(lambda u, v: board(lerp(0.02, 0.98, u), lerp(v0, v1, v), 0.012), 6, 1, 0.014)
        put(join([a, b]), rail, texel=0.7)
    br = []
    for uc in (0.095, 0.5, 0.905):
        for vc, hv in ((0.935, 0.075), (0.065, 0.075)):
            hu = 0.105 if uc != 0.5 else 0.085
            a, b = curved(lambda u, v: board(uc + (u * 2 - 1) * hu, vc + (v * 2 - 1) * hv, 0.024), 2, 1, 0.03)
            br += [a, b]
    put(join(br), armor(edge=0.14, rivets=[(0.5, 0.5)], rr=0.16), texel=1.2)
    # battens and grip on the back
    back = hide("#4a3020", "#261810", "#74503a")
    ms = [brick((0, FACE - 0.075, z), (SW * 0.8, 0.018, 0.03)) for z in (-0.2 - LIFT, 0.2 - LIFT)]
    ms.append(brick((0, 0.0, 0), (0.018, 0.018, 0.09)))
    ms += [brick((0, 0.025, z), (0.02, 0.03, 0.015)) for z in (-0.09, 0.09)]
    put(join(ms), back, texel=0.6)


def short_blade(R):
    loc = R.prop("R", haft=(0.3, 1, 0.2))
    R.slip["R"], R.give["R"] = 180, 50
    fe = iron("#4e4844", "#262222", "#a09484")
    R.mount("R", lathe2([(0.022, -0.17), (0.024, 0.0), (0.024, 0.16)], 6), wrapped("#5e3e26", loc=loc, f=30))
    R.mount("R", lathe2([(0.01, -0.22), (0.036, -0.205), (0.036, -0.175), (0.022, -0.16)], 6, sharp=40), fe)
    # crescent guard
    gd = [(0, -0.09, 0.17), (0, -0.05, 0.135), (0, 0, 0.125), (0, 0.05, 0.135), (0, 0.09, 0.17)]
    R.mount("R", sweep(gd, [(0.008, 0.008), (0.022, 0.02), (0.03, 0.026), (0.022, 0.02), (0.008, 0.008)], 4, phase=45, sharp=40, cap0=False, cap1=False), fe)
    R.mount("R", lathe2([(0.026, 0.13), (0.03, 0.16), (0.022, 0.2)], 6, sharp=40), fe)

    def steel(t, c):
        return mix(mix(c, "#2a2626", sstep(0.25, 0.0, t.u) * 0.6), "#b4aa9c", sstep(0.55, 0.95, t.u) * 0.8)
    st = Mat("#5e5854", "metal", dark="#302c2c", light="#8e847c", metal=0.5, gloss=0.55, over=steel)
    R.mount("R", lens_blade([(0.18, 0.028, 0.02), (0.235, 0.1, 0.026), (0.285, 0.082, 0.024), (0.48, 0.002, 0.002)]), st, texel=1.5)


def build():
    m = Model("shield", unit=1.0, tex=512)
    R = orc_rig(m, k=0.97, wide=0.95)
    skin = orc_skin(R, PAL)
    S = orc_body(R, skin, 1000)
    orc_head(R, skin, 520, tusk=1.2, eye_c="#f0e0b0", scowl=1.1, ears=1.25, pal=PAL, gape=1.3)
    short_blade(R)
    orc_fists(R, PAL)
    strapm = stitched("#64422a", "#30200f", "#a88458", n=40)
    brass = iron("#7a6444", "#3e3020", "#c0a878", metal=0.45)

    # iron cap
    H, hs = R.Hd, R.hs
    c = H(0, 0.008, 0.052)
    tilt = rotm(-6)
    prof = [(0.112, -0.012), (0.13, -0.008), (0.13, 0.022), (0.12, 0.028), (0.108, 0.07), (0.075, 0.108), (0.004, 0.128)]

    def cap(t, col):
        q = ((t.p - c) @ tilt) / hs
        a = np.arctan2(q[:, 1], q[:, 0])
        col = col * (0.85 + 0.3 * fbm(t.p, 12, 2, 3))[:, None]
        col = mix(col, "#242020", sstep(0.006, 0.0, np.abs(q[:, 2] - 0.03)) * 0.8)
        col = mix(col, "#9c9084", sstep(0.026, 0.018, q[:, 2]) * 0.6)
        k = (a / (2 * np.pi) * 10) % 1 - 0.5
        d = np.hypot(k * 0.075, q[:, 2] - 0.012)
        return mix(col, "#c0b4a4", sstep(0.009, 0.005, d))
    capm = Mat("#4e4946", "metal", dark="#262222", light="#9c9084", metal=0.4, gloss=0.5, amount=0.55, over=cap)
    m.add(lathe2([(r * hs, z * hs) for r, z in prof], 12, sy=1.12, sharp=50).xf(tilt, c), "head", capm, texel=1.4)
    half = [(0.131, -0.006), (0.131, 0.022), (0.119, 0.034), (0.108, 0.07), (0.075, 0.108)]
    path = [(r, z) for r, z in half] + [(0, 0.128)] + [(-r, z) for r, z in half[::-1]]
    ridge = [V(0, r * 1.12, z) * hs for r, z in path]
    rn = [norm(V(0, r, max(z - 0.01, 0.0) * 1.1 + 1e-3)) for r, z in path]
    m.add(ribbon(ridge, rn, 0.018 * hs, 0.01 * hs, sink=0.01).xf(tilt, c), "head", iron("#6a625c", light="#b8ac9c"))
    m.add(gem((0, 0, 0.142 * hs), 0.018 * hs, 6, 3).xf(tilt, c), "head", iron("#6a625c"))
    cheek_straps(R, strapm, z=0.05, L=0.14)

    pauldron(R, "R", armor(rivets=[(0.3, 0.55), (0.5, 0.6), (0.7, 0.55)], aspect=2.0, rr=0.08), r=0.15, follow=0.6, under=armor("#443f3c", aspect=3, edge=0.18))
    bracer(R, "R", Mat("#64422a", "leather", dark="#30200f", light="#94704a", pattern="bands", scale=40, axis=R.wr - R.el), a=0.4, flare=0.006)
    bracer(R, "L", armor(rims="v", aspect=5, edge=0.14), a=0.4)
    harness(R, strapm, buckle=brass, cross=False)
    front = girth(R, 0.445 * R.k, 0.07, stitched("#5a3a24", "#2c1a10", "#9a744c", n=50, edge=0.15))
    skull_buckle(m, front + V(0, 0.02, -0.005), 0.052, "hips")
    kilt(R, 0.43 * R.k, 0.19, shag("#5e2414", "#86381c", "#62261a"), shag("#40261a", "#5e3a26", "#44301e", seed=3), n=8, nu=4)
    S.paint(lambda t: sstep(0.44, 0.42, t.z) * sstep(0.29, 0.33, t.z) * (np.abs(t.x) < 0.3), "#3e1c12")
    boot(R, hide("#56382a", "#2c1c16", "#805a44"), "#2a1c14", cuffm=hide("#6a462a"))

    # the shield rides its own bone; parked aside at rest to keep its shadow off the body
    g0 = V(-0.9, 0.1, 0.5)
    F0 = np.eye(3)
    m.bone("shield", "chest", g0, g0 + V(0, 0, 0.2))
    tower_shield(m, "shield", F0, g0)
    R.base.update(sp=V(0, 0.4, 0.45), sr=V(0, 0, 0), sfree=0.0)
    R.give["L"] = 45

    def shield_at(p, s):
        """World placement of the shield: sp and sr in a frame that follows
        the hips' travel and part of the body's turn."""
        if "sM" in s:
            return s["sq"], s["sM"]
        G = p.grot("chest")
        Gh = slerp(np.eye(3), G, 0.3)
        d = p.where("chest") - R.chest
        pos = R.chest + d * [1, 1, 0.5] + Gh @ (s["sp"] - R.chest)
        pos[2] = max(pos[2], SH + LIFT + 0.02)
        return pos, Gh @ rotm(*s["sr"])
    R.shield_at = shield_at
    arms0 = R.arms

    def arms(p, s):
        pos, M = shield_at(p, s)
        if s["sfree"] < 1:
            hp_, hM, e = R.target(s, "L", R.frame_of(p))
            f = 1 - s["sfree"]
            # the left fist closes round the upright grip, knuckles forward
            hold = basis(M[:, 2], M[:, 0] * 0.6 + M[:, 1] * 0.8)
            hM = slerp(hM, hold, f)
            s = dict(s, hL=lerp(hp_, pos, f), dL=hM[:, 2], nL=hM[:, 1], eL=e, wL=1.0, oL=s["oL"] * (1 - f))
        arms0(p, s)
        p.place("shield", pos, M)
    R.arms = arms
    moves(R)
    return m


def moves(R):
    m = R.m
    carry = lambda a=0.0, y=0.0: swing(10 + a, 0, -8 + y, 40)
    d0, e0 = carry()
    R.base = R.st(hp=(0, 0, -0.05), hr=(4, 0, -16), tr=(10, 0, -10), hd=(-6, 0, 14), look=0.6,
                  fR=(0.03, -0.1, 0), fL=(0.0, 0.1, 0), aR=(0, 0, -30), aL=(0, 0, 0), kR=(0.5, 1, 0.1), kL=(-0.3, 1, 0.1),
                  hR=(0.34, 0.1, 0.46), dR=d0, nR=e0, eR=(0.6, -0.8, -0.2), cL=(0, 15),
                  sp=(-0.23, 0.33, 0.47), sr=(-5, 0, 22), eL=(-0.8, -0.2, -0.6), oL=1)

    def idle(t):
        s = R.st()
        b = wave(t, 0, 2)
        peek = bump(t, 0.3, 0.45, 0.7)
        R.add(s, hp=(0.01 * wave(t), 0, -0.007 * b), tr=(2 * b, 3 * peek, -4 * peek), hd=(1.5 * wave(t, 0.1, 2), 6 * peek, -10 * peek + 6 * wave(t)),
              jaw=4 * max(b, 0) + 8 * peek, cR=(3 * b, 0), cL=(3 * b, 0),
              sp=(-0.03 * peek, 0, 0.008 * b - 0.01 * peek), sr=(1.5 * b, 0, 8 * peek), hR=(0, 0.02 * wave(t, 0.3), 0.01 * b))
        s["dR"], s["nR"] = carry(4 * wave(t, 0.2), 5 * wave(t, 0.4))
        return s
    R.clip("idle", 3.0, idle, loop=True)
    I0 = idle(0.0)

    # ---- walk: a guarded advance behind the shield
    stride, dur = 0.62, 0.833

    def walk(t):
        s = R.st(hr=(6, 0, -10), tr=(12, 0, -8), hd=(-8, 0, 10), sp=(-0.18, 0.37, 0.47), sr=(-2, 0, 12))
        c = gait(R, s, t, stride, 0.6, 0.06, width=0.02, ahead=0.0, yaw=8, heel=-8, push=18, hang=0.5, peak=0.5)
        hitp = thud((t * 2) % 1, 0.15, 3.0)
        late = thud((t * 2 - 0.12) % 1, 0.18, 3.0)
        sway = math.sin(2 * math.pi * t - 0.3)
        R.add(s, hp=(0.025 * sway, 0, -0.025 - 0.022 * hitp), hr=(0, -3 * sway, 7 * c), tr=(3 * hitp, 5 * sway, -8 * c),
              hd=(3 * late, -2 * sway, 0), jaw=3 * late, sp=(0.01 * sway, 0.01 * c, -0.015 * late), sr=(2.5 * late, 2 * sway, 3 * c),
              ks=(-4 * sway, -4), kz=3 * hitp, cR=(3 * hitp, -5 * c))
        s["hR"] = V(0.35, 0.12 - 0.06 * c, 0.46 - 0.015 * late)
        s["dR"], s["nR"] = carry(-5 * c - 4 * late)
        return s
    R.clip("walk", dur, walk, loop=True, stride=stride)

    # ---- attack: draw the shield aside and stab past it
    W0 = R.to_world(I0, "R")

    def stab(s, d, f, aim, **kw):
        s = R.st(s, **kw)
        return R.st(s, hR=out_from(R, s, "R", d, f), dR=norm(aim), nR=norm(np.cross(aim, (0, 0, 1))) * 0.8 + V(0, 0, -1.0))
    wind = stab(R.st(W0, hp=(0.02, -0.07, -0.07), hr=(2, 0, -26), tr=(4, 4, -24), hd=(-4, 0, 26), jaw=14, cR=(8, -14),
                     sp=(-0.24, 0.36, 0.5), sr=(-8, 0, 26), eR=(0.6, -0.7, 0.2)), (0.6, -0.3, -0.6), 0.7, (-0.1, 1, 0.12))
    wind2 = stab(R.add(R.st(wind), tr=(-2, 0, -4), hp=(0, -0.01, 0)), (0.6, -0.4, -0.55), 0.7, (-0.1, 1, 0.12))
    hit = stab(R.st(W0, hp=(-0.01, 0.08, -0.09), hr=(6, 0, 12), tr=(14, -4, 22), hd=(-8, 0, -16), jaw=20, cR=(6, 22), cL=(0, 0),
                    fL=(0.0, 0.19, 0), fR=(0.03, -0.08, 0), aR=(20, 0, -25), sp=(-0.31, 0.22, 0.48), sr=(-6, -6, 45), eR=(0.8, -0.2, -0.6)),
               (-0.25, 1, -0.12), 0.84, (-0.12, 1, 0.05))
    after = stab(R.add(R.st(hit), hp=(0, 0.01, -0.01), tr=(3, 0, 3), jaw=-8), (-0.3, 1, -0.15), 0.87, (-0.15, 1, 0.0))
    mid = stab(R.mix(wind2, hit, 0.4), (0.4, 0.6, -0.6), 0.75, (-0.1, 1, 0.08))
    pull = stab(R.mix(after, W0, 0.45), (0.3, 0.6, -0.6), 0.7, (-0.05, 1, 0.1))
    pull = R.add(pull, fL=(0, 0, 0.04))
    tr_ = R.track((0, W0), (0.24, wind, "o"), (0.29, wind2, "l"), (0.36, mid, "i"), (0.42, hit, "l"), (0.5, after, "o"), (0.62, after), (0.8, pull), (1.0, W0))

    def attack(t):
        s = tr_(t)
        s["fL"] = s["fL"] + V(0, 0, 0.05 * math.sin(math.pi * lin(t, 0.31, 0.42)))
        s["kz"] = 6 * bump(t, 0.4, 0.48, 0.75)
        return s
    R.clip("attack", 0.875, attack, hit=0.42)

    # ---- hit: rock back, then brace hard behind the shield
    def hitf(t):
        a = snap(t, 0, 0.15, 2) * (1 - seg(t, 0.15, 0.42))
        b = seg(t, 0.08, 0.3) * (1 - seg(t, 0.55, 1.0))
        sh = wobble(t, 0.05, 6, 6) * (1 - t)
        s = R.add(R.st(I0), tr=(-12 * a + 12 * b, 0, -8 * a - 6 * b), hd=(-12 * a + 14 * b, 0, 6 * b), look=-0.5 * max(a, b), jaw=14 * a + 6 * b,
                  cR=(10 * a + 14 * b, 6 * b), cL=(10 * a + 16 * b, 10 * b),
                  sp=(0.13 * b, -0.06 * a + 0.03 * b, 0.03 * a + 0.08 * b), sr=(-14 * a + 6 * b + 4 * sh, 5 * sh, -16 * b),
                  hR=(0.0, -0.06 * a - 0.02 * b, 0.06 * a + 0.02 * b))
        s["dR"], s["nR"] = carry(4 * wave(0, 0.2) + 20 * a + 10 * b, 5 * wave(0, 0.4))
        return s
    R.clip("hit", 0.5, hitf)

    # ---- death: the guard breaks and he topples backward
    hull = Hull(m, skip=("prop.R", "shield"))
    p0 = R.solved(I0)
    sp0, sM0 = R.shield_at(p0, I0)
    D0 = R.to_world(R.st(W0, xp=W0["hR"], xd=W0["xd"], xn=W0["nR"]), "L")
    D0 = R.st(D0, hL=sp0, dL=sM0[:, 2], nL=norm(sM0[:, 0] * 0.6 + sM0[:, 1] * 0.8))
    reel = R.st(D0, hp=(0, -0.07, -0.04), hr=(-6, 0, -6), tr=(-18, -6, 10), hd=(-22, -8, 0), look=0, jaw=22, cR=(15, 0), cL=(15, 0), sfree=1)
    reel = lie(R, reel, hands={"R": (0.2, 0.05, 0.68), "L": (-0.2, 0.15, 0.66)})
    sag = R.st(reel, hp=(0, -0.12, -0.17), hr=(-12, -4, 0), tr=(20, -6, 4), hd=(22, -10, -10), jaw=14, cR=(-6, 6), cL=(-6, 6), oR=1, fR=(0.05, -0.1, 0), fL=(-0.04, 0.04, 0))
    sag = lie(R, sag, hands={"R": (0.14, 0.15, 0.25), "L": (-0.14, 0.15, 0.25)})
    end = R.st(sag, hp=(-0.02, -0.28, -0.25), hr=(-84, -4, -12), tr=(-8, 0, -6), hd=(-16, 0, -35), jaw=16, cR=(6, -4), cL=(8, -4),
               piv=0, aR=(-55, 0, -30), aL=(-65, 0, 35), kR=(0.8, 1, 0.3), kL=(-0.9, 1, 0.2), eR=(0.4, -0.8, -0.1), eL=(-0.2, -0.8, -0.1), kf=0.35)
    limbs = dict(feet={"R": (0.12, 0.21, 0.1), "L": (-0.13, 0.25, 0.1)}, hands={"R": (0.32, 0.08, 0.085), "L": (-0.3, -0.16, 0.085)})
    end = settle(R, hull, lie(R, end, **limbs), ("chest", "spine", "hips"), 0.02, keys_=())
    end = rest_on(R, hull, end, "hd", 0, ("head",), -40, 10, 0.01)
    end = lie(R, end, **limbs)
    fallm = R.st(R.mix(sag, end, 0.45), tr=(10, -4, 0), hd=(10, -5, -15))
    bnc = R.add(R.st(end), hp=(0, 0, 0.03), tr=(8, 0, 0), hd=(14, 0, 0), fR=(0, 0, 0.05), fL=(0, 0, 0.06), hR=(0, 0, 0.07), hL=(0, 0, 0.07))
    dt = R.track((0, D0), (0.15, reel, "o"), (0.38, sag), (0.5, fallm, "i"), (0.62, end, "l"), (0.7, bnc, "o"), (0.8, end, "i"), (1.0, end))
    land, lend = V(0.62, -0.2, 0.04), basis((0.7, 0.7, 0), (-0.7, 0.7, 0))
    M0 = basis(W0["dR"], W0["nR"])

    def death(t):
        s = dt(t)
        s["sfree"] = seg(t, 0.0, 0.16)
        # the shield tips over its lower edge and slaps down face first
        u = fall(t, 0.06, 0.46)
        edge = V(0, FACE, -SH - LIFT + 0.03)
        e0w = sp0 + sM0 @ edge
        e1w = V(e0w[0] - 0.15, e0w[1] - 0.05, 0.03)
        Mf = rotm(0, 0, 28) @ rotm(90)
        M = slerp(sM0, Mf, u)
        ew = lerp(e0w, e1w, ease(u * 1.5))
        s = dict(s, sM=M, sq=ew - M @ edge + V(0, 0, 0.025 * abs(wobble(t, 0.46, 4, 12))))
        if t > 0.15:
            v = lin(t, 0.15, 0.45)
            s["drop"] = 1.0
            s["xp"] = lerp(reel["hR"], land, v) + V(0, 0, 0.1 * math.sin(math.pi * v) + 0.03 * abs(wobble(t, 0.45, 4, 12)))
            M = slerp(M0, lend, ease(v))
            s["xd"], s["xn"] = M[:, 2], M[:, 1]
        return s
    R.clip("death", 1.5, death, land=0.62)
