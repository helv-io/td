"""Goblin: a scrawny, big eared scamp in a leather vest, swinging a
studded club."""
from kit import *
from kit.brutes import *

PAL = dict(base="#6e8a24", dark="#3a4e18", light="#9eae3c", warm="#a8822e")
HC = V(0, 0.07, 0.735)


def H(x, y, z):
    return HC + V(x, y, z)


def build():
    m = Model("goblin", unit=1.0, tex=512)
    sh = V(0.125, 0.02, 0.535)
    el = sh + norm((0.6, -0.15, -0.78)) * 0.15
    wr = el + norm((0.4, 0.45, -0.8)) * 0.145
    grip = wr + norm(wr - el) * 0.045
    R = Rig(m, hips=(0, 0, 0.34), spine=(0, 0.005, 0.41), chest=(0, 0.015, 0.48), head=(0, 0.04, 0.60), top=(0, 0.06, 0.93),
            clav=(0.04, 0.02, 0.54), sh=sh, el=el, wr=wr, grip=grip,
            hp=(0.07, 0, 0.32), kn=(0.085, 0.04, 0.19), an=(0.09, -0.01, 0.07), toe=(0.095, 0.11, 0.025),
            jaw=(H(0, -0.01, -0.08), H(0, 0.15, -0.15)), haft=(0.1, 1, 0.4))
    R.k = 1.0
    m.rig = R

    # ------------------------------------------------------------ skin
    def skin_c(t):
        p, n = t.p, t.n
        up = n[:, 2] * 0.5 + 0.5
        c = grad3(PAL["dark"], PAL["base"], PAL["light"], 0.2 + 0.6 * up + (fbm(p, 7, 2, 2) - 0.5) * 0.5)
        d1, _, cid = cells(p, 16, 3)
        c = mix(c, PAL["dark"], sstep(0.3, 0.18, d1) * (cid > 0.7) * 0.4)
        q = p - HC
        c = mix(c, PAL["warm"], sstep(0.2, 0.27, q[:, 1]) * sstep(0.07, 0.04, np.abs(q[:, 0])) * (q[:, 2] > -0.08) * 0.55)
        aq = np.c_[np.abs(q[:, 0]), q[:, 1:]]
        c = mix(c, PAL["warm"], spot(aq, (0.12, 0.12, -0.05), 0.06) * 0.35)
        return c
    skin = Mat(skin_c, "skin", amount=0.25, gloss=0.15)

    # ------------------------------------------------------------ body
    S = m.sculpt(k=0.025, tris=720, blend=0.022, name="body")
    tor = ["hips", "spine", "chest"]
    trunk = stack([(0.28, 0.0, 0.075, 0.06), (0.33, 0.0, 0.10, 0.08), (0.40, 0.01, 0.095, 0.08), (0.47, 0.015, 0.115, 0.088), (0.53, 0.015, 0.125, 0.085), (0.575, 0.015, 0.085, 0.065)], 2.5, 0.03)
    S.add(trunk, tor, skin)
    S.add(ball((0, 0.05, 0.40), (0.075, 0.06, 0.07)), ["hips", "spine"], skin)
    S.add(limb((0, 0.01, 0.55), (0, 0.05, 0.66), 0.06, 0.06), {"chest": 0.5, "head": 0.5}, skin)
    body0 = S.shape()

    # vest: a raised shell with a V neck and bare arm holes
    def vest_f(P):
        x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
        neck = np.where(y > 0.01, (z - 0.46) * 0.8 - x, z - 0.565)
        neck = np.maximum(neck, 0.06 - np.hypot(x, y - 0.02))
        arm = 0.068 - np.sqrt((x - 0.14) ** 2 + (y - 0.02) ** 2 + (z - 0.525) ** 2)
        return np.maximum(np.maximum(neck, arm), 0.33 - z)
    vest = region(vest_f, (-0.2, -0.2, 0.32), (0.2, 0.2, 0.62))
    S.add(body0.grown(0.012).clip(vest, 0.006), tor, skin, k=0.004)

    S.add(ball(sh + V(0.005, 0, 0), 0.048), {"arm.R": 0.8, "clav.R": 0.2}, skin, k=0.015, sym=True)
    S.add(muscle(sh, el, 0.04, 0.043, 0.032), ["arm.R", "fore.R"], skin, k=0.012, sym=True)
    S.add(muscle(el, wr, 0.034, 0.043, 0.032, at=0.35), ["arm.R", "fore.R"], skin, k=0.012, sym=True)
    shorts = hide("#5a3820", "#2e1c10", "#80563a")
    S.add(muscle(R.hp, R.kn, 0.055, 0.052, 0.038), ["thigh.R", "shin.R"], skin, k=0.02, sym=True)
    S.add(limb(R.hp + V(0, 0, 0.01), lerp(R.hp, R.kn, 0.5), 0.066, 0.06), "thigh.R", shorts, k=0.006, sym=True)
    S.add(limb(R.kn, lerp(R.kn, R.an, 0.5), 0.037, 0.032), ["thigh.R", "shin.R"], skin, k=0.012, sym=True)
    S.paint(lambda t: ((t.z < 0.36) & (t.z > 0.25) & (np.abs(t.x) < 0.16)) * 1.0, shorts)

    def vest_c(t):
        d = vest_f(t.p)
        c = mix("#6e4426", "#8a5a34", fbm(t.p, 10, 2, 1))
        c = mix(c, "#3a2214", sstep(-0.012, -0.004, d) * 0.8)
        st = (np.abs(d + 0.02) < 0.004) & (((t.x + t.y + t.z) * 45) % 1 < 0.55)
        c = mix(c, "#c09a68", st * 0.8)
        # baldric from the left shoulder to the right hip
        b = (t.x * 0.75 + (t.z - 0.46) * 0.66)
        along = t.x * 0.66 - (t.z - 0.46) * 0.75
        band_ = sstep(0.02, 0.016, np.abs(b))
        c = mix(c, mix("#4a2c1a", "#2a180e", sstep(0.01, 0.016, np.abs(b))), band_)
        bk = (np.abs(b) < 0.026) & (np.abs(along + 0.03) < 0.024) & (t.y > 0)
        hole = (np.abs(b) < 0.013) & (np.abs(along + 0.03) < 0.012)
        return mix(c, "#b09060", (bk & ~hole) * 1.0)
    vestm = Mat(vest_c, "leather", amount=0.35, gloss=0.15)
    S.paint(lambda t: sstep(0.004, -0.002, vest_f(t.p)) * (body0(t.p) < 0.03), vestm)
    R.S = S
    R.torso = Surf(only(S, lambda b: has(b, "hips", "spine", "chest")))

    head(m, skin)

    # ------------------------------------------------------------ gear
    loc = R.prop("R", haft=(0.3, 1, 0.3))
    R.slip["R"], R.give["R"] = 180, 50
    prof = [(0.032, -0.14), (0.04, -0.118), (0.027, -0.09), (0.027, 0.06), (0.04, 0.14), (0.07, 0.26), (0.088, 0.36), (0.082, 0.42)]
    R.mount("R", club_mesh(prof, 8, 0.12, 4), club_mat(loc, "#74502f", "#3c2818", "#a07a50", "#a88458", wrap=(0.07, 0.15, "#5a3a22")), texel=1.2)
    rad = lambda z: np.interp(z, [p[1] for p in prof], [p[0] for p in prof])
    spots = [(a + i * 60, z, rad(z)) for i, z in enumerate((0.26, 0.325, 0.385)) for a in (0, 120, 240)]
    R.mount("R", knobs(spots, 0.024, 0.026, 5), Mat("#8a7458", "metal", metal=0.3, gloss=0.4, dark="#4a3c2c", light="#c0a888"))

    fr = 0.05
    R.inhand("R", fist_mesh(fr, "R", 3, n=6, detail=0), hand_mat(R, "R", fr, PAL))
    R.inhand("L", claw_mesh(0.05, "L", 3, curl=55, n=4, rows=4), hand_mat(R, "L", 5.0, PAL))
    wrapm = lambda sd: Mat("#6a4226", "leather", dark="#34200f", light="#94683e", pattern="bands", scale=60, axis=X(R.wr - R.el, sd))
    for sd in "RL":
        e_, w_ = X(R.el, sd), X(R.wr, sd)
        m.add(cuff(lerp(e_, w_, 0.45), lerp(e_, w_, 1.02), 0.046, 0.039, 7, prof=[(0, -0.008), (0.15, 0.004), (0.85, 0.004), (1, -0.008)]), "fore." + sd, wrapm(sd))

    front = girth(R, 0.375, 0.05, stitched("#4e301c", "#26160c", "#9a7448", n=40, edge=0.15), th=0.012, n=12, sag=0.008)
    m.add(buckle_mesh(0.034, 0.03, 0.01).xf(basis((0, 1, 0), (0, 0, 1)), front + V(0, 0.004, 0)), "hips", iron("#8a7048", "#4a3a24", "#c8ac78", metal=0.4))
    kilt(R, 0.365, 0.13, shag("#5a3620", "#7a4c2c", "#5e3a22", "#2a180e", 6), shag("#4a2c1a", "#68402a", "#4e301c", "#2a180e", 6, 3), n=6, nu=4, nv=1, flare=0.035, jag=0.4)
    boot(R, hide("#5e3c24", "#2e1c10", "#8a5e3a"), "#33200f", cuffm=hide("#6e4a2c"), s=0.72, top=0.75, n=7, L=1.15)

    R.base["ear"] = V(0, 0)    # (raise, sweep back)
    R.base["ear2"] = V(0, 0)   # the same for the tips, lagging
    R.base["earA"] = 0.0       # right ear up, left ear down

    def ears(p, s):
        for sd in "RL":
            k = sgn(sd)
            for n, ch in (("ear1.", "ear"), ("ear2.", "ear2")):
                up, bk = s[ch]
                up = up + s["earA"] * k
                p.rot(n + sd, 0, -up * k, -bk * k)
    R.extra.append(ears)
    moves(R)
    return m


