"""Skeleton: a rattling undead soldier in a rusty cap, with a notched sword,
a round wooden shield and a ragged cape. Falls into a heap and rises again."""
import math
import numpy as np
from kit import *
from kit.undead import *


def build():
    m = Model("skeleton", unit=1.0, tex=512, height=1.0, ao_reach=0.15)
    B = Rig(m, "R", hip=0.40, hipw=0.085, chest=0.58, neck=0.68, head=0.72, top=1.0, shw=0.15, shz=0.645,
            arm=(0.15, 0.145), spread=32, lean=0.04, ankle=0.075, foot=0.12, stance=0.02, hand=0.045)
    m.rig = B
    K = Kit(m)
    y = B.y

    BONE, BD, BL = "#d9c6a2", "#8c7050", "#f4e8cc"
    bone = bonemat(BONE, BD, BL, extra=lambda t, c: mix(c, BD, edge_v(0.12, 0.12, 0.1)(t) * 0.5))
    bone2 = bonemat(BONE, BD, BL)
    rust = rusty("#6e4c34", "#7a4428", "#857a6c", "#33221a")
    rust_e = rusty("#6e4c34", "#7a4428", "#857a6c", "#33221a", mask=edge_v(0.18, 0, 0.06))
    leather = leathermat("#5a3a22", "#2a1a10", "#80603e")
    bootm = leathermat("#6a4428", "#301c10", "#94683e", extra=tint("#24160c", lambda t: 1 - sstep(0.015, 0.025, t.z)))

    # ------------------------------------------------------------ skull
    hc, hr = V(0, 0.075, 0.835), 0.128
    m.bone("jaw", "head", hc + V(0, 0.12, -0.36) * hr, hc + V(0, 0.86, -0.96) * hr)
    skullhead(m, hc, hr, "head", "jaw", BONE, BD, BL, glow="#6a10d8", core="#c890ff", socket="#3a1060", tris=350, angry=0.4)

    # rusty cap with cheek guards
    RS = ("#6e4c34", "#7a4428", "#857a6c", "#33221a")
    cc = hc + V(0, -0.014, 0.035)
    Rc = rotm(-16, 0, 0)
    cap = shell([(0.122, -0.01), (0.131, 0.006), (0.124, 0.035), (0.108, 0.078), (0.062, 0.115)], 12, sy=1.13, lip=0.016, top=0.127, sharp=50,
                dz=lambda a, i: -0.04 * np.maximum(-np.cos(a), 0) * max(0, 1 - i / 3))
    capm = rusty(*RS, mask=edge_v(0.2, 0, 0.05),
                 extra=over(tint("#2a180c", lambda t: line(t.v, 0.3, 0.012, 0.02), 0.8),
                            tint("#b0a490", lambda t: 1 - sstep(0.02, 0.035, np.hypot(((t.u * 10) % 1 - 0.5) * 0.4, (t.v - 0.22) * 1.0)), 0.9)))
    K.add(cap.xf(Rc, cc), "head", capm, texel=1.3)
    ridge = [cc + Rc @ V(0, 0.142 * math.cos(a), 0.127 * math.sin(a) + 0.002) for a in np.linspace(0.1, math.pi + 0.15, 7)]
    K.add(band(ridge, 0.014, 0.01, lambda c: c - cc), "head", rusty("#7e6048", "#7a4428", "#9a8e80", "#33221a", seed=3))

    def cheek(u, v):
        # curved guard hugging the side of the skull
        a = math.radians(lerp(-128, -62, u) * (1 - v) + lerp(-100, -72, u) * v)
        r = lerp(0.124, 0.098, v ** 1.2)
        return V(-math.sin(a) * r, math.cos(a) * r * 1.13, 0.01 - 0.135 * v * (0.85 + 0.15 * math.sin(u * math.pi)))
    K.add(patch(cheek, 3, 2, lip=0.012, flip=True).xf(Rc, cc), "head", rusty(*RS, mask=edge_uv(0.15, 0.08)), sym=True)
    K.add(stud(cc + Rc @ V(0.124, 0.02, 0.04), Rc @ V(1, 0.1, 0.2), 0.022, 0.014, 5), "head", rust_e, sym=True)

    # ------------------------------------------------------------ spine and ribs
    sy = lambda z: y(z) - 0.06
    vert = bonemat(BONE, BD, BL, extra=lambda t, c: mix(c, "#5a4430", (np.sin(t.z * 190) > 0.5) * 0.7))
    K.add(sweep([(0, sy(0.42), 0.41), (0, sy(0.47) + 0.012, 0.47), (0, sy(0.53), 0.53)], [0.026, 0.021, 0.024], 5, rows=0, cap0=True, cap1=True), "spine", vert)
    K.add(sweep([(0, sy(0.52), 0.52), (0, sy(0.6) - 0.012, 0.60), (0, sy(0.68) + 0.01, 0.68), (0, 0.045, 0.78)], [0.022, 0.022, 0.021, 0.02], 5, rows=0, cap0=True), "chest", vert)

    ribs = [(0.648, 0.088, 0.072), (0.607, 0.112, 0.088), (0.566, 0.114, 0.09), (0.527, 0.096, 0.076)]
    for i, (z, rx, ry) in enumerate(ribs):
        cy = sy(z) + ry
        end = 0.95 if i < 3 else 0.72
        pts = []
        for u in np.linspace(0.03, end, 6):
            a = u * math.pi
            pts.append((0.008 + math.sin(a) * rx, cy - math.cos(a) * ry, z + 0.012 - 0.04 * u ** 1.2))
        K.add(sweep(pts, [(0.013, 0.011), (0.016, 0.012), (0.015, 0.012), (0.011, 0.01)], 3, rows=0, side=(0, 0, 1), cap1=i == 3, phase=90), "chest", bone2, sym=True)
    K.add(sweep([(0, sy(0.648) + 0.138, 0.632), (0, sy(0.607) + 0.170, 0.582), (0, sy(0.566) + 0.174, 0.54), (0, sy(0.55) + 0.165, 0.51)],
                [(0.028, 0.013), (0.021, 0.013), (0.019, 0.012), (0.008, 0.008)], 4, rows=0, side=(1, 0, 0), cap0=True), "chest", bone2)
    K.add(longbone((0.02, sy(0.648) + 0.13, 0.64), B.sh + V(-0.01, 0, 0.012), 0.014, 1.4, 4, lite=True), "chest", bone, sym=True)
    # collar
    K.add(stack([(0.66, 0.10, 0.085, 0.035), (0.676, 0.108, 0.092, 0.035), (0.70, 0.068, 0.064, 0.04)], 8, sharp=45,
                warp=lambda P: P + np.dstack([np.zeros(P.shape[:2]), np.zeros(P.shape[:2]), -0.025 * np.clip((P[..., 1] - 0.03) / 0.09, 0, 1)])), "chest", rust_e)

    # ------------------------------------------------------------ pelvis
    pz = 0.415
    for k in (1, -1):
        wing = [V(0.02 * k, -0.05, pz + 0.02), V(0.09 * k, -0.04, pz + 0.05), V(0.115 * k, 0.02, pz + 0.035), V(0.085 * k, 0.03, pz - 0.02), V(0.03 * k, 0.06, pz - 0.05)]
        K.add(sweep(wing, [(0.02, 0.014), (0.035, 0.014), (0.03, 0.014), (0.022, 0.018), (0.014, 0.012)], 4, rows=0, side=(0, 0, 1), cap1=True), "hips", bone2)
    K.add(sweep([(0, -0.055, pz + 0.05), (0, -0.06, pz), (0, -0.04, pz - 0.05)], [(0.035, 0.016), (0.03, 0.016), (0.01, 0.01)], 4, rows=0, side=(1, 0, 0), cap0=True), "hips", bone2)
    K.add(stack([(pz - 0.005, 0.122, 0.085, 0.0), (pz + 0.03, 0.118, 0.082, 0.0)], 10, warp=lambda P: P + np.dstack([P[..., 0] * 0, P[..., 0] * 0, P[..., 0] * 0.15])), "hips", leather)
    K.add(cube((0.02, 0.088, pz + 0.015), (0.022, 0.008, 0.022)), "hips", rust)
    # loincloth scraps
    rag = clothmat("#6a4a30", "#3a2618", "#8a6a48", hem=0.5)
    for fb, L in ((1, 0.13), (-1, 0.11)):
        P, UV = drape(lambda u: V((u - 0.5) * 0.11, fb * 0.085, pz + 0.01), lambda u: V((u - 0.5) * 0.09, fb * 0.11, pz - L), 4, 2, ragged(4, 0.45, seed=fb + 5))
        K.add(cloth(P, UV, outward=(0, fb, 0)), "hips", rag)

    # ------------------------------------------------------------ limbs
    sh, el, wr, hp, kn, an = B.sh, B.el, B.wr, B.hp, B.kn, B.an
    K.add(longbone(sh, el, 0.019, 1.7, 5, lite=True), "arm.R", bone, sym=True)
    off = norm(np.cross(B.fd, (0, 0, 1))) * 0.013
    K.add(longbone(el + off * 0.5, wr + off, 0.015, 1.6, 4, lite=True, bow=off * 0.6), "fore.R", bone, sym=True)
    K.add(longbone(el - off * 0.5, wr - off, 0.013, 1.5, 3, lite=True, bow=-off * 0.6), "fore.R", bone, sym=True)
    # pauldron
    pc = sh + V(0.01, 0, 0.015)
    K.add(shell([(0.074, -0.015), (0.077, 0.0), (0.06, 0.03), (0.03, 0.048)], 8, sy=1.1, sq=2.4, lip=0.01, top=0.053, sharp=45).xf(rotm(0, 35, 0), pc), "arm.R", rust_e, sym=True)
    K.add(shell([(0.066, -0.05), (0.066, -0.012)], 4, arc=(-165, -15), sy=1.1, lip=0.0).xf(rotm(0, 45, 0), pc), "arm.R", rust_e, sym=True)

    K.add(longbone(hp, kn, 0.022, 1.7, 5, lite=True, bow=(0.005, 0.01, 0)), "thigh.R", bone, sym=True)
    K.add(blob(kn + V(0, 0.012, 0), (0.034, 0.032, 0.032), 6, 3), "shin.R", bone2, sym=True)
    K.add(along(kn, an, [(0.0, 0.026), (0.2, 0.02), (0.4, 0.02)], 5), "shin.R", bone2, sym=True)
    # boots
    K.add(along(kn, an, [(0.27, 0.02), (0.28, 0.05), (0.30, 0.058), (0.45, 0.054), (0.48, 0.046), (1.05, 0.046)], 7, sharp=50), "shin.R",
          leathermat("#6a4428", "#301c10", "#94683e", extra=over(tint("#8a6a50", lambda t: sstep(0.2, 0.25, t.v) * (1 - sstep(0.5, 0.55, t.v)), 0.5), tint("#1a100a", lambda t: 1 - sstep(0.15, 0.2, t.v)))), sym=True)

    def shoe(secs, n=6):
        rows = []
        for yy, w, tp in secs:
            q = sect(n, w, tp / 2, 2.6, phase=0)
            z = np.where(q[:, 1] < -tp * 0.2, 0.0, q[:, 1] + tp / 2)
            rows.append(np.stack([q[:, 0], np.full(n, yy), z], 1))
        return surf(rows, True, True, True, flip=True)
    K.add(shoe([(-0.065, 0.03, 0.06), (-0.04, 0.048, 0.10), (0.02, 0.052, 0.10), (0.09, 0.058, 0.068), (0.15, 0.05, 0.055), (0.175, 0.025, 0.035)]).xf(None, (an[0], an[1], 0)), "foot.R", bootm, sym=True)

    # ------------------------------------------------------------ hands and gear
    gR = B.mount_on("R", (0, 1, 0.3))
    gL = B.mount_on("L", (1, 0, 0))
    K.add(gR(bonefist(0.045, 1, 0.016)), "hand.R", bone2)
    K.add(gL(bonefist(0.045, -1, 0.012, 2)), "hand.L", bone2)

    # notched rusty sword
    G = lambda mesh, mt, **kw: K.add(gR(mesh), "prop.R", mt, **kw)
    gl_ = B.gloc("R")
    z0, Ls, w = 0.06, 0.37, 0.038
    blade_ = swordblade(z0, Ls, [(0, w, w), (0.25, w, w), (0.31, w * 0.62, w), (0.37, w, w), (0.5, w * 1.02, w), (0.56, w * 1.03, w * 0.65), (0.62, w * 1.05, w), (0.8, w * 1.08, w * 1.05)], 0.011)
    def bl(t, c):
        q = gl_(t)
        c = mix(c, "#3a2618", line(q[:, 1], 0, 0.004, 0.004) * (q[:, 2] < z0 + 0.3) * 0.7)
        return mix(c, "#b8b0a4", sstep(0.6, 0.95, t.u) * 0.6)
    G(blade_, rusty("#857a70", "#8a4a26", "#a8a29a", "#4a3020", extra=bl, amount=0.45, metal=0.55, seed=5), texel=1.6)
    G(sweep([(0, -0.085, z0 + 0.012), (0, -0.06, z0), (0, 0.06, z0), (0, 0.085, z0 + 0.012)], [(0.016, 0.016), (0.014, 0.013), (0.014, 0.013), (0.016, 0.016)], 4, rows=0, side=(1, 0, 0), cap0=True, cap1=True, phase=45), rust)
    G(along((0, 0, -0.06), (0, 0, z0), [(0, 0.016), (1, 0.016)], 5), leather)
    G(crystal((0, 0, -0.075), 0.028, 0.02, 0.025, 5), rust)

    # round shield: +z out of its face
    S_ = lambda mesh, mt, **kw: K.add(gL(mesh), "prop.L", mt, **kw)
    sl = B.gloc("L")
    sr, sz = 0.15, 0.06

    def planks(t):
        q = sl(t)
        x = q[:, 0] / 0.06 + 0.5
        i = np.floor(x)
        tone = 0.85 + 0.25 * ((i * 0.618) % 1)
        c = rgb("#7a4e2c") * tone[:, None]
        f = np.abs(x - i - 0.5)
        c = mix(c, "#2a180c", sstep(0.42, 0.48, f))
        crack = line(q[:, 1] - q[:, 0] * 0.8 - 0.02 * np.sin(q[:, 0] * 60), 0.03, 0.003, 0.003) * (q[:, 0] > 0.03)
        return mix(c, "#1e120a", crack)
    wood = Mat(planks, "wood", axis=B.gaxis("L", (0, 1, 0)), scale=40, amount=0.5)
    S_(turn([(sr * 0.9, sz - 0.012), (sr * 0.9, sz + 0.012)], 12, cap0=True, cap1=(0, 0, 0.02)), wood, texel=1.4)
    S_(turn([(sr * 0.88, sz - 0.018), (sr * 1.02, sz - 0.004), (sr * 0.98, sz + 0.018), (sr * 0.86, sz + 0.02)], 12, sharp=50),
       rusty("#6e4c34", "#7a4428", "#857a6c", "#33221a", extra=tint("#c0b4a0", lambda t: 1 - sstep(0.006, 0.01, np.hypot(((np.arctan2(sl(t)[:, 1], sl(t)[:, 0]) / TAU * 8) % 1 - 0.5) * 0.11, np.hypot(sl(t)[:, 0], sl(t)[:, 1]) - sr * 0.94)), 0.9)))
    S_(turn([(0.05, sz + 0.022), (0.036, sz + 0.05)], 7, cap1=(0, 0, 0.014)), rust_e)
    S_(cube((0, 0, sz - 0.03), (0.012, 0.06, 0.02)), leather)

    # ------------------------------------------------------------ cape
    red = clothmat("#7a2a20", "#3e1410", "#a04a36", grime="#2e1410", hem=0.4, folds=4,
                   extra=lambda t, c: mix(c, "#2a100c", (1 - sstep(0.1, 0.18, cells(t.p, 14, 2)[0])) * sstep(0.4, 0.6, t.v)))
    cz, cy0, cl = 0.69, y(0.68) - 0.07, 0.46
    cpts = [V(0, cy0 - 0.07 * (i / 3) ** 1.2, cz - cl * i / 3) for i in range(4)]
    cape_b = m.chain("cape", "chest", cpts)

    def ctop(u):
        s = u * 2 - 1
        return V(s * 0.125, cy0 + 0.10 * s * s, cz - 0.02 * s * s)

    def cbot(u):
        s = u * 2 - 1
        return V(s * 0.25, cy0 - 0.09 + 0.10 * s * s, cz - cl)
    P, UV = drape(ctop, cbot, 10, 4, ragged(10, 0.38, seed=8), fold=0.018, folds=2.5, out=lambda u, p: V(0, -1, 0),
                  bulge=lambda u, w: V(0, -0.03 * math.sin(w * math.pi), 0))
    cm = cloth(P, UV, outward=(0, -1, 0))
    m.add(cm, uvw(cm, lambda u, v, P: along_w(v * 3, cape_b, None, 0, 0.9)), red)
    K.done()

    # ------------------------------------------------------------ motion
    B.give = {"R": 0.5, "L": 1.0}
    B.sole = (0.14, 0.05)
    carry = ((0.23, 0.16, 0.47), (0.3, 0.8, 0.5), (0.8, 0.1, -0.6), (0.6, -0.6, -0.5))
    guard = ((-0.22, 0.17, 0.50), (-0.55, 0.85, 0.05), (0, 0, 1), (-0.8, -0.5, -0.4))
    base = B.base(hip=(0, 0, -0.04), tr=(12, 0, -10), hd=(-4, 6, 0), look=0.7, fR=(0.03, -0.06, 0), fL=(-0.03, 0.06, 0),
                  rR=(0, 0, -18), rL=(0, 0, 12), kR=(0.5, 1, 0.1), kL=(-0.5, 1, 0.1), W=carry, O=guard, free=0.0,
                  jaw=8.0, cape=6.0, flap=3.0, pop=0.0)

    def extra(p, s, what, t):
        p.rot("jaw", s["jaw"])
        if s["pop"]:
            p.move("head", 0, 0, s["pop"])
        loop = what in ("walk", "idle")
        n = 2 if what == "walk" else 1 if what == "idle" else 3
        for j, b in enumerate(cape_b):
            p.rot(b, s["cape"] * (0.8 if j == 0 else 0.35) + s["flap"] * (0.7 + 0.4 * j) * wave(t, -0.18 * j, n), s["flap"] * 0.5 * wave(t, 0.2 - 0.15 * j, 1 if loop else 2))
    B.hooks.append(extra)

    # walk: loose, clacking, with a hitch in every step
    stride, duty = 0.62, 0.55

    def walk(t):
        s = st(base)
        for sd, k, ph in (("R", 1, 0.0), ("L", -1, 0.5)):
            o, pt = B.step(t + ph, stride, duty, 0.10 if k > 0 else 0.075, heel=-15, toe=25, kick=30, ease_f=lambda u: 0.5 * ease(u) + 0.5 * (1 - (1 - u) ** 2.5))
            s["f" + sd] = o + V(0.015 * k, 0.01, 0)
            s["r" + sd] = V(pt, 0, -12 * k)
        c = math.cos(TAU * t)
        u = (t * 2) % 1
        # sharp drop on contact, springy recovery
        hitk = max(math.exp(-((u) / 0.10) ** 2), math.exp(-((u - 1) / 0.10) ** 2))
        up = math.sin(math.pi * u)
        j1, j2 = rattle(t, 8, 0.1), rattle(t, 6, 0.6)
        cj = math.cos(TAU * jerk(t, 4, 0.45))
        s["hip"] = V(0.022 * math.sin(TAU * t), 0, -0.045 + 0.03 * up - 0.012 * hitk)
        s["hr"] = V(4, 7 * math.sin(TAU * t), 12 * c)
        s["tr"] = V(14 + 6 * hitk - 3 * up, -9 * math.sin(TAU * t - 0.5) + 2 * j1, -6 - 20 * cj)
        s["hd"] = V(-6 + 10 * hitk + 3 * j2, 10 * math.sin(TAU * t - 1.2) + 4 * j1, 8 * cj)
        s["look"] = 0.5
        s["jaw"] = 6 + 16 * abs(math.sin(TAU * t * 2 - 0.6)) * (0.4 + 0.6 * hitk + 0.3)
        s["pop"] = 0.012 * up * up
        add(s, w=(0.01 * j1, 0.05 * c, 0.03 * up + 0.01 * j2), o=(0, -0.04 * c, 0.025 * up))
        s["wq"] = rotm(-14 * c + 10 * hitk, 6 * j2, 0) @ s["wq"]
        s["oq"] = rotm(0, 8 * c, -10 * c) @ s["oq"]
        s["cape"], s["flap"] = 12.0, 6.0
        return s
    B.clip("walk", 0.625, walk, loop=True, stride=stride)

    def idle(t):
        s = st(base)
        b = wave(t, 0, 2)
        # a twitchy glance and a burst of chattering teeth
        look = keys(t, (0, 0), (0.2, 0), (0.26, 22), (0.5, 22), (0.56, -14), (0.8, -14), (0.88, 0), (1, 0))
        chat = bump(t, 0.55, 0.62, 0.85)
        add(s, hip=(0.008 * wave(t), 0, -0.008 * b), tr=(2.5 * b, 1.5 * wave(t), 0), hd=(3 * wave(t, 0.2, 2), 6 * bump(t, 0.2, 0.3, 0.55), look),
            w=(0, 0, 0.012 * b), o=(0, 0, 0.01 * wave(t, 0.1, 2)))
        s["jaw"] = 8 + 4 * b + 14 * chat * abs(math.sin(TAU * t * 10))
        s["wq"] = rotm(4 * wave(t, 0.3, 2), 0, 0) @ s["wq"]
        return s
    B.clip("idle", 2.5, idle, loop=True)

    def hit(t):
        a = snap(t, 0, 0.15) * (1 - seg(t, 0.25, 1))
        r = jolt(t, 0.1, 0.8, 4)
        s = st(base)
        add(s, tr=(-22 * a, 8 * a + 5 * r, 18 * a), hd=(-22 * a, 14 * r, 20 * a), w=(0.05 * a, -0.06 * a, 0.08 * a), o=(-0.05 * a, -0.05 * a, 0.06 * a))
        s["look"] = 0.7 * (1 - a)
        s["jaw"] = 8 + 30 * a + 10 * r
        s["pop"] = 0.04 * bump(t, 0.0, 0.2, 0.5)
        s["wq"] = rotm(-25 * a, 10 * r, 0) @ s["wq"]
        s["cape"] = 6 + 12 * a
        return s
    B.clip("hit", 0.42, hit)

    # attack: a wild overhead hack
    T = Track(base)
    hit_t = 8 / 19
    T.key(0.24, "e", hip=(0, -0.04, -0.03), hr=(-3, 0, -10), tr=(-10, 5, -24), hd=(-8, -6, 0), jaw=32.0, cape=4.0,
          W=((0.23, 0.04, 0.84), (0.3, -0.6, 0.75), (0.0, 0.75, 0.6), (1, 0.2, -0.3)),
          O=((-0.19, 0.25, 0.55), (-0.3, 1, 0.1), (0, 0, 1)))
    T.key(5 / 19, "l", tr=(-11, 5, -26), w=(0.23, 0.03, 0.85))
    T.key(6.5 / 19, lambda u: u ** 1.3, hip=(0, 0.03, -0.04), hr=(2, 0, 0), tr=(4, 0, -6), W=((0.20, 0.20, 0.80), (0.1, 0.45, 0.9), (-0.2, 0.9, -0.45), (1, -0.2, -0.4)), fL=(-0.03, 0.12, 0.04))
    T.key(hit_t, "l", hip=(0, 0.09, -0.07), hr=(5, 0, 10), tr=(18, -4, 18), hd=(-5, 8, 0), jaw=4.0, cape=18.0,
          W=((0.10, 0.33, 0.60), (-0.25, 0.95, -0.1), (-0.4, -0.2, -0.9), (1, -0.2, -0.2)),
          O=((-0.27, 0.04, 0.52), (-1, 0.2, 0.1), (0, 0, 1)), fL=(-0.03, 0.15, 0), rR=(20, 0, -18))
    T.key(0.54, "o", tr=(22, -5, 24), W=((0.04, 0.30, 0.53), (-0.55, 0.75, -0.35), (-0.6, -0.6, -0.5)), jaw=14.0, cape=14.0)
    T.key(0.66, "e", tr=(20, -4, 22), jaw=6.0, cape=10.0)
    T.key(0.83, "e", hip=(0, 0.04, -0.05), hr=(2, 0, 4), tr=(15, 0, 4), W=((0.18, 0.24, 0.50), (0.0, 0.95, 0.25), (0.3, 0.25, -1), (0.6, -0.6, -0.5)), fL=(-0.03, 0.10, 0.03), rR=(0, 0, -18), cape=6.0)
    T.home(1.0)
    B.clip("attack", 19 / 24, T, hit=round(hit_t, 3))

    # ------------------------------------------------------------ collapse
    B.measure()
    D = Track(base)
    D.key(0.12, "o", hip=(0, -0.05, -0.03), hr=(-6, 0, 8), tr=(-20, 8, 10), hd=(-25, 15, 15), look=0.0, jaw=38.0, pop=0.05,
          W=((0.32, 0.05, 0.62), (0.6, 0.2, 0.8), (0, 1, -0.2)), O=((-0.32, 0.05, 0.62), (-0.8, 0.5, 0.4), (0, 0, 1)), cape=20.0)
    D.key(0.30, "e", hip=(0, -0.03, -0.10), tr=(10, -6, 0), hd=(10, -15, 0), jaw=30.0, pop=0.0,
          W=((0.30, 0.12, 0.45), (0.6, 0.8, 0.2), (0, 0.2, -1)), O=((-0.30, 0.10, 0.45), (-0.8, 0.3, 0.5), (0, 0, 1)))

    def live(t):
        s = D(t)
        k = seg(t, 0.1, 0.2)
        add(s, tr=(3 * k * rattle(t, 9), 4 * k * rattle(t, 7, 0.3), 0), hd=(0, 8 * k * rattle(t, 8, 0.5), 0))
        return B.posed(s, "death", t)

    start = live(0.25)
    start.rot("jaw", -10)
    H = Heap(B, start)
    F = lambda sd: B.props[sd][0].T

    # the cape spreads underneath
    loc = {}
    acc, o_ = np.eye(3), V(0, 0, 0)
    for j in (1, 2):
        prev = m.bones[m.index[cape_b[j - 1]]]
        o_ = o_ + acc @ (prev.tail - prev.head)
        acc = acc @ rotm(0, 12 if j == 1 else -18, 0)
        loc[cape_b[j]] = (acc, o_)
    # lying face up: the cape's back (-y) goes down
    H.piece(cape_b[0], (0.0, -0.06), rotm(0, 0, 20) @ rotm(-90, 0, 0), lift=0.0, t0=0.27, t1=0.52, arc=0.0, hop=0.0, keep=cape_b[1:], order=0.55, local_=loc)

    L_ = lambda b, d, roll=0: lie_along(B, b, d, roll)
    H.piece("foot.R", (0.20, 0.12), rotm(0, 75, -60), t0=0.24, t1=0.40, arc=0.02, order=0.0)
    H.piece("foot.L", (-0.15, 0.22), rotm(0, -70, 50), t0=0.25, t1=0.40, arc=0.02, order=0.05)
    H.piece("shin.R", (0.10, 0.24), L_("shin.R", (0.9, 0.4, 0.05)), t0=0.24, t1=0.42, order=0.1)
    H.piece("shin.L", (-0.02, 0.27), L_("shin.L", (-1, -0.3, 0.1)), lift=0.02, t0=0.25, t1=0.43, order=0.12)
    H.piece("thigh.R", (0.10, 0.05), L_("thigh.R", (0.5, 1, 0.12)), lift=0.02, t0=0.25, t1=0.44, order=0.2)
    H.piece("thigh.L", (-0.12, 0.06), L_("thigh.L", (-0.9, 0.3, 0.15)), lift=0.02, t0=0.26, t1=0.45, order=0.22)
    H.piece("hips", (0.02, -0.06), rotm(-30, 10, 30), lift=0.01, t0=0.26, t1=0.46, order=0.3)
    H.piece("spine", (0.16, -0.14), L_("spine", (0.5, -1, 0.1)), lift=0.01, t0=0.27, t1=0.48, order=0.38)
    H.piece("chest", (-0.07, -0.10), rotm(-70, 20, -30), lift=0.03, t0=0.28, t1=0.52, arc=0.03, hop=0.04, order=0.45)
    H.piece("arm.R", (0.20, -0.06), L_("arm.R", (0.3, 1, 0.15)), lift=0.01, t0=0.28, t1=0.52, order=0.55)
    H.piece("arm.L", (-0.24, -0.12), L_("arm.L", (-0.5, -0.8, 0.2)), lift=0.01, t0=0.29, t1=0.53, order=0.58)
    H.piece("fore.R", (0.25, 0.02), L_("fore.R", (0.9, -0.5, 0.1)), lift=0.03, keep=["hand.R"], t0=0.28, t1=0.54, order=0.65)
    H.piece("fore.L", (-0.13, 0.13), L_("fore.L", (0.6, 0.8, 0.25)), lift=0.04, keep=["hand.L"], t0=0.29, t1=0.55, order=0.68)
    H.piece("head", (0.05, 0.10), rotm(-22, 14, -15), lift=0.05, keep=["jaw"], t0=0.30, t1=0.58, arc=0.10, hop=0.06, order=1.0)
    H.piece("prop.R", (0.33, 0.06), gear((0.3, 1, 0.02), (1, -0.3, 0)) @ F("R"), lift=0.005, t0=0.22, t1=0.50, arc=0.08, hop=0.04, order=0.85)
    H.piece("prop.L", (-0.30, 0.02), gear((-0.4, 0.15, 1), (0, 1, 0)) @ F("L"), lift=0.0, t0=0.23, t1=0.50, arc=0.06, hop=0.04, order=0.8)
    H.launch(live)

    def death(p, t):
        return live(t) if t <= 0.22 else H.fall(t, live(t))
    m.clip("death", 1.25, death, land=0.52)

    # rise: the heap shivers, then the bones fly home from the feet up
    def rise(p, t):
        u = lin(t, 0.12, 0.92)
        s = st(base)
        k = bump(t, 0.6, 0.85, 1.0)
        add(s, tr=(-14 * k, 0, 0), hd=(-12 * k, 0, 0))
        s["jaw"] = 8 + 30 * k
        s["cape"] = 6 + 12 * k
        tgt = B.posed(s, "rise", t)
        return H.gather(u, tgt, span=0.42, arc=0.10, shake=seg(t, 0.0, 0.08), swirl=0.05)
    m.clip("rise", 0.8, rise)
    return m
