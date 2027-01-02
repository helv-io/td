"""Castle gate for the diorama: two squat turrets flank an arched gateway
with iron bound doors, banners and a pair of burning torches."""
from kit import *
from kit.scenery import *

STONE = dict(base="#9a8d7e", warm="#a8957c", cool="#8a857f", dark="#463c3c", light="#d6c4a8", mortar="#4a403e")
DOORWOOD = ("#3e200c", "#6e3c16", "#9c5e24", "#c08238", "#dca458")


def build():
    m = Model("dio_gate", unit=2.4, tex=1024, static=True, ao_reach=0.16)
    rig = Rig(m)
    st = Batch(stone_painter(STONE), seed=5, ao=0.8)
    wd = Batch(wood_painter(tone=0.48), seed=6, ao=0.8)
    gd, ir = gold(texel=1.2), iron(texel=1.2, tone=-0.08)
    dark = []

    DW, DH, RISE = 1.1, 1.4, 0.48     # doorway
    GW = 0.86                         # half width of the gatehouse
    GF, GB = 0.22, -0.24              # its front and back faces
    GT = 1.66                         # top of its wall
    TX, TR, TY, TT = 1.06, 0.32, -0.02, 1.50
    DY = 0.08                         # plane of the doors
    FM, BM = facing((0, 1, 0)), facing((0, -1, 0))

    torches = [V(s * 0.80, 0.36, 0.74) for s in (-1, 1)]
    warm = glow_spots([(p + UP * 0.1, 0.6) for p in torches], strength=0.6)
    post = [grime(0.5, 0.3), warm]
    st.post += post
    wd.post.append(warm)

    C = Courses(6.0, 0.13, 0.25, seed=3, rows=30, z0=-0.4)

    def walls(t):
        s, z = box_s(t)
        c = masonry(C, s, z, t.p, STONE, gap=0.007, bev=0.02)
        top = np.abs(t.n[:, 2]) > 0.7
        return np.where(top[:, None], flagstones(t, STONE) * np.where(t.n[:, 2:] > 0, 1.0, 0.6), c)

    # ---- gatehouse
    n = 12
    front = arch_wall(-GW, GW, 0, GT, DW, DH, RISE, n, GF, rows=2)
    back = arch_wall(-GW, GW, 0, GT, DW, DH, RISE, n, GB, back=True, rows=1)
    surface(m, join([front, back]), walls, post + [shade_under(GT - 0.06, 0.2, 0.3)], ao=0.7)
    surface(m, arch_tunnel(DW, DH, GB, GF, RISE, n), lambda t: masonry(C, t.u + 1.3, t.v, t.p, STONE, gap=0.007, bev=0.02) * 0.85, [warm], ao=0.8, texel=0.8)
    surface(m, wallbox(-GW, GW, GB, GF, 0, GT, "t"), lambda t: flagstones(t, STONE), texel=0.6)
    surface(m, wallbox(-DW / 2 - 0.02, DW / 2 + 0.02, GB - 0.08, GF + 0.14, 0, 0.025, "fblrt"), lambda t: flagstones(t, STONE, 4, 0.95), [warm], texel=0.7)

    voussoirs(st, (0, GF - 0.01, 0), FM, DW, DH, thick=0.13, depth=0.065, n=11, rise=RISE, bev=0.02, jambs=5, key=1.25)
    voussoirs(st, (0, GB + 0.005, 0), BM, DW, DH, thick=0.12, depth=0.035, n=9, rise=RISE, bev=0.02, jambs=4, key=1.25, cheap=True)

    # parapets front and back
    for y, M, sg in ((GF, FM, 1), (GB, BM, -1)):
        y0, y1 = sorted((y - sg * 0.1, y + sg * 0.05))
        surface(m, wallbox(-0.8, 0.8, y0, y1, GT - 0.06, GT + 0.06, "fblrtd", cell=0.6), walls, ao=0.7)
        for i in range(8):
            x = -0.63 + i * 0.18
            if abs(x) < 0.15:
                continue
            corbel(st, (x, y - sg * 0.005, GT - 0.06), M, w=0.08, h=0.11, d=0.055, steps=0)
        for i in range(5):
            x = -0.56 + i * 0.28
            stone(st, (x, (y0 + y1) / 2, GT + 0.06 + 0.07), (0.17, 0.14, 0.14), bev=0.022, tone=0.03, jit=0.004, cheap=sg < 0)

    # ---- doors
    R, cz, a0 = arch_geom(DW, DH, RISE)
    spring = cz + R * math.sin(a0)
    outline = arch_pts(DW + 0.02, DH + 0.01, n, RISE + 0.01)

    def doorpaint(t):
        x = t.x
        c = planks(x, t.z, t.p, DW / 10, pal=DOORWOOD, tone=0.52, seed=4, var=0.12)
        c = over(c, "#1e1008", 1 - sstep(0.004, 0.012, np.abs(x)))
        edge = np.minimum(DW / 2 - np.abs(x), np.where(t.z > spring, R - np.hypot(x, t.z - cz), 9))
        return c * ((0.72 + 0.28 * sstep(0, 0.12, edge)) * (0.85 + 0.15 * sstep(0, 0.5, t.z)))[:, None]
    T = 0.07
    surface(m, prism(outline, T, 0.0, back=True, z0=-T / 2, sides=False).xf(FM, (0, DY, 0)), doorpaint, [warm], texel=1.2, ao=0.5)
    fy, by = DY + T / 2, DY - T / 2
    fo, bo = V(0, fy, 0), V(0, by, 0)
    at = lambda M, o, x, z, d=0.0: o + M @ V(x, z, d)
    half_at = lambda z: DW / 2 if z <= spring else math.sqrt(max(R * R - (z - cz) ** 2, 0))

    for s in (-1, 1):
        # iron straps ending in spear heads
        for z in (0.22, 0.68, 1.08):
            hw = half_at(z + 0.04)
            L = hw - 0.06
            o = [(0, -0.04), (L - 0.13, -0.03), (L - 0.09, -0.07), (L, 0), (L - 0.09, 0.07), (L - 0.13, 0.03), (0, 0.04)]
            ir.add(prism([(s * (hw - px), z + pz) for px, pz in o], 0.018, 0.018), FM, fo)
            for k in np.arange(0.07, L - 0.14, 0.11):
                stud(ir, at(FM, fo, s * (hw - k), z, 0.018), FM[:, 2], 0.017)
            stud(gd, at(FM, fo, s * (hw - L + 0.085), z, 0.018), FM[:, 2], 0.024)
        # ring handle
        gd.add(prism(ngon(8, 0.055, 22.5), 0.016, 0.016), FM, at(FM, fo, s * 0.13, 0.5))
        ir.add(revolve([(0.045, -0.01), (0.062, 0.0), (0.045, 0.012), (0.032, 0.0), (0.045, -0.01)], 10, hard=90), FM, at(FM, fo, s * 0.13, 0.445, 0.03))
        for x, z in [(x, z) for x in (0.11, 0.22, 0.33, 0.44) for z in (0.82, 0.94)] + [(x, z) for x in (0.33, 0.44) for z in (0.39, 0.51)] + [(0.11, 1.24), (0.22, 1.22)]:
            stud(ir, at(FM, fo, s * x, z), FM[:, 2], 0.017)
        # back: ledges, braces and brackets for the locking bar
        for z in (0.25, 0.98):
            hw = half_at(z + 0.05)
            timber(wd, at(BM, bo, s * 0.03, z, 0.015), at(BM, bo, s * hw, z, 0.015), 0.1, 0.03, side=BM[:, 2], cheap=True, tone=-0.04)
        timber(wd, at(BM, bo, s * 0.48, 0.29, 0.012), at(BM, bo, s * 0.08, 0.94, 0.012), 0.09, 0.025, side=BM[:, 2], cheap=True, tone=-0.04)
        ir.add(cbox((0.03, 0.085, 0.055), 0.0, ("-z",)), BM, at(BM, bo, s * 0.38, 0.6, 0.055))
    ir.add(cbox((0.02, 0.69, 0.01), 0.006, ("-z",), edges=False), FM, at(FM, fo, 0, 0.70, 0.01))
    # iron binding around the edge of the doors
    outer_, inner_ = arch_pts(DW + 0.01, DH + 0.005, n, RISE + 0.005), arch_pts(DW - 0.08, DH - 0.04, n, RISE - 0.04)
    G = Faces()
    for i in range(1, len(outer_)):
        j = (i + 1) % len(outer_)
        G.poly([(*outer_[i], 0.008), (*outer_[j], 0.008), (*inner_[j], 0.008), (*inner_[i], 0.008)], (0, 0, 1))
    ir.add(G.mesh(), FM, fo)
    timber(wd, at(BM, bo, -0.52, 0.6, 0.07), at(BM, bo, 0.52, 0.6, 0.07), 0.1, 0.06, side=BM[:, 2], caps=(True, True), tone=0.08)

    # ---- turrets
    CT = Courses(TAU * TR, 0.125, 0.22, seed=9, z0=0.0)
    rad = lambda z: TR + 0.035 * (1 - min(max(z / TT, 0), 1))
    for i, s in enumerate((-1, 1)):
        c = (s * TX, TY)
        inner = -s * 90   # angle pointing at the gateway
        hidden = lambda a, lim=40: abs(adiff(a, inner)) < lim
        prof = [(rad(z), z) for z in np.linspace(0, TT, 5)]
        surface(m, revolve(prof, 20, c=(*c, 0)), lambda t, c=c: masonry(CT, round_s(t, c, TR), t.z, t.p, STONE, gap=0.007, bev=0.02),
                post + [shade_under(TT, 0.25, 0.35)], ao=0.7)
        course(st, c, TR + 0.09, 0, 0.22, 10, depth=0.14, bev=0.032, lean=0.045, a0=inner + 18, jit=0.006, skip=hidden)
        CR = TR + 0.065
        for k in range(12):
            a = k * 30 + 15
            if not hidden(a, 50):
                corbel(st, polar(a, TR - 0.01, TT, c), facing(outward(a)), w=0.085, h=0.13, d=0.07, steps=0)
        C3 = Courses(TAU * CR, 0.08, 0.18, seed=12 + i, z0=TT)
        surface(m, revolve([(TR - 0.01, TT), (CR, TT), (CR, TT + 0.15), (CR - 0.08, TT + 0.15)], 20, c=(*c, 0), hard=30),
                parapet_paint(C3, c, CR, STONE, gap=0.006, bev=0.016), ao=0.8)
        course(st, c, CR, TT + 0.15, 0.1, 10, depth=0.09, bev=0.014, fill=0.62, vary=0, hv=0, jit=0, tone=0.02)
        RZ = TT + 0.26
        surface(m, revolve([(CR - 0.06, TT + 0.14), (CR - 0.06, RZ)], 16, c=(*c, 0)), lambda t: col("#3a3034", len(t.x)), texel=0.3)
        cone_roof(m, c, CR + 0.01, 0.42, RZ, rows=6, n0=18, seg=18, flare=0.45, under="#3a2a20", tip=0.02, step=0.012, tiers=3, seed=i)
        finial(gd, (*c, RZ + 0.41), 0.45, seg=6)

        for a, z in ((s * 95, 1.18), (180 - s * 25, 1.05), (180 + s * 30, 0.6)):
            slit(st, dark, polar(a, rad(z) - 0.004, z, c), facing(outward(a)), w=0.055, h=0.2, fr=0.04)

        # banner
        a = s * 22
        d = outward(a)
        top = polar(a, CR + 0.035, TT - 0.03, c)
        X = np.cross(UP, d)
        pole(gd, top - X * 0.19, top + X * 0.19, 0.016, caps=(False, False))
        for k in (-1, 1):
            knob(gd, top + X * 0.2 * k, 0.03)
            pole(ir, top + X * 0.11 * k, top + X * 0.11 * k - d * 0.12, 0.013, seg=4, caps=(False, False))
        banner(m, rig, top, d, 0.32, 0.74, "crest", name=f"flag{i}_", ph=i * 0.4, amp=0.7)

    # ---- wall stubs
    WZ, W0, W1 = 0.92, -0.22, 0.12
    for s in (-1, 1):
        end = "r" if s > 0 else "l"
        x0, x1 = sorted((s * 1.2, s * 1.6))
        surface(m, wallbox(x0, x1, W0, W1, 0, WZ, "fbt" + end), walls, post, ao=0.7)
        e0, e1 = sorted((s * 1.2, s * 1.63))
        surface(m, wallbox(e0, e1, W0 - 0.035, W1 + 0.035, WZ - 0.05, WZ + 0.05, "fbtd" + end, cell=0.6), walls, ao=0.7)
        for y in (W1 - 0.02, W0 + 0.02):
            stone(st, (s * 1.53, y, WZ + 0.05 + 0.07), (0.18, 0.11, 0.14), bev=0.02, tone=0.03, jit=0.004, cheap=True)
        for y, M in ((W1, FM), (W0, BM)):
            corbel(st, (s * 1.5, y, WZ - 0.05), M, w=0.08, h=0.1, d=0.04, steps=0)
        stone(st, (s * 1.46, (W0 + W1) / 2, 0.08), (0.36, W1 - W0 + 0.08, 0.16), bev=0.03, cheap=True, hide=("-z", "-x" if s > 0 else "+x"))
        for k in range(3):
            lx = 0.16 if k % 2 == 0 else 0.1
            stone(st, (s * (1.615 - lx / 2), (W0 + W1) / 2, 0.27 + k * 0.22), (lx, W1 - W0 + 0.03, 0.13), bev=0.018, cheap=True,
                  hide=("-x" if s > 0 else "+x",), tone=0.04)

    # ---- torches on iron brackets
    for i, p in enumerate(torches):
        s = -1 if p[0] < 0 else 1
        c = (s * TX, TY)
        a = math.degrees(math.atan2(p[0] - c[0], p[1] - c[1]))
        d = outward(a)
        base = polar(a, rad(p[2] - 0.15) - 0.005, p[2] - 0.15, c)
        ir.add(cbox((0.04, 0.08, 0.012), 0.006, ("-z",), edges=False), facing(d), base + d * 0.01)
        foot = p - d * 0.03 - UP * 0.22
        pole(ir, base + UP * 0.03, lerp(foot, p, 0.6), 0.015, seg=5, caps=(False, False))
        pole(ir, base - UP * 0.05, lerp(foot, p, 0.2), 0.012, seg=4, caps=(False, False))
        pole(wd, foot, p, 0.02, 0.03, seg=6, caps=(True, False))
        ir.add(revolve([(0.028, -0.07), (0.065, 0.0), (0.068, 0.035), (0.0, 0.01)], 8, hard=40), None, p)
        f = flame(m, rig, p + UP * 0.015, 1.1, f"flame{i}", ph=i * 0.37)
        m.point(f"torch{i}", "root", f)

    surface(m, join(dark), lambda t: col("#1e1a20", len(t.x)), texel=0.3, ao=0)
    for b in (st, wd, gd, ir):
        b.emit(m)
    m.point("door", "root", (0, fy, DH / 2))
    rig.done(3.0)
    return m