GW = 0.12


def grin_at(x):
    """Centre height and half height of the grin at x."""
    u = np.clip(np.abs(x) / GW, 0, 1.2)
    return -0.11 + 0.052 * u ** 2, 0.019 * np.sqrt(np.clip(1 - u ** 2, 0, 1))


def head(m, skin):
    S = m.sculpt(k=0.025, tris=700, blend=0.008, res=0.005, texel=1.6, name="head")
    S.add(chunk(H(0, -0.02, 0.04), (0.165, 0.165, 0.15), 2.3), "head", skin)
    S.add(chunk(H(0, 0.05, -0.045), (0.148, 0.125, 0.09), 2.4), "head", skin, k=0.04)
    # cheeks bunched by the grin
    S.add(ball(H(0.11, 0.105, -0.05), (0.058, 0.055, 0.042)), "head", skin, k=0.02, sym=True)
    # brows
    brow = chunk(H(0.066, 0.15, 0.056), (0.072, 0.046, 0.027), 3.0, rot=(12, -24, -22))
    S.add(brow, "head", skin, k=0.015, sym=True)
    # long hooked nose
    S.add(chain([H(0, 0.15, 0.03), H(0, 0.2, 0.0), H(0, 0.24, -0.035), H(0, 0.245, -0.06)], [0.026, 0.032, 0.04, 0.022], n=8), "head", skin, k=0.018)
    S.add(ball(H(0.034, 0.185, -0.045), (0.026, 0.03, 0.022)), "head", skin, k=0.01, sym=True)
    # jaw and pointed chin
    S.add(chunk(H(0, 0.065, -0.135), (0.115, 0.105, 0.045), 2.8, taper=1.25), "jaw", skin, k=0.015)
    S.add(limb(H(0, 0.12, -0.148), H(0, 0.15, -0.165), 0.045, 0.032), "jaw", skin, k=0.02)
    S.add(ball(H(0.1, 0.03, -0.1), (0.045, 0.06, 0.05)), {"jaw": 0.5, "head": 0.5}, skin, k=0.02, sym=True)
    face = S.shape()
    sf0 = Surf(face)
    # sockets
    S.sub(ball(H(0.07, 0.17, 0.014), (0.05, 0.04, 0.038), rot=(0, -14, 0)).cut(brow.grown(-0.004)), "#34441a", k=0.01, sym=True)

    def grin(P):
        q = P - HC
        zc, hh = grin_at(q[:, 0])
        d = np.maximum(np.abs(q[:, 2] - zc) - hh - 0.002, np.abs(q[:, 0]) - GW)
        return np.maximum(np.maximum(d, -face(P) - 0.035), 0.05 - q[:, 1])
    S.sub(region(grin, H(-0.13, 0.04, -0.15), H(0.13, 0.3, -0.04)), "#3a120e", k=0.006)
    S.paint(lambda t: strokes(np.c_[np.abs(t.x), t.z - HC[2]], [[(0.128, -0.075), (0.134, -0.05), (0.125, -0.035)]], 0.006) * (t.y > HC[1] + 0.08) * 0.5, "#34461a")

    for sd in "RL":
        m.add(eye_mesh(X(H(0.07, 0.142, 0.014), sd), 0.044, X((0.3, 1, 0.05), sd), wide=1.12, tall=0.85, deep=0.55, n=10, tilt=-12 * sgn(sd)), "head",
              eye_mat("#f0e4c0", "#1c1008", 0.17, (0.1 * sgn(sd), -0.03), "#b89a70", glow=0.15, ring_c="#6a3a14"), ao=0.15, texel=2.5)

    tooth = Mat("#efe2bc", "bone", amount=0.2)

    def row(spec, sg):
        pts, L = [], []
        for x, l in spec:
            zc, hh = grin_at(x)
            y = sf0.at(H(x, 0.2, zc))[1] - HC[1] - 0.016
            pts.append(H(x, y, zc + sg * hh)); L.append(l)
        return pts, L
    pts, L = row(((-0.088, 0.024), (-0.05, 0.036), (0.012, 0.024), (0.052, 0.034), (0.09, 0.022)), 1)
    teeth(m, pts, (0, 0.1, -1), 0.019, L, "head", tooth, n=4)
    pts, L = row(((-0.07, 0.022), (-0.026, 0.024), (0.032, 0.022), (0.072, 0.02)), -1)
    teeth(m, pts, (0, 0.1, 1), 0.016, L, "jaw", tooth)
    m.point("mouth", "head", H(0, 0.2, -0.1))

    # ears on two bones each
    pts = [H(0.14, -0.02, 0.0), H(0.24, -0.05, 0.025), H(0.34, -0.09, 0.07), H(0.43, -0.14, 0.12)]
    names = m.chain("ear{}.R", "head", [pts[0], lerp(pts[1], pts[2], 0.5), pts[3]], sym=True)
    em = ear_mesh(pts, [0.05, 0.088, 0.062, 0.003], face=(0.35, 1, 0.25), th=0.016, cup=0.4, rows=7)
    w = limb_w(pts[0] - V(0.03, 0, 0), lerp(pts[2], pts[3], 0.3), ["head"] + names)
    m.add(em, w, ear_mat(PAL["base"], "#a8703a", PAL["light"]), sym=True, texel=1.3)


