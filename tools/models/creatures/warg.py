"""Warg: shaggy grey wolf with a spiky mane and a leather harness."""
from kit import *
from kit.beasts import *

FUR, FUR_D, FUR_L, PALE, MANE = "#4c4b4e", "#2c2c33", "#746f6a", "#948e86", "#302f36"


def build():
    m = Model("warg", unit=1.0, tex=512, height=1.0)
    U = 0.06  # height of the trunk over the first layout
    B = lambda x, y, z: V(x, y, z + U)

    # ------------------------------------------------------------ skeleton
    hips, spine, chest = B(0, -0.33, 0.52), B(0, -0.16, 0.54), B(0, 0.02, 0.56)
    neck, head = B(0, 0.20, 0.60), B(0, 0.35, 0.63)
    m.bone("body", "root", B(0, -0.08, 0.52), B(0, 0.1, 0.52))
    m.bone("hips", "body", hips, spine)
    m.bone("spine", "hips", spine, chest, upper=0.3)
    m.bone("chest", "spine", chest, neck, upper=0.6)
    m.bone("neck", "chest", neck, head, upper=1.0)
    m.bone("head", "neck", head, head + V(0, 0.3, 0))
    HS = 1.3  # head scale
    H = head + V(0, 0.09, 0.02)
    A = lambda x, y, z: H + V(x, y, z) * HS
    jawp = A(0, 0.0, -0.07)
    J = lambda x, y, z: jawp + V(x, y, z) * HS
    m.bone("jaw", "head", jawp, J(0, 0.25, -0.02))
    earb, eart = A(0.085, -0.04, 0.08), A(0.155, -0.11, 0.215)
    m.bone("ear.R", "head", earb, eart, sym=True)
    tail = [B(0, -0.46, 0.56), B(0, -0.59, 0.53), B(0, -0.72, 0.52), B(0, -0.83, 0.56), B(0, -0.91, 0.65)]
    tails = m.chain("tail", "hips", tail)

    sh, el, wr, pw = B(0.15, 0.17, 0.50), V(0.165, 0.10, 0.35), V(0.16, 0.15, 0.155), V(0.16, 0.175, 0.06)
    m.bone("arm.R", "chest", sh, el, upper=0.0, sym=True)
    m.bone("fore.R", "arm.R", el, wr, sym=True)
    m.bone("wrist.R", "fore.R", wr, pw, sym=True)
    m.bone("paw.R", "wrist.R", pw, pw + V(0, 0.1, -0.02), sym=True)
    hp, kn, hk, ft = B(0.125, -0.35, 0.51), V(0.145, -0.22, 0.39), V(0.14, -0.41, 0.225), V(0.14, -0.375, 0.06)
    m.bone("thigh.R", "hips", hp, kn, sym=True)
    m.bone("shin.R", "thigh.R", kn, hk, sym=True)
    m.bone("hock.R", "shin.R", hk, ft, sym=True)
    m.bone("foot.R", "hock.R", ft, ft + V(0, 0.1, -0.02), sym=True)

    # ------------------------------------------------------------ materials
    def coat(t):
        ax, z = np.abs(t.x), t.z - U
        leg = sstep(0.40, 0.30, z) * sstep(0.05, 0.1, ax)
        # around the trunk, flowing back and down
        ang = np.arctan2(ax, z - 0.53)
        kb, ib = pelt(ang * 3.0 - t.y * 6, -t.y * 11 + ang * 1.2, 1)
        kl, il = pelt((t.y + ax * 0.7) * 17, -t.z * 13 - t.y * 3, 2)
        k, i = lerp(kb, kl, leg), lerp(ib, il, leg)
        j = (i - 0.5) * 0.05 + k * 0.02
        c = fill(FUR, t)
        c = over(c, FUR_D, sstep(0.57, 0.67, z + j) * (1 - leg) * 0.8)
        ruff = sstep(0.12, 0.22, t.y + j * 1.5) * sstep(0.30, 0.40, z + j)
        c = over(c, MANE, ruff * 0.9)
        c = over(c, FUR_L, sstep(0.46, 0.36, z + j) * (1 - leg) * (1 - ruff) * 0.6)
        c = over(c, PALE, sstep(0.27, 0.11, t.z + j * 1.5) * 0.75 * leg)
        c = over(c, FUR_L, sstep(-0.75, -0.87, t.y + j) * 0.7)
        return shade(c, k, 0.8)
    fur = Mat(coat, "fur", pattern="none")
    mane = lockmat("#2c2b32", "#55545e", mid="#38373f", streak=0.9)
    grey = lockmat("#48474a", "#6c6866", mid=FUR, streak=0.8)
    pale = lockmat("#7a746e", "#a29c94", mid=PALE, streak=0.7)

    # ------------------------------------------------------------ body
    S = m.sculpt(k=0.05, tris=1000, blend=0.04, res=0.012)
    S.add(ball(B(0, -0.34, 0.525), (0.15, 0.165, 0.145)), "hips", fur)
    S.add(ball(B(0, -0.17, 0.545), (0.14, 0.18, 0.125)), ["hips", "spine", "chest"], fur)
    S.add(ball(B(0, 0.05, 0.535), (0.205, 0.23, 0.195)), ["spine", "chest"], fur)
    S.add(ball(B(0, 0.13, 0.66), (0.19, 0.2, 0.15)), "chest", fur)
    S.add(limb(B(0, 0.16, 0.58), B(0, 0.37, 0.64), 0.2, 0.16), ["chest", "neck"], fur)
    S.add(ball(B(0, 0.25, 0.48), (0.155, 0.13, 0.14)), ["chest", "neck"], fur)
    S.add(ball(sh + V(0.0, 0.0, 0.03), (0.085, 0.12, 0.14), rot=(15, 0, 0)), {"chest": 0.5, "arm.R": 0.5}, fur, sym=True)
    fw = along_w(["arm.R", "fore.R", "wrist.R", "paw.R"], [sh, el, wr, pw, pw + V(0, 0.15, -0.02)], 0.45)
    hw = along_w(["thigh.R", "shin.R", "hock.R", "foot.R"], [hp, kn, hk, ft, ft + V(0, 0.14, -0.02)], 0.4)
    S.add(limb(sh, el, 0.095, 0.072), fw, fur, k=0.03, sym=True)
    S.add(limb(el, wr, 0.074, 0.056), fw, fur, k=0.025, sym=True)
    S.add(limb(wr, pw, 0.056, 0.06), fw, fur, k=0.02, sym=True)
    S.add(ball(lerp(hp, kn, 0.3) + V(0.01, -0.02, 0.0), (0.09, 0.135, 0.165), rot=(-35, 0, 0)), {"hips": 0.35, "thigh.R": 0.65}, fur, sym=True)
    S.add(limb(hp, kn, 0.10, 0.068), hw, fur, k=0.03, sym=True)
    S.add(limb(kn, hk, 0.066, 0.047), hw, fur, k=0.025, sym=True)
    S.add(limb(lerp(kn, hk, 0.1) + V(0, -0.035, 0), lerp(kn, hk, 0.55) + V(0, -0.02, 0), 0.06, 0.04), "shin.R", fur, k=0.03, sym=True)
    S.add(limb(hk, ft, 0.047, 0.052), hw, fur, k=0.02, sym=True)
    paws = ((pw, "paw.R", 1.15, fw), (ft, "foot.R", 1.0, hw))
    for c, b, r, lw in paws:
        S.add(ball(c + V(0, 0.035, -0.015), V(0.075, 0.085, 0.05) * r), lw, fur, k=0.02, sym=True)
        for i in (-1, 0, 1):
            S.add(ball(c + V(i * 0.045 * r, 0.10 * r - abs(i) * 0.018, -0.025), V(0.032, 0.042, 0.034) * r), b, fur, k=0.012, sym=True)
    S.sub(box((0, 0, -0.5), (2, 2, 0.5)), k=0.005)
    S.add(chain(tail, [0.055, 0.085, 0.105, 0.085, 0.02], n=10), ["hips"] + tails, fur, k=0.03)
    skin = Skin(S)

    claw = Mat(lambda t: mix("#1c1a1c", "#6a6460", t.v * 0.8), "bone")
    for c, b, r, _ in paws:
        m.add(join([cone(c + V(i * 0.045 * r, 0.125 * r - abs(i) * 0.018, -0.015), c + V(i * 0.05 * r, 0.185 * r - abs(i) * 0.018, -0.056),
                         0.024 * r, 3, 90, 1.2) for i in (-1, 0, 1)]), b, claw, sym=True)

    # ------------------------------------------------------------ head
    s = HS
    lipz = lambda y: -0.092 + 0.05 * sstep(0.24, 0.07, y)
    loc3 = lambda P: (symp(P) - H) / s
    look = norm((0.55, 1, 0.2))
    E = {}

    def face(t):
        q = loc3(t.p)
        x, y, z = q[:, 0], q[:, 1], q[:, 2]
        ang = np.arctan2(x, z + 0.02)
        k, i = pelt(ang * 0.13 * 24, -y * 18 + ang * 0.8, 8)
        k = k * (0.4 + 0.6 * sstep(0.2, 0.05, y))
        j = (i - 0.5) * 0.025 + k * 0.012
        c = fill("#55524f", t)
        c = over(c, FUR_D, sstep(0.07, 0.12, z + j) * sstep(0.12, 0.02, y) * 0.9)
        c = over(c, FUR_D, sstep(0.03, 0.012, x + j * 0.4) * sstep(0.0, 0.03, z) * 0.5)
        edge = -0.028 + 0.4 * np.maximum(0.07 - y, 0) - 0.05 * np.maximum(y - 0.12, 0)
        c = over(c, PALE, sstep(edge + 0.008, edge - 0.012, z + j) * sstep(0.02, 0.04, x + 0.5 * np.maximum(-z - 0.06, 0) + (y < 0.1)))
        eq = (symp(t.p) - E["c"]) / s
        brow = np.linalg.norm((eq - [0.012, -0.01, 0.045]) / [0.045, 0.06, 0.016], axis=1)
        c = over(c, PALE, sstep(1.2, 0.8, brow + k * 0.2) * 0.8)
        c = shade(c, k, 0.75)
        cr = np.sin((y - 0.5 * z) * 230) * sstep(0.14, 0.16, y) * sstep(0.22, 0.19, y) * sstep(-0.035, -0.005, z)
        c = shade(c, cr * 0.6, 0.6)
        de = np.linalg.norm(eq / [1.25, 1.25, 0.85], axis=1)
        c = over(c, "#1a1616", sstep(0.05, 0.036, de))
        # tear line from the inner eye down the muzzle
        dl, _ = seg_dist(q, (E["c"] - H) / s + [-0.02, 0.02, -0.01], (0.045, 0.19, -0.03))
        c = over(c, "#2a2626", sstep(0.012, 0.004, dl) * 0.7)
        for wy, wz in ((0.2, -0.058), (0.218, -0.05), (0.222, -0.068)):
            c = over(c, "#3a3432", sstep(0.006, 0.003, np.hypot(y - wy, z - wz)) * (x > 0.03) * 0.8)
        return c
    hfur = Mat(face, "fur", pattern="none")

    Hd = m.sculpt(k=0.03, tris=460, blend=0.02, res=0.007, texel=1.8, name="head")
    Hd.add(ball(A(0, -0.01, 0.02), V(0.125, 0.135, 0.115) * s), "head", hfur)
    Hd.add(ball(A(0.068, -0.02, -0.045), V(0.068, 0.10, 0.085) * s), "head", hfur, sym=True)
    Hd.add(wedge(A(0, 0.04, -0.015), A(0, 0.265, -0.042), 0.08 * s, 0.052 * s, 0.075 * s, 0.052 * s, 0.045 * s, rb=0.035 * s), "head", hfur, k=0.05)
    Hd.add(limb(A(0.052, 0.10, -0.04), A(0.038, 0.228, -0.07), 0.04 * s, 0.03 * s), "head", hfur, k=0.03, sym=True)
    Hd.add(limb(A(0, 0.10, 0.075), A(0, 0.17, 0.03), 0.035 * s, 0.025 * s), "head", hfur, k=0.03)
    pre = Skin(Hd)
    eyec = pre.hit(A(0.02, 0.03, 0.0), (0.55, 1, 0.32)) - look * 0.004
    E["c"] = eyec
    F = look_frame(look)
    ex = F[:, 0] * (1 if F[0, 0] > 0 else -1); ez = F[:, 1]
    # scowling brow riding on the upper lid
    Hd.add(limb(eyec - ex * 0.045 * s + ez * 0.016 * s + look * 0.002, eyec + ex * 0.04 * s + ez * 0.048 * s - look * 0.012, 0.024 * s, 0.024 * s), "head", hfur, k=0.03, sym=True)
    Hd.add(ball(eyec + ez * 0.045 * s - look * 0.03 * s, V(0.05, 0.03, 0.04) * s, rot=np.stack([ex, ez, np.cross(ex, ez)], 1) @ axis_angle((0, 0, 1), 24)), "head", hfur, k=0.03, sym=True)
    Hd.add(limb(eyec - ex * 0.02 * s - ez * 0.035 * s - look * 0.012, eyec + ex * 0.05 * s - ez * 0.02 * s - look * 0.015, 0.018 * s, 0.022 * s), "head", hfur, k=0.025, sym=True)

    def mouth(P):
        q = (P - H) / s
        return np.maximum(q[:, 2] - lipz(q[:, 1]), 0.04 - q[:, 1] - (q[:, 2] + 0.05) * 0.8) * s
    Hd.sub(field(mouth, A(-0.3, -0.1, -0.4), A(0.3, 0.4, 0.0)), None, k=0.012)
    sock = ball(eyec + look * 0.014 - ez * 0.008, V(0.04, 0.026, 0.022) * s, rot=np.stack([ex, ez, np.cross(ex, ez)], 1) @ axis_angle((0, 0, 1), 24))
    Hd.sub(sock, None, k=0.01, sym=True)
    Hd.paint(lambda t: sstep(0.02, 0.012, loc3(t.p)[:, 2] - lipz(loc3(t.p)[:, 1])) * sstep(0.06, 0.09, loc3(t.p)[:, 1]), "#1e1616")
    Hd.paint(lambda t: sstep(-0.4, -0.7, t.n[:, 2]) * sstep(0.05, 0.08, loc3(t.p)[:, 1]) * sstep(0.012, 0.004, loc3(t.p)[:, 2] - lipz(loc3(t.p)[:, 1]))
             * sstep(0.0, 0.01, (0.062 - 0.1 * loc3(t.p)[:, 1]) - loc3(t.p)[:, 0] + 0.012),
             Mat(lambda t: mix("#3a1210", "#8a3028", sstep(0.1, 0.26, loc3(t.p)[:, 1])), "skin", amount=0.2))
    hs = Skin(Hd)

    em, loc = almond(eyec - look * 0.002, look, 0.04 * s, 0.027 * s, tilt=24, depth=0.011 * s, n=8, lid=0.65)

    def eyecol(t):
        x, y = loc(t)
        c = mix("#ffcc2a", "#c85a08", sstep(0.3, 1.05, np.hypot(x, (y + 0.1) * 0.9)))
        c = over(c, "#120804", sstep(0.44, 0.34, np.hypot((x + 0.25) * 1.5, (y + 0.12) * 0.8)))
        c = over(c, "#fffbe0", sstep(0.2, 0.1, np.hypot((x + 0.08) * 1.5, y - 0.1)))
        return over(c, "#1a1210", sstep(0.8, 1.0, np.maximum(-y, np.abs(x))))
    m.add(em, "head", Mat(eyecol, "eye", glow=0.6), sym=True, texel=4, ao=0)

    nose = loft([(0.235, -0.014, 0.03, 0.02, 0.02), (0.258, -0.014, 0.047, 0.03, 0.032), (0.288, -0.018, 0.039, 0.026, 0.028), (0.302, -0.022, 0.016, 0.012, 0.014)], 8, 2.6)
    m.add(nose.xf(None, H, s), "head", Mat("#221c1e", "skin", gloss=0.9, amount=0.2), texel=1.5)

    jz = lambda y: float(lipz(y)) + 0.07
    secs = [(-0.06, 0.0, 0.07, 0.03, 0.05)]
    for y, w, dn in ((0.04, 0.07, 0.065), (0.10, 0.06, 0.055), (0.16, 0.052, 0.046), (0.205, 0.045, 0.042), (0.238, 0.036, 0.036)):
        secs.append((y, jz(y) - 0.008, w, 0.012, dn))
    secs.append((0.255, jz(0.25) - 0.016, 0.015, 0.006, 0.018))
    jw = loft(secs, 8, 2.6, cap0=False).xf(None, jawp, s)

    def jawcol(t):
        q = (t.p - jawp) / s
        k, _ = pelt(q[:, 0] * 30 + q[:, 2] * 30, -q[:, 1] * 22, 11)
        c = shade(fill(PALE, t), k, 0.55)
        top = (lipz(q[:, 1]) + 0.07)
        c = over(c, "#1e1616", sstep(-0.022, -0.014, q[:, 2] - top) * sstep(0.06, 0.1, q[:, 1]))
        return over(c, "#7a2420", sstep(0.45, 0.75, t.n[:, 2]) * sstep(0.03, 0.06, q[:, 1]))
    m.add(jw, "jaw", Mat(jawcol, "fur", pattern="none"), texel=1.5)
    m.add(blob(J(0, 0.135, jz(0.135) + 0.004), V(0.03, 0.078, 0.012) * s, 6, 3, rot=(14, 0, 0)), "jaw", Mat("#a84844", "skin", amount=0.3))

    def web(u, v):
        y = lerp(-0.01, 0.15, u)
        top = A(lerp(0.062, 0.05, u), y, float(lipz(y)) + 0.02)
        bot = J(lerp(0.058, 0.045, u), y, jz(y) - 0.005)
        return lerp(top, bot, v) - V(0, 0.05 * s * math.sin(math.pi * v) * u, 0)
    wm = facing(sheet(web, 3, 2), (1, 0, 0))
    wv = wm.uv[:, 1].copy()
    m.add(wm, lambda P: {"head": 1 - wv, "jaw": wv}, Mat(lambda t: mix("#2e0e0c", "#6a201c", t.u), "skin", amount=0.2), sym=True, ao=0.3)

    tooth = Mat(lambda t: mix("#a89878", "#f4eedb", sstep(0, 0.6, t.v)), "bone")
    T = lambda x, y, dz=0.0: A(x, y, float(lipz(y)) + 0.012 + dz)
    up_t = [fang(T(0.037, 0.215), T(0.04, 0.222, -0.082), 0.02 * s, (0, 0.01, 0), n=4)]
    up_t += [cone(T(0.014, 0.25), T(0.014, 0.254, -0.038), 0.011 * s, 3)]
    for i, y in enumerate((0.178, 0.148, 0.12)):
        up_t.append(cone(T(0.049 + i * 0.005, y), T(0.051 + i * 0.005, y, -0.044 - 0.012 * (i % 2)), 0.015 * s, 3))
    m.add(join(up_t), "head", tooth, sym=True, texel=1.5, ao=0.4)
    B_ = lambda x, y, dz=0.0: J(x, y, jz(y) - 0.008 + dz)
    lo_t = [fang(B_(0.027, 0.198), B_(0.034, 0.208, 0.064), 0.017 * s, (0, 0.008, 0), n=4)]
    for i, y in enumerate((0.163, 0.134, 0.107)):
        lo_t.append(cone(B_(0.039 + i * 0.005, y), B_(0.041 + i * 0.005, y, 0.036), 0.013 * s, 3))
    m.add(join(lo_t), "jaw", tooth, sym=True, texel=1.5, ao=0.4)

    ef = norm((0.5, 1, 0.15))

    def earcol(t):
        q = symp(t.p)
        nn = t.n * np.stack([np.sign(t.x), np.ones_like(t.x), np.ones_like(t.x)], 1)
        d, u = seg_dist(q, earb, eart)
        c = shade(fill("#46433f", t), furk(t.p, (0.3, -0.3, 1), 40, 2), 0.6)
        ins = sstep(0.3, 0.7, nn @ ef) * sstep(0.06, 0.045, d / (1.05 - u * 0.8)) * sstep(0.85, 0.65, u)
        return over(c, mix("#34201e", "#8a6052", sstep(0.1, 0.7, u)), ins)
    m.add(ear(earb - V(0.005, 0, 0.03), eart, 0.078, ef, th=0.035, cup=0.022, n=8, rows=4, shape=(0.85, 1.0, 0.6, 0.0), bend=(0.01, 0, 0)),
          "ear.R", Mat(earcol, "fur", pattern="none"), sym=True, texel=1.5)
    m.point("mouth", "head", A(0, 0.24, -0.1))

    # ------------------------------------------------------------ harness layout
    gc, gax = B(0, -0.14, 0.54), norm((0, 1, 0.1))
    cc, cax = B(0, 0.235, 0.60), norm((0, 1, 0.62))

    # ------------------------------------------------------------ fur locks
    groups = {}

    def add(mesh, bone, mat, sym=False, sk=None):
        groups.setdefault((bone, id(mat), sym, id(sk)), (mat, [], sk))[1].append(mesh)

    def sprout(sk, inside, d, flow, L, w, bone, mat, lift=0.35, sink=0.03, th=None, sym=True, curl=0.3, rows=3, closed=False, full=0.8):
        p = sk.hit(V(inside), d)
        nn = sk.normal(p)
        f = norm(V(flow))
        f = norm(f - nn * np.dot(f, nn) + nn * lift)
        base = p - nn * sink - f * 0.04
        add(lock(base, base + f * L, w, th or w * 0.5, nn * L * curl * 0.5, nn, rows, closed, 0, full), bone, mat, sym, sk)

    # cheek ruff
    for i, (dz, L, w) in enumerate(((0.25, 0.18, 0.065), (-0.15, 0.24, 0.08), (-0.55, 0.22, 0.075))):
        sprout(hs, A(0, 0.03, -0.03), (1, 0.0, dz), (0.3, -1, dz * 0.6 - 0.1), L, w, "head", pale if i else grey, lift=0.42, sink=0.04, rows=4, closed=True)
    sprout(hs, A(0, 0.0, 0.0), (0, 0.05, 1), (0, -1, 0.4), 0.18, 0.065, "head", mane, lift=0.5, sym=False, closed=True)

    # spiky mane
    bone_at = lambda y: "neck" if y > 0.24 else "chest" if y > -0.02 else "spine" if y > -0.18 else "hips"
    crest = [(0.34, 0.24, 1.05), (0.26, 0.30, 1.0), (0.18, 0.33, 0.9), (0.10, 0.32, 0.8), (0.02, 0.28, 0.65), (-0.06, 0.22, 0.55)]
    for i, (y, L, lf) in enumerate(crest):
        c0 = B(0, y, 0.58)
        p = skin.hit(c0, (0, 0, 1)); nn = skin.normal(p)
        f = norm(V(0, -1, 0) + nn * lf)
        base = p - nn * 0.05 - f * 0.03
        add(quill(base, base + f * L, 0.095, 0.055, nn * L * 0.1, (1, 0, 0), 4, 4, (1.0, 0.85, 0.45, 0)), bone_at(y), mane, False, skin)
        if i < 5:
            sprout(skin, c0 + V(0, -0.04, 0), (0.56, 0, 0.83), (0.35, -1, 0.3), L * 0.9, 0.095, bone_at(y), mane, lift=lf * 0.7, sink=0.05, rows=4, closed=False)
        if i < 3:
            sprout(skin, c0, (0.91, 0, 0.41), (0.4, -1, -0.05), L * 0.8, 0.095, bone_at(y), mane, lift=0.55, sink=0.05, closed=True)
    # throat
    for i, (dx, dz) in enumerate(((0.0, -1), (0.7, -0.75), (1.0, -0.25))):
        sprout(skin, B(0, 0.33, 0.58), (dx, 0.45, dz), (dx * 0.4, -0.4, -1), 0.17, 0.08, "neck", mane, lift=0.4, sink=0.04, sym=i > 0, closed=True)
    # shag on the legs and rump
    sprout(skin, el + V(0, 0, 0.03), (0.3, -1, 0), (0.1, -0.6, -1), 0.16, 0.06, "fore.R", grey, lift=0.45, closed=True)
    sprout(skin, lerp(hp, kn, 0.35), (0.3, -1, -0.2), (0.1, -0.7, -1), 0.17, 0.07, "thigh.R", grey, lift=0.45, closed=True)
    sprout(skin, lerp(hp, kn, 0.7), (0.3, -1, -0.3), (0.1, -0.7, -1), 0.14, 0.055, "thigh.R", grey, lift=0.45)
    sprout(skin, B(0, -0.26, 0.55), (0, 0, 1), (0, -1, 0), 0.16, 0.07, "hips", mane, lift=0.4, sym=False)
    sprout(skin, B(0, 0.0, 0.52), (0.5, 0, -1), (0.2, -1, -0.3), 0.15, 0.06, "chest", grey, lift=0.35)
    for i in range(1, 4):
        c0 = lerp(tail[i], tail[i + 1], 0.2)
        fl = norm(tail[i + 1] - tail[i])
        up = norm(np.cross(fl, (1, 0, 0)))
        sprout(skin, c0, up, fl, 0.22, 0.08, tails[i], grey, lift=0.32, sym=False, closed=True)
        sprout(skin, c0, -up, fl, 0.2, 0.075, tails[i], grey, lift=0.32, sym=False, closed=True)
        if i < 3:
            sprout(skin, lerp(tail[i], tail[i + 1], 0.6), (1, 0, 0), fl, 0.2, 0.07, tails[i], grey, lift=0.28)

    for (bone, _, sym, _), (mat, ms, sk) in groups.items():
        m.add(soften(join(ms), sk, 0.55), bone, mat, sym=sym, ao=0.6)

    # ------------------------------------------------------------ harness
    trunkw = axis_w([(-0.3, "hips"), (-0.12, "spine"), (0.08, "chest")])
    bone = Mat("#b8a47c", "bone", dark="#7a6444", amount=0.5)
    brass = Mat("#a07c40", "metal", dark="#5a4020", light="#e8cc88")
    g, gp, gd = band(skin, gc, gax, 0.085, 0.016, 14)
    m.add(g, trunkw, strapmat("#5a3820", studs=10, length=1.0, stitches=50), texel=1.5)
    i = 3
    m.add(frame_buckle(gp[i] + gd[i] * 0.008, gd[i], gax, 0.038, 0.052, 0.015, 8, 3), trunkw, bone, sym=True, texel=1.5)
    m.add(sweep([gp[i] + gd[i] * 0.012 - gax * 0.05, gp[i] + gd[i] * 0.012 + gax * 0.05], 0.01, 3), trunkw, bone, sym=True)

    g2, cp, cd = band(skin, cc, cax, 0.065, 0.016, 14, lift=0.004, start=(0, -0.6, 0.8))
    cw = lambda P: {"chest": 1 - 0.6 * sstep(0.5 + U, 0.7 + U, P[:, 2]), "neck": 0.6 * sstep(0.5 + U, 0.7 + U, P[:, 2])}
    m.add(g2, cw, strapmat("#5a3820", studs=10, length=1.1, stitches=50), texel=1.5)
    k = 7
    out = norm(cd[k] * [0, 1, 0.3])
    bc = cp[k] + out * 0.035 + V(0, 0, -0.035)
    m.add(dogbone(bc - V(0.085, 0, 0), bc + V(0.085, 0, 0), 0.021), "chest", bone, texel=1.5)
    m.add(sweep([cp[k] - out * 0.01 + V(0, 0, 0.01), bc + V(0, 0.0, 0.0), bc + V(0, 0.012, -0.03)], [(0.022, 0.03)] * 3, 4, side=(1, 0, 0), phase=45), "chest", Mat("#3e2616", "leather"))
    m.add(dome(cp[5], 0.028, cd[5], 6, 1, h=0.018), cw, brass, sym=True)

    # ------------------------------------------------------------ motion
    LEGS = {("f", q): tuple(f"{b}.{q}" for b in ("arm", "fore", "wrist", "paw")) for q in "RL"}
    LEGS.update({("h", q): tuple(f"{b}.{q}" for b in ("thigh", "shin", "hock", "foot")) for q in "RL"})
    REST = {"f": pw, "h": ft}

    def leg(p, w, q, off=(0, 0, 0), bend=0.0, toe=0.0, space=None, splay=0.0, slide=None):
        """Plant a paw at an offset from its rest spot. bend > 0 folds the
        lower leg back; toe > 0 points the toes down."""
        k = 1 if q == "R" else -1
        tgt = REST[w] * [k, 1, 1] + V(off[0] * k, off[1], off[2])
        pole = V((0.12 + splay) * k, -1 if w == "f" else 1, 0.0)
        if space:
            tgt, pole = p.where(space, tgt), p.grot(space) @ pole
        else:
            # roll over the toes instead of sinking them
            tgt = tgt + V(0, 0, 0.15 * math.sin(math.radians(min(max(toe, 0), 90))) * (1 - min(1, off[2] / 0.15)))
        slide = (0.18 if w == "f" else 0.05) if slide is None else slide
        limb3(p, LEGS[(w, q)], tgt, bend, pole, rotm(toe), space, 0.6 if w == "f" else 0.5, slide)

    def trunk(p, x=0, y=0, z=0, pitch=0, roll=0, yaw=0, flex=0, turn=0, twist=0):
        """Carry the body. flex > 0 arches the spine, < 0 stretches it."""
        p.move("body", x, y, z)
        p.rot("body", pitch, roll, yaw)
        p.rot("hips", -flex * 0.6, 0, -turn * 0.3)
        p.rot("spine", flex * 0.6, twist * 0.5, turn * 0.5)
        p.rot("chest", flex * 0.6, twist * 0.5, turn * 0.5)

    def gaze(p, pitch=0, yaw=0, roll=0, nod=0, jaw=14, ears=0, spread=0):
        """Neck and head. ears > 0 pins them back."""
        p.rot("neck", pitch, roll * 0.4, yaw * 0.5)
        p.rot("head", nod, roll * 0.6, yaw * 0.5)
        p.rot("jaw", jaw)
        p.both("ear", -ears, spread)

    def tailw(p, lift=0, curl=0, sway=0, t=0, amp=0, n=1, vamp=0, lag=0.12):
        for i, b in enumerate(tails):
            p.rot(b, (lift if i == 0 else curl) + vamp * wave(t, -lag * i, n), 0, sway + amp * (0.6 + 0.3 * i) * wave(t, -lag * i, n))

    STANCE = {("f", "R"): V(0.02, -0.04, 0), ("f", "L"): V(0.02, 0.07, 0), ("h", "R"): V(0.02, 0.04, 0), ("h", "L"): V(0.02, -0.04, 0)}
    BASE = dict(x=0, y=0, z=-0.06, pitch=3, roll=0, yaw=0, flex=4, turn=0, twist=0,
                neck=10, look=0, tilt=0, nod=-8, jaw=13, ears=8, spread=0, lift=-8, curl=4, sway=0)

    def act(p, feet=None, **kw):
        """A pose given as changes to the standing pose."""
        a = {k: v + kw.get(k, 0) for k, v in BASE.items()}
        trunk(p, *(a[k] for k in ("x", "y", "z", "pitch", "roll", "yaw", "flex", "turn", "twist")))
        gaze(p, *(a[k] for k in ("neck", "look", "tilt", "nod", "jaw", "ears", "spread")))
        tailw(p, a["lift"], a["curl"], a["sway"])
        for (w, q), o in STANCE.items():
            e = (feet or {}).get(w + q, (0, 0, 0, 0, 0))
            leg(p, w, q, o + V(e[:3]), e[3], e[4])

    def keyed(t, *ks):
        """Interpolate between keyed poses: (time, {changes}, easing)."""
        names = set().union(*[k[1] for k in ks])
        body, feet = {}, {}
        for n in names:
            zero = (0, 0, 0, 0, 0) if len(n) == 2 else 0
            v = track(t, *[(k[0], k[1].get(n, zero)) + tuple(k[2:]) for k in ks])
            (feet if len(n) == 2 else body)[n] = v
        return body, feet

    @m.clip("idle", 2.5, loop=True)
    def _(p, t):
        br = wave(t, 0, 3)
        act(p, z=0.006 * br, flex=1.5 * br, neck=1.5 * br, look=9 * wave(t), tilt=3 * wave(t, 0.5), jaw=4 * wave(t, 0, 6), sway=0)
        for i, b in enumerate(tails):
            p.rot(b, 0, 0, 6 * (0.6 + 0.3 * i) * (wave(t, -0.12 * i, 2) - wave(0, -0.12 * i, 2)) * 0.8)
        fl = bump(t, 0.55, 0.6, 0.7)
        p.side("ear", "L", -20 * fl, 12 * fl)

    # rotary gallop: hind left, hind right, fore right, fore left
    STRIDE, DUTY = 1.5, 0.3
    PHASE = {("h", "L"): 0.0, ("h", "R"): 0.09, ("f", "R"): 0.47, ("f", "L"): 0.57}

    @m.clip("walk", 14 / 24, loop=True, stride=STRIDE)
    def _(p, t):
        ext = math.cos(2 * math.pi * (t - 0.42))  # 1 stretched, -1 gathered
        flex = 4 - 20 * ext
        pitch = 9 * math.cos(2 * math.pi * (t - 0.68))
        z = -0.08 + 0.035 * math.cos(4 * math.pi * (t - 0.42)) + 0.01 * ext
        trunk(p, z=z, pitch=pitch + 2, flex=flex, roll=2.5 * wave(t), twist=4 * wave(t, 0.2))
        gaze(p, 12 - pitch * 0.9 - flex * 0.6, 0, 0, -10 - flex * 0.1, 17 + 7 * wave(t, 0.05), 32 + 8 * wave(t, 0.3))
        tailw(p, 4 + flex * 0.6 - pitch * 0.5, -4, 0, t, 5, 1, 10)
        for (w, q), ph in PHASE.items():
            if w == "f":
                y, zz, sw, st = gait(t - ph, STRIDE, DUTY, 0.2, 0.55, 0.5, 0.75)
                y += 0.04
                if sw < 0:
                    bend, toe = keys(st, (0, -10), (0.5, -8), (1, 15)), keys(st, (0, 0), (0.6, 0), (1, 30))
                else:
                    bend = keys(sw, (0, 15), (0.3, 75), (0.55, 60), (0.85, -10), (1, -10))
                    toe = keys(sw, (0, 30), (0.3, 105), (0.55, 85), (0.82, 10), (1, 0))
                    y += 0.14 * bump(sw, 0.45, 0.8, 1.0); zz += 0.05 * bump(sw, 0.5, 0.8, 1.0)
            else:
                y, zz, sw, st = gait(t - ph, STRIDE, DUTY, 0.17, 0.42, 0.5, 0.8)
                if sw >= 0:
                    y -= 0.1 * bump(sw, 0.0, 0.15, 0.5); y += 0.06 * bump(sw, 0.5, 0.8, 1.0)
                y -= 0.02
                if sw < 0:
                    bend, toe = keys(st, (0, -15), (0.5, -5), (1, 25)), keys(st, (0, 0), (0.6, 0), (1, 35))
                else:
                    bend = keys(sw, (0, 25), (0.3, 35), (0.7, -20), (1, -15))
                    toe = keys(sw, (0, 35), (0.3, 85), (0.7, 15), (1, 0))
            leg(p, w, q, (0.0 if w == "f" else 0.04, y, zz), bend, toe)

    # lunging bite
    wind = dict(y=-0.15, z=-0.09, pitch=5, flex=12, neck=8, nod=-10, jaw=6, ears=32, lift=-12, curl=-4)
    leap = dict(y=0.16, z=0.07, pitch=-10, flex=-14, neck=-14, nod=-16, jaw=34, ears=25, lift=10, curl=-6,
                fR=(0.02, 0.2, 0.2, 40, 50), fL=(0.02, 0.18, 0.22, 30, 40), hR=(0, 0, 0, 20, 30), hL=(0, 0, 0, 20, 30))
    bite = dict(y=0.32, z=0.0, pitch=2, flex=-10, neck=-2, nod=2, jaw=-11, ears=35, lift=14, curl=-4, tilt=8,
                fR=(0.02, 0.30, 0.03, 0, 10), fL=(0.02, 0.26, 0.0, 0, 0), hR=(0, 0.06, 0, 25, 35), hL=(0, 0.06, 0, 25, 35))
    tear = dict(bite, y=0.29, z=-0.05, pitch=4, flex=-2, neck=4, nod=0, jaw=-9, look=16, tilt=-14, turn=6,
                fR=(0.02, 0.30, 0, 0, 0))
    tear2 = dict(tear, look=-12, tilt=12, turn=-4, y=0.24, jaw=-4)
    back = dict(y=0.08, z=0.0, pitch=-3, flex=6, jaw=4, ears=10, fR=(0.01, 0.12, 0.1, 50, 60), fL=(0.01, 0.1, 0.06, 30, 40),
                hR=(0, 0.03, 0.04, 10, 20), hL=(0, 0.03, 0.03, 10, 20))

    @m.clip("attack", 0.875, hit=0.43)
    def _(p, t):
        b, f = keyed(t, (0, {}), (0.27, wind), (0.36, leap, "l"), (0.43, bite, "f"), (0.52, tear, "q"), (0.62, tear2), (0.8, back), (1, {}))
        act(p, f, **b)

    @m.clip("hit", 0.375)
    def _(p, t):
        a = snap(t, 0, 0.2) * (1 - seg(t, 0.25, 1))
        act(p, y=-0.03 * a, flex=-6 * a, twist=8 * a, turn=10 * a, neck=-22 * a, look=22 * a, tilt=14 * a, nod=-12 * a, jaw=22 * a, ears=40 * a, spread=15 * a)

    # yelp, buckle and roll onto the right side
    hull = Hull(m)
    core = hull.of("hips", "spine", "chest", "neck")
    yelp = dict(y=-0.08, z=0.07, pitch=-12, flex=-8, roll=6, neck=-26, nod=-18, look=-14, tilt=-10, jaw=30, ears=40, spread=10, lift=15,
                fR=(0.02, -0.02, 0.12, 50, 60), fL=(0.02, -0.04, 0.08, 40, 50))
    sag = dict(y=-0.1, z=-0.13, pitch=3, flex=8, roll=20, neck=-6, nod=-4, look=-10, tilt=10, jaw=8, ears=30, spread=15, lift=-15,
               fR=(0.06, 0.04, 0, 30, 0), fL=(0.0, 0.06, 0, 40, 0), hR=(0.05, 0, 0, 30, 0), hL=(0.0, 0, 0, 30, 0))

    LIE = {("f", "R"): ((0.03, 0.18, 0.05), 10, 40), ("h", "R"): ((0.02, -0.14, 0.05), 20, 45),
           ("f", "L"): ((-0.2, 0.04, 0.1), 30, 60), ("h", "L"): ((-0.18, 0.0, 0.1), 15, 55)}

    def lying(p, d, kick=0.0, limp=1.0, hop_=0.0):
        """Tip over from the sagging pose (d=0) onto the side (d=1)."""
        g = lambda k, v: lerp(BASE[k] + sag.get(k, 0), v, d)
        trunk(p, g("x", 0.14), g("y", -0.1), g("z", -0.3), g("pitch", 0), g("roll", 86), g("yaw", -8), g("flex", 8), g("turn", -4))
        gaze(p, g("neck", 8), g("look", -8), g("tilt", 0), g("nod", 4), g("jaw", 16), g("ears", 30), g("spread", 10))
        tailw(p, g("lift", -12), g("curl", -8), g("sway", 9))
        if d > 0:
            p.move("body", 0, 0, (-0.015 - hull.low(p, core)) * d + hop_)
        for (w, q), (o, bend, toe) in LIE.items():
            k = 1 if q == "R" else -1
            sp = "chest" if w == "f" else "hips"
            e = sag[w + q]
            r0 = REST[w] * [k, 1, 1]
            t0 = r0 + (STANCE[(w, q)] + V(e[:3])) * [k, 1, 1]
            o = V(o)
            if q == "L":
                o = o * [limp, 1, 1] + V(0, 0.08 * kick, -0.05 * kick)
            G = p.grot(sp)
            t1 = p.where(sp, r0 + o * [k, 1, 1])
            tgt = lerp(t0, t1, ease(d * 1.3))
            tgt[2] = max(tgt[2], lerp(0.06, 0.085, d) + 0.1 * math.sin(math.pi * d))
            pole = V(0.12 * k, -1 if w == "f" else 1, 0.0)
            S_ = slerp(np.eye(3), G, d)
            F_ = rotm(lerp(e[4], toe, d))
            # keep the toes out of the ground
            tgt[2] = max(tgt[2], 0.01 - min((S_ @ F_ @ V(0, 0.2, -0.055))[2], -0.05))
            limb3(p, LEGS[(w, q)], tgt, lerp(e[3], bend, d), S_ @ pole, F_, S_, 0.6 if w == "f" else 0.5, 0.18 if w == "f" else 0.05)

    @m.clip("death", 1.375, land=0.6)
    def _(p, t):
        if t <= 0.32:
            b, f = keyed(t, (0, {}), (0.13, yelp, "s"), (0.32, sag))
            act(p, f, **b)
            return
        d = fall(t, 0.32, 0.6, 1.4)
        lying(p, d, shake(t, 0.64, 0.97, 2.5, 1.0), 0.4 + 0.6 * seg(t, 0.58, 0.85), 0.035 * abs(bounce(t, 0.6, 0.78, 1.0)))
        p.rot("head", 0, 0, 8 * abs(bounce(t, 0.6, 0.85, 1.0)))
        for i, bn in enumerate(tails):
            p.rot(bn, 0, 0, -7 * abs(bounce(t, 0.62 + i * 0.02, 0.9, 1.0)))
    return m
