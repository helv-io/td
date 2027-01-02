"""Paladin: white and gold plate, winged helm, white cape, war hammer and sun shield."""
from kit.allies import *

IVORY, IVORY_D, GILT = "#d6cbb2", "#94866e", "#c48c2c"


def ivory(**kw):
    kw.setdefault("metal", 0.12)
    return Mat(IVORY, "metal", dark=IVORY_D, light="#f4eedc", gloss=0.55, amount=0.35, **kw)


def sun(x, y, r=1.0, stretch=1.0):
    return sd_star(x / r, y / r / stretch, 8, 0.36, 1.0, 0.72, 0.2)


def gilt_sun(c, x, y, r, stretch=1.0):
    c = gild(c, lambda a, b: sun(a, b, r, stretch), x, y, GILT, "#7a4a10", "#f8dc88", e=0.06, aa=0.03, shadow=0.35)
    d = np.hypot(x, y) / r
    c = over(c, "#7a4a10", line(d - 0.3, 0.03, 0.03) * 0.8)
    return over(c, "#fbe6a0", fill(np.hypot(x / r + 0.08, y / r - 0.1) - 0.1, 0.06) * 0.8)


def build():
    m = Model("paladin", unit=1.0, tex=512, height=1.0)
    S = Soldier(m, hip=0.35, hipw=0.098, chest=0.51, neck=0.63, head=0.665, top=1.0, shw=0.195, shz=0.59,
                arm=(0.16, 0.155), spread=40, lean=0.01, ankle=0.08, foot=0.115, stance=0.018, hand=0.052)

    wh = ivory()
    gd = gold("#b8822a", "#70440f", "#ecc060")
    under = Mat("#4a3c34", "leather", dark="#2a201c", light="#6e5c50", amount=0.5)
    glove = leather("#4e3a2c", "#2a1e18", "#7a5e48")
    hide = leather("#7a4c26", "#4a2c14", "#a87444")
    SKIN = "#d49a72"
    skin = Mat(SKIN, "skin", amount=0.25, dark="#a05c44")

    # ---- cuirass
    def keel(P, a, z):
        P = P.copy()
        P[..., 1] += np.maximum(np.cos(a), 0) ** 8 * 0.014 * sstep(0.42, 0.52, z)
        return P
    F = Form([(0.27, 0.115, 0.095, 0.095, 0.0),
              (0.32, 0.16, 0.122, 0.122, 0.0),
              (0.42, 0.155, 0.128, 0.118, 0.005),
              (0.50, 0.185, 0.155, 0.132, 0.012),
              (0.565, 0.198, 0.152, 0.136, 0.012),
              (0.62, 0.175, 0.125, 0.12, 0.012),
              (0.655, 0.105, 0.095, 0.095, 0.015),
              (0.71, 0.072, 0.07, 0.07, 0.02)], n=2.6, warp=keel)

    def edge_d(t):
        # distance inside the breastplate
        x = np.abs(t.x)
        arm = np.hypot((t.z - 0.585) / 0.075, (t.y - 0.012) / 0.085)
        return np.where(x > 0.12, (arm - 1) * 0.08, 1.0)

    def cuir(t, c):
        c = c * (0.82 + 0.25 * sstep(0.44, 0.62, t.z))[:, None]
        x = np.abs(t.x)
        # fauld line above the belt
        c = c * (1 - 0.35 * line(t.z - 0.475 + x * 0.1, 0.003, 0.003))[:, None]
        sel = t.y > 0.05
        if sel.any():
            c[sel] = gilt_sun(c[sel], -t.x[sel], t.z[sel] - 0.545, 0.075)
        return c
    S.add(F.mesh([0.28, 0.32, 0.43, 0.48, 0.525, 0.565, 0.60, 0.63, 0.67], 14, cap0=(0, 0, 0.265)), S.torso_w,
          (shade(wh, cuir), [(lambda t: fill(t.z - 0.40, 0.004), under),
                             (lambda t: fill(np.abs(edge_d(t) - 0.008) - 0.01, 0.003), gd),
                             (lambda t: fill(edge_d(t), 0.003), under),
                             (lambda t: fill(np.abs(t.z - 0.468 + np.abs(t.x) * 0.1) - 0.007, 0.003), gd)]), texel=1.6)
    # gorget
    S.add(F.mesh([0.636, 0.646, 0.70], 10, [-0.004, 0.014, 0.03], crease=(1,),
                 zf=lambda a, i, z: z - 0.016 * max(0, math.cos(a)) ** 2), "chest", gd)

    S.add(band(F, 0.405, 0.455, 0.02, 0.02, 12), S.torso_w, shade(hide, lambda t, c: c * (0.8 + 0.3 * np.sin(t.v * 3.14))[:, None]))
    buckle(S, F.front(0, 0.43, 0.022), (0, 1, 0), 0.038, 0.032, gd)

    # ---- tassets and lappet
    S.group("skirt")
    tas = trimmed(shade(wh, lambda t, c: c * (0.85 + 0.2 * t.v - 0.3 * line(t.v - 0.45, 0.02, 0.02))[:, None]), GILT, 0.1, wv=0.16)
    lap = trimmed(cloth("#d8d0bc", "#9a9080", "#f4f0e4"), GILT, 0.14, wv=0.1)
    for nm, a0, a1, dr, L, nu, pt, mt in (("skF", -17, 17, "F", 0.21, 2, 0.25, lap), ("skB", 155, 205, "B", 0.17, 2, 0.2, lap),
                                          ("skFR", 20, 85, "FR", 0.14, 3, 0.1, tas), ("skFL", -85, -20, "FL", 0.14, 3, 0.1, tas),
                                          ("skR", 90, 150, "R", 0.13, 3, 0.1, tas), ("skL", -150, -90, "L", 0.13, 3, 0.1, tas)):
        pm = panel(F, a0, a1, 0.415, L, 0.06, 0.018, nu, 3 if nu == 2 else 2, hem=lambda u, pt=pt: 1 - pt * abs(u * 2 - 1), bulge=0.01)
        S.add(pm, hang(S, pm, nm, dr, 0.415, L, gain=0.9 if dr == "F" else 0.8), mt, texel=1.1)

    # ---- limbs
    S.group("limbs")
    armored_limbs(S, under, wh, gd, k=1.08, boot_=(0.07, 0.155, 0.1))
    S.group("pads")
    S.pauldron_bones(S.sh + (0.0, 0, 0.02))
    r = 0.125
    pl, tr = pauldron(r, 10, 1, drop=0.6)
    M, at = rotm(0, 30, 0), S.sh + V(0.03, 0, 0.035)
    nrm = norm((0.75, 0.25, 0.6))
    Fr = facing(nrm, (-0.6, 0, 0.8))

    def padp(t, c):
        q = t.p @ Fr
        c = c * (0.85 + 0.2 * sstep(-0.05, 0.09, t.z))[:, None]
        sel = q[:, 1] > 0.04
        if sel.any():
            c[sel] = gilt_sun(c[sel], -q[sel, 0], q[sel, 2] - 0.0, 0.062)
        return c
    S.add(pl, "pad.R", shade(wh, padp), sym=True, M=M, t=at, texel=1.5)
    S.add(tr, "pad.R", gd, sym=True, M=M, t=at)

    # ---- cape
    S.group("cape")

    def capep(t, c):
        c = c * (0.82 + 0.2 * (0.5 + 0.5 * np.cos(t.u * 3 * TAU)) + 0.1 * (0.5 - t.v))[:, None]
        d = np.minimum(np.minimum(t.u, 1 - t.u) / 0.045, (1 - t.v) / 0.05) - 1
        c = c * (1 - 0.25 * line(d - 0.6, 0.2, 0.2))[:, None]
        return over(c, GILT, fill(d, 0.15))
    S.cape = cloak(S, 0.64, 0.17, 0.30, 0.52, 0.14, Mat("#d8cfba", "cloth", dark="#a39884", light="#f4eedc", amount=0.4, over=capep),
                   bones=3, nu=9, nv=5, wrap=0.11, flare=0.13, folds=3, depth=0.022, hem=lambda u: 1 - 0.08 * abs(u * 2 - 1) ** 2)

    # ---- head and winged helm
    S.group("head")
    head(S, skin, SKIN, wh, gd)

    # ---- gear
    S.group("gear")
    S.wield("R")
    hand(S, "R", 0.058, glove, "#1e1612")
    hammer(S, gd)
    S.carry("L", off=0.08)
    mitt(S, "L", 0.056, glove, "#1e1612")
    shield(S, wh, gd)

    animate(S)
    return m


