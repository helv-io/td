"""War Banner: standards that rally the towers around them, each with its
own crew and flourish. Three tiers, then the Royal Standard and the Treasury."""
from kit.tw_banner import *


def build(level):
    return (field_pennant, war_drums, grand_banner, royal_standard, treasury)[level]()


# ---------------------------------------------------------------- tier 1
def field_pennant():
    """A horn blower beside a lone pennant draws breath and sounds the call."""
    T = Standard("banner-0", dur=1.6, lead=0.48)
    H, S = T.hit, T.at_s
    post = [grime(0.22, 0.28)]
    K = Kit(T, SAND, post)
    st = K("stone")
    O = (0, 0)
    cobble_ring(st, O, 0.42, 0.0, 0.1, 12, 0.16, a0=10)
    cobble_ring(st, O, 0.34, 0.08, 0.09, 10, 0.14, a0=25, tone=0.03)
    Z = 0.165
    core = revolve([(0.39, 0.0), (0.39, 0.09), (0.31, 0.09), (0.31, Z), (0.0, Z)], 14)
    surface(T, core, lambda t: flagstones(t, SAND, 8, 1.0), post, texel=0.8)

    # the pole stands toward the back left and rocks in its socket
    px, py = 0.13, -0.1
    foot = V(px, py, Z)
    cobble_ring(st, (px, py), 0.13, Z - 0.01, 0.07, 6, 0.08, bev=0.02, tone=0.05, jit=0.004)
    T.bone("pole", "root", foot, foot + UP)
    T.pin("pole", "own")
    wd, gd, rp = K("pole", "pole"), K("gold", "pole"), K("rope", "pole")
    TOP = 1.70
    r0, r1 = 0.052, 0.042
    A_ = lambda z: V(px, py, z)
    pole(wd, A_(Z), A_(TOP), r0, r1, seg=10, caps=(False, False))
    rad = lambda z: lerp(r0, r1, (z - Z) / (TOP - Z))
    gd.add(hoopm(A_(Z + 0.09), r0, 0.04, 0.016, 10, fine=True))
    gd.add(hoopm(A_(0.95), rad(0.95), 0.035, 0.012, 10))
    spear(gd, A_(TOP), 1.05, seg=10)

    zt, h, L = 1.62, 0.58, 1.0
    d = norm(V(-1, -0.1, 0))
    for z in (zt - 0.02, zt - h / 2, zt - h + 0.02):
        rp.add(hoopm(A_(z), rad(z) * 0.95, 0.06, 0.02, 10, fine=True))
    C = pennant(T, "flag", A_(zt) + d * 0.05, d, L, h, "eagle", "swallow", RED, bones=4, cols=14, rows=8,
                droop=0.14, taper=0.12, cut=0.28, size=0.8, at=0.35, parent="pole", anchor=False, texel=1.5)
    fly_idle(C, amp=0.85, cycles=3, ph=0.15)
    C.furl(0.55, 80)
    T.fx("glow", C.mid, 0.9, C.bone_at(0.35))

    # the horn blower, one hand on the pole
    crew = Crew(T, 1.8)
    f = crew.fig("horn", (-0.1, 0.08, Z), yaw=-30, s=1.12, coat="#c82a20", trim="#f0b830", hat="kettle", tache="#7a4420", hair="#7a4420",
                 sleeve="#e0d0a8", legs="#5a4636", glove="#6a4428")
    T.pin("horn", "ground")
    give_horn(f, "hn", (-0.17, 0.0, 0.16), (-0.45, 1, 0.5), {"L": (0, 0.13, -0.05)}, 1.6)
    grip = A_(Z + 0.28) + norm(V(-0.23, 0.18, 0)) * 0.06
    blast = (H, S(0.6))
    act = track(f.base,
                (H * 0.4, dict(lean=-8, nod=-8, size=1.05)),
                (H - secs(0.08), dict(lean=-20, nod=-16, size=1.16, z=0.0, turn=10)),
                (H + secs(0.08), dict(lean=10, nod=-24, size=1.05, turn=-8, z=0.05), "s"),
                (blast[1], dict(lean=-2, nod=-28, size=0.98, turn=-18, z=0.0)),
                (S(0.76), dict(lean=-8, nod=-14, size=1.06, turn=0, z=0.09, hn=(-0.22, 0.06, 0.36), hnd=(-0.4, 0.3, 1)), "s"),
                (S(0.94), dict(z=0.0, lean=0, size=1.0), "f"),
                (1.0, None))

    def act2(t):
        k = act(t)
        on = env(t, H, H + secs(0.05), blast[1] - secs(0.1), blast[1])
        k["cock"] += 6 * osc(t, 9) * on
        k["size"] += 0.03 * osc(t, 7) * on
        return k

    def fix(k, t, clock):
        k["R"] = f.to_body(k, grip)
        if t is not None:
            w = env(t, 0.02, H * 0.6, blast[1], blast[1] + secs(0.14))
            on = env(t, H, H + secs(0.05), blast[1] - secs(0.1), blast[1])
            blow(f, "hn", k, w, (-0.15, 1, 0.2 + 0.4 * on + 0.08 * osc(t, 5) * on))
            k["hns"] = 1 + 0.2 * on * (0.7 + 0.3 * osc(t, 6))
    f.live(idle=lambda k, t: k.update(hn=k["hn"] + V(0, 0, 0.012 * wave(t, 0, 2))), act=act2, fix=fix, calm=1.0)
    crew.emit()

    # the blast fills the pennant
    side = np.cross(UP, d)
    T.add_move(lambda p, t: p.turn("pole", side, 0.5 * wave(t, 0.2)))

    def gust(t, u, o):
        g = secs(0.1 * u)
        w, b = windup(t, g), burst(t, g, 0.5, 0.98)
        return (-25 * w * u + (16 + 44 * u) * osc(t, 3.5, -u * 1.1) * b + 15 * u * after(t, secs(0.6), 2),
                -(20 + 22 * u) * w + (26 + 6 * u) * b + 16 * u * osc(t, 3, -u) * b,
                (8 + 22 * u) * osc(t, 3.2, -u * 0.8) * b)
    C.drive(gust)
    T.on_rally(lambda p, t: p.turn("pole", side, -2 * windup(t) + 3 * burst(t, 0, 0.1) + 2.5 * after(t, secs(0.1), 3)))
    T.cue("horn", H)
    T.cue("cheer", S(0.72))
    K.emit()
    return T.done(idle=4.0, cuts=[0.3], split=1, style="wood")


# ---------------------------------------------------------------- tier 2
def plinth(T, K, steps, C, pal, post, depth=0.14, size=0.26, texel=0.8):
    """Rectangular steps (x0, x1, y0, y1, z0, z1) rimmed with fitted blocks."""
    st = K("stone")
    core = []
    for i, (x0, x1, y0, y1, z0, z1) in enumerate(steps):
        step_ring(st, x0, x1, y0, y1, z0 - (0.01 if i else 0), z1, depth, size, 0.024, tone=0.02 * i, gap=0.006, jit=0.004)
        core.append(slabm(x0 + 0.015, x1 - 0.015, y0 + 0.015, y1 - 0.015, z0, z1 - 0.006, 0.0))
    surface(T, join(core), walls(C, pal, paving(C, pal, 1.02), gap=0.008, bev=0.026), post, ao=0.8, texel=texel)


def cradle(K, c, axis, R, L, z):
    """A timber wedge that beds a tilted drum."""
    c, axis = V(c), norm(axis)
    b = c - axis * L * 0.45
    fwd = norm(V(axis[0], axis[1], 0))
    X = np.cross(fwd, UP)
    # side view of the wedge: tall under the raised edge
    slope = math.hypot(axis[0], axis[1]) / axis[2]
    r = R * 0.8
    top = lambda s: max(0.02, b[2] - z - s * slope + 0.01)
    o = [(-r, -0.01), (r, -0.01), (r, top(r)), (-r, top(-r))]
    M = np.stack([fwd, UP, X], 1)
    w = R * 1.3
    K("wood").add(prism(o, w, 0.012, 0.012, back=True, z0=-w / 2, skip=(0,)), M, (b[0], b[1], z), k=(-0.1,))


