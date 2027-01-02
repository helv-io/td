"""Guard: knight in steel plate with a blue plume, lion tabard and heater shield."""
from kit.allies import *

LION = [
    (-0.15, 0.69), (-0.13, 0.75), (-0.04, 0.80), (-0.02, 0.87), (0.03, 0.84), (0.11, 0.94), (0.14, 0.86),
    (0.22, 0.89), (0.21, 0.80), (0.31, 0.79), (0.26, 0.69), (0.30, 0.61), (0.27, 0.48), (0.26, 0.32),
    (0.20, 0.35), (0.20, 0.18), (0.16, 0.17), (0.21, 0.00), (0.30, -0.18), (0.29, -0.36), (0.24, -0.46),
    (0.31, -0.51), (0.30, -0.64), (0.22, -0.81), (0.24, -0.86), (0.16, -0.86), (0.11, -0.96), (0.07, -0.89),
    (0.02, -0.90), (0.04, -0.82), (0.01, -0.77), (0.07, -0.74), (0.14, -0.75), (0.19, -0.59), (0.11, -0.55),
    (0.05, -0.43), (0.07, -0.29), (0.02, -0.36), (-0.04, -0.43), (-0.03, -0.54), (-0.13, -0.62), (-0.19, -0.61),
    (-0.26, -0.70), (-0.31, -0.65), (-0.30, -0.59), (-0.37, -0.62), (-0.39, -0.57), (-0.35, -0.53),
    (-0.41, -0.51), (-0.36, -0.46), (-0.36, -0.41), (-0.30, -0.41), (-0.25, -0.47), (-0.16, -0.46),
    (-0.18, -0.36), (-0.22, -0.27), (-0.14, -0.17), (0.04, -0.14), (-0.04, -0.05), (-0.12, 0.04), (-0.11, 0.11),
    (-0.19, 0.04), (-0.28, 0.03), (-0.28, -0.04), (-0.34, -0.01), (-0.37, -0.11), (-0.41, -0.08),
    (-0.41, -0.01), (-0.48, -0.07), (-0.50, -0.03), (-0.47, 0.02), (-0.54, 0.03), (-0.51, 0.09), (-0.46, 0.10),
    (-0.49, 0.16), (-0.44, 0.17), (-0.37, 0.12), (-0.21, 0.25), (-0.26, 0.30), (-0.36, 0.41), (-0.39, 0.48),
    (-0.45, 0.44), (-0.48, 0.48), (-0.44, 0.54), (-0.51, 0.56), (-0.51, 0.60), (-0.44, 0.61), (-0.49, 0.66),
    (-0.44, 0.69), (-0.39, 0.66), (-0.39, 0.74), (-0.34, 0.73), (-0.31, 0.66), (-0.31, 0.57), (-0.25, 0.48),
    (-0.14, 0.42), (-0.05, 0.48), (0.02, 0.49), (-0.09, 0.49), (-0.09, 0.54), (0.00, 0.58), (-0.01, 0.61),
    (-0.14, 0.64)]
LION_TAIL = [
    (0.27, -0.24), (0.39, -0.21), (0.45, -0.07), (0.41, 0.11), (0.36, 0.29), (0.38, 0.48), (0.44, 0.59),
    (0.50, 0.59)]


def sd_lion(x, y):
    """Rampant lion facing -x, about one unit wide and two tall."""
    d = np.full(np.shape(x), 1.0)
    sel = (np.abs(x) < 0.8) & (np.abs(y) < 1.2)
    if sel.any():
        a, b = x[sel], y[sel]
        e = sd_poly(a, b, LION) - 0.015
        e = np.minimum(e, sd_path(a, b, LION_TAIL, 0.05, 0.04, 14))
        e = np.minimum(e, sd_path(a, b, [(0.49, 0.59), (0.46, 0.43), (0.51, 0.25)], 0.065, 0.02, 6))
        e = np.minimum(e, sd_seg(a, b, (0.49, 0.57), (0.53, 0.46), 0.045, 0.02))
        d[sel] = np.maximum(e, -sd_ell(a, b, -0.01, 0.72, 0.035, 0.025))
    return d


