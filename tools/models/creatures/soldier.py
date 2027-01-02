"""Footman: kettle helm, mail shirt, blue tabard, sword and round shield."""
from kit.allies import *


def build():
    m = Model("soldier", unit=1.0, tex=512)
    S = Soldier(m, hip=0.34, hipw=0.09, chest=0.50, neck=0.62, head=0.65, top=1.0, shw=0.175, shz=0.575,
                arm=(0.15, 0.145), spread=40, lean=0.01, ankle=0.075, foot=0.11, stance=0.015, hand=0.048)

    BLUE, BLUE_D, BLUE_L, TRIM = "#2a52a4", "#172a62", "#4f7cc8", "#c09238"
    blue = cloth(BLUE, BLUE_D, BLUE_L, amount=0.55)
    chain = mail("#6c6e74", "#34343e", "#a8aab0", 40)
    tan = cloth("#b08450", "#74502e", "#d0a470")
    hide = leather("#74492a", "#462a18", "#9c7044")
    dark = leather("#52321e", "#301c10", "#7a5232")
    SKIN = "#d8986a"
    skin = Mat(SKIN, "skin", amount=0.25, dark="#a85c40")
    brass = gold("#a87a30")
    iron = steel("#62646c", "#383a44", "#989aa2", metal=0.5, gloss=0.5)

    # ---- torso: mail shirt under a tabard
    F = Form([(0.26, 0.11, 0.09, 0.09, 0.0),
              (0.31, 0.15, 0.115, 0.115, 0.0),
              (0.41, 0.145, 0.12, 0.11, 0.005),
              (0.49, 0.165, 0.14, 0.122, 0.012),
              (0.555, 0.178, 0.138, 0.125, 0.012),
              (0.61, 0.16, 0.115, 0.112, 0.012),
              (0.645, 0.10, 0.09, 0.09, 0.015),
              (0.70, 0.07, 0.068, 0.068, 0.02)], n=2.6)

    def tab_d(t):
        # signed distance into the tabard (negative inside)
        x, y, z = np.abs(t.x), t.y, t.z
        # scoop neckline in front, shallower behind; armholes at the sides
        neck = np.where(y > 0.012, 0.598 + 0.09 * (x / 0.1) ** 2.5, 0.628 + 0.06 * (x / 0.1) ** 2.5)
        side = 0.132 + np.maximum(0.55 - z, 0) ** 2 * 25 - x
        return np.maximum(z - neck, -side)
    tabard = shade(blue, lambda t, c: c * (0.78 + 0.32 * sstep(0.42, 0.6, t.z) - 0.3 * sstep(-0.04, -0.015, tab_d(t)))[:, None])
    trim = Mat(TRIM, "cloth", amount=0.3, gloss=0.4, metal=0.3)
    S.add(F.mesh([0.27, 0.31, 0.37, 0.42, 0.47, 0.515, 0.555, 0.59, 0.62, 0.65, 0.70], 14, cap0=(0, 0, 0.255)), S.torso_w,
          (chain, [(lambda t: fill(tab_d(t), 0.003), tabard), (lambda t: fill(np.abs(tab_d(t) + 0.009) - 0.010, 0.003), trim)]), texel=1.4)
    # mail collar
    S.add(F.mesh([0.632, 0.642, 0.67, 0.70], 12, [-0.004, 0.012, 0.016, 0.004], zf=lambda a, i, z: z - 0.012 * max(0, math.cos(a))), "chest", chain)

    # belt
    S.add(band(F, 0.395, 0.445, 0.018, 0.018, 14), S.torso_w, shade(dark, lambda t, c: c * (0.8 + 0.3 * np.sin(t.v * 3.14))[:, None]))
    buckle(S, F.front(0, 0.42, 0.02), (0, 1, 0), 0.034, 0.03, brass)

    # tabard skirt over a mail skirt
    S.group("skirt")

    def mailw(P):
        v = sstep(0.40, 0.27, P[:, 2]) * 0.7
        r = sstep(-0.07, 0.07, P[:, 0])
        return {"hips": 1 - v, "thigh.R": v * r, "thigh.L": v * (1 - r)}
    S.add(panel(F, -180, 180, 0.40, 0.155, 0.04, 0.004, 14, 2), mailw, chain)
    skc = shade(blue, lambda t, c: c * (0.8 + 0.25 * t.v)[:, None])
    for nm, a0, a1, dr, L, nu in (("skFR", 3, 62, "FR", 0.135, 4), ("skFL", -62, -3, "FL", 0.135, 4), ("skB", 118, 242, "B", 0.14, 6),
                                  ("skR", 66, 114, "R", 0.12, 3), ("skL", -114, -66, "L", 0.12, 3)):
        pm = panel(F, a0, a1, 0.405, L, 0.05, 0.014, nu, 3, hem=lambda u: 1 - 0.08 * abs(u * 2 - 1) ** 2, bulge=0.006)
        wd = math.radians(a1 - a0) * 0.17
        S.add(pm, hang(S, pm, nm, dr, 0.405, L), trimmed(skc, TRIM, 0.018 / wd, wv=0.02 / L), texel=1.2)

    # ---- legs
    S.group("legs")
    Lg = S.legL
    Lg.prof = [(-0.3, 0.068, 0.072), (0.2, 0.076, 0.08), (0.9, 0.062, 0.064), (1.2, 0.058, 0.06)]
    S.add(Lg.mesh([-0.3, 0.2, 0.6, 0.9, 1.1, 1.3], 8), S.leg_w(), tan, sym=True)
    Lb = Limb(Lg.J, prof=[(0.95, 0.07, 0.072), (1.3, 0.064, 0.066), (1.8, 0.058, 0.062), (2.15, 0.062, 0.068)])
    S.add(Lb.mesh([1.1, 1.5, 2.15], 8), "shin.R", hide, sym=True)
    S.add(Lb.mesh([1.0, 1.02, 1.32, 1.36], 8, [-0.012, 0.012, 0.01, -0.006], crease=(1, 2)), "shin.R", dark, sym=True)
    S.add(boot(S, 0.066, 0.145, 0.095), "foot.R", soled(hide), sym=True)

    # ---- arms
    S.group("arms")
    A = S.armL
    A.prof = [(-0.25, 0.055, 0.055), (0.1, 0.064, 0.064), (0.9, 0.052, 0.052), (1.3, 0.052, 0.052), (2.05, 0.042, 0.042)]
    S.add(A.mesh([0.4, 0.8, 1.0, 1.2, 1.5, 2.05], 8), S.arm_w(), tan, sym=True)
    S.add(A.mesh([-0.3, 0.0, 0.3, 0.62, 0.66], 8, [0.0, 0.012, 0.012, 0.016, 0.0], cap0=-0.42, crease=(3,)), S.arm_w(), chain, sym=True)
    S.add(A.mesh([1.3, 1.33, 1.95, 2.0], 8, [-0.004, 0.011, 0.011, -0.004], crease=(1, 2)), "fore.R",
          shade(hide, lambda t, c: c * (1 - 0.4 * line((t.v * 4) % 1 - 0.5, 0.06, 0.05))[:, None]), sym=True)

    # ---- head
    S.group("head")
    H = Head(S, (0, 0.03, 0.785), 0.142, jaw=1.05)
    hairc = "#4a2e1c"
    S.add(H.mesh(top=0.45), "head", face_mat(H, SKIN, hair=hairc, hairline=0.6, side=0.6, angry=0.6), texel=2.5)
    nose(H, skin)
    brows(H, Mat(hairc, "matte"), angry=0.8)
    ears(H, skin)
    # chin strap
    sp = [H.a(d, z, 0.02) for d, z in ((86, 0.35), (82, -0.1), (78, -0.45), (70, -0.72), (50, -0.88), (0, -0.95))]
    sp = sp + [q * MX for q in sp[-2::-1]]
    S.add(ribbon(sp, 0.008, [norm(q - H.c) for q in sp], lift=0.004), "head", dark)
    # locks of hair at the temples and nape
    hm = Mat(hairc, "fur", amount=0.5)
    S.add(tuft(H.a(68, 0.4, -0.04), H.a(72, -0.15, 0.03), 0.03, 0.012, side=H.a(70, 0) - H.c, n=3), "head", hm, sym=True)
    for d in (130, 155, 180, 205, 230):
        S.add(tuft(H.a(d, 0.3, -0.04), H.a(d + 5, -0.62, 0.07), 0.05, 0.018, bend=(H.a(d, 0) - H.c) * 0.08, side=H.a(d, 0) - H.c, n=4), "head", hm)

    # kettle helm
    S.group("helm")
    hc = H.p(0, -0.03, 0.38)
    R = 0.158
    prof = [(R * 0.93, -0.01), (R * 1.25, -0.028), (R * 1.29, -0.014), (R * 1.05, 0.012), (R * 1.02, 0.03),
            (R * 1.0, 0.072), (R * 0.92, 0.115), (R * 0.72, 0.152), (R * 0.40, 0.174)]
    helm = lathe2(prof, 16, cap1=(0, 0, 0.181), crease=(1, 2, 3))

    def hp(t, c):
        a = np.arctan2(t.x, t.y)
        c = c * (0.85 + 0.2 * sstep(0.0, 0.16, t.z))[:, None]
        c = c * (1 - 0.45 * line(t.z - 0.072, 0.003, 0.003))[:, None]
        k = (a / TAU * 10) % 1 - 0.5
        c = rivets(c, k * TAU * R / 10, t.z, [(0, 0.05)], 0.01, "#b8b8b8", "#2a2a30")
        return c * np.where(t.n[:, 2] < -0.5, 0.55, 1.0)[:, None]
    S.add(helm, "head", shade(iron, hp), M=rotm(-9), t=hc, texel=1.4)

    # ---- gear
    S.group("gear")
    S.wield("R")
    hand(S, "R", 0.055, skin, "#8a4a30")
    sword(S, "R", L=0.46, w=0.046, th=0.016, grip=0.07, guard=0.105, hilt=brass)
    S.carry("L", off=0.07)
    mitt(S, "L", 0.052, skin, "#8a4a30")
    SR = 0.2

    def face(t, c):
        x, z = t.x, t.z
        pl = (x + 0.5) / 0.065
        c = c * (0.9 + 0.15 * ((np.floor(pl) * 0.618) % 1))[:, None]
        c = c * (1 - 0.5 * line(pl % 1 - 0.5, 0.03, 0.03))[:, None]
        r = np.hypot(x, z)
        c = c * (0.75 + 0.35 * sstep(-0.2, 0.15, z) - 0.25 * sstep(0.13, 0.17, r))[:, None]
        return rivets(c, x, z, [(0.12 * math.cos(a), 0.12 * math.sin(a)) for a in np.arange(4) * TAU / 4 + 0.78], 0.008, "#c8a050", "#101c40")

    def rimp(t, c):
        a = np.arctan2(t.x, t.z)
        k = (a / TAU * 12) % 1 - 0.5
        r = np.hypot(t.x, t.z)
        return np.where((t.n[:, 1] > 0.5)[:, None], rivets(c, k * TAU * 0.185 / 12, r, [(0, SR - 0.015)], 0.006, "#f0d080", "#5a3a10"), c)
    round_shield(S, "L", SR, Mat(BLUE, "wood", dark=BLUE_D, light=BLUE_L, amount=0.5, gloss=0.3, over=face), shade(brass, rimp),
                 steel("#8a8c94"), brass)
    straps(S, "L", 0.07)

    animate(S)
    return m