def head(S, skin, SKIN, wh, gd):
    H = Head(S, (0, 0.05, 0.79), 0.138, jaw=1.1, chin=1.05)

    def stern(t, c, x, y, z):
        d = sd_seg(np.abs(x), z, (0.22, -0.38), (0.34, -0.6), 0.012)
        return over(c, "#9a5a40", fill(d, 0.02) * sstep(0.4, 0.6, y) * 0.5)
    # only the face shows beneath the helm
    A = np.radians([-75, -52, -30, -12, 12, 30, 52, 75])
    zs = [-0.94, -0.86, -0.66, -0.38, -0.08, 0.36]
    P = np.array([H.F.pt(A, z * H.s) for z in zs])
    S.add(surf(P, False, cap0=H.p(0, 0.2, -0.98), out=H.c), "head",
          face_mat(H, SKIN, angry=0.8, mouth="frown", eye_r=0.21, iris="#34405a", tall=0.95, extra=stern, blush="#c87860"), texel=2.5)
    nose(H, skin, size=1.1, out=0.18)
    brows(H, Mat("#5a3a24", "matte"), z=0.14, angry=1.0, th=0.075)

    c = H.c + V(0, -0.022, 0.012)
    E = Form([(-0.15, 0.14, 0.13, 0.155, 0.0, 2.4), (-0.12, 0.152, 0.15, 0.158, 0.0, 2.5), (-0.04, 0.158, 0.158, 0.162, 0.0, 2.5),
              (0.04, 0.158, 0.16, 0.162, 0.0, 2.4), (0.10, 0.14, 0.142, 0.145, 0.0, 2.2), (0.15, 0.095, 0.098, 0.10, 0.0, 2.0),
              (0.178, 0.035, 0.04, 0.04, 0.0, 2.0)])

    def low(deg):
        # lower edge of the helm: a V over the brow, guards down the cheeks
        return float(np.interp(abs(deg), [0, 18, 36, 46, 52, 64, 90, 180], [0.018, 0.04, 0.046, 0.03, -0.07, -0.125, -0.14, -0.15]))
    half = [18, 36, 46, 52, 66, 90, 125]
    degs = [-180] + [-d for d in half[::-1]] + [0] + half

    def zz(d, i):
        z0 = low(d)
        return [z0, lerp(z0, 0.075, 0.5), 0.075, 0.122, 0.162][i]
    P = np.array([[E.pt(math.radians(d), zz(d, i)) for d in degs] for i in range(5)])
    S.add(surf(P, True, cap1=(0, 0, 0.182), out=(0, 0, 0)), "head", sheen(wh, 0.85, 1.05, -0.15, 0.17), t=c, texel=1.1)
    R = []
    for dz, off in ((-0.004, -0.035), (-0.006, 0.01), (0.026, 0.0)):
        R.append([E.pt(math.radians(d), low(d) + dz * (1.3 if abs(d) < 50 else 0.9), off) for d in degs])
    S.add(surf(R, True, out=(0, 0, 0.0), crease=(1,)), "head", gd, t=c)
    # crest
    cr = [E.pt(0.0, 0.06, 0.0), E.pt(0.0, 0.122, 0.008), E.pt(0.0, 0.162, 0.01), V(0, 0.0, 0.19),
          E.pt(math.pi, 0.162, 0.01), E.pt(math.pi, 0.122, 0.008), E.pt(math.pi, 0.075, 0.006), E.pt(math.pi, -0.14, 0.0)]
    S.add(sweep(cr, [(0.02, 0.012), (0.017, 0.018), (0.015, 0.022), (0.014, 0.026), (0.014, 0.022), (0.014, 0.018), (0.012, 0.012), (0.01, 0.008)],
                4, side=(1, 0, 0), cap0=False, cap1=False).flat(), "head", gd, t=c)
    S.add(on(pyr(0.042, 0.026, 4, 0).xf(None, s=(0.75, 1.35, 1)), E.pt(0.0, 0.062, 0.01), (0, 1, 0.3)), "head", gd, t=c)

    # wings swept up and back
    root = E.pt(math.radians(92), 0.01, 0.0)
    S.add(on(lathe2([(0.038, -0.015), (0.036, 0.014)], 6, cap1=(0, 0, 0.028)), root, (1, 0, 0)), "head", gd, t=c, sym=True)
    N = 5

    def fp(t, c_):
        f = (t.u * N) % 1
        out_ = sstep(0.3, 0.55, t.v)
        c_ = c_ * (1 - 0.36 * sstep(0.35, 0.0, f) * out_ + 0.06 * sstep(0.4, 0.9, f) * out_)[:, None]
        # covert feathers along the leading edge
        g = (t.u * N * 1.6 + 0.3) % 1
        edge = 0.30 + 0.10 * np.sqrt(np.clip(1 - np.abs(g * 2 - 1) ** 2, 0, 1))
        c_ = c_ * (1 - 0.3 * sstep(0.1, 0.0, t.v - edge) * (t.v > edge))[:, None]
        return c_ * (1 - 0.2 * sstep(0.3, 0.5, np.abs(g - 0.5)) * (t.v < edge) * sstep(0.12, 0.3, t.v))[:, None]
    fm = Mat(lambda t: mix("#d8cdb6", "#f8f2e4", sstep(0.2, 0.9, t.v)), "matte", gloss=0.3, over=fp)
    out = norm((1, 1.0, 0.2))
    up = norm(V(0.4, -0.1, 1) - out * np.dot((0.4, -0.1, 1), out))
    W = np.stack([np.cross(out, up), out, up], 1)
    S.add(lift_n(wing(0.25, N, 0.018).xf(W, root + (0.015, 0.015, -0.025)), k=0.45), "head", fm, t=c, sym=True, ao=0.3, texel=1.3)


