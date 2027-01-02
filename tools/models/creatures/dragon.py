"""Red Dragon: the boss. A heavy crimson dragon on four legs with a golden
banded belly, ivory horns and spikes, and great bat wings."""
from kit import *
from kit.drakes import *

RED = ("#3c0810", "#92161a", "#cc3c2a")
GOLD = ("#7a3e10", "#c8862a", "#f2c45c")


def build():
    m = Model("dragon", unit=1.0, tex=1024, height=1.15)

    # tail tip -> hips -> chest -> skull: y, z, half width, depth above, depth below
    T = Trunk([
        (-1.420, 0.30, 0.014, 0.016, 0.014),
        (-1.330, 0.19, 0.026, 0.030, 0.025),
        (-1.160, 0.125, 0.040, 0.046, 0.038),
        (-0.960, 0.125, 0.056, 0.064, 0.052),
        (-0.760, 0.185, 0.076, 0.086, 0.070),
        (-0.560, 0.30, 0.102, 0.110, 0.096),
        (-0.380, 0.395, 0.138, 0.140, 0.128),   # 6 hips
        (-0.160, 0.415, 0.142, 0.132, 0.160),   # 7 waist
        (0.06, 0.475, 0.178, 0.158, 0.210),    # 8 chest
        (0.205, 0.565, 0.150, 0.132, 0.172),   # 9 neck base
        (0.295, 0.665, 0.120, 0.108, 0.128),
        (0.345, 0.765, 0.104, 0.096, 0.104),
        (0.415, 0.835, 0.094, 0.088, 0.092),   # 12 skull
    ])
    s_hip, s_mid, s_ch, s_nk, s_hd = (T.mark(i) for i in (6, 7, 8, 9, 12))
    m.bone("hips", "root", T.at(s_hip), T.at(s_mid))
    m.bone("spine", "hips", T.at(s_mid), T.at(s_ch), upper=0.15)
    m.bone("chest", "spine", T.at(s_ch), T.at(s_nk), upper=0.3)
    NN, NT = 5, 8
    ns = np.linspace(s_nk, s_hd, NN + 1)
    neck = m.chain("neck", "chest", [T.at(s) for s in ns])
    for i, b in enumerate(neck):
        m.bones[m.index[b]].upper = min(1.0, 0.5 + 0.25 * i)
    ts = (s_hip - 0.10) * (1 - np.linspace(0, 1, NT + 1) ** 0.9)
    tail = m.chain("tail", "hips", [T.at(s) for s in ts], upper=0.0)
    T.rig([(tail[i], ts[i + 1], ts[i]) for i in range(NT)] + [("hips", ts[0], s_mid), ("spine", s_mid, s_ch), ("chest", s_ch, s_nk)]
          + [(neck[i], ns[i], ns[i + 1]) for i in range(NN)])

    #        y      w     lip    top   shelf  tuck  flare flat
    skull = [(-0.16, 0.20, -0.12, 0.20, 0.00, 0.00, 0.00, 0.3),
             (-0.06, 0.28, -0.14, 0.31, 0.00, 0.00, 0.03, 0.5),
             (0.08, 0.32, -0.14, 0.36, 0.02, 0.00, 0.06, 0.6),
             (0.22, 0.31, -0.13, 0.36, 0.05, 0.02, 0.06, 0.6),
             (0.32, 0.285, -0.125, 0.345, 0.08, 0.06, 0.04, 0.5),
             (0.41, 0.255, -0.12, 0.315, 0.075, 0.07, 0.02, 0.4),
             (0.49, 0.225, -0.115, 0.265, 0.04, 0.03, 0.00, 0.3),
             (0.58, 0.185, -0.115, 0.215, 0.01, 0.00, 0.00, 0.2),
             (0.70, 0.165, -0.125, 0.185, 0.00, 0.00, 0.00, 0.2),
             (0.81, 0.16, -0.145, 0.18, 0.015, 0.00, 0.01, 0.3),
             (0.89, 0.145, -0.16, 0.165, 0.015, 0.00, 0.01, 0.3),
             (0.95, 0.115, -0.165, 0.11, 0.00, 0.00, 0.00, 0.2),
             (0.995, 0.075, -0.16, 0.03, 0.00, 0.00, 0.00, 0.1),
             (1.02, 0.035, -0.15, -0.05, 0.00, 0.00, 0.00, 0.0)]
    jaw = [(0.00, 0.20, -0.24, -0.11), (0.12, 0.28, -0.34, -0.12), (0.30, 0.255, -0.34, -0.115), (0.50, 0.185, -0.29, -0.105),
           (0.70, 0.145, -0.275, -0.115), (0.85, 0.125, -0.29, -0.145), (0.93, 0.09, -0.265, -0.155), (0.97, 0.045, -0.225, -0.165)]
    H = Head(m, neck[-1], T.at(s_hd), 0.355, pitch=14, skull=skull, jaw=jaw, hinge=(0.08, -0.12), gape=3, girth=(1.06, 0.95, 1.05))

    fore = Leg(m, "chest", "fl", [(0.17, 0.13, 0.49), (0.235, 0.05, 0.285), (0.23, 0.14, 0.085)], (0.235, 0.235, 0.04), toes=True)
    hind = Leg(m, "hips", "hl", [(0.135, -0.38, 0.395), (0.205, -0.25, 0.25), (0.205, -0.42, 0.14), (0.205, -0.39, 0.05)], (0.21, -0.30, 0.035))

    W = Wing(m, "chest", (0.115, 0.07, 0.60), span=(1, -0.5, 0.5), lead=(0.1, 0.5, 0.85), elbow=(0.27, -0.02), wrist=(0.34, 0.30),
             fingers=[(30, 0.70, 0.17), (-8, 0.70, 0.13), (-44, 0.60, 0.10), (-80, 0.46, 0.06)],
             anchor=(0.10, -0.27, 0.50), anchor_bone="hips", segs=2, scale=1.0,
             fold=dict(arm=-40, fore=80, hand=-80, gap=7))

    # ---- hide
    hide = Hide(T, RED, GOLD, cell=0.040, plate=0.060, chevron=-0.7, back=0.22,
                width=lambda s: np.interp(s, [0, s_hip, s_mid, s_ch, s_nk, s_hd], [0.8, 0.85, 0.9, 1.0, 1.1, 1.05]))
    sh, el, wr = fore.J
    hp, kn, an, bl = hind.J
    hide.limb([sh + (-0.03, 0, 0.08), sh, el, wr, wr + (0, 0.12, -0.06)], [0.09, 0.10, 0.072, 0.06, 0.06])
    hide.limb([hp + (-0.02, 0, 0.08), hp, kn, an, bl, bl + (0, 0.1, -0.02)], [0.11, 0.12, 0.08, 0.05, 0.05, 0.055])

    def markings(t, c):
        # darker toward the claws
        return c * (0.74 + 0.26 * sstep(0.02, 0.3, t.z))[:, None]
    hide.extra.append(markings)
    skin_m = hide.mat()
    ivory = horn_mat("#8e6e48", "#dccaa0", "#fbf0d4", rings=11, amt=0.6)
    claw = horn_mat("#80643f", "#d8c69c", "#fbf0d8", rings=0)
    fang = horn_mat("#a89270", "#ece2c4", "#fffaea", rings=0)
    spk = Mat(lambda t: ramp3(RED[0], RED[1], RED[2], 0.1 + t.v * 0.85), "scale", pattern="none")

    # ---- body
    S = m.sculpt(k=0.04, tris=4000, res=0.008, blend=0.035)
    S.add(culled(T.sdf(0.03, s_hd, 16, keel=0.25), 0.0, 0.15), lambda P: T.weigh(P), skin_m)
    S.add(ball(H.p(0, 0.0, 0.0), (0.08, 0.07, 0.08)), "head", skin_m)
    S.add(ball((0.09, 0.19, 0.50), (0.09, 0.085, 0.11)), "chest", skin_m, sym=True)
    S.add(ball((0.10, 0.06, 0.585), (0.07, 0.10, 0.065)), "chest", skin_m, sym=True)
    S.add(limb((0.07, 0.20, 0.66), (0.09, 0.33, 0.80), 0.05, 0.04), lambda P: T.weigh(P), skin_m, sym=True)  # neck cords
    f0, f1, f2 = fore.b
    S.add(ball(sh + (0.015, 0, 0.015), (0.09, 0.105, 0.115)), {"chest": 0.4, f0: 0.6}, skin_m, sym=True)
    S.add(limb(sh, el, 0.088, 0.064), [f0, f1], skin_m, sym=True)
    S.add(ball(lerp(sh, el, 0.5) + (0.008, 0.03, 0), (0.066, 0.07, 0.095), rotm(20)), f0, skin_m, k=0.03, sym=True)
    S.add(ball(lerp(sh, el, 0.42) + (0.0, -0.035, 0.01), (0.066, 0.062, 0.095), rotm(20)), f0, skin_m, k=0.03, sym=True)
    S.add(limb(el, wr, 0.066, 0.054), [f0, f1, f2], skin_m, sym=True)
    S.add(ball(lerp(el, wr, 0.3) + (0.008, 0, 0), (0.072, 0.072, 0.085), rotm(-20)), f1, skin_m, k=0.03, sym=True)
    S.add(ball(wr + (0.003, 0.05, -0.04), (0.074, 0.085, 0.046)), f2, skin_m, k=0.025, sym=True)
    h0, h1, h2, h3 = hind.b
    S.add(limb(hp, kn, 0.12, 0.078, flat=0.8), [h0, h1], skin_m, sym=True)
    S.add(ball(lerp(hp, kn, 0.3) + (0.02, 0.0, 0.02), (0.095, 0.125, 0.145), rotm(-35)), {"hips": 0.3, h0: 0.7}, skin_m, sym=True)
    S.add(ball(kn + (0.005, 0.02, 0), 0.07), [h0, h1], skin_m, k=0.03, sym=True)
    S.add(limb(kn, an, 0.074, 0.046), [h0, h1, h2], skin_m, sym=True)
    S.add(ball(lerp(kn, an, 0.3) + (0, -0.03, 0.02), (0.064, 0.075, 0.075)), h1, skin_m, k=0.03, sym=True)
    S.add(limb(an, bl, 0.048, 0.048), [h1, h2, h3], skin_m, sym=True)
    S.add(ball(bl + (0.003, 0.045, -0.012), (0.07, 0.08, 0.04)), h3, skin_m, k=0.025, sym=True)
    foot(m, fore, skin_m, claw, (0.235, 0.225, 0.046), size=0.13, toes=3, spread=22, length=0.8, clawlen=0.72, thick=1.15, S=S)
    foot(m, hind, skin_m, claw, (0.21, -0.315, 0.044), size=0.12, toes=3, spread=20, length=0.8, clawlen=0.7, thick=1.15, S=S, dew=False)
    isolate(S, sides(fore) + sides(hind))
    hide.apply(S)

    # ---- head
    def headcol(t):
        q = H.loc(t.p)
        ax = np.abs(q[:, 0])
        a = q[:, 1] / 0.07
        b = np.arctan2(ax, q[:, 2] + 0.10) * 0.32 / 0.075
        k = scale_k(a, b, seed=5.0, point=0.35)
        fine = 0.75 - 0.3 * sstep(0.5, 0.9, q[:, 1])
        k = 0.5 + (k - 0.5) * fine
        k = k - 0.18 * sstep(0.15, 0.36, q[:, 2]) + 0.12 * sstep(0.12, -0.08, q[:, 2]) + (fbm(t.p, 14, 2, 3) - 0.5) * 0.35
        # shadow pooled round the eye, light along the cheekbone
        de = np.linalg.norm((mx(q) - H.eye_c) / V(0.2, 0.17, 0.11), axis=1)
        k = k - 0.35 * sstep(1.3, 0.6, de)
        c = ramp3(*RED, k)
        lipz = np.interp(q[:, 1], H._sd[:, 0], H._sd[:, 2])
        c = over(c, RED[0], sstep(0.05, 0.0, q[:, 2] - lipz) * 0.6)
        edge = lipz + 0.13 * sstep(0.42, 0.12, q[:, 1]) + 0.018 * np.abs(np.sin(q[:, 1] * 45))
        c = over(c, ramp3(*GOLD, 0.55 + (k - 0.5) * 0.6), sstep(edge + 0.008, edge - 0.008, q[:, 2]) * (q[:, 1] < 0.45))
        d = np.linalg.norm((mx(q) - H.nos) / V(0.035, 0.05, 0.024), axis=1)
        return over(c, "#160404", sstep(1.1, 0.75, d))

    def jawcol(t):
        q = H.jloc(t.p)
        k = scale_k(q[:, 1] / 0.085, (np.abs(q[:, 0]) - q[:, 2]) / 0.085, seed=6.0)
        top = np.interp(q[:, 1], H._jd[:, 0], H._jd[:, 3])
        c = ramp3(*GOLD, 0.62 + (k - 0.5) * 0.5 - 0.3 * sstep(0.05, 0.2, top - q[:, 2]))
        return over(c, "#6a2a10", sstep(0.03, 0.0, top - q[:, 2]) * 0.7)
    mouth_m = Mat(lambda t: mix("#4a0a10", "#9a2626", sstep(0.2, 0.9, H.loc(t.p)[:, 1])), "skin", glow=0.15, pattern="none")
    H.build(Mat(headcol, "scale", pattern="none"), Mat(jawcol, "scale", pattern="none"), mouth_m, sub=2,
            eye_at=0.41, eye_r=(0.12, 0.07), sink=0.0, look=(0.66, 0.72, 0.2))
    H.nos = H.on(0.90, 0.68)
    plate_m = Mat(lambda t: ramp3(*RED, 0.2 + 0.45 * t.v + (fbm(t.p, 40, 2) - 0.5) * 0.5), "scale", pattern="none")
    H.brows(plate_m, 1.2, scowl=1.0, lift=0.25, n=5)
    H.eyes(lambda x, y: ramp3("#b02000", "#f26a00", "#ffb020", 1.0 - np.hypot(x * 0.9, y * 0.8)), glow=0.7, tilt=18, lid=0.4, slit=(0.15, 1.0, "#1a0400"), rim=1.35)
    H.teeth(fang, [(0.38, 0.05, 0.024), (0.47, 0.06, 0.026), (0.56, 0.065, 0.027), (0.65, 0.07, 0.028), (0.74, 0.075, 0.03), (0.84, 0.13, 0.038), (0.925, 0.06, 0.026)],
            [(0.43, 0.045, 0.022), (0.52, 0.05, 0.023), (0.61, 0.055, 0.024), (0.70, 0.06, 0.025), (0.785, 0.08, 0.03), (0.885, 0.05, 0.023)],
            front=[(0.04, 0.045, 0.022)], out=0.012, inset=0.84)
    H.maw(mouth_m, Mat("#a8343c", "skin"), Mat("#ff6a10", "glow", glow=0.9), web=0.32)
    H.put(horn([(0.14, 0.20, 0.24), (0.21, 0.08, 0.40), (0.28, -0.12, 0.50), (0.33, -0.36, 0.53), (0.35, -0.56, 0.62), (0.34, -0.68, 0.80)], 0.125, 8, 14, rings=0.06, power=0.75), ivory, sym=True, texel=1.3)
    H.put(horn([(0.25, 0.14, 0.13), (0.39, 0.02, 0.16), (0.50, -0.16, 0.22), (0.56, -0.32, 0.36)], 0.07, 6, 8, rings=0.05), ivory, sym=True)
    H.put(horn([(0.30, 0.16, -0.01), (0.42, 0.06, -0.02), (0.52, -0.10, 0.03)], 0.05, 5, 5), ivory, sym=True)
    H.put(horn([(0.30, 0.22, -0.10), (0.39, 0.14, -0.15), (0.45, 0.03, -0.16)], 0.038, 5, 4), ivory, sym=True)
    # crest down the crown and snout
    crest = []
    for y, h, w in ((0.70, 0.07, 0.045), (0.60, 0.09, 0.055), (0.50, 0.12, 0.065), (0.38, 0.16, 0.08), (0.24, 0.21, 0.10), (0.10, 0.25, 0.11), (-0.04, 0.25, 0.11)):
        b0 = H.top(y, 0, -0.03)
        crest.append(blade(b0, b0 + V(0, -h * 1.1, h), w, w * 0.42, (0, -1, -0.4), 4, 4, 0.15))
    H.put(join(crest), spk)
    # layered frill round the back of the skull
    fr = []
    for y, fz, ln, w, dz in ((0.29, 0.74, 0.18, 0.06, 0.3), (0.31, 0.34, 0.17, 0.05, 0.05), (0.30, 0.14, 0.13, 0.045, -0.25),
                             (0.15, 0.60, 0.27, 0.07, 0.4), (0.13, 0.40, 0.27, 0.07, 0.12), (0.12, 0.22, 0.22, 0.06, -0.15),
                             (0.0, 0.68, 0.26, 0.075, 0.3), (0.0, 0.48, 0.30, 0.075, 0.22)):
        b0 = H.on(y, fz, -0.04)
        d = norm(V(0.6, -1, dz))
        fr.append(blade(b0, b0 + d * ln, w, w * 0.5, (0.2, -0.3, -1), 4, 4, 0.12))
    b0 = H.top(0.33, 0.42, -0.03)
    fr.append(blade(b0, b0 + V(0.06, -0.15, 0.13), 0.05, 0.025, (0, -1, 0), 4, 4, 0.1))
    H.put(join(fr), spk, sym=True)
    nb = H.top(0.86, 0, -0.03)
    H.put(thorn(nb, nb + V(0, 0.0, 0.17), 0.055, (0, 0.05, 0), 6, 5), ivory)
    gspk = Mat(lambda t: ramp3(*GOLD, 0.35 + t.v * 0.55), "scale", pattern="none")
    H.jput(join([thorn((0, 0.86, -0.27), (0, 0.82, -0.44), 0.055, (0, 0.04, 0), 5, 4), thorn((0, 0.72, -0.26), (0, 0.65, -0.39), 0.045, (0, 0.02, 0), 5, 4),
                 thorn((0, 0.58, -0.26), (0, 0.51, -0.36), 0.038, n=4, rows=3)]), gspk)
    H.jput(join([thorn((0.23, 0.24, -0.28), (0.32, 0.10, -0.38), 0.04, n=4, rows=3), thorn((0.18, 0.42, -0.27), (0.25, 0.32, -0.36), 0.033, n=4, rows=3)]), gspk, sym=True)
    H.mouth(36, 0.86)

    # ---- wings
    W.membrane(membrane_mat(W, "#36080c", "#7c1818", "#b03624", vein="#300608", edge="#40090c"), rows=7, cols=5, icols=7, billow=0.07, scallop=0.26, iscallop=0.24)
    wsp = spar_mat(*RED, length=0.65, cell=0.045, amt=0.55)
    W.bones(wsp, 0.038, claw, n=7, fn=5, lead=1.6, tipclaw=0.10, thumb=0.13, rows=6)
    # spikes along the leading spar and a second thumb
    for u, h in ((0.3, 0.07), (0.55, 0.055)):
        q = W.fcurve(0, u); d = norm(W.fcurve(0, u + 0.05) - q); o = norm(np.cross(W.N, d))
        m.add(blade(q, q + o * h + d * h * 0.8, h * 0.5, h * 0.2, d), W.fweight(0, u), spk, sym=True)
    d2 = norm(W.W - W.E)
    m.add(thorn(W.W, W.W + (d2 * 0.3 - W.A * 0.9 + W.B * 0.2) * 0.11, 0.022, d2 * 0.03, 5, 4, side=W.N), W.fore, claw, sym=True)
    m.add(thorn(W.E, W.E + norm(norm(W.E - W.S) - d2) * 0.09, 0.022, n=5, rows=3), {W.arm: 0.5, W.fore: 0.5}, claw, sym=True)

    # ---- spines and spikes
    def tall(s):
        return float(np.interp(s, [0, 0.25, 0.6, s_hip, s_mid, s_ch, s_nk, s_hd], [0.03, 0.05, 0.07, 0.10, 0.095, 0.125, 0.11, 0.075]))
    ss, s = [], s_hd - 0.09
    while s > 0.14:
        ss.append(s); s -= tall(s) * 0.95
    for i, s in enumerate(ss):
        h = tall(s) * (1.0 if i % 2 == 0 else 0.78)
        spines(m, T, [s], h, spk, width=0.62, thick=0.22, sweep_=0.75, lean=0.2)
    # ivory spikes over the shoulders, elbows and tail
    for dy, dz, h in ((0.03, 0.07, 0.075), (-0.04, 0.05, 0.065), (-0.08, 0.0, 0.05)):
        b0 = sh + V(0.075, dy, dz)
        m.add(thorn(b0, b0 + norm((0.7, -0.8, 0.6)) * h, h * 0.34, (0.01, 0, 0.015), 5, 4), {"chest": 0.3, f0: 0.7}, claw, sym=True)
    for u, h in ((0.05, 0.075), (0.3, 0.06), (0.52, 0.045)):
        b0 = lerp(el, wr, u) + V(0.03, -0.05, 0.0)
        m.add(thorn(b0, b0 + norm((0.5, -1, 0.5)) * h, h * 0.32, (0, 0, -0.01), 5, 4), f1 if u > 0.1 else {f0: 0.4, f1: 0.6}, claw, sym=True)
    for u, h in ((0.25, 0.06), (0.5, 0.045)):
        b0 = lerp(kn, an, u) + V(0.02, -0.06 + 0.03 * u, 0.03)
        m.add(thorn(b0, b0 + norm((0.4, -1, 0.4)) * h, h * 0.32, n=5, rows=3), h1, claw, sym=True)
    # tail spade
    tip, tg, up = T.at(0.0), -T.tan(0.02), T.dorsal(0.02)
    spade_m = horn_mat("#8e6e48", "#dccaa0", "#fbf0d4", rings=0)
    m.add(thorn(tip - tg * 0.06, tip + tg * 0.13, 0.04, up * 0.01, 6, 5, flat=0.6, side=up), tail[-1], spade_m)
    for o, h in ((0.03, 0.10), (0.10, 0.075), (0.17, 0.055)):
        b0 = T.at(o); tg2 = -T.tan(o)
        m.add(thorn(b0, b0 + V(1, 0, 0) * h * 0.8 + tg2 * h * 0.7, h * 0.3, -tg2 * h * 0.15, 5, 4), T.w_at(o), claw, sym=True)
    for o in (0.08, 0.2, 0.32):
        b0 = T.surf(o, 0, 0.7); tg2 = -T.tan(o)
        m.add(thorn(b0, b0 + T.dorsal(o) * 0.06 + tg2 * 0.05, 0.02, n=5, rows=3), T.w_at(o), claw)

    # ---- rig
    D = Drake(m, T, neck, tail, W)
    LEGS = {"fR": (fore, "R"), "fL": (fore, "L"), "hR": (hind, "R"), "hL": (hind, "L")}
    leg0 = dict(off=(0, 0, 0), pitch=0.0, yaw=0.0, roll=0.0, bend=0.0, curl=0.0, free=0.0, foff=(0, 0, 0), frot=(0, 0, 0), fbend=0.0, wpole=(0, 0, 1, 0))

    def legs(p, c):
        for k, (L, s) in LEGS.items():
            L.plant(p, s, floor=-0.008, **{**leg0, **c.get(k, {})})

    def pose(p, c):
        D.body(p, c)
        lay(p, tail, None, D.trad, 0.01)
        legs(p, c)
        D.wings(p, c)
        return p

    wing0 = dict(lift=0, sweep=-18, pitch=-24, fold=0.2, spread=2, bend=0, hand=6, curl=-10, swing=0, twist=0, arm=0, level=0.0)
    base = dict(pos=(0, 0, -0.02), rot=(0, 0, 0), bend=(-3, 0, 0), neck=(4, 0, 0), arch=-8.0, sway=0.0, head=(2, 0, 0),
                steady=0.0, aim=(0, 0, 0), jaw=5.0, tail=(0, 14, 30), wing=wing0,
                wR=dict(lift=0, sweep=0, fold=0, curl=0, bend=0), wL=dict(lift=0, sweep=0, fold=0, curl=0, bend=0),
                fR=dict(leg0, off=(0.01, 0.05, 0)), fL=dict(leg0, off=(0.01, -0.04, 0)),
                hR=dict(leg0, off=(0.01, -0.03, 0)), hL=dict(leg0, off=(0.01, 0.03, 0)))

    def K(src=None, **kw):
        return withc(base if src is None else src, **kw)

    def A(src=None, **kw):
        return addc(base if src is None else src, **kw)

    def flow(*ks):
        """Prepare keys so that targets unused in one key are borrowed from
        a neighbour that uses them."""
        ks = [(k[0], {**k[1], **{l: dict(k[1][l]) for l in LEGS}}, *k[2:]) for k in ks]
        cs = [k[1] for k in ks]

        def fill(get, used, put):
            for i, c in enumerate(cs):
                if used(c):
                    continue
                near = sorted((j for j in range(len(cs)) if used(cs[j])), key=lambda j: abs(j - i))
                if near:
                    put(c, get(cs[near[0]]))
        fill(lambda c: c["aim"], lambda c: c["steady"] > 0, lambda c, v: c.update(aim=v))
        for l in LEGS:
            F = ("foff", "frot", "fbend")
            fill(lambda c: {f: c[l][f] for f in F}, lambda c: c[l]["free"] > 0, lambda c, v: c[l].update(v))
            fill(lambda c: c[l]["wpole"], lambda c: c[l]["wpole"][3] > 0, lambda c, v: c[l].update(wpole=(*v[:3], 0)))
        return lambda t: seq(t, *ks)

    # ---- idle: slow breaths while the head surveys left and right
    @m.clip("idle", 6.0, loop=True)
    def idle(p, t):
        br = wave(t, 0, 2)
        look = glide(t, (0.0, 0), (0.12, 0), (0.24, 26), (0.40, 30), (0.52, 4), (0.62, -22), (0.78, -26), (0.92, 0), loop=True)
        nod = glide(t, (0.0, 0), (0.2, -6), (0.4, 4), (0.55, -4), (0.75, 6), loop=True)
        c = A(pos=(0.006 * wave(t), 0, 0.006 * br), bend=(-2.0 * br, 0.8 * wave(t), look * 0.08),
              neck=(-3 * br + nod, look * 0.6, 0), arch=-3 * br, head=(nod * 0.5 + 1.5 * wave(t, 0.1, 2), look * 0.15, look * 0.5),
              jaw=3 + 3 * wave(t, -0.1, 2) + 10 * bump(t, 0.66, 0.72, 0.84),
              wing=dict(lift=3 * br, fold=-0.03 * br, curl=5 * wave(t, -0.12, 2), sweep=2 * wave(t, 0.2)))
        c["twave"] = (5, t, 0.8)
        c["tlift"] = (1.5, t * 2, 0.7)
        pose(p, c)

    # ---- walk: a heavy four beat prowl
    STRIDE, DUTY = 0.46, 0.66

    @m.clip("walk", 1.9, loop=True, stride=STRIDE)
    def walk(p, t):
        c = K(tail=(3, 12, 0))
        for k, o in {"hL": 0.0, "fL": 0.25, "hR": 0.5, "fR": 0.75}.items():
            front = k[0] == "f"
            L = LEGS[k][0]
            y, z, sw, st = step(t - o, STRIDE, DUTY, 0.10 if front else 0.075, 0.5 if front else 0.6)
            q = dict(leg0)
            if sw < 0:
                push = seg(st, 0.65, 1.0)
                pt = 16 * push
                q.update(off=V(0, y, 0) + L.pivot(pt), pitch=pt, curl=-pt, bend=12 * push)
            else:
                e = math.sin(math.pi * sw)
                pt = track(sw, (0, 16), (0.4, 40 if front else 28), (0.85, -6), (1, 0))
                q.update(off=V(0.015 * e, y, z) + L.pivot(max(pt, 0)), pitch=pt,
                         curl=track(sw, (0, -16), (0.4, 12), (0.85, -10), (1, 0)), bend=track(sw, (0, 12), (0.4, 26), (1, 0)))
            c[k] = q
        s1, c1 = wave(t), math.cos(2 * math.pi * t)
        drop = math.cos(4 * math.pi * (t - 0.31))  # weight lands on each forefoot
        c.update(pos=(0.016 * wave(t, 0.05), 0.0, -0.045 - 0.012 * drop),
                 rot=(1.0 + 1.2 * math.cos(4 * math.pi * (t - 0.06)), 3.0 * wave(t, 0.1), 4 * wave(t, 0.0)),
                 bend=(1 + 1.5 * drop, -4.5 * wave(t, 0.1), -8 * wave(t, 0.0)),
                 neck=(12 + 3 * math.cos(4 * math.pi * (t - 0.38)), 6 * wave(t, -0.05), 0), arch=4.0,
                 head=(-10 - 2 * math.cos(4 * math.pi * (t - 0.45)), 2 * s1, -3 * wave(t, -0.1)), jaw=6 + 2 * drop,
                 twave=(11, t - 0.1, 0.9), tlift=(2.5, 2 * t, 0.8))
        c["wing"] = addc(wing0, lift=-2 + 7 * math.cos(4 * math.pi * (t - 0.42)), fold=0.06, curl=9 * math.cos(4 * math.pi * (t - 0.52)),
                         sweep=3 * math.cos(4 * math.pi * (t - 0.4)))
        c["wR"] = dict(lift=4 * s1, sweep=-4 * c1); c["wL"] = dict(lift=-4 * s1, sweep=4 * c1)
        pose(p, c)

    # ---- attack: rears, then lunges with a bite while the right claw rakes
    HIT = 0.42
    wind = K(pos=(-0.03, -0.05, -0.04), rot=(-5, -5, -5), bend=(-8, -6, -10), neck=(-22, 10, 0), arch=-20, head=(20, 0, 6), jaw=34,
             tail=(8, 20, 10), wing=dict(lift=2, sweep=-10, pitch=-16, fold=0.08, spread=6, curl=-4, level=0.5),
             fR=dict(free=1.0, foff=(0.16, 0.20, 0.34), frot=(-90, -15, -10), curl=-20))
    bite = K(pos=(0.01, 0.10, -0.04), rot=(1, 2, 4), bend=(3, 3, 8), neck=(20, -6, 0), arch=14, head=(-24, -6, -4), jaw=32,
             tail=(2, 6, 36), wing=dict(lift=-2, sweep=-4, pitch=-16, fold=0.15, curl=-20, level=0.5),
             fR=dict(free=1.0, foff=(0.09, 0.38, 0.30), frot=(-50, 5, 8), curl=5))
    shut = K(bite, pos=(0.015, 0.11, -0.05), jaw=0, head=(-20, 8, 4), neck=(22, -4, 0),
             fR=dict(free=1.0, foff=(-0.08, 0.24, 0.16), frot=(-5, 15, 30), curl=20), wing=dict(lift=0, curl=-12))
    att = flow((0, base), (0.28, wind), (0.33, A(wind, jaw=4, neck=(-3, 0, 0))), (HIT, bite, "i"), (HIT + 0.07, shut, "q"), (0.62, shut), (1.0, base))

    @m.clip("attack", 1.0, hit=HIT)
    def attack(p, t):
        c = att(t)
        c = addc(c, head=(0, 10 * tremor(t, 5) * bump(t, 0.48, 0.55, 0.75), 0))
        c["twave"] = (6 * bump(t, 0.2, 1.0), t * 1.5, 0.8)
        pose(p, c)

    # ---- hit: head and neck snap back
    @m.clip("hit", 0.5)
    def hit(p, t):
        a = snap(t, 0, 0.2, 2) * (1 - seg(t, 0.24, 1.0))
        o = bounce(t, 0.16, 0.9, 1.5)
        pose(p, A(bend=(-5 * a, 0, 3 * a), neck=(-30 * a + 4 * o, 22 * a, 8 * a), arch=-14 * a, head=(-22 * a + 6 * o, 14 * a, 20 * a), jaw=24 * a,
                  wing=dict(lift=6 * a, fold=0.06 * a)))

    # ---- roar: gathers, rears drawing breath, bellows at the sky
    RH = 0.57
    gather = K(pos=(0, -0.02, -0.06), rot=(3, 0, 0), bend=(5, 0, 0), neck=(18, 0, 0), arch=8, head=(4, 0, 0), jaw=2,
               wing=dict(lift=-6, sweep=-6, fold=0.5, curl=-16), tail=(-2, 8, 20))
    tuck = dict(free=1.0, foff=(0.02, 0.08, 0.17), frot=(55, 0, 10), curl=30)
    rear = K(pos=(0, -0.08, -0.01), rot=(-22, 0, 0), bend=(-12, 0, 0), neck=(-4, 0, 0), arch=-24, head=(32, 0, 0), jaw=8,
             wing=dict(lift=2, sweep=0, pitch=-16, fold=0.4, curl=-16, hand=0, level=0.8), tail=(20, 0, 15),
             fR=tuck, fL=dict(tuck, foff=(0.02, 0.05, 0.15)), hR=dict(bend=14), hL=dict(bend=14))
    deep = A(rear, rot=(-3, 0, 0), arch=-6, wing=dict(fold=0.08))
    clawup = dict(free=1.0, foff=(0.13, 0.10, 0.17), frot=(15, -25, -15), curl=-15)
    bellow = K(pos=(0, -0.07, 0.01), rot=(-25, 0, 0), bend=(-14, 0, 0), neck=(-18, 0, 0), arch=10, head=(0, 0, 0), steady=1.0, aim=(-68, 0, 0), jaw=46,
               wing=dict(lift=-8, sweep=-4, pitch=-24, fold=-0.1, spread=12, curl=6, hand=-4, level=0.9), tail=(24, 10, 0),
               fR=clawup, fL=clawup, hR=dict(bend=8), hL=dict(bend=8))
    rr = flow((0, base), (0.13, gather), (0.38, rear), (RH - 0.035, deep), (RH + 0.03, bellow, "s"), (0.85, bellow), (1.0, base))

    @m.clip("roar", 2.8, hit=RH)
    def roar(p, t):
        c = rr(t)
        live = seg(t, RH - 0.02, RH + 0.04) * (1 - seg(t, 0.82, 0.9))
        draw = seg(t, 0.3, 0.5) * (1 - seg(t, 0.52, 0.56))
        sh_ = tremor(t, 12)
        c = addc(c, aim=(3 * sh_ * live, 4 * tremor(t, 9, 1) * live, 7 * math.sin(t * 40) * live), jaw=4 * sh_ * live + 2 * tremor(t, 12) * draw,
                 neck=(0, 5 * math.sin(t * 40 + 1) * live, 0), pos=(0, 0, 0.004 * tremor(t, 12) * draw),
                 wing=dict(lift=4 * math.sin(t * 50) * live, curl=8 * math.sin(t * 50 - 1) * live + 3 * tremor(t, 12) * draw))
        c["twave"] = (10 * live + 3 * draw, t * 4, 1.0)
        pose(p, c)

    # ---- breath: draws the head back, thrusts out and holds the stream
    BH = 0.55
    stance = dict(fR=dict(off=(0.04, 0.11, 0)), fL=dict(off=(0.04, 0.03, 0)))
    inhale = K(pos=(0, -0.08, -0.01), rot=(-9, 0, 0), bend=(-13, 0, 0), neck=(-28, 0, 0), arch=-28, head=(36, 0, 0), jaw=10,
               wing=dict(lift=10, sweep=-10, pitch=-22, fold=0.1, spread=5, curl=-6, level=0.6), tail=(8, 16, 10), **stance)
    full = A(inhale, pos=(0, -0.015, 0.005), bend=(-3, 0, 0), neck=(-6, 0, 0), jaw=6, wing=dict(lift=5))
    exhale = K(pos=(0, 0.09, -0.04), rot=(2, 0, 0), bend=(2, 0, 0), neck=(24, 0, 0), arch=16, head=(0, 0, 0), steady=1.0, aim=(-8, 0, 0), jaw=40,
               wing=dict(lift=4, sweep=-20, pitch=-22, fold=0.08, spread=7, curl=-12, level=0.6), tail=(4, 6, 0), **stance)
    br_ = flow((0, base), (0.34, inhale), (0.46, full), (BH, exhale, "i"), (0.92, exhale), (1.0, base))

    @m.clip("breath", 2.8, hit=BH)
    def breath(p, t):
        c = br_(t)
        c = addc(c, fR=dict(off=(0, 0, 0.06 * (bump(t, 0.04, 0.3) + bump(t, 0.92, 1.0)))), fL=dict(off=(0, 0, 0.05 * (bump(t, 0.1, 0.34) + bump(t, 0.92, 1.0)))))
        live = seg(t, BH, BH + 0.04) * (1 - seg(t, 0.88, 0.94))
        kick = bounce(t, BH, BH + 0.15, 1.0)
        draw = seg(t, 0.25, 0.45) * (1 - seg(t, 0.46, 0.52))
        c = addc(c, pos=(0, -0.012 * kick + 0.004 * tremor(t, 18) * live, 0.003 * tremor(t, 12) * draw), jaw=3 * tremor(t, 12) * live,
                 aim=(1.0 * tremor(t, 14, 2) * live, 0, 0), wing=dict(lift=3 * math.sin(t * 45) * live, curl=6 * math.sin(t * 45 - 1) * live))
        c["twave"] = (7 * live, t * 3, 1.0)
        pose(p, c)

    # ---- death: rears in agony, staggers and crashes down
    LAND = 0.68
    agony = K(pos=(0, -0.06, 0.0), rot=(-20, 4, 6), bend=(-12, 6, 8), neck=(-22, 16, 0), arch=-6, head=(-32, 10, 10), jaw=42,
              wing=dict(lift=12, sweep=-2, pitch=-26, fold=0.0, spread=8, curl=8, level=0.8), tail=(18, 10, -10),
              fR=dict(off=(0.08, 0.08, 0), free=1.0, foff=(0.12, 0.12, 0.20), frot=(-10, -20, 0), curl=-20),
              fL=dict(off=(-0.02, 0.03, 0), free=1.0, foff=(0.10, 0.08, 0.15), frot=(20, -10, 0), curl=-10))
    thrash = A(agony, neck=(4, -30, 0), head=(6, -18, -22), rot=(2, -7, -6), wR=dict(lift=-14), wL=dict(lift=6))
    stag1 = K(pos=(0.06, 0.0, -0.07), rot=(4, 8, -6), bend=(6, 7, -10), neck=(14, -26, 10), arch=6, head=(-6, 14, -10), jaw=22,
              wing=dict(lift=-6, sweep=-16, pitch=-12, fold=0.4, curl=-22), wR=dict(lift=-8), wL=dict(lift=10), tail=(-4, 4, 30),
              fR=dict(off=(0.08, 0.08, 0)), fL=dict(off=(-0.02, 0.03, 0)))
    stag2 = K(pos=(-0.02, 0.04, -0.10), rot=(7, -5, 4), bend=(8, -5, 8), neck=(20, 20, -6), arch=8, head=(-14, -10, 10), jaw=18,
              wing=dict(lift=-8, sweep=-22, pitch=-6, fold=0.5, curl=-26), wR=dict(lift=8), wL=dict(lift=-6), tail=(-6, 0, -10),
              fR=dict(off=(0.08, 0.08, 0)), fL=dict(off=(0.07, 0.12, 0)))
    probe = trunk_probe(m, T)
    # the skull and jaw proper; horn and spike tips may sink a little
    probe.add("head", [H.p(x, y, z) for x in (-0.28, 0.28) for y, z in ((0.1, 0.0), (0.15, 0.25), (0.4, 0.0))] + [H.p(0, 0.98, -0.1), H.p(0, 0.3, 0.36)])
    probe.add("jaw", [H.j(x, y, z) for x in (-0.2, 0.2) for y, z in ((0.15, -0.3), (0.3, -0.32))] + [H.j(x, 0.85, -0.3) for x in (-0.1, 0.1)] + [H.j(0, 0.5, -0.31)])
    probe.done()
    core = ["hips", "spine", "chest"]
    down = K(pos=(0.03, 0.08, -0.2), rot=(9, 14, 6), bend=(6, 6, 8), neck=(30, 20, 0), arch=0, head=(-20, 0, 0), jaw=14,
             wing=dict(lift=-10, sweep=-10, pitch=10, fold=0.4, curl=-20), tail=(0, 0, 0),
             fR=dict(off=(0.20, 0.16, 0.0), yaw=-40, curl=5, wpole=(1, -0.6, 0.5, 1)),
             fL=dict(off=(0.16, 0.26, 0.0), yaw=-25, curl=5, wpole=(1, -0.6, 0.5, 1)),
             hR=dict(off=(0.17, -0.12, 0.0), yaw=-50, pitch=10, bend=60, wpole=(1, 0.5, 0.4, 1)),
             hL=dict(off=(0.15, -0.20, 0.0), yaw=-40, pitch=10, bend=60, wpole=(1, 0.5, 0.4, 1)))
    q0 = m.pose(); D.body(q0, down)
    down = addc(down, pos=(0, 0, 0.015 - probe.low(q0, core)))
    dd = flow((0, base), (0.12, agony, "s"), (0.24, thrash), (0.37, stag1, "i"), (0.50, stag2), (LAND, down, "i"))

    neck_dirs = [norm(V(0.20 + 0.12 * i, 1, z)) for i, z in enumerate((-0.7, -0.6, -0.5, -0.4, -0.3))]
    tail_dirs = [norm(V(-0.15 - 0.9 * math.sin(i * 0.42), -1 + 0.08 * i, -0.6)) for i in range(NT)]
    head_rest = rotm(-12, 24, -42)
    slumpT = {"R": ((1, -0.75, -0.3), (0.6, 1, 0.15), dict(fold=0.25, curl=-4)),
              "L": ((1, -0.75, -0.55), (0.5, 1, 0.35), dict(fold=0.35, curl=-8))}

    @m.clip("death", 3.0, land=LAND)
    def death(p, t):
        c = dd(t)
        b = abs(bounce(t, LAND, LAND + 0.14, 1.0))
        last = bump(t, 0.80, 0.87, 0.98)  # one last breath
        c = addc(c, pos=(0, 0, 0.025 * b), jaw=-6 * seg(t, LAND, 0.8) + 12 * last, bend=(-3 * last, 0, 0),
                 fL=dict(off=(0, 0, 0.06 * bump(t, 0.38, 0.5))))
        c["twave"] = (10 * bump(t, 0, 0.15, 0.5), t * 5, 1)
        D.body(p, c)
        lay(p, tail, tail_dirs, [r + 0.012 for r in D.trad], 0.0, seg(t, 0.52, LAND + 0.08))
        gn = fall(t, 0.52, LAND + 0.04)
        if gn > 0:
            hb = abs(bounce(t, LAND + 0.04, LAND + 0.16, 1.0))
            rest_head(p, probe, neck, neck_dirs, [r + 0.02 for r in D.nrad], rotm(-8 * last) @ head_rest, gn, 0.03 * hb + 0.015 * last)
        legs(p, c)
        D.slump(p, c, seg(t, 0.55, LAND + 0.12), slumpT, floor=0.03)
    return m
