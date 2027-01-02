"""Berserker: burly bearded warrior in a bear pelt hood with two hand axes."""
from kit.allies import *

PELT, PELT_D, PELT_L = "#74502c", "#3c2814", "#a07a4c"
MANE, MANE_D, MANE_L = "#9a7444", "#5a3e22", "#c4a06c"
BEARD, BEARD_D, BEARD_L = "#a0521e", "#5a280e", "#cc8040"


def pelt(**kw):
    return fur(PELT, PELT_D, PELT_L, **kw)


def mane(**kw):
    return fur(MANE, MANE_D, MANE_L, **kw)


def pelt_back(t, c):
    # darker along the spine
    c = c * (0.85 + 0.25 * sstep(0.2, 0.6, t.z))[:, None]
    return over(c, PELT_D, np.exp(-((t.u - 0.5) / 0.12) ** 2) * 0.5)


def build():
    m = Model("berserker", unit=1.0, tex=512, height=1.0)
    S = Soldier(m, hip=0.33, hipw=0.105, chest=0.50, neck=0.62, head=0.65, top=1.0, shw=0.215, shz=0.585,
                arm=(0.165, 0.16), spread=42, lean=0.03, ankle=0.08, foot=0.115, stance=0.025, hand=0.055)

    SKIN = "#c88c5c"
    skin = Mat(SKIN, "skin", amount=0.3, dark="#8e5234")
    jerk = leather("#5a3a22", "#2e1a0e", "#7e5a3c", amount=0.6)
    hide = leather("#7a4a26", "#44260f", "#a87448")
    dark = leather("#4e3220", "#2a1a10", "#76523a")
    iron = steel("#74767c", "#3c3e46", "#b0b2b8", metal=0.6)
    green = cloth("#5e7a34", "#34461c", "#86a050", amount=0.6)

    # ---- barrel chest in a sleeveless jerkin
    def pecs(P, a, z):
        P = P.copy()
        fr = np.maximum(np.cos(a), 0)
        P[..., 1] += 0.018 * fr * np.exp(-((np.abs(P[..., 0]) - 0.09) / 0.07) ** 2 - ((z - 0.54) / 0.05) ** 2)
        return P
    F = Form([(0.25, 0.12, 0.10, 0.10, 0.0),
              (0.30, 0.17, 0.135, 0.13, 0.0),
              (0.39, 0.175, 0.155, 0.13, 0.01),
              (0.47, 0.20, 0.165, 0.145, 0.02),
              (0.55, 0.222, 0.165, 0.155, 0.028),
              (0.61, 0.20, 0.14, 0.14, 0.03),
              (0.65, 0.12, 0.11, 0.11, 0.035),
              (0.70, 0.085, 0.08, 0.08, 0.04)], n=2.5, warp=pecs)

    def hole(t):
        # armholes and the open neck
        x = np.abs(t.x)
        arm = (np.hypot((t.z - 0.575) / 0.085, (t.y - 0.03) / 0.1) - 1) * 0.09
        arm = np.where(x > 0.13, arm, 1.0)
        neck = np.where(t.y > 0.03, (0.50 + x * 1.5) - t.z, 0.64 - t.z)
        return np.minimum(arm, neck)

    def strap(t):
        # baldric from the right shoulder to the left hip
        return np.abs((t.z - 0.50) - t.x * 0.62) - 0.024

    def jp(t, c):
        c = c * (0.75 + 0.3 * sstep(0.42, 0.6, t.z) - 0.35 * sstep(0.03, 0.0, hole(t)))[:, None]
        c = c * (1 - 0.4 * line(np.abs(t.x) - 0.11, 0.003, 0.003))[:, None]
        return c * (1 - 0.4 * sstep(0.015, 0.0, strap(t)))[:, None]

    def sp(t, c):
        d = strap(t)
        c = c * (0.8 + 0.3 * sstep(0, -0.015, d))[:, None]
        u = t.x * 1.18
        return rivets(c, (u / 0.07) % 1 * 0.07, d + 0.024, [(0.035, 0.0)], 0.008, "#a8a8a8", "#2a1a10")
    S.add(F.mesh([0.26, 0.30, 0.40, 0.47, 0.53, 0.575, 0.615, 0.65, 0.69], 14, cap0=(0, 0, 0.245)), S.torso_w,
          (shade(jerk, jp), [(lambda t: fill(hole(t), 0.004), skin), (lambda t: fill(strap(t), 0.003), shade(hide, sp))]), texel=1.3)
    S.add(band(F, 0.375, 0.44, 0.022, 0.022, 14), S.torso_w,
          shade(hide, lambda t, c: rivets(c * (0.8 + 0.3 * np.sin(t.v * 3.14))[:, None], ((t.u * 16) % 1) * 0.065, t.z, [(0.032, 0.4075)], 0.008, "#a0a0a0", "#2a1a10")))
    buckle(S, F.front(0, 0.407, 0.024), (0, 1, 0), 0.042, 0.038, iron)

    # ---- ragged skirt
    S.group("skirt")
    skc = shade(jerk, lambda t, c: c * (0.85 + 0.25 * t.v)[:, None])
    for i, (nm, a0, a1, dr, L, n) in enumerate((("skF", -22, 22, "F", 0.19, 2), ("skFR", 18, 88, "FR", 0.16, 3), ("skFL", -88, -18, "FL", 0.16, 3),
                                                ("skR", 84, 150, "R", 0.15, 3), ("skL", -150, -84, "L", 0.15, 3), ("skB", 146, 214, "B", 0.16, 3))):
        pm = panel(F, a0, a1, 0.39, L, 0.07, 0.016 + (0.008 if dr == "F" else 0), n * 2, 2, hem=jag(n, 0.28, i), bulge=0.01)
        S.add(pm, hang(S, pm, nm, dr, 0.39, L, gain=0.85), shaggy(skc, n, 0.35), texel=1.0)

    # ---- legs
    S.group("legs")
    Lg = S.legL
    Lg.prof = [(-0.3, 0.078, 0.082), (0.2, 0.088, 0.092), (0.9, 0.07, 0.072), (1.3, 0.066, 0.068)]
    S.add(Lg.mesh([-0.3, 0.3, 0.9, 1.2], 8), S.leg_w(), green, sym=True)
    Lb = Limb(Lg.J, prof=[(0.95, 0.08, 0.082), (1.3, 0.072, 0.074), (1.8, 0.066, 0.07), (2.15, 0.07, 0.076)])
    S.add(Lb.mesh([1.15, 2.15], 8), "shin.R", shade(dark, lambda t, c: c * (1 - 0.4 * line((t.v * 3) % 1 - 0.5, 0.06, 0.05))[:, None]), sym=True)
    S.add(Lb.mesh([0.98, 1.08, 1.45], 10, [-0.015, 0.024, 0.006],
                  sf=lambda a, i, s: s + (0.14 if i == 2 and int(round(a / TAU * 10)) % 2 else 0)), "shin.R", shaggy(mane(), 5, 0.3), sym=True)
    S.add(boot(S, 0.074, 0.155, 0.1), "foot.R", soled(dark), sym=True)

    # ---- bare arms
    S.group("arms")
    A = S.armL
    A.prof = [(-0.3, 0.06, 0.06), (0.05, 0.08, 0.08), (0.3, 0.074, 0.076), (0.6, 0.068, 0.074, 0, 0.008), (0.95, 0.058, 0.06),
              (1.25, 0.064, 0.066), (1.6, 0.058, 0.058), (2.05, 0.048, 0.048)]

    def muscle(t, c):
        s_ = A.station(t.p)
        c = c * (1 - 0.22 * line(s_ - 0.38, 0.04, 0.06) - 0.15 * line(s_ - 0.98, 0.04, 0.06))[:, None]
        return over(c, "#e0a878", np.exp(-((s_ - 0.12) / 0.15) ** 2) * 0.3)
    S.add(A.mesh([-0.25, 0.0, 0.25, 0.45, 0.68, 0.98, 1.4], 8, cap0=-0.4), S.arm_w(0.22, 0.4), shade(skin, muscle), sym=True)

    def bracer(t, c):
        c = c * (1 - 0.45 * line(t.v - 0.5, 0.03, 0.03))[:, None]
        u = (t.u * 6) % 1 - 0.5
        c = rivets(c, u * 0.07, (t.v - 0.5) * 0.2, [(0, -0.022), (0, 0.022)], 0.009, "#b0b0b0", "#2a1a10")
        return c
    S.add(A.mesh([1.3, 1.34, 2.0, 2.06], 8, [-0.006, 0.014, 0.014, -0.01], crease=(1, 2)), "fore.R", shade(hide, bracer), sym=True, texel=1.3)

    # ---- pelt over the shoulders and down the back
    S.group("pelt")
    S.pauldron_bones(S.sh + (0.0, 0, 0.02))
    S.pad_follow = 0.35

    def mantle_w(P):
        k = sstep(0.12, 0.26, np.abs(P[:, 0])) * 0.9
        r = (P[:, 0] > 0).astype(float)
        return {"chest": 1 - k, "pad.R": k * r, "pad.L": k * (1 - r)}
    Mf = Form([(0.52, 0.265, 0.17, 0.175, 0.03), (0.60, 0.265, 0.175, 0.18, 0.03), (0.655, 0.22, 0.16, 0.165, 0.03), (0.70, 0.14, 0.13, 0.13, 0.03)], n=2.6)
    S.add(ruff(Mf, 26, 334, 0.70, 0.575, 0.0, 0.035, n=12, depth=0.35, seed=3, puff=0.035, rows=3,
               zf=lambda a: -0.015 * math.sin(a) ** 2 - 0.05 * max(0, math.cos(a))), mantle_w,
          shaggy(shade(mane(), lambda t, c: c * (0.8 + 0.35 * t.v)[:, None]), 12, 0.45), texel=1.2)
    S.cape = cloak(S, 0.64, 0.19, 0.28, 0.45, 0.16, shaggy(shade(pelt(), pelt_back), 5, 0.3),
                   bones=3, nu=10, nv=4, wrap=0.12, flare=0.12, folds=2.5, depth=0.02,
                   hem=lambda u: (1 - 0.25 * abs(u * 2 - 1) ** 2) * jag(5, 0.16, 7, 0.6)(u))

    # ---- head
    S.group("head")
    head(S, skin, SKIN, iron)

    # ---- gear
    S.group("gear")
    for s in "RL":
        S.wield(s)
        hand(S, s, 0.064, skin, "#7a4028")
        axe(S, s, z=0.30, s=1.15, below=0.13)

    animate(S)
    return m


