"""The alchemist's towers: a cauldron under a timber roof, a domed brick
furnace, a tiled distillery, and the two specializations, the Plague Works
and Greek Fire. Each is worked by its own crew and has its own way of
lobbing flasks."""
from kit import *
from kit.scenery import *
from kit.tower import back, TINY
from kit import tw_alchemist as K
from kit.tw_alchemist import (Works, Figure, Act, track, rattle, live, perform, carry, aimrot, arc_, yaw_to, pop, grow, brew_paint, dome_,
                              band_, hoop_, front, extrude, limb_, blob_, shot_flask, reload, FIRE, VENOM, AZURE, PLUM, COPPER, BRASS,
                              VERDI, OAK)


def build(level):
    return (hearth_cauldron, furnace, distillery, plague_works, greek_fire)[level]()


def still_(p, t):
    pass


def firebed(W, c, z, r, n=10, logs=3, bone="root"):
    """A ring of stones around glowing coals."""
    st, wd = W.b("stone", bone), W.b("wood", bone)
    c = V(c[0], c[1], 0)
    course(st, c, r, z - 0.01, 0.055, n, depth=0.06, bev=0.016, a0=10, jit=0.005, back=True, tone=-0.12)
    W.put(revolve([(r - 0.04, z), (r * 0.6, z + 0.03), (0, z + 0.045)], 12, c=c, hard=80), K.ember_painter(FIRE, 30, 0.5), bone,
          lit=False, glow=0.9, gloss=0, ao=0, texel=0.9, tag="coals")
    for i in range(7):
        W.add("ember", dome_(0.032 + 0.01 * (i % 2), 5, 1, 0.8), bone, rotm(0, 0, i * 40), polar(i * 51 + 12, r * 0.68, z + 0.01, c))
    for i in range(logs):
        a = 15 + i * 360 / logs
        pole(wd, polar(a, r * 0.8, z + 0.035, c), polar(a + 150, r * 0.4, z + 0.07, c), 0.022, 0.018, 5, (True, False), tone=-0.3)
    W.light(c + V(0, 0, z + 0.08), r * 1.6)


def canopy(W, z, px, py, yb, yf, zb, zf, hw, nb=9, bone="root", cx=0.0):
    """A lean-to plank roof on two braced posts."""
    st, wd = W.b("stone", bone), W.b("wood", bone)
    rz = lambda y: lerp(zb, zf, (y - yb) / (yf - yb))
    for s in (-1, 1):
        x = cx + s * px
        top = rz(py) - 0.04
        timber(wd, (x, py, z - 0.01), (x, py, top), 0.08, 0.08, bev=0.016)
        stone(st, (x, py, z + 0.035), (0.13, 0.13, 0.09), bev=0.015, cheap=True)
        W.add("iron", cbox((0.046, 0.046, 0.02), hide=("-z", "+z")), o=(x, py, z + 0.2), bone=bone)
        timber(wd, (x, py, top - 0.2), (x - s * 0.16, py, top - 0.06), 0.045, 0.045, cheap=True, side=(0, 1, 0), tone=-0.05)
        timber(wd, (x, py, top - 0.18), (x, yf - 0.04, rz(yf - 0.04) - 0.05), 0.045, 0.045, cheap=True, side=(1, 0, 0), tone=-0.05)
        timber(wd, (x, yb - 0.03, rz(yb - 0.03) - 0.04), (x, yf + 0.04, rz(yf + 0.04) - 0.04), 0.06, 0.06, caps=(True, True), tone=-0.04)
        W.add("wood", cbox((0.05, 0.05, 0.035), 0.012, ("-z",), edges=False), o=(x, py, rz(py) + 0.035), tone=0.08, bone=bone)
    timber(wd, (cx - px - 0.1, py, rz(py) - 0.085), (cx + px + 0.1, py, rz(py) - 0.085), 0.065, 0.07, caps=(True, True))
    for y in (yf - 0.03, yb + 0.04):
        timber(wd, (cx - hw - 0.01, y, rz(y) - 0.035), (cx + hw + 0.01, y, rz(y) - 0.035), 0.05, 0.05, caps=(True, True), cheap=True, tone=-0.06)
    for i in range(nb):
        x = cx + lerp(-hw, hw, (i + 0.5) / nb)
        e0, e1 = W.rng.uniform(-0.025, 0.025, 2)
        lift = 0.007 * (i % 2)
        a, b = yb - 0.01 + e0, yf + 0.02 + e1
        timber(wd, (x, a, rz(a) + lift), (x, b, rz(b) + lift), 2 * hw / nb - 0.002, 0.03, caps=(True, True), cheap=True, tone=0.06)
    return rz


def herbs(W, name, hp, s=1.0, parent="root"):
    """A bunch of drying herbs swinging from hp."""
    hp = V(hp)
    W.bone(name, hp, parent)
    if "herb" not in W.kinds:
        W.kind("herb", lambda t, L: ramp3(("#2a3010", "#4a5420", "#6e7430", "#9a9048"), 0.5 + 0.3 * L.up + (noise(t.p * [1, 1, 0.3], 90, 2) - 0.5) * 0.9), texel=0.8)
    pole(W.b("wood", name), hp + V(0, 0, 0.01), hp - V(0, 0, 0.05 * s), 0.008, seg=4, caps=(False, False))
    W.add("herb", revolve([(0.0, -0.19 * s), (0.042 * s, -0.16 * s), (0.036 * s, -0.1 * s), (0.013, -0.05 * s), (0.012, -0.035 * s)], 6, hard=80), name, o=hp)
    ph = W.rng.random()
    W.idle(lambda p, t: p.rot(name, 7 * wave(t, ph), 6 * wave(t, ph + 0.25)))
    W.react(lambda p, t: p.rot(name, 22 * rattle(t, 0.33, 0.95, 3, ph)))


# ====================================================================== 0
def hearth_cauldron():
    """One alchemist stirs the cauldron, scoops and hurls flasks by hand.
    Alchemist and cauldron share a round turntable before a timber shed."""
    W = Works("alchemist-0", seed=3)
    T = W.T
    W.glassware(AZURE, "b")
    W.glassware(PLUM, "p")
    st, wd = W.b("stone"), W.b("wood")
    W.post.append(grime(0.22, 0.25))
    O = (0, 0)
    DUR, HIT = 1.45, 0.33

    # ---- round stone footing
    W.footing(0.6, 0.055, 18, inner=0.46, proud=0.45)
    PR, PZ = 0.545, 0.15
    W.drum(O, [(PR - 0.01, 0.04), (PR - 0.012, PZ - 0.04)], 20, 0.08, 0.16)
    course(st, O, PR + 0.012, PZ - 0.06, 0.06, 16, depth=0.09, bev=0.018, a0=7, jit=0.005, gap=0.008, tone=0.04)
    W.put(revolve([(PR - 0.06, PZ - 0.006), (0, PZ - 0.006)], 18), lambda t: flagstones(t, W.pal, 8, 0.95), texel=0.7, tag="floor")
    G = PZ - 0.006

    # ---- timber shed at the back with a shelf of stores
    rz = canopy(W, G, 0.33, -0.36, -0.52, -0.10, 0.95, 1.06, 0.43, 8)
    herbs(W, "herbs", (0.14, -0.36, rz(-0.36) - 0.12), 0.6)
    # back boards and a shelf
    for i in range(5):
        x = lerp(-0.26, 0.26, i / 4)
        timber(wd, (x, -0.385, G), (x, -0.385, G + 0.34 + 0.03 * (i % 2)), 0.125, 0.03, side=(0, 1, 0), caps=(False, True), cheap=True, tone=-0.08)
    timber(wd, (-0.3, -0.34, G + 0.2), (0.3, -0.34, G + 0.2), 0.03, 0.1, side=(0, 1, 0), caps=(True, True), cheap=True, tone=0.05)
    W.flask((0.17, -0.335, G + 0.215), 0.045, 0.3, "b", neck=0.7, n=7, cheap=True)
    W.flask((0.04, -0.335, G + 0.215), 0.04, 0.3, "", neck=0.9, n=7, cheap=True)
    W.flask((-0.16, -0.335, G + 0.215), 0.045, 0.3, "p", neck=0.7, n=7, cheap=True)
    W.barrel((0.43, -0.17, G), 0.065, 0.16, 8)
    W.pot((-0.44, -0.15, G), 0.06, 0.14, n=8, ears=True, yaw=70)
    W.pot((-0.47, 0.0, G), 0.042, 0.09, n=7, cheap=True)

    # ---- turntable
    tc = V(0.02, 0.10, 0)
    Z = G + 0.035
    T.aim(tc + V(0, 0, Z))
    T.clearz = Z + 0.01
    S = "aim"
    deck(W, tc, 0.37, Z, S, 18, 0.045)

    cc = tc + V(-0.13, 0.07, 0)
    firebed(W, cc, Z, 0.2, 9, bone=S)
    CZ, CR, CH = Z + 0.07, 0.175, 0.18
    pot = W.bone("pot", cc + V(0, 0, CZ), S)
    lz, lr = W.cauldron(cc, CR, CH, CZ, n=16, bone=pot, handles=(-60, 120), legs=3, leg_h=0.08)
    W.pool("brew", cc + V(0, 0, lz), lr, n=14, bubbles=4, parent=pot)
    K.splash(W, "splash", cc + V(0, 0, lz), 0.12, pot)
    T.fx("glow", cc + V(0, 0, lz + 0.08), 0.7, pot)
    T.fx("fire", cc + V(0, 0.15, Z + 0.02), 0.6, S)
    T.fx("fire", cc + V(-0.14, -0.04, Z + 0.02), 0.5, S)
    W.flames("lick0", polar(-30, 0.14, Z + 0.02, cc), 0.1, 0.1, wall_frame(-30), n=3, parent=S)
    W.light(cc + V(0, 0, lz + 0.1), 0.4)

    A = tc + V(0.17, -0.06, Z)
    F = Figure(W, "al", A, yaw=0, parent=S, h=0.52, outfit="novice", legs=True, elbows="RL")
    thrower(W, F, cc + V(0, 0, lz), HIT, pot)
    return W.finish(still_, DUR, HIT, cues=dict(bubble=0.08, whoosh=0.29, load=0.84), idle=3.6, cuts=[0.16, 0.6], style="wood", seed=2)


