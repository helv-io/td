"""Armored Knight: dark full plate, horned great helm, tattered red tabard
and a heavy war hammer."""
import math
import numpy as np
from kit import *
from kit.undead import *


def build():
    m = Model("knight", unit=1.0, tex=512, height=1.0)
    B = Rig(m, "R", hip=0.40, hipw=0.115, chest=0.60, neck=0.73, head=0.76, top=1.0, shw=0.225, shz=0.69,
            arm=(0.17, 0.165), spread=30, lean=0.03, ankle=0.085, foot=0.14, stance=0.025, hand=0.06)
    m.rig = B
    K = Kit(m)
    y = B.y

    IRON, DARK, LITE, EDGE = "#4a4642", "#1c1a1c", "#857e74", "#b0a694"
    plate = steel(IRON, DARK, LITE)
    plate_t = steel(IRON, DARK, LITE, EDGE, edge_v(0.09, 0.09, 0.04))
    plate_b = steel(IRON, DARK, LITE, EDGE, edge_v(0.16, 0.0, 0.05))
    trim = steel("#6e685f", "#2e2b2a", "#a49a8a", metal=0.55)
    under = Mat("#2a2729", "metal", pattern="mail", scale=70, amount=0.8, dark="#121114", light="#4e4a46", metal=0.3, gloss=0.3)
    leather = leathermat("#5a3a22", "#2a1a10", "#7e5634")

    def holes(t, c):
        d1, _, cid = cells(t.p * [1, 1, 0.6], 16, 4)
        return mix(c, "#2a0c0a", (1 - sstep(0.12, 0.2, d1)) * (cid > 0.7) * sstep(0.3, 0.5, t.v))
    red = clothmat("#7a2219", "#3e0f0e", "#a63a2a", grime="#2e1210", hem=0.45, folds=3, extra=holes)

    # ------------------------------------------------------------ torso
    zs = [0.40, 0.46, 0.52, 0.59, 0.65, 0.70, 0.735, 0.76]
    RX = [0.15, 0.172, 0.178, 0.205, 0.222, 0.215, 0.17, 0.11]
    RY = [0.12, 0.138, 0.145, 0.165, 0.172, 0.158, 0.13, 0.10]
    CY = [0.0, 0.004, 0.012, 0.022, 0.03, 0.03, 0.03, 0.03]

    def torso_r(z):
        return np.interp(z, zs, RX), np.interp(z, zs, RY), np.interp(z, zs, CY)

    def on_torso(a, z, lift=0.0):
        """Point on the torso at angle a (degrees, 0 front, + toward +x)."""
        rx, ry, cy = torso_r(z)
        t = math.radians(a)
        s, c = math.sin(t), math.cos(t)
        e = 2 / 2.6
        return V(np.sign(s) * abs(s) ** e * (rx + lift), cy + np.sign(c) * abs(c) ** e * (ry + lift), z)

    def tw(P):
        return along_w(np.interp(P[:, 2], [0.40, 0.50, 0.60, 0.75], [0.3, 1.0, 2.0, 2.8]), ["hips", "spine", "chest"], soft=0.9)

    # one torso shell: red tabard front and back, mail and plate at the flanks
    def tabw(z):
        return np.interp(z, [0.44, 0.54, 0.62, 0.70, 0.76], [0.2, 0.17, 0.14, 0.135, 0.13])

    def torso_col(t):
        ax = np.abs(t.x)
        w = tabw(t.z)
        f = np.sin(t.x * 75 + noise(t.p, 8) * 4) * 0.5 + 0.5
        c = mix("#62190f", "#9a3426", f * 0.7)
        c = mix(c, "#3a0f0d", sstep(0.56, 0.50, t.z) * 0.5)
        c = mix(c, "#221e1e", sstep(0.45, 0.43, t.z))
        c = mix(c, "#3a0f0d", sstep(w - 0.022, w - 0.01, ax) * 0.8)
        # mail shows under the arms and plate across the shoulders
        side = sstep(w - 0.004, w + 0.004, ax)
        mail = mix("#1c1a1c", "#4a4642", (np.sin(t.y * 400) * np.sin(t.z * 400) > 0.2) * 0.7)
        c = mix(c, mail, side)
        sh_ = sstep(0.69, 0.70, t.z - np.maximum(0, 0.12 - ax) * 0.0) * sstep(0.10, 0.11, ax)
        return mix(c, mix(IRON, LITE, 0.3), sh_)
    tabard = Mat(torso_col, "cloth", amount=0.5, scale=16)
    K.add(stack([(z, *torso_r(z)) for z in zs], 14, sq=2.6, cap0=True, cap1=True, phase=90 / 7), tw, tabard, texel=1.3)
    # flank plates
    for sg in (1, -1):
        def fl(u, v, sg=sg):
            z = lerp(0.50, 0.66, v)
            return on_torso(sg * 90 + (u * 2 - 1) * 30, z, 0.008 + 0.006 * (1 - v))
        K.add(patch(fl, 4, 2, flip=True, sharp=40), tw, steel(IRON, DARK, LITE, EDGE, edge_v(0.15, 0, 0.06),
                                                             extra=tint("#151416", lambda t: line(t.v, 0.55, 0.03, 0.04))))

    # gorget
    K.add(stack([dict(z=0.725, rx=0.15, ry=0.14, cy=0.035, keel=0.025, dz=lambda a: -0.025 * np.maximum(np.cos(a), 0) ** 3),
                 dict(z=0.745, rx=0.152, ry=0.142, cy=0.035, keel=0.025, dz=lambda a: -0.025 * np.maximum(np.cos(a), 0) ** 3),
                 dict(z=0.775, rx=0.11, ry=0.108, cy=0.035)], 12, sharp=40), "chest", plate_b)

    # crossed straps, over the shoulders
    def on_x(x, z, fb, lift):
        rx, ry, cy = torso_r(z)
        q = min(abs(x) / rx, 0.999)
        return V(x, cy + fb * (ry * (1 - q ** 2.6) ** (1 / 2.6) + lift), z)

    def strap_path(sgn, lift):
        pts = [on_x(sgn * lerp(-0.15, 0.12, u), lerp(0.495, 0.70, u), 1, lift) for u in np.linspace(0, 1, 7)]
        pts += [on_x(sgn * 0.135, 0.728, 1, lift), V(sgn * 0.142, 0.03, 0.752 + lift)]
        pts += [on_x(sgn * 0.135, 0.728, -1, lift)]
        pts += [on_x(sgn * lerp(0.12, -0.15, u), lerp(0.70, 0.495, u), -1, lift) for u in np.linspace(0, 1, 7)]
        return pts
    strapm = leathermat("#5a3a22", "#2a1a10", "#7e5634", extra=tint("#24160c", lambda t: 1 - sstep(0.2, 0.4, np.minimum(t.u, 1 - t.u) * 1.0 + 0.1), 0.6))
    for sgn in (1, -1):
        K.add(band(strap_path(sgn, 0.004 if sgn > 0 else 0.012), 0.021, 0.012, lambda c: V(c[0] * 0.6, c[1] - 0.03, max(0, c[2] - 0.68) * 3)), tw, strapm)
    bc = on_x(-0.012, 0.60, 1, 0.03)
    K.add(cube(bc, (0.03, 0.01, 0.03), rotm(-8, 45, 0)), "chest", trim, texel=1.5)
    K.add(cube(bc + (0, 0.006, 0), (0.016, 0.01, 0.016), rotm(-8, 45, 0)), "chest", leather)

    # belt and skull buckle
    K.add(stack([(0.44, 0.186, 0.154, 0.004), (0.447, 0.198, 0.166, 0.004), (0.498, 0.2, 0.17, 0.01), (0.505, 0.188, 0.158, 0.01)], 14, sq=2.6, sharp=50),
          "hips", leathermat("#5a3a22", "#2a1a10", "#7e5634", extra=over(tint("#24160c", edge_v(0.14, 0.14, 0.08), 0.7),
                                                                        tint("#a08a68", lambda t: line(t.v, 0.5, 0.06) * ((t.u * 28) % 1 < 0.25), 0.8))))
    sk, loc = miniskull((0, 0.192, 0.474), 0.052)
    K.add(sk, "hips", skullpaint(loc, "#d0bc98", "#6e5a40"), texel=2.5)
    for sx in (0.08, -0.08):
        K.add(cube((sx, 0.17, 0.473), (0.011, 0.01, 0.037), rotm(0, 0, -sx * 200)), "hips", trim)

    # ------------------------------------------------------------ skirt
    panels = []
    spec = [("skF.R", 31, 34, 0.25), ("skF.L", -31, 34, 0.25), ("skS.R", 94, 40, 0.22), ("skS.L", -94, 40, 0.22), ("skB", 180, 58, 0.27)]
    for i, (nm, ac, hw, L) in enumerate(spec):
        def at(a, r, z, g=1.0 + 0.025 * (i % 2) + (0.04 if i == 4 else 0)):
            t = math.radians(a)
            return V(math.sin(t) * 0.19 * r * g, 0.005 + math.cos(t) * 0.158 * r * g, z)
        top = at(ac, 1.0, 0.46); mid = at(ac, 1.25, 0.46 - L * 0.5); bot = at(ac, 1.45, 0.46 - L)
        names = m.chain(nm.replace(".", "{}.") if "." in nm else nm, "hips", [top, mid, bot])
        n = 7 if hw < 40 else 11
        P, UV = drape(lambda u: at(ac + (u * 2 - 1) * hw, 1.0, 0.465), lambda u: at(ac + (u * 2 - 1) * hw * 1.12, 1.42, 0.465 - L),
                      n, 3, ragged(n, 0.42, seed=i + 3), fold=0.012, folds=n / 4, bulge=lambda u, w: norm(at(ac, 1, 0) * [1, 1, 0]) * 0.015 * math.sin(w * 3))
        mesh = cloth(P, UV)
        m.add(mesh, uvw(mesh, lambda u, v, P, names=names: along_w(v * 2, names, "hips", 0.5, 0.8)), red)
        panels.append((nm, ac, names))

    # ------------------------------------------------------------ helm
    hc = V(0, 0.05, 0.0)
    vee = lambda a, d: -d * np.clip(1 - np.abs(np.angle(np.exp(1j * a))) / 1.2, 0, 1)

    def hl(z, rx, ry, keel, v=0.0, inset=0.0):
        return dict(z=z, rx=rx, ry=ry, keel=keel, dz=lambda a: vee(a, v), inset=inset)

    def helm_mesh():
        lv = [hl(0.752, 0.104, 0.112, 0.035, 0.035), hl(0.80, 0.110, 0.118, 0.036, 0.012),
              hl(0.858, 0.114, 0.122, 0.034, 0.012), hl(0.864, 0.114, 0.122, 0.034, 0.012, 1),
              hl(0.890, 0.114, 0.122, 0.034, 0.004, 1), hl(0.896, 0.118, 0.127, 0.036, 0.004),
              hl(0.935, 0.110, 0.118, 0.026), hl(0.972, 0.084, 0.092, 0.012), hl(0.996, 0.04, 0.046, 0.0)]
        n = 14
        ang = np.linspace(0, TAU, n, endpoint=False)
        rows = []
        for L in lv:
            q = sect(n, L["rx"], L["ry"], 2.2, L["keel"])
            if L["inset"]:
                w = np.clip((np.cos(ang) - 0.2) * 3, 0, 1)
                q = q * (1 - 0.16 * w)[:, None]
            rows.append(np.column_stack([q, L["z"] + L["dz"](ang)]))
        return surf(np.array(rows) + hc, True, False, (0, 0, 0.008), sharp=36)

    def helm_paint(t, c):
        q = t.p - hc
        a = np.degrees(np.arctan2(np.abs(q[:, 0]), q[:, 1]))
        z = q[:, 2]
        vv = np.clip(1 - np.radians(a) / 1.2, 0, 1)
        z0, z1 = 0.858 - 0.012 * vv, 0.896 - 0.004 * vv
        slit = sstep(z0, z0 + 0.004, z) * (1 - sstep(z1 - 0.004, z1, z)) * (1 - sstep(60, 72, a))
        c = mix(c, "#0a0606", slit)
        c = mix(c, "#8a1a0a", slit * np.exp(-((a - 28) / 13) ** 2) * 0.9)
        for aa in (17, 31, 45):
            c = mix(c, "#0c0a0a", line(a, aa, 2.0, 1.4) * sstep(0.79, 0.795, z) * (1 - sstep(0.832, 0.837, z)))
        c = mix(c, EDGE, np.clip(line(z, z1 + 0.008, 0.004, 0.006) * (a < 80) + line(z, z0 - 0.006, 0.003, 0.005) * (a < 75), 0, 1) * 0.75)
        c = mix(c, EDGE, (1 - sstep(0.02, 0.08, t.v)) * 0.8)
        # rivets round the back
        c = mix(c, EDGE, (1 - sstep(0.004, 0.008, np.hypot((np.radians((a % 30) - 15)) * 0.11, z - 0.80))) * (a > 80))
        return c
    K.add(helm_mesh(), "head", steel(IRON, DARK, LITE, extra=helm_paint), texel=2.2)
    ridge = [hc + V(0, 0.146, 0.722), hc + V(0, 0.153, 0.79), hc + V(0, 0.155, 0.85), hc + V(0, 0.162, 0.895), hc + V(0, 0.144, 0.937),
             hc + V(0, 0.104, 0.975), hc + V(0, 0.046, 1.0), hc + V(0, -0.046, 0.998), hc + V(0, -0.093, 0.974), hc + V(0, -0.119, 0.935), hc + V(0, -0.124, 0.86), hc + V(0, -0.113, 0.755)]
    K.add(band(ridge, 0.015, 0.011, lambda c: V(0, c[1] - hc[1], (c[2] - 0.88) * 1.3)), "head", trim, texel=1.5)
    glow = Mat(lambda t: mix("#ff3010", "#b00800", sstep(0.005, 0.03, np.abs(np.abs(t.x) - 0.05))), "glow")
    K.add(blob(hc + V(0.053, 0.106, 0.873), (0.036, 0.014, 0.014), 6, 3, rotm(0, -10, -30)), "head", glow, sym=True, ao=0)
    hm = hornmat("#4e3c28", "#a88c62", "#dccfb0", rings=6)
    hp = [hc + V(0.095, 0.0, 0.915), hc + V(0.16, 0.01, 0.912), hc + V(0.205, 0.03, 0.955), hc + V(0.208, 0.05, 1.02), hc + V(0.175, 0.07, 1.075)]
    K.add(horn(hp, 0.04, 7, 7, taper=0.8), "head", hm, sym=True, texel=1.3)
    K.add(along(hc + V(0.10, 0, 0.915), hc + V(0.135, 0.005, 0.914), [(0, 0.05), (0.75, 0.05), (1, 0.042)], 7, sharp=40), "head", trim, sym=True)

    # ------------------------------------------------------------ pauldrons
    pc = B.sh + V(0.02, 0, 0.03)
    m.bone("paul.R", "chest", B.sh + V(-0.04, 0, 0.03), B.sh + V(0.12, 0, 0.0), sym=True)
    R0 = rotm(0, 32, 0)
    # rim dips toward front and back and the crown carries a ridge
    dip = lambda a, i: (-0.035 * np.abs(np.cos(a)) ** 1.5 + 0.0 * a) * max(0.0, 1 - i / 4)

    def crown(P):
        P = P.copy()
        P[..., 2] += 0.018 * np.exp(-(P[..., 1] / 0.05) ** 2) * (P[..., 2] > 0.02)
        return P
    pm = steel(IRON, DARK, LITE, EDGE, edge_v(0.12, 0.0, 0.04),
               extra=over(tint("#121113", lambda t: line(t.v, 0.36, 0.015, 0.03), 0.9),
                          tint(EDGE, lambda t: line(t.v, 0.40, 0.01, 0.03), 0.5)))
    rim = shell([(0.150, -0.045), (0.156, -0.035), (0.150, -0.005), (0.138, 0.0)], 12, sq=3.0, sy=1.05, lip=0.02, dz=dip, sharp=35, phase=15)
    K.add(rim.xf(R0, pc), "paul.R", trim, sym=True)
    dome_ = shell([(0.140, -0.01), (0.138, 0.03), (0.118, 0.075), (0.075, 0.108)], 12, sq=3.0, sy=1.05, lip=0.0, top=0.122, dz=lambda a, i: dip(a, i + 1), sharp=32, phase=15)
    K.add(dome_.warp(crown).sharp(32).xf(R0, pc), "paul.R", pm, sym=True, texel=1.2)
    lm = steel(IRON, DARK, LITE, EDGE, edge_v(0.3, 0.0, 0.08))
    for i, (r, z, tilt) in enumerate(((0.132, -0.10, 42), (0.118, -0.15, 50))):
        l2 = shell([(r * 1.03, z), (r * 1.03, z + 0.018), (r * 0.95, z + 0.085)], 7, arc=(-170, -10), sq=2.8, sy=1.05, lip=0.014, sharp=35,
                   dz=lambda a, j: 0.02 * np.abs(np.cos(a)) ** 2)
        K.add(l2.xf(rotm(0, tilt, 0), pc + V(-0.01, 0, 0.0)), "paul.R", lm, sym=True)
    for a in (-160, -125, -90, -55, -20):
        q2 = sect(1, 0.134, 0.141, 3.0, arc=(a, a + 1))[0]
        q = V(q2[0], q2[1], 0.035)
        K.add(stud(pc + R0 @ q, R0 @ norm(V(q[0], q[1], 0.06)), 0.014, 0.012), "paul.R", trim, sym=True)

    # ------------------------------------------------------------ arms
    sh, el, wr = B.sh, B.el, B.wr
    K.add(along(sh, el, [(-0.1, 0.062), (0.5, 0.064), (1.05, 0.055)], 7), "arm.R", under, sym=True)
    K.add(along(sh, el, [(0.5, 0.074), (0.85, 0.068), (0.92, 0.06)], 8, sharp=40), "arm.R", plate_t, sym=True)
    K.add(blob(el + V(0.005, -0.012, 0), (0.066, 0.066, 0.064), 6, 4), "fore.R", plate, sym=True)
    K.add(thorn(el + V(0.03, -0.04, 0), el + V(0.075, -0.115, 0.0), 0.032, 4, rows=1, sharp=30), "fore.R", trim, sym=True)
    K.add(along(el, wr, [(0.12, 0.06), (0.2, 0.072), (0.55, 0.07), (0.88, 0.08), (0.97, 0.082), (1.0, 0.05)], 8, sharp=40, sq=2.5, cap1=True), "fore.R",
          steel(IRON, DARK, LITE, EDGE, lambda t: np.maximum(edge_v(0.1, 0.0, 0.04)(t), np.maximum(line(t.v, 0.45, 0.03, 0.03), line(t.v, 0.80, 0.04, 0.03))),
                extra=tint("#151416", lambda t: sstep(0.86, 0.9, t.v))), sym=True)
    K.add(blob(wr, 0.05, 6, 4), "hand.R", under, sym=True)

    gR = B.mount_on("R", (0, 1, 0.3))
    gL = B.mount_on("L", (0, 1, 0.3), bone=False)
    for sd, k, g, hf in (("R", 1, gR, 0.024), ("L", -1, gL, 0.0)):
        K.add(g(fistmesh(0.064, k, hf, sharp=50)), f"hand.{sd}", steel("#3c3a3a", "#1a191b", "#5e5a55", extra=fistpaint(B.gloc(sd), 0.064, k, 3, 0.6, hf)), texel=1.3)

    # ------------------------------------------------------------ legs
    hpj, kn, an = B.hp, B.kn, B.an
    K.add(along(hpj, kn, [(-0.15, 0.07), (0.1, 0.086), (0.6, 0.08), (1.0, 0.066)], 8), "thigh.R", plate, sym=True)
    K.add(blob(kn, 0.066, 6, 4), "shin.R", under, sym=True)
    K.add(along(kn, an, [(0.08, 0.068), (0.16, 0.08), (0.42, 0.083), (0.82, 0.076), (0.93, 0.086), (1.0, 0.07)], 8, sharp=40, sq=2.4), "shin.R", plate_t, sym=True)
    kc = kn + V(0, 0.05, 0.005)
    cop = turn([(0.07, -0.03), (0.085, 0.0), (0.062, 0.035), (0.03, 0.055)], 6, cap1=(0, 0, 0.012), sharp=35, phase=30).xf(None, s=(1, 1.15, 1))
    K.add(cop.xf(frame((0.1, 1, 0.15), (1, 0, 0)), kc), "shin.R", plate_b, sym=True)

    def bootm(secs, n=8):
        rows = []
        for yy, w, tp, bt in secs:
            q = sect(n, w, (tp - bt) / 2, 2.7, phase=22.5)
            z = q[:, 1] + (tp + bt) / 2
            z = np.where(q[:, 1] < -(tp - bt) * 0.3, bt, z)
            rows.append(np.stack([q[:, 0], np.full(n, yy), z], 1))
        return surf(rows, True, True, True, sharp=45, flip=True)

    def boot_paint(t, c):
        yy = t.y - an[1]
        c = mix(c, "#16100c", 1 - sstep(0.02, 0.028, t.z))
        for a in (0.07, 0.12):
            c = mix(c, "#120e0c", line(yy, a, 0.004, 0.004) * 0.9)
            c = mix(c, "#8a7a68", line(yy, a + 0.012, 0.003, 0.005) * 0.6)
        return c
    bm = bootm([(-0.09, 0.035, 0.07, 0.0), (-0.07, 0.06, 0.12, 0.0), (0.0, 0.07, 0.145, 0.0), (0.06, 0.076, 0.11, 0.0), (0.12, 0.08, 0.085, 0.0), (0.17, 0.07, 0.068, 0.004), (0.205, 0.045, 0.05, 0.012), (0.218, 0.02, 0.035, 0.018)])
    K.add(bm.xf(None, (an[0], an[1], 0)), "foot.R", Mat("#4a3c32", "leather", dark="#221a14", light="#7a6a5a", metal=0.25, gloss=0.4, over=boot_paint), sym=True)

    # ------------------------------------------------------------ hammer
    hz = 0.50
    wood = woodmat("#5a3a22", "#2a1a10", "#86603a", axis=B.gaxis("R"))
    wrapm = Mat("#3e2618", "leather", pattern="bands", scale=40, axis=B.gaxis("R", (0.3, 0, 1)), amount=0.8)
    G = lambda mesh, mt, **kw: K.add(gR(mesh), "prop.R", mt, **kw)
    G(along((0, 0, -0.26), (0, 0, hz), [(0, 0.023), (1, 0.025)], 6), wood)
    G(along((0, 0, -0.2), (0, 0, 0.22), [(0, 0.028), (1, 0.028)], 6), wrapm)
    G(turn([(0.015, -0.335), (0.042, -0.305), (0.044, -0.28), (0.026, -0.255)], 6, cap0=True, sharp=40), trim)
    G(turn([(0.03, hz - 0.18), (0.04, hz - 0.165), (0.034, hz - 0.14), (0.048, hz - 0.08)], 6, sharp=40), steel("#7a5e34", "#3a2a16", "#b09058", metal=0.6))
    Ry = frame((0, 1, 0), (1, 0, 0))
    gl_ = B.gloc("R")

    def hpaint(t, c):
        q = gl_(t)
        return mix(c, "#121114", line(np.abs(q[:, 1]), 0.112, 0.006, 0.01) * 0.8)
    G(prism((0, 0, 0), (0.07, 0.08, 0.13), 0.016).xf(Ry, (0, 0, hz)), steel("#403e3d", "#1a191b", "#6e6962", extra=hpaint), texel=1.3)
    for s in (1, -1):
        G(prism((0, 0, 0), (0.088, 0.098, 0.034), 0.02, bevel=0.012).xf(Ry, (0, s * 0.152, hz)), steel("#5e5a55", "#2a2828", "#948c80", metal=0.55), texel=1.3)
        G(stud((s * 0.068, 0, hz), (s, 0, 0), 0.042, 0.045), trim)
        for dy in (-0.075, 0.075):
            for dz in (-0.04, 0.04):
                G(stud((s * 0.069, dy, hz + dz), (s, 0, 0), 0.012, 0.01), trim)
    G(stud((0, 0, hz + 0.078), (0, 0, 1), 0.04, 0.06), trim)

    K.done()

    # ------------------------------------------------------------ motion
    B.give = {"R": 0.35, "L": 0.5}
    B.two = -0.17
    B.sole = (0.17, 0.07)
    # hammer shouldered in the right hand, head riding behind the pauldron
    carry = ((0.24, 0.26, 0.67), (0.12, -0.72, 0.68), (0, 0.68, 0.72), (0.7, 0.1, -1))
    base = B.base(hip=(0, 0, -0.035), tr=(7, 0, -4), hd=(2, 0, 0), fR=(0.035, -0.06, 0), fL=(-0.035, 0.06, 0),
                  rR=(0, 0, -14), rL=(0, 0, 10), W=carry, o=(-0.33, 0.12, 0.42), op=(-0.6, -0.8, -0.2), grip2=-0.17, clank=0.0, lie=0.0)

    def extra(p, s, what, t):
        # pauldrons follow the arms partway
        for sd in "RL":
            follow(p, f"paul.{sd}", f"arm.{sd}", 0.35)
            if s["clank"]:
                p.side("paul", sd, 0, 10 * s["clank"])
                p.move(f"paul.{sd}", 0, 0, 0.012 * s["clank"])
        sw = {sd: legswing(p, sd) for sd in "RL"}
        for idx, (nm, ac, names) in enumerate(panels):
            c, sn = math.cos(math.radians(ac)), math.sin(math.radians(ac))
            if nm == "skB":
                push = max(0, -min(sw["R"][0], sw["L"][0])) * 0.9
            else:
                fw, out = sw[nm[-1]]
                push = max(0, fw * c) * 1.0 + max(0, out) * abs(sn) * 0.6 + (max(0, abs(fw)) * 0.15 * abs(sn))
            loop = what in ("walk", "idle")
            amp = 5 if what == "walk" else 1.5
            fl = amp * wave(t, idx * 0.21, 2 if what == "walk" else 1) if loop else 6 * s["clank"]
            flare(p, names[0], ac, push + fl * 0.5)
            flare(p, names[1], ac, -push * 0.35 + fl)
            if s["lie"] > 0:
                o = p.grot("hips") @ V(sn, c, -0.6)
                hang(p, names, (o[0], o[1], -0.8), 0.5 * s["lie"], floor=0.03, spread=(o[0], o[1], 0))
    B.hooks.append(extra)

    # walk: a heavy, deliberate march
    stride, duty = 0.58, 0.6

    def walk(t):
        s = st(base)
        for sd, k, ph in (("R", 1, 0.0), ("L", -1, 0.5)):
            o, pt = B.step(t + ph, stride, duty, 0.085, heel=-14, toe=18, kick=10, ease_f=lambda u: ease(min(1, u * 1.1)))
            s["f" + sd] = o + V(0.02 * k, 0.0, 0)
            s["r" + sd] = V(pt, 0, -8 * k)
        c = math.cos(TAU * t)
        # the body drops hard onto each footfall
        u = (t * 2) % 1
        dip = math.exp(-((u - 0.12) / 0.12) ** 2) + math.exp(-((u - 1.12) / 0.12) ** 2)
        rise = math.sin(math.pi * u) ** 2
        s["hip"] = V(0.028 * math.sin(TAU * t - 0.3), 0.0, -0.05 - 0.022 * dip + 0.012 * rise)
        s["hr"] = V(2, 4 * math.sin(TAU * t - 0.3), 9 * c)
        s["tr"] = V(9 + 3 * dip, -5 * math.sin(TAU * t - 0.3), -4 - 15 * c)
        s["hd"] = V(3 + 3 * dip, 0, 0)
        s["clank"] = 0.5 * dip
        add(s, w=(0, 0.0, -0.012 * dip + 0.006 * rise))
        s["wq"] = rotm(4 * dip - 2 * rise, 0, 0) @ s["wq"]
        s["o"] = V(-0.33, 0.10 - 0.12 * c, 0.42 + 0.03 * max(0, -c))
        return s
    B.clip("walk", 0.92, walk, loop=True, stride=stride)

    def idle(t):
        s = st(base)
        b = wave(t)
        add(s, hip=(0.006 * wave(t, 0.25), 0, -0.008 * b), tr=(2 * b, 0, 0), hd=(2 * wave(t, 0.15), 0, 10 * wave(t, 0.1)),
            w=(0, 0, -0.008 * b), o=(-0.005 * b, 0.01 * wave(t, 0.2), -0.01 * b))
        s["wq"] = rotm(2 * wave(t, 0.1), 0, 0) @ s["wq"]
        return s
    B.clip("idle", 2.6, idle, loop=True)

    def hit(t):
        a = snap(t, 0, 0.2) * (1 - seg(t, 0.25, 1))
        s = st(base)
        add(s, tr=(-16 * a, -6 * a, 14 * a), hd=(-14 * a, -8 * a, 14 * a), w=(0.03 * a, -0.05 * a, 0.04 * a), o=(-0.06 * a, 0.06 * a, 0.12 * a))
        s["look"] = 0.6 - 0.5 * a
        s["wq"] = rotm(-12 * a, 8 * a, 0) @ s["wq"]
        s["clank"] = a + 0.6 * jolt(t, 0.2, 0.6, 3)
        return s
    B.clip("hit", 0.42, hit)

    # attack: heave the hammer overhead in both hands and smash it down
    T = Track(base)
    strike = ((0.04, 0.37, 0.41), (0, 0.93, -0.36), (0, -0.36, -0.93), (1, -0.3, 0.2))
    T.k[0] = (0.0, st(base, WG=strike), "e")
    T.key(0.14, "e", hip=(0, -0.02, -0.045), tr=(0, 0, -14), W=((0.17, 0.24, 0.78), (0.15, -0.1, 1), (0, 1, 0.1), (1, 0, -0.5)), two=1.0, op=(-1, 0, -0.6))
    T.key(0.26, "o2", hip=(0.01, -0.05, -0.02), hr=(-4, 0, -10), tr=(-16, 4, -16), hd=(2, 0, 0), look=0.8,
          W=((0.15, 0.12, 0.90), (0.15, -0.8, 0.6), (0, 0.6, 0.8), (1, 0.3, -0.3)), op=(-1, 0.4, -0.3), fL=(-0.035, 0.10, 0.05), rL=(-10, 0, 10))
    T.key(0.29, "l", tr=(-18, 4, -17), W=((0.15, 0.11, 0.905), (0.15, -0.85, 0.52), (0, 0.52, 0.85)))
    T.key(0.37, lambda u: u ** 1.15, hip=(0, 0.04, -0.05), hr=(3, 0, -2), tr=(6, 0, -4), W=((0.10, 0.28, 0.84), (0.05, 0.45, 0.9), (0, 0.9, -0.45), (1, 0, -0.5)),
          fL=(-0.035, 0.15, 0.02))
    T.key(0.44, "l", hip=(0, 0.10, -0.10), hr=(8, 0, 6), tr=(26, 0, 8), hd=(-8, 0, 0), look=0.7, wg=1.0,
          W=((0.04, 0.36, 0.52), (0, 0.8, -0.6), (0, -0.6, -0.8), (1, -0.2, 0)), op=(-1, -0.3, 0.2), fL=(-0.035, 0.16, 0), rL=(0, 0, 10), rR=(16, 0, -14), clank=1.0)
    T.key(0.50, "o", hip=(0, 0.10, -0.115), tr=(30, 0, 8), clank=-0.4, wG=(0.04, 0.37, 0.435))
    T.key(0.56, "i", wG=(0.04, 0.37, 0.41), clank=0.3)
    T.key(0.68, "e", hip=(0, 0.09, -0.095), tr=(24, 0, 6), clank=0.0)
    T.key(0.84, "e", hip=(0, 0.03, -0.05), hr=(2, 0, 0), tr=(10, 0, -4), look=0.6, wg=0.0, two=0.0, W=((0.22, 0.28, 0.62), (0.1, 0.3, 1), (0, 1, -0.3), (0.8, -0.2, -0.6)),
          fL=(-0.035, 0.10, 0.03), rR=(0, 0, -14), hd=(2, 0, 0), op=base["op"])
    T.home(1.0, WG=strike)
    B.clip("attack", 1.0, T, hit=0.44)

    # death: reel, sag to the knees, then crash onto the back in a clatter
    land = 0.66
    D = Track(base)
    D.key(0.10, "o", hip=(0, -0.05, -0.03), hr=(-6, 0, 6), tr=(-18, -6, 12), hd=(-18, 0, 10), look=0.2,
          W=((0.36, 0.14, 0.72), (0.5, -0.5, 0.7), (0, 0.8, 0.5)), o=(-0.42, 0.1, 0.62), clank=1.0)
    D.key(0.30, "i", hip=(0, -0.03, -0.17), hr=(4, 4, 4), tr=(24, 6, 6), hd=(22, 8, 0), look=0.0,
          fR=(0.04, -0.14, 0.0), fL=(-0.04, -0.08, 0.0), rR=(45, 0, -10), rL=(45, 0, 10), kR=(0.3, 1, -0.2), kL=(-0.3, 1, -0.2),
          W=((0.36, 0.2, 0.48), (0.4, 0.6, 0.6), (0, 0.6, -0.6)), o=(-0.34, 0.18, 0.43), clank=-0.5)
    D.key(0.38, "o", hip=(0, -0.04, -0.16), tr=(18, 6, 6), hd=(16, 8, 0), clank=0.4, wfree=1.0, lR=(-80, 12, 100, 0), lL=(-85, 10, 105, 0))
    D.key(0.50, "i", hip=(0, -0.10, -0.21), hr=(-28, 2, 6), tr=(8, 3, 2), hd=(14, 4, 8), fk=1.0, lR=(-70, 12, 80, 0), lL=(-75, 10, 85, 0), lie=0.5, clank=0.0)
    D.key(land, "i", hip=(0.02, -0.20, -0.25), hr=(-88, 0, 10), tr=(-3, 0, -6), hd=(-6, 0, 28), lR=(4, 14, 10, 30), lL=(-10, 10, 30, 25),
          clank=1.0, lie=1.0)
    D.key(0.74, "o", hr=(-82, 0, 10), tr=(5, 0, -6), hd=(8, 0, 32), clank=-0.6)
    D.key(0.83, "i", hr=(-89, 0, 10), tr=(-4, 0, -6), hd=(-8, 0, 36), clank=0.6)
    D.key(0.90, "o", hd=(-4, 0, 38), clank=-0.3)
    D.key(1.0, "e", hd=(-7, 0, 38), clank=0.0)

    body = ["hips", "spine", "chest"]
    limbs = [f"{b}.{sd}" for b in ("thigh", "shin", "foot") for sd in "RL"]

    def settle(p, s, what, t):
        if what != "death":
            return
        g = seg(t, 0.52, land)
        hop = 0.04 * bump(t, land, 0.74, 0.83) + 0.012 * bump(t, 0.83, 0.89, 0.95)
        if g > 0:
            ground(B, p, g, -0.01 + hop, bones=body)
        if t > 0.38:
            ground(B, p, 1.0, -0.01, bones=body, only_up=True)
            ground(B, p, 1.0, -0.03, bones=limbs, only_up=True)
        w = seg(t, 0.5, land)
        if w > 0:
            c = p.where("hips"); Rz = rotm(0, 0, 10)
            at = lambda x, y, z: V(c[0], c[1], 0) + Rz @ V(x, y, z)
            kick = 0.06 * bump(t, land, 0.75, 0.85)
            lay_leg(B, p, "R", at(0.24, 0.30, 0.11 + kick), Rz @ V(0.6, 0.2, 1), Rz @ rotm(-55, 0, -30), w)
            lay_leg(B, p, "L", at(-0.20, 0.24, 0.11 + kick * 0.7), Rz @ V(-0.7, 0.2, 1), Rz @ rotm(-40, 0, 35), w)
            lay_arm(B, p, "R", at(0.56, -0.22, 0.075 + kick), (0.2, 0, 1), w)
            lay_arm(B, p, "L", at(-0.52, -0.48, 0.075 + kick), (-0.2, 0, 1), w)
    B.mid.append(settle)
    B.measure()

    hQ = gear((0.25, -1, 0), (1, 0.25, 0))
    toss = Toss(B, "R", B.posed(D(0.2), "death", 0.2), 0.2, 0.46, (0.66, 0.30, 0.105), hQ, arc=0.08, hops=((0.12, 0.05), (0.08, 0.015)))
    B.clip("death", 1.5, D, post=lambda p, s, t: toss(p, t), land=land)
    return m