def head(S, skin, SKIN, iron):
    H = Head(S, (0, 0.08, 0.755), 0.135, jaw=1.15, chin=1.05)
    A = np.radians([-80, -55, -32, -12, 12, 32, 55, 80])
    zs = [-0.9, -0.6, -0.36, -0.1, 0.18, 0.5]
    P = np.array([H.F.pt(A, z * H.s) for z in zs])

    def stubble(t, c, x, y, z):
        # beard creeping up the cheeks
        d = z - (-0.55 + 0.75 * sstep(0.4, 1.0, np.abs(x)))
        return over(c, BEARD_D, fill(d, 0.04))
    S.add(surf(P, False, cap0=H.p(0, 0.2, -0.98), out=H.c), "head",
          face_mat(H, SKIN, angry=1.0, mouth=None, eye_r=0.2, eye_z=-0.06, iris="#3a4a2a", tall=0.9, extra=stubble, blush="#c0603c", shade_="#8e4c30"), texel=2.5)
    nose(H, shade(skin, lambda t, c: over(c, "#c06040", 0.35)), z=-0.30, size=1.5, out=0.3)
    hm = fur(BEARD, BEARD_D, BEARD_L, scale=55)
    brows(H, Mat("#7a3a14", "matte"), z=0.15, angry=1.2, th=0.1, w=0.27, out=0.07)
    beard(S, H, hm, iron)
    hood(S, H)