def thrower(W, F, brew, HIT, pot):
    """Stirs with the left hand, holds a flask in the right; dips, winds up,
    hurls overhand, shakes a singed hand and fills another."""
    T = W.T
    S = F.parent
    A = F.o
    inward = norm((brew - A) * [1, 1, 0])
    side = norm(np.cross(inward, UP))
    face_in = (yaw_to(inward) - F.yaw + 180) % 360 - 180
    h = F.h

    fr = 0.07
    f0 = F.w((0.3, 0.2, 0.6))
    K.held(W, "flask", f0, fr, S)
    T.fx("muzzle", f0, 1.0, "flask")
    K.streak(W, "trail", f0, f0 + V(0, -0.3, -0.2), 0.04, S, bend=(0, -0.05, 0.06))

    def stir(p, g, tip):
        carry(p, "ladle", g, aimrot(d0, norm(tip - g), side, side))

    def stirred(p, tip):
        """Lay the ladle from the left hand down to its bowl."""
        g = F.at(p, "L")
        stir(p, g, g + norm(tip - g) * LL)

    def hold(p, s=1.0, lift=0.75):
        carry(p, "flask", F.at(p, "R") + V(0, 0, fr * lift), None, s)

    base = F.k(turn=face_in * 0.35, twist=face_in * 0.35, lean=10, nod=12, look=face_in * 0.1, R=(0.42, 0.08, 0.5), L=(-0.1, 0.25, 0.6))
    q = T.pose()
    F.pose(q, base)
    sh = q.where(F.body, F.w(F.arms["L"]["S"]))
    tip0 = brew - inward * 0.03 - V(0, 0, 0.01)
    grip0 = sh + norm((tip0 - sh) * [1, 1, 0]) * 0.2 * h + V(0, 0, 0.02 * h)
    grip0 = sh + norm(grip0 - sh) * 0.24 * h
    K.ladle(W, "ladle", grip0, tip0, S, over_=0.07)
    LL = np.linalg.norm(tip0 - grip0)
    F.props += ["flask", "ladle"]
    d0 = norm(tip0 - grip0)

    def idle_state(t):
        a = TAU * 2 * t
        circ = (inward * math.cos(a) + side * math.sin(a)) * 0.04
        k = dict(base)
        k["lean"] = base["lean"] + 4 * math.sin(a)
        k["side"] = 4 * math.cos(a)
        k["twist"] = base["twist"] + 6 * math.sin(a)
        ad = bump(t, 0.4, 0.55, 0.85)        # admires the flask
        k["look"] = base["look"] - 55 * ad
        k["nod"] = base["nod"] - 24 * ad
        k["R"] = base["R"] + V(0.0, 0.1, 0.2) * ad + V(0, 0, 0.025 * math.sin(a))
        return k, grip0 + circ * 0.5, tip0 + circ

    def idle(p, t):
        k, g, tip = idle_state(t)
        F.pose(p, k, {"L": (g, 1.0)})
        stirred(p, tip)
        hold(p)

    k0, g0, t0 = idle_state(0.0)
    k0 = dict(k0, gL=1.0, dip=0.0)
    dipw = brew - inward * 0.09 + side * 0.05 + V(0, 0, 0.05)
    w1 = HIT * 0.28
    act = Act(k0,
              (0.0, {}),
              # plunge the flask into the brew
              (w1, dict(turn=face_in * 0.75, twist=face_in * 0.35, lean=22, nod=10, look=0, dip=1.0, z=-0.02, R=(0.1, 0.4, 0.45))),
              # coil back
              (HIT * 0.7, dict(turn=-25, twist=-40, lean=-12, side=6, nod=-8, look=55, dip=0.0, z=0.0, y=-0.08, R=(0.46, -0.2, 0.86), gL=0.0, L=(-0.12, 0.34, 0.64)), "s"),
              (HIT * 0.82, dict(twist=-46, R=(0.46, -0.24, 0.88))),
              # whip through
              (HIT, dict(turn=10, twist=25, lean=22, side=-6, nod=-10, look=-30, y=0.08, z=0.08, R=(0.26, 0.26, 0.92), L=(-0.3, -0.12, 0.4)), "i"),
              (HIT + 0.09, dict(turn=15, twist=42, lean=30, nod=0, look=-45, y=0.1, z=0.0, R=(0.05, 0.42, 0.36), L=(-0.34, -0.2, 0.52)), "s"),
              (0.52, dict(lean=28, twist=34, R=(0.0, 0.34, 0.38))),
              # shake the singed hand
              (0.61, dict(turn=0, twist=0, lean=-8, side=0, nod=-5, look=-25, y=0.03, z=0.07, R=(0.38, 0.1, 0.72), L=(-0.3, 0.1, 0.4))),
              # draw a fresh flask from the belt and fill it
              (0.72, dict(turn=face_in * 0.5, twist=face_in * 0.25, lean=14, nod=20, look=0, y=0.0, z=0.0, R=(0.3, 0.05, 0.3), gL=1.0, L=k0["L"])),
              (0.82, dict(turn=face_in * 0.75, twist=face_in * 0.35, lean=22, nod=10, z=-0.02, dip=1.0, R=(0.1, 0.4, 0.45))),
              (1.0, k0))
    q = T.pose()
    F.pose(q, act(HIT))
    rel = F.at(q, "R") + V(0, 0, fr * 0.75)
    rest_g = t0 + norm(-inward * 0.7 - side * 0.8 + UP * 1.0) * LL

    def fire(p, t):
        k = act(t)
        free = 1 - k["gL"]
        k["R"] = k["R"] + V(0.07, 0, 0.05) * rattle(t, 0.56, 0.72, 4)
        F.pose(p, k, {"L": (g0, k["gL"]), "R": (dipw, k["dip"])})
        g = lerp(F.at(p, "L"), rest_g, free) + side * 0.03 * rattle(t, 0.2, 0.6, 3) * free
        stir(p, g, g + norm(t0 - g) * LL)
        if t < HIT:
            hold(p, 1.0 + 0.25 * bump(t, w1, HIT * 0.65, HIT), 0.75 - 0.9 * k["dip"])
        elif t < 0.70:
            carry(p, "flask", rel, None, TINY)
        else:
            hold(p, track(t, (0.70, 0.05), (0.76, 0.8, "o"), (0.82, 0.8), (0.92, 1.0, "o")), 0.75 - 0.9 * k["dip"])
        carry(p, "trail", rel + V(0, 0.16, 0.1) * lin(t, HIT, HIT + 0.12), None, pop(t, HIT - 0.03, HIT + 0.12, 0.3))
        p.scale("splash", max(pop(t, w1 - 0.02, w1 + 0.16), pop(t, 0.8, 0.97)))
        p.rot(pot, 4 * rattle(t, w1, 0.4, 4), 3 * rattle(t, 0.8, 1.0, 3))
    perform(W, idle, fire)


