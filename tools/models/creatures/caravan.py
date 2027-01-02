"""Treasure caravan: a wooden cart heaped with gold and sacks under a red
canopy, with a strongbox riding on its front deck."""
from kit import *
from kit.beasts import *

WOOD, WOOD_D, WOOD_L = "#7c5024", "#35200e", "#c49050"
GOLD, GOLD_D, GOLD_L = "#c4840c", "#5a2a02", "#f6c840"
RED, RED_D, RED_L = "#b0301a", "#56120e", "#e0603a"
IRON, IRON_D, IRON_L = "#6e5a44", "#2c221a", "#b09a78"

R = 0.175
HW = 0.29              # half width of the bed
Y0, Y1 = -0.40, 0.24   # rear and front of the bed
YC = (Y0 + Y1) / 2
HL = (Y1 - Y0) / 2
FZ, TZ = 0.23, 0.42    # floor and top of the walls
WX = 0.36
WY = (0.19, -0.28)
CZ, PZ = 0.83, 1.02     # canopy eaves and peak
SPLAY = 0.03


def build():
    m = Model("caravan", unit=1.0, tex=512, height=1.05, ao_reach=0.16)
    B = Batch(m)
    rng = np.random.default_rng(5)

    # ------------------------------------------------------------ skeleton
    m.bone("body", "root", (0, YC, FZ), (0, YC + 0.2, FZ), upper=1.0)
    wheels = []
    for i, y in enumerate(WY):
        m.bone(f"wheel{i}.R", "root", (WX, y, R), (WX + 0.1, y, R), upper=0.0, sym=True)
        wheels += [f"wheel{i}.R", f"wheel{i}.L"]
    m.bone("wall.R", "body", (HW, YC, FZ), (HW, YC, TZ), sym=True)
    m.bone("wallF", "body", (0, Y1, FZ), (0, Y1, TZ))
    m.bone("wallB", "body", (0, Y0, FZ), (0, Y0, TZ))
    CORN = [(sx, sy) for sy in (1, -1) for sx in (1, -1)]
    foot = lambda sx, sy: V(sx * (HW - 0.005), YC + sy * (HL - 0.005), FZ - 0.01)
    top = lambda sx, sy: V(sx * (HW + SPLAY), YC + sy * (HL + SPLAY), CZ)
    posts = []
    for i, (sx, sy) in enumerate(CORN):
        posts.append(f"post{i}")
        m.bone(posts[-1], "body", foot(sx, sy), top(sx, sy))
    PEAK = V(0, YC, PZ)
    m.bone("canopy", "body", (0, YC, CZ), PEAK)
    m.bone("peak", "canopy", PEAK, PEAK + V(0, 0, 0.05))
    for i, (sx, sy) in enumerate(CORN):
        m.bone(f"corner{i}", "canopy", top(sx, sy), top(sx, sy) - V(0, 0, 0.1))
    for i, (sx, sy) in enumerate(CORN):
        m.bone(f"hem{i}", f"corner{i}", top(sx, sy) - V(0, 0, 0.2))
    GC = V(0, YC, TZ + 0.02)
    m.bone("gold", "body", GC, GC + V(0, 0, 0.1))
    m.bone("goldtop", "gold", GC + V(0, 0, 0.1), GC + V(0, 0, 0.2))
    m.bone("goldbed", "gold", GC, GC - V(0, 0, 0.1))
    SACKS = [(0.17, YC + 0.195, 0.105, 0.21), (-0.175, YC + 0.19, 0.1, 0.195), (0.175, YC - 0.19, 0.102, 0.2), (-0.168, YC - 0.195, 0.11, 0.22)]
    SZ = TZ + 0.015
    for i, (x, y, r, h) in enumerate(SACKS):
        m.bone(f"sack{i}", "body", (x, y, SZ), (x, y, SZ + h))
    CW, CD, CHh = 0.2, 0.115, 0.15
    CH = V(0, Y1 + 0.045 + CD, FZ + 0.01)   # chest
    m.bone("chest", "body", CH, CH + V(0, 0, CHh))
    hinge = CH + V(0, -CD, CHh)
    m.bone("lid", "chest", hinge, hinge + V(0, 2 * CD, 0))
    LOOSE = 4
    for i in range(LOOSE):
        m.bone(f"spill{i}", "gold", GC + V(0, 0, 0.06))

    # ------------------------------------------------------------ materials
    wood = woodmat(WOOD, WOOD_D, WOOD_L, var=0.13, f=0.8, ao=0.45, amt=1.2, gap=0.008, texel=1.0)
    woodin = woodmat("#6a4424", "#2a180c", "#9a6c40", var=0.12, ao=0.4, texel=0.4)
    bk = dict(rusting=0.15, rust="#6a4024", metal=0.35, gloss=0.5)
    iron = ironmat(IRON, IRON_D, IRON_L, ao=0.4, edge=0.008, texel=1.1, **bk)
    ironr = metalmat(IRON, IRON_D, IRON_L, ao=0.4, **bk)
    studs = lambda *s: rivets(s, 0.011, "#a08a68", light="#fff0c8")
    DOWN = [(0, 0, -1)]

    def put2(g, bn, out, sym=False, mt=None):
        """A timber whose faces turned away from `out` are seldom seen."""
        seen = lambda c, n: n @ V(out) > -0.5
        B.put(split(g, seen), bn, mt or wood, sym=sym)
        B.put(split(g, lambda c, n: ~seen(c, n)), bn, woodin, sym=sym)

    def ropec(t):
        s = (t.u * 9 + t.v * 40) % 1.0
        turn = np.abs(np.sin((t.v * 45 + t.u) * math.pi))
        return ramp3("#2e1e10", "#7a5c38", "#b89868", 0.1 + 0.5 * turn + 0.3 * np.sin(s * math.pi) + (noise(t.p, 40, 2) - 0.5) * 0.3)
    rope = stuff(ropec, "cloth", 1.4, 0.4)

    def goldramp(k):
        return over(ramp3(GOLD_D, GOLD, GOLD_L, k), "#fff2b8", sstep(0.9, 1.05, k) * 0.6)
    gk = dict(metal=0.15, gloss=0.4)
    coinm = stuff(lambda t: goldramp(coinshade(t) - 0.04 + (noise(t.p, 18, 5) - 0.5) * 0.3), "gold", 1.1, 0.2, **gk)

    # ------------------------------------------------------------ chassis
    for y in WY:
        B.put(timber((-WX, y, R), (WX, y, R), 0.024, 0.024, caps=(False, False)), "body", woodin)
    DECK = CH[1] + CD + 0.035
    B.put(timber((0.17, Y0 - 0.05, FZ - 0.045), (0.17, DECK + 0.02, FZ - 0.045), 0.032, 0.03), "body", wood, sym=True, texel=0.6)
    B.put(crate((0, YC, FZ - 0.005), (HW + 0.01, HL + 0.01, 0.018), 1, boards=5), "body", woodin)
    # front deck
    put2(timber((0, Y1, FZ - 0.012), (0, DECK, FZ - 0.012), HW, 0.022, boards=5, bev=0.008, bev_top=True), "body", (0, 0, 1))
    B.put(timber((-HW - 0.02, DECK, FZ - 0.015), (HW + 0.02, DECK, FZ - 0.015), 0.028, 0.032, bev=0.01, bev_top=True), "body", wood)
    for sx in (1, -1):
        B.put(crate((sx * 0.17, DECK, FZ - 0.015), (0.025, 0.034, 0.037), 0, caps=(False, False), hide=[(0, -1, 0), (0, 0, -1)],
                    extra=studs((0.5, 0.5)), only=(0, 1, 0)), "body", iron)

    # ------------------------------------------------------------ walls
    def wall(bn, a, b, out, sym=False, straps=()):
        a, b, out = V(a), V(b), V(out)
        hgt = (TZ - FZ) / 2
        mid = V(0, 0, FZ + hgt)
        put2(timber(a + mid, b + mid, 0.016, hgt - 0.01, boards=3, hide=DOWN + [(0, 0, 1)]), bn, out, sym)
        B.put(timber(a + V(0, 0, TZ) + out * 0.01, b + V(0, 0, TZ) + out * 0.01, 0.03, 0.026, bev=0.01, bev_top=True, tone=0.05), bn, wood, sym=sym)
        B.put(timber(a + V(0, 0, FZ + 0.02) + out * 0.01, b + V(0, 0, FZ + 0.02) + out * 0.01, 0.026, 0.024, hide=[-out], bev=0.008, bev_top=True), bn, wood, sym=sym)
        for s in straps:
            c = lerp(a, b, s) + out * 0.03
            B.put(timber(c + V(0, 0, FZ - 0.008), c + V(0, 0, TZ + 0.03), 0.024, 0.014, up=out, hide=[-out], caps=(False, True),
                         extra=studs((0.5, 0.13), (0.5, 0.5), (0.5, 0.88)), only=out), bn, iron, sym=sym)
    wall("wall.R", (HW, Y0, 0), (HW, Y1, 0), (1, 0, 0), True, (0.34, 0.66))
    wall("wallF", (-HW, Y1, 0), (HW, Y1, 0), (0, 1, 0))
    wall("wallB", (-HW, Y0, 0), (HW, Y0, 0), (0, -1, 0), False, (0.5,))

    # ------------------------------------------------------------ posts
    def lashing(c, d, r, h, turns=1):
        prof = [(r * 0.8, -h)]
        for k in range(turns):
            prof.append((r, -h + (k + 0.5) * 2 * h / turns))
            prof.append((r * (0.88 if k < turns - 1 else 0.8), -h + (k + 1) * 2 * h / turns))
        return on_axis(revolve(prof, 6, hard=80), c, d)

    for i, (sx, sy) in enumerate(CORN):
        f, tp = foot(sx, sy), top(sx, sy)
        d = norm(tp - f)
        B.put(timber(f, tp + d * 0.075, 0.026, 0.026, up=(0, 1, 0), bev=0.01, caps=(False, True), taper=0.88), posts[i], wood)
        # iron sockets where the post meets the wall
        for z, hh in ((TZ - 0.005, 0.036), (FZ + 0.025, 0.03)):
            c = lerp(f, tp, (z - f[2]) / (tp[2] - f[2]))
            B.put(crate(c, (0.04, 0.04, hh), 2, extra=studs((0.5, 0.5)), only=[(sx, 0, 0), (0, sy, 0)], hide=DOWN), posts[i], iron)
        B.put(lashing(tp - d * 0.005, d, 0.04, 0.03), posts[i], rope)

    # ------------------------------------------------------------ canopy
    def cloth(t):
        # u across a panel, v from the peak to the eave; v > 1 on the valance
        u, v = t.u, t.v
        e = np.minimum(u, 1 - u)
        # creases fanning out from the peak and pulled in from the corners
        fan = np.sin(u * 6.28 * 4 + 1.2 * np.sin(v * 4 + 1)) * sstep(0.05, 0.7, v)
        pull = np.sin((e * 9 - v * 5) * 3.1) * sstep(0.35, 0.05, e) * sstep(0.3, 0.9, v)
        k = 0.5 + 0.2 * fan + 0.12 * pull + (fbm(t.p, 12, 3, 3) - 0.5) * 0.35 - 0.12 * sstep(0.25, 0.0, v)
        k = k + 0.2 * sstep(0.07, 0.015, e) + 0.12 * sstep(0.9, 1.0, v)
        c = ramp3(RED_D, RED, RED_L, k)
        c = over(c, RED_D, sstep(0.012, 0.0, e) * 0.6)
        w = (v - 1.01) * 0.2
        cv = ramp3(RED_D, RED, RED_L, 0.5 - 2.2 * w + 0.14 * np.sin(u * 55 + w * 20) + (fbm(t.p, 20, 2, 4) - 0.5) * 0.3)
        cv = over(cv, RED_L, sstep(0.016, 0.004, w) * 0.6)
        cv = over(cv, RED_D, sstep(0.006, 0.002, np.abs(w - 0.024)) * 0.5)
        return np.where((v > 1.005)[:, None], cv, c)
    clothm = stuff(cloth, "cloth", 1.1, 0.3)

    tops = [top(sx, sy) for sx, sy in CORN]
    order = [0, 1, 3, 2]
    ctr = V(0, YC, CZ)

    def cpt(i, u, v):
        """Point of canopy panel i: u along its eave, v down from the peak."""
        a, b = tops[order[i]], tops[order[(i + 1) % 4]]
        e = lerp(a, b, u)
        sag = math.sin(math.pi * u)
        e = e + (ctr - e) * 0.12 * sag - V(0, 0, 0.04 * sag)
        q = lerp(PEAK, e, v)
        q[2] = CZ + (e[2] - CZ) * v + (PZ - CZ) * (1 - v) ** 1.9
        return q

    def cweight(i, u, v):
        ca, cb = f"corner{order[i]}", f"corner{order[(i + 1) % 4]}"
        k = np.clip(v, 0, 1)
        return {"peak": 1 - k, ca: k * (1 - u), cb: k * u}

    for i in range(4):
        g = facing(sheet(lambda u, v, i=i: cpt(i, u, max(v, 0.04)), 6, 4), (0, 0, 1))
        m.add(g, cweight(i, g.uv[:, 0], g.uv[:, 1]), clothm, texel=1.1, ao=0.3)
        # tattered valance: ragged tongues of cloth with slits between them
        out = norm((cpt(i, 0.5, 1) - ctr) * [1, 1, 0])
        cols = [(0.03, 0.03)]
        cuts = np.array([0.03, 0.2, 0.4, 0.6, 0.8, 0.97])
        cuts[1:-1] += rng.uniform(-0.06, 0.06, 4)
        for k in range(5):
            a, b = cuts[k], cuts[k + 1]
            w = b - a
            env = 0.75 + 0.35 * math.sin(math.pi * (a + b) / 2)
            L = rng.uniform(0.08, 0.14) * env
            s = rng.uniform(0.3, 0.7)
            cols += [(a + w * s * 0.45, L * rng.uniform(0.5, 0.7)), (a + w * s, L),
                     (a + w * (s + (1 - s) * 0.4), L * rng.uniform(0.45, 0.65)), (a + w * (s + (1 - s) * 0.7), L * rng.uniform(0.7, 0.95))]
            cols.append((b, 0.03 if k == 4 else rng.choice([0.012, 0.04, 0.055])))
        vs, uv, fs = [], [], []
        for j, (u, L) in enumerate(cols):
            p0 = cpt(i, u, 1)
            fl = 0.012 + 0.012 * math.sin(u * 25 + i)
            vs += [p0, p0 + out * fl * (0.5 + L * 8) - V(0, 0, L)]
            uv += [(u, 1.01), (u, 1.01 + L / 0.2)]
            if j:
                q = 2 * j
                fs += [(q - 2, q, q + 1), (q - 2, q + 1, q - 1)]
        g = facing(Mesh(vs, fs, None, uv), out)
        ca, cb = order[i], order[(i + 1) % 4]
        u, dn = g.uv[:, 0], (g.uv[:, 1] - 1.01)
        m.add(g, {f"corner{ca}": (1 - u) * (1 - dn), f"corner{cb}": u * (1 - dn), f"hem{ca}": (1 - u) * dn, f"hem{cb}": u * dn}, clothm, texel=1.0, ao=0.3)
    B.put(timber(PEAK - V(0, 0, 0.04), PEAK + V(0, 0, 0.075), 0.026, 0.026, up=(0, 1, 0), bev=0.01, caps=(False, True)), "peak", wood)
    B.put(lashing(PEAK - V(0, 0, 0.005), (0, 0, 1), 0.045, 0.025), "peak", rope)

    # ------------------------------------------------------------ gold heap
    GX, GY, GH = HW + 0.012, HL + 0.012, 0.19

    def rimr(a):
        """Reach of the heap in direction a: a rounded oblong."""
        c, s = abs(math.cos(a)), abs(math.sin(a))
        return ((c / GX) ** 4 + (s / GY) ** 4) ** -0.25

    def heapz(s, a=0.0):
        s = min(max(s, 0.0), 1.0)
        return GH * (1 - s ** 2.0) ** 1.2 + 0.06 * math.sin(3 * a + 1) * s * (1 - s)

    def hp(s, a):
        rr = rimr(a) * s
        return GC + V(math.cos(a) * rr, math.sin(a) * rr, heapz(s, a))

    angs = np.linspace(0, 2 * math.pi, 16, endpoint=False)
    hm = grid([[hp(s, a) for a in angs] for s in (1.0, 0.86, 0.68, 0.48, 0.26)], True, cap1=True)
    hm.normals()
    pile = coinpile(hm, 0.04, 4)

    def goldc(t):
        return goldramp(pile(t.p) + 0.12 * (t.z - GC[2]) / GH - 0.06 + (fbm(t.p, 7, 2, 2) - 0.5) * 0.15)
    gold = paint(goldc, "gold", **gk)
    gwk = lambda z: sstep(0.03, 0.2, z - GC[2])
    gw = lambda P: {"gold": 1 - gwk(P[:, 2]), "goldtop": gwk(P[:, 2])}

    def sector(c):
        q = c - GC
        return np.where(q[:, 2] > GH * 0.8, 4, np.floor((np.arctan2(q[:, 1], q[:, 0]) + math.pi / 4) / (math.pi / 2)) % 4)
    # unwrapped in flatter pieces so that coins on the slopes stay sharp
    for k in range(5):
        m.add(split(hm, lambda c, n, k=k: sector(c) == k), gw, gold, texel=2.6, ao=0.3)
    # the body of the heap inside the walls, seen only when they fall away
    skirt = grid([[GC + (hp(1.0, a) - GC) * [0.92, 0.92, 0] - V(0, 0, 0.18) for a in angs], [hp(1.0, a) for a in angs]], True)
    m.add(skirt, lambda P: {"gold": (P[:, 2] > GC[2] - 0.05) * 1.0, "goldbed": (P[:, 2] < GC[2] - 0.05) * 1.0},
          stuff(lambda t: goldramp(0.15 + 0.6 * (noise(t.p, 40, 3) - 0.2)), "gold", **gk), texel=0.4, ao=0.3)

    def free(p):
        return all(math.hypot(p[0] - x, p[1] - y) > r for x, y, r, _ in SACKS)
    # coins laid in overlapping rows like shingles, with gaps left to the paint
    spots = []
    for row, s0 in enumerate((0.93, 0.8, 0.66, 0.51, 0.35, 0.17)):
        n_ = int(2 * math.pi * 0.33 * s0 / 0.066) + 1
        for j in range(n_):
            a = 2 * math.pi * (j + 0.5 * (row % 2) + rng.uniform(-0.25, 0.25)) / n_
            s = s0 + rng.uniform(-0.03, 0.03)
            if free(hp(s, a)):
                spots.append((s, a))
    for idx in sorted(rng.permutation(len(spots))[:44]):
        s, a = spots[idx]
        p = hp(s, a)
        n = norm(np.cross(hp(min(s + 0.03, 1), a) - hp(s - 0.03, a), hp(s, a + 0.03) - hp(s, a - 0.03)))
        down = norm(V(math.cos(a), math.sin(a), 0))
        cn = norm(n * 0.75 + V(0, 0, 0.35) + rng.normal(0, 0.16, 3))
        k = float(gwk(p[2]))
        m.add(coin(p + cn * 0.008 + down * 0.004, cn, rng.uniform(0.033, 0.041), 0.016, 7, down, whole=False), {"gold": 1 - k, "goldtop": k}, coinm, texel=1.1, ao=0.2)
    # coins spilling over the rim of the walls
    for bn, o, pts in (("wall.R", (1, 0, 0), [(HW + 0.02, YC - 0.045), (HW + 0.025, YC + 0.04), (HW + 0.02, YC + 0.17)]),
                       ("wall.L", (-1, 0, 0), [(-HW - 0.02, YC - 0.03), (-HW - 0.02, YC + 0.05)]),
                       ("wallF", (0, 1, 0), [(-0.05, Y1 + 0.02), (0.04, Y1 + 0.025)]), ("wallB", (0, -1, 0), [(0.07, Y0 - 0.02)])):
        for x, y in pts:
            B.put(coin((x, y, TZ + 0.038), norm(V(0, 0, 1) + V(o) * 0.35 + rng.normal(0, 0.1, 3)), 0.03, 0.014, 7, o, whole=False), bn, coinm)
    # loose coins that fly when the cart breaks, hidden in the heap
    for i in range(LOOSE):
        c = GC + V(0, 0, 0.04)
        g = join([coin(c + V(dx, dy, 0.012 * k), norm((rng.normal(0, 0.08), rng.normal(0, 0.08), 1)), 0.036, 0.012, 6, (1, 0.3 * k, 0), back=True)
                  for k, (dx, dy) in enumerate(((0, 0), (0.06, 0.035)))])
        B.put(g, f"spill{i}", coinm, texel=1.0, ao=0.0)

    # ------------------------------------------------------------ sacks
    def sackc(t):
        v, u = t.v, t.u
        g = np.cos(u * 2 * math.pi * 5)
        fold = g * sstep(0.3, 0.68, v) + 0.6 * np.sin(u * 2 * math.pi * 9 + 4 * noise(t.p, 9, 1)) * sstep(0.2, 0.65, v)
        k = 0.5 + 0.2 * fold + (fbm(t.p, 14, 3, 6) - 0.5) * 0.5 + 0.35 * (v - 0.35) - 0.2 * sstep(0.25, 0.0, v)
        k = k - 0.3 * sstep(0.58, 0.72, v) * (v < 0.72)
        k = np.where(v > 0.74, 0.45 + 0.25 * g + (v - 0.85) * 1.2, k)
        c = ramp3("#4a3016", "#9a7444", "#d0ac78", k)
        du = np.abs(((u * 2 + 0.3) % 1) - 0.5)
        c = over(c, "#5a3c1c", sstep(0.025, 0.01, du) * (v < 0.55) * 0.6)
        tie = sstep(0.055, 0.04, np.abs(v - 0.74))
        c = over(c, ramp3("#2a180a", "#6e4a28", "#a88050", 0.5 + 0.4 * np.sin(u * 90 + v * 120)), tie)
        return np.where((v > 1.05)[:, None], ramp3("#2e1c0c", "#6e5030", "#b08c5c", 1.0 - (v - 1.1) * 1.1), c)
    sackm = stuff(sackc, "cloth", 1.3, 0.5)
    for i, (x, y, r, h) in enumerate(SACKS):
        lean = norm((x, y - YC, 0))[:2] * 0.035
        B.put(sack((x, y, SZ), r, h, 10, i, lean), f"sack{i}", sackm)

    # ------------------------------------------------------------ chest
    cwood = woodmat("#6c4222", "#2a160a", "#b07c48", var=0.12, f=1.0, ao=0.4, texel=1.3, amt=1.2, gap=0.007)
    # hollow box so that the lid can open on gold
    th = 0.02
    for sy in (1, -1):
        put2(crate(CH + V(0, sy * (CD - th / 2), CHh / 2), (CW, th / 2, CHh / 2), 0, boards=2, hide=DOWN), "chest", (0, sy, 0), mt=cwood)
    for sx in (1, -1):
        put2(crate(CH + V(sx * (CW - th / 2), 0, CHh / 2), (th / 2, CD - th, CHh / 2), 1, boards=2, caps=(False, False), hide=DOWN), "chest", (sx, 0, 0), mt=cwood)
    B.put(crate(CH + V(0, 0, 0.01), (CW - th, CD - th, 0.01), 0), "chest", woodin)
    hoard = revolve([(1, 0), (0.75, 0.6), (0, 1)], 8).xf(None, CH + V(0, 0, CHh - 0.03), (CW - th + 0.01, CD - th + 0.01, 0.07))
    hpile = coinpile(hoard, 0.03, 8)
    B.put(hoard, "chest", stuff(lambda t: goldramp(hpile(t.p)), "gold", 1.2, 0.0, **gk))
    # bands and corner irons
    BX = 0.12
    for x in (-BX, BX):
        B.put(crate(CH + V(x, 0, CHh / 2), (0.022, CD + 0.007, CHh / 2 + 0.002), 2, up=(0, 1, 0), caps=(False, False), hide=[(1, 0, 0), (-1, 0, 0)],
                    extra=studs((0.5, 0.35), (0.5, 0.65)), only=[(0, 1, 0), (0, -1, 0)]), "chest", iron)
    for z in (0.016, CHh - 0.014):
        B.put(crate(CH + V(0, 0, z), (CW + 0.008, CD + 0.009, 0.016), 0, hide=DOWN + [(0, 0, 1)],
                    extra=studs((0.08, 0.5), (0.35, 0.5), (0.65, 0.5), (0.92, 0.5)), only=(0, 1, 0)), "chest", iron)
    for sx in (1, -1):
        for sy in (1, -1):
            B.put(crate(CH + V(sx * (CW - 0.012), sy * (CD - 0.012), CHh / 2), (0.022, 0.022, CHh / 2 - 0.03), 2, up=(0, 1, 0), caps=(False, False),
                        hide=[(-sx, 0, 0), (0, -sy, 0)]), "chest", iron)
    # lid
    LH, NA = 0.09, 7
    arc = [(CD * math.cos(a), LH * math.sin(a)) for a in np.linspace(0, math.pi, NA + 1)]
    lc = CH + V(0, 0, CHh)

    def lidc(t):
        q = t.p - lc
        a = np.arctan2(q[:, 2] / LH, q[:, 1] / CD) / math.pi * 4
        bi = np.floor(a); f = a - bi
        end = np.abs(t.n[:, 0]) > 0.7
        under = t.n[:, 2] < -0.7
        gx, gy = np.where(end, q[:, 2], f * 0.09), np.where(end, q[:, 1], q[:, 0])
        c = ramp3("#2a160a", "#6c4222", "#b07c48", 0.52 + (hash1(bi, 2) - 0.5) * 0.25 + grain(gx, gy, hash1(bi, 2), 1.0) * 0.33)
        c = over(c, "#2a160a", sstep(0.09, 0.03, np.minimum(f, 1 - f)) * ~end * 0.85)
        # iron edging round the ends of the lid
        rr = np.hypot(q[:, 1] / CD, q[:, 2] / LH)
        c = over(c, ramp3(IRON_D, IRON, IRON_L, 0.5 + ironk(t.p, 20) * 0.3 + (rr - 0.9) * 2), end * sstep(0.76, 0.8, rr))
        return np.where(under[:, None], ramp3("#3a1e0e", "#8a5a30", "#c08a50", 0.6 + grain(q[:, 1], q[:, 0], 0.3) * 0.3), c)
    lidg = plate(arc, lc - V(CW, 0, 0), (0, 1, 0), (0, 0, 1), 2 * CW, grain=0)
    curved = lambda c, n: (np.abs(n[:, 0]) < 0.7) & (n[:, 2] > -0.7)
    sm = split(lidg, curved)
    q = sm.v - lc
    sm.n = norm(np.stack([np.zeros(len(q)), q[:, 1] / CD ** 2, q[:, 2] / LH ** 2], 1))
    B.put(join([sm, split(lidg, lambda c, n: ~curved(c, n))]), "lid", stuff(lidc, "wood", 1.3, 0.2))
    for x in (-BX, BX):
        pts = [lc + V(x, (CD + 0.005) * math.cos(a), (LH + 0.005) * math.sin(a)) for a in np.linspace(0, math.pi, NA + 1)]
        B.put(split(sweep(pts, (0.022, 0.006), side=(1, 0, 0), prof=[(1, -1), (1, 1), (-1, 1), (-1, -1)]).flat(), lambda c, n: ((c - lc) * n)[:, 1:].sum(1) > -0.02), "lid", ironr)
    B.put(crate(lc + V(0, CD + 0.004, 0.012), (CW + 0.006, 0.006, 0.012), 0, hide=[(0, -1, 0), (0, 0, -1)]), "lid", iron)
    # lock
    lk = CH + V(0, CD + 0.008, CHh - 0.045)
    shield = [(-0.035, 0.05), (0.035, 0.05), (0.045, 0.01), (0.03, -0.04), (0, -0.065), (-0.03, -0.04), (-0.045, 0.01)]
    key = lambda x, y, w, l, c: over(c, "#1a1008", np.maximum(sstep(0.012, 0.009, np.hypot(x - w / 2, y - l * 0.6)), sstep(0.007, 0.005, np.abs(x - w / 2)) * (y > l * 0.3) * (y < l * 0.6)))
    B.put(plate(shield, lk, (-1, 0, 0), (0, 0, 1), 0.016, back=False, extra=key, tone=0.15), "chest",
          ironmat("#a07c40", "#4a3418", "#f0d088", rusting=0.0, metal=0.4, gloss=0.5, ao=0.3, edge=0.008), texel=2.5)

    # ------------------------------------------------------------ spoked wheels
    def wloc(t):
        q = symp(t.p)
        cy = np.where(q[:, 1] > (WY[0] + WY[1]) / 2, WY[0], WY[1])
        return q - np.stack([np.full_like(cy, WX), cy, np.full_like(cy, R)], 1)
    tw, ri = 0.03, R - 0.048

    def rimc(t):
        q = wloc(t)
        a = np.arctan2(q[:, 2], q[:, 1]); rr = np.hypot(q[:, 1], q[:, 2])
        c = ramp3(WOOD_D, WOOD, WOOD_L, 0.52 + grain(rr + q[:, 0], a * R, 0.6, 1.0) * 0.3 + 0.15 * sstep(0.012, 0.0, rr - ri))
        sg = (a / (2 * math.pi) * 4 + 0.125) % 1
        c = over(c, WOOD_D, sstep(0.012, 0.004, np.minimum(sg, 1 - sg)))
        tc = ramp3(IRON_D, IRON, IRON_L, 0.45 + ironk(t.p, 20) * 0.3 + 0.2 * sstep(R - 0.008, R, rr))
        c = over(c, tc, sstep(R - 0.02, R - 0.015, rr))
        # nails in the felloe
        na = (((a - 0.2) / (2 * math.pi) * 8 + 0.5) % 1 - 0.5) * 2 * math.pi / 8 * rr
        return rivet(na, rr - (ri + 0.014), 0.007, c, "#a08a68", light="#fff0c8")
    rimm = stuff(rimc, "wood", 1.1, 0.4, gloss=0.3)
    rim = revolve([(ri, -tw), (R, -tw), (R, tw), (ri, tw), (ri, -tw)], 14, phase=90)
    hub = revolve([(0, -0.04), (0.046, -0.04), (0.05, 0.032), (0.028, 0.046), (0, 0.07)], 7)
    spokes = join([sweep([V(math.cos(a), math.sin(a), 0) * 0.035, V(math.cos(a), math.sin(a), 0) * (ri + 0.008)], [(0.02, 0.02), (0.016, 0.016)], 4, side=(0, 0, 1), phase=45).flat()
                   for a in np.linspace(0, 2 * math.pi, 8, endpoint=False) + 0.2])
    spokem = stuff(lambda t: ramp3(WOOD_D, WOOD, WOOD_L, 0.55 + (noise(t.p, 30, 2) - 0.5) * 0.5), "wood", 0.7, 0.4)
    inner = lambda c, n: n[:, 2] < -0.5
    for i, y in enumerate(WY):
        c = V(WX, y, R); bn = f"wheel{i}.R"
        B.put(split(rim, lambda c, n: ~inner(c, n)).xf(WHEEL, c), bn, rimm, sym=True)
        B.put(split(rim, inner).xf(WHEEL, c), bn, rimm, sym=True, texel=0.5)
        B.put(spokes.xf(WHEEL, c), bn, spokem, sym=True)
        B.put(hub.xf(WHEEL, c), bn, ironr, sym=True)
    m.point("mouth", "goldtop", GC + V(0, 0, GH))
    B.done()

    # ------------------------------------------------------------ motion
    sacks = [f"sack{i}" for i in range(4)]
    corners = [f"corner{i}" for i in range(4)]

    def act(p, go=0.0, air=0.0, x=0.0, y=0.0, z=0.0, pitch=0.0, roll_=0.0, yaw=0.0, sway=0.0, lean=0.0, bob=0.0,
            load=0.0, jig=0.0, jt=0.0, lid=0.0, chest=0.0, spin=0.0):
        """air lifts the whole cart; sway and lean rock the canopy; load lifts
        the cargo; jig sets sacks wobbling."""
        for w in wheels:
            p.move(w, 0, go, air)
        roll(p, wheels, go + spin, R)
        p.move("body", x, go + y, z + air)
        p.rot("body", pitch, roll_, yaw)
        for i, b in enumerate(posts):
            p.rot(b, lean * 0.5, sway * 0.5)
        # the canopy rides on the post tops
        L = CZ - FZ
        p.move("canopy", L * math.sin(math.radians(sway * 0.5)), L * math.sin(math.radians(lean * 0.5)), 0)
        p.rot("canopy", lean * 0.5, sway * 0.5)
        p.move("peak", 0, 0, bob)
        p.move("goldtop", 0, 0, load * 0.6)
        for i, b in enumerate(sacks):
            p.move(b, 0, 0, load * (0.8 + 0.15 * i))
            p.rot(b, jig * math.sin(jt + i * 1.7) - lean, jig * math.cos(jt * 1.0 + i * 2.3) * 0.7)
        p.move("chest", 0, 0, max(chest, 0))
        p.rot("lid", -max(lid, 0))

    m.clip("idle", 1.0, lambda p, t: None, loop=True)

    STRIDE = 2 * math.pi * R

    @m.clip("walk", 1.75, loop=True, stride=round(STRIDE, 4))
    def _(p, t):
        gap = (WY[0] - WY[1]) / STRIDE
        kf = knock(t, 0.15, 0.16) + 0.6 * knock(t, 0.7, 0.14)
        kb = knock(t, 0.15 + gap, 0.16) + 0.6 * knock(t, 0.7 + gap, 0.14)
        kl = knock(t, 0.45, 0.16)
        lag = knock(t, 0.19, 0.18) + 0.6 * knock(t, 0.74, 0.16) + knock(t, 0.19 + gap, 0.18)
        act(p, z=0.01 * (kf + kb) + 0.003 * rattle(t, 16, 1), pitch=-1.8 * kf + 1.6 * kb, roll_=1.6 * kl + 0.8 * wave(t, 0, 2),
            sway=2.5 * wave(t, -0.1, 2) + 2 * knock(t, 0.5, 0.25), lean=1.5 + 2 * wave(t, 0.1, 2) - 2 * lag,
            bob=0.012 * lag - 0.006 * wave(t, 0, 4), load=0.012 * lag, jig=4, jt=t * 2 * math.pi * 3,
            lid=7 * lag, chest=0.008 * lag, spin=STRIDE * t)
        for i, w in enumerate(wheels):
            p.move(w, 0, 0, 0.01 * (kf if i < 2 else kb) + (0.01 * kl if w.endswith("L") else 0))

    # a little hop
    @m.clip("attack", 0.75, hit=0.43)
    def _(p, t):
        crouch = bump(t, 0.0, 0.14, 0.22)
        u = lin(t, 0.16, 0.43)
        air = hop(u, 0.13) + hop(lin(t, 0.43, 0.6), 0.025)
        land = bump(t, 0.42, 0.48, 0.62)
        k = shake(t, 0.43, 1.0, 2.5)
        fly_ = math.sin(math.pi * u)
        act(p, air=air, go=0.05 * seg(t, 0.16, 0.43) * (1 - seg(t, 0.6, 1.0)), z=-0.025 * crouch - 0.02 * land,
            pitch=track(t, (0, 0), (0.14, 3), (0.24, -8), (0.40, 6), (0.5, -2), (0.7, 0)),
            lean=track(t, (0, 0), (0.14, 3), (0.26, -7), (0.43, 5), (0.6, 0)) + 6 * k,
            bob=-0.03 * crouch - 0.03 * fly_ + 0.03 * land + 0.02 * k,
            load=0.04 * math.sin(math.pi * lin(t, 0.22, 0.5)) + 0.01 * abs(k), jig=10 * (fly_ + abs(k)), jt=t * 20,
            lid=25 * math.sin(math.pi * lin(t, 0.22, 0.48)) + 10 * abs(k), chest=0.03 * math.sin(math.pi * lin(t, 0.2, 0.47)))

    @m.clip("hit", 0.5)
    def _(p, t):
        a = snap(t, 0, 0.15) * (1 - seg(t, 0.2, 1))
        k = shake(t, 0.05, 1.0, 2.5)
        up = hop(lin(t, 0.0, 0.4), 1.0)
        act(p, y=-0.04 * a, x=0.02 * a, z=0.04 * up, pitch=-6 * a, roll_=6 * a + 3 * k, yaw=5 * a,
            sway=-8 * a + 8 * k, lean=8 * a + 6 * shake(t, 0.05, 1, 2, ph=0.25), bob=0.03 * k,
            load=0.05 * hop(lin(t, 0.05, 0.5), 1), jig=14 * a, jt=t * 18, lid=30 * hop(lin(t, 0.05, 0.45), 1) + 8 * abs(k),
            chest=0.04 * hop(lin(t, 0.05, 0.4), 1))

    # ------------------------------------------------------------ wreck
    hull = Hull(m, 80)
    W = Wreck(hull)
    core = hull.of("body")
    EDGE = V(WX, YC, 0.0)   # the cart tips over its right wheels
    TIP0, TIP1 = 0.10, 0.46

    def tipping(p, t):
        """Rock, tip onto the right side and roll on over once emptied."""
        j = snap(t, 0, 0.1) * (1 - seg(t, 0.1, 0.3))
        act(p, z=0.04 * j, roll_=-7 * j, sway=8 * j, jig=12 * j, jt=t * 30, lid=20 * j, load=0.03 * j)
        d = fall(t, TIP0, TIP1, 1.8)
        o = fall(t, TIP1 + 0.04, 0.72, 1.5)
        a = 80 * d + 85 * o - 6 * abs(bounce(t, 0.72, 0.9, 1))
        Rm = rotm(0, 0, 10 * d) @ rotm(0, a)
        h, c = m.at("body"), V(0, YC, FZ)
        i = p.i("body")
        p.R[i] = Rm @ p.R[i]
        c1 = EDGE + rotm(0, 80 * d) @ (c - EDGE) + V(-0.3 * d + 0.1 * o, 0, 0)
        p.T[i] = c1 + Rm @ (h + p.T[i] - c) - h
        if d > 0:
            lo = hull.low(p, core)
            p.T[i][2] -= lo if lo < 0 else lo * seg(t, 0.3, TIP1)

    lie = lambda yaw, tilt=0: rotm(0, 0, yaw) @ rotm(tilt)
    flatR, flatL = rotm(0, -90), rotm(0, 90)

    def along(b, yaw, tilt=0.0):
        """Rotation laying a post flat, pointing along yaw."""
        return rotm(0, 0, yaw) @ rotm(tilt) @ between(m.tip(b) - m.at(b), (0, 1, 0))

    PLAN = [
        # bone, leaves, lands, (x, y), rotation, height, how
        ("wheel0.R", 0.22, 0.50, (0.2, 0.74), lie(20) @ flatR, 0.0, dict(arc=0.10)),
        ("wheel1.R", 0.24, 0.52, (0.15, -0.72), lie(-30) @ rotm(0, -82), 0.0, dict(arc=0.08)),
        ("wheel1.L", 0.34, 0.68, (-0.52, -0.42), lie(40) @ rotm(0, 78), 0.0, dict(arc=0.2, spin=((1, 0, 0), 360))),
        ("wall.R", 0.36, 0.52, (0.66, -0.08), lie(10) @ rotm(0, -90), 0.0, dict(drop=True)),
        ("wall.L", 0.40, 0.68, (-0.48, 0.08), lie(-15) @ rotm(0, 90), 0.0, dict(arc=0.2)),
        ("wallF", 0.34, 0.60, (-0.32, 0.58), lie(-20) @ rotm(-90), 0.0, dict(arc=0.15)),
        ("wallB", 0.36, 0.62, (-0.3, -0.72), lie(15) @ rotm(90), 0.0, dict(arc=0.15)),
        ("post0", 0.32, 0.58, (1.1, 0.5), along("post0", -60), 0.0, dict(arc=0.12)),
        ("post1", 0.38, 0.70, (-0.7, 0.4), along("post1", 30), 0.0, dict(arc=0.2)),
        ("post2", 0.32, 0.60, (0.6, -0.85), along("post2", -100), 0.0, dict(arc=0.12)),
        ("post3", 0.40, 0.72, (-0.78, -0.15), along("post3", 5), 0.0, dict(arc=0.2)),
        ("sack0", 0.33, 0.63, (1.18, 0.18), lie(-70) @ rotm(80), -0.01, dict(arc=0.18)),
        ("sack1", 0.37, 0.70, (0.86, 0.36), lie(30) @ rotm(10, 12), -0.01, dict(arc=0.26)),
        ("sack2", 0.34, 0.65, (1.24, -0.14), lie(-110) @ rotm(82), -0.01, dict(arc=0.16)),
        ("sack3", 0.38, 0.72, (0.66, -0.52), lie(200) @ rotm(78), -0.01, dict(arc=0.24)),
        ("chest", 0.28, 0.58, (0.68, 0.7), lie(-30), 0.0, dict(arc=0.2, spin=((0, 1, 0), 360))),
    ]
    for i, (x, y) in enumerate(((1.36, 0.02), (1.05, 0.72), (1.32, 0.38), (0.55, -0.75))):
        PLAN.append((f"spill{i}", 0.34 + 0.03 * i, 0.66 + 0.03 * i, (x, y), lie(70 * i), 0.0, dict(arc=0.3, spin=((1, 0, 0), 720), wob=0, bounce_=0.04)))
    PLAN = [(b, t0, t1, W.lay(b, x, y, Rm, z), Rm, o) for b, t0, t1, (x, y), Rm, z, o in PLAN]
    goldR = rotm(0, 0, 30)
    goldP = V(0.95, -0.06, 0.01)

    # the canopy comes down in a crumpled heap
    CC, CY = V(1.08, -0.64, 0), rotm(0, 0, 30)
    cend = [("peak", CC + V(0.04, 0.02, 0.12), CY @ rotm(8, 18))]
    for i, (sx, sy) in enumerate(CORN):
        o = CY @ V(sx * (0.26 + 0.05 * (i % 3 == 0)), sy * (0.24 + 0.05 * (i % 2)), 0)
        cend.append((corners[i], CC + o + V(0, 0, 0.058 + 0.02 * (i == 1)), CY))

    @m.clip("death", 1.5, land=0.46)
    def _(p, t):
        tipping(p, t)
        G = p.grot("body")
        for w in wheels:
            p.place(w, p.where("body", m.at(w)), G)
        # one wheel stays on its axle and spins down
        p.rot("wheel0.L", 400 * snap(t, 0.2, 1.0, 2))
        W.fly(p, "gold", t, 0.34, 0.60, goldP, goldR, arc=0.12, bounce_=0.0, wob=0, floor=-0.1)
        s = seg(t, 0.52, 0.72)
        p.move("goldtop", 0.03 * s, 0, -0.06 * s)
        p.move("goldbed", 0, 0, 0.18 * seg(t, 0.4, 0.58))
        for b, t0, t1, pos, Rm, o in PLAN:
            W.fly(p, b, t, t0, t1, pos, Rm, **o)
        p.rot("lid", -105 * seg(t, 0.5, 0.62) + 15 * abs(bounce(t, 0.62, 0.85, 1)))
        for i, (b, pos, Rm) in enumerate(cend):
            t0 = 0.34 + 0.015 * i
            u = lin(t, t0, t0 + 0.36)
            if u > 0:
                e = u * u * (3 - 2 * u)
                q0 = p.where(b)
                q = lerp(q0, pos, e)
                q[2] = max(lerp(q0[2], pos[2], u ** 1.6) + hop(u, 0.1), 0.05 + (0.1 * (1 - e) if i else 0))
                p.place(b, q, slerp(p.grot(b), Rm, e))
                if i:
                    sx, sy = CORN[i - 1]
                    p.move(f"hem{i - 1}", sx * 0.1 * e, sy * 0.1 * e, 0.19 * e)
    return m