def build():
    m = Model("guard", unit=1.0, tex=512, height=1.0)
    S = Soldier(m, hip=0.35, hipw=0.092, chest=0.51, neck=0.63, head=0.66, top=1.0, shw=0.18, shz=0.585,
                arm=(0.155, 0.15), spread=40, lean=0.01, ankle=0.078, foot=0.11, stance=0.015, hand=0.05)

    BLUE, BLUE_D, BLUE_L, GILT = "#24489a", "#121f50", "#4a70c0", "#c8963a"
    blue = cloth(BLUE, BLUE_D, BLUE_L, amount=0.5)
    st = plate("#74747a", dark="#403f48", light="#aeaca8")
    dk = plate("#4c4e58", dark="#2a2a32", light="#80828c", metal=0.5)
    gd = gold("#b4842e")
    under = mail("#4a4a52", "#22222a", "#7a7a84", 40)
    hide = leather("#5e3a22", "#34200f", "#86603c")

    # ---- torso
    F = Form([(0.27, 0.11, 0.09, 0.09, 0.0),
              (0.32, 0.152, 0.118, 0.118, 0.0),
              (0.42, 0.148, 0.122, 0.112, 0.005),
              (0.50, 0.172, 0.148, 0.126, 0.012),
              (0.565, 0.185, 0.146, 0.13, 0.012),
              (0.62, 0.165, 0.12, 0.115, 0.012),
              (0.655, 0.10, 0.09, 0.09, 0.015),
              (0.71, 0.07, 0.068, 0.068, 0.02)], n=2.6)

    def tab_d(t):
        x, y, z = np.abs(t.x), t.y, t.z
        neck = np.where(y > 0.012, 0.612 + 0.09 * (x / 0.1) ** 2.5, 0.635 + 0.06 * (x / 0.1) ** 2.5)
        side = 0.14 + np.maximum(0.56 - z, 0) ** 2 * 25 - x
        return np.maximum(z - neck, -side)

    def tabp(t, c):
        c = c * (0.78 + 0.32 * sstep(0.43, 0.6, t.z) - 0.3 * sstep(-0.04, -0.015, tab_d(t)))[:, None]
        sc = 0.074
        for sgn, zc in ((1, 0.535), (-1, 0.545)):
            sel = t.y * sgn > 0.03
            if sel.any():
                c[sel] = gild(c[sel], sd_lion, -t.x[sel] * sgn / sc, (t.z[sel] - zc) / sc, GILT, e=0.04, aa=0.05, shadow=0.4)
        return c
    trim = Mat(GILT, "gold", amount=0.3, metal=0.4, gloss=0.5)
    S.add(F.mesh([0.28, 0.32, 0.38, 0.43, 0.48, 0.525, 0.565, 0.60, 0.63, 0.67], 14, cap0=(0, 0, 0.265)), S.torso_w,
          (dk, [(lambda t: fill(tab_d(t), 0.003), shade(blue, tabp)), (lambda t: fill(np.abs(tab_d(t) + 0.008) - 0.009, 0.003), trim)]), texel=1.8)
    # gorget
    S.add(F.mesh([0.632, 0.645, 0.70], 10, [-0.004, 0.016, 0.02], crease=(1,)), "chest", dk)

    S.add(band(F, 0.405, 0.455, 0.02, 0.02, 14), S.torso_w, shade(hide, lambda t, c: c * (0.8 + 0.3 * np.sin(t.v * 3.14))[:, None]))
    buckle(S, F.front(0, 0.43, 0.022), (0, 1, 0), 0.036, 0.031, gd)

    # ---- tabard skirt: pointed front and back lappets, side panels
    S.group("skirt")

    def mailw(P):
        v = sstep(0.41, 0.28, P[:, 2]) * 0.7
        r = sstep(-0.07, 0.07, P[:, 0])
        return {"hips": 1 - v, "thigh.R": v * r, "thigh.L": v * (1 - r)}
    S.add(panel(F, -180, 180, 0.41, 0.13, 0.04, 0.004, 12, 2), mailw, under, texel=0.7)
    skc = shade(blue, lambda t, c: c * (0.8 + 0.25 * t.v)[:, None])

    def fleur(t, c):
        x, y = (t.u - 0.5) * 2, (0.72 - t.v) * 3.2
        d = np.minimum(sd_poly(x, y, [(0, 0.3), (0.1, 0), (0, -0.25), (-0.1, 0)]),
                       np.minimum(sd_circ(np.abs(x), y, 0.2, 0.05, 0.09), sd_box(x, y, 0, -0.08, 0.2, 0.035)))
        return over(c, GILT, fill(d, 0.03))
    for nm, a0, a1, dr, L, nu, pt in (("skF", -24, 24, "F", 0.21, 4, 0.3), ("skB", 150, 210, "B", 0.2, 4, 0.25),
                                      ("skFR", 27, 80, "FR", 0.14, 3, 0.12), ("skFL", -80, -27, "FL", 0.14, 3, 0.12),
                                      ("skR", 84, 146, "R", 0.14, 3, 0.12), ("skL", -146, -84, "L", 0.14, 3, 0.12)):
        pm = panel(F, a0, a1, 0.415, L, 0.055, 0.016 + (0.006 if dr in "FB" else 0), nu, 3, hem=lambda u, pt=pt: 1 - pt * abs(u * 2 - 1), bulge=0.006)
        wd = math.radians(a1 - a0) * 0.18
        mt = trimmed(shade(skc, fleur) if dr in "FB" else skc, GILT, 0.016 / wd, wv=0.018 / L)
        S.add(pm, hang(S, pm, nm, dr, 0.415, L, gain=0.9 if dr == "F" else 0.8), mt, texel=1.2)

    # ---- limbs and pauldrons
    S.group("limbs")
    armored_limbs(S, under, st, gd)
    S.group("pads")
    S.pauldron_bones(S.sh + (0.0, 0, 0.02))
    pl, tr = pauldron(0.115, 10, 1)
    M, at = rotm(0, 30, 0), S.sh + V(0.03, 0, 0.035)
    S.add(pl, "pad.R", st, sym=True, M=M, t=at)
    S.add(tr, "pad.R", gd, sym=True, M=M, t=at)
    S.add(on(stud(0.024, 0.014, 6), (-0.03, 0.138, -0.02), (-0.2, 1, 0)), "pad.R", gd, sym=True, M=M, t=at)

    # ---- helm
    S.group("helm")
    helm(S, st, dk, gd)

    # ---- gear
    S.group("gear")
    S.wield("R")
    hand(S, "R", 0.056, dk, "#1c1c22")
    sword(S, "R", L=0.52, w=0.048, th=0.017, grip=0.075, guard=0.115, hilt=gd, fancy=1.0)
    S.carry("L", off=0.075)
    mitt(S, "L", 0.054, dk, "#1c1c22")
    o = densify(heater(0.165, 0.46, peak=0.045, n=5, shoulder=0.38), 0.12)

    def face(t, c):
        x, y = -t.x, t.z
        d = sd_poly(t.x, t.z, o)
        c = c * (0.75 + 0.4 * sstep(-0.25, 0.2, y) - 0.3 * sstep(-0.07, -0.03, d))[:, None]
        sc = 0.145
        c = gild(c, sd_lion, x / sc, (y + 0.005) / sc, GILT, e=0.035, aa=0.02)
        for px, py, r in ((0, 0.158, 0.016), (0, -0.205, 0.012)):
            c = gild(c, lambda a, b: (np.abs(a - px) + np.abs(b - py) * 0.7 - r) * 0.7, x, y, GILT, e=0.004, aa=0.002)
        return rivets(c, x, y, [(-0.105, 0.125), (0.105, 0.125)], 0.009, GILT, "#0c1430")
    kite(S, "L", o, Mat(BLUE, "matte", gloss=0.35, metal=0.15, pattern="mottle", amount=0.3, dark=BLUE_D, light=BLUE_L, over=face), gd,
         bend=0.04, rimw=0.03, c=(0, 0.0))
    straps(S, "L", 0.075)

    animate(S)
    return m