# ====================================================================== 1
def furnace():
    """A domed brick furnace crowned by a twin copper mortar. An assistant
    pumps the bellows, the gunner hauls the lever and is bowled over."""
    W = Works("alchemist-1", pal=K.BRICK, seed=5)
    T = W.T
    st = W.b("stone")
    W.post.append(grime(0.3, 0.25))
    DUR, HIT = 1.5, 0.32
    G = W.footing(0.63, 0.065, 18, inner=0.2, proud=0.25)

    c = V(-0.08, -0.08, 0)
    R0, R1, Z1 = 0.35, 0.325, 0.50
    rad = lambda z: float(lerp(R0, R1, np.clip((z - G) / (Z1 - G), 0, 1)))
    DA = 12
    door = polar(DA, R0 - 0.02, G + 0.03, c)
    W.post.append(K.soot(door + V(0, 0, 0.34), 0.14, 0.35))
    zm = 0.32
    C = W.drum(c, [(rad(G - 0.01), G - 0.01), (rad(zm), zm)], 18, 0.1, 0.17, seed=1)
    W.drum(c, [(rad(zm) + 0.0005, zm + 0.0005), (rad(Z1), Z1)], 18, 0.1, 0.17, seed=2, post=[shade_under(Z1, 0.12, 0.35)])
    W.drum(c, [(R1 - 0.01, Z1 - 0.03), (R1 + 0.045, Z1 - 0.005), (R1 + 0.05, Z1 + 0.05), (R1 + 0.032, Z1 + 0.068), (R1 - 0.06, Z1 + 0.068)], 18, 0.2, 0.14, seed=3)
    W.hearth(door, DA, w=0.21, h=0.27, depth=0.015, out=0.075, thick=0.07, n=5, jambs=1, fire=0.6, light=0.5)
    W.steps(door + outward(DA) * 0.1 - V(0, 0, 0.035), DA, 0.28, 1, 0.035, 0.07)
    T.fx("glow", door + outward(DA) * 0.14 + V(0, 0, 0.13), 0.6)
    for a, z in ((DA + 172, 0.36), (DA - 118, 0.40)):
        W.window(polar(a, rad(z), z, c), a, 0.06, 0.085, light=0.15)
    wall_tiles(st, C, c, C.R, 0.08, 0.32, d=0.022, chance=0.2, rad=rad, skip=lambda a, z, w, h: abs(adiff(a, DA)) < 42)

    # ---- copper dome shouldering up to a crown deck
    DZ = Z1 + 0.06
    dome = W.bone("dome", c + V(0, 0, DZ))
    DR, DH = 0.335, 0.36
    W.add("trim", hoop_(c, DR, DZ + 0.022, 0.05, 0.02, 18, under=False), dome, round_=True)
    prof = [(DR * math.cos(math.radians(a)), DZ + DH * math.sin(math.radians(a))) for a in (0, 16, 32, 47, 60)]
    W.put(revolve(prof, 18, c=c, hard=60), W.plate_paint(c, DR, DH, DZ, 12, COPPER, True, 2, 0.5, 0.2), dome,
          gloss=0.6, metal=0.5, texel=1.1, ao=0.6, tag="dome")
    W.rivets(c, DR - 0.004, DZ + 0.085, 12, 0.018, "trim", dome, a0=15, tilt=0.25)
    top = prof[-1][1]
    CZ = top + 0.07
    W.add("iron", revolve([(0.18, top - 0.03), (0.17, top + 0.0), (0.29, CZ - 0.025), (0.30, CZ - 0.005)], 16, hard=50), dome, o=c, round_=True)
    for i in range(6):
        a = i * 60 + 30
        timber(W.b("trim", dome), polar(a, 0.2, top - 0.06, c), polar(a, 0.285, CZ - 0.025, c), 0.03, cheap=True)

    # ---- chimney
    CA = -150
    ch = polar(CA, 0.40, 0, c)
    W.chimney(ch, G - 0.01, CZ - 0.06, 0.2, 0.15, yaw=-CA, split=0.5)

    # ---- big flasks
    for i, (a, dist, r, h) in enumerate(((-40, 0.47, 0.12, 0.05), (-88, 0.46, 0.1, 0.17))):
        p = polar(a, dist, G - 0.005, c)
        if h > 0.1:
            W.drum(p, [(r * 1.2, G - 0.01), (r * 1.12, G + h - 0.03)], 10, 0.07, 0.11, seed=8)
            W.add("iron", revolve([(r * 1.2, 0), (r * 1.15, 0.04), (r * 0.7, 0.05)], 10, hard=50), o=p + V(0, 0, h - 0.04), round_=True, tone=0.1)
        else:
            W.add("iron", revolve([(r * 1.1, 0), (r * 1.05, h * 0.8), (r * 0.7, h)], 10, hard=50), o=p, round_=True, tone=0.1)
        fb = W.bone(f"jar{i}", p + V(0, 0, h))
        neck = W.flask(p + V(0, 0, h - 0.01), r, 0.3, neck=0.8, n=10, k=(3, 2), cork=i == 1, bone=fb, surf=0.1)
        W.light(p + V(0, 0, h + r), 0.3)
        K.throb(W, fb, 0.025, 2, HIT, 0.1, 6)
        if i == 0:
            T.fx("glow", p + V(0, 0, h + r), 0.5, fb)
            T.fx("fizz", neck + V(0, 0, 0.02), 0.6, fb)
            z = neck[2] + 0.07
            W.pipe([polar(a, rad(z) - 0.03, z, c), V(p[0], p[1], z), V(p[0], p[1], neck[2] - 0.03)], 0.03, n=6, ends=(0.03, False))
            W.collar(V(p[0], p[1], neck[2] + 0.012), UP, 0.034, n=6)

    # ---- pipes
    a = 150
    W.pipe([polar(a, 0.30, DZ + 0.12, c), polar(a, 0.45, DZ + 0.12, c), polar(a, 0.45, G, c)], 0.045, n=7, collars=(0.6,), ends=(0.02, False))
    W.valve("valve", polar(a, 0.45 + 0.09, 0.34, c), outward(a), 0.055, stem=0.05)
    a = -122
    W.pipe([polar(a, 0.31, 0.40, c), polar(a, 0.43, 0.40, c), polar(a, 0.43, G, c)], 0.032, collars=(0.6,))
    W.gauge("gauge", polar(DA + 62, rad(0.40) + 0.035, 0.40, c), norm(outward(DA + 62) + UP * 0.25), 0.058)
    W.barrel(polar(180, 0.43, G - 0.005, c), 0.06, 0.15, 8)

    # ---- assistant at the bellows before the left flank
    wat = V(0.47, -0.12, G)
    wd_ = norm(V(-0.35, 1, 0))
    Fw, Mw = K.station(W, "hand", "bellows", wat, wd_, "hand", 0.46, size=0.85)
    K.toil(W, Fw, Mw, "bellows", HIT)
    nz = Mw.nozzle
    W.pipe([nz + wd_ * 0.07, nz + wd_ * 0.12, nz + wd_ * 0.12 + norm((c - nz) * [1, 1, 0]) * 0.2], 0.028, n=6)

    # ---- crown deck with the twin mortar
    S = T.aim(c + V(0, 0, CZ))
    T.clearz = CZ + 0.005
    deck(W, c, 0.295, CZ + 0.012, S, 16, 0.03, "trim")
    Z = CZ + 0.012
    o = c + V(0, 0, Z)
    W.add("wood", cbox((0.18, 0.09, 0.025), 0.01, ("-z",), edges=False), S, o=o + V(-0.07, 0.07, 0.025), tone=-0.1)
    guns = []
    for i, x in enumerate((-0.16, 0.02)):
        piv = o + V(x, 0.07, 0.15)
        guns.append(K.gun(W, f"gun{i}", piv, S, r=0.082, L=0.21, elev=52, yaw=(8 if i == 0 else -8), n=9, fr=0.06, trunnion=False, loose=(i == 1), bands=((0.3, 0.97),), blast=1.3))
    for x in (-0.255, 0.115):
        W.add("iron", extrude([(-0.08, 0), (0.08, 0), (0.035, 0.16), (0, 0.185), (-0.035, 0.16)], -0.013, 0.013, back=True), S, rotm(0, 0, 90), o + V(x, 0.07, 0), tone=0.1)
    pole(W.b("trim", S), o + V(-0.28, 0.07, 0.15), o + V(0.14, 0.07, 0.15), 0.022, seg=6, caps=(True, True))
    K.stack(W, o + V(-0.17, -0.15, 0), 0.2, 0.03, S)
    # spare flasks in a crate
    W.add("wood", cbox((0.06, 0.05, 0.035), 0.0, ("-z",)), S, o=o + V(-0.04, -0.2, 0.035))
    W.flask(o + V(-0.04, -0.2, 0.05), 0.04, 0.5, neck=0.5, n=6, cheap=True, bone=S)

    # gunner behind and to the right
    A = o + V(0.14, -0.12, 0)
    F = Figure(W, "al", A, yaw=15, parent=S, h=0.47, outfit="adept", legs=True, elbows="R")
    lv = K.lever(W, "lever", o + V(0.21, 0.03, 0.02), (0, -1, 0), L=0.2, swing=26, parent=S, knob_="hot")
    g1 = guns[1]

    base = F.k(lean=6, nod=4, R=(0.3, 0.2, 0.45), L=(-0.3, 0.12, 0.35))
    idle_k = lambda t: live(dict(base, R=base["R"]), t, 0.0, 0.8)

    def seat(p, s=1.0):
        carry(p, g1.ammo, p.where(g1.bone, g1.seat), p.grot(g1.bone), s)

    def idle(p, t):
        lv.set(p, -0.6)
        for i, g in enumerate(guns):
            p.set(g.bone, axis_angle(g.X, 1.5 * wave(t, i * 0.3, 1)))
        F.pose(p, idle_k(t), {"R": (lv.grip(p, "C"), 1.0)})
        seat(p)

    k0 = dict(idle_k(0.0), gR=1.0, gM=0.0)
    act = Act(k0, (0, {}),
              # brace and draw the lever hand back, other arm shielding
              (HIT * 0.6, dict(lean=-10, twist=-15, nod=8, look=10, y=-0.05, L=(-0.1, 0.3, 0.72))),
              (HIT * 0.85, dict(lean=-14, z=0.03)),
              # haul
              (HIT, dict(lean=-18, twist=-25, y=-0.06, z=0.0, nod=-10), "i"),
              # bowled backward by the blast
              (HIT + 0.1, dict(gR=0.0, lean=-30, twist=10, side=-10, y=-0.08, z=0.16, nod=-20, look=0, R=(0.42, -0.05, 0.85), L=(-0.42, 0.0, 0.85)), "s"),
              (HIT + 0.2, dict(lean=18, side=6, y=-0.06, z=-0.02, nod=10, R=(0.3, 0.25, 0.5), L=(-0.3, 0.25, 0.5))),
              (0.6, dict(lean=0, side=0, twist=0, y=-0.04, z=0.0, nod=0)),
              # fetch a flask from behind and lob it into the muzzle
              (0.68, dict(turn=40, twist=20, lean=18, nod=15, R=(0.1, 0.3, 0.28), L=(-0.3, 0.1, 0.35))),
              (0.78, dict(turn=20, twist=15, lean=5, nod=-5, y=0.02, z=0.06, R=(0.15, 0.3, 0.85))),
              (0.86, dict(turn=15, twist=10, lean=15, z=0.0, R=(0.05, 0.4, 0.6))),
              (1.0, k0))

    def fire(p, t):
        lv.set(p, track(t, (0, -0.6), (HIT * 0.8, -0.8), (HIT, 1.0, "i"), (0.8, 1.0), (0.97, -0.6)))
        for i, g in enumerate(guns):
            h_ = HIT + 0.033 * i
            K.kick(p, g, t, h_, 0.07, 16, 0.08, pre=6)
            p.R[p.i(g.bone)] = p.R[p.i(g.bone)] @ axis_angle(g.X, 1.5 * wave(0, i * 0.3, 1))
        K.load(p, t, guns[0].d, HIT, guns[0].fr, guns[0].ammo)
        k = act(t)
        F.pose(p, k, {"R": (lv.grip(p, "C"), k["gR"])})
        h1 = HIT + 0.033
        if t < h1 or t >= 0.88:
            seat(p)
        elif t < 0.66:
            seat(p, TINY)
        else:
            hand = F.at(p, "R") + V(0, 0, 0.04)
            u = lin(t, 0.78, 0.88)
            dst = p.where(g1.bone, g1.seat)
            carry(p, g1.ammo, arc_(hand, dst, u, 0.12), p.grot(g1.bone), max(0.05, back(lin(t, 0.66, 0.72))))
        p.scale(dome, 1 + 0.03 * track(t, (0, 0), (HIT * 0.9, 1), (HIT + 0.04, -0.5, "s"), (0.55, 0.2), (0.7, 0)))
    perform(W, idle, fire)
    return W.finish(still_, DUR, HIT, cues=dict(bubble=0.12, whoosh=0.31, vent=0.4, load=0.87), idle=3.6, cuts=[0.14, zm, Z1 - 0.04], style="stone", seed=4)