def hammer(S, gd):
    wood = Mat("#5e3c24", "wood", amount=0.6)
    z = 0.40
    S.gear("R", lathe2([(0.022, -0.2), (0.024, z)], 6), shade(wood, lambda t, c: c * (0.7 + 0.4 * ((t.z * 30) % 1))[:, None]))
    S.gear("R", lathe2([(0.028, -0.25), (0.042, -0.225), (0.026, -0.19)], 6, cap0=(0, 0, -0.262)).sharp(50), gd)
    S.gear("R", lathe2([(0.024, z - 0.17), (0.036, z - 0.14), (0.034, z - 0.07)], 6), gd)
    S.gear("R", lathe2([(0.036, z + 0.07), (0.034, z + 0.105)], 6, cap1=(0, 0, z + 0.13)), gd)

    def hp(t, c):
        y = np.abs(t.y)
        fl = (y > 0.062) & (y < 0.13)
        g = np.where(np.abs(t.n[:, 0]) > 0.7, t.z - z, t.x)
        c = c * np.where(fl, 0.7 + 0.35 * (np.abs((g / 0.032 + 0.5) % 1 - 0.5) * 2), 1.0)[:, None]
        # engraved border on the core
        core = (y < 0.058) & (np.abs(t.n[:, 0]) > 0.7)
        c = c * np.where(core, 1 - 0.4 * line(sd_box(t.y, t.z - z, 0, 0, 0.05, 0.058), 0.004, 0.003), 1.0)[:, None]
        # bevel painted around the striking faces
        e = sd_box(t.x, t.z - z, 0, 0, 0.079, 0.091, 0.02)
        return c * np.where(np.abs(t.n[:, 1]) > 0.95, 0.8 + 0.45 * sstep(-0.02, -0.004, e), 1.0)[:, None]
    sec = octo(0.066, 0.076, 0.022)
    st = [(-0.172, 1.2), (-0.135, 1.26), (-0.128, 0.98), (-0.066, 0.92), (-0.058, 1.1),
          (0.058, 1.1), (0.066, 0.92), (0.128, 0.98), (0.135, 1.26), (0.172, 1.2)]
    S.gear("R", prism(sec, st, 1).xf(None, (0, 0, z)), shade(gold("#b07a26", "#6a3e10", "#e4b458"), hp), texel=1.2)
    boss = lathe2([(0.056, -0.004), (0.054, 0.012), (0.036, 0.016)], 7, cap1=(0, 0, 0.045), crease=(1, 2))
    for k in (1, -1):
        S.gear("R", on(boss, (k * 0.072, 0, z), (k, 0, 0)), gold("#c8902e"))