def beard(S, H, hm, iron):
    c = H.c
    # (z, half width, front, back, y) of the beard mass, in model units from the head centre
    rows = [(-0.30, 0.03, 0.03, 0.03, 0.165), (-0.25, 0.05, 0.045, 0.045, 0.16), (-0.19, 0.07, 0.06, 0.06, 0.145),
            (-0.13, 0.10, 0.08, 0.08, 0.105), (-0.085, 0.125, 0.105, 0.09, 0.06), (-0.05, 0.13, 0.10, 0.08, 0.04)]
    B = Form(rows, n=2.2, c=c)
    pts = [c + V(0, 0.08, -0.08), c + V(0, 0.14, -0.18), c + V(0, 0.163, -0.28), c + V(0, 0.17, -0.39)]
    S.beard = S.m.chain("beard", "head", pts)

    def bw(P):
        v = np.clip((pts[0][2] - P[:, 2]) / 0.31, 0, 1) * 3 - 0.4
        h = np.clip(1 - (v + 0.4) * 2.2, 0, 1)
        out = {"head": h}
        out[S.beard[0]] = np.clip(1 - v, 0, 1) * (1 - h)
        out[S.beard[1]] = np.clip(1 - np.abs(v - 1), 0, 1) * (1 - h)
        out[S.beard[2]] = np.clip(v - 1, 0, 1)
        return out

    def braid(t, col):
        q = t.p - c
        x = q[:, 0]
        k = ((q[:, 2] + np.abs(x) * 1.0) / 0.05) % 1
        mid = sstep(-0.12, -0.16, q[:, 2])
        col = col * (1 - 0.5 * mid * sstep(0.35, 0.0, k) + 0.2 * mid * sstep(0.4, 0.8, k) - 0.35 * mid * line(x, 0.004, 0.004))[:, None]
        a = np.arctan2(x, q[:, 1] - 0.06)
        col = col * (1 - 0.25 * (0.5 + 0.5 * np.sin(a * 16 + q[:, 2] * 25)) * (1 - mid))[:, None]
        # scowl under the moustache
        d = sd_path(x, q[:, 2], [(-0.03, -0.108), (0, -0.098), (0.03, -0.108)], [0.004, 0.009, 0.004])
        return over(col, "#2e1008", fill(d, 0.003) * (q[:, 1] > 0.1))

    def zf(a, i, z):
        # sides climb to the temples, the front dips under the mouth
        k = i / 5
        return z + k ** 2 * (0.06 * abs(math.sin(a)) ** 2 - 0.03 * max(0, math.cos(a)) ** 6)
    S.add(B.mesh([r[0] for r in rows], 10, zf=zf), bw, shade(hm, braid), texel=1.5)
    # moustache
    S.add(tuft(H.f(0.02, -0.50, 0.14), H.f(0.62, -1.15, 0.42), 0.028, 0.02, bend=(0.015, 0.025, 0.01), side=(0, 1, 0), n=4, seg=5), "head", hm, sym=True)
    # ring and tail
    r0 = c + V(0, 0.165, -0.30)
    S.add(lathe2([(0.026, -0.022), (0.037, -0.015), (0.037, 0.015), (0.028, 0.022)], 7, crease=(1, 2)), S.beard[2], iron, t=r0)
    S.add(tuft(r0, r0 + V(0, 0.005, -0.10), 0.036, 0.034, n=4, seg=6, side=(0, 1, 0)), S.beard[2], hm)
    # locks at the jaw
    b = B.pt(math.radians(60), -0.08, -0.015)
    S.add(tuft(b, b + V(0.0, 0.06, -0.13), 0.035, 0.022, bend=(0.012, 0.01, 0), side=(0.8, 0.6, 0), n=3, seg=4), bw, hm, sym=True)