# ====================================================================== 2
def distillery():
    """A tiled distillery. One hand pumps up the pressure, another throws
    the main lever, and the master conducts a fan of three lobbing pipes."""
    W = Works("alchemist-2", pal=K.BRICK, seed=8)
    T = W.T
    st = W.b("stone")
    W.post.append(grime(0.3, 0.25))
    DUR, HIT = 1.55, 0.32
    G = W.footing(0.68, 0.065, 20, inner=0.2, proud=0.15, seg=18)

    # ---- the house
    c = V(0.04, -0.12, 0)
    hx, hy = 0.30, 0.27
    Z1, zm = 0.70, 0.40
    x0, x1, y0, y1 = c[0] - hx, c[0] + hx, c[1] - hy, c[1] + hy
    W.block(x0, x1, y0, y1, G - 0.01, zm, "fblr", 0.1, 0.17, seed=1)
    W.block(x0, x1, y0, y1, zm + 0.0005, Z1, "fblr", 0.1, 0.17, seed=1, post=[shade_under(Z1, 0.14, 0.4)])
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = V(c[0] + sx * (hx - 0.03), c[1] + sy * (hy - 0.03), (G + Z1) / 2)
            hide = ("-x" if sx > 0 else "+x", "-y" if sy > 0 else "+y", "-z", "+z")
            stone(st, p, (0.1, 0.1, Z1 - G), bev=0.0, hide=hide, tone=0.08)

    # ---- roof and the lantern that carries the deck
    RZ, RH = Z1 + 0.01, 0.17
    K.hip_roof(W, c, hx + 0.08, hy + 0.08, RZ, RH, 0.17, 0.16, rows=3, tw=0.085)
    LZ = RZ + RH - 0.02
    LR = 0.2
    W.drum(c, [(LR, LZ - 0.04), (LR, LZ + 0.12)], 14, 0.07, 0.11, seed=5)
    for a in range(0, 360, 60):
        W.window(polar(a, LR - 0.006, LZ + 0.05, c), a + 0.0, 0.045, 0.07, frame_=False, bars=False)
    CZ = LZ + 0.17
    W.add("trim", revolve([(LR - 0.005, LZ + 0.1), (LR + 0.03, LZ + 0.115), (0.33, CZ - 0.015)], 14, hard=50), o=c, round_=True)

    # ---- chimneys
    W.chimney((x1 - 0.01, y0 + 0.02), 0.45, CZ - 0.05, 0.16, 0.13)
    ch2 = W.chimney((x0 + 0.01, y0 + 0.02), 0.45, CZ - 0.1, 0.16, 0.13, smoke=0.9)

    # ---- front annex with hearth and open vat
    W.keep()
    ax0, ax1, ay0, ay1, AZ = 0.0, 0.32, y1 - 0.02, 0.46, 0.40
    dc, dw, dh = 0.16, 0.16, 0.21
    fw = arch_wall(ax0, ax1, G - 0.01, AZ, dw, dh + 0.04, n=6, y=ay1, cx=dc)
    W.block(ax0, ax1, ay0, ay1, G - 0.01, AZ, mesh=join([fw, wallbox(ax0, ax1, ay0, ay1, G - 0.01, AZ, "lr", 0.4)]), seed=6)
    W.hearth((dc, ay1, G + 0.03), 0, dw, dh, depth=0.08, out=0.0, thick=0.055, n=5, jambs=1, housing=False, grate=-3, fire=0.5, light=0.4, cheap=True, coals=False)
    W.add("stone", cbox(((ax1 - ax0) / 2 + 0.02, (ay1 - ay0) / 2 + 0.02, 0.022), 0.0, ("-y",)), o=((ax0 + ax1) / 2, (ay0 + ay1) / 2, AZ), k=(0.05, 0))
    vc = V(dc, 0.315, 0)
    vz = AZ + 0.02
    W.add("trim", revolve([(0.14, vz), (0.158, vz + 0.08), (0.172, vz + 0.13), (0.14, vz + 0.135)], 12, hard=50), o=vc, round_=True)
    W.pool("brew", vc + V(0, 0, vz + 0.115), 0.148, n=12, bubbles=3, surge=1.3)
    W.light(vc + V(0, 0, vz + 0.2), 0.35)
    T.fx("glow", vc + V(0, 0, vz + 0.18), 0.55)

    W.keep(False)

    # ---- the great glass vat
    W.keep()
    gc = V(-0.33, 0.24, 0)
    GR, GZ = 0.25, 0.30
    W.drum(gc, [(GR + 0.01, G - 0.01), (GR, GZ - 0.05), (GR + 0.02, GZ - 0.01), (GR - 0.05, GZ)], 14, 0.09, 0.15, seed=7)
    W.window(polar(-35, GR + 0.004, G + 0.11, gc), -35, 0.09, 0.11, light=0.2)
    W.add("trim", revolve([(GR - 0.03, GZ - 0.005), (GR - 0.008, GZ + 0.03), (GR - 0.035, GZ + 0.07)], 14, hard=60), o=gc, round_=True)
    vat = W.bone("vat", gc + V(0, 0, GZ + 0.05))
    bc = gc + V(0, 0, GZ + 0.14)
    nz, nr = K.vessel(W, bc, 0.225, fill=0.05, n=14, lo=-24, hi=72, kl=2, kh=4, bone=vat, surf=0.28)
    W.light(bc, 0.45)
    T.fx("glow", bc, 0.7, vat)
    W.add("trim", revolve([(nr + 0.015, nz - 0.02), (nr + 0.015, nz + 0.01), (0.055, nz + 0.03), (0.055, nz + 0.1), (0.04, nz + 0.12)], 8, hard=50), vat, o=gc, round_=True)
    K.throb(W, vat, 0.015, 2, HIT, 0.07, 2.5)
    W.keep(False)
    fd = norm((gc - c) * [1, 1, 0])
    fz = LZ + 0.05
    W.pipe([c + fd * (LR - 0.03) + V(0, 0, fz), gc + V(0, 0, fz), gc + V(0, 0, nz + 0.08)], 0.042, kind="trim", n=7, bend=0.09, k=2, collars=(0.4,), ck="metal")

    # ---- back and sides
    W.window((c[0] - 0.1, y0, 0.5), 180, 0.08, 0.12, light=0.15)
    W.window((x0, -0.2, 0.52), -90, 0.07, 0.11, frame_=False)
    W.window((x1, -0.05, 0.55), 90, 0.07, 0.11, frame_=False)
    W.pipe([(x1 - 0.02, -0.25, 0.6), (x1 + 0.08, -0.25, 0.6), (x1 + 0.08, -0.25, G)], 0.035, n=6, collars=(0.6,))
    W.gauge("gauge", (ax1 + 0.03, 0.32, 0.27), norm(V(1, 0.3, 0.2)), 0.055)
    sign(W, (c[0] + 0.12, y0, 0.3), 180, 0.13, 0.17)
    W.barrel((-0.12, y0 - 0.1, G - 0.005), 0.07, 0.17, 8)

    # ---- hands at pump and lever
    Fp, Mp = K.station(W, "pumper", "pump", (0.50, 0.02, G), (-0.15, 1, 0), "hand", 0.45, size=0.9)
    K.toil(W, Fp, Mp, "pump", HIT, beats=3)
    W.pipe([Mp.nozzle + V(0, 0, 0.1), V(ax1 - 0.02, Mp.nozzle[1], G + 0.1)], 0.022, n=5)
    Fl, Ml = K.station(W, "puller", "lever", (-0.47, -0.30, G), (-0.3, 1, 0), "hand2", 0.45)
    K.toil(W, Fl, Ml, "lever", HIT, beats=1, ph=0.5, lag=0.02)
    W.pipe([Ml.nozzle + V(0, 0, 0.02), V(x0 + 0.02, Ml.nozzle[1], G + 0.02)], 0.025, n=5, kind="iron")

    # ---- the battery on the roof
    S = T.aim(c + V(0, 0, CZ))
    T.clearz = CZ + 0.005
    deck(W, c, 0.33, CZ + 0.012, S, 14, 0.035, "iron")
    o = c + V(0, 0, CZ + 0.012)
    bc_ = o + V(-0.09, 0.05, 0)
    still = W.bone("still", bc_, S)
    prof = [(0.12, 0.0), (0.17, 0.08), (0.165, 0.18), (0.11, 0.26), (0.06, 0.31), (0.055, 0.36)]
    W.put(revolve([(r, bc_[2] + z) for r, z in prof], 10, c=bc_ * [1, 1, 0], hard=60), W.plate_paint(bc_ * [1, 1, 0], 0.17, 0.36, bc_[2], 8, COPPER, True, 2, 0.52, 0.15),
          still, gloss=0.6, metal=0.5, texel=1.1, ao=0.6, tag="dome")
    W.add("trim", band_(0.168, 0.04, 10, 1.1), still, o=bc_ + V(0, 0, 0.12), round_=True)
    W.add("trim", revolve([(0.06, 0.34), (0.085, 0.36), (0.085, 0.39), (0, 0.42)], 8, hard=50), still, o=bc_, round_=True)
    # a glowing sight glass on the still's breast
    W.add("hot", revolve([(0.05, 0), (0.04, 0.02), (0, 0.03)], 8, hard=80), still, frame((0, 1, 0.1)), bc_ + V(0, 0.168, 0.15))
    fan = W.bone("fan", bc_ + V(0, 0, 0.36), S)
    guns = []
    for i, yw in enumerate((0, 40, -40)):
        d = rotm(0, 0, yw) @ V(0, 1, 0)
        piv = bc_ + V(0, 0, 0.39) + d * 0.06
        g = K.gun(W, f"gun{i}", piv, fan, r=0.068, L=0.24 if i == 0 else 0.21, elev=55 if i == 0 else 45, yaw=yw, body="metal", band="trim", n=8, fr=0.056,
                  prof=K.BOMBARD, bands=((0.25, 1.0),), trunnion=False, blast=1.4)
        g.yaw = yw
        guns.append(g)
    K.stack(W, o + V(-0.2, -0.17, 0), 0.22, 0.03, S)
    T.fx("vent", ch2 + V(0, 0, 0.05))

    A = o + V(0.21, -0.03, 0)
    F = Figure(W, "al", A, yaw=5, parent=S, h=0.48, outfit="master", legs=True, elbows="R")
    # the master's wheel
    whl = o + V(0.2, 0.15, 0.2)
    pole(W.b("iron", S), o + V(0.2, 0.17, 0), whl + V(0, 0.02, 0), 0.018, seg=5, caps=(False, False))
    W.valve("wheel", whl, norm(V(0, -1, 0.5)), 0.065, S, "trim", stem=0.0, turn=40)

    base = F.k(lean=8, nod=6, R=(0.14, 0.36, 0.45), L=(-0.14, 0.36, 0.45))

    def idle_k(t):
        k = live(base, t, 0.2, 0.7)
        s_ = 0.05 * wave(t, 0, 2)
        k["R"] = base["R"] + V(0, 0, s_)
        k["L"] = base["L"] - V(0, 0, s_)
        return k

    def idle(p, t):
        F.pose(p, idle_k(t))
        p.rot(fan, yaw=6 * wave(t, 0, 1))

    k0 = idle_k(0.0)
    act = Act(k0, (0, {}),
              # gather, crouching
              (HIT * 0.3, dict(lean=20, z=-0.03, nod=15, look=0, R=(0.12, 0.25, 0.35), L=(-0.12, 0.25, 0.35))),
              # arms flung high as the pressure builds
              (HIT * 0.8, dict(lean=-16, z=0.08, nod=-20, twist=0, R=(0.5, 0.12, 0.82), L=(-0.5, 0.12, 0.82)), "s"),
              # chop down: fire!
              (HIT + 0.02, dict(lean=28, z=0.0, y=0.06, nod=0, R=(0.2, 0.45, 0.5), L=(-0.2, 0.45, 0.5)), "i"),
              (HIT + 0.12, dict(lean=10, y=0.0, z=0.05, R=(0.35, 0.3, 0.7), L=(-0.35, 0.3, 0.7)), "s"),
              # a triumphant spin on the spot
              (0.52, dict(lean=-8, z=0.14, nod=-15, turn=0, R=(0.5, 0.12, 0.8), L=(-0.5, 0.12, 0.8))),
              (0.70, dict(turn=360, z=0.0, lean=5), "e"),
              (0.80, dict(lean=18, nod=12, R=(0.14, 0.36, 0.5), L=(-0.14, 0.36, 0.5))),
              (1.0, dict(k0, turn=360)))

    def fire(p, t):
        k = act(t)
        k["z"] += 0.03 * abs(math.sin(t * 60)) * bump(t, HIT * 0.5, HIT * 0.8, HIT)
        F.pose(p, k)
        # the fan opens for the volley and whirls round once to reload
        p.rot(fan, yaw=360 * seg(t, 0.55, 0.85))
        spread = track(t, (0, 0), (HIT * 0.8, 1, "o"), (0.5, 1), (0.62, -0.6), (0.85, -0.6), (0.97, 0, "o"))
        for i, g in enumerate(guns):
            h_ = HIT + 0.033 * i
            K.kick(p, g, t, h_, 0.1, 20, 0.12, pre=12)
            j = p.i(g.bone)
            p.R[j] = rotm(0, 0, g.yaw * 0.5 * spread) @ p.R[j]
            K.load(p, t, g.d, h_, g.fr, g.ammo)
        grow(p, still, 1 + 0.12 * track(t, (0, 0), (HIT * 0.5, 0.5), (HIT * 0.6, 0.35), (HIT * 0.95, 1), (HIT + 0.06, -0.6, "s"), (0.55, 0.2), (0.7, 0)))
        p.rot(still, 5 * rattle(t, HIT, 0.8, 6), 5 * rattle(t, HIT, 0.8, 5, 0.3) + 2 * math.sin(t * 120) * bump(t, 0.05, HIT * 0.8, HIT))
    perform(W, idle, fire)
    return W.finish(still_, DUR, HIT, cues=dict(bubble=0.1, whoosh=0.31, vent=0.42, load=0.86), idle=3.6, cuts=[0.14, zm, Z1 - 0.02], style="stone", seed=6)


def flask_mark(x, y):
    """Emblem of a round flask."""
    body = np.hypot(x, y + 0.3) - 0.55
    neck = sd_box(x, y, 0, 0.45, 0.17, 0.4)
    lip = sd_box(x, y, 0, 0.82, 0.3, 0.09, 0.04)
    d = np.minimum(np.minimum(body, neck), lip)
    return np.maximum(d, 0.06 - np.abs(y + 0.2 + 0.06 * np.sin(x * 7)))


def sign(W, o, a, w, h, bone="root"):
    """A brass framed plaque bearing a flask."""
    M = wall_frame(a)
    o = V(o)
    W.add("trim", extrude(rect(w + 0.03, h + 0.03, 0.02), -0.01, 0.015), bone, M, o)

    def fn(t):
        q = (t.p - o) @ M
        x, y = -q[:, 0] / (w / 2), q[:, 2] / (w / 2)
        d = flask_mark(x * 1.05, y * 0.95)
        bg = col("#3a2418", len(x)) * (1 + 0.2 * y)[:, None]
        return over(bg, ramp3(BRASS, 0.65 + 0.2 * y), 1 - sstep(-0.04, 0.04, d))
    W.put(front(rect(w, h), 0.019).xf(M, o), fn, bone, texel=2.0, gloss=0.3, tag="sign")


