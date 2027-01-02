"""Barracks: the halls soldiers muster from, each with a small crew.

0 a thatched hut with a spear rack and a shield; a recruit drills at a dummy
1 a stone and timber hall under a blue roof, crossed swords on the gable;
  a sentry sounds the horn from a bastion
2 a crenellated keep with blue roofed turrets and a portcullis; a bell
  ringer and a winch hand work on the roof
3 the white and gold chapel of the paladins; a paladin blesses with his hammer
4 the rugged longhouse of the berserkers; a war drummer and a berserker
  beating axe on shield
"""
import math
import numpy as np
from kit import *
from kit.scenery import *
from kit.tw_barracks import *


def build(level):
    return (hut, hall, keep, chapel, longhouse)[level]()


# ================================================================ 0
def hut():
    """A recruit drills at a straw dummy before a thatched hut. Muster: a
    lunging thrust knocks the dummy spinning and the recruit cheers."""
    H = 0.3
    K = Kit("barracks-0", seed=3, dur=1.2, hit=H)
    T = K.T
    W, D, cx, cy = 0.34, 0.30, 0.1, -0.17
    PZ, EZ, RZ = 0.12, 0.62, 1.1
    yf = cy + D
    K.post += [grime(0.25, 0.16)]
    K.mat("stone", stone_painter(SLATE, edge=0.018, f=1.4), ao=0.6)
    K.mat("brick", stone_painter(STONE, edge=0.014, f=1.4), ao=0.5)
    K.mat("wood", wood_painter(OAK, 0.55, f=1.3), ao=0.5)
    K.mat("shield", shield_painter("wood"), texel=1.6, ao=0.3)
    st, br, wd, ir = K("stone"), K("brick"), K("wood"), K("iron")
    walls = masonry_fn(STONE, 0.1, 0.17, seed=4, z0=0.0)
    under = shade_under(EZ - 0.02, 0.14, 0.28)

    fr, rt, bk, lf = sides(W, D, (cx, cy))
    dw, dh, rise = 0.27, 0.43, 0.08
    dz = 0.03

    # plinth
    gapx = dw / 2 + 0.05
    e = 0.055
    plinth(st, W + e, D + e, (cx, cy), 0, PZ, 0.1, 0.18, which=(1, 2, 3), bev=0.022)
    pf = Face((cx, yf + e, 0))
    for s in (-1, 1):
        run(st, pf, *sorted((s * gapx, s * (W + e - 0.1))), PZ, 0.1, 0.17)
    K.surf(loft(plan(W + 0.005, D + 0.005, (cx, cy)), [(0, 0), (0, PZ)], skip=(2,)), lambda t: col(SLATE["mortar"], len(t.x)), texel=0.3)

    # walls
    G = Gable(W + 0.1, cy - D - 0.08, yf + 0.08, EZ - 0.07, RZ - 0.03, cx=cx, bow=0.03, sag=0.012)
    top = EZ - 0.03
    door_f = fr.sub(0, dz)
    wk = dict(extra=[under], tag="wall", ao=0.4)
    K.surf(doorway(door_f, -W, W, -dz, top - dz, dw, dh, rise, 6), walls, **wk)
    K.surf(wall(rt, -D, D, PZ - 0.01, top), walls, **wk)
    K.surf(wall(lf, -D, D, PZ - 0.01, top), walls, **wk)
    K.surf(wall(bk, -W, W, PZ - 0.01, top), walls, texel=0.8, **wk)
    gab = [(-W, top), (W, top)] + [(x, max(top + 0.005, G.z(cx + x) + 0.02)) for x in (W, W / 2, 0, -W / 2, -W)]
    for F in (fr, bk):
        K.surf(shape(F, gab), walls, tag="wall", ao=0.4, texel=1.0 if F is fr else 0.8)
    busy = lambda x, y, w, h: (abs(x) < 0.12 and y > 0.2) or abs(abs(x) - 0.17) < 0.06
    proud(br, walls.C, rt, -D + 0.04, D - 0.04, PZ, top - 0.05, 3, avoid=busy)
    proud(br, walls.C, lf, -D + 0.04, D - 0.04, PZ, top - 0.05, 3, avoid=busy)
    proud(br, walls.C, bk, -W + 0.04, W - 0.04, PZ, top - 0.05, 3, avoid=lambda x, y, w, h: abs(x) < 0.12 and y > 0.2)

    # timber frame
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = V(cx + sx * W, cy + sy * D, 0)
            beam(wd, c + UP * (PZ - 0.01), c + UP * (top + 0.03), 0.085, 0.085, fine=True, tone=0.02)
    for F in (fr, bk):
        beam(wd, F(-W - 0.05, top, 0.015), F(W + 0.05, top, 0.015), 0.07, 0.055, F.d, (True, True), 0.06, fine=F is fr)
        for s in (-1, 1):
            board(wd, F, (s * 0.13, top), (s * 0.13, G.z(cx + 0.13) + 0.02), 0.042, 0.022)
    for F in (rt, lf):
        beam(wd, F(-D, top - 0.01, 0.01), F(D, top - 0.01, 0.01), 0.06, 0.05, F.d)
        for s in (-1, 1):
            board(wd, F, (s * 0.17, PZ), (s * 0.17, top - 0.03), 0.048, 0.025)
        window(K, F, 0, 0.35, 0.11, 0.13)
    window(K, fr, 0, top + 0.17, 0.1, 0.11, 0.028)
    window(K, bk, 0, 0.35, 0.11, 0.13)
    window(K, bk, 0, top + 0.17, 0.08, 0.09, 0.026, sill=False)

    # doorway
    interior(K, door_f, dw, dh, 0.34, rise, 6, mouth="#7a4c28", glow="#6a3410")
    O, I = arch_band(dw, dh, 0.055, 6, rise, -dz)
    door_f.add(wd, ring_frame(O, I, 0.05, 0.012, -0.005, closed=False), k=(0.1,))
    for s in (-1, 1):
        stud(ir, door_f(s * (dw / 2 + 0.025), dh - rise - 0.01, 0.045), door_f.d, 0.017)
    blk(wd, (cx, yf + 0.06, 0.017), (dw + 0.06, 0.14, 0.034), 0.01, tone=0.12)
    door(K, door_f, dw, dh, rise=rise, n=6, hinge=1, rest=20, wide=100, z=0.0, creak=6, straps=(0.22, 0.7), tone=0.62)
    T.fx("door", (cx, yf + 0.1, 0))

    # roof
    thatch(K, G, rows=5, th=0.085, tufts=5, jag=0.028, seed=2, over_=0.012, tone=0.54)
    roll(K, (cx, G.y0 + 0.02, G.zr + 0.04), (cx, G.y1 - 0.02, G.zr + 0.04), 0.072, ties=5)
    for y, sg in ((G.y1, 1), (G.y0, -1)):
        for s in (-1, 1):
            a, b = G.at(s, y - sg * 0.035, -0.02, -0.02), G.at(s, y - sg * 0.035, 0.98, -0.02)
            beam(wd, a, b, 0.065, 0.05, (0, 1, 0), (False, True), 0.04, fine=sg > 0)
        beam(wd, (cx, y - sg * 0.01, G.zr - 0.12), (cx, y - sg * 0.01, G.zr + 0.13), 0.08, 0.07, (0, 1, 0), (True, True), 0.1, fine=True)
        stud(K("steel"), (cx, y + sg * 0.025, G.zr - 0.04), (0, sg, 0), 0.028, 6)

    # spear rack against the left front corner
    rc = V(cx + W - 0.02, yf + 0.14, 0)
    rw, rd, rh = 0.1, 0.05, 0.19
    for sx in (-1, 1):
        for sy in (-1, 1):
            beam(wd, rc + (sx * rw, sy * rd, 0), rc + (sx * rw, sy * rd, rh + 0.025), 0.032, 0.032, caps=(False, True))
        beam(wd, rc + (sx * rw, -rd - 0.035, 0.02), rc + (sx * rw, rd + 0.035, 0.02), 0.042, 0.04, caps=(True, True), tone=-0.05)
    for z in (0.075, rh - 0.02):
        for sy in (-1, 1):
            beam(wd, rc + (-rw - 0.015, sy * rd, z), rc + (rw + 0.015, sy * rd, z), 0.036, 0.024, (0, 1, 0), (True, True), 0.1)
        for sx in (-1, 1):
            beam(wd, rc + (sx * rw, -rd, z), rc + (sx * rw, rd, z), 0.032, 0.022, (1, 0, 0), tone=0.05)
    blk(wd, rc + (0, 0, 0.06), (rw * 2, rd * 2, 0.02), 0, tone=-0.1)
    for i, (ox, oy, hgt, lx) in enumerate(((-0.062, 0.01, 0.56, -0.04), (0.0, -0.012, 0.64, 0.0), (0.062, 0.01, 0.58, 0.04))):
        a = rc + (ox, oy, 0.06); b = rc + (ox + lx, oy + 0.015, hgt)
        nm = K.bone(f"spear{i}", a, ride=rc + (0, 0, 0.1))
        spear(K, nm, a, b, 0.015, 0.15)

        def act(p, t, nm=nm, i=i):
            u = t - i * 0.035
            pre = windup(u, 0.04, 0.18, 0.26)
            p.move(nm, z=0.16 * hop(u, 0.24, 0.46) + 0.06 * hop(u, 0.46, 0.6) - 0.015 * pre)
            p.rot(nm, 7 * rattle(u, 0.26, 0.9, 3.5, i * 0.3), 8 * rattle(u, 0.26, 0.9, 3, i * 0.2 + 0.1))
        K.act(act)
        K.pop(nm, 0.6 + i * 0.06, 0.85 + i * 0.05)

    # shield hung on the wall right of the door
    SF = fr.sub(0.265, 0.33, 0.03, rot=0)
    nm = K.bone("shield", SF(0, 0.1), ride=fr(0.265, 0.33))
    shield(K, nm, SF, 0.115, seg=12)
    jostle(K, nm, SF, 1.0, 0.03, 0.03, 0.03, 20)
    K.pop(nm, 0.68, 0.95)

    # ---- the recruit and his dummy, side on to the door
    dat = V(-0.14, 0.5, 0)
    mat_ = V(-0.53, 0.33, 0)
    fwd = norm(dat - mat_)
    pb, bb = dummy(K, "dummy", dat, -fwd, 0.5)
    # the spear arm is the one toward the viewer; poses are written for the
    # right hand and mirrored
    man = Man(K, "rec", "recruit", mat_, fwd, h=0.47, L=(-0.14, 0.06, 0.2), R=(0.08, 0.15, 0.22), give=0.06)
    g = man.hold("L", (0.25, 1, 0.12), (0, 0, 1))
    p_spear(g, 0.17, 0.2, 0.017)
    chest = dat + UP * 0.29

    def grip2(st):
        # the off hand finds the shaft
        h = man.reach("L", V(st["R"]) * [-1, 1, 1]) * [-1, 1, 1]
        return dict(st, L=h + norm(st["Rf"]) * 0.13 + V(0, 0, -0.01))

    def aim(st, P):
        return swapst(man.aim(swapst(st), "L", P))
    base = swapst(man.rest)
    guard = grip2(aim(dict(base, lean=8.0, twist=-15.0, look=15.0, R=V(0.14, 0.03, 0.21)), chest))
    jab = grip2(aim(dict(base, lean=14.0, twist=0.0, look=0.0, move=V(0, 0.06, 0), R=V(0.1, 0.15, 0.24)), chest))
    jabs = (0.3, 0.45)

    def idle(t):
        k = max(pulse(t, j, 0.06, 0.1) for j in jabs)
        st_ = blendst(guard, jab, k)
        st_["move"] = st_["move"] + V(0, 0, 0.008 * abs(wave(t, 0, 4)))
        st_["nod"] = 4 * wave(t, 0.2, 2)
        return swapst(st_)
    man.idle(idle)
    back_ = grip2(aim(dict(base, lean=-14.0, twist=-25.0, look=22.0, nod=-5.0, move=V(0, -0.07, -0.01), R=V(0.16, -0.04, 0.36)), chest + UP * 0.02))
    lunge = aim(dict(base, lean=20.0, twist=18.0, look=-15.0, nod=-12.0, move=V(0, 0.1, 0), R=V(0.08, 0.2, 0.28), L=V(-0.16, -0.1, 0.22)), chest + UP * 0.03)
    held = aim(dict(lunge, move=V(0, 0.08, 0), lean=16.0), chest + fwd * 0.1 + UP * 0.02)
    cheer = man.level(dict(base, lean=-10.0, twist=-45.0, look=-10.0, nod=-18.0, move=V(0, 0.03, 0.0), R=V(0.17, 0.03, 0.43), L=V(-0.2, 0.05, 0.4), size=1.05),
                      "R", (0.1, 0.05, 1), (0, 1, 0))

    def act(t):
        s_ = seq(t, (0.0, guard), (0.2, back_, "o"), (0.23, dict(move=V(0, -0.08, -0.015))), (H, lunge, "i"),
                 (0.4, held), (0.52, cheer, "b"), (0.8, dict(lean=-6.0, size=1.02)))
        hp_ = hop(t, 0.5, 0.64) + 0.7 * hop(t, 0.66, 0.78)
        s_["move"] = V(s_["move"]) + V(0, 0, 0.09 * hp_)
        pump = math.sin(lin(t, 0.52, 0.82) * TAU * 2) * (0.52 < t < 0.82)
        s_["R"] = V(s_["R"]) + V(0, 0, 0.04 * pump)
        s_["L"] = V(s_["L"]) - V(0, 0, 0.04 * pump)
        return swapst(s_)
    man.act(act, 0.08, 0.84)
    K.pop(man.b, 0.72, 0.98)
    K.pop(pb, 0.62, 0.9)
    ax = np.cross(UP, fwd)   # positive turn tips the dummy away from the recruit

    def didle(p, t):
        k = sum(rattle(t, j, j + 0.25, 2.0) + 0.6 * pulse(t, j + 0.02, 0.02, 0.12) for j in jabs)
        p.turn(pb, ax, 7 * k)
        p.rot(bb, yaw=10 * k)
    K.idle(didle)

    def dact(p, t):
        k = pulse(t, H + 0.06, 0.06, 0.3)
        p.turn(pb, ax, 30 * k + 16 * rattle(t, H + 0.1, 0.98, 3))
        p.rot(bb, yaw=720 * snap(t, H, 0.85, 2.5) if t < 0.999 else 0)
    K.act(dact, at=False)
    hitp = dat - fwd * 0.07 + UP * 0.29
    bits(K, "chaff", hitp, 12, 0.24, H, 0.4, "#e8c060", 0.04, 0.14, d=fwd * 0.12)
    K.cue("slam", H); K.cue("cheer", 0.52)

    return K.done(idle=3.2, cuts=[0.16, 0.62], split=3, style="wood", seed=2)