def helm(S, st, dk, gd):
    c = V(0, 0.03, 0.795)
    H = Form([(-0.15, 0.105, 0.10, 0.115, 0.0, 2.3), (-0.125, 0.13, 0.125, 0.135, 0.0, 2.4), (-0.05, 0.14, 0.135, 0.142, 0.0, 2.4),
              (0.03, 0.143, 0.138, 0.145, 0.0, 2.3), (0.10, 0.126, 0.122, 0.13, 0.0, 2.1), (0.15, 0.085, 0.085, 0.09, 0.0, 2.0),
              (0.175, 0.03, 0.035, 0.035, 0.0, 2.0)])

    def hp(t, c_):
        c_ = c_ * (0.78 + 0.32 * sstep(-0.15, 0.17, t.z))[:, None]
        # comb over the crown and lames at the nape
        up = sstep(0.04, 0.07, t.z)
        c_ = over(c_, "#c0c0c4", line(t.x, 0.009, 0.003) * up * 0.6)
        c_ = c_ * (1 - 0.45 * line(np.abs(t.x) - 0.015, 0.003, 0.003) * up)[:, None]
        back = sstep(0.02, -0.04, t.y)
        for z in (-0.06, -0.105):
            c_ = c_ * (1 - 0.5 * line(t.z - z, 0.004, 0.004) * back)[:, None]
        a = np.arctan2(t.x, -t.y)
        k = (a / TAU * 14) % 1 - 0.5
        return np.where((back > 0.5)[:, None], rivets(c_, k * 0.064, t.z, [(0, -0.035)], 0.007, "#b0b0b4", "#2a2a30"), c_)
    A = np.radians(np.linspace(-180, 180, 14, endpoint=False))
    P = np.array([H.pt(A, z) for z in (-0.15, -0.125, -0.05, 0.03, 0.095, 0.14, 0.168)])
    S.add(surf(P, True, cap0=(0, 0, -0.155), cap1=(0, 0, 0.18), out=(0, 0, 0)), "head", shade(st, hp), t=c, texel=1.2)

    # visor: two flat cheeks meeting in a keel
    def vpt(u, v, inset_=0.0):
        # u 0 keel .. 1 hinge, v 0 chin .. 1 brow
        a = math.radians(80 * u)
        lo, hi = lerp(-0.17, -0.035, u ** 1.1), lerp(0.09, 0.03, u ** 1.2)
        z = lerp(lo, hi, v)
        q = H.pt(a, max(z, -0.15), 0.012 - inset_)
        keel = (1 - u) ** 1.6 * (0.045 + 0.015 * math.sin(math.pi * min(1, v * 1.2))) * (1 - 0.85 * sm(0.55, 1.0, v))
        return V(q[0] * (1 + 0.03 * (1 - u)), q[1] + keel, z)
    us = [0, 0.25, 0.5, 0.75, 1.0]
    rows = [(0, 0.03), (0.04, 0.0), (0.6, -0.006), (0.95, 0.004), (1.0, 0.03)]
    P = np.array([[vpt(u, v, i) for u in us] for v, i in rows])
    half = surf(P, False, out=(0, -0.05, 0), crease=(1, 2, 3))
    vis = join([half, half.mirrored()])

    def slits(t):
        x = np.abs(t.x)
        z = t.z - 0.008 - 0.12 * x  # eye slit dips toward the keel
        d = sd_box(x, z, 0.062, 0.0, 0.048, 0.011, 0.004)
        d = np.minimum(d, sd_box(x, t.z, 0.036, 0.052, 0.008, 0.014, 0.003))
        for xx, zc, hh in ((0.034, -0.072, 0.038), (0.07, -0.062, 0.032), (0.104, -0.05, 0.022)):
            d = np.minimum(d, sd_box(x, t.z, xx, zc, 0.008, hh, 0.003))
        return d

    def vp(t, c_):
        d = slits(t)
        c_ = c_ * (0.85 + 0.25 * sstep(-0.15, 0.08, t.z))[:, None]
        c_ = over(c_, "#c8c8cc", line(d - 0.006, 0.003, 0.003) * 0.5)
        return over(c_, "#d0d0d4", line(t.x, 0.005, 0.004) * 0.5)
    S.add(vis, "head", (shade(plate("#84868e", dark="#484a54", light="#bcbec4"), vp), [(lambda t: fill(slits(t), 0.003), Mat("#0e0c10", "matte", gloss=0))]),
          t=c, texel=2.2)
    q = H.pt(math.radians(84), 0.0, 0.0)
    S.add(on(lathe2([(0.034, -0.01), (0.034, 0.01), (0.022, 0.016)], 8), q, (1, 0, 0)), "head", gd, t=c, sym=True)
    S.add(on(dome(0.022, 0.016, 6, 2), q + (0.014, 0, 0), (1, 0, 0)), "head", st, t=c, sym=True)

    # plume of horsehair sweeping back
    top = c + V(0, -0.01, 0.168)
    S.add(lathe2([(0.03, -0.012), (0.036, 0.012), (0.026, 0.028), (0.036, 0.045)], 8, crease=(1, 2)), "head", gd, t=top)
    b = top + V(0, 0, 0.035)
    spine_ = [b, b + V(0, 0.005, 0.07), b + V(0, -0.06, 0.125), b + V(0, -0.16, 0.12), b + V(0, -0.25, 0.06), b + V(0, -0.31, -0.01)]
    names = S.m.chain("plume", "head", [spine_[0], spine_[2], spine_[3] + (0, -0.03, -0.01), spine_[5]])

    def strands(t, c_):
        return c_ * (0.8 + 0.4 * (0.5 + 0.5 * np.sin(t.u * TAU * 7 + t.v * 5)))[:, None]
    pm = Mat(lambda t: mix("#1a3490", "#4874dc", sstep(0.1, 0.9, t.v)), "fur", dark="#0e1a54", light="#7098ec", amount=0.5, axis=(0, 1, 0.3), scale=40, over=strands)
    C = spline(spine_, 7)
    rr = ramp([(0.024, 0.026), (0.046, 0.058), (0.06, 0.075), (0.058, 0.072), (0.042, 0.055), (0.015, 0.02)], 7)
    locks = [sweep(C[:-1], rr[:-1], 7, side=(1, 0, 0), cap0=False, cap1=C[-1])]
    # broad locks peeling off the main flow
    for f, off, tip, w in ((2, (0, 0, 0.03), (0, -0.2, 0.2), 0.045), (3, (0.035, 0, 0.0), (0.075, -0.27, 0.09), 0.05),
                           (3, (-0.035, 0, 0.0), (-0.075, -0.28, 0.06), 0.05), (4, (0.02, 0, -0.03), (0.04, -0.24, -0.06), 0.045),
                           (4, (-0.02, 0, -0.03), (-0.045, -0.33, -0.01), 0.045)):
        lk = tuft(C[f] + off, b + V(tip), w, w * 0.6, bend=(off[0] * 0.5, -0.01, 0.035), side=(1, 0, 0), n=4, seg=5)
        lk.uv[:, 1] = f / 8 + lk.uv[:, 1] * 0.5
        locks.append(lk)
    S.add(join(locks), names, pm, soft=0.04)
    S.plume = names