def animate(S):
    idle = K(hip=(0, 0, -0.03), hr=(0, 0, -14), tr=(5, 0, -4), hd=(-5, 0, 8),
             fR=(0.035, -0.07, 0), fL=(-0.02, 0.07, 0), rR=(0, 0, -35), rL=(0, 0, 0),
             R=G((0.27, 0.14, 0.40), (0.1, 0.7, 0.7), (0, 0.7, -0.7), st=0.5),
             L=Sh((-0.22, 0.22, 0.45), (-0.5, 1, 0.08), st=0.6))
    act = Act(S, idle)

    # eager: bouncing on the toes and glancing about
    def breathe(k, t):
        b = wave(t, 0, 2)
        look = keys(t, (0, 0), (0.12, 0), (0.24, 1), (0.42, 1), (0.56, -0.7), (0.74, -0.7), (0.88, 0), (1, 0))
        k = plus(k, hip=(0.006 * wave(t), 0, 0.008 * b), tr=(2 * b, 1.5 * wave(t), 4 * look), hd=(1.5 * wave(t, 0.1, 2), 0, 24 * look))
        k["R"] = moved(k["R"], (0, 0.01 * b, 0.012 * wave(t, 0.1, 2)), (6 * wave(t, 0.2, 2), 0, 0))
        k["L"] = moved(k["L"], (0, 0, 0.01 * wave(t, 0.15, 2)))
        return k
    act.breathe(3.0, breathe)

    # headlong run, sword carried low
    body = K(R=G((0.28, 0.08, 0.44), (0.35, 0.9, -0.2), (0, -0.2, -1), pole=(0.6, -1, -0.3), st=0.7),
             L=Sh((-0.21, 0.24, 0.48), (-0.45, 1, 0.12), st=0.7), hd=(-6, 0, 0))

    def pump(k, t, c, b):
        k["R"] = moved(k["R"], (0, -0.10 * c, -0.025 * c), (10 * c, 0, 0))
        k["L"] = moved(k["L"], (0, 0.04 * c, 0.015 * b), (0, 0, -8 * c))
        return k
    act.run(1.0, 0.5, body, duty=0.34, lift=0.11, drop=0.045, bob=0.028, lean=16, twist=12, arms=pump, reach=0.05)

    # overhead diagonal cut
    hit = 8 / 18
    up = (1, 0.4, 0.0)
    wind = K(idle, hip=(0.01, -0.04, -0.02), hr=(0, 0, -22), tr=(-10, 4, -18), hd=(-4, 0, 6), look=0.85,
             R=via(G((0.33, 0.04, 0.84), (0.35, -0.55, 0.75), (-0.1, 0.8, 0.6), pole=up, st=0.6), (0.6, 0.4, 0.8), (0.06, 0.04, 0)),
             L=Sh((-0.12, 0.27, 0.50), (-0.15, 1, 0.1), st=0.8))
    wind2 = plus(K(wind), tr=(-3, 0, -5), R=(0.01, -0.03, 0.02))
    wind2["R"] = moved(wind2["R"], rot=(-12, 0, 0))
    strike = K(wind, hip=(0, 0.09, -0.06), hr=(0, 0, 8), tr=(16, -4, 18), hd=(-4, 0, 0), fL=(-0.02, 0.16, 0), rR=(18, 0, -30),
               R=via(G((0.12, 0.38, 0.55), (-0.2, 1, 0.12), (-0.3, 0.1, -1), pole=(1, -0.2, -0.6), st=0.7), (0.45, 0.5, 0.9), (0.08, 0.06, 0.06)),
               L=Sh((-0.30, 0.06, 0.46), (-1, 0.35, 0.1), st=0.7))
    follow = K(strike, hip=(0, 0.10, -0.07), tr=(20, -5, 26),
               R=G((0.0, 0.33, 0.44), (-0.6, 0.78, -0.22), (-0.6, -0.5, -0.5), pole=(1, 0, -0.6), st=0.7))
    hold = plus(follow, tr=(-2, 0, -2), R=(0, 0, 0.01))
    act.keyed("attack", 0.75, [(0, idle), (0.22, wind, "o"), (0.30, wind2), (hit, strike, "i"),
                               (0.56, follow, "o"), (0.68, hold), (1, idle)], hit=hit)

    # flinch behind the shield
    flinch = K(idle, tr=(-16, 6, 14), hd=(-14, 8, 16), look=0.0,
               R=G((0.34, 0.04, 0.50), (0.5, 0.5, 0.7), (0, 0.8, -0.6), st=0.3),
               L=Sh((-0.12, 0.26, 0.56), (-0.2, 1, 0.25), st=0.5))
    act.keyed("hit", 0.42, [(0, idle), (0.2, flinch, "O"), (0.35, flinch), (1, idle)])

    # knocked off his feet onto his back
    W0 = to_world(S, idle)
    reel = K(idle, hip=(0, -0.05, -0.03), hr=(-6, 0, -10), tr=(-16, 6, 10), hd=(-12, 8, 10), look=0,
             R=G((0.36, 0.05, 0.64), (0.6, 0.3, 0.7), (0, 1, -0.3)), L=Sh((-0.34, 0.12, 0.58), (-0.8, 0.6, 0.4)),
             fL=(-0.02, 0.12, 0.05), rL=(-20, 0, 0))
    reel = to_world(S, reel)
    sag = to_world(S, K(idle, hip=(0, -0.10, -0.12), hr=(-16, 0, -5), tr=(20, 6, 5), hd=(18, 10, 10), look=0,
                        fR=(0.04, 0.0, 0), fL=(-0.03, 0.14, 0), L=Sh((-0.32, 0.15, 0.44), (-1, 0.4, 0.2))))
    sag["R"] = reach_to(S, sag, "R", (0.16, 0.12, -0.18), pole=(0.6, -0.5, -0.5), like=reel["R"])
    lie = K(hip=(0, -0.24, -0.2), hr=(-84, 0, 8), tr=(4, 0, 6), hd=(22, 0, 30), look=0, calm=1.0, plant=0.0, press=1.0,
            fR=(0.10, -0.04, 0.0), fL=(-0.10, -0.10, 0.0), rR=(-75, 0, -30), rL=(-70, 0, 25), kR=(0.5, 0.2, 1), kL=(0.7, 0.2, 1))
    lie = settle(S, lie, sink=0.025)
    lie["R"] = reach_to(S, lie, "R", (0.25, -0.10, 0), z=0.06, pole=(0.2, 1, 0.5), like=reel["R"])
    lie["L"] = reach_to(S, lie, "L", (-0.26, 0.04, 0), z=0.06, pole=(0.2, -1, 0.5), like=sag["L"])
    tip = plus(mixk(sag, lie, 0.45), hip=(0, 0, 0.04), tr=(-10, 0, 0))
    land = plus(lie, tr=(-4, 0, 0), hd=(-12, 0, 0), fR=(0, 0, 0.07), fL=(0, 0, 0.09))
    land["R"] = moved(lie["R"], (0, 0, 0.08)); land["L"] = moved(lie["L"], (0, 0, 0.08))
    reb = plus(lie, hip=(0, 0, 0.02), tr=(8, 0, 0), hd=(12, 0, -8), fR=(0, 0, 0.03))
    death(act, 1.25, [(0, W0), (0.12, reel, "o"), (0.34, sag), (0.48, tip, "i"), (0.6, land, "l"), (0.7, reb, "o"), (0.84, lie, "i"), (1, lie)],
          0.6, {"R": (0.13, 0.52, (0.62, -0.15), flat_w(150), 0.18),
                "L": (0.36, 0.62, (-0.62, -0.05), facing((0.08, 0.05, 1), (0.3, 1, 0)), 0.06)})