def hood(S, H):
    """The bear's head and the pelt that hangs from it, as one sculpt."""
    c = H.c + V(0, 0, -0.02)

    def p(x, y, z):
        return c + V(x, y, z)
    T = 440
    sc = S.m.sculpt(k=0.04, tris=T, name="hood", texel=1.4, res=0.006)
    S.tris["head"] = S.tris.get("head", 0) + T

    def bp(t, col):
        q = t.p - c
        x, y, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
        col = col * (0.78 + 0.35 * sstep(-0.15, 0.25, z))[:, None]
        # pale muzzle
        col = over(col, "#b08a58", sstep(0.12, 0.17, y) * sstep(0.06, 0.09, z) * (1 - 0.5 * sstep(0.15, 0.19, z)) * 0.9)
        # lip line
        col = over(col, "#2a140a", line(z - 0.098, 0.005, 0.004) * sstep(0.12, 0.16, y))
        # eyes
        e = sd_ell(x, z, 0.07, 0.168, 0.019, 0.011, 25)
        fr = sstep(0.07, 0.10, y)
        col = over(col, "#2a160a", fill(e - 0.012, 0.008) * fr * 0.85)
        col = over(col, "#c88a2a", fill(e, 0.003) * fr)
        col = over(col, "#140a06", fill(sd_circ(x, z, 0.066, 0.168, 0.008), 0.003) * fr)
        col = over(col, "#fff4d8", fill(sd_circ(x, z, 0.072, 0.172, 0.0035), 0.002) * fr)
        return col
    fm = shade(pelt(axis=(0, 1, 0.6)), bp)
    sc.add(ball(p(0, -0.01, 0.135), (0.16, 0.16, 0.115)), "head", fm)             # skull
    sc.add(ball(p(0.095, 0.03, 0.115), (0.075, 0.09, 0.065)), "head", fm, sym=True)  # cheeks
    snout = limb(p(0, 0.10, 0.13), p(0, 0.215, 0.122), 0.072, 0.05, flat=0.78, side=(0, 0, 1))
    sc.add(snout.clip(plane(p(0, 0, 0.088), (0, 0, -1)), 0.01), "head", fm, k=0.03)
    sc.add(limb(p(0.035, 0.135, 0.18), p(0.10, 0.09, 0.198), 0.016, 0.018), "head", fm, k=0.025, sym=True)  # brow
    sc.add(ball(p(0, -0.05, 0.02), (0.165, 0.14, 0.16)), "head", fm)               # drape
    sc.add(limb(p(0, -0.08, -0.04), p(0, -0.15, -0.15), 0.13, 0.12), "head", fm)
    sc.add(limb(p(0.135, 0.03, 0.08), p(0.155, 0.0, -0.12), 0.04, 0.035), "head", fm, sym=True)
    # hollow for the face
    lining = Mat("#2e1c10", "matte")
    sc.sub(ball(p(0, 0.10, -0.045), (0.128, 0.16, 0.13)), lining, k=0.015)
    sc.sub(box(p(0, 0.16, -0.15), (0.122, 0.15, 0.1), 0.03), lining, k=0.015)
    # nose
    S.add(ball2(p(0, 0.255, 0.135), (0.038, 0.024, 0.026), 8, 4), "head", Mat("#1e1614", "leather", gloss=0.8, amount=0.2))
    # ears
    ear = ball2((0, 0, 0), (0.046, 0.022, 0.046), 7, 4)
    S.add(ear, "head", shade(pelt(), lambda t, col: over(col, "#3a2212", fill(sd_circ(t.x, t.z, 0, -0.004, 0.026), 0.006) * (t.y > 0))),
          M=rotm(0, 30, -20), t=p(0.125, -0.05, 0.225), sym=True)
    # fangs
    tooth = Mat("#e8dcc0", "bone")
    S.add(join([on(pyr(0.012, 0.036, 3), p(0.038, 0.205, 0.095), (0, 0.1, -1)), on(pyr(0.009, 0.022, 3), p(0.017, 0.235, 0.095), (0, 0.1, -1))]),
          "head", tooth, sym=True)
    # shaggy locks framing the face
    for b, e, w, n in (((0.145, 0.05, 0.05), (0.17, 0.06, -0.10), 0.04, (1, 0.3, 0)), ((0.155, -0.02, -0.02), (0.205, -0.02, -0.17), 0.05, (1, 0, 0)),
                       ((0.10, -0.13, 0.04), (0.15, -0.20, -0.12), 0.055, (0.6, -0.8, 0)), ((0.03, -0.16, 0.08), (0.05, -0.25, -0.10), 0.06, (0.2, -1, 0))):
        S.add(tuft(p(*b), p(*e), w, 0.022, bend=V(n) * 0.02, side=n, n=3, seg=4), "head", pelt(), sym=True)


