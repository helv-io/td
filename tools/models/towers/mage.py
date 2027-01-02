"""The mage towers: a horned altar, a wizard's hut, a gilded spire, and the
Frost and Storm Spires. Each holds a floating crystal or orb that turns to
its target, spins up, swells with power and looses it in its own way."""
from kit import *
from kit.scenery import wall_tiles, parapet_paint
from kit.tw_mage import *

O = (0, 0)
I3 = np.eye(3)


def shop(T, pal=ARCANE, stone_pal=SAND, metal=GILT, seed=1, glow=0.55, tone=0.42):
    K = Shop(T, seed)
    K.kind("stone", stone_painter(stone_pal, edge=0.026, cracks=0.25), ao=0.7)
    K.kind("gold", gilt_painter(metal), gloss=0.55, metal=0.4, ao=0.6, texel=1.0)
    K.kind("gem", crystal_painter(pal, tone), post=False, gloss=0.5, glow=glow, ao=0.3, texel=1.4)
    K.kind("chip", crystal_painter(pal, tone + 0.05, inner=0.6), post=False, gloss=0.5, glow=glow, ao=0.3, texel=0.9)
    K.kind("light", glowpaint(pal, 0.66, 30, 0.15), post=False, gloss=0.0, glow=0.95, ao=0.0, texel=0.5)
    K.pal = pal
    return K


def wall(C, R, pal=SAND, c=O, **kw):
    kw.setdefault("gap", 0.009); kw.setdefault("bev", 0.026); kw.setdefault("cracks", 0.2)
    return lambda t: masonry(C, round_s(t, c, R), t.z, t.p, pal, **kw)


def fill(K, prof, seg=12, color=None):
    """Dark backing seen through the joints between blocks."""
    cc = color or SAND["mortar"]
    K.surf(revolve(prof, seg), lambda t: col(cc, len(t.x)), texel=0.2, tag="fill")


def lid(K, r, z, color=None, seg=10):
    """Closes the top of a shell, seen only while the tower assembles."""
    with K.hold((0, 0, z - 0.2), True):
        fill(K, [(r, z), (0.0, z)], seg, color)


def heart(K, H, r, h, top=0.30, bot=0.24, foot=0.9, k=6, tone=0.0, mid=None):
    B = K("gem", "spin")
    B.add(cutgem(r, h, k, top, bot, foot, 30, 0.08, mid, B.rng, 0.3), H.M, H.c, h=(r, r, h), k=(tone, 2))
    H.r, H.len = r, h


def mote(K, name, size, path, k=5, fat=0.3, tone=0.06, kind="chip", M=None, parent="aim"):
    """A floating shard that follows an idle path."""
    c = V(path(0.0)[0])
    m = Mote(K.T, name, c, path, parent)
    B = K(kind, name)
    B.add(crystal(size * fat, size, k, 0.38, 0.34, B.rng, irr=0.4, foot=0.85), M, c, h=(size * fat, size * fat, size), k=(tone, 0))
    m.size = size
    return m


def pool(K, r, z, seg=12, c=(0, 0), bone="root", dome=0.02):
    """A disc of swirling light."""
    pal = K.pal

    def f(t):
        x, y = t.x - c[0], t.y - c[1]
        rr = np.hypot(x, y) / r
        a = np.arctan2(y, x)
        return ramp3(pal, 0.8 - 0.5 * rr + 0.12 * np.sin(a * 5 + rr * 9))
    K.surf(revolve([(r, z), (r * 0.5, z + dome * 0.7), (0.0, z + dome)], seg, c=(c[0], c[1], 0)), f, post=False, glow=0.85, ao=0, gloss=0, tag="pool", bone=bone, texel=0.6)


def hinge(T, name, at, a, parent="root"):
    """A bone that swings outward about the tangent at angle a."""
    T.bone(name, parent, at)
    return name, np.cross(UP, outward(a))


def finish(T, K, S, **kw):
    S.done()
    lead_glow(T)
    K.emit()
    kw.setdefault("idle", 4.0)
    return T.done(style="magic", **kw)


# ================================================================ 0: the horned altar
def horn_painter(t, L):
    u, v = L.a, L.b
    a = u * TAU
    P = np.column_stack([np.cos(a) * 0.12 + L.r * 9, np.sin(a) * 0.12, v * 0.8])
    c = tint(SAND, L.r, hsh(L.r * 50, 2.0), 0.6)
    streak_ = noise(P * [1, 1, 0.25], 30, 6) - 0.5
    c = c * (1.0 + 0.12 * grain(t.p, 1.3, 3) + 0.2 * (v - 0.5) + 0.12 * streak_)[:, None]
    # one carved joint and a few cracks
    d = (v - 0.47 - (L.r - 0.5) * 0.06 + (noise(P, 9, 1) - 0.5) * 0.05) * 0.8
    c = over(c, SAND["mortar"], (1 - sstep(0.004, 0.011, np.abs(d))) * 0.85)
    c = over(c, SAND["light"], sstep(0.01, 0.015, d) * (1 - sstep(0.015, 0.04, d)) * 0.5)
    c = over(c, SAND["dark"], sstep(-0.01, -0.015, d) * (1 - sstep(-0.015, -0.045, d)) * 0.4)
    c = over(c, SAND["dark"], sstep(0.73, 0.8, noise(t.p, 26, 9)) * 0.4)
    off, dd, gap, cid = voro(P * [1, 1, 0.7], 7, 4)
    c = c * (1 + (cid - 0.5) * 0.1)[:, None]
    c = over(c, SAND["dark"], (1 - sstep(0.0, 0.06, gap)) * (cid > 0.6) * 0.5)
    return over(c, SAND["light"], sstep(0.75, 1.0, v) * 0.35)


def altar():
    T = Spire("mage-0")
    K = shop(T, seed=3)
    st, gd = K("stone"), K("gold")
    K.kind("horn", horn_painter, ao=0.7, texel=1.2)
    K.post += [grime(0.25, 0.18), glow_spots([((0, 0, 0.85), 0.6)], "#a060ff", 0.3)]

    # ---- footing: a ring of big blocks around a channel of blue glaze
    ringcourse(st, 0.6, 0.0, 0.17, 14, depth=0.15, bev=0.04, a0=7, jit=0.012, lean=0.015, gap=0.016, back=0.06, hv=0.14, cut=0.03, side=0.5)
    K.surf(revolve([(0.49, 0.125), (0.33, 0.125)], 16), lambda t: mosaic(t.p, AZURE, 12, 0.64, 1), gloss=0.4, tag="glaze")
    fill(K, [(0.57, 0.0), (0.57, 0.12), (0.0, 0.12)], 14)

    # ---- the drum
    DR, DZ = 0.365, 0.58
    C = Courses(TAU * DR, 0.14, 0.23, seed=5, z0=0.11, jitter=0.4)
    K.surf(revolve([(DR + 0.03, 0.11), (DR + 0.005, 0.2), (DR - 0.005, DZ - 0.12)], 16), wall(C, DR),
           K.post + [shade_under(DZ - 0.12, 0.12, 0.3)], tag="drum")
    horns = [50, 130, 230, 310]
    wall_tiles(st, C, O, DR, 0.22, DZ - 0.12, d=0.03, chance=0.6, skip=lambda a, z, w, h: any(abs(adiff(a, q)) < 28 for q in horns) or abs(adiff(a, 0)) < 20 or abs(adiff(a, 180)) < 20,
               rad=lambda z: DR, cut=0.025)
    plain(gd, hoopm(DR + 0.04, 0.175, 0.035, 0.05, 16), tone=-0.05)
    # a rune stone front and back
    for a in (0, 180):
        M, o = on_wall(a, DR + 0.005, 0.33)
        with K.hold(o):
            st.add(plate(ngon(6, 0.1, 90), 0.05, 0.015, z0=-0.02), M, o, k=(0.06, 1))
            K("light").add(rune_mesh(2 if a == 0 else 5, 0.055, 0.2, 0.012), M, o + M[:, 2] * 0.03, k=(-0.1, 0))
    CR = 0.405
    fill(K, [(DR - 0.02, DZ - 0.13), (CR - 0.03, DZ - 0.13), (CR - 0.03, DZ - 0.03), (0.29, DZ - 0.03)], 14)
    ringcourse(st, CR, DZ - 0.135, 0.145, 12, depth=0.13, bev=0.034, a0=3, jit=0.008, gap=0.014, back=0.05, hv=0.1, tone=0.05, cut=0.025, side=0.6)
    with K.hold((0, 0, DZ - 0.03), True):
        K.surf(revolve([(0.30, DZ - 0.025), (0.16, DZ - 0.025)], 14), lambda t: mosaic(t.p, AZURE, 14, 0.66, 2), gloss=0.4, tag="glaze")
    lid(K, DR, DZ - 0.13)

    # ---- the setting: a gilt collar with claws around a pool of light
    SZ = DZ - 0.03
    with K.hold((0, 0, SZ), True):
        plain(gd, revolve([(0.21, SZ), (0.22, SZ + 0.055), (0.205, SZ + 0.08), (0.175, SZ + 0.08), (0.165, SZ + 0.03)], 12, hard=35))
        pool(K, 0.17, SZ + 0.04)
        for i in range(4):
            M, o = on_wall(i * 90, 0.215, SZ + 0.055)
            plain(gd, boss(0.06, 0.10, 0.07, 0.05, z0=-0.015, sh=0.75, wall=0.02), M, o, tone=0.08)
        for a, hh in ((45, 0.24), (135, 0.2), (225, 0.23), (315, 0.19)):
            grow(K("chip"), polar(a, 0.17, SZ + 0.04), lean_axis(a, 28), 0.055, hh, k=5, top=0.38, irr=0.6, foot=0.8, tone=-0.04)

    # ---- four horns, each free to flex
    sec = ngon(8, 1.0, 22.5)
    hb = []
    for i, a in enumerate(horns):
        d = outward(a); side = np.cross(d, UP)
        P = lambda r, z: d * r + UP * z
        name, ax = hinge(T, f"horn{i}", P(0.36, 0.38), a)
        T.ride(name, P(0.4, 0.4))
        hb.append((name, ax))
        tall = 1.0 if i in (1, 2) else 0.93
        Z = lambda z: 0.34 + (z - 0.34) * tall
        sp = Spine([P(0.28, 0.33), P(0.42, 0.37), P(0.515, Z(0.50)), P(0.555, Z(0.68)), P(0.55, Z(0.87)), P(0.51, Z(1.04)), P(0.445, Z(1.17)), P(0.375, Z(1.25))],
                   [0.14, 0.145, 0.14, 0.128, 0.11, 0.088, 0.058, 0.012], 12, side=side)
        K("horn", name).add(sp.mesh(sec, flat=(0.92, 1.08), smooth=0.75))
        g = K("gold", name)
        trim(g, sp.collar(0.66, 0.075, 0.018, sec=sec, flat=(0.92, 1.08)), tone=0.05)
        trim(g, sp.collar(0.27, 0.10, 0.024, sec=sec, flat=(0.92, 1.08)))
        st.add(fin([(0.31, 0.11), (0.46, 0.11), (0.51, 0.30), (0.47, 0.40), (0.31, 0.40)], 0.2, 0.02), side_frame(a), k=(-0.05, 0))

    # ---- the heart and its three motes
    H = Heart(T, (0, 0, 1.14), lean=22, bob=0.045, glow=1.3)
    heart(K, H, 0.165, 0.96, top=0.30, bot=0.25, foot=0.9)
    T.fx("glow", (0, 0, SZ + 0.12), 0.4)
    ms = []
    for i in range(3):
        a0 = 100 + i * 120
        path = orbit(H.c, 0.30, a0, 1, z=(0.12, -0.02, 0.05)[i], bob=0.04, ph=i / 3, tilt=10, spin=1)
        ms.append(mote(K, f"mote{i}", (0.22, 0.19, 0.2)[i], path))
        conjure(T, f"mote{i}", 0.08, 0.2, out=outward(a0), burst=0.4)

    # ---- the shot: a raw pulse. Dip, surge up spinning, horns clench, then
    # the crystal lunges and everything is flung outward.
    S = Spell(T, 1.25, 0.5)

    @S.on
    def shoot(p, t):
        dip = bump(t, 0, S.w(0.18), S.w(0.4))
        ch = S.wind(t, 0.15, 0.95)
        tr = S.tremble(t, 0.5)
        lo = S.kick(t, 0.13, 0.24, 0.85)
        fl = S.flash(t, 0.4)
        wb = S.wob(t, 2.5, 0.1)
        z = -0.07 * dip + 0.24 * ch + 0.06 * lo
        y = -0.06 * ch + 0.16 * lo
        H.pose(p, 0.012 * shake(t) * tr, y, z, -16 * ch + 34 * lo + 8 * wb, 3 * shake(t, 17, 1) * tr, S.whirl(t, 1),
               1 - 0.08 * dip + 0.2 * ch + 0.04 * shake(t, 9) * tr + 0.18 * fl - 0.06 * S.loose(t, 0.2, 0.3, 0.9))
        for i, (n, ax) in enumerate(hb):
            lag = 0.03 * (i % 2)
            p.turn(n, ax, 4 * dip - 9 * S.wind(t, 0.1 + lag * 3, 0.9) + 1.5 * shake(t, 13, i) * tr
                   + 15 * S.kick(t, 0.1 + lag, 0.2 + lag, 0.8 + lag, 2.5) + 4 * S.wob(t, 3, 0.1 + lag))
        c = H.c + V(0, y, z)
        # motes spiral in, are flung out, and drift home
        for i, m in enumerate(ms):
            g = S.wind(t, 0.05 + 0.08 * i, 0.95, 1.5, 0.16)
            b = S.loose(t, 0.22, 0.28, 1.0, 2)
            rel = m.p0 - H.c
            spin_ = rotm(0, 0, S.whirl(t, 1))
            q = spin_ @ (rel * [1 - 0.42 * g + 0.75 * b, 1 - 0.42 * g + 0.75 * b, 1]) + UP * (0.22 * b + 0.05 * g)
            out = norm(q * [1, 1, 0])
            M = axis_angle(np.cross(UP, out), -20 * g + 45 * b) @ spin_
            m.set(p, c + q, M, 1 - 0.25 * g + 0.4 * fl)
    return finish(T, K, S, cuts=[0.22, 0.9], seed=3)