def war_drums():
    """A drummer between two war drums beats out the call to arms."""
    T = Standard("banner-1", dur=1.8, lead=0.48)
    H, S = T.hit, T.at_s
    post = [grime(0.28, 0.25)]
    K = Kit(T, SAND, post)
    st = K("stone"); st.texel = 0.85
    C1 = ashlar(0.18, 0.26, 4)
    Z = 0.26
    plinth(T, K, [(-0.58, 0.58, -0.46, 0.48, 0.0, 0.13), (-0.5, 0.5, -0.39, 0.36, 0.13, Z)], C1, SAND, post, size=0.28)

    py = -0.24
    TOP = 2.02
    T.bone("pole", "root", (0, py, Z), (0, py, 1.2))
    T.pin("pole", "own")
    st.add(revolve([(0.12, Z - 0.01), (0.12, Z + 0.05), (0.1, Z + 0.07), (0.05, Z + 0.07)], 8, a0=22.5, flat=True), None, (0, py, 0), k=(0.05,))
    staff(K, (0, py, Z + 0.05), (0, py, TOP), 0.05, 0.04, "pole", seg=8, bands=(0.03, 0.95), tip=1.0)
    bz, by = 1.84, py + 0.08
    W, Hh = 0.76, 0.96
    X = crossbar(K, (0, by, bz), (0, 1, 0), 0.44, 0.032, "pole", tabs=(-0.35, 0.35), tabw=0.05)
    K.stuff("tab", lambda: Batch(flat_painter(BLUE, 0.55), ao=0.5))
    for u in (-0.14, 0.14):
        K("tab", "pole").add(hoopm(V(0, by, bz) + X * u, 0.028, 0.065, 0.014, 6, X))
    rp = K("rope", "pole")
    for s in (-1, 1):
        pole(rp, (0, py + 0.03, TOP - 0.05), (s * 0.26, by, bz + 0.02), 0.01, seg=4, caps=(False, False))
    rp.add(hoopm((0, py, bz), 0.042, 0.08, 0.018, 8))
    C = banner(T, "flag", (0, by + 0.012, bz - 0.02), (0, 1, 0), W, Hh, "lion", "quad", 0.17, BLUE, bones=4, chains=2,
               sub=2, rows=11, size=0.98, at=0.42, parent="pole", anchor=False, texel=2.0, seed=1)
    hang_idle(C, amp=1.0, lean=3.0, back_=0.35)
    C.furl(0.5, 75)
    T.fx("glow", C.mid, 1.1, C.bone_at(0.42))

    # rhythm: one great stroke, a roll, and a last double stroke
    beats = [(H, "B"), (S(0.22), "R"), (S(0.38), "L"), (S(0.54), "R"), (S(0.82), "B")]
    crew = Crew(T)
    f = crew.fig("drum", (0, 0.0, Z), yaw=0, s=1.08, coat="#2a50c0", coat2="#ece4d0", quarter=False, trim="#e8b030", hat="shako",
                 hatc="#2a50c0", plume="#e03a2a", sleeve="#2a50c0", legs="#e0d8c8", tache="#5a3418", hair="#5a3418")
    heads = []
    for i, s in enumerate((1, -1)):
        c = V(s * 0.31, 0.14, Z + 0.13)
        ax = norm(V(-s * 0.4, -0.2, 1))
        nm = f"dr{i}"
        hd = war_drum(T, K, nm, c, ax, 0.16, 0.2, pivot=(c[0], c[1], Z), seg=12)
        T.pin(nm, (c[0], c[1], Z))
        cradle(K, c, ax, 0.16, 0.2, Z)
        mine = [b for b, w in beats if w in ("B", "RL"[i])]
        thump(T, nm, mine, 0.035, 0.13, (0, 1, 0), 7 * s)
        heads.append(hd + V(-s * 0.01, 0.0, 0))
    idle, act, fix = drummer(f, heads, beats, L=0.17, head="#f4ecd8", r=0.055)
    f.live(idle, act, fix, calm=1.0)
    crew.emit()

    big = [H, S(0.8)]
    pump(C, big, 1.5)
    pump(C, [b for b, w in beats if w != "B"], 0.6)
    billow(C, 0.55, hold=0.6, flare=1.2)

    def rock(p, t):
        k = sum(beat(t, b, 0.3) for b in big)
        p.rot("pole", pitch=-2 * windup(t) + 3 * k, roll=1.5 * sum((1 if w == "R" else -1) * beat(t, b, 0.2) for b, w in beats if w != "B"))
    T.on_rally(rock)
    T.cue("drum", H)
    K.emit()
    return T.done(idle=4.0, cuts=[0.4], split=1, style="wood")


