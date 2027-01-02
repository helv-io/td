"""Troll: a hulking, hunched stone troll grown over with moss, blue runes
burning on his shoulders, dragging a log for a club."""
from kit import *
from kit.brutes import *

PAL = dict(base="#5c6672", dark="#3a424e", light="#848e9a", warm="#8e6650")
HC = V(0, 0.29, 0.745)
HS = 1.3


def H(x, y, z):
    return HC + V(x * 1.1, y, z) * HS


def r3(x, y, z):
    return V(x * 1.1, y, z) * HS


# rune sites: (centre, outward normal, size)
RUNES = [((0.36, 0.12, 0.78), (0.8, 0.4, 0.45), 0.075), ((0.2, 0.06, 0.88), (0.4, 0.35, 0.85), 0.058),
         ((-0.36, 0.12, 0.78), (-0.8, 0.4, 0.45), 0.075), ((0.0, -0.16, 0.70), (0, -1, 0.3), 0.1)]
SIGNS = [[circle2(0.55, 8), [(0, -0.55), (0, -1.1)], [(-0.4, 0.75), (-0.6, 1.15)], [(0.4, 0.75), (0.6, 1.15)], [(0, -0.15), (0.05, 0.2)]],
         [circle2(0.5, 6, 0, 0.2), [(-0.3, -0.2), (-0.6, -1.0)], [(0.3, -0.2), (0.6, -1.0)], [(0, 0.7), (0, 1.1)]],
         [[(0, -1.1), (0, 1.1)], [(-0.7, 0.6), (0, 0.0), (0.7, 0.6)], [(-0.6, -0.7), (0, -0.3), (0.6, -0.7)]],
         [circle2(0.8, 10), [(0, -1.2), (0, 1.2)], [(-0.5, 0.3), (0, -0.2), (0.5, 0.3)], circle2(0.3, 6, 0, 0.0, 200, 340)]]


def moss_mask(p, n):
    """Streaks of moss creeping down from the upper surfaces."""
    f = fbm(p * [1.0, 1.0, 0.5], 9, 3, 21) + (noise(p, 40, 5) - 0.5) * 0.08
    return sstep(0.575, 0.6, f + 0.06 * n[:, 2] + 0.05 * sstep(0.5, 0.9, p[:, 2]))


