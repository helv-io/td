"""Wyvern: a teal two legged flyer with orange wing membranes, a tan belly,
swept horns and a barbed tail."""
from kit import *
from kit.drakes import *

TEAL = ("#052a2c", "#11605e", "#3a9a88")
TAN = ("#7a5428", "#c49a5c", "#ecc98a")
ORANGE = ("#8a3410", "#d86a1c", "#f6a040")


def build():
    m = Model("wyvern", unit=0.8, tex=512, height=0.8)

    T = Trunk([
        (-0.74, 0.03, 0.014, 0.015, 0.014),
        (-0.63, -0.025, 0.026, 0.029, 0.025),
        (-0.50, -0.055, 0.040, 0.044, 0.038),
        (-0.37, -0.065, 0.058, 0.062, 0.056),
        (-0.25, -0.055, 0.084, 0.086, 0.082),
        (-0.13, -0.035, 0.115, 0.110, 0.118),   # 5 hips
        (0.00, -0.015, 0.135, 0.120, 0.155),    # 6 belly
        (0.12, 0.03, 0.142, 0.122, 0.160),      # 7 chest
        (0.215, 0.095, 0.112, 0.100, 0.120),    # 8 neck base
        (0.275, 0.165, 0.090, 0.082, 0.092),
        (0.335, 0.22, 0.080, 0.075, 0.078),     # 10 skull
    ])
    s_hip, s_mid, s_ch, s_nk, s_hd = (T.mark(i) for i in (5, 6, 7, 8, 10))
    m.bone("hips", "root", T.at(s_hip), T.at(s_mid))
    m.bone("spine", "hips", T.at(s_mid), T.at(s_ch), upper=0.2)
    m.bone("chest", "spine", T.at(s_ch), T.at(s_nk), upper=0.4)
    NN, NT = 3, 6
    ns = np.linspace(s_nk, s_hd, NN + 1)
    neck = m.chain("neck", "chest", [T.at(s) for s in ns])
    for i, b in enumerate(neck):
        m.bones[m.index[b]].upper = (0.6, 0.8, 1.0)[i]
    ts = (s_hip - 0.07) * (1 - np.linspace(0, 1, NT + 1))
    tail = m.chain("tail", "hips", [T.at(s) for s in ts], upper=0.0)
    T.rig([(tail[i], ts[i + 1], ts[i]) for i in range(NT)] + [("hips", ts[0], s_mid), ("spine", s_mid, s_ch), ("chest", s_ch, s_nk)]
          + [(neck[i], ns[i], ns[i + 1]) for i in range(NN)])

    #        y      w     lip    top   shelf  tuck  flare flat
    skull = [(-0.20, 0.20, -0.10, 0.22, 0.00, 0.00, 0.00, 0.2),
             (-0.06, 0.33, -0.15, 0.39, 0.00, 0.00, 0.03, 0.3),
             (0.14, 0.38, -0.15, 0.45, 0.02, 0.01, 0.05, 0.3),
             (0.32, 0.355, -0.14, 0.43, 0.04, 0.06, 0.04, 0.3),
             (0.45, 0.31, -0.13, 0.38, 0.04, 0.08, 0.02, 0.2),
             (0.57, 0.25, -0.12, 0.29, 0.01, 0.03, 0.00, 0.2),
             (0.71, 0.215, -0.12, 0.235, 0.00, 0.00, 0.00, 0.2),
             (0.85, 0.21, -0.14, 0.235, 0.025, 0.00, 0.00, 0.3),
             (0.95, 0.175, -0.17, 0.19, 0.01, 0.00, 0.00, 0.2),
             (1.01, 0.11, -0.20, 0.08, 0.00, 0.00, 0.00, 0.1),
             (1.03, 0.045, -0.21, -0.06, 0.00, 0.00, 0.00, 0.0)]
    jaw = [(0.02, 0.16, -0.22, -0.10), (0.16, 0.30, -0.34, -0.13), (0.36, 0.275, -0.35, -0.12), (0.58, 0.20, -0.30, -0.11),
           (0.78, 0.165, -0.29, -0.125), (0.90, 0.12, -0.27, -0.15), (0.95, 0.05, -0.23, -0.17)]
    H = Head(m, neck[-1], T.at(s_hd), 0.32, pitch=10, skull=skull, jaw=jaw, hinge=(0.10, -0.13), gape=8)

    leg = Leg(m, "hips", "lg", [(0.10, -0.11, -0.06), (0.16, 0.0, -0.19), (0.16, -0.13, -0.29), (0.16, -0.10, -0.375)], (0.16, -0.02, -0.395))

    W = Wing(m, "chest", (0.10, 0.11, 0.11), span=(1, -0.1, 0.25), lead=(0.1, 1, 0.1), elbow=(0.22, -0.04), wrist=(0.36, 0.18),
             fingers=[(10, 0.54, 0.13), (-30, 0.54, 0.10), (-70, 0.48, 0.07)],
             anchor=(0.09, -0.20, -0.01), anchor_bone="hips", segs=2, scale=0.92, upper=0.15,
             fold=dict(arm=-55, fore=70, hand=-100, gap=8))

    # ---- hide
    hide = Hide(T, TEAL, TAN, cell=0.042, plate=0.058, chevron=-0.25, curve=-0.3, back=0.2, amt=0.8, soft=0.7,
                width=lambda s: np.interp(s, [0, s_hip, s_ch, s_nk, s_hd], [0.85, 0.95, 1.05, 1.1, 1.05]))
    hp, kn, an, bl = leg.J
    hide.limb([hp + (-0.02, 0, 0.05), hp, kn, an, bl], [0.08, 0.085, 0.055, 0.036, 0.034])
    skin_m = hide.mat(0.35)
    hornm = horn_mat("#6e4a26", "#b88a52", "#e6c48c", rings=8, amt=0.6)
    claw = horn_mat("#5e3e20", "#a87c48", "#dcb880", rings=0)
    fang = Mat("#f4ecd6", "bone", pattern="none", glow=0.2)

    # ---- body
    S = m.sculpt(k=0.03, tris=1150, res=0.008, blend=0.025)
    S.add(culled(T.sdf(0.04, s_hd, 12, keel=0.2), 0.0, 0.1), lambda P: T.weigh(P), skin_m)
    S.add(ball(H.p(0, 0.02, -0.02), (0.075, 0.065, 0.08)), "head", skin_m)
    S.add(ball(H.p(0, 0.08, -0.16), (0.07, 0.06, 0.055)), {"head": 0.6, neck[-1]: 0.4}, skin_m)
    S.add(ball((0.085, 0.11, 0.10), (0.055, 0.075, 0.055)), "chest", skin_m, sym=True)
    l0, l1, l2, l3 = leg.b
    S.add(limb(hp, kn, 0.085, 0.055, flat=0.8), [l0, l1], skin_m, sym=True)
    S.add(ball(lerp(hp, kn, 0.3) + (0.012, 0, 0.01), (0.068, 0.09, 0.10), rotm(-35)), {"hips": 0.3, l0: 0.7}, skin_m, sym=True)
    S.add(limb(kn, an, 0.054, 0.034), [l0, l1, l2], skin_m, sym=True)
    S.add(limb(an, bl, 0.034, 0.034), [l1, l2, l3], skin_m, sym=True)
    isolate(S, sides(leg))
    hide.apply(S)
    plain = Mat(lambda t: ramp3(*TEAL, 0.45 + (fbm(t.p, 30, 2) - 0.5) * 0.8), "scale", pattern="none", gloss=0.35)
    m.add(knob(bl + (0, 0.015, -0.005), (0.045, 0.05, 0.034), 6, 4), l3, plain, sym=True)
    foot(m, leg, plain, claw, bl + (0, 0.035, -0.01), size=0.115, toes=3, spread=26, length=0.85, clawlen=0.85, thick=0.95,
         n=4, rows=3, cn=4, crows=3, dew=False, hind=0.6)

    # ---- head
    def headcol(t):
        q = H.loc(t.p)
        k = scale_k(q[:, 1] / 0.11, np.arctan2(np.abs(q[:, 0]), q[:, 2] + 0.12) * 0.36 / 0.11, seed=5.0)
        k = 0.52 + (k - 0.5) * 0.6 - 0.15 * sstep(0.2, 0.45, q[:, 2]) + 0.1 * sstep(0.1, -0.1, q[:, 2])
        de = np.linalg.norm((mx(q) - H.eye_c) / V(0.25, 0.2, 0.17), axis=1)
        c = ramp3(*TEAL, k - 0.3 * sstep(1.3, 0.7, de))
        lipz = np.interp(q[:, 1], H._sd[:, 0], H._sd[:, 2])
        edge = lipz - 0.02 + 0.15 * sstep(0.55, 0.25, q[:, 1]) * sstep(-0.15, 0.1, q[:, 1])
        c = over(c, ramp3(*TAN, 0.6), sstep(edge + 0.012, edge - 0.012, q[:, 2]))
        d = np.linalg.norm((mx(q) - H.nos) / V(0.04, 0.05, 0.03), axis=1)
        return over(c, "#04181a", sstep(1.1, 0.7, d))

    def jawcol(t):
        q = H.jloc(t.p)
        top = np.interp(q[:, 1], H._jd[:, 0], H._jd[:, 3])
        return ramp3(*TAN, 0.7 - 0.4 * sstep(0.0, 0.22, top - q[:, 2]) + (fbm(t.p, 20, 2) - 0.5) * 0.3)
    mouth_m = Mat("#7a2020", "skin", glow=0.1, pattern="none")
    H.build(Mat(headcol, "scale", pattern="none"), Mat(jawcol, "scale", pattern="none"), mouth_m, sub=1,
            eye_at=0.44, eye_r=(0.14, 0.12), sink=0.08, look=(0.72, 0.66, 0.18), texel=2.0, palate=0.08, turn=0.4, lite=True)
    H.nos = H.on(0.90, 0.68)

    def eyecol(x, y):
        r = np.hypot((x - 0.18) * 1.1, y + 0.08)
        c = mix("#f6eedc", "#cdbfa8", sstep(0.5, 1.0, np.hypot(x, y)))
        c = over(c, mix("#e8901e", "#7a2e0c", sstep(0.25, 0.62, r)), sstep(0.66, 0.58, r))
        c = over(c, "#140a06", sstep(0.36, 0.30, r))
        return over(c, "#ffffff", sstep(0.17, 0.11, np.hypot(x - 0.05, y - 0.15)))
    H.eyes(eyecol, glow=0.15, tilt=10, lid=0.3, n=12, point=0.1, depth=0.45, socket="#06201f", rim=1.22)
    browm = Mat(lambda t: ramp3(*TEAL, 0.3 + 0.3 * t.v), "scale", pattern="none")
    H.brows(browm, 1.5, scowl=1.0, n=5, rows=5, lift=-0.1, back=0.12, jut=0.35)
    H.teeth(fang, [(0.56, 0.08, 0.035), (0.70, 0.09, 0.037), (0.84, 0.13, 0.045)], [(0.62, 0.07, 0.032), (0.77, 0.09, 0.036)], n=3, inset=0.82)
    H.maw(mouth_m, Mat("#c04a48", "skin", pattern="none"), n=4, web=0.3)
    H.put(horn([(0.17, 0.16, 0.34), (0.25, 0.04, 0.52), (0.32, -0.18, 0.60), (0.36, -0.40, 0.64), (0.36, -0.54, 0.82)], 0.125, 6, 8, rings=0.05, power=0.8), hornm, sym=True, texel=1.3)
    H.put(thorn((0.33, 0.16, -0.06), (0.48, -0.02, -0.08), 0.05, (0, 0.03, 0.02), 4, 3), claw, sym=True)
    # ear frills
    e0, e1 = V(0.30, 0.12, 0.24), V(0.33, 0.14, 0.02)
    tips = [V(0.56, -0.36, 0.40), V(0.60, -0.34, 0.14), V(0.50, -0.18, -0.04)]
    H.put(fin(e0, e1, tips, 0.3, (0.03, 0, 0)), Mat(lambda t: ramp3(*ORANGE, 0.2 + 0.7 * t.v), "leather", pattern="none"), sym=True, ao=0.5)
    H.put(thorn(e0, tips[0] + V(0.02, -0.05, 0.03), 0.045, (0, 0, 0.05), 4, 4), plain, sym=True)
    H.put(join([blade(H.top(y, 0, -0.03), H.top(y, 0, -0.03) + V(0, -0.16, h), 0.08, 0.035, (0, -1, -0.3), 4, 3) for y, h in ((0.12, 0.16), (-0.06, 0.14))]), hornm)
    H.mouth(30)

    # ---- wings
    W.membrane(membrane_mat(W, *ORANGE, vein="#9a3c10", edge="#a8441a", veins=0.7), rows=5, cols=4, icols=5, billow=0.07, scallop=0.26, texel=0.7)
    W.bones(plain, 0.026, claw, n=5, fn=4, lead=1.5, spar=0.6, tipclaw=0.09, thumb=0.12, rows=4, crows=3, cn=3, lite=True)

    # ---- spines and tail barb
    s = s_hd - 0.10
    while s > 0.16:
        h = float(np.interp(s, [0.1, s_hip, s_ch, s_hd], [0.035, 0.06, 0.07, 0.05]))
        spines(m, T, [s], h, claw, width=0.6, thick=0.3, sweep_=0.7, rows=3)
        s -= h * 2.1
    tip, tg, up = T.at(0.02), -T.tan(0.03), T.dorsal(0.03)
    # a hooked barb: a curved blade with two swept back barbs
    o = [(-0.04, 0.022), (0.03, 0.05), (0.10, 0.045), (0.17, 0.0), (0.20, -0.05), (0.13, -0.022), (0.07, -0.025), (0.02, -0.075), (0.025, -0.03), (-0.04, -0.02)]
    barb = slab(o, 0.04, bevel=0.014, edge=0.25)
    F = np.stack([tg, np.cross(up, tg), up], 1)
    barbm = Mat(lambda t: ramp3("#6e4a26", "#b88a52", "#e6c48c", 0.25 + 0.75 * t.u), "bone", pattern="none")
    m.add(barb.xf(F, tip), tail[-1], barbm)
    m.add(thorn(tip + tg * 0.03, tip - tg * 0.05 + V(0.075, 0, 0), 0.022, tg * 0.01, 4, 3, flat=0.6, side=up), tail[-1], claw, sym=True)

    # ---- rig
    D = Drake(m, T, neck, tail, W)

    def legs(p, c):
        for s in "RL":
            a, b, cc, d, out = addc({"l": c["legs"]}, l=c.get("l" + s, (0, 0, 0, 0, 0)))["l"]
            leg.fk(p, s, a, b, cc, d, out)

    def pose(p, c):
        D.body(p, c); legs(p, c); D.wings(p, c)
        return p

    wing0 = dict(lift=10, sweep=0, pitch=0, fold=0.05, spread=0, bend=0, hand=0, curl=0, swing=0, twist=0, arm=0, level=0.0)
    base = dict(pos=(0, 0, 0), rot=(0, 0, 0), bend=(0, 0, 0), neck=(0, 0, 0), arch=0.0, sway=0.0, head=(0, 0, 0), steady=0.0, aim=(0, 0, 0),
                jaw=6.0, tail=(0, 0, 0), wing=wing0, wR={}, wL={}, legs=(25, 10, -10, 45, 0), lR=(0, 0, 0, 0, 0), lL=(0, 0, 0, 0, 0))
    K = lambda src=None, **kw: withc(base if src is None else src, **kw)
    A = lambda src=None, **kw: addc(base if src is None else src, **kw)

    def flap(u, amp=42, mid=12, down=0.45, back=-10):
        """Wing controls over one beat; the downstroke runs 0..down."""
        u = u % 1.0
        # phase warped so the downstroke is the quicker, harder half
        w = 0.5 * u / down if u < down else 0.5 + 0.5 * (u - down) / (1 - down)
        ph = 2 * math.pi * w
        lift = mid + amp * math.cos(ph)
        vel = -math.sin(ph)  # < 0 going down
        rec = math.sin(math.pi * (w - 0.5) * 2) if w > 0.5 else 0.0
        lagc = math.sin(ph - 0.7)
        return dict(lift=lift, sweep=back - 8 * math.cos(ph), pitch=-8 * vel - 8, fold=0.02 + 0.26 * rec, spread=4 * max(0, -vel),
                    bend=14 * lagc, curl=22 * math.sin(ph - 1.1), hand=6 * rec), w

    # ---- walk: strong soaring beats
    fly = K(rot=(-8, 0, 0), neck=(10, 0, 0), head=(-4, 0, 0), tail=(4, 6, 0), legs=(36, 14, 4, 75, 2), wing=dict(lift=20, sweep=-12, pitch=-8, level=0.5))

    @m.clip("walk", 1.125, loop=True)
    def walk(p, t):
        t = (t + 0.02) % 1.0
        wg, w = flap(t, amp=40, mid=18, back=-12)
        ph = 2 * math.pi * w
        heave = -math.cos(ph - 0.9)
        c = A(fly, pos=(0, 0, 0.075 * heave), rot=(-4 * math.sin(ph - 0.6), 0, 0), bend=(3 * math.cos(ph - 0.5), 0, 0),
              neck=(6 * math.sin(ph - 0.6), 0, 0), head=(-4 * math.sin(ph - 0.9), 0, 0), jaw=3 * heave,
              tail=(-6 * math.cos(ph - 1.2), 0, 0), legs=(6 * heave, 0, 0, 8 * math.sin(ph - 1.5), 0))
        c["wing"] = {**fly["wing"], **wg}
        c["tlift"] = (6, t - 0.15, 0.8); c["twave"] = (4, t, 0.7)
        pose(p, c)

    # ---- idle: hovering upright
    hov = K(rot=(-22, 0, 0), bend=(-6, 0, 0), neck=(14, 0, 0), arch=8, head=(12, 0, 0), tail=(14, -16, 0), legs=(4, 14, 0, 25, 8),
            wing=dict(lift=20, sweep=-6, pitch=-20, level=0.6))

    @m.clip("idle", 1.5, loop=True)
    def idle(p, t):
        wg, w = flap(t * 2, amp=34, mid=16, down=0.5)
        ph = 2 * math.pi * w
        heave = -math.cos(ph - 0.9)
        wg["sweep"] = 4 - 18 * math.cos(ph)
        wg["pitch"] = wg["pitch"] - 14
        c = A(hov, pos=(0, 0.01 * math.sin(ph), 0.045 * heave), rot=(2 * math.sin(ph - 0.5), 0, 0),
              neck=(3 * heave, 14 * wave(t), 0), head=(-3 * heave, 4 * wave(t, 0.1), 10 * wave(t, 0.05)), jaw=4 * wave(t, 0.3, 2),
              lR=(5 * math.sin(ph - 1.4), 0, 0, 8 * math.sin(ph - 2), 0), lL=(5 * math.sin(ph - 2.0), 0, 0, 8 * math.sin(ph - 2.6), 0))
        c["wing"] = {**hov["wing"], **wg}
        c["tlift"] = (5, 2 * t, 0.8); c["twave"] = (7, t, 0.8)
        pose(p, c)

    # ---- attack: climbs, dives nose first, then flares to rake with the talons and bite
    HIT = 0.42
    rise = K(pos=(0, -0.14, 0.14), rot=(-26, 0, 0), bend=(-8, 0, 0), neck=(-10, 0, 0), arch=-16, head=(30, 0, 0), jaw=26,
             wing=dict(lift=60, sweep=-14, pitch=-10, fold=0.15, curl=10, level=0.5), tail=(14, 10, 0), legs=(-20, 40, 0, 20, 10))
    plunge = K(pos=(0, 0.08, 0.02), rot=(26, 0, 0), bend=(6, 0, 0), neck=(-4, 0, 0), arch=10, head=(-20, 0, 0), jaw=34,
               wing=dict(lift=40, sweep=-30, pitch=0, fold=0.5, bend=10, curl=16, level=0.3), tail=(0, 0, 0), legs=(0, -10, 5, 40, 10))
    strike = K(pos=(0, 0.24, -0.12), rot=(-42, 0, 0), bend=(10, 0, 0), neck=(30, 0, 0), arch=14, head=(-6, 0, 0), jaw=40,
               wing=dict(lift=30, sweep=-22, pitch=-10, fold=0.2, bend=16, curl=22, level=0.6), tail=(32, 0, 0), legs=(-32, -30, 10, 38, 18))
    rake = K(strike, pos=(0, 0.27, -0.15), rot=(-20, 0, 0), jaw=0, neck=(32, 0, 0), head=(-6, 8, 6), legs=(22, 2, -2, 50, 10),
             wing=dict(lift=-10, sweep=-16, fold=0.1, bend=0, curl=10), lR=(-15, 0, 0, 0, 0), tail=(16, 0, 0))
    climb = K(hov, pos=(0, 0.12, -0.05), wing=dict(lift=50, fold=0.25, curl=14))

    @m.clip("attack", 1.0, hit=HIT)
    def attack(p, t):
        c = seq(t, (0, hov), (0.2, rise), (0.31, plunge), (HIT, strike, "l"), (HIT + 0.12, rake, "q"), (0.62, rake), (0.82, climb), (1.0, hov))
        c["tlift"] = (6 * bump(t, 0.2, 1), t * 2, 0.8)
        pose(p, c)

    # ---- hit: layered over flight in battle, so it sits between the two
    flinch = mixc(fly, hov, 0.5)

    @m.clip("hit", 0.375)
    def hit(p, t):
        a = snap(t, 0, 0.25, 2) * (1 - seg(t, 0.28, 1))
        pose(p, A(flinch, bend=(-10 * a, 4 * a, 8 * a), neck=(-26 * a, 20 * a, 0), head=(-24 * a, 14 * a, 18 * a), jaw=26 * a,
                  wing=dict(lift=14 * a, fold=0.2 * a)))

    # ---- death: wings crumple, it tumbles and ends on its side
    LAND = 0.62
    struck = K(pos=(0, -0.06, 0.06), rot=(-25, 15, 10), bend=(-10, 0, 10), neck=(-25, 20, 0), head=(-25, 10, 10), jaw=38,
               wing=dict(lift=55, fold=0.3, curl=20), wL=dict(lift=-30, fold=0.3), legs=(-20, 10, 0, 0, 15), tail=(10, 10, 20))
    tumble = K(pos=(0.03, 0, 0.02), rot=(30, 60, 30), bend=(15, 0, -10), neck=(10, -20, 0), head=(10, 0, 0), jaw=30,
               wing=dict(lift=40, sweep=-10, fold=0.65, curl=30, bend=20), wR=dict(fold=0.15), legs=(10, 20, 0, 40, 10), tail=(0, 20, -30))
    probe = trunk_probe(m, T)
    legR, legL = ([leg.n(i, s_) for i in range(4)] for s_ in "RL")
    probe.gather(only=legR + legL + [tail[-1]])
    for s_, k in (("R", 1), ("L", -1)):
        for i, r in ((0, 0.085), (1, 0.05), (2, 0.035)):
            for u in (0.3, 0.7, 1.0):
                c0 = lerp(leg.J[i], leg.J[i + 1], u) * V(k, 1, 1)
                probe.add(leg.n(i, s_), c0 + np.vstack([np.eye(3), -np.eye(3)]) * r)
    probe.add("head", [H.p(x, y, z) for x in (-0.36, 0.36) for y in (0.1, 0.4) for z in (-0.1, 0.3)] + [H.p(x, y, z) for x in (-0.36, 0.36) for y, z in ((-0.2, 0.6), (-0.5, 0.78))] + [H.p(x, -0.3, 0.2) for x in (-0.5, 0.5)] + [H.p(0, 1.0, -0.1)])
    probe.add("jaw", [H.j(x, y, -0.33) for x in (-0.25, 0.25) for y in (0.2, 0.4)] + [H.j(0, 0.9, -0.25)])
    probe.done()
    core = ["hips", "spine", "chest"]
    ROLL, YAW = 78, 35
    lie = K(pos=(0.05, 0, 0), rot=(0, ROLL, YAW), bend=(8, 0, 0), neck=(20, 0, 0), arch=10, head=(0, 0, 0), jaw=16,
            wing=dict(lift=20, fold=0.6, curl=10), legs=(-10, 10, 0, 30, 0), lR=(-30, 10, 0, 10, -10), lL=(20, 5, 0, 0, -14), tail=(0, 10, 0))
    q0 = m.pose(); D.body(q0, lie)
    lie = addc(lie, pos=(0, 0, 0.025 - probe.low(q0, core)))
    G = rotm(0, ROLL, YAW)
    fw, back = G @ V(0, 1, 0), G @ V(0, 0, 1)
    flat = lambda v, z=0.0: norm(V(v[0], v[1], 0)) + V(0, 0, z)
    neck_dirs = [flat(fw + back * (0.4 - 0.35 * i), -0.4) for i in range(NN)]
    tail_dirs = [flat(-fw - back * (0.15 * i) + fw * 0.02 * i * i, -0.4) for i in range(NT)]
    head_rest = rotm(0, 0, 25) @ G
    # lying on its right side: the right wing spreads beneath, the left drapes over.
    # Targets for the left wing are written as for a right one.
    mir = lambda v: (-v[0], v[1], v[2])
    slumpT = {"R": (tuple(flat(back * 1.0 - fw * 0.5, -0.1)), tuple(flat(fw)), dict(fold=0.45, curl=0)),
              "L": (mir(flat(back * 0.4 - fw * 1.0, -0.25)), mir(flat(back * 1.0 + fw * 0.4, 0.0)), dict(fold=0.45, curl=-6))}
    trad = [r + 0.01 for r in D.trad]
    # keep the tail rolled on its side so the barb lies flat
    tail_ups = [flat(back, 0.0) for _ in tail]

    @m.clip("death", 1.375, land=LAND)
    def death(p, t):
        c = seq(t, (0, flinch), (0.15, struck, "q"), (0.40, tumble), (LAND, lie, "i"))
        b = abs(bounce(t, LAND, LAND + 0.25, 1.0))
        c = addc(c, pos=(0, 0, 0.04 * b), jaw=-6 * seg(t, LAND, 1))
        if t < LAND:
            c = addc(c, wing=dict(lift=15 * math.sin(t * 40) * bump(t, 0.1, LAND)))
        D.body(p, c)
        g = seg(t, 0.45, LAND + 0.05)
        legs(p, c)
        if g > 0:
            lay(p, tail, tail_dirs, trad, -0.6 * (1 - g), g, tail_ups)
            clear_floor(p, probe, tail[-1], [tail[-1]], 0.0, g)
            rest_head(p, probe, neck, neck_dirs, D.nrad, head_rest, g, -0.5 * (1 - g) ** 2)
            clear_floor(p, probe, legR[0], legR, 0.0, g)
            clear_floor(p, probe, legL[0], legL, 0.0, g)
        D.slump(p, c, seg(t, 0.45, LAND + 0.1), slumpT, floor=0.02 - 0.6 * (1 - g) if g > 0 else None)
    return m