# ====================================================================== 3
GLOOM = dict(base="#5e6458", warm="#6a6c5c", cool="#545e5e", dark="#1c2222", light="#a0aa8c", mortar="#20262a")
PEWTER = ("#16201e", "#263632", "#3a5048", "#52705e", "#74947a", "#a4c0a0")
VERD = ("#1a2a20", "#2e4a36", "#46704e", "#64925f", "#8cb47c", "#bcd8a4")
BONE = ("#5a5440", "#8a8264", "#b4ac8a", "#d4ccaa", "#ece6cc")


def plague_works():
    """Mossy works of dark iron and green glass. A masked doctor slams a
    plunger and twin bone slings whip flasks out of a bubbling retort, while
    acolytes stir the skull cauldron and work the pump."""
    W = Works("alchemist-3", brew=VENOM, pal=GLOOM, seed=11, metal=PEWTER, trim=VERD, dark=VERDI)
    T = W.T
    st = W.b("stone")
    W.kind("bone", lambda t, L: ramp3(BONE, 0.55 + 0.25 * t.n[:, 2] + 0.15 * L.up + (noise(t.p, 40, 3) - 0.5) * 0.4), gloss=0.3, ao=0.6)
    W.post += [grime(0.3, 0.3, "#2a3020"), K.moss(0.36, seed=3)]
    DUR, HIT = 1.8, 0.28
    G = W.footing(0.72, 0.07, 20, inner=0.2, proud=0.22, seg=20,
                  floor=lambda t: over(flagstones(t, GLOOM, 7, 0.9), ramp3(K.MOSS, 0.4 + 0.5 * (noise(t.p, 30, 2) - 0.5)), sstep(0.52, 0.58, fbm(t.p, 5, 2, 8))))

    # ---- central keep, stepped
    c = V(0.04, -0.14, 0)
    R0, R1, Z1, zm = 0.36, 0.30, 0.80, 0.44
    C = W.drum(c, [(R0 + 0.01, G - 0.01), (R0 - 0.01, zm - 0.03), (R0 + 0.015, zm - 0.02), (R0 + 0.015, zm + 0.02), (R1, zm + 0.03)], 16, 0.1, 0.17, seed=1)
    W.drum(c, [(R1 + 0.005, zm + 0.031), (R1 - 0.01, Z1)], 16, 0.1, 0.16, seed=2, post=[shade_under(Z1, 0.15, 0.4)])
    wall_tiles(st, C, c, C.R, 0.1, 0.40, d=0.022, chance=0.18, rad=lambda z: R0)
    for a in (0, 90, 180, 270):
        timber(W.b("iron"), polar(a, R1 + 0.012, zm + 0.03, c), polar(a, R1 + 0.0, Z1, c), 0.06, 0.04, side=outward(a), cheap=True)
        corbel(st, polar(a + 45, R1 - 0.01, Z1 - 0.02, c), facing(outward(a + 45)), w=0.08, h=0.14, d=0.08, steps=0)
    for a, z, r_ in ((-45, 0.62, R1), (45, 0.62, R1), (135, 0.62, R1), (225, 0.62, R1), (180, 0.27, R0), (-100, 0.27, R0)):
        W.window(polar(a, r_, z, c), a, 0.055, 0.11, frame_=abs(a) < 100 or a == 180, light=0.15)
    CZ = Z1 + 0.07
    W.add("iron", revolve([(R1 - 0.02, Z1 - 0.04), (R1 + 0.03, Z1 - 0.01), (0.35, CZ - 0.03), (0.355, CZ)], 16, hard=50), o=c, round_=True)
    for i in range(8):
        a = i * 45 + 22
        W.add("bone", limb_([polar(a, 0.34, CZ - 0.03, c), polar(a, 0.41, CZ - 0.01, c), polar(a, 0.44, CZ + 0.06, c)], [0.026, 0.016, 0.002], 3))

    ch = polar(150, 0.42, 0, c)
    W.chimney(ch, G - 0.01, CZ - 0.02, 0.19, 0.14, yaw=-150, split=0.5)
    K.ivy(W, [ch + outward(150) * 0.085 + V(0, 0, 0.78), ch + outward(160) * 0.1 + V(0, 0, 0.6), ch + outward(145) * 0.11 + V(0, 0, 0.42)], 0.06, out=outward(150))

    # ---- gatehouse with the lesser bulb
    W.keep()
    ga = 42
    gc = polar(ga, 0.38, 0, c)
    GM = wall_frame(ga)
    gw, gd, gh = 0.16, 0.15, 0.42
    fw = arch_wall(-gw, gw, G - 0.01, gh, 0.15, 0.26, n=6, y=gd)
    W.block(-gw, gw, -gd, gd, G - 0.01, gh, mesh=join([fw, wallbox(-gw, gw, -gd, gd, G - 0.01, gh, "lr", 0.4)]), M=GM, o=gc, seed=6)
    do = gc + GM @ V(0, gd, G + 0.02)
    W.put(arch_tunnel(0.15, 0.23, gd - 0.04, gd, None, 6, G + 0.02).xf(GM, gc), lambda t: col("#2a342a", len(t.x)), texel=0.3, lit=False)
    W.put(front(arch_pts(0.16, 0.24, 6), -0.035).xf(GM, do),
          lambda t: planks(((t.p - do) @ GM)[:, 0], t.z, t.p, 0.05, ("#1e2414", "#36402a", "#4e5a36", "#66723e", "#80884e"), 0.6), texel=1.0, ao=0.4, tag="door")
    W.put(front(arch_pts(0.08, 0.08, 4), -0.03).xf(None, (0, 0, 0.12)).xf(GM, do),
          lambda t: np.where((np.abs(((t.p - do) @ GM)[:, 0]) < 0.008)[:, None], rgb("#101408"), ramp3(VENOM.stops, 0.8 + 0.3 * (noise(t.p, 50, 1) - 0.5))),
          lit=False, glow=0.9, texel=1.0, ao=0)
    voussoirs(st, do, facing(outward(ga)), 0.15, 0.23, thick=0.055, depth=0.04, n=5, jambs=2, cheap=True)
    W.steps(do + GM[:, 1] * 0.01 - V(0, 0, 0.025), ga, 0.24, 1, 0.03, 0.07)
    W.light(do + GM[:, 1] * 0.1 + V(0, 0, 0.15), 0.25)
    W.add("stone", cbox((gw + 0.025, gd + 0.025, 0.025), 0.012, (), edges=False), M=GM, o=gc + V(0, 0, gh), k=(0.04, 0))
    bulb = W.bone("bulb", gc + V(0, 0, gh + 0.03))
    W.add("iron", revolve([(0.13, gh + 0.02), (0.15, gh + 0.06), (0.12, gh + 0.08)], 12, hard=50), o=gc, round_=True)
    bz, br_ = K.vessel(W, gc + V(0, 0, gh + 0.17), 0.15, fill=0.1, n=12, lo=-45, hi=65, kl=3, kh=3, bone=bulb, surf=0.3)
    W.add("iron", revolve([(br_ + 0.015, bz - 0.02), (br_ + 0.01, bz + 0.03), (0.04, bz + 0.05), (0.04, bz + 0.09), (0, bz + 0.1)], 8, hard=50), bulb, o=gc, round_=True)
    K.throb(W, bulb, 0.02, 2, HIT, 0.1, 4)
    W.light(gc + V(0, 0, gh + 0.17), 0.35)
    W.keep(False)

    # ---- skull cauldron
    kc = V(-0.27, 0.30, 0)
    KZ, KR, KH = G + 0.06, 0.235, 0.26
    pot = W.bone("pot", kc + V(0, 0, KZ))

    def scales_(t, col_, u):
        off, d1, gap, cid = voro(t.p, 14, 5)
        col_ = ramp3(("#12302c", "#1e4a42", "#2e6a5a", "#4a8a70"), 0.3 + 0.5 * cid + 0.3 * off[:, 2] + 0.2 * (u - 0.5))
        col_ = over(col_, "#0e1a18", (1 - sstep(0.02, 0.1, gap)) * 0.8)
        drip = sstep(0.62, 0.7, noise(t.p * [1, 1, 0.15], 22, 3)) * sstep(0.3, 0.8, u)
        return over(col_, "#8ad030", np.maximum(drip * 0.8, (1 - sstep(0.0, 0.04, gap)) * sstep(0.5, 0.6, noise(t.p, 8, 3))))
    lz, lr = W.cauldron(kc, KR, KH, KZ, pal=PEWTER, n=14, bone=pot, handles=(75, -105), heat=False, legs=3, leg_h=0.08, paint=scales_)
    W.pool("brew", kc + V(0, 0, lz), lr, n=14, bubbles=4, parent=pot, surge=1.2)
    K.splash(W, "splash", kc + V(0, 0, lz), 0.15, pot, n=6)
    sa_ = -15
    sk = K.skull(W, kc + outward(sa_) * (KR * 0.86) + V(0, 0, KZ + KH * 0.55), 0.118, norm(outward(sa_) + UP * 0.15), pot, "jaw")
    T.fx("glow", kc + V(0, 0, lz + 0.1), 0.7, pot)
    W.light(kc + V(0, 0, lz + 0.12), 0.45)
    W.put(revolve([(0.21, G + 0.004), (0, G + 0.01)], 10, c=kc), lambda t: brew_paint(VENOM, t.p, 0.5 - 1.8 * np.hypot(t.x - kc[0], t.y - kc[1]), 25), lit=False, glow=0.7, texel=0.5, ao=0)
    fd = norm((kc - c) * [1, 1, 0])
    sp_ = kc - fd * 0.1
    W.pipe([c + fd * 0.27 + V(0, 0, 0.70), sp_ + V(0, 0, 0.70), sp_ + V(0, 0, 0.62)], 0.035, n=7, collars=(0.4,), ends=(0.03, False))
    W.add("hot", revolve([(0.012, lz), (0.016, 0.5), (0.022, 0.63)], 5), o=sp_)

    # ---- acolytes: one stirs from the front, one pumps at the flank
    stirrer(W, "stir", V(0.07, 0.47, G), kc + V(0, 0, lz), "acolyte", HIT, lr, 0.5)
    Fp, Mp = K.station(W, "pumper", "pump", (-0.50, -0.30, G), (-0.25, 1, 0), "acolyte", 0.45, size=0.9, robe="#6a4a5a", hat="#4e3a4a")
    K.toil(W, Fp, Mp, "pump", HIT, beats=3, ph=0.3)
    W.pipe([Mp.nozzle + V(0, 0, 0.08), Mp.nozzle + V(0, 0, 0.08) + norm((c - Mp.nozzle) * [1, 1, 0]) * 0.3], 0.025, n=5)
    W.pipe([polar(-160, 0.28, 0.66, c), polar(-160, 0.44, 0.66, c), polar(-160, 0.44, G, c)], 0.035, n=6, collars=(0.6,))
    W.valve("valve", polar(-160, 0.52, 0.36, c), outward(-160), 0.055, stem=0.05)

    for (x, y, h, r, lx, ly) in ((0.56, -0.08, 0.28, 0.105, 0.05, 0.0), (0.60, 0.06, 0.14, 0.065, 0.03, 0.02), (0.50, -0.24, 0.12, 0.06, 0.02, -0.02),
                                 (0.12, -0.60, 0.22, 0.09, 0.02, -0.04), 
                                 (-0.60, 0.22, 0.15, 0.07, -0.04, 0.01), (-0.30, -0.55, 0.13, 0.06, -0.02, -0.03)):
        K.shroom(W, (x, y, G), h, r, (lx, ly, 0), n=8 if r > 0.07 else 6)
    for a, L_ in ((-70, 0.3), (110, 0.26), (200, 0.32), (-20, 0.2)):
        K.ivy(W, [polar(a, 0.35, CZ - 0.02, c), polar(a + 6, R1 + 0.03, Z1 - 0.08, c), polar(a - 4, R1 + 0.02, Z1 - L_, c)], 0.07, out=outward(a))

    # ---- the bubbling rig
    S = T.aim(c + V(0, 0, CZ))
    T.clearz = CZ + 0.07
    def grate_(t):
        x, y = t.x - c[0], t.y - c[1]
        rr, u = np.hypot(x, y), (np.arctan2(x, y) / TAU * 10) % 1
        col_ = ramp3(PEWTER, 0.4 + 0.3 * (noise(t.p, 20, 1) - 0.5) + 0.1 * (np.floor(np.arctan2(x, y) / TAU * 10) % 2))
        slot = (rr > 0.2) & (rr < 0.31) & (np.abs(u - 0.5) < 0.3) & ((rr * 25) % 1 < 0.45)
        col_ = over(col_, "#1a2a1c", slot * 0.6)
        return over(col_, "#10140f", ((np.abs(u - 0.5) > 0.46) | (np.abs(rr - 0.18) < 0.008)) * 0.8)
    W.put(revolve([(0.35, CZ + 0.012), (0, CZ + 0.012)], 16, c=c), grate_, S, lit=False, metal=0.3, gloss=0.3, texel=0.8, tag="deck")
    W.add("trim", revolve([(0.355, CZ - 0.01), (0.37, CZ + 0.005), (0.345, CZ + 0.018)], 16, hard=70), S, o=c, round_=True)
    o = c + V(0, 0, CZ + 0.012)
    rc = o + V(0, -0.13, 0)
    RR = 0.17
    W.add("iron", revolve([(0.17, 0), (0.19, 0.06), (0.19, 0.14), (0.15, 0.17)], 14, hard=50), S, o=rc, round_=True)
    ret = W.bone("retort", rc + V(0, 0, 0.14), S)
    gc3 = rc + V(0, 0, 0.30)
    rz_, rr_ = K.vessel(W, gc3, RR, fill=0.15, n=14, lo=-50, hi=68, kl=3, kh=4, bone=ret, surf=0.32, sz=1.15)
    W.add("trim", revolve([(rr_ + 0.02, rz_ - 0.02), (rr_ + 0.015, rz_ + 0.02), (0.05, rz_ + 0.05), (0.06, rz_ + 0.08), (0.025, rz_ + 0.12), (0, rz_ + 0.22)], 8, hard=50), ret, o=rc * [1, 1, 0], round_=True)
    for i in range(4):
        a = 45 + i * 90
        pts = [polar(a, RR * math.cos(math.radians(e)) + 0.008, gc3[2] + RR * 1.15 * math.sin(math.radians(e)), rc) for e in (-45, -10, 20, 45)]
        W.add("iron", limb_(pts, [0.02, 0.016, 0.012, 0.003], 4), ret, round_=True)
    T.fx("glow", gc3, 0.65, ret)
    T.fx("vent", (rc[0], rc[1], rz_ + 0.2), 1.0, ret)

    # twin bone slings hinged either side of the retort
    arms = []
    L = 0.34
    rest = 60.0
    for i, sx in enumerate((1, -1)):
        piv = o + V(sx * 0.255, -0.04, 0.24)
        W.pipe([rc + V(sx * 0.12, 0.05, 0.08), piv - V(0, 0, 0.12)], 0.022, n=5, bone=S)
        pole(W.b("iron", S), piv * [1, 1, 0] + V(0, 0, o[2]), piv, 0.03, 0.022, 6, (False, False))
        W.add("trim", revolve([(0.04, -0.03), (0.04, 0.03)], 6, cap0=True, cap1=True), S, frame((1, 0, 0)), piv, round_=True)
        b = W.bone(f"sling{i}", piv, S)
        a = math.radians(rest)
        d = V(0, -math.cos(a), math.sin(a))
        nrm = V(0, math.sin(a), math.cos(a))
        W.add("bone", limb_([piv - d * 0.08, piv - d * 0.05, piv + d * L * 0.2, piv + d * L * 0.5 + nrm * 0.015, piv + d * L * 0.85, piv + d * L],
                            [0.03, 0.045, 0.03, 0.026, 0.03, 0.042], 5, cap0=True), b)
        W.add("trim", band_(0.03, 0.04, 6, 1.4), b, frame(d), piv + d * L * 0.5 + nrm * 0.015, round_=True)
        cup = piv + d * (L + 0.03)
        up = norm(nrm + UP * 0.6)
        CM = frame(up, (1, 0, 0))
        W.add("iron", revolve([(0, -0.045), (0.06, -0.03), (0.09, 0.02), (0, -0.01)], 8, hard=70), b, CM, cup, round_=True, tone=0.1)
        for j in range(3):
            e_ = polar(j * 120 + 60, 1.0)
            W.add("bone", limb_([e_ * 0.07, e_ * 0.095 + V(0, 0, 0.06), e_ * 0.07 + V(0, 0, 0.11)], [0.018, 0.013, 0.002], 3), b, CM, cup)
        fc = cup + up * 0.05
        am = shot_flask(W, f"sling{i}f", fc, 0.062, b, M=CM)
        bb = W.bone(f"bub{i}", fc, b)
        W.put(blob_(fc, 0.11, 7, 4), lambda t, fc=fc: over(ramp3(VENOM.stops, 0.5 + 0.35 * t.n[:, 2] + (noise(t.p, 30, 2) - 0.5) * 0.5), "#e0ffb0",
                                                         sstep(0.82, 0.95, norm(t.p - fc) @ norm(V(0.4, 0.5, 0.75)))), bb, lit=False, glow=0.7, gloss=0.8, texel=0.5, ao=0, tag="fx")
        T.fx("muzzle", fc, 1.0, b)
        arms.append((b, am, bb, fc))

    # the doctor and the plunger
    A = o + V(0, 0.13, 0)
    F = Figure(W, "doc", A, yaw=0, parent=S, h=0.5, outfit="doctor", legs=True, elbows="RL")
    pc = F.w((0, 0.34, 0))
    W.add("metal", revolve([(0.06, 0), (0.04, 0.03), (0.04, 0.12), (0.052, 0.14), (0.02, 0.15)], 8, hard=50), S, o=pc, round_=True)
    W.pipe([pc + V(0.04, 0, 0.04), o + V(0.15, 0.2, 0.04), rc + V(0.1, 0.1, 0.04)], 0.02, n=5, bone=S)
    pl = W.bone("plunger", pc + V(0, 0, 0.16), S)
    W.add("trim", revolve([(0.015, -0.2), (0.015, 0.08)], 5), pl, o=pc + V(0, 0, 0.16), round_=True)
    X = F.M[:, 0]
    hb = pc + V(0, 0, 0.24)
    timber(W.b("bone", pl), hb - X * 0.09, hb + X * 0.09, 0.034, 0.034, caps=(True, True), cheap=True)

    def grips(p, w=1.0):
        return {"R": (p.where(pl, hb + X * 0.055), w), "L": (p.where(pl, hb - X * 0.055), w)}

    base = F.k(lean=12, nod=8)

    def idle_state(t):
        v = 0.5 - 0.5 * math.cos(TAU * 2 * t)
        return dict(base, lean=12 - 12 * v, nod=-6 - 8 * v, look=25 * math.sin(TAU * t) * v), 0.05 * v

    def idle(p, t):
        k, h_ = idle_state(t)
        p.move(pl, z=h_)
        F.pose(p, k, grips(p))
        p.scale(ret, 1 + 0.02 * wave(t, 0, 2))
        for i, (b, am, bb, fc) in enumerate(arms):
            p.scale(bb, TINY)
            p.rot(b, pitch=3 * wave(t, 0, 2) * (1 if i else -1))

    k0, h0 = idle_state(0.0)
    k0 = dict(k0, g=1.0)
    act = Act(k0, (0, {}),
              (HIT * 0.65, dict(lean=-14, z=0.1, nod=-15, look=0), "s"),
              (HIT * 0.8, dict(z=0.18, lean=-10)),
              (HIT, dict(lean=30, z=-0.02, nod=10), "I"),
              (HIT + 0.08, dict(lean=24, z=0.0)),
              # cackle with claws raised, then rub the hands
              (0.42, dict(g=0.0, lean=-16, nod=-22, z=0.06, R=(0.48, 0.15, 0.8), L=(-0.48, 0.15, 0.8)), "s"),
              (0.54, dict(lean=6, nod=0, z=0.0, twist=-15, look=-20, R=(0.08, 0.32, 0.55), L=(-0.08, 0.32, 0.55))),
              (0.68, dict(lean=10, twist=10, look=25, cock=10)),
              (0.76, dict(lean=12, nod=5, twist=0, look=0, cock=0)),
              (0.84, dict(g=1.0, lean=22)),
              (1.0, k0))

    def fire(p, t):
        p.T[p.i(pl)] = V(0, 0, track(t, (0, h0), (HIT * 0.65, 0.16, "s"), (HIT * 0.8, 0.18), (HIT, -0.06, "I"), (0.8, -0.06), (0.95, h0)))
        k = act(t)
        rub = bump(t, 0.5, 0.56, 0.76)
        k["R"] = k["R"] + V(0, 0.07 * math.sin(t * 90), 0) * rub
        k["L"] = k["L"] - V(0, 0.07 * math.sin(t * 90), 0) * rub
        cack = bump(t, 0.38, 0.45, 0.75)
        k["z"] = k["z"] + 0.05 * abs(math.sin(t * 45)) * cack
        k["nod"] = k["nod"] + 10 * math.sin(t * 70) * cack
        F.pose(p, k, grips(p, k["g"]))
        grow(p, ret, 1 + 0.16 * track(t, (0, 0), (HIT * 0.85, 1), (HIT + 0.03, -0.7, "s"), (HIT + 0.15, 0.3), (HIT + 0.3, -0.1), (0.7, 0)) + 0.025 * math.sin(t * 150) * seg(t, 0, HIT) * (t < HIT))
        for i, (b, am, bb, fc) in enumerate(arms):
            h1 = HIT + 0.028 * i
            a = track(t, (0, 0), (h1 * 0.75, -48, "s"), (h1 * 0.85, -52), (h1, 30, "i"), (h1 + 0.06, 85, "s"), (h1 + 0.2, 75), (0.78, 0))
            p.R[p.i(b)] = rotm(a + 10 * rattle(t, h1 + 0.05, h1 + 0.3, 3))
            p.scale(bb, max(TINY, track(t, (0.02, 0), (h1 - 0.02, 1.15, "s"), (h1 + 0.02, 1.5, "l"), (h1 + 0.05, 0, "l"))))
            p.scale(am, reload(t, h1, 0.74, 0.9))
        p.scale("splash", pop(t, HIT, HIT + 0.25))
        p.rot(pot, 3 * rattle(t, HIT, 0.7, 5), 3 * rattle(t, HIT, 0.7, 4, 0.3))
        chomp = abs(math.sin((t - HIT) * 28)) * bump(t, HIT - 0.05, HIT + 0.05, 0.8)
        p.turn("jaw", sk["X"], -30 * chomp)
    W.idle(lambda p, t: p.turn("jaw", sk["X"], -12 * bump(t, 0.6, 0.68, 0.76) - 12 * bump(t, 0.76, 0.84, 0.92)))
    perform(W, idle, fire)
    return W.finish(still_, DUR, HIT, cues=dict(bubble=0.06, whoosh=0.26, vent=0.4, load=0.8), idle=4.0, cuts=[0.14, zm + 0.03, Z1 - 0.05], style="stone", seed=7)


