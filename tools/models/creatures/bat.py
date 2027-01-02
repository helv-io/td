"""Dire Bat: purple bat with huge ears, glowing eyes and membrane wings."""
from kit import *
from kit.beasts import *

PURP, PURP_D, PURP_L = "#6a327c", "#381a4a", "#94549e"


def build():
    m = Model("bat", unit=1.0, tex=512, height=0.85)

    # ------------------------------------------------------------ skeleton
    H = V(0, 0.05, 0.10)  # head centre
    A = lambda x, y, z: H + V(x, y, z)
    m.bone("body", "root", (0, 0, -0.08), (0, 0.02, 0.02))
    m.bone("chest", "body", (0, 0.0, -0.08), (0, 0.02, 0.02), upper=0.7)
    m.bone("head", "chest", (0, 0.02, 0.0), A(0, 0, 0.15), upper=1.0)
    GAPE, DROP = 30, 2
    jawp = A(0, 0.03, -0.065)
    JR = rotm(GAPE + DROP)
    J = lambda x, y, z: jawp + JR @ V(x, y, z)   # along the open lower jaw
    UR = rotm(DROP)
    Uj = lambda x, y, z: jawp + UR @ V(x, y, z)  # along the upper lip
    m.bone("jaw", "head", jawp, J(0, 0.15, -0.02))
    earb, eart = A(0.09, -0.02, 0.09), A(0.21, -0.06, 0.38)
    m.bone("ear.R", "head", earb, eart, sym=True)
    hip, knee, ank = V(0.065, -0.02, -0.17), V(0.10, 0.03, -0.24), V(0.095, 0.0, -0.30)
    m.bone("leg.R", "body", hip, knee, sym=True)
    m.bone("foot.R", "leg.R", knee, ank, sym=True)
    m.bone("tail", "body", (0, -0.08, -0.17), (0, -0.16, -0.23))

    # wing laid out in its own plane: x outward, y toward the leading edge
    sh = V(0.09, -0.04, -0.02)
    tilt = math.radians(58)
    WF = np.stack([V(1, 0, 0), V(0, math.cos(tilt), math.sin(tilt)), V(0, -math.sin(tilt), math.cos(tilt))], 1)
    W = lambda x, y, z=0.0: sh + WF @ V(x, y, z)
    WN = WF[:, 2]
    el, wr = W(0.16, 0.07, 0.02), W(0.25, 0.30, -0.01)
    tips = [W(0.74, 0.42, 0.03), W(0.68, 0.04, 0.05), W(0.45, -0.20, 0.04)]
    bows = [WF @ V(-0.02, 0.07, 0.0), WF @ V(0.0, 0.045, 0.0), WF @ V(0.035, 0.0, 0.0)]
    root_lo = V(0.07, -0.05, -0.18)
    m.bone("arm.R", "chest", sh, el, upper=0.5, sym=True)
    m.bone("fore.R", "arm.R", el, wr, sym=True)
    for i, tp in enumerate(tips):
        m.bone(f"f{i + 1}.R", "fore.R", wr, tp, sym=True)

    # ------------------------------------------------------------ body
    def coat(t):
        k, i = pelt3(t, (0, -0.3, -1), 20, 3, fine=0.3)
        c = fill(PURP, t)
        c = over(c, PURP_D, sstep(0.0, -0.1, t.y) * 0.6)
        belly = np.linalg.norm((t.p - [0, 0.09, -0.12]) / [0.09, 0.1, 0.1], axis=1)
        c = over(c, PURP_L, sstep(1.1, 0.6, belly + (i - 0.5) * 0.3) * 0.65)
        c = over(c, PURP_D, sstep(-0.22, -0.3, t.z) * 0.6)
        return shade(c, k, 0.6)
    fur = Mat(coat, "fur", pattern="none")
    S = m.sculpt(k=0.04, tris=340, blend=0.03, res=0.009)
    S.add(ball((0, -0.01, -0.115), (0.125, 0.115, 0.11), rot=(-10, 0, 0)), ["body", "chest"], fur)
    S.add(ball((0, 0.0, -0.04), (0.125, 0.105, 0.09)), "chest", fur)
    S.add(limb(hip, knee, 0.052, 0.036), ["body", "leg.R"], fur, k=0.03, sym=True)
    S.add(limb(knee, ank, 0.033, 0.024), ["leg.R", "foot.R"], fur, k=0.02, sym=True)
    S.add(limb((0, -0.08, -0.17), (0, -0.16, -0.24), 0.03, 0.01), "tail", fur, k=0.02)
    skin = Skin(S)

    # ------------------------------------------------------------ head
    look = norm((0.42, 1, 0.12))
    E = {}

    def face(t):
        q = symp(t.p) - H
        k, i = pelt(np.arctan2(q[:, 0], q[:, 2]) * 4, -q[:, 1] * 20, 5, fine=0.3)
        c = fill("#743888", t)
        c = over(c, PURP_D, sstep(0.0, -0.13, q[:, 1]) * 0.6)
        c = over(c, "#a04c92", sstep(0.09, 0.02, np.linalg.norm(q - [0, 0.17, -0.04])) * 0.7)
        c = shade(c, k, 0.5)
        de = np.linalg.norm((symp(t.p) - E["c"]) / [1.2, 1.2, 1.0], axis=1)
        return over(c, "#2a1030", sstep(0.068, 0.048, de))
    hfur = Mat(face, "fur", pattern="none")
    jw = jaw_w(jawp, GAPE, DROP, soft=0.01, back=0.035)
    Hd = m.sculpt(k=0.035, tris=520, blend=0.02, res=0.007, texel=1.6, name="head")
    Hd.add(ball(A(0, 0, 0.015), (0.165, 0.15, 0.145)), jw, hfur)
    Hd.add(ball(A(0.085, 0.03, -0.05), (0.085, 0.095, 0.08)), jw, hfur, sym=True)
    Hd.add(wedge(Uj(0, 0.03, 0.03), Uj(0, 0.16, 0.025), 0.1, 0.068, 0.05, 0.04, 0.035), jw, hfur, k=0.04)
    Hd.add(wedge(J(0, 0.0, -0.02), J(0, 0.145, -0.015), 0.09, 0.055, 0.04, 0.03, 0.028), jw, hfur, k=0.03)
    pre = Skin(Hd)
    eyec = pre.hit(A(0.02, 0.02, 0.0), (0.52, 1, 0.2)) - look * 0.006
    E["c"] = eyec
    F = look_frame(look)
    ex = F[:, 0] * (1 if F[0, 0] > 0 else -1); ez = F[:, 1]
    EF = np.stack([ex, ez, np.cross(ex, ez)], 1) @ axis_angle((0, 0, 1), 24)
    # brow mass, then a socket whose flat top makes the scowl
    Hd.add(ball(eyec + EF[:, 1] * 0.04 - look * 0.02, (0.065, 0.035, 0.045), rot=EF), jw, hfur, k=0.03, sym=True)
    sock = ball(eyec + look * 0.01, (0.056, 0.05, 0.04), rot=EF).clip(plane(eyec + EF[:, 1] * 0.022, EF[:, 1]), 0.008)
    Hd.sub(sock, None, k=0.01, sym=True)
    cav = gape(jawp, GAPE, 0.4, 0.2, back=0.035)
    cav = cav.clip(ball(jawp + rotm(DROP + GAPE / 2) @ V(0, 0.13, 0), (0.1, 0.125, 0.2), rot=rotm(DROP + GAPE / 2)))
    Hd.sub(cav, None, k=0.008)
    Hd.paint(lambda t: sstep(0.012, 0.004, cav(t.p)), Mat(lambda t: mix("#2e0814", "#8a2034", sstep(0.05, 0.16, t.y - jawp[1])), "skin", amount=0.2))
    hs = Skin(Hd)

    em, loc = almond(eyec - look * 0.004, look, 0.054, 0.046, tilt=24, depth=0.016, n=10, lid=0.62)

    def eyecol(t):
        x, y = loc(t)
        c = mix("#ffe860", "#f09010", sstep(0.3, 1.1, np.hypot(x, y)))
        c = over(c, "#1a0a04", sstep(0.42, 0.32, np.hypot((x + 0.3) * 1.5, (y + 0.15) * 0.85)))
        return over(c, "#fffbe0", sstep(0.18, 0.08, np.hypot((x + 0.15) * 1.3, y - 0.15)))
    m.add(em, "head", Mat(eyecol, "glow", glow=0.85), sym=True, texel=4, ao=0)

    nc = hs.hit(Uj(0, 0.08, 0.04), (0, 1, 0.15)) - V(0, 0.012, 0.004)

    def nosecol(t):
        q = symp(t.p) - nc
        c = mix("#8a3c84", "#c06898", sstep(-0.02, 0.02, q[:, 2]))
        return over(c, "#3a1030", sstep(0.012, 0.007, np.hypot(q[:, 0] - 0.018, (q[:, 2] + 0.004) * 0.7)) * (q[:, 1] > 0))
    m.add(blob(nc, (0.04, 0.024, 0.025), 8, 4), "head", Mat(nosecol, "skin", pattern="none", gloss=0.5), texel=3)
    m.add(blob(J(0, 0.09, 0.0), (0.036, 0.045, 0.012), 6, 3, rot=JR), "jaw", Mat("#c0506a", "skin", amount=0.3))

    tooth = Mat(lambda t: mix("#b8a890", "#fff8e8", sstep(0, 0.6, t.v)), "bone")
    m.add(join([fang(Uj(0.046, 0.13, 0.012), Uj(0.048, 0.137, -0.066), 0.018, (0, 0.008, 0), n=4),
                cone(Uj(0.072, 0.098, 0.012), Uj(0.074, 0.1, -0.032), 0.012, 3)]), "head", tooth, sym=True, texel=1.5, ao=0.3)
    m.add(join([cone(J(0.032, 0.12, -0.01), J(0.034, 0.125, 0.038), 0.013, 4), cone(J(0.055, 0.095, -0.01), J(0.056, 0.097, 0.024), 0.011, 3)]),
          "jaw", tooth, sym=True, texel=1.5, ao=0.3)

    # ears
    ef = norm((0.4, 1, 0.0))
    eb = earb - V(0.01, 0, 0.03)
    eshape = (0.55, 1.0, 0.92, 0.55, 0.0)

    def earcol(t):
        q = symp(t.p)
        nn = t.n * np.stack([np.sign(t.x), np.ones_like(t.x), np.ones_like(t.x)], 1)
        d, u = seg_dist(q, eb, eart)
        c = shade(fill("#64307a", t), furk(t.p, (0.3, 0, 1), 40, 2), 0.4)
        wid = np.interp(u, np.linspace(0, 1, 5), eshape) * 0.105
        r = d / np.maximum(wid, 1e-3)
        ins = sstep(0.2, 0.6, nn @ ef) * sstep(0.85, 0.7, r)
        inner = ramp3("#4a1640", "#a84a80", "#c46a94", sstep(0.05, 0.8, u) * 0.8 + r * 0.2)
        fold = np.sin((u - r * 0.12) * 26)
        inner = shade(inner, -0.5 * sstep(0.75, 0.95, fold) * sstep(0.15, 0.3, u) * sstep(0.75, 0.55, u))
        return over(c, inner, ins)
    m.add(ear(eb, eart, 0.105, ef, th=0.03, cup=0.04, n=8, rows=5, shape=eshape, bend=(0.015, 0.0, 0)),
          "ear.R", Mat(earcol, "skin", pattern="none", gloss=0.1), sym=True, texel=1.5)
    m.point("mouth", "head", Uj(0, 0.16, -0.03))

    # fur tufts
    tuftm = lockmat("#5e2c70", "#8a4c98", mid="#743888", streak=0.7)

    def sprout(sk, c0, d, flow, L, w, lift=0.4):
        p = sk.hit(V(c0), d); n = sk.normal(p)
        f = norm(V(flow)); f = norm(f - n * np.dot(f, n) + n * lift)
        b = p - n * 0.025 - f * 0.02
        return lock(b, b + f * L, w, w * 0.5, n * L * 0.12, n, 3, True)
    m.add(soften(sprout(hs, H, (0, 0.2, 1), (0, -1, 0.5), 0.11, 0.045, 0.8), hs, 0.5), "head", tuftm, ao=0.6)
    m.add(soften(join([sprout(hs, H, (0.3, 0.1, 1), (0.4, -1, 0.5), 0.09, 0.04, 0.7),
                       sprout(hs, A(0, 0, -0.03), (1, 0, 0.0), (0.5, -1, -0.2), 0.11, 0.045, 0.6),
                       sprout(hs, A(0, 0, -0.04), (1, 0, -0.45), (0.5, -1, -0.6), 0.1, 0.04, 0.6)]), hs, 0.5), "head", tuftm, sym=True, ao=0.6)
    claw = Mat(lambda t: mix("#4a2460", "#1e1024", t.v), "bone")
    m.add(join([fang(ank + V(i * 0.012, 0, 0.012), ank + V(i * 0.038, 0.055, -0.06), 0.018, (0, 0.022, 0.0), n=3) for i in (-1, 0, 1)]),
          "foot.R", claw, sym=True)

    # ------------------------------------------------------------ wings
    spar = Mat(lambda t: shade(fill("#4a2460", t), furk(t.p, (1, 0, 0.3), 30, 4), 0.5), "skin", pattern="none", gloss=0.3)

    def membr(t):
        u, v = t.u, t.v
        e = np.minimum(u, 1 - u) * 2
        c = ramp3("#4a2258", "#8a3c84", "#b45a9c", sstep(0.0, 0.8, e) * (0.45 + 0.55 * sstep(0.1, 0.8, v)))
        c = shade(c, (fbm(t.p, 14, 3, 6) - 0.5) * 2.5, 0.6)
        # veins fanning from the root
        vein = np.abs(((u * 4 + 0.3 * np.sin(v * 7 + u * 5)) % 1) - 0.5)
        c = over(c, "#3a1848", sstep(0.06, 0.02, vein) * sstep(0.15, 0.4, v) * sstep(1.0, 0.7, v) * 0.5)
        return over(c, "#34183f", sstep(0.9, 1.0, v) * 0.7)
    mem = Mat(membr, "skin", pattern="none", gloss=0.2)

    m.add(sweep([sh - V(0.03, 0, 0), lerp(sh, el, 0.5), el, lerp(el, wr, 0.5), wr], [0.036, 0.03, 0.03, 0.025, 0.026], 6), along_w(["arm.R", "fore.R"], [sh, el, wr], 0.3), spar, sym=True)
    m.add(blob(wr, 0.034, 6, 3), "fore.R", spar, sym=True)
    m.add(fang(wr + WF @ V(0, 0.01, 0), wr + WF @ V(-0.03, 0.11, -0.02), 0.02, WF @ V(0.02, 0, 0), n=4), "fore.R",
          Mat(lambda t: mix("#6a4a50", "#d8c0a8", t.v), "bone"), sym=True)
    for i, (tp, bw) in enumerate(zip(tips, bows)):
        pts = [lerp(wr, tp, s) + bw * 4 * s * (1 - s) for s in np.linspace(0, 1.04, 6)]
        r0 = 0.022 if i == 0 else 0.016
        m.add(sweep(pts, [r0, r0 * 0.9, r0 * 0.78, r0 * 0.65, r0 * 0.45, 1e-4], 4, side=WN), f"f{i + 1}.R", spar, sym=True)

    bil = WN * 0.035
    for i in range(2):
        pm = facing(panel(wr, tips[i], wr, tips[i + 1], 5, 4, 0.28, bil, bows[i], bows[i + 1]), -WN)
        a, b = f"f{i + 1}.R", f"f{i + 2}.R"
        m.add(pm, uv_w(pm, lambda u, v, a=a, b=b: {a: 1 - u, b: u}), mem, sym=True, ao=0.4)

    # inner membrane between the arm, the last finger and the flank
    lead = spline([sh, el, wr], 9)
    lead = np.array([sh, lerp(sh, el, 0.5), el, lerp(el, wr, 0.5), wr])

    def inner(u, v):
        # u from the flank (0) to the finger (1); v from the arm to the hem
        top = lead[int(round(u * 4))]
        hem = lerp(root_lo, tips[2], u)
        hem = lerp(hem, el, 0.3 * math.sin(math.pi * u))
        side_f = lerp(wr, tips[2], v) + bows[2] * 4 * v * (1 - v)
        side_b = lerp(sh, root_lo, v)
        pnt = lerp(top, hem, v)
        # follow the bow of the finger
        pnt = pnt + (side_f - lerp(wr, tips[2], v)) * u
        return pnt + bil * math.sin(math.pi * u) * math.sin(math.pi * v * 0.9)
    im = facing(sheet(inner, 4, 4), -WN)

    def iw(u, v):
        fb = sstep(0.0, 1.0, u) ** 1.2
        body = (1 - sstep(0.0, 0.6, u)) * sstep(0.0, 0.5, v)
        armw = np.clip(1 - fb - body, 0, 1)
        fore = sstep(0.35, 0.75, u)
        return {"f3.R": fb * (1 - body), "body": body * sstep(0.3, 0.9, v), "chest": body * (1 - sstep(0.3, 0.9, v)),
                "arm.R": armw * (1 - fore), "fore.R": armw * fore}
    m.add(im, uv_w(im, iw), mem, sym=True, ao=0.3)
    # leading web between shoulder and wrist
    lw = facing(polys([sh + WF @ V(0, 0.03, 0), el, wr, lerp(sh, wr, 0.5) + WF @ V(0.02, -0.03, 0)], [(0, 1, 3), (1, 2, 3)],
                      [(0, 0), (0.5, 0), (1, 0), (0.5, 0.6)], flat=False), -WN)
    m.add(lw, spar_w([("arm.R", sh, el), ("fore.R", el, wr)]), mem, sym=True, ao=0.4)

    # ------------------------------------------------------------ motion
    FAX = norm((0, 0.95, 0.3))  # axis of the wing beat

    # joint turns that fold the wing: arm down, forearm up beside it, fingers down
    ang = lambda v: math.degrees(math.atan2(v @ WF[:, 1], v @ WF[:, 0]))
    rest_a = [ang(el - sh), ang(wr - el)] + [ang(tp - wr) for tp in tips]
    shut = [a - b for a, b in zip((-55, 75, -100, -108, -116), rest_a)]
    FOLD = [shut[0], shut[1] - shut[0]] + [a - shut[1] for a in shut[2:]]

    def wing(p, s, flap=0, lag=0, sweep_=0, fold=0, twist=0, spread=0):
        """flap > 0 beats down and forward; lag bends the hand after the arm;
        sweep_ > 0 swings the wing forward; fold closes it; twist > 0 turns
        the leading edge down."""
        R = axis_angle(FAX, flap) @ axis_angle((0, 0, 1), sweep_) @ axis_angle(WF[:, 0], -twist)
        R = R @ axis_angle(WN, FOLD[0] * fold)
        turn2(p, "arm", s, R)
        turn2(p, "fore", s, axis_angle(FAX, lag * 0.6) @ axis_angle(WN, FOLD[1] * fold))
        for i in range(3):
            turn2(p, f"f{i + 1}", s, axis_angle(FAX, lag * (1.0 - 0.15 * i)) @ axis_angle(WN, FOLD[2 + i] * fold + (8 - 10 * i) * spread))

    def beat(t, amp=1.0, bias=0.0):
        """Wing angles over one beat; the downstroke runs from 0 to 0.45."""
        f = cycle(t, (0.0, -50), (0.22, -4), (0.45, 36), (0.7, 2))
        lag = cycle(t, (0.0, 10), (0.15, -22), (0.4, -8), (0.55, 22), (0.8, 28))
        fold = cycle(t, (0.0, 0.05), (0.3, -0.04), (0.5, 0.08), (0.72, 0.32), (0.9, 0.12))
        tw = cycle(t, (0.0, 0), (0.25, 14), (0.5, 0), (0.75, -14))
        return dict(flap=f * amp + bias, lag=lag * amp, fold=fold * amp, twist=tw * amp)

    BASE = dict(x=0, y=0, z=0, pitch=12, roll=0, yaw=0, nod=-8, look=0, cock=0, jaw=-8, ears=0, flare=0,
                flap=-10, lag=0, sweep_=0, fold=0.05, twist=0, spread=0, asym=0, legs=10, kick=0, tail=0)

    def act(p, **kw):
        a = {k: v + kw.get(k, 0) for k, v in BASE.items()}
        p.move("body", a["x"], a["y"], a["z"])
        p.rot("body", a["pitch"], a["roll"], a["yaw"])
        p.rot("head", a["nod"], a["cock"], a["look"])
        p.rot("jaw", a["jaw"])
        p.both("ear", -a["ears"], a["flare"])
        for s, k in (("R", 1), ("L", -1)):
            wing(p, s, a["flap"] + a["asym"] * k, a["lag"], a["sweep_"], a["fold"], a["twist"], a["spread"])
            p.side("leg", s, a["legs"] + a["kick"] * k, 6)
            p.side("foot", s, a["legs"] * 0.6 + 10)
        p.rot("tail", a["tail"])

    def fly(t, amp, lean, bob, bias=0.0):
        w = beat(t, amp, bias)
        w = {k: v - BASE[k] for k, v in w.items()}
        up = -math.cos(2 * math.pi * (t - 0.12))  # lowest just after the top of the stroke
        return dict(w, z=bob * up, pitch=lean - 4 * up * amp, nod=-lean * 0.7 + 5 * up, ears=6 * wave(t, 0.1) + lean * 0.5,
                    legs=lean * 0.8 + 10 * wave(t, -0.1), tail=12 * wave(t, -0.15), jaw=4 * wave(t, 0.2))

    @m.clip("walk", 10 / 24, loop=True)
    def _(p, t):
        act(p, **fly(t, 1.0, 22, 0.045, -4))

    def hover(t):
        d = fly((t * 2) % 1.0, 0.8, 0, 0.04)
        d["look"] = 12 * wave(t)
        d["cock"] = 5 * wave(t, 0.5)
        d["kick"] = 8 * wave(t)
        return d

    @m.clip("idle", 26 / 24, loop=True)
    def _(p, t):
        act(p, **hover(t))

    H0 = hover(0.0)

    def seq(p, t, *ks):
        """Run through keyed poses that start from and return to the hover."""
        ks = [(0, H0)] + [(k[0], dict(H0, **k[1])) + tuple(k[2:]) for k in ks]
        act(p, **keyed(t, *ks))

    # swooping bite
    rise = dict(y=-0.16, z=0.16, pitch=-22, nod=6, jaw=6, ears=-10, flare=8, flap=-50, lag=-10, fold=0.0, twist=-10, sweep_=-10, legs=-10)
    dive = dict(y=0.12, z=0.02, pitch=40, nod=-30, jaw=24, ears=30, flap=-25, lag=-25, fold=0.4, sweep_=-15, twist=10, legs=40)
    bite = dict(y=0.36, z=-0.1, pitch=30, nod=-22, jaw=-24, ears=35, flap=25, lag=10, fold=0.1, sweep_=0, twist=10, legs=-30, spread=1)
    tug = dict(y=0.32, z=-0.12, pitch=22, nod=-14, jaw=-22, cock=16, look=14, ears=30, flap=10, lag=15, fold=0.25, sweep_=10, legs=-20)
    climb = dict(y=0.14, z=0.0, pitch=-6, nod=0, jaw=0, flap=-45, lag=15, fold=0.2, legs=10)

    @m.clip("attack", 0.875, hit=0.43)
    def _(p, t):
        seq(p, t, (0.26, rise), (0.36, dive, "f"), (0.43, bite, "l"), (0.56, tug, "q"), (0.78, climb), (1, {}))

    @m.clip("hit", 0.375)
    def _(p, t):
        a = snap(t, 0, 0.2) * (1 - seg(t, 0.25, 1))
        d = dict(H0)
        for k, v in dict(y=-0.06, z=0.02, pitch=-14, roll=10, nod=-22, look=20, cock=15, jaw=24, ears=35, flare=10, flap=30, fold=0.35, asym=15, legs=-25).items():
            d[k] = d.get(k, 0) + v * a
        act(p, **d)

    hull = Hull(m)
    core = hull.of("body", "chest", "head", "jaw")
    jolt = dict(y=-0.08, z=0.12, pitch=-30, roll=-15, nod=-20, jaw=25, ears=20, flare=15, flap=-45, lag=-20, fold=0.1, asym=20, legs=-30)
    curl = dict(y=-0.14, z=0.2, pitch=-50, roll=35, yaw=20, nod=20, jaw=12, ears=40, flap=30, lag=10, fold=0.85, sweep_=25, legs=-45)
    drop = dict(curl, z=0.16, pitch=-75, roll=25, yaw=30, fold=0.75)

    def sprawl(p, k=0.0):
        """On its back with the wings thrown open on the ground."""
        act(p, y=-0.14, pitch=-100, roll=8, yaw=30, nod=14, look=28, cock=10, jaw=8, ears=15, flare=40,
            flap=-BASE["flap"], fold=-BASE["fold"], legs=-35 - 15 * k, kick=18, tail=-60)
        p.both("leg", 0, 25)
        G = p.grot("chest")
        for s, sg, fo, sw in (("R", 1, 0.12, 5), ("L", -1, 0.35, -20)):
            n_w, x_w = G @ (WN * [sg, 1, 1]), G @ V(sg, 0, 0)
            side = rotm(0, 0, 30 - sw * sg) @ V(sg, 0, 0)
            want = norm(side + V(0, 0, -0.02 + 0.25 * k))
            dn = norm(V(0, 0, -1) + want * want[2])
            F0 = np.stack([x_w, np.cross(n_w, x_w), n_w], 1)
            F1 = np.stack([want, np.cross(dn, want), dn], 1)
            Rf = axis_angle(WN, FOLD[0] * fo)
            p.orient(f"arm.{s}", F1 @ F0.T @ G @ (Rf if sg > 0 else mirR(Rf)))
            turn2(p, "fore", s, axis_angle(WN, FOLD[1] * fo))
            for i in range(3):
                turn2(p, f"f{i + 1}", s, axis_angle(WN, FOLD[2 + i] * fo))
        hull.ground(p, "body", -0.015, sel=core)

    @m.clip("death", 1.25, land=0.62)
    def _(p, t):
        if t < 0.45:
            seq(p, t, (0.12, jolt, "s"), (0.32, curl), (0.45, drop, "l"))
            return p
        q = posed(m, act, **dict(H0, **drop))
        e = posed(m, sprawl, abs(shake(t, 0.62, 0.95, 1.5, 1.5)))
        d = fall(t, 0.45, 0.62, 1.3)
        o = mixpose(q, e, d)
        o.move("body", 0, 0, hop(lin(t, 0.62, 0.78), 0.06) + hop(lin(t, 0.78, 0.88), 0.018))
        return o
    return m