# ---------------------------------------------------------------- tier 3
def grand_banner():
    """A herald proclaims the charge over a war drum while the eagle spreads
    its wings and the braziers flare."""
    T = Standard("banner-2", dur=2.0, lead=0.5)
    H, S = T.hit, T.at_s
    cy = -0.2
    fires = [V(s * 0.43, -0.15, 0.74) for s in (1, -1)]
    warm = glow_spots([(f + UP * 0.25, 0.6) for f in fires], strength=0.5)
    post = [grime(0.35, 0.25), warm]
    K = Kit(T, KEEP, post)
    st = K("stone"); st.texel = 0.8
    C1 = ashlar(0.14, 0.25, 7)
    wall = walls(C1, KEEP, paving(C1, KEEP, 1.03), gap=0.008, bev=0.026, cracks=0.1, var=1.1)
    shell = []

    # footing: a broad cross with steps up the front
    Z = 0.22
    shell.append(terrace(rrect(0.65, 0.56, 0.12, 0, 0.0), 0, 0.11, 0.02, rrect(0.57, 0.48, 0.09, 0, -0.01)))
    shell.append(terrace(rrect(0.59, 0.5, 0.1, 0, -0.01), 0.11, Z, 0.02))
    # a low step before the shield
    blocks_row(st, (0.2, 0.16), (-0.2, 0.16), Z - 0.005, Z + 0.07, 0.15, 2, 0.02, 0.006, tone=0.04)

    # pedestal
    PZ = 0.86
    PX, PY = 0.27, 0.19
    ped = rrect(PX, PY, 0, 0, cy)
    shell.append(stack(ped, [(-0.035, Z), (-0.035, Z + 0.1), (0, Z + 0.135), (0, PZ - 0.1), (-0.04, PZ - 0.07), (-0.04, PZ - 0.02), (-0.02, PZ)]))
    quoins(st, 0, cy, PX, PY, Z + 0.135, PZ - 0.1, 3, 0.13, 0.085)
    fy = cy + PY
    escutcheon(T, K, (0, fy + 0.005, 0.6), (0, 1, 0), 0.25, 0.28, "lion", texel=1.6)

    # pier
    TZ = 2.02
    shell.append(stack(rrect(0.2, 0.14, 0.035, 0, cy), [(0, PZ), (0.015, 1.3)], top=False))
    shell.append(stack(rrect(0.184, 0.124, 0.035, 0, cy), [(0, 1.3), (0.012, 1.7), (-0.03, 1.74), (-0.03, 1.8), (-0.005, 1.82), (0.04, 1.82), (0.045, TZ - 0.07), (0.025, TZ - 0.055), (0.025, TZ - 0.015), (0.04, TZ)]))
    for sx in (-1, 1):
        for sy in (-1, 1):
            stone(st, (sx * 0.185, cy + sy * 0.125, PZ + 0.08), (0.1, 0.1, 0.16), bev=0.02, cheap=True, tone=0.04)
    proud(st, (0.19, cy, 0), RIGHT, [(-0.03, 1.15, 0.14, 0.11), (0.03, 1.52, 0.13, 0.1)], 0.02)
    proud(st, (-0.19, cy, 0), LEFT, [(0.03, 1.2, 0.14, 0.11), (-0.03, 1.55, 0.13, 0.1)], 0.02)
    proud(st, (0, cy - PY, 0), BACK, [(-0.08, 0.48, 0.17, 0.11), (0.09, 0.64, 0.15, 0.11)], 0.02)
    shell_out(T, shell, wall, post + [shade_under(1.72, 0.15, 0.25), shade_under(PZ - 0.09, 0.12, 0.2)], texel=0.75, ao=0.65)
    T.core((-0.34, -0.6), (0.34, 0.1))

    # grand banner
    bz, by = 1.9, cy + 0.2
    T.bone("flag", "root", (0, by, bz), (0, by, bz - 0.3))
    T.pin("flag", "core")
    crossbar(K, (0, by, bz), (0, 1, 0), 0.4, 0.032, "flag", tabs=(-0.31, -0.15, 0.15, 0.31), tabw=0.055)
    medallion(K, (0, by + 0.03, bz + 0.01), (0, 1, 0), 0.085, "flag", seg=8)
    timber(K("wood", "flag"), (0, cy + 0.05, bz), (0, by, bz), 0.12, 0.045, cheap=True, tone=-0.1)
    C = banner(T, "flag", (0, by + 0.012, bz - 0.025), (0, 1, 0), 0.66, 1.02, "lion", "triple", 0.17, RED, bones=4, chains=2,
               sub=2, rows=10, size=1.05, at=0.43, sag=0.03, parent="flag", anchor=False, texel=2.2, seed=3)
    hang_idle(C, amp=0.9, lean=4.0, back_=0.15)
    C.furl(0.55, 75)
    T.fx("glow", C.mid, 1.2, C.bone_at(0.43))

    ry, rz = cy - 0.19, 1.76
    T.bone("rear", "root", (0, ry, rz), (0, ry, rz - 0.3))
    T.pin("rear", "core")
    crossbar(K, (0, ry, rz), (0, -1, 0), 0.25, 0.022, "rear", stuff="gold", seg=5)
    timber(K("wood", "rear"), (0, cy - 0.12, rz), (0, ry, rz), 0.2, 0.035, cheap=True, tone=-0.1)
    R_ = banner(T, "rear", (0, ry - 0.01, rz - 0.015), (0, -1, 0), 0.44, 0.8, "eagle", "swallow", 0.2, RED, bones=3, sub=2, rows=6,
                size=0.72, at=0.4, parent="rear", anchor=False, texel=1.0, seed=5)
    hang_idle(R_, amp=0.8, ph=0.4, lean=4.0, back_=0.15)
    R_.furl(0.55)

    K("gold").add(slabm(-0.11, 0.11, cy - 0.09, cy + 0.1, TZ, TZ + 0.035, 0.012), k=(-0.12,))
    E = eagle(T, K, (0, cy, TZ + 0.03), 1.15)
    T.pin("eagle", "core")

    # ---- crew on the wings
    crew = Crew(T, 1.8)
    beats = [(H, "B"), (S(0.25), "R"), (S(0.4), "L"), (S(0.55), "R"), (S(0.85), "B")]
    shout = S(0.12)
    dm = crew.fig("dm", (-0.36, 0.07, Z), yaw=8, s=0.98, coat="#c02a20", trim="#e8b030", hat="kettle", beard="#6a3c1c", hair="#6a3c1c",
                  sleeve="#e0d0b0", legs="#4a3a30", belly=1.1, glove="#6a4428")
    dc = dm.W((0, 0.26, 0)) + UP * 0.1
    dax = norm(dm.Wd((0, -0.3, 1)))
    hd = war_drum(T, K, "dr", dc, dax, 0.14, 0.17, pivot=(dc[0], dc[1], Z), hoop="brass")
    thump(T, "dr", [b for b, _ in beats], 0.03, 0.12, (1, 0, 0), 6)
    idle, act, fix = drummer(dm, [hd + dm.Wd((0.07, 0.0, 0)), hd + dm.Wd((-0.07, 0.0, 0))], beats, L=0.18, head="#f0e4c8", r=0.05)
    dm.live(idle, act, fix, calm=1.0, pop=0.66)

    hr = crew.fig("hr", (0.36, 0.24, Z), yaw=10, s=1.02, coat="#f0e6cc", coat2="#c8261e", trim="#e8a828", hat="beret", hatc="#2a3c8a",
                  plume="#fff6e0", sleeve="#2a3c8a", legs="#2a3c8a", cape="#2a3c8a", tache="#4a2a14", hair="#4a2a14")
    give_scroll(hr, "sc", (-0.21, 0.12, 0.27), (-0.3, 1, 0.35), {"L": (0.09, -0.01, -0.02)}, w=0.17, h=0.2)
    give_baton(hr, "bt", "R", (0.18, 0.08, 0.2), (0.25, 0.4, 1), 0.26)
    for b in ("dr", "dm", "hr"):
        T.pin(b, "ground")
    hact = track(hr.base,
                 (H * 0.5, dict(sc=(-0.12, 0.18, 0.33), scd=(0, 1, 0.5), nod=10, look=-15, lean=4)),
                 (shout - secs(0.1), dict(lean=-10, nod=-10, look=0, size=1.1, bt=(0.16, -0.04, 0.22), btd=(0.3, -0.5, 1), turn=15)),
                 (shout + secs(0.08), dict(lean=-12, nod=-25, size=1.06, z=0.1, turn=-10, bt=(0.2, 0.08, 0.46), btd=(0.35, 0.25, 1), bts=1.4,
                                           sc=(-0.24, 0.12, 0.4), scd=(-0.4, 1, 0.2), scs=1.35), "s"),
                 (shout + secs(0.25), dict(z=0.0, lean=6, nod=-15), "f"),
                 (S(0.6), dict(lean=-4, nod=-20, bt=(0.24, 0.1, 0.42), btd=(0.7, 0.3, 1), turn=10)),
                 (S(0.85), dict(lean=-10, nod=-22, z=0.06, bt=(0.18, 0.1, 0.48), btd=(0.2, 0.3, 1), turn=-5), "s"),
                 (S(1.1), dict(z=0.0, lean=0, size=1.0)),
                 (1.0, None))
    hr.live(idle=lambda k, t: k.update(nod=k["nod"] + 4, look=k["look"] - 8, bt=k["bt"] + V(0, 0, 0.02 * max(0.0, wave(t, 0.3, 2)))), act=hact, calm=1.0, pop=0.7)
    crew.emit()

    # ---- the monument answers
    big = [H, S(0.85)]
    billow(C, 1.1, lag=secs(0.08), hold=0.6, flare=1.2, lift=0.8)
    pump(C, big, 0.8)
    billow(R_, 0.9, lag=secs(0.15), hold=0.5)

    @T.on_rally
    def soar(p, t):
        w, b, b2 = windup(t), burst(t, secs(0.1), 0.75), burst(t, secs(0.17), 0.7)
        bt, bt2 = osc(t - secs(0.15), 2.2) * b, osc(t - secs(0.22), 2.2) * b2
        E.flap(p, lift=-25 * w + 12 * b + 24 * bt, fwd=-30 * w + 25 * b + 15 * bt, bend=-30 * w + 8 * b2 + 25 * bt2, grow=1 - 0.15 * w + 0.3 * b)
        p.rot(E.body, pitch=14 * w - 10 * b)
        p.move(E.body, z=-0.015 * w + 0.03 * b)
        p.rot(E.head, pitch=15 * w - 30 * b, yaw=-E.look * 0.8 * b)

    for i, s in enumerate((1, -1)):
        x, y = s * 0.49, -0.38
        pillar(st, (x, y, Z), 0.15, 0.3, foot=0.012)
        sb = side_banner(T, K, f"side{i}", (x, y, Z + 0.3), norm(V(s * 0.3, 1, 0)), 1.12, 0.27, 0.58, "lion", RED, ph=0.3 + 0.4 * i, size=1.1, at=0.4, ride="own", bold=0.02, texel=1.8)
        billow(sb, 1.0, lag=secs(0.15 + 0.08 * i), hold=0.5, side=s)
        T.on_rally(lambda p, t, sb=sb, s=s, i=i: p.rot(sb.staff, roll=s * (-3 * windup(t) + 10 * burst(t, secs(0.12 + 0.08 * i), 0.5) + 4 * after(t, secs(0.2), 3))))
        f = fires[i]
        pillar(st, (f[0], f[1], Z), 0.16, f[2] - Z, cap=0.06, over_=0.035, foot=0.025)
        brazier(T, K, f"fl{i}", f, 0.125, ph=0.37 * i, flare=lambda t, i=i: -0.3 * windup(t) + burst(t, secs(0.1 + 0.1 * i), 0.5))
    T.cue("drum", H)
    T.cue("cheer", shout)
    K.emit()
    return T.done(idle=4.0, cuts=[0.3, 0.88, 1.3], split=2, style="stone")