def shield(S, wh, gd):
    w = 0.165
    o = ccw([(0, 0.25), (-w, 0.215), (-w, -0.10), (-w * 0.62, -0.2), (0, -0.27), (w * 0.62, -0.2), (w, -0.10), (w, 0.215)])
    o = densify(o, 0.17)

    def face(t, c):
        x, y = -t.x, t.z
        d = sd_poly(t.x, t.z, o)
        c = c * (0.92 + 0.14 * sstep(-0.25, 0.2, y) - 0.18 * sstep(-0.06, -0.03, d))[:, None]
        c = over(c, "#8a6a40", fill(sun(x - 0.006, y + 0.012, 0.125, 1.45) - 0.03, 0.08) * 0.35)
        for px, py in ((0, 0.2), (0, -0.215)):
            c = gild(c, lambda a, b: (np.abs(a - px) + np.abs(b - py) * 0.7 - 0.016) * 0.7, x, y, GILT, e=0.004, aa=0.002, shadow=0.3)
        return rivets(c, x, y, [(-0.108, 0.165), (0.108, 0.165), (-0.108, -0.09), (0.108, -0.09)], 0.011, GILT, "#5a4030")
    dep = kite(S, "L", o, Mat("#ece3cc", "matte", dark="#c8bca4", light="#fffaf0", gloss=0.4, pattern="mottle", amount=0.3, over=face), gd,
               bend=0.035, rimw=0.032, th=0.035, c=(0, 0.0), ao=0.0, lift=0.45)
    rays = on(sunburst(0.045, 0.125, 0.095, 8, 0.018, 0.32, 1.45), (0, 0.002, 0), (0, 1, 0))
    S.gear("L", rays.warp(lambda v: v + np.outer(dep(v[:, 0]), (0, 1, 0))).flat(), gd)
    S.gear("L", on(lathe2([(0.058, -0.006), (0.056, 0.016), (0.042, 0.02), (0.032, 0.04)], 9, cap1=(0, 0, 0.05), crease=(1, 2)).xf(None, s=(1, 1.12, 1)),
                   (0, 0, 0), (0, 1, 0)), gold("#cc9632"))
    straps(S, "L", 0.08)