# ================================================================ 1: the wizard's hut
HAT = ("#0f2a5e", "#173f86", "#2158ac", "#3474c6", "#5594d8", "#86bcea")


def doorway(K, a, r, z, w, h, thick=0.1, d=0.08, glow=0.7, n=3, k=0.8, back_=0.14):
    """A pointed doorway filled with light, standing proud of a round wall."""
    M, o = on_wall(a, r, z)
    path = gothic(w, h, n, k)
    st = K("stone")
    outer = grow_path(path, thick * 0.85)
    st.add(surround(path, outer, -back_, 0.01), M, o, k=(-0.15, 0))
    sp = path[1, 1]
    L = [(-w / 2, 0), (-w / 2, sp * 0.52)] + [tuple(q) for q in path[1:-1]] + [(w / 2, sp * 0.52), (w / 2, 0)]
    archstones(st, L, M, o, thick, d, 0.0, 0.02, gap=0.01, jit=0.12, deep=0.03, key="skip")
    pal = K.pal
    pp = portal_paint(pal, w, h, 0.36, 1)
    K.surf(flatpoly(grow_path(path, 0.012), 0.006).xf(M, o), local_paint(M, o, lambda x, y, zz, t: pp(x, y)), post=False, glow=0.8, ao=0, gloss=0, texel=1.6, tag="door")
    K.surf(reveal(path[::-1], 0.0, d * 0.75).xf(M, o), local_paint(M, o, lambda x, y, zz, t: ramp3(pal, 0.45 - zz * 5)), post=False, glow=0.6, ao=0, gloss=0, texel=0.5, tag="door")
    K.fx("glow", o + M @ V(0, h * 0.45, 0.1), glow)
    return M, o, path


def drape(K, a, prof, w, pal=HAT, folds=2.5, nu=6, nv=9, flare=0.25, seed=0, hem=0.04):
    """Cloth laid over a stepped profile [(r, z), ...] at angle a."""
    d = outward(a); X = np.cross(UP, d)
    P = spline([(r, z, 0) for r, z in prof], nv)[:, :2]
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    tg = norm(np.gradient(P, axis=0)); nn = np.stack([-tg[:, 1], tg[:, 0]], 1)
    if nn[:, 0].sum() < 0:
        nn = -nn
    ph = seed * 1.7 + 0.4
    R, U = [], []
    for i, (r, z) in enumerate(P):
        v = L[i] / L[-1]
        row, urow = [], []
        for j in range(nu + 1):
            u = j / nu * 2 - 1
            ww = w * (1 + flare * v)
            f = math.sin(u * math.pi * folds + ph) * (0.004 + 0.02 * v)
            drop = hem * v ** 3 * (0.5 + 0.5 * math.sin(u * 5 + ph))
            q = np.array([r, z]) + nn[i] * (f + 0.014)
            row.append(d * q[0] + X * u * ww / 2 + UP * max(q[1] - drop, 0.004))
            urow.append((u, v))
        R.append(row); U.append(urow)
    m = loft(R, False, True, U=U)
    if (m.n @ (d + UP)).mean() < 0:
        m = loft(R, False, True, U=U, flip=True)
    tot = L[-1]

    def paint(t):
        u, v = t.u, t.v
        f = np.sin(u * math.pi * folds + ph)
        val = 0.52 + 0.2 * f * (0.4 + 0.6 * v) + 0.1 * t.n[:, 2] - 0.12 * v + (n2(u * 6, v * 4, 1, seed) - 0.5) * 0.15
        c = ramp3(pal, val)
        e = (1 - np.abs(u)) * w / 2
        eb = (1 - v) * tot
        g = np.maximum(sstep(0.008, 0.014, e) * (1 - sstep(0.03, 0.036, e)), sstep(0.015, 0.022, eb) * (1 - sstep(0.045, 0.052, eb)))
        lz = np.abs(u * w / 2) / 0.055 + np.abs((v - 0.6) * tot) / 0.075
        g = np.maximum(g, 1 - sstep(0.9, 1.05, lz))
        c = over(c, ramp3(GILT, 0.62 + 0.2 * f), g)
        return over(c, ramp3(pal, val * 0.8), (1 - sstep(0.4, 0.5, lz)))
    K.surf(m, paint, post=False, gloss=0.05, texel=1.3, ao=0.6, tag="drape")