# ---------------------------------------------------------------- Royal Standard
def royal_standard():
    """Two trumpeters sound a fanfare, the royal guard salutes with his
    sword and a sunburst opens behind the crowned eagle."""
    T = Standard("banner-3", dur=2.2, lead=0.5)
    H, S = T.hit, T.at_s
    post = [grime(0.25, 0.12, "#7a6c70")]
    K = Kit(T, MARBLE, post)
    K.stuff("stone", lambda: Batch(marble_painter(), ao=0.8, seed=3, gloss=0.25, texel=0.75))
    st, gd = K("stone"), K("gold")
    cy = -0.3
    Z1, Z2, Z3 = 0.12, 0.28, 0.46

    def inlay(t):
        g, e = stripe(np.abs(t.x) - 0.17, 0.028)
        on = (t.y > cy + 0.12) & (np.abs(t.x) < 0.25)
        return np.where(on, g, 0), np.where(on, e, -1)
    C1 = ashlar(0.22, 0.36, 11, jitter=0.2)
    mp = marble(C1, MARBLE, inlay)
    o1 = chamfer(cross_plan(0.67, 0, 0.3, 0.45, 0, -0.04, 0.66, 0.56), 0.1)
    o2 = chamfer(cross_plan(0.62, 0, 0.27, 0.4, 0, -0.04, 0.3, 0.52), 0.07)
    o3 = rrect(0.27, 0.33, 0.0, 0, -0.2)
    shell = [terrace(o1, 0, Z1, 0.018), terrace(o2, Z1, Z2, 0.018)]
    shell.append(terrace(o3, Z2, Z3, 0.018))
    shell += stairs(3, -0.25, 0.25, 0.24, 0.56, Z1, Z2 + 0.06, 0.014, 0.0)
    shell.append(slabm(-0.25, 0.25, 0.12, 0.24, Z2 - 0.01, Z3 - 0.06, 0.014, skip="b"))
    shell_out(T, shell, mp, post, texel=0.75, gloss=0.25)
    moulding(gd, o1, Z1 - 0.05, 0.035)
    moulding(gd, o2, Z2 - 0.055, 0.04)
    moulding(gd, o3, Z3 - 0.06, 0.045, 0.014)
    T.core((-0.3, -0.6), (0.3, 0.15))

    # gilded column rising from a marble socle
    socle = rrect(0.16, 0.14, 0.04, 0, cy)
    st.add(stack(socle, [(0, Z3), (0, Z3 + 0.14), (0.03, Z3 + 0.18), (0.03, Z3 + 0.3), (0.005, Z3 + 0.32), (0.005, Z3 + 0.35), (0.025, Z3 + 0.37)]))
    moulding(gd, inset(socle, 0.03), Z3 + 0.24, 0.05, 0.012)
    for sx in (-1, 1):
        pillar(st, (sx * 0.2, cy + 0.06, Z3), 0.1, 0.2, cap=0.04, over_=0.012)
        knob(gd, (sx * 0.2, cy + 0.06, Z3 + 0.23), 0.04, 6)
    z0 = Z3 + 0.37
    gd.add(revolve([(0.12, 0), (0.12, 0.03), (0.09, 0.06), (0.065, 0.13)], 10, hard=50), None, (0, cy, z0))
    TOP = 2.0

    def flutes(t):
        a = np.arctan2(t.x, t.y - cy)
        return ramp3(AURUM, 0.45 + 0.2 * np.cos(a * 10) + 0.1 * (t.z - 1.3) + (fbm(t.p, 14, 2, 2) - 0.5) * 0.3)
    surface(T, join([revolve([(0.065, z0 + 0.13), (0.058, 1.3)], 10, c=(0, cy, 0)), revolve([(0.057, 1.3), (0.055, TOP - 0.14)], 10, c=(0, cy, 0))]),
            flutes, gloss=0.5, metal=0.3, ao=0.7, texel=0.7)
    gd.add(hoopm((0, cy, 1.3), 0.058, 0.07, 0.022, 10))
    gd.add(revolve([(0.055, -0.15), (0.08, -0.13), (0.07, -0.1), (0.13, 0.0)], 10, hard=50), None, (0, cy, TOP))
    gd.add(revolve([(0.13, 0.0), (0.155, 0.02), (0.145, 0.05), (0, 0.05)], 10, hard=60), None, (0, cy, TOP), k=(-0.1,))
    crown3d(T, K, (0, cy, TOP + 0.045), 0.13, 0.15, seg=10)
    E = eagle(T, K, (0, cy, TOP + 0.1), 1.12, legs=False, span=0.37)
    T.pin("eagle", "core")

    # sunburst hidden in the crown until the fanfare
    sc_ = V(0, cy - 0.16, TOP + 0.3)
    T.bone("rays", "root", sc_, sc_ + UP * 0.2)
    T.pin("rays", "core")
    surface(T, sunburst(sc_, 0.16, 0.78, 16, 0.85, 0.02, alt=0.62), lambda t: ramp3(("#f0b030", "#e89a20", "#d87810"), t.u), glow=0.9, gloss=0, bone="rays", ao=0, texel=0.4)
    hidden(T, "rays", lambda t: back(lin(t, H, H + secs(0.35)), 1.5) * (1 - seg(t, S(1.1), S(1.5))))
    T.on_rally(lambda p, t: p.rot("rays", roll=90 * lin(t, H, S(1.5)) * (t < S(1.5))))

    # the standard
    bz, by = 1.86, cy + 0.16
    T.bone("flag", "root", (0, by, bz), (0, by, bz - 0.3))
    T.pin("flag", "core")
    crossbar(K, (0, by, bz), (0, 1, 0), 0.42, 0.032, "flag", tabs=(-0.33, -0.15, 0.15, 0.33), tabw=0.055)
    medallion(K, (0, by + 0.03, bz + 0.01), (0, 1, 0), 0.09, "flag", seg=8)
    pole(K("gold", "flag"), (0, cy, bz), (0, by, bz), 0.035, seg=6, caps=(False, False))
    K("gold", "flag").add(hoopm((0, cy, bz), 0.058, 0.08, 0.02, 8))
    C = banner(T, "flag", (0, by + 0.012, bz - 0.025), (0, 1, 0), 0.7, 0.9, "crown", "triple", 0.18, ROYAL, bones=4, chains=2,
               sub=2, rows=10, size=0.76, at=0.44, sag=0.03, parent="flag", anchor=False, texel=2.2, seed=4, inner=True, border=0.07)
    hang_idle(C, amp=0.9, lean=4.0, back_=0.3)
    C.furl(0.55, 75)
    T.fx("glow", C.mid, 1.5, C.bone_at(0.42))

    # ---- crew
    crew = Crew(T, 1.4)
    notes = [H, S(0.22), S(0.44), S(0.7)]
    end = S(1.25)

    # royal guard before the column
    g = crew.fig("gd", (0, -0.01, Z3), yaw=0, s=1.02, coat="#2448c8", trim="#f0b42c", hat="helm", mail=True, pads=GILT, cape="#c02030",
                 plume="#f4f0e8", emblem="crown", glove="#8a8c98", sleeve="#7c8090", legs="#6c7080", boots="#50545e")
    give_sword(g, "sw", "R", (0.2, 0.1, 0.2), (0.3, 0.35, 1), (0, 1, 0), 0.34)
    give_shield(g, "sh", "L", (-0.15, 0.1, 0.2), (-0.6, 1, 0.05))
    gact = track(g.base,
                 (H - secs(0.1), dict(sw=(0.05, 0.17, 0.24), swd=(0, 0.05, 1), swu=(0, 1, 0), nod=12, lean=6, size=0.97)),
                 (H + secs(0.12), dict(sw=(0.22, 0.1, 0.44), swd=(0.45, 0.3, 1), swu=(0, 1, 0), sws=1.35, nod=-22, lean=-10, size=1.06, z=0.05,
                                       sh=(-0.2, 0.1, 0.26), shd=(-0.8, 1, 0.2)), "b"),
                 (S(0.4), dict(z=0.0, lean=-6)),
                 (S(0.7), dict(sw=(0.2, 0.16, 0.4), swd=(0.3, 0.8, 0.8), lean=4, nod=-10)),
                 (S(0.85), dict(sw=(0.22, 0.1, 0.45), swd=(0.5, 0.2, 1), lean=-12, nod=-24, z=0.06), "s"),
                 (end, dict(z=0.0, size=1.02)),
                 (1.0, None))
    g.live(act=gact, calm=1.0, pop=0.72)
    T.pin("gd", "core")

    for i, s in enumerate((1, -1)):
        # trumpeter on each wing
        tp = crew.fig(f"tp{i}", (s * 0.45, 0.0, Z2), yaw=s * 30, s=0.96, coat="#2448c8", coat2="#f4f0e8", quarter=False, trim="#f0b42c",
                      hat="cap", hatc="#2448c8", plume="#e83a3a", sleeve="#2448c8", legs="#f0ece4", hair=("#c88a30", "#5a3418")[i], skin=SKINS[2 - 2 * i])
        # carried in the outer hand
        o_, i_ = ("R", "L") if s > 0 else ("L", "R")
        give_trumpet(tp, "tr", (s * 0.17, 0.02, 0.13), (s * 0.25, 0.8, 0.75), {o_: (0, 0.09, 0), i_: (0, 0.14, 0)}, L=0.42, flag=ROYAL)
        tp.base["tr" + i_] = 0.0
        d0 = secs(0.0 if i == 0 else 0.22)
        tact = track(tp.base,
                     (H * 0.7 + d0, {"lean": -14, "nod": -10, "size": 1.1, "tr" + i_: 1.0}),
                     (H + d0 + secs(0.1), dict(lean=-6, nod=-24, size=1.05, z=0.03, trs=1.15), "s"),
                     (end - secs(0.1), dict(lean=-10, nod=-28, z=0.0, trs=1.15)),
                     (1.0, None))

        def tact2(t, tact=tact, i=i):
            k = tact(t)
            b = sum(beat(t, n, 0.2) for n in notes)
            k["nod"] -= 8 * b; k["z"] += 0.02 * b; k["trs"] += 0.08 * b
            k["turn"] += (12 if i else -12) * osc(t, 0.8) * env(t, H, H + 0.1, end - 0.1, end)
            return k

        def tfix(k, t, clock, tp=tp, d0=d0):
            if t is not None:
                w = env(t, 0.02 + d0 * 0.5, H * 0.75 + d0, end - secs(0.1), end + secs(0.2))
                b = sum(beat(t, n, 0.2) for n in notes)
                blow(tp, "tr", k, w, (0, 1, 0.45 + 0.25 * b + 0.2 * seg(t, S(0.6), S(0.8))))
        tp.live(act=tact2, fix=tfix, calm=1.0, pop=0.62 + 0.05 * i)
        T.pin(tp.body, "ground")

        # side standard and drum
        x, y = s * 0.5, -0.3
        pillar(st, (x, y, Z2), 0.15, 0.24, foot=0.012)
        sb = side_banner(T, K, f"side{i}", (x, y, Z2 + 0.24), norm(V(s * 0.35, 1, 0)), 1.15, 0.26, 0.58, "shield", ROYAL, ph=0.3 + 0.4 * i,
                         size=0.72, at=0.38, bold=0.0, ride="own", bar="gold")
        billow(sb, 1.0, lag=secs(0.1 + 0.2 * i), hold=0.8, side=s)
        T.on_rally(lambda p, t, sb=sb, s=s: p.rot(sb.staff, roll=s * (8 * burst(t, secs(0.1), 0.8))))
        dc = V(s * 0.47, 0.24, Z2)
        field_drum(T, K, f"dr{i}", dc, 0.105, 0.17)
        T.pin(f"dr{i}", "ground")
        thump(T, f"dr{i}", notes[i::2] + [S(0.7)] * (i == 0), 0.04, 0.12, (0, 1, 0), 6 * s)
    crew.emit()

    # the standard rises on its column and streams
    def rise(p, t):
        k = -0.03 * windup(t) + 0.1 * burst(t, 0, 0.9)
        p.move("flag", z=k)
    T.on_rally(rise)

    def stream(t, u, o):
        g_ = secs(0.12 * u)
        w, b = windup(t, g_), burst(t, g_, 0.85)
        return (-8 * w + (14 - 6 * u) * b + (4 + 12 * u) * osc(t, 2.5, -u - 0.25 * o) * b,
                o * (6 + 12 * u) * b + 8 * u * osc(t, 1.2, -u * 0.5) * b, 8 * u * osc(t, 1.5, -u) * b)
    C.drive(stream)
    pump(C, notes, 0.35)

    @T.on_rally
    def crown_up(p, t):
        w, b, b2 = windup(t), burst(t, 0, 0.9), burst(t, secs(0.1), 0.85)
        E.flap(p, lift=-20 * w + 6 * b + 10 * osc(t, 1.5) * b, fwd=-20 * w + 8 * b, bend=-25 * w + 12 * b2 + 12 * osc(t, 1.5, -0.2) * b2,
               grow=1 - 0.1 * w + 0.3 * b)
        p.move(E.body, z=0.12 * b)
        p.rot(E.body, pitch=-8 * b, yaw=360 * ease(lin(t, H, S(0.45))))
        p.rot(E.head, pitch=-25 * b, yaw=-E.look * 0.7 * b)
    T.cue("horn", H)
    T.cue("drum", S(0.22))
    T.cue("cheer", S(0.8))
    K.emit()
    return T.done(idle=4.0, cuts=[0.3, 0.8, 1.3], split=2, style="stone")