def build():
    m = Model("troll", unit=1.0, tex=512)
    sh = V(0.30, 0.10, 0.72)
    el = sh + norm((0.55, -0.1, -0.83)) * 0.27
    wr = el + norm((0.3, 0.45, -0.84)) * 0.27
    grip = wr + norm(wr - el) * 0.085
    R = Rig(m, hips=(0, -0.06, 0.40), spine=(0, -0.03, 0.50), chest=(0, 0.04, 0.62), head=(0, 0.19, 0.73), top=(0, 0.29, 0.92),
            clav=(0.09, 0.08, 0.73), sh=sh, el=el, wr=wr, grip=grip,
            hp=(0.14, -0.06, 0.38), kn=(0.18, 0.03, 0.22), an=(0.19, -0.06, 0.09), toe=(0.2, 0.10, 0.03),
            jaw=(H(0, -0.03, -0.05), H(0, 0.12, -0.12)), haft=(0.1, 1, 0.3))
    R.k = 1.0
    R.sole = (0.17, 0.08)
    m.rig = R

    sites = []

    def stone(t):
        p, n = t.p, t.n
        up = n[:, 2] * 0.5 + 0.5
        d1, gap, cid = cells(p + (fbm(p, 8, 2, 1)[:, None] - 0.5) * 0.08, 9, 5)
        c = grad3(PAL["dark"], PAL["base"], PAL["light"], 0.25 + 0.5 * up + (cid - 0.5) * 0.18 + (fbm(p, 5, 2, 3) - 0.5) * 0.5)
        c = c * (0.92 + 0.16 * noise(p, 45, 3))[:, None]
        q = (p - HC) / HS
        face = sstep(0.24, 0.16, np.linalg.norm(q, axis=1)) * sstep(-0.02, 0.06, q[:, 1])
        crack = sstep(0.05, 0.015, gap) * sstep(0.45, 0.6, noise(p, 5, 8)) * (1 - 0.7 * face)
        c = mix(c, "#2c323e", crack * 0.6)
        c = mix(c, PAL["warm"], sstep(0.15, 0.22, q[:, 1]) * sstep(0.06, 0.035, np.abs(q[:, 0])) * sstep(-0.14, -0.11, q[:, 2]) * 0.75)
        halo = np.zeros(len(p))
        for s_, r in sites:
            halo = np.maximum(halo, sstep(r * 1.7, r * 0.9, np.linalg.norm(p - s_, axis=1)))
        mm = moss_mask(p, n)
        mm = np.maximum(mm, sstep(0.1, 0.03, gap) * sstep(0.48, 0.56, fbm(p, 5, 2, 30)))
        mm = mm * (1 - face) * (1 - halo)
        moss = grad3("#34421c", "#56682a", "#7c8a3a", fbm(p, 45, 2, 2) * 1.6 - 0.3 + 0.2 * n[:, 2])
        c = mix(c, moss, mm * 0.9)
        return mix(c, "#3c90b4", halo * 0.4)
    skin = Mat(stone, "stone", pattern="mottle", amount=0.25, scale=14, gloss=0.08)

    # ------------------------------------------------------------ body
    S = m.sculpt(k=0.04, tris=2100, blend=0.035, name="body")
    S.add(chunk((0, -0.06, 0.40), (0.18, 0.145, 0.12), 2.6), "hips", skin)
    S.add(chunk((0, -0.01, 0.50), (0.2, 0.165, 0.14), 2.6, rot=(15, 0, 0)), ["hips", "spine"], skin)
    S.add(ball((0, 0.08, 0.51), (0.15, 0.11, 0.12)), ["hips", "spine"], skin)
    S.add(chunk((0, 0.06, 0.66), (0.27, 0.19, 0.17), 2.7, rot=(22, 0, 0)), "chest", skin)
    # the great hump of the back
    S.add(rock((0, -0.01, 0.77), (0.25, 0.19, 0.14), 1, 8, 0.88, 0.025), "chest", skin, k=0.05)
    S.add(rock((0.13, -0.08, 0.68), (0.13, 0.11, 0.14), 2, 6, 0.9, 0.02), ["spine", "chest"], skin, k=0.03, sym=True)
    S.add(chunk((0.12, 0.19, 0.62), (0.12, 0.08, 0.085), 3, rot=(20, -10, -15)), "chest", skin, k=0.02, sym=True)
    S.add(limb((0.08, 0.07, 0.82), (0.26, 0.09, 0.77), 0.1, 0.09), {"chest": 0.5, "clav.R": 0.5}, skin, sym=True)
    S.add(limb((0, 0.12, 0.72), (0, 0.25, 0.75), 0.13, 0.115), {"chest": 0.5, "head": 0.5}, skin)
    # stony spurs along the spine
    for i, (x, y, z, r) in enumerate(((0.02, 0.04, 0.905, 0.045), (-0.03, -0.07, 0.9, 0.058), (0.03, -0.17, 0.83, 0.05), (0.15, -0.06, 0.86, 0.045), (-0.16, -0.02, 0.86, 0.05))):
        S.add(rock((x, y, z), (r * 0.85, r * 1.1, r * 1.15), 10 + i, 6, 0.72, 0.006, rot=(-20, x * 150, 0)), "chest", skin, k=0.015)
    fa = norm(wr - el)
    S.add(rock(sh + V(0.03, 0, 0.02), (0.135, 0.14, 0.135), 3, 7, 0.9, 0.02), {"arm.R": 0.8, "clav.R": 0.2}, skin, k=0.03, sym=True)
    S.add(muscle(sh, el, 0.105, 0.11, 0.085), ["arm.R", "fore.R"], skin, k=0.025, sym=True)
    S.add(rock(el + V(0.01, -0.04, 0), (0.08, 0.08, 0.08), 4, 6, 0.85), ["arm.R", "fore.R"], skin, k=0.02, sym=True)
    S.add(muscle(el, wr, 0.09, 0.12, 0.085, at=0.4), ["arm.R", "fore.R"], skin, k=0.025, sym=True)
    S.add(rock(lerp(el, wr, 0.45) + V(0.04, -0.02, 0.01), (0.08, 0.085, 0.12), 5, 6, 0.88, 0.02, rot=frame(fa)), "fore.R", skin, k=0.03, sym=True)
    hp, kn, an = R.hp, R.kn, R.an
    S.add(muscle(hp, kn, 0.125, 0.125, 0.095), ["thigh.R", "shin.R"], skin, k=0.03, sym=True)
    S.add(rock(kn + V(0, 0.05, 0), (0.075, 0.06, 0.075), 6, 6, 0.85), ["thigh.R", "shin.R"], skin, k=0.02, sym=True)
    S.add(muscle(kn, an, 0.095, 0.1, 0.08), ["shin.R", "foot.R"], skin, k=0.025, sym=True)
    ground = plane((0, 0, 0.0), (0, 0, -1))
    foot = union([ball(an + V(0, -0.02, -0.04), (0.085, 0.09, 0.07)), limb(an + V(0, 0.0, -0.04), an + V(0.01, 0.12, -0.06), 0.085, 0.1, flat=0.6, side=(0, 0, 1))], 0.03).clip(ground, 0.01)
    S.add(foot, "foot.R", skin, k=0.03, sym=True)
    for i, (dx, r) in enumerate(((-0.06, 0.045), (0.012, 0.04), (0.075, 0.035))):
        tc = an + V(dx, 0.2 - i * 0.018, -0.09 + r * 0.8)
        S.add(chunk(tc, (r * 0.95, r * 1.35, r), 2.6).clip(ground, 0.005), "foot.R", skin, k=0.008, sym=True)
        S.paint(ball(tc + V(0, r * 1.15, r * 0.45), (r * 0.55, r * 0.45, r * 0.45)), "#7e7a70", sym=True)
    S.rough(lambda P: (fbm(P, 9, 2, 4) - 0.5) * 0.014)
    R.S = S
    R.torso = Surf(only(S, lambda b: has(b, "hips", "spine", "chest")))
    body = Surf(S)

    head(m, skin)

    # ------------------------------------------------------------ runes
    glow = Mat("#48c8f0", "glow")
    for (c, n, size), sg in zip(RUNES, SIGNS):
        at = body.at(c, -V(n), back=0.3)
        sites.append((at, size))
        m.add(glyph(body, at, n, (0, 0.3, 1) if abs(n[2]) < 0.8 else (0, 1, 0), size, sg, w=0.011, lift=0.012), skin_w(S), glow, ao=0, texel=0.5)

    # ------------------------------------------------------------ moss on the back
    def pelt(t):
        f = fbm(t.p, 11, 3, 40) + (noise(t.p, 45, 6) - 0.5) * 0.12
        k = sstep(0.55, 0.58, f + 0.2 * (t.n[:, 2] - 0.6)) * sstep(0.72, 0.8, t.z) * sstep(0.3, 0.2, np.abs(t.x))
        for s_, r in sites:
            k = k * sstep(r * 1.1, r * 1.6, np.linalg.norm(t.p - s_, axis=1))
        return k * 0.95
    S.paint(pelt, Mat(lambda t: grad3("#34421c", "#56682a", "#7e8c3a", fbm(t.p, 50, 2, 2) * 1.8 - 0.4), "fur", amount=0.6, scale=50))

    # ------------------------------------------------------------ club and hands
    loc = R.prop("R", haft=(0.2, 1, 0.15))
    R.slip["R"], R.give["R"] = 180, 45
    prof = [(0.048, -0.27), (0.06, -0.24), (0.044, -0.2), (0.044, 0.08), (0.064, 0.2), (0.1, 0.36), (0.13, 0.5), (0.138, 0.6), (0.128, 0.64)]
    R.mount("R", club_mesh(prof, 10, 0.12, 7), club_mat(loc, "#6a4a30", "#35241a", "#94704c", "#8e6c48", scale=18), texel=1.1)
    rad = lambda z: np.interp(z, [p[1] for p in prof], [p[0] for p in prof])
    spots = [(a + i * 60, z, rad(z)) for i, z in enumerate((0.36, 0.44, 0.52, 0.59)) for a in (0, 120, 240)]
    R.mount("R", knobs(spots, 0.034, 0.034, 6), Mat("#6e6458", "metal", metal=0.35, gloss=0.4, dark="#3a342e", light="#a89c8a"))
    # a broken branch stub
    R.mount("R", sweep([(0.03, 0, 0.26), (0.1, 0.02, 0.31), (0.13, 0.03, 0.35)], [0.035, 0.026, 0.02], 5, cap0=False), wood(loc, "#6a4a30", "#35241a", "#94704c"))

    fr = 0.1
    R.inhand("R", fist_mesh(fr, "R", 3, detail=2), hand_mat(R, "R", fr, PAL))
    R.inhand("L", claw_mesh(0.1, "L", 3, curl=48, length=1.0, n=5, rows=4), hand_mat(R, "L", 5.0, PAL))

    # ------------------------------------------------------------ rope belt and loincloth
    c = V(0, -0.03, 0.455)
    P, _ = hoop(R.torso, c, (0, 0.2, 1), 18, lift=0.01)
    P2 = np.vstack([P, P[:1]])
    rope = sweep(P2, [0.022] * len(P2), 5, side=(0, 0, 1), cap0=False, cap1=False)

    def twist(t):
        a = np.arctan2(t.y - c[1], t.x)
        return grad3("#3a2416", "#7a5434", "#a07a50", np.sin(a * 40 + t.u * 2 * np.pi * 2) * 0.5 + 0.5)
    m.add(rope, "hips", Mat(twist, "cloth", amount=0.3))
    kp = R.torso.from_(c, (0.45, 1, -0.2), 0.03)
    m.add(gem(kp, (0.04, 0.035, 0.04), 6, 4), "hips", hide("#7a5434", "#3a2416", "#a07a50"))
    loincloth(R, c)

    moves(R)
    return m