def hut():
    T = Spire("mage-1")
    K = shop(T, seed=5)
    st, gd = K("stone"), K("gold")
    rng = K.rng
    FZ, WZ = 0.26, 0.98          # floor and top of the wall
    WR0, WR1 = 0.465, 0.39

    def rad(z):
        u = min(max((z - FZ) / (WZ - FZ), 0), 1)
        return WR0 + (WR1 - WR0) * u ** 1.3 + 0.035 * math.sin(u * math.pi)
    K.post += [grime(0.3, 0.18), glow_spots([(polar(0, 0.55, FZ + 0.22), 0.5)], "#b060ff", 0.4)]

    # ---- stepped footing
    ringcourse(st, 0.62, 0.0, 0.14, 14, depth=0.15, bev=0.036, a0=5, jit=0.012, lean=0.012, gap=0.016, hv=0.1, cut=0.03, side=0.4)
    ringcourse(st, 0.55, 0.125, 0.14, 12, depth=0.14, bev=0.034, a0=17, jit=0.01, gap=0.016, hv=0.05, cut=0.025, side=0.4, tone=0.03)
    fill(K, [(0.59, 0.0), (0.59, 0.115), (0.525, 0.115), (0.525, 0.24), (0.0, 0.24)])

    # ---- doorway
    dw, dh, dr = 0.28, 0.48, 0.475
    with K.hold((0, dr, FZ + 0.25)):
        M, o, path = doorway(K, 0, dr, FZ, dw, dh)
        apex = path[len(path) // 2, 1]
        # keystone filling the gap at the apex
        i = len(path) // 2
        q = grow_path(path, 0.125)
        ks = [path[i - 1], path[i], path[i + 1], q[i + 1], q[i] + [0, 0.03], q[i - 1]]
        gd.add(plate(ks, 0.13, 0.018, z0=-0.03), M, o, k=(0.1, 2))
        plain(gd, boss(0.035, 0.06, 0.05, 0.03), M, o + M @ V(0, apex + 0.065, 0.1), tone=0.2)
        K.surf(tbox(dw + 0.05, 0.13, dw + 0.03, 0.12, 0.05, 0.014, hide=("-z", "-y")).xf(None, (0, dr + 0.05, FZ - 0.012)),
               lambda t: ramp3(ARCANE, 0.36 + 0.18 * t.n[:, 2] + (noise(t.p, 30, 1) - 0.5) * 0.2 - 0.3 * (np.abs(((t.x + 0.055) % 0.11) - 0.055) > 0.048)),
               post=False, glow=0.45, ao=0.3, tag="step")
        K.fx("door", (0, dr + 0.06, FZ + 0.1))

    # ---- wall
    C = Courses(TAU * 0.45, 0.135, 0.22, seed=8, z0=FZ - 0.01, jitter=0.45)
    wm = revolve([(rad(z), z) for z in np.linspace(FZ - 0.04, WZ + 0.1, 7)], 20)
    wm = recess(wm, M, o, dw + 0.06, dh, 0.03, 0.1)
    K.surf(wm, wall(C, 0.45, bev=0.028), K.post + [shade_under(WZ, 0.3, 0.35)], tag="wall")
    with K.hold((0, 0, 0.6), True):
        fill(K, [(WR1, WZ + 0.1), (0.0, WZ + 0.1)], 10)

    # ---- drapes over the steps, held by gilt clasps
    for i, a in enumerate((-40, 40, 180)):
        drape(K, a, [(0.455, FZ + 0.06), (0.505, FZ + 0.025), (0.56, FZ - 0.01), (0.575, 0.175), (0.62, 0.155), (0.648, 0.11), (0.658, 0.03)], 0.21, seed=i, flare=0.25, nv=8)
        for s in (-1, 1):
            aa = a + s * 14.5
            gd.add(tbox(0.065, 0.14, 0.055, 0.12, 0.11, 0.018, hide=("-z", "-y")), wall_frame(aa), polar(aa, 0.52, FZ - 0.06), k=(0.05, 0))

    # ---- windows
    wins = [(-100, 0.64), (105, 0.66), (180, 0.64)]
    for i, (a, z) in enumerate(wins):
        M2, o2 = on_wall(a, rad(z) - 0.012, z, 6)
        with K.hold(o2):
            ww, wh = 0.14, 0.2
            out = ccw(gothic(ww, wh, 2, 0.72) - [0, wh / 2])
            trim(gd, bend(mould(offset(out, 0.022), bead(0.058, 0.05, 0.5, 0.06), closed=True), 0.45), M2, o2)
            gd.add(cbox((ww / 2 + 0.065, 0.024, 0.04), 0.012, ("-z",), edges=False), M2, o2 + M2 @ V(0, -wh / 2 - 0.05, 0.02), k=(0.05, 0))
            setgem(K("chip"), offset(out, 0.008), M2, o2, 0.035, table=0.0, z0=0.012, tone=0.05, shift=(0, 0.01))

    def busy(a, z, w, h):
        if abs(adiff(a, 0)) < 42 and z < FZ + dh + 0.15:
            return True
        return any(abs(adiff(a, q)) < 26 and abs(z - qz) < 0.22 for q, qz in wins)
    wall_tiles(st, C, O, 0.45, FZ, WZ - 0.12, d=0.024, chance=0.3, skip=busy, rad=rad, cut=0.03)

    # ---- the hat, which bobs with every spell
    HZ, BR = WZ - 0.08, 0.68
    T.bone("hat", "root", (0, 0, HZ + 0.1))
    T.ride("hat", (0, 0, HZ + 0.2), True)
    prof = np.array([(BR, -0.03), (0.61, 0.025), (0.53, 0.08), (0.455, 0.13), (0.405, 0.175), (0.37, 0.24), (0.33, 0.32), (0.28, 0.395), (0.225, 0.455), (0.17, 0.49)])
    prof = spline(np.column_stack([prof, np.zeros(len(prof))]), 40)[:, :2]
    SB = 0.40

    def hat(a, s, lift=0.0):
        """Point on the hat at angle a (radians) and s from brim to top."""
        f = min(max(s, 0), 1) * 39
        i = min(int(f), 38)
        r, z = lerp(prof[i], prof[i + 1], f - i)
        tg = norm(prof[i + 1] - prof[i]); nr, nz = tg[1], -tg[0]
        b = max(0.0, 1 - s / SB) ** 1.4
        wv = math.sin(3 * a + 0.9) * 0.75 + math.sin(2 * a + 2.2) * 0.45
        z = z + 0.10 * wv * b
        r = r * (1 + 0.05 * math.sin(3 * a + 2.3) * b)
        # the crown slumps to one side over a soft crease
        c = max(0.0, (s - SB) / (1 - SB))
        g = math.exp(-(adiff(math.degrees(a), -120) / 65) ** 2)
        r = r + 0.07 * g * math.exp(-((c - 0.66) / 0.2) ** 2) - 0.035 * g * math.exp(-((c - 0.40) / 0.1) ** 2)
        r = r + 0.012 * math.sin(4 * a + c * 5) * math.sin(c * math.pi)
        off = V(-0.06, -0.03, 0) * math.sin(c * math.pi) ** 1.2
        r, z = r + nr * lift, z + nz * lift
        return V(r * math.sin(a), r * math.cos(a), HZ + z) + off

    def hatn(a, s):
        e = 0.01
        return norm(np.cross(hat(a, min(s + e, 1)) - hat(a, max(s - e, 0)), hat(a + e, s) - hat(a - e, s)))

    NS = 24
    rows = [0, 0.1, 0.2, 0.3, 0.40, 0.48, 0.57, 0.65, 0.73, 0.82, 0.91, 1.0]
    angs = [TAU * j / NS for j in range(NS)]
    top = hat(0, 1.0)[2]
    with K.onto("hat"):
        hg = K("gold")
        R = [[hat(-a, s) for a in angs] for s in rows]
        U = [[(j / NS, s) for j in range(NS + 1)] for s in rows]

        def hatpaint(t):
            s = t.v
            c1 = scales(t.u, np.clip(s / SB, 0, 0.999), 3, 20, 16, HAT, 3, 0.52, 0.62, 0.3, 0.45)
            c2 = scales(t.u, np.clip((s - SB) / (1 - SB), 0, 0.999), 5, 15, 8, HAT, 7, 0.5, 0.36, 0.42, 0.45)
            c = np.where((s < SB)[:, None], c1, c2)
            c = c * (1 + 0.1 * grain(t.p, 1.0, 3) + 0.1 * (s - 0.5))[:, None]
            return c * (1 - 0.3 * np.exp(-((s - SB - 0.03) / 0.05) ** 2))[:, None]
        K.surf(loft(R, True, True, U=U), hatpaint, post=False, gloss=0.25, ao=0.7, texel=1.15, tag="hat")
        R2 = [[hat(-a, SB) * [0.93, 0.93, 1] - UP * 0.08 for a in angs], [hat(-a, 0.2) - UP * 0.055 for a in angs],
              [hat(-a, 0.0) * [0.985, 0.985, 1] - UP * 0.05 for a in angs], [hat(-a, 0.0) for a in angs]]
        K.surf(loft(R2, True, False), lambda t: ramp3(HAT, 0.12 + 0.22 * (1 - np.abs(t.n[:, 2])) + (noise(t.p, 20, 2) - 0.5) * 0.1), post=False, texel=0.35, ao=0.5, tag="under")
        P = [hat(a, 0.04) for a in angs]; N = [hatn(a, 0.04) for a in angs]
        trim(hg, strip(P, N, bead(0.055, 0.02, 0.5, 0.015), closed=True))
        for i in range(8):
            a = TAU * (i + 0.5) / 8
            plain(hg, boss(0.05, 0.065, 0.05, 0.04, z0=0.0, wall=0.012), facing(hatn(a, 0.05), -outward(math.degrees(a))), hat(a, 0.05), tone=0.12)
        P = [hat(a, 0.455) for a in angs]; N = [hatn(a, 0.455) for a in angs]
        trim(hg, strip(P, N, bead(0.08, 0.024, 0.7, 0.02), closed=True))
        ba = math.radians(-30)
        BM, bo = facing(hatn(ba, 0.465)), hat(ba, 0.465, 0.012)
        trim(hg, mould(ccw(rect(0.19, 0.14, 0.03)), bead(0.05, 0.045, 0.6, 0.03), closed=True), BM, bo, tone=0.1)
        hg.add(cbox((0.014, 0.065, 0.018), 0.0, ("-z",)), BM, bo + BM @ V(0.01, 0, 0.018), k=(0.0, 0))
        K.kind("drop", crystal_painter(("#12306e", "#1c4a9a", "#2e6cc0", "#4c90d8", "#80b8ec", "#c0e0fa"), 0.58, inner=0.4), post=False, gloss=0.5, glow=0.3, ao=0.3, texel=0.6)
        for i in range(10):
            a = TAU * (i + 0.5 + rng.uniform(-0.25, 0.25)) / 10
            if abs(adiff(math.degrees(a), 0)) < 20:
                continue
            p = hat(a, 0.05 + rng.uniform(0, 0.04)) - UP * 0.035
            grow(K("drop"), p, norm(-UP + p * [0.25, 0.25, 0]), rng.uniform(0.03, 0.042), rng.uniform(0.14, 0.24), k=4, top=0.7, foot=1.0)
        # collar
        plain(hg, revolve([(0.195, top - 0.06), (0.205, top + 0.0), (0.19, top + 0.035), (0.15, top + 0.035), (0.14, top - 0.01)], 12, hard=35))
        pool(K, 0.145, top + 0.0, bone="hat")
        for i in range(4):
            M3, o3 = on_wall(i * 90 + 45, 0.20, top - 0.01)
            plain(hg, boss(0.045, 0.075, 0.065, 0.04, z0=-0.01, wall=0.015), M3, o3, tone=0.1)
        for a, hh, tl in ((20, 0.15, 30), (90, 0.2, 28), (160, 0.17, 30), (230, 0.2, 28), (300, 0.16, 30)):
            grow(K("chip"), polar(a, 0.11, top - 0.01), lean_axis(a, tl), 0.048, hh, k=5, top=0.38, irr=0.6, foot=0.8, tone=-0.05)

    # ---- heart, rune circle and apprentice
    H = Heart(T, (0, 0, top + 0.33), lean=20, bob=0.04, glow=1.15)
    heart(K, H, 0.125, 0.58, top=0.32, bot=0.26)

    # a circle of runes, tipped toward the target
    K.kind("rune", glowpaint(ARCANE, 0.66, 30, 0.12), post=False, gloss=0.0, glow=0.9, ao=0.0, texel=0.6)
    RC = H.c + V(0, 0, 0.0)
    RM = rotm(20, 0, 0)
    RR = 0.30
    T.bone("circle", "aim", RC)
    T.bone("circlew", "circle", RC)
    plain(K("gold", "circlew"), halo_ring(RC, RR, 0.018, 18, RM), tone=0.15)
    for i, gi in enumerate((2, 5, 7, 0, 4)):
        d = outward(i * 72)
        F = facing(d * 0.6 + UP * 0.8, -d)
        K("rune", "circlew").add(glyph(gi, 0.075, 0.24, 0.02), RM @ F, RC + RM @ (d * RR), k=(0.05, 0))
    rax = RM @ UP
    idle(T, lambda p, t: (p.set("circlew", revolve_(rax, t, -1)), p.move("circlew", z=0.03 * wave(t, -0.15))))
    conjure(T, "circle", 0.08, 0.2, 180)

    pal = Palette(K)
    wat = polar(-62, 0.66, HZ + 0.30)
    W = Wizard(K, pal, "wiz", wat, h=0.5, look="novice", yaw=-18).live(hover=0.035)
    hover(K, W.body, wat, 0.15)

    T.fx("glow", W.tip, 0.3, W.staff)

    # ---- the shot: the apprentice winds up a spell. He stirs the air with
    # his staff; the hat ducks, the crystal corkscrews skyward through a
    # wobbling circle of runes. On release the circle is bowled after the
    # bolt and the caster is knocked back, then hops for joy.
    S = Spell(T, 1.25, 0.5)

    @S.on
    def shoot(p, t):
        crouch = bump(t, 0, S.w(0.2), S.w(0.45))
        ch = S.wind(t, 0.1, 0.9, out=0.14)
        lo = S.kick(t, 0.14, 0.28, 0.9, 1.4)
        fl = S.flash(t)
        wb = S.wob(t, 3, 0.08)
        tr = S.tremble(t, 0.5)
        # hat
        p.move("hat", z=-0.05 * ch + 0.07 * S.kick(t, 0.12, 0.14, 0.7, 3) + 0.02 * wb)
        p.rot("hat", 3 * wb, -3 * S.wob(t, 2, 0.12), 10 * S.wob(t, 1.5, 0.05))
        p.scale("hat", 1 - 0.03 * ch + 0.05 * fl)
        # crystal corkscrews up
        sw = S.whirl(t, 1)
        ang = math.radians(sw * 2)
        cr = 0.08 * math.sin(math.pi * lin(t, 0, S.h))
        off = V(cr * math.cos(ang), cr * math.sin(ang) - 0.06 * ch + 0.14 * lo, 0.24 * ch + 0.10 * lo)
        H.pose(p, *off, -12 * ch + 30 * lo + 8 * wb, 10 * math.sin(ang) * cr / 0.08, sw, 1 + 0.25 * ch + 0.03 * shake(t, 11) * tr + 0.2 * fl)
        c = H.c + off
        # the circle wobbles like a spun coin, sweeps up the crystal, tips
        # toward the target and is bowled after the bolt, looping home above
        up = seg(t, S.w(0.55), S.w(0.95)) * (1 - seg(t, S.r(0.3), S.r(0.8)))
        coin = math.sin(math.pi * lin(t, 0, S.w(0.8)))
        sweep_ = -0.16 * bump(t, 0, S.w(0.25), S.w(0.6)) + 0.12 * bump(t, S.w(0.3), S.w(0.55), S.w(0.8))
        fly = S.loose(t, 0.25, 0.3, 0.95, 2)
        loop_ = math.sin(math.pi * lin(t, S.r(0.3), S.r(0.95)))
        pos = lerp(RC + off + UP * sweep_, c + V(0, 0.36, 0), up) + V(0, 0.34 * fly, 0.35 * loop_)
        p.move("circle", *(pos - RC))
        ph = math.radians(900 * lin(t, 0, S.w(0.8)))
        W_ = rotm(70 * up + 28 * coin * math.cos(ph), 28 * coin * math.sin(ph), 0)
        p.set("circle", W_ @ axis_angle(rax, -S.whirl(t, 1)))
        p.scale("circle", 1 - 0.15 * up * ch + 0.5 * fly)
        # apprentice
        stir = math.sin(t * 40) * ch
        W.lean(p, 14 * crouch - 14 * ch + 22 * lo - 26 * bump(t, S.r(0.1), S.r(0.3), S.r(0.8)), 0, 25 * ch - 15 * lo,
               y=-0.05 * ch + 0.08 * lo - 0.12 * bump(t, S.r(0.1), S.r(0.35), S.r(0.95)),
               z=-0.04 * crouch + 0.12 * ch + 0.10 * abs(math.sin(math.pi * 2 * lin(t, S.r(0.45), S.r(0.95)))))
        W.look(p, -18 * ch + 10 * lo, 0, -20 * ch)
        W.arm(p, "R", -15 * crouch + 105 * ch + 45 * lo, 15 * ch + 12 * stir, -20 * ch + 15 * stir + 75 * lo)
        W.arm(p, "L", 70 * ch + 60 * lo + 50 * bump(t, S.r(0.4), S.r(0.6), S.r(0.95)), 35 * ch - 10 * lo + 30 * bump(t, S.r(0.4), S.r(0.6), S.r(0.95)))
    return finish(T, K, S, cuts=[0.3, HZ - 0.04, top + 0.2], seed=5)


# ================================================================ 2: the gilded spire
def glazed(pal=AZURE, tone=0.5, f=10.0, seed=0):
    """Painter for panels of glazed tile in a Batch."""
    def paint(t, L):
        c = mosaic(t.p, pal, f, tone, seed, 0.08, 0.35)
        return c * (1 + 0.12 * L.up)[:, None] * (1 + L.k[:, 0:1])
    return paint


def gemframe(K, M, o, outline, w=0.06, d=0.06, gd=0.05, table=0.42, sink=0.05, tone=0.0, kind="gem", shift=(0, 0), rich=True):
    """A cut gem held in a moulded frame."""
    out = ccw(outline)
    sec = bead4(w, d, 0.35, sink) if rich else bead(w, d, 0.45, sink)
    trim(K("gold"), mould(offset(out, w * 0.4), sec, closed=True), M, o, tone=0.05)
    setgem(K(kind), offset(out, 0.012), M, o, gd, table=table, z0=0.0, tone=tone, shift=shift, bold=True)
    return out


def great_gem(s=1.0):
    return ccw(np.array([(0, 0.27), (-0.12, 0.12), (-0.155, 0.0), (-0.10, -0.14), (0, -0.30), (0.10, -0.14), (0.155, 0.0), (0.12, 0.12)]) * s)


def portal(K, back_, a, r, z, s=1.0, z0=0.3, glow=0.75, deep=0.2, rich=True, gable=0.0, paint=None, roof=None):
    """A gabled frontispiece standing out from the wall at angle a, from
    z0 up, bearing the great framed gem at height z. r is its face."""
    M, o = on_wall(a, r, z)
    gd = K("gold")
    out = great_gem(s)
    k = max(s, 0.8)
    hw = 0.215 * s
    lo, sh, ap = z0 - z, 0.16 * s + gable, 0.47 * s + gable
    face = [(-hw, lo), (hw, lo), (hw, sh), (0, ap), (-hw, sh)]
    with K.hold(o):
        m = prism(face, deep, 0.0, z0=-deep, skip=(0,), taper=0.0)
        if paint:
            K.surf(m.xf(M, o), paint, tag="bay")
        else:
            back_.add(m, M, o, k=(0.0, 0))
        gemframe(K, M, o, out, 0.068 * k, 0.065 * k, 0.08 * s, 0.5, 0.02, shift=(0, 0.02), rich=rich)
        # gable coping
        e = 0.035 * k
        gp = [(-hw - e, sh - 0.08 * s), (-hw - e * 0.3, sh), (0, ap + 0.01), (hw + e * 0.3, sh), (hw + e, sh - 0.08 * s)]
        trim(gd, mould(gp, bead(0.08 * k, 0.06, 0.55, 0.03)), M, o, tone=0.08)
        if roof:
            K(roof).add(mould([(-hw - e * 0.6, sh - 0.03), (0, ap + 0.01), (hw + e * 0.6, sh - 0.03)], [(-0.03, -deep), (-0.03, -0.01), (0.03, -0.01)], caps=False), M, o)
        plain(gd, boss(0.05 * k, 0.13 * s, 0.07 * s, 0.05, z0=0.0, sh=0.7, wall=0.06), M, o + M @ V(0, ap + 0.02, 0), tone=0.14)
        plain(gd, boss(0.05 * k, 0.06 * s, 0.11 * s, 0.045, sh=0.7, wall=0.04), M, o + M @ V(0, -0.345 * s, 0), tone=0.08)
        if glow:
            K.fx("glow", o + M[:, 2] * 0.14, glow * s)
    return M, o


def cup(K, p, s=1.0, seg=6):
    plain(K("gold"), revolve([(0.075 * s, -0.05 * s), (0.105 * s, 0.04 * s), (0.0, 0.05 * s)], seg, c=p, hard=30))


def cluster(K, z, r, spec, kind="chip", k=5, top=0.36, tone=-0.05):
    """Rooted crystals around the axis: [(angle, dist, tilt, radius, height)]."""
    B = K(kind)
    for a, d, tl, rr, hh in spec:
        grow(B, polar(a, d * r, z), lean_axis(a, tl), rr, hh, k=k if rr < 0.07 else 6, top=top, irr=0.6, foot=0.8,
             skew=0.2, tone=tone + B.rng.uniform(-0.05, 0.05), jag=0.03)


def plinth(K, prof, R, pal=SAND, seg=16, seed=1, hgt=0.13, wid=0.24, flat=False, a0=0.0, **kw):
    """A stepped round plinth with painted courses."""
    C = Courses(TAU * R, hgt, wid, seed=seed, z0=prof[0][1], jitter=0.3)
    kw.setdefault("gap", 0.009); kw.setdefault("bev", 0.026); kw.setdefault("cracks", 0.2)
    return K.surf(revolve(prof, seg, a0, flat=flat, hard=30), parapet_paint(C, O, R, pal, **kw), tag="plinth")


def bay_paint(M, o, pal=SAND, seed=3, glaze=None):
    """Masonry for a frontispiece, laid in its own frame."""
    C = Courses(3.0, 0.13, 0.2, seed=seed, z0=-1.0, jitter=0.3)

    def f(x, y, z, t):
        n = t.n @ M
        side = np.abs(n[:, 0]) > 0.6
        s_ = np.where(side, z + 1.3, x + 0.7)
        c = masonry(C, s_, y, t.p, pal, gap=0.009, bev=0.024, cracks=0.15)
        if glaze is not None:
            c = np.where(glaze(x, y, side)[:, None], mosaic(t.p, AZURE, 10, 0.5, seed, 0.08, 0.3), c)
        return c
    return local_paint(M, o, f)


def spire():
    T = Spire("mage-2")
    K = shop(T, seed=7)
    K.kind("tile", glazed(), gloss=0.35, ao=0.7, texel=0.7)
    K.kinds["gold"][2]["texel"] = 0.8
    K.kinds["chip"][2]["texel"] = 0.75
    st, gd = K("stone"), K("gold")
    BZ, CZ = 0.30, 1.10           # foot of the body, cornice
    BR = 0.42
    K.post += [grime(0.3, 0.18), glow_spots([((0, 0.68, 0.72), 0.5), ((0, 0, 1.75), 0.6)], "#b060ff", 0.35)]

    # ---- stepped base clasped by gilt straps
    ringcourse(st, 0.665, 0.0, 0.15, 14, depth=0.12, bev=0.032, a0=4, jit=0.008, gap=0.014, hv=0.08, side=0.2, lean=0.01)
    plinth(K, [(0.64, 0.0), (0.64, 0.13), (0.585, 0.13), (0.575, 0.275), (0.55, BZ), (0.0, BZ)], 0.58, seg=14, seed=4, hgt=0.15)
    for i in range(6):
        a = 30 + i * 60
        trim(gd, strap([(0.665, 0.0), (0.66, 0.155), (0.585, 0.16), (0.578, 0.28), (0.55, BZ + 0.005), (0.45, BZ + 0.005)], 0.12, 0.035, a, 0.04))
        M, o = on_wall(a, 0.612, 0.225, 3)
        if i % 3 != 1:
            setgem(K("chip"), kite(0.04, 0.055, 0.055), M, o, 0.03, table=0.0, tone=0.05)
        else:
            plain(gd, boss(0.05, 0.06, 0.06, 0.035), M, o, tone=0.15)
    K.surf(revolve([(0.50, BZ + 0.006), (0.42, BZ + 0.006)], 14), lambda t: mosaic(t.p, AZURE, 11, 0.62, 5), gloss=0.4, tag="glaze", texel=0.6)

    # ---- body: stone bays with arched glazed panels
    C = Courses(TAU * BR, 0.14, 0.22, seed=11, z0=BZ, jitter=0.35)

    def body(t):
        a = np.degrees(np.arctan2(t.x, t.y)) % 360
        c = masonry(C, round_s(t, O, BR), t.z, t.p, SAND, gap=0.009, bev=0.026, cracks=0.15)
        zz = t.z - BZ
        x = np.abs(((a + 22.5) % 45) / 45 - 0.5) * 0.33
        d = np.maximum(x - 0.085, np.maximum(0.14 - zz, (zz - 0.50) + x * 1.1 - 0.12))
        g = ramp3(AZURE, 0.42 + 0.3 * zz + (fbm(t.p, 12, 2, 3) - 0.5) * 0.4)
        lat = np.abs(((x + zz) / 0.09) % 1 - 0.5) + np.abs(((x - zz) / 0.09) % 1 - 0.5)
        g = g * (0.85 + 0.3 * sstep(0.3, 0.6, lat))[:, None]
        c = np.where((d < 0)[:, None], g, c)
        return over(c, ramp3(GILT, 0.5 + 0.3 * zz), 1 - sstep(0.012, 0.022, np.abs(d)))
    K.surf(revolve([(BR + 0.035, BZ - 0.02), (BR + 0.005, BZ + 0.12), (BR - 0.015, CZ)], 16, a0=11.25), body,
           K.post + [shade_under(CZ, 0.2, 0.3)], tag="body")
    lid(K, BR - 0.02, CZ - 0.04)
    plain(gd, hoopm(BR + 0.055, BZ + 0.035, 0.05, 0.07, 16, a0=11.25, cheap=True))

    # ---- pilasters whose crystals lift when the spire casts
    lifts = []
    for i, a in enumerate((45, 135, 225, 315)):
        F = wall_frame(a)
        with K.hold(polar(a, BR, 0.7)):
            st.add(tbox(0.19, 0.15, 0.17, 0.13, 0.13, 0.02, hide=("-z", "-y")), F, polar(a, BR + 0.03, BZ - 0.01), k=(0.0, 0))
            st.add(tbox(0.135, 0.12, 0.125, 0.11, 0.25, 0.018, hide=("-z", "-y")), F, polar(a, BR + 0.02, BZ + 0.11), k=(0.06, 0))
            st.add(tbox(0.125, 0.115, 0.12, 0.11, 0.24, 0.0, hide=("-z", "-y", "+z")), F, polar(a, BR + 0.015, BZ + 0.35), k=(0.0, 0))
            gd.add(tbox(0.17, 0.15, 0.17, 0.15, 0.06, 0.0, hide=("-y", "-z")), F, polar(a, BR + 0.015, BZ + 0.57), k=(0.08, 0))
            K("tile").add(tbox(0.13, 0.12, 0.13, 0.12, CZ - BZ - 0.62, 0.0, hide=("-z", "-y", "+z")), F, polar(a, BR + 0.01, BZ + 0.62))
        cp = polar(a, BR + 0.04, CZ + 0.13)
        with K.hold((0, 0, CZ + 0.05), True):
            cup(K, cp, 1.05)
        n = f"lift{i}"
        c = cp + UP * 0.15
        T.bone(n, "root", c)
        T.ride(n, (0, 0, CZ + 0.05), True)
        B = K("chip", n)
        B.add(crystal(0.068, 0.27, 5, 0.4, 0.2, B.rng, irr=0.3, foot=0.9), None, c, h=(0.068, 0.068, 0.27), k=(0.05, 0))
        lifts.append((n, outward(a)))

    # ---- cornice
    ringcourse(st, BR + 0.08, CZ - 0.02, 0.13, 12, depth=0.12, bev=0.026, a0=0, jit=0.004, gap=0.012, hv=0.03, side=0.2, tone=0.06, vary=0.15)
    fill(K, [(BR - 0.03, CZ - 0.03), (BR + 0.055, CZ - 0.03), (BR + 0.055, CZ + 0.09), (0.38, CZ + 0.10)], 12)
    plain(gd, band3(BR + 0.05, CZ - 0.035, 0.07, 0.07, 12))

    # ---- shoulder dome of blue scales
    DZ0, DZ1 = CZ + 0.09, CZ + 0.33
    dprof = [(0.43, DZ0), (0.415, DZ0 + 0.07), (0.38, DZ0 + 0.14), (0.335, DZ0 + 0.20), (0.30, DZ1)]
    K.surf(revolve(dprof, 16, hard=60), lambda t: scales((np.arctan2(t.x, t.y) / TAU) % 1, np.clip((t.z - DZ0) / (DZ1 - DZ0), 0, 0.999), 3, 16, 12, AZURE, 5, 0.52, 0.42, 0.3, 0.45),
           post=False, gloss=0.3, ao=0.7, tag="dome")
    plain(gd, hoopm(0.45, DZ0 + 0.015, 0.04, 0.045, 16, cheap=True))

    # ---- the great gem in front, a lesser one behind
    for a, s, z in ((0, 1.0, 0.70), (180, 0.72, 0.68)):
        M, o = on_wall(a, BR + 0.07, z)
        portal(K, st, a, BR + 0.07, z, s, BZ - 0.01, 0.75 if a == 0 else 0.0, 0.2, a == 0, paint=bay_paint(M, o, seed=a + 3), roof="tile")

    # ---- turrets, each an open balcony for an adept
    posts = []
    for a in (90, 270):
        c = polar(a, BR + 0.13, 0)
        cc = (c[0], c[1])
        TZ = 1.16
        CT = Courses(TAU * 0.12, 0.15, 0.25, seed=a, z0=BZ, jitter=0.2)
        tp = lambda t, cc=cc, CT=CT: masonry(CT, round_s(t, cc, 0.12), t.z, t.p, SAND, gap=0.008, bev=0.02, cracks=0.0) * 1.08
        with K.hold(c + UP * 0.8):
            K("tile").add(revolve([(0.16, BZ - 0.02), (0.155, BZ + 0.17), (0.115, BZ + 0.27)], 8, a0=22.5, c=c, flat=True))
            plain(gd, revolve([(0.155, BZ + 0.15), (0.175, BZ + 0.18), (0.15, BZ + 0.215)], 8, a0=22.5, c=c, flat=True))
            K.surf(revolve([(0.115, BZ + 0.25), (0.105, TZ - 0.30), (0.17, TZ - 0.14), (0.17, TZ - 0.02)], 8, a0=22.5, c=c), tp, tag="turret", ao=0.5)
            plain(gd, revolve([(0.15, TZ - 0.17), (0.185, TZ - 0.14), (0.165, TZ - 0.11)], 8, a0=22.5, c=c, flat=True))
            plain(gd, revolve([(0.108, 0.68), (0.13, 0.71), (0.106, 0.74)], 8, a0=22.5, c=c, flat=True))
            plain(gd, revolve([(0.165, TZ - 0.06), (0.20, TZ - 0.03), (0.20, TZ + 0.035), (0.17, TZ + 0.035), (0.165, TZ)], 10, c=c, hard=30), tone=0.05)
            K("tile").add(revolve([(0.17, TZ), (0.0, TZ)], 10, c=c))
            for da in (-60, 0, 60):
                M, o = facing(outward(a + da)), c + outward(a + da) * 0.195 + UP * (TZ + 0.0)
                plain(gd, boss(0.05, 0.10, 0.07, 0.04, sh=0.7), M, o, tone=0.15)
                setgem(K("chip"), kite(0.022, 0.04, 0.035), M, o + M[:, 2] * 0.025, 0.025, table=0.0, tone=0.05)
        posts.append(c + UP * TZ)

    # ---- the crown: a gilt band and a lotus of crystal petals
    KZ = DZ1 - 0.03
    petals = []
    with K.hold((0, 0, KZ), True):
        plain(gd, revolve([(0.28, KZ - 0.03), (0.335, KZ + 0.01), (0.35, KZ + 0.10), (0.33, KZ + 0.125), (0.27, KZ + 0.125), (0.26, KZ + 0.07)], 14, hard=35))
        for i in range(6):
            M, o = on_wall(i * 60 + 30, 0.345, KZ + 0.06, -8)
            plain(gd, boss(0.065, 0.13, 0.09, 0.06, z0=-0.02, wall=0.02), M, o, tone=0.14)
        pool(K, 0.265, KZ + 0.09, seg=10)
    for i in range(6):
        a = i * 60
        base = polar(a, 0.22, KZ + 0.08)
        n, ax = hinge(T, f"petal{i}", base, a)
        T.ride(n, (0, 0, KZ + 0.3), True)
        L = 0.46 if i % 3 == 0 else 0.40
        B = K("chip", n)
        B.add(crystal(0.085, L, 5, 0.38, 0.0, B.rng, irr=0.4, foot=0.7), wall_frame(a) @ rotm(18, 0, 0), base, h=(0.085, 0.085, L), k=(-0.04, 0))
        B.add(crystal(0.055, 0.27, 4, 0.42, 0.0, B.rng, irr=0.5, foot=0.8), wall_frame(a + 30) @ rotm(30, 0, 0), polar(a + 26, 0.23, KZ + 0.08), h=(0.055, 0.055, 0.27), k=(-0.08, 0))
        trim(K("gold", n), petal(0.30, 0.11, 0.25, 0.3, 4), wall_frame(a) @ rotm(30, 0, 0), polar(a, 0.30, KZ + 0.09), tone=0.12)
        petals.append((n, ax))

    # ---- heart and armillary rings
    H = Heart(T, (0, 0, KZ + 0.60), lean=18, bob=0.045, glow=1.6)
    heart(K, H, 0.155, 0.84, top=0.30, bot=0.25)
    rings = []
    for i, (R, M0, turns) in enumerate(((0.41, rotm(22, 0, 0), 1), (0.29, rotm(-12, 30, 0), -1))):
        c = H.c + UP * (0.10 + 0.03 * i)
        ax = M0 @ UP
        m = Mote(T, f"ring{i}", c, lambda t, c=c, ax=ax, turns=turns, i=i: (c + UP * 0.025 * wave(t, 0.2 + 0.4 * i), revolve_(ax, t, turns, 45, 10), 1.0))
        plain(K("gold", m.n), armilla(c, R, 0.034, 0.018, 18, M0, 4 if i == 0 else 0, 0.04), tone=0.14)
        if i == 1:
            for j in range(3):
                B = K("chip", m.n)
                B.add(crystal(0.042, 0.16, 4, 0.5, 0.5), M0, c + M0 @ polar(120 * j, R, 0), h=(0.042, 0.042, 0.16), k=(0.1, 0))
        m.ax = ax
        rings.append(m)
        conjure(T, m.n, 0.06 + 0.04 * i, 0.2, 200)

    # ---- two adepts on the balconies, each turning where he stands
    pal = Palette(K, texel=1.6)
    crew = []
    for i, at in enumerate(posts):
        am = T.aim(at, f"aim{i + 1}")
        T.ride(am, at * [1, 1, 0] + UP * 0.8)
        W = Wizard(K, pal, f"wiz{i}", at, am, h=0.52, look="adept", staff=False, hat=1.15).live(0.4 * i)
        crew.append(W)
        T.fx("glow", W.tip, 0.3, W.R)

    # ---- the shot: a grand conjunction. The lotus draws in and blooms, the
    # crystal climbs and levels, both rings lock into a barrel before it and
    # the lesser crystals rise to feed it while the adepts channel. The
    # barrel holds steady as the beam burns, then the rings tumble home.
    S = Spell(T, 1.25, 0.5)
    D = norm(V(0, 1, -0.15))
    pitch_ = math.degrees(math.acos(D[2])) - H.lean
    HOLD = V(0, -0.24, 0.34)
    muzzle_on(T, "launch", H.c)

    @S.on
    def shoot(p, t):
        ch = S.wind(t, 0.0, 0.9)
        lock = seg(t, S.w(0.1), S.w(0.75)) * (1 - seg(t, S.r(0.6), S.r(1.0)))
        burn = S.loose(t, 0.08, 0.5, 0.7)
        fl = S.flash(t, 0.4)
        tr = S.tremble(t, 0.55)
        hum = shake(t, 14) * burn
        gather = bump(t, 0, S.w(0.25), S.w(0.55))
        bloom = seg(t, S.w(0.3), S.w(0.85)) * (1 - seg(t, S.r(0.55), S.r(1.0)))
        for i, (n, ax) in enumerate(petals):
            d = 0.025 * (i % 3)
            p.turn(n, ax, -10 * gather + 14 * bloom + 14 * S.kick(t, 0.12 + d, 0.45 + d, 0.92 + d, 2.2) + 1.5 * shake(t, 12, i) * tr)
        for i, (n, d) in enumerate(lifts):
            u = seg(t, S.w(0.05 * i), S.w(0.6 + 0.05 * i)) * (1 - seg(t, S.r(0.5 + 0.04 * i), S.r(0.88 + 0.04 * i)))
            p.move(n, *(d * 0.06 * u + UP * (0.22 * u + 0.12 * S.loose(t, 0.12, 0.4, 0.8))))
            p.rot(n, yaw=S.whirl(t, 1))
            p.scale(n, 1 + 0.25 * u + 0.3 * fl)
        off = HOLD * lock + V(0.01 * shake(t) * tr + 0.008 * hum, 0, -0.06 * gather) - D * (0.05 * burn + 0.06 * fl)
        H.pose(p, *off, pitch_ * lock, 0, S.whirl(t, 1, 0.4), 1 + 0.18 * ch + 0.03 * shake(t, 10) * tr + 0.12 * burn + 0.03 * hum + 0.15 * fl)
        c = H.c + HOLD * lock
        p.move("launch", *(HOLD * lock + D * 0.6 * lock))
        for i, m in enumerate(rings):
            lk = seg(t, S.w(0.1 + 0.12 * i), S.w(0.7 + 0.12 * i)) * (1 - seg(t, S.r(0.58 + 0.06 * i), S.r(0.94 + 0.06 * i)))
            kick = S.kick(t, 0.1 + 0.06 * i, 0.16 + 0.06 * i, 0.5, 2)
            beat = math.sin(TAU * (lin(t, S.h, S.r(0.6)) * 2 - 0.3 * i)) * burn
            tgt = c + D * (0.40 + 0.22 * i + 0.10 * kick - 0.04 * ch)
            spin_ = axis_angle(m.ax, (1 if i == 0 else -1) * S.whirl(t, 1, 0.4))
            m.set(p, arc(m.p0, tgt, lk, (0, 0, 0.1)), slerp_m(I3, between(m.ax, D), lk) @ spin_,
                  1 - (0.22 + 0.2 * i) * lk + 0.15 * kick + 0.08 * beat + 0.1 * fl)
        # the adepts lift their hands to the crystal, then thrust the beam on
        for i, W in enumerate(crew):
            u = S.wind(t, 0.05 * i, 0.8, out=0.16)
            b = S.loose(t, 0.14, 0.5, 0.85)
            W.lean(p, 8 * gather - 14 * u + 14 * b - 10 * fl, 0, 0, z=0.08 * max(u, b) + 0.02 * hum)
            W.look(p, -18 * u + 6 * b)
            for sd, k in (("R", 1), ("L", -1)):
                W.arm(p, sd, 115 * u + 65 * b + 6 * hum * k, 35 * u - 5 * b + 20 * fl)
    return finish(T, K, S, cuts=[0.32, CZ - 0.06, KZ + 0.2], split=2, seed=7)


# ================================================================ 3: the Frost Spire
def icicles(K, pts, L=(0.1, 0.24), th=0.035, kind="rime"):
    """Hang an icicle from each point."""
    B = K(kind)
    rng = B.rng
    for i, p in enumerate(pts):
        l = rng.uniform(*L) * (1.4 if i % 4 == 0 else 1.0)
        rr = th * rng.uniform(0.8, 1.3)
        B.add(icicle(rr, l, 4, rng.uniform(0, 90)), None, p, h=(rr * 1.5, rr * 1.5, l * 2), k=(rng.uniform(-0.05, 0.1), 0))


def lobes(spec):
    """A swell around the axis from [(angle, width, amount)]."""
    return lambda a: sum(k * math.exp(-(adiff(a, c) / w) ** 2) for c, w, k in spec)


def cliff(K, R, z0, z1, n, r, a0=0.0, lump=None, rise=None, skip=None, jit=0.07, tips=0.2, tone=0.0, drip=0.5, kink=0.12, L=(0.1, 0.24), snow=0.0):
    """A ring of ice columns around the axis, their faces near radius R.
    skip(angle) leaves a gap; a number returned instead lowers the top."""
    B = K("ice")
    rng = B.rng
    hangs = []
    for i in range(n):
        a = a0 + 360 * (i + rng.uniform(-0.15, 0.15)) / n
        s = skip(a) if skip else False
        if s is True:
            continue
        rr = r * rng.uniform(0.9, 1.15)
        out = R + (lump(a) if lump else 0) + rng.uniform(-0.025, 0.025)
        top = z1 + (rise(a) if rise else 0) + rng.uniform(-jit, jit)
        if s:
            top, out = min(top, s), out - 0.06
        c = polar(a, out - rr * 0.8, z0)
        if not s and rng.random() < tips:
            stand(B, c, a, rr * 0.85, (top - z0) + rr * 1.8, tone + 0.05, 0.0, top="tip", tip=0.3, lean=(0, rr * 0.3), kink=kink)
        else:
            stand(B, c, a, rr, top - z0, tone, 1.0, taper=rng.uniform(0.85, 0.97), lean=(0, -rr * 0.12), kink=kink, sy=0.85)
            if snow and not s:
                K("snow").add(drift(rr * 1.25, rr * 1.0, snow * rng.uniform(0.7, 1.3), rng, 7), wall_frame(a), polar(a, out - rr * 1.1, top - 0.01))
            if not s and rng.random() < drip:
                for q in (-1, 0, 1):
                    hangs.append(c + wall_frame(a) @ V(q * rr * 0.4, rr * (0.78 if q == 0 else 0.66), top - z0 - rr * 0.45))
    icicles(K, hangs, L)


def frost():
    T = Spire("mage-3")
    K = shop(T, FROST, metal=SILVER, seed=9, glow=0.45, tone=0.46)
    K.kinds["gem"] = (crystal_painter(FROST, 0.46, 0.44), False, K.kinds["gem"][2])
    K.kinds["chip"] = (crystal_painter(FROST, 0.50, 0.44, inner=0.6), False, K.kinds["chip"][2])
    K.kind("ice", glacier_painter(RIME, 0.50), gloss=0.35, ao=0.75, texel=0.75)
    K.kind("rime", crystal_painter(("#2a5aa8", "#3c78c4", "#5a9ad8", "#84bcea", "#b0d8f4", "#e0f0fc"), 0.55, 0.3, 0.7, 0.3, 0.0), post=False, gloss=0.5, glow=0.2, ao=0.4, texel=0.5)
    K.kind("snow", lambda t, L: snowpaint(t), post=False, ao=0.5, texel=0.5)
    K.kind("rock", lambda t, L: rime(t, 0.5, 3, 0.4) * (1 + L.k[:, 0:1]), gloss=0.3, ao=0.7, texel=0.7)
    K.kinds["gold"][2]["texel"] = 0.8
    K.kinds["chip"][2]["texel"] = 0.65
    sv, rk, ice = K("gold"), K("rock"), K("ice")
    rng = K.rng
    K.post += [glow_spots([((0, 0.7, 0.75), 0.5), ((0, 0, 1.9), 0.7)], "#60c0ff", 0.3)]

    # ---- three broken tiers of glacier, each a core walled with columns
    tiers = [(0.50, 0.0, 0.42), (0.38, 0.40, 1.00), (0.30, 1.0, 1.40)]
    for i, (r, z0, z1) in enumerate(tiers):
        with K.hold((0, 0, (z0 + z1) / 2 + 0.05), True):
            K.surf(revolve([(r + 0.04, z0), (r, z1)], 12), lambda t, i=i: rime(t, 0.36, i * 5, 0.0), gloss=0.3, ao=0.7, texel=0.35, tag="core")
            if i < 2:
                K.surf(revolve([(r + 0.08, z1 - 0.03), (r, z1 + 0.05), (r - 0.16, z1 + 0.08), (0.0, z1 + 0.08)], 14), lambda t, i=i: snowpaint(t, 0.7, i), post=False, ao=0.5, texel=0.4, tag="snow")
    low = [(-58, 0.50), (58, 0.50), (150, 0.54), (-152, 0.50)]
    high = [(-80, 1.10), (80, 1.10), (180, 1.08)]

    def gaps(w, cradles, near=16):
        def f(a):
            if abs(adiff(a, 0)) < w:
                return True
            for c, z in cradles:
                if abs(adiff(a, c)) < near:
                    return z - 0.05
            return False
        return f
    l0 = lobes([(100, 30, 0.03), (-110, 30, 0.03)])
    h0 = lobes([(105, 30, 0.14), (-112, 30, 0.10), (180, 25, 0.08)])
    l1 = lobes([(130, 30, 0.05), (-135, 30, 0.05)])
    h1 = lobes([(130, 30, 0.14), (-135, 30, 0.10), (0, 30, -0.04)])
    cliff(K, 0.68, 0.0, 0.47, 13, 0.17, 14, l0, h0, gaps(22, low), 0.05, 0.1, 0.0, 0.5, snow=0.06)
    cliff(K, 0.72, 0.0, 0.20, 13, 0.11, 0, None, h0, gaps(28, [(c, 0.14) for c, _ in low], 14), 0.06, 0.4, -0.04, 0.0, 0.0)
    with K.hold((0, 0, 0.7), True):
        cliff(K, 0.55, 0.42, 1.05, 11, 0.155, 16, l1, h1, gaps(24, high, 18), 0.06, 0.12, 0.02, 0.7, L=(0.14, 0.30), snow=0.06)
        cliff(K, 0.60, 0.42, 0.68, 7, 0.11, 40, l1, h1, gaps(34, [(c, 0.6) for c, _ in high], 18), 0.08, 0.5, -0.02, 0.0, 0.0)
    with K.hold((0, 0, 1.25), True):
        cliff(K, 0.43, 1.04, 1.41, 10, 0.135, 0, None, None, None, 0.03, 0.0, 0.04, 0.8, 0.08, L=(0.12, 0.26))
    # tall spurs shouldering up the flanks
    for a, r, rr, h in ((104, 0.56, 0.13, 1.08), (-112, 0.56, 0.12, 0.95), (180, 0.57, 0.12, 0.85), (120, 0.62, 0.09, 0.62), (-128, 0.62, 0.09, 0.6)):
        stand(ice, polar(a, r, 0.0), a, rr, h, 0.06, 0.0, top="tip", tip=0.32, lean=(0, 0.07), kink=0.15, back=True)
    for a, rr, h in ((132, 0.11, 0.95), (-138, 0.10, 0.88)):
        with K.hold((0, 0, 0.7), True):
            stand(ice, polar(a, 0.44, 0.48), a, rr, h, 0.08, 0.0, top="tip", tip=0.3, lean=(0, 0.07), kink=0.15, back=True)

    # ---- the gate of ice and its stair
    GZ, GR = 0.74, 0.53
    M, o = on_wall(0, GR, GZ)
    portal(K, rk, 0, GR, GZ, 0.95, 0.36, 0.8, 0.22, True, paint=lambda t: rime(t, 0.42, 7, 0.3), roof="snow")
    for i in range(4):
        y = 0.74 - i * 0.058
        h = 0.10 * (i + 1)
        rk.add(tbox(0.27, 0.07, 0.27, 0.07, h, 0.0, hide=("-z", "-y", "+x", "-x")), None, (0, y - 0.035, 0), k=(0.3, 0))
        K("snow").add(tbox(0.26, 0.05, 0.24, 0.04, 0.02, 0.0, hide=("-z", "-y")), None, (0, y - 0.022, h - 0.004))
    rk.add(tbox(0.40, 0.2, 0.40, 0.2, 0.40, 0.0, hide=("-z", "-y")), None, (0, 0.42, 0), k=(0.1, 0))
    for sx in (-1, 1):
        sv.add(fin([(0.48, 0.0), (0.755, 0.0), (0.755, 0.15), (0.70, 0.17), (0.56, 0.44), (0.48, 0.46)], 0.07), side_frame(0), (sx * 0.17, 0, 0), k=(0.0, 2))
        plain(sv, boss(0.045, 0.07, 0.05, 0.04, wall=0.03), facing((0, 1, 0)), (sx * 0.17, 0.74, 0.17), tone=0.15)

    # ---- silver cradles bearing crystals
    def cradle(a, r, z, s=1.0, drop=0.3, glow=0.0, at=None):
        F = wall_frame(a)
        c = polar(a, r, z)
        with K.hold(at, at[0] == 0):
            stand(ice, c - UP * drop - outward(a) * 0.03, a, 0.15 * s, drop, 0.0, 0.0, taper=0.9, kink=0.0)
            sv.add(tbox(0.20 * s, 0.2, 0.24 * s, 0.23, 0.07, 0.0, hide=("-y",)), F, c - UP * 0.04, k=(0.08, 0))
            M2, o2 = on_wall(a, r + 0.115 * s, z - drop * 0.52, 4)
            out2 = kite(0.055 * s, drop * 0.36, drop * 0.36)
            trim(sv, mould(offset(out2, 0.018), ridge(0.045, 0.04, 0.05), closed=True), M2, o2)
            setgem(K("chip"), offset(out2, 0.006), M2, o2, 0.035, table=0.0, tone=0.05)
            grow(K("chip"), c + UP * 0.02, lean_axis(a, 8), 0.075 * s, 0.36 * s, k=6, top=0.4, foot=0.9, irr=0.4, tone=0.05)
            if glow:
                K.fx("glow", c + UP * 0.2 * s, glow)
    for a, z in low:
        front = abs(a) < 90
        cradle(a, 0.62, z, 1.0 if front else 0.9, 0.42, 0.4 if front else 0, polar(a, 0.6, 0.3))
    for a, z in high:
        cradle(a, 0.50, z, 0.9, 0.36, 0, (0, 0, 0.7))
    for a, r, z, l, hz in ((-84, 0.58, 0.46, 0.30, 0.3), (84, 0.58, 0.48, 0.32, 0.3),
                           (-44, 0.45, 1.04, 0.28, 0.8), (44, 0.45, 1.04, 0.30, 0.8), (110, 0.46, 1.10, 0.30, 0.8), (-112, 0.46, 1.08, 0.32, 0.8)):
        with K.hold((0, 0, hz), True):
            grow(K("chip"), polar(a, r, z), lean_axis(a, 16), l * 0.25, l, k=5, top=0.4, foot=0.9, irr=0.6)
            grow(K("chip"), polar(a + 10, r + 0.01, z), lean_axis(a + 35, 34), l * 0.18, l * 0.62, k=4, top=0.45, foot=0.9, irr=0.6, tone=-0.05)

    # ---- silver coronet and the crown of ice
    KZ = 1.42
    with K.hold((0, 0, KZ), True):
        plain(sv, revolve([(0.36, KZ - 0.03), (0.41, KZ + 0.01), (0.415, KZ + 0.09), (0.39, KZ + 0.12), (0.31, KZ + 0.10)], 16, hard=35))
        for i in range(6):
            a = 30 + i * 60
            M3, o3 = on_wall(a, 0.415, KZ + 0.06, -8)
            plain(sv, boss(0.08, 0.18, 0.14, 0.06, z0=-0.02, sh=0.8, wall=0.02, c=0.02), M3, o3, tone=0.12)
            setgem(K("chip"), kite(0.032, 0.065, 0.055), M3, o3 + M3 @ V(0, 0.02, 0.04), 0.035, table=0.0, tone=0.1)
        pool(K, 0.32, KZ + 0.09, seg=12, dome=0.06)
        spec = []
        for i in range(12):
            a = i * 30 + 15 + rng.uniform(-8, 8)
            spec.append((a, 1.1, 34 + rng.uniform(-5, 8), 0.055, rng.uniform(0.22, 0.32)))
        cluster(K, KZ + 0.06, 0.26, spec, tone=-0.06)
    # the tall crystals of the crown bristle in six tufts
    tufts = []
    for i in range(6):
        a = i * 60 + 30
        base = polar(a, 0.17, KZ + 0.08)
        n, ax = hinge(T, f"tuft{i}", base, a)
        T.ride(n, (0, 0, KZ), True)
        B = K("chip", n)
        front = abs(adiff(a, 0)) < 40
        L = (0.56 if front else 0.70) + rng.uniform(-0.04, 0.05)
        grow(B, base, lean_axis(a, 17), 0.10, L, k=6, top=0.34, irr=0.5, foot=0.8, skew=0.2, tone=-0.02, jag=0.03)
        grow(B, polar(a + 24, 0.24, KZ + 0.07), lean_axis(a + 26, 27), 0.075, L * 0.66, k=5, top=0.38, irr=0.6, foot=0.8, tone=-0.06)
        grow(B, polar(a - 14, 0.26, KZ + 0.07), lean_axis(a - 16, 30), 0.065, L * 0.5, k=5, top=0.4, irr=0.6, foot=0.8, tone=-0.08)
        tufts.append((n, ax))

    # ---- heart
    H = Heart(T, (0, 0, KZ + 0.72), lean=16, bob=0.045, glow=1.8)
    heart(K, H, 0.155, 0.96, top=0.30, bot=0.25, tone=0.06)

    # ---- six shards that will lock together into a lance
    NS = 6
    OC = H.c + UP * 0.06
    shards = []
    for i in range(NS):
        path = orbit(OC, 0.58, 30 + i * 60, 1, z=(0.07, -0.07)[i % 2], bob=0.05, ph=i / NS, tilt=8, spin=1)
        c = V(path(0.0)[0])
        m = Mote(T, f"shard{i}", c, path)
        K("chip", m.n).add(crystal(0.062, 0.36, 5, 0.5, 0.3, foot=0.6), None, c, h=(0.062, 0.062, 0.36), k=(0.1, 0))
        shards.append(m)
        conjure(T, m.n, 0.05 + 0.02 * i, 0.2, out=outward(30 + i * 60), burst=0.4)
    D = norm(V(0, 1, -0.12))                    # the line of the lance
    X = V(1, 0, 0); Y = np.cross(D, X)
    LC = H.c + V(0, 0.10, 0.56)                 # where it forms
    LM = np.stack([X, Y, D], 1)
    muzzle_on(T, "launch", H.c)
    # the shaft that binds them, hidden in the heart until then
    K.kind("lance", crystal_painter(FROST, 0.52, 0.45, inner=0.5), post=False, gloss=0.5, glow=0.55, ao=0.0, texel=1.6)
    core_ = Burst(K, "lance", H.c, k=0.5, kind="lance")
    for z, r, l, top, bot, foot, fl_ in ((0.34, 0.15, 0.80, 0.72, 0.28, 1.0, 0.6), (-0.20, 0.07, 1.0, 0.12, 0.22, 0.8, 1.0)):
        core_.B.add(crystal(r, l, 4, top, bot, foot=foot, flat=fl_).xf(None, (0, 0, z * 0.5), 0.5), None, H.c, h=(r / 2, r / 2, l / 2), k=(0.05, 0))

    # ---- the shot: the shards leave their orbit one by one and lock into a
    # lance overhead. It is drawn back and loosed, the heart recoils and the
    # crown bristles. New shards sprout from the crown and rejoin the orbit.
    S = Spell(T, 1.5, 0.5)

    # (along, across, up, splay, scale): swept barbs behind the head, a
    # collar on the shaft and the fletching
    spec = [(0.08, 0.14, 0.0, 0.7, 1.3), (0.08, -0.14, 0.0, 0.7, 1.3), (-0.16, 0.0, 0.0, 0.0, 1.25),
            (-0.50, 0.09, 0.0, 0.55, 1.1), (-0.50, -0.09, 0.0, 0.55, 1.1), (-0.48, 0.0, 0.08, 0.5, 1.0)]
    slots = []
    for al, ac, up, spl, sc in spec:
        d = norm(D - X * math.copysign(spl, ac)) if ac else norm(D - Y * spl)
        slots.append((D * al + X * ac + Y * up, between(UP, d), sc))
    # each shard takes the nearest free place, head first
    order = sorted(range(NS), key=lambda i: -shards[i].p0[1])
    free = list(range(NS))
    seat = {}
    for i in order:
        j = min(free, key=lambda j: np.linalg.norm(LC + slots[j][0] - shards[i].p0) - 0.3 * spec[j][0])
        free.remove(j); seat[i] = j

    @S.on
    def shoot(p, t):
        ch = S.wind(t, 0.0, 0.9)
        pull = seg(t, S.w(0.6), S.w(0.95))
        gone = t > S.h + 0.5 * S.f
        go = 1.0 if gone else 0.0
        fl = S.flash(t, 0.4)
        tr = S.tremble(t, 0.6)
        rec = S.kick(t, 0.1, 0.16, 0.7, 2.0)
        lc = LC - D * 0.28 * pull + D * 0.08 * fall(t, S.h - S.f, S.h) + D * 0.3 * go + V(0.01 * shake(t) * tr, 0, 0)
        roll_ = axis_angle(D, -50 * (1 - seg(t, S.w(0.3), S.w(0.9))))
        for i, m in enumerate(shards):
            off, M, sc = slots[seat[i]]
            tgt, TM = lc + roll_ @ off, roll_ @ M
            if t < S.r(0.2):
                a0 = 0.0 + 0.05 * order.index(i)
                u = seg(t, S.w(a0), S.w(a0 + 0.42))
                lock = bump(t, S.w(a0 + 0.3), S.w(a0 + 0.4), S.w(a0 + 0.55))
                lift = (m.p0 - OC) * [0.25, 0.25, 0] + UP * 0.3
                m.set(p, arc(m.p0, tgt, u, lift), slerp_m(I3, TM, u), 0.0 if gone else lerp(1.0, sc, u) * (1 + 0.25 * lock))
            else:
                a0 = 0.28 + 0.05 * i
                u = lin(t, S.r(a0), S.r(a0 + 0.45))
                e = ease(u)
                src = V(0, 0, KZ + 0.3) + (m.p0 - OC) * [0.3, 0.3, 0]
                sw = rotm(0, 0, -150 * (1 - e))
                pos = lerp(src, OC + sw @ (m.p0 - OC), e) + UP * 0.15 * math.sin(u * math.pi)
                m.set(p, pos if u < 1 else m.p0, rotm(0, 0, -180 * (1 - e)) if u < 1 else I3, back(min(u * 1.6, 1), 1.5) if u < 1 else 1.0)
        g = 0.0 if gone else back(lin(t, S.w(0.25), S.w(0.65)), 1.5)
        core_.show(p, g, lc, roll_ @ LM)
        p.move("launch", *((LC - D * 0.28 * pull + D * 0.25 - H.c) * seg(t, 0, S.w(0.6)) * (1 - seg(t, S.r(0.15), S.r(0.5)))))
        # the heart feeds the lance, then recoils
        H.pose(p, 0, -0.12 * rec, -0.14 * ch - 0.08 * rec, -16 * ch - 20 * rec + 6 * S.wob(t), 0, S.whirl(t, 1),
               1 + 0.16 * ch - 0.08 * pull * (1 - go) + 0.22 * fl - 0.05 * rec)
        for i, (n, ax) in enumerate(tufts):
            d = 0.03 * ((i * 2) % 3)
            p.turn(n, ax, -8 * S.wind(t, 0.1, 0.95) + 22 * S.kick(t, 0.1 + d, 0.2 + d, 0.8 + d, 2.4) + 1.2 * shake(t, 14, i) * tr)
            p.scale(n, 1 + 0.12 * S.flash(t, 0.5, d))
    return finish(T, K, S, cuts=[0.56, 1.16, KZ + 0.5], split=2, seed=9)


# ================================================================ 4: the Storm Spire
def orb_paint(c, r):
    c = V(c)

    def f(t):
        q = (t.p - c) / r
        w = fbm(q, 1.6, 2, 4) - 0.5
        off, d, gap, cid = voro(q + w[:, None] * 0.6, 2.1, 3, 1.0)
        _, _, gap2, cid2 = voro(q + w[:, None] * 0.9, 4.5, 8, 1.0)
        v = 0.22 + (cid - 0.5) * 0.2 + 0.22 * sstep(0.35, 0.9, d) + w * 0.3
        v = v + 0.16 * (1 - sstep(0.0, 0.1, gap2)) * (cid2 > 0.55)
        v = v + 0.22 * (1 - sstep(0.05, 0.28, gap)) + 0.6 * (1 - sstep(0.03, 0.12, gap))
        return ramp3(STORM, v)
    return f


def crackle(c, p0, i):
    """Idle path of a spark: it darts along an arc about c, winks out and
    starts over, so that it never strays far from where it began."""
    rel = p0 - c
    ph = (0.5, 0.25, 0.7, 0.4)[i]

    def path(t):
        u = (t * 4 + ph) % 1.0
        ang = -70 * (u - ph)
        s = min(1.0, u * 5, (1 - u) * 5) * (0.85 + 0.15 * math.sin(u * 40 + i))
        s0 = min(1.0, ph * 5, (1 - ph) * 5) * (0.85 + 0.15 * math.sin(ph * 40 + i))
        R = rotm(0, 0, ang)
        return c + R @ rel, R, s / s0
    return path


def storm():
    T = Spire("mage-4")
    K = shop(T, STORM, BASALT, BRONZE, seed=11, glow=0.75, tone=0.55)
    K.kind("spark", gilt_painter(("#8a4a00", "#b86e00", "#e09a00", "#f6c010", "#ffe860"), 0.5), post=False, gloss=0.5, metal=0.2, glow=0.55, ao=0.2, texel=0.7)
    K.kinds["gold"][2]["texel"] = 0.85
    st, gd = K("stone"), K("gold")
    rng = K.rng
    BZ, CZ = 0.48, 1.10
    BR = 0.42
    OZ, OR = 1.73, 0.31
    K.post += [grime(0.3, 0.2, "#202028"), glow_spots([((0, 0, OZ), 1.0)], "#ffb030", 0.5)]

    # ---- base
    plinth(K, [(0.70, 0.0), (0.69, 0.15), (0.665, 0.18), (0.61, 0.18), (0.595, 0.44), (0.57, BZ), (0.0, BZ)], 0.62, BASALT, 16, 21, 0.13, 0.25, True, 11.25, cracks=0.25)
    for i in range(4):
        a = i * 90
        trim(gd, strap([(0.70, 0.0), (0.69, 0.15), (0.665, 0.18), (0.61, 0.18), (0.595, 0.44), (0.57, BZ), (0.50, BZ)], 0.11, 0.035, a, 0.04))
    # a few proud blocks
    for i in range(8):
        a = 22.5 + i * 45
        st.add(tbox(0.16, 0.08, 0.15, 0.07, 0.12, 0.02, hide=("-z", "-y")), wall_frame(a), polar(a, 0.675, 0.0), k=(0.1, 0))

    # ---- shaft
    C = Courses(TAU * BR, 0.125, 0.18, seed=22, z0=BZ, jitter=0.3)
    K.surf(revolve([(BR + 0.05, BZ - 0.02), (BR + 0.01, BZ + 0.15), (BR - 0.01, CZ)], 16, a0=11.25), wall(C, BR, BASALT, cracks=0.25),
           K.post + [shade_under(CZ, 0.2, 0.4)], tag="shaft")
    lid(K, BR - 0.02, CZ - 0.04, BASALT["mortar"])

    # ribs on the axes, each crowned by a spearhead
    for i in range(4):
        a = i * 90
        F = wall_frame(a)
        with K.hold(polar(a, BR, 0.8)):
            st.add(tbox(0.16, 0.16, 0.13, 0.12, CZ - BZ, 0.0, y1=-0.03, hide=("-z", "-y", "+z")), F, polar(a, BR + 0.03, BZ), k=(0.15, 0))
            gd.add(tbox(0.20, 0.19, 0.18, 0.17, 0.08, 0.02, hide=("-z", "-y")), F, polar(a, BR + 0.035, BZ - 0.01), k=(0.0, 0))
            trim(gd, strap([(BR + 0.105, BZ + 0.07), (BR + 0.06, CZ)], 0.05, 0.02, a, 0.01), tone=0.1)
        with K.hold((0, 0, CZ + 0.1), True):
            gd.add(tbox(0.18, 0.16, 0.2, 0.18, 0.11, 0.02, hide=("-y",)), F, polar(a, BR + 0.07, CZ + 0.0), k=(0.05, 0))
            M, o = on_wall(a, BR + 0.11, CZ + 0.13, -4)
            big = i == 0
            plain(gd, blade((0, -0.08), (0, 0.32 if big else 0.26), 0.085 if big else 0.065, 0.065, 0.28, 0.055), M, o, tone=0.14)

    # coils on the diagonals; each pumps as the spire charges
    coils = []
    for i in range(4):
        a = 45 + i * 90
        F = wall_frame(a)
        gd.add(tbox(0.28, 0.24, 0.26, 0.22, 0.10, 0.02, hide=("-z", "-y")), F, polar(a, 0.60, 0.0), k=(-0.05, 0))
        gd.add(tbox(0.25, 0.24, 0.23, 0.22, 0.44, 0.025, y1=-0.02, hide=("-z", "-y")), F, polar(a, 0.54, 0.09), k=(0.03, 0))
        M, o = on_wall(a, 0.652, 0.32, 4)
        st.add(plate(ccw(gothic(0.15, 0.24, 2, 0.8) - [0, 0.12]), 0.012, 0.0, z0=-0.005), M, o, k=(-0.1, 1))
        plain(gd, boss(0.05, 0.075, 0.065, 0.04, sh=0.7), M, o + M @ V(0, -0.03, 0.005), tone=0.18)
        p0, p1 = polar(a, 0.535, BZ + 0.05), polar(a, 0.475, CZ - 0.04)
        ax = norm(p1 - p0)
        with K.hold(polar(a, 0.5, 0.8)):
            st.add(revolve([(0.125, -0.02), (0.12, 0.05), (0.06, 0.07)], 8, flat=True), frame(ax), p0, k=(0.1, 0))
            st.add(revolve([(0.05, 0.05), (0.04, np.linalg.norm(p1 - p0) + 0.04)], 6), frame(ax), p0, k=(-0.2, 0))
            plain(gd, revolve([(0.05, -0.03), (0.085, 0.01), (0.085, 0.08)], 8), frame(ax), p1, tone=0.0)
        n = f"coil{i}"
        T.bone(n, "root", p0)
        T.ride(n, polar(a, 0.5, 0.8))
        plain(K("gold", n), stack_coil(p0 + ax * 0.07, p1 - ax * 0.03, 0.115, 0.078, 6, 8, 0.4), tone=0.1)
        # a live ring that climbs the coil
        g = f"live{i}"
        gc = p0 + ax * 0.12
        T.bone(g, "root", gc)
        T.ride(g, polar(a, 0.5, 0.8))
        K("light", g).add(halo_ring(gc, 0.125, 0.022, 10, frame(ax), th=0.03), k=(0.1, 0))
        coils.append((n, g, ax, np.linalg.norm(p1 - p0) - 0.2))

    # outer spikes
    for a in (90, 270, 180):
        c = polar(a, 0.60, 0)
        st.add(revolve([(0.10, 0.15), (0.085, BZ + 0.12), (0.06, BZ + 0.16)], 6, c=c, flat=True), k=(0.1, 0))
        plain(gd, revolve([(0.09, BZ + 0.10), (0.105, BZ + 0.13), (0.07, BZ + 0.17)], 6, c=c, flat=True))
        plain(gd, revolve([(0.07, BZ + 0.16), (0.0, BZ + 0.54)], 4, a0=a + 45, c=c, flat=True), tone=0.14)

    # ---- cornice
    plinth(K, [(BR - 0.02, CZ - 0.03), (0.49, CZ + 0.04), (0.50, CZ + 0.17), (0.475, CZ + 0.20), (0.30, CZ + 0.20)], 0.49, BASALT, 16, 23, 0.3, 0.2, True, 11.25)
    with K.hold((0, 0, CZ + 0.1), True):
        plain(gd, revolve([(0.46, CZ + 0.0), (0.515, CZ + 0.03), (0.515, CZ + 0.08), (0.495, CZ + 0.10)], 16, a0=11.25, flat=True))
        # ---- cradle
        KZ = CZ + 0.20
        plain(gd, revolve([(0.38, KZ - 0.01), (0.39, KZ + 0.08), (0.365, KZ + 0.11), (0.32, KZ + 0.11), (0.31, KZ + 0.03)], 16, hard=35))
        K.surf(revolve([(0.32, KZ + 0.04), (0.22, KZ + 0.06), (0.18, KZ + 0.13), (0.0, KZ + 0.15)], 12),
               lambda t: ramp3(STORM, 0.55 + 0.15 * np.sin(np.arctan2(t.y, t.x) * 8) - 1.2 * np.hypot(t.x, t.y)),
               post=False, glow=0.7, ao=0, gloss=0, tag="pool", texel=0.5)
        for i in range(8):
            M, o = on_wall(i * 45 + 22.5, 0.22, KZ + 0.11, -30)
            plain(gd, boss(0.055, 0.11, 0.06, 0.045, wall=0.02), M, o, tone=0.1)

    # ---- the orb and the turning crown of prongs
    T.aim((0, 0, KZ + 0.1))
    H = Heart(T, (0, 0, OZ), lean=0, bob=0.035, glow=1.5, sway=6, swing=60)
    K.surf(ball(OR, 16, 10, H.c), orb_paint(H.c, OR), post=False, glow=0.8, ao=0, gloss=0.3, texel=1.5, bone="spin", tag="orb")
    T.bone("crown", "aim", (0, 0, KZ + 0.1))
    plain(K("gold", "crown"), revolve([(0.30, KZ + 0.08), (0.335, KZ + 0.12), (0.30, KZ + 0.16), (0.26, KZ + 0.12)], 14, hard=30), tone=0.1)
    prongs = []
    sec = np.array([(1, 0), (0.6, 0.75), (-0.6, 0.75), (-1, 0), (-0.6, -0.75), (0.6, -0.75)])
    # a tall prong behind and two beside the orb, swept forward. Each has
    # an elbow, so that the crown can close over the orb like a fist.
    for i, (a, top, bl, reach, lean_, k) in enumerate(((180, 0.36, 0.52, 0.08, 16, 1.15), (100, 0.24, 0.46, 0.14, 22, 1.0), (-100, 0.24, 0.46, 0.14, 22, 1.0))):
        d = outward(a); side = np.cross(d, UP)
        P = lambda r, z, f=0.0: d * r + UP * z + V(0, reach * f, 0)
        n, ax = hinge(T, f"prong{i}", P(0.32, KZ + 0.12), a, "crown")
        z1 = OZ + top
        el = P(0.62, OZ - 0.08, 0.2)
        e, _ = hinge(T, f"elbow{i}", el, a, n)
        g, g2 = K("gold", n), K("gold", e)
        lo = Spine([P(0.29, KZ + 0.10), P(0.44, KZ + 0.14), P(0.56, OZ - 0.19, 0.1), el], [r * k for r in (0.08, 0.095, 0.092, 0.085)], 6, side=side)
        plain(g, lo.mesh(sec, flat=(1.0, 0.85), smooth=0.4), tone=0.08)
        plain(g, revolve([(0.0, -0.10 * k), (0.10 * k, -0.03), (0.10 * k, 0.03), (0.0, 0.10 * k)], 6, flat=True), frame(side), el, tone=0.2)
        hi = Spine([el, P(0.67, OZ + 0.06, 0.45), P(0.66, z1 - 0.10, 0.75), P(0.60, z1, 1.0)], [r * k for r in (0.085, 0.08, 0.066, 0.055)], 6, side=side)
        plain(g2, hi.mesh(sec, flat=(1.0, 0.85), smooth=0.4), tone=0.1)
        trim(g2, hi.collar(0.45, 0.06, 0.018, sec=sec, flat=(1.0, 0.85), prof=((-1, -0.3), (0, 1.2), (1, -0.3))), tone=0.22)
        tip = hi.P[-1]
        plain(g2, revolve([(0.06, -0.06), (0.10, 0.0), (0.065, 0.07)], 6, c=tip, flat=True), tone=0.14)
        face = V(0.5, 1, 0) if i == 0 else norm(V(0, 1, 0) + d * 0.55)
        Mb = rotm(lean_, 0, 0) @ facing(face)
        plain(K("spark", e), bolt(bl, 1.2 if i != 2 else -1.2), Mb, tip + UP * 0.04)
        # a talon reaching in toward the orb
        q0 = hi.at(0.3)[0]
        plain(g2, blade((0, 0), (0.19, 0.07), 0.045, 0.04, 0.3, 0.04), np.stack([-d, UP, np.cross(-d, UP)], 1), q0, tone=0.12)
        prongs.append((n, e, ax))
        T.fx("glow", tip + UP * 0.05, 0.3, e)
    # two low jaws in front, reaching for the target
    jaws = []
    for i, sx in enumerate((-1, 1)):
        a = sx * 40
        d = outward(a)
        n, ax = hinge(T, f"jaw{i}", d * 0.32 + UP * (KZ + 0.12), a, "crown")
        sp = Spine([d * 0.30 + UP * (KZ + 0.11), d * 0.46 + UP * (KZ + 0.15), d * 0.56 + V(0, 0.06, KZ + 0.26), d * 0.59 + V(0, 0.14, KZ + 0.38), d * 0.57 + V(0, 0.22, KZ + 0.48)],
                   [0.065, 0.07, 0.058, 0.038, 0.004], 7, side=np.cross(d, UP))
        plain(K("gold", n), sp.mesh(sec, flat=(1.0, 0.85), smooth=0.4), tone=0.12)
        jaws.append((n, ax))
    conjure(T, "crown", 0.0, 0.2, 180)

    # sparks circling the orb
    sparks = []
    for i in range(4):
        path = orbit(H.c, OR + 0.10, i * 90 + 20, 1, z=(0.14, -0.06, 0.06, -0.12)[i], bob=0.05, nb=3, ph=i / 4, tilt=(18, -22, 18, -22)[i])
        c = path(0)[0]
        if not FREE:
            path = crackle(H.c, c, i)
        m = Mote(T, f"spark{i}", c, path)
        o = norm((c - H.c) * [1, 1, 0]); X = np.cross(UP, o)
        K("light", m.n).add(zigzag(c - X * 0.14 - UP * 0.06, c + X * 0.14 + UP * 0.07, 5, 0.045, 0.02, rng), k=(0.2, 0))
        sparks.append(m)
        conjure(T, m.n, 0.08, 0.1)

    def climb(i, u):
        n, g, ax, L = coils[i]
        return ax * L * u, (1 - 0.3 * u) * min(1, u * 6, (1 - u) * 6)

    def live(p, t):
        for i, (n, g, ax, L) in enumerate(coils):
            u = (t * 2 + i * 0.25) % 1.0
            off, s = climb(i, u)
            p.move(g, *off); p.scale(g, max(TINY, s * 0.95))
        for i, (n, e, ax) in enumerate(prongs):
            p.turn(e, ax, 3 * (wave(t, 0.25 * i, 2) - wave(0, 0.25 * i, 2)))
            p.turn(n, ax, 1.5 * wave(t, 0.5 * (i % 2)))
    idle(T, live)

    # ---- the shot: overload. Charge climbs the coils and the prongs close
    # in on the orb, which swells and shudders in their grip until it surges
    # up out of its cradle and discharges. Spent, it sinks back as the
    # prongs rattle home.
    S = Spell(T, 1.5, 0.5)

    @S.on
    def shoot(p, t):
        spread = bump(t, 0, S.w(0.14), S.w(0.32))
        ch = S.wind(t, 0.1, 0.8, 1.2, 0.3)
        tr = S.tremble(t, 0.25)
        # the surge begins in the last moments of the windup, so that the
        # bolt leaves from the orb at the top of its leap
        surge = fall(t, S.w(0.72), S.h, 1.5) * (1 - seg(t, S.r(0.22), S.r(0.7)))
        surge = surge + 0.12 * bump(t, S.h, S.r(0.08), S.r(0.3))
        fl = S.flash(t, 0.45)
        spent = bump(t, S.r(0.4), S.r(0.65), S.r(1.0))
        for i, (n, g, ax, L) in enumerate(coils):
            pump = math.sin(TAU * (t / S.h * 2.5 - i * 0.25)) * ch
            p.move(n, *(ax * (0.035 * pump + 0.06 * S.kick(t, 0.1 + 0.02 * i, 0.14 + 0.02 * i, 0.5, 3))))
            p.scale(n, 1 + 0.07 * max(pump, 0) + 0.1 * fl)
            j = p.i(g)
            if t < S.h:
                off, s = climb(i, (t / S.h * 3 + i * 0.25) % 1.0)
                w_ = seg(t, 0, S.w(0.15))
            else:
                off, s = climb(i, lin(t, S.h, S.r(0.25)))
                w_ = 1 - seg(t, S.r(0.6), S.r(1.0))
            p.T[j] = lerp(p.T[j], off, w_)
            p.S[j] = max(TINY, lerp(p.S[j], max(TINY, s * 1.15), w_))
        jit = V(shake(t, 19), shake(t, 23, 2), shake(t, 17, 4)) * 0.025 * tr
        grip = ch * (1 - min(surge, 1))
        off = jit + V(0, -0.04 * grip + 0.30 * surge - 0.06 * spent, -0.04 * spread - 0.03 * grip + 0.36 * surge - 0.07 * spent)
        sc = 1 - 0.08 * spread + 0.18 * ch + 0.05 * shake(t, 13) * tr + 0.12 * surge + 0.22 * fl - 0.22 * spent
        H.pose(p, *off, 0, 0, S.whirl(t, 1), sc)
        c = H.c + off
        p.rot("crown", -4 * grip + 6 * S.kick(t, 0.1, 0.18, 0.7, 2))
        for i, (n, e, ax) in enumerate(prongs):
            dl = 0.05 * i
            clamp = seg(t, S.w(0.12 + dl), S.w(0.55 + dl)) * (1 - seg(t, S.w(0.74), S.h + S.f))
            curl = seg(t, S.w(0.25 + dl), S.w(0.65 + dl)) * (1 - seg(t, S.w(0.72), S.h))
            p.turn(n, ax, 6 * spread - 14 * clamp + 14 * S.kick(t, 0.1 + dl * 0.5, 0.22 + dl, 0.75 + dl, 3.0))
            p.turn(e, ax, 10 * spread - 24 * curl + 4 * shake(t, 15, i * 2) * tr + 18 * S.kick(t, 0.14 + dl * 0.5, 0.26 + dl, 0.85 + dl, 3.0))
        for i, (n, ax) in enumerate(jaws):
            clamp = seg(t, S.w(0.25), S.w(0.65)) * (1 - seg(t, S.w(0.7), S.h + S.f))
            p.turn(n, ax, 10 * spread - 24 * clamp + 3 * shake(t, 14, i * 3) * tr + 28 * S.kick(t, 0.1, 0.2, 0.7, 3.0))
        for i, m in enumerate(sparks):
            rel = m.p0 - H.c
            R_ = rotm(0, 0, S.whirl(t, 2, 0.5, 1.6))
            k = 1 + 0.15 * ch + 0.1 * surge + 0.65 * S.loose(t, 0.14, 0.22, 0.8)
            m.set(p, c + R_ @ rel * k, R_, (1 + 0.4 * ch + 0.6 * fl) * (1 - 0.7 * spent))
    return finish(T, K, S, cuts=[0.56, CZ - 0.03, KZ + 0.08], split=2, seed=11)


def build(level):
    return [altar, hut, spire, frost, storm][level]()