def stirrer(W, name, at, brew, outfit, HIT, lr, h=0.46):
    """A hand who stirs a fixed cauldron, faster and wilder for the shot."""
    at, brew = V(at), V(brew)
    d = norm((brew - at) * [1, 1, 0])
    side = norm(np.cross(d, UP))
    F = Figure(W, name, at, yaw_to(d), "root", h, outfit, lite=True)
    tip0 = brew - d * lr * 0.2
    gz = min(max(0.62 * h, brew[2] - at[2] + 0.13), 0.78 * h)
    grip0 = at + d * 0.36 * h + V(0, 0, gz)
    lad = K.ladle(W, name + "l", grip0, tip0, F.body, over_=0.08, r=0.018, cup=0.05)
    # the ladle hangs from the body only to share its chunk; it is placed outright
    d0 = norm(tip0 - grip0)

    def run(p, a, amp, wild, hop=0.0):
        circ = (d * math.cos(a) + side * math.sin(a)) * lr * 0.3 * amp
        g = grip0 + circ * 0.45 + V(0, 0, hop * 0.5)
        k = F.k(lean=14 + 6 * math.sin(a) * amp + 6 * wild, side=6 * math.cos(a) * amp, twist=-10 * math.cos(a) * amp, nod=10 - 20 * wild, z=hop / h)
        F.pose(p, k, {"R": (g - d0 * 0.03, 1.0), "L": (g + d0 * 0.04, 1.0)})
        carry(p, lad, g, aimrot(d0, norm(tip0 + circ - g), side, side))
    perform(W, lambda p, t: run(p, TAU * 2 * t, 1.0, 0.0),
            lambda p, t: run(p, TAU * 3 * seg(t, 0, 0.9) + 0.0, 1 + 0.6 * bump(t, 0, HIT, 0.9), bump(t, 0.05, HIT, 0.8), 0.05 * abs(math.sin(t * 20)) * bump(t, HIT, 0.5, 0.8)))
    return F