# ---------------------------------------------------------------- Treasury
def treasury():
    """The treasurer scoops up a double handful of gold and flings it high.
    The vault answers with a fountain of its own, the dome jumps on its
    seat and the strongbox chomps."""
    T = Standard("banner-4", dur=2.2, lead=0.5)
    H, S = T.hit, T.at_s
    rng = np.random.default_rng(7)
    cx, cy = 0.12, -0.18          # middle of the vault
    HW = 0.35
    WZ = 0.74                    # top of the walls
    x0, x1, y0, y1 = cx - HW, cx + HW, cy - HW, cy + HW
    DW, DH = 0.38, 0.56
    warm = glow_spots([((cx, y1 + 0.12, 0.3), 0.55)], "#ffb040", 0.45)
    post = [grime(0.25, 0.2), warm]
    K = Kit(T, VAULT, post)
    st, gd = K("stone"), K("gold")
    st.texel = 0.8
    C1 = ashlar(0.15, 0.25, 21, jitter=0.25)
    wall = walls(C1, VAULT, paving(C1, VAULT, 1.03), gap=0.007, bev=0.024, cracks=0.08, var=0.8)

    # ---- vault
    shell = [arch_wall(x0, x1, 0, WZ, DW, DH, None, 8, y1, cx), wallbox(x0, x1, y0, y1, 0, WZ, "blr", cell=0.8)]
    shell_out(T, shell, wall, post + [shade_under(WZ, 0.14, 0.3)], texel=0.85, ao=0.6)
    # footing course along the walls
    for a, b_ in (((x0 + 0.1, y0 - 0.03), (x1 - 0.1, y0 - 0.03)), ((x1 + 0.03, y0 + 0.1), (x1 + 0.03, y1 - 0.1)), ((x0 - 0.03, y1 - 0.1), (x0 - 0.03, y0 + 0.1))):
        blocks_row(st, a, b_, 0, 0.12, 0.05, 2, 0.015, 0.006, 0.003, tone=-0.03)
    # cornice of heavy blocks
    RZ = WZ + 0.13
    co = HW + 0.035
    shell_out(T, [stack(rrect(co, co, 0, cx, cy), [(0.035, WZ - 0.03), (0.0, WZ), (0, RZ - 0.02), (0.02, RZ)], bottom=False)], wall, post, texel=0.8, ao=0.6)
    for s in (-1, 1):
        blocks_row(st, (cx + 0.22 * s, cy + s * (co + 0.012)), (cx - 0.22 * s, cy + s * (co + 0.012)), WZ + 0.005, RZ - 0.005, 0.06, 2, 0.015, 0.006, 0.003, tone=0.04)
        blocks_row(st, (cx + s * (co + 0.012), cy - 0.22 * s), (cx + s * (co + 0.012), cy + 0.22 * s), WZ + 0.005, RZ - 0.005, 0.06, 2, 0.015, 0.006, 0.003, tone=0.04)

    deep = 0.42
    tun = arch_tunnel(DW, DH, y1 - deep, y1, None, 8, 0, cx)
    endw = flatpoly(arch_pts(DW, DH, 8), 0).xf(FRONT, (cx, y1 - deep, 0))

    def inside(t):
        s_, z_ = t.y * 1.0 + t.x * 0.3, t.z
        c = masonry(C1, s_, z_, t.p, VAULT, gap=0.007, bev=0.02, cracks=0)
        lit = 0.25 + 0.6 * (1 - sstep(0.25, 0.6, t.z)) + 0.25 * sstep(y1 - deep, y1, t.y)
        return c * lit[:, None] * np.array([1.25, 0.85, 0.45])
    surface(T, join([tun, endw]), inside, glow=0.25, texel=0.5, ao=0.3)
    voussoirs(st, (cx, y1 - 0.005, 0), FRONT, DW, DH, thick=0.085, depth=0.04, n=7, jambs=3, bev=0.014, cheap=True)

    # corner piers with gilt bands and finials
    for sx in (-1, 1):
        for sy in (-1, 1):
            px, py = cx + sx * (HW - 0.055), cy + sy * (HW - 0.055)
            hide = ("-z", "-x" if sx > 0 else "+x", "-y" if sy > 0 else "+y")
            o = rrect(0.085, 0.085, 0, px, py)
            sk = (0 if sy > 0 else 2, 3 if sx > 0 else 1)
            st.add(stack(o, [(-0.018, 0), (-0.018, 0.17), (0, 0.19)], top=False, skip=sk), k=(0.0,))
            gd.add(stack(o, [(0.0, 0.19), (-0.012, 0.2), (-0.012, 0.235), (0.0, 0.245)], top=False, skip=sk))
            n = 3
            hh = (WZ - 0.03 - 0.245) / n
            for j in range(n):
                stone(st, (px, py, 0.245 + hh * (j + 0.5)), (0.17, 0.17, hh - 0.006), bev=0.014, cheap=True, tone=0.05, hide=hide)
            st.add(stack(rrect(0.1, 0.1, 0, px + sx * 0.01, py + sy * 0.01), [(-0.0, WZ - 0.04), (0, RZ + 0.015), (0.016, RZ + 0.03)], bottom=True), k=(0.07,))
            fx, fy = px + sx * 0.01, py + sy * 0.01
            gd.add(slabm(fx - 0.06, fx + 0.06, fy - 0.06, fy + 0.06, RZ + 0.025, RZ + 0.065, 0.012), k=(-0.1,))
            spear(gd, (fx, fy, RZ + 0.08), 0.8, seg=6)
            stud(gd, (px, py + sy * 0.085, WZ - 0.11), (0, sy, 0), 0.025)
    crest(T, K, (cx, y1 + 0.035, DH + 0.15), (0, 1, 0), 0.17, 0.25)
    for M, o in ((LEFT, V(x0, cy, 0.47)), (RIGHT, V(x1, cy, 0.47)), (BACK, V(cx, y0, 0.47))):
        barred(K, o, M)
        proud(st, (o[0], o[1], 0), M, [(-0.12, 0.25, 0.14, 0.1), (0.13, 0.62, 0.12, 0.09)], 0.018)
    T.core((x0 - 0.12, y0 - 0.12), (x1 + 0.12, y1 + 0.12))

    # ---- door swung open on the viewer's left
    hinge = V(cx + DW / 2 + 0.03, y1 + 0.07, 0.02)
    vault_door(T, K, "door", hinge, DW, DH - 0.02, 112)
    T.pin("door", ("core", 0.5))

    # ---- dome on a bone of its own, so that it can jump
    T.bone("dome", "root", (cx, cy, RZ), (cx, cy, RZ + 0.3))
    T.pin("dome", "core")
    dz = dome(T, K, (cx, cy, RZ), 0.315, 0.31, 10, "dome")
    PT = dz + 0.55
    T.bone("mast", "dome", (cx, cy, dz - 0.02), (cx, cy, PT))
    staff(K, (cx, cy, dz - 0.02), (cx, cy, PT), 0.028, 0.022, "mast", "gold", seg=6, tip=1.6)
    C = pennant(T, "flag", (cx - 0.02, cy, PT - 0.03), (-1, -0.1, 0), 0.78, 0.34, None, "streamer", CRIMSON, bones=4, cols=12, rows=4,
                droop=0.08, border=0.0, parent="mast", anchor=False, texel=1.2, depth=1.3, tone=0.08)
    fly_idle(C, 1.1, cycles=3)
    C.furl(0.6, 80)
    T.fx("glow", C.mid, 0.8, C.bone_at(0.35))

    # ---- the hoard pouring from the door
    chc = V(-0.51, -0.12, 0.0)
    trp = V(-0.38, 0.4, 0.0)

    def hoard(x, y):
        u = x - cx
        v = y - y1                      # < 0 inside the vault
        out = np.clip(v / 0.5, 0, 1.2)
        mid = -0.06 * out
        half = DW / 2 + 0.01 + 0.17 * np.clip(out, 0, 1) ** 0.7
        top = np.interp(v, [-0.45, -0.2, 0.0, 0.15, 0.3, 0.45, 0.55], [0.4, 0.35, 0.26, 0.17, 0.09, 0.03, -0.05])
        a = np.abs(u - mid) / half
        k = np.clip(v / 0.12, 0, 1)
        inner = 1 - 0.3 * np.minimum(a, 1) ** 2
        outer = np.where(a < 1, np.maximum(1 - a * a, 0) ** 0.8, (1 - a) * 0.5)
        h = top * (inner * (1 - k) + outer * k)
        h = np.where((v < 0) & (np.abs(u) > DW / 2 + 0.03), -0.1, h)
        h = smax(h, blob2(x, y, chc[0] + 0.03, chc[1] + 0.02, 0.26, 0.32, 0.08, 0.8))
        h = smax(h, blob2(x, y, -0.3, 0.12, 0.2, 0.2, 0.07, 0.8))
        h = smax(h, blob2(x, y, -0.2, 0.3, 0.16, 0.16, 0.13, 0.9))
        h = smax(h, blob2(x, y, x1 + 0.03, cy - 0.02, 0.15, 0.3, 0.13, 1.0))
        h = smax(h, blob2(x, y, cx - 0.08, y0 - 0.03, 0.3, 0.14, 0.12, 1.0))
        lump = 0.012 * np.sin(x * 23 + y * 9) * np.sin(y * 19 - x * 7) + 0.01 * np.sin(x * 11 - y * 13)
        h = h + lump * np.clip(h * 12, 0.3, 1)
        # keep the treasurer's footing low and everything within bounds
        dt = np.hypot(x - trp[0], y - trp[1])
        h = np.minimum(h, -0.02 + np.maximum(dt - 0.09, 0) * 1.0)
        return np.minimum(h, (0.75 - np.hypot(x, y)) * 1.2)
    under = lambda Q: (Q[:, 0] > x0 + 0.03) & (Q[:, 0] < x1 - 0.03) & (Q[:, 1] > y0 + 0.03) & (Q[:, 1] < y1 - 0.03) & ((np.abs(Q[:, 0] - cx) > DW / 2 + 0.04) | (Q[:, 1] < y1 - deep))
    sp = carpet(hoard, -0.8, 0.8, -0.8, 0.8, 0.064, drop=lambda Q: under(Q) | (np.hypot(Q[:, 0], Q[:, 1]) > 0.76))
    hz = lambda x, y: float(max(0.0, hoard(np.array([x]), np.array([y]))[0]))
    T.bone("hoard", "root", (cx, y1, 0.0), (cx, y1, 0.3))
    T.bone("hoardb", "root", (cx, y1, 0.0), (cx, y1, 0.3))
    T.pin("hoard", "ground"); T.pin("hoardb", "ground")
    T.pop("hoard", 0.4, 0.75, 0.0); T.pop("hoardb", 0.4, 0.75, 0.0)
    T.pop("chest", 0.5, 0.8, 0.08)

    def hw_(Q):
        w = sstep(0.05, 0.3, Q[:, 2]) * (1 - sstep(0.25, 0.4, np.abs(Q[:, 0] - cx)))
        return {"hoard": w + 1e-4, "hoardb": 1 - w}
    heap(T, sp, 0.048, 3, hw_, 1.3, 0.04)
    cm = coin_mat()
    inchest = lambda q: math.hypot(q[0] - chc[0], q[1] - chc[1]) < 0.2
    invault = lambda q: x0 - 0.03 < q[0] < x1 + 0.03 and y0 - 0.03 < q[1] < y1 + 0.02 and abs(q[0] - cx) > DW / 2 - 0.02
    loose = strew(sp, 16, 0.046, rng, keep=lambda q: q[1] > y1 - 0.2 and not inchest(q) and not invault(q) and q[2] > 0.02 and math.hypot(q[0], q[1]) < 0.72 and np.hypot(q[0] - trp[0], q[1] - trp[1]) > 0.12)
    T.add(join(loose), hw_, cm, texel=1.0, ao=0.2)
    T.fx("coins", (cx, y1 + 0.15, hz(cx, y1 + 0.15) + 0.08), 1.2, "hoardb")

    clear = lambda q: not (x0 - 0.08 < q[0] < x1 + 0.08 and y0 - 0.08 < q[1] < y1 + 0.08) and not inchest(q) and np.hypot(q[0] - trp[0], q[1] - trp[1]) > 0.13 and math.hypot(q[0], q[1]) < 0.75
    ground = rim_coins(hoard, -0.8, 0.8, -0.8, 0.8, 22, 0.045, rng, clear)
    tries = 0
    while len(ground) < 32 and tries < 400:
        tries += 1
        a = rng.uniform(-math.pi, math.pi) if len(ground) > 28 else rng.uniform(-1.8, 1.4)
        r = rng.uniform(0.5, 0.75)
        q = V(math.sin(a) * r, math.cos(a) * r, 0.014)
        if x0 - 0.08 < q[0] < x1 + 0.08 and y0 - 0.08 < q[1] < y1 + 0.08 or hz(q[0], q[1]) > 0.0 or inchest(q):
            continue
        if np.hypot(q[0] - trp[0], q[1] - trp[1]) < 0.14:
            continue
        ground.append(coin(q, norm(V(rng.normal(0, 0.1), rng.normal(0, 0.1), 1)), 0.042, 0.016, 6, (rng.normal(), rng.normal(), 0), whole=False))
    T.add(join(ground), "root", cm, texel=0.9, ao=0.2)

    # ---- open chest on the viewer's right
    T.bone("chest", "root", chc, chc + UP * 0.2)
    T.pin("chest", "ground")
    ctop, CM = chest(T, K, "lid", chc, 55, 0.38, 0.25, 0.2, 100, seed=2, bone="chest")

    # stacks of coin that hop in turn
    stacks = [((-0.62, 0.2), 0.18), ((-0.68, 0.12), 0.12), ((-0.56, 0.27), 0.1), ((0.4, 0.56), 0.14), ((0.48, 0.5), 0.09), ((-0.2, 0.66), 0.1), ((-0.42, -0.5), 0.15)]
    for i, ((sx, sy), sh) in enumerate(stacks):
        nm = f"stk{i}"
        z = hz(sx, sy) - 0.01
        T.bone(nm, "root", (sx, sy, z), (sx, sy, z + sh))
        T.pin(nm, "ground"); T.pop(nm, 0.5 + 0.03 * i, 0.75 + 0.03 * i, 0.08)
        surface(T, coin_stack((sx, sy, z), 0.048, sh, 8, rng), stack_paint, bone=nm, texel=1.0, ao=0.3, **COINF)
        t0 = S(0.15 + 0.08 * i)
        T.on_rally(lambda p, t, nm=nm, t0=t0, i=i: (p.move(nm, z=0.16 * arc(t, t0, t0 + secs(0.32)) + 0.05 * arc(t, t0 + secs(0.32), t0 + secs(0.5))),
                                                    p.rot(nm, roll=12 * bounce(t, t0 + secs(0.32), min(1, t0 + secs(0.8)), 2))))

    # ---- the treasurer
    crew = Crew(T, 1.7)
    tr = crew.fig("tr", trp, yaw=5, s=1.08, coat="#2e8a4a", trim="#f0b42c", hat="beret", hatc="#8a2a7a", plume="#f4e8c8",
                  beard="#cfc6bc", hair="#cfc6bc", skin=SKINS[1], belly=1.25, sleeve="#8a2a7a", legs="#4a3040")
    T.pin("tr", "ground")
    purse(tr, (-0.13, 0.04, 0.13), 1.0)
    # one coin to flip while waiting
    put = tr.prop("cn", (0.17, 0.12, 0.27), (0, 1, 0), (0, 0, 1), {"R": (0, 0, -0.04)})
    put(coin((0, 0, 0.01), (0, 0, 1), 0.05, 0.016, 8, (0, -1, 0)), coin_dye, True)
    # and a double handful for the toss
    put = tr.prop("gold", (0, 0.17, 0.2), (0, 1, 0), (0, 0, 1), {"R": (0.08, 0, -0.01), "L": (-0.08, 0, -0.01)})
    put(lathe_m([(0.05, -0.04), (0.1, 0.0), (0.07, 0.045), (0.0, 0.07)], 7, cap0=True), lambda q, n, uv, t: coin_col(0.4 + 0.35 * t.n[:, 2] + (noise(t.p, 50, 1) - 0.5) * 1.0), True)
    for a in range(4):
        ca, sa = math.cos(a * 1.7), math.sin(a * 1.7)
        put(coin((0.05 * ca, 0.05 * sa, 0.05), norm((ca * 0.7, sa * 0.7, 1)), 0.04, 0.014, 6, (ca, sa, 0), whole=False), coin_dye, True)
    tr.base.update(golds=0.01, goldR=0.0, goldL=0.0, cnR=0.0, R=V(0.17, 0.12, 0.23), L=V(-0.16, 0.08, 0.17))

    def flip_(k, ang):
        ang = ang + 0.9
        k["cnu"] = V(0, math.sin(ang), math.cos(ang)); k["cnd"] = V(0, math.cos(ang), -math.sin(ang))
    flip_(tr.base, 0.0)

    def tidle(k, t):
        # flips the coin twice a loop
        u = (t * 2) % 1
        fl = lin(u, 0.15, 0.6)
        up = 4 * fl * (1 - fl)
        dip = bump(u, 0.0, 0.1, 0.18) + bump(u, 0.58, 0.66, 0.8)
        k["R"] = k["R"] + V(0, 0, -0.03 * dip + 0.03 * bump(u, 0.12, 0.2, 0.4))
        k["cn"] = k["R"] + V(0, 0, 0.06 + 0.3 * up)
        flip_(k, TAU * 3 * fl)
        k["nod"] -= 18 * up; k["look"] += 12

    reach = 55      # turn toward the hoard
    tact = track(tr.base,
                 (secs(0.1), dict(cns=0.01, turn=reach * 0.6, lean=8, nod=10)),
                 (secs(0.22), dict(turn=reach, lean=26, nod=14, gold=(0, 0.22, 0.1), golds=1.2, goldR=1.0, goldL=1.0, size=0.95, y=0.04)),
                 (H - secs(0.1), dict(turn=15, lean=14, nod=0, gold=(0, 0.22, 0.14), golds=1.6, size=0.88, y=0.0)),
                 (H, dict(turn=0, lean=-4, nod=-15, gold=(0, 0.2, 0.36), golds=1.6, size=1.08, z=0.05), "i"),
                 (H + secs(0.14), dict(turn=-8, lean=-16, nod=-28, gold=(0, 0.14, 0.55), golds=0.01, goldR=0.0, goldL=0.0, R=(0.24, 0.06, 0.48), L=(-0.24, 0.06, 0.48), z=0.15, size=1.1), "s"),
                 (S(0.36), dict(z=0.0, size=0.95, lean=-8, R=(0.26, 0.06, 0.4), L=(-0.26, 0.06, 0.4)), "f"),
                 (S(0.54), dict(z=0.09, size=1.05, turn=20, tilt=8, R=(0.22, 0.06, 0.5), L=(-0.27, 0.08, 0.36)), "s"),
                 (S(0.72), dict(z=0.0, size=0.96, tilt=0), "f"),
                 (S(0.9), dict(z=0.09, size=1.05, turn=-20, tilt=-8, R=(0.27, 0.08, 0.36), L=(-0.22, 0.06, 0.5)), "s"),
                 (S(1.08), dict(z=0.0, size=1.0, tilt=0, turn=0, lean=-6, nod=-18), "f"),
                 (S(1.45), dict(lean=0, nod=0, R=(0.17, 0.12, 0.23), L=(-0.16, 0.08, 0.17), cns=1.0)),
                 (1.0, None))

    def tact2(t):
        k = tact(t)
        k["cn"] = V(k["R"]) + V(0, 0, 0.04)
        return k
    tr.live(idle=tidle, act=tact2, calm=1.0)
    crew.emit()

    # ---- the fountain from his hands
    src = tr.W((0, 0.2, 0.45)) + UP * 0.08
    land = [(-0.05, 0.75), (0.3, 0.65), (0.45, 0.35), (-0.8, 0.35), (-0.75, -0.15), (0.1, 0.4), (-0.5, 0.7), (0.65, 0.5), (-0.95, 0.1)]
    for i, (lx, ly) in enumerate(land):
        dst = V(lx, ly, hz(lx, ly) + 0.03)
        shower(T, f"fly{i}", src, dst, H + secs(0.025 * (i % 5)), secs(0.8 + 0.12 * (i % 3)), 0.7 + 0.2 * ((i * 2) % 4) / 1.5, 0.068, 2 + i % 2, seed=i, spread=2.2)
    # and a second from the vault
    mouth_ = V(cx, y1 + 0.05, 0.26)
    gush = S(0.4)
    for i, (lx, ly) in enumerate(((0.0, 0.72), (0.35, 0.62), (-0.15, 0.68), (0.6, 0.35), (0.15, 0.5))):
        dst = V(lx, ly, hz(lx, ly) + 0.03)
        shower(T, f"gush{i}", mouth_, dst, gush + secs(0.05 * i), secs(0.7 + 0.06 * (i % 3)), 0.75 + 0.2 * (i % 2), 0.068, 2, seed=20 + i, spread=2.2)
    for i, (q, t0) in enumerate(((ctop, 0.2), (ctop + V(0.06, 0.04, -0.01), 0.6))):
        hopper(T, f"hop{i}", q, (0.2, 0.3, 1), 0.055, S(t0), 0.45 + 0.1 * i, (0, 0.05, 0), 2, dur=secs(0.55), spin=(1, 0.5 * i, 0.2))
        T.pin(f"hop{i}", "ground"); T.pop(f"hop{i}", 0.5, 0.8, 0.08)
    sparkle(T, "sp0", ctop + UP * 0.12, 0.1, [S(0.25), S(0.8)], 0.0)
    sparkle(T, "sp1", (cx + 0.05, y1 + 0.12, 0.36), 0.12, [S(0.05), gush], 0.2)
    sparkle(T, "sp2", (cx + 0.15, cy + 0.3, RZ + 0.3), 0.12, [S(0.3), S(1.0)], -0.25)
    sparkle(T, "sp3", src + V(0.15, 0, 0.85), 0.1, [S(0.35)], None)
    for b in ("sp0", "sp1", "sp2", "sp3"):
        T.pin(b, "ground")

    @T.on_rally
    def rattle(p, t):
        w, b = windup(t), burst(t, 0, 0.5)
        g2 = beat(t, gush, 0.4)
        p.scale("hoard", 1 - 0.08 * w + 0.12 * b + 0.25 * g2 + 0.06 * after(t, secs(0.1), 3))
        p.move("hoard", y=0.05 * g2)
        # the lid gapes and chomps
        ax = CM[:, 0]
        p.turn("lid", ax, -45 * w + 20 * b - 55 * (beat(t, S(0.5), 0.12) + beat(t, S(1.2), 0.15)))
        k = beat(t, H, 0.25) + beat(t, S(0.55), 0.25)
        p.move("chest", z=0.07 * k); p.scale("chest", 1 + 0.1 * k)
        p.rot("door", yaw=30 * w - 18 * burst(t, secs(0.05), 0.4) + 10 * after(t, secs(0.2), 2.5))
        # the dome jumps like a lid on a boiling pot
        j = arc(t, gush - secs(0.05), gush + secs(0.35))
        j2 = arc(t, gush + secs(0.35), gush + secs(0.55))
        p.move("dome", z=0.1 * j + 0.03 * j2)
        p.scale("dome", 1 - 0.04 * w + 0.06 * beat(t, H, 0.3) + 0.05 * j)
        p.rot("dome", roll=6 * j * osc(t, 3), pitch=4 * bounce(t, gush + secs(0.35), 0.98, 2))
        p.rot("mast", roll=6 * after(t, 0, 3) + 6 * bounce(t, gush, 0.98, 3))
    T.add_move(lambda p, t: p.rot("door", yaw=1.5 * wave(t, 0.3)))
    fly_snap(C, 1.2, hold=0.8)
    T.cue("coins", H)
    K.emit()
    return T.done(idle=4.0, cuts=[0.2, WZ - 0.06], split=2, style="stone")