def both(pos, d, e=(0, 0, -1), **kw):
    return dict(R=G(pos, d, e, **kw), L=Gm(pos, d, e, **kw))


def animate(S):
    cloak_motion(S, S.cape, drag=24)
    dangle(S, S.beard, "bd", run=(10, 10), idle=(3, 3), lag=0.1)
    idle = K(hip=(0, 0, -0.045), hr=(0, 0, -10), tr=(12, 0, 0), hd=(-8, 0, 8),
             fR=(0.06, -0.06, 0), fL=(-0.06, 0.06, 0), rR=(0, 0, -28), rL=(0, 0, 15), kR=(0.4, 1, 0.1), kL=(0.4, 1, 0.1),
             R=G((0.37, 0.17, 0.42), (0.3, 0.6, 0.75), (0.5, 0.7, -0.6), st=0.5),
             L=G((-0.37, 0.18, 0.45), (-0.3, 0.5, 0.8), (-0.5, 0.75, -0.55), st=0.5))
    act = Act(S, idle)
    act.late.append(lambda p, k: keep_up(S, p, S.cape, 0.05, (0, -0.5, 0)))
    act.late.append(lambda p, k: keep_up(S, p, S.beard, 0.05, (0.8, 0.3, 0)))

    # restless: heaving breath, then both axes shaken overhead in a roar
    roar = both((0.40, 0.16, 0.74), (0.5, -0.1, 0.85), (0.2, 1, 0.0), pole=(1, -0.3, -0.6), st=0.6)

    def breathe(k, t):
        b = wave(t, 0, 6)
        r = keys(t, (0, 0), (0.6, 0), (0.68, 1), (0.8, 1), (0.9, 0), (1, 0))
        pre = bump(t, 0.55, 0.6, 0.65)
        sh = wave(t, 0, 24) * r
        k = plus(k, hip=(0.01 * wave(t), 0, 0.01 * b - 0.02 * pre + 0.03 * r), tr=(3 * b + 8 * pre - 22 * r, 2 * wave(t), 0),
                 hd=(2 * wave(t, 0.1, 6) + 6 * pre - 14 * r, 0, 6 * sh), bd=-6 * r, bds=10 * sh, cp=10 * r)
        for s, sx in (("R", 1), ("L", -1)):
            g = mixg(k[s], roar[s], r)
            k[s] = moved(g, (0, 0, 0.012 * wave(t, 0.1 * sx, 6) + 0.02 * sh * sx), (5 * sh * sx, 0, 0))
        return k
    act.breathe(6.0, breathe)

    # wild charge, axes pumping
    body = K(R=G((0.39, 0.12, 0.47), (0.4, 0.75, 0.55), (0.2, 0.6, -0.75), pole=(0.7, -1, -0.3), st=0.6),
             L=G((-0.39, 0.12, 0.47), (-0.4, 0.75, 0.55), (-0.2, 0.6, -0.75), pole=(0.7, -1, -0.3), st=0.6), hd=(-8, 0, 0), bdd=-12.0)

    def pump(k, t, c, b):
        k["R"] = moved(k["R"], (0, -0.12 * c, -0.07 * c), (22 * c, 0, 0))
        k["L"] = moved(k["L"], (0, 0.12 * c, 0.07 * c), (-22 * c, 0, 0))
        return k
    act.run(1.0, 13 / 24, body, duty=0.34, lift=0.11, drop=0.055, bob=0.036, lean=18, twist=15, roll=7, sway=0.025, nod=4, arms=pump, kick=1.0, reach=0.05, width=0.0)

    # double chop, the left axe a beat behind the right
    N = 21
    hit = 9 / N
    up = (1, 0.4, 0.0)
    W = ((0.37, 0.06, 0.88), (0.45, -0.45, 0.78), (-0.2, 0.85, 0.55))
    X = ((0.22, 0.40, 0.53), (-0.15, 0.95, 0.2), (-0.3, 0.15, -1))
    Y = ((0.19, 0.37, 0.46), (-0.25, 0.95, -0.1), (-0.3, -0.2, -1))
    wind = K(idle, hip=(0, -0.05, -0.02), hr=(-3, 0, -6), tr=(-14, 0, -6), hd=(-8, 0, 0), look=0.8, bd=-20.0, cp=-5.0)
    wind2 = plus(wind, tr=(-4, 0, 0), hip=(0, -0.01, 0.01))
    strike = K(wind, hip=(0, 0.11, -0.08), hr=(3, 0, 4), tr=(22, 0, 6), hd=(-10, 0, 0), fL=(-0.06, 0.17, 0), rR=(20, 0, -25), bd=-30.0, cp=15.0)
    follow = K(strike, hip=(0, 0.12, -0.09), tr=(25, 0, 8), bd=-10.0, cp=25.0)
    hold = plus(follow, tr=(-3, 0, 0), hip=(0, 0, 0.01), cp=-20.0, bd=15.0)
    body_t = track((0, idle), (0.24, wind, "o"), (0.31, wind2), (hit, strike, "i"), (0.55, follow, "o"), (0.70, hold), (1, idle))

    def arm(s, lag):
        f = G if s == "R" else Gm
        sx = 1 if s == "R" else -1
        dz = 0.0 if s == "R" else 0.04
        w = via(f(*W, pole=up, st=0.6), (0.7 * sx, 0.3, 0.7), (0.06 * sx, 0.03, 0))
        w2 = moved({n: v for n, v in w.items() if n not in ("via", "arc")}, (0, -0.03, 0.02), (-12, 0, 0))
        x = via(f(V(X[0]) + (0, 0, dz), X[1], X[2], pole=(1, -0.2, -0.5), st=0.7), (0.5 * sx, 0.45, 0.8), (0.08 * sx, 0.06, 0.08))
        y = f(V(Y[0]) + (0, 0, dz), Y[1], Y[2], pole=(1, -0.2, -0.5), st=0.7)
        h = moved(y, (0, 0, 0.015))
        back = via(idle[s], arc=(0.06 * sx, 0, 0.02))
        return track((0, idle[s]), (0.24 + lag, w, "o"), (0.31 + lag, w2), (hit + lag, x, "i"), (0.55 + lag, y, "o"), (0.70 + lag, h), (1, back))
    tR, tL = arm("R", 0.0), arm("L", 2 / N)

    def chop(t):
        k = steps(body_t(t), body_t, t, 0.035)
        k["R"], k["L"] = tR(t), tL(t)
        return k
    act.clip("attack", N / 24, chop, hit=hit)

    # snaps back with a snarl
    flinch = K(idle, tr=(-14, 8, 16), hd=(-16, 10, 14), look=0.0, bd=-30.0, bds=20.0, cp=20.0,
               R=G((0.44, 0.06, 0.56), (0.6, 0.3, 0.75), (0.3, 0.9, -0.5), st=0.3),
               L=G((-0.40, 0.14, 0.60), (-0.5, 0.4, 0.75), (-0.3, 0.9, -0.5), st=0.3))
    act.keyed("hit", 0.42, [(0, idle), (0.2, flinch, "O"), (0.4, plus(flinch, tr=(6, -3, -4), bd=35.0, bds=-30.0, cp=-15.0)), (1, idle)])

    # one last defiant roar, then pitches forward onto his face
    W0 = to_world(S, idle)
    reel = to_world(S, K(idle, hip=(0, -0.05, -0.02), hr=(-5, 0, -6), tr=(-18, 6, 8), hd=(-20, 8, 6), look=0, bd=-25.0, cp=20.0,
                         **both((0.42, 0.06, 0.70), (0.6, 0.1, 0.8), (0.2, 1, -0.2), pole=(1, -0.3, -0.5))))
    sag = K(hip=(0, 0.0, -0.13), hr=(10, 0, 6), tr=(26, -6, 6), hd=(20, -8, 0), look=0, plant=0.0, bd=-20.0, cp=5.0,
            fR=(0.06, -0.12, 0.0), fL=(-0.06, 0.04, 0.0), rR=(40, 0, -20), rL=(10, 0, 15), kR=(0.4, 1, -0.2), kL=(0.4, 1, 0))
    sag["R"] = reach_to(S, sag, "R", (0.10, 0.10, -0.28), pole=(0.5, -1, 0), like=reel["R"])
    sag["L"] = reach_to(S, sag, "L", (-0.10, 0.12, -0.28), pole=(0.5, -1, 0), like=reel["L"])
    lie = K(hip=(0, 0.14, -0.2), hr=(84, 0, 12), tr=(-4, 0, 8), hd=(-16, 0, -50), look=0, calm=1.0, plant=0.0, press=-1.0, cp=-14.0, bd=0.0,
            fR=(0.09, -0.12, 0.0), fL=(-0.12, -0.06, 0.0), rR=(60, 70, -30), rL=(60, -70, 30), kR=(1, 0.2, -0.3), kL=(1, 0.2, -0.3))
    lie = settle(S, lie, sink=0.02)
    lie["R"] = reach_to(S, lie, "R", (0.25, 0.16, 0), z=0.075, pole=(0.5, -1, 0.4), like=reel["R"])
    lie["L"] = reach_to(S, lie, "L", (-0.26, 0.02, 0), z=0.075, pole=(0.5, -1, 0.4), like=reel["L"])
    tip = plus(mixk(sag, lie, 0.5), hip=(0, 0, 0.03), cp=20.0)
    land = plus(lie, hd=(-8, 0, 0), fR=(0, 0, 0.07), fL=(0, 0, 0.06), cp=20.0)
    reb = plus(lie, hip=(0, 0, 0.02), tr=(-6, 0, 0), hd=(-10, 0, 0), cp=5.0)
    death(act, 1.5, [(0, W0), (0.12, reel, "o"), (0.22, plus(reel, hd=(0, 0, -12))), (0.42, sag), (0.56, tip, "i"), (0.67, land, "l"), (0.76, reb, "o"), (0.9, lie, "i"), (1, lie)],
          0.67, {"R": (0.22, 0.42, (0.70, 0.0), flat_w(40), 0.08),
                 "L": (0.25, 0.46, (-0.70, 0.2), flat_w(-70), 0.08)}, skip=S.cape + S.beard)