def loincloth(R, c):
    m = R.m
    mat = shag("#4a2e1e", "#74503a", "#54362a", "#22160e", 11)
    mat2 = shag("#3e281c", "#64442e", "#4a3022", "#22160e", 11, 5)
    low = Surf(only(R.S, lambda b: has(b, "hips", "spine", "thigh")))
    names = []
    # (angle, half angle, length, columns)
    for i, (a, half, L, nu) in enumerate(((0, 0.7, 0.28, 8), (math.pi, 0.8, 0.26, 8), (1.5, 0.7, 0.16, 6), (-1.5, 0.7, 0.16, 6))):
        dirn = lambda a: V(math.sin(a), math.cos(a), 0)
        T, B = [], []
        for u in np.linspace(-1, 1, nu + 1):
            d = dirn(a + u * half)
            z = c[2] - 0.2 * d[1] * 0.18
            cc = V(c[0], c[1], z)
            tp = R.torso.out(cc, d, 0.5)[0] + d * 0.012
            rad = np.linalg.norm((tp - cc)[:2])
            q = V(c[0], c[1], z - L * 0.6)
            far = np.linalg.norm((low.hit(q + d * 0.6, -d, 0.6)[0] - q)[:2])
            T.append(tp); B.append(V(c[0], c[1], z - L) + d * (max(rad + 0.03, min(far + 0.02, rad + 0.1))))
        hem = rag(nu + 1, 0.5, 20 + i)
        hem = hem * (1 - 0.25 * np.abs(np.linspace(-1, 1, nu + 1)))
        get = lambda A: (lambda u: A[int(round(u * nu))])
        d = dirn(a)
        mesh = outward(panel(get(T), get(B), nu, 3, hem, fold=0.014, folds=3, bulge=d * 0.015, seed=i), (c[0], c[1], c[2] - 0.1))
        root = T[nu // 2]
        ch = m.chain(f"loin{i}_", "hips", [root, lerp(root, B[nu // 2], 0.5), B[nu // 2]])
        m.add(mesh, hang_w(root[2], L, ch, hold=0.05), mat if i < 2 else mat2)
        names.append((ch, d, L, root))
    R.base["ks"] = V(0, 0)
    R.base["kz"] = 0.0
    R.base["kf"] = 1.0

    def drive(p, s):
        G_, H_ = p.world(1)
        Gh, hw = G_[1], H_[1]
        for ch, d, L, root in names:
            push = 0.0
            for sd in "RL":
                v = norm(Gh.T @ (p.where("shin." + sd) - p.where("thigh." + sd)))
                v0 = norm(X(R.kn - R.hp, sd))
                side = clamp(0.5 + d[0] * sgn(sd) * 2) if abs(d[0]) > 0.3 else 0.8
                push = max(push, math.degrees(math.asin(clamp(v @ d, -1, 1)) - math.asin(clamp(v0 @ d, -1, 1))) * side)
            ang = 70 * math.tanh(push * 1.1 * s["kf"] / 70) + s["kz"]
            ax = np.cross(V(0, 0, -1), d)
            sw = rotm(-s["ks"][1], -s["ks"][0], 0)
            rw = hw + Gh @ (root - R.hips)
            M = sw @ axis_angle(ax, ang)
            if s["kf"] < 1:
                # falling forward, each panel swings out to lie along the ground
                w = Gh @ M @ V(0, 0, -1)
                h = norm(V(d[0], d[1], 0))
                drop = clamp((rw[2] - 0.06) / L, -0.5, 1.0)
                flat = h * math.sqrt(1 - drop * drop) - V(0, 0, drop)
                k = clamp((1 - s["kf"]) / 0.5)
                if d[1] > -0.5:
                    k *= seg(flat[2] - w[2], -0.3, 0.1)
                M = Gh.T @ slerp(np.eye(3), between(w, flat), k) @ Gh @ M
                p.move(ch[0], *(Gh.T @ V(0, 0, max(0.0, 0.1 - rw[2]) * clamp((1 - s["kf"]) / 0.5))))
            p.set(ch[0], M)
            p.set(ch[1], axis_angle(ax, -ang * 0.25 * s["kf"] * seg(rw[2], L, L * 1.5)))
    R.extra.append(drive)


def head(m, skin):
    k = HS
    S = m.sculpt(k=0.02 * k, tris=800, blend=0.008 * k, res=0.005, texel=1.7, name="head")
    S.add(rock(H(0, -0.01, 0.03), r3(0.108, 0.118, 0.1), 31, 8, 0.93, 0.02), "head", skin)
    S.add(chunk(H(0, 0.05, -0.015), r3(0.1, 0.078, 0.07), 2.8), "head", skin)
    S.add(chunk(H(0, 0.06, 0.05), r3(0.085, 0.06, 0.05), 2.6, rot=(-20, 0, 0)), "head", skin)
    S.add(chunk(H(0.075, 0.08, -0.03), r3(0.04, 0.045, 0.03), 3.0, rot=(0, -15, -25)), "head", skin, k=0.015, sym=True)
    # craggy brow
    S.add(chunk(H(0.05, 0.104, 0.04), r3(0.06, 0.042, 0.028), 3.2, rot=(18, -22, -20)), "head", skin, k=0.016, sym=True)
    # long hooked nose
    nose = union([chain([H(0, 0.115, 0.035), H(0, 0.165, 0.018), H(0, 0.2, -0.025), H(0, 0.208, -0.085)], [r * k for r in (0.03, 0.031, 0.031, 0.012)], n=10, flat=0.85, side=(1, 0, 0)),
                  ball(H(0, 0.175, 0.008), r3(0.027, 0.03, 0.027))], 0.015)
    S.add(nose, "head", skin, k=0.014)
    S.add(ball(H(0.03, 0.145, -0.022), r3(0.024, 0.026, 0.021)), "head", skin, k=0.012, sym=True)
    # jaw
    S.add(chunk(H(0, 0.06, -0.115), r3(0.108, 0.1, 0.046), 3.4, taper=(1.1, 1)), "jaw", skin, k=0.014)
    S.add(chunk(H(0, 0.13, -0.13), r3(0.066, 0.045, 0.04), 3.4, taper=(1.15, 1)), "jaw", skin, k=0.016)
    S.add(chunk(H(0.085, 0.02, -0.08), r3(0.037, 0.055, 0.052), 3.0), {"jaw": 0.6, "head": 0.4}, skin, k=0.016, sym=True)
    S.add(limb(H(0, 0.155, -0.098), H(0.07, 0.128, -0.092), 0.021 * k, 0.02 * k), "jaw", skin, k=0.012, sym=True)
    S.sub(ball(H(0.048, 0.128, 0.01), r3(0.03, 0.03, 0.016), rot=(0, -18, -15)), "#262a34", k=0.01, sym=True)
    mo = union([chunk(H(0, 0.14, -0.072), r3(0.068, 0.065, 0.017), 3.0), both(limb(H(0.05, 0.14, -0.072), H(0.078, 0.11, -0.085), 0.012 * k, 0.008 * k))])
    S.sub(mo.cut(nose.grown(0.004)), "#3a1614", k=0.006)
    S.paint(lambda t: strokes(np.c_[np.abs(t.x), t.z - HC[2]] / k, [[(0.02, 0.088), (0.065, 0.09)], [(0.078, 0.005), (0.095, -0.005)], [(0.045, -0.03), (0.07, -0.055)]], 0.005) * (t.y > HC[1] + 0.06) * 0.55, "#2c323e")
    for sd in "RL":
        m.add(eye_mesh(X(H(0.048, 0.107, 0.01), sd), 0.02 * k, X((0.25, 1, 0), sd), wide=1.3, tall=0.72, deep=0.6, n=8, tilt=-16 * sgn(sd)), "head",
              eye_mat("#e8d8a0", "#1a1008", 0.2, (0.08 * sgn(sd), 0), "#a08850", glow=0.4, glint=False), ao=0.1, texel=2.5)
    bone = Mat("#d8c098", "bone", dark="#8a7050", light="#f4e8cc", pattern="grad", amount=0.8)
    m.add(thorn(H(0.058, 0.135, -0.105), H(0.075, 0.16, -0.005), 0.024 * k, 6, bend=r3(0.012, 0.02, 0), rows=4, pw=0.75), "jaw", bone, sym=True, texel=1.5)
    teeth(m, [H(x, 0.148 - abs(x) * 0.3, -0.09) for x in (-0.03, -0.01, 0.012, 0.032)], (0, 0.15, 1), 0.011 * k, [0.022 * k, 0.016 * k, 0.02 * k, 0.024 * k], "jaw", BONE())
    pts = [H(0.09, -0.01, 0.01), H(0.14, -0.03, 0.03), H(0.19, -0.06, 0.06), H(0.24, -0.1, 0.08)]
    m.bone("ear.R", "head", pts[0], pts[3], sym=True)
    em = ear_mesh(pts, [0.035 * k, 0.045 * k, 0.03 * k, 0.003], face=(0.4, 1, 0.2), th=0.014, cup=0.35, rows=6)
    m.add(em, limb_w(pts[0], pts[2], ["head", "ear.R"]), ear_mat(PAL["base"], "#7a5448", PAL["light"]), sym=True)
    m.add(ring(H(0.135, -0.028, -0.022), 0.02, 0.007, axis=(0.8, 0.6, 0), seg=8, sides=3), "ear.R", BONE())
    m.point("mouth", "head", H(0, 0.18, -0.07))


def grounded(pos, yaw, L=0.58, r=0.14):
    """Haft direction that rests the club head on the ground from `pos`."""
    drop = clamp((pos[2] - r) / L, -0.95, 0.95)
    h = math.sqrt(1 - drop * drop)
    a = math.radians(yaw)
    return V(-math.sin(a) * h, math.cos(a) * h, -drop)


def moves(R):
    m = R.m
    R.base["ear"] = 0.0
    R.extra.append(lambda p, s: p.both("ear", 0, -s["ear"], 0))

    def club(s, pos, yaw=-12, lift=0.0):
        d = grounded(pos, yaw)
        if lift:
            d = norm(d + V(0, 0, lift))
        return R.st(s, hR=pos, dR=d, nR=(0, 0, -1), wR=1.0)

    B = R.st(hp=(0, 0, -0.03), hr=(2, 0, 0), tr=(4, 0, 0), hd=(-8, 0, 0), look=0.7,
             fR=(0.03, -0.05, 0), fL=(-0.03, 0.05, 0), aR=(0, 0, -14), aL=(0, 0, 14), kR=(0.45, 1, 0.1), kL=(-0.45, 1, 0.1),
             eR=(0.8, -0.6, 0.0), eL=(-0.8, -0.6, 0.1), hL=(-0.42, 0.3, 0.15), cL=(-6, 6), wL=1.0, oL=1.0, gL=-0.16)
    R.base = club(B, (0.44, 0.2, 0.33), 28)

    # ---- idle: slow heaving breaths, leaning on his knuckles
    def idle(t):
        s = R.st()
        b = wave(t)
        sniff = bump(t, 0.5, 0.62, 0.85)
        R.add(s, hp=(0.015 * wave(t, 0.25), 0, -0.012 * b), tr=(3.5 * b - 5 * sniff, 1.5 * wave(t, 0.25), 3 * wave(t, 0.1)),
              hd=(2 * wave(t, 0.15) - 10 * sniff, 3 * wave(t, 0.3), 16 * wave(t, 0.05)), jaw=4 + 4 * b + 12 * sniff,
              cR=(6 * -b, 0), cL=(6 * -b, 0), hR=(0, 0, -0.01 * b), hL=(0, 0, 0.05 * sniff), ear=8 * wobble(t, 0.55, 6, 10))
        return club(s, s["hR"], 28)
    R.clip("idle", 3.6, idle, loop=True)
    I0 = idle(0.0)

    # ---- walk: lumbering, knuckles and club dragging
    stride, dur = 0.58, 1.5

    def walk(t):
        s = R.st(hr=(6, 0, 0), tr=(12, 0, 0), hd=(-10, 0, 0), look=0.8, cL=(0, 0))
        c = gait(R, s, t, stride, 0.64, 0.07, width=0.03, ahead=0.0, yaw=12, heel=-6, push=14, hang=0.8, peak=0.55)
        hitp = thud((t * 2) % 1, 0.16, 3.0)
        late = thud((t * 2 - 0.14) % 1, 0.2, 3.0)
        sway = math.sin(2 * math.pi * t - 0.4)
        R.add(s, hp=(0.055 * sway, 0.02, -0.03 - 0.03 * hitp), hr=(0, -5 * sway, 8 * c), tr=(4 * hitp, 10 * sway, -14 * c),
              hd=(6 * late, -6 * sway, 5 * c), jaw=5 + 6 * late, cR=(6 * math.cos(4 * math.pi * (t - 0.35)), -8 * c), cL=(4, 12 * c),
              ks=(-8 * math.sin(2 * math.pi * t - 1.2), -6), kz=4 * hitp, ear=10 * late)
        # left knuckles plant with the right foot, then drag and swing on
        y, z, _ = step(t + 0.08, stride, 0.5, 0.07, peak=0.5)
        s["hL"] = V(-0.40 + 0.03 * sway, 0.36 + y, 0.14 + z)
        # the club swings low, its head knocking along the ground
        sw = math.cos(2 * math.pi * t - 0.6)
        return club(s, (0.47 + 0.03 * sway, 0.2 - 0.08 * sw, 0.32 - 0.02 * late), yaw=-8 + 8 * sw, lift=0.12 * max(0, -sw))
    R.clip("walk", dur, walk, loop=True, stride=stride)

    # ---- attack: rear up and pound the ground
    W0 = R.st(I0)

    def two(s, d, f, th, tilt=0, yaw=0, **kw):
        s = R.st(s, **kw)
        return held(R, s, "R", out_from(R, s, "C", d, f), th, tilt, yaw)
    grab = two(R.st(W0, hp=(0, -0.02, -0.06), tr=(14, 0, -6), cL=(5, 18), cR=(5, 12)), (0.3, 1, -0.6), 0.62, 10, 10, -20, two=1, gR=0.06, gL=-0.14,
               eR=(0.9, -0.3, -0.4), eL=(-0.9, -0.3, -0.4))
    wind = two(R.st(grab, hp=(0, -0.09, 0.0), hr=(-10, 0, -8), tr=(-30, 3, -10), hd=(4, 0, 10), look=0.6, jaw=24, cR=(26, 14), cL=(26, 18),
                    fL=(-0.03, 0.06, 0.05), aL=(10, 0, 14), ear=-15),
               (0.12, 0.35, 1), 0.74, 135, 10, -6, gR=0.02, gL=-0.16, eR=(1, 0.4, 0.2), eL=(-1, 0.4, 0.2))
    wind2 = two(R.add(R.st(wind), tr=(-5, 0, -2), hp=(0, -0.01, 0.01)), (0.12, 0.25, 1), 0.75, 150, 10, -6)
    mid = two(R.st(wind, hp=(0, 0.0, 0.0), hr=(0, 0, -3), tr=(-6, 0, -3), fL=(-0.03, 0.14, 0.07), aL=(0, 0, 12), cR=(20, 20), cL=(20, 22)),
              (0.05, 0.85, 0.6), 0.74, 80, 5, 0, eR=(0.9, 0.2, -0.4), eL=(-0.9, 0.2, -0.4))
    hit = two(R.st(wind, hp=(0, 0.0, -0.1), hr=(6, 0, 0), tr=(14, 0, 2), hd=(-14, 0, 0), look=0.8, jaw=26, cR=(6, 24), cL=(6, 24),
                   fL=(-0.04, 0.14, 0), aL=(0, 0, 12), aR=(12, 0, -14), ear=20),
              (0.0, 1, -0.62), 0.62, -30, 0, 0, gR=0.08, gL=-0.12, eR=(0.9, -0.3, -0.3), eL=(-0.9, -0.3, -0.3))
    hit = R.st(hit, dR=grounded(hit["hR"], 0, 0.56, 0.14))
    after = R.add(R.st(hit), hp=(0, 0, -0.02), tr=(4, 0, 0), jaw=-12, ear=-25)
    reb = R.add(R.st(hit), hR=(0, 0, 0.03), hp=(0, 0, 0.01))
    reb = R.st(reb, dR=grounded(reb["hR"], 0, 0.56, 0.18))
    back = two(R.st(W0, hp=(0, 0.03, -0.07), tr=(18, 0, 0), fL=(-0.035, 0.12, 0.04), cL=(5, 15), cR=(5, 10)), (0.35, 1, -0.6), 0.65, -10, 0, -10, two=0.7, gL=-0.15)
    tr_ = R.track((0, W0), (0.1, grab), (0.26, wind), (0.3, wind2, "l"), (0.37, mid, "i"), (0.45, hit, "l"), (0.5, reb, "o"), (0.56, after, "i"), (0.68, after), (0.84, back), (1.0, W0))

    def attack(t):
        s = tr_(t)
        q = wobble(t, 0.45, 7, 9) * (1 - seg(t, 0.8, 1))
        s["tr"] = s["tr"] + V(3 * q, 2 * q, 0)
        s["ear"] = s["ear"] + 15 * q
        s["kz"] = 14 * bump(t, 0.44, 0.52, 0.85)
        return s
    R.clip("attack", 1.0, attack, hit=0.45)

    # ---- hit: a grudging flinch
    def hitf(t):
        a = snap(t, 0, 0.18) * (1 - seg(t, 0.25, 1.0))
        w = wobble(t, 0.15, 2.5, 5) * (1 - t)
        s = R.add(R.st(I0), tr=(-22 * a, -8 * a, 14 * a), hd=(-20 * a, -12 * a, 18 * a + 8 * w), look=-0.6 * a, jaw=24 * a,
                  cR=(16 * a, -8 * a), cL=(20 * a, -8 * a), hL=(-0.08 * a, 0.02 * a, 0.22 * a), hR=(0.04 * a, -0.06 * a, 0.1 * a), ear=-25 * a)
        return club(s, s["hR"], 28, lift=0.35 * a)
    R.clip("hit", 0.5, hitf)

    # ---- death: sway, sink to the knees, crash forward
    hull = Hull(m, skip=("prop.R",))
    D0 = R.st(I0, xp=I0["hR"], xd=I0["dR"], xn=I0["nR"])
    reel = R.st(D0, hp=(0, -0.06, -0.01), hr=(-6, 4, 6), tr=(-20, 8, 10), hd=(-24, 10, 10), look=0, jaw=26, cR=(14, 0), cL=(14, 0),
                hR=(0.55, 0.15, 0.5), hL=(-0.55, 0.2, 0.55), oR=1)
    kneel = R.st(reel, hp=(0, 0.0, -0.17), hr=(10, 0, 4), tr=(18, 4, 4), hd=(18, 6, 6), jaw=14, cR=(-8, 8), cL=(-8, 8),
                 fR=(0.04, -0.14, 0.0), fL=(-0.04, -0.12, 0.0), aR=(40, 0, -10), aL=(40, 0, 10), piv=1, kR=(0.3, 1, -0.3), kL=(-0.3, 1, -0.3),
                 hR=(0.42, 0.42, 0.14), hL=(-0.42, 0.45, 0.14), kf=0.5)
    sway_ = R.add(R.st(kneel), tr=(-8, -6, 0), hd=(-10, -8, 0), hp=(0, -0.02, 0.01))
    end = R.st(kneel, hp=(0, 0.22, -0.2), hr=(80, 4, 6), tr=(-22, 0, 4), hd=(-40, 0, 40), jaw=12, cR=(10, 0), cL=(10, 0), piv=0,
               aR=(150, 0, -15), aL=(150, 0, 20), kR=(0.5, 1, 0), kL=(-0.5, 1, 0), eR=(1, -0.2, -0.2), eL=(-1, -0.2, -0.2), kf=0.3)
    limbs = dict(feet={"R": (0.1, -0.28, 0.1), "L": (-0.12, -0.25, 0.1)}, hands={"R": (0.26, 0.36, 0.12), "L": (-0.4, 0.15, 0.13)})
    end = settle(R, hull, lie(R, end, **limbs), ("spine", "hips"), 0.02, keys_=())
    end = rest_on(R, hull, lie(R, end, **limbs), "tr", 0, ("chest",), -50, 20, 0.02)
    end = rest_on(R, hull, end, "hd", 0, ("head", "jaw"), -80, 20, 0.0)
    end = lie(R, end, **limbs)
    tip = R.mix(kneel, end, 0.4)
    bnc = R.add(R.st(end), hp=(0, 0, 0.025), tr=(-5, 0, 0), hd=(-10, 0, 0), hR=(0, 0, 0.05), hL=(0, 0, 0.05), fR=(0, 0, 0.04))
    dt = R.track((0, D0), (0.14, reel, "o"), (0.36, kneel, "i"), (0.48, sway_), (0.6, tip, "i"), (0.72, end, "l"), (0.79, bnc, "o"), (0.87, end, "i"), (1.0, end))
    land = V(0.72, -0.12, 0.065)
    lend = basis(grounded(land, -28), (0, 0, -1))
    M0 = basis(I0["dR"], I0["nR"])

    def death(t):
        s = dt(t)
        if t > 0.04:
            u = fall(t, 0.04, 0.36)
            s["drop"] = 1.0
            s0 = dt(0.04)["hR"]
            s["xp"] = lerp(s0, land, u) + V(0, 0, 0.03 * abs(wobble(t, 0.36, 4, 12)))
            M = slerp(M0, lend, u)
            s["xd"], s["xn"] = M[:, 2], M[:, 1]
        if t > 0.15:
            keep_up(R, hull, s, {"fR": ("foot.R", "shin.R"), "fL": ("foot.L", "shin.L"), "hR": ("hand.R",), "hL": ("hand.L",)})
        return s
    R.clip("death", 1.6, death, land=0.72)