# ================================================================ 1
def hall():
    """A sentry on the bastion sounds the horn. The doors fly open, a guard
    leaps up cheering and the crossed blades on the gable clash."""
    H = 0.28
    K = Kit("barracks-1", seed=5, dur=1.4, hit=H)
    T = K.T
    W, D = 0.40, 0.34
    PZ, FZ = 0.13, 0.62                   # plinth, top of the stone storey
    UW, UD = 0.34, 0.33                   # upper storey
    EZ, RZ = 0.92, 1.34
    K.post += [grime(0.28, 0.18)]
    K.mat("stone", stone_painter(STONE, edge=0.018, f=1.4), ao=0.6)
    K.mat("wood", wood_painter(OAK, 0.52, f=1.3), ao=0.5)
    st, wd, ir, gd = K("stone"), K("wood"), K("iron"), K("gold")
    walls = masonry_fn(STONE, 0.105, 0.18, seed=7)
    under = shade_under(FZ - 0.03, 0.14, 0.3)
    wk = dict(extra=[under], tag="wall", ao=0.4)
    fr, rt, bk, lf = sides(W, D)
    dw, dh, dz = 0.25, 0.46, 0.04

    # plinth in two steps
    gx = dw / 2 + 0.07
    for (e, z, h) in ((0.07, 0.0, 0.075), (0.04, 0.07, 0.07)):
        plinth(st, W + e, D + e, (0, 0), z, h, 0.1, 0.2, which=(1, 2, 3), bev=0.018, lean=0.012)
        pf = Face((0, D + e, z))
        for s in (-1, 1):
            run(st, pf, *sorted((s * gx, s * (W + e))), h, 0.1, 0.2, bev=0.018, lean=0.012)
    K.surf(loft(plan(W + 0.01, D + 0.01), [(0, 0), (0, PZ)], skip=(2,)), lambda t: col(STONE["mortar"], len(t.x)), texel=0.3)

    # stone storey
    door_f = fr.sub(0, dz)
    K.surf(doorway(door_f, -W, W, -dz, FZ - dz, dw, dh, None, 8), walls, **wk)
    for F, hw in ((rt, D), (lf, D), (bk, W)):
        K.surf(wall(F, -hw, hw, PZ - 0.01, FZ), walls, texel=0.8 if F is bk else 1.0, **wk)
    # quoins
    for sx in (-1, 1):
        for sy in (-1, 1):
            for k in range(4):
                if sy > 0 and k > 0:
                    continue
                a, b = (0.15, 0.1) if k % 2 == 0 else (0.1, 0.15)
                h = (FZ - 0.04 - PZ) / 4
                blk(st, (sx * (W - a / 2 + 0.018), sy * (D - b / 2 + 0.018), PZ + h * (k + 0.5)), (a, b, h - 0.008), 0.014,
                    hide=("-z", "-x" if sx > 0 else "+x", "-y" if sy > 0 else "+y"), tone=0.05, fine=sy > 0 and k % 2 == 0)
    for F in (lf,):
        window(K, F, 0, 0.37, 0.12, 0.15, 0.034)
        for s in (-1, 1):
            board(wd, F, (s * 0.19, PZ), (s * 0.19, FZ - 0.03), 0.055, 0.03, fine=True)
        proud(st, walls.C, F, -D + 0.1, D - 0.1, PZ, FZ - 0.05, 2, avoid=lambda x, y, w, h: abs(x) < 0.16 or abs(abs(x) - 0.2) < 0.1)
    window(K, bk, -0.14, 0.37, 0.11, 0.14, 0.032)
    window(K, bk, 0.14, 0.37, 0.11, 0.14, 0.032)

    # door
    interior(K, door_f, dw, dh, 0.34, None, 8, mouth="#6a4426", glow="#7a3c14")
    voussoirs(st, door_f(0, 0, -0.005), door_f.M, dw, dh, thick=0.068, depth=0.05, n=7, jambs=3, bev=0.014, z0=-dz, gap=0.007)
    run(st, Face((0, D + 0.13, 0)), -dw / 2 - 0.05, dw / 2 + 0.05, 0.04, 0.16, n=3, bev=0.012, lean=0, tone=0.06)
    door(K, door_f, dw, dh, n=8, pair=True, rest=0, wide=105, z=-0.015, straps=(0.2, 0.66), tone=0.6, at=0.4)
    T.fx("door", (0, D + 0.1, 0))

    # the beam between storeys
    for F, hw in ((fr, W), (bk, W), (rt, D), (lf, D)):
        e = 0.06 if F in (fr, bk) else 0.0
        beam(wd, F(-hw - e, FZ, 0.015), F(hw + e, FZ, 0.015), 0.08, 0.08, F.d, (e > 0, e > 0), 0.05, fine=True)

    # banners
    for i, s in enumerate((-1, 1)):
        hang(K, f"flag{i}_", fr(s * 0.305, FZ - 0.075, 0.07), fr.d, 0.16, 0.33, ph=i * 0.37, at=0.46, snapk=1.3, reach=0.08, delay=i * 0.03, mark=0.7)

    # upper storey
    uf, ur, ub, ul = sides(UW, UD)
    G = Gable(UW + 0.07, -UD - 0.05, UD + 0.05, EZ - 0.04, RZ - 0.03)
    infill = masonry_fn(dict(STONE, base="#c0a688", warm="#ccb090", mortar="#8a7464"), 0.09, 0.15, seed=9, z0=0.5, gap=0.004, cracks=0, var=0.6)
    for F in (uf, ub):
        g = [(-UW, FZ), (UW, FZ), (UW, G.z(UW)), (0, G.zr), (-UW, G.z(UW))]
        K.surf(shape(F, g), infill, tag="wall", ao=0.4, texel=1.0 if F is uf else 0.8)
        bz = EZ - 0.1
        beam(wd, F(-UW, bz, 0.012), F(UW, bz, 0.012), 0.06, 0.045, F.d, tone=0.04, fine=F is uf)
        for s in (-1, 1):
            board(wd, F, (s * 0.21, FZ + 0.03), (s * 0.21, G.z(0.21)), 0.045, 0.025)
            board(wd, F, (s * 0.09, FZ + 0.03), (s * 0.09, bz - 0.02), 0.04, 0.022)
        if F is ub:
            board(wd, F, (0, bz + 0.02), (0, G.zr - 0.02), 0.045, 0.025)
            for s in (-1, 1):
                board(wd, F, (s * 0.2, bz + 0.03), (s * 0.02, bz + 0.22), 0.04, 0.02)
        else:
            board(wd, F, (0, bz + 0.3), (0, G.zr - 0.02), 0.045, 0.025)
    for s, F in ((1, ur), (-1, ul)):
        K.surf(wall(F, -UD, UD, FZ, G.z(UW) + 0.01), infill, extra=[shade_under(EZ - 0.03, 0.1, 0.35)], tag="wall", ao=0.4)
        for x in (-0.13, 0.13):
            board(wd, F, (x, FZ + 0.03), (x, EZ - 0.04), 0.045, 0.025)
        window(K, F, 0, 0.775, 0.14, 0.075, 0.022, 0.025, sill=False)
        beam(wd, F(-UD, EZ - 0.05, 0.015), F(UD, EZ - 0.05, 0.015), 0.06, 0.05, F.d)
        # skirt of tiles over the ledge
        S = Gable(W + 0.03, -D + 0.02, D - 0.02, FZ + 0.05, FZ + 0.05 + (W + 0.03) * 0.5)
        tiled(K, S, rows=2, tw=0.1, v0=(UW - 0.01) / S.W, v1=1.0, sides_=(s,), under=None, th=0.03, step=0.015, seed=3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = V(sx * UW, sy * UD, 0)
            beam(wd, c + UP * FZ, c + UP * (EZ - 0.02), 0.08, 0.08, fine=True)

    # roof and its heavy frame
    tiled(K, G, rows=5, tw=0.115, seed=1, under="wood", th=0.045)
    cap = 0.115
    beam(wd, (0, G.y0, G.zr + 0.01), (0, G.y1, G.zr + 0.01), 0.09, 0.08, fine=True, tone=0.08)
    for y, sg in ((G.y1, 1), (G.y0, -1)):
        for s in (-1, 1):
            beam(wd, G.at(s, y, 0.0, 0.0), G.at(s, y, 1.0, 0.0), 0.085, 0.07, (0, 1, 0), tone=0.06, fine=True)
            c = G.at(s, y, 1.0, 0.0)
            blk(wd, c, (cap, cap, cap), 0.018, hide=(), tone=0.12, fine=True)
            if sg > 0:
                stud(K("steel"), c + V(0, cap / 2, 0), (0, 1, 0), 0.026, 6)
        c = V(0, y, G.zr + 0.03)
        blk(wd, c, (cap * 1.1, cap * 1.1, cap * 1.25), 0.02, hide=(), tone=0.12, fine=True)
        if sg > 0:
            stud(K("steel"), c + V(0, cap * 0.55, 0), (0, 1, 0), 0.03, 6)
    for s in (-1, 1):
        beam(wd, G.at(s, G.y0, 1.0, -0.01), G.at(s, G.y1, 1.0, -0.01), 0.06, 0.06, tone=0.0)

    # crossed swords
    C = uf.sub(0, EZ + 0.07, 0.065)
    pair = []
    for i, sg in enumerate((1, -1)):
        nm = K.bone(f"sword{i}", C(0, 0, i * 0.025), ride=uf(0, EZ + 0.1))
        F = C.sub(0, 0, i * 0.025, rot=-sg * 40)
        sword(K, nm, F.sub(0, -0.12), L=0.29, w=0.042)
        pair.append((nm, sg))
        K.pop(nm, 0.7 + i * 0.05, 0.95 + i * 0.04)
    CL = 0.46
    clash(K, pair, C, 38, 0.06, 0.08, at=CL, grow=0.25)
    C.add(ir, prism(ngon(6, 0.03), 0.07, 0.0, z0=-0.065))
    sparks(K, "spark", C(0, 0.02, 0.12), 10, 0.3, CL, 0.22, d=C.d, size=0.04, ride=uf(0, EZ + 0.1))

    # ---- a round watch bastion at the left front corner
    bc, BR, bz = (W + 0.15, 0.1), 0.165, 0.3
    drum(K, bc, [(BR + 0.04, 0), (BR + 0.035, 0.08), (BR + 0.01, 0.11), (BR, bz - 0.07), (BR + 0.03, bz - 0.03), (BR + 0.03, bz + 0.05), (BR - 0.025, bz + 0.05), (BR - 0.025, bz)],
         STONE, seg=10, seed=5)
    K.surf(disc((*bc, bz), BR - 0.02, 10), lambda t: planks(t.y, t.x, t.p, 0.07, OAK, 0.55), tag="deck", texel=0.7, ao=0.5)
    course(st, bc, BR + 0.045, 0, 0.09, 8, 0.08, 0.018, a0=-30, arc=240, lean=0.01)
    course(st, bc, BR + 0.035, bz + 0.045, 0.075, 5, 0.065, 0.014, a0=-35, arc=250, fill=0.55, vary=0, back=True, tone=0.05)
    for a in (20, 110):
        K("dark").add(flatpoly(arch_pts(0.04, 0.09, 3), 0.006), facing(outward(a)), polar(a, BR + 0.006, 0.12, bc))

    off = K.shift((-0.14, -0.11))

    # ---- sentry with the horn, blowing out across the front
    at = V(bc[0] + 0.04, bc[1] + 0.01, bz) + off
    sen, tip = blower(K, "sen", "guard", at, (0.45, 1), 1.45, H, 0.7, 0.35, ride=at, turn=-10.0, color="#f0b040")
    K.pop(sen.b, 0.72, 0.98)
    # anchors the rings the game draws for the horn; this level has no glow colour
    T.fx("glow", tip, 0.5)

    # ---- a guard who answers from before the right hand corner
    sat = V(-0.42, 0.4, 0)
    sg = Man(K, "sgt", "recruit", sat, (0.45, 1), h=0.45, R=(0.16, 0.08, 0.2), L=(-0.14, 0.07, 0.25), helm="nasal", hair="#3a2418", under="#8a6a48", sleeve="#8a6a48")
    p_sword(sg.hold("R", (0.1, 0.6, 1), (0, 1, -0.6)), 0.26, 0.034)
    p_shield(sg.hold("L", (0.0, 1, 0), own=False), 0.115, mark="cross")

    def sidle(t):
        # shifts weight and now and then raps sword on shield
        rap = max(pulse(t, 0.62, 0.05, 0.06), pulse(t, 0.72, 0.05, 0.06))
        return dict(look=-30 * math.sin(TAU * t), nod=3 * wave(t, 0.2, 2), tilt=3 * wave(t, 0, 1), move=V(0.008 * wave(t), 0, 0),
                    R=lerp(V(0.16, 0.08, 0.2), V(0.04, 0.17, 0.24), rap), Rf=norm(lerp(sg.rest["Rf"], V(-0.8, 0.5, 0.5), rap)))
    sg.idle(sidle)
    crouch = dict(lean=18, twist=-25, nod=10, look=10, move=V(0, 0, -0.02), R=V(0.14, 0.1, 0.15), Rf=V(0.4, 1, 0.1), Ru=V(0, 0, 1), L=V(-0.08, 0.16, 0.24))
    raise_ = dict(lean=-12, twist=10, nod=-20, look=0, move=V(0, 0.02, 0), R=V(0.17, 0.06, 0.45), Rf=V(0.15, 0.15, 1), Ru=V(0, 1, 0), L=V(-0.2, 0.1, 0.3))

    def sact(t):
        s_ = seq(t, (0.15, dict(sg.rest)), (0.36, crouch, "o"), (CL, raise_, "b"), (0.82, dict(lean=-8)))
        pump = max(pulse(t, 0.63, 0.06, 0.08), pulse(t, 0.75, 0.06, 0.08))
        s_["move"] = V(s_["move"]) + V(0, 0, 0.09 * hop(t, CL - 0.04, CL + 0.1) + 0.03 * pump)
        s_["R"] = V(s_["R"]) + V(0, 0.02, 0.06) * pump - V(0, 0, 0.04) * seg(t, 0.52, 0.56)
        return s_
    sg.act(sact, 0.18, 0.84)
    K.pop(sg.b, 0.7, 0.95)

    K.cue("horn", H); K.cue("slam", CL); K.cue("cheer", CL + 0.04)
    return K.done(idle=4.0, cuts=[0.15, 0.58, 1.0], split=3, style="stone", seed=4)


# ================================================================ 2
KEEP = dict(base="#a89888", warm="#baa48e", cool="#9a9294", dark="#4a3e44", light="#ecdac4", mortar="#50444a")


def keep():
    """On the roof of the keep one soldier cranks the portcullis up while
    another tolls the alarm bell. The gate crashes down at the end."""
    H, DROP = 0.3, 0.86
    K = Kit("barracks-2", seed=8, dur=1.5, hit=H)
    T = K.T
    W = 0.45                               # half size of the curtain walls
    TC, TR = 0.385, 0.135                  # turret centres and half size
    DECK = 0.78
    BZ = DECK - 0.08
    K.post += [grime(0.3, 0.16)]
    K.mat("stone", stone_painter(KEEP, edge=0.018, f=1.4), ao=0.6)
    K.mat("wood", wood_painter(OAK, 0.52, f=1.3), ao=0.5)
    K.mat("bars", iron_painter(0.12), gloss=0.5, metal=0.4, ao=0.2, texel=0.8, post=False)
    st, wd, ir, gd = K("stone"), K("wood"), K("iron"), K("gold")
    walls = masonry_fn(KEEP, 0.095, 0.16, seed=11, gap=0.005, bev=0.016)
    under = shade_under(BZ - 0.03, 0.14, 0.3)
    wk = dict(extra=[under], tag="wall", ao=0.4)
    F4 = sides(W, W)
    fr = F4[0]
    gw, gh, rise = 0.36, 0.54, 0.15
    inner = TC - TR + 0.02

    tplan = lambda c, g=0.0: rsq(TR + g, 0.06 + g * 0.4, 1) + np.asarray(c)

    # curtain walls
    K.surf(doorway(fr, -inner, inner, 0, DECK, gw, gh, rise, 8), walls, **wk)
    PT = DECK + 0.08
    for i, F in enumerate(F4):
        if i:
            K.surf(wall(F, -inner, inner, 0.1, DECK), walls, texel=0.8 if i == 2 else 1.0, **wk)
            run(st, F.sub(0, 0, 0.07), -inner, inner, 0.1, 0.1, 0.17, bev=0.02, lean=0.02)
            run(st, F.sub(0, 0, 0.04), -inner, inner, 0.09, 0.08, 0.3, y=0.095, bev=0.018, lean=0.015)
            window(K, F, 0, 0.45, 0.12, 0.19, 0.036, arch=True)
            if i != 2:
                proud(st, walls.C, F, -inner, inner, 0.2, BZ - 0.05, 2, avoid=lambda x, y, w, h: abs(x) < 0.17)
        beam(wd, F(-inner - 0.03, BZ, 0.012), F(inner + 0.03, BZ, 0.012), 0.055, 0.045, F.d, tone=0.1, fine=i == 0)
        pm = loft(np.array([(-inner - 0.03, -0.09), (inner + 0.03, -0.09), (inner + 0.03, 0.015), (-inner - 0.03, 0.015)]),
                  [(0, DECK - 0.05), (0, PT)], top=True, skip=(1, 3))
        M = np.stack([np.cross(F.d, UP), F.d, UP], 1)
        K.surf(pm.xf(M, F.o), walls, tag="wall", ao=0.5)
        merlons(st, F.sub(0, 0, 0.02), -0.24, 0.24, PT, 3, 0.1, 0.085, 0.1)
    deckC = Courses(4, 0.12, 0.14, seed=5, jitter=0.25)
    K.surf(wallbox(-W + 0.08, W - 0.08, -W + 0.08, W - 0.08, 0, DECK, "t", 0.35),
           lambda t: masonry(deckC, t.x + 1, t.y + 1, t.p, KEEP, gap=0.005, bev=0.014, f=1.3, var=0.8) * 0.92, tag="deck", ao=0.6)

    # gate
    interior(K, fr, gw, gh, 0.4, rise, 8, mouth="#6a4a38", glow="#8a4414")
    voussoirs(st, fr(0, 0, -0.005), fr.M, gw, gh, thick=0.07, depth=0.05, n=7, rise=rise, jambs=3, bev=0.013, gap=0.007, cheap=True)
    K.surf(wallbox(-gw / 2, gw / 2, W - 0.02, W + 0.09, 0, 0.015, "flrt"), lambda t: flagstones(t, KEEP, 8), tag="deck", texel=0.6)

    def hoist(t):
        # three heaves of the winch, a hold, then the drop
        k = sum(snap(t, a, a + 0.07, 2) for a in (0.06, 0.14, 0.22)) / 3
        k *= 1 - fall(t, DROP - 0.09, DROP, 2.2)
        return k + 0.07 * abs(bounce(t, DROP, 1.0, 1.5))
    portcullis(K, fr, gw, gh, rise=rise, z=-0.06, cols=5, rows=6, bar=0.036, up=0.4, room=0.26, mat="bars", motion=hoist)
    T.fx("door", (0, W + 0.1, 0))
    bits(K, "dust", (0, W + 0.04, 0.06), 10, 0.26, DROP, 0.14, "#c8b8a0", 0.05, 0.06, d=(0, 0.08, 0))

    # turrets
    corners = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
    for i, (sx, sy) in enumerate(corners):
        c = (sx * TC, sy * TC)
        out = math.degrees(math.atan2(sx, sy))
        roofed = i != 1
        TT = DECK + (0.22 if roofed else 0.04)
        K.surf(loft(tplan(c), [(0.06, 0), (0.055, 0.1), (0.035, 0.115), (0.03, 0.2), (0.01, 0.23)]), walls, tag="wall", ao=0.5)
        # a few big quoin stones on the foot
        for a in (out - 45, out + 45):
            blk(st, polar(a, TR + 0.035, 0.055, c), (0.16, 0.08, 0.11), 0.02, ("-z", "-y"), M=wall_frame(a), tone=0.03, jit=0.004)
        K.surf(loft(tplan(c), [(0.01, 0.23), (0.0, DECK)]), walls, **wk)
        if roofed:
            K.surf(loft(tplan(c), [(0.0, DECK), (0.0, TT)]), walls, extra=[shade_under(TT, 0.1, 0.3)], tag="wall", ao=0.4)
        bm = loft(tplan(c), [(0.0, BZ - 0.03), (0.022, BZ - 0.025), (0.022, BZ + 0.025), (0.0, BZ + 0.03)])
        wd.add(bm, None, (*c, BZ), h=(TR, TR, 0.03), k=(0.1, 1), world=True)
        CR = TR + 0.035
        K.surf(loft(tplan(c), [(0.0, TT - 0.05), (0.035, TT - 0.02), (0.035, TT + 0.05), (-0.04, TT + 0.05)]), walls, tag="wall", ao=0.5)
        if roofed:
            RZ = TT + 0.04
            cone_roof(T, c, CR - 0.015, 0.3, RZ, rows=5, n0=14, seg=12, flare=0.25, under=None, tip=0.015, lip=0.0, step=0.012, tiers=3, seed=i, pal=ROOF, tone=0.56)
            K.stats["roof"] = K.stats.get("roof", 0) + len(T.parts[-1].mesh.f)
            spire(gd, (*c, RZ + 0.285), 0.72, 5)
            for F in sides(TR, TR, c):
                if F.d @ V(sx, sy, 0) < 0:
                    F.add(K("dark"), flatpoly(arch_pts(0.07, 0.12, 3), 0.006), 0, DECK + 0.05)
                else:
                    F.add(K("dark"), flatpoly(rect(0.03, 0.08), 0.006), 0, DECK + 0.12)
        else:
            for F in sides(CR, CR, c):
                if F.d @ V(sx, sy, 0) > 0:
                    merlons(st, F.sub(0, 0, 0.003), -0.12, 0.12, TT + 0.05, 2, 0.075, 0.075, 0.07, 0.012)
            K.surf(flatpoly(tplan(c, -0.04), TT + 0.03), lambda t: planks(t.x, t.y, t.p, 0.06, OAK, 0.55), tag="deck", texel=0.6)
        if i < 3:
            d = [V(0, 1, 0), V(0, 1, 0), V(-1, 0, 0)][i]
            top = V(*c, BZ + 0.01) + d * (TR + 0.055)
            hang(K, f"flag{i}_", top, d, 0.18, 0.42, ph=i * 0.27, reach=0.06, delay=(i % 2) * 0.04, mark=0.72, ride=V(*c, 0.5) + d * TR, snapk=1.0)

    # ---- belfry at the back of the deck; the bell swings across the front
    # and its lever works outside the frame
    bc = V(0.1, -0.21, DECK)
    top = bc + UP * 0.62
    fx, fy, fz = 0.17, 0.1, top[2] + 0.1
    for sy in (-1, 1):
        y = bc[1] + sy * fy
        for sx in (-1, 1):
            beam(wd, (bc[0] + sx * (fx + 0.04), y, DECK), (bc[0] + sx * fx, y, fz), 0.05, 0.05, fine=sy > 0)
            beam(wd, (bc[0] + sx * fx, y, fz - 0.12), (bc[0] + sx * (fx - 0.1), y, fz - 0.01), 0.03, 0.03)
        beam(wd, (bc[0] - fx - 0.05, y, fz), (bc[0] + fx + 0.05, y, fz), 0.055, 0.05, caps=(True, True), fine=sy > 0, tone=0.08)
        beam(ir, (bc[0], y, top[2] - 0.02), (bc[0], y, fz), 0.035, 0.03)
    for sx in (-1, 1):
        beam(wd, (bc[0] + sx * fx, bc[1] - fy, fz), (bc[0] + sx * fx, bc[1] + fy, fz), 0.045, 0.045)
        beam(wd, (bc[0] + sx * (fx + 0.03), bc[1] - fy, DECK + 0.14), (bc[0] + sx * (fx + 0.03), bc[1] + fy, DECK + 0.14), 0.035, 0.035)
    # a little gabled cap of blue tiles
    cz = fz + 0.04
    G = Gable(0.22, bc[1] - 0.15, bc[1] + 0.15, cz, cz + 0.17, cx=bc[0])
    tiled(K, G, rows=3, tw=0.08, seed=4, under="#4a2c18", th=0.025, step=0.012, tone=0.55)
    for y, sg in ((G.y1, 1), (G.y0, -1)):
        K.surf(shape(Face((bc[0], y - sg * 0.03, 0), (0, sg, 0)), [(-0.2, cz - 0.02), (0.2, cz - 0.02), (0, cz + 0.16)]),
               lambda t: planks(t.x, t.z, t.p, 0.06, OAK, 0.5), tag="wall", texel=0.6)
    beam(wd, (bc[0], G.y0 - 0.02, cz + 0.175), (bc[0], G.y1 + 0.02, cz + 0.175), 0.04, 0.04, caps=(True, True), tone=0.1)
    spire(gd, (bc[0], bc[1], cz + 0.2), 0.5, 5)
    ride = V(bc[0], bc[1] + fy, fz)
    ringer(K, "ring", "ringer", top, (0, -1, 0), 0.13, 0.21, arm=0.26, drop=0.35, floor=DECK, t0=H, face=(0.9, 0.45), gap=0.11,
           ride=ride, cheer=0.58, turn=-60, size=0.45, look=-45, amp=40, axle=0.18, lever=-0.16, peal=(top - UP * 0.08, 0.46))
    # anchors the rings the game draws for the bell; this level has no glow colour
    T.fx("glow", top - UP * 0.12, 0.5)

    # ---- windlass behind the gate
    wc = V(0.06, 0.27, DECK + 0.14)
    for sx in (-1, 1):
        x = wc[0] + sx * 0.1
        for sy in (-1, 1):
            beam(wd, (x, wc[1] + sy * 0.065, DECK), (x, wc[1], wc[2] + 0.03), 0.035, 0.035)
    wn = K.bone("winch", wc, ride=wc - UP * 0.14)
    pole(K("wood", wn), wc - (0.13, 0, 0), wc + (0.13, 0, 0), 0.045, 0.045, 6, (True, True), tone=0.1)
    for k in (-0.04, 0.04):
        pole(K("iron", wn), wc + (k - 0.015, 0, 0), wc + (k + 0.015, 0, 0), 0.053, 0.053, 6, (False, False))
    for sx in (-1, 1):
        hub = wc + (sx * 0.14, 0, 0)
        for k in range(2):
            a = k * TAU / 4 + 0.4 + sx
            d = V(0, math.cos(a), math.sin(a)) * 0.11
            beam(K("wood", wn), hub - d, hub + d, 0.026, 0.026, (1, 0, 0), (False, False), 0.15)
    K.act(lambda p, t: p.turn(wn, (1, 0, 0), 360 * hoist(t)), at=False)

    wat = V(wc[0] + 0.04, wc[1] - 0.18, DECK)
    wm = Man(K, "win", "guard", wat, (-0.2, 1), h=0.43, R=(0.1, 0.17, 0.24), L=(-0.1, 0.17, 0.2), give=0.07, ride=wat, helm="nasal")

    def widle(t):
        # leans on the drum, stretches once a loop
        s_ = math.sin(math.pi * lin(t, 0.5, 0.85)) ** 2
        base = dict(lean=10, nod=5, look=30 * wave(t, 0.1) * (1 - s_), R=V(0.1, 0.17, 0.24), L=V(-0.1, 0.17, 0.22), twist=0.0, move=V(0, 0, 0))
        return blendst(base, dict(lean=-10, nod=-15, look=0, R=V(0.15, 0.0, 0.44), L=V(-0.15, 0.0, 0.44), twist=0.0, move=V(0, -0.02, 0.01)), s_)
    wm.idle(widle)

    def wact(t):
        ph = hoist(min(t, 0.5)) * 3 * math.pi
        crank = dict(lean=22 + 8 * math.sin(ph * 2), nod=-10, look=0.0, twist=0.0, move=V(0, 0.02, 0),
                     R=V(0.1, 0.18 + 0.05 * math.cos(ph * 2), 0.24 + 0.07 * math.sin(ph * 2)),
                     L=V(-0.1, 0.18 - 0.05 * math.cos(ph * 2), 0.24 - 0.07 * math.sin(ph * 2)))
        pump = 0.04 * wave(t, 0, 8)
        cheer = dict(lean=-10, nod=-18, look=0.0, twist=15.0, move=V(0, -0.03, 0.08 * hop(t, 0.4, 0.54) + 0.05 * hop(t, 0.56, 0.68)),
                     R=V(0.18, 0.04, 0.43 + pump), L=V(-0.18, 0.04, 0.43 - pump))
        brace = dict(lean=5, nod=10, look=0.0, twist=0.0, move=V(0, -0.04, -0.02 * pulse(t, DROP + 0.02, 0.03, 0.1)), R=V(0.12, 0.12, 0.3), L=V(-0.12, 0.12, 0.3))
        return blendst(blendst(crank, cheer, seg(t, 0.32, 0.42)), brace, seg(t, 0.72, 0.8))
    wm.act(wact, 0.06, 0.9)
    K.pop(wm.b, 0.7, 0.95)

    K.cue("crank", 0.06); K.cue("bell", H); K.cue("cheer", 0.42); K.cue("slam", DROP)
    return K.done(idle=4.0, cuts=[0.22, 0.74, 1.05], split=3, style="stone", seed=6)


# ================================================================ 3
MARBLE = dict(base="#ece0c8", warm="#f4e6cc", cool="#e0d6c4", dark="#a08a78", light="#fffaf0", mortar="#b8a48c")
IVORY = ("#8e8078", "#bcb0a4", "#e0d6c6", "#f4ecde", "#fffcf4")
WHITE = ("#a0968e", "#c4baae", "#e0d8ca", "#f0e9dc", "#fffaee")
GILT = ("#6a3408", "#a85c0c", "#d48c18", "#f0b430", "#ffe080")


def chapel():
    """A paladin kneels, then thrusts his hammer skyward in blessing while
    an acolyte rings. The eagle spreads its wings in a burst of light."""
    H = 0.3
    K = Kit("barracks-3", seed=12, dur=1.6, hit=H)
    T = K.T
    W = 0.39
    PZ, TZ = 0.11, 0.72
    K.post += [grime(0.22, 0.1, "#8a7460")]
    K.mat("stone", stone_painter(MARBLE, var=0.5, edge=0.016, f=1.4, cracks=0), ao=0.6)
    K.mat("gold", lambda t, L: ramp3(GILT, 0.45 + 0.28 * t.n[:, 2] + 0.15 * L.up + (fbm(t.p, 18, 2, 4) - 0.5) * 0.4), gloss=0.7, metal=0.45, ao=0.5, texel=1.0)
    K.mat("glass", glass_painter, glow=0.5, gloss=0.6, ao=0.0, texel=1.8, post=False)
    K.mat("ivory", wing_painter(IVORY), gloss=0.2, ao=0.35, texel=1.3, post=False)
    st, gd = K("stone"), K("gold")
    walls = masonry_fn(MARBLE, 0.12, 0.21, seed=3, gap=0.004, bev=0.016, cracks=0, var=0.6)
    wk = dict(extra=[shade_under(TZ - 0.05, 0.14, 0.15)], tag="wall", ao=0.4)
    F4 = sides(W, W)
    fr = F4[0]

    # body
    base = plan(W, W)
    K.surf(loft(base, [(0.06, 0), (0.06, 0.055), (0.035, 0.065), (0.035, PZ), (0.0, PZ + 0.015)]), walls, tag="wall", ao=0.5)
    for F in F4:
        K.surf(wall(F, -W, W, PZ, TZ), walls, **wk)
    K.surf(loft(base, [(0, TZ - 0.07), (0.03, TZ - 0.05), (0.03, TZ + 0.02), (-0.04, TZ + 0.02), (-0.04, TZ - 0.02)]), walls, tag="wall", ao=0.5)
    K.surf(wallbox(-W + 0.04, W - 0.04, -W + 0.04, W - 0.04, 0, TZ - 0.02, "t", 0.4), lambda t: walls(t) * 0.85, tag="deck", ao=0.6, texel=0.6)

    # corner piers
    PC, PH = 0.375, 0.085
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (sx * PC, sy * PC)
            o = plan(PH, PH, c)
            top = TZ + 0.15
            K.surf(loft(o, [(0.045, 0), (0.045, 0.07), (0.022, 0.08), (0.022, 0.19), (0.0, 0.21)]), walls, tag="wall", ao=0.5)
            K.surf(loft(o, [(0, 0.21), (0, TZ - 0.12), (0.025, TZ - 0.1), (0.025, TZ - 0.04), (0.0, TZ - 0.03)]), walls, tag="wall", ao=0.5)
            K.surf(loft(o, [(-0.012, TZ - 0.03), (-0.012, top)], top=True), walls, tag="wall", ao=0.5)
            trim(gd, o, 0.185, 0.03, 0.032)
            trim(gd, o, TZ - 0.085, 0.03, 0.035)
            trim(gd, o, top - 0.035, 0.03, 0.0)
            gd.add(revolve([(0.085, 0), (0.085, 0.02), (0.04, 0.06)], 4, a0=45, flat=True), o=(*c, top))
            spire(gd, (*c, top + 0.06), 0.62, 5)

    # bays on the sides and back, each with a great window
    for i, F in enumerate(F4[1:], 1):
        bw, bd, bt = 0.17, 0.05, TZ + 0.05
        B = F.sub(0, 0, bd)
        M = np.stack([np.cross(F.d, UP), F.d, UP], 1)
        o = np.array([(-bw, -0.02), (bw, -0.02), (bw, bd), (-bw, bd)])
        K.surf(loft(o, [(0.03, 0), (0.03, PZ), (0, PZ + 0.02), (0, bt)], top=True, skip=(0,)).xf(M, F.o), walls, **wk)
        trim(gd, o, bt - 0.04, 0.05, 0.018, (0,), M, F.o)
        # gilded gablet
        B.add(gd, prism([(-0.1, 0), (0.1, 0), (0, 0.09)], 0.06, 0.0, back=True, z0=-0.06), 0, bt)
        stained(K, B, 0, 0.21, 0.18, 0.44, 0.036, 0.03, n=4)
        for s in (-1, 1):
            boss(gd, B, s * (bw - 0.02), 0.42, 0.022, 0.5, 0.012, 0.0, deep=False)

    # portal
    PW, PD = 0.2, 0.08
    P = fr.sub(0, 0, PD)
    dw, dh, dz = 0.24, 0.45, 0.08
    spring = 0.76
    door_f = P.sub(0, dz)
    arc = [(PW * math.cos(a), spring + PW * math.sin(a)) for a in np.linspace(0, math.pi, 11)]
    y0 = dz + dh + 0.02
    K.surf(join([doorway(door_f, -PW, PW, -dz, dh + 0.02, dw, dh, None, 8), shape(P, [(-PW, y0), (PW, y0)] + arc)]), walls, tag="wall", ao=0.4)
    depth = PD + 0.1
    G_ = Faces()
    edge = [(PW, 0.0)] + arc + [(-PW, 0.0)]
    for (ax, ay), (bx, by) in zip(edge, edge[1:]):
        e = norm(V(bx - ax, by - ay))
        quad(G_, [(ax, ay, 0), (bx, by, 0), (bx, by, -depth), (ax, ay, -depth)], V(e[1], -e[0], 0))
    K.surf(join([P.put(G_.mesh()), P.put(flatpoly([(-PW, TZ - 0.03), (PW, TZ - 0.03)] + arc, -depth, flip=True))]), walls, tag="wall", ao=0.5, texel=0.8)
    O, I = arch_band(2 * PW - 0.08, spring + PW - 0.04, 0.055, 10, None, spring - 0.04)
    P.add(gd, ring_frame(O, I, 0.045, 0.012, -0.005, closed=False))
    O, I = arch_band(dw, dh, 0.035, 8, None, 0.0)
    door_f.add(gd, ring_frame(O, I, 0.035, 0.0, -0.005, closed=False))
    for s in (-1, 1):
        x = s * (PW - 0.025)
        pole(st, P(x, dz + 0.08, 0.02), P(x, spring - 0.08, 0.02), 0.032, 0.03, 6, (False, False), tone=0.05)
        boss(gd, P, x, spring - 0.065, 0.1, 0.055, 0.075, -0.01, 0.012)
        boss(st, P, x, 0.07, 0.1, 0.14, 0.08, -0.01, 0.012)
        boss(gd, P, x, 0.155, 0.085, 0.03, 0.07, -0.01, deep=False)
    blk(st, (0, W + PD + 0.07, 0.02), (0.34, 0.16, 0.04), 0.01, ("-z", "-y"), tone=0.03)
    blk(st, (0, W + PD + 0.035, 0.06), (0.3, 0.09, 0.04), 0.01, ("-z", "-y"), tone=0.05)

    interior(K, door_f, dw, dh, 0.3, None, 8, mouth="#7a4a18", deep="#8a5210", glow="#f0a020", lit=1.0)

    def ddeco(G, nm, hs, sgn, half_at):
        stud(K("gold", nm), G(hs * 0.06, 0.35, 0.0), G.d, 0.026, 4)
    door(K, door_f, dw, dh, pair=True, n=8, z=-0.01, straps=(0.18, 0.62), metal="gold", handle="gold", tone=0.55, deco=ddeco, boards=0.04,
         motion=lambda t, hs: 100 * (overshoot(lin(t, H - 0.04, H + 0.2), 1.2) * (1 - seg(t, 0.72, 0.97))))
    T.fx("door", (0, W + PD + 0.12, 0))

    # sun over the door
    S = P.sub(0, 0.745, 0.015)
    K.bone("sun", S.o, ride=P(0, 0.7))
    sb = K("gold", "sun")
    S.add(sb, sunrays(0.062, 0.155, 0.118, 12, 0.028, 0.6))
    S.add(sb, revolve([(0.07, -0.01), (0.072, 0.02), (0.056, 0.03), (0.042, 0.048), (0, 0.058)], 10, hard=50))

    # drum and dome
    dc = (0, -0.03)
    DR, DZ0, DZ1 = 0.31, TZ - 0.02, 1.04
    N8 = 8
    C = Courses(TAU * DR, 0.1, 0.18, seed=4, z0=0.6)
    dm = lambda t: masonry(C, round_s(t, dc, DR), t.z, t.p, MARBLE, var=0.6, gap=0.004, bev=0.014, cracks=0, f=1.3)
    K.surf(revolve([(DR + 0.07, DZ0), (DR + 0.07, DZ0 + 0.07), (DR + 0.02, DZ0 + 0.1), (DR, DZ0 + 0.1), (DR, DZ1)], N8, 22.5, c=(*dc, 0), flat=True), dm, tag="wall", ao=0.5)
    K.surf(revolve([(DR, DZ1 - 0.03), (DR + 0.04, DZ1 - 0.005), (DR + 0.04, DZ1 + 0.04), (DR - 0.03, DZ1 + 0.05)], N8, 22.5, c=(*dc, 0), flat=True), dm, tag="wall", ao=0.5)
    apo = DR * math.cos(math.pi / N8)
    for k in range(N8):
        a = k * 45
        if k:
            stained(K, Face(polar(a, apo, 0, dc), outward(a)), 0, DZ0 + 0.135, 0.1, 0.17, 0.022, 0.02, n=2, sharp=0.6, sill=False, cheap=True)
        blk(gd, polar(a + 22.5, DR + 0.03, DZ1 + 0.015, dc), (0.05, 0.05, 0.075), 0.0, M=wall_frame(a + 22.5), hide=("-z", "-y"))
    R0, Z0, DH = 0.3, DZ1 + 0.045, 0.3
    gd.add(revolve([(R0 + 0.005, Z0 - 0.01), (R0 + 0.022, Z0 + 0.015), (R0, Z0 + 0.04)], 16, c=(*dc, 0)), None, (*dc, Z0), h=(R0, R0, 0.02), world=True)
    angs = np.linspace(0, 1.32, 7)
    dprof = lambda a: (R0 * math.cos(a) ** 0.9, Z0 + 0.035 + DH * math.sin(a))
    dome = revolve([dprof(a) for a in angs], 16, c=(*dc, 0), hard=60)

    def domep(t):
        a = np.arctan2(t.x - dc[0], t.y - dc[1]) / TAU
        u = np.clip((t.z - Z0 - 0.035) / DH, 0, 1)
        el = np.arcsin(u) / 1.32
        k = a * 16; f = k - np.floor(k)
        row = np.floor(el * 4); g = el * 4 - row
        r = hsh(np.floor(k), row)
        v = 0.34 + 0.34 * el + (r - 0.5) * 0.1 + (fbm(t.p, 10, 2, 3) - 0.5) * 0.12 + 0.12 * np.sin(f * math.pi) - 0.06 + 0.08 * (1 - g)
        v = v - 0.2 * (1 - sstep(0.0, 0.08, g))
        rib = np.minimum(f, 1 - f)
        v = np.where(rib < 0.08, v + 0.25, v - 0.28 * (1 - sstep(0.08, 0.2, rib)))
        return ramp3(GILT, v)
    K.surf(dome, domep, post=False, tag="dome", gloss=0.6, metal=0.35, ao=0.5, texel=1.2)
    zt = dprof(1.32)[1]
    gd.add(revolve([(0.095, -0.02), (0.1, 0.012), (0.065, 0.035), (0.06, 0.085), (0.082, 0.095), (0.045, 0.14), (0.03, 0.17), (0.048, 0.2), (0.02, 0.235), (0.0, 0.38)], 8, hard=50), o=(*dc, zt))

    # the eagle crest above the portal
    ec = P(0, spring + PW - 0.02, -0.03)
    E = Face(ec, (0, 1, 0.1))
    K.bone("crest", ec, ride=P(0, spring + PW - 0.05, -0.04))
    EB = np.stack([-E.x, E.d, E.y], 1)
    gb = K("gold", "crest")
    # gilded perch
    gd.add(revolve([(0.08, -0.04), (0.1, 0.0), (0.085, 0.03), (0, 0.035)], 8, hard=50), o=ec)

    def plumage(q, n, uv):
        a = np.arctan2(q[:, 0], q[:, 1])
        row = np.floor(q[:, 2] / 0.045); f = (a * 1.6 + 0.5 * (row % 2)) % 1; g = (q[:, 2] / 0.045) % 1
        sc = 1 - sstep(0.0, 0.35, g - 0.7 * (1 - np.sqrt(np.maximum(1 - (2 * f - 1) ** 2, 0))))
        return ramp3(IVORY, 0.72 + 0.2 * n[:, 2] + 0.8 * (q[:, 2] - 0.12) - 0.35 * sc * (q[:, 2] < 0.22))
    body = rings([(0.025, 0.025, 0.02), (0.06, 0.05, 0.07, 0.005), (0.085, 0.07, 0.13, 0.015), (0.08, 0.066, 0.185, 0.015), (0.05, 0.048, 0.235, 0.02),
                  (0.04, 0.04, 0.27, 0.025)], 8)
    K.skin().add(body, "crest", plumage, EB, ec)
    # head turned to one side, as on a coat of arms
    HB = EB @ rotm(0, 0, -70)
    hcen = ec + EB @ V(0, 0.025, 0.29)

    def headp(q, n, uv):
        c = ramp3(IVORY, 0.8 + 0.2 * n[:, 2])
        e = np.hypot(q[:, 1] - 0.025, q[:, 2] - 0.008)
        c = over(c, "#2a2028", (1 - sstep(0.01, 0.015, e)) * (np.abs(q[:, 0]) > 0.02))
        return over(c, "#8a8088", (1 - sstep(0.005, 0.01, np.abs(q[:, 2] - 0.028 + (q[:, 1] - 0.02) * 0.4))) * (np.abs(q[:, 1] - 0.02) < 0.035) * 0.8)
    K.skin().add(ball_((0.052, 0.07, 0.056), 8, 4), "crest", headp, HB, hcen)
    gb.add(sweep([(0, 0.045, 0.008), (0, 0.09, 0.004), (0, 0.12, -0.016), (0, 0.122, -0.05)], ngon(4, 1, 45), [0.036, 0.028, 0.016, 0.002]), HB, hcen)
    for s in (-1, 1):
        E.add(gb, revolve([(0.03, -0.02), (0.028, 0.012), (0, 0.03)], 5), s * 0.05, 0.04, 0.05)
    for s, nm in ((1, "wingR"), (-1, "wingL")):
        root = E.sub(s * 0.05, 0.13, -0.01, turn=s * 8)
        K.bone(nm, root.o, "crest")
        wing(K("ivory", nm), root, s, 1.0, 8)

    hc = E(0, 0.24, -0.08)
    halo(K, "halo", hc, E.d, 0.62, 13, "crest", arc=220, inner=0.35)
    T.fx("glow", E(0, 0.22, 0.08), 1.2, "crest")
    T.fx("glow", S(0, 0, 0.1), 0.7)

    def breathe(p, t):
        for s, nm in ((1, "wingR"), (-1, "wingL")):
            p.turn(nm, E.d, s * 3 * wave(t))
            p.turn(nm, E.y, s * 4 * wave(t, 0.2))
    K.idle(breathe)

    def act(p, t):
        pre = windup(t, 0.02, 0.2, 0.29)
        o = burst(t, 0.24, 0.4, 0.68, 0.96, 2.4)
        beat = math.sin(lin(t, 0.4, 0.72) * TAU * 2) * (0.4 < t < 0.72)
        p.move("crest", z=0.06 * o - 0.02 * pre)
        p.scale("crest", 1 + 0.15 * o)
        for s, nm in ((1, "wingR"), (-1, "wingL")):
            p.turn(nm, E.d, s * (18 * pre - 22 * o - 12 * beat))
            p.turn(nm, E.y, -s * (30 * pre - 10 * o + 15 * beat))
        p.turn("sun", S.d, -20 * pre + 180 * snap(t, 0.26, 0.9, 2) if t < 1 else 0)
        p.scale("sun", 1 + 0.35 * o - 0.1 * pre)
        p.move("sun", *(S.d * 0.04 * o))
        hl = snap(t, 0.27, 0.42) * (1 - seg(t, 0.66, 0.88))
        if hl > 0:
            p.scale("halo", max(0.01, hl * (1 + 0.06 * wave(t, 0, 8))))
            p.turn("halo", E.d, 6 * wave(t, 0, 3))
    K.act(act, at=False)
    K.pop("crest", 0.68, 0.98)

    for i, s in enumerate((-1, 1)):
        top = V(s * PC, PC + PH + 0.05, TZ - 0.13)
        hang(K, f"flag{i}_", top, (0, 1, 0), 0.14, 0.34, emblem=sun_mark, cloth=WHITE, ph=i * 0.4, reach=0.06, delay=i * 0.03, mark=0.75, at=H + 0.04)

    off = K.shift((0.0, -0.11))
    st, gd = K("stone"), K("gold")

    # ---- paladin on a round step before the left pier, hammer to the outside
    pat = V(0.38, 0.53, 0.06)
    st.add(revolve([(0.14, 0), (0.14, 0.045), (0.125, 0.06), (0, 0.06)], 10, hard=40), o=pat * [1, 1, 0], k=(0.03,))
    gd.add(revolve([(0.144, 0.015), (0.144, 0.035)], 10), o=pat * [1, 1, 0])
    pal = Man(K, "pal", "paladin", pat, (-0.3, 1), h=0.5, R=(0.18, 0.08, 0.22), L=(-0.16, 0.1, 0.22), bulk=1.12, give=0.07)
    HL = 0.3
    g = pal.hold("R", (0.12, 0.15, 1), (1, 0, -0.1))
    p_hammer(g, HL, 1.05)
    p_shield(pal.hold("L", (-0.4, 1, 0), own=False), 0.125, "#2a50b8", "#e8b030", "sun")
    stand = dict(pal.rest)

    def pidle(t):
        # a slow bow of the head in prayer, then a look about
        pray = math.sin(math.pi * lin(t, 0.1, 0.5)) ** 2
        return dict(stand, nod=18 * pray, lean=6 * pray, look=-30 * math.sin(math.pi * lin(t, 0.55, 0.95)) ** 2,
                    move=V(0, 0, 0.005 * wave(t, 0, 2)), R=V(0.18, 0.08, 0.22) + V(-0.06, 0.05, 0.04) * pray)
    pal.idle(pidle)
    kneel = pal.level(dict(stand, lean=14.0, nod=20.0, move=V(0, 0.0, -0.05), R=V(0.18, 0.12, 0.2), L=V(-0.14, 0.14, 0.22), size=0.97), "R", (0.25, 0.2, 1), (1, 0, 0))
    bless = pal.level(dict(stand, lean=-10.0, nod=-20.0, twist=-6.0, look=-10.0, move=V(0, 0, 0.04), size=1.1, R=V(0.2, 0.05, 0.47), L=V(-0.24, 0.1, 0.26)),
                      "R", (0.22, 0.08, 1), (1, 0, 0))

    def pact(t):
        s_ = seq(t, (0.0, stand), (0.18, kneel, "o"), (0.23, dict(move=V(0, 0, -0.06))), (H + 0.03, bless, "b"), (0.74, dict(lean=-7.0, size=1.06)))
        if H < t < 0.8:
            k = math.sin(math.pi * lin(t, H, 0.8))
            s_["move"] = V(s_["move"]) + V(0, 0, 0.04 * hop(t, H - 0.02, H + 0.12) + 0.012 * k)
            s_["Ru"] = axis_angle(s_["Rf"], 20 * math.sin(t * 12) * k) @ V(s_["Ru"])
        return s_
    pal.act(pact, 0.06, 0.8)
    K.pop(pal.b, 0.7, 0.96)
    tipw = pal.tip(bless, "R", (0, HL, 0))
    halo(K, "glory", tipw - pal.M[:, 1] * 0.08, pal.M[:, 1], 0.27, 10, ride=pat, inner=0.55, w=0.35, pal=("#f8c840", "#f0a020", "#e07a10"))

    def glory(p, t):
        k = burst(t, H - 0.02, H + 0.1, 0.62, 0.8, 2.0)
        if k > 0:
            p.scale("glory", max(0.01, k * (1 + 0.08 * wave(t, 0, 10))))
            p.turn("glory", pal.M[:, 1], 90 * t)
    K.act(glory, at=False)
    sparks(K, "bless", tipw, 8, 0.4, H, 0.22, ("#f8d860", "#f0b030", "#e08a18"), size=0.035, seed=3, ride=pat)
    ripple(K, "aura", pat * [1, 1, 0] + UP * 0.08, 0.34, [H], 0.4, "#f0b030", w=0.03, arcs=6, seg_=18, ride=pat)

    # ---- acolyte with a hand bell before the right pier
    ac = Man(K, "aco", "acolyte", (-0.37, 0.53, 0), (0.4, 1), h=0.44, R=(0.16, 0.12, 0.24), L=(-0.08, 0.14, 0.2))
    p_bell(ac.hold("R", (0.34, 0.4, -0.94), (0, 1, 0)), 1.5)

    def aidle(t):
        return dict(tilt=4 * wave(t), look=25 * wave(t, 0.3), nod=6 + 4 * wave(t, 0, 2), Rf=norm(V(0.34 + 0.2 * wave(t, 0.1, 2), 0.4, -0.94)))
    ac.idle(aidle)

    def aact(t):
        up = burst(t, 0.12, 0.3, 0.72, 0.95, 1.5)
        ring_ = math.sin((t - H) * TAU * 5) * seg(t, 0.25, 0.32) * (1 - seg(t, 0.7, 0.8))
        # swung out to the side and shaken across the view
        a = math.radians(lerp(160, 50, min(1, up)) + 40 * ring_)
        return dict(lean=-8 * up + 10 * windup(t, 0, 0.1, 0.18), nod=-15 * up, tilt=5 * ring_, move=V(0, 0, 0.03 * abs(ring_) + 0.05 * hop(t, H, H + 0.12)),
                    R=lerp(V(0.16, 0.12, 0.24), V(0.21, 0.1, 0.41), up) + V(0.03 * ring_, 0, 0),
                    Rf=norm(V(math.sin(a), 0.4, math.cos(a))), Ru=V(0, 1, 0),
                    L=lerp(V(-0.08, 0.14, 0.2), V(-0.22, 0.08, 0.34), up))
    ac.act(aact, 0.08, 0.85)
    K.pop(ac.b, 0.75, 0.99)

    K.cue("charge", 0.04); K.cue("bell", H); K.cue("cheer", 0.4)
    return K.done(idle=4.0, cuts=[0.2, 0.7, 1.08], split=3, style="stone", seed=3)


# ================================================================ 4
TIMBER = ("#2e180a", "#5a3218", "#84502a", "#a86e3c", "#c89258")
THATCH = ("#2e1c0c", "#5c3c1c", "#86602e", "#a88044", "#c4a060")
PELT = ("#2a2018", "#4e3e2e", "#76624a", "#9a8468", "#bcaa8c")
RED = ("#3e0c0a", "#6e1612", "#a02418", "#c43c26", "#dc6444")


def longhouse():
    """A drummer pounds the war drum and a berserker beats his axe on his
    shield. The great axes clash, the braziers roar and every shield on the
    walls jumps."""
    H = 0.3
    K = Kit("barracks-4", seed=21, dur=1.5, hit=H)
    T = K.T
    W, D = 0.36, 0.34
    PZ, EZ, RZ = 0.08, 0.60, 1.26
    fires = [V(0.57, D + 0.02, 0), V(-0.57, D + 0.02, 0)]
    warm = glow_spots([(f + UP * 0.45, 0.5) for f in fires], strength=0.4)
    K.post += [grime(0.25, 0.2), warm]
    K.mat("wood", carved(TIMBER, 0.55), ao=0.55)
    K.mat("scroll", scroll_painter(TIMBER, 0.6), ao=0.5, texel=1.2)
    K.mat("stone", stone_painter(dict(SLATE, base="#7e746c", warm="#8c7e70"), edge=0.016, f=1.4), ao=0.6)
    K.mat("tusk", tusk_painter, gloss=0.35, ao=0.5, texel=1.2)
    K.mat("axe", axe_painter, gloss=0.55, metal=0.4, ao=0.3, texel=1.5, post=False)
    K.mat("shield", shield_painter("paint", RED), texel=1.3, ao=0.3)
    K.mat("wyrm", dragon_painter(TIMBER, 0.62), ao=0.4, texel=1.6)
    K.mat("iron", iron_painter(0.18), gloss=0.5, metal=0.4, ao=0.6, texel=0.9)
    wd, st, ir = K("wood"), K("stone"), K("iron")
    fr, rt, bk, lf = sides(W, D)
    dw, dh, dz = 0.27, 0.44, 0.04
    NL = 6
    LH = (EZ - PZ) / NL
    logp = lambda t: logs(t.u, t.v - PZ, t.p, LH, TIMBER, 0.52, 3)
    under = shade_under(EZ, 0.16, 0.35)

    # footing
    plinth(st, W + 0.06, D + 0.06, (0, 0), 0, PZ + 0.01, 0.12, 0.22, bev=0.02, jit=0.008, which=(1, 2, 3))
    K.surf(loft(plan(W, D), [(0.01, 0), (0.01, PZ)], skip=(2,)), lambda t: col("#3a302c", len(t.x)), texel=0.3)

    # log walls
    for F in (rt, lf):
        K.surf(logwall(F, -D, D, PZ, EZ, NL), logp, extra=[under], tag="wall", ao=0.5)
    K.surf(logwall(bk, -W, W, PZ, EZ, NL), logp, extra=[under], tag="wall", ao=0.5, texel=0.8)
    door_f = fr.sub(0, dz)
    plankp = lambda t: planks(t.x + t.y, t.z, t.p, 0.075, TIMBER, 0.5, seed=5, var=0.14)
    K.surf(doorway(door_f, -W, W, -dz, EZ - dz, dw, dh, None, 8), plankp, extra=[under], tag="wall", ao=0.5)
    G = Gable(W + 0.1, -D - 0.07, D + 0.07, EZ - 0.06, RZ - 0.04, bow=0.05, sag=0.02)
    for F in (fr, bk):
        g = [(-W, EZ), (W, EZ)] + [(x, max(EZ + 0.01, G.z(x) + 0.04)) for x in (W, W * 0.5, 0, -W * 0.5, -W)]
        K.surf(shape(F, g), plankp, tag="wall", ao=0.5, texel=1.0 if F is fr else 0.7)
        pole(wd, F(-W - 0.07, EZ - 0.02, 0.03), F(W + 0.07, EZ - 0.02, 0.03), 0.045, 0.045, 6, (True, True), tone=0.08)
        board(wd, F, (0, EZ), (0, G.zr), 0.06, 0.03)
    for s in (-1, 1):
        board(wd, bk, (s * 0.3, EZ + 0.02), (s * 0.03, EZ + 0.3), 0.05, 0.025)
    window(K, bk.sub(0, 0, 0.025), 0, 0.36, 0.14, 0.12, 0.035, cross=True)

    # corner posts of stacked drums
    NC = 4
    ch = (EZ - PZ) / NC
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = (sx * W, sy * D, 0)
            prof = [(0.075, PZ - 0.02)]
            for k in range(NC):
                z0 = PZ + k * ch
                prof += [(0.082, z0 + ch * 0.5), (0.066, z0 + ch)]
            m = revolve(prof, 7, c=c, hard=80)
            K.surf(m, lambda t, c=c: logs(round_s(t, c, 0.07) * 2, t.z - PZ, t.p, ch, TIMBER, 0.6, 7), tag="wall", ao=0.5, texel=0.9)

    # door
    interior(K, door_f, dw, dh, 0.36, None, 8, mouth="#6a3a1c", glow="#a04410")
    O, I = arch_band(dw, dh, 0.06, 8, None, -dz)
    door_f.add(wd, ring_frame(O, I, 0.055, 0.014, -0.005, closed=False), k=(0.12,))
    for (x, y) in ((0, dh + 0.03), (-dw / 2 - 0.03, dh - dw / 2), (dw / 2 + 0.03, dh - dw / 2)):
        boss(ir, door_f, x, y, 0.08 if x else 0.065, 0.05 if x else 0.085, 0.068, 0.0, 0.012, deep=False)
    K.surf(wallbox(-0.2, 0.2, D - 0.02, D + 0.18, 0, dz, "flrt"), lambda t: planks(t.x, t.y, t.p, 0.08, TIMBER, 0.62, seed=2), tag="deck", texel=0.8)
    door(K, door_f, dw, dh, n=8, pair=True, rest=35, wide=95, z=0.0, pal=TIMBER, tone=0.62, straps=(0.25, 0.65), handle=None,
         motion=lambda t, hs: -25 * windup(t, 0.05, 0.2, 0.27) + 60 * burst(t, 0.24, 0.36, 0.7, 0.97, 1.5) + 8 * rattle(t, 0.36, 0.7, 3, 0.2 * hs))
    T.fx("door", (0, D + 0.14, 0))

    # tusks
    for s in (-1, 1):
        b = V(s * 0.26, D + 0.1, 0.0)
        tusk(K, [b, b + (s * 0.06, 0.04, 0.16), b + (s * 0.075, 0.04, 0.36), b + (s * 0.03, 0.0, 0.54), b + (s * -0.07, -0.05, 0.66)], 0.075, n=9,
             radii=[0.07, 0.075, 0.062, 0.036, 0.004])
        st.add(jitter(revolve([(0.12, 0), (0.115, 0.05), (0.08, 0.09)], 7, flat=True), 0.012, K.rng), o=b, k=(-0.05,))
        ir.add(revolve([(0.08, 0.0), (0.084, 0.025), (0.078, 0.05)], 7), frame((s * 0.3, 0.15, 1)), b + (s * 0.045, 0.03, 0.11))

    # roof: shaggy thatch under a mantle of fur
    thatch(K, G, rows=4, tufts=5, per=3, th=0.09, jag=0.035, seed=5, pal=THATCH, tone=0.54, rough=1.3, v0=0.12, droop=0.03, patchy=0.12, lump=0.2, crease=0.14)
    pelt(K, G, 0.42, 0.1, PELT, 0.55, seed=3, tufts=7)
    rz = G.zr + 0.12
    pole(wd, (0, G.y0 - 0.03, rz), (0, G.y1 + 0.03, rz), 0.058, 0.058, 7, (True, True), tone=0.05)
    for y in np.linspace(G.y0 + 0.17, G.y1 - 0.17, 4):
        pts = [V(0.07 * math.sin(a) * (1 + 0.4 * max(0, abs(a) - 1.3)), y, rz + 0.066 * math.cos(a) - 0.04 * max(0, abs(a) - 1.3)) for a in np.linspace(-2.1, 2.1, 5)]
        ir.add(sweep(pts, ngon(3, 1, 90), [(0.016, 0.02)] * 5, up=(0, 1, 0)), None, (0, y, rz), world=True)

    # crossed gable boards with dragon heads
    for y, sg in ((G.y1, 1), (G.y0, -1)):
        F = Face((0, y, 0), (0, sg, 0))
        for s in (-1, 1):
            zz = V(0, 0.025 * s, 0)
            lo = G.at(s, y, 1.03, 0.03) + zz; hi = G.at(s, y, -0.14, 0.03) + zz
            carve(wd, lo, hi, 0.1, 0.05, (0, 1, 0), 0.08, (False, False))
            # the head carries on along the board, jaws turned outward
            q = F.local(hi)
            dl = F.M.T @ norm(hi - lo)
            ang = math.degrees(math.atan2(-dl[0], dl[1]))
            out = 1 if q[0] > 0 else -1
            Hf = F.sub(q[0], q[1], q[2], rot=ang * 0.7)
            sc = 1.15 if sg > 0 else 1.0
            bone = "root"
            if sg > 0:
                bone = K.bone("wyrm" + ("R" if out > 0 else "L"), hi, ride=(0, y, G.zr))

                def rear(p, t, bone=bone, out=out, F=F):
                    k = burst(t, 0.26, 0.38, 0.6, 0.95)
                    p.turn(bone, F.d, out * (-8 * windup(t, 0.05, 0.22, 0.3) + 10 * k + 5 * rattle(t, 0.38, 0.8, 4)))
                    p.scale(bone, 1 + 0.12 * k)
                K.act(rear, at=False)
            Hf.add(K("wyrm", bone), prism([(out * a * sc, b * sc) for a, b in DRAGON], 0.055, 0.0, back=True, z0=-0.0275), h=(0.3, 0.3, 0.03), k=(out, sc))
            ql = F.local(lo)
            F.add(K("scroll"), prism(ngon(8, 0.08), 0.08, 0.015 if sg > 0 else 0.0, back=True, z0=-0.04), ql[0], ql[1], ql[2])
        stud(ir, (0, y + sg * 0.052, G.zr + 0.045), (0, sg, 0), 0.045, 6)

    # great crossed axes
    C = fr.sub(0, EZ + 0.22, 0.12)
    pair = []
    for i, sg in enumerate((1, -1)):
        nm = K.bone(f"axe{i}", C(0, 0, i * 0.045), ride=fr(0, EZ + 0.22))
        F = C.sub(0, 0, i * 0.045, rot=-sg * 40)
        axe(K, nm, F.sub(0, -0.2), L=0.44, s=1.0, side=sg)
        pair.append((nm, sg))
        K.pop(nm, 0.7 + i * 0.05, 0.95 + i * 0.04)
    clash(K, pair, C, 40, 0.08, 0.1, grow=0.2)
    C.add(ir, prism(ngon(6, 0.04), 0.12, 0.0, z0=-0.12))
    sparks(K, "spark", C(0, 0.05, 0.18), 12, 0.4, H, 0.25, d=C.d, size=0.05, ride=fr(0, EZ + 0.22))

    # shields down both walls
    for F, sgn in ((rt, 1), (lf, -1)):
        for k in range(3):
            x = (k - 1) * 0.215
            z = 0.27 + (0.025 if k == 1 else 0)
            nm = K.bone(f"sh{'a' if sgn > 0 else 'b'}{k}", F(x, z + 0.08, 0.05), ride=F(x, z))
            shield(K, nm, F.sub(x, z, 0.05, rot=k * 40), 0.108, seg=10, cheap=True)
            order = k if sgn < 0 else 2 - k
            jostle(K, nm, F.sub(x, z, 0.05), 1.3, 0.0, 0.06, 0.05, 25, at=H + 0.05 + order * 0.07)
        for x in (-0.14, 0.0, 0.14):
            F.add(K("dark"), flatpoly(rect(0.08, 0.07), 0.03), x, 0.49)

    for i, f in enumerate(fires):
        brazier(K, f"fire{i}", f, 1.0, i * 0.4, H, tall=0.24)
    T.fx("glow", (0, D + 0.05, 0.25), 0.7)

    K.post = [grime(0.25, 0.2)]
    K.shift((0.0, -0.17))

    # ---- war drum and drummer before the right corner
    beats = (H, 0.44, 0.56, 0.68)
    dm, dhead = drummer(K, "drm", (-0.44, 0.37, 0), (0.6, 0.8), beats, size=0.45, r=0.115, gap=0.25)
    ripple(K, "boom", dhead + UP * 0.03, 0.3, [H, 0.56], 0.25, "#e8602a", w=0.028, arcs=5, seg_=15, rise=0.06)

    # ---- berserker beating axe on shield
    bz_ = Man(K, "bz", "berserker", (0.37, 0.47, 0), (-0.15, 1), h=0.5, R=(0.2, 0.12, 0.24), L=(-0.15, 0.13, 0.2), bulk=1.15, give=0.07)
    p_axe(bz_.hold("R", (0.25, 0.15, 1), (-1, 0, 0.25)), 0.2, 1.1)
    p_shield(bz_.hold("L", (-0.25, 1, 0.1)), 0.13, "#a8281c", "#8a8c94", "planks")
    blows(K, bz_, (H, 0.5, 0.66), (0.3, 0.42), L=0.2, s=1.1)
    K.pop(bz_.b, 0.7, 0.95)

    K.cue("drum", H); K.cue("slam", 0.5); K.cue("cheer", 0.74)
    return K.done(idle=3.6, cuts=[0.14, 0.6, 1.0], split=3, style="wood", seed=5)