def animate(S):
    dangle(S, S.plume, "pl", run=(14, 10), idle=(4, 5), lag=0.1)
    S.extra.append(lambda p, k: droop(S, p, S.plume, k.get("limp", 0.0), 0.05))
    idle = K(hip=(0, 0, -0.025), hr=(0, 0, -16), tr=(2, 0, -4), hd=(-4, 0, 10),
             fR=(0.045, -0.07, 0), fL=(-0.03, 0.07, 0), rR=(0, 0, -35), rL=(0, 0, 0),
             R=G((0.29, 0.15, 0.42), (0.15, 0.55, 0.82), (0, 0.82, -0.55), st=0.5),
             L=Sh((-0.22, 0.24, 0.47), (-0.45, 1, 0.06), st=0.6))
    act = Act(S, idle)

    # steadfast: slow breath, a measured look along the line, a heft of the sword
    def breathe(k, t):
        b = wave(t, 0, 2)
        look = keys(t, (0, 0), (0.2, 0), (0.35, -1), (0.6, -1), (0.75, 0), (1, 0))
        heft = bump(t, 0.72, 0.82, 0.95)
        k = plus(k, hip=(0.008 * wave(t), 0, 0.006 * b), tr=(1.8 * b - 2 * heft, 1.2 * wave(t), 5 * look), hd=(1.0 * b, 0, 26 * look), pl=10 * heft)
        k["R"] = moved(k["R"], (0, 0.02 * heft, 0.008 * wave(t, 0.1, 2) + 0.05 * heft), (-10 * heft, 0, 25 * heft))
        k["L"] = moved(k["L"], (0, 0, 0.008 * wave(t, 0.15, 2)))
        return k
    act.breathe(4.0, breathe)

    # armoured jog, sword upright
    body = K(R=G((0.29, 0.10, 0.45), (0.2, 0.6, 0.78), (0, 0.78, -0.6), pole=(0.6, -1, -0.3), st=0.6),
             L=Sh((-0.21, 0.26, 0.50), (-0.4, 1, 0.1), st=0.7), hd=(-5, 0, 0), pld=-25.0)

    def pump(k, t, c, b):
        k["R"] = moved(k["R"], (0, -0.07 * c, -0.02 * c), (10 * c, 0, 0))
        k["L"] = moved(k["L"], (0, 0.03 * c, 0.012 * b), (0, 0, -6 * c))
        return k
    act.run(1.0, 13 / 24, body, duty=0.36, lift=0.10, drop=0.05, bob=0.03, lean=12, twist=10, roll=5, sway=0.02, arms=pump, kick=0.8)

    # wide forehand sweep
    hit = 8 / 19
    wind = K(idle, hip=(0.02, -0.04, -0.04), hr=(0, 0, -30), tr=(-6, 6, -30), hd=(-4, 0, 0), look=0.9, pl=15.0,
             R=via(G((0.40, -0.04, 0.72), (0.5, -0.65, 0.6), (0.8, 0.6, 0.0), pole=(0.7, -0.5, -0.6), st=0.7), (1, 0.3, 0.6), (0.06, 0, 0)),
             L=Sh((-0.08, 0.28, 0.52), (0.0, 1, 0.1), st=0.85))
    wind2 = plus(K(wind), tr=(-2, 0, -6), hip=(0, -0.01, -0.005))
    wind2["R"] = moved(wind2["R"], (0, -0.03, 0.01), (0, 0, -12))
    strike = K(wind, hip=(0, 0.09, -0.06), hr=(0, 0, 10), tr=(14, -4, 16), fL=(-0.03, 0.16, 0), rR=(18, 0, -30), pl=-30.0,
               R=via(G((0.12, 0.40, 0.52), (-0.15, 1, 0.0), (-1, -0.15, -0.45), pole=(1, -0.3, -0.5), st=0.8), (0.85, 0.45, 0.35), (0.12, 0.08, 0.03)),
               L=Sh((-0.32, 0.04, 0.48), (-1, 0.3, 0.1), st=0.8))
    follow = K(strike, hip=(-0.01, 0.10, -0.07), hr=(0, 0, 18), tr=(16, -6, 34), pl=-10.0,
               R=via(G((-0.08, 0.32, 0.44), (-0.9, 0.4, -0.25), (-0.4, -0.9, -0.1), pole=(0.8, 0.2, -0.8), st=0.8), (-0.65, 0.75, -0.12), (0, 0.05, 0)))
    hold = plus(K(follow), tr=(-2, 0, -3), pl=10.0)
    back = via(idle["R"], (0.2, 1, 0.4), (0.05, 0.08, 0))
    act.keyed("attack", 19 / 24, [(0, idle), (0.21, wind, "o"), (0.27, wind2), (hit, strike, "i"),
                                  (0.56, follow, "o"), (0.68, hold), (1, K(idle, R=back))], hit=hit)

    # takes the blow on the shield
    brace = K(idle, tr=(-12, -5, -16), hd=(-10, -6, -10), look=0.0, pl=30.0,
              R=G((0.36, 0.06, 0.50), (0.4, 0.4, 0.8), (0, 0.9, -0.45), st=0.3),
              L=Sh((-0.16, 0.17, 0.55), (-0.3, 1, 0.35), st=0.4))
    act.keyed("hit", 0.42, [(0, idle), (0.2, brace, "O"), (0.4, plus(brace, tr=(3, 0, 3), pl=-40.0)), (1, idle)])

    # sinks to the knees, then crashes forward
    W0 = to_world(S, idle)
    reel = to_world(S, K(idle, hip=(0, -0.04, -0.03), hr=(-5, 0, -8), tr=(-14, -6, -8), hd=(-12, -8, -8), look=0, pl=30.0,
                         R=G((0.36, 0.10, 0.52), (0.5, 0.6, 0.6), (0, 0.7, -0.7)), L=Sh((-0.33, 0.14, 0.50), (-0.9, 0.5, 0.3))))
    kneel = K(hip=(0, 0.0, -0.17), hr=(8, 0, 0), tr=(18, 4, 0), hd=(22, 6, 0), look=0, plant=0.0, pl=-20.0,
              fR=(0.03, -0.17, -0.01), fL=(-0.03, -0.15, -0.01), rR=(70, 0, 0), rL=(70, 0, 0), kR=(0.2, 1, -0.3), kL=(0.2, 1, -0.3))
    kneel["R"] = reach_to(S, kneel, "R", (0.10, 0.06, -0.27), pole=(0.5, -1, 0), like=reel["R"])
    kneel["L"] = reach_to(S, kneel, "L", (-0.10, 0.08, -0.27), pole=(0.5, -1, 0), like=reel["L"])
    sway = plus(kneel, tr=(-8, -6, 0), hd=(-10, 0, 10), hip=(0, -0.01, 0.01))
    lie = K(hip=(0, 0.16, -0.2), hr=(84, 0, -10), tr=(-4, 0, -6), hd=(-18, 0, 55), look=0, calm=1.0, plant=0.0, press=-1.0, pl=0.0, limp=0.85,
            fR=(0.07, -0.13, 0.0), fL=(-0.10, -0.08, 0.0), rR=(60, 70, -30), rL=(60, -70, 30), kR=(1, 0.2, -0.3), kL=(1, 0.2, -0.3))
    lie = settle(S, lie, sink=0.02)
    lie["R"] = reach_to(S, lie, "R", (0.24, 0.14, 0), z=0.07, pole=(0.5, -1, 0.4), like=reel["R"])
    lie["L"] = reach_to(S, lie, "L", (-0.22, -0.12, 0), z=0.07, pole=(1, 0, 0.5), like=reel["L"])
    tip = plus(mixk(sway, lie, 0.5), hip=(0, 0, 0.03))
    land = plus(lie, hd=(-8, 0, 0), fR=(0, 0, 0.06), fL=(0, 0, 0.05), limp=-0.5)
    reb = plus(lie, hip=(0, 0, 0.02), tr=(-6, 0, 0), hd=(-10, 0, 0))
    death(act, 1.5, [(0, W0), (0.1, reel, "o"), (0.32, kneel, "i"), (0.46, sway), (0.6, tip, "i"), (0.7, land, "l"), (0.78, reb, "o"), (0.9, lie, "i"), (1, lie)],
          0.7, {"R": (0.16, 0.42, (0.68, -0.05), flat_w(20), 0.08),
                "L": (0.2, 0.45, (-0.58, 0.2), facing((-0.08, 0.05, 1), (-0.4, 1, 0)), 0.05)}, skip=S.plume)