def animate(S):
    cloak_motion(S, S.cape, drag=26)
    idle = K(hip=(0, 0, -0.025), hr=(0, 0, -14), tr=(2, 0, -4), hd=(-4, 0, 8),
             fR=(0.05, -0.07, 0), fL=(-0.035, 0.07, 0), rR=(0, 0, -35), rL=(0, 0, 0),
             R=G((0.32, 0.14, 0.40), (0.2, 0.6, 0.78), (0, 0.78, -0.6), st=0.5),
             L=Sh((-0.25, 0.25, 0.47), (-0.45, 1, 0.06), st=0.6))
    act = Act(S, idle)
    act.late.append(lambda p, k: keep_up(S, p, S.cape, 0.04, (0, 0.8, 0)))

    # solemn: deep breaths, then the hammer raised high in salute
    vow = G((0.40, 0.14, 0.80), (0.15, 0.1, 1), (0.4, 0.9, 0), pole=(1, 0.2, -0.4), st=0.5)

    def breathe(k, t):
        b = wave(t, 0, 2)
        v = keys(t, (0, 0), (0.3, 0), (0.46, 1), (0.7, 1), (0.88, 0), (1, 0))
        bow = keys(t, (0, 0), (0.42, 0), (0.52, 1), (0.66, 1), (0.76, 0), (1, 0))
        k = plus(k, hip=(0, 0, 0.007 * b + 0.01 * v), tr=(2 * b - 7 * v, -3 * v, 0), hd=(1.0 * b, 0, -6 * v), cp=4 * b + 8 * v)
        k["hd"] = k["hd"] + V(-10 * bow, 0, 0)
        k["R"] = moved(mixg(k["R"], vow, v), (0, 0, 0.008 * wave(t, 0.1, 2)))
        k["L"] = moved(k["L"], (-0.03 * v, -0.04 * v, 0.008 * wave(t, 0.15, 2) - 0.02 * v), (0, 0, 12 * v))
        return k
    act.breathe(5.0, breathe)

    # heavy charge, hammer swung low at the side
    body = K(R=G((0.34, 0.08, 0.47), (0.4, 0.88, -0.25), (0, -0.27, -1), pole=(0.6, -1, -0.3), st=0.7),
             L=Sh((-0.23, 0.27, 0.50), (-0.4, 1, 0.1), st=0.7), hd=(-6, 0, 0))

    def pump(k, t, c, b):
        k["R"] = moved(k["R"], (0, -0.08 * c, -0.02 * c + 0.01 * b), (9 * c, 0, 0))
        k["L"] = moved(k["L"], (0, 0.035 * c, 0.012 * b), (0, 0, -7 * c))
        return k
    act.run(1.02, 14 / 24, body, duty=0.36, lift=0.10, drop=0.055, bob=0.034, lean=14, twist=11, roll=6, sway=0.024, nod=3.5, arms=pump, kick=0.8)

    # overhead smite into the ground
    hit = 10 / 23
    up = (1, 0.5, 0.1)
    wind = K(idle, hip=(0.01, -0.05, -0.01), hr=(-3, 0, -18), tr=(-14, 5, -14), hd=(-2, 0, 6), look=0.85, cp=-5.0,
             R=via(G((0.36, 0.04, 0.88), (0.3, -0.55, 0.78), (-0.1, 0.8, 0.58), pole=up, st=0.6), (0.6, 0.3, 0.8), (0.08, 0.04, 0)),
             L=Sh((-0.14, 0.29, 0.52), (-0.15, 1, 0.12), st=0.85))
    wind2 = plus(K(wind), tr=(-4, 0, -4), hip=(0, -0.01, 0.01))
    wind2["R"] = moved(wind2["R"], (0, -0.03, 0.02), (-12, 0, 0))
    strike = K(wind, hip=(0, 0.10, -0.09), hr=(4, 0, 6), tr=(24, -4, 16), hd=(-6, 0, 0), look=0.8, fL=(-0.04, 0.18, 0), rR=(20, 0, -30), cp=10.0,
               R=via(G((0.16, 0.50, 0.36), (-0.15, 0.97, -0.2), (0, -0.2, -1), pole=(1, -0.3, -0.3), w=1.0), (0.35, 0.45, 0.85), (0.08, 0.08, 0.1)),
               L=Sh((-0.34, 0.04, 0.48), (-1, 0.3, 0.15), st=0.7))
    follow = K(strike, hip=(0, 0.11, -0.10), tr=(27, -4, 18), cp=22.0,
               R=G((0.15, 0.50, 0.33), (-0.15, 0.95, -0.28), (0, -0.28, -1), pole=(1, -0.3, -0.3), w=1.0))
    reb = K(follow, hip=(0, 0.105, -0.09), tr=(23, -4, 17), cp=12.0, R=moved(follow["R"], (0, 0, 0.03), (-8, 0, 0)))
    hold = K(reb, cp=0.0, R=moved(follow["R"], (0, 0, 0.01), (-3, 0, 0)))
    back = via(idle["R"], (0.2, 0.9, 0.4), (0.06, 0.03, 0.04))
    act.keyed("attack", 23 / 24, [(0, idle), (0.24, wind, "o"), (0.31, wind2), (hit, strike, "i"),
                                  (0.50, follow, "o"), (0.58, reb), (0.70, hold), (1, K(idle, R=back))], hit=hit)

    # rocks back behind the raised shield
    brace = K(idle, tr=(-13, -6, -14), hd=(-12, -6, -8), look=0.0, cp=20.0,
              R=G((0.40, 0.06, 0.50), (0.5, 0.4, 0.75), (0, 0.9, -0.45), st=0.3),
              L=Sh((-0.15, 0.22, 0.56), (-0.25, 1, 0.3), st=0.4))
    act.keyed("hit", 0.42, [(0, idle), (0.2, brace, "O"), (0.4, plus(brace, tr=(3, 0, 3), cp=-15.0)), (1, idle)])

    # staggers, sinks to one knee, then topples back
    W0 = to_world(S, idle)
    reel = to_world(S, K(idle, hip=(0, -0.05, -0.03), hr=(-6, 0, -8), tr=(-16, 6, 8), hd=(-14, 8, 8), look=0, cp=25.0,
                         R=G((0.40, 0.08, 0.54), (0.5, 0.5, 0.7), (0, 0.8, -0.6)), L=Sh((-0.36, 0.14, 0.52), (-0.9, 0.5, 0.3))))
    kneel = K(hip=(0, -0.04, -0.16), hr=(6, 0, -6), tr=(20, 4, 0), hd=(20, 6, 0), look=0, plant=0.0, cp=10.0,
              fR=(0.04, -0.20, 0.0), fL=(-0.05, 0.10, 0.0), rR=(60, 60, -20), rL=(0, 0, 10), kR=(0.2, 1, -0.4), kL=(0.3, 1, 0.3))
    kneel["R"] = reach_to(S, kneel, "R", (0.06, 0.20, -0.22), pole=(0.6, -1, 0), like=reel["R"])
    kneel["L"] = reach_to(S, kneel, "L", (-0.10, 0.10, -0.27), pole=(0.5, -1, 0), like=reel["L"])
    sag = plus(kneel, tr=(-14, -4, 0), hd=(-26, 0, 0), hip=(0, -0.02, 0.01))
    lie = K(hip=(0, -0.22, -0.2), hr=(-84, 0, 10), tr=(4, 0, 6), hd=(18, 0, -25), look=0, calm=1.0, plant=0.0, press=1.0, cp=22.0,
            fR=(0.10, -0.02, 0.0), fL=(-0.11, -0.08, 0.0), rR=(-75, 0, -30), rL=(-70, 0, 25), kR=(0.5, 0.2, 1), kL=(0.7, 0.2, 1))
    lie = settle(S, lie, sink=0.02)
    lie["R"] = reach_to(S, lie, "R", (0.26, -0.08, 0), z=0.07, pole=(0.2, 1, 0.5), like=reel["R"])
    lie["L"] = reach_to(S, lie, "L", (-0.27, 0.04, 0), z=0.07, pole=(0.2, -1, 0.5), like=reel["L"])
    tip = plus(mixk(sag, lie, 0.45), hip=(0, 0, 0.04), tr=(-8, 0, 0))
    land = plus(lie, tr=(-4, 0, 0), hd=(-10, 0, 0), fR=(0, 0, 0.07), fL=(0, 0, 0.09))
    land["R"] = moved(lie["R"], (0, 0, 0.08)); land["L"] = moved(lie["L"], (0, 0, 0.08))
    reb = plus(lie, hip=(0, 0, 0.02), tr=(7, 0, 0), hd=(10, 0, 6), fR=(0, 0, 0.03))
    death(act, 1.6, [(0, W0), (0.1, reel, "o"), (0.3, kneel, "i"), (0.44, sag), (0.57, tip, "i"), (0.68, land, "l"), (0.77, reb, "o"), (0.9, lie, "i"), (1, lie)],
          0.68, {"R": (0.14, 0.36, (0.66, 0.10), flat_w(50), 0.06),
                 "L": (0.12, 0.34, (-0.62, 0.12), facing((0.08, 0.05, 1), (0.3, 1, 0)), 0.05)}, skip=S.cape)
