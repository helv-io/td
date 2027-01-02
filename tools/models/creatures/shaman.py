"""Shaman: a hunched goblin witch doctor in ochre rags, crowned with a horned
skull and leaning on a gnarled staff that cradles a glowing green orb."""
import math
import numpy as np
from kit import *
from kit.undead import *


def build():
    m = Model("shaman", unit=1.0, tex=512, height=0.95)
    B = Rig(m, "R", hip=0.34, hipw=0.09, chest=0.51, neck=0.60, head=0.62, top=0.95, shw=0.15, shz=0.57,
            arm=(0.16, 0.16), spread=36, lean=0.08, ankle=0.07, foot=0.12, stance=0.03, hand=0.048)
    m.rig = B
    K = Kit(m)
    y = B.y

    OC, OD, OL = "#a0701f", "#5a3c12", "#c8963a"
    SK, SKD, SKL = "#6c8a26", "#3a4c16", "#9cb040"
    BONE, BD, BL = "#dcc49a", "#8a6c48", "#f4e6c6"
    RED, RD, RL = "#9c2c18", "#4c120c", "#c44c2a"

    def patches(t, c):
        # darned patches with crude stitches
        _, gap, cid = cells(t.p, 8, 6)
        pm = (cid > 0.8) * 1.0
        c = mix(c, c * np.array([0.72, 0.78, 0.62]), pm)
        st_ = (1 - sstep(0.03, 0.08, gap)) * pm * ((t.z * 110 + t.x * 110) % 1 < 0.55)
        return mix(c, "#2a1a0a", st_ * 0.85)

    def shag(t, c):
        # coarse strands running down the cloth
        f = noise(t.p, (70, 70, 9), 3)
        return c * (0.78 + 0.44 * f)[:, None]
    rag = clothmat(OC, OD, OL, grime="#4e3412", hem=0.35, folds=3, extra=over(patches, shag))
    rag2 = clothmat("#7e6420", "#3e2e10", "#a88a38", grime="#3a2a10", hem=0.4, folds=6, seed=4, extra=over(patches, shag))
    shawl = clothmat("#b0661c", "#5e2e0e", "#d08a34", grime="#6a3a12", hem=0.3, folds=8, seed=2, extra=shag)
    shawl2 = clothmat("#8a5a1c", "#442a0e", "#b07c30", grime="#4a2e10", hem=0.35, folds=8, seed=7, extra=shag)
    bodyc = Mat("#8e6822", "cloth", dark=OD, light=OL, scale=16, amount=0.7, over=over(patches, shag))
    sash = clothmat(RED, RD, RL, grime="#4a1a10", hem=0.3, folds=2)
    leather = leathermat("#64401f", "#2c1a0e", "#8c6440")
    bone = bonemat(BONE, BD, BL)
    hornm = hornmat("#6a4a30", "#b8946c", "#e8d8b8", rings=6)
    skin = Mat(SK, "skin", dark=SKD, light=SKL, amount=0.5, scale=16, gloss=0.15)
    fm = feathermat("#f0e4c8", "#6a4a30", bands=0)
    fm2 = feathermat("#d8bc90", "#7a3a20", bands=3, bandc="#a07a50")

    # ------------------------------------------------------------ head
    hc = V(0, 0.165, 0.705)
    hs = 1.15
    H = lambda x, yy, z: hc + V(x, yy, z) * hs
    r_ = lambda *a: (V(*a) if len(a) > 1 else a[0]) * hs

    def face(t, c):
        q = (t.p - hc) / hs
        x, yy, z = np.abs(q[:, 0]), q[:, 1], q[:, 2]
        c = mix(c, SKD, sstep(0.0, -0.8, t.n[:, 2]) * 0.5)
        # ruddy nose and cheeks
        c = mix(c, "#b07a2c", sstep(0.125, 0.17, yy) * sstep(-0.07, -0.04, z) * (x < 0.04) * 0.75)
        c = mix(c, "#9a8a30", np.exp(-(((x - 0.062) / 0.025) ** 2 + ((z + 0.03) / 0.02) ** 2)) * (yy > 0.04) * 0.5)
        # shadowed sockets and creases
        c = mix(c, "#26320e", np.exp(-(((x - 0.042) / 0.03) ** 2 + ((z - 0.008) / 0.02) ** 2)) * (yy > 0.06) * 0.7)
        cr = line(x, 0.03 + (-0.03 - z) * 0.55, 0.003, 0.004) * (z < -0.025) * (z > -0.09) * (yy > 0.08)
        c = mix(c, "#2a360e", cr * 0.7)
        c = mix(c, "#2a360e", line(z, -0.018 - (x - 0.04) * 0.2, 0.002, 0.003) * (np.abs(x - 0.045) < 0.02) * (yy > 0.07) * 0.6)
        # a dab of red war paint on each cheek
        c = mix(c, "#a83a1c", line(z + (x - 0.07) * 0.4, -0.04, 0.005, 0.004) * (x > 0.06) * (yy > 0.03) * 0.5)
        return c
    fskin = skin.but(over=face)
    S = m.sculpt(k=0.02, tris=520, texel=2.2, name="face", res=0.004)
    S.add(ball(H(0, -0.015, -0.005), r_(0.092, 0.092, 0.08)), "head", fskin)
    S.add(box(H(0, 0.045, -0.05), r_(0.068, 0.058, 0.045), r_(0.032)), "head", fskin)
    S.add(ball(H(0, 0.09, -0.098), r_(0.042, 0.03, 0.026)), "head", fskin)                       # chin
    S.add(ball(H(0.058, 0.07, -0.025), r_(0.034, 0.034, 0.026)), "head", fskin, sym=True)        # cheeks
    S.add(limb(H(0.014, 0.108, 0.022), H(0.075, 0.08, 0.045), r_(0.019), r_(0.015)), "head", fskin, k=0.012, sym=True)  # brow
    S.add(limb(H(0.025, 0.104, -0.018), H(0.06, 0.09, -0.015), r_(0.012), r_(0.01)), "head", fskin, k=0.01, sym=True)   # lower lid
    # long hooked nose
    S.add(chain([H(0, 0.10, 0.015), H(0, 0.135, -0.005), H(0, 0.158, -0.03), H(0, 0.158, -0.05)], [r_(q) for q in (0.017, 0.021, 0.024, 0.015)], n=8), "head", fskin, k=0.012)
    S.add(ball(H(0.02, 0.128, -0.035), r_(0.015)), "head", fskin, k=0.01, sym=True)
    S.sub(ball(H(0.044, 0.11, 0.004), r_(0.028, 0.024, 0.019), (0, -14, -15)), k=0.008, sym=True)
    # scowl
    mouth = [H(-0.052, 0.098, -0.088), H(-0.028, 0.112, -0.074), H(0, 0.116, -0.071), H(0.028, 0.112, -0.074), H(0.052, 0.098, -0.088)]
    S.sub(chain(mouth, r_(0.01), n=9), "#2a120a", k=0.006)
    S.paint(chain(mouth, r_(0.015), n=9), "#2a120a")
    # the chin rides a jaw bone so the shaman can chant
    m.bone("jaw", "head", H(0, 0.0, -0.06), H(0, 0.11, -0.10))

    def jaww(P):
        q = (P - hc) / hs
        mz = -0.071 - 0.017 * np.clip(np.abs(q[:, 0]) / 0.052, 0, 1.3) ** 2
        w = sstep(mz + 0.002, mz - 0.012, q[:, 2]) * sstep(-0.01, 0.06, q[:, 1]) * (1 - sstep(0.06, 0.09, np.abs(q[:, 0])))
        return {"jaw": w, "head": 1 - w}
    S.items = [(op, sh_, jaww if b_ == "head" and i_ in (1, 2) else b_, mt, k_) for i_, (op, sh_, b_, mt, k_) in enumerate(S.items)]
    S.add(limb(H(0, -0.03, -0.05), (0, y(0.58), 0.58), r_(0.05), r_(0.05)), ["head", "chest"], fskin)

    for k in (1, -1):
        e = S.onto(H(0.044 * k, 0.1, 0.004), (0, -1, 0))
        eyeball(m, e + V(0, 0.002, 0), 0.024, (0.2 * k, 1, 0.05), pupil=0.42, tall=0.75)
    tp = S.onto(H(0.034, 0.1, -0.088), (0, -1, 0))
    K.add(thorn(tp + V(0, -0.004, -0.006), tp + V(0.006, 0.012, 0.036), 0.011, 5, rows=2, bend=(0.003, 0.006, 0)), "jaw", bone, sym=True)
    tp = S.onto(H(-0.016, 0.1, -0.068), (0, -1, 0))
    K.add(thorn(tp + V(0, -0.004, 0.004), tp + V(0, 0.006, -0.02), 0.008, 4, rows=1), "head", bone)

    # ears on their own bones
    eb = H(0.085, -0.01, -0.005)
    et = H(0.22, -0.09, 0.035)
    m.bone("ear.R", "head", eb, et, sym=True)
    ear = sweep([eb - V(0.025, 0, 0), lerp(eb, et, 0.3), lerp(eb, et, 0.65) + V(0, 0, 0.01), et], [(0.014, 0.03), (0.014, 0.04), (0.01, 0.025), (0.003, 0.004)], 6, rows=5, side=(0.3, 1, 0.3), cap1=True)
    K.add(ear, "ear.R", skin.but(over=lambda t, c: mix(c, "#8a6a34", sstep(0.4, 0.9, t.n[:, 1]) * (1 - sstep(0.3, 0.7, t.v)) * 0.5)), sym=True)

    # ------------------------------------------------------------ skull headdress
    kc = H(0, 0.008, 0.094)
    kr = 0.135
    Rk = rotm(-4, 0, 0)
    sk = skullhead(m, kc, kr, "head", None, BONE, BD, BL, hole="#1e120a", glow=None, socket="#2a1a10", tris=320, angry=0.3, R=Rk, teeth=6, cracks=0.6, long=0.7, fangs=True)
    Q = sk["P"]
    hp = [Q(0.7, -0.15, 0.3), Q(1.3, -0.15, 0.25), Q(1.75, 0.0, 0.5), Q(1.9, 0.2, 1.0), Q(1.72, 0.35, 1.4)]
    K.add(horn(hp, 0.04, 6, 7, taper=0.8), "head", hornm, sym=True, texel=1.2)
    K.add(along(hp[1], hp[2], [(-0.05, 0.04), (0.4, 0.037)], 6), "head", leather, sym=True)
    K.add(horn([Q(0.5, 0.0, 0.75), Q(0.8, 0.05, 1.0), Q(0.85, 0.15, 1.3)], 0.022, 4, 3), "head", hornm, sym=True)
    K.add(horn([Q(0.7, 0.1, -0.15), Q(1.15, 0.25, -0.2), Q(1.4, 0.5, -0.5)], 0.02, 4, 3), "head", hornm, sym=True)

    # feathers dangling from the horns
    fb = lerp(hp[1], hp[2], 0.15) + V(0, 0, -0.03)
    m.bone("charm.R", "head", fb, fb + V(0.03, 0, -0.15), sym=True)
    K.add(feather(fb, fb + V(0.08, 0.05, -0.14), 0.03, side=(1, 0.4, 0.3), bend=(0.015, 0, 0.01)), "charm.R", fm, sym=True)
    K.add(feather(fb, fb + V(0.06, -0.06, -0.13), 0.024, side=(0.3, 1, 0), bend=(0.015, 0, 0)), "charm.R", fm2, sym=True)
    K.add(crystal(fb, 0.016, 0.018, 0.018, 4), "charm.R", Mat(RED, "bone"), sym=True)
    # rags hanging beside the face
    for i, (yy, L, mt) in enumerate(((0.55, 0.17, Mat(RED, "cloth", dark=RD, light=RL)), (0.25, 0.14, Mat("#c8b48c", "cloth")))):
        a = Q(0.62 + 0.1 * i, yy, -0.3)
        K.add(ribbon([a, a + V(0.035, 0.01, -L * 0.4), a + V(0.045, 0.0, -L * 0.8), a + V(0.045, -0.005, -L)], [0.02, 0.022, 0.018, 0.004], side=(1, 0.6, 0)), "head", mt, sym=True)

    # ------------------------------------------------------------ body
    zs = [0.30, 0.35, 0.41, 0.47, 0.53, 0.58, 0.63, 0.67]
    RX = [0.10, 0.13, 0.135, 0.138, 0.145, 0.145, 0.11, 0.07]
    RY = [0.09, 0.11, 0.12, 0.122, 0.12, 0.115, 0.10, 0.07]
    CY = [0.0, 0.0, 0.02, 0.04, 0.055, 0.06, 0.06, 0.07]

    def tr_(z):
        return np.interp(z, zs, RX), np.interp(z, zs, RY), np.interp(z, zs, CY)

    def on(a, z, lift=0.0):
        rx, ry, cy = tr_(z); t = math.radians(a)
        return V(math.sin(t) * (rx + lift), cy + math.cos(t) * (ry + lift), z)

    def tw(P):
        return along_w(np.interp(P[:, 2], [0.34, 0.43, 0.51, 0.64], [0.4, 1.0, 2.0, 2.8]), ["hips", "spine", "chest"], soft=0.9)
    K.add(stack([(z, *tr_(z)) for z in zs], 10, cap1=True), tw, bodyc)

    # shaggy mantle in two layers, open at the throat and heavy over the back
    def mantle(z0, z1, bulge, r1, n, seed, mt, back=0.05, gap=25):
        ang = lambda u: math.radians(lerp(gap, 360 - gap, u))

        def top(u):
            t = ang(u)
            return V(math.sin(t) * 0.085, 0.08 + math.cos(t) * 0.085, z0 - 0.03 * max(0, math.cos(t)))

        def bot(u):
            t = ang(u)
            bk, fr = max(0, -math.cos(t)), max(0, math.cos(t))
            return V(math.sin(t) * r1, 0.05 + math.cos(t) * r1 * 0.85, z1 - back * bk - 0.03 * fr)
        P, UV = drape(top, bot, n, 3, ragged(n, 0.45, seed), fold=0.014, folds=n / 4, out=lambda u, p: V(math.sin(ang(u)), math.cos(ang(u)), 0),
                      bulge=lambda u, w: V(math.sin(ang(u)), math.cos(ang(u)), 0.8) * bulge * math.sin(w * math.pi))
        K.add(cloth(P, UV, False, centre=(0, 0.05, 0)), "chest", mt)
    mantle(0.64, 0.47, 0.03, 0.21, 20, 3, shawl2, 0.05, 30)
    mantle(0.67, 0.54, 0.035, 0.195, 18, 8, shawl, 0.07, 40)
    # shaggy grey hair and a bunched hood hide the nape
    hair = Mat("#6e6452", "fur", dark="#3a3228", light="#9a907a", scale=40)
    for i, a in enumerate((105, 135, 165, 195, 225, 255)):
        t = math.radians(a)
        o = V(math.sin(t), math.cos(t), 0)
        b0 = H(0, -0.015, 0.04) + o * 0.09
        K.add(leaf(b0, b0 + o * 0.04 + V(0, 0, -0.13 - 0.03 * (i % 2)), 0.04, side=(o[1], -o[0], 0), bend=o * 0.02, rows=3, prof=(0.8, 1.0, 0.8, 0.4, 0.0)), "head", hair)
    K.add(stack([(0.60, 0.12, 0.11, 0.06), (0.65, 0.115, 0.11, 0.07), (0.69, 0.09, 0.09, 0.08)], 8, cap1=True,
                warp=lambda P: P - np.dstack([P[..., 0] * 0, P[..., 0] * 0, 0.07 * np.clip((P[..., 1] - 0.10) / 0.08, 0, 1) * (P[..., 2] > 0.62)])),
          "chest", Mat("#7a4a18", "cloth", dark="#3e200c", light="#a06a2a", pattern="fur", scale=30, over=shag))

    # strap and satchel
    pts = [on(a, z, 0.012) for a, z in ((40, 0.60), (20, 0.555), (0, 0.52), (-28, 0.475), (-58, 0.435))]
    K.add(band(pts, 0.018, 0.01, lambda c: V(c[0], c[1] - tr_(c[2])[2], 0.1)), tw, leather)
    bc = on(-62, 0.365, 0.07)
    m.bone("bag", "hips", on(-62, 0.43, 0.04), bc + V(0, 0, -0.05))
    Rb = rotm(-8, 0, 62)
    K.add(prism(bc, (0.058, 0.03, 0.05), 0.018, Rb, taper=0.92), "bag", leather)
    K.add(cube(bc + Rb @ V(0, 0.012, 0.024), (0.06, 0.024, 0.03), Rb, taper=(0.95, 0.9)), "bag", leathermat("#4a2e18", "#24140a", "#6e4c2e"))
    K.add(stud(bc + Rb @ V(0, 0.036, 0.006), Rb @ V(0, 1, 0), 0.013, 0.01, 5), "bag", bone)
    # a little pouch on the other hip
    pc_ = on(70, 0.38, 0.05)
    K.add(blob(pc_, (0.035, 0.04, 0.045), 6, 3), "hips", leather)

    # red sash with a knot and hanging ends
    redm = Mat(RED, "cloth", dark=RD, light=RL, pattern="bands", scale=55, axis=(0.25, 0, 1), amount=0.6)
    K.add(stack([(0.395, 0.14, 0.125, 0.015), (0.41, 0.152, 0.137, 0.02), (0.445, 0.152, 0.137, 0.03), (0.46, 0.14, 0.125, 0.035)], 10,
                warp=lambda P: P + np.dstack([P[..., 0] * 0, P[..., 0] * 0, -P[..., 0] * 0.1])), "hips", redm)
    kn_ = on(15, 0.425, 0.04)
    K.add(blob(kn_, (0.034, 0.028, 0.032), 6, 4), "hips", redm)

    # ------------------------------------------------------------ robe
    R = Robe(m, "hips", 0.42, 0.14, 0.125, 0.29, flare=1.6, n=6, bones=2, cy=0.02, trail=0.04, phase=30, lens=[0.9, 1.0, 1.1, 1.05, 0.95, 0.95])
    R.layer(rag2, depth=0.95, grow=0.95, cols=20, rows=3, jag=0.4, seed=5, fold=0.014, folds=5)
    rag3 = rag.but(color="#8e6a24")
    for i in range(6):
        R.strip(i, rag if i % 2 == 0 else rag3, width=1.15, start=0.05, end=(1.0, 0.85, 0.95)[i % 3], grow=1.08 + 0.03 * (i % 2), cols=4, rows=3, tip=0.8,
                skew=8 * (1 if i % 2 else -1), jag=0.4, seed=i, bulge=0.05)

    sp_ = [kn_, R.at(18, 0.35, 1.2), R.at(20, 0.72, 1.2)]
    sash_b = m.chain("sash", "hips", sp_)
    for da, L in ((-10, 0.75), (12, 0.58)):
        rb = ribbon([kn_, R.at(18 + da * 0.6, L * 0.4, 1.2), R.at(18 + da, L * 0.8, 1.2), R.at(18 + da * 1.1, L, 1.2)], [0.018, 0.03, 0.032, 0.01], side=(1, -0.3, 0), fold=0.3)
        m.add(rb, uvw(rb, lambda u, v, P, L=L: along_w(v * 2 * L / 0.72, sash_b, "hips", 0.3, 0.8)), sash)

    # ------------------------------------------------------------ limbs
    sh, el, wr, hpj, kn, an = B.sh, B.el, B.wr, B.hp, B.kn, B.an
    K.add(along(sh, el, [(-0.1, 0.05), (0.5, 0.05), (1.0, 0.05), (1.2, 0.04), (1.3, 0.015)], 7, cap1=True), "arm.R", bodyc, sym=True)
    sleevem = clothmat(OC, OD, OL, grime="#4e3412", hem=0.35, folds=4, extra=shag)
    for sd, k in (("R", 1), ("L", -1)):
        e, w_ = el * [k, 1, 1], wr * [k, 1, 1]
        K.add(sleeve(e, w_, 0.05, 0.085, 12, 3, -0.2, 0.8, sag=0.6, jag=0.4, seed=5 + k, down=(-0.3 * k, -1, -0.3)), f"fore.{sd}", sleevem)
        K.add(along(e, w_, [(0.2, 0.034), (1.05, 0.03)], 6), f"fore.{sd}", skin)
        K.add(along(e, w_, [(0.6, 0.037), (0.95, 0.035)], 6), f"fore.{sd}", Mat("#6a4a2c", "leather", pattern="bands", scale=70, axis=B.fd * [k, 1, 1]))
    gR = B.mount_on("R", (0, 1, 0.3))
    gL = B.mount_on("L", (0, 1, 0.3), bone=False)
    K.add(gR(fistmesh(0.052, 1, 0.022)), "hand.R", skin.but(over=fistpaint(B.gloc("R"), 0.052, 1, 3, 0.5, 0.022)), texel=1.3)
    K.add(gL(openhand(0.052, -1, 3, curl=0.6, spread=1.0, length=1.05, thick=1.15)), "hand.L", skin)

    wrap = Mat("#5e4228", "leather", pattern="bands", scale=40, amount=0.7, dark="#2a1c10", light="#86643e")
    K.add(along(hpj, kn, [(0, 0.055), (1, 0.045)], 6), "thigh.R", wrap, sym=True)
    K.add(along(kn, an, [(-0.1, 0.04), (0.15, 0.05), (0.6, 0.046), (1.05, 0.045)], 7), "shin.R", wrap, sym=True)
    K.add(shoe([(-0.06, 0.035, 0.07), (-0.04, 0.052, 0.11), (0.02, 0.056, 0.10), (0.08, 0.062, 0.075), (0.125, 0.054, 0.065, 0.005), (0.15, 0.028, 0.05, 0.015)], 6, at=(an[0], an[1], 0)), "foot.R",
          leathermat("#64401f", "#2a1a0e", "#8a643a", extra=tint("#20140a", lambda t: 1 - sstep(0.012, 0.022, t.z))), sym=True)

    # ------------------------------------------------------------ staff
    G = lambda mesh, mt, **kw: K.add(gR(mesh), "prop.R", mt, **kw)
    wood = woodmat("#5a3a1e", "#26160a", "#8a6034", axis=B.gaxis("R"))
    top = 0.34
    sp = np.array([(0.012, 0, -0.42), (-0.014, 0.01, -0.30), (0.01, -0.008, -0.17), (0, 0, -0.05), (0, 0, 0.05), (-0.016, 0.01, 0.15), (0.014, -0.01, 0.25), (0, 0, top)])
    G(gnarl(sp, [0.012, 0.02, 0.021, 0.022, 0.022, 0.024, 0.028, 0.034], 6, 11, 0.18), wood)
    # a second strand wound round the upper shaft
    hel = []
    for u in np.linspace(0, 1, 9):
        z = lerp(0.08, top + 0.02, u); a = u * TAU * 2.2
        cx, cy = np.interp(z, sp[:, 2], sp[:, 0]), np.interp(z, sp[:, 2], sp[:, 1])
        rr = lerp(0.022, 0.034, u)
        hel.append((cx + rr * math.cos(a), cy + rr * math.sin(a), z))
    G(sweep(hel, [0.008, 0.013, 0.016], 4, rows=0), wood)
    G(thorn((-0.01, 0.008, -0.28), (-0.05, 0.02, -0.24), 0.012, 4, rows=1), wood)
    orr = 0.075
    oc = V(0, 0, top + 0.12)
    # gnarled branches curl up around the orb
    for i, (a0, L, tw_, rr) in enumerate(((0.3, 1.0, 0.9, 0.028), (2.4, 0.85, -0.8, 0.026), (4.4, 0.7, 1.0, 0.024), (3.4, 0.45, 0.5, 0.02))):
        pts = [V(0.012 * math.cos(a0), 0.012 * math.sin(a0), top - 0.07)]
        for u in np.linspace(0.15, 1, 5):
            a = a0 + u * tw_
            pol = lerp(2.8, 2.8 - 2.5 * L, u)
            d = orr + 0.014 + 0.03 * u ** 3
            pts.append(oc + V(math.sin(pol) * math.cos(a) * d, math.sin(pol) * math.sin(a) * d, math.cos(pol) * d + 0.02 * u ** 3))
        G(horn(pts, rr, 5 if i < 2 else 4, 6, taper=0.75), wood)
    ow = B.gpt("R", oc)
    m.bone("orb", "prop.R", ow, ow + B.gaxis("R") * 0.05)

    def orbc(t):
        q = (t.p - ow) / orr
        n_ = fbm(q * 1.0, 1.6, 3, 4)
        sw = np.sin(n_ * 9 + q[:, 2] * 3 + np.arctan2(q[:, 1], q[:, 0]) * 2)
        c = mix("#4c8a06", "#a8c810", sstep(-0.8, 0.9, sw))
        return mix(c, "#e8e040", sstep(0.5, 0.68, n_) * 0.9)
    m.add(blob(ow, orr, 10, 6), "orb", Mat(orbc, "glow", glow=0.75), ao=0, texel=1.5)
    m.point("cast", "orb", ow)
    G(along((0, 0, top - 0.07), (0, 0, top - 0.02), [(0, 0.036), (0.5, 0.043), (1, 0.038)], 6), Mat("#8a6a40", "cloth", pattern="bands", scale=80, axis=B.gaxis("R")))
    for k, L, mt in ((1, 0.16, fm), (-1, 0.13, fm2)):
        b0 = V(0.04 * k, 0.0, top - 0.03)
        G(feather(b0, b0 + V(0.06 * k, 0.02, -L), 0.025, side=(0.7, 0.7, 0), bend=(0.012 * k, 0, 0)), mt)

    K.done()
    # ------------------------------------------------------------ motion
    B.give = {"R": 0.4, "L": 0.5}
    B.sole = (0.14, 0.06)
    B.two = -0.13
    butt = 0.42
    carry = ((0.30, 0.22, 0.47), (0.1, 0.08, 1), (0, 1, -0.1), (0.8, -0.6, -0.5))
    plant = ((0.30, 0.24, butt + 0.005), (0.1, 0.08, 1), (0, 1, -0.1))
    base = B.base(hip=(0, 0, -0.035), tr=(12, 3, 0), hd=(-6, 4, 0), look=0.7, fR=(0.03, -0.05, 0), fL=(-0.03, 0.05, 0), rR=(0, 0, -16), rL=(0, 0, 12),
                  W=carry, WG=plant, wg=1.0, o=(-0.26, 0.17, 0.35), op=(-0.7, -0.7, -0.3),
                  jaw=0.0, ear=0.0, orb=1.0, amp=2.0, trail=0.0, spread=0.0, lie=0.0, flop=0.0)

    def extra(p, s, what, t):
        loop = what in ("walk", "idle")
        n = 2 if what == "walk" else 1
        p.rot("jaw", s["jaw"])
        p.scale("orb", s["orb"])
        for sd, k in (("R", 1), ("L", -1)):
            fl = s["amp"] * wave(t, 0.3 * k, n) if loop else 0.0
            # ear > 0 perks the ears up, < 0 lets them droop
            p.rot(f"ear.{sd}", 0, -k * (s["ear"] + fl), -k * s["trail"])
            p.rot(f"charm.{sd}", s["trail"] * 1.5 + s["flop"] + 2 * fl, -k * (s["spread"] + fl))
        sw = {sd: legswing(p, sd) for sd in "RL"}
        for i, ch in enumerate(R.chains):
            ac = R.ang[i]
            o = R.out(i)
            sd = "R" if o[0] > 0 else "L"
            fw, out = sw[sd]
            push = (max(0, fw * o[1] - 8) * 0.95 + max(0, out - 5) * abs(o[0]) * 0.6 + abs(fw) * 0.08 * abs(o[0])) * (1 - s["lie"])
            fl = s["amp"] * wave(t, i * 0.17, n) if loop else s["flop"] * 0.3
            flare(p, ch[0], ac, push + s["spread"] + fl * 0.5)
            flare(p, ch[1], ac, -push * 0.3 + s["spread"] * 0.4 + fl)
            p.rot(ch[0], s["trail"] * 0.4); p.rot(ch[1], s["trail"] * 0.5)
            if s["lie"] > 0:
                w_ = p.grot("hips") @ (o * 0.5 + V(0, 0, -1))
                hang(p, ch, (w_[0], w_[1], -0.5), 0.75 * s["lie"], floor=0.035, spread=(w_[0], w_[1], 0))
        push = max(0, sw["R"][0] - 8) * 0.95 + max(0, sw["L"][0] - 8) * 0.3
        fl = s["amp"] * 1.5 * wave(t, 0.1, n) if loop else s["flop"] * 0.5
        flare(p, sash_b[0], 18, push + s["spread"] + fl * 0.5)
        flare(p, sash_b[1], 18, -push * 0.3 + fl)
        flare(p, "bag", -62, max(0, sw["L"][0] - 8) * 0.5 + fl * 0.6)
        if s["lie"] > 0:
            hang(p, sash_b, (0, 0, -1), 0.7 * s["lie"], floor=0.03, spread=(0.3, 1, 0))
            for sd, k in (("R", 1), ("L", -1)):
                hang(p, [f"charm.{sd}"], (k, 0, -1), 0.8 * s["lie"], floor=0.03, spread=(k, 0.3, 0))
    B.hooks.append(extra)

    def staff_at(s, tip, d):
        """Stand the staff with its foot at world point `tip`."""
        d = norm(d)
        s["wG"] = V(tip) + d * butt
        s["wGq"] = gear(d, (0, 1, -d[1]))
        s["wg"] = 1.0

    # walk: a hobble, favouring the right leg and leaning on the staff
    stride = 0.46

    def walk(t):
        s = st(base)
        # the good left leg carries the weight longer; the stiff right leg drags through quickly
        oL, pL = B.step(t, stride, 0.64, 0.07, heel=-12, toe=18, kick=12)
        oR, pR = B.step(t - 0.56, stride, 0.46, 0.035, heel=-4, toe=8, kick=6)
        uR = (t - 0.56) % 1
        if uR > 0.46:
            oR = oR + V(0.035 * math.sin(math.pi * (uR - 0.46) / 0.54), 0, 0)
        s["fL"] = oL + V(-0.01, 0.0, 0); s["rL"] = V(pL, 0, 10)
        s["fR"] = oR + V(0.02, -0.01, 0); s["rR"] = V(pR, 0, -18)
        s["kR"] = V(0.5, 1, 0.1)

        def pulse(c, w):
            d = ((t - c + 0.5) % 1) - 0.5
            return math.exp(-(d / w) ** 2)
        lurch = pulse(0.72, 0.13)      # dropping onto the bad leg and the staff
        heave = pulse(0.30, 0.16)      # pushing up off the good leg
        c = math.cos(TAU * t)
        s["hip"] = V(0.03 * lurch - 0.025 * heave, 0.0, -0.05 - 0.03 * lurch + 0.018 * heave)
        s["hr"] = V(4, 7 * lurch - 5 * heave, -8 * c)
        s["tr"] = V(14 + 8 * lurch - 3 * heave, 10 * lurch - 7 * heave, 14 * c)
        s["hd"] = V(-6 + 6 * pulse(0.78, 0.12) - 3 * heave, 4 - 4 * lurch, 4 * c)
        s["ear"] = -14 * pulse(0.80, 0.12) + 6 * heave
        s["flop"] = 10 * pulse(0.82, 0.15)
        s["amp"], s["trail"] = 5.0, 6.0
        s["jaw"] = 3 * lurch
        # the staff swings forward with the bad leg and props the body up
        u = (t - 0.50) % 1
        duty = 0.55
        D = stride * duty
        if u < duty:
            q = u / duty
            ty, tz, lean_ = D * (0.5 - q), 0.0, lerp(-0.22, 0.25, q)
        else:
            q = (u - duty) / (1 - duty)
            e = ease(q)
            ty, tz, lean_ = D * (-0.5 + e), 0.07 * math.sin(math.pi * q), lerp(0.25, -0.22, e)
        staff_at(s, (0.31, 0.24 + ty, tz + 0.005), (0.14, lean_ + 0.12, 1))
        s["o"] = V(-0.27, 0.17 - 0.09 * c, 0.36 + 0.03 * max(0, -c) + 0.03 * lurch)
        return s
    B.clip("walk", 14 / 24, walk, loop=True, stride=stride)

    def idle(t):
        s = st(base)
        b = wave(t)
        add(s, hip=(0.008 * wave(t, 0.25), 0, -0.008 * b), tr=(2.5 * b, 1.5 * wave(t, 0.25), 0), hd=(3 * wave(t, 0.15), 3 * wave(t, 0.3), 12 * wave(t, 0.1)),
            o=(-0.005 * b, 0.012 * wave(t, 0.2), -0.01 * b))
        s["ear"] = 10 * bump(t, 0.55, 0.6, 0.7) - 4 * bump(t, 0.7, 0.74, 0.82)
        s["jaw"] = 6 * max(0, wave(t, 0, 6)) * bump(t, 0.1, 0.2, 0.45)
        s["orb"] = 1 + 0.04 * wave(t, 0, 2)
        return s
    B.clip("idle", 2.8, idle, loop=True)

    def hit(t):
        a = snap(t, 0, 0.18) * (1 - seg(t, 0.25, 1))
        s = st(base)
        add(s, tr=(-22 * a, -8 * a, 16 * a), hd=(-16 * a, -10 * a, 14 * a), o=(-0.06 * a, 0.04 * a, 0.14 * a), w=(0.03 * a, -0.05 * a, 0.05 * a))
        s["look"] = 0.7 - 0.6 * a
        s["wg"] = 1 - a
        s["wq"] = rotm(-18 * a, 12 * a, 0) @ s["wq"]
        s["jaw"] = 16 * a
        s["ear"] = -25 * a
        s["flop"] = -20 * a + 15 * jolt(t, 0.2, 0.7, 2)
        return s
    B.clip("hit", 0.42, hit)

    # attack: hoist the staff in both hands and bonk down with the orb end
    T = Track(base)
    ht = 10 / 23
    T.key(0.13, "e", hip=(0, -0.01, -0.04), tr=(6, 0, -12), wg=0.0, W=((0.16, 0.28, 0.58), (0.2, 0.0, 1), (0, 1, 0), (1, -0.2, -0.6)), two=1.0, op=(-1, 0, -0.6), lvl=0.5)
    T.key(0.26, "o2", hip=(0.01, -0.05, -0.015), hr=(-4, 0, -12), tr=(-16, 6, -22), hd=(0, 0, 0), look=0.8, lvl=1.0, jaw=10.0, ear=12.0, flop=-10.0,
          W=((0.20, 0.20, 0.78), (0.35, -0.5, 0.8), (0, 0.8, 0.5), (1, 0.2, -0.4)), op=(-1, 0.5, -0.3), fL=(-0.03, 0.09, 0.04), rL=(-10, 0, 12))
    T.key(0.36, lambda u: u ** 1.2, hip=(0, 0.02, -0.035), hr=(2, 0, -2), tr=(2, 0, -4), W=((0.16, 0.32, 0.74), (0.1, 0.5, 0.86), (0, 0.86, -0.5), (1, 0, -0.5)),
          fL=(-0.03, 0.12, 0.02))
    T.key(ht, "l", hip=(0, 0.08, -0.07), hr=(6, 0, 8), tr=(18, -3, 12), hd=(-8, 0, 0), look=0.7, jaw=18.0, ear=-15.0, flop=20.0, orb=1.1,
          W=((0.08, 0.40, 0.50), (-0.12, 1, -0.05), (0, -0.05, -1), (1, -0.2, -0.2)), op=(-1, -0.3, -0.2), fL=(-0.03, 0.13, 0), rL=(0, 0, 12), rR=(14, 0, -16))
    T.key(0.52, "o", tr=(16, -3, 12), W=((0.08, 0.40, 0.53), (-0.12, 0.98, 0.18), (0, 0.18, -0.98)), orb=1.0)
    T.key(0.64, "e", hip=(0, 0.07, -0.07), tr=(19, -3, 10), W=((0.09, 0.39, 0.49), (-0.1, 1, -0.08), (0, -0.08, -1)), jaw=6.0, ear=0.0, flop=0.0)
    T.key(0.82, "e", hip=(0, 0.02, -0.045), hr=(1, 0, 2), tr=(13, 2, 2), lvl=0.3, two=0.0, W=((0.27, 0.26, 0.52), (0.1, 0.25, 1), (0, 1, -0.25), (0.8, -0.6, -0.5)),
          fL=(-0.03, 0.09, 0.025), rR=(0, 0, -16), hd=(-6, 3, 0), op=base["op"], jaw=0.0)
    T.home(1.0)
    B.clip("attack", 23 / 24, T, hit=round(ht, 3))

    # cast: crouch, chant with the staff lifted high, then thrust it skyward
    C = Track(base)
    ht = 0.5
    C.key(0.12, "e", hip=(0, 0, -0.07), tr=(22, 0, 0), hd=(8, 0, 0), wg=0.0, lvl=1.0, W=((0.28, 0.28, 0.50), (0.15, 0.2, 1), (0, 1, -0.2), (0.8, -0.6, -0.5)),
          o=(-0.12, 0.28, 0.42), ear=-10.0, spread=4.0)
    C.key(0.30, "o2", hip=(0, -0.01, -0.02), hr=(-3, 0, 0), tr=(-8, -4, -6), hd=(-14, 0, 0), look=0.3, jaw=12.0, ear=10.0, orb=1.1, spread=6.0,
          W=((0.36, 0.22, 0.70), (0.08, 0.12, 1), (0, 1, -0.12), (1, -0.3, -0.6)), o=(-0.36, 0.24, 0.62), op=(-1, -0.4, -0.6))
    C.key(0.42, "e", hip=(0, -0.01, -0.05), tr=(0, -2, -8), hd=(-8, 0, 0), w=(0.35, 0.22, 0.64), o=(-0.30, 0.28, 0.56), orb=1.15, spread=2.0)
    C.key(ht, "i", hip=(0, 0.0, 0.0), hr=(-5, 0, 0), tr=(-16, -6, -4), hd=(-22, 0, 0), jaw=22.0, ear=20.0, orb=1.35, spread=14.0, flop=-15.0,
          W=((0.33, 0.20, 0.82), (0.0, 0.15, 1), (0, 1, -0.15), (1, -0.3, -0.4)), o=(-0.40, 0.20, 0.78), op=(-1, -0.4, -0.5), rR=(18, 0, -16), rL=(18, 0, 12))
    C.key(0.58, "o", hip=(0, 0, -0.005), w=(0.33, 0.21, 0.80), orb=1.2, spread=16.0, flop=10.0)
    C.key(0.76, "e", hip=(0, 0, -0.02), hr=(-2, 0, 0), tr=(-6, -2, -2), hd=(-10, 0, 0), jaw=8.0, ear=8.0, orb=1.08, spread=6.0, flop=0.0,
          w=(0.34, 0.22, 0.70), o=(-0.36, 0.24, 0.60), rR=(0, 0, -16), rL=(0, 0, 12))
    C.home(1.0)

    def cast(t):
        s = C(t)
        # swaying chant through the windup
        k = seg(t, 0.12, 0.22) * (1 - seg(t, 0.40, 0.46))
        sw_ = wave(t, 0, 6)
        add(s, tr=(3 * wave(t, 0.25, 12) * k, 7 * sw_ * k, 6 * sw_ * k), hd=(5 * wave(t, 0.1, 12) * k, 8 * sw_ * k, 0),
            w=(0.03 * sw_ * k, 0.02 * wave(t, 0.25, 6) * k, 0), o=(0.03 * sw_ * k, 0, 0.03 * wave(t, 0.25, 6) * k))
        s["wq"] = rotm(8 * k * wave(t, 0.25, 6), 10 * k * sw_, 0) @ s["wq"]
        s["jaw"] += 8 * k * (0.5 + 0.5 * wave(t, 0, 14))
        s["flop"] += 12 * k * sw_
        r = seg(t, 0.5, 0.55) * (1 - seg(t, 0.7, 0.8))
        add(s, w=(0.006 * r * rattle(t, 14), 0, 0.008 * r * rattle(t, 11, 0.3)))
        return s
    B.clip("cast", 28 / 24, cast, hit=0.5)

    # death: stagger, wobble, and topple onto the back while the staff clatters away
    land = 0.62
    D = Track(base)
    D.key(0.10, "o", hip=(0, -0.05, -0.03), hr=(-6, 0, 6), tr=(-20, -8, 12), hd=(-20, 0, 10), look=0.2, wg=0.0, jaw=20.0, ear=15.0, flop=-20.0,
          W=((0.36, 0.16, 0.62), (0.6, 0.3, 0.75), (0, 1, -0.3)), o=(-0.36, 0.12, 0.58))
    D.key(0.26, "e", hip=(0.02, -0.08, -0.06), hr=(-4, 8, 0), tr=(4, 12, -6), hd=(6, 14, -10), look=0.0, wfree=1.0, jaw=14.0, ear=-10.0, flop=10.0, orb=0.9,
          w=(0.34, 0.12, 0.44), o=(-0.32, 0.14, 0.48), fR=(0.03, -0.10, 0), lvl=0.5, lR=(-60, 12, 70, 20), lL=(-65, 10, 75, 20))
    D.key(0.40, "i", hip=(0, -0.12, -0.16), hr=(-25, 0, 6), tr=(14, 4, 4), hd=(14, 6, 6), fk=1.0, lR=(-75, 12, 80, 0), lL=(-80, 10, 85, 0), lie=0.4, flop=0.0,
          w=(0.34, 0.18, 0.50), o=(-0.34, 0.18, 0.52))
    D.key(land, "i", hip=(0.02, -0.20, -0.22), hr=(-90, 0, 10), tr=(-10, 0, -6), hd=(-12, 0, 10), fk=1.0, lR=(4, 14, 10, 30), lL=(-10, 10, 30, 25),
          lie=1.0, jaw=18.0, ear=-25.0, orb=0.7)
    D.key(0.71, "o", hr=(-85, 0, 10), tr=(-2, 0, -6), hd=(0, 0, 12))
    D.key(0.80, "i", hr=(-91, 0, 10), tr=(-11, 0, -6), hd=(-14, 0, 14), jaw=12.0)
    D.key(1.0, "e", hd=(-12, 0, 15), jaw=14.0, orb=0.55)

    body = ["hips", "spine", "chest"]
    limbs = [f"{b}.{sd}" for b in ("thigh", "shin", "foot") for sd in "RL"]

    def settle(p, s, what, t):
        if what != "death":
            return
        g = seg(t, 0.50, land)
        hop = 0.035 * bump(t, land, 0.71, 0.80) + 0.01 * bump(t, 0.80, 0.86, 0.92)
        if g > 0:
            ground(B, p, g, -0.015 + hop, bones=body)
            p.move("head", 0, -0.03 * g, 0)
        if t > 0.3:
            ground(B, p, 1.0, -0.01, bones=body, only_up=True)
            ground(B, p, 1.0, -0.03, bones=limbs, only_up=True)
        w = seg(t, 0.45, land)
        if w > 0:
            c = p.where("hips"); Rz = rotm(0, 0, 10)
            at = lambda x, y, z: V(c[0], c[1], 0) + Rz @ V(x, y, z)
            kick = 0.06 * bump(t, land, 0.72, 0.82)
            lay_leg(B, p, "R", at(0.20, 0.26, 0.08 + kick), Rz @ V(0.6, 0.2, 1), Rz @ rotm(-55, 0, -30), w)
            lay_leg(B, p, "L", at(-0.18, 0.22, 0.08 + kick * 0.7), Rz @ V(-0.7, 0.2, 1), Rz @ rotm(-40, 0, 35), w)
            lay_arm(B, p, "R", at(0.46, -0.14, 0.06 + kick), (0.2, 0, 1), w)
            lay_arm(B, p, "L", at(-0.45, -0.34, 0.06 + kick), (-0.2, 0, 1), w)
    B.mid.append(settle)
    B.measure()
    # the robe and mantle may sink a little; ground on the trunk itself
    for b in body:
        q = B.cloud[b]
        B.cloud[b] = q[np.abs(q[:, 0]) < 0.16]

    toss = Toss(B, "R", B.posed(D(0.14), "death", 0.14), 0.14, 0.48, (0.68, 0.0, 0.085), gear((0.35, 1, 0.09), (1, -0.35, 0)), arc=0.1)
    B.clip("death", 1.4, D, post=lambda p, s, t: toss(p, t), land=land)
    return m