# ====================================================================== 4
FORGE = dict(base="#7e746c", warm="#94806c", cool="#6e6e74", dark="#30282c", light="#c8b49c", mortar="#322a2a")


def greek_fire():
    """A copper furnace crowned by a bronze dragon. Two stokers throw their
    weight on the great bellows; the dragon rears, gathers fire in its
    throat and spits a burning pot."""
    W = Works("alchemist-4", brew=FIRE, pal=FORGE, seed=13, trim=K.GILT)
    T = W.T
    st = W.b("stone")
    W.post.append(grime(0.3, 0.28))
    DUR, HIT = 1.55, 0.32
    G = W.footing(0.73, 0.07, 22, inner=0.2, proud=0.22, seg=20)

    # ---- drum
    c = V(0, -0.12, 0)
    R0, R1, Z1, zm = 0.37, 0.35, 0.50, 0.28
    rad = lambda z: float(lerp(R0, R1, np.clip((z - G) / (Z1 - G), 0, 1)))
    C = W.drum(c, [(rad(G - 0.01), G - 0.01), (rad(zm), zm)], 18, 0.1, 0.17, seed=1)
    W.drum(c, [(rad(zm) + 0.0005, zm + 0.0005), (rad(Z1), Z1)], 18, 0.1, 0.17, seed=2, post=[shade_under(Z1, 0.12, 0.35)])
    W.add("trim", revolve([(R1 - 0.01, Z1 - 0.03), (R1 + 0.035, Z1 - 0.005), (R1 + 0.03, Z1 + 0.04), (R1 - 0.02, Z1 + 0.06)], 18, hard=50), o=c, round_=True)
    VA = -22
    for a in (95, 160, 215, 280):
        timber(W.b("iron"), polar(a, R0 + 0.005, G, c), polar(a, R1 + 0.01, Z1, c), 0.06, 0.04, side=outward(a), cheap=True)
    wall_tiles(st, C, c, C.R, 0.1, 0.28, d=0.022, chance=0.15, rad=rad, skip=lambda a, z, w, h: abs(adiff(a, VA)) < 45)

    # ---- dome
    DZ = Z1 + 0.05
    dome = W.bone("dome", c + V(0, 0, DZ))
    DR, DH = 0.36, 0.37
    prof = [(DR * math.cos(math.radians(a)), DZ + DH * math.sin(math.radians(a))) for a in (0, 15, 30, 45, 60)]
    W.put(revolve(prof, 18, c=c, hard=60), W.plate_paint(c, DR, DH, DZ, 12, COPPER, True, 3, 0.5, 0.15), dome,
          gloss=0.6, metal=0.5, texel=1.1, ao=0.6, tag="dome")
    for i in range(6):
        a = i * 60 + 30
        pts = [polar(a, r + 0.006, z, c) for r, z in (prof[0], prof[2], prof[4])]
        W.add("trim", limb_(pts, [(0.026, 0.014)] * 3, 4, side=np.cross(outward(a), UP)), dome, round_=True)
    # glowing sight ports in the dome
    for a in (0, 120, 240):
        e_ = math.radians(24)
        n_ = norm(outward(a) * math.cos(e_) + UP * math.sin(e_))
        q_ = polar(a, DR * math.cos(e_), DZ + DH * math.sin(e_), c)
        W.add("trim", revolve([(0.075, -0.02), (0.07, 0.02), (0.05, 0.022)], 8, hard=60), dome, frame(n_), q_, round_=True)
        W.add("hot", revolve([(0.052, 0.015), (0, 0.03)], 8, hard=80), dome, frame(n_), q_)
    top = prof[-1][1]
    CZ = top + 0.07
    W.add("metal", revolve([(0.21, top - 0.04), (0.215, top + 0.005), (0.18, top + 0.03), (0.18, CZ)], 14, hard=50), dome, o=c, round_=True, tone=-0.1)

    # ---- the great furnace mouth
    W.keep()
    VM = wall_frame(VA)
    vd = outward(VA)
    FZ = G + 0.09
    vo = polar(VA, 0.58, FZ, c)
    W.block(-0.26, 0.26, -0.42, 0.05, G - 0.01, FZ, "flrt", 0.1, 0.16, seed=6, M=VM, o=vo * [1, 1, 0])
    K.vault(W, vo, VA, 0.30, 0.32, 0.075, 0.45, 0.2, hoops=(0.28, 0.55))
    W.steps(vo + vd * 0.05 - V(0, 0, 0.095), VA, 0.32, 2, 0.045, 0.05)
    mid = vo - vd * 0.09
    for i, x in enumerate((-0.09, 0.0, 0.09, -0.05, 0.05)):
        W.add("ember", dome_(0.05, 5, 1, 0.9), "root", VM @ rotm(0, 0, i * 30), vo + VM @ V(x, -0.05 - 0.06 * (i // 3) - 0.02 * (i % 2), 0))
    blaze = W.flames("blaze", mid, 0.25, 0.22, VM, n=3)
    T.fx("fire", mid, 0.9, blaze)
    T.fx("glow", vo + vd * 0.08 + V(0, 0, 0.15), 0.8)
    W.light(vo + vd * 0.12 + V(0, 0, 0.15), 0.65)
    W.keep(False)

    # ---- annex with a grated stoke hole and the open vat on its roof
    W.keep()
    AA = 48
    ac = polar(AA, 0.40, 0, c)
    AM = wall_frame(AA - 18)
    aw, ad, AZ = 0.17, 0.16, 0.40
    fw = arch_wall(-aw, aw, G - 0.01, AZ, 0.15, 0.23, n=6, y=ad)
    W.block(-aw, aw, -ad, ad, G - 0.01, AZ, mesh=join([fw, wallbox(-aw, aw, -ad, ad, G - 0.01, AZ, "lr", 0.4)]), M=AM, o=ac, seed=7)
    do = ac + AM @ V(0, ad, G + 0.03)
    W.hearth(do, AA - 18, 0.15, 0.19, depth=0.07, out=0.0, thick=0.05, n=5, jambs=1, housing=False, grate=-3, fire=0.45, light=0.35, cheap=True, coals=False)
    W.steps(do - V(0, 0, 0.035), AA - 18, 0.24, 1, 0.035, 0.07)
    W.add("stone", cbox((aw + 0.02, ad + 0.02, 0.024), 0.012, ("-y",), edges=False), M=AM, o=ac + V(0, 0, AZ), k=(0.0, 0))
    vz = AZ + 0.02
    W.add("trim", revolve([(0.14, vz), (0.158, vz + 0.07), (0.172, vz + 0.11), (0.14, vz + 0.115)], 12, hard=50), o=ac, round_=True)
    W.pool("brew", ac + V(0, 0, vz + 0.1), 0.148, n=12, bubbles=3, surge=1.3)
    W.light(ac + V(0, 0, vz + 0.2), 0.35)
    T.fx("glow", ac + V(0, 0, vz + 0.16), 0.5)
    W.keep(False)
    sp_ = ac - outward(AA) * 0.05
    W.pipe([polar(AA, 0.26, DZ + 0.2, c), sp_ + V(0, 0, DZ + 0.2), sp_ + V(0, 0, DZ + 0.1)], 0.032, n=6)
    W.add("hot", revolve([(0.012, vz + 0.1), (0.02, DZ + 0.11)], 5), o=sp_)

    # ---- stokers at the great bellows
    crew = []
    for i, (at, d, outfit) in enumerate(((V(-0.49, -0.36, 0), V(-0.14, 1, 0), "stoker"), (V(0.33, -0.50, 0), V(0.66, 0.75, 0), "stoker2"))):
        W.keep()
        d = norm(d)
        at = at + V(0, 0, G)
        F = Figure(W, f"st{i}", at, yaw_to(d), "root", 0.5, outfit, lite=True, girth=1.12)
        L, hd, hb, z = 0.27, 0.07, 0.18, 0.14
        noz = at + d * (0.18 + hd + L * 0.92) + UP * z
        M = K.bellows(W, f"bel{i}", noz, -d, L, 0.25, hb, "root", stand=0, handle=hd, spread=0.058, leather="#a03a24")
        BM = np.stack([np.cross(d, UP), d, UP], 1)
        stone(st, noz - d * L * 0.6 - UP * (z / 2 + 0.012), (0.2, 0.2, z - 0.02), BM, bev=0.015, cheap=True)
        e = noz + d * 0.08
        inw = norm((c - e) * [1, 1, 0])
        W.add("metal", limb_([e - d * 0.03, e + d * 0.03, e + d * 0.05 + inw * 0.07, e + d * 0.04 + inw * 0.26], 0.032, 6), round_=True)
        crew.append((F, M))
        W.keep(False)

    # ---- pipes and stacks
    for a in (180, -140):
        W.pipe([polar(a, 0.26, DZ + 0.22, c), polar(a, 0.45, DZ + 0.22, c), polar(a, 0.45, G, c)], 0.042, n=6, collars=(0.55,), ends=(0.03, False))
    W.gauge("gauge", polar(180, 0.51, 0.52, c), norm(outward(180) + UP * 0.2), 0.055)
    W.valve("valve", polar(-140, 0.53, 0.40, c), outward(-140), 0.055, stem=0.05)
    for a in (-80, 100):
        K.stack(W, polar(a, 0.31, DZ + 0.13, c), 0.14, 0.036, dome, vent=True)
    tp = K.stack(W, polar(160, 0.31, DZ + 0.12, c), 0.16, 0.048, dome, vent=False, kind="iron")
    T.fx("smoke", tp + V(0, 0, 0.02), 1.1, dome)
    W.window(polar(-115, rad(0.36), 0.36, c), -115, 0.06, 0.1, frame_=False)
    W.window(polar(120, rad(0.36), 0.36, c), 120, 0.06, 0.1, frame_=False)

    # ---- stores of fire pots
    for x, y, r, h in ((0.13, 0.60, 0.068, 0.16), (0.17, 0.46, 0.06, 0.13), (-0.55, 0.30, 0.07, 0.16), (-0.12, -0.62, 0.062, 0.14)):
        W.pot((x, y, G - 0.005), r, h, n=7, glow=True, cheap=True)
    W.pot((-0.22, -0.56, G - 0.005), 0.05, 0.1, n=6, cheap=True)

    # ---- the dragon
    S = T.aim(c + V(0, 0, CZ))
    T.clear0 = 0.26
    W.add("trim", revolve([(0.18, CZ - 0.01), (0.22, CZ + 0.01), (0.22, CZ + 0.05), (0.16, CZ + 0.08)], 14, hard=50), S, o=c, round_=True, tone=-0.1)
    W.rivets(c, 0.22, CZ + 0.03, 6, 0.02, "iron", S)
    rest = [-35, -10, 40]
    N = K.Neck(W, S, c + V(0, 0.0, CZ + 0.04), [0.17, 0.16, 0.14], rest, [0.165, 0.145, 0.13, 0.125])
    H = K.dragon(W, N.bones[-1], N.J[-1], 0.57, 8, 16)
    fwd = norm(H.p(0, 1, 0) - H.p(0, 0, 0))
    seat = H.p(0, 0.66, -0.27)
    mouth = H.p(0, 0.98, -0.30)
    T.fx("muzzle", mouth, 1.0, "head")
    T.fx("glow", H.p(0, 0.8, -0.28), 0.45, "head")
    T.fx("vent", H.p(0, 0.92, 0.25), 0.8, "head")
    K.firepot(W, "shot", seat, 0.075, "head", H.R @ rotm(60))
    cc = H.p(0, 0.68, -0.36)
    core = W.bone("core", cc, "head")
    W.put(blob_(cc, 0.12, 7, 3), lambda t: brew_paint(K.GREEK, t.p, 0.7, 25, 3), core, lit=False, glow=1.0, gloss=0, texel=0.5, ao=0, tag="fx")
    jd = norm(fwd - H.R[:, 2] * 0.42)
    K.jet(W, "jet", H.p(0, 0.55, -0.3), jd, 0.15, 0.72, "head", K.GREEK)
    K.puff(W, "snort", H.p(0, 1.0, 0.12), 0.1, "head", ("#4a4444", "#7a7472", "#a8a29c"))
    gulp = W.bone("gulp", N.J[0], S)
    W.put(revolve([(0.15, -0.04), (0.178, 0), (0.15, 0.04)], 10, c=N.J[0], hard=80), lambda t: ramp3(K.GREEK.stops, 0.9 - 12 * np.abs(t.z - N.J[0][2])), gulp,
          lit=False, glow=1.0, gloss=0, texel=0.4, ao=0, tag="fx")

    def idle_state(t):
        br = wave(t, 0, 2)
        look = 22 * math.sin(TAU * t) * (0.5 - 0.5 * math.cos(TAU * t))
        snarl = bump(t, 0.55, 0.62, 0.8)
        return dict(a=np.array(rest) + V(2, 2, 3) * br, hd=3 * br - 10 * snarl, yaw=look, roll=0.0, lift=0.0, fwd=0.0,
                    jaw=4 * br + 16 * snarl + 4 * math.sin(t * 80) * snarl)

    def apply(p, s):
        N.pose(p, s["a"], s["hd"], s["yaw"], s["roll"], s["lift"], s["fwd"])
        p.R[p.i("jaw")] = rotm(s["jaw"])

    def idle(p, t):
        apply(p, idle_state(t))
        for b in (core, gulp):
            p.scale(b, TINY)

    s0 = idle_state(0.0)
    act = Act(s0, (0, {}),
              (HIT * 0.2, dict(a=(-25, 0, 50), hd=6, jaw=-12, lift=-0.01)),
              # rear up
              (HIT * 0.72, dict(a=(-50, -20, 0), hd=-50, jaw=26, lift=0.12, fwd=-0.02), "s"),
              (HIT * 0.86, dict(a=(-54, -22, -3), hd=-54, jaw=30)),
              # lunge and spit
              (HIT, dict(a=(5, 30, 60), hd=-46, jaw=36, lift=0.06, fwd=0.05), "i"),
              (HIT + 0.08, dict(a=(10, 35, 64), hd=-42, jaw=38), "s"),
              (0.50, dict(a=(8, 33, 62), hd=-44, jaw=35)),
              # recoil
              (0.58, dict(a=(-48, -18, 25), hd=-25, jaw=10, lift=0.03, fwd=-0.03), "s"),
              (0.68, dict(a=(-35, -10, 42), hd=4, jaw=-12, lift=0.0, fwd=0.0)),
              (0.80, dict(a=(-40, -14, 30), hd=-12, jaw=20)),
              (0.88, dict(jaw=-8)),
              (1.0, s0))

    def fire(p, t):
        s = act(t)
        shake = rattle(t, 0.58, 0.78, 2.5)
        s["yaw"] = s["yaw"] + 30 * shake
        s["roll"] = 14 * shake
        trem = seg(t, HIT * 0.4, HIT * 0.8) * (t < HIT) + bump(t, HIT, HIT + 0.05, 0.52)
        s["hd"] = s["hd"] + 2.5 * math.sin(t * 140) * trem
        apply(p, s)
        p.scale("shot", reload(t, HIT, 0.78, 0.88))
        p.scale(core, max(TINY, track(t, (0.06, 0), (HIT * 0.9, 1.1), (HIT + 0.03, 1.3), (0.5, 0.6), (0.56, 0))))
        p.scale("jet", max(TINY, track(t, (HIT - 0.01, 0), (HIT + 0.04, 1.1, "s"), (0.46, 1.0), (0.56, 0, "i"))) * (1 + 0.1 * math.sin(t * 120)))
        p.R[p.i("jet")] = axis_angle(jd, t * 900)
        p.scale("snort", pop(t, 0.56, 0.8, 0.3))
        p.T[p.i("snort")] = V(0, 0.1, 0.1) * lin(t, 0.56, 0.8)
        u = lin(t, 0.02, HIT * 0.7) if t < 0.5 else lin(t, 0.66, 0.82)
        gs = math.sin(math.pi * u) ** 0.5 * (1.0 - 0.2 * u)
        pos, Gm, i = N.at(p, u)
        carry(p, gulp, pos, Gm @ aimrot(UP, N.dir(rest[i])), max(TINY, gs))
        grow(p, dome, 1 + 0.05 * track(t, (0, 0), (HIT * 0.7, 1), (HIT + 0.04, -0.6, "s"), (0.5, 0.3), (0.65, 0)) + 0.01 * rattle(t, HIT, 0.7, 6))
        grow(p, blaze, 1 + 0.8 * track(t, (0, 0), (HIT * 0.7, 1), (0.5, 0.6), (0.8, 0)))
    perform(W, idle, fire)
    for i, (F, M) in enumerate(crew):
        stoker(W, F, M, HIT, i)
    return W.finish(still_, DUR, HIT, cues=dict(bubble=0.05, charge=0.1, whoosh=0.30, vent=0.57, load=0.84), idle=4.0, cuts=[0.1, zm, Z1 - 0.04], style="stone", seed=9)


def stoker(W, F, M, HIT, i):
    """Works the great bellows. For the shot both stokers heave together,
    leap and slam down. One shields his face and cheers, the other is
    knocked off his feet."""
    ph = 0.5 * i
    idle = lambda t: 0.5 + 0.35 * wave(t, ph, 2)
    v0 = idle(0.0)
    slam = HIT * 0.62
    ks = [(0, v0), (HIT * 0.4, 1.0, "s"), (HIT * 0.48, 1.0), (slam, 0.0, "I"), (0.6, 0.1), (0.8, 0.7), (1.0, v0)]

    def run(p, t, busy):
        v = track(t, *ks) if busy else idle(t)
        M.set(p, v)
        k = F.k(lean=30 - 26 * v, nod=6 - 10 * v, z=0.03 * v)
        g = 1.0
        if not busy:
            k["look"] = 18 * math.sin(TAU * t) * (0.5 - 0.5 * math.cos(TAU * t)) * (1 if i else -1)
        else:
            k["z"] += 0.22 * bump(t, HIT * 0.15, HIT * 0.45, slam)
            k["lean"] += 14 * bump(t, slam - 0.02, slam + 0.04, HIT + 0.1)
            k["z"] -= 0.04 * bump(t, slam - 0.02, slam + 0.03, slam + 0.12)
            r = seg(t, HIT, HIT + 0.1) * (1 - seg(t, 0.74, 0.9))
            g = 1 - r
            k["lean"] -= 40 * r
            k["y"] = -0.12 * r
            k["nod"] -= 15 * r
            if i == 0:
                # shield the face, then shake a fist
                ch = seg(t, 0.5, 0.58)
                k["R"] = lerp(V(0.05, 0.32, 0.78), V(0.38, 0.1, 0.9 + 0.1 * math.sin(t * 50)), ch)
                k["L"] = lerp(V(-0.1, 0.32, 0.7), V(-0.3, 0.1, 0.35), ch)
                k["z"] += 0.1 * abs(math.sin(t * 25)) * ch * r
                k["turn"] = -25 * r * (1 - ch)
            else:
                # knocked onto his seat, flailing, then scrambles up
                dn = seg(t, HIT + 0.02, HIT + 0.16) * (1 - seg(t, 0.62, 0.8))
                kick_ = math.sin(t * 60) * dn
                k["lean"] -= 22 * dn
                k["side"] = 10 * kick_
                k["y"] = -0.1 * r
                k["z"] += 0.14 * bump(t, HIT, HIT + 0.08, HIT + 0.16) - 0.1 * dn + 0.14 * bump(t, 0.64, 0.72, 0.8)
                k["R"] = V(0.4, 0.2, 0.7 + 0.15 * kick_)
                k["L"] = V(-0.4, 0.2, 0.7 - 0.15 * kick_)
        F.pose(p, k, {s: (M.grip(p, s), g) for s in "RL"})
    perform(W, lambda p, t: run(p, t, False), lambda p, t: run(p, t, True))


def deck(W, c, r, z, bone="aim", n=16, th=0.05, rim="iron", tone=0.45):
    """A round plank turntable whose top is at z."""
    c = V(c[0], c[1], 0)
    W.put(revolve([(r - 0.01, z), (0, z)], n, c=c), lambda t: planks(t.x - c[0], t.y - c[1], t.p, 0.075, OAK, tone, length=0.5, seed=4, f=1.3), bone, texel=0.8, tag="deck")
    W.add(rim, revolve([(r - 0.02, z - th), (r + 0.014, z - th * 0.5), (r - 0.015, z + 0.004)], n, hard=70), bone, o=c, round_=True, tone=-0.15)