def moves(R):
    m = R.m
    d0, e0 = swing(-8, 0, -28)
    R.base = R.st(hp=(0, 0, -0.035), hr=(4, 0, -10), tr=(12, 0, -4), hd=(-6, 4, 10), look=0.8,
                  fR=(0.025, -0.05, 0), fL=(-0.025, 0.05, 0), aR=(0, 0, -20), aL=(0, 0, 12), kR=(0.5, 1, 0.1), kL=(-0.5, 1, 0.1),
                  hR=(0.25, 0.13, 0.37), dR=d0, nR=e0, eR=(0.7, -0.6, -0.3),
                  hL=(-0.22, 0.13, 0.38), dL=(0.3, 1, 0.4), oL=1.0, eL=(-0.7, -0.6, -0.3), gL=-0.09)

    # ---- idle: fidgety bounce, darting looks, twitching ears
    def idle(t):
        s = R.st()
        b = wave(t, 0, 4)
        look = loopc(t, (0, 0), (0.2, 0), (0.27, 28), (0.45, 28), (0.52, -22), (0.7, -22), (0.78, 0))
        cack = bump(t, 0.78, 0.84, 0.98)
        tw = wobble(t, 0.27, 8, 14) + wobble(t, 0.52, 8, 14)
        R.add(s, hp=(0, 0, 0.008 * b), tr=(2 * b - 8 * cack, 0, look * 0.25), hd=(2 * wave(t, 0.2, 4) - 10 * cack, 5 * wave(t, 0, 1), look),
              jaw=3 + 3 * b + cack * (10 + 8 * wave(t, 0, 16)), cR=(3 * b + 8 * cack, 0), cL=(3 * b + 8 * cack, 0),
              hR=(0, 0, 0.01 * b + 0.03 * cack), hL=(0, 0.01 * wave(t, 0, 2), 0.012 * b + 0.04 * cack),
              ear=(4 * wave(t, 0.1, 4) + 10 * cack, 0), ear2=(8 * wave(t, -0.05, 4) + 14 * tw, 10 * tw), earA=12 * tw)
        s["dR"], s["nR"] = swing(-8 + 5 * wave(t, 0, 2) + 30 * cack, 0, -28)
        return s
    R.clip("idle", 3.0, idle, loop=True)
    I0 = idle(0.0)

    # ---- run: a scrappy, lopsided scamper
    stride, dur = 0.72, 0.625

    def walk(t):
        s = R.st(hr=(10, 0, 0), tr=(16, 0, 0), hd=(-4, 0, 0), look=0.9)
        c = gait(R, s, t, stride, 0.4, 0.065, width=0.01, ahead=-0.01, yaw=8, heel=-8, push=25, kick=0.04, peak=0.4)
        # lowest at mid stance, highest in flight; one step bounces higher
        hop = -math.cos(4 * math.pi * (t - 0.18))
        lop = math.cos(2 * math.pi * (t - 0.43))
        sw = math.cos(2 * math.pi * t - 0.3)
        R.add(s, hp=(0.015 * math.sin(2 * math.pi * t), 0, -0.012 + 0.025 * hop + 0.01 * lop),
              hr=(3 * hop, 5 * sw, 14 * c), tr=(-4 * hop, -6 * sw, -24 * c), hd=(6 * math.cos(4 * math.pi * (t - 0.28)), 8 * sw, 6 * c),
              jaw=8 + 6 * hop, cR=(6, -12 * c), cL=(6, 14 * c),
              ear=(10 * math.cos(4 * math.pi * (t - 0.3)), 16), ear2=(18 * math.cos(4 * math.pi * (t - 0.4)), 10 + 6 * hop), earA=4 * sw,
              ks=(0, -14), kz=8 + 6 * hop)
        s["hL"] = V(-0.22, 0.12 + 0.15 * sw, 0.42 + 0.07 * sw)
        s["hR"] = V(0.26, 0.10 - 0.10 * sw, 0.42 - 0.03 * sw + 0.015 * hop)
        s["dR"], s["nR"] = swing(20 - 25 * sw + 8 * hop, 15, -20)
        return s
    R.clip("walk", dur, walk, loop=True, stride=stride)

    # ---- attack: hop in with a wild overhead bonk
    W0 = R.to_world(I0)

    def one(s, d, f, th, tilt=0, yaw=0, off=None, **kw):
        s = R.st(s, **kw)
        if off is not None:
            s["hL"] = out_from(R, s, "L", off, 0.85)
        return held(R, s, "R", out_from(R, s, "R", d, f), th, tilt, yaw)
    wind = one(R.st(W0, hp=(0.02, -0.06, -0.06), hr=(-4, 0, -18), tr=(-14, 6, -26), hd=(-6, -6, 20), look=0.6, jaw=16, cR=(20, -5), cL=(5, 15),
                    ear=(10, -15), ear2=(10, -15), earA=15, eR=(0.8, 0.3, -0.5)),
               (0.75, 0.1, 0.8), 0.85, 140, 35, -20, off=(-0.3, 1, 0.1))
    wind2 = one(R.add(R.st(wind), tr=(-4, 0, -5), hp=(0, 0, 0.03)), (0.75, 0.0, 0.8), 0.87, 155, 35, -20)
    wind2 = R.add(wind2, fL=(0, 0.03, 0.05), fR=(0, 0, 0.02))
    mid = one(R.st(wind, hp=(0, 0.06, 0.03), hr=(4, 0, -4), tr=(4, 0, -6), jaw=24, fL=(-0.025, 0.16, 0.07), fR=(0.025, -0.02, 0.05), aR=(20, 0, -20),
                   ear=(5, 20), ear2=(0, 25), earA=10, cR=(18, 10)),
              (0.5, 0.7, 0.6), 0.88, 75, 25, -10, off=(-0.8, 0.3, -0.2))
    hit = one(R.st(wind, hp=(0, 0.11, -0.08), hr=(12, 0, 12), tr=(26, -6, 22), hd=(-10, 6, -14), look=0.8, jaw=22, cR=(5, 22), cL=(8, -12),
                   fL=(-0.025, 0.2, 0), fR=(0.025, 0.0, 0), aR=(22, 0, -15), ear=(-15, -15), ear2=(-25, -20), earA=0, eR=(0.8, -0.3, -0.5)),
              (-0.35, 1, -0.35), 0.86, -18, -10, 12, off=(-1, -0.35, -0.1))
    after = one(R.add(R.st(hit), hp=(0, 0.01, -0.015), tr=(5, 0, 4), jaw=-12), (-0.45, 1, -0.5), 0.84, -27, -15, 18, ear=(5, 5), ear2=(15, 10))
    lift_ = one(R.mix(W0, wind, 0.5), (0.8, 0.6, 0.0), 0.85, 60, 30, -30)
    back = one(R.mix(after, W0, 0.5), (0.5, 0.8, -0.4), 0.85, 5, 0, -15, off=(-0.8, 0.1, -0.6))
    tr_ = R.track((0, W0), (0.11, lift_, "l"), (0.22, wind, "o"), (0.27, wind2), (0.34, mid, "i"), (0.42, hit, "l"), (0.5, after, "o"), (0.6, after), (0.8, back, "i"), (1.0, W0, "o"))

    def attack(t):
        s = tr_(t)
        w = wobble(t, 0.42, 5, 7) * (1 - seg(t, 0.8, 1))
        s["ear2"] = s["ear2"] + V(25 * w, 10 * w)
        s["ear"] = s["ear"] + V(10 * w, 0)
        # hop back into place
        u = lin(t, 0.68, 0.92)
        s["fL"] = s["fL"] + V(0, 0, 0.05 * math.sin(math.pi * u))
        s["fR"] = s["fR"] + V(0, 0, 0.03 * math.sin(math.pi * u))
        s["kz"] = 12 * bump(t, 0.3, 0.42, 0.7)
        return s
    R.clip("attack", 0.75, attack, hit=0.42)

    # ---- hit
    def hitf(t):
        a = snap(t, 0, 0.2, 2) * (1 - seg(t, 0.22, 1.0))
        w = wobble(t, 0.08, 3, 4) * (1 - t)
        s = R.add(R.st(I0), tr=(-24 * a, -10 * a, -18 * a), hd=(-20 * a, -14 * a + 10 * w, -20 * a), look=-0.6 * a, jaw=24 * a,
                  cR=(18 * a, 0), cL=(18 * a, 0), hR=(0.06 * a, -0.03 * a, 0.1 * a), hL=(-0.1 * a, 0.0, 0.18 * a),
                  ear=(25 * a, -20 * a), ear2=(35 * w + 15 * a, -20 * a), earA=10 * w)
        s["dR"], s["nR"] = swing(-8 + 35 * a, 15 * a, -28)
        return s
    R.clip("hit", 0.4, hitf)

    # ---- death: bowled clean off his feet
    hull = Hull(m, skip=("prop.R",))
    D0 = R.st(W0, xp=W0["hR"], xd=W0["xd"], xn=W0["xn"])
    pop = R.st(D0, hp=(0, -0.12, 0.10), hr=(-30, 0, 10), tr=(-15, 0, 10), hd=(10, 0, 0), look=0, jaw=28, cR=(20, 0), cL=(20, 0),
               piv=0, aR=(-40, 0, -20), aL=(-20, 0, 20), ear=(-20, -30), ear2=(-30, -30), oR=1, oL=1, eR=(0.5, 0, -1), eL=(-0.5, 0, -1), kf=0.5)
    pop = lie(R, pop, feet={"R": (0.06, 0.2, 0.36), "L": (-0.06, 0.14, 0.26)}, hands={"R": (0.2, 0.12, 0.8), "L": (-0.2, 0.1, 0.82)})
    air = R.st(pop, hp=(0, -0.28, 0.12), hr=(-75, 8, 20), tr=(10, 0, 5), hd=(15, 0, 10), ear=(10, -20), ear2=(20, -30))
    air = lie(R, air, feet={"R": (0.08, 0.16, 0.62), "L": (-0.08, 0.2, 0.52)}, hands={"R": (0.22, 0.05, 0.68), "L": (-0.22, 0.1, 0.62)})
    end = R.st(pop, hp=(0, -0.36, -0.2), hr=(-70, 0, 20), tr=(-18, 0, 0), hd=(-18, 0, 10), jaw=18, cR=(10, 0), cL=(10, 0),
               aR=(-120, 0, -20), aL=(-70, 0, 40), kR=(0.5, 1, 0.3), kL=(-0.6, 1, 0), ear=(-8, -12), ear2=(-12, -15), earA=0, kf=0.3,
               eR=(0.3, -1, 0), eL=(-0.3, -1, 0))
    limbs = dict(feet={"R": (0.1, 0.12, 0.2), "L": (-0.13, 0.2, 0.07)}, hands={"R": (0.24, -0.1, 0.06), "L": (-0.25, 0.02, 0.065)})
    end = settle(R, hull, lie(R, end, **limbs), ("chest", "spine", "hips", "head"), 0.025, keys_=())
    end = lie(R, end, **limbs)
    up = R.add(R.st(end), hp=(0, -0.03, 0.09), hr=(8, 0, 0), tr=(14, 0, 0), hd=(15, 0, 0), fR=(0, -0.03, 0.12), fL=(0, -0.06, 0.16), hR=(0, 0, 0.16), hL=(0, 0, 0.14), ear=(20, -20))
    end2 = R.st(end)
    kick = R.add(R.st(end), fR=(0.03, -0.06, 0.06), fL=(0, -0.04, 0.12), ear=(10, 0))
    dt = R.track((0, D0), (0.12, pop, "o"), (0.27, air, "l"), (0.42, end, "i"), (0.53, up, "o"), (0.64, end2, "i"), (0.74, kick, "o"), (0.86, end, "i"), (1.0, end))
    land = V(0.52, -0.25, 0.04)
    lend = basis((0.6, 0.8, 0.12), (0, 0, -1))
    M0 = basis(W0["dR"], W0["nR"])

    def death(t):
        s = dt(t)
        if t > 0:
            u = lin(t, 0.0, 0.55)
            s["drop"] = 1.0
            s["xp"] = lerp(W0["hR"], land, u) + V(0, 0, 0.45 * 4 * u * (1 - u) + 0.04 * abs(wobble(t, 0.55, 5, 14)))
            M = slerp(M0, lend, u) @ rotm(-360 * ease(u), 0, 0)
            s["xd"], s["xn"] = M[:, 2], M[:, 1]
        w = (wobble(t, 0.42, 6, 8) + 0.6 * wobble(t, 0.64, 6, 9)) * (1 - seg(t, 0.9, 1))
        s["ear2"] = s["ear2"] + V(25 * w, -20 * abs(w))
        return s
    R.clip("death", 1.4, death, land=0.42)
